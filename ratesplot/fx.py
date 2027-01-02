"""Exchange rates: an axis limit given in one currency, in another's (batch 18.3).

Terry, 2026-10-20 (decision 41): Top and Bottom may be written with a
currency (``--top:USD20t``), "written once with its currency and converted at
each drawing", at the rate of the chart's end date, the latest on or before
it: a chart with a pinned end draws the same every time, one ending today
follows the rate. ``plotting`` asks for a rate only when a limit is in
another currency than its chart's, so no other drawing asks for one.

Every rate goes through the U.S. dollar, as FRED quotes them
(``units_per_usd``):

* the Canadian dollar, FRED DEXCAUS (Canadian dollars per U.S. dollar,
  daily from 1971-01-04);
* the pound, FRED DEXUSUK (U.S. dollars per pound, daily from 1971-01-04);
* the euro, FRED DEXUSEU (U.S. dollars per euro, daily from 1999-01-04);
  before it the Deutsche mark at its fixed 1.95583 marks per euro, FRED
  EXGEUS (marks per U.S. dollar, monthly averages 1971-01 to 2001-12, the
  month dated by its first day; FRED has no daily series of the mark,
  measured 2026-10-23);
  The other euro nations' amounts before 1999 are in the currency each had
  then, over the units of it a euro was fixed at, and the European Union's in
  ECU, so their rate is that currency's, not the mark's (13.1): ``money_of``
  names it ("EUR:it"), and every function here takes that name as a currency's
  (``OWN_CURRENCY``: the Federal Reserve's monthly averages, G.5, and Eurostat's
  of the ECU, from the program's own files). At the mark's, until 13.0, France's
  GDP of 1980 in U.S. dollars was 31 % too low, Finland's of 1990 20 %, its debt
  of 1993 11 % too high, Italy's of 1995 12 %, Ireland's 8 %, the Union's 4 %;
* the yen (batch 14.3, decision 188), FRED DEXJPUS (yen per U.S. dollar,
  daily from 1971-01-04); no older rate: Japan's amounts begin in 1981;
* the Australian dollar (batch 14.3, decision 195), FRED DEXUSAL (U.S.
  dollars per Australian dollar, daily from 1971-01-04); no older rate;
* the Danish krone (batch 14.3, decision 212), FRED DEXDNUS (kroner per
  U.S. dollar, daily from 1971-01-04); no older rate: Denmark's amounts
  begin in 1995;
* the Norwegian krone (batch 14.3, decision 215), FRED DEXNOUS (kroner per
  U.S. dollar, daily from 1971-01-04); no older rate: Norway's amounts
  begin in 1978;
* the won (batch 14.3, decision 260), FRED DEXKOUS (won per U.S. dollar,
  daily from 1981-04-13); no older rate, as the others: South Korea's GDP
  begins in 1960, its debt in 1990;
* the rupee (batch 14.3, decision 264), FRED DEXINUS (rupees per U.S. dollar,
  daily from 1973-01-02); no older rate: India's amounts begin in 1975;
* the yuan (batch 14.3, decision 271), FRED DEXCHUS (yuan per U.S. dollar,
  daily from 1981-01-02); no older rate: China's amounts begin in 1992. Its
  step of 1994-01-03, 5.81 to 8.72, is the day the official rate gave way to
  the swap centres' (the two unified);
* the peso (batch 14.3), FRED DEXMXUS (pesos per U.S. dollar, daily from
  1993-11-08), and before it Banco de México's own daily rate from 1954-04-19
  (``_older``), in present pesos throughout (1 for 1,000 of those before
  1993-01-01);
* the rand (batch 14.3), FRED DEXSFUS (rand per U.S. dollar, daily from
  1980-01-02), the commercial rand: not the financial rand, for foreigners'
  investments, of 1979 to 1983 and 1985 to 1995; before it the OECD's monthly
  mean on FRED, CCUSMA02ZAM618N, from 1957-01, in rand before the rand was
  (1961-02-14), and before that sterling's (``_older``);
* the real (batch 14.3), FRED DEXBZUS (reais per U.S. dollar, daily from
  1995-01-02); no older rate: Brazil is drawn from 1995, the first whole year of
  the real, before which its currencies lost their worth within months;
* the Swiss franc (batch 14.3), FRED DEXSZUS (francs per U.S. dollar, daily from
  1971-01-04); no older rate, Switzerland's amounts beginning in 1980;
* the Swedish krona (batch 14.3), FRED DEXSDUS (kronor per U.S. dollar, daily
  from 1971-01-04); no older rate, Sweden's amounts beginning in 1980;
* the New Zealand dollar (batch 14.3), FRED DEXUSNZ (U.S. dollars per New Zealand
  dollar, daily from 1971-01-04); no older rate, New Zealand's amounts beginning
  in 1980;
* the Icelandic króna (batch 14.3), FRED CCUSMA02ISM618N (krónur per U.S. dollar, the
  OECD's mean of each month from 1957-01, as the mark's are read: the Federal Reserve
  gives no daily rate, and the Bank of Canada none at all).

Four are read at the ECB, neither the Federal Reserve nor the Bank of Canada
giving a rate of them (batch 14.3; ``ECB_CURRENCIES``): the Polish złoty, the Czech
koruna, the Hungarian forint and the Romanian leu, each as the ECB's daily
reference rate of the euro in it over that of the euro in U.S. dollars
(``EXR.D.PLN.EUR.SP00.A`` over ``EXR.D.USD.EUR.SP00.A``), from 1999-01-04 on: the five
baked, their last two months asked together, one request. Before it the IMF's
mean of each month in units per U.S. dollar (``IMF.STA,ER``), from its bake alone: the
złoty and the leu from 1957-01, the forint from 1968-01, the koruna from 1993-01.
Against the IMF's months from 1999 the ECB's are 0.05 to 0.11 % apart on average, 1.97 at most
(measured 2026-12-27). ⚠ Each is in the money of today at every date, as the amounts are: 0.0004 złoty
to the dollar in 1957.

FRED's are baked with its other series (``us_data.fred_series``,
``tools/bake_archives.py --only fred``): a drawing asks FRED only for their
recent part, and nothing for a chart that ended more than a year ago
(``baked.chart_ending``). Measured 2026-10-23: the daily rates' newest value
was a week old (2026-10-16), FRED publishing the Federal Reserve's H.10 on
Mondays; on 2026-12-01 its newest was 2026-11-23, for every currency.

After FRED's last day (batch 51.1, decision 198), the Bank of Canada's
daily rates on Valet (``_valet_after``: the group FX_RATES_DAILY, each
currency in Canadian dollars, FXUSDCAD the U.S. dollar's), through the
Canadian dollar, published each business day about 16:30 ET; so a chart
ending today is converted at the last business day's rate. Asked only for a
date past FRED's last day, so no chart ending before it changes. Measured
2026-12-01 over 2017-01-03 to 2026-11-23 (``G:\\Research\\Claude\\ratesplot_b511\\
measure_fx.py``), each currency's units per U.S. dollar against FRED's on
the days both have: the median of the absolute difference 0.051 % (the yen)
to 0.066 % (the Australian dollar), 95 % of days within 0.17 % to 0.22 %;
the ECB's euro reference rates, through the euro, 0.145 % to 0.184 %, 95 %
within 0.54 % to 0.68 %. If Valet fails, FRED's rates alone, with a warning
once a drawing. Valet has no rate of the krone, which Danmarks Nationalbank
holds to the euro: its days after FRED's last are the euro's, at the krone's
last price in euros (``_krone_per_euro``, the median of FRED's last ten days).
Measured 2026-12-10 over 2017 to 2026-12-04 (``ratesplot_b143dk\\fx_dkk.py``):
that price moves by 0.017 % in five business days (the median; 95 % of them
within 0.082 %), less than Valet's rates differ from FRED's. The Norwegian
krone, which floats, is on Valet (FXNOKCAD, Canadian dollars per krone,
from 2017-01-03; measured 2026-12-15), read as the others are. So is the won
(FXKRWCAD, Canadian dollars per won, from 2017-01-03), given to four figures,
one unit of the last 0.093 % of it: against DEXKOUS over 2,429 days, 0.15 % on
average (measured 2026-12-24), enough for the days between FRED's releases. The
rupee's (FXINRCAD) is to four figures too, one unit of the last 0.065 % of it:
0.04 % from DEXINUS on average over 2,429 days, 0.93 % at most. The yuan's
(FXCNYCAD) the same, one unit of the last 0.047 % of it: 0.03 % from DEXCHUS on
average over 2,429 days, 1.50 % at most (2022-11-04). The peso's (FXMXNCAD) the
same, one unit of the last 0.014 % of it: 0.09 % from Banco de México's rate on
average over 2,419 days, 1.3 % at most. The rand's (FXZARCAD) the same, one unit
of the last 0.012 % of it: 0.13 % from DEXSFUS on average, 1.3 % at most
(2017-12-18). The real's (FXBRLCAD) the same, one unit of the last 0.04 % of it:
0.15 % from DEXBZUS on average, 1.2 % at most. The Swiss franc's (FXCHFCAD): 0.07 %
from DEXSZUS on average, 0.87 % at most. The Swedish krona's (FXSEKCAD), one unit
of the last figure 0.07 % of it: 0.10 % from DEXSDUS on average, 1.99 % at most (2022-11-04).

Before FRED's, the older rates (batch 18.4, ``_OLDER``), baked with the
nations' history, so a chart before 1971 converts too. Each source is used
only before the next begins, and a cross rate is taken through the pound in
the same month:

* the pound: the Bank of England's millennium dataset, sheet M15 (U.S.
  dollars per pound, monthly from 1791-01; within 0.3 % of DEXUSUK averaged
  by month over 1971-2017, median 0.002 %);
* the Canadian dollar: from 1858-01, its first year, at the gold par of
  $4.86 2/3 per pound over M15 (its step to J562's 1913: 1.0034 to
  1.0001); 1913 to 1962
  *Historical Statistics of Canada* J562 (each year's average, dated
  1 January; its 1970 value misses the float of May 1970, so it is not read
  past 1962); 1963-01 to 1970-12 M14 (Canadian dollars per pound) over M15
  (within 0.5 % of J562's yearly means 1963-1969; M14 departs from FRED by
  up to 6.7 % in 1975-76, after it is read);
* the euro: the mark's official parities, 3.3333 marks per U.S. dollar from
  1948-06-21, 4.20 from 1949-09-19, 4.00 from 1961-03-06; 1963-01 to 1970-12
  M14 (marks per pound) over M15; each at 1.95583 marks per euro. No rate
  before 1948-06-21: a limit in euros is then left to the axis with a
  warning (``plotting.limits_in_own_currency``).

Batch 14.2 (--fx) draws the rates themselves: ``units_per_unit``, one
currency's units per unit of another on every date either source has, built
from the same series as ``rate``, so that each point drawn is the rate a
limit would be converted at on its date.

Gold, silver, platinum and palladium (54.13 and 54.14, 10.0; 56.2 (c), 11.6) are currencies here too, XAU, XAG, XPT and XPD,
a unit one troy ounce: units per U.S. dollar are ounces, the inverse of
``metals.prices``. A chart that draws a metal's price gives the prices of
the moment (``quotes``, ``metals.quotes_of_the_moment``), which are drawn on
their day; a rate asked for a conversion takes the last daily price, as it
takes the last daily rate of a currency. The energy prices (56.2) are read so too,
a unit a barrel, a gallon or an MMBtu, with no price of the moment.

The World Bank's and Alberta's monthly prices (56.2 (b), 56.10, ``commodities.MONTHLY_CODES``) are
averages of a month, so each is set against the mean of the other currency's rates
in that month (``_by_month``), a point a month: against each day's rate the price
would stand still through a month while the rate moved, and step on every 1st. WTI's
and the U.S. gas's months before their daily prices (56.5, ``commodities.DAILY_FROM``)
are read so too, and joined to each day's rate from then on; and since 14.12 the metals',
gold's of 1960 to 1978, silver's of 1960 to 2004, platinum's and palladium's to 2008-06.
"""

