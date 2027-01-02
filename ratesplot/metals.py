"""Gold, silver, platinum and palladium, priced in U.S. dollars per troy ounce (batch 54.13 and 54.14, 10.0; the last two 56.2 (c), 11.6).

Terry, 2026-12-17: two more bases of the exchange rates compared, "Gold and
Silver (meaning one troy oz in each case)"; 2026-12-18: a chart of each, "the
real price of the metal"; 2026-12-23: "it is prudent to have some overlapping
sources built in as redundancy, in case a source goes down". ``fx`` reads a
metal as a currency of its own (ISO 4217's XAU and XAG, a unit one troy ounce)
from ``prices`` here, so everything a currency can be, a metal can.

Surveyed 2026-12-23 (``G:\\Research\\Claude\\ratesplot_b5413\\metals_sources.md``
holds every measurement below, the terms and the sources ruled out: Kitco and
the LBMA's own files refuse programs, FRED's LBMA series were withdrawn in 2022).

The price of the moment (--cur): ``metal_quotes``.

Each day: Frankfurter (api.frankfurter.dev, no key, its data free to store), a
blend of the daily rates some 17 central banks publish for gold and 11 for
silver. Its dates run a day late: the central banks publish the price of the
day before. So each value is moved to the business day before
(``_as_dated``), and its weekend days, which repeat Friday's, are dropped.
Measured so, each month's mean is within 0.06 % of the World Bank's for gold
from 2017-06, and 0.21 % for silver from 2005 (the median). It is not read
before 2005, where few banks reported (2000: gold 2.7 % low, silver 9 %). Its
newest day is revised for some hours (gold's of 2026-12-22 by 0.1 % the next
evening; none of the 42 days before it), so the bake leaves its last
``UNSETTLED_DAYS`` out. Gold's second is Poland's central bank (``_nbp_gold``:
its gold price, zlotys a gram, over its own dollar rate; 0.47 % from
Frankfurter, the median), asked only when Frankfurter fails, and never baked.
Silver's is Russia's (``_russian``), as platinum's and palladium's is, below
(Terry, 2026-12-28; until 11.7 silver had none, and its line ended at the bake).

Gold from 1979 to 2017-05-26: the Bank of England's database, the London
afternoon price (``BOE_GOLD_SERIES``), a series that has ended.

Each month: the World Bank's commodity prices ("Pink Sheet"), averages dated by
the month's first day: gold 1960 to 1978, silver 1960 to 2004. Any month of it
after the last daily value stands in too, so that a stopped Frankfurter leaves a
monthly line behind it (``_joined``).

Before 1960 gold is at its legal price in the United States, from the Coinage
Act of 1792 (``LEGAL_GOLD``), but from 1862 to 1878, when the paper dollar was
not redeemed in gold, at the pound's fixed gold price times the dollars a pound
cost (the Bank of England's M15; at the par of $4.86 2/3 it gives the legal
$20.67). From 1933-04 to 1934-01 the market stood above the legal price, which
is what is drawn. Silver: the legal $1.2929 from 1792, each year's average of
the NBER's London price (FRED) 1833 to 1899, and the U.S. Geological Survey's
yearly price 1900 to 1959. The NBER's dollars are converted at the par, so they
are multiplied by M15 over it: within 1 % but in the paper dollar's years.

Platinum and palladium (XPT, XPD), measured 2026-12-28
(``G:\\Research\\Claude\\ratesplot_b562c\\DESIGN.md``): each day Frankfurter's too,
moved as gold's are, but from the price of 2008-07-01 alone. From 1999 to that
June it is 2 to 10 % low, Russia's central bank, one of three behind it, having
quoted a buying price well under London's; since then its monthly means are
within 0.15 % (platinum) and 0.16 % (palladium) of the World Bank's and the
IMF's, the median. Before it, by the month: the World Bank's platinum from 1960
and, as it has no palladium, the IMF's from 1992 (``IMF_MONTHS``; its platinum is
the World Bank's to 0.03 %). Nothing older is read. The second daily source of
both, and of silver, is Russia's central bank itself (``_russian``: rubles a gram over
its own dollar rate), asked only when Frankfurter fails, and never baked. It gives a
price under the second weekday after the one it is of, a day later than
Frankfurter does (silver's always, the other two's since about 2022-07; measured
2026-12-28), so its dates are moved a weekday back; it is then 0.61 % (silver),
0.51 % (platinum) and 0.79 % (palladium) from Frankfurter's since 2022-07, the
median. Both have a misprint on 2009-04-09 (platinum
36.162, between 1,153 and 1,202), left out when read (``_misprinted``).
"""

