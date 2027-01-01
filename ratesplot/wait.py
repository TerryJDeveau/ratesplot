"""How long a drawing should still take, for the line the window and the page show while one draws (batch 35.1).

Terry, 2026-11-03 (decision 101): "Please wait about N s (M s so far)", the
time still expected first, "how much additional time is expected before
waiting is over, not the grand total", worked out by "an internal algorithm",
"updating the algorithm's parameters on the fly"; the time taken as measured
second. Terry, 2026-11-26 (batch 50.1, decision 189): "more" after the time
still expected, "to emphasise that it is the time to complete from now", and
the time so far carried across a drawing that replaces one still waiting,
until the line is taken away (``web.main``; the window's queued drawing
carried it already, ``gui._start_render``). This module holds the sum and the words; each front end shows them
(``web._await_drawing``, ``gui._show_wait``). It imports no front end.

The time still expected is the sum of the parts, each from the drawings before:

- the drawings ahead, what is left of each one's own estimate (the page:
  drawings are made one at a time, ``web._take_turn``), and a drawing queued
  behind this one (the window: its "Will redraw with the new settings ...");
- the downloads: each request a nation asked for at its last drawing of the same
  kind whose kept copy is no longer used (``http.download_is_kept``), at its own
  last time, or its host's. The kinds are a chart reaching today and one ending
  before it, since a chart ending before the baked history's end asks for
  nothing (batch 19.2 (b); found 2026-11-04, a chart ending in 2020 promised
  50 s, the starting figures, and took 6); and of the same options that add
  requests (``options_of``), or the nearest, with the table's for the rest,
  the U.S. chart's FRED series asked together counted from the drawing's own
  list (``plotting.listed_ahead``; batch 53.4). The nations are prepared side by
  side, a thread each, each nation's requests in turn, and each host's
  requests in turn (``http.host_turn``, ``plotting._download_side_by_side``),
  so this part is the longer of the longest host's sum and the longest
  nation's, not the sum of them all (``downloads_seconds``; the longest
  host's alone until batch 53.1, 2026-12-15, when France alone took 17 s, its
  longest host 9). The U.S. chart's FRED series are asked first, on their own
  (``plotting.us_fred_ahead``), and FRED answers up to 12 series in a request
  (54.8 (a)): its requests are counted, a request's time each, not its series;
- the automatic start's own work, what the first pass does beyond waiting;
- each chart, a time scaled by its size in pixels; with the quotes of the
  moment (``late``, what a chart asks for beyond the first pass) when they can
  reach it (``PlotConfig.refresh_brings_nothing``).

After each drawing each part's figure moves towards what was measured, the
newest weighing about a third (``_towards``). A drawing stopped, or a source
that failed, teaches nothing of what it spoiled. During a drawing the sum is
worked out again as each request and chart ends, and counts down between them;
a step that overruns leaves "nearly done", never 0 or less (``wait_text``).

Since 54.39 (Terry, 2026-12-23) the chart of the tab in front is drawn first
and the others after it (``redraw``), so the wait is over once it is shown: the
line counts to it (``front``: its own downloads and drawing, and the first pass
where an automatic start needs every nation's data before it), then says the
other tabs are being drawn and what is left of them (``others_text``), in grey,
since nobody waits for those. The comparison chart's time has a figure of its
own (``Figures.compared``): Terry's took 3 s where a nation's took 20.
The figure shown counts down steadily and rises only on a real jump
(``Wait.line``), so it does not flicker.

The figures are kept by each front end (``Figures``): in the server's memory on
the page, so a Reboot or a sleep starts again from the starting figures; in the
settings file in the window (``Figures.to_saved``), each nation's requests with
them since batch 53.1, so that a new run within the hour knows which a young
copy on disk answers (54.8 (b)): measured 2026-12-15, all fifteen nations drawn
again in a new run expected 69 s and took 17.

Each drawing's record (batch 53.1, decision 214), off unless asked for: the
estimate as the line showed it, each second, beside the time each part took
(``Wait.record``). The environment variable ``RATESPLOT_WAIT_RECORD`` names a
file, and each drawing of the window or of the page run on this machine adds
its record to it, a line of JSON each, and its summary to the message log
(``Wait.record_line``); the page's address asks for the summary with
``wait_record`` (``?wait_record=1``), the live page's server file being out of
reach. ``tools/wait_audit.py`` (53.2) draws its command lines through the same
record.
"""

from __future__ import annotations

import json
import math
import os
import threading
import time
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

from .config import BANXICO_HOST, COMMODITY_CODES, COMPANY_KEYS, COMPARE_KEY, DEFAULT_CANVAS_PX, EQUITY_KEYS, GITHUB_RAW_HOST, METAL_CODES, PRIVATE_KEYS, PlotConfig
from .http import FRED_HOST, NEVER_ON_DISK, always_asked, banxico_token, answered_together, asking_for, download_is_kept, fred_asked_live, host_is_held, host_of, is_held

if TYPE_CHECKING:
    from .http import _Drawing

# The newest measurement's weight in a figure (the plan: "about a third").
_NEWEST_WEIGHT = 1 / 3

