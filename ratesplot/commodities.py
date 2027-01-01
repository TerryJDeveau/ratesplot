"""Every commodity's price in U.S. dollars, each per the unit it is quoted in (batch 56.2, 11.3).

Gold's, silver's, platinum's and palladium's are ``metals``'. The energy prices are the U.S. Energy
Information Administration's daily spot prices, as FRED carries them (public
domain, its citation asked for): WTI at Cushing, Oklahoma, from 1986-01-02 and
Brent from 1987-05-20, dollars a barrel; New York Harbor's conventional regular
gasoline from 1986-06-02 and ultra-low-sulphur No. 2 diesel from 2006-06-14,
dollars a U.S. gallon; natural gas at the Henry Hub, Louisiana, from
1997-01-07, dollars a million British thermal units. ``fx`` reads each as a
currency of its own, as it reads gold.

Before them, for two of the five (56.5; Terry, 2026-12-28: "It appears that we
don't have WTI prices prior to 1986. How can we fix that?"; histories that no
longer change, read from the program's files alone; measured in
``G:\\Research\\Claude\\ratesplot_b565\\DESIGN.md``):

* WTI, by the month from 1946-01 to 1983-03, FRED's WTISPLC: posted prices, which
  seldom moved, to 1973. From 1986 its months are the daily prices' means to
  0.07 %, the median.
* WTI, by the day from 1983-04-04 to 1985-12-31: the New York Mercantile
  Exchange's future of the nearest month, the EIA's RCLC1, from the file Terry
  saved from its site. Its monthly means are within 0.19 % of WTISPLC's, the
  median, and from 1986 to 1988 its days within 0.23 % of the spot price's.
* Gas, by the month from 1960-01 to 1996-12, the World Bank's "Natural gas, US".
  The Henry Hub's spot price from 1989-01 alone (``HENRY_HUB_FROM``): every month
  from 1976 to 1988 is the EIA's average price at the wellhead, figure for figure,
  and the years before agree with that to a cent. The chart says so
  (``older_price_words``). It is dollars a thousand cubic feet, which the World Bank gives as
  dollars a million Btu; it is drawn over ``MMBTU_PER_MCF`` (Terry, 2026-12-28: "Yes, divide
  by 1.03 for units conversion").
* Gas, by the year from 1922 to 1959, the EIA's average wellhead price (N9190US3), over the same
  1.03, each year's for its twelve months (Terry, the same day: "Yes, let's go to 1922 (admittedly,
  apples and oranges, but still worth putting on the chart for aesthetics)"). Given to the cent: at
  5 cents a step is a fifth. Its 1960 is 0.14, as the World Bank's months are.

The others are the World Bank's monthly averages (56.2 (b), 11.5; its Commodity
Price Data, "The Pink Sheet", CC BY 4.0), from its bake alone, which the daily
job renews: no drawing asks for them. Each month is dated by its first day, as
gold's are, and the newest is published early in the month after it. From
1960-01, Japan's gas from 1977-01:

* copper: the London Metal Exchange's settlement price, grade A, dollars a tonne;
* wheat: U.S. hard red winter, for export at the Gulf (No. 1 to 2020-06, No. 2
  since), dollars a tonne, as the next three;
* rice: Thailand's, white, 5 % broken, f.o.b. Bangkok;
* soybeans: U.S., as delivered at Rotterdam to 2024 and at the Gulf from 2025-01;
* maize: U.S. No. 2 yellow, f.o.b. the Gulf;
* natural gas in Europe, dollars a million Btu: the Dutch TTF hub's from 2015-04,
  the average price at the border before (with some spot prices from 2010-04);
* Japan's liquefied natural gas, its import price as landed, the last two months
  estimates;
* aluminium, nickel, zinc, lead and tin (56.2 (d), 14.12): the London Metal Exchange's
  settlement prices, dollars a tonne; aluminium's hardly moved in the 1960s, a producers' price;
* iron ore: from 2006 a spot price landed in China, dollars a dry tonne (62 % iron from
  2008-12, 63.5 % before); to 2005 the yearly contract price of Brazilian ore for Europe, f.o.b.
  Brazil, which the workbook gives in U.S. cents per 1 % of iron in a dry tonne (its Description
  sheet; its heading says neither). Those are drawn for a tonne of the 63.5 % ore priced next
  (``ORE_IRON_PERCENT``): 65 cents in 2005 are 41.3 dollars. The chart says so
  (``older_price_words``): the two are not one price, freight alone lying between them. Its
  1965-05 is a misprint, left out (``MISPRINTS``): 15.3 cents between two months of 10.2, the price
  of the whole year then. No other month of the nineteen series is one (looked at 2027-01-01,
  every month over 15 % from both its neighbours);
* coal: Australia's for power stations, f.o.b. Newcastle, from 1970-01; the grade changed in
  2002 and 2015, and from 2022-02 it is a future's price, with no step at any of them;
* coffee (arabica), cocoa, sugar (the world price, raw), cotton (the A index) and beef (as the
  U.S. imports it; the cut changed 1995, 2021-09 and 2024-01, by -4, +3 and +4 %), dollars a
  kilogram.

A month's average, theirs, an energy price's or a metal's before its daily ones, is worth another
currency's average of that month, not its rate of one day (``fx.units_per_unit``).

Measured 2026-12-26 and 28 (``G:\\Research\\Claude\\ratesplot_b562\\DESIGN.md``):

* One price of the five series is not above zero, WTI's of 2020-04-20, -36.98
  dollars, the day before a future's expiry with nowhere to store the oil. No
  log axis shows it and no currency can be worth it, so it is left out
  (``left_out``, which a chart's log reports).
* Days are blank: at the Henry Hub 58 to 99 a year have a price from 1998 to
  2006, the longest gap 41 days (to 2004-04-06); weeks of the other three to 2006
  too. The EIA's own files have the same days as FRED's, value for value. The
  last price holds to the next, as every exchange rate does.
* No price of the moment is joined: CNBC's are of futures, on 2026-12-24 from 7 %
  under to 27 % over the last spot price. So a line ends some days before today.
"""

