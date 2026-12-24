"""Norway (batch 14.3, decision 215): its policy rate, from the BIS, and its mortgage rates, from Statistics Norway; the rest of its chart is Eurostat's and FRED's (``euro_data.NORWAY``).

The BIS's reader is ``bis_data``, for every nation whose policy rate it gives.

Norway is not in the European Union: it has a currency, the krone, and a
central bank, Norges Bank, of its own, and Eurostat's tables hold its
accounts as they hold Denmark's. Two hosts no other nation's chart asks,
both allowed (Terry's decision 205, 2026-12-09), each with python-requests'
own headers (``config.NO_SESSION``), never varied. Measured 2026-12-15 from
each series' whole answer (``G:\\Research\\Claude\\ratesplot_b143no\\look_no.py``,
``look_ssb.py``, ``try_forms.py``):

* The policy rate (``policy_rates``): the BIS's central bank policy rates,
  ``WS_CBPOL``, Norway's daily series, 1986-03-03 on, 147 changes to
  2026-12-09. The BIS joins two of Norges Bank's rates in it, in its own
  words: "From 11 Jun 1993 onwards: official deposit facility rate; from 3
  Mar 1986 to 10 Jun 1993 official credit facility rate" (the source named
  Norges Bank). Drawn as those two parts. The credit facility rate stood at
  30 and 50 % on 1986-05-05 and 07 and at 17 to 25 % from 1992-11-20 to
  12-09, the krone's defences: as published. The CSV gives NaN for a day
  without a rate (the weekends), which is left out; four weekend days of 2017
  carry the week's rate, kept as published.
* The mortgage rates (``mortgage_rates``): Statistics Norway's table 10748,
  interest rates on new loans secured on dwellings to households, in total
  (repayment loans and credit lines), monthly from 2013-12, by the period
  the rate is fixed for: up to 3 months (floating), 1 to 3 years, 3 to 5
  years, over 5 years (``SSB_MORTGAGE_BANDS``), none missing. Its rates of
  3 to 12 months stopped in 2017-06 with 17 months missing and are not read.
  Asked by a POST of the table's codes (its API, PxWeb), answered in
  JSON-stat 2.0; no key, CC BY 4.0, the source named with the table's code.

Every series is baked (``ratesplot/data/bis/``, ``data/ssb/``); a drawing asks
for the policy rate's last two months and the mortgage rates' last two years
(revised, as the ECB's are), each in one request.
"""
from __future__ import annotations

import json

import pandas as pd

from .baked import frame_with_recent_part
from .bis_data import bis_code, bis_policy_series
from .config import DATE_COLUMN, RECENT_PART_REVISED, SSB_TABLE_URL
from .http import ssb_post

# Norway's key of the BIS's policy rates (``bis_data``), and its baked file's name.
BIS_POLICY_KEY = "D.NO"
BIS_POLICY_CODE = bis_code(BIS_POLICY_KEY)
# The first day of the deposit facility rate in the BIS's series; the credit facility rate before it.
DEPOSIT_RATE_FROM = pd.Timestamp("1993-06-11")

# Statistics Norway's baked files, ``ratesplot/data/ssb/10748.CODE.csv``, one a band: its table, and each band's code of
# the table's variable "fixed interest period" (Rentebinding), by ``config.MORTGAGE_TERMS`` key.
SSB_BAKED_SOURCE = "ssb"
SSB_MORTGAGE_TABLE = "10748"
SSB_MORTGAGE_BANDS = {"var": "08", "1-3": "10", "3-5": "11", "over5": "06"}
# The table's other variables, each at one value: loans secured on dwellings in total, households, the rate on new loans.
_SSB_FIXED = (("Utlanstype", "04"), ("Sektor", "04b"), ("ContentsCode", "RenterNyeBolig"))
_SSB_BAND_VARIABLE = "Rentebinding"
_SSB_TIME_VARIABLE = "Tid"
# A recent part's months are counted up to the next ten, with this many to spare, so the same request serves a month or more.
_SPARE_MONTHS = 3


def ssb_code(term: str) -> str:
    """The baked file's code of mortgage band ``term`` (``SSB_MORTGAGE_BANDS``): "10748.08"."""
    return f"{SSB_MORTGAGE_TABLE}.{SSB_MORTGAGE_BANDS[term]}"


# Every Statistics Norway series read, by code, in the bands' order.
SSB_SERIES_READ = tuple(ssb_code(term) for term in SSB_MORTGAGE_BANDS)


def policy_rates() -> tuple[pd.Series, pd.Series]:
    """Return Norges Bank's credit facility rate, 1986-03-03 to 1993-06-10, and its deposit facility rate from 1993-06-11, as the BIS joins them.

    The bake, then the last two months asked (``bis_policy_series``).
    """
    values = bis_policy_series(BIS_POLICY_KEY).dropna()
    return values.loc[values.index < DEPOSIT_RATE_FROM], values.loc[values.index >= DEPOSIT_RATE_FROM]


