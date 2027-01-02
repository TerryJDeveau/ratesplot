#!/usr/bin/env python3
"""Batch 19.3: which failed requests are asked once more, and a host that does not answer asked nothing more in a drawing.

Terry, 2026-10-22 (decision 52): "one retry after 2 s, only for a dropped or reset connection
or a 5xx; none for a 404 or other 4xx, an outage page, a bot check or a timeout". A server
on 127.0.0.1 answers each address as its path says, and counts the requests it receives:

  ok       a two-column CSV, as FRED sends;
  page     an outage page with status 200 (FRED's of 2026-10-21);
  404      not found; 503 a server error;
  reset    the connection reset as soon as the request arrives;
  close    the connection closed without an answer;
  partway  an answer promising 1000 bytes, broken off after 10;
  hang     the connection held open, never answered (the program's timeout ends it);
  bad      a one-column CSV, which FRED's reader refuses;
  429      Too Many Requests (9.14);
  challenge  Cloudflare's: a 403 whose Cf-Mitigated header says "challenge" (9.15);
  slow     ok's CSV after half a second, slow404 not found after it (54.23).

Each kind is asked through ``http.canadian_get`` (requests, as every source but FRED) and
``http.fetch_fred_csv`` (urllib, FRED's), and a refused connection (a port nothing listens
on) through both. A dropped connection (reset, close, partway) and a 503 must be asked twice,
``RETRY_WAIT_SECONDS`` apart; everything else once. The downloads are not cached here, and
no last good copy is kept.

Then, in a drawing (``http.drawing_downloads``; Terry, decision 52: "once a host fails as
unavailable (timeout after retries, refused connection, outage page, bot check), ask it
nothing more in that drawing ... a series-specific failure doesn't stop the others; the
next drawing tries again"): after a hang, an outage page or a refused connection, the
host's next request is not made and fails as the first did, while another host is asked;
the next drawing asks it again; after a 404, a reset (twice), a 503 (twice) or an answer
that cannot be read, the host's other requests are made; a request of another thread,
waiting its turn while the host hangs, is not made; outside a drawing each request is.

Then, with downloads kept: a drawing that serves a download again ends with "Reused 1
earlier download, the oldest from YYYY-MM-DD HH:MM:SS UTC", the date always given, today's
too (batch 24.3, Terry 2026-10-24: a saved log reads right where the date changed).

Then a request asked by eight threads at once, as the euro area's nations ask the ECB's one policy rate (54.23,
decision 233): one request, its answer or its failure every thread's, one line in the log; an interrupted thread's
request made by the next.

Then the Banque de France's Webstat (9.14, ``http.webstat_get``), the server standing in for
it: without a key nothing is asked; a key is sent in the request's header and the answer
returned without its request, so no copy of it holds the key; a 429 is the host not
answering, asked nothing more in the drawing, and marks it down until its day (UTC) ends,
so the next drawing asks it nothing either (its terms: nothing asked after a 429).

Then FRED's API (54.20, decision 232), the server standing in for it, with a test key: its JSON read as the
graph CSV's frame (the rows before the first value and after the last left out, a holiday's kept),
the key in the address and nowhere in what is printed; a start asked as ``observation_start``; an
error it names (400) raised with its message, the key taken out; a 429 is FRED not answering, asked
nothing more in the drawing. Without a key, Akamai's refusal of the graph CSV (a 403 from
``AkamaiGHost``) is a bot check: FRED asked nothing more in the drawing. With FRED not asked (the
web page, ``http.ask_fred_live``): nothing asked, a series not baked refused. The daily bake read from GitHub in its
place (9.48): the newer of it and the program's own file, that file with a warning where GitHub fails. The same for the
series no drawing asks their source for (decision 271; Brazil's yields, 10.26), and only where the program's own file may be behind.
Then Banco de México's data service (batch 14.3, ``banxico_data``), on its made-up answers and bake (``synthetic_sources``): its
token in the request's header alone, a chart's series in one request, two past twenty, the days its bake left out still out;
without a token nothing asked and nothing said, the daily job's newer bake drawn from GitHub; the bake alone where it fails.
The rest of these checks read FRED's graph CSV, the machine's own key (Terry's on Buddug) set aside.

Then the U.S. Treasury's daily debt (54.32): the server answering 503, the days the daily job baked drawn in its place,
the newer of the program's own file and GitHub's copy, one warning naming the Treasury; its failure raised where the bake
begins later or ends sooner than the days wanted.

Then Cloudflare's challenge (9.15), the server standing in for Statistics Canada's host, checked
once a day: met by a ZIP's address (``http.CHALLENGED_APART``) it is the ZIP's own, so the host is
asked again in the drawing and not marked down for the day; met by any other of its addresses, the
host is asked nothing more and marked down.

Then a file's first bytes alone (Brazil's Treasury's, batch 14.3): asked for by a range, the connection ended there whether
the server keeps the range, sends the whole or sends it slowly; kept apart from the whole file.

Then a drawing left behind, its choices changed (54.9, decision 216): the request under way finishes and is kept, those
waiting their turn or yet to come are not made, no copy or warning stands for them and no host is marked; a request to be
asked once more is not; another drawing waiting for a stopped one's request makes it.

Then how long a download answers in place of its request (54.22, decisions 233 and 235), on the addresses the program
asks: 61 minutes on, the ECB's monthly mortgage rates and the Bundesbank's monthly series not asked again (their addresses
name the frequency), the same hosts' daily ones asked; the same through a Refresh, for the downloads kept in the process and
the copies on disk alike; six hours on, every one asked.

Usage (from the project root)::

    python tools/check_requests.py
    python tools/check_requests.py --only=spans,shared     # some of its groups (``main``): they stand apart

Exit code 1 if any check fails. No network beyond this machine.
"""

from __future__ import annotations

import ast
import contextlib
import io
import json
import os
import pickle
import re
import shutil
import socket
import struct
import sys
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from typing import Callable, Iterator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

import synthetic_sources  # noqa: E402
import temp_folders  # noqa: E402
from ratesplot import banxico_data, baked, cdn_data, ce_data, cli, cn_data, commodities, config, de_data, http, in_data, is_data, latest, mx_data, plotting, rates, se_data, snb_data, tesouro_data, us_data, wait  # noqa: E402

RESULTS: list[bool] = []
API_TEST_KEY = "test-key-5420"
TIMEOUT = 1  # the program's timeout here, in seconds (90 in use)


def check(label: str, condition: bool, detail: object = "") -> None:
    RESULTS.append(bool(condition))
    print(f"{'ok  ' if condition else 'FAIL'} {label}" + (f"  [{detail}]" if detail != "" else ""))


