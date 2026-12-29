"""The nations' share-price indexes (batch 57, 12.0), and each in another currency.

The OECD's, by the month: "Share prices" of its financial market table
(DSD_STES@DF_FINMARK), an index of each nation's market, the average of a
month's days, 2015 = 100, no dividends in it and no seasonal adjustment; dated
by the month's first day, the newest published about the middle of the month
after. The OECD asks to be cited. Read from the daily job's bake alone
(``ratesplot/data/oecd/``): one request holds every nation, and no drawing asks.

Measured 2026-12-28 (``G:\\Research\\Claude\\ratesplot_b57\\DESIGN.md``):

* FRED carries the same table, but no Romania, and a euro area that stops ten
  months before the others. So the table itself is read.
* From Sweden's 1950 to China's 1999, no month missing in any of the thirty.
  The European Union has none; the euro area's (20 members) stands in its place.
* Three faults, each left out (``BEGINS``, ``MISPRINTS``) and said in the log:
  Brazil's rises 65 times in 1993-01, where the IMF's index of the same exchange
  rose 1.5, a scale lost; India's halves in 1973-04 between months that move 3 %,
  a change of base not joined, and nothing found says by how much it is off;
  South Africa's of 1965-09 is 21 % low for the one month.

An index has no unit, so in another currency it is the index times the month's
average rate, and only its changes mean anything: a chart draws each line at 100
on the first date all of them have (``plotting.share_curves``). A euro nation's was in its own
currency before 1999: its rate is then that currency's (``OWN_CURRENCY``, the
Federal Reserve's monthly averages, G.5), over its fixed conversion factor; the
program's euro before 1999 is the German mark. The euro area's is in another
currency from 1999 alone. Whether the figures of a nation's early years have been
joined across a new currency, the table does not say; every one is continuous there.
"""

from __future__ import annotations

from io import StringIO

import pandas as pd

from .baked import read_series
from .config import OECD_SHARES_URL, nation_by_key
from .fx import monthly_per_usd
from .http import downloads_of, oecd_get

OECD_BAKED_SOURCE = "oecd"
# The OECD's area of each nation (its key), the euro area's under the European Union's.
AREAS = {
    "cdn": "CAN", "us": "USA", "uk": "GBR", "de": "DEU", "fr": "FRA", "pt": "PRT", "it": "ITA", "es": "ESP", "nl": "NLD", "jp": "JPN",
    "au": "AUS", "fi": "FIN", "ie": "IRL", "dk": "DNK", "no": "NOR", "kr": "KOR", "in": "IND", "cn": "CHN", "mx": "MEX", "za": "ZAF",
    "br": "BRA", "ch": "CHE", "se": "SWE", "nz": "NZL", "is": "ISL", "pl": "POL", "cz": "CZE", "hu": "HUN", "ro": "ROU", "eu": "EA20",
}
# By the month, share prices, an index, no adjustment: the table's dimensions after the area, which is left open.
OECD_SHARES_KEY = ".M.SHARE.IX....."
SHARES_BASE_YEAR = 2015
# The first month drawn of an index whose earlier ones stand on another scale (above), and single months left out.
BEGINS = {"br": pd.Timestamp("1993-01-01"), "in": pd.Timestamp("1973-04-01")}
MISPRINTS = {"za": (pd.Timestamp("1965-09-01"),)}
# The euro nations' own currencies before 1999-01, Germany's mark being the program's euro then: FRED's series, whether it is
# dollars per unit (the Irish pound's), and the units a euro was fixed at (Council Regulation (EC) No 2866/98).
EURO_FROM = pd.Timestamp("1999-01-01")
G5_BAKED_SOURCE = "g5"
OWN_CURRENCY = {
    "fr": ("EXFRUS", False, 6.55957), "it": ("EXITUS", False, 1936.27), "es": ("EXSPUS", False, 166.386), "nl": ("EXNEUS", False, 2.20371),
    "pt": ("EXPOUS", False, 200.482), "fi": ("EXFNUS", False, 5.94573), "ie": ("EXUSIR", True, 0.787564),
}


def shares_download() -> pd.DataFrame:
    """Every nation's index as the OECD publishes it, a column for each of ``AREAS``, by each month's first day; one request (the bake's alone)."""
    with downloads_of("OECD, share prices"):
        return parse_oecd_shares(oecd_get(OECD_SHARES_KEY, url=OECD_SHARES_URL).text)


