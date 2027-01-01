#!/usr/bin/env python3
"""Check the exchange rates after FRED's last day (batch 51.1, ``ratesplot.fx``), with no network.

FRED's rates and Valet's group of daily rates are stood in for by made-up series, so these hold whatever the sources
say today:

* a date FRED reaches: FRED's rate, and Valet not asked (no chart ending before FRED's last day changes, and none asks
  anything new);
* a date past FRED's last day: Valet's latest on or before it, named "Bank of Canada FXUSDCAD" (the Canadian dollar)
  or "... over FXEURCAD" (through the Canadian dollar), its value Canadian dollars per U.S. dollar over Canadian
  dollars per unit; Valet's days on or before FRED's last never read;
* a date past FRED's last day before Valet's first day after it (a weekend): FRED's rate;
* ``rate`` between two currencies past FRED's last day: the cross of Valet's two;
* ``units_per_usd_history`` and ``units_per_unit``: Valet's days after FRED's last added only with ``until`` past it,
  and only to ``until``;
* a currency held to the euro that Valet has no rate of (the Danish krone, decision 212): the euro's days after FRED's
  last, at the median of its last ten prices in euros on FRED, one odd day among them moving nothing;
* the Norwegian krone, which floats (decision 215): Valet's FXNOKCAD, through the Canadian dollar as the others; the
  won the same (decision 260), its FXKRWCAD, the rupee (decision 264), its FXINRCAD, the yuan (decision
  271), its FXCNYCAD, the peso (batch 14.3), its FXMXNCAD, and before FRED's first day of it Banco de México's rate, from the
  program's own files, and the rand (batch 14.3), its FXZARCAD, before FRED's first day of it the OECD's monthly mean and
  before that sterling's, the two within 1 % in every month from 1957 to the rand's first;
  the real (batch 14.3), its FXBRLCAD, and nothing before FRED's first day of it, 1995-01-02, and the Swiss franc, its
  FXCHFCAD, the Swedish krona, its FXSEKCAD, and the New Zealand dollar, quoted as the Australian one is, its FXNZDCAD, and nothing
  of any of the three before 1971-01-04;
* the Polish złoty, the Czech koruna, the Hungarian forint and the Romanian leu (batch 14.3), read at the ECB: a day's units per euro over its
  U.S. dollars per euro, on the days it gives both; its last held after it, neither FRED nor Valet asked; before 1999-01-04 the IMF's month,
  from the program's own files, and nothing before the IMF's first;
* a euro nation's money (13.1, ``fx.money_of``): to 1998-12 its own currency's month, from the program's own files, over the units a euro
  was fixed at, the European Union's the ECU's, and from the euro's first day the euro's own rate; Germany's the mark's throughout; the
  currencies all within 0.1 % of one another at their end; France's GDP of 1980 in U.S. dollars as the World Bank has it; into the euro
  itself no longer than to 1999; and the box for the End's rate greyed only where no amount is converted;
* the Icelandic króna (batch 14.3), which Valet has no rate of: FRED's last month held, and Valet not asked for it;
* Valet failing: FRED's rates, and its warning written once in a drawing however often a rate is asked.

    python tools/check_fx_after_fred.py

Exit status 0 only if every check passes.
"""
from __future__ import annotations

import contextlib
import io
import sys
from dataclasses import replace
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ratesplot import fx, http, plotting  # noqa: E402
from ratesplot.baked import read_series  # noqa: E402
from ratesplot.cli import parse_args  # noqa: E402
from ratesplot.config import DATE_COLUMN, EURO_NATION_KEYS, TRUE_NATIONS  # noqa: E402

FRANCE_1980_USD = 694.53

failures = 0
passed = 0


def check(name: str, ok: bool, detail: object = "") -> None:
    global failures, passed
    if ok:
        passed += 1
        print(f"ok   {name}")
    else:
        failures += 1
        print(f"FAIL {name}  [{detail}]")


