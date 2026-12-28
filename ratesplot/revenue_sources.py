"""Where each nation's government revenue comes from, asked by the bake alone (batch 58.1; ``revenue`` reads what it writes).

``revenue_series`` works out, for each nation and level of government, the
revenue of the twelve months to each date, in the nation's currency. Surveyed
2026-12-28 (``G:\\Research\\Claude\\ratesplot_b581``: ``DESIGN.md``, the probes and
what they found):

* **The U.S.**: the Bureau of Economic Analysis's total receipts, on FRED, by the
  quarter from 1947 at annual rates (the mean of four is the year's) and by the
  year from 1929: the federal government's, state and local governments'
  together, consolidated, and all three's. State and local apart by the year
  alone, from 1959. ⚠ ``W070RC1Q027SBEA`` is state and local *tax* receipts,
  two thirds of the whole.
* **Canada**: Statistics Canada's table 10-10-0015 from 1990, the table its debt
  and interest are read from, and before it 36-10-0477, from 1961, both by the
  quarter, unadjusted (within 0.4 % of each other where they overlap; local
  government's 4 % at 1990, 10 % now). Non-federal: 36-10-0477 throughout, the
  only one of the two that says what each level pays the other.
* **The UK**: the ONS's public sector finances, by the quarter: general and
  central government's current receipts from 1946; local government's total
  revenue, from 1997, whose grants from central government its "current
  receipts" leave out (69 billion pounds against 244 in 2025).
* **Germany, the euro nations, Denmark, Norway, Sweden, Switzerland, Iceland,
  Poland, Czechia, Hungary, Romania and the European Union**: Eurostat's
  quarters (``gov_10q_ggnfa``), general government's for all and the levels' for
  some, and its years (``gov_10a_main``), from 1995, before them and where there
  are none. A level that is two together is their sum less the current and
  capital transfers each pays the other, by the year. Denmark's end in 2023;
  after it the IMF's, times the ratio of the two in the last year both have,
  and the whole then by the year (``_with_later_years``).
* **Japan, South Korea, Australia, Mexico**: the OECD's annual government
  accounts (Table 12), but South Korea's central government's: its debt and
  interest are the IMF's ``S1321``, its social security funds in it, so its
  revenue is that sector's too (676 trillion won in 2024; the OECD's ``S1311``,
  without them, 430). ⚠ The year a figure is of differs: Japan's general
  government's is the calendar year and its levels' the fiscal year from April
  (its taxes by level do not add up to the total's, as every other nation's do);
  Australia's is the year from 1 July of the year named. Japan's before 2005
  are the IMF's.
* **New Zealand, South Africa, China, Brazil, India**: the IMF's Government
  Finance Statistics, dated as those nations' readers date their interest;
  India's general government's is of its World Economic Outlook, which holds
  forecasts: cut at the last fiscal year ended seven months ago, by when the
  October edition has replaced April's forecast of it. Its central government's
  is cut at 2018-19 (``INDIA_CENTRAL_TO``). New Zealand's years the IMF has
  not (its general government's before 2009, its levels' in the 1990s) are the
  OECD's, of years to 31 March (the two within 6 % in most years).
"""

from __future__ import annotations

from collections.abc import Callable
from functools import cache

import pandas as pd

from .cdn_data import statcan_wds_vectors
from .config import DATE_COLUMN, GENERAL_LEVEL, ONS_TIMESERIES_URL, MILLION, BILLION
from .de_data import EUROSTAT_DATASET_URL, parse_jsonstat
from .http import de_get, fetch_fred_csv, oecd_get, uk_get
from .imf_data import IMF_FINANCE_IN_YEAR_FLOW, IMF_OPERATIONS_FLOW, IMF_OUTLOOK_FLOW, imf_download
from .kr_data import KR_LEVEL_SECTORS