def _ssb_query(months: str) -> dict:
    """The POST of table 10748's four bands, of every month (``months`` "*") or its last so many ("30")."""
    time = {"filter": "all", "values": ["*"]} if months == "*" else {"filter": "top", "values": [months]}
    selections = [
        *({"code": code, "selection": {"filter": "item", "values": [value]}} for code, value in _SSB_FIXED[:2]),
        {"code": _SSB_BAND_VARIABLE, "selection": {"filter": "item", "values": list(SSB_MORTGAGE_BANDS.values())}},
        *({"code": code, "selection": {"filter": "item", "values": [value]}} for code, value in _SSB_FIXED[2:]),
        {"code": _SSB_TIME_VARIABLE, "selection": time},
    ]
    return {"query": selections, "response": {"format": "json-stat2"}}


def parse_ssb_jsonstat(payload: dict) -> pd.DataFrame:
    """Return the four bands of table 10748 from its JSON-stat 2.0 answer: a column each (``SSB_SERIES_READ``), each month dated by its first day.

    The dimensions must be the query's, each but the band and the month at
    the one value asked; a month without a figure (``None``) is left out of
    its band. Anything else is an error.
    """
    ids = payload.get("id")
    expected = [code for code, _value in _SSB_FIXED[:2]] + [_SSB_BAND_VARIABLE, _SSB_FIXED[2][0], _SSB_TIME_VARIABLE]
    if ids != expected:
        raise ValueError(f"expected Statistics Norway's table {SSB_MORTGAGE_TABLE} as JSON-stat, its dimensions {expected}, found {ids}")
    dimensions = payload["dimension"]

    def categories(name: str) -> list[str]:
        index = dimensions[name]["category"]["index"]
        return sorted(index, key=index.get) if isinstance(index, dict) else list(index)

    for code, value in _SSB_FIXED:
        if categories(code) != [value]:
            raise ValueError(f"expected {code} {value} of table {SSB_MORTGAGE_TABLE}, found {categories(code)}")
    bands, months = categories(_SSB_BAND_VARIABLE), categories(_SSB_TIME_VARIABLE)
    by_code = {code: term for term, code in SSB_MORTGAGE_BANDS.items()}
    if sorted(bands) != sorted(by_code):
        raise ValueError(f"expected the bands {sorted(by_code)} of table {SSB_MORTGAGE_TABLE}, found {bands}")
    values = payload["value"]
    if len(values) != len(bands) * len(months):
        raise ValueError(f"table {SSB_MORTGAGE_TABLE}: {len(values)} values for {len(bands)} bands of {len(months)} months")
    dates = pd.DatetimeIndex(pd.to_datetime(months, format="%YM%m"), name=DATE_COLUMN)
    frame = pd.DataFrame({
        ssb_code(by_code[band]): pd.Series(values[place * len(months):(place + 1) * len(months)], index=dates, dtype=float)
        for place, band in enumerate(bands)
    })
    return frame[list(SSB_SERIES_READ)].dropna(how="all").sort_index()


def _last_months(start: pd.Timestamp) -> str:
    """The table's words for its last months back to ``start`` at least: "30", its last thirty, counted up to the next ten."""
    today = pd.Timestamp.today()
    months = (today.year - start.year) * 12 + today.month - start.month + 1 + _SPARE_MONTHS
    return str(-(-months // 10) * 10)


def ssb_download(start: pd.Timestamp | None = None) -> pd.DataFrame:
    """Ask Statistics Norway for table 10748's four bands (``parse_ssb_jsonstat``), from ``start`` (its last months, ``_last_months``) or whole."""
    answer = ssb_post(SSB_TABLE_URL.format(table=SSB_MORTGAGE_TABLE), _ssb_query("*" if start is None else _last_months(start)))
    frame = parse_ssb_jsonstat(json.loads(answer.content))
    return frame if start is None else frame.loc[frame.index >= start]


def mortgage_rates(term: str) -> pd.Series:
    """Return band ``term``'s monthly rate on new loans (``SSB_MORTGAGE_BANDS``), each month dated by its first day.

    The four bands' bakes, then their last two years from one request
    (``baked.frame_with_recent_part``): statistics the banks report, which
    may be revised, as the ECB's mortgage rates are read.
    """
    frame = frame_with_recent_part(
        SSB_BAKED_SOURCE, SSB_SERIES_READ, f"Statistics Norway {SSB_MORTGAGE_TABLE}", ssb_download, RECENT_PART_REVISED,
    )
    return frame[ssb_code(term)].dropna()