from __future__ import annotations

import functools
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .baked import read_series
from .cdn_archive_data import EMBEDDED_CDN_PER_USD_HISTORY
from .cdn_data import valet_group_download
from .commodities import MONTHLY_CODES, QUOTED_IN, SPOT_SERIES, by_the_month, month_span, price_source, prices
from .config import ASSET_CODES, COMPANY_CODES, DATE_COLUMN, DEM_PER_EUR, EURO_FROM, nation_by_key
from .de_data import ecb_exchange_rate
from .http import downloads_of, warn_once
from .imf_data import IMF_BAKED_SOURCE
from .metal_quotes import MetalQuote
from .metals import POUND_MISPRINT
from .uk_archive_data import (
    EMBEDDED_UK_CAD_PER_GBP_HISTORY,
    EMBEDDED_UK_DEM_PER_GBP_HISTORY,
    EMBEDDED_UK_USD_PER_GBP_HISTORY,
)
from .us_data import FRED_BAKED_SOURCE, fred_ahead, fred_series

FX_CAD_PER_USD = "DEXCAUS"
FX_USD_PER_GBP = "DEXUSUK"
FX_USD_PER_EUR = "DEXUSEU"
FX_DEM_PER_USD = "EXGEUS"
FX_JPY_PER_USD = "DEXJPUS"
FX_USD_PER_AUD = "DEXUSAL"
FX_DKK_PER_USD = "DEXDNUS"
FX_NOK_PER_USD = "DEXNOUS"
FX_KRW_PER_USD = "DEXKOUS"
FX_INR_PER_USD = "DEXINUS"
FX_CNY_PER_USD = "DEXCHUS"
FX_MXN_PER_USD = "DEXMXUS"
FX_ZAR_PER_USD = "DEXSFUS"
FX_OLDER_ZAR_PER_USD = "CCUSMA02ZAM618N"  # the OECD's monthly mean, for the days before the daily rate's first
FX_BRL_PER_USD = "DEXBZUS"
FX_CHF_PER_USD = "DEXSZUS"
FX_SEK_PER_USD = "DEXSDUS"
FX_USD_PER_NZD = "DEXUSNZ"
FX_ISK_PER_USD = "CCUSMA02ISM618N"
# EXGEUS's last month (FRED, measured 2026-10-23): the mark gave way to the
# euro, so the series has stopped and is read from its bake alone (19.3).
FX_DEM_ENDED = pd.Timestamp("2001-12-01")
# The euro nations' own currencies before 1999-01, Germany's mark being the program's euro then: the series, whether it is
# dollars per unit, and the units a euro was fixed at (Council Regulation (EC) No 2866/98). FRED's, the Federal Reserve's
# monthly averages, but the European Union's: the ECU, Eurostat's average of each month, a euro each.
G5_BAKED_SOURCE = "g5"
ECU_SERIES = "ert_bil_eur_m.USD"
OWN_CURRENCY = {
    "fr": ("EXFRUS", False, 6.55957), "it": ("EXITUS", False, 1936.27), "es": ("EXSPUS", False, 166.386), "nl": ("EXNEUS", False, 2.20371),
    "pt": ("EXPOUS", False, 200.482), "fi": ("EXFNUS", False, 5.94573), "ie": ("EXUSIR", True, 0.787564), "eu": (ECU_SERIES, True, 1.0),
}
# What a euro was fixed at, for the message log.
OWN_CURRENCY_SAID = {
    "fr": "6.55957 francs", "it": "1936.27 lire", "es": "166.386 pesetas", "nl": "2.20371 guilders",
    "pt": "200.482 escudos", "fi": "5.94573 markkaa", "ie": "0.787564 Irish pounds", "eu": "one ECU",
}
# Every FRED series read here, for the bake (``bake.fred_baked_codes``).
FX_SERIES = (FX_CAD_PER_USD, FX_USD_PER_GBP, FX_USD_PER_EUR, FX_DEM_PER_USD, FX_JPY_PER_USD, FX_USD_PER_AUD, FX_DKK_PER_USD, FX_NOK_PER_USD,
             FX_KRW_PER_USD, FX_INR_PER_USD, FX_CNY_PER_USD, FX_MXN_PER_USD, FX_ZAR_PER_USD, FX_OLDER_ZAR_PER_USD, FX_BRL_PER_USD, FX_CHF_PER_USD, FX_SEK_PER_USD,
             FX_USD_PER_NZD, FX_ISK_PER_USD)
