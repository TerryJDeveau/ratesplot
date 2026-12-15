"""Policy rates as announced (batch 32): a change read from the central bank's own announcement.

Terry, 2026-10-28 (decision 83), the day the Bank of Canada raised its
target to 2.5 %: a change of policy rate is shown on the days it is in
effect, from the fastest source that gives it, "a text announcement read
with care rather than not tried", and a chart whose End is later than today
shows a change already announced for a day in it. Nothing to do with the
intraday quotes (``--cur``).

Why it is needed, measured 2026-10-28: Valet dates a change of Canada's
target on the day after the announcement, when it takes effect, and posts
each day's value the next business day, so the new target reached the chart
a day after it took effect; the Bank of England's database (IUDBEDR) dates a
change on the day the MPC announces it, in effect that day, and had only the
day before at 17:06 UTC, a day behind. FRED's federal funds range had the
day's value by 07:01 Central on the morning it took effect at the 16
changes from 2022-06-16 to 2026-09-17, but missed the rise to 4 to 4¼ %
in effect 2026-12-10 that day (its IORB had it); the chart carried 3.75 to
4.00 on with no message. So the U.S. is read from the Federal Reserve's own
announcements too (32.7, decision 213). The ECB's is to be seen at its next
change.

The sources, measured 2026-10-28 (both answer in under half a second; their
robots.txt allows both addresses):

* The Bank of Canada's press releases, its RSS 1.0 feed with the central
  banks' RSS-CB extension (12 KB, the last ten releases of every kind).
  Each item is a ``cb:news`` of type ``Announcement`` with its
  ``cb:occurrenceDate``; a rate announcement's description is the release's
  first sentence, in one form in every release read from 2020 to 2026:
  "The Bank of Canada today held its target for the overnight rate at 2.25%,
  with the Bank Rate at 2.5% and the deposit rate at 2.20%", "reduced ... by
  25 basis points to 2.25%", "increased ... to 2½%" (fractions until 2024,
  "½ %" and "¼ percent" before), "lowered ... by 50 basis points to 1 ¼
  percent" (2020). The item's ``dc:date`` is Ottawa's time marked "+00:00"
  (09:47 on 2026-10-28, two minutes after the 09:45 ET announcement), so the
  day is read from ``cb:occurrenceDate``. "As of 2021, a change takes effect
  the day after its announcement" (the Bank's policy interest rate page),
  as Valet dates it. The Bank Rate is the target plus a quarter point in
  every one of them, which checks the reading.
* The Bank of England's news feed, RSS 2.0 (26 KB, about fifty items back
  three months), each MPC decision an item at 12:00 London time on its day,
  titled "Bank Rate maintained at 3.75% - September 2026 Monetary Policy
  Summary and Minutes" ("Bank rate" in some), "Bank Rate reduced to 3.75%",
  "Bank Rate increased to 5.25%" (every title read, 2021 to 2026), linked to
  its Monetary Policy Summary. In effect that day, as IUDBEDR dates it.
* The Federal Reserve Board's monetary press releases (32.7, measured
  2026-12-11 and 12-15), RSS 2.0 (10 KB, fifteen items back about five
  months; no robots.txt; public domain, the Board named as the source). A
  decision is an item titled "Federal Reserve issues FOMC statement",
  linked to ``/newsevents/pressreleases/monetaryYYYYMMDDa.htm``; the feed
  gives no rate, so a decision newer than FRED's last day is read from two
  more pages: the statement, "the Committee decided to raise the target
  range for the federal funds rate by 1/4 percentage point to 4 to 4-1/4
  percent" ("lower ... by 1/2 percentage point to 4-3/4 to 5 percent",
  "maintain ... at 3-3/4 to 4 percent", "raise ... to 3-3/4 to 4 percent"
  in 2022, "lower ... to 0 to 1/4 percent" on 2020-03-15; read in seven
  statements, 2020 to 2026), and its implementation note, the same address
  ending ``a1.htm``: "Effective December 10, 2026, the Federal Open Market
  Committee directs the Desk to: Undertake open market operations as
  necessary to maintain the federal funds rate in a target range of 4 to
  4-1/4 percent". The two must give the same range, a quarter point wide,
  and the note the day it takes effect (the next day in every one read).
  ⚠ The statement names the range again where a dissenter "preferred to
  raise the target range ... by 1/4 percentage point": only the sentence
  "the Committee decided to" is read. ⚠ Since 2024 "4‑1/4" is written with
  a non-breaking hyphen (U+2011). The feed allows no page's script
  (no ``Access-Control-Allow-Origin``): on the web page only its server can
  read it.

A release is read with care: the rate must stand alone in the one place the
form puts it, between 0 and 25 %; the Bank of Canada's Bank Rate, where the
sentence gives it, must be the target plus a quarter point; the direction it
says ("held", "reduced", "increased") and its size where given ("by 25 basis
points") must follow from the rate in force before it. A release that names
the rate but does not read so, or two on one day, is a warning and adds
nothing (``joined``). A change already in the bank's own series is compared
with it, with a warning if the two differ; the series' value is drawn.

On the web page (2026-12-09): the Bank of Canada's site answered the page's
server 403 Forbidden for its press releases, though not for Valet, so a rise
announced that morning was missing from the live page while Buddug drew it.
Its feed says any page's script may read it (``Access-Control-Allow-Origin:
*``), so where the server is refused the visitor's own browser reads it and
hands it to that visitor's drawings (``OPEN_TO_BROWSERS``,
``http.handed_over``, ``web._ask_for_feeds``), where it is read with the same
care as here. The Bank of England's feed allows no page's script (measured
the same day); refused, it would leave the notice above the chart alone.
"""

