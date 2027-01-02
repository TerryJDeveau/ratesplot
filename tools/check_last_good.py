#!/usr/bin/env python3
"""Batch 20: a source that fails is drawn from its last good copy, and the drawing says so.

Made-up data in each source's own format (``tools/synthetic_sources.py``) answers every
request through the program's real download path: requests' ``Session.get`` and urllib's
``urlopen`` are replaced, and the program's own cache (``http._cached``) is left as it is, so
the copies are written and read as on a user's machine, into a temporary folder. The same
charts are drawn three times:

1. every source answers: the charts drawn, and a copy kept of every download;
2. every source fails as sources were seen to fail (FRED and Statistics Canada with their
   outage pages of 2026-10-21, the Bundesbank with its bot check, the rest refusing the
   connection): each chart must come out byte for byte as in pass 1, and the drawing must
   name each source it drew from a copy; the web page's drawing (``web._draw``) too;
3. the same failures without the copies: the program as it was before batch 20, which
   cannot draw them all (the difference the copies make). What it draws from the baked
   history alone must stop: no curve on the right axis keeps its last value for more than
   ``joins.MACRO_CARRY_LIMIT`` (Canada's debt, left with its history to 1994, ran on flat
   to the day before 2026-10-21). The Bank of England's series, the Bank of Canada's,
   FRED's, the ECB's, Eurostat's, the ONS's and Statistics Canada's tables, baked (batch
   19.2; a synthetic bake here), are drawn to the bake's last date, each named with that
   date in its source's one warning (19.4: one per source per drawing, the cause once, its
   series grouped by how far their bake reaches; in pass 2 the copies are listed in it the
   same way); Statistics Canada is asked only for its tables' recent parts
   (WDS), never the CMHC mortgage rate, which is drawn from its bake unasked. The
   Bundesbank's too, but its bot check is named once, after its first request, the only
   one it is sent in the drawing (its other series drawn from their bake unasked). The
   UK's chart is drawn once more without the ONS's bake (as before 19.2's ONS stage):
   its national debt, drawn to 2016 without the gross debt, must stop and is named
   without "(pre-1975)".

In passes 2 and 3 every request is counted: within one drawing each failing source is
asked once (Terry, 2026-10-21: the program must not become a nuisance to the servers; the
trial pass of an automatic start and the real pass asked each failing source again
before). Since batch 19.3 a source answering with an outage page or a bot check, or
refusing the connection, is asked nothing more in the drawing after its first request,
which is not retried (only a connection dropped part way or a server error is asked once
more): every series of it is then drawn from its copy or its bake, as if it had been asked.

First (batch 41.2), the copies pruned, in a made-up folder: a copy replaced by one of the
same request from a later start removed, by the pass when the copies are turned on and at
once when a later copy is kept; a copy with no later one kept however old; a whole series,
a feed, a damaged copy and a fresh temporary file left alone.

Last in pass 2 (9.15, decision 183 (6)), Statistics Canada's bake as the daily job runs it, without
copies: with every table's ZIP meeting Cloudflare's check, each table is read whole from the WDS, the
files the same byte for byte as from the ZIPs, a note per table, the host not marked down for the day;
with the WDS checked too, nothing is baked, the host is marked down, and nothing more is asked.

Usage (from the project root)::

    python tools/check_last_good.py
    python tools/check_last_good.py --keep   # a failed check keeps the run's temporary folders

The exit code is 1 if any check fails. No network is used. The run's four folders in
Temp (about 30 MB) are removed at its end, and ``ratesplot_…`` folders more than a day old
at its start (``tools/temp_folders.py``, batch 41.1).
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import pickle
import re
import shutil
import sys
import time
from collections import Counter
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import matplotlib.dates as mdates  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import requests  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

import synthetic_sources  # noqa: E402
import temp_folders  # noqa: E402
from ratesplot import bake, baked, cdn_data, cli, http  # noqa: E402
from ratesplot import web  # noqa: E402  (imported first: it turns on the page's caches, undone below)
from ratesplot.console import this_thread_output_to  # noqa: E402
from ratesplot.frontend import png_bytes  # noqa: E402
from ratesplot.joins import MACRO_CARRY_LIMIT  # noqa: E402
from ratesplot.plotting import COUNTRIES, build_figure, resolve_start  # noqa: E402

# The charts: the defaults (automatic start); every nation with the rates on the yield axis;
# levels of government per capita. The end pinned before the synthetic series end.
CASES = {
    "default": ["--nations:ca,us", "--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--e:2026-09-01"],
    # The UK's net debt asked for (batch 10.4: gross alone by default), so its fallback stays tested.
    # The former defaults it leaned on (batch 54.19) after its first token, which UK_RATES drops.
    "rates": ["--gdp", "--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--uk:mortgages:2f,3f,5f,svr,tracker", "--ger:mortgages:1-5,5-10,over10", "--interest", "--yield", "--na:ca,us,gb,de", "--e:2026-09-01", "-s:2000", "--policy", "--mo", "--sp", "--uk:agg:gross,net"],
    "levels": ["--no-label", "-c", "-u", "--e:2026-09-01", "-s:1990", "--debt:fp", "-p"],
}

# The FRED series the "rates" case draws (batch 19.2): in pass 3 each from its bake, named. Not
# Canada's GDP (NGDPSAXDCCAQ) since 19.2's Statistics Canada stage: Statistics Canada's GDP is drawn
# from its own bake when it fails, so FRED's copy, the fallback for a table that cannot be had, is not asked.
# Since batch 50.2 (decision 189) the default terms 1m 3m 1y 3y 10y 30y r30, and the 2-year for the 10y-2y
# spread; not the 5-year, a default before.
FRED_DRAWN_IN_RATES = (
    "DGS1MO", "DGS3MO", "DGS1", "DGS2", "DGS3", "DGS10", "DGS30", "DFII30", "FEDFUNDS", "DFEDTARL", "DFEDTARU",
    "MORTGAGE30US", "GFDEBTN", "SLGSDODNS", "GDP", "A180RC1Q027SBEA",
)
# The ECB series the "rates" case draws (batch 19.2): Germany's policy rate (fixed, then the minimum
# bid) and its three mortgage bands, asked for since the made-up bake ends months ago; not EONIA or €STR (the
# market rate), nor its year-end debt, drawn before 2000 alone and from its bake, never asked for (54.33).
ECB_DRAWN_IN_RATES = (
    "FM.B.U2.EUR.4F.KR.MRR_FR.LEV", "MIR.M.DE.B.A2C.I.R.A.2250.EUR.N",
    "MIR.M.DE.B.A2C.O.R.A.2250.EUR.N", "MIR.M.DE.B.A2C.P.R.A.2250.EUR.N",
)
# The series the "rates" case draws whose source has stopped (19.3, declared in ``rates``): FRED's fed funds
# target to 2008 and the ECB's minimum bid rate; each drawn from its bake alone, never asked, never named.
STOPPED_IN_RATES = {"FRED": "DFEDTAR", "ECB": "FM.B.U2.EUR.4F.KR.MRR_MBR.LEV"}
# The Eurostat series the "rates" case draws (batch 19.2): Germany's quarterly debt, its interest (the
# annual figures, then the quarters) and its GDP, each of general government; not the levels or population.
EUROSTAT_DRAWN_IN_RATES = ("gov_10q_ggdebt.S13", "gov_10q_ggnfa.S13", "gov_10dd_edpt1.D41PAY.S13", "namq_10_gdp")
# Statistics Canada's tables the "rates" case draws: interest, GDP, debt (not population, nor the CMHC rate).
STATCAN_DRAWN_IN_RATES = ("10100015", "36100104", "36100467")
# The ONS series the "rates" case draws (batch 19.2): the UK's gross and net debt, its interest and its GDP;
# not the levels or population.
ONS_DRAWN_IN_RATES = ("BKPX", "HF6W", "NMYX", "YBHA")
# The UK's chart of the "rates" case, drawn again in pass 3 without the ONS's bake.
UK_RATES = ["--na:gb", *CASES["rates"][1:]]
# The cases every source of which is baked (batch 19.2): in pass 3 drawn from the bake alone, byte for byte
# as in pass 1 (the synthetic bake reaches past what they draw). "levels" since Statistics Canada's stage:
# Canada's levels and population from its tables, the U.S.' from FRED's series.
DRAWN_FROM_THE_BAKE_ALONE = ("levels",)

# The pages measured on 2026-10-21 (their heads; the program reads only the start and title).
FRED_PAGE = (
    b"<!doctype html>\n<html lang=\"en\">\n<head>\n    <title>Site Maintenance | St. Louis Fed<</title>\n"
    b"</head><body>Site maintenance</body></html>"
)
STATCAN_PAGE = (
    b"<!--Last modified Dec 16, 2021-->\r\n\r\n\r\n<!DOCTYPE html>\r\n<html>\r\n<head>\r\n"
    b"    <title>Statistics Canada - We're sorry! The website is currently unavailable</title>\r\n"
    b"</head><body></body></html>"
)

failures = 0


def check(name: str, ok: bool, detail: object = "") -> None:
    global failures
    failures += not ok
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + (f"  {detail}" if detail != "" else ""))


class _Answer:
    """What ``urllib.request.urlopen`` returns, for ``http.fetch_fred_csv``."""

    def __init__(self, body: bytes) -> None:
        self.body = body
        self.headers: dict[str, str] = {}

    def read(self) -> bytes:
        return self.body

    def __enter__(self) -> _Answer:
        return self

    def __exit__(self, *_exc) -> bool:
        return False


def _page(url: str, body: bytes, *, at: str | None = None) -> requests.Response:
    response = requests.Response()
    response._content = body
    response.status_code = 200
    response.encoding = "utf-8"
    response.url = at or url
    return response


def answering_get(_session, url, params=None, **_kwargs) -> requests.Response:
    """Every source answers, from the synthetic data (a source with none refuses, as offline)."""
    try:
        response = synthetic_sources.synth(("get", url, tuple(sorted((params or {}).items()))))
    except KeyError as exc:
        raise requests.ConnectionError(f"no synthetic answer: {exc}") from None
    response.url = url
    return response


def answering_urlopen(url, timeout=None) -> _Answer:
    # The series' whole synthetic answer, whatever date it is asked from (``&cosd=``, batch 19.2). Several series asked
    # together (batch 54.8 (a)): a zip, as FRED sends, with a CSV for each (FRED's has one for each frequency).
    ids = url.split("?id=", 1)[1].split("&", 1)[0].split(",")
    if len(ids) == 1:
        return _Answer(synthetic_sources.fred(ids[0]).to_csv(index=False).encode())
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as archive:
        archive.writestr("README.txt", "FRED Graph Observations")
        for series_id in ids:
            archive.writestr(f"{series_id}.csv", synthetic_sources.fred(series_id).to_csv(index=False))
    return _Answer(packed.getvalue())


# Requests made to failing sources, by (how it failed, address, parameters); reset per drawing.
asked: Counter = Counter()


def failing_get(_session, url, params=None, **_kwargs) -> requests.Response:
    """Every source fails, each as such sources were seen to."""
    host = urlsplit(url).netloc
    request = (url, tuple(sorted((params or {}).items())))
    if host == "www150.statcan.gc.ca":
        asked[("page", *request)] += 1
        return _page(url, STATCAN_PAGE)
    if host == "api.statistiken.bundesbank.de":
        asked[("page", *request)] += 1
        return _page(url, b"<html>challenge</html>", at=f"https://{host}/.enodia/challenge?redirect=x")
    asked[("refused", *request)] += 1
    raise requests.ConnectionError(f"{host}: cut off by check_last_good")


def failing_urlopen(url, timeout=None) -> _Answer:
    asked[("page", url, ())] += 1
    return _Answer(FRED_PAGE)


def _fresh_request(request: tuple) -> bool:
    """Whether a request ``asked`` counted is one never answered by a young copy (batch 54.8 (b), safeguard 1): a policy rate's, an announcement's."""
    _how, url, params = request
    if urlsplit(url).netloc == "fred.stlouisfed.org":
        ids = url.split("?id=", 1)[1].split("&", 1)[0].split(",")
        return all(series_id in http._fresh_fred_series or any(key[:2] == ("fred", series_id) for key in http._fresh_keys)
                   for series_id in ids)
    return any(key[0] != "fred" and key[1:] == (url, params) for key in http._fresh_keys)


def check_young_copies(first: dict[str, dict[str, bytes]]) -> None:
    """Batch 54.8 (b): a copy younger than its source's span answers in place of its request, and the drawing names it; the policy rates and the banks' announcements still asked; none after a Refresh."""
    print("[last good] pass 1b: every source fails, but the copies are young (54.8 (b))")
    requests.Session.get = failing_get  # type: ignore[assignment]
    urllib.request.urlopen = failing_urlopen  # type: ignore[assignment]
    asked.clear()
    forget_day_marks()
    pngs, not_drawn, copies, log, _flat = draw(CASES["default"])
    check("young copies: the default charts drawn as in pass 1, byte for byte, nothing asked",
          not not_drawn and pngs == first["default"] and not asked, (sorted(asked), not_drawn))
    used = [line for line in log.splitlines() if line.startswith("Copies kept on disk used again")]
    check("young copies: none named a failure's copy, no warning; one line naming those used again, the oldest's time (safeguard 3)",
          not copies and not source_warnings(log) and len(used) == 1 and " UTC: " in used[0] and "FRED" in used[0],
          (copies, used))
    asked.clear()
    forget_day_marks()
    pngs, not_drawn, copies, log, _flat = draw(CASES["rates"])
    others = sorted(request[1] for request in asked if not _fresh_request(request))
    check("young copies: with --policy, every chart drawn as in pass 1; only the policy rates asked, their copies named (safeguard 1)",
          not not_drawn and pngs == first["rates"] and bool(asked) and not others and bool(copies),
          (others, not_drawn, copies))
    keys = [pickle.loads(path.read_bytes())[0] for path in http._copies_folder.glob("*.pickle")]
    fred = next(key for key in keys if key[0] == "fred" and not http._fresh(key))
    eurostat = next(key for key in keys if http.host_of(key) == "ec.europa.eu")
    check("young copies: the wait line counts such a request kept (safeguard 6)", http.download_is_kept(fred), fred)
    with http.asked_fresh():
        check("young copies: never under asked_fresh (safeguard 1)", http._young_copy(fred) is None)
    hour = http.REUSE_SECONDS
    http.REUSE_SECONDS = 0
    try:
        check("young copies: one past its span not used, a monthly source's of the same age still used (safeguard 2)",
              http._young_copy(fred) is None and http._young_copy(eurostat) is not None, (fred, eurostat))
    finally:
        http.REUSE_SECONDS = hour
    # As Refresh and the automatic refresh do (safeguard 4): every request whose copy was kept before them asked again,
    # but a monthly or slower source's, within its span (54.22, decision 235).
    http.forget_downloads_older_than(http.REUSE_SECONDS)
    check("young copies: after a Refresh none used again (safeguard 4) but a monthly source's, within its span (decision 235)",
          not http.download_is_kept(fred) and http._young_copy(fred) is None and http._young_copy(eurostat) is not None)
    # Past that span too, from here on, so pass 2 meets every source's failure as before.
    http._LONGER_REUSE_SECONDS = 0
    check("young copies: that one past its span not used either", http._young_copy(eurostat) is None)


def check_asked_once(name: str) -> None:
    """A drawing's requests to failing sources: each host asked once, as each fails as unavailable (19.3), and not again."""
    by_host = Counter()
    for request, count in asked.items():
        by_host[urlsplit(request[1]).netloc] += count
    again = {host: count for host, count in by_host.items() if count > 1}
    check(f"{name}: each failing source asked once in the drawing (19.3)", bool(asked) and not again,
          again or f"{len(by_host)} hosts, {sum(by_host.values())} attempts")


