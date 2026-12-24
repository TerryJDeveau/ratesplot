"""Banco de México's data service, the SIE ("Sistema de Información Económica"; batch 14.3): how its series are asked for and read. Mexico's own readers, over it, are ``mx_data``'s.

JSON, up to 20 series a request by their ids (``config.BANXICO_SERIES_URL``),
whole or from one day to another. A figure is text with a comma for the
thousands, "N/E" where there is none; a day is "23/12/2026", a month or a
quarter its first day (measured 2026-12-24: every series read, one row a
date).

⚑ It answers nothing without a token, each user's own (``http.banxico_token``).
So a series is read in one of two ways (``sie_series``):

* **with a token** (Terry's desktop, the daily job): its bake
  (``ratesplot/data/banxico/``) and its last two months asked for. A chart's
  series are asked together, in one request, two past 20 of them
  (``asked_together``, set around the chart's preparing), all from one day,
  the soonest any of them wants;
* **without one** (the web page, anyone else's copy): nothing is asked of
  Banco de México, and nothing said of it. The bake is drawn, or the newest
  the daily job has made, read from GitHub (``baked.newest_bake``), once it can
  hold a value the program's own files don't.

A refusal or a failure is any source's: the bake alone, with a warning, and
the host left alone for ten minutes (``http``). Every series is baked whole
each day (``bake.bake_banxico_history``), so a revision older than two months
comes with the bake.
"""
from __future__ import annotations

import contextlib
import json
import threading
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence

import pandas as pd

from .baked import newest_bake, recent_start, with_recent_part
from .config import BANXICO_SERIES_URL, DATE_COLUMN, RECENT_PART_UNREVISED
from .http import PUBLISHED_BAKE_OF, asked_fresh, banxico_get, banxico_token, downloads_of

# The baked files, ``ratesplot/data/banxico/CODE.csv``: a series by its id, or a yield worked out (``mx_data``).
SIE_BAKED_SOURCE = "banxico"
# The most series one request may name, by the service's own documentation.
SIE_MOST_A_REQUEST = 20
# A span must name its last day as well: a day after any figure (the UDI's are published some two weeks ahead).
SIE_SPAN_END = "2099-12-31"
_NO_FIGURE = "N/E"
# The message log's names for a chart's request, and for the daily job's copies read in its place.
SIE_TOGETHER = "Banco de México series, asked together"
_PUBLISHED = PUBLISHED_BAKE_OF.format(what="Banco de México's series")


def parse_sie(content: bytes, ids: Sequence[str]) -> dict[str, pd.Series]:
    """Return series ``ids`` of an answer of the service, by id, each figure dated as the service dates it, oldest first; one it has no figure of (none in the span asked for) is empty.

    A series asked for and not in the answer, a figure that is no number, or
    a date given twice raises.
    """
    answered = {series["idSerie"]: series.get("datos", []) for series in json.loads(content)["bmx"].get("series", [])}
    missing = [code for code in ids if code not in answered]
    if missing:
        raise ValueError(f"Banco de México gave no series {', '.join(missing)}")
    found: dict[str, pd.Series] = {}
    for code in ids:
        rows = [(row["fecha"], float(row["dato"].replace(",", ""))) for row in answered[code] if row["dato"].strip() != _NO_FIGURE]
        days = pd.DatetimeIndex(pd.to_datetime([day for day, _value in rows], format="%d/%m/%Y"), name=DATE_COLUMN)
        if days.has_duplicates:
            raise ValueError(f"Banco de México gave a date of {code} twice")
        found[code] = pd.Series([value for _day, value in rows], index=days, dtype=float, name=code).sort_index()
    return found


def sie_download(ids: Sequence[str], start: pd.Timestamp | None = None) -> dict[str, pd.Series]:
    """Ask Banco de México for series ``ids`` in one request (``SIE_MOST_A_REQUEST`` at most), from ``start`` or whole (``parse_sie``)."""
    assert 0 < len(ids) <= SIE_MOST_A_REQUEST, ids
    url = BANXICO_SERIES_URL.format(ids=",".join(ids))
    if start is not None:
        url += f"/{start:%Y-%m-%d}/{SIE_SPAN_END}"
    return parse_sie(banxico_get(url).content, ids)