class Server:
    """Answers each request by its path's first part (the module docstring), counting the requests by path."""

    PAGE = b"<!doctype html>\n<html><head><title>Site Maintenance</title></head><body>down</body></html>"
    LONG = bytes(range(256)) * 40_000  # 10 MB

    def __init__(self) -> None:
        self.listener = socket.socket()
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(64)
        self.port = self.listener.getsockname()[1]
        self.asked: Counter = Counter()
        self.last_request: dict[str, bytes] = {}  # each kind's last request as received, its headers too
        self.paths: dict[str, list[str]] = {}  # each kind's addresses, in their order
        self.bakes: dict[str, bytes] = {}  # GitHub's files of the bake by SOURCE/CODE (9.48); a 404 for any other
        self.held: list[socket.socket] = []  # the hung connections, kept open
        self.sent: dict[str, int] = {}  # how much of the long file went out, by kind
        self.arrived = threading.Event()  # set at each request
        threading.Thread(target=self._serve, daemon=True).start()

    def url(self, kind: str) -> str:
        return f"http://127.0.0.1:{self.port}/{kind}"

    def _serve(self) -> None:
        while True:
            connection, _address = self.listener.accept()
            threading.Thread(target=self._answer, args=(connection,), daemon=True).start()

    @staticmethod
    def _send(connection: socket.socket, status: str, body: bytes, kind: str = "text/csv") -> None:
        head = f"HTTP/1.1 {status}\r\nContent-Type: {kind}\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n"
        connection.sendall(head.encode() + body)
        connection.close()

    def _answer(self, connection: socket.socket) -> None:
        request = b""
        while b"\r\n\r\n" not in request:
            chunk = connection.recv(4096)
            if not chunk:
                return
            request += chunk
        path = request.split(b" ", 2)[1].decode()
        kind = path.lstrip("/").split("?", 1)[0].split("/", 1)[0]
        self.asked[kind] += 1
        self.last_request[kind] = request
        self.paths.setdefault(kind, []).append(path)
        self.arrived.set()
        if kind == "ok":
            self._send(connection, "200 OK", b"observation_date,X\n2026-01-01,1.5\n2026-02-01,1.75\n")
        elif kind == "bad":
            self._send(connection, "200 OK", b"observation_date\n2026-01-01\n")
        elif kind == "page":
            self._send(connection, "200 OK", self.PAGE, "text/html")
        elif kind == "challenge":  # Cloudflare's (9.15): a 403 whose Cf-Mitigated header says "challenge"
            body = b"<html>Just a moment...</html>"
            connection.sendall(b"HTTP/1.1 403 Forbidden\r\nCf-Mitigated: challenge\r\nContent-Type: text/html\r\n"
                               + f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode() + body)
            connection.close()
        elif kind == "akamai":  # Akamai's (54.20): a 403 from its server, its "Access Denied" page
            body = b"<HTML><HEAD><TITLE>Access Denied</TITLE></HEAD><BODY>You don't have permission</BODY></HTML>"
            connection.sendall(b"HTTP/1.1 403 Forbidden\r\nServer: AkamaiGHost\r\nContent-Type: text/html\r\n"
                               + f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode() + body)
            connection.close()
        elif kind == "api":  # FRED's API (54.20): a date before the first value, a holiday, one after the last
            rows = [("1999-12-01", "."), ("2000-01-03", "1.5"), ("2000-01-04", "."), ("2000-01-05", "1.75"), ("2000-01-06", ".")]
            body = json.dumps({"observations": [{"date": day, "value": value} for day, value in rows]}).encode()
            self._send(connection, "200 OK", body, "application/json")
        elif kind == "penny":  # the Treasury's Debt to the Penny (54.32)
            rows = [{"record_date": "2026-09-30", "tot_pub_debt_out_amt": "38500000000000.00"},
                    {"record_date": "2026-10-01", "tot_pub_debt_out_amt": "38600000000000.00"}]
            self._send(connection, "200 OK", json.dumps({"data": rows}).encode(), "application/json")
        elif kind == "apierror":  # FRED's API naming what is wrong, the key in its message
            body = json.dumps({"error_code": 400, "error_message": f"Bad Request.  The value for variable api_key ({API_TEST_KEY}) is not registered."}).encode()
            self._send(connection, "400 Bad Request", body, "application/json")
        elif kind == "sie":  # Banco de México's data service (batch 14.3)
            self._send(connection, "200 OK", synthetic_sources.sie(path), "application/json")
        elif kind == "bake":  # GitHub's copy of the daily bake (9.48)
            body = self.bakes.get(path.removeprefix("/bake/").removesuffix(".csv"))
            self._send(connection, "200 OK" if body is not None else "404 Not Found", body or b"404: Not Found", "text/plain; charset=utf-8")
        elif kind in ("slow", "slow404"):  # long enough for every thread to ask meanwhile (54.23)
            time.sleep(0.5)
            self._send(connection, *(("200 OK", b"observation_date,X\n2026-01-01,1.5\n") if kind == "slow" else ("404 Not Found", b"")))
        elif kind in ("ranged", "unranged", "unhurried"):  # a long file (batch 14.3): its range kept, or not, or its whole sent slowly
            wanted = re.search(rb"Range: bytes=0-(\d+)", request)
            body = self.LONG[: int(wanted[1]) + 1] if kind == "ranged" and wanted else self.LONG
            with contextlib.suppress(OSError):  # the program hangs up on what it doesn't want
                connection.sendall(f"HTTP/1.1 {'206 Partial Content' if len(body) < len(self.LONG) else '200 OK'}\r\nContent-Type: text/csv\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode())
                for at in range(0, len(body), 65_536):
                    connection.sendall(body[at : at + 65_536])
                    self.sent[kind] = at + 65_536
                    time.sleep(0.05 if kind == "unhurried" else 0)
            connection.close()
        elif kind in ("404", "503", "429"):
            self._send(connection, {"404": "404 Not Found", "503": "503 Service Unavailable",
                                    "429": "429 Too Many Requests"}[kind], b"")
        elif kind == "reset":
            connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
            connection.close()
        elif kind == "close":
            connection.close()
        elif kind == "partway":
            connection.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 1000\r\nConnection: close\r\n\r\n0123456789")
            connection.close()
        elif kind == "hang":
            self.held.append(connection)


def refused_url() -> str:
    """An address on this machine that nothing listens on."""
    closed = socket.socket()
    closed.bind(("127.0.0.1", 0))
    port = closed.getsockname()[1]
    closed.close()
    return f"http://127.0.0.1:{port}/refused"


def via_requests(url: str) -> object:
    return http.canadian_get(url, timeout=TIMEOUT)


def via_urllib(url: str) -> object:
    """FRED's reader, its address pointed at ``url``; the series named for the address's kind (``?id=X_ok``), so each is its own request."""
    http.FRED_CSV_URL = url
    return http.fetch_fred_csv(f"X_{url.rsplit('/', 1)[1]}")


def ask(server: Server, get, kind: str, url: str | None = None) -> tuple[int, str, str, float]:
    """Ask one address; return (requests the server received, what was raised or "answered", what was printed, seconds)."""
    server.asked.clear()
    printed = io.StringIO()
    began = time.monotonic()
    with contextlib.redirect_stdout(printed):
        try:
            get(url or server.url(kind))
            outcome = "answered"
        except Exception as exc:
            outcome = type(exc).__name__
    return server.asked[kind], outcome, printed.getvalue(), time.monotonic() - began


def check_retries(server: Server) -> None:
    http.RETRY_WAIT_SECONDS = 0.05  # the rule, not the wait; the wait itself is checked once below
    twice = ("reset", "close", "partway", "503")
    for name, get in (("requests", via_requests), ("urllib (FRED)", via_urllib)):
        for kind in ("ok", "404", "page", "hang", *twice) + (("bad",) if get is via_urllib else ()):
            count, outcome, printed, _seconds = ask(server, get, kind)
            expected = 2 if kind in twice else 1
            said = "asked once more" in printed
            check(f"{name}: {kind}: asked {expected} time{'s' if expected > 1 else ''}"
                  + (", the second attempt's failure raised" if kind in twice else f" ({outcome})"),
                  count == expected and said == (kind in twice) and (outcome == "answered") == (kind == "ok"),
                  f"asked {count}, {outcome}, {printed.strip()!r}")
        count, outcome, printed, seconds = ask(server, get, "refused", refused_url())
        check(f"{name}: a refused connection not asked again ({outcome})",
              "asked once more" not in printed and outcome != "answered", f"{seconds:.1f} s, {printed.strip()!r}")
    http.RETRY_WAIT_SECONDS = config.RETRY_WAIT_SECONDS
    count, outcome, printed, seconds = ask(server, via_requests, "503")
    check(f"the second attempt {config.RETRY_WAIT_SECONDS} s after the first ({seconds:.2f} s in all)",
          config.RETRY_WAIT_SECONDS == 2 and count == 2 and 2 <= seconds < 3, printed.strip())


def outcome_of(get, url: str) -> str:
    """"answered", or the name of what was raised."""
    try:
        get(url)
        return "answered"
    except Exception as exc:
        return type(exc).__name__


def check_hosts(server: Server, other: Server) -> None:
    """A host that fails as unavailable is asked nothing more in the drawing (19.3); a failure of one request is not the host's."""
    http.RETRY_WAIT_SECONDS = 0.05
    for name, get in (("requests", via_requests), ("urllib (FRED)", via_urllib)):
        for kind in ("hang", "page"):
            http.ask_failed_again()
            server.asked.clear()
            other.asked.clear()
            with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
                first = outcome_of(get, server.url(kind))
                later = outcome_of(get, server.url("ok"))
                elsewhere = outcome_of(via_requests, other.url("ok"))
            check(f"{name}: after a {kind}, the host asked nothing more in the drawing ({later}, as the first: {first}); another host asked",
                  server.asked[kind] == 1 and server.asked["ok"] == 0 and later == first and elsewhere == "answered"
                  and other.asked["ok"] == 1, (dict(server.asked), dict(other.asked)))
            with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
                again = outcome_of(get, server.url("ok"))
            check(f"{name}: ... nor in the next drawing, within ten minutes (54.39 (b)): the same failure", again == first and server.asked["ok"] == 0, again)
            let_go = http.ask_failed_again()
            with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
                again = outcome_of(get, server.url("ok"))
            check(f"{name}: ... let go by the Refresh button, the next drawing asks it again",
                  again == "answered" and server.asked["ok"] == 1 and len(let_go) == 1, (again, let_go))
        # A refused connection: nothing listens, so nothing counts; the second request fails at once (no connection tried).
        refused = refused_url()
        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
            first = outcome_of(get, refused)
            began = time.monotonic()
            later = outcome_of(get, refused.replace("/refused", "/ok"))
            seconds = time.monotonic() - began
        check(f"{name}: after a refused connection, the host asked nothing more ({later} in {seconds:.2f} s)",
              later == first and seconds < 0.2, first)
        for kind in ("404", "reset", "503") + (("bad",) if get is via_urllib else ()):
            http.ask_failed_again()
            server.asked.clear()
            with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
                first = outcome_of(get, server.url(kind))
                later = outcome_of(get, server.url("ok"))
            check(f"{name}: after a {kind} ({first}), the host's other requests still made",
                  later == "answered" and server.asked["ok"] == 1, dict(server.asked))
    # Side by side (http.in_parallel): a request waiting its turn while the host hangs is not made.
    http.ask_failed_again()
    server.asked.clear()
    server.arrived.clear()

    def waits_its_turn() -> str:
        server.arrived.wait(5)  # the hang has reached the server, which holds the host's turn
        return outcome_of(via_requests, server.url("ok"))

    with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
        outcomes = http.in_parallel([lambda: outcome_of(via_requests, server.url("hang")), waits_its_turn])
    check(f"side by side: a request waiting its turn while the host hangs not made ({outcomes[1]})",
          server.asked["hang"] == 1 and server.asked["ok"] == 0 and outcomes[0] == outcomes[1] == "ReadTimeout",
          (outcomes, dict(server.asked)))
    # Outside a drawing (nothing to remember it in), each request is made.
    server.asked.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        outcome_of(via_requests, server.url("page"))
        outside = outcome_of(via_requests, server.url("ok"))
    check("outside a drawing: each request made", outside == "answered" and server.asked["ok"] == 1, dict(server.asked))
    http.RETRY_WAIT_SECONDS = config.RETRY_WAIT_SECONDS


def check_held(server: Server) -> None:
    """A server's error, or a host not answering, left alone for ten minutes by the drawings after it (54.39 (b))."""
    http.RETRY_WAIT_SECONDS = 0.05
    http.enable_download_cache()

    def drawing(*kinds: str, get=via_requests) -> tuple[list[str], str]:
        """One drawing's requests: each one's outcome, and what it printed."""
        printed = io.StringIO()
        server.asked.clear()
        with contextlib.redirect_stdout(printed), http.drawing_downloads():
            outcomes = [outcome_of(get, server.url(kind)) for kind in kinds]
        return outcomes, printed.getvalue()

    def older(seconds: float) -> None:
        """Make every failure held ``seconds`` older."""
        for failure in set(http._held.values()):
            monotonic, wall = getattr(failure, http._HELD_UNTIL)
            setattr(failure, http._HELD_UNTIL, (monotonic - seconds, wall - seconds))

    try:
        http.ask_failed_again()
        first, said = drawing("503")
        check("a 503, after its retry: until when it is not asked again, in the drawing's last lines",
              server.asked["503"] == 2 and "Not asked again before " in said and "the Refresh button asks at once" in said, (dict(server.asked), said))
        again, said = drawing("503", "ok")
        check("the next drawing: not asked, the same failure; the host's other requests made", again == [*first, "answered"]
              and server.asked["503"] == 0 and server.asked["ok"] == 1 and "Not asked again before " in said, (again, dict(server.asked), said))
        check("... counted by the wait line as no request to come", http.is_held(("canadian", server.url("503"), ()))
              and not http.is_held(("canadian", server.url("ok"), ())) and not http.host_is_held(f"127.0.0.1:{server.port}"), http._held)
        older(config.FAILURE_HELD_SECONDS / 2)
        drawing("503")
        older(config.FAILURE_HELD_SECONDS / 2 + 1)
        drawing("503")
        check("met again half way, it is not held longer: asked again ten minutes after it failed", server.asked["503"] == 2, dict(server.asked))
        drawing("503")
        check("... and held again from then", server.asked["503"] == 0, dict(server.asked))
        http.ask_failed_again("another.example")
        drawing("503")
        kept_held = server.asked["503"] == 0
        http.ask_failed_again()
        drawing("503")
        check("let go for another host: still held; let go for all: asked at once", kept_held and server.asked["503"] == 2, dict(server.asked))
        http.ask_failed_again()
        drawing("404")
        drawing("404")
        check("a 404 is not held: the next drawing asks again, as before", server.asked["404"] == 1, dict(server.asked))
        drawing("503")
        with contextlib.redirect_stdout(io.StringIO()):
            server.asked.clear()
            outcome_of(via_requests, server.url("503"))
        check("outside a drawing nothing is held", server.asked["503"] == 2, dict(server.asked))
        http.ask_failed_again()
        drawing("hang")
        asked = []

        def quote() -> str:
            with http.host_turn(server.url("ok")):
                asked.append(1)
            return "answered"

        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
            held = outcome_of(lambda _url: quote(), "")
        check("a host not answering: a request never kept (a quote) is not made in the next drawing either", held == "ReadTimeout" and not asked, (held, asked))
        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
            http.ask_again(f"127.0.0.1:{server.port}")
            held = outcome_of(lambda _url: quote(), "")
        check("the daily job's second pass (ask_again) lets it go", held == "answered" and asked == [1], (held, asked))
    finally:
        http.ask_failed_again()
        http._download_cache = None
        http.RETRY_WAIT_SECONDS = config.RETRY_WAIT_SECONDS


def check_reused_line(server: Server) -> None:
    """The drawing's "Reused" line gives the oldest reused download's date, whether it is today's or not (batch 24.3)."""
    http.enable_download_cache()
    try:
        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
            outcome_of(via_requests, server.url("ok"))
        (key,) = http._download_cache
        for days in (0, 2):  # fetched today, and two days ago (a window left open)
            fetched_at, _wall, result = http._download_cache[key]
            fetched = time.time() - days * 86400
            http._download_cache[key] = (fetched_at, fetched, result)
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed), http.drawing_downloads():
                outcome_of(via_requests, server.url("ok"))
            expected = f"Reused 1 earlier download, the oldest from {time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(fetched))} UTC"
            check(f"the Reused line dated, for a download {days} days old", printed.getvalue().strip() == expected,
                  printed.getvalue().strip())
    finally:
        http._download_cache = None


def check_shared(server: Server) -> None:
    """A request eight threads ask at once is made once, and each takes its answer or its failure (54.23)."""
    tasks = 8

    def drawn(kind: str) -> tuple[int, list[object], int, int]:
        """Eight tasks of one drawing asking ``kind``: the requests received, each task's outcome, the log's lines, the requests timed."""
        before = server.asked[kind]
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed), http.drawing_downloads() as drawing:
            outcomes = http.in_parallel([lambda: via_requests(server.url(kind))] * tasks)
        return server.asked[kind] - before, outcomes, printed.getvalue().count(" -> "), len(drawing.requests)

    for kept in (True, False):  # the downloads kept, and not (a command line with -s)
        if kept:
            http.enable_download_cache()
        try:
            asked, outcomes, lines, timed = drawn("slow")
        finally:
            http._download_cache = None
        texts = {getattr(outcome, "text", repr(outcome)) for outcome in outcomes}
        check(f"{tasks} threads asking one address at once, the downloads {'kept' if kept else 'not kept'}: one request, "
              "one answer, one line, timed once", (asked, len(texts), lines, timed) == (1, 1, 1, 1) and "1.5" in texts.pop(),
              (asked, lines, timed))
    asked, outcomes, lines, _timed = drawn("slow404")
    check("... its failure shared too: one request, each thread refused, one line",
          (asked, lines) == (1, 1) and all("404" in str(outcome) for outcome in outcomes), (asked, lines, str(outcomes[0])))

    begun, calls = threading.Event(), []

    def interrupted() -> str:
        calls.append("interrupted")
        begun.set()
        time.sleep(0.3)
        raise KeyboardInterrupt

    def first() -> None:
        with contextlib.suppress(KeyboardInterrupt):
            http._cached(("test", server.url("interrupted")), interrupted)

    thread = threading.Thread(target=first)
    thread.start()
    begun.wait(TIMEOUT)
    answer = http._cached(("test", server.url("interrupted")), lambda: calls.append("asked again") or "answer")
    thread.join()
    check("... a thread interrupted in its request: the one waiting asks", (answer, calls) == ("answer", ["interrupted", "asked again"]), calls)
    check("... nothing left under way", not http._under_way, list(http._under_way))


def check_webstat(server: Server) -> None:
    """9.14: Webstat's key sent in the request's header alone, never kept; a 429 marks its host down until its day ends."""
    host = f"127.0.0.1:{server.port}"
    key_reader = http.webstat_key
    try:
        http.webstat_key = lambda: None
        server.asked.clear()
        outcome = outcome_of(http.webstat_get, server.url("ok"))
        check(f"Webstat without a key: nothing asked ({outcome})", outcome == "NoWebstatKey" and not server.asked,
              dict(server.asked))
        http.webstat_key = lambda: "test-key-914"
        with contextlib.redirect_stdout(io.StringIO()):
            answer = http.webstat_get(server.url("ok"))
        sent = server.last_request.get("ok", b"")
        check("Webstat's key sent in the request's header", b"\r\nAuthorization: Apikey test-key-914\r\n" in sent, sent[:300])
        check("... the answer returned without its request, and no copy of it holds the key",
              answer.request is None and b"test-key-914" not in pickle.dumps(answer)
              and "Authorization" not in config.WEBSTAT_SESSION.headers)
        http.RATE_LIMITED_HOSTS[host] = "UTC"
        server.asked.clear()
        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
            first = outcome_of(http.webstat_get, server.url("429"))
            later = outcome_of(http.webstat_get, server.url("ok"))
        check(f"a 429 ({first}), not asked again: the host asked nothing more in the drawing ({later})",
              server.asked["429"] == 1 and server.asked["ok"] == 0 and first == later == "HTTPError", dict(server.asked))
        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
            again = outcome_of(http.webstat_get, server.url("ok"))
        check(f"... nor in the next drawing, the host's day (UTC) not ended ({again})",
              again == "HostDownToday" and server.asked["ok"] == 0
              and http._down_today[host][0] == http.checking_day(zone="UTC"), (dict(server.asked), http._down_today.get(host)))
    finally:
        http.webstat_key = key_reader
        http.RATE_LIMITED_HOSTS.pop(host, None)
        http._down_today.pop(host, None)