from __future__ import annotations

import functools
import io
import re
from collections.abc import Iterable
from xml.etree import ElementTree

import pandas as pd

from .baked import read_series, with_recent_part
from .config import (
    BANK_OF_RUSSIA_DOLLAR_URL,
    BANK_OF_RUSSIA_METALS_URL,
    DATE_COLUMN,
    FRANKFURTER_URL,
    METAL_NAMES,
    NBP_DOLLAR_URL,
    NBP_GOLD_URL,
    RECENT_PART_UNREVISED,
    WORLD_BANK_COMMODITY_PAGE,
)
from .http import downloads_of, metals_get, warn_once
from .imf_data import IMF_BAKED_SOURCE
from .metal_quotes import MetalQuote
from .uk_archive_data import EMBEDDED_UK_USD_PER_GBP_HISTORY
from .uk_data import BOE_BAKED_SOURCE
from .us_data import fred_series

GRAMS_PER_OUNCE = 31.1034768  # a troy ounce
OUNCES_PER_TONNE = 1_000_000 / GRAMS_PER_OUNCE

FRANKFURTER_BAKED_SOURCE = "frankfurter"
WORLD_BANK_BAKED_SOURCE = "worldbank"
USGS_BAKED_SOURCE = "usgs"
# The first day Frankfurter is read from, by the date it gives: gold after the Bank of England's last day, silver from
# the first year it can be trusted in, platinum and palladium from the first day.
FRANKFURTER_FROM = {
    "XAU": pd.Timestamp("2017-05-30"), "XAG": pd.Timestamp("2005-01-04"), "XPT": pd.Timestamp("2008-07-02"), "XPD": pd.Timestamp("2008-07-02"),
}
# The days up to today the bake leaves out, as Frankfurter still revises them.
UNSETTLED_DAYS = 5
BOE_GOLD_SERIES = "XUDLGPD"
BOE_GOLD_ENDED = pd.Timestamp("2017-05-26")
_LONDON_GOLD_FROM = pd.Timestamp("1979-01-02")  # its first day
_MONTHS_FROM = pd.Timestamp("1960-01-01")  # the World Bank's first month
# The World Bank's columns read, by the commodity's code, each with its unit as the workbook gives it: the metals here, the
# others in ``commodities`` (56.2 (b)).
WORLD_BANK_COLUMNS = {
    "XAU": ("Gold", "($/troy oz)"), "XAG": ("Silver", "($/troy oz)"), "XPT": ("Platinum", "($/troy oz)"), "CPR": ("Copper", "($/mt)"), "WHT": ("Wheat, US HRW", "($/mt)"),
    "RIC": ("Rice, Thai 5%", "($/mt)"), "SOY": ("Soybeans", "($/mt)"), "MAZ": ("Maize", "($/mt)"), "EUG": ("Natural gas, Europe", "($/mmbtu)"),
    "LNG": ("Liquefied natural gas, Japan", "($/mmbtu)"), "HHG": ("Natural gas, US", "($/mmbtu)"),  # the last read to 1996-12 alone (56.5)
    # 56.2 (d). Iron ore's heading says dmtu, a hundredth of a tonne of iron; its figures are from 2006 dollars a dry tonne, before it U.S. cents per 1 % of iron in one (65 in 2005, 90.6 in 2026-11).
    "ALU": ("Aluminum", "($/mt)"), "NKL": ("Nickel", "($/mt)"), "ZNC": ("Zinc", "($/mt)"), "LED": ("Lead", "($/mt)"), "TIN": ("Tin", "($/mt)"),
    "IRO": ("Iron ore, cfr spot", "($/dmtu)"), "COA": ("Coal, Australian", "($/mt)"), "COF": ("Coffee, Arabica", "($/kg)"), "COC": ("Cocoa", "($/kg)"),
    "SUG": ("Sugar, world", "($/kg)"), "CTN": ("Cotton, A Index", "($/kg)"), "BEE": ("Beef **", "($/kg)"),
}
# The metal the World Bank has no price of, by its key in the IMF's commodity prices (``imf_data.IMF_COMMODITY_FLOW``), baked with the IMF's others.
IMF_MONTHS = {"XPD": "G001.PPALLA.USD.M"}
# Russia's central bank's numbers for the metals it is asked for, and for the dollar.
BANK_OF_RUSSIA_CODES = {"XAG": "2", "XPT": "3", "XPD": "4"}
_BANK_OF_RUSSIA_DOLLAR = "R01235"
USGS_SILVER_CODE = "DS140.SILVER"
NBER_SILVER_SERIES = "A04018GB00LONA286NNBR"
NBER_SILVER_ENDED = pd.Timestamp("1933-01-01")
_USGS_SILVER_FROM = pd.Timestamp("1900-01-01")