# FRED's daily rates to Monday 2026-11-23, made up: CAD 1.40, USD per EUR 1.10, USD per GBP 1.30, JPY 150,
# USD per AUD 0.65, DKK 6.80 (7.48 per euro) but for one odd day, NOK 10.0, KRW 1350, INR 92, CNY 6.7, MXN 20, ZAR 18, BRL 5.5, CHF 0.80, SEK 10.5, USD per NZD 0.55, each the same every business day; ISK 124
# by the month, to 2026-10.
FRED_DAYS = pd.bdate_range("2026-11-02", "2026-11-23")
FRED_LAST = FRED_DAYS[-1]
FRED_VALUES = {"DEXCAUS": 1.40, "DEXUSEU": 1.10, "DEXUSUK": 1.30, "DEXJPUS": 150.0, "DEXUSAL": 0.65, "EXGEUS": 2.0, "DEXDNUS": 6.80, "DEXNOUS": 10.0,
               "DEXKOUS": 1350.0, "DEXINUS": 92.0, "DEXCHUS": 6.7, "DEXMXUS": 20.0, "DEXSFUS": 18.0, "DEXBZUS": 5.5, "DEXSZUS": 0.80, "DEXSDUS": 10.5, "DEXUSNZ": 0.55, "CCUSMA02ISM618N": 124.0}
ODD_DAY, ODD_KRONE = FRED_DAYS[-3], 6.90


fred_asked: list[str] = []


def fake_fred(series_id: str, revised: bool = False, stopped: pd.Timestamp | None = None) -> pd.DataFrame:
    fred_asked.append(series_id)
    days =pd.date_range("1990-01-01", "2001-12-01", freq="MS") if series_id == "EXGEUS" else pd.date_range("1957-01-01", "2026-10-01", freq="MS") if series_id == "CCUSMA02ISM618N" else FRED_DAYS
    frame = pd.DataFrame({DATE_COLUMN: days, series_id: FRED_VALUES[series_id]})
    if series_id == "DEXDNUS":
        frame.loc[frame[DATE_COLUMN] == ODD_DAY, series_id] = ODD_KRONE
    return frame


# Valet's group from 2026-11-16 to Tuesday 2026-12-01: CAD per USD 1.40 to FRED's last day, then 1.41, 1.42 ...;
# CAD per EUR 1.50 throughout, so after FRED's last the euro's units per U.S. dollar are 1.41/1.50 and so on.
VALET_DAYS = pd.bdate_range("2026-11-16", "2026-12-01")
asked: list[str] = []
valet_fails = False


def fake_valet(group: str, start: str) -> pd.DataFrame:
    asked.append(start)
    if valet_fails:
        raise RuntimeError("Valet down (made up)")
    after = (VALET_DAYS > FRED_LAST).cumsum()
    frame = pd.DataFrame({
        "FXUSDCAD": [1.40 + 0.01 * n for n in after],
        "FXEURCAD": 1.50, "FXGBPCAD": 1.80, "FXJPYCAD": 0.0095, "FXAUDCAD": 0.92, "FXNOKCAD": 0.135, "FXKRWCAD": 0.001074, "FXINRCAD": 0.01548, "FXCNYCAD": 0.2130, "FXMXNCAD": 0.0721, "FXZARCAD": 0.0808, "FXBRLCAD": 0.2580, "FXCHFCAD": 1.7500, "FXSEKCAD": 0.1380, "FXNZDCAD": 0.7700,
    }, index=VALET_DAYS)
    return frame[frame.index >= pd.Timestamp(start)]


fx.fred_series = fake_fred
fx.valet_group_download = fake_valet

# A date FRED reaches.
asked.clear()
found = fx.units_per_usd("CAD", pd.Timestamp("2026-11-20"))
check("a date FRED reaches: FRED's rate", found is not None and found.value == 1.40 and found.source == "FRED DEXCAUS", found)
check("a day FRED has a rate for: FRED asked once, as before batch 51.1 (no look for its last day)", fred_asked == ["DEXCAUS"], fred_asked)
found = fx.units_per_usd("CAD", FRED_LAST)
check("FRED's last day itself: FRED's rate", found is not None and found.source == "FRED DEXCAUS" and found.dated == FRED_LAST, found)
check("Valet not asked for a date FRED reaches", asked == [], asked)

# Past FRED's last day.
found = fx.units_per_usd("CAD", pd.Timestamp("2026-12-01"))
check("past FRED's last day: Valet's latest, named", found is not None and abs(found.value - 1.46) < 1e-9
      and found.dated == pd.Timestamp("2026-12-01") and found.source == "Bank of Canada FXUSDCAD", found)
check("Valet asked from a week before FRED's last day", asked[-1:] == [(FRED_LAST - pd.Timedelta(days=7)).strftime("%Y-%m-%d")], asked)
found = fx.units_per_usd("EUR", pd.Timestamp("2026-11-26"))
check("the euro through the Canadian dollar: FXUSDCAD over FXEURCAD", found is not None and abs(found.value - 1.43 / 1.50) < 1e-9
      and found.source == "Bank of Canada FXUSDCAD over FXEURCAD", found)
