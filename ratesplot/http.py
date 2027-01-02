"""HTTP and source-format helpers for FRED, Bank of Canada, Statistics Canada, the UK's and Germany's sources and the latest-value sources; the message log's download lines."""

from __future__ import annotations

import contextlib
import csv
import gzip
import hashlib
import html
import http.client as http_client
import io
import json
import os
import pickle
import re
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from functools import partial
from pathlib import Path
from typing import Callable, Iterable, Iterator, Mapping, NamedTuple, Sequence, TypeVar
from urllib.parse import urlsplit

import pandas as pd
import requests
from urllib3.exceptions import MaxRetryError, ProtocolError

from .config import (
    ABS_API_SESSION,
    AU_SESSION,
    BANXICO_SESSION,
    BANXICO_TOKEN_VARIABLE,
    BCB_DAILY_SERIES,
    BCB_SERIES_URL,
    BDE_SESSION,
    BPSTAT_SESSION,
    BIS_DATA_URL,
    BR_SESSION,
    SNB_SESSION,
    RIKSBANK_SESSION,
    STATICE_SESSION,
    CE_SESSION,
    BUNDESBANK_DATA_URL,
    DK_SESSION,
    JP_SESSION,
    MOFCN_SESSION,
    QPSD_SESSION,
    ALBERTA_SESSION,
    RBI_SESSION,
    SEC_SESSION,
    CANADIAN_SESSION,
    DE_SESSION,
    DATE_COLUMN,
    ECB_HOST,
    FED_SESSION,
    FRED_API_URL,
    FAILURE_HELD_SECONDS,
    FRED_CSV_URL,
    FRED_KEY_VARIABLE,
    GITHUB_RAW_HOST,
    GITHUB_SESSION,
    HTTP_TIMEOUT_SECONDS,
    IMF_SDMX_URL,
    LATEST_SESSION,
    METALS_SESSION,
    OECD_REVENUE_URL,
    OECD_SESSION,
    NO_SESSION,
    PUBLISHED_BAKE_TIMEOUT_SECONDS,
    PUBLISHED_BAKE_URL,
    RETRY_WAIT_SECONDS,
    SOURCE_NAMES,
    STATCAN_HOST,
    STATCAN_TABLE_URL,
    UK_SESSION,
    WEBSTAT_HOST,
    WEBSTAT_KEY_VARIABLE,
    WEBSTAT_SESSION,
)
from .console import current_writer, this_thread_output_to

T = TypeVar("T")

# ---------------------------------------------------------------------------
# Session download cache
# ---------------------------------------------------------------------------
# Off by default: a command-line run downloads everything fresh, as it always
# has. The GUI turns it on so that redrawing after a change re-processes what
# was already downloaded instead of fetching it again; its Refresh button drops
# what is older than an hour, or than its source's span where that publishes
# monthly or slower (``forget_downloads_older_than``).
# The command line turns it on for a run without --start, whose trial pass
# (plotting.resolve_start) and drawing then share each download; it is still
# fresh for every run.
# The web page (ratesplot.web) serves every visitor from one process and keeps
# running for days, so there each download is kept for a limited time only
# (``max_age_seconds``): visitors share the downloads, and still see new data
# within that time. Entries are stored with the time they were fetched (by
# the monotonic clock for their age, and by the wall clock for the message
# log's "the oldest from …").
# Keyed by URL (and query parameters, or a POST's JSON). The download helpers
# below use it; the Statistics Canada WDS fallback (a POST) too, since 2026-10-21:
# with Statistics Canada down it is asked in every drawing (``canadian_post``).

_download_cache: dict[tuple, tuple[float, float, object]] | None = None
_download_cache_max_age: float | None = None  # seconds; None keeps each download for the session
_download_cache_lock = threading.Lock()

# ---------------------------------------------------------------------------
# The last good copy of every download (batch 20)
# ---------------------------------------------------------------------------
# Terry, 2026-10-21, after FRED and Statistics Canada had answered for hours
# with their outage pages: "It is nuts to discard data in hand one day and
# then be unable to display it the next day because some site was down for
# maintenance" (decision 48). So every download that succeeds through the
# cache below is also kept on disk, one file per request, replaced at each
# success; when a later request for it fails (an outage page, a bot check, a
# timeout, an error status after the retries), the copy is used and the
# drawing names the source and the copy's date (``drawing_downloads``). The
# live request is always made first, so a copy never stands in for an answer
# and revisions still arrive. Off by default; the window, the web page and
# the command line turn it on (``enable_last_good_copies``); the harnesses,
# which replace ``_cached``, and tools/check_sources.py, which must see a
# source fail, do not. Intraday quotes are never cached, so never kept: a
# quote of another moment is not the day's. On the web page's server the disk
# lasts only while the app runs (a Reboot or a sleep starts it empty); the
# baked history of batch 19.2 is what lasts there.
#
# Pruned (batch 41.2). Most requests carry a start date, the recent part's of
# batch 19.2 (the bake's last date less two or 24 months), which moves with
# each re-bake: each re-bake filed a request's next copy under a new key, and
# the one before was never read again. Measured 2026-11-11: 339 copies,
# 8.8 MB, written since 2026-10-21; 217 of them (3.0 MB) had a later start's
# copy of the same request beside them. So a copy is removed once a copy of
# the same request from a later start is kept: at once when this program
# keeps it (``_keep_copy``), and in one pass over the folder when the copies
# are turned on (``enable_last_good_copies``), for those another window or an
# earlier run left. Never by age: a source down for weeks still needs its
# last copy. Measured the same day, from the copies' own times: no drawing
# asks one request from two starts (310 copies of 93 such requests, none of
# them two starts fetched within two minutes), so the copy removed is one no
# drawing asks for. A request with no start date (a whole series, a feed) is
# never pruned: nothing marks a copy of it as replaced.

_copies_folder: Path | None = None

# The query parameters that carry a request's start date (batch 41.2), as each source names them.
_START_PARAMETERS = (
    "start_date",  # the Bank of Canada's Valet (cdn_data): 2026-09-04
    "startPeriod",  # the Bundesbank's and the ECB's SDMX services (de_data): 2026-09-05, 2026-08, 2023
    "sinceTimePeriod",  # Eurostat's (de_data): 2024-Q3, 2023
    "startRefPeriod",  # Statistics Canada's WDS (cdn_data): 2024-04-01
    "Datefrom",  # the Bank of England's database (uk_data.iadb_date): 03/Sep/2026
    "startDate",  # the Bank of Japan's API (jp_data): 202610, 202403 (a quarter, 2024 Q3), 1997
)
# Treasury's Debt to the Penny asks from a day by a filter (latest.py): record_date:gte:2026-06-30.
_FILTER_FROM = re.compile(r"(\w+):gte:(\d{4}-\d{2}-\d{2})")
# Webstat asks from a day in its query (euro_data.webstat_download, 9.14): ... and time_period_start>=date'2026-09-24'.
_WHERE_FROM = re.compile(r"(.* and time_period_start>=date')(\d{4}-\d{2}-\d{2})(')")
# The Bank of England's months, in English whatever the machine's locale (as uk_data writes them).
_ENGLISH_MONTHS = {name: number for number, name in enumerate(
    ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), start=1)}
# A copy's temporary file (``_keep_copy``) left by a program stopped while writing it: removed
# when more than a day old, so it cannot be one a window is writing now.
_STRAY_COPY_SECONDS = 24 * 60 * 60

# Each request's copies by start day (``_request_and_start``), for the folder they are in:
# built by ``_prune_copies``, kept up to date by ``_keep_copy``.
_copies_by_request: dict[tuple, dict[date, Path]] = {}
_indexed_folder: Path | None = None
_copies_lock = threading.Lock()


def last_good_folder() -> Path:
    """``%LOCALAPPDATA%\\ratesplot\\last_good`` on Windows (``~/.cache/ratesplot/last_good`` elsewhere)."""
    base = os.environ.get("LOCALAPPDATA")
    return (Path(base) if base else Path.home() / ".cache") / "ratesplot" / "last_good"


def enable_last_good_copies(folder: Path | None = None) -> str | None:
    """Keep the last good copy of every cached download in ``folder`` (``last_good_folder``), and use it when its source fails.

    Returns a note for the message log when something went wrong, else None;
    the caller shows it (the command line and the page's server print it, the
    window puts it in its message log, where a print at its start would not
    reach). A folder that cannot be made leaves the copies off, and the note
    says so. When the copies are turned on in a folder, its copies replaced
    by a later start's are removed, once (``_prune_copies``, batch 41.2): the
    window, the web page and the command line each turn them on as they
    start. That pass says nothing unless it meets an error (Terry,
    2026-11-11: "fine if no errors encountered"): a copy it cannot read, or
    one it cannot remove, is then named in the note.
    """
    global _copies_folder
    folder = folder or last_good_folder()
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return f"No copies of the downloads can be kept in {folder} ({exc}); a source that fails is not drawn."
    note = None
    if folder != _copies_folder:  # the command line opening the window turns them on twice: one pass
        note = _prune_copies(folder)[2]
    _copies_folder = folder
    return note


def _named(paths: list[str]) -> str:
    """Up to three file names, and how many more."""
    return ", ".join(paths[:3]) + (f" and {len(paths) - 3} more" if len(paths) > 3 else "")