# The dollar's legal gold, as dollars per troy ounce fine, from the day each act took effect: 24.75 grains to the dollar
# (the Coinage Act of 1792-04-02), 23.2 (the act of 1834-06-28, from 1834-07-31), 23.22 (the act of 1837-01-18), and
# $35 an ounce (the proclamation of 1934-01-31). A troy ounce is 480 grains.
_GRAINS_PER_OUNCE = 480.0
LEGAL_GOLD = (
    (pd.Timestamp("1792-04-02"), _GRAINS_PER_OUNCE / 24.75),
    (pd.Timestamp("1834-07-31"), _GRAINS_PER_OUNCE / 23.2),
    (pd.Timestamp("1837-01-18"), _GRAINS_PER_OUNCE / 23.22),
    (pd.Timestamp("1934-01-31"), 35.0),
)
# The silver dollar of 1792: 371.25 grains fine.
LEGAL_SILVER = ((pd.Timestamp("1792-04-02"), _GRAINS_PER_OUNCE / 371.25),)
# The paper dollar's years: specie payments were suspended at the end of 1861 and resumed on 1879-01-01.
PAPER_DOLLAR = (pd.Timestamp("1862-01-01"), pd.Timestamp("1878-12-01"))
# The pound's: 3 pounds 17 shillings 10 1/2 pence per ounce of standard gold, 11/12 fine; its par with the dollar.
POUNDS_PER_OUNCE = 3.89375 * 12 / 11
DOLLARS_PER_POUND_AT_PAR = 73 / 15
# A price of the moment is left out where it is this many times above or below the last daily one.
_PLAUSIBLE_MOVE = 1.5
# A daily price is taken for a misprint where it is this many times above, or below, both the day before's and the day after's.
_MISPRINT_MOVE = 1.25


# ---------------------------------------------------------------------------
# The sources
# ---------------------------------------------------------------------------


def parse_frankfurter(rows: object, metal: str) -> pd.Series:
    """Frankfurter's answer for one metal in U.S. dollars, by the date it gives, without its weekend days; raises if it is another's."""
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"Frankfurter gave no prices of {metal}")
    found: dict[pd.Timestamp, float] = {}
    for row in rows:
        if row.get("base") != metal or row.get("quote") != "USD":
            raise ValueError(f"expected Frankfurter's {metal} in USD, found {row.get('base')} in {row.get('quote')}")
        day = pd.Timestamp(row["date"])
        if day.weekday() < 5:
            found[day] = float(row["rate"])
    values = pd.Series(found, dtype=float, name=metal).sort_index()
    values.index = pd.DatetimeIndex(values.index, name=DATE_COLUMN)
    if values.empty or not (values > 0).all():
        raise ValueError(f"Frankfurter's prices of {metal} are not usable")
    return values