# A source's warning at a drawing's end (19.4), one per source and cause:
#   "  Warning: FRED: WHY. 13 series drawn from their baked history: DGS2, DGS10 to 2026-10-21; GDP to 2026-04-01.
#    Drawn from their last good copies, downloaded 2026-10-21 18:30 UTC: Treasury yields; debt, GDP, and interest."
_BAKED_PART = re.compile(r"\d+ series drawn from (?:its|their) baked history: (.*?\d{4}-\d{2}-\d{2})\.(?= |$)")
_COPIES_PART = re.compile(
    r"Drawn from (?:its last good copy|their last good copies), downloaded \d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC: (.*?)\.(?= Drawn from | Stand-ins asked |$)"
)
# Batch 49: what the stand-ins gave, the warning's last sentence.
_STAND_INS_PART = re.compile(r" Stand-ins asked for newer periods: (.*)\.$")


def forget_day_marks() -> None:
    """Forget the day's marks of a host down (batch 49), and the failures held for ten minutes (54.39 (b)), so a case meets its failures as a fresh day's drawing, as it did before."""
    http._down_today.clear()
    http.ask_failed_again()
    if http._copies_folder is not None:
        (http._copies_folder / http.DOWN_TODAY_FILE).unlink(missing_ok=True)


def source_warnings(log: str) -> dict[str, list[str]]:
    """Each source's warning lines in a drawing's log (19.4), by the source's name."""
    found: dict[str, list[str]] = {}
    for line in log.splitlines():
        if line.startswith("  Warning: ") and (_BAKED_PART.search(line) or _COPIES_PART.search(line)):
            found.setdefault(line[len("  Warning: "):].split(": ", 1)[0], []).append(line)
    return found