# Each currency's FRED series as ``us_data.fred_ahead`` takes them, (series, revised, stopped), those
# ``_from_fred_history`` reads: asked together before they are read in turn (``fred_ahead_for``, batch 54.1).
_FRED_SERIES_OF = {
    "CAD": ((FX_CAD_PER_USD, False, None),),
    "GBP": ((FX_USD_PER_GBP, False, None),),
    "EUR": ((FX_USD_PER_EUR, False, None), (FX_DEM_PER_USD, False, FX_DEM_ENDED)),
    "JPY": ((FX_JPY_PER_USD, False, None),),
    "DKK": ((FX_DKK_PER_USD, False, None),),
    "NOK": ((FX_NOK_PER_USD, False, None),),
    "KRW": ((FX_KRW_PER_USD, False, None),),
    "INR": ((FX_INR_PER_USD, False, None),),
    "CNY": ((FX_CNY_PER_USD, False, None),),
    "MXN": ((FX_MXN_PER_USD, False, None),),
    "ZAR": ((FX_ZAR_PER_USD, False, None),),
    "BRL": ((FX_BRL_PER_USD, False, None),),
    "CHF": ((FX_CHF_PER_USD, False, None),),
    "SEK": ((FX_SEK_PER_USD, False, None),),
    "AUD": ((FX_USD_PER_AUD, False, None),),
    "NZD": ((FX_USD_PER_NZD, False, None),),
    "ISK": ((FX_ISK_PER_USD, False, None),),
    **{code: ((series, False, None),) for code, series in SPOT_SERIES.items()},  # the energy prices (56.2)
    "AEC": ((FX_CAD_PER_USD, False, None),),  # priced in Canadian dollars (56.10)
}
FX_FRED_TOGETHER = "FRED exchange rates, asked together"
# After FRED's last day (batch 51.1): Valet's group of daily rates, each currency's column (Canadian dollars per unit;
# the U.S. dollar's is the Canadian dollar's own rate), asked from a week before FRED's last day, so that the answer
# holds a value even when the days after it hold none yet (Valet refuses an answer with no values:
# ``cdn_data.valet_group_download``), and only its days after FRED's last are read.
VALET_FX_GROUP = "FX_RATES_DAILY"
VALET_FX_COLUMNS = {"CAD": "FXUSDCAD", "EUR": "FXEURCAD", "GBP": "FXGBPCAD", "JPY": "FXJPYCAD", "AUD": "FXAUDCAD", "NOK": "FXNOKCAD",
                    "KRW": "FXKRWCAD", "INR": "FXINRCAD", "CNY": "FXCNYCAD", "MXN": "FXMXNCAD", "ZAR": "FXZARCAD", "BRL": "FXBRLCAD", "CHF": "FXCHFCAD", "SEK": "FXSEKCAD",
                    "NZD": "FXNZDCAD"}