# The starting figures, measured on Buddug 2026-11-04 (the plan's "measured
# before building"), a chart at the default size with no download in it: a
# nation's chart built and saved in 0.8 to 1.0 s with its default curves, up to
# 2.2 s with its rates; the first pass's own work about 0.1 s for each nation;
# one nation's quotes about 0.2 s. On a server slower: the first drawing's
# measurement moves them.
STARTING_CHART_SECONDS = 1.0
STARTING_START_SECONDS = 0.1
STARTING_LATE_SECONDS = 0.2
STARTING_COMPARED_SECONDS = 1.0  # the comparison chart's, a curve a nation (54.39)
# A chart's time against its size, measured the same day: 0.85 s at 0.8
# megapixels, 1.0 s at the default 3.1, 1.75 s at 12.6, so about a constant and
# a part that grows with the pixels.
_CHART_CONSTANT_SECONDS = 0.75
_CHART_SECONDS_PER_MEGAPIXEL = 0.08
# Each host's request (batch 53.1, decision 214): the median of the cold drawings of ``tools/wait_audit.py`` on Buddug,
# 2026-12-15, 15 command lines from one nation's default chart to all fifteen nations', 394 requests. Those of
# 2026-11-04 (the Bank of England's 15 s, Eurostat's 1.5 s, the ECB's 0.5 s) had drifted to 30 times out. FRED's is a
# request's, of one series or up to 12 asked together (54.8 (a); ``http.answered_together``): 8 to 10 s since about
# 2026-12-10, whatever it brings. Denmark's Statbank, not in a default chart, as measured 2026-12-10.
_STARTING_HOST_SECONDS = {
    "fred.stlouisfed.org": 9.0,
    "home.treasury.gov": 0.1,
    "api.fiscaldata.treasury.gov": 0.5,
    "www.federalreserve.gov": 0.2,
    "www.bankofcanada.ca": 0.1,
    "www150.statcan.gc.ca": 0.1,
    "www.bankofengland.co.uk": 0.5,
    "www.ons.gov.uk": 0.2,
    "api.statistiken.bundesbank.de": 0.1,
    "data-api.ecb.europa.eu": 2.6,
    "ec.europa.eu": 0.2,
    "webstat.banque-france.fr": 0.9,
    "bpstat.bportugal.pt": 0.4,
    "www.bde.es": 2.1,
    "www.mof.go.jp": 0.5,
    "www.stat-search.boj.or.jp": 1.8,
    "www.rba.gov.au": 0.7,
    "data.api.abs.gov.au": 1.6,
    "api.imf.org": 0.6,
    "api.statbank.dk": 5.0,
    # Norway's (decision 215), one request each in the cold drawing of its rates: the BIS's last months, Statistics
    # Norway's table (0.6 s and 1.3 s when it was added, 2026-12-15).
    "stats.bis.org": 1.3,
    "data.ssb.no": 2.2,
    # Gold's and silver's (54.14), measured 2026-12-23.
    "api.frankfurter.dev": 0.5,
    "api.gold-api.com": 0.5,
    "api.nbp.pl": 0.6,
    "www.cbr.ru": 0.8,  # 2026-12-28
    # Banco de México's service, up to 20 series from two months back (``banxico_data``; 2026-12-24).
    BANXICO_HOST: 0.6,
    # Brazil's central bank, the median of six, 2026-12-25 (0.2 to 0.9 s); its Treasury is asked by the daily job alone.
    "api.bcb.gov.br": 0.6,
    # The daily bake of FRED's series, which the web page reads there (9.48), and of those no drawing may ask their source
    # for (``baked.newest_bake``): the median of 71 files, 2026-12-22.
    GITHUB_RAW_HOST: 0.1,
}
_UNKNOWN_HOST_SECONDS = 1.0
# How many requests each nation's default chart asks of each host: counted in the cold drawing of all fifteen nations'
# default charts on the factory settings (54.19, 9.50: the 10-year yield, the policy rate, inflation, one mortgage band),
# 2026-12-22 (``tools/wait_audit.py``, the case ``all``); a nation's own last drawing replaces its row. FRED's series,
# which that drawing read from GitHub, stand under FRED's name, a request a series (``_asked_in_place``). The ECB's one a
# euro nation is its main refinancing rate, the policy rate (the first 5.3 s, the seven after it 0.1 s each); its yearly
# debt is no longer asked for (54.33: drawn from its bake alone).
_STARTING_ASKED = {
    "cdn": {"www.bankofcanada.ca": 8, "www150.statcan.gc.ca": 1},
    "us": {"fred.stlouisfed.org": 6, "home.treasury.gov": 1, "www.federalreserve.gov": 1},
    "uk": {"www.bankofengland.co.uk": 4, "www.ons.gov.uk": 2},
    "de": {"api.statistiken.bundesbank.de": 3, "data-api.ecb.europa.eu": 1},
    "fr": {"fred.stlouisfed.org": 1, "webstat.banque-france.fr": 1, "data-api.ecb.europa.eu": 1, "ec.europa.eu": 1},
    "pt": {"bpstat.bportugal.pt": 1, "data-api.ecb.europa.eu": 1, "ec.europa.eu": 1},
    "it": {"fred.stlouisfed.org": 1, "data-api.ecb.europa.eu": 1, "ec.europa.eu": 1},
    "es": {"fred.stlouisfed.org": 1, "www.bde.es": 1, "data-api.ecb.europa.eu": 1, "ec.europa.eu": 1},
    "nl": {"fred.stlouisfed.org": 1, "data-api.ecb.europa.eu": 1, "ec.europa.eu": 1},
    "jp": {"www.mof.go.jp": 1, "www.stat-search.boj.or.jp": 3, "api.imf.org": 1},
    "au": {"www.rba.gov.au": 2, "data.api.abs.gov.au": 1},
    "fi": {"data-api.ecb.europa.eu": 1, "ec.europa.eu": 2},
    "ie": {"fred.stlouisfed.org": 1, "data-api.ecb.europa.eu": 1, "ec.europa.eu": 1},
    "dk": {"api.statbank.dk": 1, "ec.europa.eu": 2},
    "no": {"fred.stlouisfed.org": 1, "stats.bis.org": 1, "data.ssb.no": 1, "ec.europa.eu": 1},
    # South Korea's (decision 260): its 10-year yield, policy rate and consumer prices, a request each.
    "kr": {"fred.stlouisfed.org": 1, "stats.bis.org": 1, "api.imf.org": 1},
    # India's (decision 264): the same three, and the daily job's newest repo rate and housing loans on GitHub.
    "in": {"fred.stlouisfed.org": 1, "stats.bis.org": 1, "api.imf.org": 1, GITHUB_RAW_HOST: 2},
    # China's (decision 271): its lending rate and consumer prices, and the daily job's newest 10-year yield on GitHub.
    "cn": {"stats.bis.org": 1, "api.imf.org": 1, GITHUB_RAW_HOST: 1},
    # Mexico's (batch 14.3): Banco de México's series, all in one request; without a token, the daily job's newest 10-year
    # yield on GitHub in its place (``_asked_in_place``), its prices and mortgage rate asked there only once a month is due.
    "mx": {BANXICO_HOST: 1},
    # South Africa's (batch 14.3): its 10-year yield, its policy rate and consumer prices, and its prime lending rate.
    "za": {"fred.stlouisfed.org": 1, "stats.bis.org": 2, "api.imf.org": 1},
    # Brazil's (batch 14.3): its policy rate and home loans, its consumer prices, and the daily job's newest 10-year yield on GitHub.
    "br": {"api.bcb.gov.br": 2, "api.imf.org": 1, GITHUB_RAW_HOST: 1},
    # Switzerland's (batch 14.3): its consumer prices, and the daily job's newest 10-year yield and policy rate on GitHub.
    "ch": {"api.imf.org": 1, GITHUB_RAW_HOST: 2},
    # Sweden's (batch 14.3): its consumer prices from Eurostat, and the daily job's newest 10-year yield and policy rate on GitHub.
    "se": {"ec.europa.eu": 1, GITHUB_RAW_HOST: 2},
    # New Zealand's (batch 14.3): its 10-year yield, its policy rate and its consumer prices, a request each.
    "nz": {"fred.stlouisfed.org": 1, "stats.bis.org": 1, "api.imf.org": 1},
    # Iceland's (batch 14.3): its real yield from the IMF, its policy rate and its consumer prices from the BIS.
    "is": {"api.imf.org": 1, "stats.bis.org": 2},
    # Poland's, Czechia's, Hungary's and Romania's (batch 14.3): the policy rate from the BIS and the consumer prices from Eurostat; the
    # 10-year yield from Eurostat too, or Hungary's and Romania's, the daily job's newest on GitHub (2026-12-27).
    "pl": {"ec.europa.eu": 2, "stats.bis.org": 1},
    "cz": {"ec.europa.eu": 2, "stats.bis.org": 1},
    "hu": {"ec.europa.eu": 1, "stats.bis.org": 1, GITHUB_RAW_HOST: 1},
    "ro": {"ec.europa.eu": 1, "stats.bis.org": 1, GITHUB_RAW_HOST: 1},
    # The European Union's (batch 14.3): its 10-year yield and its consumer prices, from Eurostat, and the euro area's policy
    # rate, from the ECB (2026-12-27).
    "eu": {"data-api.ecb.europa.eu": 1, "ec.europa.eu": 2},
    # Each metal's price since the bake (54.14), and the exchange rates of the three nations ticked at first.
    "xau": {"api.frankfurter.dev": 1, "fred.stlouisfed.org": 2, "www.bankofcanada.ca": 1},
    "xag": {"api.frankfurter.dev": 1, "fred.stlouisfed.org": 2, "www.bankofcanada.ca": 1},
    "xpt": {"api.frankfurter.dev": 1, "fred.stlouisfed.org": 2, "www.bankofcanada.ca": 1},
    "xpd": {"api.frankfurter.dev": 1, "fred.stlouisfed.org": 2, "www.bankofcanada.ca": 1},
    # The monthly ones' are in the bake alone (56.2 (b)): the exchange rates.
    **dict.fromkeys((code.lower() for code in COMMODITY_CODES if code not in METAL_CODES), {"fred.stlouisfed.org": 1, "www.bankofcanada.ca": 1}),
    # Each energy price's (56.2), asked of FRED together with the exchange rates (2026-12-28, the audit's cases ``wti`` and
    # ``commodities``, cold, warm and restarted: each estimate within the aim).
    **dict.fromkeys(("wti", "brt", "gsl", "dsl", "hhg"), {"fred.stlouisfed.org": 2, "www.bankofcanada.ca": 1}),
    # The share-price indexes' too (batch 57).
    **dict.fromkeys(EQUITY_KEYS, {"fred.stlouisfed.org": 1, "www.bankofcanada.ca": 1}),
    # The companies' (14.0): the exchange rates alone.
    **dict.fromkeys(COMPANY_KEYS, {"fred.stlouisfed.org": 1, "www.bankofcanada.ca": 1}),
    # The private indexes' (batch 57.1): the index itself besides, whole.
    **dict.fromkeys(PRIVATE_KEYS, {"fred.stlouisfed.org": 2, "www.bankofcanada.ca": 1}),
}
# The hosts whose starting count is one series the nations share: the ECB's main refinancing rate, the euro nations'
# policy rate, asked by each of them and answered once, the others from its download (2026-12-22, the case ``all``:
# counted for each of the eight, the cold estimate was 13 s over, the ECB's 2.6 s eight times). One request in a
# drawing, however many of the nations are counted from the table; none where a nation drawn before in the run asked
# that host (its request known by its key, kept or still to make).
_STARTING_SHARED = frozenset({"data-api.ecb.europa.eu"})