def baked_reach(lines: list[str]) -> dict[str, str]:
    """The series a source's warnings list as drawn from their bake, each with its bake's last date: {"DGS10": "2026-10-21"}."""
    reach: dict[str, str] = {}
    for line in lines:
        for match in _BAKED_PART.finditer(line):
            for group in match.group(1).split("; "):
                series, last = group.rsplit(" to ", 1)
                reach.update((one, last) for one in series.split(", "))
    return reach


def copies_listed(lines: list[str]) -> list[str]:
    """The downloads a source's warnings list as drawn from their last good copies."""
    return [one for line in lines for match in _COPIES_PART.finditer(line) for one in match.group(1).split("; ")]


def check_reach(what: str, warned: dict[str, list[str]], source: str, ends: dict[str, object]) -> None:
    """``what``, the series of ``source`` the case draws (``ends``: each its bake's last date), all and only them in its one warning (19.2, 19.4)."""
    reach = baked_reach(warned.get(source, []))
    named = sorted(code for code, end in ends.items() if reach.get(code) == f"{end:%Y-%m-%d}")
    others = sorted(set(reach) - set(ends))
    check(f"rates: {what} drawn from their bake, each in {source}'s one warning with its last date (19.2, 19.4)",
          named == sorted(ends) and not others and len(warned.get(source, [])) == 1, (named, others))