found = fx.units_per_usd("GBP", pd.Timestamp("2026-11-29"))  # a Sunday: Friday's
check("a weekend past FRED's last day: Valet's Friday", found is not None and found.dated == pd.Timestamp("2026-11-27")
      and abs(found.value - 1.44 / 1.80) < 1e-9, found)
cross = fx.rate("EUR", "CAD", pd.Timestamp("2026-12-01"))
check("rate between two currencies past FRED's last day: Valet's cross (CAD per EUR 1.50)", cross is not None and abs(cross.value - 1.50) < 1e-9, cross)
usd = fx.rate("CAD", "USD", pd.Timestamp("2026-12-01"))
check("U.S. dollars per Canadian dollar past FRED's last day", usd is not None and abs(usd.value - 1 / 1.46) < 1e-9 and usd.source == "Bank of Canada FXUSDCAD", usd)

# The krone, held to the euro, which Valet has no rate of: the euro's at 7.48 kroner.
found = fx.units_per_usd("DKK", pd.Timestamp("2026-12-01"))
check("the krone past FRED's last day: the euro's rate at FRED's last kroner per euro, the odd day left aside",
      found is not None and abs(found.value - 1.46 / 1.50 * 7.48) < 1e-9 and found.dated == pd.Timestamp("2026-12-01")
      and found.source == "Bank of Canada FXUSDCAD over FXEURCAD, at the DKK per EUR of FRED's last days", found)
found = fx.units_per_usd("DKK", ODD_DAY)
check("the krone on a day FRED reaches: FRED's own, the odd one too", found is not None and found.value == ODD_KRONE and found.source == "FRED DEXDNUS", found)
krone = fx.units_per_unit("DKK", "EUR", until=pd.Timestamp("2026-12-01"))
check("kroner per euro after FRED's last: 7.48 to until",
      krone.index[-1] == pd.Timestamp("2026-12-01") and (krone[krone.index > FRED_LAST] - 7.48).abs().max() < 1e-9, krone.tail(3))

# The Norwegian krone, on Valet (decision 215): FXUSDCAD over FXNOKCAD past FRED's last day, FRED's own before.
found = fx.units_per_usd("NOK", pd.Timestamp("2026-12-01"))
check("the Norwegian krone past FRED's last day: FXUSDCAD over FXNOKCAD", found is not None and abs(found.value - 1.46 / 0.135) < 1e-9
      and found.dated == pd.Timestamp("2026-12-01") and found.source == "Bank of Canada FXUSDCAD over FXNOKCAD", found)
found = fx.units_per_usd("NOK", pd.Timestamp("2026-11-20"))
check("the Norwegian krone on a day FRED reaches: FRED's own", found is not None and found.value == 10.0 and found.source == "FRED DEXNOUS", found)

# The won, on Valet to four figures (decision 260): FXUSDCAD over FXKRWCAD past FRED's last day, FRED's own before.
found = fx.units_per_usd("KRW", pd.Timestamp("2026-12-01"))
check("the won past FRED's last day: FXUSDCAD over FXKRWCAD", found is not None and abs(found.value - 1.46 / 0.001074) < 1e-6
      and found.dated == pd.Timestamp("2026-12-01") and found.source == "Bank of Canada FXUSDCAD over FXKRWCAD", found)
found = fx.units_per_usd("KRW", pd.Timestamp("2026-11-20"))
check("the won on a day FRED reaches: FRED's own", found is not None and found.value == 1350.0 and found.source == "FRED DEXKOUS", found)

# The rupee, the same (decision 264).
found = fx.units_per_usd("INR", pd.Timestamp("2026-12-01"))
check("the rupee past FRED's last day: FXUSDCAD over FXINRCAD", found is not None and abs(found.value - 1.46 / 0.01548) < 1e-6
      and found.dated == pd.Timestamp("2026-12-01") and found.source == "Bank of Canada FXUSDCAD over FXINRCAD", found)