def frankfurter_download(metal: str, start: pd.Timestamp, end: pd.Timestamp | None = None) -> pd.Series:
    """Ask Frankfurter for ``metal``'s dollar price from ``start`` (to ``end``), by the dates it gives.

    A span beginning on a day without a rate is answered from the day before
    it, so only the days asked for are kept.
    """
    params = {"base": metal, "quotes": "USD", "from": f"{start:%Y-%m-%d}"}
    if end is not None:
        params["to"] = f"{end:%Y-%m-%d}"
    values = parse_frankfurter(metals_get(FRANKFURTER_URL, params).json(), metal)
    return values.loc[start:end]


def _as_dated(values: pd.Series) -> pd.Series:
    """A central bank's daily prices, each moved to the business day before the date it is given under: the day the price is of."""
    return values.set_axis(pd.DatetimeIndex(values.index - pd.offsets.BDay(1), name=DATE_COLUMN))


def _nbp_gold(start: pd.Timestamp) -> pd.Series:
    """Poland's central bank's gold price since ``start``, in U.S. dollars per ounce by its own dollar rate, by the date it gives (as Frankfurter's, a day late).

    Its API answers for 93 days at most: enough, being asked only for the
    days since the bake.
    """
    start = max(start, pd.Timestamp.today().normalize() - pd.Timedelta(days=92))
    span = f"{start:%Y-%m-%d}/{pd.Timestamp.today():%Y-%m-%d}"
    gold = {pd.Timestamp(row["data"]): float(row["cena"]) for row in metals_get(NBP_GOLD_URL.format(span=span), {"format": "json"}).json()}
    dollar = {
        pd.Timestamp(row["effectiveDate"]): float(row["mid"])
        for row in metals_get(NBP_DOLLAR_URL.format(span=span), {"format": "json"}).json()["rates"]
    }
    values = (pd.Series(gold, dtype=float) * GRAMS_PER_OUNCE / pd.Series(dollar, dtype=float)).dropna().sort_index()
    if values.empty:
        raise ValueError("Poland's central bank gave no gold prices")
    return values.rename("XAU").rename_axis(DATE_COLUMN)


def parse_bank_of_russia(content: bytes, value: str, code: str | None = None) -> pd.Series:
    """One series of Russia's central bank's XML: each record's ``value`` ("Buy", "VunitRate"; a comma its decimal mark) by its date, a Saturday's by the Monday after, as Frankfurter dates that price; ``code``, one metal's records alone. No record raises."""
    found = {
        pd.to_datetime(record.get("Date"), format="%d.%m.%Y"): float("".join(record.findtext(value, "").split()).replace(",", "."))
        for record in ElementTree.fromstring(content).iter("Record") if code is None or record.get("Code") == code
    }
    if not found:
        raise ValueError("Russia's central bank gave no prices")
    values = pd.Series(found, dtype=float).sort_index()
    values.index = pd.DatetimeIndex(values.index + pd.offsets.BDay(0), name=DATE_COLUMN)
    return values.loc[~values.index.duplicated(keep="last")]


def _russian(metal: str, start: pd.Timestamp) -> pd.Series:
    """Russia's central bank's price of ``metal`` since ``start``, in U.S. dollars per ounce by its own dollar rate, each dated as Frankfurter dates it, a weekday before the date it is given under."""
    span = {"date_req1": f"{start:%d/%m/%Y}", "date_req2": f"{pd.Timestamp.today():%d/%m/%Y}"}
    rubles = parse_bank_of_russia(metals_get(BANK_OF_RUSSIA_METALS_URL, span).content, "Buy", BANK_OF_RUSSIA_CODES[metal])
    dollar = parse_bank_of_russia(metals_get(BANK_OF_RUSSIA_DOLLAR_URL, span | {"VAL_NM_RQ": _BANK_OF_RUSSIA_DOLLAR}).content, "VunitRate")
    values = (rubles * GRAMS_PER_OUNCE / dollar).dropna()
    if values.empty:
        raise ValueError(f"Russia's central bank gave no price of {METAL_NAMES[metal].lower()} on a day of its dollar rate")
    values = _as_dated(values).loc[start:]
    if values.empty:
        raise ValueError(f"Russia's central bank gave no price of {METAL_NAMES[metal].lower()} since {start:%Y-%m-%d}")
    return values.rename(metal)