def parse_oecd_shares(text: str) -> pd.DataFrame:
    """The OECD's answer (``csvfile``) as a column for each of ``AREAS``; raises on another base, a month twice, one missing, or an area gone."""
    rows = pd.read_csv(StringIO(text), dtype=str)
    rows = rows.loc[rows["REF_AREA"].isin(AREAS.values())]
    found = set(rows["MEASURE"] + " " + rows["UNIT_MEASURE"] + " " + rows["FREQ"] + " " + rows["BASE_PER"].fillna(""))
    if found != {f"SHARE IX M {SHARES_BASE_YEAR}"}:
        raise ValueError(f"the OECD's share prices: expected monthly indexes, {SHARES_BASE_YEAR} = 100, found {sorted(found)}")
    if rows.duplicated(["REF_AREA", "TIME_PERIOD"]).any():
        raise ValueError("the OECD's share prices: a month appears twice")
    table = rows.assign(value=rows["OBS_VALUE"].astype(float)).pivot(index="TIME_PERIOD", columns="REF_AREA", values="value")
    table.index = pd.to_datetime(table.index, format="%Y-%m")
    gone = [area for area in AREAS.values() if area not in table]
    if gone:
        raise ValueError(f"the OECD's share prices have no {', '.join(gone)}")
    for area in AREAS.values():
        months = table[area].dropna().index
        if len(months) != len(pd.date_range(months[0], months[-1], freq="MS")):
            raise ValueError(f"the OECD's share prices of {area}: a month is missing")
    return table[list(AREAS.values())].rename_axis(index="date", columns=None)


def published(key: str) -> pd.Series:
    """The index of nation ``key`` as the OECD publishes it, from the bake; raises where it has none."""
    values = read_series(OECD_BAKED_SOURCE, AREAS[key])
    if values is None:
        raise ValueError(f"the share prices of {nation_by_key(key).name if key != 'eu' else 'the euro area'} are not in the program's history, and no drawing asks the OECD for them")
    return values.dropna().rename(None).rename_axis(None)


def share_index(key: str, until: pd.Timestamp | None = None) -> pd.Series:
    """The index of nation ``key`` by the month, without what ``left_out`` names; ``until``, the chart's End: nothing after it."""
    values = published(key)
    values = values.loc[values.index >= BEGINS.get(key, values.index[0])].drop(list(MISPRINTS.get(key, ())), errors="ignore")
    return values if until is None else values.loc[values.index <= until]


def left_out(key: str, start: pd.Timestamp, end: pd.Timestamp) -> str:
    """What a chart from ``start`` to ``end`` leaves out of the published index of nation ``key``, and why, for the log; "" for nothing."""
    first = published(key).index[0]
    if key in BEGINS and start < BEGINS[key] and end >= first:
        return f"from {first:%Y-%m} to {BEGINS[key] - pd.DateOffset(months=1):%Y-%m}, which stand on another scale than those after them"
    months = [f"{month:%Y-%m}" for month in MISPRINTS.get(key, ()) if start <= month <= end]
    return f"of {', '.join(months)}, a misprint of the source's" if months else ""


def _home_per_usd(key: str, months: pd.DatetimeIndex, until: pd.Timestamp | None) -> pd.Series:
    """The units of the currency nation ``key``'s index is in, now, per U.S. dollar in each month: a euro nation's before 1999 from its own currency then, over the euro's fixed factor; the euro area's from 1999 alone."""
    per_usd = monthly_per_usd(nation_by_key(key).currency, months, until)
    if key == "eu":
        return per_usd.where(per_usd.index >= EURO_FROM)
    if key not in OWN_CURRENCY:
        return per_usd
    series, inverted, factor = OWN_CURRENCY[key]
    own = read_series(G5_BAKED_SOURCE, series)
    if own is None:
        raise ValueError(f"the exchange rate {series} is not in the program's history")
    own = (1.0 / own if inverted else own) / factor
    return per_usd.where(per_usd.index >= EURO_FROM, own.reindex(per_usd.index))


def in_currency(key: str, currency: str, until: pd.Timestamp | None = None, *, all_in_one: bool = False) -> pd.Series:
    """The index of nation ``key`` for a holder counting in ``currency`` (a code; a commodity's too): as published in its own, else times the month's average rate, from the first month both are known.

    ``all_in_one``, beside others all in ``currency``: a euro nation's index in EUR goes by its own currency's rate
    against the program's euro of before 1999, the German mark, as every other's does; the euro area's, which had no
    currency then, begins in 1999. As published, a lira's fall would stand as a gain.
    """
    values = share_index(key, until)
    own = currency == nation_by_key(key).currency and not (all_in_one and (key in OWN_CURRENCY or key == "eu"))
    if own or values.empty:
        return values
    return (values * monthly_per_usd(currency, values.index, until) / _home_per_usd(key, values.index, until)).dropna()