# FRED's codes of the U.S. levels: by the quarter, and by the year before it or alone.
US_QUARTERS = {GENERAL_LEVEL: "W066RC1Q027SBEA", "f": "W018RC1Q027SBEA", "n": "W077RC1Q027SBEA"}
US_YEARS = {GENERAL_LEVEL: "W066RC1A027NBEA", "f": "W018RC1A027NBEA", "n": "W077RC1A027NBEA", "p": "W762RC1A027NBEA", "m": "W862RC1A027NBEA"}
# Statistics Canada's vectors: 10-10-0015's, 36-10-0477's, and what provincial and local governments pay each other in it.
CDN_QUARTERS = {GENERAL_LEVEL: "v52530996", "f": "v52531053", "p": "v52531110", "m": "v52531167"}
CDN_OLDER_QUARTERS = {GENERAL_LEVEL: "v62425912", "f": "v62425956", "p": "v62426089", "m": "v62426145"}
CDN_PAID_TO_EACH_OTHER = ("v62426104", "v62426114", "v62426161", "v62426176")
UK_QUARTERS = {GENERAL_LEVEL: "ANBY", "f": "ANBV", "m": "MSE4"}
# The nations read from Eurostat, by its codes, and those with a state level.
EUROSTAT_NATIONS_READ = {
    "de": "DE", "fr": "FR", "pt": "PT", "it": "IT", "es": "ES", "nl": "NL", "fi": "FI", "ie": "IE", "dk": "DK", "no": "NO",
    "ch": "CH", "se": "SE", "is": "IS", "pl": "PL", "cz": "CZ", "hu": "HU", "ro": "RO", "eu": "EU27_2020",
}
_STATE_LEVEL = ("de", "es", "ch", "eu")
_SECTORS = {GENERAL_LEVEL: "S13", "f": "S1311", "p": "S1312", "m": "S1313"}
# What a level pays the other of a pair: current and capital transfers.
_PAID_ITEMS = ("D7PAY_{}", "D9PAY_{}")
OECD_NATIONS_READ = {"jp": ("JPN", "f", "m"), "kr": ("KOR", "f", "m"), "au": ("AUS", "f", "n"), "mx": ("MEX", "f", "p")}
OECD_KEY = "A.JPN+KOR+AUS+MEX+NZL.S13+S1311+S1312+S1313...OTR......."
_GFS_KEY = "{nation}.{sector}.G1.G1_T.XDC.A"
_GRANTS_PAID_KEY = "{nation}.{sector}.G2M.G26_S13U_T.XDC.A"
# A fiscal year ends this long after the calendar year it is named by: Japan's, South Africa's and India's on 31 March.
_FROM_APRIL = pd.offsets.QuarterEnd(1)
_FROM_JULY = pd.offsets.QuarterEnd(2)
# India's central government's last figure on one basis. The IMF's one later figure, for 2022-23, is of revenue without the
# states' share of the taxes, which the years to 2018-19 hold: 24.95 trillion rupees for 2018-19, 24.51 for 2022-23, while
# general government's rose from 37.7 to 54.1 (its tax line fell from 22.7 to 18.1). Joined, debt over it leapt from 376 % to 637 %.
INDIA_CENTRAL_TO = pd.Timestamp("2019-03-31")


def over_twelve_months(quarters: pd.Series) -> pd.Series:
    """Each quarter's figure with the three before it, dated by its last day; none where one of the four is missing."""
    known = quarters.dropna()
    known = known.set_axis(pd.PeriodIndex(known.index, freq="Q"))
    whole = known.reindex(pd.period_range(known.index[0], known.index[-1], freq="Q"))
    summed = whole.rolling(4).sum().dropna()
    return summed.set_axis(pd.DatetimeIndex(summed.index.end_time.normalize(), name=DATE_COLUMN))


def joined(older: pd.Series, newer: pd.Series) -> pd.Series:
    """``newer``, with ``older``'s figures before its first and, where it has a gap of over a year, in the gap."""
    newer = newer.dropna()
    ends = newer.index
    # The newer's figures on either side of each of the older's: a gap, where they are over a year apart.
    after = ends.searchsorted(older.index).clip(1, len(ends) - 1)
    in_gap = (ends[after] - ends[after - 1] > pd.Timedelta(days=370)) & ~older.index.isin(ends) & (older.index > ends[0]) & (older.index < ends[-1])
    return pd.concat([older.loc[(older.index < ends[0]) | in_gap], newer]).sort_index()


