"""The BIS's daily central bank policy rates (batch 14.3), a series a nation by its key: Norway's (``no_data``, decision 215), South Korea's (``kr_data``, decision 260), India's (``in_data``, decision 264) and China's (``cn_data``, decision 271), which is a bank lending rate.

One dataflow, ``WS_CBPOL``, asked of the BIS's data API by a nation's key
("D.NO": daily, its reference area) and answered as CSV; no key, python-requests'
own headers (``config.NO_SESSION``), never varied. Every series is baked
(``ratesplot/data/bis/``), so a drawing asks for its last two months alone.
The bake's second route, where the API fails, is the same dataflow as one file
for downloading (``bis_bulk_download``). Each nation's days reach the BIS in
their own time: on 2026-12-22 its file had China's to 2026-12-19, Norway's to
12-16, South Korea's to 12-07 and India's to 10-19.
"""
from __future__ import annotations

import csv
import io
import zipfile
from collections.abc import Iterable
from functools import partial

import pandas as pd

from .baked import with_recent_part
from .config import BIS_BULK_URL, BIS_DATA_URL, DATE_COLUMN, RECENT_PART_UNREVISED
from .http import bis_get

# The baked files, ``ratesplot/data/bis/WS_CBPOL.D.NO.csv``: their flow, then a nation's key.
BIS_BAKED_SOURCE = "bis"
BIS_POLICY_FLOW = "WS_CBPOL"
# The columns of the BIS's CSV (``detail=dataonly``): the two codes of a series' key, then its days.
_BIS_COLUMNS = ("FREQ", "REF_AREA", "TIME_PERIOD", "OBS_VALUE")


def bis_code(key: str) -> str:
    """The baked file's name of the BIS's policy rate ``key`` ("D.NO"): "WS_CBPOL.D.NO"."""
    return f"{BIS_POLICY_FLOW}.{key}"


def parse_bis_csv(text: str, key: str) -> pd.Series:
    """Return the BIS's daily policy rate ``key`` from its CSV: each day dated by itself, in percent, a day without a rate left out.

    The columns ``FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE``, the day as
    ``2026-12-09``, ``NaN`` for none. Another series, or other columns, is an
    error.
    """
    frame = pd.read_csv(io.StringIO(text.lstrip("\ufeff")), dtype={"FREQ": str, "REF_AREA": str, "TIME_PERIOD": str})
    if tuple(frame.columns) != _BIS_COLUMNS:
        raise ValueError(f"expected the BIS's {bis_code(key)} as CSV, its columns {list(_BIS_COLUMNS)}, found {list(frame.columns)}")
    frequency, area = key.split(".")
    other = frame.loc[(frame["FREQ"] != frequency) | (frame["REF_AREA"] != area)]
    if not other.empty:
        raise ValueError(f"expected the BIS's {bis_code(key)}, found {other.iloc[0]['FREQ']}.{other.iloc[0]['REF_AREA']}")
    values = pd.to_numeric(frame["OBS_VALUE"], errors="raise")
    series = pd.Series(values.to_numpy(dtype=float), index=pd.DatetimeIndex(pd.to_datetime(frame["TIME_PERIOD"], format="%Y-%m-%d"), name=DATE_COLUMN))
    return series.dropna().sort_index().rename(bis_code(key))


def bis_download(key: str, start: pd.Timestamp | None = None) -> pd.Series:
    """Ask the BIS for the daily policy rate ``key`` (``parse_bis_csv``), from ``start`` or whole."""
    params = {"format": "csv", "detail": "dataonly"}
    if start is not None:
        params["startPeriod"] = f"{start:%Y-%m-%d}"
    answer = bis_get(BIS_DATA_URL.format(flow=BIS_POLICY_FLOW, key=key), params)
    series = parse_bis_csv(answer.content.decode("utf-8-sig"), key)
    return series if start is None else series.loc[series.index >= start]


def parse_bis_bulk(content: bytes, keys: Iterable[str]) -> dict[str, pd.Series]:
    """Return the BIS's daily policy rates ``keys`` from its bulk file of the flow (``config.BIS_BULK_URL``), as ``parse_bis_csv`` gives them: each day dated by itself, in percent, a day without a rate left out.

    A zip of one CSV: a header of the series' attributes, ``FREQ`` and
    ``REF_AREA`` among them, then every period, months and days alike; a row
    a series, empty where it has no such period, ``NaN`` for a day without a
    rate. A key the file lacks, or gives no rate of, is an error.
    """
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        (name,) = archive.namelist()
        with archive.open(name) as file:
            rows = csv.reader(io.TextIOWrapper(file, "utf-8-sig"))
            header = next(rows)
            if not {"FREQ", "REF_AREA"} <= set(header):
                raise ValueError(f"expected the BIS's bulk file of {BIS_POLICY_FLOW}, its columns FREQ and REF_AREA among them, found {header[:8]}")
            frequency, area = header.index("FREQ"), header.index("REF_AREA")
            wanted = {tuple(key.split(".")): key for key in keys}
            found = {wanted[(row[frequency], row[area])]: row for row in rows if (row[frequency], row[area]) in wanted}
    rates = {}
    for key in wanted.values():
        if key not in found:
            raise ValueError(f"the BIS's bulk file of {BIS_POLICY_FLOW} has no series {key}")
        days = {day: float(value) for day, value in zip(header, found[key]) if day[:4].isdigit() and value not in ("", "NaN")}
        if not days:
            raise ValueError(f"the BIS's bulk file of {BIS_POLICY_FLOW} gives no rate of {key}")
        index = pd.DatetimeIndex(pd.to_datetime(list(days), format="%Y-%m-%d"), name=DATE_COLUMN)
        rates[key] = pd.Series(list(days.values()), index=index, dtype=float).sort_index().rename(bis_code(key))
    return rates


def bis_bulk_download(keys: Iterable[str]) -> dict[str, pd.Series]:
    """Ask the BIS for its bulk file of policy rates, 285 KB, and return the daily series ``keys`` (``parse_bis_bulk``): for the bake alone, when the API fails."""
    return parse_bis_bulk(bis_get(BIS_BULK_URL.format(flow=BIS_POLICY_FLOW)).content, keys)


def bis_policy_series(key: str) -> pd.Series:
    """Return the BIS's daily policy rate ``key``: its bake, then the last two months asked (``baked.with_recent_part``): rates set, not revised."""
    return with_recent_part(BIS_BAKED_SOURCE, bis_code(key), f"BIS {BIS_POLICY_FLOW} {key}", partial(bis_download, key), RECENT_PART_UNREVISED)
