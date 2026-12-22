#!/usr/bin/env python3
"""Check the policy rates read from the central banks' announcements (batch 32); offline, in seconds.

* the two readers (``announced.read_boc_feed``, ``read_boe_feed``) against
  the feeds saved on 2026-10-28, the day the Bank of Canada raised its
  target to 2.5 % (``tools/announced_fixtures``);
* every wording read from the releases of 2020 to 2026 (Canada's first
  sentence, the Bank of England's titles), put in a made-up feed of each
  bank's form, and the ones a careful reading must refuse: two rates, a Bank
  Rate not a quarter point above the target, a rate outside 0 to 25 %, a
  decision without its summary's link, a release about the rate in another
  form;
* the join to a bank's own series (``announced.joined``): a change after
  its last day added and noted, one it has compared, a hold adding nothing,
  a change that does not follow from the rate before it refused, two on a
  day refused, an unread release warned of only while it could matter;
* the policy target through ``rates.with_announced``, with the feed read
  from the fixture: asked only when the End passes the series' last day, the
  legend's "Announced from", a feed that fails;
* a blank End (32.4), and the curves that follow the target (32.5,
  ``rates.with_followed``): Canada's prime rate 2.20 above it and the UK
  tracker, a change carried until their own series have it, asked only when
  the End passes their last day, refused where the prime no longer stands
  2.20 above, each note said once with the target drawn too;
* the drawing (``plotting.add_rate_lines``): the announced stretch a piece
  of its own with its riser, the hover read-out's "(announced)" on it alone,
  Export chart's values day by day;
* the Bank of Canada's feed as a visitor's browser read it (2026-12-09, the
  Bank's site refusing the web page's server): what is taken from a browser
  and what is not, used in place of asking the server and for that drawing
  alone, a failure and a last good copy noted for the page, and which feeds
  change a chart (``http.handed_over``, ``note_unread``).

The live check of the same feeds is ``tools/check_sources.py``.

Usage (from the project root)::

    python tools/check_announced.py

Exit code 1 if any check fails.
"""

from __future__ import annotations

import contextlib
import io
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import verify_charts  # noqa: E402,F401  (unused but first: it sets the Agg backend before pyplot is imported)

del verify_charts
import matplotlib.dates as mdates  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_agg import FigureCanvasAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

from ratesplot import announced, cli, endlabels, export, hover, http, plotting, rates  # noqa: E402
from ratesplot.console import this_thread_output_to  # noqa: E402
from ratesplot.config import POLICY_RATE_STYLE, PlotConfig  # noqa: E402
from ratesplot.axes import format_yield  # noqa: E402

FIXTURES = ROOT / "tools" / "announced_fixtures"
RESULTS: list[bool] = []
DAY = pd.Timestamp


def check(label: str, condition: bool, detail: object = "") -> None:
    RESULTS.append(bool(condition))
    shown = f"  [{detail}]" if not condition and detail != "" else ""
    print(f"{'ok  ' if condition else 'FAIL'} {label}{shown}", flush=True)


def boc_feed(*items: tuple[str, str, str]) -> bytes:
    """A feed of the Bank of Canada's form with ``(day, title, description)`` items."""
    entries = "".join(
        f'<item rdf:about="x"><title>{title}</title><description>{description}</description>'
        f'<cb:news rdf:parseType="Resource"><cb:occurrenceDate>{day}</cb:occurrenceDate></cb:news></item>'
        for day, title, description in items
    )
    return (
        '<?xml version="1.0"?><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
        'xmlns="http://purl.org/rss/1.0/" xmlns:cb="http://www.cbwiki.net/wiki/index.php/Specification_1.2/">'
        f"<channel><title>Press Releases</title></channel>{entries}</rdf:RDF>"
    ).encode("utf-8")


def boe_feed(*items: tuple[str, str, str]) -> bytes:
    """A feed of the Bank of England's form with ``(pubDate, title, link)`` items."""
    entries = "".join(
        f"<item><link>{link}</link><title>{title}</title><pubDate>{when}</pubDate></item>"
        for when, title, link in items
    )
    return f'<rss version="2.0"><channel><title>News</title>{entries}</channel></rss>'.encode("utf-8")


DECISION = "https://www.bankofengland.co.uk/monetary-policy-summary-and-minutes/2026/november-2026"


def check_saved_feeds() -> None:
    """The two feeds saved on 2026-10-28."""
    boc = announced.read_boc_feed((FIXTURES / "boc_press_releases.xml").read_bytes(), 0.25)
    read = [(a.announced, a.effective, a.rate, a.direction, a.change) for a in boc.found]
    check("Bank of Canada: four rate announcements, the 2026-10-28 rise first", read == [
        (DAY("2026-10-28"), DAY("2026-10-29"), 2.5, 1, 0.25),
        (DAY("2026-09-02"), DAY("2026-09-03"), 2.25, 0, None),
        (DAY("2026-07-15"), DAY("2026-07-16"), 2.25, 0, None),
        (DAY("2026-06-10"), DAY("2026-06-11"), 2.25, 0, None),
    ], read)
    check("Bank of Canada: the release of its 2027 schedule is not one about the rate", boc.unread == (), boc.unread)
    boe = announced.read_boe_feed((FIXTURES / "boe_news.xml").read_bytes())
    read = [(a.announced, a.effective, a.rate, a.direction) for a in boe.found]
    check("Bank of England: the September and July holds at 3.75%, in force the day announced", read == [
        (DAY("2026-09-17"), DAY("2026-09-17"), 3.75, 0), (DAY("2026-07-30"), DAY("2026-07-30"), 3.75, 0),
    ], read)
    check("Bank of England: the MPC's remit letter and the rest are not about the rate", boe.unread == (), boe.unread)


# Each Bank of Canada first sentence read from its releases, 2020 to 2025: (sentence, rate, direction, change).
BOC_SENTENCES = (
    ("The Bank of Canada today held its target for the overnight rate at 2.25%, with the Bank Rate at 2.5% and the "
     "deposit rate at 2.20%.", 2.25, 0, None),
    ("The Bank of Canada today reduced its target for the overnight rate by 25 basis points to 2.25%, with the Bank "
     "Rate at 2.5% and the deposit rate at 2.20%.", 2.25, -1, 0.25),
    ("The Bank of Canada today reduced its target for the overnight rate to 3¼%, with the Bank Rate at 3½% and the "
     "deposit rate at 3¼%.", 3.25, -1, None),
    ("The Bank of Canada today reduced its target for the overnight rate to 4¾%, with the Bank Rate at 5% and the "
     "deposit rate at 4¾%.", 4.75, -1, None),
    ("The Bank of Canada today increased its target for the overnight rate to 5%, with the Bank Rate at 5¼% and the "
     "deposit rate at 5%.", 5.0, 1, None),
    ("The Bank of Canada today increased its target for the overnight rate to ½ %, with the Bank Rate at ¾ % and the "
     "deposit rate at ½ %.", 0.5, 1, None),
    ("The Bank of Canada today held its target for the overnight rate at the effective lower bound of ¼ percent, with "
     "the Bank Rate at ½ percent and the deposit rate at ¼ percent.", 0.25, 0, None),
    ("The Bank of Canada today lowered its target for the overnight rate by 50 basis points to 1 ¼ percent.", 1.25, -1, 0.5),
)
BOC_REFUSED = (
    ("two rates", "The Bank of Canada today reduced its target for the overnight rate to 2.25% and then to 2%, with "
     "the Bank Rate at 2.5%."),
    ("a Bank Rate not a quarter point above", "The Bank of Canada today held its target for the overnight rate at "
     "2.25%, with the Bank Rate at 2.75% and the deposit rate at 2.20%."),
    ("a rate above 25 %", "The Bank of Canada today increased its target for the overnight rate to 30%."),
    ("another form", "The Bank of Canada today announced that its target for the overnight rate will be 2.5%."),
)
# Each Bank of England title read, 2021 to 2026: (title, rate, direction).
BOE_TITLES = (
    ("Bank Rate reduced to 3.75% - December 2025 Monetary Policy Summary and Minutes", 3.75, -1),
    ("Bank Rate maintained at 4% - November 2025 Monetary Policy Summary and Minutes", 4.0, 0),
    ("Bank rate maintained at 3.75% - September 2026 Monetary Policy Summary and Minutes", 3.75, 0),
    ("Bank Rate increased to 5.25% - August 2023", 5.25, 1),
    ("Bank Rate increased to 0.25% - December 2021", 0.25, 1),
)