def _asked_in_place(host: str) -> str:
    """The host a starting count's requests to ``host`` go to: GitHub, a request a series, for FRED's where FRED is not asked (the web page, 9.48), and for Banco de México's without a token (batch 14.3)."""
    in_place = (host == FRED_HOST and not fred_asked_live()) or (host == BANXICO_HOST and banxico_token() is None)
    return GITHUB_RAW_HOST if in_place else host


# The nation whose FRED series are asked first, on their own, as a drawing begins (``plotting.us_fred_ahead``).
_ASKED_FIRST = "us"
# A request counted, its key not known: None, or this where its host answers several at once but not it (a series FRED
# is asked for whole, ``http.answered_together``).
_ALONE = ("alone",)
# The requests an option adds to a nation's default chart that cost the most: FRED's, each in a request of its own,
# 8 to 10 s (measured 2026-12-15, the case terry_1211 of ``tools/wait_audit.py``): with -p or --population Japan's,
# Australia's, South Korea's, India's, China's, Mexico's, South Africa's, Brazil's and Switzerland's population, and with --payments the won's, the rupee's, the yuan's, the peso's, the rand's and the real's
# daily rates, those nations' figures being in dollars (decisions 260, 264, 271). Added where the drawing's options add to those that taught the nation's count or its requests
# (batch 53.4): those hold them already. option -> nation -> [(host, requests, None or _ALONE)]. The U.S. chart's FRED
# series asked together are not here: a drawing lists them (``Wait``'s ``listed``), the U.S. trade each month, BOPTEXP
# and BOPTIMP, among them since they are baked (9.48; asked whole before, two requests here with --payments).
_STARTING_OPTION_ASKED: dict[str, dict[str, list[tuple[str, int, tuple | None]]]] = {
    "population": {"jp": [("fred.stlouisfed.org", 1, None)], "au": [("fred.stlouisfed.org", 1, None)], "kr": [("fred.stlouisfed.org", 1, None)],
                   "in": [("fred.stlouisfed.org", 1, None)], "cn": [("fred.stlouisfed.org", 1, None)], "mx": [("fred.stlouisfed.org", 1, None)],
                   "za": [("fred.stlouisfed.org", 1, None)], "br": [("fred.stlouisfed.org", 1, None)], "ch": [("fred.stlouisfed.org", 1, None)]},
    "payments": {"kr": [("fred.stlouisfed.org", 1, None)], "in": [("fred.stlouisfed.org", 1, None)], "cn": [("fred.stlouisfed.org", 1, None)],
                 "mx": [("fred.stlouisfed.org", 1, None)], "za": [("fred.stlouisfed.org", 1, None)], "br": [("fred.stlouisfed.org", 1, None)]},
}


def options_of(config: PlotConfig) -> frozenset[str]:
    """The options of ``config`` that add requests to a nation's chart: those ``_STARTING_OPTION_ASKED`` counts, and the
    yield axis's policy rates, mortgage rates and inflation (batch 53.4), and the exchange rates adjusted for inflation
    (54.54), and share prices in a master currency or over consumer prices (batch 25; as published they are read from the
    program's own files), each nation's requests kept with them."""
    return frozenset(name for name, on in (
        ("payments", config.draws_payments),
        ("population", config.per_capita or config.population),
        ("policy", config.policy_rates),
        ("mortgages", config.mortgages),
        ("inflation", config.inflation),
        ("real-rates", config.fx and config.fx_adjusted),  # the price index of each currency ticked, on every chart (54.54)
        ("share-prices", config.share_prices and (config.master_currency is not None or config.constant_prices)),
    ) if on)


def _option_names(value: object) -> frozenset[str] | None:
    """Options as the settings file keeps them (a list of names), or None if ``value`` is not one."""
    if not isinstance(value, list) or not all(isinstance(name, str) for name in value):
        return None
    return frozenset(value)


# Below this the words change: "nearly done" rather than "about 0 s".
_NEARLY_DONE_SECONDS = 1.0
# Seconds below this, minutes from it (the plan: "seconds below about 90 s").
_SECONDS_UP_TO = 90
# Whole seconds up to this; above it, rounded to 5 (the plan), since no estimate is that sure.
_EXACT_SECONDS_UP_TO = 20
# A figure shown rises only by more than this: the larger of these seconds and
# this share of what is shown (the plan: "rises only on a real jump").
_JUMP_SECONDS = 3.0
_JUMP_SHARE = 0.3
# A drawing left behind stops within its chart's next slow step (54.39, ``http.stop_if_left_behind``): at most about this.
_STOP_SECONDS = 2.0

# The record (batch 53.1, above): the variable naming its file; the summary's figures shown, one each this many seconds.
RECORD_VARIABLE = "RATESPLOT_WAIT_RECORD"
RECORD_ADDRESS_KEY = "wait_record"  # the page's address asks for the summary (``web._start_job``)
_SUMMARY_EVERY_SECONDS = 5
_record_lock = threading.Lock()


def record_file() -> Path | None:
    """The file each drawing's record is added to (``RECORD_VARIABLE``), or None: no record asked for."""
    named = os.environ.get(RECORD_VARIABLE, "").strip()
    return Path(named) if named else None


def _towards(old: float, measured: float) -> float:
    """A figure moved towards what was measured, the newest weighing about a third."""
    return old + (measured - old) * _NEWEST_WEIGHT


def _size_factor(pixels: int) -> float:
    """A chart's time at ``pixels`` against its time at the default size."""
    default = DEFAULT_CANVAS_PX[0] * DEFAULT_CANVAS_PX[1]
    return (_CHART_CONSTANT_SECONDS + _CHART_SECONDS_PER_MEGAPIXEL * pixels / 1e6) / (
        _CHART_CONSTANT_SECONDS + _CHART_SECONDS_PER_MEGAPIXEL * default / 1e6
    )


def _seconds_figure(value: object) -> float | None:
    """``value`` if it is a time a figure can be (from a settings file, which may have been edited), else None."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if 0.0 <= value < 86400.0 else None


def _key_saved(key: tuple) -> list | None:
    """A request's cache key as the settings file keeps it (lists of names and numbers), or None if it holds anything else."""
    def saved(item: object) -> object:
        if isinstance(item, tuple):
            return [saved(each) for each in item]
        if isinstance(item, (str, int, float)) and not isinstance(item, bool):
            return item
        raise ValueError(item)

    try:
        return saved(key)  # type: ignore[return-value]
    except ValueError:
        return None


def _key_read(value: object) -> tuple | None:
    """A request's cache key as ``_key_saved`` wrote it, or None if ``value`` is not one."""
    def read(item: object) -> object:
        if isinstance(item, list):
            return tuple(read(each) for each in item)
        if isinstance(item, (str, int, float)) and not isinstance(item, bool):
            return item
        raise ValueError(item)

    if not isinstance(value, list) or not value:
        return None
    try:
        return read(value)  # type: ignore[return-value]
    except ValueError:
        return None


# One request expected: the nation asking (None where none is named), its cache key (None where only a count is
# known), its seconds. ``Figures.expected_requests`` gives them by host.
Expected = tuple[str | None, tuple | None, float]


