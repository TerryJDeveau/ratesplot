"""Where the value of each nation's listed companies comes from, asked by the bake alone (25.1; ``listed`` reads what it writes).

The market value of the shares listed on exchanges, at the end of each quarter
or year, in the nation's currency. Surveyed 2026-12-29
(``G:\\Research\\Claude\\ratesplot_b122\\listed\\survey.md``; the calls and their
alternatives, ``G:\\Research\\Claude\\ratesplot_b251\\DESIGN.md``). Two ways of
counting, which a nation's file never mixes:

* **By residence**, where the national accounts have it: listed shares (F511)
  issued by the companies resident in the nation, wherever they are listed, a
  liability of the whole economy, not consolidated.

  - **Eighteen nations**: the OECD's financial balance sheets (Table 720), by the
    quarter, and by the year before the quarters begin (from 1995 for most).
    The same as Eurostat's within 0.002 %, and as Statistics Canada's. ⚠
    Ireland's quarters to 2012 are estimates, 0.83 to 1.37 times its own
    years', so its years stand to then. ⚠ Romania's quarters before 2007 and
    Poland's years before 1998 are broken (moves of up to 19 times that no
    share price shows) and are left out. ⚠ Czechia's first quarter, 2004-03, repeats
    the figure of the year's end before it, while its share prices rose by a
    quarter, and is left out; its quarters begin about a fifth lower against
    share prices than its years end. ⚠ Mexico's value is 1.29 to 1.45 times
    that of the companies on its exchange in every year since 2009; of the 4.5
    trillion pesos between them at the end of 2025, 1.8 are the shares of
    listed trusts and holding companies, and the rest is not explained.
  - **The U.S.**: the Federal Reserve's publicly traded equity less the shares of
    exchange-traded and of closed-end funds, which its total counts and which
    themselves hold the companies: 16.4 of 94.7 trillion dollars at 2026-09-30.
    By each fourth quarter from 1945, by the quarter from 1952.
  - **Japan**: the Bank of Japan's flow of funds, by the quarter from 1997-12,
    and each March from 1980.
  - **The European Union**: Eurostat's balance sheets of its 27, by the year from
    2001 (by the quarter it publishes the euro area's alone).

* **By listing**, for eight whose accounts don't give it (``listed.BY_LISTING``):
  the World Bank's yearly figure, from the World Federation of Exchanges, of the
  domestic companies on the nation's exchanges. It is in U.S. dollars, turned
  from each currency at the year's last rate, and is turned back here at the last
  daily rate of the year. ⚠ India's 2018 and 2025 add its two exchanges, on
  both of which most companies are (1.99 times the BSE's own figure, where the
  years between are 0.99), and are left out; a new year of any of the eight
  that parts as far from its share prices stops its bake (``doubted_year``). New
  Zealand's has no 2010 and 2011. ⚠ Australia's years before 1989
  and South Africa's before 1981 jump as no share price does (a third to twice)
  and are left out.

Iceland's is in none of them.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import cache, partial
from io import StringIO

import pandas as pd

from .baked import read_series
from .config import DATE_COLUMN, MILLION, OECD_BALANCE_SHEET_URLS, WORLD_BANK_INDICATOR_URL
from .de_data import EUROSTAT_DATASET_URL, parse_jsonstat
from .equities import share_index
from .frames import at_quarter_end
from .fx import FX_BRL_PER_USD, FX_CHF_PER_USD, FX_CNY_PER_USD, FX_INR_PER_USD, FX_KRW_PER_USD, FX_USD_PER_AUD, FX_USD_PER_NZD, FX_ZAR_PER_USD
from .http import de_get, fetch_fred_csv, oecd_get, qpsd_get
from .jp_data import boj_download
from .revenue_sources import joined
from .us_data import FRED_BAKED_SOURCE

# The OECD's code of each nation read from its balance sheets.
OECD_NATIONS_READ = {
    "cdn": "CAN", "uk": "GBR", "de": "DEU", "fr": "FRA", "pt": "PRT", "it": "ITA", "es": "ESP", "nl": "NLD", "fi": "FIN", "ie": "IRL",
    "dk": "DNK", "no": "NOR", "mx": "MEX", "se": "SWE", "pl": "POL", "cz": "CZE", "hu": "HUN", "ro": "ROU",
}
# One figure of the table: the whole economy's liability of listed shares, a stock at the period's end, not consolidated, in the
# nation's currency. The dimensions in the table's order: frequency, adjustment, area, its counterpart's, sector, its counterpart's,
# consolidation, liability, stock, instrument, maturity, unit, currency, valuation, price base, transformation, table, debt breakdown.
_OECD_KEY = "{frequency}.N.{nations}.W.S1.S1.N.L.LE.F511._Z.XDC._T.S.V.N.T0720._Z"
# The first quarter read of a nation whose earlier ones are estimates or broken (above), and its first year.
OECD_QUARTERS_FROM = {"ie": pd.Timestamp("2013-03-31"), "ro": pd.Timestamp("2007-03-31"), "cz": pd.Timestamp("2004-06-30")}
OECD_YEARS_FROM = {"pl": pd.Timestamp("1998-12-31"), "ro": pd.Timestamp("2007-12-31")}
# The Federal Reserve's levels in millions of dollars, through FRED: publicly traded equity, and the funds' shares in it.
US_TRADED = "BOGZ1LM883164115Q"
US_FUNDS = ("BOGZ1LM564090005Q", "BOGZ1LM554090005Q")
# The Bank of Japan's flow of funds, listed shares as a liability of every sector: by the quarter, and each March.
JP_DATABASE, JP_QUARTERS, JP_MARCHES = "FF", "FOF_FFAS700L331", "FOF_FFYS700L331"
_JP_UNIT = 100 * MILLION
EU_DATASET = "nasa_10_f_bs"
# The World Bank's indicator, in U.S. dollars, and of each nation its code, its currency's daily rate at FRED and whether that is in dollars per unit.
WORLD_BANK_INDICATOR = "CM.MKT.LCAP.CD"
WORLD_BANK_NATIONS_READ = {
    "au": ("AUS", FX_USD_PER_AUD, True), "kr": ("KOR", FX_KRW_PER_USD, False), "in": ("IND", FX_INR_PER_USD, False),
    "cn": ("CHN", FX_CNY_PER_USD, False), "za": ("ZAF", FX_ZAR_PER_USD, False), "br": ("BRA", FX_BRL_PER_USD, False),
    "ch": ("CHE", FX_CHF_PER_USD, False), "nz": ("NZL", FX_USD_PER_NZD, True),
}
WORLD_BANK_FROM = {"au": 1989, "za": 1981}
WORLD_BANK_YEARS_LEFT_OUT = {"in": (2018, 2025)}
# A new year whose value has moved this many times as far as the nation's share prices, either way, is not baked until it has been looked at: India's
# doubled years stand at about twice (its 2025 at 2.06), and the largest true move of the eight nations' years at 1.45 but for China's of 2007 (1.66).
_DOUBTED_MOVE = 1.6


# ---------------------------------------------------------------------------
# The sources, each answer kept for the run
# ---------------------------------------------------------------------------


@cache
def _oecd(frequency: str) -> dict[str, pd.Series]:
    key = _OECD_KEY.format(frequency=frequency, nations="+".join(OECD_NATIONS_READ.values()))
    return parse_oecd_listed(oecd_get(key, url=OECD_BALANCE_SHEET_URLS[frequency]).text)


def parse_oecd_listed(text: str) -> dict[str, pd.Series]:
    """The listed shares of an answer of the OECD's Table 720 (``csvfile``) by nation's code, in the nation's currency, dated by each period's last day; anything but millions of national currency of that one figure raises."""
    rows = pd.read_csv(StringIO(text), dtype=str)
    found = {tuple(row) for row in rows[["SECTOR", "ACCOUNTING_ENTRY", "TRANSACTION", "INSTR_ASSET", "UNIT_MEASURE", "UNIT_MULT"]].drop_duplicates().to_numpy()}
    if found != {("S1", "L", "LE", "F511", "XDC", "6")}:
        raise ValueError(f"the OECD's balance sheets: expected the listed shares of the whole economy in millions of national currency, found {sorted(found)}")
    if rows.duplicated(["REF_AREA", "TIME_PERIOD"]).any():
        raise ValueError("the OECD's balance sheets: a period appears twice")
    answer = {}
    for nation, group in rows.groupby("REF_AREA"):
        values = pd.to_numeric(group["OBS_VALUE"], errors="coerce").to_numpy(dtype=float) * MILLION
        frequency = "Q" if "-Q" in group["TIME_PERIOD"].iloc[0] else "Y"
        days = pd.PeriodIndex(group["TIME_PERIOD"].str.replace("-", ""), freq=frequency).end_time.normalize()
        answer[nation] = pd.Series(values, index=pd.DatetimeIndex(days, name=DATE_COLUMN)).dropna().sort_index()
    return answer


def _from_oecd(key: str) -> pd.Series:
    """A nation's quarters, with its years before the first of them."""
    nation = OECD_NATIONS_READ[key]
    quarters, years = _oecd("Q")[nation], _oecd("A").get(nation, pd.Series(dtype=float, index=pd.DatetimeIndex([], name=DATE_COLUMN)))
    quarters = quarters.loc[OECD_QUARTERS_FROM.get(key, quarters.index[0]):]
    years = years.loc[years.index >= OECD_YEARS_FROM.get(key, pd.Timestamp.min)]
    return pd.concat([years.loc[years.index < quarters.index[0]], quarters])