def check_not_drawn() -> None:
    """A chart not drawn (19.4): one line, "NOT DRAWN: ...", naming the chart, the source and why; the traceback only for an unexpected error.

    With no bake at all (as before 19.2) and no copies, while every source fails, the default
    case's charts cannot be drawn: the page names each in one line, without a traceback. Then
    a chart that fails for an unexpected reason (a stand-in that raises) keeps its traceback.
    """
    none_baked = temp_folders.make("baked_none")
    with_bake, baked.DATA_FOLDER = baked.DATA_FOLDER, none_baked
    baked.forget_read_files()
    config = cli.parse_args(["--no-gui", *CASES["default"], "-s:2000"])
    try:
        drawing = web._draw(config, tuple(CASES["default"]))
    finally:
        baked.DATA_FOLDER = with_bake
        baked.forget_read_files()
    lines = [line for line in drawing.log.splitlines() if line.startswith("NOT DRAWN: ")]
    check("no bake, no copy: each chart not drawn named in one line with its source and why, no traceback (19.4)",
          sorted(drawing.failed) == ["cdn", "us"] and len(lines) == 2 and "Traceback" not in drawing.log
          and any(line.startswith("NOT DRAWN: the United States chart: FRED: ") for line in lines)
          and all(drawing.failed[key] in drawing.log for key in drawing.failed), (sorted(drawing.failed), lines))

    def unexpected(country, drawn):
        if country.key == "us":
            raise RuntimeError("raised by check_last_good")
        return real_build(country, drawn)

    real_build, web.build_figure = web.build_figure, unexpected
    try:
        drawing = web._draw(config, tuple(CASES["default"]))
    finally:
        web.build_figure = real_build
    lines = [line for line in drawing.log.splitlines() if line.startswith("NOT DRAWN: ")]
    check("an unexpected error: its traceback, then its one line (19.4)",
          lines == ["NOT DRAWN: the United States chart: RuntimeError: raised by check_last_good"]
          and "Traceback" in drawing.log and drawing.log.index("Traceback") < drawing.log.index(lines[0]), lines)


