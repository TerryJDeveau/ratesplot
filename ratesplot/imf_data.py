"""The IMF's data service (batch 14.3): the consumer prices, national accounts, government finance and balance of payments of the nations read there, a series by its key: Japan's (``jp_data``, decision 188), South Korea's (``kr_data``, decision 260), India's (``in_data``, decision 264), China's (``cn_data``, decision 271), Mexico's (``mx_data``), South Africa's (``za_data``), Brazil's (``br_data``), Switzerland's (``ch_data``), Sweden's, Poland's, Hungary's and Romania's (``euro_data``) and New Zealand's (``nz_data``); and the exchange rates of four before 1999 (``fx``).

SDMX 2.1, no key (``config.IMF_SDMX_URL``, the host Canada's stand-ins are on),
asked by Japan's session (``http.jp_get``), python-requests' own headers. Two
shapes are read: a monthly index, each month dated by its first day
(``parse_imf_monthly``), and yearly, quarterly and monthly figures in units, each
dated by its period's last day (``parse_imf_series``).

The IMF is asked for the series a chart draws, by their keys, never for a
whole dataflow or a whole nation, which its terms leave to its permission;
several keys of one dataflow go in one request, their codes joined by "+". It
lists periods without a value, which are left out. Every series is baked
(``ratesplot/data/imf``), so a drawing asks for its last 24 months alone.
"""
from __future__ import annotations

from functools import partial
from xml.etree import ElementTree

import pandas as pd

from .baked import frame_with_recent_part, with_recent_part
from .config import DATE_COLUMN, IMF_SDMX_URL, RECENT_PART_REVISED
from .http import jp_get

# The baked files, ``ratesplot/data/imf/KEY.csv``.
IMF_BAKED_SOURCE = "imf"
# The dataflows read: consumer prices (monthly, but New Zealand's, by the quarter: ``parse_imf_series``), then those of
# ``parse_imf_series``, each with the dimensions its keys are made of, in their order.
IMF_CPI_FLOW = "IMF.STA,CPI"
IMF_BOP_FLOW = "IMF.STA,BOP"
IMF_QUARTERLY_ACCOUNTS_FLOW = "IMF.STA,QNEA"
IMF_OPERATIONS_FLOW = "IMF.STA,GFS_SOO"
IMF_BALANCE_SHEET_FLOW = "IMF.STA,GFS_BS"
IMF_DEBT_DATABASE_FLOW = "IMF.FAD,GDD"  # the Global Debt Database, yearly, a nation's GDP in it
IMF_INTEREST_RATES_FLOW = "IMF.STA,MFS_IR"  # Monetary and Financial Statistics, interest rates, monthly
IMF_FINANCE_IN_YEAR_FLOW = "IMF.STA,QGFS"  # the government finance statistics within the year, some by the month
# ⚠ The World Economic Outlook, yearly: the IMF's forecasts stand in it after the years known, and no figure says which it is.
IMF_OUTLOOK_FLOW = "IMF.RES,WEO"
IMF_EXCHANGE_RATES_FLOW = "IMF.STA,ER"  # exchange rates, by the month
IMF_COMMODITY_FLOW = "IMF.RES,PCPS"  # primary commodity prices, by the month: palladium's (``metals``)
_GFS_DIMENSIONS = ("COUNTRY", "SECTOR", "GFS_GRP", "INDICATOR", "TYPE_OF_TRANSFORMATION", "FREQUENCY")
_IMF_DIMENSIONS = {
    IMF_CPI_FLOW: ("COUNTRY", "INDEX_TYPE", "COICOP_1999", "TYPE_OF_TRANSFORMATION", "FREQUENCY"),
    IMF_BOP_FLOW: ("COUNTRY", "BOP_ACCOUNTING_ENTRY", "INDICATOR", "UNIT", "FREQUENCY"),
    IMF_QUARTERLY_ACCOUNTS_FLOW: ("COUNTRY", "INDICATOR", "PRICE_TYPE", "S_ADJUSTMENT", "TYPE_OF_TRANSFORMATION", "FREQUENCY"),
    IMF_OPERATIONS_FLOW: _GFS_DIMENSIONS,
    IMF_BALANCE_SHEET_FLOW: _GFS_DIMENSIONS,
    IMF_DEBT_DATABASE_FLOW: ("COUNTRY", "INDICATOR", "FREQUENCY"),
    IMF_INTEREST_RATES_FLOW: ("COUNTRY", "INDICATOR", "FREQUENCY"),
    IMF_OUTLOOK_FLOW: ("COUNTRY", "INDICATOR", "FREQUENCY"),
    IMF_EXCHANGE_RATES_FLOW: ("COUNTRY", "INDICATOR", "TYPE_OF_TRANSFORMATION", "FREQUENCY"),
    IMF_COMMODITY_FLOW: ("COUNTRY", "INDICATOR", "DATA_TRANSFORMATION", "FREQUENCY"),
    # ⚠ The accounts before the sector: in the other order the IMF answers with no series, and status 200.
    IMF_FINANCE_IN_YEAR_FLOW: ("COUNTRY", "ACCOUNTS", "SECTOR", "INDICATOR", "FREQUENCY"),
}
# The balance of payments (``IMF_BOP_FLOW``), quarterly, in U.S. dollars: each pair's items, whose credits and debits are
# added up, and the two sides' codes.
IMF_PAYMENTS_ITEMS = {"current": ("GS", "IN1", "IN2"), "trade": ("GS",)}
IMF_PAYMENTS_SIDES = ("CD_T", "DB_T")


