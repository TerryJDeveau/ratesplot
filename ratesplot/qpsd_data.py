"""The World Bank's Quarterly Public Sector Debt database, read by the bake alone (batch 14.3, decision 272): China's central government debt, Mexico's general government's, its states' and municipalities' and its public sector's, and South Africa's general government's.

Its API's source 20, a country's series by its code, answered as JSON in half
a minute to a minute (31 to 52 s, 2026-12-24), which a chart being drawn
cannot wait for: ``cn_data``, ``mx_data`` and ``za_data`` read the baked files
(``ratesplot/data/qpsd/``).
Its terms (https://www.worldbank.org/ext/en/legal/terms-conditions/datasets, read
2026-12-24): "Unless specifically labeled otherwise, these Datasets are
provided to you under a Creative Commons Attribution 4.0 International License
(CC BY 4.0)", so the World Bank is named with its figures.
"""
from __future__ import annotations

import json
import re

import pandas as pd

from .cn_data import CENTRAL_DEBT_CODE
from .config import DATE_COLUMN, QPSD_URL
from .http import qpsd_get

# A quarter's figure is published some seven months after it ends (2026-Q1's was there on 2026-11-13, 2026-Q2's not): the
# daily job asks from this many days after the end of the quarter the bake lacks, on Mondays.
QPSD_DUE_AFTER_DAYS = 100
_QUARTER = re.compile(r"YR((?:19|20)\d\d)(Q[1-4])")


def parse_qpsd(content: bytes, code: str) -> pd.Series:
    """One series of the database from its API's answer, ``code`` its country and series ("CHN.DP.DOD.DECT.CR.CG"): each quarter dated by its last day, in the currency's units; a quarter listed without a figure left out. Another series, or an answer in pages, raises."""
    answer = json.loads(content)
    if answer.get("pages") != 1:
        raise ValueError(f"expected the World Bank's {code} on one page, found {answer.get('pages')!r}")
    country, series = code.split(".", 1)
    found: dict[pd.Timestamp, float] = {}
    for row in answer["source"]["data"]:
        named = {variable["concept"]: variable["id"] for variable in row["variable"]}
        if (named["Country"], named["Series"]) != (country, series):
            raise ValueError(f"expected the World Bank's {code}, found {named['Country']}.{named['Series']}")
        quarter = _QUARTER.fullmatch(named["Time"])
        if row["value"] is None:
            continue
        if quarter is None:
            raise ValueError(f"not a quarter: {named['Time']!r}")
        found[pd.Period(quarter[1] + quarter[2], freq="Q").end_time.normalize()] = float(row["value"])
    if not found:
        raise ValueError(f"the World Bank gave no figure of {code}")
    return pd.Series(found, dtype=float).rename_axis(DATE_COLUMN).sort_index().rename(code)


def qpsd_download(code: str) -> pd.Series:
    """Ask the World Bank for the whole of one series of the database (``parse_qpsd``)."""
    country, series = code.split(".", 1)
    return parse_qpsd(qpsd_get(QPSD_URL.format(country=country, series=series)).content, code)


def qpsd_due(held: pd.Series | None, today: pd.Timestamp) -> bool:
    """Whether the bake asks today: with nothing baked, or on a Monday once the quarter after its last may be out (``QPSD_DUE_AFTER_DAYS``)."""
    if held is None:
        return True
    lacking = held.index[-1] + pd.offsets.QuarterEnd(1)
    return today.dayofweek == 0 and today >= lacking + pd.Timedelta(days=QPSD_DUE_AFTER_DAYS)


assert CENTRAL_DEBT_CODE.startswith("CHN.")