def check_pruning() -> None:
    """Batch 41.2: a copy replaced by one of the same request from a later start removed; never by age alone.

    A made-up folder holds copies as earlier runs left them, written straight to disk with
    times weeks old; the copies are turned on there (the pass at a program's start), then
    later copies kept through the program's own path (``http._keep_copy``).
    """
    folder = temp_folders.make("pruning")
    weeks_ago = time.time() - 40 * 24 * 3600
    boe = "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp"
    eurostat = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/namq_10_gdp"
    penny = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/debt_to_penny"
    valet = "https://www.bankofcanada.ca/valet/observations/V122530/csv"
    copies = {
        "fred X 08-01": ("fred", "X", "2026-08-01"),
        "fred X 09-01": ("fred", "X", "2026-09-01"),
        "fred X whole": ("fred", "X"),
        "fred Y 07-01, its source down for weeks": ("fred", "Y", "2026-07-01"),
        "fred Z 09-05": ("fred", "Z", "2026-09-05"),
        "boe A 30/Aug": ("uk", boe, (("Datefrom", "30/Aug/2026"), ("SeriesCodes", "A"))),
        "boe A 02/Sep": ("uk", boe, (("Datefrom", "02/Sep/2026"), ("SeriesCodes", "A"))),
        "boe B 01/Aug": ("uk", boe, (("Datefrom", "01/Aug/2026"), ("SeriesCodes", "B"))),
        "eurostat 2024-Q2": ("de", eurostat, (("geo", "DE"), ("sinceTimePeriod", "2024-Q2"))),
        "eurostat 2024-Q3": ("de", eurostat, (("geo", "DE"), ("sinceTimePeriod", "2024-Q3"))),
        "penny 06-30": ("latest", penny, (("fields", "record_date"), ("filter", "record_date:gte:2026-06-30"))),
        "penny 09-30": ("latest", penny, (("fields", "record_date"), ("filter", "record_date:gte:2026-09-30"))),
        "valet 1900": ("canadian", valet, (("start_date", "1900-01-01"),)),
        "valet 2026-08-01": ("canadian", valet, (("start_date", "2026-08-01"),)),
        "a feed, no start": ("canadian", "https://www.bankofcanada.ca/content_type/press-releases/feed/", ()),
    }

    def path_of(key: tuple) -> Path:
        """The file the program keeps ``key``'s copy in, in the made-up folder (``http._copy_path``)."""
        real, http._copies_folder = http._copies_folder, folder
        try:
            return http._copy_path(key)
        finally:
            http._copies_folder = real

    for label, key in copies.items():
        path = path_of(key)
        path.write_bytes(pickle.dumps((key, weeks_ago, label)))
        os.utime(path, (weeks_ago, weeks_ago))
    damaged = folder / ("0" * 64 + ".pickle")
    damaged.write_bytes(b"not a pickle")
    stray, fresh = folder / "x.1.2.tmp", folder / "y.1.2.tmp"
    stray.write_bytes(b"left by a program stopped while writing")
    fresh.write_bytes(b"a window writing it now")
    os.utime(stray, (weeks_ago, weeks_ago))

    def left() -> set[str]:
        return {label for label, key in copies.items() if path_of(key).exists()}

    replaced = {"fred X 08-01", "boe A 30/Aug", "eurostat 2024-Q2", "penny 06-30", "valet 1900"}
    note = http.enable_last_good_copies(folder)
    check("the pass at the start: each copy replaced by a later start removed (02/Sep later than 30/Aug, 2024-Q3 than Q2)",
          left() == set(copies) - replaced, sorted(set(copies) - replaced - left()) or sorted(left() & replaced))
    check("and a copy with no later one kept however old (its source down for weeks), a whole series and a feed kept",
          {"fred Y 07-01, its source down for weeks", "fred X whole", "a feed, no start"} <= left())
    check("and a damaged copy left for its reader; a stray temporary file a day old removed, a fresh one kept",
          damaged.exists() and not stray.exists() and fresh.exists(), (damaged.exists(), sorted(path.name for path in folder.glob("*.tmp"))))
    check("and the damaged copy named in the pass's note, nothing else (Terry: silent unless an error)",
          note is not None and f"1 could not be read and was left as it is ({damaged.name})" in note and "held" not in note, note)

    def pass_again() -> str | None:
        """The pass as a later start of the program makes it."""
        http._copies_folder = None
        return http.enable_last_good_copies(folder)

    damaged.unlink()
    check("a pass meeting no error says nothing", pass_again() is None)
    for day in ("2026-08-01", "2026-09-01"):
        path_of(("fred", "W", day)).write_bytes(pickle.dumps((("fred", "W", day), weeks_ago, f"W {day}")))
    held = open(path_of(("fred", "W", "2026-08-01")), "rb")  # Python opens without sharing deletion: Windows cannot remove it
    try:
        note = pass_again()
    finally:
        held.close()
    check("a replaced copy held open: left, and named in the note with the next start's try",
          path_of(("fred", "W", "2026-08-01")).exists() and note is not None
          and f"1 to be removed could not be, held open by another window perhaps ({path_of(('fred', 'W', '2026-08-01')).name}); "
              "the next start tries again." in note, note)
    note = pass_again()
    check("the next start: removed, nothing said", not path_of(("fred", "W", "2026-08-01")).exists() and note is None, note)

    http._keep_copy(("fred", "Y", "2026-08-01"), "Y's next copy")
    check("a later start's copy kept: the earlier removed at once, the new one read back",
          "fred Y 07-01, its source down for weeks" not in left()
          and http._last_good_copy(("fred", "Y", "2026-08-01"))[1] == "Y's next copy")
    http._keep_copy(("fred", "Z", "2026-09-01"), "an earlier start asked (a window started before a re-bake)")
    check("an earlier start's copy kept: the later one kept too",
          "fred Z 09-05" in left() and path_of(("fred", "Z", "2026-09-01")).exists())
    http._keep_copy(("uk", boe, (("Datefrom", "03/Sep/2026"), ("SeriesCodes", "B"))), "B's next copy")
    check("a later start of one series: only that series' earlier copies removed",
          "boe B 01/Aug" not in left() and "boe A 02/Sep" in left())
    said: list[str] = []
    held = open(path_of(("fred", "W", "2026-09-01")), "rb")
    try:
        with this_thread_output_to(said.append):
            http._keep_copy(("fred", "W", "2026-10-01"), "W's next copy")
    finally:
        held.close()
    check("a later copy kept while the earlier is held open: the earlier left, and a note said at once",
          path_of(("fred", "W", "2026-09-01")).exists() and "its copy from an earlier start could not be removed" in "".join(said),
          "".join(said).strip())
    http._copies_folder = None


def refused_post(_session, url, json=None, **_kwargs):
    asked[("post", url, repr(json))] += 1
    raise requests.ConnectionError("StatCan WDS: cut off by check_last_good")


def final_flat_days(figure: Figure) -> dict[str, float]:
    """For each curve on the right axis, how many days its last value is drawn unchanged."""
    days: dict[str, float] = {}
    for ax in figure.axes:
        if ax.yaxis.get_label_position() != "right":
            continue
        for line in ax.get_lines():
            x = np.asarray(mdates.date2num(line.get_xdata()), dtype=float)
            y = np.asarray(line.get_ydata(), dtype=float)
            drawn = np.isfinite(y)
            x, y = x[drawn], y[drawn]
            if y.size:
                changed = np.flatnonzero(y != y[-1])
                days[line.get_label()] = x[-1] - x[changed[-1] + 1 if changed.size else 0]
    return days


def draw(tokens: list[str]) -> tuple[dict[str, bytes], dict[str, str], list[str], str, dict[str, float]]:
    """Draw a case's charts as the window does.

    Returns (PNGs, charts not drawn, copies used, log, the right axis's final flat days
    by "nation: curve").
    """
    config = cli.parse_args(["--no-gui", *tokens])
    lines: list[str] = []
    pngs: dict[str, bytes] = {}
    not_drawn: dict[str, str] = {}
    flat: dict[str, float] = {}
    with this_thread_output_to(lines.append), http.drawing_downloads() as downloads:
        drawn = resolve_start(config)
        for country in COUNTRIES:
            if getattr(drawn, country.show_field):
                try:
                    figure = build_figure(country, drawn)
                except Exception as exc:  # pass 3 expects some
                    not_drawn[country.key] = f"{type(exc).__name__}: {exc}"
                    continue
                flat.update((f"{country.key}: {label}", days) for label, days in final_flat_days(figure).items())
                pngs[country.key] = png_bytes(figure)
    return pngs, not_drawn, downloads.copies_used(), "".join(lines), flat


