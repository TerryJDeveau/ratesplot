"""The balance of payments (batch 23, --payments[:LIST]): money coming into a nation against money going out.

Two pairs, one drawn at a time (decision 61, 2026-10-24):

* ``current``: the current account's credits (exports of goods and services,
  primary income received, secondary income received) against its debits
  (imports, primary income paid, secondary income paid). Their gap is the
  current account balance, the headline figure, and by the balance of
  payments' identity also the nation's net borrowing from abroad.
* ``trade``: exports against imports of goods and services. Their gap is the
  trade balance.

Not gross inflows against gross outflows over the whole statement: the balance
of payments is double entry (current account + capital account - financial
account + errors and omissions = 0), so those two totals would lie on top of
each other. The financial account waits (plan 23).

Each nation's reader returns one frame, ``[DATE, PAYMENTS_CREDITS_COLUMN,
PAYMENTS_DEBITS_COLUMN]``, in the nation's currency (units, not millions),
each value the sum over the trailing twelve months to its date, dated by the
last day of its last quarter, as GDP and interest are (``frames.at_quarter_end``);
Germany's, whose figures are monthly, one each month, by the month's last day.
``plotting`` merges it into the macro frame, so that it is measured (-r, -p,
--constant, --master), fitted (--reg, decision 62), projected (--projections)
and exported as the other amounts are.

The sources, measured 2026-11-11 from Buddug (the batch's measurement note):

* U.S.: the BEA's international transactions through FRED, under the IMF's
  sixth manual (BPM6) from 1999-Q1, quarterly, seasonally adjusted, millions
  of dollars a quarter (not annualised): IEAX and IEAM (table 1.1, lines 1 and
  31) and IEAXGS and IEAMGS (lines 2 and 32). Before 1999 the fifth manual's
  (BPM5) figures from 1960-Q1, stopped at 2014-Q1, billions, debits negative:
  BOPX and BOPM (goods, services and income, without transfers) and BOPXGS and
  BOPMGS; their current account balance BOPBCA gives the net unilateral
  transfers (BOPBCA - BOPX - BOPM), put on the side its sign puts it, so that
  the gap is the current account balance in both. Joined end to end at
  1999-Q1, nothing scaled, as every join of the program's is drawn: at the
  join the older is 3.4 % under the newer for the credits (BPM5 has no
  transfers received), 1.6 % for the debits, 0.6 % for exports, 0.8 % over
  for imports. Trade's quarters after IEAXGS's and IEAMGS's last from the
  monthly trade release, BOPTEXP and BOPTIMP, whose three months add up to
  them (``US_MONTHLY_TRADE_SERIES``, batch 43.3).
* Canada: Statistics Canada's international accounts, quarterly, seasonally
  adjusted, millions of dollars a quarter: 36-10-0018 (BPM6) from 1981-Q1,
  receipts and payments of the total current account and of goods and
  services; before 1981 the same lines of 36-10-0047 (BPM5, 1946-Q1 to
  2012-Q2, archived, no longer updated), baked once into ``cdn_archive_data``
  and never asked for again (Terry, 2026-11-11). Joined end to end at
  1981-Q1, nothing scaled: there
  the older is 1.4 % under the newer for the receipts, 1.9 % for the
  payments, 1.0 % for exports, 1.2 % for imports. Trade's quarters after
  36-10-0018's last from the monthly trade release, goods (12-10-0011) and
  services (12-10-0144), whose three months add up to them
  (``config.STATCAN_CDN_MONTHLY_TRADE_VECTORS``, batch 43.3c).
* The UK: the ONS's balance of payments (dataset PNBP), quarterly from 1955
  Q1, seasonally adjusted, £m a quarter, under BPM6 throughout: HBON and
  HBOO, the current account's credits and debits (HBON less HBOO is the
  balance, HBOP, exactly), and IKBH and IKBI, exports and imports of goods
  and services. One series each, no join; IKBH's and IKBI's quarters after
  PNBP's last from the monthly trade release (``uk_data.ONS_SOONER``, batch
  43.3).
* Germany: the Bundesbank's balance of payments (``de_data.DE_PAYMENTS_SERIES``),
  monthly from 1971-01, unadjusted (its only whole monthly figures), millions
  of euros a month, the Deutsche Mark years in euros at 1.95583: West
  Germany's to 1990-06 and all of Germany's from 1990-07, in one series, no
  join. The credits and debits are each the sum of goods, services, primary
  income and secondary income (credits less debits is the Bundesbank's
  current account balance within 0.002 million a month); trade, of goods and
  services alone. Each month's twelve-month sum, dated by the month's last
  day, not a sum of quarters (decision 128's call; alternative: quarterly,
  as the other three). So the sums ending 1990-07 to 1991-05 hold months of
  both territories: per person, each is over its months' mean population
  (``de_data.payments_population``). -r divides them by the GDP drawn,
  West Germany's until 1991-09-30, so the sums holding all of Germany's
  months read high until 1991-12-31, by up to 14.4 % (all of Germany's GDP
  to 1991-12-31 over West Germany's to 1991-09-30), where Germany's debt
  and interest, each a year's figure until 1991, meet GDP's territory; and
  each month's sum is over GDP's latest quarter, so the ratio runs up within
  a quarter by up to its growth (about 2 % a quarter in the 1970s, 1 %
  since 2010), which batch 42.3's filled-in sums would smooth.
* France (batch 14.3's second stage): Eurostat's balance of payments with
  the rest of the world (``de_data.EUROSTAT_QUERIES``), millions of euros a
  quarter, unadjusted, under BPM6: ``bop_c6_q`` from 1999-Q1, the current
  account's (CA) and goods and services' (GS) credits and debits (credits
  less debits is its balance within a million). After its last quarter the
  whole quarters of its monthly figures (``bop_c6_m``, from 2008-01), whose
  three months add up to the quarter within 3 million in all 74 quarters
  from 2008 (measured 2026-11-21: the quarters to 2026-Q2, the months to
  2026-09). Nothing before 1999: the IMF's quarters from 1975 are in U.S.
  dollars alone (decision 172's call).
* Portugal (batch 14.3, decision 175): the same datasets for geo PT, both
  from 1996 (``bop_c6_q`` from 1996-Q1, ``bop_c6_m`` from 1996-01), whose
  three months add up to the quarter within 2 million in all 122 quarters
  (measured 2026-11-22: the quarters to 2026-Q2, the months to 2026-09).
* Italy (batch 14.3, decision 177): the same datasets for geo IT,
  ``bop_c6_q`` from 1995-Q1, ``bop_c6_m`` from 2008-01, whose three months
  add up to the quarter within 2 million in all 74 quarters (measured
  2026-11-22: the quarters to 2026-Q2, the months to 2026-09).
* Spain (batch 14.3, decision 180): the same datasets for geo ES,
  ``bop_c6_q`` from 1993-Q1; ``bop_c6_m`` from 2008-01 for the current
  account, whose three months add up to the quarter within 1 million in
  all 74 quarters, but with no goods and services (all its months empty,
  measured 2026-11-23): exports and imports end at their quarters
  (``de_data.EURO_MONTHS_MISSING``).
* The Netherlands (batch 14.3, decision 182): the same datasets for geo
  NL, ``bop_c6_q`` from 2003-Q2, credits less debits equal to the balance
  within 1 million in all 93 quarters; ``bop_c6_m`` holds neither pair (all
  429 months of each empty, measured 2026-11-23): both end at their
  quarters (``de_data.EURO_MONTHS_MISSING``).
* Finland (batch 14.3, decision 210): the same datasets for geo FI,
  ``bop_c6_q`` from 1995-Q1, credits less debits equal to the balance
  within 1 million in all 126 quarters; ``bop_c6_m`` from 2006-01, both
  pairs (measured 2026-12-10).
* Ireland (batch 14.3, decision 211): the same datasets for geo IE,
  ``bop_c6_q`` from 2002-Q1, credits less debits equal to the balance
  within 1 million in all 98 quarters; ``bop_c6_m`` holds neither pair
  (all 429 months of each empty, measured 2026-12-10), as the
  Netherlands'.
* Denmark (batch 14.3, decision 212): the same datasets for geo DK, in
  kroner, ``bop_c6_q`` from 2005-Q1, ``bop_c6_m`` from 2005-01, both
  pairs, whose three months add up to the quarter within 0.17 % in the
  quarters to 2024 and 0.54 % since, the months revised after the
  quarters (measured 2026-12-10).
* Norway (batch 14.3, decision 215): the same datasets for geo NO, in
  kroner, ``bop_c6_q`` from 2012-Q1, both pairs; ``bop_c6_m`` holds
  neither (measured 2026-12-15), as the Netherlands' and Ireland's.
* Sweden (batch 14.3): the same datasets for geo SE, in kronor, ``bop_c6_q``
  from 1992-Q1, both pairs; ``bop_c6_m`` from 2008-01 is not read, the
  current account's three months standing up to 2.3 % off their quarter
  (measured 2026-12-26).
* Poland, Czechia, Hungary and Romania (batch 14.3): the same datasets for geo PL, CZ,
  HU and RO, each in its own money, both pairs: ``bop_c6_q`` from 2004-Q1, 1993-Q1,
  1995-Q1 and 1999-Q1; ``bop_c6_m`` from 2004-01, 2004-01, 2008-01 and 2007-01, whose three
  months add up to the quarter, 0.007 % apart on average, but for Czechia's latest
  quarter, 0.6 % off until it is revised (measured 2026-12-27).
* New Zealand (batch 14.3): the IMF's, as South Korea's, from 2000-Q1; credits
  less debits equal the current account balance within US$1.7 million (measured
  2026-12-26). Each quarter in New Zealand dollars at its mean rate, then four
  quarters' sums (``nz_data.payments_quarters``).
* Iceland (batch 14.3): Eurostat's quarters (``bop_c6_q``), in krónur, from
  1995-Q1, four summed (``is_data.payments_quarters``); it has no months.
* The European Union (batch 14.3): Eurostat's ``bop_eu6_q``, in euros, from
  1999-Q1, both pairs: with the world outside the Union, so the trade among its
  members is left out, and its amounts are not the members' added up. Its months
  (``bop_eu6_m``) are not read, up to 50 billion off their quarter (measured
  2026-12-26).
* Japan (batch 14.3, decision 188): the Bank of Japan's BP01, BPM6, monthly
  from 1996-01, 100 million yen, not seasonally adjusted: credits the goods
  exports, services credit, primary and secondary income credit; debits the
  four debits; credits less debits equal the current account balance in all
  369 months, goods and services the trade balance likewise (measured
  2026-11-26). Twelve-month sums each month, as Germany's
  (``jp_data.payments_months``).
* Australia (batch 14.3, decision 195): the ABS's BOP, current prices,
  original, a quarter from 1959-Q3: credits are goods and services, primary
  and secondary income credits; debits the three debits (negative in the
  ABS's answer, read as amounts); credits less debits equal the current
  account balance within $1 million in all 269 quarters (measured
  2026-12-01). Four quarters' sums (``au_data.payments_quarters``).
* South Korea (batch 14.3, decision 260): the IMF's balance of payments,
  BPM6, not seasonally adjusted, a quarter from 1976-Q1, no months, in U.S.
  dollars: credits are goods and services, primary and secondary income
  credits; debits the three debits; credits less debits equal the current
  account balance in all 202 quarters (measured 2026-12-24). Each quarter in
  won at its mean rate, then four quarters' sums
  (``kr_data.payments_quarters``).
* India (batch 14.3, decision 264): the same from 1975-Q1; credits less debits
  equal the current account balance in all 206 quarters (measured
  2026-12-24). Each quarter in rupees at its mean rate, then four quarters'
  sums (``in_data.payments_quarters``).
* China (batch 14.3, decision 271): the same from 2005-Q1; credits less debits
  equal the current account balance in all 86 quarters (measured
  2026-12-24). Each quarter in yuan at its mean rate, then four quarters'
  sums (``cn_data.payments_quarters``).
* Mexico (batch 14.3): the same from 1979-Q1; credits less debits equal the
  current account balance in all 191 quarters (measured 2026-12-24). Each
  quarter in pesos at its mean rate, then four quarters' sums
  (``mx_data.payments_quarters``).
* South Africa (batch 14.3): the same from 1960-Q1; credits less debits equal
  the current account balance in all 267 quarters (measured 2026-12-24). Each
  quarter in rand at its mean rate, the commercial rand's, then four quarters'
  sums (``za_data.payments_quarters``).
* Brazil (batch 14.3): the same from 1995-Q1, the real's first whole year,
  though the IMF has it from 1975; credits less debits equal the current
  account balance in all 207 quarters (measured 2026-12-25). Each quarter in
  reais at its mean rate, then four quarters' sums
  (``br_data.payments_quarters``).
* Switzerland (batch 14.3): the Swiss National Bank's quarters from 1983-Q1, in
  francs, goods, services, primary and secondary income added up; credits less
  debits equal its current account balance within 0.4 million francs in all
  175 quarters (measured 2026-12-26). From its bake (``ch_data.payments_quarters``).
"""