def check_wordings() -> None:
    """Every wording read from the releases, and the ones refused."""
    for sentence, rate, direction, change in BOC_SENTENCES:
        read = announced.read_boc_feed(boc_feed(("2026-12-09", "Bank of Canada maintains policy rate", sentence)), 0.25)
        got = [(a.rate, a.direction, a.change, a.effective) for a in read.found]
        check(f"Canada: {sentence[33:90]}…", got == [(rate, direction, change, DAY("2026-12-10"))] and not read.unread, got)
    for why, sentence in BOC_REFUSED:
        read = announced.read_boc_feed(boc_feed(("2026-12-09", "Bank of Canada raises policy rate", sentence)), 0.25)
        check(f"Canada refuses {why}, as a release it could not read", not read.found and len(read.unread) == 1, read)
    unrelated = announced.read_boc_feed(boc_feed(("2026-12-09", "Bank of Canada unveils new $20 note", "A note.")), 0.25)
    check("Canada: a release not about the rate is passed over", unrelated.found == () and unrelated.unread == ())
    for title, rate, direction in BOE_TITLES:
        read = announced.read_boe_feed(boe_feed(("Thu, 05 Nov 2026 12:00:00 Z", title, DECISION)))
        got = [(a.rate, a.direction, a.effective) for a in read.found]
        check(f"UK: {title[:45]}", got == [(rate, direction, DAY("2026-11-05"))] and not read.unread, got)
    late = announced.read_boe_feed(boe_feed(("Thu, 05 Nov 2026 23:30:00 -0500", BOE_TITLES[0][0], DECISION)))
    check("UK: dated by London's day (23:30 in New York is the next day there)",
          [a.announced for a in late.found] == [DAY("2026-11-06")], late)
    for why, title, link in (
        ("a decision without its summary's link", "Bank Rate reduced to 3.5% - November 2026", "https://x/news/1"),
        ("a summary in another form", "Monetary Policy Summary, November 2026", DECISION),
        ("a rate above 25 %", "Bank Rate increased to 26% - November 2026", DECISION),
    ):
        read = announced.read_boe_feed(boe_feed(("Thu, 05 Nov 2026 12:00:00 Z", title, link)))
        check(f"UK refuses {why}", not read.found and len(read.unread) == 1, read)


def releases(*found: tuple[str, str, float, int, float | None], unread: tuple[tuple[str, str], ...] = ()) -> announced.Releases:
    """A bank's releases: ``(announced, effective, rate, direction, change)`` read, ``(announced, effective)`` unread."""
    return announced.Releases(
        "the Bank of Canada",
        tuple(announced.Announcement(DAY(a), DAY(e), rate, direction, change, "words") for a, e, rate, direction, change in found),
        tuple(announced.Unread(DAY(a), DAY(e), "words") for a, e in unread),
    )


def series(*pairs: tuple[str, float]) -> pd.Series:
    return pd.Series([value for _day, value in pairs], index=pd.DatetimeIndex([day for day, _value in pairs]))


def join(published: pd.Series, found: announced.Releases, end: str = "2026-11-01") -> tuple[pd.Series, pd.Timestamp | None, list[str]]:
    said: list[str] = []
    values, first = announced.joined(published, found, "the series", DAY(end), said.append)
    return values, first, said


def check_joined() -> None:
    """The join to the bank's own series."""
    valet = series(("2025-10-30", 2.25), ("2026-10-27", 2.25))
    rise = ("2026-10-28", "2026-10-29", 2.5, 1, 0.25)
    values, first, said = join(valet, releases(rise))
    check("a change after the series' last day is added from the day it takes effect",
          first == DAY("2026-10-29") and values.iloc[-1] == 2.5 and values.index[-1] == DAY("2026-10-29"), values)
    check("… and noted as not yet in the series", len(said) == 1 and said[0].startswith("  Note: 2.50% from 2026-10-29")
          and "not yet in the series" in said[0], said)
    _values, first, said = join(valet, releases(rise), end="2026-10-28")
    check("… with an End before it: added (not drawn), the note saying it takes effect after the chart ends",
          first == DAY("2026-10-29") and "takes effect after the chart ends; not drawn" in said[0], said)
    published = series(("2026-10-27", 2.25), ("2026-10-29", 2.5))
    values, first, said = join(published, releases(rise))
    check("once the series has the day: nothing added, nothing said", first is None and values.equals(published) and not said, said)
    values, first, said = join(series(("2026-10-27", 2.25), ("2026-10-29", 2.25)), releases(rise))
    check("the series differing from the announcement: a warning, the series kept",
          first is None and len(said) == 1 and "but the series has 2.25% on 2026-10-29" in said[0], said)
    weekend = series(("2026-10-29", 2.25), ("2026-11-02", 2.5))
    _values, _first, said = join(weekend, releases(("2026-10-30", "2026-10-31", 2.5, 1, 0.25)))
    check("compared on the series' first day from the announced one (a Saturday's change, the Monday's value)", not said, said)
    _values, first, said = join(valet, releases(("2026-10-28", "2026-10-29", 2.25, 0, None)))
    check("a hold after the series' last day adds nothing and says nothing", first is None and not said, said)
    for why, found in (
        ("a rise to a rate below the one in force", ("2026-10-28", "2026-10-29", 2.0, 1, None)),
        ("a hold at another rate", ("2026-10-28", "2026-10-29", 2.5, 0, None)),
        ("a size the change does not have", ("2026-10-28", "2026-10-29", 2.5, 1, 0.5)),
    ):
        _values, first, said = join(valet, releases(found))
        check(f"refused, with a warning: {why}", first is None and len(said) == 1 and "does not follow from 2.25%" in said[0], said)
    values, first, said = join(valet, releases(rise, ("2026-12-09", "2026-12-10", 2.75, 1, 0.25)))
    check("two changes in turn: the second follows from the first", first == DAY("2026-10-29")
          and list(values.iloc[-2:]) == [2.5, 2.75] and len(said) == 2, said)
    _values, first, said = join(valet, releases(rise, ("2026-10-28", "2026-10-29", 2.75, 1, 0.5)))
    check("two rates announced on one day: neither added, a warning", first is None and len(said) == 1
          and "announced 2 policy rates on 2026-10-28 (2.50%, 2.75%)" in said[0], said)
    _values, first, said = join(valet, releases(unread=(("2026-10-28", "2026-10-29"),)))
    check("an unread release the series does not yet cover: a warning", first is None and len(said) == 1
          and "cannot be read with certainty" in said[0], said)
    _values, first, said = join(valet, releases(unread=(("2026-09-02", "2026-09-03"),)))
    check("an unread release the series covers: nothing said", first is None and not said, said)