def _host_seconds(host: str, waiting: Iterable[Expected], *, side_by_side: bool = True) -> float:
    """One host's requests asked in turn: each its own time; those one request can answer together (FRED's recent
    parts, ``http.answered_together``) a request's time for each request they take: as many as their number needs, and,
    asked side by side, as many as the nation asking most of them asks, each nation's in turn (53.1)."""
    alone = 0.0
    together: dict[int, list[Expected]] = {}
    for nation, key, seconds in waiting:
        many = answered_together(host, key)
        if many > 1:
            together.setdefault(many, []).append((nation, key, seconds))
        else:
            alone += seconds
    total = alone
    for many, each in together.items():
        requests = math.ceil(len(each) / many)
        if side_by_side:
            by_nation: dict[str | None, int] = {}
            for nation, _key, _seconds in each:
                by_nation[nation] = by_nation.get(nation, 0) + 1
            requests = max(requests, max(by_nation.values()))
        total += requests * max(seconds for _nation, _key, seconds in each)
    return total


def downloads_seconds(expected: Mapping[str, Iterable[Expected]], first: str | None = None) -> float:
    """The time the requests ``expected`` take as a drawing's first pass makes them (batch 53.1).

    The nation ``first``'s requests a host answers together (the U.S. chart's
    FRED series, ``plotting.us_fred_ahead``) are asked first, on their own, a
    request for every 12; then the nations side by side, each its own requests
    in turn, a request each (a thread each, ``http.in_parallel``), each host's
    requests in turn (``http.host_turn``): the longer of the longest host's and
    the longest nation's. Measured 2026-12-15: one nation alone takes the sum of
    its requests (France's 17 s, FRED's 9 s the longest host), and all fifteen
    took the U.S. chart's FRED request before the ECB's 23 s.
    """
    by_host: dict[str, list[Expected]] = {}
    chains: dict[str, float] = {}
    ahead: dict[str, list[Expected]] = {}
    for host, waiting in expected.items():
        for nation, key, seconds in waiting:
            if first is not None and nation == first and answered_together(host, key) > 1:
                ahead.setdefault(host, []).append((nation, key, seconds))
                continue
            by_host.setdefault(host, []).append((nation, key, seconds))
            if nation is not None and nation != COMPARE_KEY:  # the comparison's nations are prepared side by side (54.39)
                chains[nation] = chains.get(nation, 0.0) + seconds
    hosts = max((_host_seconds(host, waiting) for host, waiting in by_host.items()), default=0.0)
    return sum(_host_seconds(host, waiting, side_by_side=False) for host, waiting in ahead.items()) + max(hosts, max(chains.values(), default=0.0))


def measured_requests(downloads: _Drawing, since: int = 0) -> dict[str, list[Expected]]:
    """A drawing's requests, from its ``since``th, as ``downloads_seconds`` takes them, each with its own time: the nation that asked it (a
    request made before any nation was named, the U.S. chart's FRED series asked first, by the nation whose request it
    was), a request of many its whole time (``http._Drawing.together``)."""
    asking: dict[tuple, str] = {}
    for nation, keys in downloads.asked.items():
        for key in keys:
            asking.setdefault(key, nation)
    measured: dict[str, list[Expected]] = {}
    for nation, key, seconds in downloads.requests[since:]:
        measured.setdefault(host_of(key), []).append((nation or asking.get(key), key, seconds * downloads.together.get(key, 1)))
    return measured