from __future__ import annotations

import pandas as pd

from .baked import read_series
from .companies import FUND_PRICED, market_value
from .config import COMMODITY_NAMES, COMPANY_CODES, METAL_CODES
from .metal_quotes import MetalQuote
from .metals import WORLD_BANK_BAKED_SOURCE, WORLD_BANK_COLUMNS, misprints
from .metals import months_drawn as metal_months_drawn
from .metals import price_source as metal_source
from .metals import prices as metal_prices
from .us_data import fred_rates

# Each energy price's FRED series, by its commodity's code.
SPOT_SERIES = {"WTI": "DCOILWTICO", "BRT": "DCOILBRENTEU", "GSL": "DGASNYH", "DSL": "DDFUELNYH", "HHG": "DHHNGSP"}
# Those priced by the month alone, the World Bank's (``metals.WORLD_BANK_COLUMNS``).
MONTHLY_CODES = tuple(code for code in WORLD_BANK_COLUMNS if code not in METAL_CODES and code not in SPOT_SERIES)
# WTI before its daily spot price (56.5): the files of ``ratesplot/data/oil/``, FRED's months and the EIA's future by the day.
OIL_BAKED_SOURCE = "oil"
OLD_WTI_SERIES = "WTISPLC"
WTI_FUTURE_SERIES = "RCLC1"
# Gas before the World Bank's months: the EIA's average U.S. wellhead price by the year, dollars a thousand cubic feet, to 1959.
OLD_GAS_SERIES = "N9190US3_A"
GAS_MONTHS_FROM = pd.Timestamp("1960-01-01")
# The million Btu in a thousand cubic feet of gas, about: what a wellhead price is divided by to be a price per million Btu, as the Henry Hub's is.
MMBTU_PER_MCF = 1.03
# The first day of those priced by the month before it, and by the day from it; the months drawn end with the one before its month.
DAILY_FROM = {"WTI": pd.Timestamp("1983-04-04"), "HHG": pd.Timestamp("1997-01-07")}
WTI_SPOT_FROM = pd.Timestamp("1986-01-02")
# The first month of the World Bank's U.S. gas that is the Henry Hub's price; before it, the average U.S. wellhead price.
HENRY_HUB_FROM = pd.Timestamp("1989-01-01")
# Iron ore's first spot month, and the iron in the ore it prices, in percent: what a contract's cents per 1 % of iron are multiplied by to be cents a tonne.
ORE_SPOT_FROM = pd.Timestamp("2006-01-01")
ORE_IRON_PERCENT = 63.5
# The commodities whose older prices are another price, named on the chart: what it is, and the first month that is none.
OLDER_PRICES = {"HHG": ("U.S. Wellhead Price", HENRY_HUB_FROM), "IRO": ("Brazilian Contract Price", ORE_SPOT_FROM)}
# The World Bank's months that are misprints, left out (the module's docstring).
MISPRINTS = {"IRO": (pd.Timestamp("1965-05-01"),)}