class _Feed:
    """``canadian_get`` (or ``uk_get``) replaced: the saved feed for its address (or ``body``), counted."""

    def __init__(self, fail: bool = False, body: bytes | None = None, url: str = announced.BOC_PRESS_RELEASES_FEED) -> None:
        self.asked: list[str] = []
        self.fail = fail
        self.body = body if body is not None else (FIXTURES / "boc_press_releases.xml").read_bytes()
        self.url = url

    def __call__(self, url: str, params: dict | None = None, **_kwargs: object) -> object:
        self.asked.append(url)
        if self.fail:
            raise ConnectionError("refused")
        assert url == self.url, url
        return type("Response", (), {"content": self.body})()


def target_curve() -> rates.RateCurve:
    values = series(("2025-10-30", 2.25), ("2026-10-27", 2.25))
    return rates.RateCurve("policy", "Target for the Overnight Rate", values, POLICY_RATE_STYLE, title="Policy Rate",
                           holds=rates.holding(values, rates.HELD))


class _Published:
    """``rates._ANNOUNCING[nation].published`` replaced for a block: ``values`` (or a failure), each call counted."""

    def __init__(self, nation: str, values: pd.Series | None) -> None:
        self.nation, self.values, self.asked = nation, values, 0
        self.real = rates._ANNOUNCING[nation]

    def __call__(self) -> pd.Series:
        self.asked += 1
        if self.values is None:
            raise ConnectionError("refused")
        return self.values

    def __enter__(self) -> _Published:
        rates._ANNOUNCING[self.nation] = self.real._replace(published=self)
        return self

    def __exit__(self, *_exc: object) -> None:
        rates._ANNOUNCING[self.nation] = self.real


def check_with_announced() -> None:
    """The policy target through ``rates.with_announced``, the feed read from the fixture."""
    real = announced.canadian_get
    try:
        feed = announced.canadian_get = _Feed()
        curve = rates.with_announced("cdn", target_curve(), DAY("2026-10-27"))
        check("an End on the series' last day asks nothing", not feed.asked and curve.announced is None, feed.asked)
        curve = rates.with_announced("de", target_curve(), DAY("2026-11-01"))
        check("a nation without announcements read asks nothing", not feed.asked and curve.announced is None, feed.asked)
        curve = rates.with_announced("cdn", target_curve(), DAY("2026-11-01"))
        check("an End past it asks the feed once", feed.asked == [announced.BOC_PRESS_RELEASES_FEED], feed.asked)
        check("… and the change is held from 2026-10-29", curve.announced == DAY("2026-10-29")
              and curve.values.iloc[-1] == 2.5 and list(curve.holds.iloc[-2:]) == [rates.HELD] * 2, curve.values.tail(2))
        late = PlotConfig(start=DAY("2026-06-01"), end=DAY("2026-11-01"))
        early = PlotConfig(start=DAY("2026-06-01"), end=DAY("2026-10-28"))
        check("the legend names it from its day", rates.legend_label(curve, late)
              == "Target for the Overnight Rate, Announced from 2026-10-29", rates.legend_label(curve, late))
        check("… and not on a chart ending before it", rates.legend_label(curve, early) == "Target for the Overnight Rate",
              rates.legend_label(curve, early))
        announced.canadian_get = _Feed(fail=True)
        curve = rates.with_announced("cdn", target_curve(), DAY("2026-11-01"))
        check("a feed that fails leaves the series alone", curve.announced is None and curve.values.iloc[-1] == 2.25)
    finally:
        announced.canadian_get = real


def check_blank_end() -> None:
    """A blank End (batch 32.4): today, or the last day a policy target drawn holds."""
    today = DAY("2026-10-28")  # the day the feed was saved: the change takes effect the day after

    def parsed(*tokens: str) -> PlotConfig:
        config = cli.parse_args(["--no-gui", *tokens])
        return replace(config, end=today) if config.end_blank else config

    real_get, real_fed, real_targets = announced.canadian_get, announced.fed_get, dict(rates._POLICY_TARGETS)
    # Canada's target read for a blank End is its last part alone (32.5): the series replaced is that. The U.S.' too
    # since 32.7, its upper limit, with a Federal Reserve feed naming no decision.
    published = _Published("cdn", target_curve().values)
    us_published = _Published("us", target_curve().values)
    try:
        feed = announced.canadian_get = _Feed()
        announced.fed_get = _Feed(body=fed_feed(), url=announced.FED_MONETARY_FEED)
        rates._POLICY_TARGETS.update(cdn=target_curve, us=target_curve)
        published.__enter__()
        us_published.__enter__()
        check("no End given: end_blank; one given: not", parsed("-c").end_blank and not parsed("-c", "--e:2026-10-01").end_blank)
        check("a PlotConfig built directly keeps its End", not PlotConfig().end_blank)
        resolved = plotting.resolve_end(parsed("-c", "--policy"))
        check("blank, Canada's target drawn: the End is the announced day, 2026-10-29",
              resolved.end == DAY("2026-10-29") and feed.asked == [announced.BOC_PRESS_RELEASES_FEED], (resolved.end, feed.asked))
        feed.asked.clear()
        given = parsed("-c", "--policy", "--e:2026-10-28")
        check("an End given: kept, nothing asked", plotting.resolve_end(given).end == DAY("2026-10-28") and not feed.asked,
              feed.asked)
        check("no policy rate drawn: today, nothing asked",
              plotting.resolve_end(parsed("-c", "--yield")).end == today and not feed.asked, feed.asked)
        check("Canada's market rate alone, not its target: today, nothing asked",
              plotting.resolve_end(parsed("-c", "--policy:market")).end == today and not feed.asked, feed.asked)
        check("the U.S. alone: its target holds nothing after today, and Canada's feed is not asked",
              plotting.resolve_end(parsed("-u", "--policy")).end == today and not feed.asked, feed.asked)
        both = plotting.resolve_end(parsed("-c", "-u", "--policy"))
        check("Canada and the U.S. shown: one End for both, 2026-10-29", both.end == DAY("2026-10-29")
              and both.for_nation("us").end == both.for_nation("cdn").end == DAY("2026-10-29"), both.end)
        check("resolve_start finds the End first, a Start given", plotting.resolve_start(
              parsed("-c", "--policy", "-s:2026-06-01")).end == DAY("2026-10-29"))
        feed.asked.clear()
        published.asked = 0
        prime = plotting.resolve_end(parsed("-c", "--mortgages:prime"))
        check("Canada's prime rate alone, which follows the target (32.5): 2026-10-29, the target's last part read",
              prime.end == DAY("2026-10-29") and published.asked == 1 and len(feed.asked) == 1, (prime.end, published.asked))
        feed.asked.clear()
        check("Canada's 5-year mortgage alone: today, nothing asked",
              plotting.resolve_end(parsed("-c", "--mortgages:5")).end == today and not feed.asked, feed.asked)
        check("the U.S. prime rate alone, which follows nothing read: today, nothing asked",
              plotting.resolve_end(parsed("-u", "--mortgages:prime")).end == today and not feed.asked, feed.asked)
        announced.canadian_get = _Feed(fail=True)
        check("the feed failing: today", plotting.resolve_end(parsed("-c", "--policy")).end == today)
    finally:
        announced.canadian_get, announced.fed_get = real_get, real_fed
        rates._POLICY_TARGETS.clear()
        rates._POLICY_TARGETS.update(real_targets)
        us_published.__exit__()
        published.__exit__()