found = fx.units_per_usd("INR", pd.Timestamp("2026-11-20"))
check("the rupee on a day FRED reaches: FRED's own", found is not None and found.value == 92.0 and found.source == "FRED DEXINUS", found)
# The yuan, the same (decision 271).
found = fx.units_per_usd("CNY", pd.Timestamp("2026-12-01"))
check("the yuan past FRED's last day: FXUSDCAD over FXCNYCAD", found is not None and abs(found.value - 1.46 / 0.2130) < 1e-6
      and found.dated == pd.Timestamp("2026-12-01") and found.source == "Bank of Canada FXUSDCAD over FXCNYCAD", found)
found = fx.units_per_usd("CNY", pd.Timestamp("2026-11-20"))
check("the yuan on a day FRED reaches: FRED's own", found is not None and found.value == 6.7 and found.source == "FRED DEXCHUS", found)
# The peso, the same (batch 14.3), and a day before FRED's first: Banco de México's own rate, its last by then.
found = fx.units_per_usd("MXN", pd.Timestamp("2026-12-01"))
check("the peso past FRED's last day: FXUSDCAD over FXMXNCAD", found is not None and abs(found.value - 1.46 / 0.0721) < 1e-6
      and found.dated == pd.Timestamp("2026-12-01") and found.source == "Bank of Canada FXUSDCAD over FXMXNCAD", found)
found = fx.units_per_usd("MXN", pd.Timestamp("2026-11-20"))
check("the peso on a day FRED reaches: FRED's own", found is not None and found.value == 20.0 and found.source == "FRED DEXMXUS", found)
found = fx.units_per_usd("MXN", pd.Timestamp("1970-01-04"))
check("the peso before FRED's: Banco de México's, 0.0125 present pesos, 12.50 of the old", found is not None and found.value == 0.0125
      and found.dated <= pd.Timestamp("1970-01-04") and found.source == "Banco de México SF63528", found)
found = fx.units_per_usd("MXN", pd.Timestamp("1950-01-01"))
check("the peso before 1954: none", found is None, found)
# The rand, the same (batch 14.3): before FRED's first day the OECD's month, before 1957 two over the dollars of a pound
# sterling, from the program's own files; nothing before 1946.
found = fx.units_per_usd("ZAR", pd.Timestamp("2026-12-01"))
check("the rand past FRED's last day: FXUSDCAD over FXZARCAD", found is not None and abs(found.value - 1.46 / 0.0808) < 1e-6
      and found.dated == pd.Timestamp("2026-12-01") and found.source == "Bank of Canada FXUSDCAD over FXZARCAD", found)
found = fx.units_per_usd("ZAR", pd.Timestamp("2026-11-20"))
check("the rand on a day FRED reaches: FRED's own", found is not None and found.value == 18.0 and found.source == "FRED DEXSFUS", found)
found = fx.units_per_usd("ZAR", pd.Timestamp("1965-06-15"))
check("the rand before FRED's: the OECD's month, 0.714286 a dollar", found is not None and found.value == 0.714286
      and found.dated == pd.Timestamp("1965-06-01") and found.source == "FRED CCUSMA02ZAM618N", found)
found = fx.units_per_usd("ZAR", pd.Timestamp("1950-06-15"))
check("the rand before 1957: two over sterling's dollars", found is not None and abs(found.value - 2 / 2.801) < 1e-9
      and found.dated == pd.Timestamp("1950-06-01") and found.source == "BoE millennium M15 at 2 rand per pound", found)
found = fx.units_per_usd("ZAR", pd.Timestamp("1945-12-31"))
check("the rand before 1946: none", found is None, found)
months, sterling = (older.values for older in fx._older("ZAR"))
both = (sterling / months - 1).loc["1957-01":"1961-01"].dropna().abs()
check("sterling's rate within 1 % of the OECD's in each of the 49 months from 1957-01 to 1961-01, before the rand was", len(both) == 49 and both.max() < 0.01,
      f"{len(both)} months, {both.max():.2%} at most, {both.idxmax():%Y-%m}")

# The real (batch 14.3), which no older rate goes before.
found = fx.units_per_usd("BRL", pd.Timestamp("2026-12-01"))
check("the real past FRED's last day: FXUSDCAD over FXBRLCAD", found is not None and abs(found.value - 1.46 / 0.2580) < 1e-6
      and found.dated == pd.Timestamp("2026-12-01") and found.source == "Bank of Canada FXUSDCAD over FXBRLCAD", found)