def check_banxico(server: Server) -> None:
    """Batch 14.3: Banco de México's token sent in the request's header alone, never kept; a chart's series asked in one request; without a token nothing asked of it and nothing said, the newest bake drawn."""
    token, url = "test-token-143", config.BANXICO_SERIES_URL
    kept = (http.banxico_token, banxico_data.banxico_token, wait.banxico_token, banxico_data.BANXICO_SERIES_URL, http.log_download, http.PUBLISHED_BAKE_URL, baked.DATA_FOLDER)
    elsewhere: list[str] = []

    def here_alone(address: str, began: object = None) -> None:
        """The other sources are not asked in this check: their bakes serve."""
        if "127.0.0.1" not in str(address):
            elsewhere.append(str(address))
            raise ConnectionError("no network in this check")
        kept[4](address, began)

    def with_token(value: str | None) -> None:
        http.banxico_token = banxico_data.banxico_token = wait.banxico_token = lambda: value

    def prepared(*line: str) -> tuple[pd.DataFrame, pd.DataFrame, list[str], str]:
        """Mexico's chart prepared: its yields, its amounts, the ids each request named, and what was said."""
        server.asked.clear()
        server.paths.clear()
        printed = io.StringIO()
        http.ask_failed_again()
        with contextlib.redirect_stdout(printed), http.drawing_downloads():
            yields, macro, _rates = plotting.prepare_mx(plotting.chart_config(cli.parse_args(["--no-gui", "--na:mx", "--e:2026-09-01", *line]), "mx"))
        return yields, macro, [path.split("/series/")[1].split("/")[0] for path in server.paths.get("sie", [])], printed.getvalue()

    try:
        with_token(None)
        server.asked.clear()
        outcome = outcome_of(http.banxico_get, server.url("ok"))
        check(f"Banco de México without a token: nothing asked ({outcome})", outcome == "NoBanxicoToken" and not server.asked, dict(server.asked))
        with_token(token)
        with contextlib.redirect_stdout(io.StringIO()):
            answer = http.banxico_get(server.url("ok"))
        sent = server.last_request.get("ok", b"")
        check("its token sent in the request's header, not in the address", f"\r\nBmx-Token: {token}\r\n".encode() in sent and token.encode() not in sent.split(b"\r\n", 1)[0], sent[:300])
        check("... the answer returned without its request, and no copy of it holds the token",
              answer.request is None and token.encode() not in pickle.dumps(answer) and "Bmx-Token" not in config.BANXICO_SESSION.headers)
        check("its address: up to twenty ids, and the days asked", url.startswith("https://www.banxico.org.mx/") and banxico_data.SIE_MOST_A_REQUEST == 20)

        with tempfile.TemporaryDirectory(prefix="ratesplot_check_requests_banxico_") as temporary:
            synthetic_sources.install_synthetic_bake(Path(temporary) / "data")
            with_token(token)
            banxico_data.BANXICO_SERIES_URL = server.url("sie") + "/series/{ids}/datos"
            http.log_download = here_alone
            whole = mx_data.bond_yield("10-Year", {code: synthetic_sources.sie_series(code).dropna() for code in mx_data.BONDS["10-Year"]})
            yields, _macro, asked, said = prepared("-s:2003-06")
            check("the factory settings' chart: one request, its yield's three series, its target, mortgage rate and prices",
                  asked == ["SF45430,SF45454,SF45478,SF61745,SF43426,SP1"], asked)
            check("... to a day long after any figure, from one day two months before the soonest any wants",
                  server.paths["sie"][0].endswith(f"/datos/2026-05-01/{banxico_data.SIE_SPAN_END}"), server.paths["sie"])
            check("... its log's line, and no token in it", banxico_data.SIE_TOGETHER in said and token not in said and "Warning: Banco" not in said, said)
            left_out = {pd.Timestamp(day) for day in synthetic_sources._SIE_WRONG["MX10"]}
            drawn = yields["10-Year"].dropna()
            check("the 10-year to the End, as its prices give it, but for the days the bake left out, one of them since the day asked from",
                  drawn.equals(whole.loc["2003-06-01":"2026-09-01"].drop(list(left_out)).rename("10-Year").rename_axis(drawn.index.name)), (len(drawn), drawn.index[-1]))
            _yields, _macro, asked, said = prepared("-s:2003-06", "--y:1m,3m,6m,1,2,3,5,10,20,30,r10,r20,r30,t5,i10", "--policy:target,market", "--mo", "--inf", "--debt", "--gdp", "--interest", "--pay")
            ids = [code for request in asked for code in request.split(",")]
            check("every term, rate and amount: two requests, twenty series and the rest, none asked twice",
                  sorted(len(request.split(",")) for request in asked) == [15, 20] and len(set(ids)) == len(ids) == 35, ([len(request.split(",")) for request in asked], sorted({code for code in ids if ids.count(code) > 1})))
            _yields, _macro, asked, said = prepared("-s:2000", "--debt:fp", "--interest", "--gdp")
            check("the levels of government: its one series of interest, one request", asked == ["SG72"], asked)
            _yields, _macro, asked, said = prepared("-s:2000", "--debt", "--gdp", "-p")
            check("the debt and GDP alone, none of them Banco de México's: nothing asked of it", asked == [], asked)
            server.asked.clear()
            with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
                plotting.prepare_mx(plotting.chart_config(cli.parse_args(["--no-gui", "--na:mx", "-s:2003-06", "--e:2015-01-01", "--policy", "--interest"]), "mx"))
            check("a chart that ended years before: nothing asked", not server.asked, dict(server.asked))

            with_token(None)
            http.PUBLISHED_BAKE_URL = server.url("bake") + "/{source}/{code}.csv"
            newer = whole.loc[:"2026-08-20"].drop(list(left_out)).rename("YIELD.10Y").rename_axis("DATE")
            server.bakes["banxico/YIELD.10Y"] = baked.format_series(newer, "as the job last baked it").encode()
            yields, _macro, asked, said = prepared("-s:2003-06", "--y:10")
            check("without a token: nothing asked of Banco de México, the daily job's newer bake read from GitHub and drawn, one request",
                  asked == [] and server.asked == {"bake": 1} and yields["10-Year"].dropna().index[-1] == newer.index[-1], (dict(server.asked), asked))
            check("... nothing said of a token", not re.search("token|BOM_QUERY", said) and "Warning" not in said, said)
            server.bakes.clear()
            _yields, _macro, asked, said = prepared("-s:2003-06", "--y:10", "--e:2026-07-10")
            check("... a chart that ends by the bake's last day: GitHub asked nothing either", not server.asked and asked == [], dict(server.asked))

            with_token(token)
            banxico_data.BANXICO_SERIES_URL = server.url("503") + "/series/{ids}/datos"
            http.RETRY_WAIT_SECONDS = 0.05
            yields, _macro, asked, said = prepared("-s:2003-06")
            check("the service answering 503: the bake alone, asked once and once more, one warning naming it and its series",
                  server.asked == {"503": 2} and yields["10-Year"].dropna().index[-1] <= synthetic_sources.SYNTHETIC_BAKE_END
                  and said.count("Warning: Banco de México: 503") == 1 and token not in said, (dict(server.asked), said))
    finally:
        (http.banxico_token, banxico_data.banxico_token, wait.banxico_token, banxico_data.BANXICO_SERIES_URL, http.log_download, http.PUBLISHED_BAKE_URL, baked.DATA_FOLDER) = kept
        http.RETRY_WAIT_SECONDS = config.RETRY_WAIT_SECONDS
        server.bakes.clear()
        baked.forget_read_files()


def check_first_bytes(server: Server) -> None:
    """Batch 14.3: a file's first bytes alone (``http.br_get``), as the bake reads Brazil's Treasury's."""
    kept, http._download_cache = http._download_cache, {}
    try:
        for kind, words in (("ranged", "the range kept"), ("unranged", "the whole sent instead"), ("unhurried", "the whole sent slowly, eight seconds of it")):
            server.asked.clear()
            began = time.monotonic()
            with contextlib.redirect_stdout(io.StringIO()):
                answer = http.br_get(server.url(kind), first_bytes=65_536)
                again = http.br_get(server.url(kind), first_bytes=65_536)
            took = time.monotonic() - began
            time.sleep(0.3)  # for the server to find the connection ended
            check(f"a file's first bytes, {words}: those alone, asked by a range, within a second, once", answer.content == server.LONG[:65_536] == again.content and server.asked[kind] == 1
                  and b"Range: bytes=0-65535" in server.last_request[kind] and took < 1 and server.sent[kind] < len(server.LONG) / 2, (len(answer.content), f"{took:.2f} s", server.sent[kind]))
        with contextlib.redirect_stdout(io.StringIO()):
            whole = http.br_get(server.url("unranged"))
        check("... the whole asked for after them: the whole, not the piece kept", whole.content == server.LONG, len(whole.content))
    finally:
        http._download_cache = kept


def check_fred_api(server: Server) -> None:
    """54.20: FRED's API with a key (its answer read as the graph CSV's, the key in the address alone, a 429 FRED down
    for the drawing); without one, Akamai's refusal FRED down for the drawing; FRED not asked on the web page."""
    key_reader, api_url = http.fred_api_key, http.FRED_API_URL
    try:
        http.FRED_CSV_URL = server.url("ok")  # FRED's host, as the program names it, the server's
        http.fred_api_key = lambda: API_TEST_KEY
        http.FRED_API_URL = server.url("api")
        server.asked.clear()
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            frame = http.fetch_fred_csv("X_api")
            later = http.fetch_fred_csv("X_api2", since=pd.Timestamp("2000-01-04"))
        sent = server.last_request.get("api", b"").split(b"\r\n", 1)[0].decode()
        values = frame.set_index("DATE")["X_api"]
        check("FRED's API: its answer read as the graph CSV's (from the first value to the last, a holiday kept)",
              list(values.index.strftime("%Y-%m-%d")) == ["2000-01-03", "2000-01-04", "2000-01-05"]
              and values.iloc[0] == 1.5 and pd.isna(values.iloc[1]) and values.iloc[2] == 1.75 and list(frame.columns) == ["DATE", "X_api"],
              values.to_dict())
        check("... one request a series, the key in its address and nowhere in what is printed",
              server.asked["api"] == 2 and f"api_key={API_TEST_KEY}" in sent and "series_id=X_api2" in sent
              and API_TEST_KEY not in printed.getvalue() and "FRED X_api" in printed.getvalue(), (dict(server.asked), printed.getvalue()))
        check("... a start asked as observation_start", "observation_start=2000-01-04" in sent and len(later) == 3, sent)
        check("... one series a request for the wait line (12 from the graph CSV without a key)",
              http.answered_together(http.FRED_HOST, ("fred", "X", "2000-01-04")) == 1)
        http.FRED_API_URL = server.url("apierror")
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                http.fetch_fred_csv("X_apierror")
            said = "answered"
        except Exception as exc:  # noqa: BLE001 - what is raised is checked
            said = f"{type(exc).__name__}: {exc}"
        check(f"... an error it names raised with its message, the key taken out ({said})",
              said.startswith("FredApiError: FRED's API: Bad Request.") and "not registered" in said and API_TEST_KEY not in said, said)
        http.FRED_API_URL = server.url("429")
        server.asked.clear()
        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
            first = outcome_of(lambda url: http.fetch_fred_csv("X_429"), "")
            http.FRED_API_URL = server.url("api")
            after = outcome_of(lambda url: http.fetch_fred_csv("X_after_429"), "")
        check(f"... a 429 ({first}): FRED asked nothing more in the drawing ({after})",
              server.asked["429"] == 1 and server.asked["api"] == 0 and first == after == "HTTPError", dict(server.asked))
        http.fred_api_key = lambda: None
        http.ask_failed_again()
        server.asked.clear()
        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
            first = outcome_of(via_urllib, server.url("akamai"))
            http.FRED_CSV_URL = server.url("ok")
            after = outcome_of(lambda url: http.fetch_fred_csv("X_after_akamai"), "")
        check(f"without a key, Akamai's refusal of the graph CSV a bot check ({first}): FRED asked nothing more in the drawing ({after})",
              server.asked["akamai"] == 1 and server.asked["ok"] == 0 and first == after == "BotCheck", dict(server.asked))
        http.fred_api_key = lambda: API_TEST_KEY
        http.ask_fred_live(False)
        server.asked.clear()
        with contextlib.redirect_stdout(io.StringIO()):
            refused = outcome_of(lambda url: http.fetch_fred_csv("X_api"), "")
        check(f"FRED not asked (the web page): nothing asked, a series not baked refused ({refused})",
              not server.asked and refused == "FredNotAsked" and http.fred_api_key is not None, dict(server.asked))
    finally:
        http.ask_fred_live(True)
        http.fred_api_key, http.FRED_API_URL = key_reader, api_url