from __future__ import annotations

from functools import partial

import pandas as pd

from .cdn_archive_data import EMBEDDED_CDN_PAYMENTS_HISTORY
from .cdn_data import statcan_table, statcan_wds_range_of
from .config import (
    ARCHIVED_CDN_PAYMENTS_VECTORS,
    BILLION,
    DATE_COLUMN,
    MILLION,
    PAYMENTS_CREDITS_COLUMN,
    PAYMENTS_DEBITS_COLUMN,
    STATCAN_CDN_MONTHLY_TRADE_VECTORS,
    STATCAN_CDN_PAYMENTS_TABLE,
    STATCAN_CDN_PAYMENTS_VECTORS,
    PlotConfig,
    nation_by_key,
)
from .de_data import DE_PAYMENTS_SERIES, DE_PAYMENTS_SIDES, EURO_MONTHS_MISSING, bundesbank_series, eurostat_series
from .euro_data import EUROSTAT_NATIONS, EuroNation
from .frames import at_quarter_end, rows_to_frame
from .http import downloads_of
from .au_data import AU_PAYMENTS_EARLIEST, payments_quarters as au_payments_quarters
from .jp_data import JP_PAYMENTS_EARLIEST, payments_months as jp_payments_months
from .cn_data import CN_PAYMENTS_EARLIEST, payments_quarters as cn_payments_quarters
from .in_data import IN_PAYMENTS_EARLIEST, payments_quarters as in_payments_quarters
from .kr_data import KR_PAYMENTS_EARLIEST, payments_quarters as kr_payments_quarters
from .mx_data import MX_PAYMENTS_EARLIEST, payments_quarters as mx_payments_quarters
from .za_data import ZA_PAYMENTS_EARLIEST, payments_quarters as za_payments_quarters
from .br_data import BR_PAYMENTS_EARLIEST, payments_quarters as br_payments_quarters
from .ch_data import CH_PAYMENTS_EARLIEST, payments_quarters as ch_payments_quarters
from .nz_data import NZ_PAYMENTS_EARLIEST, payments_quarters as nz_payments_quarters
from .is_data import IS_PAYMENTS_EARLIEST, payments_quarters as is_payments_quarters
from .joins import ttm_sum
from .uk_data import ons_series
from .us_data import fred_series

