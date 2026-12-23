#!/usr/bin/env python3
"""The harnesses run in parts side by side (9.48): which cases a part draws, and one download cache for them all.

The whole set of harnesses took 80 minutes on 2026-12-22, the regression set's 585 cases drawn one after another. A
harness that draws takes ``--part I/N``: every Nth of its cases from the Ith, so that N runs of it, started together,
draw them all, each once. Its parts may share one cache folder (``regress_charts.install_disk_cache``):

* ``whole_file``: a cached answer written whole, so that a part never reads one half written;
* ``host_asked_alone``: while a part asks a source something, the others wait to ask the same source, then find its
  answer in the folder. So a source gets one request at a time from all the parts together, as from the program
  (``http.host_turn``), each request is made once, and every part draws the same answers.

The synthetic set makes its own answers and its own bake, so each part of it is given a cache folder of its own.
"""

from __future__ import annotations

import contextlib
import os
import re
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from typing import TypeVar

T = TypeVar("T")

_held = threading.local()  # .hosts: the hosts the calling thread is asking (a download that makes another of the same host)
_POLL_SECONDS = 0.05


def _which(part: str) -> tuple[int, int]:
    """``I/N`` as its two numbers; any other text ends the run, saying what to write."""
    found = re.fullmatch(r"([1-9]\d*)/([1-9]\d*)", part)
    if found is None or int(found[1]) > int(found[2]):
        raise SystemExit(f"--part {part}: write I/N, I from 1 to N (3/8)")
    return int(found[1]), int(found[2])


def part_of(cases: Sequence[T], part: str | None) -> list[T]:
    """Part ``I/N`` of ``cases``: every Nth from the Ith, in their order; all of them with None."""
    if part is None:
        return list(cases)
    this, parts = _which(part)
    return list(cases)[this - 1:: parts]


def part_by_time(cases: Sequence[T], part: str | None, seconds: Callable[[T], float]) -> list[T]:
    """Part ``I/N`` of ``cases`` shared so that the parts take about as long, in their order; all of them with None.

    The longest first, each to the part with the least so far (``seconds``, as last measured), so
    each case is in one part, whatever the measurements.
    """
    if part is None:
        return list(cases)
    this, parts = _which(part)
    totals, shares = [0.0] * parts, [set() for _ in range(parts)]
    for index in sorted(range(len(cases)), key=lambda at: -seconds(cases[at])):
        least = totals.index(min(totals))
        totals[least] += seconds(cases[index])
        shares[least].add(index)
    return [case for index, case in enumerate(cases) if index in shares[this - 1]]


def whole_file(path: Path, body: bytes) -> None:
    """Write ``path`` whole, or leave the one another part has just written and has open."""
    temporary = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    temporary.write_bytes(body)
    try:
        os.replace(temporary, path)
    except PermissionError:  # Windows, while another part reads it
        temporary.unlink()
        if not path.exists():
            raise


def _locked(handle) -> bool:
    """Whether the whole-file lock on ``handle`` was free and is now this one's."""
    try:
        if os.name == "nt":
            import msvcrt

            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


@contextlib.contextmanager
def host_asked_alone(folder: Path, host: str) -> Iterator[None]:
    """Hold ``host`` for the calling thread among every process whose cache is ``folder``; the lock ends with the process that holds it."""
    hosts = getattr(_held, "hosts", None)
    if hosts is None:
        hosts = _held.hosts = set()
    if host in hosts:
        yield
        return
    with open(folder / f"{re.sub(r'[^A-Za-z0-9.-]', '_', host) or 'unnamed'}.lock", "a+b") as handle:
        while not _locked(handle):
            time.sleep(_POLL_SECONDS)
        hosts.add(host)
        try:
            yield
        finally:
            hosts.discard(host)
