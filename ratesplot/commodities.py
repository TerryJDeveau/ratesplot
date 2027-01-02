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

Alberta's two are by the month too (56.10; Terry, 2027-01-02: "whether we can add two new commodities:
Canadian/Alberta crude oil and NG"), from the files the daily job bakes of the Government of
Alberta's figures, no drawing asking it anything (``alberta_data``, which says what each is and
where it comes from; the survey: ``G:\\Research\\Claude\\ratesplot_b5610\\SURVEY.md``):

* WCS, Western Canadian Select at Hardisty, heavy oil, from 2005-01, U.S. dollars a barrel: each
  month's settlement price. Its lowest is 3.50, 2020-04;
* AECO's gas, from 2011-01 what gas delivered at the AB-NIT hub in the month sold for, each sale
  by its volume; before it another price, what all of Alberta's gas sold for, by volume, from 1994-01, and
  the province's average market price of its gas from 1988-01. The chart says so (``older_price_words``).
  Chosen by measurement over the province's Natural Gas Reference Price, which has its transport taken off (``alberta_data``). The market
  price to 1993 seems to have it off too: 1.94 in 1993-12, where the reference price begins at 1.93 and the average at 2.20, so the
  line rises by C$0.26 at that join for another reason than the market.
  AECO's yearly means are the Alberta Energy Regulator's (ST98, 2011 to 2025) to 0.014 at worst, 0.005 RMS. All are
  published in Canadian dollars a gigajoule (``QUOTED_IN``, ``GJ_PER_MMBTU``): ``fx`` turns a month's into U.S.
  dollars at the month's average rate, so in Canadian dollars the chart gives the published price
  again. 23 of the months of 1994 to 2010 have no published figure and are worked out (``worked_out_months``), which the log, the
  help and a saved file say; one of the published ones is a misprint, mended
  (``ALBERTA_MISPRINTS``). A month at or below zero, none so far (the lowest AECO's 0.695, 2024-09),
  would be drawn at its group's average (``level_groups``).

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

from .baked import newest_bake, read_series
from .companies import FUND_PRICED, market_value
from .config import COMMODITY_NAMES, COMPANY_CODES, METAL_CODES
from .http import PUBLISHED_BAKE_OF
from .level_groups import level_groups
from .metal_quotes import MetalQuote
from .metals import WORLD_BANK_BAKED_SOURCE, WORLD_BANK_COLUMNS, misprints
from .metals import months_drawn as metal_months_drawn
from .metals import price_source as metal_source
from .metals import prices as metal_prices
from .us_data import fred_rates

# Each energy price's FRED series, by its commodity's code.
SPOT_SERIES = {"WTI": "DCOILWTICO", "BRT": "DCOILBRENTEU", "GSL": "DGASNYH", "DSL": "DDFUELNYH", "HHG": "DHHNGSP"}
# Alberta's (56.10): the files of ``ratesplot/data/alberta/``, the barrel of WCS, AECO's gas and, before it, the average price of all
# Alberta's gas, as published and, in a file of its own, as worked out for the months without a figure, and its average market price.
ALBERTA_BAKED_SOURCE = "alberta"
WCS_SERIES = "WCS"
AECO_SERIES = "AECO"
ALBERTA_AVERAGE_SERIES = "AVG"
ALBERTA_WORKED_OUT_SERIES = "AVGW"
ALBERTA_MARKET_SERIES = "MKT"
ALBERTA_SERIES_READ = (WCS_SERIES, AECO_SERIES, ALBERTA_AVERAGE_SERIES, ALBERTA_WORKED_OUT_SERIES, ALBERTA_MARKET_SERIES)
ALBERTA_CODES = ("WCS", "AEC")
# How long after a month's first day its figure can be out: the oil's from the 20th of the next month (its yearly files of 2013 to 2025 were
# written on the 20th to the 25th of January, 2026-11's on 2026-12-21), the gas's on the 15th of the one after, or the next working day.
ALBERTA_OUT = {WCS_SERIES: pd.DateOffset(months=1, days=17), AECO_SERIES: pd.DateOffset(months=2, days=14)}
# AECO's first month; before it the average price of all Alberta's gas, from this month on; before that its average market price.
AECO_FROM = pd.Timestamp("2011-01-01")
AVERAGE_PRICE_FROM = pd.Timestamp("1994-01-01")
# What the trials of the worked-out months gave, Canadian dollars a gigajoule: for a year taken out at once, as 1995 is missing,
# the RMS and the worst; for a single month a little less (``alberta_data.worked_out``, which says how they were made).
WORKED_OUT_WITHIN = (0.057, 0.204)
# The currency a price is published in where it isn't the U.S. dollar; and the gigajoules in a million Btu, the gas market's own figure.
QUOTED_IN = {"AEC": "CAD"}
GJ_PER_MMBTU = 1.055056
# The average a group of prices must be above to be drawn in place of one at or below zero, as quoted: Canadian dollars a gigajoule (``level_groups``).
GROUPED_ABOVE = {"AEC": 1.0}
# Those priced by the month alone, the World Bank's (``metals.WORLD_BANK_COLUMNS``) and Alberta's.
MONTHLY_CODES = (*(code for code in WORLD_BANK_COLUMNS if code not in METAL_CODES and code not in SPOT_SERIES), *ALBERTA_CODES)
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
OLDER_PRICES = {"HHG": ("U.S. Wellhead Price", HENRY_HUB_FROM), "IRO": ("Brazilian Contract Price", ORE_SPOT_FROM),
                "AEC": ("Alberta Average Price", AECO_FROM)}
# The World Bank's months that are misprints, left out (the module's docstring).
MISPRINTS = {"IRO": (pd.Timestamp("1965-05-01"),)}
# The one misprint among the 181 published averages of Alberta's gas: what the calculation gives, and what its own sum says, drawn in its place while it
# does: 3.271 less 0.244 and 0.015 is not the 3.112 the calculation goes on with, to a reference price of 3.06; 3.371 is.
ALBERTA_MISPRINTS = {pd.Timestamp("1999-11-01"): (3.271, 3.371)}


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
    """What a chart that ends at ``end`` says of ``code``'s prices, the first it uses ``first``'s, where they are another price than its name says (``OLDER_PRICES``; the gas's, 56.5, iron ore's, 14.12, AECO's, 56.10): "U.S. Wellhead Price before 1989", without the year where the chart ends before it; AECO's with ", in part worked out", or ", worked out" where every month shown is; "" where they are not."""
    what, until = OLDER_PRICES.get(code, ("", pd.Timestamp.min))
    if first >= until:
        return ""
    said = what + (f" before {until:%Y}" if end >= until else "")
    if code != "AEC":
        return said
    shown = _aeco_as_quoted().loc[first:end].index
    estimated = shown.isin(_worked_out().index)
    return said + (", worked out" if len(shown) and estimated.all() else ", in part worked out" if estimated.any() else "")


def _alberta(series: str) -> pd.Series:
    """One of Alberta's series as baked, or as the daily job has baked it since (``baked.newest_bake``); raises where there is none."""
    if series in ALBERTA_OUT:
        values = newest_bake(ALBERTA_BAKED_SOURCE, series, f"Government of Alberta {series}", PUBLISHED_BAKE_OF.format(what="Alberta's oil and gas prices"),
                             newer_after=pd.DateOffset(months=ALBERTA_OUT[series].months + 1, days=ALBERTA_OUT[series].days))
    else:
        values = read_series(ALBERTA_BAKED_SOURCE, series)
    if values is None or values.dropna().empty:
        raise ValueError(f"Alberta's prices ({series}) are not in the program's history, and no drawing asks Alberta for them")
    return values.dropna()


def _worked_out() -> pd.Series:
    """The average price of Alberta's gas in the months it is worked out for, those of them without a published figure alone."""
    estimated, published = _alberta(ALBERTA_WORKED_OUT_SERIES), _alberta(ALBERTA_AVERAGE_SERIES)
    return estimated.loc[~estimated.index.isin(published.index)]


def worked_out_months(days: pd.DatetimeIndex) -> str:
    """Those months, of the ones ``days`` fall in, in which AECO's price is worked out, no figure of theirs being published, as a text: "1995-01 to 1995-12, 1996-11"; "" for none."""
    worked_out = _worked_out().index
    months = worked_out[worked_out.isin(days.to_period("M").to_timestamp())]
    runs = months.to_series().groupby((months.to_period("M").astype("int64") - range(len(months)))) if len(months) else ()
    return ", ".join(f"{run.iloc[0]:%Y-%m}" + (f" to {run.iloc[-1]:%Y-%m}" if len(run) > 1 else "") for _place, run in runs)


def _aeco_as_quoted() -> pd.Series:
    """AECO's gas by the month, Canadian dollars a gigajoule: to the month before ``AECO_FROM`` the average price of all Alberta's gas, as published, its misprints mended (``ALBERTA_MISPRINTS``), or worked out where nothing is; to the month before ``AVERAGE_PRICE_FROM`` its average market price."""
    average = pd.concat([_alberta(ALBERTA_AVERAGE_SERIES), _worked_out()]).sort_index()
    for month, (given, right) in ALBERTA_MISPRINTS.items():
        average = average.mask((average.index == month) & (average == given), right)
    market = _alberta(ALBERTA_MARKET_SERIES)
    return pd.concat([market.loc[market.index < AVERAGE_PRICE_FROM], average.loc[average.index < AECO_FROM], _alberta(AECO_SERIES)])


def grouped(code: str) -> list[pd.Series]:
    """The months' prices of ``code``, as published, that are drawn at their average since one of them is not above zero (``level_groups``), a series a group; none but for those of ``GROUPED_ABOVE``."""
    return level_groups(_aeco_as_quoted(), GROUPED_ABOVE[code])[1] if code in GROUPED_ABOVE else []


def _of_alberta(code: str) -> pd.Series:
    """The price of Alberta's ``code`` by the month, per unit of ``COMMODITY_UNITS``: WCS's in U.S. dollars, AECO's in Canadian, one at or below zero at its group's average."""
    if code == "WCS":
        return _alberta(WCS_SERIES)
    return level_groups(_aeco_as_quoted(), GROUPED_ABOVE[code])[0] * GJ_PER_MMBTU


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
    """U.S. dollars, or for one of ``QUOTED_IN`` that currency's units, per unit of the commodity ``code`` (``config.COMMODITY_CODES``), or for a whole company (``COMPANY_CODES``, 14.0; its listed figures alone), on every date its sources give one, oldest first; ``until`` and ``quote`` as ``metals.prices`` takes them, the second the metals' alone."""
    if code in METAL_CODES:
        return metal_prices(code, until, quote)
    if code in COMPANY_CODES:
        return market_value(code, until)
    values = _of_alberta(code) if code in ALBERTA_CODES else _by_the_month(code) if code in MONTHLY_CODES else _energy(code)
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
    if code not in SPOT_SERIES and code not in ALBERTA_CODES:
        return pd.Series(dtype=float)
    values = _of_alberta(code) if code in ALBERTA_CODES else fred_rates(SPOT_SERIES[code])
    return values.loc[values <= 0].loc[start:end]


def price_source(code: str, day: pd.Timestamp) -> str:
    """Whose price ``prices`` gives on ``day``, for the message log."""
    if code in METAL_CODES:
        return metal_source(code, day)
    if code in COMPANY_CODES:
        filings = "index funds' filings with the SEC and its own reports" if code in FUND_PRICED else "filings with the SEC"
        return f"its market value then, a quarter's end or the day it was listed, worked out from {filings}"
    if code == "WCS":
        return "Government of Alberta, the month's settlement price"
    if code == "AEC":
        if day.to_period("M").start_time in _worked_out().index:
            return "the month's average price of Alberta's gas, worked out from the Government of Alberta's reference price"
        what = "AECO (AB-NIT)" if day >= AECO_FROM else "average price of all Alberta's gas" if day >= AVERAGE_PRICE_FROM else "average market price of gas"
        return f"Government of Alberta, {what}, the month's average"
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