from __future__ import annotations

import email.utils
import html
import re
import xml.etree.ElementTree as ElementTree
from collections.abc import Callable
from dataclasses import dataclass

import pandas as pd

from .http import canadian_get, fed_get, handed_over, uk_get

BOC_PRESS_RELEASES_FEED = "https://www.bankofcanada.ca/content_type/press-releases/feed/"
BOE_NEWS_FEED = "https://www.bankofengland.co.uk/rss/news"
FED_MONETARY_FEED = "https://www.federalreserve.gov/feeds/press_monetary.xml"
# The width of the federal funds target range in every decision since 2008-12-16: a range read otherwise is a misreading.
FED_RANGE_WIDTH = 0.25
# The longest a decision of the FOMC has waited to take effect: the next day in every one read; a week is a misreading.
FED_MOST_DAYS_TO_EFFECT = 7
# The Federal Reserve dates its releases by Washington's day.
FED_TIMEZONE = "America/New_York"
# The feeds a web page's script may read, as their answers say (measured 2026-12-09).
OPEN_TO_BROWSERS = frozenset({BOC_PRESS_RELEASES_FEED})
# The longest text taken from a browser as a feed: the Bank of Canada's is 12,465 characters.
BROWSER_FEED_MOST_CHARACTERS = 200_000
# The Bank of England dates its decisions by London's day.
BOE_TIMEZONE = "Europe/London"
# A rate read outside this range is not a policy rate misprinted but a misreading.
RATE_RANGE = (0.0, 25.0)

_RSS1 = "{http://purl.org/rss/1.0/}"
_RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
_CB = "{http://www.cbwiki.net/wiki/index.php/Specification_1.2/}"

