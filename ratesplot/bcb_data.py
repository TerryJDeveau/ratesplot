"""The Central Bank of Brazil's series service, the SGS ("Sistema Gerenciador de Séries Temporais"; batch 14.3): how a series is asked for and read. Brazil's own readers, over it, are ``br_data``'s.

JSON, one series a request by its number (``config.BCB_SERIES_URL``), a row a
date: ``{"data": "05/03/1999", "valor": "45.00"}``, day/month/year, a month by
its first day, no key (measured 2026-12-25). A monthly series comes whole
without dates; ⚠ a daily one only between two days at most ten years apart,
so its whole is asked in pieces (``SGS_DAILY_FROM``).

⚠ The target for the Selic rate has a row for every day up to that of the next
decision, weeks ahead: no figure after today in Brasília is read, of any
series.

Under the Open Database License, or the bank's own permission to reproduce its
figures, the source named (``config``, beside the address).
"""
from __future__ import annotations

import json
from functools import partial

import pandas as pd

from .baked import with_recent_part
from .config import BCB_DAILY_SERIES, BCB_SERIES_URL, DATE_COLUMN
from .http import br_get

# The baked files, ``ratesplot/data/bcb/CODE.csv``, a series by its number.
BCB_BAKED_SOURCE = "bcb"
# The daily series read, by number, each with its first day: the target for the Selic rate, and the Selic itself.
SGS_DAILY_FROM = {"432": pd.Timestamp("1999-03-05"), "1178": pd.Timestamp("1986-06-04")}
assert SGS_DAILY_FROM.keys() == BCB_DAILY_SERIES
# The longest span one request of a daily series may name, and so each piece of a whole one.
SGS_LONGEST_SPAN = pd.DateOffset(years=10)
_SGS_TIME_ZONE = "America/Sao_Paulo"


def _today() -> pd.Timestamp:
    """Today in Brasília."""
    return pd.Timestamp.now(tz=_SGS_TIME_ZONE).tz_localize(None).normalize()


def parse_sgs(content: bytes, code: str) -> pd.Series:
    """Return series ``code`` of an answer of the service, each figure dated as the service dates it, oldest first, a date without one left out.

    An answer that is no list of rows, one with no figure, and a date given
    twice raise.
    """
    rows = json.loads(content)
    if not isinstance(rows, list):
        raise ValueError(f"the Central Bank of Brazil gave no rows of {code}: {content[:120].decode('utf-8', 'replace')}")
    found = [(row["data"], float(row["valor"])) for row in rows if row.get("valor") not in (None, "")]
    if not found:
        raise ValueError(f"the Central Bank of Brazil gave no figures of {code}")
    days = pd.DatetimeIndex(pd.to_datetime([day for day, _value in found], format="%d/%m/%Y"), name=DATE_COLUMN)
    if days.has_duplicates:
        raise ValueError(f"the Central Bank of Brazil gave a date of {code} twice")
    return pd.Series([value for _day, value in found], index=days, dtype=float, name=code).sort_index()


def _between(code: str, start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    """Series ``code`` from ``start`` to ``end``, one request."""
    params = {"formato": "json", "dataInicial": f"{start:%d/%m/%Y}", "dataFinal": f"{end:%d/%m/%Y}"}
    return parse_sgs(br_get(BCB_SERIES_URL.format(code=code), params).content, code)


def sgs_download(code: str, start: pd.Timestamp | None = None) -> pd.Series:
    """Ask the central bank for series ``code`` from ``start``, or whole, to today; a daily one's whole in pieces of ten years.

    A span ends on the last day of next year, not today, so that its address,
    by which a download is kept, isn't another each day.
    """
    end = pd.Timestamp(year=_today().year + 1, month=12, day=31)
    if start is None and code not in SGS_DAILY_FROM:
        values = parse_sgs(br_get(BCB_SERIES_URL.format(code=code), {"formato": "json"}).content, code)
    else:
        first = SGS_DAILY_FROM[code] if start is None else start
        pieces = []
        while first <= _today():
            last = min(first + SGS_LONGEST_SPAN - pd.Timedelta(days=1), end)
            pieces.append(_between(code, first, last))
            first = last + pd.Timedelta(days=1)
        values = pd.concat(pieces).rename(code)
    return values.loc[: _today()]


def sgs_series(code: str, recent: pd.DateOffset) -> pd.Series:
    """Return series ``code``: its bake, and its values since ``recent`` before the bake's last, none after today."""
    return with_recent_part(BCB_BAKED_SOURCE, code, f"Central Bank of Brazil {code}", partial(sgs_download, code), recent).dropna()