found = fx.units_per_usd("BRL", pd.Timestamp("2026-11-20"))
check("the real on a day FRED reaches: FRED's own", found is not None and found.value == 5.5 and found.source == "FRED DEXBZUS", found)
first_real = fx.units_per_usd_history("BRL").index[0]
found = fx.units_per_usd("BRL", first_real - pd.Timedelta(days=1))
check("the real before FRED's first day of it: none", found is None, (f"{first_real:%Y-%m-%d}", found))
# The Swiss franc (batch 14.3), the same.
found = fx.units_per_usd("CHF", pd.Timestamp("2026-12-01"))
check("the Swiss franc past FRED's last day: FXUSDCAD over FXCHFCAD", found is not None and abs(found.value - 1.46 / 1.75) < 1e-6
      and found.dated == pd.Timestamp("2026-12-01") and found.source == "Bank of Canada FXUSDCAD over FXCHFCAD", found)
found = fx.units_per_usd("CHF", pd.Timestamp("2026-11-20"))
check("the Swiss franc on a day FRED reaches: FRED's own", found is not None and found.value == 0.80 and found.source == "FRED DEXSZUS", found)
found = fx.units_per_usd("CHF", fx.units_per_usd_history("CHF").index[0] - pd.Timedelta(days=1))
check("the Swiss franc before FRED's first day of it: none", found is None, found)
# The Swedish krona (batch 14.3), the same.
found = fx.units_per_usd("SEK", pd.Timestamp("2026-12-01"))
check("the Swedish krona past FRED's last day: FXUSDCAD over FXSEKCAD", found is not None and abs(found.value - 1.46 / 0.138) < 1e-6
      and found.dated == pd.Timestamp("2026-12-01") and found.source == "Bank of Canada FXUSDCAD over FXSEKCAD", found)
found = fx.units_per_usd("SEK", pd.Timestamp("2026-11-20"))
check("the Swedish krona on a day FRED reaches: FRED's own", found is not None and found.value == 10.5 and found.source == "FRED DEXSDUS", found)
found = fx.units_per_usd("SEK", fx.units_per_usd_history("SEK").index[0] - pd.Timedelta(days=1))
check("the Swedish krona before FRED's first day of it: none", found is None, found)
# The New Zealand dollar (batch 14.3), the same, FRED's its U.S. dollars.
found = fx.units_per_usd("NZD", pd.Timestamp("2026-12-01"))
check("the New Zealand dollar past FRED's last day: FXUSDCAD over FXNZDCAD", found is not None and abs(found.value - 1.46 / 0.77) < 1e-6
      and found.dated == pd.Timestamp("2026-12-01") and found.source == "Bank of Canada FXUSDCAD over FXNZDCAD", found)
found = fx.units_per_usd("NZD", pd.Timestamp("2026-11-20"))
check("the New Zealand dollar on a day FRED reaches: one over FRED's own", found is not None and abs(found.value - 1 / 0.55) < 1e-9 and found.source.startswith("FRED DEXUSNZ"), found)
found = fx.units_per_usd("NZD", fx.units_per_usd_history("NZD").index[0] - pd.Timedelta(days=1))
check("the New Zealand dollar before FRED's first day of it: none", found is None, found)

# The Icelandic króna (batch 14.3), on FRED by the month alone.
asked.clear()
found = fx.units_per_usd("ISK", pd.Timestamp("2026-12-01"))
check("the króna past FRED's last month: that month's rate, Valet not asked", found is not None and found.value == 124.0 and found.source.startswith("FRED CCUSMA02ISM618N") and asked == [], (found, asked))
found = fx.units_per_usd("ISK", pd.Timestamp("2026-09-20"))
check("the króna in a month FRED has: its mean", found is not None and found.value == 124.0 and found.dated == pd.Timestamp("2026-09-01"), found)
whole = fx.units_per_usd_history("ISK", until=pd.Timestamp("2026-12-01"))
check("its history to a day past FRED's last month: no day added", whole.index[-1] == pd.Timestamp("2026-10-01") and whole.index[0] == pd.Timestamp("1957-01-01") and asked == [], (whole.index[0], whole.index[-1], asked))
cross = fx.units_per_unit("ISK", "EUR", until=pd.Timestamp("2026-12-01"))
check("krónur per euro after both's last on FRED: the month's króna at the euro's days", abs(cross.iloc[-1] - 124.0 / (1.46 / 1.50)) < 1e-6, cross.tail(2).to_dict())
found = fx.units_per_usd("ISK", pd.Timestamp("1956-12-31"))
check("the króna before FRED's first month of it: none", found is None, found)