def by_the_month(code: str, day: pd.Timestamp) -> bool:
    """Whether ``code``, a currency's or a commodity's, is priced by a month's average on ``day``."""
    span = month_span(code)
    return span is not None and span[0] <= day < span[1]


def month_span(code: str) -> tuple[pd.Timestamp, pd.Timestamp] | None:
    """The days on which ``code`` is priced by a month's average: the first, and the day its daily prices begin; None for a currency, and for a commodity priced by the day alone.

    A metal's (``metals.months_drawn``) since 14.12 (Terry, 2027-01-01): until then its old months were set
    against each day's rate, which drew a saw in every currency but the dollar.
    """
    if code in MONTHLY_CODES:
        return pd.Timestamp.min, pd.Timestamp.max
    if code in DAILY_FROM:
        return pd.Timestamp.min, DAILY_FROM[code]
    if code in METAL_CODES:
        first, last = metal_months_drawn(code)
        return first, last + pd.Timedelta(days=1)
    return None


def months_drawn(code: str) -> tuple[pd.Timestamp, pd.Timestamp]:
    """The first and last day on which ``prices`` is a month's average of the World Bank's or the IMF's: a metal's (``metals.months_drawn``), or the U.S. gas's, to the day before its first daily price (56.5; its years before 1960 are the EIA's)."""
    return (GAS_MONTHS_FROM, DAILY_FROM[code] - pd.Timedelta(days=1)) if code == "HHG" else metal_months_drawn(code)


def older_price_words(code: str, first: pd.Timestamp, end: pd.Timestamp) -> str:
    """What a chart that ends at ``end`` says of ``code``'s prices, the first it uses ``first``'s, where they are another price than its name says (``OLDER_PRICES``; the gas's, 56.5, iron ore's, 14.12): "U.S. Wellhead Price before 1989", without the year where the chart ends before it; "" where they are not."""
    what, until = OLDER_PRICES.get(code, ("", pd.Timestamp.min))
    if first >= until:
        return ""
    return what + (f" before {until:%Y}" if end >= until else "")


def _by_the_month(code: str) -> pd.Series:
    """The World Bank's monthly averages of ``code``, from the bake, its misprints among them, iron ore's contract years in dollars a tonne (``ORE_IRON_PERCENT``); raises where it has none."""
    values = read_series(WORLD_BANK_BAKED_SOURCE, code)
    if values is None:
        raise ValueError(f"{COMMODITY_NAMES[code]}'s prices are not in the program's history, and no drawing asks the World Bank for them")
    values = values.dropna()
    return values.where(values.index >= ORE_SPOT_FROM, values * ORE_IRON_PERCENT / 100.0) if code == "IRO" else values


def _before_the_spot_price(code: str) -> pd.Series:
    """The energy price ``code`` before FRED's daily spot price (56.5): a month's average by the month's first day, to the month before ``DAILY_FROM``, then WTI's future by the day; empty for the three that have none.

    The gas's before ``HENRY_HUB_FROM`` is the wellhead price, over ``MMBTU_PER_MCF``; its years before
    ``GAS_MONTHS_FROM``, each year's average for each of its months, so that another currency's month is set against it.
    """
    if code not in DAILY_FROM:
        return pd.Series(dtype=float)
    months = _by_the_month(code) if code == "HHG" else read_series(OIL_BAKED_SOURCE, OLD_WTI_SERIES).dropna()
    months = months.loc[months.index < DAILY_FROM[code].replace(day=1)]
    if code == "HHG":
        years = read_series(OIL_BAKED_SOURCE, OLD_GAS_SERIES).dropna()
        held = pd.concat([pd.Series(value, index=pd.date_range(year, periods=12, freq="MS")) for year, value in years.items()])
        months = pd.concat([held.loc[held.index < GAS_MONTHS_FROM], months.loc[months.index >= GAS_MONTHS_FROM]])
        return months.where(months.index >= HENRY_HUB_FROM, months / MMBTU_PER_MCF)
    return pd.concat([months, read_series(OIL_BAKED_SOURCE, WTI_FUTURE_SERIES).dropna().loc[DAILY_FROM[code]:WTI_SPOT_FROM - pd.Timedelta(days=1)]])


def _energy(code: str) -> pd.Series:
    """The energy price ``code`` on every date there is one, below zero too."""
    older, spot = _before_the_spot_price(code), fred_rates(SPOT_SERIES[code])
    return spot if older.empty else pd.concat([older, spot])