def _fred(code: str) -> pd.Series:
    values = fetch_fred_csv(code).set_index(DATE_COLUMN)[code].astype(float).dropna() * MILLION
    return values.set_axis(pd.DatetimeIndex(at_quarter_end(pd.DatetimeIndex(values.index)), name=DATE_COLUMN))


def _united_states() -> pd.Series:
    traded, funds = _fred(US_TRADED), [_fred(code) for code in US_FUNDS]
    for code, shares in zip(US_FUNDS, funds):
        if shares.index[-1] < traded.index[-1]:  # the funds' shares are in the total: without them the last figures would jump
            traded = traded.loc[:shares.index[-1]]
            print(f"  Note: FRED {code} ends at {shares.index[-1]:%Y-%m-%d}, before the total does; the later figures wait for it.")
    return traded - sum(shares.reindex(traded.index).fillna(0.0) for shares in funds)


def _japan() -> pd.Series:
    return joined(boj_download(JP_DATABASE, [JP_MARCHES])[JP_MARCHES], boj_download(JP_DATABASE, [JP_QUARTERS])[JP_QUARTERS]) * _JP_UNIT


def _european_union() -> pd.Series:
    params = {"geo": "EU27_2020", "unit": "MIO_EUR", "sector": "S1", "finpos": "LIAB", "na_item": "F511", "co_nco": "NCO"}
    return parse_jsonstat(de_get(EUROSTAT_DATASET_URL.format(dataset=EU_DATASET), params).json(), "MIO_EUR").dropna() * MILLION