# A rate as the releases write it: "2.25%", "2½%", "½ %", "1 ¼ percent", "5 per cent".
_FRACTIONS = {"¼": 0.25, "½": 0.5, "¾": 0.75}
_RATE = r"(?:\d+(?:\.\d+)?(?:\s?[¼½¾])?|[¼½¾])\s?(?:%|per\s?cent)"
_DIRECTIONS = {
    "held": 0, "maintained": 0, "kept": 0,
    "increased": 1, "raised": 1,
    "reduced": -1, "lowered": -1, "cut": -1,
}
_VERB = "|".join(_DIRECTIONS)
_BOC_SENTENCE = re.compile(
    rf"The Bank of Canada today (?P<verb>{_VERB}) its target for the overnight rate"
    rf"(?: by (?P<bp>\d+) basis points)? (?:to|at) (?:the effective lower bound of )?(?P<rate>{_RATE})"
    rf"(?:(?=\.|$)|, with the Bank Rate at (?P<bank>{_RATE})(?=[ ,.]|$))"
)
# What makes a release one about the rate, read or not: its sentence names the
# target, or its title says the rate was moved or kept ("raises the policy
# rate", "maintains policy rate", "lowers overnight rate target"), not merely
# named ("publishes its 2027 schedule for policy interest rate announcements").
_BOC_ABOUT_RATE = re.compile(
    r"target for the overnight rate"
    r"|\b(?:rais|increas|lower|reduc|cut|maintain|hold|held|keep|kept)\w* (?:the )?(?:policy (?:interest )?rate|overnight rate target)",
    re.IGNORECASE,
)
_BOE_TITLE = re.compile(rf"Bank Rate (?P<verb>{_VERB}) (?:to|at) (?P<rate>{_RATE})(?=\s+[-–]\s|\s*$)", re.IGNORECASE)
_BOE_ABOUT_RATE = re.compile(r"^\s*Bank Rate\b", re.IGNORECASE)
_BOE_DECISION_LINK = "/monetary-policy-summary-and-minutes/"
# The Federal Reserve's (32.7): a rate as "4", "4-1/4" (the hyphen non-breaking since 2024) or "1/4".
_FED_TITLE = re.compile(r"^\s*Federal Reserve issues FOMC statement\s*$", re.IGNORECASE)
_FED_STATEMENT_LINK = re.compile(r"^https://www\.federalreserve\.gov/newsevents/pressreleases/monetary(?P<day>\d{8})a\.htm$")
_FED_RATE = r"\d+(?:[-‑–]\d/\d)?|\d/\d"
_FED_VERBS = {"raise": 1, "increase": 1, "lower": -1, "reduce": -1, "maintain": 0}
_FED_DECISION = re.compile(
    rf"\bthe Committee decided to (?P<verb>{'|'.join(_FED_VERBS)}) the target range for the federal funds rate"
    rf"(?: by (?P<by>{_FED_RATE}) percentage points?)? (?:to|at) (?P<low>{_FED_RATE}) to (?P<high>{_FED_RATE}) percent\b",
    re.IGNORECASE,
)
_FED_NOTE = re.compile(
    r"\bEffective (?P<day>[A-Z][a-z]+ \d{1,2}, \d{4}), the Federal Open Market Committee directs the Desk to:? "
    r"[Uu]ndertake open market operations as necessary to maintain the federal funds rate in a target range of "
    rf"(?P<low>{_FED_RATE}) to (?P<high>{_FED_RATE}) percent\b"
)


@dataclass(frozen=True)
class Announcement:
    """A policy rate as its central bank announced it."""

    announced: pd.Timestamp  # the day it was announced
    effective: pd.Timestamp  # the first day it is in force
    rate: float  # percent
    direction: int  # what the words say: 1 raised, -1 lowered, 0 held
    change: float | None  # the size the words give ("by 25 basis points": 0.25), None where they give none
    words: str  # what was read, for the messages
    lower: float | None = None  # a range's lower limit (the Federal Reserve's, 32.7), ``rate`` its upper; None: one rate


def rate_text(announcement: Announcement) -> str:
    """How the messages write an announced rate: "2.50%", or a range "4.00% to 4.25%"."""
    if announcement.lower is None:
        return f"{announcement.rate:.2f}%"
    return f"{announcement.lower:.2f}% to {announcement.rate:.2f}%"


@dataclass(frozen=True)
class Unread:
    """A release about the rate that could not be read with certainty: its day, the day it would take effect, its words."""

    announced: pd.Timestamp
    effective: pd.Timestamp
    words: str


@dataclass(frozen=True)
class Releases:
    """What a bank's feed says: its rate announcements read, and those about the rate that could not be."""

    bank: str  # "the Bank of Canada"
    found: tuple[Announcement, ...]
    unread: tuple[Unread, ...]


def rate_value(text: str) -> float:
    """The percentage a release writes (``_RATE``): "2.25%" 2.25, "3¼%" 3.25, "½ %" 0.5, "1 ¼ percent" 1.25."""
    number = re.sub(r"\s?(?:%|per\s?cent)$", "", text.strip())
    fraction = _FRACTIONS.get(number[-1:], 0.0)
    whole = number[:-1].strip() if fraction else number
    return (float(whole) if whole else 0.0) + fraction


def _words(text: str | None) -> str:
    return " ".join((text or "").split())


