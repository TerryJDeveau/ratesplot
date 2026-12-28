"""The BIS's daily central bank policy rates (batch 14.3), a series a nation by its key: Norway's (``no_data``, decision 215), South Korea's (``kr_data``, decision 260), India's (``in_data``, decision 264), China's (``cn_data``, decision 271), which is a bank lending rate, South Africa's (``za_data``), and since those of others, Poland's, Czechia's, Hungary's and Romania's the last (``ce_data``); and its long series of consumer prices, South Africa's, Iceland's and, before 1996, Czechia's and Romania's.

Two dataflows, ``WS_CBPOL`` and ``WS_LONG_CPI``, asked of the BIS's data API by a
series' key ("D.NO": daily, its reference area; "M.ZA.628": monthly, the area, the
index) and answered as CSV; no key of the user's, python-requests' own headers
(``config.NO_SESSION``), never varied. Every series is baked
(``ratesplot/data/bis/``), so a drawing asks for the rates' last two months and the
prices' last 24 alone. The bake's second route, where the API fails, is the same
dataflow as one file for downloading (``bis_bulk_download``). Each nation's days
reach the BIS in their own time: on 2026-12-22 its file had China's to 2026-12-19,
South Africa's to 12-18, Norway's to 12-16, South Korea's to 12-07 and India's to
10-19.
"""
from __future__ import annotations

import csv
import io
import zipfile
from collections.abc import Iterable
from functools import partial

import pandas as pd

from .baked import read_series, with_recent_part
from .config import BIS_BULK_URL, BIS_DATA_URL, DATE_COLUMN, RECENT_PART_REVISED, RECENT_PART_UNREVISED
from .http import bis_get

# The baked files, ``ratesplot/data/bis/WS_CBPOL.D.NO.csv``: their flow, then the series' key.
BIS_BAKED_SOURCE = "bis"
BIS_POLICY_FLOW = "WS_CBPOL"
# Long series of consumer prices (batch 14.3, South Africa's): by a unit, 628 the index (2010 = 100), 771 its change over a year.
BIS_PRICES_FLOW = "WS_LONG_CPI"
# Each flow's dimensions, the codes of its keys in their order: columns of those names in the API's CSV and in the bulk file.
_BIS_DIMENSIONS = {BIS_POLICY_FLOW: ("FREQ", "REF_AREA"), BIS_PRICES_FLOW: ("FREQ", "REF_AREA", "UNIT_MEASURE")}
# The columns of the BIS's CSV (``detail=dataonly``) after the codes: a series' periods and values.
_BIS_VALUES = ("TIME_PERIOD", "OBS_VALUE")
# How a period is written, by a key's first code: a day by itself, a month, which is dated by its first day.
_BIS_PERIODS = {"D": "%Y-%m-%d", "M": "%Y-%m"}


def bis_code(key: str, flow: str = BIS_POLICY_FLOW) -> str:
    """The baked file's name of the BIS's series ``key`` of ``flow``: "WS_CBPOL.D.NO" of the policy rate "D.NO"."""
    return f"{flow}.{key}"


def _bis_series(periods: Iterable[str], values: Iterable[float], key: str, flow: str) -> pd.Series:
    """One series of the BIS's by its periods as written, each dated by its first day, oldest first, one without a value left out."""
    dates = pd.to_datetime(list(periods), format=_BIS_PERIODS[key.split(".")[0]])
    return pd.Series(list(values), index=pd.DatetimeIndex(dates, name=DATE_COLUMN), dtype=float).dropna().sort_index().rename(bis_code(key, flow))


def parse_bis_csv(text: str, key: str, flow: str = BIS_POLICY_FLOW) -> pd.Series:
    """Return the BIS's series ``key`` of ``flow`` from its CSV, a policy rate unless another flow is named: each day dated by itself, a month by its first day, a period without a value left out.

    The columns ``FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE`` (the prices'
    ``UNIT_MEASURE`` after the area), the day as ``2026-12-09``, ``NaN`` for
    none. Another series, or other columns, is an error. ⚠ The prices' columns
    are taken from the bulk file's and the policy rates' CSV: the API has
    answered 503 since before they were first read (2026-12-24).
    """
    dimensions = _BIS_DIMENSIONS[flow]
    columns = [*dimensions, *_BIS_VALUES]
    frame = pd.read_csv(io.StringIO(text.lstrip("\ufeff")), dtype=dict.fromkeys((*dimensions, _BIS_VALUES[0]), str))
    if list(frame.columns) != columns:
        raise ValueError(f"expected the BIS's {bis_code(key, flow)} as CSV, its columns {columns}, found {list(frame.columns)}")
    found = frame[dimensions[0]].str.cat([frame[dimension] for dimension in dimensions[1:]], sep=".")
    if (found != key).any():
        raise ValueError(f"expected the BIS's {bis_code(key, flow)}, found {found[found != key].iloc[0]}")
    return _bis_series(frame["TIME_PERIOD"], pd.to_numeric(frame["OBS_VALUE"], errors="raise"), key, flow)