@cache
def _world_bank() -> dict[str, pd.Series]:
    countries = ";".join(code for code, _rate, _inverted in WORLD_BANK_NATIONS_READ.values())
    return parse_world_bank(qpsd_get(WORLD_BANK_INDICATOR_URL.format(countries=countries, indicator=WORLD_BANK_INDICATOR)).json())


def parse_world_bank(answer: list) -> dict[str, pd.Series]:
    """An answer of the World Bank's indicators by nation's code: U.S. dollars by the year; one of another indicator, or not whole, raises."""
    if not isinstance(answer, list) or len(answer) != 2 or not answer[1]:
        raise ValueError(f"the World Bank gave no figures: {str(answer)[:200]}")
    head, rows = answer
    if head["pages"] != 1 or {row["indicator"]["id"] for row in rows} != {WORLD_BANK_INDICATOR}:
        raise ValueError(f"the World Bank's answer is not {WORLD_BANK_INDICATOR} in one page: {str(head)[:200]}")
    found: dict[str, dict[int, float]] = {}
    for row in rows:
        if row["value"] is not None:
            found.setdefault(row["countryiso3code"], {})[int(row["date"])] = float(row["value"])
    return {nation: pd.Series(years, dtype=float).sort_index() for nation, years in found.items()}


def _year_ends_per_usd(code: str, inverted: bool) -> pd.Series:
    """The units of a currency per U.S. dollar on the last day of each year FRED gives one for in December, from its bake, by the year."""
    daily = read_series(FRED_BAKED_SOURCE, code)
    if daily is None:
        raise ValueError(f"FRED {code} is not in the program's history: bake it first (--only fred)")
    december = daily.dropna().loc[lambda values: values.index.month == 12]
    last = december.groupby(december.index.year).last()
    # This year's December while it runs is no year's end.
    last = last.loc[last.index < pd.Timestamp.today().year]
    return 1.0 / last if inverted else last


