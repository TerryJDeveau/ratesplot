"""Every commodity's price in U.S. dollars, each per the unit it is quoted in (batch 56.2, 11.3).

Gold's and silver's are ``metals``'. The energy prices are the U.S. Energy
Information Administration's daily spot prices, as FRED carries them (public
domain, its citation asked for): WTI at Cushing, Oklahoma, from 1986-01-02 and
Brent from 1987-05-20, dollars a barrel; New York Harbor's conventional regular
gasoline from 1986-06-02 and ultra-low-sulphur No. 2 diesel from 2006-06-14,
dollars a U.S. gallon; natural gas at the Henry Hub, Louisiana, from
1997-01-07, dollars a million British thermal units. ``fx`` reads each as a
currency of its own, as it reads gold.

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

from .config import METAL_CODES
from .metal_quotes import MetalQuote
from .metals import price_source as metal_source
from .metals import prices as metal_prices
from .us_data import fred_rates

# Each energy price's FRED series, by its commodity's code.
SPOT_SERIES = {"WTI": "DCOILWTICO", "BRT": "DCOILBRENTEU", "GSL": "DGASNYH", "DSL": "DDFUELNYH", "HHG": "DHHNGSP"}


def prices(code: str, until: pd.Timestamp | None = None, quote: MetalQuote | None = None) -> pd.Series:
    """U.S. dollars per unit of the commodity ``code`` (``config.COMMODITY_CODES``) on every date its sources give one, oldest first; ``until`` and ``quote`` as ``metals.prices`` takes them, the second gold's and silver's alone."""
    if code in METAL_CODES:
        return metal_prices(code, until, quote)
    values = fred_rates(SPOT_SERIES[code])
    values = values.loc[values > 0]
    if until is not None:
        values = values.loc[values.index <= until]
    return values.rename(None).rename_axis(None)


def left_out(code: str, start: pd.Timestamp | None, end: pd.Timestamp) -> pd.Series:
    """The prices of ``code`` from ``start`` to ``end`` that ``prices`` leaves out: those not above zero."""
    if code not in SPOT_SERIES:
        return pd.Series(dtype=float)
    values = fred_rates(SPOT_SERIES[code])
    return values.loc[values <= 0].loc[start:end]


def price_source(code: str, day: pd.Timestamp) -> str:
    """Whose price ``prices`` gives on ``day``, for the message log."""
    return metal_source(code, day) if code in METAL_CODES else f"EIA, FRED {SPOT_SERIES[code]}"