def _plausible(rate: float) -> bool:
    return RATE_RANGE[0] <= rate <= RATE_RANGE[1]


def read_boc_feed(body: bytes, bank_rate_above: float) -> Releases:
    """Read the Bank of Canada's press-release feed (``BOC_PRESS_RELEASES_FEED``): its rate announcements.

    ``bank_rate_above``: the Bank Rate's place above the target, which a
    sentence giving the Bank Rate must show. A change takes effect the day
    after its announcement.
    """
    root = ElementTree.fromstring(body)
    found: list[Announcement] = []
    unread: list[Unread] = []
    for item in root.iter(f"{_RSS1}item"):
        title = _words(item.findtext(f"{_RSS1}title"))
        description = _words(item.findtext(f"{_RSS1}description"))
        news = item.find(f"{_CB}news")
        day = news.findtext(f"{_CB}occurrenceDate") if news is not None else None
        if not (_BOC_ABOUT_RATE.search(title) or _BOC_ABOUT_RATE.search(description)):
            continue
        if day is None or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day.strip()):
            continue  # undated: nothing could be drawn from it on any day
        announced = pd.Timestamp(day.strip())
        match = _BOC_SENTENCE.match(description)
        rate = rate_value(match["rate"]) if match else None
        bank = rate_value(match["bank"]) if match and match["bank"] else None
        if (
            match is None
            or description.count("target for the overnight rate") != 1
            or not _plausible(rate)
            or (bank is not None and abs(bank - rate - bank_rate_above) > 1e-9)
        ):
            unread.append(Unread(announced, announced + pd.Timedelta(days=1), description or title))
            continue
        found.append(Announcement(
            announced, announced + pd.Timedelta(days=1), rate, _DIRECTIONS[match["verb"].lower()],
            int(match["bp"]) / 100 if match["bp"] else None, description,
        ))
    return Releases("the Bank of Canada", tuple(found), tuple(unread))


def read_boe_feed(body: bytes) -> Releases:
    """Read the Bank of England's news feed (``BOE_NEWS_FEED``): its MPC decisions on Bank Rate, in force the day announced."""
    root = ElementTree.fromstring(body)
    found: list[Announcement] = []
    unread: list[Unread] = []
    for item in root.iter("item"):
        title = _words(item.findtext("title"))
        link = item.findtext("link") or ""
        if not (_BOE_ABOUT_RATE.search(title) or _BOE_DECISION_LINK in link):
            continue
        try:
            published = email.utils.parsedate_to_datetime(item.findtext("pubDate") or "")
        except (TypeError, ValueError):
            continue  # undated
        if published.tzinfo is None:
            continue  # a time without its zone gives no day for certain
        announced = pd.Timestamp(published).tz_convert(BOE_TIMEZONE).tz_localize(None).normalize()
        match = _BOE_TITLE.match(title)
        rate = rate_value(match["rate"]) if match else None
        if match is None or _BOE_DECISION_LINK not in link or not _plausible(rate):
            unread.append(Unread(announced, announced, title))
            continue
        found.append(Announcement(announced, announced, rate, _DIRECTIONS[match["verb"].lower()], None, title))
    return Releases("the Bank of England", tuple(found), tuple(unread))


def fed_rate_value(text: str) -> float:
    """A rate as the Federal Reserve writes it (``_FED_RATE``): "4" 4.0, "4-1/4" 4.25 (any hyphen or dash), "1/4" 0.25."""
    text = re.sub(r"[‑–]", "-", text.strip())
    if "/" not in text:
        return float(text)
    whole, _, fraction = text.rpartition("-")
    numerator, denominator = fraction.split("/")
    return (int(whole) if whole else 0) + int(numerator) / int(denominator)


def page_text(body: bytes) -> str:
    """A web page's words, its tags, scripts and styles taken away and its spaces made single."""
    page = body.decode("utf-8", errors="replace")
    page = re.sub(r"(?is)<(script|style)\b[^>]*>.*?</\1\s*>", " ", page)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())


@dataclass(frozen=True)
class FedDecisions:
    """What the Federal Reserve's feed says (``read_fed_feed``): each decision's day and statement, and the items that look like one but cannot be read."""

    statements: tuple[tuple[pd.Timestamp, str], ...]  # (the day announced, its statement's address)
    unread: tuple[Unread, ...]