def prices(code: str, until: pd.Timestamp | None = None, quote: MetalQuote | None = None) -> pd.Series:
    """U.S. dollars per unit of the commodity ``code`` (``config.COMMODITY_CODES``), or for a whole company (``COMPANY_CODES``, 14.0; its listed figures alone), on every date its sources give one, oldest first; ``until`` and ``quote`` as ``metals.prices`` takes them, the second the metals' alone."""
    if code in METAL_CODES:
        return metal_prices(code, until, quote)
    if code in COMPANY_CODES:
        return market_value(code, until)
    values = _by_the_month(code) if code in MONTHLY_CODES else _energy(code)
    values = values.loc[(values > 0) & ~values.index.isin(MISPRINTS.get(code, ()))]
    if until is not None:
        values = values.loc[values.index <= until]
    return values.rename(None).rename_axis(None)


def left_out(code: str, start: pd.Timestamp | None, end: pd.Timestamp) -> pd.Series:
    """The prices of ``code`` from ``start`` to ``end`` that ``prices`` leaves out: those not above zero, and the misprints, a metal's (``metals.misprints``) and the World Bank's (``MISPRINTS``)."""
    if code in METAL_CODES:
        return misprints(code).loc[start:end]
    if code in MISPRINTS:
        months = _by_the_month(code)
        return months.loc[months.index.isin(MISPRINTS[code])].loc[start:end]
    if code not in SPOT_SERIES:
        return pd.Series(dtype=float)
    values = fred_rates(SPOT_SERIES[code])
    return values.loc[values <= 0].loc[start:end]


def price_source(code: str, day: pd.Timestamp) -> str:
    """Whose price ``prices`` gives on ``day``, for the message log."""
    if code in METAL_CODES:
        return metal_source(code, day)
    if code in COMPANY_CODES:
        filings = "index funds' filings with the SEC and its own reports" if code in FUND_PRICED else "filings with the SEC"
        return f"its market value then, a quarter's end or the day it was listed, worked out from {filings}"
    if code == "WTI" and DAILY_FROM[code] <= day < WTI_SPOT_FROM:
        return f"New York Mercantile Exchange's nearest future, EIA {WTI_FUTURE_SERIES}"
    if code == "WTI" and day < DAILY_FROM[code]:
        return f"FRED {OLD_WTI_SERIES}, the month's average"
    if code == "HHG" and day < GAS_MONTHS_FROM:
        return f"EIA {OLD_GAS_SERIES.removesuffix('_A')}, the year's average U.S. wellhead price, over {MMBTU_PER_MCF}"
    if code == "HHG" and day < HENRY_HUB_FROM:
        return f"World Bank, the month's average U.S. wellhead price, over {MMBTU_PER_MCF}"
    if code == "IRO" and day < ORE_SPOT_FROM:
        return f"World Bank, the year's contract price of Brazilian ore per 1 % of iron, times {ORE_IRON_PERCENT}"
    return "World Bank, the month's average" if by_the_month(code, day) else f"EIA, FRED {SPOT_SERIES[code]}"


def parse_wellhead_years(text: str) -> pd.Series:
    """The EIA's yearly wellhead price from the saved file, ``year,usd_per_mcf``, by each year's first day, to the year before ``GAS_MONTHS_FROM``; a year missing raises."""
    from io import StringIO  # the bake alone reads it

    table = pd.read_csv(StringIO(text), index_col="year")["usd_per_mcf"].astype(float)
    years = table.set_axis(pd.to_datetime(table.index.astype(str), format="%Y")).loc[lambda values: values.index < GAS_MONTHS_FROM]
    if not years.index.equals(pd.date_range(years.index[0], GAS_MONTHS_FROM - pd.DateOffset(years=1), freq="YS")) or years.isna().any():
        raise ValueError("the wellhead price's years are not one after another to 1959")
    return years


def parse_eia_future(content: bytes, series: str = WTI_FUTURE_SERIES) -> pd.Series:
    """One series of the EIA's workbook of the exchange's futures (PET_PRI_FUT_S1_D.xls), by the day: its column named by its key, in the second row of a sheet of data; raises where none holds it."""
    import xlrd  # the bake alone reads it: not in requirements.txt

    book = xlrd.open_workbook(file_contents=content)
    for sheet in book.sheets():
        if sheet.nrows < 4 or series not in sheet.row_values(1):
            continue
        place = sheet.row_values(1).index(series)
        found = {
            xlrd.xldate_as_datetime(sheet.cell_value(row, 0), book.datemode): sheet.cell_value(row, place)
            for row in range(3, sheet.nrows) if sheet.cell_type(row, place) == xlrd.XL_CELL_NUMBER
        }
        return pd.Series(found, dtype=float).sort_index().rename(series).rename_axis("date")
    raise ValueError(f"the EIA's workbook has no series {series}")