def bis_download(key: str, start: pd.Timestamp | None = None, flow: str = BIS_POLICY_FLOW) -> pd.Series:
    """Ask the BIS for its series ``key`` of ``flow``, a daily policy rate unless another is named (``parse_bis_csv``), from ``start`` or whole."""
    params = {"format": "csv", "detail": "dataonly"}
    if start is not None:
        params["startPeriod"] = start.strftime(_BIS_PERIODS[key.split(".")[0]])
    answer = bis_get(BIS_DATA_URL.format(flow=flow, key=key), params)
    series = parse_bis_csv(answer.content.decode("utf-8-sig"), key, flow)
    return series if start is None else series.loc[series.index >= start]


def parse_bis_bulk(content: bytes, keys: Iterable[str], flow: str = BIS_POLICY_FLOW) -> dict[str, pd.Series]:
    """Return the BIS's series ``keys`` from its bulk file of ``flow`` (``config.BIS_BULK_URL``), as ``parse_bis_csv`` gives them.

    A zip of one CSV: a header of the series' attributes, the flow's
    dimensions among them, then every period, years, months and days alike; a
    row a series, empty where it has no such period, ``NaN`` for a day without
    a rate. A key the file lacks, or gives no value of, is an error.
    """
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        (name,) = archive.namelist()
        with archive.open(name) as file:
            rows = csv.reader(io.TextIOWrapper(file, "utf-8-sig"))
            header = next(rows)
            dimensions = _BIS_DIMENSIONS[flow]
            if not set(dimensions) <= set(header):
                raise ValueError(f"expected the BIS's bulk file of {flow}, its columns {' and '.join(dimensions)} among them, found {header[:8]}")
            places, wanted = [header.index(dimension) for dimension in dimensions], list(keys)
            found = {key: row for row in rows if (key := ".".join(row[place] for place in places)) in wanted}
    read = {}
    for key in wanted:
        if key not in found:
            raise ValueError(f"the BIS's bulk file of {flow} has no series {key}")
        held = {period: float(value) for period, value in zip(header, found[key]) if period[:4].isdigit() and value not in ("", "NaN")}
        if not held:
            raise ValueError(f"the BIS's bulk file of {flow} gives no value of {key}")
        read[key] = _bis_series(held, held.values(), key, flow)
    return read


def bis_bulk_download(keys: Iterable[str], flow: str = BIS_POLICY_FLOW) -> dict[str, pd.Series]:
    """Ask the BIS for its bulk file of ``flow``, the policy rates' 285 KB, the prices' 465, and return the series ``keys`` (``parse_bis_bulk``): for the bake alone, when the API fails."""
    return parse_bis_bulk(bis_get(BIS_BULK_URL.format(flow=flow)).content, keys, flow)


def bis_policy_series(key: str) -> pd.Series:
    """Return the BIS's daily policy rate ``key``: its bake, then the last two months asked (``baked.with_recent_part``): rates set, not revised."""
    return with_recent_part(BIS_BAKED_SOURCE, bis_code(key), f"BIS {BIS_POLICY_FLOW} {key}", partial(bis_download, key), RECENT_PART_UNREVISED)


def bis_prices_series(key: str) -> pd.Series:
    """Return the BIS's consumer price index ``key`` ("M.ZA.628"), each month dated by its first day: its bake, then its recent part (revised: 24 months)."""
    return with_recent_part(BIS_BAKED_SOURCE, bis_code(key, BIS_PRICES_FLOW), f"BIS {BIS_PRICES_FLOW} {key}",
                            partial(bis_download, key, flow=BIS_PRICES_FLOW), RECENT_PART_REVISED)


def bis_prices_baked(key: str) -> pd.Series:
    """Return the BIS's consumer price index ``key`` ("M.CZ.628") from its bake alone, with no request: one drawn only before another begins (``euro_data.with_older_index``); raises if it is not baked."""
    held = read_series(BIS_BAKED_SOURCE, bis_code(key, BIS_PRICES_FLOW))
    if held is None or held.dropna().empty:
        raise ValueError("not in the program's history")
    return held.dropna()