def read_fed_feed(body: bytes) -> FedDecisions:
    """Read the Federal Reserve Board's monetary press releases (``FED_MONETARY_FEED``): its FOMC statements, by day.

    The feed gives no rate: each statement and its implementation note are
    read for one (``read_fed_decision``). The day is the statement's
    address's ("monetary20261209a.htm"), which must be the item's own day in
    Washington. An item titled as a statement whose address or day does not
    read so is ``Unread``, in effect the day after it.
    """
    root = ElementTree.fromstring(body)
    statements: list[tuple[pd.Timestamp, str]] = []
    unread: list[Unread] = []
    for item in root.iter("item"):
        title = _words(item.findtext("title"))
        if not _FED_TITLE.match(title):
            continue
        link = (item.findtext("link") or "").strip()
        try:
            published = email.utils.parsedate_to_datetime(item.findtext("pubDate") or "")
        except (TypeError, ValueError):
            continue  # undated
        if published.tzinfo is None:
            continue  # a time without its zone gives no day for certain
        day = pd.Timestamp(published).tz_convert(FED_TIMEZONE).tz_localize(None).normalize()
        match = _FED_STATEMENT_LINK.match(link)
        if match is None or pd.Timestamp(match["day"]) != day:
            unread.append(Unread(day, day + pd.Timedelta(days=1), f"{title} ({link or 'no address'})"))
            continue
        statements.append((day, link))
    return FedDecisions(tuple(statements), tuple(unread))


def read_fed_decision(announced: pd.Timestamp, statement: bytes, note: bytes) -> Announcement | Unread:
    """Read an FOMC decision announced on day ``announced`` from its statement and its implementation note (both web pages).

    Read with care: the statement's one sentence "the Committee decided to
    raise|lower|maintain the target range ... (by X percentage point) to|at
    A to B percent" (``_FED_DECISION``; a dissenter's "preferred to raise
    the target range" is not it), the note's one "Effective <day>, ... in a
    target range of A to B percent" (``_FED_NOTE``); the same range in
    both, ``FED_RANGE_WIDTH`` wide and within ``RATE_RANGE``; the note's day
    after the announcement, by at most ``FED_MOST_DAYS_TO_EFFECT``. An
    ``Announcement`` of the range's upper limit (``rate``) and lower
    (``lower``); otherwise ``Unread``, taken to be in effect the next day.
    """
    decisions = list(_FED_DECISION.finditer(page_text(statement)))
    notes = list(_FED_NOTE.finditer(page_text(note)))
    words = decisions[0].group(0) if len(decisions) == 1 else (
        f"{len(decisions)} decisions on the target range in its statement" if decisions else "no decision on the target range in its statement"
    )
    unread = Unread(announced, announced + pd.Timedelta(days=1), words)
    if len(decisions) != 1 or len(notes) != 1:
        return unread
    (decision,), (directive,) = decisions, notes
    low, high = fed_rate_value(decision["low"]), fed_rate_value(decision["high"])
    try:
        effective = pd.Timestamp(pd.to_datetime(directive["day"], format="%B %d, %Y"))
    except ValueError:
        return unread
    if (
        abs(fed_rate_value(directive["low"]) - low) > 1e-9
        or abs(fed_rate_value(directive["high"]) - high) > 1e-9
        or abs(high - low - FED_RANGE_WIDTH) > 1e-9
        or not (_plausible(low) and _plausible(high))
        or not announced < effective <= announced + pd.Timedelta(days=FED_MOST_DAYS_TO_EFFECT)
    ):
        return Unread(announced, max(effective, announced + pd.Timedelta(days=1)), f"{words}; its note: “{directive.group(0)}”")
    by = fed_rate_value(decision["by"]) if decision["by"] else None
    return Announcement(announced, effective, high, _FED_VERBS[decision["verb"].lower()], by, words, lower=low)


def fed_note_address(statement: str) -> str:
    """A statement's implementation note: its address with "a1" for "a" (``monetary20261209a1.htm``)."""
    return statement.removesuffix(".htm") + "1.htm"