# The nations whose balance of payments is drawn (batch 23's stages): a chart
# of another prints a note and draws none.
PAYMENTS_NATIONS = ("us", "cdn", "uk", "de", "fr", "pt", "it", "es", "nl", "jp", "au", "fi", "ie", "dk", "no", "kr", "in", "cn", "mx", "za", "br", "ch", "se", "nz", "is", "pl", "cz", "hu", "ro", "eu")

# FRED's BEA series, BPM6, from 1999-Q1, millions of dollars a quarter,
# seasonally adjusted: (credits, debits) of each pair.
US_PAYMENTS_SERIES = {"current": ("IEAX", "IEAM"), "trade": ("IEAXGS", "IEAMGS")}
# The same before 1999, BPM5, billions a quarter, debits negative; stopped
# with 2014-Q1 (FRED, measured 2026-11-11).
US_OLD_PAYMENTS_SERIES = {"current": ("BOPX", "BOPM"), "trade": ("BOPXGS", "BOPMGS")}
US_OLD_BALANCE_SERIES = "BOPBCA"
US_OLD_PAYMENTS_STOPPED = pd.Timestamp("2014-01-01")
# The U.S. trade in goods and services each month (batch 43.3,
# ``_with_monthly_quarters``): FRED's BOPTEXP and BOPTIMP, the monthly release
# of the Census Bureau and the BEA (FT-900), millions of dollars a month,
# seasonally adjusted, about five weeks after each month, so a quarter's
# three months about six weeks before the international transactions carry
# it. Measured 2026-11-18: each quarter's three months add up to IEAXGS and
# IEAMGS within a million in all 110 quarters from 1999; BOPTEXP and BOPTIMP
# end 2026-09, IEAXGS and IEAMGS 2026 Q2. Only the whole quarters after the
# quarterly series' last are taken. Baked with the other FRED series since
# 9.48 (54.20): the web page draws FRED's from the bake alone, so from 9.47
# its trade stopped at the quarterly accounts, with a warning.
US_MONTHLY_TRADE_SERIES = ("BOPTEXP", "BOPTIMP")
# Where the BPM6 figures take over (FRED dates a quarter by its first day).
US_PAYMENTS_JOIN = pd.Timestamp("1999-01-01")
US_PAYMENTS_EARLIEST = pd.Timestamp("1960-01-01")