def check_day_marks(first: dict[str, bytes]) -> None:
    """Batch 49, with every source failing and the copies on: Statistics Canada checked once a day, its stand-ins asked on a day it fails.

    ``first``: the default case's charts in pass 1, every source answering.
    """
    host = cdn_data.STATCAN_HOST
    forget_day_marks()
    asked.clear()
    draw(CASES["default"])
    statcan = sum(count for request, count in asked.items() if urlsplit(request[1]).netloc == host)
    marks = json.loads((http._copies_folder / http.DOWN_TODAY_FILE).read_text(encoding="utf-8"))
    check("day marks: Statistics Canada's outage page marks it down for the day, kept in the copies' folder (49)",
          statcan >= 1 and http.host_down_today(host) is not None and marks.get(host, {}).get("day") == http.checking_day(),
          (statcan, marks))
    asked.clear()
    pngs, not_drawn, _copies, log, _flat = draw(CASES["default"])
    statcan = sum(count for request, count in asked.items() if urlsplit(request[1]).netloc == host)
    warned = source_warnings(log).get("Statistics Canada", [])
    given = [match.group(1) for line in warned for match in [_STAND_INS_PART.search(line)] if match]
    check("day marks: the next drawing asks Statistics Canada nothing, draws as in pass 1, says why once (49)",
          statcan == 0 and not not_drawn and pngs == first and len(warned) == 1
          and warned[0].startswith("  Warning: Statistics Canada: not asked again today: it failed at "), (statcan, warned))
    check("day marks: GDP's stand-in asked, its failure said in the same warning (49)",
          len(given) == 1 and given[0].startswith("GDP, FRED's NGDPSAXDCCAQ (the IMF's) times 4 failed ("), given)
    # A new process meets the day's mark in the copies' folder; a mark of another day is not today's.
    http._down_today.clear()
    check("day marks: a new run meets the mark in the copies' folder (49)", http._checked_down(host) is not None)
    marks[host]["day"] = "2000-01-01"
    (http._copies_folder / http.DOWN_TODAY_FILE).write_text(json.dumps(marks), encoding="utf-8")
    http._down_today.clear()
    check("day marks: another day's mark is not today's (49)", http._checked_down(host) is None)
    # A stand-in with newer periods: they follow the vector's own, its history as it was.
    http._mark_down_today(host, http.BotCheck(host, http.CLOUDFLARE_CHALLENGE))
    vector = cdn_data.STATCAN_CDN_GDP_VECTOR
    real = cdn_data.STATCAN_STAND_INS[vector]
    own = cdn_data.statcan_table(cdn_data.STATCAN_CDN_GDP_TABLE)[vector].dropna()
    ahead = pd.date_range(own.index[-1], periods=3, freq="QS")
    cdn_data.STATCAN_STAND_INS[vector] = cdn_data.StandIn(real.series, "a made-up stand-in",
                                                          lambda since: pd.Series([1.0, 2.0, 3.0], index=ahead))
    try:
        given = cdn_data.statcan_table(cdn_data.STATCAN_CDN_GDP_TABLE)[vector].dropna()
    finally:
        cdn_data.STATCAN_STAND_INS[vector] = real
    check("day marks: a stand-in's newer periods added after the vector's own, nothing before changed (49)",
          given.loc[own.index].equals(own) and list(given.index[len(own):]) == list(ahead[1:]) and list(given.iloc[len(own):]) == [2.0, 3.0],
          given.tail(3).to_dict())
    forget_day_marks()


def _challenge(url: str) -> requests.Response:
    """Cloudflare's challenge in place of an answer: a 403 whose ``Cf-Mitigated`` says "challenge" (``http.BotCheck``)."""
    response = requests.Response()
    response._content = b"<html>Just a moment...</html>"
    response.status_code = 403
    response.headers["Cf-Mitigated"] = "challenge"
    response.url = url
    return response


def check_zip_challenge() -> None:
    """9.15 (decision 183 (6)): the bake of a table whose ZIP meets Cloudflare's check reads its WDS whole, the same files; the ZIP's check marks nothing.

    As the bake runs: no copies. Statistics Canada's requests are counted by kind (ZIP or WDS).
    """
    host = cdn_data.STATCAN_HOST
    zips = http.CHALLENGED_APART[0]
    tables = len(cdn_data.STATCAN_SERIES_READ)
    vectors = sum(len(read.vectors) for read in cdn_data.STATCAN_SERIES_READ.values())
    kinds: Counter = Counter()
    challenged = ()  # the kinds of address answered with the challenge

    def counting_get(session, url, params=None, **kwargs) -> requests.Response:
        kind = "zip" if url.startswith(zips) else "wds" if urlsplit(url).netloc == host else "other"
        kinds[kind] += 1
        return _challenge(url) if kind in challenged else answering_get(session, url, params, **kwargs)

    def bake_into(name: str) -> tuple[dict[str, bytes], str]:
        kinds.clear()
        forget_day_marks()
        folder = temp_folders.make(name)
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            bake.bake_statcan_history(folder)
        return {path.name: path.read_bytes() for path in sorted(folder.glob("*.csv"))}, printed.getvalue()

    kept_get, copies = requests.Session.get, http._copies_folder
    requests.Session.get = counting_get  # type: ignore[assignment]
    http._copies_folder = None
    try:
        from_zips, _printed = bake_into("statcan_zips")
        check("ZIP challenge: the bake with every ZIP answering, each table's ZIP asked once (9.15)",
              len(from_zips) == vectors and kinds == Counter(zip=tables), (len(from_zips), dict(kinds)))
        challenged = ("zip",)
        from_wds, printed = bake_into("statcan_wds")
        notes = [line for line in printed.splitlines() if "its ZIP met a bot check" in line]
        check("ZIP challenge: every ZIP challenged, each table read whole from the WDS, the same files byte for byte (9.15)",
              from_wds == from_zips and kinds == Counter(zip=tables, wds=tables), (len(from_wds), dict(kinds)))
        check("ZIP challenge: a note per table, the host not marked down for the day (9.15)",
              len(notes) == tables and http._checked_down(host) is None, (len(notes), notes[:1], http._down_today.get(host)))
        challenged = ("zip", "wds")
        from_neither, printed = bake_into("statcan_neither")
        check("ZIP challenge: the WDS challenged too, nothing baked, the host marked down, nothing more asked (9.15)",
              not from_neither and http._checked_down(host) is not None and kinds == Counter(zip=1, wds=1)
              and printed.count("not baked") == vectors, (len(from_neither), dict(kinds), printed.count("not baked")))
    finally:
        requests.Session.get = kept_get  # type: ignore[assignment]
        http._copies_folder = copies
        forget_day_marks()