def fed_releases(last: pd.Timestamp) -> Releases:
    """The Federal Reserve's decisions on the target range not yet in effect by ``last``, FRED's last day (32.7).

    The feed (``read_fed_feed``) is asked once, cached and retried as every
    source is; a decision announced on or after ``last`` is read from its
    statement and note (``read_fed_decision``), each asked the same way, so
    a drawing after a decision asks three pages, and one in the six weeks
    between decisions only the feed. Any of them failing fails the whole.
    """
    decisions = read_fed_feed(fed_get(FED_MONETARY_FEED).content)
    found: list[Announcement] = []
    unread = list(decisions.unread)
    for announced, statement in decisions.statements:
        if announced < last:
            continue  # in effect by the series' last day (the next day), which has it
        read = read_fed_decision(
            announced, fed_get(statement, page=True).content, fed_get(fed_note_address(statement), page=True).content
        )
        if isinstance(read, Announcement):
            found.append(read)
        else:
            unread.append(read)
    return Releases("the Federal Reserve", tuple(found), tuple(unread))


def fed_feed_alone(body: bytes) -> Releases:
    """The Federal Reserve's feed read alone (``read_fed_feed``), each statement a release still to be read (``Unread``), in effect the next day.

    For ``rates.announces_a_change``, whose question is only whether the feed
    names something after the series' last day; the rate is in the
    statement, which the feed does not hold.
    """
    decisions = read_fed_feed(body)
    pending = tuple(Unread(day, day + pd.Timedelta(days=1), f"its statement ({link})") for day, link in decisions.statements)
    return Releases("the Federal Reserve", (), pending + decisions.unread)


def browser_feed(sent: object) -> bytes | None:
    """A feed as a visitor's browser sent it, as bytes to read; None for anything that cannot be one.

    What a browser sends is not trusted: text alone, no longer than
    ``BROWSER_FEED_MOST_CHARACTERS``, and with no document type of its own,
    which the feeds lack and which could define entities that swell as they
    are read.
    """
    if not isinstance(sent, str) or not sent.strip() or len(sent) > BROWSER_FEED_MOST_CHARACTERS:
        return None
    if "<!doctype" in sent.lower() or "<!entity" in sent.lower():
        return None
    return sent.encode("utf-8", errors="replace")


def boc_releases(bank_rate_above: float) -> Releases:
    """The Bank of Canada's press releases (``read_boc_feed``), asked once, cached and retried as every source is; or as the visitor's browser read them."""
    body = handed_over(BOC_PRESS_RELEASES_FEED, "Bank of Canada press releases")
    if body is None:
        body = canadian_get(BOC_PRESS_RELEASES_FEED).content
    return read_boc_feed(body, bank_rate_above)


def boe_releases() -> Releases:
    """The Bank of England's news (``read_boe_feed``), asked once, cached and retried as every source is."""
    return read_boe_feed(uk_get(BOE_NEWS_FEED).content)