# Canada (Statistics Canada dates a quarter by its first day): the vectors of
# each table are in ``config``. 36-10-0018 is read by ``cdn_data``; the
# archived 36-10-0047 from ``cdn_archive_data``, where it is baked whole.
CDN_PAYMENTS_JOIN = pd.Timestamp("1981-01-01")
CDN_PAYMENTS_EARLIEST = pd.Timestamp("1946-01-01")

# The UK's ONS series (``uk_data.ONS_SERIES``), £m a quarter, dated by each
# quarter's last day: (credits, debits) of each pair.
UK_PAYMENTS_SERIES = {"current": ("HBON", "HBOO"), "trade": ("IKBH", "IKBI")}
UK_PAYMENTS_EARLIEST = pd.Timestamp("1955-01-01")

# Germany: the Bundesbank's items (``de_data.DE_PAYMENTS_ITEMS``) added up into
# each pair's credits and debits, millions of euros a month.
DE_PAYMENTS_PARTS = {"current": ("G", "S", "IN1", "IN2"), "trade": ("G", "S")}
DE_PAYMENTS_EARLIEST = pd.Timestamp("1971-01-01")
# A year of months, for Germany's twelve-month sums.
_MONTHS_IN_A_YEAR = 12

# The euro area's nations after Germany (``euro_data``): Eurostat's item of
# each pair (``bop_item``) and its credits and debits (``stk_flow``),
# quarters from ``bop_c6_q`` then whole quarters of ``bop_c6_m``'s months
# (the module's docstring); each nation's first quarter.
EURO_PAYMENTS_ITEMS = {"current": "CA", "trade": "GS"}
EURO_PAYMENTS_FLOWS = ("CRE", "DEB")
EURO_PAYMENTS_EARLIEST = {
    "fr": pd.Timestamp("1999-01-01"), "pt": pd.Timestamp("1996-01-01"), "it": pd.Timestamp("1995-01-01"),
    "es": pd.Timestamp("1993-01-01"), "nl": pd.Timestamp("2003-04-01"), "fi": pd.Timestamp("1995-01-01"),
    "ie": pd.Timestamp("2002-01-01"), "dk": pd.Timestamp("2005-01-01"), "no": pd.Timestamp("2012-01-01"),
    "se": pd.Timestamp("1992-01-01"),
    "pl": pd.Timestamp("2004-01-01"), "cz": pd.Timestamp("1993-01-01"), "hu": pd.Timestamp("1995-01-01"), "ro": pd.Timestamp("1999-01-01"),
    "eu": pd.Timestamp("1999-01-01"),
}
_MONTHS_IN_A_QUARTER = 3