def _misprinted(values: pd.Series) -> pd.Series:
    """Which of ``values`` are more than ``_MISPRINT_MOVE`` times above, or below, both the one before and the one after: platinum's and palladium's of 2009-04-09, none of gold's or silver's. The newest is never judged."""
    before, after = values / values.shift(1), values / values.shift(-1)
    return ((before > _MISPRINT_MOVE) & (after > _MISPRINT_MOVE)) | ((before < 1 / _MISPRINT_MOVE) & (after < 1 / _MISPRINT_MOVE))


def misprints(metal: str) -> pd.Series:
    """The daily prices of ``metal`` in its bake that ``prices`` leaves out as misprints, by the day each is of."""
    held = _as_dated(read_series(FRANKFURTER_BAKED_SOURCE, metal).dropna())
    return held.loc[_misprinted(held)]


def _daily(metal: str) -> pd.Series:
    """``metal``'s daily dollar price: Frankfurter's bake and its recent part, that from Poland's central bank (gold) or Russia's (the others) where Frankfurter fails; its misprints left out."""
    name = METAL_NAMES[metal].lower()

    def fetch(start: pd.Timestamp | None) -> pd.Series:
        start = FRANKFURTER_FROM[metal] if start is None else start
        try:
            with downloads_of(f"{name}'s daily price since the bake, Frankfurter"):
                return frankfurter_download(metal, start)
        except Exception as exc:  # noqa: BLE001 - any failure: the second source
            whose = "Poland's" if metal == "XAU" else "Russia's"
            try:
                with downloads_of(f"{name}'s daily price since the bake, {whose} central bank"):
                    values = _nbp_gold(start) if metal == "XAU" else _russian(metal, start)
            except Exception:  # noqa: BLE001 - neither answers: Frankfurter's failure is the one to say
                raise exc from None
            warn_once(f"  Warning: Frankfurter's {name} prices unavailable ({exc}); {whose} central bank's since the last bake.")
            return values

    values = _as_dated(with_recent_part(
        FRANKFURTER_BAKED_SOURCE, metal, f"Frankfurter {metal}", fetch, RECENT_PART_UNREVISED,
    ).dropna())
    return values.loc[~_misprinted(values)]


def world_bank_file_address(page: str) -> str:
    """The address of the World Bank's workbook of monthly prices, on its page of commodity markets (it changes with each edition)."""
    found = re.search(r'href="(https://[^"]*CMO-Historical-Data-Monthly\.xlsx)"', page)
    if found is None:
        raise ValueError("the World Bank's commodity page names no workbook of monthly prices")
    return found.group(1)


def parse_world_bank(content: bytes) -> pd.DataFrame:
    """The World Bank's monthly averages, U.S. dollars per unit, a column for each of ``WORLD_BANK_COLUMNS``, each month dated by its first day; raises if a heading is gone or its unit another."""
    from openpyxl import load_workbook  # only the bake reads it

    rows = list(load_workbook(io.BytesIO(content), read_only=True, data_only=True)["Monthly Prices"].iter_rows(values_only=True))
    names = next((place for place, row in enumerate(rows) if "Gold" in [str(cell).strip() for cell in row]), None)
    if names is None:
        raise ValueError("the World Bank's workbook has no column Gold")
    heads = [str(cell).strip() for cell in rows[names]]
    gone = [name for name, _unit in WORLD_BANK_COLUMNS.values() if name not in heads]
    if gone:
        raise ValueError(f"the World Bank's workbook has no column {', '.join(gone)}")
    columns = {code: heads.index(name) for code, (name, _unit) in WORLD_BANK_COLUMNS.items()}
    units = {code: str(rows[names + 1][place]).strip() for code, place in columns.items()}
    other = [f"{name} in {units[code]}, not {unit}" for code, (name, unit) in WORLD_BANK_COLUMNS.items() if units[code] != unit]
    if other:
        raise ValueError(f"the World Bank gives {'; '.join(other)}")
    found = {
        pd.Timestamp(f"{row[0][:4]}-{row[0][5:]}-01"): [row[place] for place in columns.values()]
        for row in rows[names + 2:] if isinstance(row[0], str) and re.fullmatch(r"\d{4}M\d{2}", row[0])
    }
    frame = pd.DataFrame.from_dict(found, orient="index", columns=list(columns))
    frame = frame.apply(pd.to_numeric, errors="coerce").sort_index()
    frame.index = pd.DatetimeIndex(frame.index, name=DATE_COLUMN)
    return frame