def prime_curve(*pairs: tuple[str, float], margin: float = 0.0) -> rates.RateCurve:
    """Canada's prime rate as ``rates.mortgage_rate`` returns it, its values ``pairs`` plus ``margin``."""
    values = series(*pairs) + margin
    return rates.RateCurve("mortgage_prime", rates._mortgage_label("prime", "cdn", margin), values,
                           rates._mortgage_style("prime"), title="Mortgage Rates", holds=rates.holding(values, rates.HELD))


def follow(nation: str, term: str, curve: rates.RateCurve, margin: float = 0.0, end: str = "2026-11-01",
           target_drawn: bool = False) -> tuple[rates.RateCurve, list[str]]:
    """``rates.with_followed``, and what it said."""
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        followed = rates.with_followed(nation, term, curve, margin, DAY(end), target_drawn)
    return followed, said.getvalue().splitlines()


PRIME = (("2026-10-14", 4.45), ("2026-10-21", 4.45))
PRIME_NOTE = ("  Note: Prime Rate (chartered banks): 4.70% from 2026-10-29, the policy target's change carried to it; "
              "not yet in Valet's V80691311.")


def check_followed() -> None:
    """The curves that follow the policy target (32.5): Canada's prime rate and the UK tracker."""
    real_cdn, real_uk = announced.canadian_get, announced.uk_get
    try:
        feed = announced.canadian_get = _Feed()
        with _Published("cdn", target_curve().values) as published:
            curve, said = follow("cdn", "prime", prime_curve(*PRIME))
            check("Canada's prime: the target's change carried, 2.20 above it, from 2026-10-29",
                  curve.announced == DAY("2026-10-29") and curve.values.index[-1] == DAY("2026-10-29")
                  and abs(curve.values.iloc[-1] - 4.70) < 1e-9 and curve.holds.iloc[-1] == rates.HELD, curve.values.tail(2))
            check("… the bank's note and the prime's, the target not drawn", len(said) == 2
                  and said[0].startswith("  Note: 2.50% from 2026-10-29, as the Bank of Canada") and said[1] == PRIME_NOTE, said)
            late = PlotConfig(start=DAY("2026-06-01"), end=DAY("2026-11-01"))
            check("… named in the legend as announced", rates.legend_label(curve, late)
                  == "Prime Rate (chartered banks), Announced from 2026-10-29", rates.legend_label(curve, late))
            _curve, said = follow("cdn", "prime", prime_curve(*PRIME), target_drawn=True)
            check("… the target drawn too: only the prime's note (the bank's is the target's)", said == [PRIME_NOTE], said)
            curve, said = follow("cdn", "prime", prime_curve(*PRIME, margin=0.5), margin=0.5)
            check("… with a margin of 0.50: 5.20%, the margin kept", abs(curve.values.iloc[-1] - 5.20) < 1e-9
                  and said[-1].startswith("  Note: Prime Rate + 0.50 (chartered banks): 5.20% from 2026-10-29"), said)
            curve, said = follow("cdn", "prime", prime_curve(*PRIME), end="2026-10-28")
            check("… an End before the change: added, the note saying it takes effect after the chart ends",
                  curve.announced == DAY("2026-10-29") and said[-1].endswith("takes effect after the chart ends; not drawn."), said)
            feed.asked.clear()
            published.asked = 0
            original = prime_curve(*PRIME)
            curve, said = follow("cdn", "prime", original, end="2026-10-21")
            check("an End on the prime's last day: nothing asked, nothing said", curve is original and not said
                  and published.asked == 0 and not feed.asked, (published.asked, feed.asked))
            curve, said = follow("cdn", "prime", original, end="2026-10-25")
            check("an End before the target's last day: the target's series asked, not the feed; no change, nothing said",
                  curve is original and not said and published.asked == 1 and not feed.asked, (published.asked, feed.asked))
            for nation, term in (("us", "prime"), ("cdn", "5")):
                curve, said = follow(nation, term, original)
                check(f"{nation}'s {term}, which follows nothing read: as it is, nothing asked",
                      curve is original and not said and published.asked == 1, said)
            stray = prime_curve(("2026-10-21", 4.40))
            curve, said = follow("cdn", "prime", stray)
            check("a prime not 2.20 above the target on its last day: a warning, nothing carried", curve is stray
                  and said[-1].startswith("  Warning: Prime Rate (chartered banks) stood 2.15 above the policy target on "
                                          "2026-10-21, not 2.20"), said)
        with _Published("cdn", series(("2026-10-27", 2.25), ("2026-10-29", 2.5))):
            curve, said = follow("cdn", "prime", prime_curve(("2026-10-28", 4.45)))
            check("the target's series has the change, the prime's not yet: carried, said once",
                  curve.announced == DAY("2026-10-29") and said == [PRIME_NOTE], said)
        with _Published("cdn", series(("2026-10-27", 2.25), ("2026-10-29", 2.5), ("2026-11-04", 2.5))):
            caught_up = prime_curve(("2026-10-28", 4.45), ("2026-11-04", 4.70))
            curve, said = follow("cdn", "prime", caught_up, end="2026-11-05")
            check("the prime's series has it: as it is, nothing said", curve is caught_up and not said, said)
        with _Published("cdn", None):
            original = prime_curve(*PRIME)
            curve, said = follow("cdn", "prime", original)
            check("the target's series failing: a warning, the prime alone", curve is original and len(said) == 1
                  and said[0].startswith("  Warning: Valet's CBC20210 unavailable (refused)"), said)
        announced.canadian_get = _Feed(fail=True)
        with _Published("cdn", target_curve().values):
            curve, said = follow("cdn", "prime", original)
            check("the feed failing, the target not drawn: its warning, nothing carried", curve is original
                  and len(said) == 1 and said[0].startswith("  Warning: Bank of Canada press releases unavailable"), said)
        cut = boe_feed(("Thu, 05 Nov 2026 12:00:00 Z", "Bank Rate reduced to 3.5% - November 2026 Monetary Policy Summary "
                        "and Minutes", DECISION))
        announced.uk_get = _Feed(body=cut, url=announced.BOE_NEWS_FEED)
        bank_rate = series(("2025-12-18", 3.75), ("2026-11-04", 3.75))
        with _Published("uk", bank_rate):
            values = bank_rate + 1.75
            tracker = rates.RateCurve("mortgage_tracker", rates._mortgage_label("tracker", "uk", 1.75), values,
                                      rates._mortgage_style("tracker"), title="Mortgage Rates",
                                      holds=rates.holding(values, rates.HELD))
            curve, said = follow("uk", "tracker", tracker, margin=1.75, end="2026-11-05")
            check("the UK tracker: Bank Rate's cut carried the day it is announced, its margin kept",
                  curve.announced == DAY("2026-11-05") and abs(curve.values.iloc[-1] - 5.25) < 1e-9
                  and rates.legend_label(curve, PlotConfig(start=DAY("2026-06-01"), end=DAY("2026-11-05")))
                  == "Tracker Mortgage (Bank Rate + 1.75), Announced from 2026-11-05", curve.values.tail(2))
            check("… said: the bank's note, then the tracker's", len(said) == 2 and said[1] == (
                "  Note: Tracker Mortgage (Bank Rate + 1.75): 5.25% from 2026-11-05, the policy target's change carried "
                "to it; not yet in the Bank of England's IUDBEDR."), said)
    finally:
        announced.canadian_get, announced.uk_get = real_cdn, real_uk