def _fred_quarters(series_id: str, *, stopped: pd.Timestamp | None = None) -> pd.Series:
    """One quarterly FRED series as FRED gives it, indexed by its quarters' first days (revised: the BEA revises its accounts)."""
    frame = fred_series(series_id, revised=True, stopped=stopped)
    return pd.Series(frame[series_id].to_numpy(dtype=float), index=pd.DatetimeIndex(frame[DATE_COLUMN]), name=series_id).dropna()


def _us_quarters(item: str) -> tuple[pd.Series, pd.Series]:
    """The U.S. credits and debits of pair ``item``, each a quarter's flow in dollars, BPM5 to 1998 then BPM6 (the module's docstring)."""
    credits_id, debits_id = US_PAYMENTS_SERIES[item]
    old_credits_id, old_debits_id = US_OLD_PAYMENTS_SERIES[item]
    credits = _fred_quarters(credits_id) * MILLION
    debits = _fred_quarters(debits_id) * MILLION
    old_credits = _fred_quarters(old_credits_id, stopped=US_OLD_PAYMENTS_STOPPED) * BILLION
    old_debits = -_fred_quarters(old_debits_id, stopped=US_OLD_PAYMENTS_STOPPED) * BILLION
    if item == "current":
        # BPM5's goods, services and income leave out the unilateral transfers,
        # which its balance includes: their net goes on the side its sign puts it.
        transfers = _fred_quarters(US_OLD_BALANCE_SERIES, stopped=US_OLD_PAYMENTS_STOPPED) * BILLION - old_credits + old_debits
        old_credits = old_credits + transfers.clip(lower=0.0)
        old_debits = old_debits - transfers.clip(upper=0.0)
    joined = []
    for old, new in ((old_credits, credits), (old_debits, debits)):
        joined.append(pd.concat([old.loc[old.index < US_PAYMENTS_JOIN], new.loc[new.index >= US_PAYMENTS_JOIN]]))
    if item == "trade":
        joined = [_with_monthly_quarters(series, monthly_id) for series, monthly_id in zip(joined, US_MONTHLY_TRADE_SERIES)]
    return joined[0], joined[1]