def check_published_bake(server: Server) -> None:
    """9.48: FRED not asked (the web page), its series the daily bake read from GitHub where that reaches further than the
    program's own file, else that file; GitHub failing, that file with a warning naming GitHub; nothing asked for a series
    stopped or a chart ending long before; one line in the log for the drawing; Canada's stand-in read so too."""
    address, limit = http.PUBLISHED_BAKE_URL, http.PUBLISHED_BAKE_TIMEOUT_SECONDS
    source = us_data.FRED_BAKED_SOURCE

    def newer(code: str, days: int) -> pd.Series:
        """The program's own bake of ``code`` with a first value revised and ``days`` more values."""
        own = baked.read_series(source, code)
        later = pd.Series([9.5 + day for day in range(days)], index=own.index[-1] + pd.to_timedelta(range(1, days + 1), "D"), dtype=float)
        made = pd.concat([own, later]).rename(code).rename_axis("DATE")
        made.iloc[0] = 77.0
        server.bakes[f"{source}/{code}"] = baked.format_series(made, "as the job last baked it").encode()
        return made

    def drawn(*wanted: tuple[str, dict], ending: str | None = None) -> tuple[list[pd.Series], str]:
        server.asked.clear()
        printed = io.StringIO()
        ends = baked.chart_ending(pd.Timestamp(ending)) if ending else contextlib.nullcontext()
        with contextlib.redirect_stdout(printed), http.drawing_downloads(), ends:
            frames = [us_data.fred_series(code, revised=False, **how).set_index("DATE")[code] for code, how in wanted]
        return frames, printed.getvalue()

    own = {code: baked.read_series(source, code) for code in ("DGS10", "DGS2", "DGS5")}
    try:
        http.ask_fred_live(False)
        http.PUBLISHED_BAKE_URL = server.url("bake") + "/{source}/{code}.csv"
        ahead = newer("DGS10", 2)
        level = newer("DGS2", 0)
        (ten, two), said = drawn(("DGS10", {}), ("DGS2", {}))
        check("the page's FRED series: GitHub's bake whole where it reaches further, one request a series",
              server.asked["bake"] == 2 and ten.equals(ahead) and ten.index.equals(ahead.index), dict(server.asked))
        check("... the program's own file where it does not (a revision alone)", two.equals(own["DGS2"]) and level.iloc[0] != own["DGS2"].iloc[0])
        check("... one line in the log for both, and no warning", said.count("->") == 1 and http.PUBLISHED_BAKE_LABEL in said and "Warning" not in said, said)
        ten.iloc[-1] = -1.0
        check("... a copy: changing it leaves the next reading as it was", drawn(("DGS10", {}))[0][0].equals(ahead))
        last = own["DGS10"].last_valid_index()
        (ten,), said = drawn(("DGS10", {"stopped": last}))
        check("... a series stopped: its own file, nothing asked", ten.equals(own["DGS10"]) and not server.asked and not said, (dict(server.asked), said))
        (ten,), said = drawn(("DGS10", {}), ending="2015-06-30")
        check("... a chart ending long before: its own file, nothing asked", ten.equals(own["DGS10"]) and not server.asked and not said, (dict(server.asked), said))
        (five,), said = drawn(("DGS5", {}))
        check("... a file GitHub does not have: the program's own, with a warning naming GitHub and the series",
              five.equals(own["DGS5"]) and "Warning: GitHub: 404" in said and f"FRED DGS5 to {own['DGS5'].last_valid_index():%Y-%m-%d}" in said, said)
        for kind, why in (("429", "429"), ("hang", "timed out"), ("page", "")):
            http.PUBLISHED_BAKE_URL = server.url(kind) + "/{source}/{code}.csv"
            http.PUBLISHED_BAKE_TIMEOUT_SECONDS = TIMEOUT
            http.ask_failed_again()
            (ten, two), said = drawn(("DGS10", {}), ("DGS2", {}))
            check(f"... GitHub unavailable ({kind}): asked once, both the program's own, one warning",
                  server.asked[kind] == 1 and ten.equals(own["DGS10"]) and two.equals(own["DGS2"])
                  and said.count("Warning: GitHub") == 1 and "2 series drawn from their baked history" in said and why in said, (dict(server.asked), said))
        http.PUBLISHED_BAKE_URL = server.url("bake") + "/{source}/{code}.csv"
        http.enable_download_cache()
        http.ask_failed_again()
        try:
            drawn(("DGS10", {}))
            asked = [key for key in http._download_cache]
            wanted = us_data.fred_ahead_keys([("DGS10", False), ("DGS10", False), ("DFEDTAR", False, last)])
            check("... the wait line's list the request it makes, once, none for a series stopped", wanted == asked == [http.published_bake_key(source, "DGS10")], (wanted, asked))
            again, said = drawn(("DGS10", {}))
            check("... kept, not asked again", not server.asked and again[0].equals(ahead), dict(server.asked))
        finally:
            http._download_cache = None
        check("... its copy on disk answering for six hours", http.reuse_seconds("raw.githubusercontent.com") == 6 * 3600
              and http.GITHUB_RAW_HOST in address)
        gdp = newer("NGDPSAXDCCAQ", 1)
        with contextlib.redirect_stdout(io.StringIO()):
            stood_in = cdn_data._fred_stand_in("NGDPSAXDCCAQ", 4.0, gdp.index[-3])
        check("... Canada's GDP stand-in too", stood_in.equals(gdp.iloc[-3:] * 4.0), stood_in.to_dict())
    finally:
        http.ask_fred_live(True)
        http.PUBLISHED_BAKE_URL, http.PUBLISHED_BAKE_TIMEOUT_SECONDS = address, limit


def check_newest_bake(server: Server) -> None:
    """Decision 271: a series no drawing asks its source for (China's yields, India's repo rate and housing loans, Brazil's yields) read from GitHub as the daily job last baked it, where the bake may be behind, by any drawing; the program's own file where it isn't, where the chart ends before, and where GitHub fails."""
    address, now = http.PUBLISHED_BAKE_URL, pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    readers = {
        ("mofcn", "YIELD.10Y"): (lambda: cn_data.mofcn_series("YIELD.10Y"), pd.Timedelta(days=2)),
        ("rbi", in_data.RBI_REPO_RATE): (lambda: in_data.rbi_series(in_data.RBI_REPO_RATE), pd.Timedelta(days=15)),
        ("rbi", in_data.RBI_HOUSING_LOANS): (lambda: in_data.rbi_series(in_data.RBI_HOUSING_LOANS), pd.Timedelta(days=95)),
        ("tesouro", "NTNF.10Y"): (lambda: tesouro_data.treasury_yield("10-Year"), pd.Timedelta(days=2)),
        ("snb", snb_data.FEED_CODE): (lambda: snb_data.snb_series(snb_data.FEED_CODE), pd.Timedelta(days=2)),
        ("snb", "zikrepro.M.10"): (lambda: snb_data.snb_series("zikrepro.M.10"), pd.Timedelta(days=95)),
        ("riksbank", "SEGVB10YC"): (lambda: se_data.riksbank_series("SEGVB10YC"), pd.Timedelta(days=2)),
        ("statice", "THJ05181.DEBT"): (lambda: is_data._statice_debt("THJ05181.DEBT"), pd.Timedelta(days=430)),  # fourteen months and a little
        ("nbp", "POLONIA"): (lambda: ce_data.overnight_rates("pl")[1], pd.Timedelta(days=2)),
        ("akk", "BENCHMARK.10Y"): (lambda: ce_data.akk_series("BENCHMARK.10Y"), pd.Timedelta(days=2)),
        ("bnr", "TSFZ_10Y"): (lambda: ce_data.bnr_yield_series("TSFZ_10Y"), pd.Timedelta(days=2)),
        ("alberta", "WCS"): (lambda: commodities.prices("WCS"), pd.Timedelta(days=79)),  # two months and 17 days, three and 14 (56.10)
        ("alberta", "AECO"): (lambda: commodities._alberta("AECO"), pd.Timedelta(days=106)),
    }
    # The sources named wherever their figures are drawn (14.3): no word on the bake.
    named = (" are from Sveriges Riksbank.", "worked out from Statistics Iceland's figures", "Poland's overnight rate is from Narodowy Bank Polski (nbp.pl), data updated as at",
             "Hungary's bond yields are from the Government Debt Management Agency", "Romania's bond yields are worked out as the midpoints of the bid and the ask of the fixing of the National Bank of Romania and LSEG")
    kept = baked.DATA_FOLDER

    def drawn(read, ending: pd.Timestamp | None = None) -> tuple[pd.Series, str]:
        server.asked.clear()
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed), http.drawing_downloads(), baked.chart_ending(ending or now):
            values = read()
        return values, printed.getvalue()

    try:
        http.PUBLISHED_BAKE_URL = server.url("bake") + "/{source}/{code}.csv"
        with tempfile.TemporaryDirectory(prefix="ratesplot_check_requests_newest_") as temporary:
            for (source, code), (read, behind) in readers.items():
                own = baked.read_series(source, code).dropna()
                own = own.set_axis(own.index + (now - behind - own.index[-1]))  # as if its last value were just old enough
                later = pd.concat([own, pd.Series([9.87], index=[now - pd.Timedelta(days=1)])]).rename(code).rename_axis("DATE")
                server.bakes[f"{source}/{code}"] = baked.format_series(later, "as the job last baked it").encode()
                baked.DATA_FOLDER = Path(temporary) / "data"
                baked.write_series(baked.data_file(source, code), own.rename_axis("DATE"), "as this copy has it")
                values, said = drawn(read)
                check(f"{source} {code}: the daily job's newer bake from GitHub, one request, named so in the log",
                      values.equals(later) and server.asked == {"bake": 1} and "daily copy of" in said and "Warning" not in said, (dict(server.asked), said))
                values, said = drawn(read, own.index[-1])
                aside = [line for line in said.splitlines() if not any(naming in line for naming in named)]
                check("... a chart that ends by the bake's last value: its own file, nothing asked", values.equals(own) and not server.asked and not aside, (dict(server.asked), said))
                fresh = own.set_axis(own.index + pd.Timedelta(days=20 if behind.days > 400 else 5 if behind.days > 60 else 1))  # two months are 59 to 62 days, three 89 to 92
                baked.write_series(baked.data_file(source, code), fresh.rename_axis("DATE"), "a little younger")
                baked.forget_read_files()
                values, said = drawn(read)
                check("... a bake too young for the job to have another: its own file, nothing asked", len(values) == len(own) and not server.asked, dict(server.asked))
                baked.write_series(baked.data_file(source, code), own.rename_axis("DATE"), "as this copy has it")
                baked.forget_read_files()
                del server.bakes[f"{source}/{code}"]
                values, said = drawn(read)
                check("... GitHub without it: its own file, with a warning naming GitHub", values.equals(own) and "Warning: GitHub: 404" in said, said)
                baked.DATA_FOLDER = kept
    finally:
        http.PUBLISHED_BAKE_URL, baked.DATA_FOLDER = address, kept
        baked.forget_read_files()


def check_treasury(server: Server) -> None:
    """54.32: Debt to the Penny's days from the bake when the Treasury does not answer, GitHub's where it reaches further."""
    address, published = latest.TREASURY_DEBT_TO_PENNY_URL, http.PUBLISHED_BAKE_URL
    source, code = latest.TREASURY_BAKED_SOURCE, latest.TREASURY_DEBT_CODE
    own = baked.read_series(source, code)
    config = SimpleNamespace(end=pd.Timestamp("2030-01-01"))
    first = pd.Timestamp("2026-09-30")

    def drawn(kind: str, start: pd.Timestamp = first) -> tuple[pd.Series | None, str]:
        latest.TREASURY_DEBT_TO_PENNY_URL = server.url(kind)
        server.asked.clear()
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed), http.drawing_downloads():
            try:
                debt = latest.treasury_debt_from(start, config)
            except Exception as failure:
                return None, f"{type(failure).__name__}: {failure}"
        return debt, printed.getvalue()

    try:
        http.PUBLISHED_BAKE_URL = server.url("bake") + "/{source}/{code}.csv"
        debt, said = drawn("penny")
        check("the Treasury answering: its own days, no warning, the bake not read", debt is not None and list(debt) == [38.5e12, 38.6e12]
              and server.asked == {"penny": 1} and "Warning" not in said, (dict(server.asked), said))
        later = pd.concat([own, pd.Series([4.2e13], index=[own.index[-1] + pd.Timedelta(days=1)])]).rename(code).rename_axis("DATE")
        server.bakes[f"{source}/{code}"] = baked.format_series(later, "as the job last baked it").encode()
        debt, said = drawn("503")
        check("the Treasury's 503: the baked days from the day wanted, GitHub's copy reaching further; one warning, to its last day",
              debt is not None and debt.equals(later.loc[first:]) and server.asked == {"503": 2, "bake": 1}
              and said.count("Warning") == 1 and "Warning: U.S. Treasury: 503" in said and f"to {later.index[-1]:%Y-%m-%d}" in said,
              (dict(server.asked), said))
        lines = [line.split("-> ")[1] for line in said.splitlines() if "-> " in line]
        check("... each download named, neither by its address", len(lines) == 2 and not any("http" in line for line in lines), lines)
        del server.bakes[f"{source}/{code}"]
        debt, said = drawn("503")
        check("... GitHub without it: the program's own file, a warning for each", debt is not None and debt.equals(own.loc[first:])
              and "Warning: GitHub: 404" in said and "Warning: U.S. Treasury: 503" in said, said)
        for start, why in ((own.index[0] - pd.Timedelta(days=1), "before the bake begins"), (own.index[-1], "the bake's last day")):
            debt, said = drawn("503", start)
            check(f"... the days wanted from {why}: the Treasury's failure raised, as before", debt is None and "503" in said, said)
    finally:
        latest.TREASURY_DEBT_TO_PENNY_URL, http.PUBLISHED_BAKE_URL = address, published


def check_challenged_apart(server: Server) -> None:
    """9.15: a bot check met by a Statistics Canada ZIP's address is the ZIP's, not its host's; one met elsewhere marks the host.

    The server stands in for a host checked once a day (``http.DAILY_CHECKED_HOSTS``), its ``challenge/zip/``
    addresses for the ZIPs (``http.CHALLENGED_APART``).
    """
    host = f"127.0.0.1:{server.port}"
    zip_address, other_address = server.url("challenge") + "/zip/t-eng.zip", server.url("challenge") + "/wds"
    kept = http.DAILY_CHECKED_HOSTS, http.CHALLENGED_APART
    http.DAILY_CHECKED_HOSTS, http.CHALLENGED_APART = (host,), (server.url("challenge") + "/zip/",)
    try:
        http._down_today.pop(host, None)
        server.asked.clear()
        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
            first = outcome_of(via_requests, zip_address)
            later = outcome_of(via_requests, server.url("ok"))
        check(f"a ZIP's bot check ({first}): the host asked again in the drawing ({later}), not marked down for the day",
              first == "BotCheck" and later == "answered" and server.asked["challenge"] == 1 and server.asked["ok"] == 1
              and host not in http._down_today, (dict(server.asked), http._down_today.get(host)))
        server.asked.clear()
        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
            first = outcome_of(via_requests, other_address)
            later = outcome_of(via_requests, server.url("ok") + "/again")
        check(f"a bot check elsewhere on the host ({first}): asked nothing more ({later}), marked down for the day",
              first == "BotCheck" and server.asked["ok"] == 0 and host in http._down_today, (dict(server.asked), later))
    finally:
        http.DAILY_CHECKED_HOSTS, http.CHALLENGED_APART = kept
        http._down_today.pop(host, None)