def check_rate_curves() -> None:
    """``rates.rate_curves``: the target and the prime drawn together, each change said once."""
    real_get, real_mortgage, real_targets = announced.canadian_get, rates.mortgage_rate, dict(rates._POLICY_TARGETS)
    try:
        announced.canadian_get = _Feed()
        rates.mortgage_rate = lambda term, country=None, margin=0.0: prime_curve(*PRIME, margin=margin)
        rates._POLICY_TARGETS["cdn"] = target_curve
        with _Published("cdn", target_curve().values):
            for tokens, notes in ((("--policy", "--mortgages:prime"), 2), (("--mortgages:prime",), 2)):
                config = replace(cli.parse_args(["--no-gui", "-c", *tokens]).for_nation("cdn"), end=DAY("2026-11-01"))
                said = io.StringIO()
                with contextlib.redirect_stdout(said):
                    curves = rates.rate_curves("cdn", pd.DataFrame(), config)
                lines = [line for line in said.getvalue().splitlines() if "Note:" in line]
                check(f"{' '.join(tokens)}: every curve announced from 2026-10-29, each note said once",
                      [curve.announced for curve in curves] == [DAY("2026-10-29")] * len(curves) and len(lines) == notes
                      and sum(PRIME_NOTE == line for line in lines) == 1, lines)
    finally:
        announced.canadian_get, rates.mortgage_rate = real_get, real_mortgage
        rates._POLICY_TARGETS.clear()
        rates._POLICY_TARGETS.update(real_targets)


def check_drawing() -> None:
    """The drawing: its pieces, the read-out and Export chart."""
    real = announced.canadian_get
    try:
        announced.canadian_get = _Feed()
        curve = rates.with_announced("cdn", target_curve(), DAY("2026-11-01"))
    finally:
        announced.canadian_get = real
    config = PlotConfig(start=DAY("2026-10-01"), end=DAY("2026-11-01"))
    figure = Figure(figsize=(8, 4), dpi=100)
    FigureCanvasAgg(figure)
    ax = figure.add_subplot()
    ax.set_xlim(mdates.date2num(config.start), mdates.date2num(config.end))
    ax.set_ylim(2.0, 2.75)
    plotting.add_rate_lines(ax, [curve], config)
    lines = ax.get_lines()
    pieces = [(list(line.get_xdata()), list(line.get_ydata()), line.get_label()) for line in lines]
    joint = DAY("2026-10-29")
    check("two pieces: to the change, then from it with its riser", len(lines) == 2
          and pieces[0][0][-1] == joint and pieces[0][1][-1] == 2.25
          and pieces[1][0][:2] == [joint, joint] and pieces[1][1][:3] == [2.25, 2.5, 2.5]
          and pieces[1][0][-1] == config.end, pieces)
    check("one legend entry, in one colour", [label for *_xy, label in pieces][1] == "_nolegend_"
          and lines[0].get_color() == lines[1].get_color(), pieces)
    figure.canvas.draw()
    chart = hover.chart_lines(figure)

    def read(day: str, value: float) -> tuple[str, ...] | None:
        x, y = ax.transData.transform((mdates.date2num(DAY(day)), value))
        found = chart.reading(x, figure.bbox.height - y, hover.REACH_PX)
        return found.lines if found is not None else None

    # Carried to the window's start, the value is dated by it (rates.held_steps).
    check("the read-out on 2026-10-15: the series' value", read("2026-10-15", 2.25)
          == ("Target for the Overnight Rate, Announced from 2026-10-29", "2.25%  2026-10-15 (observed 2026-10-01)"),
          read("2026-10-15", 2.25))
    on = read("2026-10-31", 2.5)
    check("… on 2026-10-31: announced", on is not None and on[1].startswith("2.50% (announced)  2026-10-3"), on)
    near_end = read("2026-11-01", 2.5)
    check("… to the chart's end", near_end is not None and "(announced)" in near_end[1], near_end)
    data = export.chart_data(figure, config, "cdn")
    by_day = dict(zip(data.dates, (row[0] for row in data.values)))
    # A row for each day a piece has a point: the series' last, the change, the end.
    check("Export chart: 2.25% to 2026-10-27, 2.50% from 2026-10-29 to the end", list(by_day.items())[1:] == [
        (DAY("2026-10-27"), 2.25), (joint, 2.5), (config.end, 2.5)], by_day)

    # The end label (-l) on a chart ending the day the change takes effect
    # (Terry, 2026-10-29: it stood at the riser's foot and read 2.25): both
    # pieces end that day, and the label is the announced piece's.
    try:
        announced.canadian_get = _Feed()
        curve = rates.with_announced("cdn", target_curve(), joint)
    finally:
        announced.canadian_get = real
    config = PlotConfig(start=DAY("2026-10-01"), end=joint, end_labels=True)
    figure = Figure(figsize=(8, 4), dpi=100)
    FigureCanvasAgg(figure)
    ax = figure.add_subplot()
    ax.set_xlim(mdates.date2num(config.start), mdates.date2num(config.end))
    ax.set_ylim(2.0, 2.75)
    drawn = plotting.add_rate_lines(ax, [curve], config)
    lines = ax.get_lines()
    check("ending the day it takes effect: both pieces end on it, the announced piece its riser alone",
          len(lines) == 2 and list(lines[0].get_xdata())[-1] == joint and list(lines[1].get_xdata()) == [joint, joint]
          and list(lines[1].get_ydata()) == [2.25, 2.5], [(list(line.get_xdata()), list(line.get_ydata())) for line in lines])
    first = drawn[0][0]
    check("the legend's line gives its last piece for the end label", plotting.last_piece(first) is lines[1])
    endlabels.add_end_labels(ax, [(plotting.last_piece(first), format_yield)], config)
    figure.canvas.draw()
    texts = [(text.get_text(), round(float(ax.transData.inverted().transform(text.get_window_extent().get_points().mean(axis=0))[1]), 3))
             for text in ax.texts]
    check("its end label reads 2.50%, at the riser's top", [text for text, _y in texts] == ["2.50%"]
          and all(abs(y - 2.5) < 0.03 for _text, y in texts), texts)