class Figures:
    """What the drawings so far have taught, one set per process (the page) or per window; safe across threads.

    ``saved`` (``to_saved``): the figures as the settings file keeps them; what
    cannot be read is left at its starting figure. The window's file keeps each
    nation's requests too (batch 53.1), so that its first drawing after a
    restart within the hour knows which of them a young copy answers (54.8 (b)),
    and which are always asked; not their times. A nation's requests are kept
    with the options that taught them (``options_of``, batch 53.4), its count
    too: found live 2026-12-16, four nations with their rates and --payments
    expected 10 s and took 43 s, a drawing of the default charts just before
    having taught the U.S. chart's requests, the options' own uncounted.
    """

    def __init__(self, saved: object = None) -> None:
        self._lock = threading.Lock()
        self.chart = STARTING_CHART_SECONDS  # seconds for one chart at the default size, its downloads and quotes aside
        self.compared = STARTING_COMPARED_SECONDS  # the same for the comparison chart (54.39)
        self.start = STARTING_START_SECONDS  # seconds for the first pass's own work, for each nation
        self.late = STARTING_LATE_SECONDS  # seconds a chart spends on its quotes and any request of its own
        self.hosts = dict(_STARTING_HOST_SECONDS)  # host -> seconds a request takes (FRED's: a request of one or many)
        self.asked = {nation: dict(hosts) for nation, hosts in _STARTING_ASKED.items()}  # nation -> host -> requests
        self._asked_options: dict[str, frozenset[str]] = {}  # nation -> the options its count was taught with (none: the starting count's)
        # (nation, whether its chart reaches today) -> the options of a drawing -> the requests it last asked for with
        # them; the newest options of each (the newest reaching today saved).
        self._keys: dict[tuple[str, bool], dict[frozenset[str], set[tuple]]] = {}
        self._newest: dict[tuple[str, bool], frozenset[str]] = {}
        self._always: set[tuple] = set()  # those always asked of their source, never answered by a young copy (saved)
        self._request_seconds: dict[tuple, float] = {}  # request -> its last time (not saved)
        if isinstance(saved, Mapping):
            self._read(saved)

    def _read(self, saved: Mapping) -> None:
        """Take the figures ``to_saved`` wrote; anything else in the file is left out."""
        for name in ("chart", "compared", "start", "late"):
            figure = _seconds_figure(saved.get(name))
            if figure is not None:
                setattr(self, name, figure)
        hosts = saved.get("hosts")
        if isinstance(hosts, Mapping):
            for host, seconds in hosts.items():
                figure = _seconds_figure(seconds)
                if isinstance(host, str) and figure is not None:
                    self.hosts[host] = figure
        asked = saved.get("asked")
        # The options each nation's count and requests were taught with (53.4); a file written before them, none.
        asked_options = saved.get("asked_options")
        asked_options = asked_options if isinstance(asked_options, Mapping) else {}
        request_options = saved.get("request_options")
        request_options = request_options if isinstance(request_options, Mapping) else {}
        if isinstance(asked, Mapping):
            for nation, hosts in asked.items():
                if isinstance(nation, str) and isinstance(hosts, Mapping):
                    counts = {host: count for host, count in hosts.items() if isinstance(host, str) and isinstance(count, int) and 0 < count < 1000}
                    options = _option_names(asked_options.get(nation, []))
                    if counts and options is not None:
                        self.asked[nation] = counts
                        if options:
                            self._asked_options[nation] = options
        requests = saved.get("requests")
        if isinstance(requests, Mapping):
            for nation, keys in requests.items():
                if isinstance(nation, str) and isinstance(keys, list):
                    read = {key for key in map(_key_read, keys) if key is not None}
                    options = _option_names(request_options.get(nation, []))
                    if read and options is not None:
                        self._keys[(nation, True)] = {options: read}
                        self._newest[(nation, True)] = options
        always = saved.get("always")
        if isinstance(always, list):
            self._always = {key for key in map(_key_read, always) if key is not None}

    def to_saved(self) -> dict:
        """The figures as the settings file keeps them (plain numbers and names; each nation's requests as lists, its
        newest drawing's reaching today, with the options they were taught with where there were any)."""
        with self._lock:
            requests, request_options = {}, {}
            for (nation, live), options in sorted(self._newest.items()):
                if nation in PRIVATE_KEYS:  # batch 57.1: what is remembered names no private index; the table's count serves the next window
                    continue
                keys = self._keys[(nation, live)][options]
                if live and keys:
                    requests[nation] = [saved for saved in map(_key_saved, sorted(keys, key=repr)) if saved is not None and NEVER_ON_DISK not in saved]  # the comparison's asks for them too
                    if options:
                        request_options[nation] = sorted(options)
            written = {
                "chart": round(self.chart, 3),
                "compared": round(self.compared, 3),
                "start": round(self.start, 3),
                "late": round(self.late, 3),
                "hosts": {host: round(seconds, 3) for host, seconds in self.hosts.items()},
                "asked": {nation: dict(hosts) for nation, hosts in self.asked.items() if nation not in PRIVATE_KEYS},
                "requests": requests,
                "always": [saved for saved in map(_key_saved, sorted(self._always, key=repr)) if saved is not None and NEVER_ON_DISK not in saved],
            }
            if self._asked_options:
                written["asked_options"] = {nation: sorted(options) for nation, options in sorted(self._asked_options.items()) if nation not in PRIVATE_KEYS}
            if request_options:
                written["request_options"] = request_options
            return written

    def chart_seconds(self, pixels: int, chart: str | None = None) -> float:
        """One chart's expected time at ``pixels``, its downloads and quotes aside: a nation's, or the comparison's (``chart`` its key)."""
        return (self.compared if chart == COMPARE_KEY else self.chart) * _size_factor(pixels)

    def _known(self, nation: str, live: bool, options: frozenset[str]) -> tuple[frozenset[str], set[tuple]] | None:
        """The requests ``nation`` asked for at a drawing of this kind, and that drawing's options: one with ``options``;
        else the one whose options ``options`` add to most nearly (the most of them; the newest of equals); else the
        newest; None if it has not been drawn (batch 53.4)."""
        taught = self._keys.get((nation, live))
        if not taught:
            return None
        if options in taught:
            return options, taught[options]
        newest = self._newest[(nation, live)]
        fewer = [each for each in taught if each <= options]
        chosen = max(fewer, key=lambda each: (len(each), each == newest)) if fewer else newest
        return chosen, taught[chosen]

    def expected_requests(
        self,
        nations: Iterable[str],
        live: bool = True,
        options: Iterable[str] = (),
        listed: Mapping[str, Iterable[tuple]] | None = None,
    ) -> dict[str, list[Expected]]:
        """The requests the nations' charts should make now, by host: [(the nation, its key or None where only a count is known, seconds)].

        A nation whose requests are known (drawn in this run, or in the
        window's last run): those of its last drawing of this kind (``live``:
        its chart reaches today) with ``options``, or with the options nearest
        them (``_known``), not kept, in memory or by a young copy, a request
        always asked of its source never counted as kept by its copy. A nation
        not yet drawn: the count last saved, or the starting one, every request
        to be made, if its chart reaches today; else none, from the baked
        history. With either, those the drawing's ``options`` add to the
        options that taught them (``_STARTING_OPTION_ASKED``). ``listed``: the
        requests a nation's chart lists before it is drawn (the U.S. chart's
        FRED series asked together, ``plotting.listed_ahead``, batch 53.4),
        those not kept counted in place of the ones asked together of their
        host that its count or its known requests hold. A host of
        ``_STARTING_SHARED``: one request of the counts, however many nations
        hold it, and none where a nation's known requests ask that host.
        """
        nations = tuple(nations)
        options = frozenset(options)
        listed = listed or {}
        with self._lock:
            expected: dict[str, list[Expected]] = {}
            seen: set[tuple] = set()
            knowns = {nation: self._known(nation, live, options) for nation in nations}
            shared = {host_of(key) for known in knowns.values() if known is not None for key in known[1]} & _STARTING_SHARED

            def add(nation: str, key: tuple) -> None:
                if key in seen or download_is_kept(key, young=key not in self._always) or is_held(key):
                    return
                seen.add(key)
                host = host_of(key)
                expected.setdefault(host, []).append((nation, key, self._request_seconds.get(key, self.hosts.get(host, _UNKNOWN_HOST_SECONDS))))

            def counted(nation: str, host: str, count: int, kind: tuple | None = None) -> None:
                if host_is_held(host):  # not asked for ten minutes after it failed (54.39 (b))
                    return
                expected.setdefault(host, []).extend([(nation, kind, self.hosts.get(host, _UNKNOWN_HOST_SECONDS))] * count)

            for nation in nations:
                lists = tuple(listed.get(nation, ()))
                listed_hosts = {host_of(key) for key in lists}
                known = knowns[nation]
                if known is None and nation == COMPARE_KEY:
                    # The comparison not yet drawn (54.39): a request for each nation drawn with it, side by side.
                    for other in nations if live else ():
                        asks = next(iter(self.asked.get(other, {})), None) if other != COMPARE_KEY else None
                        if asks is not None and _asked_in_place(asks) not in shared:
                            counted(COMPARE_KEY, _asked_in_place(asks), 1)
                    continue
                if known is None:
                    taught = self._asked_options.get(nation, frozenset())
                    for host, count in (self.asked.get(nation, {}) if live else {}).items():
                        host = _asked_in_place(host)
                        if host in _STARTING_SHARED:  # the shared series counted once (2026-12-22)
                            count -= host in shared
                            shared.add(host)
                        if count > 0 and host not in listed_hosts:  # there the list names them, the table those asked alone
                            counted(nation, host, count)
                    added = {option for option in options if live and option not in taught}
                    added |= {option for option in options & taught if live and listed_hosts}
                else:
                    taught, keys = known
                    for key in keys:
                        host = host_of(key)
                        if host not in listed_hosts or answered_together(host, key) == 1:
                            add(nation, key)
                    added = set(options - taught) if live else set()
                for option in sorted(added):
                    for host, count, kind in _STARTING_OPTION_ASKED.get(option, {}).get(nation, []):
                        host = _asked_in_place(host)
                        if option not in taught or host in listed_hosts:
                            counted(nation, host, count, kind)
                for key in lists:
                    add(nation, key)
            return expected

    def learn(
        self,
        requests: Iterable[tuple[str | None, tuple, float]],
        asked: Mapping[str, set[tuple]],
        start: float | None,
        charts: Iterable[float],
        lates: Iterable[float],
        *,
        nations: Iterable[str] = (),
        live: bool = True,
        together: Mapping[tuple, int] | None = None,
        options: Iterable[str] = (),
        compared: Iterable[float] = (),
    ) -> None:
        """Move each figure towards one drawing's measurements.

        ``asked``: each nation's requests, a nation of ``nations`` not named
        there having asked for none; ``start``: its first pass's own work for
        each nation, None where a failure spoiled it; ``charts``: each chart
        drawn, at the default size; ``lates``: each chart's quotes and requests
        of its own; ``live``: whether its charts reach today; ``together``: a
        request brought by a request of many -> how many it brought (its time in
        ``requests`` being its share), a host's figure moved once for each such
        request, by its whole time; ``options``: the drawing's (``options_of``), kept with each nation's requests and
        count (batch 53.4). Only the requests of a drawing reaching today are saved.
        """
        together = together or {}
        options = frozenset(options)
        with self._lock:
            moved: set[tuple[str, float, int]] = set()
            for _nation, key, seconds in requests:
                host = host_of(key)
                many = together.get(key, 1)
                whole = seconds * many
                self._request_seconds[key] = whole
                if (host, seconds, many) in moved:  # another series of the same request of many
                    continue
                if many > 1:
                    moved.add((host, seconds, many))
                self.hosts[host] = _towards(self.hosts.get(host, _UNKNOWN_HOST_SECONDS), whole)
            for nation in {*nations, *asked}:
                keys = asked.get(nation, set())
                self._keys.setdefault((nation, live), {})[options] = set(keys)
                self._newest[(nation, live)] = options
                self._always.difference_update(keys)
                self._always.update(key for key in keys if always_asked(key))
                counts: dict[str, int] = {}
                for key in keys:
                    host = host_of(key)
                    counts[host] = counts.get(host, 0) + 1
                if live and counts:
                    self.asked[nation] = counts
                    if options:
                        self._asked_options[nation] = options
                    else:
                        self._asked_options.pop(nation, None)
            if start is not None:
                self.start = _towards(self.start, start)
            for chart in charts:
                self.chart = _towards(self.chart, chart)
            for chart in compared:
                self.compared = _towards(self.compared, chart)
            for late in lates:
                self.late = _towards(self.late, late)


def expected_text(seconds: float) -> str:
    """The time still expected, in Terry's words: "12 s", "45 s" (to 5 above 20 s), "2 min" (from about 90 s)."""
    if seconds >= _SECONDS_UP_TO:
        return f"{round(seconds / 60)} min"
    if seconds > _EXACT_SECONDS_UP_TO:
        return f"{5 * round(seconds / 5)} s"
    return f"{max(round(seconds), 1)} s"