def check_left_behind(server: Server) -> None:
    """54.9: a drawing whose choices have changed makes no more requests, and its stop is no source's failure."""
    host = f"127.0.0.1:{server.port}"

    def reader(address: str) -> Callable[[], str]:
        """A task that reads ``address`` as the sources' readers do, any ``Exception`` drawn from what is held."""

        def read() -> str:
            try:
                return via_requests(address).text
            except Exception as exc:  # noqa: BLE001 - what a stop must not be taken for
                return f"taken for a failure: {exc}"

        return read

    def left(tasks: list[Callable[[], str]], after: threading.Event, drawings: list) -> tuple[str, str]:
        """Draw ``tasks`` side by side, the drawing left behind once ``after`` is set; return (how it ended, its log)."""
        stopped, printed = threading.Event(), io.StringIO()
        threading.Thread(target=lambda: after.wait(5) and stopped.set(), daemon=True).start()
        try:
            with contextlib.redirect_stdout(printed), http.drawing_downloads(stopped=stopped) as drawing:
                drawings.append(drawing)
                ended = str(http.in_parallel(tasks))
        except http.DrawingStopped:
            ended = "stopped"
        return ended, printed.getvalue()

    kept = http._copies_folder
    try:
        http.enable_download_cache()
        server.asked.clear()
        server.arrived.clear()
        drawings: list = []

        def later() -> str:
            server.arrived.wait(5)  # the slow request has the host's turn
            return reader(server.url("ok"))()

        # A last good copy of the request never made: it must not be drawn.
        http._copies_folder = temp_folders.make("check_requests_left")
        ok_key = ("canadian", server.url("ok"), ())
        http._keep_copy(ok_key, "its last good copy")
        http._reused_not_before = time.time() + 1  # the copy too old to answer in place of the request
        ended, log = left([reader(server.url("slow")), later, later], server.arrived, drawings)
        check("a drawing left behind: the request under way finishes, those waiting their turn are not made",
              ended == "stopped" and server.asked == Counter(slow=1), (ended, dict(server.asked)))
        check("... no failure noted, no copy used, no host unavailable or marked, nothing left under way",
              not drawings[0].failed and not drawings[0].copies and not drawings[0].unavailable and not http._under_way
              and host not in http._down_today and "Warning" not in log and http.NOT_DRAWN not in log, (drawings[0].failed, log))
        server.asked.clear()
        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
            answers = http.in_parallel([reader(server.url("slow")), reader(server.url("ok"))])
        check("... the next drawing finds what it downloaded, and asks the rest",
              server.asked == Counter(ok=1) and all("1.5" in answer for answer in answers), (dict(server.asked), answers))

        # Asked once more after a server's error: not once the drawing is left behind.
        http._download_cache = {}
        server.asked.clear()
        server.arrived.clear()
        wait_seconds, http.RETRY_WAIT_SECONDS = http.RETRY_WAIT_SECONDS, 0.3
        try:
            ended, log = left([reader(server.url("503"))], server.arrived, drawings)
        finally:
            http.RETRY_WAIT_SECONDS = wait_seconds
        check("... a request to be asked once more is not", ended == "stopped" and server.asked["503"] == 1, (ended, dict(server.asked)))

        # Another drawing (another visitor's) waiting for the stopped one's request makes it itself.
        http._download_cache = {}
        server.asked.clear()
        server.arrived.clear()
        joined, outcome = threading.Event(), []

        def another() -> None:
            joined.wait(5)
            with http.drawing_downloads():
                outcome.append(reader(server.url("ok"))())

        def asks_then_left() -> str:
            server.arrived.wait(5)
            joined.set()  # its request is begun below, waiting for the host's turn behind the slow one
            return reader(server.url("ok"))()

        thread = threading.Thread(target=another)
        with contextlib.redirect_stdout(io.StringIO()):
            thread.start()
            ended, _log = left([reader(server.url("slow")), asks_then_left], joined, drawings)
            thread.join(10)
        check("... another drawing waiting for that request makes it, once", ended == "stopped" and server.asked["ok"] == 1
              and len(outcome) == 1 and "1.5" in outcome[0], (ended, dict(server.asked), outcome))

        # FRED's series asked together: those waiting are forgotten, and the next drawing asks them.
        http._download_cache = {}
        http.FRED_CSV_URL = server.url("ok")
        since = pd.Timestamp("2026-01-01")
        stopped = threading.Event()
        stopped.set()
        server.asked.clear()
        try:
            with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads(stopped=stopped):
                http.fetch_fred_together([("X_1", since), ("X_2", since)])
            ended = "ended"
        except http.DrawingStopped:
            ended = "stopped"
        check("... FRED's series asked together: none asked, none left waiting",
              ended == "stopped" and not server.asked and not http._fred_waiting, (ended, dict(server.asked), http._fred_waiting))
        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads(stopped=threading.Event()):
            answer = reader(server.url("ok"))()
        check("a drawing not left behind draws as ever", "1.5" in answer, answer)
    finally:
        http._copies_folder, http._download_cache, http._reused_not_before = kept, None, 0.0


def _asked_keys() -> dict[str, tuple[tuple, bool, bool]]:
    """Requests as the program makes them, by what they are: (cache key, whether its source publishes monthly or slower, whether six hours is its span)."""

    def get(tag: str, url: str, **params: str) -> tuple:
        return (tag, url, tuple(sorted(params.items())))

    ecb, bundesbank = config.ECB_SERIES_URL, config.BUNDESBANK_DATA_URL
    mortgage = rates.DE_MORTGAGE_SERIES[next(iter(rates.DE_MORTGAGE_SERIES))]
    return {
        "the ECB's mortgage rate, one nation's": (get("de", ecb.format(flow="MIR", key=mortgage), startPeriod="2024-10"), True, True),
        "the ECB's mortgage rates, every nation's in one request": (
            get("de", ecb.format(flow="MIR", key=de_data.ecb_joined_key(rates.ECB_MORTGAGE_KEYS)), startPeriod="2024-10"), True, True),
        "the ECB's yearly debt": (get("de", ecb.format(flow="GFS", key=de_data.ECB_ANNUAL_DEBT[1])), True, True),
        "the ECB's €STR, daily": (get("de", ecb.format(flow="EST", key="B.EU000A2X2A25.WT")), False, False),
        "the Bundesbank's price index, monthly": (get("de", bundesbank.format(flow="BBDP1", key="M.DE.N.VPI.C.A00000.I20.A")), True, True),
        "the Bundesbank's yields, daily": (get("de", bundesbank.format(flow="BBSIS", key="D.I.ZST.ZI.EUR.S1311.B.A604.R10XX.R.A.A._Z._Z.A")), False, False),
        "Eurostat's GDP": (get("de", config.EUROSTAT_DATASET_URL.format(dataset="namq_10_gdp"), geo="FR"), True, True),
        "the IMF's price index for Japan": (get("jp", config.IMF_SDMX_URL.format(flow="IMF.STA,CPI", key="JPN.CPI._T.IX.M")), True, True),
        "the IMF's yearly interest of South Korea": (get("jp", config.IMF_SDMX_URL.format(flow="IMF.STA,GFS_SOO", key="KOR.S13.G2M.G24_T.XDC.A"), startPeriod="2022"), True, True),
        "the IMF's quarterly GDP of China": (get("jp", config.IMF_SDMX_URL.format(flow="IMF.STA,QNEA", key="CHN.B1GQ.V.NSA.XDC.Q"), startPeriod="2024"), True, True),
        "the IMF's quarterly balance of payments of India": (get("jp", config.IMF_SDMX_URL.format(flow="IMF.STA,BOP", key="IND.CD_T+DB_T.GS+IN1+IN2.USD.Q"), startPeriod="2024"), True, True),
        "the BIS's daily policy rate": (get("bis", config.BIS_DATA_URL.format(flow="WS_CBPOL", key="D.ZA"), startPeriod="2026-10-18"), False, False),
        "the BIS's monthly consumer prices": (get("bis", config.BIS_DATA_URL.format(flow="WS_LONG_CPI", key="M.ZA.628"), startPeriod="2024-11"), True, True),
        "the IMF's monthly rates of South Africa": (get("jp", config.IMF_SDMX_URL.format(flow="IMF.STA,MFS_IR", key="ZAF.GSTBILY_RT_PT_A_PT+MFS162_RT_PT_A_PT+MMRT_RT_PT_A_PT.M")), True, True),
        "Statistics Denmark's daily rates": (get("dk", config.STATBANK_DATA_URL.format(table="DNRENTD")), False, False),
        "FRED's 10-year yield": (("fred", "DGS10", "2026-10-16"), False, False),
        "GitHub's daily bake": (http.published_bake_key("fred", "DGS10"), False, True),

        "the Central Bank of Brazil's target, daily": (get("br", config.BCB_SERIES_URL.format(code="432"), formato="json", dataInicial="25/10/2026", dataFinal="31/12/2027"), False, False),
        "the Central Bank of Brazil's debt, monthly": (get("br", config.BCB_SERIES_URL.format(code="13761"), formato="json", dataInicial="01/10/2024", dataFinal="31/12/2027"), True, True),
        "Banco de México's series": (("banxico", config.BANXICO_SERIES_URL.format(ids="SF61745,SP1") + "/2026-10-24/2099-12-31", ()), False, False),
    }


def _named_by(whose: str, names: set[str], modules: set[str]) -> None:
    """Check that ``whose`` reader (``names``, of modules, functions and addresses) is named by ``modules`` of the package alone: none that draws."""
    naming = {path.name for path in (ROOT / "ratesplot").glob("*.py")
              for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
              if (isinstance(node, ast.alias) and node.name in names) or (isinstance(node, ast.Name) and node.id in names)
              or (isinstance(node, ast.ImportFrom) and node.module in names)}
    check(f"{whose}'s reader: named by {', '.join(sorted(modules))} alone", naming == modules, sorted(naming))


def check_alberta_left_alone() -> None:
    """The Government of Alberta is asked by the bake alone (56.10); that no chart asks it anything, ``check_log_names`` checks over every case."""
    _named_by("the Government of Alberta", {"alberta_data", "alberta_get", "ALBERTA_SESSION", "ALBERTA_PUBLICATIONS_URL", "ALBERTA_DASHBOARD_URL"},
              {"alberta_data.py", "bake.py", "config.py", "http.py"})


def _left_alone(whose: str, names: set[str], modules: set[str], hosts: tuple[str, ...], nation: str, everything: list[str], levels: str,
                folders: tuple[str, ...], refusals: str, missing: tuple[str, ...]) -> None:
    """A source the bake alone may ask, and the drawings: no module that draws names its reader (``names``, by ``modules`` alone), and the ``nation``'s whole chart, prepared with none of its files (``folders``), asks its ``hosts`` nothing and says what it lacks (``refusals``, each of ``missing``)."""
    _named_by(whose, names, modules)

    tried: list[str] = []

    def refuse(url: str, began: object = None) -> None:
        tried.append(url)
        raise ConnectionError("no network in this check")

    prepare = getattr(plotting, f"prepare_{nation}")
    kept, printed = (http.log_download, baked.DATA_FOLDER), io.StringIO()
    asked: dict[str, list[str]] = {}
    try:
        http.log_download = refuse
        with tempfile.TemporaryDirectory(prefix="ratesplot_check_requests_alone_") as temporary:
            without = Path(temporary) / "data"
            shutil.copytree(kept[1], without, ignore=shutil.ignore_patterns(*folders, "eurostat", "ecb", "statcan", "boe", "bbk", "ons"))
            for name, folder in (("as baked", kept[1]), ("with none of its files", without)):
                baked.DATA_FOLDER = folder
                baked.forget_read_files()
                for lines in (everything, [*everything, levels]):
                    with contextlib.redirect_stdout(printed), http.drawing_downloads():
                        prepare(plotting.chart_config(plotting.resolve_start(cli.parse_args(lines)), nation))
                asked[name], tried[:] = list(tried), []
    finally:
        http.log_download, baked.DATA_FOLDER = kept
        baked.forget_read_files()
    check(f"the whole chart drawn from {whose}, its levels too, prepared with its files and without: other hosts asked, its own nothing",
          all(asked.values()) and not any(host in url for urls in asked.values() for url in urls for host in hosts), {name: sorted(set(urls)) for name, urls in asked.items()})
    said = printed.getvalue()
    check("... each of its curves left out with a warning where its file is missing", all(any(word in line and re.search(refusals, line) for line in said.splitlines()) for word in missing),
          [word for word in missing if not any(word in line and re.search(refusals, line) for line in said.splitlines())])


def check_rbi_left_alone() -> None:
    """The Reserve Bank of India is asked by the bake alone (Terry, 2026-12-24, decision 264)."""
    _left_alone("the Reserve Bank of India", {"rbi_data", "rbi_get", "RBI_SESSION", "RBI_PAGES_URL", "RBI_DOCUMENTS_URL"}, {"bake.py", "config.py", "http.py", "rbi_data.py"},
                ("rbi.org.in",), "in", ["--no-gui", "--na:in", "-s:1990", "--y:1,2,3,5,7,10,20,30", "--sp:10-2", "--policy:target,market", "--mortgages", "--inflation",
                                        "--debt", "--gdp", "--interest", "--pay", "-p"], "--debt:fp",
                ("rbi",), "the Reserve Bank of India is not asked", ("2-Year yield", "call rate", "repo rate", "interest paid", "HOUSING_LOANS"))