def _from_world_bank(key: str) -> pd.Series:
    code, rate, inverted = WORLD_BANK_NATIONS_READ[key]
    dollars = _world_bank()[code]
    dollars = dollars.loc[dollars.index >= WORLD_BANK_FROM.get(key, dollars.index[0])].drop(list(WORLD_BANK_YEARS_LEFT_OUT.get(key, ())), errors="ignore")
    own = (dollars * _year_ends_per_usd(rate, inverted)).dropna()
    return own.set_axis(pd.DatetimeIndex([pd.Timestamp(year, 12, 31) for year in own.index], name=DATE_COLUMN))


def doubted_year(key: str, values: pd.Series, held: pd.Series | None) -> str:
    """Why a year of ``values`` later than the last of ``held``, the file as it stands, should be looked at before it is drawn (``_DOUBTED_MOVE``), or "": for the nations read from the World Bank, whose India has twice come with both its exchanges added.

    The daily job then keeps the file and is marked failed, day after day, until the year is
    either left out by name (``WORLD_BANK_YEARS_LEFT_OUT``) or found true.
    """
    if key not in WORLD_BANK_NATIONS_READ or held is None:
        return ""
    prices = share_index(key)
    prices = prices.loc[prices.index.month == 12]
    prices = prices.set_axis(prices.index.year)
    for when in values.index[values.index > held.index[-1]]:
        before = values.index[values.index < when][-1]
        if not {when.year, before.year} <= set(prices.index):
            return f"its share prices of December {when.year} are not known yet, to hold its new figure against"
        move = (values[when] / values[before]) / (prices[when.year] / prices[before.year])
        if not 1.0 / _DOUBTED_MOVE < move < _DOUBTED_MOVE:
            return f"its figure for {when.year} has moved {move:.2f} times as far as its share prices since {before.year}: both of a nation's exchanges added, or another fault? To be looked at before it is drawn"
    return ""


# ---------------------------------------------------------------------------
# Every nation's
# ---------------------------------------------------------------------------

_SOURCE_WORDS = {
    "oecd": "the OECD, Financial balance sheets, non-consolidated (Table 720), listed shares (F511), a liability of the total economy (S1),\n"
            "https://data-explorer.oecd.org/: the companies resident in the nation, by the quarter, before the quarters by the year",
    "us": f"the Board of Governors of the Federal Reserve System, Financial Accounts of the United States, by FRED: {US_TRADED} less {' and '.join(US_FUNDS)},\n"
          "publicly traded equity less the shares of exchange-traded and of closed-end funds; a sum worked out by RatesPlot",
    "jp": f"the Bank of Japan, Flow of Funds, listed shares, liabilities of all sectors: {JP_QUARTERS}, and each March's end before it {JP_MARCHES}",
    "eu": f"Eurostat, {EU_DATASET}, EU27_2020, listed shares (F511), liabilities of the total economy (S1), not consolidated, by the year",
    "worldbank": f"the World Bank, {WORLD_BANK_INDICATOR} (from the World Federation of Exchanges; CC BY 4.0): the domestic companies on the nation's\n"
                 "exchanges, by the year, turned from U.S. dollars into the nation's currency by RatesPlot at the last daily rate of the year (FRED)",
}


def _readers() -> dict[str, tuple[Callable[[], pd.Series], str]]:
    """Each nation -> how the value of its listed companies is worked out, and the source's words."""
    found = {key: (partial(_from_oecd, key), _SOURCE_WORDS["oecd"]) for key in OECD_NATIONS_READ}
    found |= {"us": (_united_states, _SOURCE_WORDS["us"]), "jp": (_japan, _SOURCE_WORDS["jp"]), "eu": (_european_union, _SOURCE_WORDS["eu"])}
    return found | {key: (partial(_from_world_bank, key), _SOURCE_WORDS["worldbank"]) for key in WORLD_BANK_NATIONS_READ}


LISTED_READERS = _readers()


def forget_answers() -> None:
    """Ask the sources again at the next reading (each answer is kept for a run of the bake)."""
    _oecd.cache_clear()
    _world_bank.cache_clear()
