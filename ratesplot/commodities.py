"""Every commodity's price in U.S. dollars, each per the unit it is quoted in (batch 56.2, 11.3).

Gold's, silver's, platinum's and palladium's are ``metals``'. The energy prices are the U.S. Energy
Information Administration's daily spot prices, as FRED carries them (public
domain, its citation asked for): WTI at Cushing, Oklahoma, from 1986-01-02 and
Brent from 1987-05-20, dollars a barrel; New York Harbor's conventional regular
gasoline from 1986-06-02 and ultra-low-sulphur No. 2 diesel from 2006-06-14,
dollars a U.S. gallon; natural gas at the Henry Hub, Louisiana, from
1997-01-07, dollars a million British thermal units. ``fx`` reads each as a
currency of its own, as it reads gold.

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
  estimates.

A month's average is worth another currency's average of that month, not its rate
of one day (``fx.units_per_unit``).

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
from .config import COMMODITY_NAMES, METAL_CODES
from .metal_quotes import MetalQuote
from .metals import WORLD_BANK_BAKED_SOURCE, WORLD_BANK_COLUMNS, misprints
from .metals import price_source as metal_source
from .metals import prices as metal_prices
from .us_data import fred_rates

# Each energy price's FRED series, by its commodity's code.
SPOT_SERIES = {"WTI": "DCOILWTICO", "BRT": "DCOILBRENTEU", "GSL": "DGASNYH", "DSL": "DDFUELNYH", "HHG": "DHHNGSP"}
# Those priced by the month alone, the World Bank's (``metals.WORLD_BANK_COLUMNS``).
MONTHLY_CODES = tuple(code for code in WORLD_BANK_COLUMNS if code not in METAL_CODES)


def _by_the_month(code: str) -> pd.Series:
    """The World Bank's monthly averages of ``code``, from the bake; raises where it has none."""
    values = read_series(WORLD_BANK_BAKED_SOURCE, code)
    if values is None:
        raise ValueError(f"{COMMODITY_NAMES[code]}'s prices are not in the program's history, and no drawing asks the World Bank for them")
    return values.dropna()


def prices(code: str, until: pd.Timestamp | None = None, quote: MetalQuote | None = None) -> pd.Series:
    """U.S. dollars per unit of the commodity ``code`` (``config.COMMODITY_CODES``) on every date its sources give one, oldest first; ``until`` and ``quote`` as ``metals.prices`` takes them, the second the metals' alone."""
    if code in METAL_CODES:
        return metal_prices(code, until, quote)
    values = _by_the_month(code) if code in MONTHLY_CODES else fred_rates(SPOT_SERIES[code])
    values = values.loc[values > 0]
    if until is not None:
        values = values.loc[values.index <= until]
    return values.rename(None).rename_axis(None)


def left_out(code: str, start: pd.Timestamp | None, end: pd.Timestamp) -> pd.Series:
    """The prices of ``code`` from ``start`` to ``end`` that ``prices`` leaves out: those not above zero, and a metal's misprints (``metals.misprints``)."""
    if code in METAL_CODES:
        return misprints(code).loc[start:end]
    if code not in SPOT_SERIES:
        return pd.Series(dtype=float)
    values = fred_rates(SPOT_SERIES[code])
    return values.loc[values <= 0].loc[start:end]


def price_source(code: str, day: pd.Timestamp) -> str:
    """Whose price ``prices`` gives on ``day``, for the message log."""
    if code in METAL_CODES:
        return metal_source(code, day)
    return "World Bank, the month's average" if code in MONTHLY_CODES else f"EIA, FRED {SPOT_SERIES[code]}"