def _by_year_end(years: pd.Series, after: pd.DateOffset | None = None) -> pd.Series:
    """Yearly figures dated by the last day of the year each is named by, or of the fiscal year that ends ``after`` it."""
    days = pd.DatetimeIndex(pd.PeriodIndex(years.index, freq="Y").end_time.normalize())
    return years.set_axis(pd.DatetimeIndex(days if after is None else days + after, name=DATE_COLUMN)).dropna()


# ---------------------------------------------------------------------------
# The sources, each answer kept for the run
# ---------------------------------------------------------------------------


def _fred(code: str) -> pd.Series:
    return pd.to_numeric(fetch_fred_csv(code).set_index(DATE_COLUMN)[code], errors="coerce").dropna() * BILLION


def _united_states(letter: str) -> pd.Series:
    years = _by_year_end(_fred(US_YEARS[letter]))
    if letter not in US_QUARTERS:
        return years
    # At annual rates: a quarter of each is the quarter's own.
    return joined(years, over_twelve_months(_fred(US_QUARTERS[letter]) / 4))


@cache
def _canadian_vectors() -> pd.DataFrame:
    vectors = [*CDN_QUARTERS.values(), *CDN_OLDER_QUARTERS.values(), *CDN_PAID_TO_EACH_OTHER]
    frame = statcan_wds_vectors(vectors, latest_n=1000)
    missing = [vector for vector in vectors if vector not in frame.columns]
    if missing:
        raise ValueError(f"Statistics Canada gave no values of {', '.join(missing)}")
    return frame * MILLION


def _canada(letter: str) -> pd.Series:
    frame = _canadian_vectors()
    if letter == "n":
        apart = frame[CDN_OLDER_QUARTERS["p"]] + frame[CDN_OLDER_QUARTERS["m"]]
        return over_twelve_months(apart - frame[list(CDN_PAID_TO_EACH_OTHER)].sum(axis=1, min_count=1).fillna(0.0))
    return joined(over_twelve_months(frame[CDN_OLDER_QUARTERS[letter]]), over_twelve_months(frame[CDN_QUARTERS[letter]]))


def _united_kingdom(letter: str) -> pd.Series:
    code = UK_QUARTERS[letter]
    path = f"/economy/governmentpublicsectorandtaxes/publicsectorfinance/timeseries/{code.lower()}/pusf"
    answer = uk_get(ONS_TIMESERIES_URL.format(path=path)).json()
    unit = str(answer.get("description", {}).get("unit", "")).strip()
    if unit != "m":
        raise ValueError(f"ONS {code}: expected the unit 'm', millions of pounds, found {unit!r}")
    rows = {pd.Period(row["date"].replace(" ", ""), freq="Q").end_time.normalize(): float(row["value"]) for row in answer["quarters"] if str(row["value"]).strip()}
    return over_twelve_months(pd.Series(rows, dtype=float) * MILLION)


@cache
def _eurostat(dataset: str, geo: str) -> dict:
    params: dict = {"geo": geo, "unit": "MIO_EUR" if geo == "EU27_2020" else "MIO_NAC", "sector": tuple(_SECTORS.values())}
    if dataset == "gov_10q_ggnfa":
        params |= {"na_item": "TR", "s_adj": "NSA"}
    else:
        paid = [item.format(sector) for item in _PAID_ITEMS for sector in ("S1312", "S1313")]
        params |= {"na_item": ("TR", *paid)}
    return de_get(EUROSTAT_DATASET_URL.format(dataset=dataset), params).json()