VALET_FX_LOOKBACK_DAYS = 7
# The currencies held to the euro that Valet has no rate of (decision 212: the krone), each one's price in euros taken
# from its last days on FRED: so many of them, their median, so that one day's odd value (FRED's krone stood 1.4 % out on
# single days) moves nothing.
HELD_TO_THE_EURO = ("DKK",)
# The currencies read on FRED alone, Valet having no rate of them and nothing to work one out from: the króna (batch 14.3), whose
# last month holds until the next is out.
FRED_ALONE = ("ISK",)
# The currencies read at the ECB (batch 14.3), each one's daily reference rate per euro over the U.S. dollar's, and the IMF's monthly means
# before them, units per U.S. dollar, by their keys; the last of these months kept. Valet is not asked for them: the ECB's own last day
# is the last working day.
ECB_CURRENCIES = ("PLN", "CZK", "HUF", "RON")
ECB_RATES_READ = {currency: f"D.{currency}.EUR.SP00.A" for currency in (*ECB_CURRENCIES, "USD")}
IMF_RATES_READ = {currency: f"{nation}.XDC_USD.PA_RT.M" for currency, nation in zip(ECB_CURRENCIES, ("POL", "CZE", "HUN", "ROU"))}
IMF_RATES_TO = pd.Timestamp("1998-12-31")
# The months of the older rates that are misprints, found by holding each from 1957 on against the OECD's average of it
# (2027-01-01; FRED CCUSMA02DEM618N, CCUSMA02CAM618N, CCUSMA02GBM618N, CCUSMA02PLM618N; the others are within 0.05 % at the median): units per
# U.S. dollar as the source gives them, and the OECD's average, drawn in their place while it does; None, left out. The
# zloty's at the IMF. In the Bank of England's millennium dataset the mark's of 1965-08, 11.95 a pound between 11.178 and
# 11.213, and of 1970-12, 8.61 for 8.71, and all three of 1967-11, when sterling was devalued and M14's month is not M15's,
# whose own is 0.7 % off; and the pound's of 1857-10, 8.92 dollars between 4.88 and 4.84, which no source at hand gives.
RATE_MISPRINTS: dict[str, dict[pd.Timestamp, tuple[float, float | None]]] = {
    "PLN": {pd.Timestamp("1998-11-01"): (3.2191, 3.4462)},
    "EUR": {pd.Timestamp("1965-08-01"): (2.18916, 2.05149), pd.Timestamp("1967-11-01"): (2.13218, 2.03929), pd.Timestamp("1970-12-01"): (1.84193, 1.86351)},
    "CAD": {pd.Timestamp("1967-11-01"): (1.12258, 1.07522)},
    "GBP": {POUND_MISPRINT: (0.11206, None), pd.Timestamp("1967-11-01"): (0.37566, 0.37813)},
}
_EURO_PRICE_DAYS = 10
# The days on which a currency's rate is a month's average, dated by the month's first day: the first, and the first day of the
# month its daily rates begin in, whose own average is left out, since it would stand on its 1st beside them (the króna has none). The Canadian dollar's of 1913 to 1962 are a year's, each year's held through its months.
MONTHLY_RATES = {
    "GBP": (pd.Timestamp.min, pd.Timestamp("1971-01-01")), "CAD": (pd.Timestamp.min, pd.Timestamp("1971-01-01")), "EUR": (pd.Timestamp("1963-01-01"), EURO_FROM),
    "ZAR": (pd.Timestamp.min, pd.Timestamp("1980-01-01")), "ISK": (pd.Timestamp.min, pd.Timestamp.max), **{currency: (pd.Timestamp.min, EURO_FROM) for currency in ECB_CURRENCIES},
}
# The days to which a currency stood at a parity: beside another's average of a month, its own of that month.
AT_PARITY_TO = {"EUR": MONTHLY_RATES["EUR"][0]}
VALET_FX_LABEL = "Bank of Canada daily exchange rates"
ECB_FX_LABEL = "ECB daily exchange rates"

# The Canadian dollar's first month, and its gold par with the pound until
# J562 begins in 1913: $4.86 2/3 per pound.
CAD_BEGAN = pd.Timestamp("1858-01-01")
CAD_PER_GBP_AT_PAR = 73 / 15
# The Deutsche mark's official parities, marks per U.S. dollar, from the day
# each took effect (the currency reform of 1948-06-21, the devaluation of
# 1949-09-19, the revaluation of 1961-03-06), until M14 begins in 1963.
DEM_PER_USD_PARITIES = (
    (pd.Timestamp("1948-06-21"), 10 / 3),
    (pd.Timestamp("1949-09-19"), 4.20),
    (pd.Timestamp("1961-03-06"), 4.00),
)


@dataclass(frozen=True)
class Rate:
    """Units of one currency per unit of another, and where it comes from.

    ``dated`` is the date of the oldest observation it is made from (a
    cross rate takes two), ``source`` names the series.
    """

    value: float
    dated: pd.Timestamp
    source: str


def money_of(key: str) -> str:
    """The name of the money nation ``key``'s amounts are in, for a rate of them: its currency's code, or for a euro nation of ``OWN_CURRENCY`` "EUR:it", the euro and before 1999 its own currency then, over the units of it a euro was fixed at (13.1)."""
    code = nation_by_key(key).currency
    return f"{code}:{key}" if key in OWN_CURRENCY else code


def code_of(money: str) -> str:
    """The currency's code in ``money`` (``money_of``): "EUR" of "EUR:it"; a code as it is."""
    return money.partition(":")[0]


@dataclass(frozen=True)
class _Older:
    """One of the older sources of a currency's units per U.S. dollar (batch 18.4)."""

    values: pd.Series  # units per U.S. dollar, by the date each describes
    source: str


def own_before_euro(key: str) -> _Older:
    """The units of a euro nation's money per U.S. dollar before 1999, by each month's first day: its own currency's then, over the units a euro was fixed at; raises where the bake has none."""
    series, inverted, factor = OWN_CURRENCY[key]
    own = read_series(G5_BAKED_SOURCE, series)
    if own is None:
        raise ValueError(f"the exchange rate {series} is not in the program's history")
    own = own.dropna()
    source = f"Eurostat {series}" if series == ECU_SERIES else f"FRED {series}"
    return _Older(((1.0 / own if inverted else own) / factor).rename(None).rename_axis(None), f"{source} at {OWN_CURRENCY_SAID[key]} per euro")


def _listed(rows: list[tuple[str, float]]) -> pd.Series:
    """A baked list as a date-indexed series."""
    return pd.Series([value for _date, value in rows], index=pd.DatetimeIndex([date for date, _value in rows]), dtype=float)


# Banco de México's daily rate of the peso since 1954, by its id (``mx_data``) and its baked file's folder.
_BANXICO, _BANXICO_PESOS_PER_DOLLAR = "banxico", "SF63528"
# The rand is half a South African pound (1961-02-14), which stood at par with sterling, so before the OECD's first month
# (1957-01) a dollar's rand are 2 over the dollars of a pound sterling. From 1946, the first year with an amount in rand (its
# debt): the par is not older without a break, South Africa having kept to gold for over a year after sterling left it in 1931.
RAND_PER_POUND = 2.0
RAND_BY_STERLING_FROM = pd.Timestamp("1946-01-01")