def _with_monthly_quarters(quarters: pd.Series, monthly_id: str) -> pd.Series:
    """``quarters`` (a U.S. quarterly flow in dollars, indexed by the quarters' first days) and after its last the whole quarters of FRED's monthly ``monthly_id`` (``US_MONTHLY_TRADE_SERIES``, batch 43.3).

    A quarter is taken only with its three months. If FRED fails, ``quarters``
    as they are, with a warning naming where they end.
    """
    try:
        frame = fred_series(monthly_id, revised=True)
    except Exception as exc:  # noqa: BLE001 - any failure: the quarterly series alone
        print(f"  Warning: FRED {monthly_id} (U.S. trade each month) unavailable ({exc}); trade ends at its quarterly accounts' last quarter.")
        return quarters
    months = pd.Series(frame[monthly_id].to_numpy(dtype=float), index=pd.DatetimeIndex(frame[DATE_COLUMN])).dropna()
    whole = months.resample("QS").agg(["sum", "count"])
    sums = whole.loc[whole["count"] == 3, "sum"] * MILLION
    later = sums.loc[sums.index > quarters.index.max()] if len(quarters) else sums.iloc[:0]
    return pd.concat([quarters, later.rename(quarters.name)]) if len(later) else quarters


def _cdn_quarters(item: str) -> tuple[pd.Series, pd.Series]:
    """Canada's receipts and payments of pair ``item``, each a quarter's flow in dollars, 36-10-0047 to 1980 then 36-10-0018 (the module's docstring)."""
    new = statcan_table(STATCAN_CDN_PAYMENTS_TABLE)
    joined = []
    for old_vector, new_vector in zip(ARCHIVED_CDN_PAYMENTS_VECTORS[item], STATCAN_CDN_PAYMENTS_VECTORS[item]):
        before = rows_to_frame(EMBEDDED_CDN_PAYMENTS_HISTORY[old_vector], old_vector)[old_vector]
        after = new[new_vector].dropna()
        joined.append(pd.concat([before.loc[before.index < CDN_PAYMENTS_JOIN], after.loc[after.index >= CDN_PAYMENTS_JOIN]]) * MILLION)
    if item == "trade":
        joined = _with_cdn_monthly_quarters(joined[0], joined[1])
    return joined[0], joined[1]


def _with_cdn_monthly_quarters(exports: pd.Series, imports: pd.Series) -> list[pd.Series]:
    """Canada's quarterly exports and imports (dollars, indexed by the quarters' first days), each followed by the whole quarters of its monthly trade after its last (batch 43.3c).

    Goods and services each month (``STATCAN_CDN_MONTHLY_TRADE_VECTORS``),
    read from the WDS from the first month of the quarterly series' last
    quarter (its months always published), added up, and a quarter taken
    only with its three months of both. If Statistics Canada fails, the
    quarterly series as they are, with a warning naming where they end.
    """
    last = min(exports.index.max(), imports.index.max())
    vectors = [vector for pair in STATCAN_CDN_MONTHLY_TRADE_VECTORS for vector in pair]
    try:
        months = statcan_wds_range_of(vectors, last, 6, "Canada's monthly trade", "Statistics Canada's monthly trade")
    except Exception as exc:  # noqa: BLE001 - any failure: the quarterly series alone
        print(f"  Warning: Statistics Canada's monthly trade unavailable ({exc}); trade ends at its quarterly accounts' last quarter, {last:%Y-%m}.")
        return [exports, imports]
    joined = []
    for quarters, (goods, services) in zip((exports, imports), STATCAN_CDN_MONTHLY_TRADE_VECTORS):
        both = months[goods] + months[services]
        whole = both.resample("QS").agg(["sum", "count"])
        sums = whole.loc[whole["count"] == _MONTHS_IN_A_QUARTER, "sum"] * MILLION
        later = sums.loc[sums.index > quarters.index.max()]
        joined.append(pd.concat([quarters, later.rename(quarters.name)]) if len(later) else quarters)
    return joined


def _uk_quarters(item: str) -> tuple[pd.Series, pd.Series]:
    """The UK's credits and debits of pair ``item``, each a quarter's flow in pounds (``uk_data.ons_series``)."""
    credits_id, debits_id = UK_PAYMENTS_SERIES[item]
    return ons_series(credits_id), ons_series(debits_id)


def _de_months(item: str) -> tuple[pd.Series, pd.Series]:
    """Germany's credits and debits of pair ``item``, each a month's flow in euros: the Bundesbank's items added up (the module's docstring).

    A month lacking any item is left out, so no sum of twelve holds it.
    """
    sides = []
    for side in DE_PAYMENTS_SIDES:
        parts = [bundesbank_series(*DE_PAYMENTS_SERIES[(side, part)], revised=True) for part in DE_PAYMENTS_PARTS[item]]
        sides.append(pd.concat(parts, axis=1).sum(axis=1, min_count=len(parts)).dropna() * MILLION)
    return sides[0], sides[1]