# The złoty, the koruna, the forint and the leu (batch 14.3), at the ECB: made up, each the same every working day from 1999-01-04 to
# 2026-11-30, but for the last three days, the dollar's rate missing on one of them.
ECB_DAYS = pd.bdate_range("1999-01-04", "2026-11-30")
ECB_VALUES = {"PLN": 4.40, "CZK": 24.2, "HUF": 385.0, "RON": 5.50, "USD": 1.10}
ecb_asked: list[tuple[str, str, int]] = []


def fake_ecb(key: str, unit: str, together: tuple[str, ...]) -> pd.Series:
    ecb_asked.append((key, unit, len(together)))
    values = pd.Series(ECB_VALUES[unit], index=ECB_DAYS)
    return values.drop(pd.Timestamp("2026-11-27")) if unit == "USD" else values.where(values.index < "2026-11-26", values * 1.1)


fx.ecb_exchange_rate = fake_ecb
fred_asked.clear()
asked.clear()
for currency, name, first, value in (("PLN", "złoty", "1957-01", 0.0004), ("CZK", "koruna", "1993-01", 28.927), ("HUF", "forint", "1968-01", 60.0), ("RON", "leu", "1957-01", 0.0006)):
    nation = {"PLN": "POL", "CZK": "CZE", "HUF": "HUN", "RON": "ROU"}[currency]
    found = fx.units_per_usd(currency, pd.Timestamp("2026-11-22"))  # a Sunday: Friday's
    check(f"the {name}: the ECB's {ECB_VALUES[currency]:g} a euro over its 1.10 dollars a euro", found is not None and abs(found.value - ECB_VALUES[currency] / 1.10) < 1e-9
          and found.dated == pd.Timestamp("2026-11-20") and found.source == f"ECB EXR.D.{currency}.EUR.SP00.A over D.USD.EUR.SP00.A", found)
    found = fx.units_per_usd(currency, pd.Timestamp("2026-11-27"))
    check(f"the {name} on a day without the dollar's: the day before's", found is not None and found.dated == pd.Timestamp("2026-11-26") and abs(found.value - ECB_VALUES[currency] * 1.1 / 1.10) < 1e-9, found)
    found = fx.units_per_usd(currency, pd.Timestamp("2026-12-24"))
    check(f"the {name} past the ECB's last day: that day's", found is not None and found.dated == pd.Timestamp("2026-11-30"), found)
    found = fx.units_per_usd(currency, pd.Timestamp(first) + pd.Timedelta(days=20))
    check(f"the {name} in the IMF's first month, {first}: its mean, {value:g} in the money of today", found is not None and abs(found.value - value) < 1e-9
          and found.dated == pd.Timestamp(first) and found.source == f"IMF {nation}.XDC_USD.PA_RT.M", found)
    found = fx.units_per_usd(currency, pd.Timestamp("1999-01-03"))
    check(f"the {name} the day before the ECB's first: the IMF's 1998-12", found is not None and found.dated == pd.Timestamp("1998-12-01") and found.source.startswith("IMF "), found)
    found = fx.units_per_usd(currency, pd.Timestamp(first) - pd.Timedelta(days=1))
    check(f"the {name} before the IMF's first month: none", found is None, found)
    whole = fx.units_per_usd_history(currency, until=pd.Timestamp("2026-12-24"))
    check(f"the {name}'s history: the IMF's months, then the ECB's days, no day added after its last", whole.index[0] == pd.Timestamp(first) and whole.index[-1] == pd.Timestamp("2026-11-30")
          and list(whole.index[(whole.index >= "1998-12-01")][:2]) == [pd.Timestamp("1998-12-01"), pd.Timestamp("1999-01-04")], (whole.index[0], whole.index[-1]))
check("... neither FRED nor Valet asked for any of the four, the ECB always for its five rates together", fred_asked == [] and asked == [] and {together for _key, _unit, together in ecb_asked} == {5}, (fred_asked, asked, ecb_asked[:2]))

# A Saturday right after FRED's last (a Monday here would be Valet's next day): none after it yet on a weekend before.
saved = VALET_DAYS
VALET_DAYS = pd.bdate_range("2026-11-16", "2026-11-23")  # Valet no further than FRED yet
found = fx.units_per_usd("CAD", pd.Timestamp("2026-11-24"))
check("past FRED's last day, Valet with no day after it yet: FRED's rate", found is not None and found.source == "FRED DEXCAUS", found)
VALET_DAYS = saved