def _eurostat_values(dataset: str, geo: str, letter: str, item: str = "TR") -> pd.Series:
    """One series of ``dataset``, in the currency, or an empty one where it has none."""
    answer = _eurostat(dataset, geo)
    chosen = {"sector": _SECTORS[letter]} | ({"na_item": item} if dataset == "gov_10a_main" else {})
    held = {name: list(answer["dimension"][name]["category"]["index"]) for name in chosen if name in answer.get("dimension", {})}
    if any(category not in held.get(name, ()) for name, category in chosen.items()):
        return pd.Series(dtype=float, index=pd.DatetimeIndex([], name=DATE_COLUMN))
    return parse_jsonstat(answer, "MIO_EUR" if geo == "EU27_2020" else "MIO_NAC", **chosen) * MILLION


def _european(key: str, letter: str) -> pd.Series:
    geo = EUROSTAT_NATIONS_READ[key]
    if letter == "n":
        both = _eurostat_values("gov_10a_main", geo, "p") + _eurostat_values("gov_10a_main", geo, "m")
        paid = [_eurostat_values("gov_10a_main", geo, payer, item.format(_SECTORS[paid])) for payer, paid in (("p", "m"), ("m", "p")) for item in _PAID_ITEMS]
        between = pd.concat([part for part in paid if len(part)], axis=1).sum(axis=1)
        return both.dropna() - between.reindex(both.dropna().index).fillna(0.0)
    years = _eurostat_values("gov_10a_main", geo, letter)
    quarters = _eurostat_values("gov_10q_ggnfa", geo, letter)
    known = joined(years, over_twelve_months(quarters)) if len(quarters) >= 8 else years.dropna()
    return known if key != "dk" else _with_later_years(known, letter)


def _with_later_years(known: pd.Series, letter: str) -> pd.Series:
    """Denmark's years after Eurostat's last (2023, but local government's): the IMF's, times the ratio of the two in the last year both have."""
    sector = {GENERAL_LEVEL: "S13", "f": "S1321", "m": "S1313MIXED"}[letter]
    imf = _gfs("DNK", sector)
    years = known.loc[(known.index.month == 12) & known.index.isin(imf.index)]
    last = years.index[-1]
    later = imf.loc[imf.index > last] * (years.iloc[-1] / imf.loc[last])
    later = later.loc[~later.index.isin(known.index)]
    # With a year added, by the year throughout: a series by the quarter is carried past its last figure for a year alone, and
    # one by the year for two and a half (``latest._yearly``, which goes by its last three).
    return pd.concat([known.loc[known.index.month == 12], later]).sort_index() if len(later) else known


@cache
def _oecd() -> dict[tuple[str, str], pd.Series]:
    return parse_oecd_revenue(oecd_get(OECD_KEY).text)


def parse_oecd_revenue(text: str) -> dict[tuple[str, str], pd.Series]:
    """Total government revenue of an OECD answer (Table 12, ``csvfile``), by nation and sector, in the nation's currency, dated by the year named; another unit raises."""
    from io import StringIO

    rows = pd.read_csv(StringIO(text), dtype=str)
    rows = rows.loc[(rows["TRANSACTION"] == "OTR") & (rows["PRICE_BASE"] == "V")]
    if set(rows["UNIT_MEASURE"]) != {"XDC"} or set(rows["UNIT_MULT"]) != {"6"}:
        raise ValueError(f"the OECD's revenue: expected millions of national currency, found {sorted(set(rows['UNIT_MEASURE'] + ' ' + rows['UNIT_MULT']))}")
    found = {}
    for key, group in rows.groupby(["REF_AREA", "SECTOR"]):
        values = pd.to_numeric(group.set_index("TIME_PERIOD")["OBS_VALUE"], errors="coerce").dropna() * MILLION
        if values.index.duplicated().any():
            raise ValueError(f"the OECD's revenue of {key}: a year appears twice")
        found[key] = _by_year_end(values.sort_index())
    return found