def check_browser_feed() -> None:
    """The Bank of Canada's feed read by the visitor's browser, the server refused it (2026-12-09)."""
    feed, body, end = announced.BOC_PRESS_RELEASES_FEED, (FIXTURES / "boc_press_releases.xml").read_bytes(), DAY("2026-11-01")
    text = body.decode("utf-8")
    check("a browser's text is taken as the feed, its bytes as fetched", announced.browser_feed(text) == body)
    refused = {"nothing": "", "blanks": "  \n", "no text": None, "a number": 5, "too long": "x" * (announced.BROWSER_FEED_MOST_CHARACTERS + 1),
               "a document type": '<?xml version="1.0"?><!DOCTYPE a [<!ENTITY b "c">]><a>&b;</a>', "an entity": "<a><!entity b></a>"}
    for why, sent in refused.items():
        check(f"… refused: {why}", announced.browser_feed(sent) is None)
    check("only the Bank of Canada's feed is one a browser may read", announced.OPEN_TO_BROWSERS == {feed})
    real = announced.canadian_get
    try:
        asked = announced.canadian_get = _Feed(fail=True)
        lines: list[str] = []
        with this_thread_output_to(lines.append), http.drawing_downloads() as drawing:
            curve = rates.with_announced("cdn", target_curve(), end)
        check("the server refused, nothing handed over: the series alone, its bank's feed and the series' last day noted",
              curve.announced is None and drawing.unread == {feed: DAY("2026-10-27")}, drawing.unread)
        check("… and the log's warning as before", any("Bank of Canada press releases unavailable (refused)" in line for line in lines), lines)
        asked.asked.clear()
        lines.clear()
        handed = {feed: http.HandedOver(body, 1_781_000_000.0)}
        with this_thread_output_to(lines.append), http.drawing_downloads(handed) as drawing:
            with this_thread_output_to(None):  # as the blank End's and the automatic start's trial passes read it
                rates.with_announced("cdn", target_curve(), end)
            curve, _same = http.in_parallel([lambda: rates.with_announced("cdn", target_curve(), end)] * 2)
        check("handed over: the change drawn, the server not asked, nothing noted",
              curve.announced == DAY("2026-10-29") and not asked.asked and not drawing.unread, (asked.asked, drawing.unread))
        said = [line for line in lines if "read by this browser" in line]
        check("… said once in the log, though first read silently, with the time the browser read it",
              said == ["2026-06-09 10:13:20 -> Bank of Canada press releases, read by this browser\n"], lines)
        with this_thread_output_to(lambda _text: None), http.drawing_downloads() as drawing:
            curve = rates.with_announced("cdn", target_curve(), end)
        check("the next drawing, another visitor's: not used", curve.announced is None and asked.asked == [feed], asked.asked)

        def copied(url: str, *_args: object, **_kwargs: object) -> object:
            http._log_state.drawing.failed[("canadian", url, ())] = ConnectionError("refused")  # as ``_cached`` leaves it
            return type("Response", (), {"content": body})()

        announced.canadian_get = copied
        with this_thread_output_to(lambda _text: None), http.drawing_downloads() as drawing:
            curve = rates.with_announced("cdn", target_curve(), end)
        check("refused but a last good copy read: drawn from it, and noted all the same",
              curve.announced == DAY("2026-10-29") and drawing.unread == {feed: DAY("2026-10-27")}, drawing.unread)
    finally:
        announced.canadian_get = real
    changes = rates.announces_a_change
    check("a rise after the series' last day changes the chart; one it has does not",
          changes(feed, body, DAY("2026-10-27")) and not changes(feed, body, DAY("2026-10-29")))
    held = boc_feed(("2026-12-09", "Bank of Canada maintains policy rate", BOC_SENTENCES[0][0]))
    check("a hold does not", not changes(feed, held, DAY("2026-12-08")))
    unread = boc_feed(("2026-12-09", "Bank of Canada raises policy rate", BOC_REFUSED[-1][1]))
    check("a release about the rate that cannot be read does, for its warning", changes(feed, unread, DAY("2026-12-08")))
    for why, wrong in (("a web page", b"<html><body>Sorry"), ("XML with no release in it", b"<a><b/></a>")):
        try:
            changes(feed, wrong, DAY("2026-12-08"))
        except Exception:
            check(f"{why} is not the feed", True)
        else:
            check(f"{why} is not the feed", False)
    check("whose they are, and what the log calls them", rates.announcing_bank(feed) == "the Bank of Canada"
          and rates.announcements_called(announced.BOE_NEWS_FEED) == "Bank of England news")


# The Federal Reserve (32.7, decision 213).
FED_PAGE = "https://www.federalreserve.gov/newsevents/pressreleases/monetary{}.htm"


def fed_feed(*items: tuple[str, str, str]) -> bytes:
    """A feed of the Federal Reserve's form with ``(pubDate, title, link)`` items."""
    entries = "".join(
        f"<item><title>{title}</title><link><![CDATA[{link}]]></link><pubDate><![CDATA[{when}]]></pubDate></item>"
        for when, title, link in items
    )
    return f'<?xml version="1.0" encoding="utf-8" ?><rss version="2.0"><channel><title>FRB</title>{entries}</channel></rss>'.encode("utf-8")


def fed_page(*sentences: str) -> bytes:
    """A statement or note of the Federal Reserve's form: ``sentences`` in a page's paragraphs, among its scripts."""
    body = "".join(f"<p>{sentence}</p>" for sentence in sentences)
    return (f'<!DOCTYPE html><html><head><title>Federal Reserve Board</title><script>var a = "the Committee decided to";'
            f"</script></head><body><div id=\"article\">{body}</div></body></html>").encode("utf-8")


def fed_note(day: str, low: str, high: str) -> bytes:
    return fed_page(f"Effective {day}, the Federal Open Market Committee directs the Desk to: Undertake open market operations "
                    f"as necessary to maintain the federal funds rate in a target range of {low} to {high} percent. Conduct "
                    "standing overnight repurchase agreement operations at a rate of 4.25 percent.")


class _Pages:
    """``announced.fed_get`` replaced: the page saved for each address (bytes, or an exception raised), each asked counted."""

    def __init__(self, pages: dict[str, bytes | Exception]) -> None:
        self.pages, self.asked = pages, []

    def __call__(self, url: str, *, page: bool = False, **_kwargs: object) -> object:
        self.asked.append((url, page))
        found = self.pages[url]
        if isinstance(found, Exception):
            raise found
        return type("Response", (), {"content": found})()


def saved_fed_pages() -> dict[str, bytes | Exception]:
    """The Federal Reserve's feed, statement and note as saved on 2026-12-11."""
    return {
        announced.FED_MONETARY_FEED: (FIXTURES / "fed_press_monetary.xml").read_bytes(),
        FED_PAGE.format("20261209a"): (FIXTURES / "fed_monetary20261209a.htm").read_bytes(),
        FED_PAGE.format("20261209a1"): (FIXTURES / "fed_monetary20261209a1.htm").read_bytes(),
        FED_PAGE.format("20261028a"): (FIXTURES / "fed_monetary20261028a.htm").read_bytes(),
    }