def _euro_quarters(nation: EuroNation, item: str) -> tuple[pd.Series, pd.Series]:
    """A euro-area nation's, Denmark's, Norway's, Sweden's, Poland's, Czechia's, Hungary's, Romania's or the European Union's credits and debits of pair ``item``, each a quarter's flow in its own currency, dated by its last day: Eurostat's quarters, then its months' whole quarters (the module's docstring)."""
    sides = []
    for flow in EURO_PAYMENTS_FLOWS:
        quarters = eurostat_series(nation.payments_dataset, geo=nation.geo, bop_item=EURO_PAYMENTS_ITEMS[item], stk_flow=flow)
        sides.append(_with_eurostat_months(nation, quarters, item, flow))
    return sides[0], sides[1]


def _with_eurostat_months(nation: EuroNation, quarters: pd.Series, item: str, flow: str) -> pd.Series:
    """``quarters`` (the nation's, dated by each quarter's last day) and after its last the whole quarters of Eurostat's months (``bop_c6_m``), each the sum of its three.

    If Eurostat's months fail, ``quarters`` as they are, with a warning
    naming where they end (as ``_with_monthly_quarters`` for the U.S.); if
    they hold none of the pair for the nation (``de_data.EURO_MONTHS_MISSING``:
    Spain's goods and services, both of the Netherlands' pairs), ``quarters``
    as they are, nothing asked.
    """
    if EURO_PAYMENTS_ITEMS[item] in EURO_MONTHS_MISSING.get(nation.geo, ()):
        return quarters
    try:
        months = eurostat_series("bop_c6_m", geo=nation.geo, bop_item=EURO_PAYMENTS_ITEMS[item], stk_flow=flow)
    except Exception as exc:  # noqa: BLE001 - any failure: the quarterly series alone
        print(f"  Warning: Eurostat bop_c6_m ({nation.name}'s balance of payments each month) unavailable ({exc}); "
              f"it ends at its quarterly figures' last quarter, {quarters.index.max():%Y-%m-%d}.")
        return quarters
    whole = months.resample("QE").agg(["sum", "count"])
    sums = whole.loc[whole["count"] == _MONTHS_IN_A_QUARTER, "sum"]
    later = sums.loc[sums.index > quarters.index.max()]
    return pd.concat([quarters, later]) if len(later) else quarters


# Each drawn nation's reader: (credits, debits) of a pair, a quarter's flows,
# or for Germany a month's.
_QUARTERS = {
    "us": _us_quarters, "cdn": _cdn_quarters, "uk": _uk_quarters,
    **{key: partial(_euro_quarters, nation) for key, nation in EUROSTAT_NATIONS.items()}, "au": au_payments_quarters,
    "kr": kr_payments_quarters, "in": in_payments_quarters, "cn": cn_payments_quarters, "mx": mx_payments_quarters,
    "za": za_payments_quarters, "br": br_payments_quarters, "ch": ch_payments_quarters, "nz": nz_payments_quarters, "is": is_payments_quarters,
}
_MONTHS = {"de": _de_months, "jp": jp_payments_months}


def _ttm_frame(credits: pd.Series, debits: pd.Series) -> pd.DataFrame:
    """The pair's quarterly flows as trailing-twelve-month sums, ``[DATE, credits, debits]``, dated by each last quarter's end."""
    frame = pd.DataFrame({PAYMENTS_CREDITS_COLUMN: ttm_sum(credits), PAYMENTS_DEBITS_COLUMN: ttm_sum(debits)}).dropna()
    frame.index = at_quarter_end(frame.index)
    return frame.rename_axis(DATE_COLUMN).reset_index()


def _twelve_month_sum(monthly: pd.Series) -> pd.Series:
    """The sum of each twelve consecutive months, dated by the last one's last day; a month missing inside leaves the sums that hold it missing (as ``joins.ttm_sum`` for quarters)."""
    regular = monthly.resample("ME").sum(min_count=1)
    return regular.rolling(_MONTHS_IN_A_YEAR, min_periods=_MONTHS_IN_A_YEAR).sum().dropna()


def _monthly_ttm_frame(credits: pd.Series, debits: pd.Series) -> pd.DataFrame:
    """The pair's monthly flows as trailing-twelve-month sums, ``[DATE, credits, debits]``, one each month, dated by its last day."""
    frame = pd.DataFrame({PAYMENTS_CREDITS_COLUMN: _twelve_month_sum(credits), PAYMENTS_DEBITS_COLUMN: _twelve_month_sum(debits)}).dropna()
    return frame.rename_axis(DATE_COLUMN).reset_index()