def parse_imf_monthly(content: bytes, key: str) -> pd.Series:
    """Return one monthly series of an IMF SDMX answer: each month's figure, dated by its first day (``TIME_PERIOD`` ``YYYY-Mmm``); no figure raises."""
    observations = [(obs.get("TIME_PERIOD", ""), obs.get("OBS_VALUE")) for obs in ElementTree.fromstring(content).iter("Obs")]
    if not observations:
        raise ValueError(f"the IMF gave no figures of {key}")
    months = pd.to_datetime([period.replace("-M", "-") for period, _value in observations], format="%Y-%m")
    values = pd.to_numeric(pd.Series([value for _period, value in observations], index=pd.DatetimeIndex(months, name=DATE_COLUMN)),
                           errors="coerce")
    return values.dropna().sort_index().rename(key)


def imf_monthly_download(key: str, start: pd.Timestamp | None = None) -> pd.Series:
    """Ask the IMF for the monthly consumer price index ``key`` ("JPN.CPI._T.IX.M") from ``start``'s year (or whole)."""
    params = {"startPeriod": f"{start:%Y}"} if start is not None else None
    return parse_imf_monthly(jp_get(IMF_SDMX_URL.format(flow=IMF_CPI_FLOW, key=key), params).content, key)


def imf_consumer_prices(key: str) -> pd.Series:
    """Return a nation's consumer price index ``key``, monthly, not seasonally adjusted: its bake, then its recent part (revised: 24 months)."""
    return with_recent_part(IMF_BAKED_SOURCE, key, f"IMF {key}", partial(imf_monthly_download, key), RECENT_PART_REVISED)


def _imf_period_end(text: str) -> pd.Timestamp:
    """The last day of a period of the IMF's: a year ("2024"), a quarter ("2026-Q2") or a month ("2024-M06")."""
    if "M" in text:
        period = pd.Period(text.replace("-M", "-"), freq="M")
    else:
        period = pd.Period(text.replace("-Q", "Q"), freq="Q") if "Q" in text else pd.Period(text, freq="Y")
    return period.end_time.normalize()