# Histories.
asked.clear()
history = fx.units_per_usd_history("CAD")
check("a history without until: FRED's alone, Valet not asked", history.index[-1] == FRED_LAST and asked == [], (history.index[-1], asked))
history = fx.units_per_usd_history("CAD", until=pd.Timestamp("2026-11-20"))
check("a history with until FRED reaches: Valet not asked", history.index[-1] == FRED_LAST and asked == [], (history.index[-1], asked))
history = fx.units_per_usd_history("CAD", until=pd.Timestamp("2026-11-27"))
tail = history[history.index > FRED_LAST]
check("a history with until past FRED's last: Valet's days after it, to until",
      list(tail.index) == list(pd.bdate_range("2026-11-24", "2026-11-27")) and abs(tail.iloc[-1] - 1.44) < 1e-9, tail)
fred_part = history[(history.index >= FRED_DAYS[0]) & (history.index <= FRED_LAST)]
check("FRED's days kept as they were", len(fred_part) == len(FRED_DAYS) and (fred_part == 1.40).all(), fred_part.tail(3))
cross_history = fx.units_per_unit("CAD", "EUR", until=pd.Timestamp("2026-12-01"))
check("units_per_unit with until: the cross after FRED's last (CAD per EUR 1.50)",
      cross_history.index[-1] == pd.Timestamp("2026-12-01") and abs(cross_history.iloc[-1] - 1.50) < 1e-9, cross_history.tail(2))
plain = fx.units_per_unit("CAD", "EUR")
check("units_per_unit without until: FRED's last day its last", plain.index[-1] == FRED_LAST, plain.index[-1])

# A euro nation's money before 1999 (13.1). FRED's rate of the euro begins in 2026 here, the mark's months are 2 a dollar.
end_1995 = pd.Timestamp("1995-12-31")
lire = read_series("g5", "EXITUS")
found = fx.units_per_usd("EUR:it", end_1995)
check("Italy's money at the end of 1995: the lira's month, over 1936.27, named", found is not None and abs(found.value - lire["1995-12-01"] / 1936.27) < 1e-12
      and found.dated == pd.Timestamp("1995-12-01") and found.source == "FRED EXITUS at 1936.27 lire per euro", found)
irish, ecu = fx.units_per_usd("EUR:ie", end_1995), fx.units_per_usd("EUR:eu", end_1995)
check("... Ireland's by U.S. dollars a pound, the Union's by U.S. dollars an ECU", abs(irish.value * read_series("g5", "EXUSIR")["1995-12-01"] * 0.787564 - 1) < 1e-12
      and abs(ecu.value * read_series("g5", "ert_bil_eur_m.USD")["1995-12-01"] - 1) < 1e-12 and "Eurostat" in ecu.source, (irish, ecu))
check("Germany's money is the euro, the mark before it", fx.money_of("de") == "EUR" and abs(fx.units_per_usd("EUR", end_1995).value - 2.0 / 1.95583) < 1e-12 and fx.money_of("us") == "USD")
check("every other euro nation has its own", {nation.key for nation in TRUE_NATIONS if nation.currency == "EUR"} - {"de"} == set(fx.OWN_CURRENCY)
      and set(fx.OWN_CURRENCY) == set(fx.OWN_CURRENCY_SAID) == {*EURO_NATION_KEYS, "eu"} and all(fx.money_of(key) == f"EUR:{key}" for key in fx.OWN_CURRENCY))
check("... its last month's within 0.1 % of the others'", (lambda last: max(last) / min(last) < 1.001)([float(fx.own_before_euro(key).values.iloc[-1]) for key in fx.OWN_CURRENCY]))
today = pd.Timestamp("2026-11-20")
check("from the euro's first day on, the euro's own", all(fx.units_per_usd("EUR:it", day) == fx.units_per_usd("EUR", day) is not None
      for day in (*pd.date_range("1999-01-01", "1999-01-05"), pd.Timestamp("2001-06-30"), today)))
history, euro_history = fx.units_per_usd_history("EUR:it", until=today), fx.units_per_usd_history("EUR", until=today)
check("its history: the lira's months to 1998-12, then the euro's own", list(history.loc[:"1998-12-31"].index) == list(lire.dropna().index)
      and history.loc["1999":].equals(euro_history.loc["1999":]) and history.index.is_monotonic_increasing, history.index)