def _older(currency: str) -> tuple[_Older, ...]:
    """Return ``currency``'s older sources, newest first, each to be read only where the ones before it have no rate yet.

    The peso's (batch 14.3) is a data file, Banco de México's, read from its
    bake alone: only its days before FRED's first are ever drawn. ⚠ From
    1982-08 to 1991-11 Mexico had several rates at once; this is the "free"
    one. The OECD's monthly mean differs from its own by 3.8 % on average to
    1987 (39 % in 1982-08), by 0.4 % after (measured 2026-12-24).

    The rand's (batch 14.3): the OECD's monthly mean, a data file too, from its
    bake alone, and before its first month sterling's
    (``RAND_BY_STERLING_FROM``): over the 49 months from 1957-01 to 1961-01
    that both have, the two are 0.61 % apart at most, sterling's market rate
    moving about the parity the OECD's series holds to.

    Those read at the ECB (``ECB_CURRENCIES``): the IMF's months to 1998-12, a
    data file each, from its bake alone.
    """
    if currency == "ZAR":
        months = read_series(FRED_BAKED_SOURCE, FX_OLDER_ZAR_PER_USD)
        sterling = _Older(RAND_PER_POUND / _listed(EMBEDDED_UK_USD_PER_GBP_HISTORY).loc[RAND_BY_STERLING_FROM:],
                          f"BoE millennium M15 at {RAND_PER_POUND:g} rand per pound")
        return (*(() if months is None else (_Older(months.dropna(), f"FRED {FX_OLDER_ZAR_PER_USD}"),)), sterling)
    if currency in ECB_CURRENCIES:
        months = read_series(IMF_BAKED_SOURCE, IMF_RATES_READ[currency])
        if months is None:
            return ()
        months = months.dropna()  # each dated by its last day in the bake, as the IMF's other series are, by its first here
        months = months.set_axis(months.index.to_period("M").start_time)
        return (_Older(_mended(currency, months), f"IMF {IMF_RATES_READ[currency]}"),)
    if currency != "MXN":
        return _older_lists(currency)
    pesos = read_series(_BANXICO, _BANXICO_PESOS_PER_DOLLAR)
    return () if pesos is None else (_Older(pesos.dropna(), f"Banco de México {_BANXICO_PESOS_PER_DOLLAR}"),)


def _mended(currency: str, months: pd.Series) -> pd.Series:
    """``months``, units of ``currency`` per U.S. dollar, with the misprints among them (``RATE_MISPRINTS``) put right, or left out, where the source still has them."""
    months = months.copy()
    for month, (given, right) in RATE_MISPRINTS.get(currency, {}).items():
        if month in months.index and abs(months[month] - given) < 5e-4:
            months[month] = float("nan") if right is None else right
    return months.dropna()


@functools.cache
def _older_lists(currency: str) -> tuple[_Older, ...]:
    """``currency``'s older sources among the baked lists (``_older``).

    Built once from the baked lists. A cross rate through the pound divides
    two values of the same month (M14 and M15 have every month they span).
    """
    dollars_per_pound = _listed(EMBEDDED_UK_USD_PER_GBP_HISTORY)
    if currency == "GBP":
        return (_Older(_mended(currency, 1.0 / dollars_per_pound), "BoE millennium M15"),)
    if currency == "CAD":
        return (
            _Older(_mended(currency, _listed(EMBEDDED_UK_CAD_PER_GBP_HISTORY).div(dollars_per_pound).dropna()), "BoE millennium M14 over M15"),
            _Older(_listed(EMBEDDED_CDN_PER_USD_HISTORY), "HSC J562, the year's average"),
            _Older(CAD_PER_GBP_AT_PAR / dollars_per_pound.loc[CAD_BEGAN:], "the gold par, $4.86 2/3 per pound, over BoE millennium M15"),
        )
    if currency == "EUR":
        marks = _listed(EMBEDDED_UK_DEM_PER_GBP_HISTORY).div(dollars_per_pound).dropna()
        parities = pd.Series([value for _day, value in DEM_PER_USD_PARITIES], index=pd.DatetimeIndex([day for day, _value in DEM_PER_USD_PARITIES]))
        return (
            _Older(_mended(currency, marks / DEM_PER_EUR), f"BoE millennium M14 over M15 at {DEM_PER_EUR} marks per euro"),
            _Older(parities / DEM_PER_EUR, f"the mark's parity at {DEM_PER_EUR} marks per euro"),
        )
    # None before FRED's: Japan's amounts begin in 1981, Australia's GDP in 1960, Denmark's in 1995, Norway's in 1978,
    # South Korea's in 1960, India's in 1975 and China's in 1992, after the rupee's and the yuan's daily rates begin, Brazil's
    # with 1995, as the real's do, Switzerland's, Sweden's, New Zealand's and Iceland's in 1980.
    if currency in ("JPY", "AUD", "DKK", "NOK", "KRW", "INR", "CNY", "BRL", "CHF", "SEK", "NZD", "ISK"):
        return ()
    raise ValueError(f"no exchange rate for {currency!r}")


def _averages_to(currency: str) -> pd.Timestamp:
    """The last day a month's average of ``currency``'s may be dated: before the month its daily rates begin in (``MONTHLY_RATES``)."""
    return MONTHLY_RATES.get(currency, (None, pd.Timestamp.max))[1] - pd.Timedelta(days=1)


def _latest_value(values: pd.Series, on: pd.Timestamp, source: str) -> Rate | None:
    """``values``' last value dated on or before ``on``, or None if it has none by then."""
    values = values[values.index <= on]
    if values.empty:
        return None
    return Rate(float(values.iloc[-1]), values.index[-1], source)


def _latest(series_id: str, on: pd.Timestamp, stopped: pd.Timestamp | None = None) -> Rate | None:
    """FRED series ``series_id``'s last value dated on or before ``on``, or None if it has none by then."""
    frame = fred_series(series_id, revised=False, stopped=stopped)
    return _latest_value(frame.set_index(DATE_COLUMN)[series_id].dropna(), on, f"FRED {series_id}")


def _from_ecb(currency: str) -> pd.Series:
    """One of ``ECB_CURRENCIES``' units per U.S. dollar by the day, oldest first: the ECB's reference rate of the euro in it over that in U.S. dollars, on the days it gives both."""
    with downloads_of(ECB_FX_LABEL):
        own, dollars = (ecb_exchange_rate(ECB_RATES_READ[each], each, tuple(ECB_RATES_READ.values())) for each in (currency, "USD"))
    return (own / dollars).dropna()