def parse_imf_series(content: bytes, flow: str) -> dict[str, pd.Series]:
    """Return the yearly, quarterly or monthly series of an IMF SDMX answer of ``flow``, by key, each figure in units dated by its period's last day.

    Each ``Series`` element names its dimensions in its attributes, from which
    its key is put together (``_IMF_DIMENSIONS``). A period listed without a
    value (central government's interest from 1971) is left out. An answer
    with no figure raises.
    """
    found: dict[str, pd.Series] = {}
    for element in ElementTree.fromstring(content).iter():
        if element.tag.rsplit("}", 1)[-1] != "Series":
            continue
        key = ".".join(element.get(dimension, "") for dimension in _IMF_DIMENSIONS[flow])
        figures = {_imf_period_end(obs.get("TIME_PERIOD", "")): obs.get("OBS_VALUE") for obs in element.iter("Obs")}
        values = pd.to_numeric(pd.Series(figures, dtype=object), errors="coerce").dropna().astype(float)
        if len(values):
            found[key] = values.set_axis(pd.DatetimeIndex(values.index, name=DATE_COLUMN)).sort_index().rename(key)
    if not found:
        raise ValueError(f"the IMF gave no figures of {flow}")
    return found


def _joined_key(keys: list[str]) -> str:
    """The keys of one dataflow as one, each dimension's codes joined by "+" ("KOR.CD_T+DB_T.GS.USD.Q"): they must be every combination of them."""
    parts = [list(dict.fromkeys(codes)) for codes in zip(*(key.split(".") for key in keys))]
    combinations = 1
    for codes in parts:
        combinations *= len(codes)
    assert combinations == len(set(keys)), keys
    return ".".join("+".join(codes) for codes in parts)


def imf_download(flow: str, keys: list[str], start: pd.Timestamp | None = None) -> pd.DataFrame:
    """Ask the IMF for ``keys`` of ``flow`` in one request, from ``start``'s year (or whole): a column a key, each figure dated by its period's last day; every key answered, or a ValueError."""
    params = {"startPeriod": f"{start:%Y}"} if start is not None else None
    answered = parse_imf_series(jp_get(IMF_SDMX_URL.format(flow=flow, key=_joined_key(keys)), params).content, flow)
    missing = [key for key in keys if key not in answered]
    if missing:
        raise ValueError(f"the IMF gave no figures of {', '.join(missing)}")
    return pd.concat([answered[key] for key in keys], axis=1).sort_index()


def imf_frame(flow: str, keys: list[str]) -> pd.DataFrame:
    """Return ``keys`` of one IMF dataflow: their bakes (``ratesplot/data/imf``), then their last 24 months, asked together (one request)."""
    return frame_with_recent_part(IMF_BAKED_SOURCE, keys, f"IMF {_joined_key(keys)}", lambda start: imf_download(flow, keys, start), RECENT_PART_REVISED)


def imf_payments_key(country: str, side: str, item: str) -> str:
    """The key of one side of one item of a nation's balance of payments ("KOR", "CD_T", "GS")."""
    return f"{country}.{side}.{item}.USD.Q"


def imf_payments_keys(country: str) -> tuple[str, ...]:
    """Every key read of a nation's balance of payments, both sides of the current account's items: those one request asks."""
    return tuple(imf_payments_key(country, side, item) for side in IMF_PAYMENTS_SIDES for item in IMF_PAYMENTS_ITEMS["current"])


def imf_payments_quarters(country: str, item: str, per_dollar: pd.Series) -> tuple[pd.Series, pd.Series]:
    """A nation's credits and debits of pair ``item``, each a quarter's flow dated by its last day, in its currency at ``per_dollar``, the quarter's units of it per U.S. dollar; a quarter lacking any item, or a rate, is left out."""
    items = IMF_PAYMENTS_ITEMS[item]
    frame = imf_frame(IMF_BOP_FLOW, [imf_payments_key(country, side, each) for side in IMF_PAYMENTS_SIDES for each in items])
    sides = []
    for side in IMF_PAYMENTS_SIDES:
        dollars = frame[[imf_payments_key(country, side, each) for each in items]].sum(axis=1, min_count=len(items)).dropna()
        sides.append((dollars * per_dollar.reindex(dollars.index)).dropna())
    return sides[0], sides[1]