# Each decision read from a statement, 2020 to 2026: (its sentence, the note's range, lower, upper, direction, size).
FED_SENTENCES = (
    ("The Committee decided to raise the target range for the federal funds rate by 1/4 percentage point to 4 to 4-1/4 "
     "percent, in support of the Federal Reserve's dual mandate.", ("4", "4-1/4"), 4.0, 4.25, 1, 0.25),
    ("The Committee decided to maintain the target range for the federal funds rate at 3-3/4 to 4 percent, in support "
     "of the Federal Reserve's dual mandate.", ("3-3/4", "4"), 3.75, 4.0, 0, None),
    ("In support of its goals and in light of the shift in the balance of risks, the Committee decided to lower the "
     "target range for the federal funds rate by 1/4 percentage point to 4 to 4‑1/4 percent.", ("4", "4‑1/4"), 4.0, 4.25, -1, 0.25),
    ("In light of the progress on inflation and the balance of risks, the Committee decided to lower the target range "
     "for the federal funds rate by 1/2 percentage point to 4‑3/4 to 5 percent.", ("4‑3/4", "5"), 4.75, 5.0, -1, 0.5),
    ("In support of these goals, the Committee decided to raise the target range for the federal funds rate to 3-3/4 "
     "to 4 percent.", ("3-3/4", "4"), 3.75, 4.0, 1, None),
    ("In light of these developments, the Committee decided to lower the target range for the federal funds rate to 0 "
     "to 1/4 percent.", ("0", "1/4"), 0.0, 0.25, -1, None),
)
FED_DISSENT = ("Voting against this action were Beth M. Hammack, who preferred to raise the target range for the federal "
               "funds rate by 1/4 percentage point at this meeting.")


def check_fed_reading() -> None:
    """The Federal Reserve's feed, statements and notes (32.7)."""
    decisions = announced.read_fed_feed((FIXTURES / "fed_press_monetary.xml").read_bytes())
    check("the saved feed: four statements, 2026-12-09 first, nothing unread",
          [day for day, _link in decisions.statements] == [DAY("2026-12-09"), DAY("2026-10-28"), DAY("2026-09-16"), DAY("2026-07-29")]
          and decisions.statements[0][1] == FED_PAGE.format("20261209a") and decisions.unread == (), decisions)
    pages = saved_fed_pages()
    read = announced.read_fed_decision(DAY("2026-12-09"), pages[FED_PAGE.format("20261209a")], pages[FED_PAGE.format("20261209a1")])
    check("the saved statement and note of 2026-12-09: 4.00% to 4.25% from 2026-12-10, raised by a quarter point",
          isinstance(read, announced.Announcement) and (read.lower, read.rate, read.effective, read.direction, read.change)
          == (4.0, 4.25, DAY("2026-12-10"), 1, 0.25), read)
    note = fed_note("October 29, 2026", "3-3/4", "4")
    read = announced.read_fed_decision(DAY("2026-10-28"), pages[FED_PAGE.format("20261028a")], note)
    check("the saved statement of 2026-10-28, its dissenters' wish to raise not read: a hold at 3.75% to 4.00%",
          isinstance(read, announced.Announcement) and (read.lower, read.rate, read.direction) == (3.75, 4.0, 0), read)
    day = DAY("2026-12-09")
    for sentence, (low, high), lower, upper, direction, size in FED_SENTENCES:
        read = announced.read_fed_decision(day, fed_page(sentence, FED_DISSENT), fed_note("December 10, 2026", low, high))
        check(f"read: {sentence[sentence.index('decided'):][:70]}…", isinstance(read, announced.Announcement)
              and (read.lower, read.rate, read.direction, read.change) == (lower, upper, direction, size), read)
    good, note = FED_SENTENCES[0][0], fed_note("December 10, 2026", "4", "4-1/4")
    refused = {
        "a dissent alone": (fed_page(FED_DISSENT), note),
        "two decisions": (fed_page(good, good), note),
        "no note": (fed_page(good), fed_page("Nothing here.")),
        "the note's range another": (fed_page(good), fed_note("December 10, 2026", "4-1/4", "4-1/2")),
        "a range half a point wide": (fed_page(good.replace("to 4 to 4-1/4", "to 4 to 4-1/2")), fed_note("December 10, 2026", "4", "4-1/2")),
        "in effect the day announced": (fed_page(good), fed_note("December 9, 2026", "4", "4-1/4")),
        "in effect ten days later": (fed_page(good), fed_note("December 19, 2026", "4", "4-1/4")),
        "a day that is no date": (fed_page(good), fed_note("Decembre 10, 2026", "4", "4-1/4")),
        "above 25%": (fed_page(good.replace("to 4 to 4-1/4", "to 40 to 40-1/4")), fed_note("December 10, 2026", "40", "40-1/4")),
    }
    for why, (statement, its_note) in refused.items():
        read = announced.read_fed_decision(day, statement, its_note)
        check(f"refused: {why}", isinstance(read, announced.Unread) and read.announced == day and read.effective > day, read)
    when = "Wed, 9 Dec 2026 19:00:00 GMT"
    odd = announced.read_fed_feed(fed_feed(
        (when, "Federal Reserve issues FOMC statement", FED_PAGE.format("20261209a")),
        (when, "Federal Reserve issues FOMC statement", "https://www.federalreserve.gov/newsevents/pressreleases/other.htm"),
        ("Thu, 10 Dec 2026 02:00:00 GMT", "Federal Reserve issues FOMC statement", FED_PAGE.format("20261210a")),
        (when, "Federal Reserve Board announces approval of application", FED_PAGE.format("20261209b")),
    ))
    check("the feed: a statement read; one at another address, or not on its own day in Washington, unread; others left out",
          odd.statements == ((day, FED_PAGE.format("20261209a")),) and [u.announced for u in odd.unread] == [day, day], odd)
    check("rates as written: 4, 4-1/4, 4‑1/4, 1/4, 0", [announced.fed_rate_value(text) for text in ("4", "4-1/4", "4‑1/4", "1/4", "0")]
          == [4.0, 4.25, 4.25, 0.25, 0.0])


def us_range(last: str = "2026-12-09", low: float = 3.75, high: float = 4.0) -> tuple[pd.Series, pd.Series]:
    """The U.S. target range's limits as FRED had them on 2026-12-11: 3.75% to 4.00% from 2026-09-17, to ``last``."""
    days = pd.DatetimeIndex([DAY("2026-09-17"), DAY(last)])
    return pd.Series([low, low], index=days), pd.Series([high, high], index=days)


def us_curve(last: str = "2026-12-09") -> rates.RateCurve:
    lower, upper = us_range(last)
    return rates.RateCurve("policy", "Fed Funds Target Range", lower, POLICY_RATE_STYLE, title="Policy Rate",
                           holds=rates.holding(lower, rates.HELD), upper=upper)