def taken_text(seconds: float) -> str:
    """The time taken as measured: "5 s", then "1 min 35 s" (each second counts, as on a clock)."""
    whole = int(seconds)
    return f"{whole} s" if whole < _SECONDS_UP_TO else f"{whole // 60} min {whole % 60} s"


# The line's colour in both front ends, its spinner's too (batch 40.2; Terry, 2026-11-05: "drawn in fuchsia, not black").
WAIT_COLOUR = "#FF00FF"


def wait_text(left: float, taken: float) -> str:
    """The line itself: "Please wait about 12 s more (5 s so far)", or "nearly done" once the time expected has run out."""
    if left < _NEARLY_DONE_SECONDS:
        return f"Please wait, nearly done ({taken_text(taken)} so far)"
    return f"Please wait about {expected_text(left)} more ({taken_text(taken)} so far)"


# The line's colour once the tab in front is drawn: grey, as nothing is waited for (54.39).
OTHERS_COLOUR = "#808080"


def others_text(left: float) -> str:
    """The line once the tab in front has its chart (54.39): "The other tabs are being drawn, about 45 s more"."""
    more = "nearly done" if left < _NEARLY_DONE_SECONDS else f"about {expected_text(left)} more"
    return f"The other tabs are being drawn, {more}"


class Wait:
    """One drawing's wait, from before its turn to its last chart: what is left of it, and the line that says so.

    The worker drawing it calls ``began_work``, ``start_ended``, ``chart_begun``
    and ``chart_ended`` for each chart, and ``finished`` if it was not stopped.
    A front end's own thread calls ``line`` and ``remaining`` meanwhile.
    ``ahead``: what is left of the drawings before this one (the page);
    ``began``: when the wait began, where it began before this drawing (the
    window's queued one, ``then`` on the one before it); ``listed``: the
    requests each nation's chart lists before it is drawn, by nation
    (``Figures.expected_requests``, batch 53.4). ``nations``: the charts to be
    drawn, those kept as they are left out. ``front`` (54.39): the chart of the tab in front, which the line
    counts to; not among ``nations``, it is kept, and nothing is waited for;
    None: the line counts to the last chart. ``pass_first``: the nations'
    first pass comes before the front chart (an automatic start), not after it
    (``pass_begun``). ``finds_end``: a blank End is to be found before the
    front chart, from the nations' policy targets (``plotting.resolve_end``).
    The worker then calls ``front_shown`` too.
    """

    def __init__(
        self,
        figures: Figures,
        nations: Iterable[str],
        pixels: int,
        *,
        quotes: bool = False,
        side_by_side: bool = True,
        live: bool = True,
        options: Iterable[str] = (),
        listed: Mapping[str, Iterable[tuple]] | None = None,
        ahead: Callable[[], float] | None = None,
        began: float | None = None,
        front: str | None = None,
        pass_first: bool = True,
        finds_end: bool = False,
    ) -> None:
        self.began = time.monotonic() if began is None else began
        self.then: Callable[[], float] | None = None  # what is left of a drawing queued behind this one (the window)
        self._figures = figures
        self._nations = list(nations)
        self._pixels = pixels
        self._quotes = quotes
        # With the requests made in a first pass of their own, a chart finds
        # them kept; else (one nation, its start given, ``plotting._download_side_by_side``) each chart makes them itself.
        self._side_by_side = side_by_side
        self._live = live
        self._first = _ASKED_FIRST if _ASKED_FIRST in self._nations else None  # its FRED series asked before the others
        self._options = frozenset(options)  # those that add requests to a nation's chart (``options_of``)
        # The requests each nation's chart lists before it is drawn (``plotting.listed_ahead``, batch 53.4).
        self._listed = {nation: tuple(keys) for nation, keys in (listed or {}).items()}
        self._ahead = ahead
        self._lock = threading.Lock()
        self._expected = figures.expected_requests(self._nations, live, self._options, self._listed)
        self._start_own = figures.start * len(self._nations)
        self._front = front
        self._counts_to_front = front is not None and front in self._nations
        self._others = front is not None and not self._counts_to_front  # the tab in front has its chart; the others are being drawn
        self._front_at: float | None = None  # when the front chart was shown
        self._pass_first = pass_first
        self._finds_end = finds_end  # until the first chart is begun
        self._pass_requests = 0  # the drawing's requests before its first pass began
        self._pass_began: float | None = None
        self._charts_left = list(self._nations)  # those still to be drawn, the one under way among them
        late = figures.late if quotes else 0.0
        self._chart_times = {nation: figures.chart_seconds(pixels, nation) + late for nation in self._nations}
        self._drawing_now: str | None = None
        self._downloads: _Drawing | None = None
        self._seen = 0  # requests of ``_downloads`` already taken off ``_expected``
        self._in_start = False
        self._in_chart = False
        self._step_began = 0.0  # when the start or the chart under way began
        self._progress_at = 0.0  # when the last request or step ended
        self._step_requests = 0.0  # seconds of requests in the chart under way
        self._step_quotes = 0.0  # the drawing's quote seconds when the chart under way began
        self._step_requests_seen = 0
        self._measured_start: float | None = None
        self._measured_charts: list[float] = []
        self._measured_compared: list[float] = []
        self._measured_lates: list[float] = []
        self._left_behind = False  # stopped for other choices (``leave_behind``)
        self._shown: float | None = None
        self._shown_at = 0.0
        # The record (53.1): whether its summary goes to the message log (the page's ``?wait_record``; the variable's
        # file adds it too); each figure shown, (seconds since the wait began, the figure); the plan at the turn;
        # when the turn came and the first pass ended; each chart's whole time.
        self.recording = record_file() is not None
        self._shown_log: list[tuple[float, float]] = []
        self._plan: dict | None = None
        self._turn_at: float | None = None
        self._start_ended_at: float | None = None
        self._chart_walls: list[float] = []
        self._record: dict | None = None

    @classmethod
    def of_config(
        cls,
        figures: Figures,
        config: PlotConfig,
        nations: Iterable[str],
        *,
        listed: Mapping[str, Iterable[tuple]] | None = None,
        ahead: Callable[[], float] | None = None,
        began: float | None = None,
        front: str | None = None,
        pass_first: bool | None = None,
        finds_end: bool = False,
    ) -> Wait:
        """The wait for drawing ``config``, the charts of ``nations``: the quotes by the refresh's own rule (they reach the chart or not);
        ``listed``: the requests its charts list before they are drawn (``plotting.listed_ahead``, batch 53.4);
        ``front``, ``pass_first``, ``finds_end``: as ``Wait`` takes them, the pass first by default where the start is automatic."""
        nations = list(nations)
        if pass_first is None:
            pass_first = config.start is None or front is None
        # A first pass of the charts it is made for: all of them, or those after the front one (``redraw.draw_charts``).
        passed = [nation for nation in nations if pass_first or nation not in (front, COMPARE_KEY)]
        return cls(
            figures,
            nations,
            config.width_px * config.height_px,
            quotes=config.refresh_brings_nothing is None,
            side_by_side=(config.start is None and pass_first) or len(passed) >= 2,
            live=config.end >= pd.Timestamp.today().normalize(),
            options=options_of(config),
            listed=listed,
            ahead=ahead,
            began=began,
            front=front,
            pass_first=pass_first,
            finds_end=finds_end,
        )

    # -- what the worker reports ---------------------------------------------

    def began_work(self, downloads: _Drawing) -> None:
        """The drawing's turn has come: what it should download is judged again, a drawing before it having perhaps kept them."""
        expected = self._figures.expected_requests(self._nations, self._live, self._options, self._listed)
        now = time.monotonic()
        with self._lock:
            self._expected = expected
            self._downloads = downloads
            self._seen = 0
            self._in_start = self._pass_first
            self._step_began = self._progress_at = now
            self._turn_at = now
            if self._pass_first:
                self._pass_began = now
            self._plan = {
                "hosts": {host: [len(waiting), round(_host_seconds(host, waiting), 3)] for host, waiting in expected.items()},
                "downloads": round(self._downloads_left(), 3),
                "start": round(self._start_own, 3),
                "charts": round(self._charts_time(), 3),
            }
        self._plan["wait"] = round(self.front_remaining(now) if self._counts_to_front else self.own_remaining(now), 3)

    def only(self, nations: Iterable[str]) -> None:
        """Of the charts counted, ``nations`` alone are to be drawn: the others, their dates found, are kept as they stand (54.39)."""
        nations = set(nations)
        with self._lock:
            self._nations = [each for each in self._nations if each in nations]  # the others' requests are not learned as none
            self._charts_left = [each for each in self._charts_left if each in nations]
            self._expected = {
                host: [each for each in waiting if each[0] is None or each[0] in nations] for host, waiting in self._expected.items()}

    def pass_begun(self) -> None:
        """The nations' first pass is begun, after the front chart (54.39): the other charts' requests, side by side."""
        now = time.monotonic()
        with self._lock:
            self._take_requests(now)
            self._pass_requests = len(self._downloads.requests) if self._downloads is not None else 0
            self._in_start = True
            self._step_began = self._progress_at = self._pass_began = now

    def front_shown(self) -> None:
        """The tab in front has its chart in its final form (54.39): from now on the line speaks of the other tabs."""
        with self._lock:
            self._counts_to_front = False
            self._others = True
            self._front_at = time.monotonic()
            self._shown = None  # a new count, not the last one's going down

    def start_ended(self) -> None:
        """The first pass has ended: the End and the start are known, its requests made."""
        now = time.monotonic()
        with self._lock:
            self._take_requests(now)
            downloads = self._downloads
            if downloads is not None and not downloads.failed and self._nations:
                own = now - self._step_began - downloads_seconds(measured_requests(downloads, self._pass_requests), self._first)
                self._measured_start = max(own, 0.0) / len(self._nations)
            if self._side_by_side:
                self._expected = {}  # what was not asked for is not needed now
            self._in_start = False
            self._progress_at = now
            self._start_ended_at = now

    def chart_begun(self, nation: str) -> None:
        """One nation's chart is begun; its requests are named as its own (``http.asking_for``), on the worker's thread."""
        asking_for(nation)
        now = time.monotonic()
        with self._lock:
            self._take_requests(now)
            self._in_chart = True
            self._finds_end = False
            self._drawing_now = nation
            self._step_began = self._progress_at = now
            self._step_requests_seen = len(self._downloads.requests) if self._downloads is not None else 0
            self._step_quotes = self._downloads.quote_seconds if self._downloads is not None else 0.0

    def chart_ended(self, drawn: bool) -> None:
        """The chart under way has ended. ``drawn`` False: its source failed, and its time teaches nothing."""
        asking_for(None)
        now = time.monotonic()
        with self._lock:
            self._take_requests(now)
            downloads = self._downloads
            if drawn and downloads is not None:
                requests = sum(seconds for _nation, _key, seconds in downloads.requests[self._step_requests_seen:])
                quotes = downloads.quote_seconds - self._step_quotes
                own = max(now - self._step_began - requests - quotes, 0.0)
                measured = self._measured_compared if self._drawing_now == COMPARE_KEY else self._measured_charts
                measured.append(own / _size_factor(self._pixels))
                if self._quotes:
                    # A request of its own a chart makes because no first pass made it counts under the downloads, as expected.
                    self._measured_lates.append((requests if self._side_by_side else 0.0) + quotes)
            if self._drawing_now in self._charts_left:
                self._charts_left.remove(self._drawing_now)
            elif self._charts_left:
                self._charts_left.pop(0)
            self._in_chart = False
            self._drawing_now = None
            self._progress_at = now
            self._chart_walls.append(now - self._step_began)

    def finished(self) -> None:
        """The drawing has ended and was not stopped: the figures move towards what it measured; its record kept (53.1)."""
        downloads = self._downloads
        if downloads is None:
            return
        self._record = self._made_record(time.monotonic(), downloads)
        where = record_file()
        if where is not None:
            try:
                with _record_lock, where.open("a", encoding="utf-8") as file:
                    file.write(json.dumps(self._record, separators=(",", ":")) + "\n")
            except OSError as failure:  # the drawing is not spoiled by its record
                print(f"  Note: the wait line's record not written to {where}: {failure}")
        self._figures.learn(
            downloads.requests,
            downloads.asked,
            self._measured_start,
            self._measured_charts,
            self._measured_lates,
            nations=self._nations,
            live=self._live,
            together=downloads.together,
            options=self._options,
            compared=self._measured_compared,
        )

    def leave_behind(self) -> None:
        """The front end has stopped the drawing, its choices changed (batch 54.9): only the step under way is left of it (``own_remaining``).

        Its tab in front already drawn (54.39), nobody was waiting, so the
        time so far starts from here, for the drawing that takes its place too.
        """
        with self._lock:
            if self._others and not self._left_behind:
                self.began = time.monotonic()
                self._shown = None
            self._left_behind = True

    @property
    def counts_others(self) -> bool:
        """Whether the line speaks of the other tabs, the one in front drawn (54.39): grey in both front ends (``OTHERS_COLOUR``)."""
        with self._lock:
            return self._others and not self._left_behind

    # -- what the front ends ask ---------------------------------------------

    def _take_requests(self, now: float) -> None:
        """Take the requests that have ended off what is expected; the caller holds the lock."""
        downloads = self._downloads
        if downloads is None:
            return
        ended = downloads.requests[self._seen:]
        for nation, key, _seconds in ended:
            waiting = self._expected.get(host_of(key))
            if not waiting:
                continue
            # By its key where known; else one counted of the nation asking (one asked before any nation was named,
            # of the nation whose requests are asked first), or of any; of its own kind first (``_ALONE``).
            asking = nation if nation is not None else self._first
            host = host_of(key)
            kind = _ALONE if answered_together(host, key) == 1 < answered_together(host) else None
            at = next((index for index, (_each, each, _time) in enumerate(waiting) if each == key), None)
            for wanted in ((asking, kind), (asking, ...), (..., kind), (..., ...)):
                if at is None:
                    at = next((index for index, (each_nation, each, _time) in enumerate(waiting)
                               if each in (None, _ALONE) and wanted[0] in (..., each_nation) and wanted[1] in (..., each)), None)
            if at is not None:
                del waiting[at]
        if ended:
            self._seen += len(ended)
            self._progress_at = now

    def _downloads_left(self) -> float:
        """The expected requests still to end, as the first pass makes them (``downloads_seconds``)."""
        return downloads_seconds(self._expected, self._first)

    def _charts_time(self) -> float:
        """The charts still to be drawn, the one under way whole among them; the caller holds the lock."""
        return sum(self._time_of(nation) for nation in self._charts_left)

    def _time_of(self, nation: str | None) -> float:
        """One chart's expected time: its figure's; once nations' charts of this drawing have been drawn, a nation's as theirs took (54.39)."""
        expected = self._chart_times.get(nation, 0.0)
        if nation in self._chart_times and nation != COMPARE_KEY and self._measured_charts:
            return max(sum(self._measured_charts) / len(self._measured_charts) * _size_factor(self._pixels), 0.0)
        return expected

    def _end_seconds(self) -> float:
        """What finding a blank End asks for (``finds_end``): the U.S. chart's FRED series, asked together first, then a request for each other nation, side by side; the caller holds the lock."""
        ahead = {host: [each for each in waiting if each[0] == self._first and answered_together(host, each[1]) > 1]
                 for host, waiting in self._expected.items()}
        one_each: dict[str | None, float] = {}
        for waiting in self._expected.values():
            for nation, _key, seconds in waiting:
                if nation not in (self._first, COMPARE_KEY):
                    one_each.setdefault(nation, seconds)
        return downloads_seconds(ahead, self._first) + max(one_each.values(), default=0.0)

    def whole(self) -> float:
        """This drawing's whole wait, as it stands, with nothing yet done, to its front chart where it has one: for a drawing queued behind another."""
        if self._front is not None:
            return self.front_remaining()
        with self._lock:
            return self._start_own + self._downloads_left() + self._charts_time()

    def front_remaining(self, now: float | None = None) -> float:
        """The seconds still expected until the tab in front has its chart (54.39): what must come before it, its own downloads, and its drawing; 0 once it has."""
        now = time.monotonic() if now is None else now
        with self._lock:
            if not self._counts_to_front:
                return 0.0
            self._take_requests(now)
            in_step = now - self._progress_at if self._downloads is not None else 0.0
            own = self._time_of(self._front)
            if self._pass_first and (self._downloads is None or self._in_start):
                return max(self._start_own + self._downloads_left() - in_step, 0.0) + own
            mine = {host: [each for each in waiting if each[0] == self._front] for host, waiting in self._expected.items()}
            before = max(self._end_seconds() - in_step, 0.0) if self._finds_end else 0.0
            return before + max(downloads_seconds(mine, self._first) + own - (in_step if self._in_chart else 0.0), 0.0)

    def remaining(self, now: float | None = None) -> float:
        """The seconds still expected before this wait is over, never below 0: the drawings ahead, its own (to its front chart
        while the line counts to it, 54.39), one queued behind."""
        now = time.monotonic() if now is None else now
        ahead = self._ahead if self._downloads is None else None
        before = ahead() if ahead is not None else 0.0
        own = self.front_remaining(now) if self._counts_to_front and not self._left_behind else self.own_remaining(now)
        return before + own + (self.then() if self.then is not None else 0.0)

    def before_next(self, now: float | None = None) -> float:
        """What another visitor's drawing waits for of this one, ahead of it (54.39): its front chart, or, that drawn, the chart under way, after which it steps aside."""
        if self._front is None or self._left_behind:
            return self.own_remaining(now)
        if self._counts_to_front:
            return self.front_remaining(now)
        now = time.monotonic() if now is None else now
        with self._lock:
            under_way = self._time_of(self._drawing_now) if self._in_chart else 0.0
            return max(under_way - (now - self._progress_at), 0.0)

    def own_remaining(self, now: float | None = None) -> float:
        """This drawing's own part of the wait; each step's time counted down while it runs. What a drawing behind this one counts of it, so none is counted twice."""
        now = time.monotonic() if now is None else now
        with self._lock:
            self._take_requests(now)
            in_step = now - self._progress_at
            if self._left_behind:
                if self._downloads is None:
                    return 0.0
                # The requests under way, one to a host at most, or the chart being drawn: it stops at its next request.
                step = max((waiting[0][2] for waiting in self._expected.values() if waiting), default=0.0)
                chart = min(self._time_of(self._drawing_now), _STOP_SECONDS) if self._in_chart else 0.0
                return max(max(step, chart) - in_step, 0.0)
            downloads = self._downloads_left()
            charts = self._charts_time()
            to_come = self._start_own if self._pass_began is None else 0.0  # the first pass's own work, where it comes after the front chart
            if self._downloads is None:  # its turn has not come
                left = self._start_own + downloads + charts
            elif self._in_start:
                left = max(self._start_own + downloads - in_step, 0.0) + charts
            elif self._in_chart:
                under_way = self._time_of(self._drawing_now)
                left = max(downloads + under_way - in_step, 0.0) + max(charts - under_way, 0.0) + to_come
            else:
                left = downloads + charts + to_come
        return left

    def line(self, now: float | None = None) -> str:
        """The line to show now: the figure counts down steadily, drops at once, and rises only on a real jump."""
        now = time.monotonic() if now is None else now
        worked_out = self.remaining(now)
        if self._shown is None:
            shown = worked_out
        else:
            counted = max(self._shown - (now - self._shown_at), 0.0)
            rise_needed = max(_JUMP_SECONDS, _JUMP_SHARE * counted)
            shown = worked_out if worked_out < counted or worked_out > counted + rise_needed else counted
        self._shown, self._shown_at = shown, now
        self._shown_log.append((now - self.began, shown))
        return others_text(shown) if self.counts_others else wait_text(shown, now - self.began)

    # -- the record (batch 53.1) -----------------------------------------------

    def _made_record(self, now: float, downloads: _Drawing) -> dict:
        """This drawing's record (``record``), at its end ``now``."""
        hosts: dict[str, list] = {}
        for _nation, key, seconds in downloads.requests:
            count_and_seconds = hosts.setdefault(host_of(key), [0, 0.0])
            count_and_seconds[0] += 1
            count_and_seconds[1] += seconds
        turn = self._turn_at if self._turn_at is not None else self.began
        first_pass = (self._start_ended_at - self._pass_began) if self._start_ended_at is not None and self._pass_began is not None else None
        with self._lock:
            shown_log = list(self._shown_log)
            plan = dict(self._plan or {})
            chart_walls = list(self._chart_walls)
        if shown_log:
            expected = shown_log[0][1]
        else:  # no line was shown (a drawing over within the page's first look): the estimate at its turn
            expected = (turn - self.began) + plan.get("wait", 0.0)
        return {
            "when": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            "nations": [nation for nation in self._nations if nation not in PRIVATE_KEYS],
            "pixels": self._pixels,
            "live": self._live,
            "quotes": self._quotes,
            "side_by_side": self._side_by_side,
            "expected": round(expected, 3),
            # To the chart of the tab in front, which the first figure counts to (54.39); the whole drawing beside it.
            "taken": round((now if self._front_at is None else self._front_at) - self.began, 3),
            "whole": round(now - self.began, 3),
            "turn": round(turn - self.began, 3),
            "plan": plan,
            "measured": {
                "hosts": {host: [count, round(seconds, 3)] for host, (count, seconds) in sorted(hosts.items())},
                "downloads": round(downloads_seconds(measured_requests(downloads), self._first), 3),
                "first_pass": None if first_pass is None else round(first_pass, 3),
                "start": None if self._measured_start is None else round(self._measured_start * len(self._nations), 3),
                "charts": round(sum(chart_walls), 3),
                "chart_each": [round(wall, 3) for wall in chart_walls],
                "failed": len(downloads.failed),
            },
            "shown": [[round(at, 2), round(figure, 2)] for at, figure in shown_log],
        }

    def record(self) -> dict | None:
        """The drawing's record once it has ended (``finished``), else None.

        ``expected``: the line's first figure; ``taken``: from the wait's start
        to the front chart shown (54.39; to the drawing's end where it has none),
        ``whole``: to the drawing's end; ``plan``: at its turn, the downloads expected by
        host ([requests, seconds]), the longest host's, the first pass's own
        work and the charts'; ``measured``: the same as they were, the first
        pass whole (its downloads in it) and each chart whole; ``shown``: each
        figure the line showed, [seconds since the wait began, the figure].
        """
        return self._record

    def record_line(self) -> str:
        """The record in a line of the message log: what was expected and what was taken, by part, and the line's figures."""
        record = self._record
        if record is None:
            return ""
        plan, measured = record["plan"], record["measured"]

        def longest(hosts: Mapping[str, list]) -> str:
            if not hosts:
                return "none"
            host, (count, seconds) = max(hosts.items(), key=lambda item: item[1][1])
            return f"{host} {count} in {seconds:.1f} s"

        figures, next_at = [], 0.0
        for at, figure in record["shown"]:
            if at >= next_at:
                figures.append(f"{figure:.0f}")
                next_at = at + _SUMMARY_EVERY_SECONDS
        first_pass = measured["first_pass"]
        return (
            f"Wait line's record (53.1): expected {record['expected']:.0f} s, taken {record['taken']:.1f} s"
            f"{f', {record['turn']:.0f} s of it for its turn' if record['turn'] >= 1.0 else ''}"
            f"{f' to the tab in front, {record['whole']:.1f} s to the last' if record['whole'] > record['taken'] else ''}. "
            f"Downloads expected {plan.get('downloads', 0.0):.1f} s (the longest {longest(plan.get('hosts', {}))}), "
            f"the first pass took {'?' if first_pass is None else f'{first_pass:.1f}'} s "
            f"(the longest {longest(measured['hosts'])}); "
            f"the first pass's own work expected {plan.get('start', 0.0):.1f} s; "
            f"the charts expected {plan.get('charts', 0.0):.1f} s, taken {measured['charts']:.1f} s. "
            f"Shown every {_SUMMARY_EVERY_SECONDS} s: {', '.join(figures) or 'nothing'}.\n"
        )