def world_bank_download() -> pd.DataFrame:
    """Every month of the World Bank's prices read (``parse_world_bank``): its page, then the workbook the page names."""
    page = metals_get(WORLD_BANK_COMMODITY_PAGE, page=True).text
    return parse_world_bank(metals_get(world_bank_file_address(page)).content)


def parse_usgs(content: bytes) -> pd.Series:
    """The U.S. Geological Survey's yearly price of a metal (Data Series 140, its unit value in dollars a tonne) in dollars per troy ounce, each year dated by its first day."""
    from openpyxl import load_workbook  # only the bake reads it

    rows = list(load_workbook(io.BytesIO(content), data_only=True).worksheets[0].iter_rows(values_only=True))
    heads = next(row for row in rows if str(row[0]).strip() == "Year")
    place = next(place for place, cell in enumerate(heads) if cell and "nit value ($/t)" in str(cell))
    found = {
        pd.Timestamp(int(row[0]), 1, 1): float(row[place]) / OUNCES_PER_TONNE
        for row in rows if isinstance(row[0], (int, float)) and isinstance(row[place], (int, float))
    }
    return pd.Series(found, dtype=float).sort_index().rename_axis(DATE_COLUMN)


# ---------------------------------------------------------------------------
# The price on every date there is one
# ---------------------------------------------------------------------------


def _by_law(changes: Iterable[tuple[pd.Timestamp, float]]) -> pd.Series:
    """A price set by law, by the day each took effect."""
    changes = tuple(changes)
    return pd.Series([value for _day, value in changes], index=pd.DatetimeIndex([day for day, _value in changes]), dtype=float)


# A month of M15 that is twice what it can have been: 8.92 dollars a pound between 4.88 and 4.84 (``fx.RATE_MISPRINTS`` too).
POUND_MISPRINT = pd.Timestamp("1857-10-01")


@functools.cache
def _dollars_per_pound() -> pd.Series:
    """The Bank of England's M15, monthly from 1791, without its misprint."""
    return pd.Series([value for _date, value in EMBEDDED_UK_USD_PER_GBP_HISTORY],
                     index=pd.DatetimeIndex([date for date, _value in EMBEDDED_UK_USD_PER_GBP_HISTORY]), dtype=float).drop(POUND_MISPRINT)


def _old_gold() -> pd.Series:
    """Gold before 1960: the legal price, but for the paper dollar's years."""
    legal = _by_law(LEGAL_GOLD)
    paper = _dollars_per_pound().loc[PAPER_DOLLAR[0] : PAPER_DOLLAR[1]] * POUNDS_PER_OUNCE
    resumed = pd.Series([legal.asof(paper.index[-1])], index=pd.DatetimeIndex([paper.index[-1] + pd.DateOffset(months=1)]))
    return pd.concat([legal, paper, resumed]).sort_index()


def _old_silver() -> pd.Series:
    """Silver before 1960: the legal price, the NBER's yearly average at the dollar's own rate, then the U.S. Geological Survey's."""
    london = fred_series(NBER_SILVER_SERIES, revised=False, stopped=NBER_SILVER_ENDED).set_index(DATE_COLUMN)[NBER_SILVER_SERIES].dropna()
    london = london.loc[london.index < _USGS_SILVER_FROM]
    pound = _dollars_per_pound().groupby(_dollars_per_pound().index.year).mean()
    london = london * pound.reindex(london.index.year).to_numpy() / DOLLARS_PER_POUND_AT_PAR
    survey = read_series(USGS_BAKED_SOURCE, USGS_SILVER_CODE)
    return pd.concat([_by_law(LEGAL_SILVER), london, survey]).sort_index()