def main() -> int:
    # web's import turned on the page's memory cache, which would answer pass 2 from pass 1.
    http._download_cache = None
    # And it set FRED not asked (54.20), as on the page: these checks ask it, of its graph CSV, which the stand-ins of
    # urlopen answer as, whatever key this machine has.
    http.ask_fred_live(True)
    http.fred_api_key = lambda: None
    requests.Session.post = refused_post  # type: ignore[assignment]
    temp_folders.begin(temp_folders.keep_asked())
    print("[last good] the copies pruned (41.2), in a made-up folder")
    check_pruning()
    folder = temp_folders.make("last_good")
    check("a new folder: the pass says nothing", http.enable_last_good_copies(folder) is None)
    print(f"[last good] copies in {folder}")
    synthetic_sources.install_synthetic_bake(temp_folders.make("baked"))

    print("[last good] pass 1: every source answers")
    requests.Session.get = answering_get  # type: ignore[assignment]
    urllib.request.urlopen = answering_urlopen  # type: ignore[assignment]
    first = {}
    for name, tokens in CASES.items():
        pngs, not_drawn, copies, _log, _flat = draw(tokens)
        first[name] = pngs
        check(f"{name}: every chart drawn, no copy used", not not_drawn and not copies, (sorted(pngs), not_drawn, copies))
    kept = sorted(folder.glob("*.pickle"))
    check("a copy kept of every download", len(kept) >= 20, f"{len(kept)} copies")
    check_young_copies(first)

    print("[last good] pass 2: every source fails; the copies drawn")
    requests.Session.get = failing_get  # type: ignore[assignment]
    urllib.request.urlopen = failing_urlopen  # type: ignore[assignment]
    for name, tokens in CASES.items():
        asked.clear()
        forget_day_marks()
        pngs, not_drawn, copies, log, _flat = draw(tokens)
        check_asked_once(name)
        same = sorted(key for key in pngs if pngs[key] == first[name].get(key))
        check(f"{name}: every chart drawn as in pass 1, byte for byte", not not_drawn and same == sorted(first[name]),
              (same, sorted(first[name]), not_drawn))
        check(f"{name}: the copies named, each with its date", bool(copies) and all(" UTC)" in copy for copy in copies),
              "; ".join(copies))
        warned = source_warnings(log)
        warnings = [line for lines in warned.values() for line in lines]
        # A group drawing on two sources ("ECB and Eurostat government debt") is listed in each one's warning.
        listed = {item for lines in warned.values() for item in copies_listed(lines)}
        labels = {copy.rsplit(" (", 1)[0] for copy in copies}
        check(f"{name}: one warning per source in the log, the cause once, every copy listed in it (19.4)",
              bool(warned) and all(len(lines) == 1 for lines in warned.values()) and listed == labels
              and "drawn from its last good copy" not in log,
              f"{len(warned)} sources ({', '.join(warned)}), {len(labels)} copies"
              + ("" if listed == labels else f": listed {sorted(listed)}; copies {sorted(labels)}"))
        if name == "default":
            print("\n".join(f"      {line.strip()}" for line in warnings))
        if name == "rates":
            check("rates: FRED's page named", any("Site Maintenance | St. Louis Fed" in line for line in warnings))
            check("rates: StatCan's page named", any("We're sorry!" in line for line in warnings))
            check("rates: the Bundesbank's bot check named", any("bot check" in line for line in warnings))
    check_day_marks(first["default"])
    config = cli.parse_args(["--no-gui", *CASES["default"]])
    drawing = web._draw(config, tuple(CASES["default"]))
    check("the web page: drawn as in pass 1, its notice listing the copies",
          drawing.error is None and not drawing.failed and drawing.pngs == first["default"] and bool(drawing.copies),
          (drawing.error, drawing.failed, drawing.copies))
    check_zip_challenge()

    print("[last good] pass 3: the same failures without the copies (as before batch 20)")
    http._copies_folder = None
    flat: dict[str, float] = {}
    for name, tokens in CASES.items():
        asked.clear()
        forget_day_marks()
        pngs, not_drawn, copies, log, case_flat = draw(tokens)
        check_asked_once(name)
        warned = source_warnings(log)
        check(f"{name}: one warning per source, none per series (19.4)",
              all(len(lines) == 1 for lines in warned.values()) and "its recent values unavailable" not in log,
              ", ".join(warned))
        if name == "rates":
            # Every Bank of England series the case draws (not SONIA, the market rate), each with its bake's last date;
            # the real 30-year a default since batch 50.2.
            ends = {code: baked.read_series("boe", code).index[-1]
                    for code in ("GLC.NOMINAL.PAR.5", "GLC.NOMINAL.PAR.10", "GLC.NOMINAL.PAR.20", "IUDBEDR", "IUMBV34", "IUMBV37", "IUMBV42", "IUMTLMV",
                                 "GLC.REAL.SPOT.30", "GLC.NOMINAL.PAR.2")}  # the 2-year for the default spread, 10y-2y since 50.4
            check_reach("the Bank of England's series", warned, "Bank of England", ends)
            # The Bank of Canada's the case draws: the benchmark group (named once), the 1-month, 3-month and 1-year
            # bills (the 1-month and 1-year defaults since batch 50.2), the policy rate's three parts and the 5-year
            # mortgage rate (not CORRA, nor the 6-month bill).
            group = cdn_data.BOC_GROUP_CODES[cdn_data.BOC_BENCHMARK_GROUP]
            ends = {cdn_data.BOC_BENCHMARK_GROUP: max(baked.read_series("boc", code).index[-1] for code in group)}
            ends |= {code: baked.read_series("boc", code).index[-1]
                     for code in ("TB.CDN.30D.MID", "TB.CDN.90D.MID", "TB.CDN.1Y.MID", "V80691303", "V122530", "V80691310",
                                  "CBC20210", "V80691335")}
            check_reach("the Bank of Canada's series", warned, "Bank of Canada", ends)
            # FRED's the case draws: the five yields, the policy rate's parts, the 30-year mortgage rate,
            # debt (federal, state and local), GDP and interest (not DFF, the market rate).
            ends = {code: baked.read_series("fred", code).last_valid_index() for code in FRED_DRAWN_IN_RATES}
            check_reach("FRED's series", warned, "FRED", ends)
            ends = {code: baked.read_series("ecb", code).index[-1] for code in ECB_DRAWN_IN_RATES}
            check_reach("the ECB's series", warned, "ECB", ends)
            # The stopped series: not asked (FRED's address names its series, "?id=DFEDTAR&"; the ECB's its key),
            # not named in a warning.
            stopped_asked = sorted(request[1] for request in asked
                                   if f"id={STOPPED_IN_RATES['FRED']}&" in request[1] or STOPPED_IN_RATES["ECB"].split(".", 1)[1] in request[1])
            stopped_named = [code for source, code in STOPPED_IN_RATES.items() if code in baked_reach(warned.get(source, []))]
            check("rates: the series declared stopped drawn from their bake alone, not asked, not named (19.3)",
                  not stopped_asked and not stopped_named, (stopped_asked, stopped_named))
            ends = {code: baked.read_series("eurostat", code).index[-1] for code in EUROSTAT_DRAWN_IN_RATES}
            check_reach("Eurostat's series", warned, "Eurostat", ends)
            ends = {code: baked.read_series("ons", code).index[-1] for code in ONS_DRAWN_IN_RATES}
            check_reach("the ONS's series", warned, "ONS", ends)
            # Statistics Canada: asked once, for a table's recent part (WDS), never a ZIP; its outage page then
            # stands for every table (19.3); each table the case draws from its bake, named with its last date;
            # the CMHC mortgage rate (the 5-year before 1975) read from its bake alone, not asked.
            statcan = [request for request in asked if urlsplit(request[1]).netloc == "www150.statcan.gc.ca"]
            by_vectors = {",".join(f'"{vector.lstrip("v")}"' for vector in read.vectors): table
                          for table, read in cdn_data.STATCAN_SERIES_READ.items()}
            tables = sorted(by_vectors.get(dict(request[2]).get("vectorIds"), request[1]) for request in statcan)
            check("rates: Statistics Canada asked once, for a table's recent part (19.2, 19.3)",
                  len(tables) == 1 and tables[0] in STATCAN_DRAWN_IN_RATES
                  and all(request[1] == cdn_data.STATCAN_WDS_RANGE_URL for request in statcan), tables)
            ends = {f"table {table}": max(baked.read_series("statcan", vector).index[-1] for vector in read.vectors)
                    for table, read in cdn_data.STATCAN_SERIES_READ.items() if table in STATCAN_DRAWN_IN_RATES}
            check_reach("Statistics Canada's tables", warned, "Statistics Canada", ends)
            # The Bundesbank's yields: its bot check answers the first request, the only one it is sent; every
            # term then drawn from its bake, the check named once, with the bakes' last date.
            end = max(baked.read_series("bbk", path.stem).index[-1] for path in (baked.DATA_FOLDER / "bbk").glob("*.csv"))
            to_bundesbank = sum(count for request, count in asked.items() if urlsplit(request[1]).netloc == "api.statistiken.bundesbank.de")
            said = [line for line in log.splitlines() if "sent a bot check instead of data" in line]
            per_series = [line for line in log.splitlines() if "Warning: Bundesbank " in line]
            check("rates: the Bundesbank asked once, its bot check named once, the yields drawn from their bake to its last date (19.2)",
                  to_bundesbank == 1 and len(said) == 1 and not per_series
                  and f"The German yields drawn from their baked history, to {end:%Y-%m-%d}." in said[0],
                  (to_bundesbank, said, per_series))
        differs = sorted(key for key in first[name] if pngs.get(key) != first[name][key])
        if name in DRAWN_FROM_THE_BAKE_ALONE:
            check(f"{name}: drawn without them as in pass 1, byte for byte, from the bake alone (19.2)", not differs, f"differ or missing: {differs}")
        else:
            check(f"{name}: not drawn, or drawn otherwise, without them", bool(differs), f"differ or missing: {differs}")
        flat.update((f"{name}, {curve}", days) for curve, days in case_flat.items())
    # The UK's chart without the ONS's bake too, as before 19.2's ONS stage: its gross debt is not drawn, so the
    # national debt runs on alone to 2016, past 1975.
    without_ons = temp_folders.make("baked_no_ons")
    shutil.copytree(baked.DATA_FOLDER, without_ons, dirs_exist_ok=True)
    shutil.rmtree(without_ons / "ons")
    with_ons, baked.DATA_FOLDER = baked.DATA_FOLDER, without_ons
    baked.forget_read_files()
    try:
        asked.clear()
        _pngs, not_drawn, _copies, log, uk_flat = draw(UK_RATES)
        check_asked_once("uk without the ONS's bake")
        check("uk without the ONS's bake: the gross debt not drawn, with its warning",
              "uk" not in not_drawn and "Warning: ONS BKPX (UK debt) unavailable" in log, not_drawn)
        flat.update((f"uk without the ONS's bake, {curve}", days) for curve, days in uk_flat.items())
    finally:
        baked.DATA_FOLDER = with_ons
        baked.forget_read_files()
    held_on = {curve: round(days) for curve, days in flat.items() if days > MACRO_CARRY_LIMIT.days}
    check(f"the baked history alone: no right-axis curve keeps its last value more than {MACRO_CARRY_LIMIT.days} days",
          bool(flat) and not held_on,
          held_on or "; ".join(f"{curve} {round(days)}" for curve, days in flat.items()))
    national = [curve for curve in flat if "National Debt" in curve]
    check("the baked history alone: the UK's national debt, past 1975 without the gross debt, named without (pre-1975)",
          national == ["uk without the ONS's bake, uk: UK National Debt"], national)
    check_not_drawn()

    print(f"[last good] {'all checks passed' if not failures else f'{failures} FAILED'}")
    temp_folders.end(failed=bool(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