def joined(
    published: pd.Series, releases: Releases, series: str, end: pd.Timestamp, say: Callable[[str], None] = print
) -> tuple[pd.Series, pd.Timestamp | None]:
    """Return ``published`` with the changes announced after its last date, and the first such date (None: none added).

    ``published``: the bank's own series of the rate, date-indexed and
    sorted, a value from each day it changed (or every day). ``series``
    names it in the messages ("Valet's CBC20210"). Each announcement, in the
    order they take effect:

    * in force by the series' last date: the series' value on the first day
      it has from then compared with it, and a warning if they differ (the
      series' is drawn);
    * after it: checked against the rate in force before it (its direction,
      its size where given), then added if it changes the rate (a hold adds
      nothing) and said in a note, which says so if it takes effect after
      ``end``, the chart's last day; one that does not follow, a warning,
      and nothing added.

    Two announcements on one day, or one that could not be read
    (``Releases.unread``) on a day the series does not yet cover, are
    warnings, and add nothing.
    """
    last = published.index[-1]
    bank = releases.bank
    by_day: dict[pd.Timestamp, list[Announcement]] = {}
    for announcement in releases.found:
        by_day.setdefault(announcement.announced, []).append(announcement)
    for unread in releases.unread:
        if unread.effective > last:
            say(f"  Warning: {bank}'s release of {unread.announced:%Y-%m-%d} is about its policy rate but cannot be "
                f"read with certainty (“{unread.words}”); no announced change drawn from it.")
    accepted: list[tuple[pd.Timestamp, float]] = []
    for day in sorted(by_day):
        same_day = by_day[day]
        if len(same_day) > 1:
            if same_day[0].effective > last:
                rates = ", ".join(rate_text(announcement) for announcement in same_day)
                say(f"  Warning: {bank} announced {len(same_day)} policy rates on {day:%Y-%m-%d} ({rates}); "
                    "none of them drawn.")
            continue
        (announcement,) = same_day
        effective, rate = announcement.effective, announcement.rate
        if effective <= last:
            held = published.loc[published.index >= effective]
            if abs(float(held.iloc[0]) - rate) > 1e-9:
                limit = "" if announcement.lower is None else " as its upper limit"
                say(f"  Warning: {bank} announced {rate_text(announcement)} from {effective:%Y-%m-%d}, but {series} has "
                    f"{float(held.iloc[0]):.2f}%{limit} on {held.index[0]:%Y-%m-%d}; the series drawn.")
            continue
        before = accepted[-1][1] if accepted else float(published.iloc[-1])
        moved = rate - before
        direction = 0 if abs(moved) < 1e-9 else (1 if moved > 0 else -1)
        if direction != announcement.direction or (
            announcement.change is not None and abs(abs(moved) - announcement.change) > 1e-9
        ):
            limit = "" if announcement.lower is None else " (the upper limit)"
            say(f"  Warning: {bank}'s release of {day:%Y-%m-%d} (“{announcement.words}”) does not follow from "
                f"{before:.2f}%{limit} in force before it; no announced change drawn.")
            continue
        if direction != 0:
            accepted.append((effective, rate))
            drawn = f"; not yet in {series}" if effective <= end else ", takes effect after the chart ends; not drawn"
            say(f"  Note: {rate_text(announcement)} from {effective:%Y-%m-%d}, as {bank} announced on {day:%Y-%m-%d}{drawn}.")
    if not accepted:
        return published, None
    added = pd.Series([rate for _date, rate in accepted], index=pd.DatetimeIndex([date for date, _rate in accepted]))
    return pd.concat([published, added]), accepted[0][0]


def joined_range(
    lower: pd.Series, upper: pd.Series, releases: Releases, series: str, end: pd.Timestamp,
    say: Callable[[str], None] = print,
) -> tuple[pd.Series, pd.Series, pd.Timestamp | None]:
    """``joined`` for a range (the Federal Reserve's, 32.7): ``lower`` and ``upper``, its limits on the same days, with the changes announced after their last day, and the first such day (None: none added).

    The upper limit is joined as one rate is (``joined``, which checks and
    says everything about it); each change added to it brings its
    announcement's lower limit on the same day. A change already in force by
    the series' last day is compared for its lower limit too.
    """
    last = upper.index[-1]
    with_upper, first = joined(upper, releases, series, end, say)
    for announcement in releases.found:
        if announcement.lower is None or announcement.effective > last:
            continue
        held = lower.loc[lower.index >= announcement.effective]
        if not held.empty and abs(float(held.iloc[0]) - announcement.lower) > 1e-9:
            say(f"  Warning: {releases.bank} announced {rate_text(announcement)} from {announcement.effective:%Y-%m-%d}, but "
                f"{series} has {float(held.iloc[0]):.2f}% as its lower limit on {held.index[0]:%Y-%m-%d}; the series drawn.")
    if first is None:
        return lower, upper, None
    by_day = {announcement.effective: announcement.lower for announcement in releases.found}
    added = with_upper.loc[with_upper.index > last]
    lows = pd.Series([by_day[day] for day in added.index], index=added.index)
    return pd.concat([lower, lows]), with_upper, first


def says_a_change_after(releases: Releases, last: pd.Timestamp) -> bool:
    """Whether ``releases`` name a change of rate in effect after ``last``, or one about the rate that cannot be read (its warning is then due)."""
    return any(announcement.effective > last and announcement.direction != 0 for announcement in releases.found) or any(
        unread.effective > last for unread in releases.unread
    )


def announcements_needed(published: pd.Series, end: pd.Timestamp) -> bool:
    """Whether a chart ending ``end`` could show a change the bank's series ``published`` does not have yet."""
    return not published.empty and end > published.index[-1]