def _from_fred(currency: str, on: pd.Timestamp) -> Rate | None:
    """``currency``'s units per U.S. dollar on ``on`` from FRED's rates (the ECB's of ``ECB_CURRENCIES``), or None before they begin."""
    if currency in ECB_CURRENCIES:
        return _latest_value(_from_ecb(currency), on, f"ECB EXR.{ECB_RATES_READ[currency]} over {ECB_RATES_READ['USD']}")
    if currency == "CAD":
        return _latest(FX_CAD_PER_USD, on)
    if currency == "GBP":
        per_pound = _latest(FX_USD_PER_GBP, on)
        return None if per_pound is None else Rate(1.0 / per_pound.value, per_pound.dated, per_pound.source)
    if currency == "EUR":
        per_euro = _latest(FX_USD_PER_EUR, on)
        if per_euro is not None:
            return Rate(1.0 / per_euro.value, per_euro.dated, per_euro.source)
        marks = _latest(FX_DEM_PER_USD, min(on, _averages_to(currency)), stopped=FX_DEM_ENDED)
        if marks is None:
            return None
        return Rate(marks.value / DEM_PER_EUR, marks.dated, f"{marks.source} at {DEM_PER_EUR} marks per euro")
    if currency == "JPY":
        return _latest(FX_JPY_PER_USD, on)
    if currency == "DKK":
        return _latest(FX_DKK_PER_USD, on)
    if currency == "NOK":
        return _latest(FX_NOK_PER_USD, on)
    if currency == "KRW":
        return _latest(FX_KRW_PER_USD, on)
    if currency == "INR":
        return _latest(FX_INR_PER_USD, on)
    if currency == "CNY":
        return _latest(FX_CNY_PER_USD, on)
    if currency == "MXN":
        return _latest(FX_MXN_PER_USD, on)
    if currency == "ZAR":
        return _latest(FX_ZAR_PER_USD, on)
    if currency == "BRL":
        return _latest(FX_BRL_PER_USD, on)
    if currency == "CHF":
        return _latest(FX_CHF_PER_USD, on)
    if currency == "SEK":
        return _latest(FX_SEK_PER_USD, on)
    if currency == "ISK":
        return _latest(FX_ISK_PER_USD, on)
    if currency in ("AUD", "NZD"):
        per_dollar = _latest(FX_USD_PER_AUD if currency == "AUD" else FX_USD_PER_NZD, on)
        return None if per_dollar is None else Rate(1.0 / per_dollar.value, per_dollar.dated, per_dollar.source)
    raise ValueError(f"no exchange rate for {currency!r}")


def _fred_last(currency: str) -> pd.Timestamp:
    """The last day of ``currency``'s daily rate on FRED (its H.10 series)."""
    return _from_fred_history(currency)[0].index.max()


def _valet_source(currency: str) -> str:
    """How the message log names a rate from Valet: "Bank of Canada FXUSDCAD", "Bank of Canada FXUSDCAD over FXEURCAD"."""
    cad = VALET_FX_COLUMNS["CAD"]
    if currency in HELD_TO_THE_EURO:
        return f"{_valet_source('EUR')}, at the {currency} per EUR of FRED's last days"
    return f"Bank of Canada {cad}" if currency == "CAD" else f"Bank of Canada {cad} over {VALET_FX_COLUMNS[currency]}"


def _per_euro(currency: str) -> float:
    """Units of ``currency`` (one of ``HELD_TO_THE_EURO``) per euro: the median of FRED's last ``_EURO_PRICE_DAYS`` days both have."""
    own, euro = _from_fred_history(currency)[0], _from_fred_history("EUR")[0]
    return float((own / euro).dropna().iloc[-_EURO_PRICE_DAYS:].median())


def _valet_after(currency: str, last: pd.Timestamp) -> pd.Series:
    """``currency``'s units per U.S. dollar from Valet's daily rates on the days after ``last`` (FRED's last day), oldest first (batch 51.1).

    Through the Canadian dollar: Canadian dollars per U.S. dollar over
    Canadian dollars per unit. One request a drawing (cached and kept as the
    others are). A currency of ``HELD_TO_THE_EURO``: the euro's, at its price in
    euros (``_per_euro``). Empty where Valet has no day after ``last`` yet, or fails:
    FRED's rates are then used alone, with a warning once a drawing.
    """
    if currency in FRED_ALONE or currency in ECB_CURRENCIES:
        return pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    if currency in HELD_TO_THE_EURO:
        euro = _valet_after("EUR", last)
        return euro * _per_euro(currency) if len(euro) else euro
    start = (last - pd.Timedelta(days=VALET_FX_LOOKBACK_DAYS)).strftime("%Y-%m-%d")
    try:
        with downloads_of(VALET_FX_LABEL):
            frame = valet_group_download(VALET_FX_GROUP, start)
        cad_per_usd = frame[VALET_FX_COLUMNS["CAD"]]
        values = cad_per_usd if currency == "CAD" else cad_per_usd / frame[VALET_FX_COLUMNS[currency]]
    except Exception as exc:  # noqa: BLE001 - any failure: FRED's rates alone, as before batch 51.1
        warn_once(f"  Warning: the Bank of Canada's daily exchange rates unavailable ({exc}); FRED's rates used, to their last day.")
        return pd.Series(dtype=float, index=pd.DatetimeIndex([]))  # dated, so it compares with a date as Valet's answer does
    values = values.dropna().astype(float)
    values.index = pd.to_datetime(values.index)
    return values[values.index > last].sort_index()


def _after_fred(currency: str, on: pd.Timestamp) -> Rate | None:
    """``currency``'s units per U.S. dollar on ``on`` from Valet, where ``on`` is past FRED's last day and Valet has a day after it by then; else None (batch 51.1)."""
    if currency in FRED_ALONE or currency in ECB_CURRENCIES:
        return None
    last = _fred_last(currency)
    if on <= last:
        return None
    return _latest_value(_valet_after(currency, last), on, _valet_source(currency))


def _in_dollars(code: str, until: pd.Timestamp | None = None, quote: MetalQuote | None = None) -> pd.Series:
    """The price of ``code`` in U.S. dollars (``commodities.prices``): one published in another currency, AECO's gas in Canadian dollars (``commodities.QUOTED_IN``, 56.10), over that currency's average of the same month, so that in that currency a chart gives the published price again."""
    values = prices(code, until, quote)
    quoted = QUOTED_IN.get(code)
    return values if quoted is None or values.empty else values / monthly_per_usd(quoted, pd.DatetimeIndex(values.index), until)