def _start_day(text: str) -> date | None:
    """The day a start parameter names: 2026-09-04, 2026-08, 2023, 2024-Q3, the Bank of England's 03/Sep/2026, or the Bank of Japan's 202610 (its quarter 202403 read as a month: one request's starts still in order); None for any other text."""
    try:
        if match := re.fullmatch(r"(\d{4})(\d{2})", text):
            return date(int(match[1]), int(match[2]), 1)
        if match := re.fullmatch(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?", text):
            return date(int(match[1]), int(match[2] or 1), int(match[3] or 1))
        if match := re.fullmatch(r"(\d{4})-Q([1-4])", text):
            return date(int(match[1]), 3 * int(match[2]) - 2, 1)
        if (match := re.fullmatch(r"(\d{1,2})/([A-Z][a-z]{2})/(\d{4})", text)) and match[2] in _ENGLISH_MONTHS:
            return date(int(match[3]), _ENGLISH_MONTHS[match[2]], int(match[1]))
    except ValueError:  # 2026-13, 31/Feb/2026: no day
        return None
    return None


def _request_and_start(key: tuple) -> tuple[tuple, date] | None:
    """A download's key with its start date set aside, and the day it starts (batch 41.2); None for a request with no start date.

    FRED's ``("fred", ID, "2026-09-03")`` (``fetch_fred_csv``); a GET's
    ``(tag, address, parameters)`` (``_session_get``) whose parameters hold
    one of ``_START_PARAMETERS`` or Treasury's filter from a day. The
    parameter's name stays in what is returned, its value emptied, so two
    keys come out the same only if they differ by their start alone.
    """
    if key[0] == "fred":
        day = _start_day(key[2]) if len(key) == 3 and isinstance(key[2], str) else None
        return (key[:2], day) if day is not None else None
    if len(key) != 3 or not isinstance(key[2], tuple):  # a POST's key holds its JSON as text: no start read from it
        return None
    for position, item in enumerate(key[2]):
        if not (isinstance(item, tuple) and len(item) == 2 and isinstance(item[1], str)):
            continue
        name, value = item
        if name in _START_PARAMETERS:
            day, emptied = _start_day(value), (name, "")
        elif name == "filter" and (match := _FILTER_FROM.fullmatch(value)):
            day, emptied = _start_day(match[2]), (name, f"{match[1]}:gte:")
        elif name == "where" and (match := _WHERE_FROM.fullmatch(value)):
            day, emptied = _start_day(match[2]), (name, match[1] + match[3])
        else:
            continue
        if day is not None:
            return (key[0], key[1], key[2][:position] + (emptied,) + key[2][position + 1:]), day
    return None


def _prune_copies(folder: Path) -> tuple[int, int, str | None]:
    """One pass over ``folder`` (batch 41.2): each request's copies from a start earlier than its latest removed, and stray temporary files more than a day old.

    Returns how many of each, and a note naming what went wrong (None when
    nothing did). Every copy's key is read (339 copies, 8.8 MB, in 0.08 s,
    measured 2026-11-11). A copy that cannot be read is left as it is (its
    reader says so again if it is ever needed); a file another program
    holds open is left for the next pass; both are named in the note. A file
    gone since the listing (another window's pass) is no error. Builds the
    index ``_keep_copy`` keeps up to date.
    """
    global _indexed_folder
    by_request: dict[tuple, dict[date, Path]] = {}
    strays = 0
    unreadable: list[str] = []
    held: list[str] = []
    now = time.time()
    try:
        paths = list(folder.iterdir())
    except OSError as exc:
        return 0, 0, f"The kept copies of downloads in {folder} could not be listed ({exc}); none was pruned."
    for path in paths:
        if path.suffix == ".tmp":
            try:
                if now - path.stat().st_mtime > _STRAY_COPY_SECONDS:
                    path.unlink()
                    strays += 1
            except FileNotFoundError:
                pass
            except OSError:
                held.append(path.name)
            continue
        if path.suffix != ".pickle":
            continue
        try:
            key = pickle.loads(path.read_bytes())[0]
            found = _request_and_start(key) if isinstance(key, tuple) and key else None
        except FileNotFoundError:
            continue
        except Exception:  # a damaged copy
            unreadable.append(path.name)
            continue
        if found is not None:
            by_request.setdefault(found[0], {})[found[1]] = path
    replaced = 0
    for copies in by_request.values():
        latest = max(copies)
        for day in [day for day in copies if day < latest]:
            earlier = copies.pop(day)
            try:
                earlier.unlink()
                replaced += 1
            except FileNotFoundError:
                pass
            except OSError:
                held.append(earlier.name)
    with _copies_lock:
        _copies_by_request.clear()
        _copies_by_request.update(by_request)
        _indexed_folder = folder
    problems = []
    if unreadable:
        problems.append(f"{len(unreadable)} could not be read and {'was' if len(unreadable) == 1 else 'were'} left as "
                        f"{'it is' if len(unreadable) == 1 else 'they are'} ({_named(unreadable)})")
    if held:
        problems.append(f"{len(held)} to be removed could not be, held open by another window perhaps ({_named(held)}); "
                        "the next start tries again")
    return replaced, strays, (f"The kept copies of downloads in {folder}: {'; '.join(problems)}." if problems else None)


def _replace_earlier(path: Path, request: tuple, day: date) -> list[str]:
    """Note ``path`` as ``request``'s copy from ``day``, and remove its copies from earlier starts (batch 41.2); return those that could not be.

    A copy from a later start is kept: this program then asks an earlier one
    (a window started before a re-bake), and the next pass removes this one.
    One gone already (another window's pass) is no error; one held open is
    left for the next pass.
    """
    global _indexed_folder
    held: list[str] = []
    with _copies_lock:
        if _indexed_folder != path.parent:  # copies kept in a folder no pass has read: an index of its own
            _copies_by_request.clear()
            _indexed_folder = path.parent
        copies = _copies_by_request.setdefault(request, {})
        for earlier_day in [earlier_day for earlier_day in copies if earlier_day < day]:
            earlier = copies.pop(earlier_day)
            try:
                earlier.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                held.append(earlier.name)
        copies[day] = path
    return held


def _copy_label(key: tuple) -> str:
    """Name a download for the message log: its group's label (``downloads_of``), else its series or host."""
    groups = _groups()
    if groups:
        return groups[-1].label
    return f"FRED {key[1]}" if key[0] == "fred" else urlsplit(key[1]).netloc


def _copy_path(key: tuple) -> Path:
    assert _copies_folder is not None
    return _copies_folder / (hashlib.sha256(repr(key).encode()).hexdigest() + ".pickle")


def _keep_copy(key: tuple, result: object) -> None:
    """Write ``result`` as ``key``'s last good copy, replacing the one before (atomically); its copies from earlier starts then removed (batch 41.2)."""
    path = _copy_path(key)
    temporary = path.with_name(f"{path.stem}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        temporary.write_bytes(pickle.dumps((key, time.time(), result)))
        os.replace(temporary, path)
    except OSError as exc:  # another window reading it on Windows, a full disk: the older copy stays
        print(f"  Note: {_copy_label(key)}: no new copy kept ({exc}).")
        with contextlib.suppress(OSError):
            temporary.unlink()
        return
    found = _request_and_start(key)
    held = _replace_earlier(path, *found) if found is not None else []
    if held:  # said, as Terry asked of the pruning's errors (2026-11-11)
        print(f"  Note: {_copy_label(key)}: its copy from an earlier start could not be removed, held open by another "
              f"window perhaps ({_named(held)}); the next start tries again.")


def _last_good_copy(key: tuple) -> tuple[float, object] | None:
    """Return ``(when it was downloaded, the copy)`` kept for ``key``; None if there is none."""
    path = _copy_path(key)
    try:
        stored_key, fetched_wall, result = pickle.loads(path.read_bytes())
    except FileNotFoundError:
        return None
    except Exception as exc:  # a damaged copy is no copy; said, not swallowed
        print(f"  Note: {_copy_label(key)}: its kept copy could not be read ({exc}).")
        return None
    return (fetched_wall, result) if stored_key == key else None


def _copy_used(key: tuple, fetched_wall: float, failure: Exception) -> None:
    """Record that ``key``'s source failed and its copy was used: in the drawing's log at its end (its source's warning), else at once."""
    label = _copy_label(key)
    why = _why(failure)
    drawing = getattr(_log_state, "drawing", None)
    if drawing is None:
        print(f"  Warning: {label}: {why}; drawn from its last good copy, downloaded {_utc_text(fetched_wall)}.")
        return
    with drawing.lock:
        earlier = drawing.copies.get(label)
        if earlier is None or fetched_wall < earlier[0]:  # a group's oldest copy is the one named
            drawing.copies[label] = (fetched_wall, why)
        copies = drawing.fallback(source_name(host_of(key)), why).copies
        copies[label] = min(fetched_wall, copies.get(label, fetched_wall))


# ---------------------------------------------------------------------------
# A young copy used again, across runs (batch 54.8 (b))
# ---------------------------------------------------------------------------
# Terry, 2026-12-15 (decision 216): "Do we keep an internal table of what data
# requests are possible, when it was last requested (i.e., we have the data
# stored or cached somewhere) and when it will be considered stale? If data is
# needed, the table is checked, and if it isn't stale, the stored or cached data
# is used?" The last good copies are that table: a file for each request, with
# the time it was downloaded. Until this batch a copy answered only for a
# request that failed ("the live request is always made first", above), so
# each run of the window or the command line asked everything again. Now a
# copy younger than its host's span (``reuse_seconds``) answers in place of
# its request, across runs: an hour for a host publishing daily, six for one
# asked only for monthly, quarterly or yearly figures. It sets decision 48's
# rule aside for these copies alone; decision 48 itself stands. Terry, the same
# day: "Keep 54.8 (b) with the safeguards", which are:
# (1) the policy rates' own series and the banks' announcements are never
#     answered by a copy (``asked_fresh``, ``never_reused``), nor the quotes of
#     the moment (never kept), so a rate decision shows as soon as it is
#     published, as batch 32 was built to do;
# (2) the spans above;
# (3) a drawing that used such copies says so at its end, naming them and the
#     oldest's time (``drawing_downloads``), apart from a copy drawn for a
#     failure, which keeps its warning;
# (4) Refresh and the automatic refresh (``forget_downloads_older_than``) ask
#     again every request whose copy was kept before them, but those of a
#     source that publishes monthly or slower (below);
# (5) a copy past its span is kept as before, decision 48's fallback, never
#     removed by age;
# (6) the wait line counts such a request as kept (``download_is_kept``).
# Only where the copies are on (the window, the page, the command line): the
# harnesses, which replace ``_cached``, and tools/check_sources.py, which must
# see a source fail, never meet one.
#
# The span by request, and through a Refresh (batch 54.22). On 2026-12-20 the
# page asked the ECB for its monthly mortgage rates again 61 minutes after
# downloading them: a span went by the host alone, and the ECB, which also
# publishes daily rates, was not among those of six hours. The ECB's and the
# Bundesbank's addresses name each series' frequency, the first code of its key
# (.../MIR/M.DE.B.A2C..., .../BBSIS/D.I.ZST...), so theirs go by that
# (``_names_a_slow_frequency``); so do the BIS's (.../WS_LONG_CPI/M.ZA.628/all), whose policy rates are daily and whose
# consumer prices, South Africa's, monthly (batch 14.3). Brazil's central bank's name a number, so its daily ones are known
# by theirs (``config.BCB_DAILY_SERIES``) and the others monthly. FRED's do not, and its series keep an hour.
# Terry, 2026-12-20 (decision 235): "keep things for the full six-hours (or
# whatever the setting for that is, it could change), through a 'Refresh'
# cycle, if it is known that those things will not have changed at the source
# over that period of time". So a Refresh keeps what a source that publishes
# monthly or slower gave, for its span (``_kept_through_refresh``): in this
# process and on disk; and asks afresh what can change sooner, GitHub's copy of
# the bake, changed once a day, with it.
REUSE_SECONDS = 3600
_LONGER_REUSE_SECONDS = 6 * 3600
# The hosts asked only for monthly, quarterly or yearly figures (a policy rate among them is never reused).
_SLOW_HOSTS = frozenset(("ec.europa.eu", "www.ons.gov.uk", STATCAN_HOST, "data.api.abs.gov.au", "data.ssb.no",
                         "www.stat-search.boj.or.jp", urlsplit(IMF_SDMX_URL).netloc))
# The hosts whose addresses end with a series' key, its first code the frequency (the BIS's with "/all" after it); and the
# codes slower than weekly.
_FREQUENCY_FIRST_HOSTS = frozenset((ECB_HOST, urlsplit(BUNDESBANK_DATA_URL).netloc, urlsplit(BIS_DATA_URL).netloc))
_SLOW_FREQUENCIES = frozenset("MQSHA")  # monthly, quarterly, half-yearly (either letter), annual
_BCB_HOST = urlsplit(BCB_SERIES_URL).netloc
_reused_not_before = 0.0  # time.time(): no copy kept before it answers in place of its request (a Refresh's)
_fresh_keys: set[tuple] = set()  # requests made under ``asked_fresh`` in this process
_fresh_fred_series: set[str] = set()  # FRED series never answered by a copy (``never_reused``)


def reuse_seconds(host: str) -> float:
    """How long a copy of a request to ``host`` answers in place of the request (above), whatever is asked of it (``reuse_span``)."""
    # GitHub's copy of the bake is changed by the daily job once a day (9.48).
    return _LONGER_REUSE_SECONDS if host in _SLOW_HOSTS or host == GITHUB_RAW_HOST else REUSE_SECONDS


def _names_a_slow_frequency(key: tuple) -> bool:
    """Whether request ``key``'s address says that every series it asks for is monthly or slower (``_FREQUENCY_FIRST_HOSTS``; several joined by "+"), or it is of a series of Brazil's central bank not known to be daily."""
    if host_of(key) == _BCB_HOST:
        return _url_of(key).rsplit("sgs.", 1)[-1].split("/", 1)[0] not in BCB_DAILY_SERIES
    if host_of(key) not in _FREQUENCY_FIRST_HOSTS:
        return False
    codes = urlsplit(_url_of(key)).path.removesuffix("/all").rsplit("/", 1)[-1].split(".", 1)[0].split("+")
    return _SLOW_FREQUENCIES.issuperset(codes)


def reuse_span(key: tuple) -> float:
    """How long the answer to request ``key`` serves in place of the request (above): its host's span, or six hours where its address names a monthly or slower frequency (54.22)."""
    return _LONGER_REUSE_SECONDS if _names_a_slow_frequency(key) else reuse_seconds(host_of(key))


def _kept_through_refresh(key: tuple) -> bool:
    """Whether a Refresh leaves request ``key``'s answer for its span (decision 235): its source publishes monthly or slower, and the request is not one always asked (safeguard 1)."""
    return (host_of(key) in _SLOW_HOSTS or _names_a_slow_frequency(key)) and not _fresh(key)


@contextlib.contextmanager
def asked_fresh() -> Iterator[None]:
    """Within it (or a function it decorates), the calling thread's requests are never answered by a young copy (safeguard 1): the policy rates' and the banks' announcements."""
    depth = getattr(_log_state, "fresh", 0)
    _log_state.fresh = depth + 1
    try:
        yield
    finally:
        _log_state.fresh = depth


def never_reused(*fred_series: str) -> None:
    """Never answer FRED ``fred_series`` by a young copy, wherever they are asked (safeguard 1): a policy rate's own series, which a request of many (``fetch_fred_together``) may bring outside ``asked_fresh``."""
    _fresh_fred_series.update(fred_series)


def _fresh(key: tuple) -> bool:
    """Whether request ``key`` is always asked of its source, never answered by a young copy (safeguard 1)."""
    return (bool(getattr(_log_state, "fresh", 0)) or key in _fresh_keys
            or (key[0] == "fred" and len(key) > 1 and key[1] in _fresh_fred_series))


def _young_by_its_file(key: tuple) -> bool:
    """Whether ``key``'s copy looks young enough to answer for it, by its file's time alone (``download_is_kept``, the wait line's)."""
    if _copies_folder is None or _fresh(key):
        return False
    try:
        written = _copy_path(key).stat().st_mtime
    except OSError:
        return False
    return _young(key, written)


def _young(key: tuple, downloaded: float) -> bool:
    """Whether ``key``'s copy, ``downloaded`` then (time.time()), is within its span and not set aside by a Refresh since."""
    return (downloaded >= _reused_not_before or _kept_through_refresh(key)) and time.time() - downloaded < reuse_span(key)


def _young_copy(key: tuple) -> tuple[float, object] | None:
    """``(when it was downloaded, the copy)`` kept for ``key`` if it is young enough to answer in place of its request (above); None otherwise."""
    if not _young_by_its_file(key):
        return None
    kept = _last_good_copy(key)
    return kept if kept is not None and _young(key, kept[0]) else None


def _copy_reused(key: tuple, fetched_wall: float) -> None:
    """Record that ``key``'s young copy answered in place of its request: in the drawing's line at its end (safeguard 3), else at once."""
    label = _copy_label(key)
    drawing = getattr(_log_state, "drawing", None)
    if drawing is None:
        print(f"  Note: {label}: its copy downloaded {_utc_text(fetched_wall)} used again (younger than its source's span).")
        return
    with drawing.lock:
        drawing.reused_copies[label] = min(fetched_wall, drawing.reused_copies.get(label, fetched_wall))
        drawing.reused_copy_keys.add(key)


def baked_alone(label: str, failure: Exception, last: pd.Timestamp) -> None:
    """Record that series ``label``'s recent part failed and its bake alone is drawn, to ``last``: in its source's warning at the drawing's end, else at once.

    Called by ``baked.with_recent_part`` and ``frame_with_recent_part``.
    ``label`` begins with its source's name (``config.SOURCE_NAMES``).
    """
    why = _why(failure)
    drawing = getattr(_log_state, "drawing", None)
    if drawing is None:
        print(f"  Warning: {label}: its recent values unavailable ({why}); drawn from its baked history, to {last:%Y-%m-%d}.")
        return
    with drawing.lock:
        drawing.fallback(_source_named(label), why).baked.setdefault(label, last)


def warn_once(text: str) -> None:
    """Write warning line ``text`` once in the drawing under way, whoever asks for it again; at once outside a drawing (batch 51.1).

    For a source asked for each chart of a drawing, whose failure would
    otherwise be written once per chart (``fx``'s newer rates). A silent pass
    before them doesn't count (``silent_pass``).
    """
    drawing = getattr(_log_state, "drawing", None)
    if drawing is not None:
        with drawing.lock:
            if text in drawing.warned:
                return
            drawing.warned.add(text)
    print(text)


@contextlib.contextmanager
def silent_pass() -> Iterator[None]:
    """A pass made for its downloads or its dates alone, before the charts are drawn (``plotting.resolve_start``): what the calling thread prints meanwhile is discarded.

    Nor is a line ``warn_once`` writes in it counted as written, so that the
    drawing writes it when it comes to it. Until 2026-12-27 it was: a source to
    be named wherever its figures are drawn (the Riksbank, the Swiss National
    Bank) went unnamed in the message log with three nations or more, their
    downloads being made side by side in such a pass.
    """
    drawing = getattr(_log_state, "drawing", None)
    before = set() if drawing is None else set(drawing.warned)
    try:
        with this_thread_output_to(None):
            yield
    finally:
        if drawing is not None:
            with drawing.lock:
                drawing.warned &= before


def _why(failure: BaseException) -> str:
    return str(failure) or type(failure).__name__


def source_name(host: str) -> str:
    """A source's name in the message log (``config.SOURCE_NAMES``), the host itself for one not named there."""
    return SOURCE_NAMES.get(host, host)


def _source_named(label: str) -> str:
    """The source whose name ``label`` begins with (the longest that fits), else the label itself."""
    names = sorted(set(SOURCE_NAMES.values()), key=len, reverse=True)
    return next((name for name in names if label.startswith(f"{name} ")), label)


def _within(name: str, label: str) -> str:
    """``label`` without its source's name in front: "FRED DGS10" -> "DGS10"."""
    return label[len(name) + 1 :] if label.startswith(f"{name} ") else label


def _utc_text(wall: float) -> str:
    """``2026-10-21 18:30 UTC``."""
    return f"{datetime.fromtimestamp(wall, timezone.utc):%Y-%m-%d %H:%M} UTC"


# ---------------------------------------------------------------------------
# The message log's download lines
# ---------------------------------------------------------------------------
# Terry, 2026-10-12: a time stamp in UTC only for a real download from a
# source. So each real download is logged with the time it began,
# "2026-10-13 14:32:05 -> Bank of Canada benchmark yields", once for each
# group of downloads named by ``downloads_of``, however many requests the
# group makes. A download served again from the session's cache is not
# logged by itself; a drawing ends with one line counting them ("Reused 14
# earlier downloads, the oldest from 2026-10-13 16:32:05 UTC"), since how old
# the data are still matters. The built-in history (the baked and transcribed data)
# is never logged: it is the same on every run.
#
# A drawing (``drawing_downloads``) writes its lines where its thread's
# output went when it began. The trial pass of ``plotting.resolve_start``
# discards everything it prints, but its downloads are real ones, and the
# real pass then finds them in the cache: they are logged once, by the
# trial pass, and are not counted as reused (they were fetched during
# this drawing).


@dataclass
class _Group:
    """A group of downloads named by ``downloads_of``; its line is written at its first real download."""

    label: str
    logged: bool = False


@dataclass
class _Fallback:
    """What a drawing drew in place of one source's answers, for one cause: its warning at the drawing's end (batch 19.4)."""

    # A group of downloads (its label) -> when its oldest copy used was downloaded (time.time()).
    copies: dict[str, float] = field(default_factory=dict)
    # A series drawn from its bake alone (its label) -> the bake's last date.
    baked: dict[str, pd.Timestamp] = field(default_factory=dict)
    # A series a stand-in was asked for while its source is down for the day (its label) -> what the stand-in gave
    # ("the Bank of Canada's V41690973, 2026-11-01 added"; batch 49, ``stand_in_asked``).
    stand_ins: dict[str, str] = field(default_factory=dict)

    def warning(self, name: str, why: str) -> str:
        """``  Warning: FRED: WHY. 13 series drawn from their baked history: DGS2, DGS10 to 2026-10-21; GDP to 2026-04-01. ...``

        The cause once; the series grouped by how far their bake reaches,
        the latest first (Terry, 2026-10-22, decision 53), each named
        without its source's name; the copies by when they were downloaded,
        each by its group's whole label ("FRED Treasury yields", "Canadian
        policy rate"): a group may draw on two sources ("ECB and Eurostat
        government debt"), and is then listed in each one's warning.
        """
        parts = [f"  Warning: {name}: {why}."]
        if self.baked:
            reach: dict[pd.Timestamp, list[str]] = {}
            for label, last in self.baked.items():
                reach.setdefault(last, []).append(_within(name, label))
            count = len(self.baked)
            groups = "; ".join(f"{', '.join(series)} to {last:%Y-%m-%d}" for last, series in sorted(reach.items(), reverse=True))
            parts.append(f"{count} series drawn from {'its' if count == 1 else 'their'} baked history: {groups}.")
        downloaded: dict[str, list[str]] = {}
        for label, when in sorted(self.copies.items(), key=lambda item: item[1]):
            downloaded.setdefault(_utc_text(when), []).append(label)
        for when, labels in downloaded.items():
            parts.append(f"Drawn from {'its last good copy' if len(labels) == 1 else 'their last good copies'}, "
                         f"downloaded {when}: {'; '.join(labels)}.")
        if self.stand_ins:
            given = "; ".join(f"{_within(name, label)}, {said}" for label, said in self.stand_ins.items())
            parts.append(f"Stand-ins asked for newer periods: {given}.")
        return " ".join(parts) + "\n"


@dataclass(frozen=True)
class HandedOver:
    """A source's answer read by a visitor's browser, for that visitor's drawings alone (``handed_over``)."""

    body: bytes
    read: float  # when (time.time())


@dataclass
class _Drawing:
    """One drawing's download log (``drawing_downloads``)."""

    write: Callable[[str], object]
    began: float  # time.monotonic() when the drawing began
    reused: dict[tuple, float] = field(default_factory=dict)  # cache key -> when it was fetched (time.time())
    # A group of downloads (its label) whose source failed and whose last good
    # copy was drawn -> (when the oldest copy used was downloaded, time.time();
    # why the source failed). Batch 20.
    copies: dict[str, tuple[float, str]] = field(default_factory=dict)
    # A source that failed, and why -> what was drawn in place of its answers:
    # one warning each at the drawing's end (batch 19.4).
    fallbacks: dict[tuple[str, str], _Fallback] = field(default_factory=dict)
    # A request (cache key) that failed in this drawing -> its failure: not asked
    # again before the drawing ends (``_cached``).
    failed: dict[tuple, Exception] = field(default_factory=dict)
    # A host that failed as unavailable in this drawing (``_unavailable``) -> its
    # failure: asked nothing more before the drawing ends (batch 19.3, ``host_turn``).
    unavailable: dict[str, Exception] = field(default_factory=dict)
    # Its tasks may run side by side (``in_parallel``): ``copies`` is read and then written.
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    # What the wait line learns from (batch 35.1, ``wait``): each real download
    # that succeeded, as (the nation asking or None, cache key, seconds, less
    # any wait for its host's turn), in the order they ended; each nation's
    # requests, kept or not; the seconds the quotes of the moment took (never cached).
    requests: list[tuple[str | None, tuple, float]] = field(default_factory=list)
    asked: dict[str, set[tuple]] = field(default_factory=dict)
    quote_seconds: float = 0.0
    # A request brought with others by one request of many (batch 54.8 (a)), its time in ``requests`` its share ->
    # how many that request brought (batch 53.1: the wait line counts FRED's requests, not its series).
    together: dict[tuple, int] = field(default_factory=dict)
    # A group of downloads (its label) answered by young copies kept on disk in place of
    # its requests (batch 54.8 (b), ``_copy_reused``) -> when the oldest was downloaded (time.time()).
    reused_copies: dict[str, float] = field(default_factory=dict)
    reused_copy_keys: set[tuple] = field(default_factory=set)  # their requests: not counted again as "Reused"
    # The warnings ``warn_once`` has written in this drawing (batch 51.1).
    warned: set[str] = field(default_factory=set)
    # Answers the visitor's browser read, by address (``handed_over``); those used, so each is logged once.
    handed: Mapping[str, HandedOver] = field(default_factory=dict)
    handed_used: set[str] = field(default_factory=set)
    # A bank's announcements (their address) not had from their source in this
    # drawing -> the last day the bank's own series holds (``note_unread``).
    unread: dict[str, pd.Timestamp] = field(default_factory=dict)
    # The groups of downloads named once for the whole drawing, by label (``downloads_of``'s ``once``).
    groups_once: dict[str, _Group] = field(default_factory=dict)
    # Set by the front end once the choices drawn have changed (batch 54.9, ``stop_if_left_behind``); None: never stopped.
    stopped: threading.Event | None = None
    # The sources (hosts) this drawing drew without because a failure is held -> until when (time.time()), 54.39 (b).
    held: dict[str, float] = field(default_factory=dict)

    def copies_used(self) -> list[str]:
        """The sources drawn from their last good copies, each with the copy's date: "FRED Treasury yields (2026-10-21 18:30 UTC)"."""
        return [f"{label} ({_utc_text(when)})" for label, (when, _why) in self.copies.items()]

    def fallback(self, name: str, why: str) -> _Fallback:
        """Source ``name``'s record for failure ``why`` (made at its first use); the caller holds ``lock``."""
        return self.fallbacks.setdefault((name, why), _Fallback())

    def write_closing_lines(self) -> None:
        """The drawing's last lines in the log (``drawing_downloads``): a warning for each source that failed, the copies and the downloads used again."""
        for (name, why), fallback in self.fallbacks.items():
            self.write(fallback.warning(name, why))
        if self.held and _download_cache is not None:  # 54.39 (b); not where the program ends with this drawing
            until: dict[str, list[str]] = {}
            for host, wall in sorted(self.held.items(), key=lambda item: item[1]):
                until.setdefault(_utc_text(wall), []).append(source_name(host))
            self.write("".join(
                f"Not asked again before {when}, ten minutes after it failed (the Refresh button asks at once): {'; '.join(names)}\n"
                for when, names in until.items()
            ))
        if self.reused_copies:  # batch 54.8 (b), safeguard 3: named, with the oldest's time
            labels = sorted(self.reused_copies, key=self.reused_copies.__getitem__)
            self.write(
                f"Copies kept on disk used again, each younger than its source's span (an hour; six for a monthly or "
                f"quarterly source), the oldest downloaded {_utc_text(self.reused_copies[labels[0]])}: {'; '.join(labels)}\n"
            )
        if self.reused:
            oldest = datetime.fromtimestamp(min(self.reused.values()), timezone.utc)
            # Always with its date, as the download lines are (Terry, 2026-10-24,
            # batch 24.3): with the time alone on the day it was, a saved log
            # read wrong where the date changed partway down, since the date was
            # judged against today, not against the lines above it.
            count = len(self.reused)
            self.write(
                f"Reused {count} earlier download{'' if count == 1 else 's'}, the oldest from {oldest:%Y-%m-%d %H:%M:%S} UTC\n"
            )


_log_state = threading.local()  # .groups: list[_Group]; .drawing: _Drawing | None


# ---------------------------------------------------------------------------
# A drawing left behind (batch 54.9)
# ---------------------------------------------------------------------------
# Terry, 2026-12-15 (decision 216): "if data is queued for download, but the
# user ticks a box (or makes some other change) that means that data isn't
# needed after all, does the pending download queue get edited so time isn't
# wasted downloading data when the user has already moved on from that
# request?" It did not: the window drew every chart of the old choices before
# the new ones, and the page stopped only between charts, its downloads all
# made. Now a drawing whose choices have changed stops before its next request
# and between charts. A request already sent finishes, and is kept, as every
# download made is: the next drawing often wants it.
#
# The stop is no source's failure: no last good copy or bake drawn for it, no
# host marked down, no NOT DRAWN line, nothing taught to the wait line. About
# a hundred readers catch ``Exception`` to draw a source's failure from what
# is held, so the stop is not one (``DrawingStopped`` is a ``BaseException``,
# as Streamlit's own stop of a page's run is): it passes them all, and
# ``in_parallel`` carries it from its threads to the drawing's own.


class DrawingStopped(BaseException):
    """The calling thread's drawing has been left behind by its front end: raised in place of its next request, caught by its worker alone (above)."""


def stop_if_left_behind() -> None:
    """Raise ``DrawingStopped`` if the calling thread's drawing has been left behind (``drawing_downloads``'s ``stopped``)."""
    drawing = getattr(_log_state, "drawing", None)
    if drawing is not None and drawing.stopped is not None and drawing.stopped.is_set():
        raise DrawingStopped("the choices drawn have changed")


def wait_unless_left_behind(shown: threading.Event, seconds: float) -> None:
    """Wait until ``shown`` is set, ``seconds`` at most, or the calling thread's drawing is left behind (``DrawingStopped``).

    The front ends' (54.39): the charts behind the tab in front are pure
    Python's work, as laying out the page is, and the two take turns, so the
    chart is let on the screen before the others are begun.
    """
    until = time.monotonic() + seconds
    while not shown.wait(0.05) and time.monotonic() < until:
        stop_if_left_behind()
    stop_if_left_behind()


def _groups() -> list[_Group]:
    """The calling thread's open groups, innermost last."""
    groups = getattr(_log_state, "groups", None)
    if groups is None:
        groups = _log_state.groups = []
    return groups


@contextlib.contextmanager
def downloads_of(label: str, *, once: bool = False) -> Iterator[None]:
    """Name the downloads the calling thread makes meanwhile, for the message log: one line for the group.

    The innermost group names a download. Usable as a decorator too.
    ``once``: one line for the whole drawing, however many times it names a
    group so (GitHub's copy of the bake, read a series at a time by each of
    the curves drawn from it; 9.48).
    """
    drawing = getattr(_log_state, "drawing", None)
    if once and drawing is not None:
        with drawing.lock:
            group = drawing.groups_once.setdefault(label, _Group(label))
    else:
        group = _Group(label)
    groups = _groups()
    groups.append(group)
    try:
        yield
    finally:
        groups.pop()


def log_download(fallback: str, began: float | None = None) -> None:
    """Log a real download about to begin, under its group's name, once per group.

    ``fallback`` names a download made outside any group (a source a later
    change forgot to name), so none goes unlogged. ``began`` (time.time()):
    when it began, for one brought by a request another thread made
    (FRED's, batch 54.8 (a)); now by default.
    """
    groups = _groups()
    if groups:
        group = groups[-1]
        if group.logged:
            return
        group.logged = True
        label = group.label
    else:
        label = fallback
    when = datetime.now(timezone.utc) if began is None else datetime.fromtimestamp(began, timezone.utc)
    line = f"{when:%Y-%m-%d %H:%M:%S} -> {label}\n"
    drawing = getattr(_log_state, "drawing", None)
    if drawing is not None:
        drawing.write(line)
    else:
        print(line, end="")


def _note_reused(key: tuple, fetched_at: float, fetched_wall: float) -> None:
    """Count a cached download served again, if it was fetched before the calling thread's drawing began."""
    drawing = getattr(_log_state, "drawing", None)
    if drawing is not None and fetched_at < drawing.began and key not in drawing.reused_copy_keys:
        drawing.reused[key] = fetched_wall


def handed_over(url: str, label: str) -> bytes | None:
    """``url``'s answer as the visitor's browser read it, if the calling thread's drawing was given one; None if not.

    The web page's, for a source that refuses the page's server and lets any
    page's script read it (``announced.OPEN_TO_BROWSERS``, 2026-12-09). It
    belongs to that visitor's drawing alone: never put in the downloads kept,
    which every visitor shares, nor in the last good copies. Logged once a
    drawing under ``label``, with the time the browser read it.
    """
    drawing = getattr(_log_state, "drawing", None)
    if drawing is None or url not in drawing.handed:
        return None
    answer = drawing.handed[url]
    with drawing.lock:
        first = url not in drawing.handed_used
        drawing.handed_used.add(url)
    if first:
        drawing.write(f"{datetime.fromtimestamp(answer.read, timezone.utc):%Y-%m-%d %H:%M:%S} -> {label}, read by this browser\n")
    return answer.body


def failed_in_this_drawing(url: str) -> bool:
    """Whether a request to ``url`` failed in the calling thread's drawing, though a last good copy may have answered in its place."""
    drawing = getattr(_log_state, "drawing", None)
    return drawing is not None and any(key[0] != "fred" and key[1] == url for key in list(drawing.failed))


def note_unread(url: str, last: pd.Timestamp) -> None:
    """Record in the calling thread's drawing that a bank's announcements at ``url`` could not be had, its own series ending ``last``."""
    drawing = getattr(_log_state, "drawing", None)
    if drawing is not None:
        with drawing.lock:
            drawing.unread[url] = min(last, drawing.unread.get(url, last))


@contextlib.contextmanager
def drawing_downloads(handed: Mapping[str, HandedOver] | None = None, stopped: threading.Event | None = None) -> Iterator[_Drawing]:
    """Log the downloads of one drawing (see above), and end with how many earlier ones it reused.

    ``handed``: the answers the visitor's browser read (``handed_over``).
    ``stopped``: set by the front end once the choices drawn have changed; the
    drawing then stops before its next request (``DrawingStopped``, batch
    54.9), and none of its closing lines is written: they say what was drawn.

    The window's worker, a web visitor's drawing and the command line's
    run each wrap their whole drawing in this, the trial pass included;
    the bake's run too (tools/bake_archives.py, tools/rebake.py), so that a
    host that fails as unavailable is asked nothing more in it (batch 19.3,
    ``host_turn``).
    It also ends with one warning for each source that failed (Terry,
    2026-10-22, decision 53: "one warning per source per drawing, the cause
    once, its series grouped by how far their bake reaches"): what was
    drawn from its last good copies (batch 20) and what from its bake alone
    (19.2), once however many times the drawing asked for it. Written at
    the end, the trial pass's silence cannot swallow it. Before, each copy
    and each series had a line of its own, each repeating the cause: 22 for
    the four nations' rates with every source failing. The drawing is
    yielded, so the window and the page can name the copies too
    (``_Drawing.copies_used``).
    """
    drawing = _Drawing(write=current_writer(), began=time.monotonic(), handed=handed or {}, stopped=stopped)
    previous = getattr(_log_state, "drawing", None)
    _log_state.drawing = drawing
    left_behind = False
    try:
        yield drawing
    except DrawingStopped:
        left_behind = True
        raise
    finally:
        _log_state.drawing = previous
        if not left_behind:
            drawing.write_closing_lines()


def in_parallel(tasks: Sequence[Callable[[], T]]) -> list[T | Exception]:
    """Run ``tasks`` at the same time, a thread each, in the calling thread's drawing; return each one's result or exception, in order.

    For work that mostly waits on downloads (batch 19.1: the trial pass of
    ``plotting.resolve_start`` prepares the nations side by side). Each host
    still gets one request at a time (``host_turn``). Each task belongs to
    the calling thread's drawing (``drawing_downloads``): its real downloads
    are logged as they happen, each line with its time, and its copies and
    reused downloads are counted there. What a task prints is held, and
    written where the calling thread's output goes once every task has
    ended, task by task in the order given, so the log reads as if they had
    run one after another. A task's exception is returned, not raised: the
    caller decides what it means. A drawing left behind (``DrawingStopped``,
    batch 54.9) is raised here, once every task has ended: each stops at its
    own next request.
    """
    drawing = getattr(_log_state, "drawing", None)
    nation = getattr(_log_state, "nation", None)  # tasks within one nation's preparation are its own (``task_for_nation`` names another)
    printed: list[list[str]] = [[] for _ in tasks]
    outcomes: list[T | Exception | None] = [None] * len(tasks)
    stops: list[DrawingStopped] = []

    def run(index: int) -> None:
        _log_state.drawing = drawing
        _log_state.nation = nation
        try:
            with this_thread_output_to(printed[index].append):
                outcomes[index] = tasks[index]()
        except DrawingStopped as stop:
            stops.append(stop)
        except Exception as exc:
            outcomes[index] = exc
        finally:
            _log_state.drawing = None

    threads = [threading.Thread(target=run, args=(index,), name=f"ratesplot task {index}") for index in range(len(tasks))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    if stops:
        raise stops[0].with_traceback(None)
    for text in printed:
        print("".join(text), end="")
    return outcomes  # type: ignore[return-value]  (every task has ended: no None is left)


def asking_for(nation: str | None) -> None:
    """Name the nation whose chart the calling thread's downloads are for, for the wait line (batch 35.1, ``wait``); None for none."""
    _log_state.nation = nation


def task_for_nation(nation: str, task: Callable[[], T]) -> Callable[[], T]:
    """``task``, for ``in_parallel``, its downloads named as nation ``nation``'s (``asking_for``): each task has a thread of its own."""

    def run() -> T:
        asking_for(nation)
        return task()

    return run


def note_quote_seconds(seconds: float) -> None:
    """Add one nation's quotes of the moment to the calling thread's drawing, for the wait line (batch 35.1)."""
    drawing = getattr(_log_state, "drawing", None)
    if drawing is not None:
        drawing.quote_seconds += seconds


def download_is_kept(key: tuple, *, young: bool = True) -> bool:
    """Whether a request (its cache key) would be answered from the kept downloads now, by ``_cached``'s own rule (batch 35.1); or by its young copy on disk (54.8 (b), safeguard 6), unless ``young`` is False (a request the wait line knows is always asked, batch 53.1)."""
    with _download_cache_lock:
        if _download_cache is not None and key in _download_cache:
            if _download_cache_max_age is None or time.monotonic() - _download_cache[key][0] <= _download_cache_max_age:
                return True
    return young and _young_by_its_file(key)


def always_asked(key: tuple) -> bool:
    """Whether request ``key`` is known in this run to be always asked of its source, never answered by a young copy (safeguard 1; the wait line's, batch 53.1)."""
    return _fresh(key)


def answered_together(host: str, key: tuple | None = None) -> int:
    """How many requests like ``key`` (any, None) one request to ``host`` can answer (batch 54.8 (a); the wait line's, 53.1): FRED's recent parts ``FRED_SERIES_A_REQUEST`` from its graph CSV, a series FRED is asked for whole, a series of its API (54.20) and any other host's one."""
    if host == FRED_HOST and (key is None or len(key) == 3) and fred_api_key() is None:
        return FRED_SERIES_A_REQUEST
    return 1


def enable_download_cache(max_age_seconds: float | None = None) -> None:
    """Keep every download for the rest of the session, or for ``max_age_seconds`` each (see above)."""
    global _download_cache, _download_cache_max_age
    with _download_cache_lock:
        if _download_cache is None:
            _download_cache = {}
        _download_cache_max_age = max_age_seconds


def download_cache_on() -> bool:
    """Whether downloads are being kept (``enable_download_cache``): the window, the web page, a command line without -s."""
    return _download_cache is not None


class Forgotten(NamedTuple):
    """What a Refresh did with the downloads older than an hour (``forget_downloads_older_than``)."""

    dropped: int  # to be asked again
    kept: int  # from a source that publishes monthly or slower, within its span (decision 235)


def forget_downloads_older_than(seconds: float) -> Forgotten:
    """Forget the cached downloads fetched more than ``seconds`` ago, but those within a longer span of their source's; return how many of each (the window's Refresh, the automatic refresh).

    No copy kept on disk before now answers in place of its request after it
    (batch 54.8 (b), safeguard 4: "Refresh and the automatic refresh ask
    everything again"), but those of a source that publishes monthly or
    slower, for its span (batch 54.22, decision 235; ``_kept_through_refresh``).
    """
    global _reused_not_before
    _reused_not_before = time.time()
    with _download_cache_lock:
        if _download_cache is None:
            return Forgotten(0, 0)
        now = time.monotonic()
        old = {key: now - fetched_at for key, (fetched_at, _wall, _result) in _download_cache.items() if now - fetched_at > seconds}
        dropped = [key for key, age in old.items() if not (_kept_through_refresh(key) and age < reuse_span(key))]
        for key in dropped:
            del _download_cache[key]
        return Forgotten(len(dropped), len(old) - len(dropped))


def longer_span_hours() -> float:
    """The span of a source that publishes monthly or slower, in hours, for the message log's words."""
    return _LONGER_REUSE_SECONDS / 3600


# ---------------------------------------------------------------------------
# A host checked once a day (batch 49)
# ---------------------------------------------------------------------------
# Terry, 2026-11-18, with Statistics Canada's data host sending every program
# Cloudflare's bot check: "we should build alternate access into the program as
# a fallback, in case the prime site is down for any reason ... The check would
# be only done once per calendar day, when Canadian data is called for. If the
# main site is not reachable, the fallback site is used for the rest of that
# calendar day, until another check if Canadian data is requested on the next
# calendar day." So the day's first request to such a host is its check. One
# that fails as unavailable (``_unavailable``: a bot check, a timeout, a
# connection never made, an outage page) marks the host down until the day
# ends, and nothing more is asked of it that day, in this drawing or any other:
# each request is answered at once from its last good copy (or fails, where it
# has none), and a series with a stand-in takes the stand-in's newer periods
# (``cdn_data.with_stand_ins``). A host that answers is asked as before, and a
# failure of one request (a 404, a 5xx after its retry) is not the host's and
# marks nothing. The day is Ottawa's, Statistics Canada's own, whatever the
# machine's zone: one day everywhere, the cloud's server included. The mark is
# kept beside the last good copies (``DOWN_TODAY_FILE``), so the command line
# run again the same day does not ask again; without them, for the process's
# life. Made and read only by the program's own ``_cached``: the harnesses,
# which replace it, neither mark a host nor meet a mark, so their charts stay
# those of the answers they hold.
DAILY_CHECKED_HOSTS = (STATCAN_HOST,)
DOWN_TODAY_FILE = "down_today.json"
CHECKING_TIMEZONE = "America/Toronto"
# 9.15 (decision 183 (6)): addresses whose bot check is their own, not their host's. On 2026-11-18 Cloudflare's
# challenge met every one of Statistics Canada's table ZIPs while its Web Data Service, on the same host, answered
# (batch 49). So a bot check met by an address starting with one of these marks neither its host unavailable in the
# drawing (``host_turn``) nor down for the day (``_cached``), and the bake reads the table from the WDS instead
# (``cdn_data.statcan_whole``). Any other failure of such an address is its host's, as before.
CHALLENGED_APART = (STATCAN_TABLE_URL.split("{", 1)[0],)
# A host whose terms say to ask nothing more once it answers 429, Too Many Requests: the Banque de France's Webstat
# (9.14; its terms, read 2026-11-24, allow 10,000 requests a day). Its 429 marks it down as a failed check does, until
# its own day ends: UTC, when its quota is reset (its X-RateLimit-Reset, 00:00 UTC, measured 2026-11-24).
RATE_LIMITED_HOSTS = {WEBSTAT_HOST: "UTC"}
_down_today: dict[str, tuple[str, str, float]] = {}  # host -> (its day, why it failed, when: time.time())
_down_today_lock = threading.Lock()


class HostDownToday(RuntimeError):
    """A request not made: its host failed the day's check (above). Raised in its place, as a host found unavailable in a drawing is."""

    def __init__(self, host: str, why: str, wall: float) -> None:
        super().__init__(f"not asked again today: it failed at {_utc_text(wall)}: {why}")
        self.host = host


def checking_day(wall: float | None = None, zone: str = CHECKING_TIMEZONE) -> str:
    """The calendar day in Ottawa (``CHECKING_TIMEZONE``), or ``zone``, at ``wall`` (time.time(), now by default), as ``YYYY-MM-DD``."""
    when = pd.Timestamp(time.time() if wall is None else wall, unit="s", tz="UTC").tz_convert(zone)
    return f"{when:%Y-%m-%d}"


def _day_zone(host: str) -> str:
    """The zone whose calendar day a mark on ``host`` lasts: its own for a host with a daily quota (``RATE_LIMITED_HOSTS``), else Ottawa's."""
    return RATE_LIMITED_HOSTS.get(host, CHECKING_TIMEZONE)


def _too_many_requests(failure: BaseException) -> bool:
    """Whether ``failure`` is a 429, Too Many Requests (requests' ``raise_for_status``; urllib's, FRED's API, 54.20)."""
    if isinstance(failure, urllib.error.HTTPError):
        return failure.code == 429
    return (isinstance(failure, requests.HTTPError) and failure.response is not None
            and failure.response.status_code == 429)


def host_down_today(host: str) -> HostDownToday | None:
    """Why ``host`` is not asked for the rest of today, as the failure raised in a request's place; None if it is asked.

    What this process knows: a mark another run left in the day's file is
    read by the first request to the host (``_checked_down``), so a process
    that has asked nothing of it says None.
    """
    with _down_today_lock:
        mark = _down_today.get(host)
    if mark is None or mark[0] != checking_day(zone=_day_zone(host)):
        return None
    return HostDownToday(host, mark[1], mark[2])


def _checked_down(host: str) -> HostDownToday | None:
    """``host_down_today``, with today's mark first read from the copies' folder when this process has none (another run's)."""
    if host_down_today(host) is None and _copies_folder is not None:
        try:
            mark = json.loads((_copies_folder / DOWN_TODAY_FILE).read_text(encoding="utf-8"))[host]
            day, why, wall = str(mark["day"]), str(mark["why"]), float(mark["at"])
        except (OSError, ValueError, KeyError, TypeError):
            pass  # no file, or no mark for the host: not found down
        else:
            if day == checking_day(zone=_day_zone(host)):
                with _down_today_lock:
                    _down_today[host] = (day, why, wall)
    return host_down_today(host)


def _mark_down_today(host: str, failure: BaseException) -> None:
    """Mark ``host`` down until the day ends, in this process and in the copies' folder (above)."""
    wall = time.time()
    mark = (checking_day(wall, _day_zone(host)), _why(failure), wall)
    with _down_today_lock:
        _down_today[host] = mark
        if _copies_folder is None:
            return
        path = _copies_folder / DOWN_TODAY_FILE
        try:
            try:
                marks = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                marks = {}
            marks[host] = {"day": mark[0], "why": mark[1], "at": wall}
            written = path.with_suffix(".tmp")
            written.write_text(json.dumps(marks, indent=1), encoding="utf-8")
            written.replace(path)
        except OSError as exc:  # said, not swallowed: the mark still holds in this process
            print(f"  Note: {source_name(host)}'s mark for today could not be kept in {path} ({exc}).")


def stand_in_asked(host: str, label: str, said: str) -> None:
    """Record what a stand-in gave series ``label`` while ``host`` is down for the day (batch 49): in the host's warning at the drawing's end, else at once.

    ``label`` begins with the source's name ("Statistics Canada consumer
    price index"); ``said`` is what the stand-in gave ("the Bank of Canada's
    V41690973, 2026-11-01 added"). Under the cause the drawing met first,
    so the warning that names the last good copies names the stand-ins too.
    """
    drawing = getattr(_log_state, "drawing", None)
    if drawing is None:
        print(f"  Note: {label}: {said}.")
        return
    failure = drawing.unavailable.get(host) or host_down_today(host)
    why = _why(failure) if failure is not None else "not answering"
    with drawing.lock:
        drawing.fallback(source_name(host), why).stand_ins[label] = said


# ---------------------------------------------------------------------------
# A source that is down, left alone for ten minutes (54.39 (b))
# ---------------------------------------------------------------------------
# Terry's log of 2026-12-23: the Australian Bureau of Statistics, answering
# 503, was asked nine times at each of four drawings running, 35 s each time
# with every request's retry. "Are we still downloading too much, too
# frequently?" A request that failed was remembered for its own drawing alone
# (decision 52: "the next drawing tries again"). Now a server's error (5xx,
# after its retry) holds its request, and a host not answering
# (``_the_hosts_failure``) every request to it, for ``FAILURE_HELD_SECONDS``:
# a later drawing meets the same failure at once and draws the last good copy
# or the bake, with the usual warning. The Refresh button lets go of them all
# (``ask_failed_again``); the automatic refresh, every few minutes, does not.
# Kept for the process alone, and heeded only in a drawing. The first failure
# object is the one met again, so a bot check stays one (19.3), and it carries
# the time it is held until, so meeting it does not hold it longer.

_held: dict[str | tuple, Exception] = {}  # a host, or a request's cache key -> the failure held
_held_lock = threading.Lock()
_HELD_UNTIL = "ratesplot_held_until"  # a held failure's attribute: (time.monotonic(), time.time()) when it is let go


def _hold(what: str | tuple, failure: Exception) -> None:
    """Hold ``failure`` against a host, or against one request (its cache key), for the drawings of the next ten minutes (above)."""
    if getattr(failure, _HELD_UNTIL, None) is None:
        try:
            setattr(failure, _HELD_UNTIL, (time.monotonic() + FAILURE_HELD_SECONDS, time.time() + FAILURE_HELD_SECONDS))
        except AttributeError:  # an exception that takes no attribute: asked again, as before
            return
    with _held_lock:
        _held[what] = failure
    drawing = getattr(_log_state, "drawing", None)
    if drawing is not None:
        drawing.held[what if isinstance(what, str) else host_of(what)] = getattr(failure, _HELD_UNTIL)[1]


def _held_failure(*whats: str | tuple) -> Exception | None:
    """The failure held against the first of ``whats`` (hosts, cache keys) that has one, noted for the drawing's closing lines; None if each may be asked."""
    drawing = getattr(_log_state, "drawing", None)
    if drawing is None:
        return None
    for what in whats:
        failure = _failure_held(what)
        if failure is not None:
            drawing.held[what if isinstance(what, str) else host_of(what)] = getattr(failure, _HELD_UNTIL)[1]
            return failure
    return None


def _failure_held(what: str | tuple) -> Exception | None:
    """The failure held now against a host or a request, one whose ten minutes are over let go."""
    with _held_lock:
        failure = _held.get(what)
        if failure is not None and time.monotonic() >= getattr(failure, _HELD_UNTIL)[0]:
            del _held[what]
            failure = None
    return failure


def is_held(key: tuple) -> bool:
    """Whether request ``key`` would not be made now, it or its host having failed in the last ten minutes (the wait line's)."""
    return _failure_held(key) is not None or host_is_held(host_of(key))


def host_is_held(host: str) -> bool:
    """Whether nothing would be asked of ``host`` now, it having not answered in the last ten minutes (the wait line's)."""
    return _failure_held(host) is not None


def ask_failed_again(host: str | None = None) -> list[str]:
    """Let go of the failures held (above), every one or ``host``'s: the next drawing asks again. Return the sources they were of, by name."""
    with _held_lock:
        let_go = {what: what if isinstance(what, str) else host_of(what) for what in _held}
        let_go = {what: its_host for what, its_host in let_go.items() if host is None or its_host == host}
        for what in let_go:
            del _held[what]
    return sorted({source_name(its_host) for its_host in let_go.values()})


# ---------------------------------------------------------------------------
# A request another thread is making (batch 54.23)
# ---------------------------------------------------------------------------
# Terry's log of 2026-12-20 named the ECB's main refinancing rate eight times
# in one drawing: the euro area's nations, prepared side by side, each asked
# for it before the first one's answer was kept (decision 233, "54.23 One
# shared request"). So a thread asking for what another is downloading waits
# for that download and takes its answer, or its failure, as if it had found
# the download kept, or failed, a moment later: no request of its own, no
# line in the log, no time for the wait line. The harnesses' stand-ins for
# ``_cached`` do not do this.


@dataclass(eq=False)
class _UnderWay:
    """A download one thread is making (``_cached``), for the threads asking the same request meanwhile."""

    ended: threading.Event = field(default_factory=threading.Event)
    answer: tuple[object] | None = None  # what it brought (None among the answers: a 404 asked for with ``missing_ok``)
    failure: Exception | None = None  # why it brought nothing; neither, its thread was interrupted


_under_way: dict[tuple, _UnderWay] = {}  # by request; read and written under ``_download_cache_lock``


def _begun_or_joined(key: tuple) -> tuple[_UnderWay, bool]:
    """``key``'s download, and whether the calling thread is to make it: begun for this thread, or another's once it has ended.

    Called outside any host's turn (``host_turn``), so the thread waited for
    can always take its own.
    """
    while True:
        with _download_cache_lock:
            under_way = _under_way.get(key)
            if under_way is None:
                under_way = _under_way[key] = _UnderWay()
                return under_way, True
        under_way.ended.wait()
        if under_way.answer is not None or under_way.failure is not None:
            return under_way, False


def _kept_download(key: tuple) -> tuple[object] | None:
    """``(the download,)`` this process keeps for ``key``, if it is young enough, counted for the message log; None without one."""
    with _download_cache_lock:
        if _download_cache is not None and key in _download_cache:
            fetched_at, fetched_wall, result = _download_cache[key]
            if _download_cache_max_age is None or time.monotonic() - fetched_at <= _download_cache_max_age:
                _note_reused(key, fetched_at, fetched_wall)
                return (result,)
    return None


def _failed_before(key: tuple) -> Exception | None:
    """Why ``key`` is not to be asked: its own failure in the drawing under way, its host's, either's held from one of the last ten minutes (54.39 (b)), or its host's mark for the day; None if it may be."""
    drawing = getattr(_log_state, "drawing", None)
    host = host_of(key)
    if drawing is not None:
        failure = drawing.failed.get(key) or drawing.unavailable.get(host)
        if failure is not None:
            return failure
    # Failed today's check (batch 49), or said 429 (9.14): not asked before the day ends; else not for ten minutes (54.39 (b)).
    marked = _checked_down(host) if host in DAILY_CHECKED_HOSTS or host in RATE_LIMITED_HOSTS else None
    return marked or _held_failure(key, host)


def _downloaded(key: tuple, download: Callable[[], T]) -> T:
    """Make ``key``'s request (``_cached``): its time noted for the wait line, its answer kept on disk (the last good copies) and in this process."""
    stop_if_left_behind()  # another thread's request waited for, perhaps, before this one is made
    drawing = getattr(_log_state, "drawing", None)
    began = time.monotonic()
    turns_before = getattr(_log_state, "turns", 0.0)
    _log_state.share = None
    result = download()
    if drawing is not None:
        seconds = time.monotonic() - began - (getattr(_log_state, "turns", 0.0) - turns_before)
        # A series of FRED's asked with others (batch 54.8 (a)): its share of the request's time, the same for each.
        share = _log_state.share
        drawing.requests.append((getattr(_log_state, "nation", None), key, seconds if share is None else share))
        if share is not None:
            drawing.together[key] = _log_state.together
    if _copies_folder is not None and result is not None and key[-1] != NEVER_ON_DISK:  # None: a 404 asked for with missing_ok
        _keep_copy(key, result)
    with _download_cache_lock:
        if _download_cache is not None:
            _download_cache[key] = (time.monotonic(), time.time(), result)
    return result


def _cached(key: tuple, download: Callable[[], T]) -> T:
    """Return the cached result for ``key``, downloading it first if needed (or if caching is off).

    A result older than the cache's age limit is downloaded again. Of threads
    asking for the same missing key at once, one downloads it and the others
    take its answer or its failure (batch 54.23, above).
    A result served again is counted for the message log (``_note_reused``);
    ``download`` logs a real one itself (``log_download``), so the harnesses'
    stand-ins for this function log what they really download, and nothing else.
    With the last good copies on (batch 20, above), each real download that
    succeeds is kept on disk, and one that fails returns its kept copy, if
    there is one, and is named in the drawing's log; a copy is not put in
    the memory cache, so the next drawing asks the source again.

    What the wait line learns from is noted here (batch 35.1, ``wait``): the
    nation asking (``asking_for``), and a real download's time, less the time it
    waited for its host's turn, so a host's figure is its own answer's.

    Nor is one that failed with a server's error, or whose host did not
    answer, in the ten minutes after it (54.39 (b), ``_hold``).
    A request that failed is not made again in the same drawing (Terry,
    2026-10-21: the program must not become a nuisance to the servers it
    asks): its failure is raised again, or its copy returned, at once. The
    trial pass of ``plotting.resolve_start`` and the real pass after it are
    one drawing, so a source down was asked twice in a drawing before, each
    time with its retries. Nor is a request to a host that has failed as
    unavailable in the drawing (batch 19.3, ``host_turn``): its failure is
    raised at once, before the download is logged, and the request's copy
    returned if it has one, as if the request itself had failed.

    A drawing left behind stops here (batch 54.9, ``stop_if_left_behind``),
    whether the request would be made or is kept.
    """
    stop_if_left_behind()
    drawing = getattr(_log_state, "drawing", None)
    nation = getattr(_log_state, "nation", None)
    if drawing is not None and nation is not None:
        drawing.asked.setdefault(nation, set()).add(key)
    if getattr(_log_state, "fresh", 0):
        _fresh_keys.add(key)
    kept_now = _kept_download(key)
    if kept_now is not None:
        return kept_now[0]  # type: ignore[return-value]
    young = _young_copy(key)
    if young is not None:  # batch 54.8 (b): kept, as if downloaded when it was, so it ages as it would have
        fetched_wall, result = young
        _copy_reused(key, fetched_wall)
        with _download_cache_lock:
            if _download_cache is not None:
                _download_cache[key] = (time.monotonic() - max(time.time() - fetched_wall, 0.0), fetched_wall, result)
        return result  # type: ignore[return-value]
    earlier = _failed_before(key)
    first_met = False  # a failure of this thread's own request, which keeps its traceback
    if earlier is None:
        under_way, to_make = _begun_or_joined(key)
        if to_make:
            try:
                under_way.answer = _kept_download(key)  # both looks again: another thread's may have ended since
                under_way.failure = _failed_before(key) if under_way.answer is None else None
                if under_way.answer is None and under_way.failure is None:
                    under_way.answer = (_downloaded(key, download),)
            except Exception as failure:
                under_way.failure = failure
                first_met = True
                if drawing is not None:
                    drawing.failed[key] = failure  # before it is let go, so no thread of the drawing asks again
                    if may_pass(failure):  # the drawings of the next ten minutes do not either (54.39 (b))
                        _hold(key, failure)
                host = host_of(key)
                if host in DAILY_CHECKED_HOSTS and _the_hosts_failure(_url_of(key), failure):
                    _mark_down_today(host, failure)  # the day's check failed (batch 49)
                elif host in RATE_LIMITED_HOSTS and _too_many_requests(failure):
                    _mark_down_today(host, failure)  # its quota spent (9.14): nothing more asked of it today
            finally:
                with _download_cache_lock:
                    del _under_way[key]
                under_way.ended.set()
        if under_way.answer is not None:
            return under_way.answer[0]  # type: ignore[return-value]
        assert under_way.failure is not None
        earlier = under_way.failure
    if drawing is not None:
        drawing.failed[key] = earlier  # its host's too, or that of another drawing's request joined
    # Asked ahead of its reading (``fetch_fred_together``), it has no copy here: the reading draws its copy, and names it.
    kept = _last_good_copy(key) if _copies_folder is not None and not getattr(_log_state, "ahead", False) else None
    if kept is None:
        # One met before is raised with this call's traceback only: the object is the one raised
        # then, whose traceback (perhaps another thread's) each raise would extend.
        raise earlier if first_met else earlier.with_traceback(None)
    fetched_wall, copy = kept
    _copy_used(key, fetched_wall, earlier)
    return copy  # type: ignore[return-value]


def host_of(key: tuple) -> str:
    """The host a download's cache key asks (as ``host_turn`` names it): FRED's for ``("fred", ...)``, else its address's."""
    return urlsplit(_url_of(key)).netloc


def _url_of(key: tuple) -> str:
    """The address a download's cache key asks: FRED's for ``("fred", ...)``, else its own."""
    return FRED_CSV_URL if key[0] == "fred" else key[1]


class BotCheck(RuntimeError):
    """A source answered with a bot check (a "challenge" page) instead of data. Never retried.

    The Bundesbank's API sent one to every request from Buddug, which goes
    out through a VPN (2026-10-08 and 2026-10-13): a 303 to
    ``/.enodia/challenge?redirect=...``, then a page of its own or a 400.
    Asking again does not get past it, and the fix is on the machine's
    side (the VPN's split tunnelling), never in the request's headers.
    """

    def __init__(self, host: str, cause: str = "a VPN can cause this") -> None:
        super().__init__(f"{host} sent a bot check instead of data; {cause}")
        self.host = host


# Where a bot check sends a request (the Bundesbank's, measured 2026-10-08).
_BOT_CHECK_PATHS = ("/.enodia/challenge",)
# Cloudflare's: a 403 whose header ``Cf-Mitigated`` says "challenge" (Statistics Canada's data host to every program
# from the night of 2026-11-17, measured from Buddug's own address and the VPN's alike; Terry met it in his Chrome too).
CLOUDFLARE_CHALLENGE = "its site's Cloudflare check, which every program meets"


def _raise_if_cloudflare_check(response: requests.Response, url: str) -> None:
    """Raise ``BotCheck`` for Cloudflare's challenge in place of an answer, before its 403 reads as the request's own failure."""
    if response.status_code == 403 and response.headers.get("Cf-Mitigated", "").lower() == "challenge":
        raise BotCheck(urlsplit(url).netloc, CLOUDFLARE_CHALLENGE)


class SourcePage(RuntimeError):
    """A source answered a request for data with a web page (its outage or maintenance page). Never retried.

    Measured 2026-10-21, for hours: FRED answered every CSV request with its
    "Site Maintenance | St. Louis Fed" page, and Statistics Canada every
    table download (and its WDS service) with its "We're sorry! The website
    is currently unavailable" page, all with status 200. Read as data they
    gave a pandas ParserError and "File is not a zip file", each FRED series
    was asked for three times, and the web page's drawing failed with a
    traceback. The page's own title says what happened, so it is named.
    """

    def __init__(self, host: str, title: str) -> None:
        super().__init__(f"{host} sent a web page instead of data (“{title}”); the site may be down for maintenance")
        self.host = host
        self.title = title


# The start of a web page: an HTML document, after any blank lines and
# comments (Statistics Canada's outage page opens with "<!--Last modified
# ... -->"). No source the program reads sends HTML as its data: CSV, JSON,
# XML ("<?xml") and ZIP never begin so.
_WEB_PAGE_START = re.compile(rb"\A\s*(?:<!--.*?-->\s*)*<(?:!doctype\s+html|html)[\s>]", re.IGNORECASE | re.DOTALL)
_WEB_PAGE_TITLE = re.compile(rb"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)


def raise_if_web_page(url: str, body: bytes) -> None:
    """Raise ``SourcePage`` if ``body``, the answer to a request for data at ``url``, is a web page, naming its title."""
    if not _WEB_PAGE_START.match(body[:8192]):
        return
    found = _WEB_PAGE_TITLE.search(body[:65536])
    # FRED's title ends in a stray "<" ("Site Maintenance | St. Louis Fed<").
    title = " ".join(html.unescape(found.group(1).decode("utf-8", errors="replace")).split()).strip(" <") if found else ""
    raise SourcePage(urlsplit(url).netloc, title or "untitled")


# ---------------------------------------------------------------------------
# One request at a time to each host (batch 19.1)
# ---------------------------------------------------------------------------
# The nations' sources may be fetched side by side, but each host still gets
# one request at a time from the program, as when everything was fetched in
# turn: decision 42, "each host's own requests still in turn", so that the
# sources see one client asking, not several at once (Terry, 2026-10-21: the
# program must not become a nuisance to them). A host is the address's
# network location; a redirect to another host is not held apart.
#
# A host that fails as unavailable (a timeout, a refused connection, an
# outage page, a bot check: ``_unavailable``) is asked nothing more in that
# drawing (batch 19.3, Terry's decision 52, 2026-10-22): each of its later
# requests fails at once with the same failure, and is drawn from its last
# good copy or its bake, as if it had been asked. A failure of one request
# (not found, an answer that cannot be read) does not stop the others. The
# next drawing asks again. Before it, a drawing remembered a failed request,
# not a failed host, so each series of a host that was down was still asked:
# with FRED hanging, a U.S. chart with --policy made 42 requests, each ended
# by the 90 s timeout (about an hour; measured 2026-10-22 with a 5 s timeout).
_host_locks: dict[str, threading.Lock] = {}
_host_locks_lock = threading.Lock()


@contextlib.contextmanager
def host_turn(url: str, answered: threading.Event | None = None) -> Iterator[bool]:
    """Hold ``url``'s host for one request: another thread's request to the same host waits until it ends.

    In a drawing (``drawing_downloads``), a host that has failed as
    unavailable raises its failure again at once, before the request is
    made; a failure that makes it so is recorded here, before the host is
    let go, so the request of another thread waiting its turn is not made
    either. The request's checks of the answer (an outage page, a bot check)
    belong inside the turn for that reason.

    ``answered`` (FRED's series asked together, batch 54.8 (a)): set while
    this thread waits, it ends the wait without the turn, what was waited
    for having come in another thread's request. Yields True with the turn,
    False without it.

    A drawing left behind while it waited makes no request (batch 54.9):
    ``DrawingStopped`` in the turn's place, the host let go for the next.
    """
    host = urlsplit(url).netloc
    with _host_locks_lock:
        lock = _host_locks.setdefault(host, threading.Lock())
    drawing = getattr(_log_state, "drawing", None)
    waiting_since = time.monotonic()
    if answered is None:
        lock.acquire()
    else:
        taken = False
        while not answered.is_set():
            if lock.acquire(timeout=_ANSWERED_POLL_SECONDS):
                taken = True  # answered just after, perhaps: the caller looks, and makes no request
                break
        if not taken:
            _log_state.turns = getattr(_log_state, "turns", 0.0) + time.monotonic() - waiting_since
            yield False
            return
    try:
        # The time waited here is another request's, not this one's (``_cached``, for the wait line).
        _log_state.turns = getattr(_log_state, "turns", 0.0) + time.monotonic() - waiting_since
        stop_if_left_behind()
        # Found so in this drawing, or in one of the last ten minutes (54.39 (b); the quotes come this way, never cached).
        down = (drawing.unavailable.get(host) or _held_failure(host)) if drawing is not None else None
        if down is not None:
            # With this call's traceback only, as ``_cached`` raises a request's earlier failure.
            raise down.with_traceback(None)
        try:
            yield True
        except Exception as failure:
            if not hasattr(failure, _HOST_ATTRIBUTE):
                # Which source failed, for a chart not drawn (``source_failure``); urllib's errors do not say.
                with contextlib.suppress(AttributeError):
                    setattr(failure, _HOST_ATTRIBUTE, host)
            if drawing is not None and _the_hosts_failure(url, failure):
                drawing.unavailable.setdefault(host, failure)
                _hold(host, failure)
            raise
    finally:
        lock.release()


# The attribute ``host_turn`` gives a failure: the host it was asking.
_HOST_ATTRIBUTE = "ratesplot_host"


# ---------------------------------------------------------------------------
# A request asked once more (batch 19.3)
# ---------------------------------------------------------------------------
# Terry, 2026-10-22 (decision 52): "Retries: yes, one retry after 2 s, only
# for a dropped or reset connection or a 5xx; none for a 404 or other 4xx, an
# outage page, a bot check or a timeout". How each library reports each kind
# was measured against a server on this machine (2026-10-22): a connection
# reset, or closed without an answer, is requests' ConnectionError holding
# urllib3's ProtocolError (urllib's ConnectionResetError, RemoteDisconnected);
# an answer broken off, ChunkedEncodingError (urllib's IncompleteRead); a
# server that never answers, ReadTimeout (urllib's TimeoutError); a refused
# connection, ConnectionError holding a MaxRetryError whose reason is the
# connection never made (on Windows a refusal by this machine itself came as a
# ConnectTimeout, after its own retries); a 503, HTTPError.


def _dropped_part_way(failure: BaseException) -> bool:
    """Whether ``failure`` is a connection dropped or reset after it was made: an answer broken off, or none sent before it closed.

    Not a connection refused or never made, and not a timeout.
    """
    if isinstance(failure, requests.Timeout):
        return False
    if isinstance(failure, requests.exceptions.ChunkedEncodingError):
        return True
    if isinstance(failure, requests.ConnectionError):
        cause = failure.args[0] if failure.args else None
        if isinstance(cause, MaxRetryError):
            cause = cause.reason
        return isinstance(cause, ProtocolError)
    # urllib (FRED's requests): its own errors, or a URLError holding one.
    if isinstance(failure, urllib.error.URLError) and not isinstance(failure, urllib.error.HTTPError):
        failure = failure.reason  # type: ignore[assignment]  (an exception, or a string, which is no drop)
    return isinstance(failure, (http_client.IncompleteRead, ConnectionResetError, ConnectionAbortedError))


def _server_error(failure: BaseException) -> bool:
    """Whether ``failure`` is the server's own error status (5xx): requests' ``raise_for_status`` or urllib's."""
    if isinstance(failure, requests.HTTPError):
        return failure.response is not None and failure.response.status_code >= 500
    return isinstance(failure, urllib.error.HTTPError) and failure.code >= 500


def ask_again(host: str) -> None:
    """Forget, in the calling thread's drawing, that ``host`` failed: it is asked again. For the daily job, which waits and asks the ECB once more (54.33, ``bake.bake_ecb_history``)."""
    drawing = getattr(_log_state, "drawing", None)
    if drawing is not None:
        drawing.unavailable.pop(host, None)
        for key in [key for key in drawing.failed if host_of(key) == host]:
            del drawing.failed[key]
    ask_failed_again(host)


def may_pass(failure: BaseException) -> bool:
    """Whether ``failure`` may be over in a moment: its host not answering, or a server's error (5xx); not a refusal of the request itself."""
    return _unavailable(failure) or _server_error(failure)


def _unavailable(failure: BaseException) -> bool:
    """Whether ``failure`` says its host is not answering now: a timeout, a connection refused or never made, an outage page, a bot check, a 429 (9.14).

    Terry, 2026-10-22 (decision 52): "once a host fails as unavailable
    (timeout after retries, refused connection, outage page, bot check), ask
    it nothing more in that drawing". A failure of one request (a 404 or
    other error status, a 5xx after its retry, a connection dropped twice,
    an answer that cannot be read) is not the host's.
    """
    if isinstance(failure, (BotCheck, SourcePage, HostDownToday, requests.Timeout)):
        return True
    if _too_many_requests(failure):  # 429: the host asks to be asked nothing more for now (9.14)
        return True
    if _dropped_part_way(failure) or _server_error(failure):
        return False
    if isinstance(failure, requests.ConnectionError):  # refused, the name not found: the connection never made
        return True
    if isinstance(failure, urllib.error.HTTPError):  # urllib's error status (FRED's)
        return False
    # urllib: a URLError holding why the connection was never made, or a timeout while reading.
    return isinstance(failure, (urllib.error.URLError, TimeoutError))


def _the_hosts_failure(url: str, failure: BaseException) -> bool:
    """Whether ``failure`` of a request to ``url`` says its host is not answering (``_unavailable``), a bot check met by an address of ``CHALLENGED_APART`` being the request's own (9.15)."""
    if isinstance(failure, BotCheck) and url.startswith(CHALLENGED_APART):
        return False
    return _unavailable(failure)


def _with_retries(describe: str, attempt_once: Callable[[], T]) -> T:
    """Call ``attempt_once``, and once more after ``RETRY_WAIT_SECONDS`` if it failed part way or with a server error (see above).

    Every other failure is raised at once, and the second attempt's failure
    as it is, so callers see the real exception: a 404 or other 4xx, an
    outage page or a bot check, a refused connection, a timeout: a source
    that does not answer is not asked again seconds later, and in a drawing
    is asked nothing more (``host_turn``).
    """
    try:
        return attempt_once()
    except Exception as failure:
        if not (_dropped_part_way(failure) or _server_error(failure)):
            raise
        print(f"  {describe} failed ({failure}); asked once more in {RETRY_WAIT_SECONDS} s …")
    time.sleep(RETRY_WAIT_SECONDS)
    stop_if_left_behind()
    return attempt_once()


# ---------------------------------------------------------------------------
# A chart not drawn (batch 19.4)
# ---------------------------------------------------------------------------
# Terry, 2026-10-22, on follow-up 27 (decision 53), after the window wrote a
# whole traceback for the U.S. chart FRED's outage had left out, which read
# as a crash: "One line, but can it be bolded or in red, or something to make
# it more visible in a log of messages usually not inspected closely?" So a
# chart not drawn gets one line, "NOT DRAWN: the United States chart: FRED:
# ...", which the window shows red and bold; on the page, whose log is plain
# text, and in a saved log file, its first words stand out. The traceback is
# kept for an unexpected error, which it is needed to fix, before the line.
NOT_DRAWN = "NOT DRAWN"


def source_failure(failure: BaseException) -> tuple[str, str] | None:
    """``(the source's name, why)`` if ``failure``, or one it was raised from or while handling, is a source not answering (``_unavailable``); else None."""
    seen: set[int] = set()
    current: BaseException | None = failure
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if _unavailable(current):
            host = getattr(current, _HOST_ATTRIBUTE, None) or getattr(current, "host", None)
            return (source_name(host) if host else "a source", _why(current))
        current = current.__cause__ or current.__context__
    return None


def not_drawn(failure: BaseException) -> tuple[str, str | None]:
    """Why a chart was not drawn, and the traceback to log before its line (``not_drawn_line``): none for a source not answering."""
    found = source_failure(failure)
    if found is not None:
        return f"{found[0]}: {found[1]}", None
    return f"{type(failure).__name__}: {failure}", "".join(traceback.format_exception(failure))


def not_drawn_line(what: str, why: str) -> str:
    """``NOT DRAWN: the United States chart: FRED: timed out`` (``what``, "the United States chart" or "the charts"), with its newline."""
    return f"{NOT_DRAWN}: {what}: {why}\n"


def _keep_first_bytes(response: requests.Response, count: int) -> None:
    """Read the first ``count`` bytes of ``response``, asked for as a stream, as its whole content, and end its connection, what else it sends unread."""
    held = bytearray()
    for piece in response.iter_content(16_384):
        held += piece
        if len(held) >= count:
            break
    response.close()  # before the content is said to be read, or the connection would be kept for the rest to come by
    response._content, response._content_consumed = bytes(held[:count]), True


def _session_get(
    session: requests.Session,
    tag: str,
    url: str,
    params: dict | None,
    *,
    timeout: int,
    cached: bool = True,
    missing_ok: bool = False,
    secret_headers: Callable[[], dict[str, str]] | None = None,
    page: bool = False,
    first_bytes: int | None = None,
) -> requests.Response | None:
    """GET ``url`` through ``session``, asked once more for a dropped connection or a server error (``_with_retries``); cached under ``(tag, url, params)`` unless ``cached`` is False.

    With ``missing_ok`` a 404 returns None at once: the thing does not exist
    (yet), and asking again will not change that.
    With ``page`` the answer is a web page by nature (the Federal Reserve's
    statements, batch 32.7), so it is not read as an outage page
    (``raise_if_web_page``); its reader checks what it holds.
    ``secret_headers`` (Webstat's key, 9.14): headers sent with this request
    alone, read as it is downloaded (so a harness answering from its own
    cache needs none), never part of the cache's key; the answer is returned
    without its request (``Response.request``, and each redirect's), which
    holds them, since an answer is kept on disk as it is (the last good
    copies, a harness's cache).
    ``first_bytes``: so many of the answer's first bytes alone, asked for by a
    ``Range`` and the rest left unread if more is sent (``_keep_first_bytes``);
    the caller's ``tag`` must name them, the cache's key holding nothing else
    of them (``br_get``).
    """
    headers: dict[str, str] | None = None if first_bytes is None else {"Range": f"bytes=0-{first_bytes - 1}"}

    def attempt() -> requests.Response | None:
        # The answer checked in the host's turn, so an outage page or a bot check marks it unavailable (host_turn).
        with host_turn(url):
            response = session.get(url, params=params, timeout=timeout, headers=headers, **({} if first_bytes is None else {"stream": True}))
            if first_bytes is not None:
                _keep_first_bytes(response, first_bytes)
            if secret_headers is not None:
                response.request = None  # type: ignore[assignment]
                for earlier in response.history:
                    earlier.request = None  # type: ignore[assignment]
            # Before the status: the check's own page may be a 400, which would be read as the request's own failure.
            if any(path in response.url for path in _BOT_CHECK_PATHS):
                raise BotCheck(urlsplit(url).netloc)
            _raise_if_cloudflare_check(response, url)
            if missing_ok and response.status_code == 404:
                return None
            response.raise_for_status()
            # Not after a redirect: that is the source's own answer, which its
            # caller reads (the Bank of England's error page, uk_data.iadb_series).
            if not response.history and not page:
                raise_if_web_page(url, response.content)
        return response

    def download() -> requests.Response | None:
        nonlocal headers
        if secret_headers is not None:
            headers = secret_headers()  # before the download is logged: without a key, none is made
        log_download(url)
        return _with_retries(f"{tag.capitalize()} request", attempt)

    if not cached:
        return download()
    # A Response keeps its body, so a cached one can be read again by later callers.
    return _cached((tag, url, tuple(sorted((params or {}).items()))), download)


def canadian_get(
    url: str,
    params: dict | None = None,
    *,
    timeout: int = HTTP_TIMEOUT_SECONDS,
) -> requests.Response:
    """GET a Bank of Canada or Statistics Canada URL, asked once more for a dropped connection or a server error (``_with_retries``).

    Args:
        url: Complete endpoint URL.
        params: Optional query parameters, such as ``start_date``.
        timeout: Per-request timeout in seconds.
    """
    response = _session_get(CANADIAN_SESSION, "canadian", url, params, timeout=timeout)
    assert response is not None  # only missing_ok returns None
    return response


def canadian_post(url: str, payload: object, *, timeout: int) -> requests.Response:
    """POST ``payload`` as JSON to a Statistics Canada service (its WDS), once; cached and kept as the GETs are.

    One attempt, not retried: it is the fallback for a table that has just
    failed. Through the cache, a drawing does not ask it twice (the trial or
    side-by-side pass, then the chart), and its last good copy is kept.
    """

    def download() -> requests.Response:
        log_download(url)
        with host_turn(url):
            response = CANADIAN_SESSION.post(url, json=payload, timeout=timeout)
            _raise_if_cloudflare_check(response, url)
            response.raise_for_status()
            # Its outage page arrives with status 200 too (2026-10-21; SourcePage).
            raise_if_web_page(url, response.content)
        return response

    return _cached(("canadian-post", url, json.dumps(payload, sort_keys=True)), download)


def uk_get(
    url: str,
    params: dict | None = None,
    *,
    timeout: int = HTTP_TIMEOUT_SECONDS,
) -> requests.Response:
    """GET a Bank of England or Office for National Statistics URL (``uk_data``), asked once more and cached as the others are."""
    response = _session_get(UK_SESSION, "uk", url, params, timeout=timeout)
    assert response is not None  # only missing_ok returns None
    return response


def de_get(
    url: str,
    params: dict | None = None,
    *,
    timeout: int = HTTP_TIMEOUT_SECONDS,
) -> requests.Response:
    """GET a Bundesbank, ECB or Eurostat URL (``de_data``), asked once more and cached as the others are.

    The Bundesbank's whole-series download once broke off part way from the
    laptop and answered on the next try (2026-10-06): the retry covers that.
    """
    response = _session_get(DE_SESSION, "de", url, params, timeout=timeout)
    assert response is not None  # only missing_ok returns None
    return response


def bpstat_get(
    url: str,
    params: dict | None = None,
    *,
    timeout: int = HTTP_TIMEOUT_SECONDS,
) -> requests.Response:
    """GET a Banco de Portugal BPstat URL (``euro_data.bpstat_download``, 9.13), asked once more and cached as the others are."""
    response = _session_get(BPSTAT_SESSION, "bpstat", url, params, timeout=timeout)
    assert response is not None  # only missing_ok returns None
    return response


def bde_get(
    url: str,
    params: dict | None = None,
    *,
    timeout: int = HTTP_TIMEOUT_SECONDS,
) -> requests.Response:
    """GET a Banco de España table (``euro_data.bde_download``, batch 51.3), asked once more and cached as the others are."""
    response = _session_get(BDE_SESSION, "bde", url, params, timeout=timeout)
    assert response is not None  # only missing_ok returns None
    return response


def dk_get(
    url: str,
    params: dict | None = None,
    *,
    timeout: int = HTTP_TIMEOUT_SECONDS,
) -> requests.Response:
    """GET a Statistics Denmark data API URL (``dk_data.statbank_download``, batch 14.3), asked once more and cached as the others are."""
    response = _session_get(DK_SESSION, "dk", url, params, timeout=timeout)
    assert response is not None  # only missing_ok returns None
    return response


def bis_get(
    url: str,
    params: dict | None = None,
    *,
    timeout: int = HTTP_TIMEOUT_SECONDS,
) -> requests.Response:
    """GET a BIS data API URL (``bis_data.bis_download``, batch 14.3) or its bulk file (``bis_data.bis_bulk_download``), asked once more and cached as the others are."""
    response = _session_get(NO_SESSION, "bis", url, params, timeout=timeout)
    assert response is not None  # only missing_ok returns None
    return response


def metals_get(
    url: str,
    params: dict | None = None,
    *,
    page: bool = False,
    timeout: int = HTTP_TIMEOUT_SECONDS,
) -> requests.Response:
    """GET a source of gold's and silver's prices (``metals``, 54.13), asked once more and cached as the others are; ``page`` for the World Bank's web page."""
    response = _session_get(METALS_SESSION, "metals", url, params, timeout=timeout, page=page)
    assert response is not None  # only missing_ok returns None
    return response


def oecd_get(key: str, *, timeout: int = HTTP_TIMEOUT_SECONDS, url: str = OECD_REVENUE_URL) -> requests.Response:
    """GET one key of the OECD's revenue table (``revenue_sources``, batch 58.1), or of its share prices (``OECD_SHARES_URL``, batch 57), as CSV, asked once more and cached as the others are; the bake alone asks it."""
    response = _session_get(OECD_SESSION, "oecd", url.format(key=key), {"format": "csvfile"}, timeout=timeout)
    assert response is not None  # only missing_ok returns None
    return response


class SourceRefused(ValueError):
    """A source refused the program's request: taken as no, nothing more asked of it in the run nor another way (``rbi_get``, ``mofcn_get``); the bake fails the series asked for, so that it is seen (``bake.bake_rbi_history``)."""


# The answers taken as a refusal: the Reserve Bank of India's 418 "Unauthorised Access" (its robots.txt, 2026-12-24), and
# the usual ones.
REFUSALS = (401, 403, 418, 429)


def _get_for_the_bake(session: requests.Session, whose: str, url: str, timeout: int) -> requests.Response:
    """GET a page of a source the bake alone may ask, ``whose`` in the message: asked once, whatever comes of it, no second try, no copy kept or drawn from; a refusal (``REFUSALS``) raises ``SourceRefused``."""
    log_download(url)
    with host_turn(url):
        response = session.get(url, timeout=timeout)
        if response.status_code in REFUSALS:
            raise SourceRefused(f"{whose} refused the request ({response.status_code})")
        response.raise_for_status()
    return response


def rbi_get(url: str, *, timeout: int = HTTP_TIMEOUT_SECONDS) -> requests.Response:
    """GET one of the Reserve Bank of India's pages or documents, for the bake alone (``rbi_data``; no drawing asks the Bank: decision 264; ``_get_for_the_bake``)."""
    return _get_for_the_bake(RBI_SESSION, "the Reserve Bank of India", url, timeout)


def mofcn_get(url: str, *, timeout: int = HTTP_TIMEOUT_SECONDS) -> requests.Response:
    """GET one of China's Ministry of Finance's pages, for the bake alone (``mofcn_data``; no drawing asks the ministry: decision 271; ``_get_for_the_bake``)."""
    return _get_for_the_bake(MOFCN_SESSION, "China's Ministry of Finance", url, timeout)


# The SEC answers one address at most ten times a second; the bake asks it three.
_SEC_EVERY_SECONDS = 0.35


def sec_get(url: str, *, timeout: int = HTTP_TIMEOUT_SECONDS) -> requests.Response:
    """GET one of the U.S. Securities and Exchange Commission's files, for the bake alone (``companies_sources``, 14.0; ``_get_for_the_bake``), at its pace."""
    time.sleep(_SEC_EVERY_SECONDS)
    return _get_for_the_bake(SEC_SESSION, "the U.S. Securities and Exchange Commission", url, timeout)


def sec_get_start(url: str, size: int, *, timeout: int = HTTP_TIMEOUT_SECONDS) -> str:
    """The first ``size`` bytes of one of the U.S. Securities and Exchange Commission's files, the rest not taken: what a report of some megabytes is of (``companies_abroad``). Asked as ``sec_get`` asks."""
    time.sleep(_SEC_EVERY_SECONDS)
    log_download(url)
    with host_turn(url), SEC_SESSION.get(url, timeout=timeout, stream=True) as response:
        if response.status_code in REFUSALS:
            raise SourceRefused(f"the U.S. Securities and Exchange Commission refused the request ({response.status_code})")
        response.raise_for_status()
        start = b""
        for piece in response.iter_content(size):  # a piece can be shorter than asked for
            start += piece
            if len(start) >= size:
                break
        return start[:size].decode("utf-8", "replace")


def qpsd_get(url: str, *, timeout: int = HTTP_TIMEOUT_SECONDS) -> requests.Response:
    """GET the World Bank's data API, for the bake alone (``qpsd_data``; ``_get_for_the_bake``)."""
    return _get_for_the_bake(QPSD_SESSION, "the World Bank", url, timeout)


def alberta_get(url: str, *, timeout: int = HTTP_TIMEOUT_SECONDS) -> requests.Response:
    """GET one of the Government of Alberta's pages, files or tables, for the bake alone (``alberta_data``, whose ``Asker`` spaces them; ``_get_for_the_bake``)."""
    return _get_for_the_bake(ALBERTA_SESSION, "the Government of Alberta", url, timeout)


def snb_get(url: str, *, timeout: int = HTTP_TIMEOUT_SECONDS) -> requests.Response:
    """GET the Swiss National Bank's data portal or its feed, for the bake alone (``snb_data``, which says why no drawing asks; ``_get_for_the_bake``)."""
    return _get_for_the_bake(SNB_SESSION, "the Swiss National Bank", url, timeout)


# The least time between two requests to the Riksbank, in seconds: it answers five a minute without a key.
RIKSBANK_SPACING_SECONDS = 13.0
_riksbank_last = -float("inf")  # when the last one was sent (``time.monotonic``)


def riksbank_get(url: str, *, timeout: int = HTTP_TIMEOUT_SECONDS) -> requests.Response:
    """GET the Riksbank's rates or SWESTR, for the bake alone (``se_data``, which says why no drawing asks; ``_get_for_the_bake``), ``RIKSBANK_SPACING_SECONDS`` after the one before at the soonest."""
    global _riksbank_last
    pause = _riksbank_last + RIKSBANK_SPACING_SECONDS - time.monotonic()
    if pause > 0:
        time.sleep(pause)
    _riksbank_last = time.monotonic()
    return _get_for_the_bake(RIKSBANK_SESSION, "the Riksbank", url, timeout)


# The least time between two requests to Statistics Iceland, in seconds: it answered 429 (too many) to a second one at once
# (2026-12-09), and to none 8 s apart (2026-12-26).
STATICE_SPACING_SECONDS = 8.0
_statice_last = -float("inf")  # when the last one was sent (``time.monotonic``)


def statice_post(url: str, payload: object, *, timeout: int = HTTP_TIMEOUT_SECONDS) -> requests.Response:
    """POST ``payload`` as JSON to a Statistics Iceland table, for the bake alone (``is_data``, which says why no drawing asks), ``STATICE_SPACING_SECONDS`` after the one before at the soonest: asked once, as ``_get_for_the_bake`` asks a page; a refusal raises ``SourceRefused``."""
    global _statice_last
    pause = _statice_last + STATICE_SPACING_SECONDS - time.monotonic()
    if pause > 0:
        time.sleep(pause)
    _statice_last = time.monotonic()
    log_download(url)
    with host_turn(url):
        response = STATICE_SESSION.post(url, json=payload, timeout=timeout)
        if response.status_code in REFUSALS:
            raise SourceRefused(f"Statistics Iceland refused the request ({response.status_code})")
        response.raise_for_status()
    return response


def ce_get(url: str, whose: str, *, timeout: int = HTTP_TIMEOUT_SECONDS) -> requests.Response:
    """GET a file of one of Poland's, Czechia's, Hungary's and Romania's own offices, ``whose`` its name, for the bake alone (``ce_data``, which says why no drawing asks; ``_get_for_the_bake``)."""
    return _get_for_the_bake(CE_SESSION, whose, url, timeout)


def ssb_post(url: str, payload: object, *, timeout: int = HTTP_TIMEOUT_SECONDS) -> requests.Response:
    """POST ``payload`` as JSON to a Statistics Norway table (``no_data.ssb_download``, batch 14.3): asked once more and cached as the GETs are.

    Its API answers a table's cells only to a POST of the codes asked. The
    cache's key holds the payload, so a drawing asks it once, and its last
    good copy is kept as a GET's is.
    """

    def attempt() -> requests.Response:
        with host_turn(url):
            response = NO_SESSION.post(url, json=payload, timeout=timeout)
            _raise_if_cloudflare_check(response, url)
            response.raise_for_status()
            raise_if_web_page(url, response.content)
        return response

    def download() -> requests.Response:
        log_download(url)
        return _with_retries("Ssb request", attempt)

    return _cached(("ssb", url, json.dumps(payload, sort_keys=True)), download)


def fed_get(url: str, *, page: bool = False, timeout: int = HTTP_TIMEOUT_SECONDS) -> requests.Response:
    """GET a Federal Reserve Board URL (``announced.fed_releases``, batch 32.7), asked once more and cached as the others are; ``page``: a statement or note, a web page by nature (``_session_get``)."""
    response = _session_get(FED_SESSION, "fed", url, None, timeout=timeout, page=page)
    assert response is not None  # only missing_ok returns None
    return response


def jp_get(
    url: str,
    params: dict | None = None,
    *,
    timeout: int = HTTP_TIMEOUT_SECONDS,
) -> requests.Response:
    """GET a Ministry of Finance, Bank of Japan or IMF URL for Japan (``jp_data``, batch 14.3), or an IMF URL for another nation (``imf_data``), asked once more and cached as the others are."""
    response = _session_get(JP_SESSION, "jp", url, params, timeout=timeout)
    assert response is not None  # only missing_ok returns None
    return response


def au_get(
    url: str,
    params: dict | None = None,
    *,
    timeout: int = HTTP_TIMEOUT_SECONDS,
) -> requests.Response:
    """GET a Reserve Bank of Australia or ABS site URL for Australia (``au_data``, batch 14.3), asked once more and cached as the others are."""
    response = _session_get(AU_SESSION, "au", url, params, timeout=timeout)
    assert response is not None  # only missing_ok returns None
    return response


def abs_api_get(
    url: str,
    params: dict | None = None,
    *,
    timeout: int = HTTP_TIMEOUT_SECONDS,
) -> requests.Response:
    """GET an ABS data API URL (``au_data.abs_download``, batch 14.3), its answer SDMX-CSV (``config.ABS_API_SESSION``), asked once more and cached as the others are."""
    response = _session_get(ABS_API_SESSION, "abs", url, params, timeout=timeout)
    assert response is not None  # only missing_ok returns None
    return response


def au_page_get(url: str, *, timeout: int = HTTP_TIMEOUT_SECONDS) -> requests.Response:
    """GET one of the ABS's latest-release pages (``au_data.sheets_download``, batch 14.3), which link its spreadsheets.

    A web page is its answer, so it is not read as an outage page. Asked once
    more for a dropped connection or a server error, as the others are; used
    by the bake alone, so not cached.
    """

    def attempt() -> requests.Response:
        with host_turn(url):
            response = AU_SESSION.get(url, timeout=timeout)
        response.raise_for_status()
        return response

    log_download(url)
    return _with_retries("Au request", attempt)


class NoWebstatKey(RuntimeError):
    """No key for the Banque de France's Webstat, whose API answers nothing without one (``webstat_key``): no request made."""


def webstat_key() -> str | None:
    """The Banque de France's Webstat key (Terry's, 2026-11-24), or None: the environment variable ``WEBSTAT_KEY_VARIABLE``, else, on Windows, the user's variable of that name in the registry.

    The registry serves a program started before the variable was set, which
    the user's variables reach only at its next start. On the web page the
    app's secrets, which Streamlit puts in the environment as it starts; in
    the daily job, the repository's secret. The key is never printed, logged
    or written: it goes in a request's header alone (``webstat_get``).
    """
    return _users_key(WEBSTAT_KEY_VARIABLE)


def _users_key(variable: str) -> str | None:
    """The key in the environment variable ``variable``, else, on Windows, in the user's variable of that name in the registry; None without one (``webstat_key``, ``fred_api_key``)."""
    key = os.environ.get(variable, "").strip()
    if key or sys.platform != "win32":
        return key or None
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as variables:
            key, _kind = winreg.QueryValueEx(variables, variable)
    except OSError:  # no such variable
        return None
    return str(key).strip() or None


def _webstat_headers() -> dict[str, str]:
    """The header that carries Webstat's key; ``NoWebstatKey`` without one."""
    key = webstat_key()
    if key is None:
        raise NoWebstatKey(f"no key: the environment variable {WEBSTAT_KEY_VARIABLE} is not set")
    return {"Authorization": f"Apikey {key}"}


def webstat_get(
    url: str,
    params: dict | None = None,
    *,
    timeout: int = HTTP_TIMEOUT_SECONDS,
) -> requests.Response:
    """GET a Banque de France Webstat URL (``euro_data.webstat_download``, 9.14), its key in the request's header alone, asked once more and cached as the others are.

    The cache's key is the address and parameters; the answer is kept without
    its request (``_session_get``'s ``secret_headers``). A 429 marks Webstat
    down until its day ends (``RATE_LIMITED_HOSTS``). Without a key,
    ``NoWebstatKey``, and nothing asked.
    """
    response = _session_get(WEBSTAT_SESSION, "webstat", url, params, timeout=timeout, secret_headers=_webstat_headers)
    assert response is not None  # only missing_ok returns None
    return response


class NoBanxicoToken(RuntimeError):
    """No token for Banco de México's data service, which answers nothing without one (``banxico_token``): no request made."""


def banxico_token() -> str | None:
    """The user's own token for Banco de México's data service (Terry's, 2026-12-24), or None: the environment variable ``BANXICO_TOKEN_VARIABLE``, else, on Windows, the user's variable of that name (``webstat_key``'s rule).

    In the daily job, the repository's secret. The web page has none: it draws
    the daily bake, as every copy of the program without one does
    (``banxico_data.sie_series``). Never printed, logged or written: it goes in
    a request's header alone (``banxico_get``).
    """
    return _users_key(BANXICO_TOKEN_VARIABLE)


def _banxico_headers() -> dict[str, str]:
    """The header that carries Banco de México's token; ``NoBanxicoToken`` without one."""
    token = banxico_token()
    if token is None:
        raise NoBanxicoToken(f"no token: the environment variable {BANXICO_TOKEN_VARIABLE} is not set")
    return {"Bmx-Token": token}


def banxico_get(url: str, *, timeout: int = HTTP_TIMEOUT_SECONDS) -> requests.Response:
    """GET Banco de México's data service (``banxico_data.sie_download``), its token in the request's header alone, asked once more and cached as the others are.

    The cache's key is the address; the answer is kept without its request
    (``_session_get``'s ``secret_headers``). Without a token,
    ``NoBanxicoToken``, and nothing asked.
    """
    response = _session_get(BANXICO_SESSION, "banxico", url, None, timeout=timeout, secret_headers=_banxico_headers)
    assert response is not None  # only missing_ok returns None
    return response


def br_get(url: str, params: dict | None = None, *, first_bytes: int | None = None, timeout: int = HTTP_TIMEOUT_SECONDS) -> requests.Response:
    """GET a file of Brazil's Treasury, for the bake alone, or a series of its central bank (``tesouro_data``, ``bcb_data``), asked once more and cached as the others are.

    ``first_bytes``: only so many of the file's first bytes, which the cache's
    key names. ⚠ The Treasury keeps a range at one request and at another sends
    all 14.8 MB, in half a minute or more (2026-12-25), so the rest is left
    unread whichever it does.
    """
    tag = "br" if first_bytes is None else f"br first {first_bytes}"
    response = _session_get(BR_SESSION, tag, url, params, timeout=timeout, first_bytes=first_bytes)
    assert response is not None  # only missing_ok returns None
    return response


# The message log's name for the bake read from GitHub (``published_bake``): FRED's, and any other's by what it holds.
PUBLISHED_BAKE_OF = "RatesPlot's daily copy of {what}, on GitHub"
PUBLISHED_BAKE_LABEL = PUBLISHED_BAKE_OF.format(what="FRED's series")


def published_bake(source: str, code: str, label: str = PUBLISHED_BAKE_LABEL) -> bytes:
    """The file of series ``code`` of ``source`` as the daily job last baked it, from the repository on GitHub (54.20's page part, 9.48).

    The web page's, for FRED's series, which it asks nothing
    (``ask_fred_live``); the Treasury's daily debt, anywhere, when the
    Treasury does not answer (54.32, its own ``label``); and the series no
    drawing may ask their source for (``baked.newest_bake``). Kept as every download is, its copy answering for
    six hours (``reuse_seconds``); a wait of ``PUBLISHED_BAKE_TIMEOUT_SECONDS``
    at most, the deployed file being there to draw (``baked.newer_published``).
    """
    with downloads_of(label, once=True):
        url = PUBLISHED_BAKE_URL.format(source=source, code=code)
        response = _session_get(GITHUB_SESSION, "github", url, None, timeout=PUBLISHED_BAKE_TIMEOUT_SECONDS)
    assert response is not None  # None only for a 404 with missing_ok
    return response.content


def published_bake_key(source: str, code: str) -> tuple:
    """The cache key of ``published_bake``'s request (the wait line's list)."""
    return ("github", PUBLISHED_BAKE_URL.format(source=source, code=code), ())


def latest_get(
    url: str,
    params: dict | None = None,
    *,
    cached: bool = True,
    missing_ok: bool = False,
    timeout: int = HTTP_TIMEOUT_SECONDS,
) -> requests.Response | None:
    """GET a source of the latest values (--cur, see ``ratesplot.latest``), asked once more as the others are.

    ``cached=False`` is for intraday quotes: every drawing should show the
    quotes of the moment, not those of the window's first drawing.
    ``missing_ok`` returns None for a 404 (a year the source does not have).
    """
    return _session_get(LATEST_SESSION, "latest", url, params, timeout=timeout, cached=cached, missing_ok=missing_ok)


def get_if_published(url: str, *, timeout: int = HTTP_TIMEOUT_SECONDS) -> requests.Response | None:
    """GET a file that may not exist, such as a Census year not yet published; None on 404.

    Asked once more for a dropped connection or a server error, as in
    ``canadian_get``; a missing file is not (it will not appear on retry),
    and any other HTTP error is raised. Used by the bake, so not cached.
    """

    def attempt() -> requests.Response | None:
        with host_turn(url):
            response = CANADIAN_SESSION.get(url, timeout=timeout)
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return response

    return _with_retries("Request", attempt)


def fetch_fred_csv(series_id: str, *, since: pd.Timestamp | None = None) -> pd.DataFrame:
    """Download one FRED series as a two-column ``DATE`` / ``series_id`` frame: every row, or those from ``since`` on.

    FRED is intentionally read as ``pandas.read_csv`` reads a URL (urllib's
    ``urlopen``) rather than through a ``requests.Session``. Routing FRED
    through the shared session caused connection resets and long retry
    delays in practice, so do not "tidy" this into the Canadian download
    path. The answer is read first and then parsed, so that a web page in
    its place (FRED's maintenance page, 2026-10-21) is named and not
    retried (``SourcePage``); until then the URL itself was handed to
    ``pandas.read_csv``, which made the same request without a time limit.
    Asked once more for a dropped connection or a server error, as every
    request is (``_with_retries``); an answer that cannot be read as a
    series is not (it was, until batch 19.3).

    Args:
        series_id: FRED series identifier, such as ``"DGS10"`` or ``"GDP"``.
        since: The first date asked for (FRED's ``cosd``): FRED answers from
            the period holding it (a quarterly series from that quarter's
            first day), every row after. The recent part of a baked series
            (batch 19.2, ``us_data.fred_series``); None, the whole series
            (the bake, and the checks against FRED itself).

    With a key (``fred_api_key``, batch 54.20) the series is asked of FRED's
    API instead, one a request (``_fred_api_frame``): the same frame, row for
    row, under the same cache key, so the copies, the harnesses' caches and
    the wait line see it as before.
    """
    if not _fred_live:
        raise FredNotAsked(f"FRED {series_id}: FRED is not asked here; its series are drawn from the daily bake")
    if fred_api_key() is not None:
        if since is not None:
            return _cached(fred_key(series_id, since), partial(_fred_api_download, series_id, since)).copy()
        return _cached(("fred", series_id), partial(_fred_api_download, series_id, None)).copy()
    if since is not None:
        # Asked with the others waiting for FRED's turn (batch 54.8 (a), below).
        # Callers modify the frame they get, so each receives its own copy of the cached one.
        return _cached(fred_key(series_id, since), partial(_fred_answer, _FredAsked(series_id, since))).copy()
    url = f"{FRED_CSV_URL}?id={series_id}"

    def attempt() -> pd.DataFrame:
        # The answer checked in FRED's turn, so its outage page marks it unavailable (host_turn).
        with host_turn(url):
            body = _fred_body(url)
        return _fred_frame_alone(body, series_id)

    def download() -> pd.DataFrame:
        log_download(f"FRED {series_id}")
        return _with_retries(f"FRED {series_id} request", attempt)

    return _cached(("fred", series_id), download).copy()


# The last part of a download's key whose answer is held in this process alone, never among the last good copies (batch 57.1).
NEVER_ON_DISK = "never on disk"


def fetch_fred_unkept(series_id: str) -> pd.DataFrame:
    """One FRED series whole, as ``fetch_fred_csv`` gives it, from its API with the user's own key alone, and never written to disk (the private indexes, batch 57.1).

    FRED's terms forbid keeping its figures in an archive or a cache, and
    their owners any copy; so a source that fails has no copy to stand in.
    """
    if not _fred_live or fred_api_key() is None:
        raise FredNotAsked(f"FRED {series_id}: asked with the user's own key alone, and there is none here")
    return _cached(("fred", series_id, NEVER_ON_DISK), partial(_fred_api_download, series_id, None)).copy()


def fred_key(series_id: str, since: pd.Timestamp) -> tuple:
    """The cache key of FRED series ``series_id``'s values from ``since`` on (``fetch_fred_csv``; the wait line's list, batch 53.4)."""
    return ("fred", series_id, f"{since:%Y-%m-%d}")


def _fred_body(url: str) -> bytes:
    """FRED's answer to ``url``, read in the caller's turn (``host_turn``): a gzip-encoded one unpacked, a web page in its place raised (``SourcePage``), Akamai's check ``BotCheck`` (54.20)."""
    try:
        with urllib.request.urlopen(url, timeout=HTTP_TIMEOUT_SECONDS) as response:
            body = response.read()
            # As pandas does for a URL: a gzip-encoded answer is unpacked.
            if response.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
    except urllib.error.HTTPError as refusal:
        _raise_if_akamai_check(refusal, url)
        raise
    raise_if_web_page(url, body)
    return body


# Akamai's: a 403 from its server (``Server: AkamaiGHost``) with its "Access Denied" page, FRED's graph CSV to every
# program from between 2026-12-18 13:30 and 12-19 12:49 UTC (from GitHub's machines, Buddug and the page alike), after
# 8 to 10 s. Counted as FRED unavailable (19.3; decision 232), so a drawing without a key asks it once.
AKAMAI_CHECK = "Akamai's check, which FRED's graph CSV puts to every program; FRED's API needs a key (FRED_API_KEY)"


def _raise_if_akamai_check(refusal: urllib.error.HTTPError, url: str) -> None:
    """Raise ``BotCheck`` for Akamai's refusal in place of an answer (above), before its 403 reads as the request's own failure."""
    if refusal.code == 403 and "akamai" in (refusal.headers.get("Server") or "").lower():
        raise BotCheck(urlsplit(url).netloc, AKAMAI_CHECK) from None


# ---------------------------------------------------------------------------
# FRED's API, with the user's own key (batch 54.20, decision 232)
# ---------------------------------------------------------------------------
# One series a request (``FRED_API_URL``, its ``observations``), from
# ``observation_start``: as the graph CSV's ``cosd``, from the period holding
# it (measured 2026-12-22: GDP asked from 2025-08-15 began 2025-07-01). Each
# answer is JSON, a value per date as text, "." where FRED lists a date
# without one: its daily series' holidays, kept as the graph CSV keeps them,
# and dates before a series' first value (GDP's four quarters of 1946,
# Denmark's CPI's seven years from 1960), which the graph CSV leaves out, as
# here: from the first row with a value to the last, as ``_fred_frames``.
# It is written out as the graph CSV's text and read as that is
# (``_fred_frame_alone``), so the frame is the graph CSV's, row for row:
# checked against every baked series 2026-12-22 (tools/check_fred_api.py).
# Ten of the OECD's series (the CPI of nine nations, Spain's 10-year yield)
# had 655 values written with other last digits by the API than by the graph
# CSV ("54.94911999999999" for "54.94912"), at most 4.4e-16 of the value: the
# bake took the API's (54.20), so the daily job does not find them revised.
# A request answers in about 0.3 to 0.9 s, so the series are asked one a
# request in FRED's turn (``host_turn`` on ``FRED_CSV_URL``: FRED is one
# source to the program, whichever address answers, and its host's marks,
# copies and the wait line's figures stay FRED's).
#
# The key is in the address, FRED's only way of taking it; the address is
# never printed, logged or written (urllib's errors do not hold it in their
# text; a web page in place of the answer is named by its host alone). Its
# errors page (read 2026-12-22): "Up to 120 requests per minute are allowed
# before being served a 429 error code", and not complying "can result in a
# temporary block". So its requests begin ``FRED_API_SPACING_SECONDS`` apart
# at least, under 110 a minute, and a 429 marks FRED unavailable for the
# drawing (``_too_many_requests``). An error FRED's API names (a series
# withdrawn, a key not registered: status 400 with an ``error_message``) is
# raised with its message, the key taken out if it held it.


def fred_api_key() -> str | None:
    """The user's own FRED API key (Terry's, 2026-12-20, decision 232), or None: the environment variable ``FRED_KEY_VARIABLE``, else, on Windows, the user's variable of that name (``webstat_key``'s rule).

    None on the web page whatever its environment holds: the page draws FRED's
    series from the daily bake (``ask_fred_live``), and FRED's terms want each
    user's own key, never one shared through a page.
    """
    if not _fred_live:
        return None
    return _users_key(FRED_KEY_VARIABLE)


FRED_API_SPACING_SECONDS = 0.55
_fred_api_last = 0.0  # when its last request began (time.monotonic()), set in FRED's turn


class FredNotAsked(RuntimeError):
    """FRED is not asked here (``ask_fred_live``: the web page), and a series not in the bake was wanted of it."""


class FredApiError(RuntimeError):
    """FRED's API refused a request and said why (its ``error_message``): a series it does not have, a key it does not know."""


def _fred_api_download(series_id: str, since: pd.Timestamp | None) -> pd.DataFrame:
    """Download FRED series ``series_id`` from its API (``fetch_fred_csv`` with a key): every row, or those from ``since``'s period on."""
    log_download(f"FRED {series_id}")
    return _with_retries(f"FRED {series_id} request", partial(_fred_api_frame, series_id, since))


def _fred_api_frame(series_id: str, since: pd.Timestamp | None) -> pd.DataFrame:
    """One request to FRED's API in FRED's turn (above): the series as ``fetch_fred_csv`` gives it."""
    key = fred_api_key()
    if key is None:
        raise FredApiError(f"no key: the environment variable {FRED_KEY_VARIABLE} is not set")
    asked = {"series_id": series_id, "api_key": key, "file_type": "json"}
    if since is not None:
        asked["observation_start"] = f"{since:%Y-%m-%d}"
    url = f"{FRED_API_URL}?{urllib.parse.urlencode(asked)}"
    global _fred_api_last
    with host_turn(FRED_CSV_URL):
        pause = _fred_api_last + FRED_API_SPACING_SECONDS - time.monotonic()
        if pause > 0:
            time.sleep(pause)
        _fred_api_last = time.monotonic()
        try:
            with urllib.request.urlopen(url, timeout=HTTP_TIMEOUT_SECONDS) as response:
                body = response.read()
                if response.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
        except urllib.error.HTTPError as refusal:
            said = _fred_api_message(refusal, key)
            if said is not None and refusal.code == 400:
                raise FredApiError(f"FRED's API: {said}") from None
            raise
        raise_if_web_page(FRED_API_URL, body)
        return _fred_api_parse(body, series_id)


def _fred_api_message(refusal: urllib.error.HTTPError, key: str) -> str | None:
    """The ``error_message`` of FRED's API in ``refusal``'s answer, the key taken out; None if it has none."""
    try:
        said = json.loads(refusal.read()).get("error_message")
    except (ValueError, OSError, AttributeError):
        return None
    if not isinstance(said, str):
        return None
    return " ".join(said.replace(key, "(the key)").split())


def _fred_api_parse(body: bytes, series_id: str) -> pd.DataFrame:
    """FRED's API answer for ``series_id`` as the graph CSV's frame (``_fred_frame_alone``): its dates and values written as that CSV's text, "." as an empty value."""
    observations = json.loads(body).get("observations")
    if not isinstance(observations, list):
        raise ValueError(f"FRED series {series_id}: its API answered with no observations")
    valued = [index for index, row in enumerate(observations) if row["value"] != "."]
    kept = observations[valued[0]: valued[-1] + 1] if valued else []
    rows = [f"{row['date']},{'' if row['value'] == '.' else row['value']}" for row in kept]
    text = "\n".join([f"observation_date,{series_id}", *rows]) + "\n"
    return _fred_frame_alone(text.encode(), series_id)


# Whether FRED is asked at all (``ask_fred_live``): off on the web page.
_fred_live = True


def ask_fred_live(on: bool) -> None:
    """Ask FRED for its series' recent parts (on), or draw them from the daily bake alone (off: the web page, batch 54.20).

    Decision 232 (Terry, 2026-12-20): the page asks FRED nothing, its graph
    CSV refusing programs and its API wanting each user's own key; it draws
    FRED's series from the bake the daily job brings up to date, read from
    the repository on GitHub where that reaches further than the page's own
    copy (``baked.newer_published``, 9.48).
    """
    global _fred_live
    _fred_live = on


def fred_asked_live() -> bool:
    """Whether FRED's series' recent parts are asked of FRED (``ask_fred_live``)."""
    return _fred_live


def _fred_frame_alone(body: bytes, series_id: str) -> pd.DataFrame:
    """FRED's answer for series ``series_id`` asked alone, as ``fetch_fred_csv`` gives it: a ``DATE`` column and the series'."""
    data = pd.read_csv(io.BytesIO(body))
    if len(data.columns) < 2:
        raise ValueError(f"FRED series {series_id} returned no value column")
    # FRED's header is ``observation_date,<SERIES>``; normalise positionally
    # so a header rename upstream cannot break the pipeline.
    data = data.iloc[:, :2].set_axis([DATE_COLUMN, series_id], axis=1)
    data[DATE_COLUMN] = pd.to_datetime(data[DATE_COLUMN])
    data[series_id] = pd.to_numeric(data[series_id], errors="coerce")
    return data


# ---------------------------------------------------------------------------
# FRED asked for many series at once (batch 54.8 (a))
# ---------------------------------------------------------------------------
# Terry, 2026-12-15 (decision 216): "There seems to be a problem with data
# requests being made over the Internet more than necessary." From about
# 2026-12-10 FRED takes 8 to 9 s a request, however little it holds (from
# GitHub's machines too), where it took well under a second: a cold drawing's
# two dozen requests took about four minutes. Its graph CSV answers several
# series in one request, each from its own start (``cosd`` given once for
# each), at the cost of one. Measured 2026-12-15 (G:\Research\Claude\
# ratesplot_b53\probe_1, probe_2): 12 series in 9.2 s; a 13th, and any after
# it, left out without a word (``FRED_SERIES_A_REQUEST``). The answer is one
# CSV, or a zip holding a CSV for each frequency ("daily.csv", "quarterly,_end_
# of_period.csv"); in each, a column per series, blank wherever it has no
# value: before its own start and after its last value too, where another
# series of the file reaches further. FRED's answer for a series asked alone
# runs from its first value to its last (a start on a holiday, 2026-11-11 or
# -26, begins on the next day), so each series is read from its first row with
# a value to its last: its answer asked alone, row for row, for each of 24
# series of the program's at starts of their own (``_fred_frames``).
#
# So a request for one series' recent part (``fetch_fred_csv``) waits for
# FRED's turn as before (``host_turn``), and whichever thread takes the turn
# asks every series then waiting, 12 at most, its own first: the nations
# prepared side by side (``in_parallel``) ask FRED together. A series brought
# by another's request is its own download all the same: ``_cached`` keeps
# it, its last good copy and its line in the log (at the request's time)
# under its own key, so the harnesses' caches, the copies and the wait line
# see each series as before; the wait line counts the request's time once,
# shared among the series it brought (``_FredAsked.share``). A caller reading several series in turn asks them
# together first (``fetch_fred_together``). A series asked whole (no start:
# the bake, a series not yet baked) is asked alone, as before. A request of
# many that FRED refuses (an error status other than a server's) is asked
# again a series at a time, in the same turn, so one series withdrawn cannot
# take its companions with it.
FRED_SERIES_A_REQUEST = 12
FRED_HOST = urlsplit(FRED_CSV_URL).netloc
# How often a thread waiting for FRED's turn looks whether another's request brought what it waits for.
_ANSWERED_POLL_SECONDS = 0.05


@dataclass(eq=False)
class _FredAsked:
    """One FRED series' recent part to be asked (``_fred_answer``), and its answer once a request has brought it."""

    series_id: str
    since: pd.Timestamp
    answered: threading.Event = field(default_factory=threading.Event)
    frame: pd.DataFrame | None = None
    failure: BaseException | None = None
    by_another: bool = False  # brought by a request made for another series
    began: float = 0.0  # when that request began (time.time()), for its line in the log
    share: float = 0.0  # the request's time over the series it brought, for the wait line (``_cached``)
    together: int = 1  # how many series that request brought (batch 53.1, ``_Drawing.together``)


_fred_waiting: list[_FredAsked] = []  # in the order they came
_fred_waiting_lock = threading.Lock()


def _fred_answer(asked: _FredAsked) -> pd.DataFrame:
    """Download ``asked`` (``fetch_fred_csv``'s download): in FRED's turn, with every series then waiting; or brought by another thread's request meanwhile."""
    with _fred_waiting_lock:
        if not asked.answered.is_set() and asked not in _fred_waiting:
            _fred_waiting.append(asked)
    try:
        with host_turn(FRED_CSV_URL, asked.answered) as turn:
            if turn and not asked.answered.is_set():
                with _fred_waiting_lock:
                    batch = [asked] + [other for other in _fred_waiting if other is not asked][: FRED_SERIES_A_REQUEST - 1]
                    for each in batch:
                        if each in _fred_waiting:
                            _fred_waiting.remove(each)
                _ask_fred(batch)
            elif turn and asked.failure is not None:
                # In the turn, so the host is marked as the request's own failure marks it (another drawing's request).
                raise asked.failure.with_traceback(None)
    finally:
        with _fred_waiting_lock:
            if asked in _fred_waiting:  # its turn never came: FRED found unavailable in this drawing
                _fred_waiting.remove(asked)
    if asked.by_another:
        log_download(f"FRED {asked.series_id}", began=asked.began)
    _log_state.share, _log_state.together = asked.share, asked.together
    if asked.failure is not None:
        raise asked.failure.with_traceback(None)
    assert asked.frame is not None
    return asked.frame


def _ask_fred(batch: list[_FredAsked]) -> None:
    """Ask FRED for ``batch`` in one request, in the calling thread's turn: each one's answer or failure set, the first's failure raised."""
    first = batch[0]
    first.by_another = False  # whatever a request stopped before its answer (``DrawingStopped``) had marked it
    log_download(f"FRED {first.series_id}")
    began = time.time()
    for asked in batch[1:]:
        asked.began, asked.by_another = began, True
    ids = ",".join(asked.series_id for asked in batch)
    url = f"{FRED_CSV_URL}?id={ids}&cosd={','.join(f'{asked.since:%Y-%m-%d}' for asked in batch)}"
    timed = time.monotonic()
    try:
        body = _with_retries(f"FRED {ids} request", partial(_fred_body, url))
        if len(batch) == 1:
            answers: dict[str, pd.DataFrame | BaseException] = {first.series_id: _fred_frame_alone(body, first.series_id)}
        else:
            answers = dict(_fred_frames(body))
    except Exception as failure:
        if len(batch) == 1 or not _refused(failure):
            for asked in batch:
                asked.failure = failure
                asked.answered.set()
            raise
        answers = {}
        for asked in batch:  # one series withdrawn, perhaps: each asked alone
            alone = f"{FRED_CSV_URL}?id={asked.series_id}&cosd={asked.since:%Y-%m-%d}"
            try:
                answers[asked.series_id] = _fred_frame_alone(
                    _with_retries(f"FRED {asked.series_id} request", partial(_fred_body, alone)), asked.series_id
                )
            except Exception as alone_failure:  # noqa: BLE001 - that series' own failure, set on it
                answers[asked.series_id] = alone_failure
    share = (time.monotonic() - timed) / len(batch)
    for asked in batch:
        asked.share, asked.together = share, len(batch)
        answer = answers.get(asked.series_id)
        if isinstance(answer, BaseException):
            asked.failure = answer
        elif answer is None:
            asked.failure = ValueError(f"FRED series {asked.series_id} returned no value column")
        else:
            asked.frame = answer
        asked.answered.set()
    if first.failure is not None:
        raise first.failure


def _refused(failure: BaseException) -> bool:
    """Whether ``failure`` is FRED's error status refusing the request itself (4xx), not a server's error or its being unavailable."""
    return isinstance(failure, urllib.error.HTTPError) and 400 <= failure.code < 500 and failure.code != 429


def _fred_frames(body: bytes) -> Iterator[tuple[str, pd.DataFrame]]:
    """Each series in FRED's answer to a request of several, as ``fetch_fred_csv`` gives one asked alone: from its first row with a value to its last (above).

    The answer is one CSV, or a zip with a CSV for each frequency. Each
    series' rows are written out as its own answer's text and read as that
    is (``_fred_frame_alone``), so its values and their type are the same
    (a column of whole numbers reads as integers alone, as floats beside a
    blank of another series' rows).
    """
    if body[:4] == b"PK\x03\x04":
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            files = [archive.read(name) for name in archive.namelist() if name.lower().endswith(".csv")]
    else:
        files = [body]
    for raw in files:
        header, *rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
        rows = [row for row in rows if row]
        for column, series_id in enumerate(header[1:], start=1):
            valued = [index for index, row in enumerate(rows) if column < len(row) and row[column].strip() not in ("", ".")]
            kept = rows[valued[0]: valued[-1] + 1] if valued else []
            text = "\n".join([f"{header[0]},{series_id}", *(f"{row[0]},{row[column] if column < len(row) else ''}" for row in kept)])
            yield series_id, _fred_frame_alone(f"{text}\n".encode(), series_id)


def fetch_fred_together(wanted: Iterable[tuple[str, pd.Timestamp]]) -> None:
    """Ask FRED for the recent parts ``wanted`` (series, start) together, 12 a request, each kept as its own request would keep it; for a caller about to read them in turn.

    Each through ``_cached`` under its own key, so reading it then finds it
    kept (the downloads kept), and the harnesses' caches answer it as
    before. Nothing when the downloads are not kept (a command line with -s:
    each is asked when read, as before), and none already kept. A failure is
    left to the reading, which meets it again (``_cached``: not asked again
    in the drawing; its last good copy).
    """
    if not download_cache_on() or not _fred_live:
        return
    pending = [(series_id, since) for series_id, since in dict.fromkeys(wanted) if not download_is_kept(fred_key(series_id, since))]
    if fred_api_key() is not None:  # its API (54.20): one a request, asked here in turn, so the drawing begins with them as before
        _log_state.ahead = True
        try:
            for series_id, since in pending:
                with contextlib.suppress(Exception):
                    _cached(fred_key(series_id, since), partial(_fred_api_download, series_id, since))
        finally:
            _log_state.ahead = False
        return
    if len(pending) < 2:
        return  # one is asked when it is read
    entries = [_FredAsked(series_id, since) for series_id, since in pending]
    with _fred_waiting_lock:
        _fred_waiting.extend(entries)
    _log_state.ahead = True
    try:
        for asked in entries:
            with contextlib.suppress(Exception):
                _cached(fred_key(asked.series_id, asked.since), partial(_fred_answer, asked))
    finally:
        _log_state.ahead = False
        with _fred_waiting_lock:
            for asked in entries:
                if asked in _fred_waiting:  # answered from a harness's cache, or its request found FRED unavailable
                    _fred_waiting.remove(asked)


def parse_boc_csv(response_text: str, key: str = "date") -> pd.DataFrame:
    """Parse a Bank of Canada Valet CSV, skipping the metadata block above the header.

    Valet responses begin with several ``"key","value"`` metadata lines; the
    observation table starts at the first line whose first field is ``key``:
    ``date`` for time series, another name for a table keyed by something
    else (``dom_dbt_id``, the "as of" date of the debt outstanding). The
    result is indexed by that field, read as dates.
    """
    lines = response_text.splitlines()
    header_index = next(
        (
            index
            for index, line in enumerate(lines)
            if line.startswith((f'"{key}"', key))
        ),
        None,
    )
    if header_index is None:
        raise ValueError(f"Bank of Canada response contains no {key!r} header line")

    df = pd.read_csv(io.StringIO("\n".join(lines[header_index:])))
    df.columns = [column.strip().strip('"') for column in df.columns]
    df[key] = pd.to_datetime(df[key])
    return df.set_index(key).sort_index()