def check_mofcn_left_alone() -> None:
    """China's Ministry of Finance is asked by the bake alone (Terry, 2026-12-24, decisions 271 and 272), and the World Bank's debt statistics with it, slow to answer."""
    _left_alone("China's Ministry of Finance", {"mofcn_data", "qpsd_data", "mofcn_get", "qpsd_get", "MOFCN_SESSION", "QPSD_SESSION", "MOFCN_CURVE_URL", "MOFCN_RELEASES_URL",
                                                "MOFCN_BUDGET_URL", "QPSD_URL"}, {"bake.py", "config.py", "http.py", "listed_sources.py", "mofcn_data.py", "qpsd_data.py"},
                ("mof.gov.cn", "chinabond.com.cn", "worldbank.org"), "cn", ["--no-gui", "--na:cn", "-s:2000", "--y:3m,6m,1,2,3,5,7,10,30,i5,i10", "--sp:10-2", "--policy:target,market",
                                                                          "--inflation", "--debt", "--agg:gross,imf", "--gdp", "--interest", "--pay", "-p"], "--debt:fm",
                ("mofcn", "qpsd"), "China's Ministry of Finance is not asked|no drawing asks the World Bank",
                ("2-Year yield", "10-Year yield", "Chinese official debt", "interest on local governments' special debt", "debt (level f)", "debt (level m)", "interest (level m)"))


def check_oecd_left_alone() -> None:
    """The OECD is asked by the bake alone: its government accounts (batch 58.1), as every government's revenue is, and its share prices (batch 57); and so is every source of the listed companies' value (25.1)."""
    _left_alone("the sources of the listed companies' value", {"listed_sources", "OECD_BALANCE_SHEET_URLS", "WORLD_BANK_INDICATOR_URL"}, {"bake.py", "config.py", "listed_sources.py"},
                ("sdmx.oecd.org", "worldbank.org"), "ch", ["--no-gui", "--na:ch", "-s:1995", "--yields:10y", "--debt", "--gdp", "--interest", "--listed", "-r"], "--debt:fm",
                ("listed",), "it is not in the program's history, and no drawing asks a source for it", ("Switzerland's listed companies",))
    _left_alone("the OECD's government accounts", {"revenue_sources", "oecd_get", "OECD_SESSION", "OECD_REVENUE_URL"}, {"bake.py", "config.py", "equities.py", "http.py", "listed_sources.py", "revenue_sources.py"},
                ("sdmx.oecd.org",), "jp", ["--no-gui", "--na:jp", "-s:1995", "--yields:10y", "--debt", "--interest", "--own"], "--debt:fm",
                ("revenue",), "no revenue of the government that owes it is published", ("Japanese", "Central Japanese Public Debt", "Local Japanese Public Debt"))
    # The share prices: read by a module that draws (``equities``), whose one function that asks is called by the bake alone.
    naming = {path.name for path in (ROOT / "ratesplot").glob("*.py") if "shares_download" in path.read_text(encoding="utf-8")}
    check("the OECD's share prices: asked for by the bake alone", naming == {"bake.py", "equities.py"}, sorted(naming))
    tried: list[str] = []

    def refuse(url: str, began: object = None) -> None:
        tried.append(url)
        raise ConnectionError("no network in this check")

    kept, printed = (http.log_download, baked.DATA_FOLDER), io.StringIO()
    asked, labels = {}, {}
    try:
        http.log_download = refuse
        with tempfile.TemporaryDirectory(prefix="ratesplot_check_requests_shares_") as temporary:
            without = Path(temporary) / "data"
            shutil.copytree(kept[1], without, ignore=shutil.ignore_patterns("FRA.csv", "EA20.csv"))
            for name, folder in (("as baked", kept[1]), ("without two files", without)):
                baked.DATA_FOLDER = folder
                baked.forget_read_files()
                drawn = plotting.resolve_start(cli.parse_args(["--no-gui", "--na:us,fr", "--eq:ca,fr,ea", "-s:1960", "--fx:real"]))
                with contextlib.redirect_stdout(printed), http.drawing_downloads():
                    labels[name] = [curve.label for key in ("eqca", "eqfr", "eqea") for curve in plotting.prepare_shares(plotting.chart_config(drawn, key), key=key)[1].attrs[plotting.EXTRA_CURVES_ATTR]]
                asked[name], tried[:] = list(tried), []
    finally:
        http.log_download, baked.DATA_FOLDER = kept
        baked.forget_read_files()
    check("three indexes' charts, their figures there and not: the exchange rates asked for, the OECD never", all(asked.values()) and not any("oecd" in url.lower() for urls in asked.values() for url in urls),
          {name: sorted(set(urls)) for name, urls in asked.items()})
    check("... an index without its figures left out, with a warning, the others drawn", {label.split(" shares")[0] for label in labels["as baked"]} == {"Canadian", "French", "Euro area"}
          and {label.split(" shares")[0] for label in labels["without two files"]} == {"Canadian"}
          and all(f"the share prices of {whose} are not in the program's history" in printed.getvalue() for whose in ("France", "the euro area")), labels)


def check_sec_left_alone() -> None:
    """The U.S. Securities and Exchange Commission's filings are asked for by the bake alone (14.0): two companies' charts, the comparison and a company as a master ask it nothing, their figures there or not."""
    names = ("import companies_abroad", "companies_abroad import", "import companies_sources", "companies_sources import", "sec_get", "sec_get_start", "SEC_SESSION")
    modules = {"bake.py", "companies_abroad.py", "companies_sources.py", "config.py", "http.py"}
    pattern = re.compile(r"\b(?:" + "|".join(names) + r")\b")
    naming = {path.name for path in (ROOT / "ratesplot").glob("*.py")
              if any(pattern.search(line.split("#", 1)[0]) for line in re.sub(r'""".*?"""', "", path.read_text(encoding="utf-8"), flags=re.S).splitlines())}
    check("the SEC: asked for by the bake alone", naming == modules, sorted(naming))
    tried: list[str] = []

    def refuse(url: str, began: object = None) -> None:
        tried.append(url)
        raise ConnectionError("no network in this check")

    kept, printed = (http.log_download, baked.DATA_FOLDER), io.StringIO()
    asked, labels = {}, {}
    try:
        http.log_download = refuse
        with tempfile.TemporaryDirectory(prefix="ratesplot_check_requests_companies_") as temporary:
            without = Path(temporary) / "data"
            shutil.copytree(kept[1], without, ignore=shutil.ignore_patterns("TSLA.csv"))
            for name, folder in (("as baked", kept[1]), ("without one file", without)):
                baked.DATA_FOLDER = folder
                baked.forget_read_files()
                drawn = plotting.resolve_start(cli.parse_args(["--no-gui", "--na:us,ca", "--compan:nvda,tsla", "-s:1995", "--fx:real"]))
                with contextlib.redirect_stdout(printed), http.drawing_downloads():
                    labels[name] = [curve.label for key in ("nvda", "tsla") for curve in plotting.prepare_company(plotting.chart_config(drawn, key), key=key)[1].attrs[plotting.EXTRA_CURVES_ATTR]]
                asked[name], tried[:] = list(tried), []
    finally:
        http.log_download, baked.DATA_FOLDER = kept
        baked.forget_read_files()
    check("two companies' charts, their figures there and not: the exchange rates asked for, the SEC never", all(asked.values()) and not any("sec.gov" in url.lower() for urls in asked.values() for url in urls),
          {name: sorted(set(urls)) for name, urls in asked.items()})
    check("... a company without its figures left out, with a warning, the other drawn", {label.split(" market")[0] for label in labels["as baked"]} == {"Nvidia", "Tesla"} and {label.split(" market")[0] for label in labels["without one file"]} == {"Nvidia"}
          and "Tesla's market value is not in the program's history" in printed.getvalue(), labels)


def check_snb_left_alone() -> None:
    """The Swiss National Bank's portal and feed are asked by the bake alone (batch 14.3), its help asking that its data not be polled."""
    _left_alone("the Swiss National Bank", {"snb_get", "SNB_SESSION", "SNB_CUBE_URL", "SNB_RATES_FEED_URL", "cube_download", "feed_download", "edition_out"}, {"config.py", "http.py", "snb_data.py"},
                ("snb.ch",), "ch", ["--no-gui", "--na:ch", "-s:1980", "--y:1,2,3,5,7,10,20,30,i5,i10", "--sp:10-2", "--policy:target,market", "--mo:var,2f,3f,5f,10f", "--inflation",
                                    "--debt", "--gdp", "--interest", "--pay", "-p"], "--debt:fpm",
                ("snb",), "the Swiss National Bank is not asked", ("1-Year yield", "10-Year yield", "30-Year yield", "policy rate", "10-Year Mortgage", "Variable-Rate Mortgage", "balance of payments is unavailable"))


def check_switzerland_together() -> None:
    """Batch 14.3: Switzerland's whole chart asks FRED its debt and population, Eurostat its GDP and interest, the IMF its prices; the Swiss National Bank, the BIS, the OECD's 10-year before 1988 and the IMF's older GDP, read from their bakes, nothing; its levels the IMF one request."""
    def asked_for(*line: str) -> tuple[list[str], list[str], set[str], list[str]]:
        asked: list[tuple] = []
        kept = http._cached
        try:
            held: dict[tuple, object] = {}
            http._cached = lambda key, download: held[key] if key in held else held.setdefault(key, (asked.append(key), synthetic_sources.synth(key))[1])
            with contextlib.redirect_stdout(io.StringIO()):
                plotting.prepare_ch(plotting.chart_config(plotting.resolve_start(cli.parse_args(["--no-gui", "--na:ch", "-s:1980", "--e:2026-09-01", *line])), "ch"))
        finally:
            http._cached = kept
        return (sorted(re.search(r"/data/IMF\.\w+,(\w+)/", key[1])[1] for key in asked if "api.imf.org" in str(key[1])), sorted(str(key[1]).rsplit("/", 1)[1] for key in asked if "ec.europa.eu" in str(key[1])),
                {key[1] for key in asked if key[0] == "fred"}, sorted({str(key[1]).split("/")[2] for key in asked if key[0] != "fred"} - {"raw.githubusercontent.com"}))

    imf, eurostat, of_fred, hosts = asked_for("--y:1,2,3,5,7,10,20,30,i5,i10", "--sp", "--policy:target,market", "--mo:var,2f,3f,5f,10f", "--inflation", "--cpi", "--debt", "--gdp", "--interest", "--pay", "-p")
    check("Switzerland's whole chart: the IMF its prices alone, Eurostat its GDP and interest, FRED its debt and population, no other host asked",
          imf == ["CPI"] and eurostat == ["gov_10q_ggnfa", "namq_10_gdp"] and of_fred == {"QCHGANXDCA", "POPTOTCHA647NWDB"} and hosts == ["api.imf.org", "ec.europa.eu"], (imf, eurostat, sorted(of_fred), hosts))
    imf, eurostat, of_fred, hosts = asked_for("--no-yield", "--d:fpm", "--interest", "--gdp")
    check("... its three levels: the debts one request of the IMF's, the interest one of Eurostat's", imf == ["GFS_BS"] and eurostat == ["gov_10q_ggnfa", "namq_10_gdp"] and not of_fred, (imf, eurostat, sorted(of_fred)))


def check_riksbank_left_alone() -> None:
    """The Riksbank's two services are asked by the bake alone (batch 14.3): five requests a minute from an address, and the page's address is shared."""
    _left_alone("the Riksbank", {"riksbank_get", "RIKSBANK_SESSION", "RIKSBANK_RATES_URL", "RIKSBANK_SWESTR_URL", "riksbank_download"}, {"config.py", "http.py", "se_data.py"},
                ("riksbank.se",), "se", ["--no-gui", "--na:se", "-s:1980", "--y:1m,3m,6m,2,5,7,10,t10,i5,i10", "--sp:10-2", "--policy:target,market", "--mo:var,1-5,5-10", "--inflation",
                                         "--debt", "--gdp", "--interest", "--pay", "-p"], "--debt:fm",
                ("riksbank",), "the Riksbank is not asked", ("1-Month yield", "2-Year yield", "10-Year yield", "policy rate", "SWESTR"))


@contextlib.contextmanager
def _newer_mortgage_month(possible: bool) -> Iterator[None]:
    """The ECB may have published a month of the mortgage rates newer than the bake's last (``possible``), or can't have (``de_data._newer_month_possible``), whatever the day.

    By the calendar, a drawing asks from 28 days after a month's end until the bake has the month: 2026-12-28 was such a day, and two checks, which expected no request, failed.
    """
    kept = de_data._newer_month_possible
    de_data._newer_month_possible = lambda last, today=None: possible
    try:
        yield
    finally:
        de_data._newer_month_possible = kept


def check_sweden_together() -> None:
    """Batch 14.3: Sweden's whole chart asks Eurostat its debt, GDP, interest, population, prices and balance of payments, and, on a day the ECB can have no newer month, its mortgage rates, with the Riksbank, the IMF's older GDP and the stopped price index, are read from their bakes; its levels Eurostat's quarters, no yearly account."""
    def asked_for(*line: str) -> tuple[list[str], list[str], list[str]]:
        asked: list[tuple] = []
        kept = http._cached
        try:
            held: dict[tuple, object] = {}
            http._cached = lambda key, download: held[key] if key in held else held.setdefault(key, (asked.append(key), synthetic_sources.synth(key))[1])
            with _newer_mortgage_month(False), contextlib.redirect_stdout(io.StringIO()):
                plotting.prepare_se(plotting.chart_config(plotting.resolve_start(cli.parse_args(["--no-gui", "--na:se", "-s:1980", "--e:2026-09-01", *line])), "se"))
        finally:
            http._cached = kept
        return (sorted(str(key[1]).rsplit("/", 1)[1] for key in asked if "ec.europa.eu" in str(key[1])), sorted(str(key[1]).split("/data/")[1].split("/")[0] for key in asked if "ecb.europa.eu" in str(key[1])),
                sorted({str(key[1]).split("/")[2] if key[0] != "fred" else f"FRED {key[1]}" for key in asked} - {"raw.githubusercontent.com", "ec.europa.eu", "data-api.ecb.europa.eu"}))

    eurostat, of_ecb, others = asked_for("--y:1m,3m,6m,2,5,7,10,t10,i5,i10", "--sp", "--policy:target,market", "--mo:var,1-5,5-10", "--inflation", "--cpi", "--debt", "--gdp", "--interest", "--pay", "-p")
    check("Sweden's whole chart: Eurostat each dataset once and no months of its balance of payments, no other host",
          eurostat == ["bop_c6_q", "gov_10q_ggdebt", "gov_10q_ggnfa", "namq_10_gdp", "namq_10_pe", "prc_hicp_minr"] and not of_ecb and not others, (eurostat, of_ecb, others))
    eurostat, of_ecb, others = asked_for("--no-yield", "--d:fm", "--interest")
    check("... its two levels: their debts and their interest by Eurostat's quarters, a request each", eurostat == ["gov_10q_ggdebt", "gov_10q_ggnfa"] and not of_ecb and not others, (eurostat, of_ecb, others))