def _oecd_nation(key: str, letter: str) -> pd.Series:
    nation = OECD_NATIONS_READ[key][0]
    if key == "kr" and letter == "f":  # the sector its debt and interest are of (``kr_data.KR_LEVEL_SECTORS``)
        return _gfs("KOR", KR_LEVEL_SECTORS[letter])
    answer = _oecd()
    if key == "au":
        # Its S1312 is state and local governments together.
        return _shifted(answer[nation, {GENERAL_LEVEL: "S13", "f": "S1311", "n": "S1312"}[letter]], _FROM_JULY)
    if key == "mx" and letter == "p":  # states and municipalities together
        both = (answer[nation, "S1312"] + answer[nation, "S1313"]).dropna()
        return (both - _paid_between("MEX", both.index)).dropna()
    values = answer[nation, _SECTORS[letter]]
    if key != "jp":
        return values
    if letter != GENERAL_LEVEL:
        values = _shifted(values, _FROM_APRIL)
    if letter == "f":
        return values
    older = _gfs("JPN", {GENERAL_LEVEL: "S13", "m": "S1313MIXED"}[letter])
    return joined(older if letter == GENERAL_LEVEL else _shifted(older, _FROM_APRIL), values)


def _shifted(years: pd.Series, after: pd.DateOffset) -> pd.Series:
    return years.set_axis(pd.DatetimeIndex(years.index + after, name=DATE_COLUMN))


@cache
def _gfs_answer(nation: str, sectors: tuple[str, ...]) -> pd.DataFrame:
    return imf_download(IMF_OPERATIONS_FLOW, [_GFS_KEY.format(nation=nation, sector=sector) for sector in sectors])


_GFS_SECTORS = {
    "DNK": ("S13", "S1321", "S1313MIXED"), "KOR": ("S1321",), "JPN": ("S13", "S1313MIXED"), "NZL": ("S13", "S1321", "S1313MIXED"),
    "ZAF": ("S13", "S1311B", "S1321"), "CHN": ("S13", "S1311B", "S1313MIXED"), "IND": ("S1311B", "S1312MIXED"), "BRA": ("S1312MIXED", "S1313MIXED"),
}


def _gfs(nation: str, sector: str) -> pd.Series:
    """The IMF's yearly revenue of one sector, in the currency, dated by the last day of the year named."""
    return _gfs_answer(nation, _GFS_SECTORS[nation])[_GFS_KEY.format(nation=nation, sector=sector)].dropna()


def _paid_between(nation: str, days: pd.DatetimeIndex) -> pd.Series:
    """What the states and municipalities of ``nation`` pay other governments, by the IMF, on ``days``: almost all of it the states' to their municipalities."""
    keys = [_GRANTS_PAID_KEY.format(nation=nation, sector=sector) for sector in ("S1312MIXED", "S1313MIXED")]
    paid = imf_download(IMF_OPERATIONS_FLOW, keys).sum(axis=1, min_count=1)
    share = paid.reindex(days).dropna()
    if len(share) and days[-1] > share.index[-1]:
        # A year the IMF hasn't yet: what was paid the year before.
        share = share.reindex(days[days >= share.index[0]]).ffill(limit=2)
    return share


def _imf_nation(key: str, letter: str) -> pd.Series:
    from .nz_data import _at_fiscal_years_end

    if key == "nz":
        own = _at_fiscal_years_end(_gfs("NZL", {GENERAL_LEVEL: "S13", "f": "S1321", "m": "S1313MIXED"}[letter]))
        return joined(_shifted(_oecd()["NZL", _SECTORS[letter]], _FROM_APRIL), own)
    if key == "za":  # the national government's, budgetary central government's before its central government's own
        years = _gfs("ZAF", "S13") if letter == GENERAL_LEVEL else joined(_gfs("ZAF", "S1321"), _gfs("ZAF", "S1311B"))
        return _shifted(years, _FROM_APRIL)
    if key == "cn":
        return _gfs("CHN", {GENERAL_LEVEL: "S13", "f": "S1311B", "m": "S1313MIXED"}[letter])
    if key == "in":
        if letter != GENERAL_LEVEL:
            levels = _shifted(_gfs("IND", {"f": "S1311B", "p": "S1312MIXED"}[letter]), _FROM_APRIL)
            return levels.loc[:INDIA_CENTRAL_TO] if letter == "f" else levels
        years = _shifted(imf_download(IMF_OUTLOOK_FLOW, ["IND.GGR.A"])["IND.GGR.A"].dropna(), _FROM_APRIL)
        return years.loc[years.index < pd.Timestamp.today().normalize() - pd.DateOffset(months=7)]
    assert key == "br", key
    if letter == "p":
        both = (_gfs("BRA", "S1312MIXED") + _gfs("BRA", "S1313MIXED")).dropna()
        return (both - _paid_between("BRA", both.index)).dropna()
    quarters = f"BRA.SOO.{ {GENERAL_LEVEL: 'S13', 'f': 'S1311B'}[letter] }.G1_T_XDC.Q".replace(" ", "")
    return over_twelve_months(imf_download(IMF_FINANCE_IN_YEAR_FLOW, [quarters])[quarters])