def units_per_usd(currency: str, on: pd.Timestamp) -> Rate | None:
    """Return how many units of ``currency`` a U.S. dollar was worth on ``on`` (the latest rate by then), or None if none is known.

    ``currency`` is an ISO 4217 code of ``config.CURRENCY_SYMBOLS``. Valet's
    daily rates after FRED's last day (batch 51.1), FRED's rates, then the
    older ones (``_older``): a source is read only where every newer one has
    no rate yet, so each is used only before the next begins. A euro nation's
    money (``money_of``) before the euro: its own currency's (``own_before_euro``).
    """
    if currency == "USD":
        return Rate(1.0, on, "")
    code, _colon, key = currency.partition(":")
    if key:
        euro = units_per_usd(code, on)
        if euro is not None and on >= EURO_FROM:  # the euro itself, before its first quoted day too, 1999-01-04
            return euro
        own = own_before_euro(key)
        return _latest_value(own.values, on, own.source)
    if currency in ASSET_CODES:
        price = _latest_value(_in_dollars(currency, on), on, "")
        return None if price is None else Rate(1.0 / price.value, price.dated, price_source(currency, price.dated))
    found = _from_fred(currency, on)
    if found is not None:
        # Only a date FRED has no rate for (a weekend, a holiday, or past its last day) can be past its last day: FRED
        # is then asked for its last day, and Valet only if ``on`` is past it, so a chart ending on a day FRED has
        # asks nothing more than before batch 51.1.
        return (_after_fred(currency, on) if found.dated < on else None) or found
    for older in _older(currency):
        found = _latest_value(older.values, min(on, _averages_to(currency)), older.source)
        if found is not None:
            return found
    return None


def rate(source: str, target: str, on: pd.Timestamp) -> Rate | None:
    """Return the units of currency ``target`` per unit of ``source`` on ``on`` (through the U.S. dollar), or None if either is not known by then."""
    if source == target:
        return Rate(1.0, on, "")
    to_source, to_target = units_per_usd(source, on), units_per_usd(target, on)
    if to_source is None or to_target is None:
        return None
    # Between the last average of one and its first day, both as they stood by that average: no month's over another's.
    ended = [last for code, found in ((source, to_source), (target, to_target)) if found.dated <= (last := _averages_to(code_of(code))) < on]
    if ended and code_of(source) != code_of(target):
        return rate(source, target, min(ended))
    sources = " and ".join(name for name in (to_source.source, to_target.source) if name)
    if by_the_month(source, on) or by_the_month(target, on):  # the rate as drawn, its month's
        return _latest_value(units_per_unit(target, source, until=on), on, sources)
    return Rate(to_target.value / to_source.value, min(to_source.dated, to_target.dated), sources)


def fred_ahead_for(currencies: Iterable[str]) -> None:
    """Ask FRED for the rates of ``currencies`` together (batch 54.8 (a), ``us_data.fred_ahead``), before ``units_per_usd_history`` reads them in turn.

    For the comparison's exchange rates (batch 54.1) and --fx's on a
    nation's chart: found 2026-12-16, four currencies asked one by one took
    about 10 s each. Nothing for the U.S. dollar, or when the downloads are
    not kept.
    """
    wanted = [series for currency in dict.fromkeys(code_of(each) for each in currencies) for series in _FRED_SERIES_OF.get(currency, ())]
    with downloads_of(FX_FRED_TOGETHER):
        fred_ahead(wanted)


def _from_fred_history(currency: str) -> list[pd.Series]:
    """``currency``'s units per U.S. dollar from FRED's rates, newest source first, each a date-indexed series of its observations; from the ECB's those of ``ECB_CURRENCIES``."""
    if currency in ECB_CURRENCIES:
        return [_from_ecb(currency)]

    def series(series_id: str, stopped: pd.Timestamp | None = None) -> pd.Series:
        frame = fred_series(series_id, revised=False, stopped=stopped)
        return frame.set_index(DATE_COLUMN)[series_id].dropna().astype(float)

    if currency == "CAD":
        return [series(FX_CAD_PER_USD)]
    if currency == "GBP":
        return [1.0 / series(FX_USD_PER_GBP)]
    if currency == "EUR":
        return [1.0 / series(FX_USD_PER_EUR), series(FX_DEM_PER_USD, stopped=FX_DEM_ENDED) / DEM_PER_EUR]
    if currency == "JPY":
        return [series(FX_JPY_PER_USD)]
    if currency == "DKK":
        return [series(FX_DKK_PER_USD)]
    if currency == "NOK":
        return [series(FX_NOK_PER_USD)]
    if currency == "KRW":
        return [series(FX_KRW_PER_USD)]
    if currency == "INR":
        return [series(FX_INR_PER_USD)]
    if currency == "CNY":
        return [series(FX_CNY_PER_USD)]
    if currency == "MXN":
        return [series(FX_MXN_PER_USD)]
    if currency == "ZAR":
        return [series(FX_ZAR_PER_USD)]
    if currency == "BRL":
        return [series(FX_BRL_PER_USD)]
    if currency == "CHF":
        return [series(FX_CHF_PER_USD)]
    if currency == "SEK":
        return [series(FX_SEK_PER_USD)]
    if currency == "AUD":
        return [1.0 / series(FX_USD_PER_AUD)]
    if currency == "NZD":
        return [1.0 / series(FX_USD_PER_NZD)]
    if currency == "ISK":
        return [series(FX_ISK_PER_USD)]
    raise ValueError(f"no exchange rate for {currency!r}")


def units_per_usd_history(
    currency: str, until: pd.Timestamp | None = None, quotes: Mapping[str, MetalQuote] | None = None
) -> pd.Series:
    """Return ``currency``'s units per U.S. dollar on every date its sources give one, oldest first (batch 14.2).

    ``units_per_usd``'s sources joined, newest first: each is read only
    before the first date of the ones after it, so a date's value is the one
    ``units_per_usd`` gives on it. A monthly or yearly average is dated by its
    period's first day, as the older sources are; that of the month the daily
    rates begin in is left out (``_averages_to``). With ``until`` past FRED's
    last day, Valet's days after it are added, to ``until`` (batch 51.1); no
    ``until``, or one FRED reaches, asks Valet nothing. A metal's ounces per
    dollar are its prices' inverse, its price of the moment among them where
    ``quotes`` has one. A euro nation's money (``money_of``): its own currency's
    months to 1998-12, then the euro's days.
    """
    code, _colon, key = currency.partition(":")
    if key:
        euro = units_per_usd_history(code, until)
        return pd.concat([own_before_euro(key).values, euro.loc[euro.index >= EURO_FROM]])
    if currency in ASSET_CODES:
        return 1.0 / _in_dollars(currency, until, (quotes or {}).get(currency))
    joined: pd.Series | None = None
    for part in [*_from_fred_history(currency), *(older.values for older in _older(currency))]:
        part = part.dropna().sort_index()
        if part.empty:
            continue
        joined = part if joined is None else pd.concat([part.loc[(part.index < joined.index[0]) & (part.index <= _averages_to(currency))], joined])
    if joined is None:
        return pd.Series(dtype=float)
    last = joined.index[-1]
    if until is not None and until > last:
        newer = _valet_after(currency, last)
        joined = pd.concat([joined, newer[newer.index <= until]])
    return joined.rename(None).rename_axis(None)