def check_south_africa_together() -> None:
    """Batch 14.3: South Africa's whole chart asks the IMF once a dataflow, its three rates in one request, the BIS once a series, and the World Bank and its National Treasury nothing; its older GDP and the rand's monthly averages, read from their bakes, nothing of FRED."""
    asked: list[tuple] = []
    kept = http._cached
    line = ["--no-gui", "--na:za", "-s:1957", "--y:3m,10,t10,i10", "--sp", "--policy:target,market", "--mo", "--inflation", "--cpi", "--debt", "--agg:gross,general", "--gdp", "--interest",
            "--pay", "-p", "--e:2026-09-01"]
    try:
        # Kept within the drawing as a real one's are (``http.drawing_downloads``), each request once.
        held: dict[tuple, object] = {}
        http._cached = lambda key, download: held[key] if key in held else held.setdefault(key, (asked.append(key), synthetic_sources.synth(key))[1])
        with contextlib.redirect_stdout(io.StringIO()):
            plotting.prepare_za(plotting.chart_config(plotting.resolve_start(cli.parse_args(line)), "za"))
    finally:
        http._cached = kept
    of_imf = sorted(re.search(r"/data/IMF\.STA,(\w+)/", key[1])[1] for key in asked if "api.imf.org" in str(key[1]))
    check("South Africa's whole chart: the IMF asked once a dataflow", of_imf == ["BOP", "GFS_SOO", "MFS_IR", "QGFS", "QNEA"], of_imf)
    rates_asked = [key[1] for key in asked if "MFS_IR" in str(key[1])]
    check("... its bill, money market and prime rates in one request", len(rates_asked) == 1 and all(code in rates_asked[0] for code in ("GSTBILY", "MMRT", "MFS162")), rates_asked)
    of_bis = sorted(key[1].split("/data/")[1].split("/all")[0] for key in asked if "stats.bis.org" in str(key[1]))
    check("... the BIS once a series, the World Bank and its National Treasury nothing", of_bis == ["WS_CBPOL/D.ZA", "WS_LONG_CPI/M.ZA.628"]
          and not any(host in str(key) for key in asked for host in ("worldbank", "treasury.gov.za")), of_bis)
    of_fred = {key[1] for key in asked if key[0] == "fred"}
    check("... of FRED only what still comes out", of_fred == {"IRLTLT01ZAM156N", "QZAGANXDCA", "POPTOTZAA647NWDB", "DEXSFUS"}, sorted(of_fred))


def check_statice_left_alone() -> None:
    """Statistics Iceland's tables are asked by the bake alone (batch 14.3): it answers 429 to requests close together."""
    _left_alone("Statistics Iceland", {"statice_post", "STATICE_SESSION", "STATICE_TABLE_URL", "statice_download"}, {"config.py", "http.py", "is_data.py"},
                ("hagstofa.is", "statice.is"), "is", ["--no-gui", "--na:is", "-s:1980", "--y:5,r10,t5,i5", "--policy:target,market", "--inflation", "--cpi", "--debt", "--gdp", "--interest", "--pay", "-p"], "--debt:fm",
                ("statice",), "Statistics Iceland is not asked", ("Statistics Iceland's debt", "debt (level f)", "debt (level m)"))


def check_european_union_together() -> None:
    """Batch 14.3: the European Union's whole chart asks Eurostat each of its datasets once, in euros, and the ECB the euro area's policy rate and €STR; the ECB's year ends and the series it stopped, read from their bake, nothing; its levels their debt and yearly interest."""
    def asked_for(*line: str) -> tuple[list[str], list[str], list[str]]:
        asked: list[tuple] = []
        kept = http._cached
        try:
            held: dict[tuple, object] = {}
            http._cached = lambda key, download: held[key] if key in held else held.setdefault(key, (asked.append(key), synthetic_sources.synth(key))[1])
            with contextlib.redirect_stdout(io.StringIO()):
                plotting.prepare_eu(plotting.chart_config(plotting.resolve_start(cli.parse_args(["--no-gui", "--na:eu", "-s:1990", "--e:2026-09-01", *line])), "eu"))
        finally:
            http._cached = kept
        of_eurostat = [key for key in asked if "ec.europa.eu" in str(key[1])]
        return (sorted(str(key[1]).rsplit("/", 1)[1] for key in of_eurostat), [str(key) for key in of_eurostat if "NAC" in str(key)], [str(key[1]) for key in asked if key not in of_eurostat])

    eurostat, national, others = asked_for("--y:10,t10,i10", "--policy:target,market", "--mortgages", "--inflation", "--cpi", "--debt", "--gdp", "--interest", "--pay", "-p")
    check("the European Union's whole chart: Eurostat its eight datasets once each, none in national currency",
          eurostat == ["bop_eu6_q", "gov_10a_main", "gov_10q_ggdebt", "gov_10q_ggnfa", "irt_lt_mcby_m", "namq_10_gdp", "namq_10_pe", "prc_hicp_minr"] and not national, (eurostat, national))
    check("... the ECB its main refinancing rate and €STR, once each, and no other host",
          sorted(url.split("/service/data/")[-1] for url in others) == ["EST/B.EU000A2X2A25.WT", "FM/B.U2.EUR.4F.KR.MRR_FR.LEV"], others)
    eurostat, _national, others = asked_for("--no-yield", "--d:fpm", "--interest")
    check("... its three levels: their debt and their yearly interest, a request each", eurostat == ["gov_10a_main", "gov_10q_ggdebt"] and not others, (eurostat, others))


def check_central_europe_left_alone() -> None:
    """Poland's, Czechia's, Hungary's and Romania's own offices are asked by the bake alone (batch 14.3), a file each: no drawing asks one, whatever is missing."""
    names = {"ce_get", "CE_SESSION", "NBP_POLONIA_URL", "CNB_CZEONIA_URL", "AKK_BENCHMARK_URL", "MNB_HUFONIA_URL", "MNB_MONTH_ENDS_URL", "BNR_TABLE_URL",
             "polonia_download", "czeonia_download", "benchmark_download", "hufonia_download", "month_ends_download", "bnr_download"}
    hosts, folders = ("nbp.pl", "cnb.cz", "akk.hu", "mnb.hu", "bnr.ro"), ("nbp", "cnb", "akk", "mnb", "bnr")
    for nation, whose, yields, missing in (
        ("pl", "Narodowy Bank Polski", "10,t10,i10", ("overnight rate",)), ("cz", "the Czech National Bank", "10,t10,i10", ("overnight rate",)),
        ("hu", "Hungary's two offices", "3m,6m,1,3,5,10,20,t10,i10", ("3-Month yield", "10-Year yield", "20-Year yield", "overnight rate")),
        ("ro", "the National Bank of Romania", "6m,1,3,5,10,t10,i10", ("6-Month yield", "10-Year yield", "overnight rate")),
    ):
        _left_alone(whose, names, {"config.py", "http.py", "ce_data.py"}, hosts, nation,
                    ["--no-gui", f"--na:{nation}", "-s:1980", f"--y:{yields}", "--sp", "--policy:target,market", "--mo:var,1-5", "--inflation", "--debt", "--gdp", "--interest", "--pay", "-p"], "--debt:fm",
                    folders, "is not asked", missing)


def check_central_europe_together() -> None:
    """Batch 14.3: Poland's, Czechia's, Hungary's and Romania's whole charts ask Eurostat each of its datasets once, in the nation's own money, and the BIS the policy rate, no other host; what stands before Eurostat's figures, read from its bake, nothing; the four's exchange rates the ECB, once; its mortgage rates only on a day it may have a newer month, once for them all."""
    def asked_for(keys: str, *line: str, newer_month: bool = False) -> tuple[list[str], list[str]]:
        asked: list[tuple] = []
        kept = http._cached
        try:
            held: dict[tuple, object] = {}
            http._cached = lambda key, download: held[key] if key in held else held.setdefault(key, (asked.append(key), synthetic_sources.synth(key))[1])
            with _newer_mortgage_month(newer_month), contextlib.redirect_stdout(io.StringIO()):
                config = plotting.resolve_start(cli.parse_args(["--no-gui", f"--na:{keys}", "--e:2026-09-01", *line]))
                for key in keys.split(","):
                    getattr(plotting, f"prepare_{key}")(plotting.chart_config(config, key))
        finally:
            http._cached = kept
        return (sorted(str(key[1]).rsplit("/", 1)[1] for key in asked if "ec.europa.eu" in str(key[1])),
                sorted(str(key[1]).split("://")[1] if key[0] != "fred" else f"FRED {key[1]}" for key in asked if "ec.europa.eu" not in str(key[1])))

    levels = {"ro": ["gov_10q_ggdebt", "gov_10q_ggnfa"]}
    for key, yields, own in (("pl", "10,t10,i10", ["irt_lt_mcby_m"]), ("cz", "10,t10,i10", ["irt_lt_mcby_m"]), ("hu", "3m,6m,1,3,5,10,20,t5,t10,t20,i5,i10,i20", []), ("ro", "6m,1,3,5,10,t5,t10,i5,i10", [])):
        eurostat, others = asked_for(key, "-s:1969", f"--y:{yields}", "--sp", "--policy:target,market", "--mo:var,1-5,5-10,over10", "--inflation", "--cpi", "--debt", "--gdp", "--interest", "--pay", "-p")
        check(f"{key}: the whole chart: Eurostat {7 + len(own) + (key != 'ro')} datasets, once each", eurostat == sorted(["bop_c6_m", "bop_c6_q", "gov_10q_ggdebt", "gov_10q_ggnfa", "namq_10_gdp", "namq_10_pe", "prc_hicp_minr", *own, *(["gov_10a_main"] if key != "ro" else [])]), eurostat)
        check("... the BIS its policy rate, and no other host", others == [f"stats.bis.org/api/v1/data/WS_CBPOL/D.{key.upper()}/all"], others)
        eurostat, others = asked_for(key, "-s:1990", "--no-yield", "--d:fm", "--interest")
        check("... its two levels: their debts, and their interest by the " + ("quarter" if key == "ro" else "year") + ", a request each", eurostat == levels.get(key, ["gov_10a_main", "gov_10q_ggdebt"]) and not others, (eurostat, others))
    eurostat, others = asked_for("pl,cz,hu,ro", "-s:1990", "--fx")
    check("the four's exchange rates: one request to the ECB, FRED asked the dollar's against none of theirs", not eurostat and sum("data-api.ecb.europa.eu" in url for url in others) == 1 and not [url for url in others if "ecb" not in url], (eurostat, others))
    _eurostat, others = asked_for("pl,cz,hu,ro", "-s:1990", "--no-yield", "--mo:var,1-5,5-10,over10", newer_month=True)
    check("... their mortgage rates, on a day the ECB may have a newer month: one request to it for them all, and no other host", len(others) == 1 and others[0].startswith("data-api.ecb.europa.eu/service/data/MIR/"), others)


def check_named_in_the_log() -> None:
    """14.3: a source to be named wherever its figures are drawn, named in a drawing's log once, after the passes that make its downloads or find its dates in silence (``http.silent_pass``): with a start given and with the automatic one, one nation and several."""
    banks = {"se": "are from Sveriges Riksbank.", "ch": "are from the Swiss National Bank", "pl": "Poland's overnight rate is from Narodowy Bank Polski", "cz": "Czechia's overnight rate is from the Czech National Bank",
             "hu": "Hungary's bond yields are from the Government Debt Management Agency", "ro": "of the fixing of the National Bank of Romania and LSEG"}
    kept = http._cached, http._download_cache
    try:
        held: dict[tuple, object] = {}
        http._cached = lambda key, download: held[key] if key in held else held.setdefault(key, synthetic_sources.synth(key))
        http.enable_download_cache()  # as in the window and on the page: the passes are made with it
        for keys in (("se",), ("hu",), ("us", "se", "ch"), ("pl", "cz", "hu", "ro")):
            for start in ("-s:2006", "--start:auto"):
                said = io.StringIO()
                with contextlib.redirect_stdout(said), http.drawing_downloads():
                    config = plotting.resolve_start(cli.parse_args(["--no-gui", f"--na:{','.join(keys)}", "--yield", "--policy:target,market", "--e:2026-09-01", start]))
                    for key in keys:
                        getattr(plotting, f"prepare_{key}")(plotting.chart_config(config, key))
                counts = {key: said.getvalue().count(banks[key]) for key in keys if key in banks}
                check(f"{', '.join(keys)}, {'the automatic start' if start == '--start:auto' else 'a start given'}: each one's bank named in the log, once", set(counts.values()) == {1}, counts)
    finally:
        http._cached, http._download_cache = kept