# ---------------------------------------------------------------------------
# Every series
# ---------------------------------------------------------------------------

_IMF_NATIONS = {"nz": ("f", "m"), "za": ("f",), "cn": ("f", "m"), "br": ("f", "p"), "in": ("f", "p")}
_SOURCE_WORDS = {
    "us": "the U.S. Bureau of Economic Analysis, total receipts, through FRED",
    "cdn": "Statistics Canada, tables 10-10-0015 and 36-10-0477",
    "uk": "the Office for National Statistics, public sector finances",
    "oecd": "the OECD, annual government non-financial accounts (Table 12)",
    "imf": "the International Monetary Fund, Government Finance Statistics",
    "nz": "the International Monetary Fund, Government Finance Statistics; the years it has not, the OECD's (Table 12)",
    "in": "the International Monetary Fund, World Economic Outlook",
    "eurostat": "Eurostat, gov_10q_ggnfa and gov_10a_main",
}


def _readers() -> dict[tuple[str, str], tuple[Callable[[], pd.Series], str]]:
    """Each nation's level -> how its revenue is worked out, and the source's words."""
    from functools import partial

    found = {("us", letter): (partial(_united_states, letter), _SOURCE_WORDS["us"]) for letter in US_YEARS}
    found |= {("cdn", letter): (partial(_canada, letter), _SOURCE_WORDS["cdn"]) for letter in (*CDN_QUARTERS, "n")}
    found |= {("uk", letter): (partial(_united_kingdom, letter), _SOURCE_WORDS["uk"]) for letter in UK_QUARTERS}
    for key in EUROSTAT_NATIONS_READ:
        letters = (GENERAL_LEVEL, "f", "p", "m", "n") if key in _STATE_LEVEL else (GENERAL_LEVEL, "f", "m")
        words = _SOURCE_WORDS["eurostat"] + ("; after its last, the International Monetary Fund's" if key == "dk" else "")
        found |= {(key, letter): (partial(_european, key, letter), words) for letter in letters}
    for key, (_nation, *letters) in OECD_NATIONS_READ.items():
        words = _SOURCE_WORDS["oecd"] + ("; before 2005 the International Monetary Fund's" if key == "jp" else "")
        found |= {(key, letter): (partial(_oecd_nation, key, letter), _SOURCE_WORDS["imf"] if (key, letter) == ("kr", "f") else words) for letter in (GENERAL_LEVEL, *letters)}
    for key, letters in _IMF_NATIONS.items():
        found |= {(key, letter): (partial(_imf_nation, key, letter), _SOURCE_WORDS["nz" if key == "nz" else "in" if (key, letter) == ("in", GENERAL_LEVEL) else "imf"]) for letter in (GENERAL_LEVEL, *letters)}
    return found


REVENUE_READERS = _readers()


def forget_answers() -> None:
    """Ask the sources again at the next reading (each answer is kept for a run of the bake)."""
    for kept in (_canadian_vectors, _eurostat, _oecd, _gfs_answer):
        kept.cache_clear()