def _by_month(currency: str, per_usd: pd.Series, months: pd.DatetimeIndex) -> pd.Series:
    """``currency``'s units per U.S. dollar averaged over each of ``months`` (their first days), its last average by then where it has no rate in one; a commodity's from its price's average. A company's (14.0), known at the quarters' ends alone: the month's last figure, none in a month without one."""
    values = 1.0 / per_usd if currency in ASSET_CODES else per_usd
    by_month = values.groupby(values.index.to_period("M").to_timestamp())
    if currency in COMPANY_CODES:
        return 1.0 / by_month.last().reindex(months)
    means = by_month.mean()
    means = means.reindex(means.index.union(months)).ffill().reindex(months)
    return 1.0 / means if currency in ASSET_CODES else means


def monthly_per_usd(currency: str, months: pd.DatetimeIndex, until: pd.Timestamp | None = None) -> pd.Series:
    """``currency``'s units per U.S. dollar, the average of each of ``months`` (their first days), for a price that is a month's average itself (the share prices, batch 57); none before its first rate."""
    if currency == "USD":
        return pd.Series(1.0, index=months)
    return _by_month(currency, units_per_usd_history(currency, _whole_month(until)), months)


def _whole_month(until: pd.Timestamp | None) -> pd.Timestamp | None:
    """The last day of ``until``'s month: a month's average is of all its days, a chart that ends within it too (56.9)."""
    return None if until is None else until + pd.offsets.MonthEnd(0)


def averages_on(own: str, other: str, dates: pd.DatetimeIndex) -> tuple[np.ndarray, np.ndarray]:
    """On which of ``dates`` the rate of each of the two currencies behind ``units_per_unit(own, other)`` is its month's average, and so is worth what that month's consumer prices say, not its first day's (56.9).

    Both are where a commodity is priced by the month, its average being set against the other's. Else each by its own
    (``MONTHLY_RATES``): the króna's of a month beside a day's euro; but one that stood at a parity (``AT_PARITY_TO``)
    beside another's average, that month's too, as the mark beside the pound to 1962. The U.S. dollar's is as the
    other's, the rate between the two being that one's.
    """
    def within(*spans: tuple[pd.Timestamp, pd.Timestamp] | None) -> np.ndarray:
        found = np.zeros(len(dates), dtype=bool)
        for first, until in filter(None, spans):
            found |= (dates >= first) & (dates < until)
        return found

    goods = within(month_span(own), month_span(other))
    of_own, of_other = (goods | within(MONTHLY_RATES.get(currency)) for currency in (own, other))
    stood_own, stood_other = (within((pd.Timestamp.min, AT_PARITY_TO[currency])) if currency in AT_PARITY_TO else within() for currency in (own, other))
    of_own, of_other = of_own | of_other & stood_own, of_other | of_own & stood_other
    return of_other if own == "USD" else of_own, of_own if other == "USD" else of_other


def units_per_unit(
    own: str, other: str, until: pd.Timestamp | None = None, quotes: Mapping[str, MetalQuote] | None = None
) -> pd.Series:
    """Return the units of currency ``own`` one unit of ``other`` was worth, by date, from the first date both have a rate (batch 14.2, --fx).

    Through the U.S. dollar, as ``rate`` takes it: on each date either
    currency has a rate, each one's latest by then, so the cross rate of a
    daily rate and a monthly average (the mark's, before the euro's daily
    rate in 1999) changes with each. "CAD per USD": ``units_per_unit("CAD",
    "USD")``. ``until``, the chart's End: Valet's days after FRED's last
    added to it (``units_per_usd_history``, batch 51.1). ``quotes``: the
    metals' prices of the moment, for a chart that draws them. A commodity
    priced by the month (``MONTHLY_CODES``) has a rate a month, dated by its
    first day, from both averages of the month (``_by_month``), the whole month's
    where the End falls within it; one priced by the month over a span of its days
    (``commodities.month_span``), such a rate for each whole month of the span,
    and each day's before and after it. A company (14.0) has one at each of its
    figures' dates alone, a quarter's end, the other's latest by then: no rate
    between two, whose own days would seem to move it; two companies, on the dates
    both have a figure, never one's over the other's of the quarter before.
    """
    if own == other:
        raise ValueError(f"no exchange rate of {own!r} with itself")
    if other == "USD":
        return units_per_usd_history(own, until, quotes)
    if own == "USD":
        return (1.0 / units_per_usd_history(other, until, quotes)).rename(None)
    averaged = until is not None and (by_the_month(own, until) or by_the_month(other, until))
    per_own, per_other = (units_per_usd_history(currency, _whole_month(until) if averaged else until, quotes) for currency in (own, other))
    if per_own.empty or per_other.empty:
        return pd.Series(dtype=float)
    quarterly = [values.index for currency, values in ((own, per_own), (other, per_other)) if currency in COMPANY_CODES]
    if quarterly:
        dates = quarterly[0] if len(quarterly) == 1 else quarterly[0].intersection(quarterly[1])
        values = [each.reindex(each.index.union(dates)).ffill().reindex(dates) for each in (per_own, per_other)]
        return (values[0] / values[1]).dropna().rename(None)
    monthly = [values.index for currency, values in ((own, per_own), (other, per_other)) if currency in MONTHLY_CODES]
    if monthly:
        months = monthly[0] if len(monthly) == 1 else monthly[0].intersection(monthly[1])
        return (_by_month(own, per_own, months) / _by_month(other, per_other, months)).dropna().rename(None)
    dates = per_own.index.union(per_other.index)
    for currency, values in ((own, per_own), (other, per_other)):  # from the last average of one to its first day, no month's of the other
        last = _averages_to(code_of(currency))
        if len(later := values.index[values.index > last]):
            dates = dates[(dates <= last) | (dates >= later[0])]
    joined = pd.DataFrame({"own": per_own.reindex(dates).ffill(), "other": per_other.reindex(dates).ffill()}).dropna()
    daily = (joined["own"] / joined["other"]).rename(None)
    inside = pd.Series(False, index=daily.index)
    whole = pd.Series(False, index=daily.index)  # in a month the span holds to its end, the one its daily prices begin in left out
    for first, daily_from in filter(None, (month_span(own), month_span(other))):
        inside |= (daily.index >= first) & (daily.index < daily_from)
        whole |= (daily.index >= first) & (daily.index < daily_from.replace(day=1))
    if not inside.any():
        return daily
    months = pd.DatetimeIndex(daily.index[whole].to_period("M").unique().to_timestamp())
    older = (_by_month(own, per_own, months) / _by_month(other, per_other, months)).dropna().rename(None)
    joined_up = pd.concat([older, daily.loc[~inside]]).sort_index()
    return joined_up.loc[:until] if averaged else joined_up