def _joined(parts: Iterable[pd.Series]) -> pd.Series:
    """Sources joined, oldest first, each read up to the first date of the next."""
    joined: pd.Series | None = None
    for part in parts:
        joined = part if joined is None else pd.concat([joined.loc[joined.index < part.index[0]], part])
    return joined


def _months(metal: str) -> pd.Series:
    """Each month's average price of ``metal`` from 1960, dated by its first day: the World Bank's, or the IMF's of one it lacks (``IMF_MONTHS``; its file dates a month by its last day)."""
    if metal in IMF_MONTHS:
        months = read_series(IMF_BAKED_SOURCE, IMF_MONTHS[metal])
        months = months.set_axis(pd.DatetimeIndex(months.index.to_period("M").to_timestamp(), name=DATE_COLUMN))
    else:
        months = read_series(WORLD_BANK_BAKED_SOURCE, metal)
    return months.loc[months.index >= _MONTHS_FROM].dropna()


def months_drawn(metal: str) -> tuple[pd.Timestamp, pd.Timestamp]:
    """The first and last day on which ``prices`` is a month's average (``_months``): up to the day before the first daily price, from 1960 for gold and silver, which have older prices, and from the beginning for the others."""
    daily = _LONDON_GOLD_FROM if metal == "XAU" else FRANKFURTER_FROM[metal] - pd.offsets.BDay(1)
    return _MONTHS_FROM if metal in ("XAU", "XAG") else pd.Timestamp.min, daily - pd.Timedelta(days=1)


def prices(metal: str, until: pd.Timestamp | None = None, quote: MetalQuote | None = None) -> pd.Series:
    """U.S. dollars per troy ounce of ``metal`` (one of ``METAL_CODES``) on every date its sources give one, oldest first.

    ``until``, the chart's End: nothing after it. ``quote``, the price of the
    moment, on its own day, where that is after the last daily price's and it
    is no more than ``_PLAUSIBLE_MOVE`` times above or below that.
    """
    days = [_daily(metal)]
    first = _months(metal)
    if metal == "XAU":
        days.insert(0, read_series(BOE_BAKED_SOURCE, BOE_GOLD_SERIES).dropna())
    # The months to the last whole one before the days: the average of the month they begin in would stand on its 1st beside them.
    months = first.loc[first.index < days[0].index[0].replace(day=1)]
    older = {"XAU": _old_gold, "XAG": _old_silver}.get(metal)
    values = _joined([*([older()] if older else []), months, *days])
    # The whole months after the last daily price: only where the daily source has stopped.
    values = pd.concat([values, first.loc[first.index > values.index[-1]]])
    if quote is not None and quote.day > values.index[-1]:
        last = float(values.iloc[-1])
        if last / _PLAUSIBLE_MOVE < quote.price < last * _PLAUSIBLE_MOVE:
            values = pd.concat([values, pd.Series([quote.price], index=pd.DatetimeIndex([quote.day]))])
        else:
            print(f"  Warning: {quote.source}'s price of {METAL_NAMES[metal].lower()}, {quote.price:,.2f}, is far from the last daily one, {last:,.2f}; left out.")
    if until is not None:
        values = values.loc[values.index <= until]
    return values.rename(None).rename_axis(None)


def price_source(metal: str, day: pd.Timestamp) -> str:
    """Whose price ``prices`` gives on ``day``, for the message log."""
    if day >= FRANKFURTER_FROM[metal] - pd.offsets.BDay(1):
        return f"Frankfurter {metal}"
    if metal == "XAU" and day >= _LONDON_GOLD_FROM:
        return f"Bank of England {BOE_GOLD_SERIES}"
    if metal in IMF_MONTHS:
        return "IMF, the month's average"
    if day >= _MONTHS_FROM or metal == "XPT":
        return "World Bank, the month's average"
    if metal == "XAU":
        return "the pound's gold par over BoE millennium M15" if PAPER_DOLLAR[0] <= day < pd.Timestamp("1879-01-01") else "the legal price"
    if day >= _USGS_SILVER_FROM:
        return "U.S. Geological Survey, the year's average"
    return "NBER, the year's average" if day >= pd.Timestamp("1833-01-01") else "the legal price"