# The World Bank's GDP of France in 1980 (NY.GDP.MKTP.CD, read 2026-12-29): 694.53 billion U.S. dollars; INSEE's as the program draws it, 447.42 billion euros at 6.55957 francs.
year = fx.units_per_usd_history("EUR:fr").loc["1980"].mean()
check("France's GDP of 1980 at the year's rate is the World Bank's within 0.1 %", abs(447.42 / year / FRANCE_1980_USD - 1) < 0.001, 447.42 / year)


def converted(key: str, currency: str, *line: str):
    config = replace(parse_args(["--no-gui", f"--na:{key}", "--gdp", *line]))
    return plotting.conversion_to(currency, fx.money_of(key), config, by_date=not config.end_rates)


dollars = converted("it", "USD", "--no-end-rates", "-s:1995", "--e:2026-11-20")
check("each amount at its date's rate: the lira's, then the euro's, and the log says so", dollars.own == "EUR" and abs(dollars.by_date["1995-12-01"] - 1936.27 / lire["1995-12-01"]) < 1e-12
      and dollars.by_date.iloc[-1] == 1.10 and "before 1999 FRED EXITUS at 1936.27 lire per euro" in plotting.rate_said(dollars), plotting.rate_said(dollars))
ounces = converted("it", "XAU", "--no-end-rates", "-s:1995", "--e:1999-01-02")
check("... on a chart ended in the euro's first days too, where the other's rate, gold's here, is of the year before", "before 1999 FRED EXITUS" in ounces.source and ounces.dated < pd.Timestamp("1999-01-01"), ounces)
marks = converted("it", "EUR", "--no-end-rates", "-s:1995", "--e:2026-11-20")
check("into the euro itself: by the mark to 1998-12, one from then, no rate after its first day", abs(marks.by_date["1995-12-01"] - (2.0 / 1.95583) / (lire["1995-12-01"] / 1936.27)) < 1e-12
      and (marks.by_date.loc["1999":] == 1.0).all() and len(marks.by_date.loc["1999":]) == 1 and marks.rate == 1.0, marks.by_date.tail(3))
first = converted("it", "EUR", "--no-end-rates", "-s:1995", "--e:1999-01-02")
check("... on a chart ended before the euro's first quoted day too", first.by_date["1999-01-01"] == 1.0 and first.rate == 1.0 and first.by_date.index[-1] == pd.Timestamp("1999-01-01"), first)
ended = converted("it", "USD", "-s:1995", "--e:1996-06-30")
check("a chart ended before the euro: every amount at the lira's rate then", ended.by_date is None and abs(ended.rate - 1936.27 / lire["1996-06-01"]) < 1e-12, ended)


def greyed(*line: str) -> bool:
    return parse_args(["--no-gui", "--com:gdp", *line]).end_rates_bring_nothing is not None


check("the End's rate or each date's: nothing to choose among nations in euros from 1999 on, or of Germany alone",
      greyed("--na:fr,it", "--master:eur", "-s:1999-01-01") and greyed("--na:de", "--master:eur", "-s:1980") and not greyed("--na:fr,it", "--base:de", "-s:1998-12-31")
      and not greyed("--na:fr,it", "--base:de", "--ttm", "-s:1999-06-30") and not greyed("--na:fr,us", "--base:de", "-s:2010"))

# Valet failing: FRED's rate, its warning once in a drawing.
valet_fails = True
out = io.StringIO()
with contextlib.redirect_stdout(out), http.drawing_downloads():
    first = fx.units_per_usd("CAD", pd.Timestamp("2026-12-01"))
    second = fx.units_per_usd("EUR", pd.Timestamp("2026-12-01"))
    third = fx.units_per_usd("DKK", pd.Timestamp("2026-12-01"))
    fourth = fx.units_per_usd("NOK", pd.Timestamp("2026-12-01"))
written = out.getvalue().count("Bank of Canada's daily exchange rates unavailable")
check("Valet failing: FRED's rates", first is not None and first.source == "FRED DEXCAUS" and second is not None
      and second.source == "FRED DEXUSEU" and third is not None and third.source == "FRED DEXDNUS"
      and fourth is not None and fourth.source == "FRED DEXNOUS", (first, second, third, fourth))
check("Valet failing: its warning once in a drawing", written == 1, out.getvalue())

print(f"\n{passed} of {passed + failures} checks passed")
sys.exit(1 if failures else 0)