def payments_earliest(key: str) -> pd.Timestamp | None:
    """The first quarter (Germany's: month) of nation ``key``'s balance of payments, for the coverage warning; None where none is drawn yet."""
    return {
        "us": US_PAYMENTS_EARLIEST, "cdn": CDN_PAYMENTS_EARLIEST, "uk": UK_PAYMENTS_EARLIEST, "de": DE_PAYMENTS_EARLIEST,
        **EURO_PAYMENTS_EARLIEST, "jp": JP_PAYMENTS_EARLIEST, "au": AU_PAYMENTS_EARLIEST,
        "kr": KR_PAYMENTS_EARLIEST, "in": IN_PAYMENTS_EARLIEST, "cn": CN_PAYMENTS_EARLIEST, "mx": MX_PAYMENTS_EARLIEST,
        "za": ZA_PAYMENTS_EARLIEST, "br": BR_PAYMENTS_EARLIEST, "ch": CH_PAYMENTS_EARLIEST, "nz": NZ_PAYMENTS_EARLIEST, "is": IS_PAYMENTS_EARLIEST,
    }.get(key)


@downloads_of("the balance of payments")
def fetch_payments(key: str, item: str) -> pd.DataFrame | None:
    """Nation ``key``'s pair ``item`` (``PAYMENTS_ITEMS``) as TTM sums, ``[DATE, credits, debits]``; None, with a note, where it is not drawn yet.

    A source that fails raises: the caller (``plotting``) warns and draws the
    chart without the pair, as it does a curve whose source fails.
    """
    if key not in PAYMENTS_NATIONS:
        print(f"  Note: the balance of payments is not drawn yet for {nation_by_key(key).name}.")
        return None
    if key in _MONTHS:
        return _monthly_ttm_frame(*_MONTHS[key](item))
    credits, debits = _QUARTERS[key](item)
    return _ttm_frame(credits, debits)


# The nations whose trade runs a quarter later than their current account
# (batch 43.3: the monthly trade releases, ``US_MONTHLY_TRADE_SERIES`` and
# ``uk_data.ONS_SOONER``, and Canada's, ``_with_cdn_monthly_quarters``, batch
# 43.3c), so that it steers the current account's projection
# (``latest._trade_steered``);
# Germany's figures are monthly already, trade's and the current account's alike;
# France's, Portugal's, Italy's, Finland's and Denmark's months reach as far for both pairs; Spain's trade stops at its quarters, before
# its current account's months (``de_data.EURO_MONTHS_MISSING``), so it cannot steer it; the Netherlands' both pairs
# end at their quarters; Japan's months reach as far for both pairs, as Australia's, South Korea's, India's, China's, Mexico's, South Africa's, Brazil's and Switzerland's quarters do.
TRADE_STEERED_NATIONS = ("us", "cdn", "uk")


def _trade_steers(key: str, config: PlotConfig) -> bool:
    """Whether nation ``key``'s trade steers its current account's projection in a chart of ``config`` (``trade_for_projection``)."""
    return bool(
        key in TRADE_STEERED_NATIONS and config.draws_payments and config.payments_items[0] == "current"
        and config.projections and config.quotes_can_reach
    )


def us_payments_series(config: PlotConfig) -> list[tuple[str, bool]]:
    """The U.S. chart's balance of payments series of FRED with a recent part to ask, as ``us_data.fred_ahead`` takes them (batch 53.3).

    Its pair (``fetch_payments``) and the trade that steers its projection
    (``trade_for_projection``): BPM6's quarters, revised. Found by 53.1's record,
    2026-12-15: read in turn, each in a request of its own, they took four of
    the 76 s FRED took in Terry's drawing of five nations with --payments. The
    monthly trade that follows trade's quarters too, baked since 9.48. The BPM5
    series, stopped, are their bake alone.
    """
    if not config.draws_payments:
        return []
    items = dict.fromkeys([config.payments_items[0], *(["trade"] if _trade_steers("us", config) else [])])
    return [(series_id, True) for item in items
            for series_id in (*US_PAYMENTS_SERIES[item], *(US_MONTHLY_TRADE_SERIES if item == "trade" else ()))]


def trade_for_projection(key: str, config: PlotConfig) -> pd.DataFrame | None:
    """Nation ``key``'s trade pair as twelve-month sums, date-indexed, to steer the current account's projection (``latest.project_to_now``); else None.

    Only for a chart reaching today with --projections and the current
    account drawn (``config.payments_items``), and a nation of
    ``TRADE_STEERED_NATIONS``: it serves the projection alone, as market debt
    does. A failure prints a warning; the pair then goes on at its own pace.
    """
    if not _trade_steers(key, config):
        return None
    try:
        frame = fetch_payments(key, "trade")
    except Exception as exc:  # noqa: BLE001 - any source failure: the pair at its own pace
        print(f"  Warning: trade unavailable ({exc}); the current account's credits and debits go on at their own pace alone.")
        return None
    return None if frame is None else frame.set_index(DATE_COLUMN)