def check_fed_joined() -> None:
    """The Federal Reserve's range joined to FRED's (32.7)."""
    pages = _Pages(saved_fed_pages())
    real = announced.fed_get
    try:
        announced.fed_get = pages
        found = announced.fed_releases(DAY("2026-12-09"))
        check("FRED to 2026-12-09: the feed, then the 2026-12-09 statement and its note, as pages",
              pages.asked == [(announced.FED_MONETARY_FEED, False), (FED_PAGE.format("20261209a"), True),
                              (FED_PAGE.format("20261209a1"), True)] and len(found.found) == 1 and not found.unread, pages.asked)
        pages.asked.clear()
        found = announced.fed_releases(DAY("2026-12-10"))
        check("FRED to 2026-12-10: the feed alone", pages.asked == [(announced.FED_MONETARY_FEED, False)]
              and found.found == () and found.unread == (), pages.asked)
    finally:
        announced.fed_get = real
    rise = announced.read_fed_decision(DAY("2026-12-09"), saved_fed_pages()[FED_PAGE.format("20261209a")],
                                       saved_fed_pages()[FED_PAGE.format("20261209a1")])
    found = announced.Releases("the Federal Reserve", (rise,), ())
    lower, upper = us_range()
    said: list[str] = []
    low, high, first = announced.joined_range(lower, upper, found, "FRED's DFEDTARL and DFEDTARU", DAY("2026-12-15"), said.append)
    check("joined: 4.00% to 4.25% from 2026-12-10", first == DAY("2026-12-10") and list(low.tail(1)) == [4.0]
          and list(high.tail(1)) == [4.25] and list(low.index) == list(high.index), (low, high))
    check("… and noted as a range", said == ["  Note: 4.00% to 4.25% from 2026-12-10, as the Federal Reserve announced on "
                                             "2026-12-09; not yet in FRED's DFEDTARL and DFEDTARU."], said)
    said.clear()
    lower, upper = us_range("2026-12-14", 4.0, 4.25)
    low, high, first = announced.joined_range(lower, upper, found, "FRED's", DAY("2026-12-15"), said.append)
    check("FRED has it: nothing added, nothing said", first is None and not said and low is lower, said)
    lower, upper = us_range("2026-12-14", 3.75, 4.25)
    announced.joined_range(lower, upper, found, "FRED's", DAY("2026-12-15"), said.append)
    check("FRED's lower limit another: a warning", len(said) == 1 and "as its lower limit" in said[0], said)
    said.clear()
    lower, upper = us_range("2026-12-09", 4.0, 4.25)
    _low, _high, first = announced.joined_range(lower, upper, found, "FRED's", DAY("2026-12-15"), said.append)
    check("a rise that does not follow from the range before it: a warning, nothing added",
          first is None and len(said) == 1 and "(the upper limit) in force before it" in said[0], said)


def check_fed_drawn() -> None:
    """The U.S. range through ``rates.with_announced`` and the drawing (32.7)."""
    pages = _Pages(saved_fed_pages())
    real = announced.fed_get
    try:
        announced.fed_get = pages
        curve = rates.with_announced("us", us_curve("2026-12-14"), DAY("2026-12-14"))
        check("an End on FRED's last day asks nothing", not pages.asked and curve.announced is None, pages.asked)
        curve = rates.with_announced("us", us_curve(), DAY("2026-12-15"))
        check("FRED to 2026-12-09, an End past it: the range from 2026-12-10, both limits held",
              curve.announced == DAY("2026-12-10") and curve.values.iloc[-1] == 4.0 and curve.upper.iloc[-1] == 4.25
              and list(curve.holds.iloc[-2:]) == [rates.HELD] * 2, (curve.values.tail(2), curve.upper.tail(2)))
        config = PlotConfig(start=DAY("2026-11-01"), end=DAY("2026-12-15"))
        check("the legend names it", rates.legend_label(curve, config) == "Fed Funds Target Range, Announced from 2026-12-10",
              rates.legend_label(curve, config))
        announced.fed_get = _Pages({announced.FED_MONETARY_FEED: ConnectionError("refused")})
        lines: list[str] = []
        with this_thread_output_to(lines.append), http.drawing_downloads() as drawing:
            failed = rates.with_announced("us", us_curve(), DAY("2026-12-15"))
        check("the feed failing: FRED's range alone, a warning, the feed noted for the page",
              failed.announced is None and failed.upper.iloc[-1] == 4.0 and drawing.unread == {announced.FED_MONETARY_FEED: DAY("2026-12-09")}
              and any("Federal Reserve press releases unavailable (refused)" in line for line in lines), (drawing.unread, lines))
    finally:
        announced.fed_get = real
    figure = Figure(figsize=(8, 4), dpi=100)
    FigureCanvasAgg(figure)
    ax = figure.add_subplot()
    ax.set_xlim(mdates.date2num(config.start), mdates.date2num(config.end))
    ax.set_ylim(3.5, 4.5)
    drawn = plotting.add_rate_lines(ax, [curve], config)
    lines = ax.get_lines()
    joint = DAY("2026-12-10")
    check("four lines: each limit to the change, then from it with its riser",
          len(lines) == 4 and [list(line.get_ydata())[-1] for line in lines] == [3.75, 4.0, 4.0, 4.25]
          and list(lines[1].get_xdata())[:2] == [joint, joint] and list(lines[3].get_xdata())[:2] == [joint, joint],
          [(list(line.get_xdata()), list(line.get_ydata())) for line in lines])
    check("one legend entry, in one colour, shown as the band", [line.get_label() for line in lines][1:] == ["_nolegend_"] * 3
          and len({line.get_color() for line in lines}) == 1 and getattr(drawn[0][0], plotting._BAND_ATTR, False))
    figure.canvas.draw()
    chart = hover.chart_lines(figure)

    def read(day: str, value: float) -> tuple[str, ...] | None:
        x, y = ax.transData.transform((mdates.date2num(DAY(day)), value))
        found = chart.reading(x, figure.bbox.height - y, hover.REACH_PX)
        return found.lines if found is not None else None

    for value, expected in ((4.25, "4.25% (announced)"), (4.0, "4.00% (announced)")):
        on = read("2026-12-12", value)
        check(f"the read-out on 2026-12-12 at {value:.2f}: announced", on is not None and on[1].startswith(expected), on)
    before = read("2026-11-20", 4.0)
    check("… on 2026-11-20 at 4.00: the series' upper limit", before is not None and before[1].startswith("4.00%  ")
          and "announced" not in before[1], before)
    data = export.chart_data(figure, config, "us")
    rows = dict(zip(data.dates, data.values))
    check("Export chart: 3.75% to 4.00% to 2026-12-09, 4.00% to 4.25% from 2026-12-10 to the end",
          tuple(rows[DAY("2026-12-09")]) == (3.75, 4.0) and tuple(rows[joint]) == (4.0, 4.25) and tuple(rows[config.end]) == (4.0, 4.25),
          {day: tuple(row) for day, row in rows.items()})
    feed = announced.FED_MONETARY_FEED
    body = (FIXTURES / "fed_press_monetary.xml").read_bytes()
    check("the feed alone tells the page a decision is after FRED's last day; and not one it has",
          rates.announces_a_change(feed, body, DAY("2026-12-09")) and not rates.announces_a_change(feed, body, DAY("2026-12-10")))
    check("no page's script may read the Federal Reserve's feed", feed not in announced.OPEN_TO_BROWSERS)
    check("whose they are, and what the log calls them", rates.announcing_bank(feed) == "the Federal Reserve"
          and rates.announcements_called(feed) == "Federal Reserve press releases")


def main() -> int:
    for group in (check_saved_feeds, check_wordings, check_joined, check_with_announced, check_blank_end, check_followed,
                  check_rate_curves, check_drawing, check_browser_feed, check_fed_reading, check_fed_joined, check_fed_drawn):
        print(f"-- {group.__doc__.splitlines()[0]}")
        try:
            group()
        except Exception as exc:  # the group stops; its failure is counted and shown
            check(f"{group.__name__} ran to its end", False, f"{type(exc).__name__}: {exc}")
    print(f"[announced] {sum(RESULTS)} of {len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