def in_requests(ids: Iterable[str]) -> list[tuple[str, ...]]:
    """``ids``, each once, in the order given, as the requests they are asked in."""
    each = tuple(dict.fromkeys(ids))
    return [each[first : first + SIE_MOST_A_REQUEST] for first in range(0, len(each), SIE_MOST_A_REQUEST)]


class _Together:
    """A chart's series asked together (``asked_together``): each request made when the first of its series is read, its answer, or its failure, every one's."""

    def __init__(self, ids: Iterable[str], start: pd.Timestamp, *, fresh: bool) -> None:
        self.requests, self.start, self.fresh = in_requests(ids), start, fresh
        self.answers: dict[tuple[str, ...], dict[str, pd.Series] | Exception] = {}

    def holds(self, ids: Iterable[str]) -> bool:
        return set(ids) <= {code for request in self.requests for code in request}

    def read(self, ids: Sequence[str]) -> dict[str, pd.Series]:
        """Series ``ids`` of the answers; raises the failure of the request that holds one."""
        found: dict[str, pd.Series] = {}
        for request in self.requests:
            wanted = [code for code in ids if code in request]
            if not wanted:
                continue
            if request not in self.answers:
                try:
                    with downloads_of(SIE_TOGETHER), asked_fresh() if self.fresh else contextlib.nullcontext():
                        self.answers[request] = sie_download(request, self.start)
                except Exception as exc:
                    self.answers[request] = exc
            answer = self.answers[request]
            if isinstance(answer, Exception):
                raise answer
            found |= {code: answer[code] for code in wanted}
        return found


_state = threading.local()


@contextlib.contextmanager
def asked_together(files: Mapping[str, Sequence[str]], *, fresh: bool = False) -> Iterator[None]:
    """Within it, the calling thread's series of ``files`` (each baked file's code, and the ids its recent part is made from) are asked for together, from one day (``_Together``).

    The day is the soonest any of them would be asked from alone
    (``baked.recent_start``), those with nothing to ask left out: a chart that
    ended long before asks nothing. ``fresh``: one of them is a policy rate's,
    always asked of its source (``http.asked_fresh``). Nothing without a token.
    """
    starts = {code: recent_start(SIE_BAKED_SOURCE, code, RECENT_PART_UNREVISED) for code in files} if banxico_token() is not None else {}
    wanted = {code: start for code, start in starts.items() if start is not None}
    previous = getattr(_state, "together", None)
    _state.together = _Together((each for code in wanted for each in files[code]), min(wanted.values()), fresh=fresh) if wanted else None
    try:
        yield
    finally:
        _state.together = previous


def _asked(ids: Sequence[str], start: pd.Timestamp | None) -> dict[str, pd.Series]:
    """Series ``ids`` from ``start`` (or a day before it: the reader takes what it asked for): of the chart's request, where they are in it, else of their own."""
    together: _Together | None = getattr(_state, "together", None)
    if start is not None and together is not None and together.start <= start and together.holds(ids):
        return together.read(ids)
    return sie_download(ids, start)


def sie_series(
    code: str,
    ids: Sequence[str],
    made: Callable[[dict[str, pd.Series]], pd.Series] | None = None,
    *,
    newer_after: pd.DateOffset,
) -> pd.Series:
    """Return baked file ``code`` of Banco de México's (``SIE_BAKED_SOURCE``) and its values since, a date without a figure left out.

    With a token its last two months are asked for (the module's words
    above), ``ids`` the series they are made from by ``made``, a yield worked
    out from three or four; without ``made``, the one id's own. Without a token,
    the newest bake alone, GitHub asked for one from ``newer_after`` its last
    date. Raises with nothing baked and no token.
    """
    if banxico_token() is None:
        values = newest_bake(SIE_BAKED_SOURCE, code, f"Banco de México {code}", _PUBLISHED, newer_after=newer_after)
        if values is None or values.dropna().empty:
            raise ValueError("not in the program's history, and Banco de México answers only with a token")
        return values.dropna()

    def fetch(start: pd.Timestamp | None) -> pd.Series:
        answers = _asked(ids, start)
        return answers[ids[0]] if made is None else made(answers)

    return with_recent_part(SIE_BAKED_SOURCE, code, f"Banco de México {code}", fetch, RECENT_PART_UNREVISED).dropna()