def check_iceland_together() -> None:
    """Batch 14.3: Iceland's whole chart asks Eurostat its GDP, interest and balance of payments, the IMF its real yield alone, the BIS its two series, FRED its overnight rate and population; its stopped 5-year, the years before Eurostat's and Statistics Iceland's debt, read from their bakes, nothing; its levels Eurostat's interest alone."""
    def asked_for(*line: str) -> tuple[list[str], list[str], list[str], set[str], list[str]]:
        asked: list[tuple] = []
        kept = http._cached
        try:
            held: dict[tuple, object] = {}
            http._cached = lambda key, download: held[key] if key in held else held.setdefault(key, (asked.append(key), synthetic_sources.synth(key))[1])
            with contextlib.redirect_stdout(io.StringIO()):
                plotting.prepare_is(plotting.chart_config(plotting.resolve_start(cli.parse_args(["--no-gui", "--na:is", "-s:1970", "--e:2026-09-01", *line])), "is"))
        finally:
            http._cached = kept
        of = lambda host: [str(key[1]) for key in asked if host in str(key[1])]  # noqa: E731
        return (sorted(url.rsplit("/", 1)[1] for url in of("ec.europa.eu")), of("api.imf.org"), sorted(url.split("/data/")[1].split("/all")[0] for url in of("stats.bis.org")), {str(key[1]) for key in asked if key[0] == "fred"},
                [str(key[1]) for key in asked if key[0] != "fred" and not any(host in str(key[1]) for host in ("ec.europa.eu", "api.imf.org", "stats.bis.org", "raw.githubusercontent.com"))])

    eurostat, of_imf, of_bis, of_fred, others = asked_for("--y:5,r10,t5,i5", "--policy:target,market", "--inflation", "--cpi", "--debt", "--gdp", "--interest", "--pay", "-p")
    check("Iceland's whole chart: Eurostat its three datasets once, the IMF its real yield alone", eurostat == ["bop_c6_q", "gov_10q_ggnfa", "namq_10_gdp"] and len(of_imf) == 1 and "MFS_IR/ISL.S13BOND_RT_PT_A_PT.M" in of_imf[0], (eurostat, of_imf))
    check("... the BIS its policy rate and its prices, of FRED its overnight rate and population, and no other host", of_bis == ["WS_CBPOL/D.IS", "WS_LONG_CPI/M.IS.628"] and of_fred == {"IRSTCI01ISM156N", "POPTOTISA647NWDB"} and not others,
          (of_bis, sorted(of_fred), others))
    eurostat, of_imf, of_bis, of_fred, others = asked_for("--no-yield", "--d:fm", "--interest")
    check("... its two levels: their interest, one request", eurostat == ["gov_10q_ggnfa"] and not (of_imf or of_bis or of_fred or others), (eurostat, of_imf, of_bis, sorted(of_fred), others))


def check_new_zealand_together() -> None:
    """Batch 14.3: New Zealand's whole chart asks the IMF once a dataflow, its two rates in one request and its interest by sector in one, the BIS once, FRED its four; GDP's years before 1988, read from their bake, nothing; its levels the IMF's two dataflows; and nothing of a New Zealand host."""
    def asked_for(*line: str) -> tuple[list[str], list[str], set[str], list[str]]:
        asked: list[tuple] = []
        kept = http._cached
        try:
            held: dict[tuple, object] = {}
            http._cached = lambda key, download: held[key] if key in held else held.setdefault(key, (asked.append(key), synthetic_sources.synth(key))[1])
            with contextlib.redirect_stdout(io.StringIO()):
                plotting.prepare_nz(plotting.chart_config(plotting.resolve_start(cli.parse_args(["--no-gui", "--na:nz", "-s:1970", "--e:2026-09-01", *line])), "nz"))
        finally:
            http._cached = kept
        return (sorted(re.search(r"/data/IMF\.\w+,(\w+)/", str(key[1]))[1] for key in asked if "api.imf.org" in str(key[1])), sorted(str(key[1]).split("/data/")[1].split("/all")[0] for key in asked if "stats.bis.org" in str(key[1])),
                {str(key[1]) for key in asked if key[0] == "fred"}, [str(key[1]) for key in asked if key[0] != "fred" and not any(host in str(key[1]) for host in ("api.imf.org", "stats.bis.org", "raw.githubusercontent.com"))])

    of_imf, of_bis, of_fred, others = asked_for("--y:3m,10,t10,i10", "--sp", "--policy:target,market", "--inflation", "--cpi", "--debt", "--gdp", "--interest", "--pay", "-p")
    check("New Zealand's whole chart: the IMF asked once a dataflow", of_imf == ["BOP", "CPI", "GFS_SOO", "MFS_IR", "QNEA"], of_imf)
    check("... the BIS once, of FRED its yield, debt, population and dollar, and no other host", of_bis == ["WS_CBPOL/D.NZ"] and of_fred == {"IRLTLT01NZM156N", "QNZGANXDCA", "POPTOTNZA647NWDB", "DEXUSNZ"} and not others, (of_bis, sorted(of_fred), others))
    of_imf, of_bis, of_fred, others = asked_for("--no-yield", "--d:fm", "--interest")
    check("... its two levels: their debts and their interest, a request each", of_imf == ["GFS_BS", "GFS_SOO"] and not of_bis and not others, (of_imf, of_bis, others))


def check_tesouro_left_alone() -> None:
    """Brazil's Treasury is asked by the bake alone (10.26), slow to answer on some days."""
    _left_alone("Brazil's Treasury", {"TESOURO_RATES_URL", "rates_download"}, {"config.py", "tesouro_data.py"},
                ("tesourotransparente.gov.br",), "br", ["--no-gui", "--na:br", "-s:1995", "--y:1,2,5,10,r5,r10,r20,r30,i5,i10", "--sp", "--policy:target,market", "--mortgages",
                                                        "--inflation", "--debt", "--agg:gross,bcb", "--gdp", "--interest", "--pay", "-p"], "--debt:fp",
                ("tesouro",), "Brazil's Treasury is not asked", ("1-Year yield", "2-Year yield", "5-Year yield", "10-Year yield", "5-Year Real yield", "30-Year Real yield"))


def check_brazil_together() -> None:
    """Batch 14.3: Brazil's whole chart asks its central bank one request a series, the IMF one a dataflow; its Treasury (10.26) and GDP's first months, read from their bakes, nothing; its levels the IMF's four."""
    def asked_for(*line: str) -> tuple[list[str], list[str], list[str], set[str], list[str]]:
        asked: list[tuple] = []
        kept = http._cached
        try:
            # Kept within the drawing as a real one's are (``http.drawing_downloads``), each request once.
            held: dict[tuple, object] = {}
            http._cached = lambda key, download: held[key] if key in held else held.setdefault(key, (asked.append(key), synthetic_sources.synth(key))[1])
            with contextlib.redirect_stdout(io.StringIO()):
                plotting.prepare_br(plotting.chart_config(plotting.resolve_start(cli.parse_args(["--no-gui", "--na:br", "-s:1995", "--e:2026-09-01", *line])), "br"))
        finally:
            http._cached = kept
        of_bank = sorted(str(key[1]).split("sgs.")[1].split("/")[0] for key in asked if "api.bcb.gov.br" in str(key[1]))
        return ([key[0] for key in asked if "tesourotransparente" in str(key[1])], of_bank, sorted(re.search(r"/data/IMF\.STA,(\w+)/", key[1])[1] for key in asked if "api.imf.org" in str(key[1])),
                {key[1] for key in asked if key[0] == "fred"}, sorted({str(key[1]).split("/")[2] for key in asked if key[0] != "fred"}))

    treasury, bank, imf, of_fred, hosts = asked_for("--y:1,2,5,10,r5,r10,r20,r30,i5,i10", "--sp", "--policy:target,market", "--mo", "--inflation", "--cpi", "--debt", "--agg:gross,bcb", "--gdp",
                                                    "--interest", "--pay", "-p")
    check("Brazil's whole chart, its eight yields too: its Treasury asked nothing", not treasury, treasury)
    check("... its central bank once a series, GDP's first months not at all", bank == ["1178", "13761", "20774", "432"], bank)
    check("... the IMF once a dataflow", imf == ["BOP", "CPI", "QGFS", "QNEA"], imf)
    check("... of FRED the debt, the real and the population, and no other host asked", of_fred == {"QBRGANXDCA", "DEXBZUS", "POPTOTBRA647NWDB"}
          and hosts == ["api.bcb.gov.br", "api.imf.org"], (sorted(of_fred), hosts))
    treasury, bank, imf, of_fred, hosts = asked_for("--no-yield", "--d:fp", "--interest", "--gdp")
    check("... its levels: GDP, the debts, the interest by quarters and by months, a request each, and nothing of its own hosts", imf == ["QGFS", "QGFS", "QGFS", "QNEA"] and not treasury and not bank, (imf, hosts))


def check_spans() -> None:
    """54.22: a download answers in place of its request for its source's span, read from the address where that names the frequency; decision 235: through a Refresh too."""
    minutes = 60.0
    kept = http._copies_folder, http._download_cache, http._reused_not_before
    http._copies_folder = temp_folders.make("check_requests_copies")
    asked: list[tuple] = []

    def answered(key: tuple) -> str:
        """What answers ``key``: "asked" (its source) or "kept"."""
        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
            return http._cached(key, lambda: asked.append(key) or "asked")

    def on_disk(key: tuple, age: float) -> None:
        when = time.time() - age
        path = http._copy_path(key)
        path.write_bytes(pickle.dumps((key, when, "kept")))
        os.utime(path, (when, when))

    def in_process(key: tuple, age: float) -> None:
        http._download_cache[key] = (time.monotonic() - age, time.time() - age, "kept")

    try:
        for what, (key, slow, six_hours) in _asked_keys().items():
            http._download_cache, http._reused_not_before = None, 0.0
            found = []
            for age in (59 * minutes, 61 * minutes, 361 * minutes):
                on_disk(key, age)
                found.append(answered(key))
            check(f"{what}: its copy {'an hour' if not six_hours else 'six hours'} in place of its request",
                  found == ["kept", "kept" if six_hours else "asked", "asked"], found)
            # Refresh, the copies on disk: a source that publishes monthly or slower keeps them for their span.
            found = []
            for age in (5 * minutes, 61 * minutes, 361 * minutes):
                on_disk(key, age)
                http.forget_downloads_older_than(http.REUSE_SECONDS)
                found.append(answered(key))
            check(f"... through a Refresh {'too' if slow else 'none'}", found == ["kept" if slow else "asked"] * 2 + ["asked"], found)
            # ... and what this process keeps, as the window's has it (no copy on disk to answer instead).
            http._copy_path(key).unlink()
            found = []
            for age in (59 * minutes, 61 * minutes, 361 * minutes):
                http._download_cache = {}
                in_process(key, age)
                http.forget_downloads_older_than(http.REUSE_SECONDS)
                found.append("kept" if key in http._download_cache else "dropped")
            check("... and its download in this process", found == ["kept", "kept" if slow else "dropped", "dropped"], found)
        key = _asked_keys()["Eurostat's GDP"][0]
        http._download_cache = {}
        in_process(key, 61 * minutes)
        http._fresh_keys.add(key)  # as one asked under ``asked_fresh``: a policy rate's
        http.forget_downloads_older_than(http.REUSE_SECONDS)
        check("a request always asked of its source (safeguard 1) dropped at a Refresh, whatever its host", key not in http._download_cache)
        http._fresh_keys.discard(key)
        longer = http._LONGER_REUSE_SECONDS
        http._LONGER_REUSE_SECONDS = 2 * http.REUSE_SECONDS
        try:
            http._download_cache = {}
            in_process(key, 119 * minutes)
            first = http.forget_downloads_older_than(http.REUSE_SECONDS)
            in_process(key, 121 * minutes)
            second = http.forget_downloads_older_than(http.REUSE_SECONDS)
        finally:
            http._LONGER_REUSE_SECONDS = longer
        check("the span read from its setting (decision 235): at two hours, kept at 119 minutes and dropped at 121",
              (first.dropped, first.kept, second.dropped, second.kept) == (0, 1, 1, 0), (first, second))
    finally:
        http._copies_folder, http._download_cache, http._reused_not_before = kept


def main() -> int:
    temp_folders.begin(temp_folders.keep_asked())
    http._download_cache = None
    http._copies_folder = None
    http.HTTP_TIMEOUT_SECONDS = TIMEOUT  # FRED's reader reads it at each request
    machine_key = http.fred_api_key
    http.fred_api_key = lambda: None  # FRED's graph CSV, as these checks were written for (54.20): not this machine's key
    server = Server()
    print(f"[requests] a server on 127.0.0.1:{server.port}; the program's timeout {TIMEOUT} s")
    groups = {
        "retries": lambda: check_retries(server), "hosts": lambda: check_hosts(server, Server()),
        "reused": lambda: check_reused_line(server), "shared": lambda: check_shared(server),
        "webstat": lambda: check_webstat(server), "banxico": lambda: check_banxico(server), "fred_api": lambda: check_fred_api(server),
        "bake": lambda: check_published_bake(server), "newest": lambda: check_newest_bake(server), "treasury": lambda: check_treasury(server),
        "challenged": lambda: check_challenged_apart(server), "spans": check_spans,
        "left": lambda: check_left_behind(server), "held": lambda: check_held(server),
        "alberta": check_alberta_left_alone, "rbi": check_rbi_left_alone, "mofcn": check_mofcn_left_alone, "oecd": check_oecd_left_alone, "sec": check_sec_left_alone, "tesouro": check_tesouro_left_alone, "south_africa": check_south_africa_together,
        "first_bytes": lambda: check_first_bytes(server), "brazil": check_brazil_together, "snb": check_snb_left_alone, "switzerland": check_switzerland_together,
        "riksbank": check_riksbank_left_alone, "sweden": check_sweden_together, "new_zealand": check_new_zealand_together, "statice": check_statice_left_alone, "iceland": check_iceland_together, "european_union": check_european_union_together,
        "central_europe": check_central_europe_left_alone, "central_europe_together": check_central_europe_together, "named": check_named_in_the_log,
    }
    asked_for = next((each.split("=", 1)[1].split(",") for each in sys.argv[1:] if each.startswith("--only=")), list(groups))
    for name in asked_for:
        http.fred_api_key = machine_key if name in ("fred_api", "bake") else lambda: None
        http.ask_failed_again()  # each group's server answers afresh (54.39 (b))
        groups[name]()
    passed = sum(RESULTS)
    temp_folders.end(failed=passed != len(RESULTS))
    print(f"[requests] {passed} of {len(RESULTS)} checks passed")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
