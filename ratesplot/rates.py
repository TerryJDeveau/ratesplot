"""The other curves on the yield (left) axis: policy rates, inflation, mortgage rates and yield spreads.

They are additive and off by default: each is drawn only when its option is
given (--policy, --inflation, --mortgages, --spreads), and naming one does not hide the
default curves (they are not under the curve rule of ``options``). Each
country's are fetched by ``rate_curves`` into ``RateCurve`` records, which
``plotting.draw_country`` draws on the yield axis after the yields, in the
yields' legend group; ``plotting.curve_first_dates`` counts them for the
automatic start only when chosen.

Every value is a percentage (a spread, percentage points), dated by the day
it applies from. A source that fails prints a ``Warning:`` and its curve is
left out; nothing is substituted silently.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from typing import NamedTuple

import pandas as pd

from .announced import (
    BOC_PRESS_RELEASES_FEED,
    BOE_NEWS_FEED,
    FED_MONETARY_FEED,
    Releases,
    announcements_needed,
    boc_releases,
    boe_releases,
    fed_feed_alone,
    fed_releases,
    joined,
    joined_range,
    read_boc_feed,
    read_boe_feed,
    says_a_change_after,
)
from .baked import read_series
from .cdn_data import BOC_VALET_FROM, STATCAN_BAKED_SOURCE, boc_valet_series, statcan_download
from .config import (
    CANADIAN_YIELD_HIST_END,
    CDN_MORTGAGE_HISTORY_TABLE,
    CDN_MORTGAGE_HISTORY_VECTOR,
    CN_LENDING_RATES,
    DATE_COLUMN,
    EURO_NATION_KEYS,
    INFLATION_STYLE,
    MADE_UP_TERMS,
    MORTGAGE_MARGINS,
    MORTGAGE_OWN_COLORS,
    MORTGAGE_STYLE,
    MORTGAGE_TERMS,
    POLICY_MARKET_STYLE,
    POLICY_RATE_STYLE,
    POLICY_TERMS,
    PRIME_RATE_STYLE,
    SERIES_KINDS,
    SET_BY_ANNOUNCEMENT,
    SPREAD_COLORS,
    SPREAD_STYLE,
    TERM_COLORS,
    VARIABLE_MORTGAGE_STYLE,
    YIELD_TERMS,
    PlotConfig,
    nation_by_key,
)
from .de_archive_data import EMBEDDED_DE_DISCOUNT_RATE_CHANGES, EMBEDDED_DE_MORTGAGE_5Y_HISTORY, EMBEDDED_DE_MORTGAGE_10Y_HISTORY
from .de_data import ecb_mortgage_series, ecb_series
from .frames import at_middle_of_month
from .de_data import MONTHS_BROKEN_ATTR, YIELD_HISTORY_ATTR as DE_YIELD_HISTORY_ATTR
from .http import asked_fresh, downloads_of, failed_in_this_drawing, never_reused, note_unread
from .au_data import cash_rates as au_cash_rates
from .dk_data import overnight_rates as dk_overnight_rates, policy_rates as dk_policy_rates
from .no_data import SSB_MORTGAGE_BANDS, mortgage_rates as no_mortgage_rates, policy_rates as no_policy_rates, ssb_code
from .jp_data import call_rate as jp_call_rate
from .cn_data import lending_rates as cn_lending_rates
from .in_data import RBI_HOUSING_LOANS, call_rate as in_call_rate, mortgage_rates as in_mortgage_rates, policy_rates as in_policy_rates
from .kr_data import call_rate as kr_call_rate, policy_rates as kr_policy_rates
from .mx_data import MORTGAGE_RATE as MX_MORTGAGE_RATE, mortgage_rates as mx_mortgage_rates, overnight_rates as mx_overnight_rates, policy_rates as mx_policy_rates
from .latest import QUOTED_AFTER_ATTR, project_series
from .ch_data import CH_MORTGAGE_SERIES, mortgage_rates as ch_mortgage_rates, policy_rates as ch_policy_rates
from .br_data import HOME_LOAN_RATE as BR_HOME_LOAN_RATE, home_loan_rates as br_home_loan_rates, overnight_rates as br_overnight_rates, policy_rates as br_policy_rates
from .se_data import overnight_rates as se_overnight_rates, policy_rates as se_policy_rates
from .nz_data import money_market_rate as nz_money_market_rate, policy_rates as nz_policy_rates
from .is_data import overnight_rate as is_overnight_rate, policy_rates as is_policy_rates
from .ce_data import overnight_rates as ce_overnight_rates, policy_rates as ce_policy_rates
from .prices import consumer_prices, inflation, twelve_month_rise
from .za_data import ZA_PRIME_KEY, money_market_rate as za_money_market_rate, policy_rates as za_policy_rates, prime_rates as za_prime_rates
from .uk_archive_data import EMBEDDED_UK_BANK_RATE_HISTORY, EMBEDDED_UK_MORTGAGE_HISTORY
from .uk_data import BESIDE_MONTHS_ATTR, YIELD_HISTORY_ATTR, iadb_series
from .us_data import US_CPI_SERIES_ID, fred_ahead, fred_series

# Policy rates (--policy:LIST; batch 9.1, Terry's decision 27, 2026-10-13):
# each central bank's official rate ("target", the default) and the overnight
# market's rate around it ("market"), which moves day to day. Measured
# 2026-10-21.
#
# The market's rate is named as such in the legend, its acronym kept (batch
# 24.5; Terry, 2026-10-24, decision 59): the same first words on every chart
# say what it is, the acronym in brackets is what people search for.
OVERNIGHT_RATE_NAMED = "Overnight Rate ({})"
#
# U.S. target: the Federal Reserve's target for the federal funds rate (FRED
# DFEDTAR, daily 1982-09-27 to 2008-12-15), then its target range (DFEDTARL
# and DFEDTARU, daily from 2008-12-16, a quarter point wide on every day),
# drawn as a band; before the target, the effective rate's monthly average
# (FEDFUNDS, from 1954-07), which equals the daily rate's calendar-day mean
# to within 0.005 points. Market: the effective rate (DFF, daily from
# 1954-07-01), outside the range on 7 days of 6,517 since 2008-12-16.
US_MARKET_SERIES = "DFF"
US_MONTHLY_EFFECTIVE_SERIES = "FEDFUNDS"
US_TARGET_SERIES = "DFEDTAR"
US_TARGET_RANGE_SERIES = ("DFEDTARL", "DFEDTARU")
# A series whose source has stopped is declared with the date of its last
# value, and drawn from its bake alone, with no request and no warning (batch
# 19.3, Terry's decision 51, 2026-10-22; ``baked.with_recent_part``): before
# it, every U.S. chart with --policy asked FRED for DFEDTAR's last two months
# of 2008. The others: the ECB's minimum bid rate and EONIA, below.
US_TARGET_ENDED = pd.Timestamp("2008-12-15")
# Canada's target: the Bank Rate until 1996-02-22, when the Bank of Canada set
# it at the top of its operating band for the overnight rate, a quarter point
# above the target at the band's middle; then that target. The Bank Rate
# monthly from 1935 (V122530: each month's last Wednesday, dated by the
# month's first day, in all 561 months from 1980), weekly (Wednesdays) from
# 1980-01-02 (V80691310). The target daily from 2001 (CBC20210), and before
# that the weekly Bank Rate less a quarter point, which equals the daily
# target on all 1,346 Wednesdays since 2001 (so a change made between
# Wednesdays in 1996-2000 shows from the next Wednesday). Market: the
# Canadian Overnight Repo Rate Average (CORRA), daily from 1997-08-12.
CDN_BANK_RATE_SERIES = "V122530"
CDN_WEEKLY_BANK_RATE_SERIES = "V80691310"
CDN_TARGET_SERIES = "CBC20210"
CDN_TARGET_FROM = pd.Timestamp("1996-02-22")
CDN_BANK_RATE_ABOVE_TARGET = 0.25
CDN_CORRA_SERIES = "AVG.INTWO"

# Mortgage rates (--mortgages), by term (config.MORTGAGE_TERMS). U.S.: Freddie
# Mac's survey averages, weekly, on FRED (30-year from 1971, 15-year from 1991).
# Canada: the chartered banks' posted rates, weekly on Valet (5-year from 1975,
# 3- and 1-year from 1980), the 5-year carried back to 1951 by Statistics
# Canada's monthly CMHC conventional 5-year lending rate (table 34-10-0145);
# and the 5-year variable rate, the brokers' average, from 2011. Spans
# measured by Terry 2026-10-06. The chartered banks' prime rate, weekly on
# Valet from 1975: V80691311 (found by a web search; fetched by
# tools/check_sources.py boc_prime on Terry's machine, 2026-10-06). The U.S.
# banks' prime loan rate (batch 9.4): FRED DPRIME, the Federal Reserve's H.15,
# daily from 1955-08 (7.00 % on 2026-10-02, measured 2026-10-13); by
# convention the top of the fed funds target range plus 3 points.
US_MORTGAGE_SERIES = {"30": "MORTGAGE30US", "15": "MORTGAGE15US", "prime": "DPRIME"}
CDN_MORTGAGE_SERIES = {"5": "V80691335", "3": "V80691334", "1": "V80691333", "5v": "BROKER_AVERAGE_5YR_VRM", "prime": "V80691311"}
# Canada's prime rate against the target (batch 32.5, measured 2026-10-28
# from Valet's V80691311 and CBC20210): 2.20 above it on every Wednesday from
# 2020-03-11 to 2026-10-21, and from 2015-07-22 but for the Wednesdays a
# change took effect before 2021, when the banks moved the day after; 2.00
# from 2008-12 to 2015-01, and in 2015 the banks passed on 15 of each 25
# basis points twice. At each of the target's 19 changes from 2022 the prime
# had moved by the same amount at the first Wednesday after it. Valet dates
# it by the Wednesday and has it the next day (2026-10-21's between 14:34 and
# 16:32 UTC on the 22nd, by the daily job's commits).
CDN_PRIME_ABOVE_TARGET = 2.20
# Batch 19.2: each drawing asks Valet for a baked series' last two months
# (config.RECENT_PART_UNREVISED), the rates being announced or observed, not
# revised; the brokers' variable rate, which Valet calls an estimate, for its
# last 24 (RECENT_PART_REVISED), as the UK's quoted rates (survey results).
# None of the 20 changed a value from late September to 2026-10-22 (measured).
_CDN_REVISED_SERIES = {CDN_MORTGAGE_SERIES["5v"]}
# FRED's (us_data.fred_series): the policy and prime rates are announced or
# observed, two months; Freddie Mac's mortgage rates are a survey's, 24, as
# the UK's quoted rates. None of the eight changed a value from the regression
# cache's downloads (2026-10-06 to 2026-10-21) to 2026-10-22 (measured).
_US_REVISED_SERIES = {US_MORTGAGE_SERIES["30"], US_MORTGAGE_SERIES["15"]}
# The UK (batch 3), from the Bank of England's database (IADB), measured from
# Terry's laptop 2026-10-06: Bank Rate daily from 1975, and before it its
# changes since 1833 (the millennium dataset, baked). Mortgages: the Bank's
# quoted rates for new loans at 75 % loan to value, monthly from 1995, the
# standard variable rate carried back to 1939 by the millennium dataset's
# spliced variable mortgage rate (baked). IADB dates a month by its last
# day; here by its first, as Canada's monthly rates are, so its step covers it.
# The UK's market rate (batch 9.1): the Sterling Overnight Index Average
# (SONIA), daily from 1997-01-02.
UK_POLICY_SERIES = "IUDBEDR"
UK_MARKET_SERIES = "IUDSOIA"
# The tracker (batch 9.5, Terry's decision 26) is Bank Rate itself, daily,
# plus a margin (``PlotConfig.tracker_margin``), so no new source: its entry
# here is Bank Rate's code, for messages and the checks (``_uk_tracker``).
UK_MORTGAGE_SERIES = {"2f": "IUMBV34", "3f": "IUMBV37", "5f": "IUMBV42", "svr": "IUMTLMV", "tracker": UK_POLICY_SERIES}
# It is drawn from the first month the Bank of England quoted a tracker
# rate (its lifetime tracker, IUMBV24, 1997-01 to 2025-03, measured
# 2026-10-21): before then a "tracker" would be Bank Rate under another name,
# and Bank Rate is drawn back to 1833 (``uk_policy_target``).
UK_TRACKER_FROM = pd.Timestamp("1997-01-01")
# Germany (batch 4), from the ECB Data Portal, measured from Terry's laptop
# 2026-10-06. Policy: the main refinancing rate, on the days it changed since
# 1999: the fixed rate of the fixed-rate tenders, and from 2000-06-28 to
# 2008-10-14, when the tenders were variable, their minimum bid rate; before
# it, the Bundesbank's discount rate from 1948-07, on the days it changed
# (batch 9.6, baked: ``de_archive_data``). Mortgages:
# the MFI interest rates on new housing loans to households in Germany, by
# initial rate fixation, monthly from 2000 (2000-2002 the ECB's estimates;
# reported from 2003), dated by each month's first day as the UK's are; before
# ``DE_MORTGAGE_JOIN``, the Bundesbank's older rates (batch 16).
DE_POLICY_FIXED = ("FM", "B.U2.EUR.4F.KR.MRR_FR.LEV", "PCPA")
DE_POLICY_MINIMUM_BID = ("FM", "B.U2.EUR.4F.KR.MRR_MBR.LEV", "PCPA")
DE_MINIMUM_BID_ENDED = pd.Timestamp("2008-10-08")  # stopped (batch 19.3: see US_TARGET_ENDED)
# Germany's market rate (batch 9.1), the euro area's: the euro overnight index
# average (EONIA, daily 1999-01-04 to 2021-12-31) until the euro short-term
# rate (€STR) begins, daily from 2019-10-01. EONIA was €STR plus 0.085 points
# on every day both were published, so the line steps down 0.085 at the join.
DE_EONIA = ("EON", "D.EONIA_TO.RATE", "PC")
DE_EONIA_ENDED = pd.Timestamp("2021-12-31")  # stopped (batch 19.3: see US_TARGET_ENDED)
DE_ESTR = ("EST", "B.EU000A2X2A25.WT", "PC")
DE_MORTGAGE_SERIES = {"1-5": "M.DE.B.A2C.I.R.A.2250.EUR.N", "5-10": "M.DE.B.A2C.O.R.A.2250.EUR.N", "over10": "M.DE.B.A2C.P.R.A.2250.EUR.N",
                      # 9.8 (decision 176): the variable rate or a fixation of up to one year, 2000-01 on, none missing
                      # (measured 2026-11-22); no older series joined, as over 10 years has none.
                      "var": "M.DE.B.A2C.F.R.A.2250.EUR.N"}
# The euro area's nations after Germany (batch 14.3, ``euro_data``), by key: the same statistics with the nation's
# code; no older series joined before them. France's, each band 2000-01 on (measured 2026-11-19 and 20); Portugal's
# over 1 to 5 and over 5 to 10 years from 2003-01, over 10 years from 2003-07, each with 57 or 58 months missing, and
# its variable rate (band F: a variable rate or a fixation of up to one year) from 2000-01, none missing (measured
# 2026-11-22). France's variable rate too since 9.8 (decision 176), 2000-01 on, none missing. Italy's (decision 177):
# over 1 to 5 and over 5 to 10 years from 2003-01, over 10 years and the variable rate from 2000-01, none missing, no
# month-to-month change over 1 point (measured 2026-11-22). Spain's (decision 180): over 1 to 5 and over 5 to 10
# years and the variable rate from 2000-01, over 10 years from 2003-01, none missing; its over 5 to 10 years jumps by
# up to 2.04 points (2012-06), the others by under 1 point from 2013 (measured 2026-11-23). The Netherlands'
# (decision 182): over 1 to 5 and over 5 to 10 years and the variable rate from 2000-01 (the ECB's estimates to
# 2002-12), over 10 years from 2003-01, none missing, none moving a point in a month (measured 2026-11-23).
# Finland's (decision 210): over 1 to 5 years and the variable rate from 2000-01 (estimates to 2002-12), over 5 to 10
# and over 10 years from 2003-01, none missing; its over 5 to 10 years moves by up to 1.57 points in a month (2023-10),
# the others by under 1 (measured 2026-12-10). Ireland's (decision 211): the variable rate from 2000-01, none missing,
# over 1 to 5 years 2000-01 to 2002-12 (both the ECB's estimates to then) and again from 2017-07, over 5 to 10 years
# from 2017-07, none moving a point in a month; over 10 years none (the ECB answers 404; measured 2026-12-10).
# Denmark's (decision 212), of its loans in kroner: each band from 2003-01, none missing but over 5 to 10 years two
# (2025-06 and 2026-06); its variable rate jumps by up to 1.94 points in a month to 2019-01, the bands fixed for over 1 to 5 and over
# 10 years by under 1; each fixed band within 0.09 point of the mortgage banks' rate with its administration charge in
# Statistics Denmark's table DNRNURI, on average from 2013-10, the variable one above it, the banks' own dearer loans
# counted with it (measured 2026-12-10).
# Sweden's (batch 14.3), of its loans in kronor: the variable rate, over 1 to 5 and over 5 to 10 years, each from 2005-08, none
# missing, the fixed two never moving a point in a month; over 10 years ended in 2010-07 (measured 2026-12-26).
# Poland's, Czechia's, Hungary's and Romania's (batch 14.3), of their loans in their own money (measured 2026-12-27): the variable rate from 2005-01, 2006-01,
# 2010-01 and 2007-01, none missing. Over 1 to 5 years, most of the new loans: Czechia's and Hungary's from the same months, none missing; ⚠ Poland's lacks 144
# of its 262 months, none of them after 2021-04, Romania's 7 of 238, none after 2017-01. Over 5 to 10 and over 10 years: Czechia's and Hungary's, the first of each
# whole, over 10 years 41 months missing in Czechia (2010 to 2015) and 2 in Hungary; Poland's and Romania's are not read, their months few and years apart.
EURO_MORTGAGE_SERIES = {
    "fr": {"1-5": "M.FR.B.A2C.I.R.A.2250.EUR.N", "5-10": "M.FR.B.A2C.O.R.A.2250.EUR.N", "over10": "M.FR.B.A2C.P.R.A.2250.EUR.N",
           "var": "M.FR.B.A2C.F.R.A.2250.EUR.N"},
    "pt": {"1-5": "M.PT.B.A2C.I.R.A.2250.EUR.N", "5-10": "M.PT.B.A2C.O.R.A.2250.EUR.N", "over10": "M.PT.B.A2C.P.R.A.2250.EUR.N",
           "var": "M.PT.B.A2C.F.R.A.2250.EUR.N"},
    "it": {"1-5": "M.IT.B.A2C.I.R.A.2250.EUR.N", "5-10": "M.IT.B.A2C.O.R.A.2250.EUR.N", "over10": "M.IT.B.A2C.P.R.A.2250.EUR.N",
           "var": "M.IT.B.A2C.F.R.A.2250.EUR.N"},
    "es": {"1-5": "M.ES.B.A2C.I.R.A.2250.EUR.N", "5-10": "M.ES.B.A2C.O.R.A.2250.EUR.N", "over10": "M.ES.B.A2C.P.R.A.2250.EUR.N",
           "var": "M.ES.B.A2C.F.R.A.2250.EUR.N"},
    "nl": {"1-5": "M.NL.B.A2C.I.R.A.2250.EUR.N", "5-10": "M.NL.B.A2C.O.R.A.2250.EUR.N", "over10": "M.NL.B.A2C.P.R.A.2250.EUR.N",
           "var": "M.NL.B.A2C.F.R.A.2250.EUR.N"},
    "fi": {"1-5": "M.FI.B.A2C.I.R.A.2250.EUR.N", "5-10": "M.FI.B.A2C.O.R.A.2250.EUR.N", "over10": "M.FI.B.A2C.P.R.A.2250.EUR.N",
           "var": "M.FI.B.A2C.F.R.A.2250.EUR.N"},
    "ie": {"1-5": "M.IE.B.A2C.I.R.A.2250.EUR.N", "5-10": "M.IE.B.A2C.O.R.A.2250.EUR.N", "var": "M.IE.B.A2C.F.R.A.2250.EUR.N"},
    "dk": {"1-5": "M.DK.B.A2C.I.R.A.2250.DKK.N", "5-10": "M.DK.B.A2C.O.R.A.2250.DKK.N", "over10": "M.DK.B.A2C.P.R.A.2250.DKK.N",
           "var": "M.DK.B.A2C.F.R.A.2250.DKK.N"},
    "se": {"1-5": "M.SE.B.A2C.I.R.A.2250.SEK.N", "5-10": "M.SE.B.A2C.O.R.A.2250.SEK.N", "var": "M.SE.B.A2C.F.R.A.2250.SEK.N"},
    "pl": {"1-5": "M.PL.B.A2C.I.R.A.2250.PLN.N", "var": "M.PL.B.A2C.F.R.A.2250.PLN.N"},
    "cz": {"1-5": "M.CZ.B.A2C.I.R.A.2250.CZK.N", "5-10": "M.CZ.B.A2C.O.R.A.2250.CZK.N", "over10": "M.CZ.B.A2C.P.R.A.2250.CZK.N",
           "var": "M.CZ.B.A2C.F.R.A.2250.CZK.N"},
    "hu": {"1-5": "M.HU.B.A2C.I.R.A.2250.HUF.N", "5-10": "M.HU.B.A2C.O.R.A.2250.HUF.N", "over10": "M.HU.B.A2C.P.R.A.2250.HUF.N",
           "var": "M.HU.B.A2C.F.R.A.2250.HUF.N"},
    "ro": {"1-5": "M.RO.B.A2C.I.R.A.2250.RON.N", "var": "M.RO.B.A2C.F.R.A.2250.RON.N"},
}
# The first month drawn of a rate whose months before it are scraps, by nation and term: Poland's 1 to 5 years, of so few loans before 2021-05 that it is
# missing in 144 months of 196 and jumps by up to 4.8 points from one to the next (2.01 % in 2009-04). Its bake has them all.
EURO_MORTGAGE_FROM = {("pl", "1-5"): pd.Timestamp("2021-05-01")}
# Norway's (batch 14.3, decision 215): Statistics Norway's table 10748, new loans secured on dwellings to households,
# by the period the rate is fixed for (``no_data``), each band from 2013-12, none missing; the floating rate (up to 3
# months) equal to the total within 0.12 point, almost all new lending; over 5 years 0.21 above 3 to 5 on average
# (measured 2026-12-15). Asked for their last two years, as the ECB's.
NO_MORTGAGE_SERIES = {term: ssb_code(term) for term in SSB_MORTGAGE_BANDS}
# The ECB's flow of the MFI interest rate statistics and the unit its mortgage
# rates are given in (a rate per year), for every band of DE_MORTGAGE_SERIES.
DE_MORTGAGE_FLOW = "MIR"
DE_MORTGAGE_UNIT = "PCPA"
# Every one of the ECB's mortgage series, asked for in one request (54.33, ``de_data.ecb_mortgage_series``).
ECB_MORTGAGE_KEYS = tuple(sorted((*DE_MORTGAGE_SERIES.values(), *(key for bands in EURO_MORTGAGE_SERIES.values() for key in bands.values()))))
# Before the ECB's reported rates (batch 16): the Bundesbank's effective rate on
# new mortgages fixed for 5 years under the band ending at 5 years, and for 10
# under the band ending at 10, each band drawn in the colour of the yield at its
# top (``config.MORTGAGE_TERMS``), monthly from 1982-06. The ECB flags 2000-01 to
# 2002-12 as its estimates (OBS_STATUS "E", all three bands) and its figures as
# reported from 2003-01 ("A"), so the join is there, where the plan put it. The
# step left at the join, beyond the Bundesbank's own move that month: 0.21 and
# 0.03 points; at 2000-01 it would be 0.29 and 0.36 (measured 2026-11-04). None
# for the over-10 band: its estimates of 2000-2002 are the Bundesbank's 10-year
# plus 0.02 in all 36 months, the only source it has, and it begins with them.
DE_MORTGAGE_JOIN = pd.Timestamp("2003-01-01")
DE_MORTGAGE_HISTORY = {"1-5": EMBEDDED_DE_MORTGAGE_5Y_HISTORY, "5-10": EMBEDDED_DE_MORTGAGE_10Y_HISTORY}
# Batch 19.2 (de_data.ecb_series, each call says which): the ECB's key rates
# are announced and EONIA and €STR observed, so a drawing asks for their last
# two months (since 19.3 not EONIA's or the minimum bid rate's: they have
# stopped, and are drawn from their bake alone); the mortgage rates are
# statistics the banks report, which the ECB may revise, so their last 24, as
# the UK's quoted rates and Freddie Mac's.
# None of the seven changed a value from the regression cache's downloads
# (2026-10-07 and 2026-10-21) to 2026-10-22 (measured).
_MORTGAGE_LABELS = {
    "30": "30-Year Mortgage",
    "15": "15-Year Mortgage",
    "5": "5-Year Mortgage (posted)",
    "3": "3-Year Mortgage (posted)",
    "1": "1-Year Mortgage (posted)",
    "5v": "5-Year Variable Mortgage (broker avg.)",
    "prime": "Prime Rate (chartered banks)",  # Canada's; the U.S.' and South Africa's are in _LABELS_OF_ITS_OWN
    # The UK's and Germany's (batch 10.1, Terry 2026-10-08): no "fixed", as
    # for Canada and the U.S., where it is implied; no "quoted". The UK's
    # "75% LTV" stays: the Bank quotes the same loans at 90 and 95 % too, and
    # they differ (the 2-year 2.79 % at 75 % since 2015, 3.55 at 90, 4.37 at 95).
    "2f": "2-Year Mortgage (75% LTV)",
    "3f": "3-Year Mortgage (75% LTV)",
    "5f": "5-Year Mortgage (75% LTV)",
    "10f": "10-Year Mortgage (published rates, avg.)",  # Switzerland's alone (batch 14.3), as its others in _LABELS_OF_ITS_OWN
    "svr": "Standard Variable Rate (SVR)",
    "tracker": "Tracker Mortgage (Bank Rate)",  # its margin inside the brackets (_mortgage_label)
    "1-5": "1–5-Year Mortgage (new loans, avg.)",
    "5-10": "5–10-Year Mortgage (new loans, avg.)",
    "over10": "Over-10-Year Mortgage (new loans, avg.)",
    # Norway's (decision 215), fixed for so many years.
    "1-3": "1–3-Year Mortgage (new loans, avg.)",
    "3-5": "3–5-Year Mortgage (new loans, avg.)",
    "over5": "Over-5-Year Mortgage (new loans, avg.)",
    "new": "Housing Loans (new loans, avg.)",  # India's (decision 264) and Brazil's, whatever period the rate is fixed for
    "var": "Variable-Rate Mortgage (new loans, avg.)",  # the euro nations' (14.3, 9.8): a variable rate or fixed up to a year
}
# A term two nations share, by the name one of them has for it: the U.S. prime rate by the Federal Reserve's H.15's,
# Mexico's 15-year (batch 14.3), a mean of what lenders offer, not of loans made, South Africa's prime rate, its banks'
# prime lending rate, and Switzerland's mortgages, a mean of the rates its banks publish, not of what is paid.
_LABELS_OF_ITS_OWN = {
    ("prime", "us"): "Bank Prime Loan Rate", ("15", "mx"): "15-Year Mortgage (rates offered, avg.)", ("prime", "za"): "Prime Lending Rate",
    **{(f"{years}f", "ch"): f"{years}-Year Mortgage (published rates, avg.)" for years in (2, 3, 5)}, ("var", "ch"): "Variable-Rate Mortgage (published rates, avg.)",
}

# How long a value drawn as a step holds (batch 17.3; Terry, decision 44,
# 2026-10-21), declared with its source rather than read from its dates. An
# announced rate (a central bank's rate, a prime rate) holds until it is
# changed, at whatever irregular times: each value to the next, the last to
# the chart's end. An observed one (a market's overnight rate, a survey, an
# average) holds for its own period only, whether or not the next value has
# come (Terry, 2026-10-20: "There is no point extrapolating (even at a
# constant value) beyond what the quotes have implied"). For each observed
# kind: the period its last value is drawn across, and the longest step to the
# next value still drawn as one, so a holiday or a release moved by a day
# breaks nothing. Measured 2026-10-21: the daily sources' longest step 6 days
# (CORRA), the weekly ones' 9 (the U.S. 30-year, released on a Wednesday in a
# holiday week); the monthly ones are dated by each month's first day. The
# 5-year variable rate's missing stretches (28 days from 2013-05-30, 14 from
# 2014-12-04) are breaks.
HELD = "held"
OBSERVED = {
    "daily": (pd.offsets.BDay(1), pd.Timedelta(days=7)),
    "weekly": (pd.Timedelta(days=7), pd.Timedelta(days=10)),
    "monthly": (pd.offsets.MonthBegin(1), pd.Timedelta(days=31)),
}
# An observed value's period is drawn to a second before it ends, so the
# subtitle, which names the last day drawn, names the period's last day (an
# August average: 08-31, not 09-01).
_PERIOD_END_MARGIN = pd.Timedelta(seconds=1)
# A period, as ``config.SeriesKind`` names it, -> its key of ``OBSERVED``.
_OBSERVED_PERIODS = {"day": "daily", "week": "weekly", "month": "monthly"}


def holds_of(kind_key: str) -> str:
    """Return how a value of the kind ``kind_key`` holds (batch 42.1, ``config.SERIES_KINDS``): ``HELD`` if set by announcement, else its period's key of ``OBSERVED``."""
    kind = SERIES_KINDS[kind_key]
    if kind.type == SET_BY_ANNOUNCEMENT:
        return HELD
    assert kind.period in _OBSERVED_PERIODS, (kind_key, kind)
    return _OBSERVED_PERIODS[kind.period]


def holding(values: pd.Series, kind: str) -> pd.Series:
    """Return ``kind`` (``HELD`` or a key of ``OBSERVED``, from ``holds_of``) for each of ``values``, as ``RateCurve.holds`` takes it."""
    assert kind == HELD or kind in OBSERVED, kind
    return pd.Series(kind, index=values.index, dtype=object)


def _mortgage_label(term: str, country: str, margin: float) -> str:
    """Return a mortgage term's legend label; a term drawn plus a margin with it, when there is one.

    "Prime Rate + 0.50 (chartered banks)", "Bank Prime Loan Rate – 0.25"
    (batch 9.4, Terry 2026-10-08: the margin "shown in the legend"); the
    tracker's inside its brackets, "Tracker Mortgage (Bank Rate + 1.75)"
    (batch 9.5). Two decimals, three when the margin has a third (an eighth
    of a point). Below the base rate an en dash, as in the spreads' labels:
    the minus sign (U+2212) is not in the Windows code page a redirected
    log is written in, and the labels are printed in messages.
    """
    label = _LABELS_OF_ITS_OWN.get((term, country), _MORTGAGE_LABELS[term])
    if margin == 0:
        return label
    size = abs(margin)
    written = f"{size:.2f}" if round(size, 2) == size else f"{size:.3f}".rstrip("0")
    signed = f" {'+' if margin > 0 else '–'} {written}"
    if term == "tracker":
        return label.removesuffix(")") + signed + ")"
    name, _space, whose = label.partition(" (")
    return f"{name}{signed}" + (f" ({whose}" if whose else "")


@dataclass(frozen=True)
class RateCurve:
    """One curve on the yield axis other than the yields themselves."""

    key: str  # what it is, for its style and tests: "policy", "mortgage_30", "spread_10y-2y"
    label: str  # its legend label
    values: pd.Series  # date-indexed, sorted, in percent (a spread: percentage points); no missing values
    style: dict = field(default_factory=dict)  # matplotlib line properties
    # Drawn as steps up to and including this date and as a line after it (the
    # Canadian yields' monthly history before 2001); None: as ``style`` says.
    steps_until: pd.Timestamp | None = None
    # A spread: drawn thick, its inverted stretches (below zero) shaded, and
    # its end label written in basis points ("+47 pts" for 0.47 points).
    spread: bool = False
    title: str = ""  # its phrase in the chart title ("Policy Rate"); curves of a kind share one
    # The yield column whose drawn colour it takes, if that yield is on the
    # chart (a mortgage: its term's yield); its style's colour otherwise.
    color_of: str | None = None
    # How long each value holds (``HELD`` or a key of ``OBSERVED``), one per
    # value, so a curve joined from two sources can have both kinds (the U.S.
    # target: the monthly average, then the announced target); drawn by
    # ``held_steps``. None: the yields' rule, ``in_window`` (the spreads,
    # taken from the yields).
    holds: pd.Series | None = None
    # A spread whose monthly steps (``steps_until``) break where a month is missing, as its two yields do (India's).
    months_broken: bool = False
    # A spread that runs on to the quotes of the moment: the last day its yields were published before them (``latest.QUOTED_AFTER_ATTR``).
    quoted_after: pd.Timestamp | None = None
    # A band (batch 9.1, the U.S. target range): its upper limits, one per
    # value, ``values`` being its lower; equal to ``values`` where the rate
    # is a single one. Drawn as two step lines, shaded between them.
    upper: pd.Series | None = None
    # A curve joined from several sources: each part's first date, its name
    # alone, and its name after another ("Target" in "Fed Funds Rate (monthly
    # avg.), Target from 1982-09"). The legend names only the parts the
    # window shows (``legend_label``); ``label`` names them all.
    parts: tuple[tuple[pd.Timestamp, str, str], ...] = ()
    # The words the parts' names are written in ("Overnight Rate ({})" around
    # "EONIA, €STR from 2019-10", batch 24.5); "{}": the names alone.
    named_in: str = "{}"
    # A policy rate's first day drawn from its bank's announcement rather than
    # its series (batch 32, ``with_announced``): drawn as a piece of its own,
    # named in the legend ("Announced from 2026-10-29") and the read-out.
    announced: pd.Timestamp | None = None
    # Inflation carried on to today (batch 43.1, ``projected_inflation``): the
    # date the price index's figures end, its values after it a projection,
    # drawn faint from there (``plotting.add_rate_lines``).
    projected: pd.Timestamp | None = None

    @property
    def first(self) -> pd.Timestamp:
        """The first date with a value (the automatic start counts it)."""
        return pd.Timestamp(self.values.index[0])


def _named(parts: tuple[tuple[pd.Timestamp, str, str], ...]) -> str:
    """Return the label of a curve made of ``parts`` (``RateCurve.parts``): "Bank Rate, Overnight Target from 1996-02"."""
    (_date, name, _after), *rest = parts
    return ", ".join([name, *(f"{after} from {date:%Y-%m}" for date, _name, after in rest)])


def legend_label(curve: RateCurve, config: PlotConfig) -> str:
    """Return ``curve``'s legend label: of a curve joined from several sources, the parts the window shows (batch 9.1).

    "Fed Funds Rate (monthly avg.), Target from 1982-09, Range from 2008-12"
    on a chart from 1970, "Fed Funds Target Range" on one from 2015. A part
    is shown from its first date to the next part's (an announced rate's
    last value is in force until then), in the curve's own words
    (``RateCurve.named_in``: "Overnight Rate (€STR)" on a chart from 2022).
    A curve of one source: its label. A change drawn from its bank's
    announcement (batch 32) is named after them as a part, by its day:
    "Official Bank Rate, Announced from 2026-11-05".
    """
    if not curve.parts:
        label = curve.label
    else:
        shown = tuple(
            part
            for position, part in enumerate(curve.parts)
            if part[0] <= config.end and (position + 1 == len(curve.parts) or curve.parts[position + 1][0] > config.start)
        )
        label = curve.named_in.format(_named(shown or curve.parts[-1:]))
    if curve.announced is not None and curve.announced <= config.end:
        label += f", Announced from {curve.announced:%Y-%m-%d}"
    return label


def held_steps(curve: RateCurve, config: PlotConfig, values: pd.Series | None = None) -> pd.Series:
    """Return the points that draw ``curve`` as steps from ``config.start`` to ``config.end``; a NaN breaks the line.

    Each value is drawn from its date to the next value, and, as
    ``curve.holds`` declares it (batch 17.3, decision 44): an announced
    rate's last value on to the chart's end; an observed value only to the
    end of its own period, so a missing stretch is a break and the last value
    stops where its period does. The value in effect at the window's start is
    carried to it if it still applies there: an announced rate's always, so
    it has a line across the whole window however long since it last
    changed, and never an isolated point. Empty when no value applies in the
    window (``plotting.add_rate_lines`` says so). ``values``: the series
    stepped when not the curve's own (a band's upper limits, ``RateCurve.upper``,
    on the same dates, so its points fall on the same dates as the lower's).
    """
    values = curve.values if values is None else values
    holds = curve.holds
    assert holds is not None and holds.index.equals(values.index), curve.label
    start, end = config.start, config.end
    dates = values.index
    first = max(int(dates.searchsorted(start)) - 1, 0)  # the last value before the window, if any
    points: list[tuple[pd.Timestamp, float]] = []
    for position in range(first, len(dates)):
        date = dates[position]
        if date > end:
            break
        after = dates[position + 1] if position + 1 < len(dates) else None
        kind = holds.iloc[position]
        if kind == HELD:
            until = after if after is not None else pd.Timestamp.max
        else:
            period, longest = OBSERVED[kind]
            until = after if after is not None and after - date <= longest else date + period - _PERIOD_END_MARGIN
        if until <= start:
            continue  # it applies only before the window
        value = float(values.iloc[position])
        points.append((max(date, start), value))
        if after is None or after > end:  # the last drawn: on to the end of what it applies to
            stop = min(until, end)
            if stop > points[-1][0]:
                points.append((stop, value))
        elif until < after:  # its period ends before the next value comes
            points.append((until, float("nan")))
    if not points:
        return values.iloc[:0]
    return pd.Series([value for _date, value in points], index=pd.DatetimeIndex([date for date, _value in points]))


def filled_through(values: pd.Series, kind_key: str, config: PlotConfig) -> pd.Series:
    """Return the points that draw ``values``, a smooth series observed a month at a time, filled in from ``config.start`` to ``config.end``; a NaN breaks the line.

    Daily values (batch 42.2; Terry, decision 125): each month's value
    pinned at the month's middle (``frames.at_middle_of_month``) and joined
    to the next by a straight line. A run of months begins at its first
    month's first day and ends at its last month's end, the value held
    across those half months, as before each month's value was held across
    its month (decision 44, ``held_steps``), so the line begins and ends
    where it did. A month missing breaks the line (the U.S.' 2025-10), as
    a missing stretch breaks the steps. Cut at the window's edges, the value
    there taken on the line. Empty when no value applies in the window.
    """
    kind = SERIES_KINDS[kind_key]
    assert kind.filled_in and kind.period == "month", (kind_key, kind)
    period, longest = OBSERVED[_OBSERVED_PERIODS[kind.period]]
    values = values.dropna().sort_index()
    if values.empty:
        return values.iloc[:0]
    starts = pd.DatetimeIndex(values.index)
    middles = at_middle_of_month(starts)
    numbers = values.to_numpy(dtype=float)
    points: list[tuple[pd.Timestamp, float]] = []
    for position, (start, middle, value) in enumerate(zip(starts, middles, numbers)):
        if position == 0 or start - starts[position - 1] > longest:
            if position:  # the run before ends with its last month, and a break
                last_end = starts[position - 1] + period - _PERIOD_END_MARGIN
                points += [(last_end, float(numbers[position - 1])), (last_end + _PERIOD_END_MARGIN, float("nan"))]
            points.append((start, float(value)))
        points.append((middle, float(value)))
    points.append((starts[-1] + period - _PERIOD_END_MARGIN, float(numbers[-1])))
    line = pd.Series([value for _date, value in points], index=pd.DatetimeIndex([date for date, _value in points]))
    return cut_to(line, config.start, config.end)


def cut_to(line: pd.Series, start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    """``line``'s points from ``start`` to ``end``, with a point at each edge the line crosses, its value there on the straight line (by days)."""
    inside = line.loc[(line.index >= start) & (line.index <= end)]
    edges: list[tuple[pd.Timestamp, float]] = []
    for edge in (start, end):
        if edge in inside.index:
            continue
        before, after = line.loc[line.index < edge], line.loc[line.index > edge]
        if before.empty or after.empty or pd.isna(before.iloc[-1]) or pd.isna(after.iloc[0]):
            continue
        (t0, v0), (t1, v1) = (before.index[-1], before.iloc[-1]), (after.index[0], after.iloc[0])
        edges.append((edge, float(v0 + (v1 - v0) * ((edge - t0) / (t1 - t0)))))
    if not edges:
        return inside
    return pd.concat([inside, pd.Series(dict(edges), dtype=float)]).sort_index()


# How a projection of a lone series is drawn (batch 43.1, ``projection_points``):
# a month's figure at its middle, joined straight (Daily values); each month's
# across its month (steps); each figure at its own date (the population).
PROJECTION_FORMS = ("middles", "steps", "points")


def projection_start(date: pd.Timestamp, form: str) -> pd.Timestamp:
    """Where a projection takes over from a series' last figure, dated ``date``: the point at which that figure's line ends, in ``form`` (``PROJECTION_FORMS``).

    A month's middle with Daily values (``filled_through`` pins it there); in
    steps, the last instant of its month, the figure held across it as
    ``held_steps`` holds it; else the figure's own date.
    """
    if form == "middles":
        return at_middle_of_month(pd.DatetimeIndex([date]))[0]
    if form == "steps":
        period, _longest = OBSERVED[_OBSERVED_PERIODS["month"]]
        return date + period - _PERIOD_END_MARGIN
    return date


def projection_points(last: tuple[pd.Timestamp, float] | None, ahead: pd.Series, config: PlotConfig, *, form: str) -> pd.Series:
    """The points that draw a projection of a lone series (batch 43.1), cut at the window's edges (``cut_to``); empty where none of it falls there.

    From ``last``, the point where the line of its figures ends
    (``projection_start``), through ``ahead``, its projected figures, drawn
    as ``form`` says (``PROJECTION_FORMS``) by straight segments, so that
    the read-out reads them day by day as it reads any projection: in steps,
    each month's figure held to the last instant of its month and the riser
    there, as ``filled_through`` ends a run. ``last`` None (the curve lacks
    the figure the projection starts from: the U.S.' 2026-10 rise, its
    2025-10 index missing) begins a run of its own, at its first month's
    first day, as ``filled_through`` begins one after a break.
    """
    known = ahead.dropna().sort_index()
    dates, values = pd.DatetimeIndex(known.index), known.to_numpy(dtype=float)
    points: list[tuple[pd.Timestamp, float]] = [] if last is None else [last]
    if form == "middles":
        if last is None and len(values):
            points.append((dates[0], float(values[0])))
        points += [(date, float(value)) for date, value in zip(at_middle_of_month(dates), values)]
    elif form == "steps":
        for date, value in zip(dates, values):
            points += [(date, float(value)), (projection_start(date, "steps"), float(value))]
    else:
        points += [(date, float(value)) for date, value in zip(dates, values)]
    line = pd.Series([value for _date, value in points], index=pd.DatetimeIndex([date for date, _value in points]), dtype=float)
    return cut_to(line, config.start, config.end)


def in_window(values: pd.Series, config: PlotConfig) -> pd.Series:
    """Return ``values`` from ``config.start`` to ``config.end``, the value in effect at the start carried to it.

    The yields' rule, for the curves taken from them (the spreads): a window
    starting between two observations begins with the one before it, as the
    right-axis curves do (``us_data.fetch_us_macro``). The rates themselves
    are drawn by ``held_steps``.
    """
    inside = values.loc[(values.index >= config.start) & (values.index <= config.end)]
    before = values.loc[values.index < config.start]
    if before.empty or (not inside.empty and inside.index[0] == config.start):
        return inside
    carried = pd.Series([before.iloc[-1]], index=pd.DatetimeIndex([config.start]))
    return pd.concat([carried, inside])


def _clean(values: pd.Series) -> pd.Series:
    """Return a fetched series as a RateCurve holds it: numeric, date-sorted, without missing values."""
    values = pd.to_numeric(values, errors="coerce").dropna().sort_index()
    return values.set_axis(pd.DatetimeIndex(values.index).normalize())


def _valet(series_code: str) -> pd.Series:
    """Return one whole Bank of Canada Valet series, cleaned (``_clean``): its baked history and recent part (batch 19.2)."""
    return _clean(boc_valet_series(series_code, start=BOC_VALET_FROM, revised=series_code in _CDN_REVISED_SERIES))


def _fred(series_id: str, stopped: pd.Timestamp | None = None) -> pd.Series:
    """Return one whole FRED series, cleaned (``_clean``): its baked history and recent part (batch 19.2); a series ``stopped``, its bake alone (19.3)."""
    frame = fred_series(series_id, revised=series_id in _US_REVISED_SERIES, stopped=stopped)
    return _clean(frame.set_index("DATE")[series_id])


# --inflation (batch 13.1): each country's 12-month rise in consumer prices
# (``prices.inflation``), one label for every nation; the help page names
# each nation's sources and the UK's join.
INFLATION_KEY = "inflation"
INFLATION_LABEL = "Inflation (CPI, 12-month Δ%)"  # Δ% at Terry's word, 2026-11-05 (batch 40.4)


def inflation_rate(country: str) -> RateCurve | None:
    """Return one country's 12-month rise in consumer prices, each month's drawn across its own month; None, with a warning, if its source has nothing.

    Each source is its baked history and recent part (batch 19.2): if it
    fails, the bake alone, with a warning (``prices``). A month the index
    lacks (the U.S.' 2025-10) leaves a gap of a month there and a year on.
    """
    try:
        values = _clean(inflation(country))
    except Exception as exc:
        print(f"  Warning: {nation_by_key(country).adjective} consumer prices unavailable ({exc}); inflation not drawn.")
        return None
    return RateCurve(INFLATION_KEY, INFLATION_LABEL, values, INFLATION_STYLE, title="Inflation", holds=holding(values, holds_of("inflation")))


def projected_inflation(curve: RateCurve | None, country: str, config: PlotConfig) -> RateCurve | None:
    """``curve``, the inflation curve, carried on to the chart's End by the projected price index (batch 43.1; --projections).

    The plan's 43.1: the inflation curve "gets no formula of its own: its
    projected stretch is the 12-month rise of the projected index, which
    bends as the year-ago months drop out". The nation's index (not
    seasonally adjusted, as the curve's rise is taken from) is carried on
    by ``latest.project_series``; each month after its last figure gets the
    rise of the projected index over the published one a year before
    (``prices.twelve_month_rise``). For the UK, whose curve is the ONS's own
    rate, the rise of its index D7BT. ``RateCurve.projected`` is the index's
    last month, which the curve may lack (the U.S.' 2026-10, its 2025-10
    index missing): then the projection begins at its own first month. The
    curve as it is where nothing is carried on.
    """
    if curve is None or not config.projections or not config.quotes_can_reach:
        return curve
    try:
        index = consumer_prices(country)
    except Exception as exc:  # noqa: BLE001 - any source failure: the curve as published
        print(f"  Warning: {nation_by_key(country).adjective} consumer price index unavailable ({exc}); inflation not projected.")
        return curve
    index, start = project_series(index, config, "price_index", "inflation (through the consumer price index)")
    if start is None:
        return curve
    rise = twelve_month_rise(index)
    ahead = rise.loc[rise.index > max(start, curve.values.index[-1])]
    if ahead.empty:
        return curve
    values = pd.concat([curve.values, ahead])
    return replace(curve, values=values, holds=holding(values, holds_of("inflation")), projected=start)


def _parts(*named: tuple[pd.Series, str, str]) -> tuple[tuple[pd.Timestamp, str, str], ...]:
    """Return ``RateCurve.parts`` for a curve joined from ``(values, name, name after another)``, the empty ones left out."""
    return tuple((pd.Timestamp(values.index[0]), name, after) for values, name, after in named if not values.empty)


def us_policy_target() -> RateCurve | None:
    """Return the federal funds target: a band between its range's limits from 2008-12-16, one rate from 1982-09-27, the effective rate's monthly average before.

    Each is its baked history and recent part (batch 19.2): if FRED fails,
    the bake to its last value, with a warning (``us_data.fred_series``).
    For a series neither baked nor answered: None, with a warning, if it is
    the target or either limit of its range (the 2008 target would be
    carried on to today); drawn from the target's first day, with a warning,
    if it is the monthly average.
    """
    low_code, high_code = US_TARGET_RANGE_SERIES
    fred_ahead([(low_code, False), (high_code, False), (US_MONTHLY_EFFECTIVE_SERIES, False)])  # together (batch 54.8 (a))
    try:
        target, low, high = _fred(US_TARGET_SERIES, US_TARGET_ENDED), _fred(low_code), _fred(high_code)
    except Exception as exc:
        print(f"  Warning: fed funds target ({US_TARGET_SERIES}, {low_code}, {high_code}) unavailable ({exc}); not drawn.")
        return None
    try:
        monthly = _fred(US_MONTHLY_EFFECTIVE_SERIES)
    except Exception as exc:
        print(f"  Warning: fed funds rate's monthly average ({US_MONTHLY_EFFECTIVE_SERIES}) unavailable ({exc}); "
              f"drawn from {target.index[0]:%Y-%m-%d}, the target's first day.")
        monthly = target.iloc[:0]
    low, high = low.align(high, join="inner")  # the days both limits have (the upper is sometimes a day ahead)
    target = target.loc[target.index < low.index[0]]
    monthly = monthly.loc[monthly.index < target.index[0]]
    # The monthly average is observed across its month (the last month's to
    # the target's first day); the target and its range are announced.
    lower, upper = pd.concat([monthly, target, low]), pd.concat([monthly, target, high])
    holds = pd.concat(
        [holding(monthly, holds_of("policy_monthly_average")), holding(target, holds_of("policy")), holding(low, holds_of("policy"))]
    )
    parts = _parts(
        (monthly, "Fed Funds Rate (monthly avg.)", "Monthly Avg."),
        (target, "Fed Funds Target", "Target"),
        (low, "Fed Funds Target Range", "Range"),
    )
    return RateCurve("policy", _named(parts), lower, POLICY_RATE_STYLE, title="Policy Rate", holds=holds, upper=upper, parts=parts)


def us_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return the effective federal funds rate (FRED DFF); None, with a warning, if it is neither baked nor answered."""
    try:
        values = _fred(US_MARKET_SERIES)
    except Exception as exc:
        print(f"  Warning: effective federal funds rate ({US_MARKET_SERIES}) unavailable ({exc}); not drawn.")
        return None
    # The rate banks paid each other that day: observed, not announced.
    return RateCurve("policy_market", OVERNIGHT_RATE_NAMED.format("Fed Funds, effective"), values, style, title="Policy Rate",
                     holds=holding(values, holds_of("policy_market")))


def cdn_policy_target() -> RateCurve | None:
    """Return the Bank Rate until 1996-02-22, then the target for the overnight rate (``CDN_TARGET_FROM``).

    Each is its baked history and recent part (batch 19.2): if Valet fails,
    the bake to its last date, with a warning (``cdn_data.boc_valet_series``).
    For a series neither baked nor answered: without the weekly Bank Rate,
    None with a warning; without the monthly one, drawn from 1980; without
    the daily target, the weekly Bank Rate less a quarter point to its last
    Wednesday; each with a warning.
    """
    try:
        weekly = _valet(CDN_WEEKLY_BANK_RATE_SERIES)
    except Exception as exc:
        print(f"  Warning: Bank of Canada weekly Bank Rate ({CDN_WEEKLY_BANK_RATE_SERIES}) unavailable ({exc}); "
              "no Canadian target; not drawn.")
        return None
    try:
        monthly = _valet(CDN_BANK_RATE_SERIES)
    except Exception as exc:
        print(f"  Warning: Bank of Canada monthly Bank Rate ({CDN_BANK_RATE_SERIES}) unavailable ({exc}); "
              f"drawn from {weekly.index[0]:%Y-%m-%d}.")
        monthly = weekly.iloc[:0]
    try:
        daily = _valet(CDN_TARGET_SERIES)
    except Exception as exc:
        print(f"  Warning: Bank of Canada target for the overnight rate ({CDN_TARGET_SERIES}) unavailable ({exc}); "
              "the weekly Bank Rate less a quarter point in its place, dated by Wednesdays.")
        daily = weekly.iloc[:0]
    bank = pd.concat([monthly.loc[monthly.index < weekly.index[0]], weekly.loc[weekly.index < CDN_TARGET_FROM]])
    until = daily.index[0] if not daily.empty else pd.Timestamp.max
    implied = weekly.loc[(weekly.index >= CDN_TARGET_FROM) & (weekly.index < until)] - CDN_BANK_RATE_ABOVE_TARGET
    target = pd.concat([implied, daily])
    values = pd.concat([bank, target])
    parts = _parts((bank, "Bank Rate", "Bank Rate"), (target, "Target for the Overnight Rate", "Overnight Target"))
    # Both are announced: each holds until it is changed.
    return RateCurve("policy", _named(parts), values, POLICY_RATE_STYLE, title="Policy Rate", holds=holding(values, holds_of("policy")),
                     parts=parts)


def cdn_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return CORRA, the overnight repo market's average (from 1997-08-12); None, with a warning, if it is neither baked nor answered."""
    try:
        values = _valet(CDN_CORRA_SERIES)
    except Exception as exc:
        print(f"  Warning: Bank of Canada CORRA ({CDN_CORRA_SERIES}) unavailable ({exc}); not drawn.")
        return None
    return RateCurve("policy_market", OVERNIGHT_RATE_NAMED.format("CORRA"), values, style, title="Policy Rate",
                     holds=holding(values, holds_of("policy_market")))


def _baked(rows: list[tuple[str, float]]) -> pd.Series:
    """Return a baked list of rates as a cleaned date-indexed series (``_clean``); empty if never baked."""
    return _clean(pd.Series([value for _date, value in rows], index=pd.DatetimeIndex([date for date, _value in rows])))


def _joined(history: pd.Series, live: pd.Series) -> pd.Series:
    """Return ``history`` until ``live`` begins, then ``live``."""
    return pd.concat([history.loc[history.index < live.index[0]], live]) if not live.empty else history


def uk_policy_target() -> RateCurve | None:
    """Return the Bank of England's official Bank Rate: its changes since 1833 (baked), then daily from 1975.

    The daily values are the database's baked history and its recent part
    (batch 19.2): if the database fails, the bake to its last date, with a
    warning (``uk_data.iadb_series``). Only a series neither baked nor
    answered leaves the millennium's changes alone (to 2017), with a
    warning; None if there is neither.
    """
    history = _baked(EMBEDDED_UK_BANK_RATE_HISTORY)
    try:
        live = _clean(iadb_series(UK_POLICY_SERIES))
    except Exception as exc:
        print(f"  Warning: Bank of England Bank Rate ({UK_POLICY_SERIES}) unavailable ({exc}); "
              + ("its baked changes alone, to 2017." if not history.empty else "not drawn."))
        live = history.iloc[:0]
    values = _joined(history, live)
    if values.empty:
        return None
    return RateCurve("policy", "Official Bank Rate", values, POLICY_RATE_STYLE, title="Policy Rate", holds=holding(values, holds_of("policy")))


def uk_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return SONIA, the sterling overnight market's average (from 1997-01-02); None, with a warning, if it is neither baked nor answered."""
    try:
        values = _clean(iadb_series(UK_MARKET_SERIES))
    except Exception as exc:
        print(f"  Warning: Bank of England SONIA ({UK_MARKET_SERIES}) unavailable ({exc}); not drawn.")
        return None
    return RateCurve("policy_market", OVERNIGHT_RATE_NAMED.format("SONIA"), values, style, title="Policy Rate",
                     holds=holding(values, holds_of("policy_market")))


def _uk_mortgage(term: str) -> pd.Series:
    """Return one UK mortgage term's monthly rate, dated by each month's first day.

    The standard variable rate is carried back by the baked variable
    mortgage rate (from 1939). Its label says nothing of the join (Terry,
    2026-10-08, batch 10.1: it read "Variable Mortgage Rate, quoted SVR from
    1995-01"): before the 1990s nearly every UK mortgage was at a standard
    variable rate, so "SVR" fits the whole line; --help says where it joins.
    The tracker is Bank Rate itself, daily (``_uk_tracker``). The quoted
    rates are the results of a survey, which the Bank may revise: each
    drawing asks for their last 24 months (batch 19.2), not two.
    """
    if term == "tracker":
        return _uk_tracker()
    monthly = iadb_series(UK_MORTGAGE_SERIES[term], revised=True)
    values = _clean(monthly.set_axis(monthly.index.to_period("M").start_time))
    history = _baked(EMBEDDED_UK_MORTGAGE_HISTORY) if term == "svr" else values.iloc[:0]
    if not history.empty and not values.empty and history.index[0] < values.index[0]:
        values = _joined(history, values)
    return values


def _uk_tracker() -> pd.Series:
    """Return Bank Rate from ``UK_TRACKER_FROM`` on, the rate a tracker follows (its margin is added by ``mortgage_rate``).

    The Bank of England's daily Bank Rate (``UK_POLICY_SERIES``), the value
    in effect on ``UK_TRACKER_FROM`` dated by it. From the database only (its
    baked history and recent part, batch 19.2), not the millennium's changes
    (to 2017): a tracker drawn from them would be carried on from 2017 as an
    announced rate is.
    """
    bank = _clean(iadb_series(UK_POLICY_SERIES))
    before = bank.loc[bank.index <= UK_TRACKER_FROM]
    first = before.iloc[-1:].set_axis(pd.DatetimeIndex([UK_TRACKER_FROM])) if not before.empty else before
    return pd.concat([first, bank.loc[bank.index > UK_TRACKER_FROM]])


def _ecb_main_refinancing_rate() -> pd.Series | None:
    """Return the ECB's main refinancing rate on every day from its first (1999-01-01) to today, or None with a warning if its fixed rate fails.

    Fixed, the minimum bid while the tenders were variable, fixed again (as
    ``de_policy_target`` describes); each change carried daily to the next,
    and the last to today.
    """
    try:
        fixed = _clean(ecb_series(*DE_POLICY_FIXED, revised=False))
    except Exception as exc:
        print(f"  Warning: ECB main refinancing rate ({DE_POLICY_FIXED[1]}) unavailable ({exc}); not drawn.")
        return None
    try:
        bid = _clean(ecb_series(*DE_POLICY_MINIMUM_BID, revised=False, stopped=DE_MINIMUM_BID_ENDED))
    except Exception as exc:
        print(f"  Warning: ECB minimum bid rate ({DE_POLICY_MINIMUM_BID[1]}) unavailable ({exc}); "
              "the fixed rate alone, wrong while the tenders were variable (2000-2008).")
        bid = fixed.iloc[:0]
    values = fixed
    if not bid.empty:
        # The fixed rate's first change after the variable tenders began ends them.
        resumed = fixed.loc[fixed.index > bid.index[0]]
        end = resumed.index[0] if not resumed.empty else pd.Timestamp.max
        values = pd.concat([fixed.loc[fixed.index < bid.index[0]], bid.loc[bid.index < end], resumed])
    # Each day's rate, carried from its change to the next and on to today.
    # (Since batch 17.3 ``held_steps`` carries an announced rate on to the
    # chart's end anyway; the daily values are kept, so the points drawn are
    # those drawn before.)
    today = pd.Timestamp.today().normalize()
    return values.reindex(pd.date_range(values.index[0], max(today, values.index[-1]), freq="D")).ffill()


def de_policy_target() -> RateCurve | None:
    """Return Germany's official rate: the Bundesbank's discount rate, then the ECB's main refinancing rate from 1999.

    The ECB's: fixed, the minimum bid while the tenders were variable, fixed
    again. Both series hold only the days the rate changed: each value is
    carried daily to the next change, and the last to today (it holds until
    changed). If the minimum bid rate fails, the fixed rate alone, with a
    warning (wrong 2000-2008); None if the fixed rate fails (the discount
    rate alone would be carried on from 1998, as an announced rate is).
    Before the ECB's first day, the Bundesbank's discount rate on the days
    it changed, from 1948-07 (baked, batch 9.6; Terry's 2026-10-13 request,
    labelled for its years as the U.S. line is for its years before the
    target). The Lombard rate, its ceiling, is not drawn: its special rate
    stood in for it in 1973-74 and 1981-82, it lay one to three points
    above, and the ECB's corridor is not drawn after 1999 either.
    """
    values = _ecb_main_refinancing_rate()
    if values is None:
        return None
    discount = _baked(EMBEDDED_DE_DISCOUNT_RATE_CHANGES)
    discount = discount.loc[discount.index < values.index[0]]
    parts = _parts(
        (discount, "Bundesbank Discount Rate", "Bundesbank Discount Rate"),
        (values, "ECB Main Refinancing Rate", "ECB Main Refinancing Rate"),
    )
    values = pd.concat([discount, values])
    return RateCurve("policy", _named(parts), values, POLICY_RATE_STYLE, title="Policy Rate", holds=holding(values, holds_of("policy")),
                     parts=parts)


def euro_policy_target() -> RateCurve | None:
    """Return the official rate of a euro-area nation after Germany (batch 14.3, ``euro_data``): the ECB's main refinancing rate from 1999, as Germany's; None if it fails.

    Nothing before the euro: the national central banks' own rates (the Banque
    de France's) are on no host the program asks.
    """
    values = _ecb_main_refinancing_rate()
    if values is None:
        return None
    parts = _parts((values, "ECB Main Refinancing Rate", "ECB Main Refinancing Rate"))
    return RateCurve("policy", _named(parts), values, POLICY_RATE_STYLE, title="Policy Rate", holds=holding(values, holds_of("policy")),
                     parts=parts)


def of_its_area(key: str, curve: RateCurve | None) -> RateCurve | None:
    """Return ``curve``, a rate of the area nation ``key``'s rates are of (``Nation.rates_area``), named so: "ECB Main Refinancing Rate (euro area)", in the chart's title "Euro Area Policy Rate"."""
    if curve is None:
        return None
    area = nation_by_key(key).rates_area
    named_in = f"{{}} ({area})"
    return replace(curve, label=named_in.format(curve.label), named_in=named_in.format(curve.named_in), title=f"{area.title()} {curve.title}")


def eu_policy_target() -> RateCurve | None:
    """Return the policy rate the European Union's chart draws (Terry, 2026-12-27): the ECB's main refinancing rate, as a euro nation's (``euro_policy_target``), named as the euro area's, nobody setting one for the 27."""
    return of_its_area("eu", euro_policy_target())


def eu_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return the overnight rate the European Union's chart draws (Terry, 2026-12-27): EONIA, then €STR, as a euro nation's (``de_policy_market``), named as the euro area's."""
    return of_its_area("eu", de_policy_market(style))


def _jp_call_rate(style: dict, key: str, named_in: str) -> RateCurve | None:
    """Japan's call rate as one curve (batch 14.3, decision 188 (3); ``jp_data.call_rate``): the collateralized monthly averages from 1960-01, the uncollateralized ones from 1985-07, the daily rate from 1998-01-05; None, with a warning, if the Bank fails with nothing baked.

    Each part is read until the next begins (the monthly averages until the
    daily rate's first month), and each holds as it was observed: a monthly
    average across its month, a day's rate across its day.
    """
    try:
        collateralized, monthly, daily = (_clean(part) for part in jp_call_rate())
    except Exception as exc:
        print(f"  Warning: Bank of Japan call rate unavailable ({exc}); not drawn.")
        return None
    if not daily.empty:
        monthly = monthly.loc[monthly.index < daily.index[0].replace(day=1)]
    later = monthly if not monthly.empty else daily
    if not later.empty:
        collateralized = collateralized.loc[collateralized.index < later.index[0].replace(day=1)]
    values = pd.concat([collateralized, monthly, daily])
    if values.empty:
        return None
    holds = pd.concat([holding(collateralized, holds_of("policy_monthly_average")), holding(monthly, holds_of("policy_monthly_average")),
                       holding(daily, holds_of("policy_market"))])
    parts = _parts(
        (collateralized, "Call Rate, collateralized (monthly avg.)", "Collateralized (monthly avg.)"),
        (monthly, "Call Rate, uncollateralized (monthly avg.)", "Uncollateralized (monthly avg.)"),
        (daily, "Uncollateralized Overnight Call Rate", "Daily"),
    )
    return RateCurve(key, named_in.format(_named(parts)), values, style, title="Policy Rate", holds=holds, parts=parts,
                     named_in=named_in)


def jp_policy_target() -> RateCurve | None:
    """Return Japan's policy rate (batch 14.3, decision 188 (3)): the call rate, the Bank of Japan's operating target most years since 1995 and since 2024, which publishes no series of the target itself."""
    return _jp_call_rate(POLICY_RATE_STYLE, "policy", "{}")


def jp_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return Japan's overnight rate: the same call rate, drawn as the market's when "target" is not chosen with it (``rate_curves``)."""
    return _jp_call_rate(style, "policy_market", OVERNIGHT_RATE_NAMED)


def au_policy_target() -> RateCurve | None:
    """Return Australia's policy rate (batch 14.3, decision 195 (3)): the Reserve Bank's cash rate target, daily from 1990-01-23 (its first months a range, drawn at its midpoint); None, with a warning, if the Bank fails with nothing baked.

    A day's target holds until the next day's (``holds_of("policy")``).
    """
    try:
        target, _market = au_cash_rates()
    except Exception as exc:
        print(f"  Warning: Reserve Bank of Australia cash rate target unavailable ({exc}); not drawn.")
        return None
    values = _clean(target)
    if values.empty:
        return None
    return RateCurve("policy", "Cash Rate Target", values, POLICY_RATE_STYLE, title="Policy Rate", holds=holding(values, holds_of("policy")))


def au_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return Australia's overnight rate: the Reserve Bank's interbank overnight cash rate, daily from 1976-04-07; None, with a warning, if the Bank fails with nothing baked."""
    try:
        _target, market = au_cash_rates()
    except Exception as exc:
        print(f"  Warning: Reserve Bank of Australia interbank overnight cash rate unavailable ({exc}); not drawn.")
        return None
    values = _clean(market)
    if values.empty:
        return None
    return RateCurve("policy_market", OVERNIGHT_RATE_NAMED.format("Interbank Overnight Cash Rate"), values, style, title="Policy Rate",
                     holds=holding(values, holds_of("policy_market")))


def dk_policy_target() -> RateCurve | None:
    """Return Denmark's policy rate (batch 14.3, decision 212 (4)): the Nationalbank's discount rate, daily from 1987-08-03, then its rate on certificates of deposit from 1992-04-01 (``dk_data``); None, with a warning, if Statistics Denmark fails with nothing baked.

    A day's rate holds until the next day's (``holds_of("policy")``).
    """
    try:
        discount, certificates = dk_policy_rates()
    except Exception as exc:
        print(f"  Warning: Statistics Denmark's official rates of Danmarks Nationalbank unavailable ({exc}); not drawn.")
        return None
    values = _clean(pd.concat([discount, certificates]))
    parts = _parts((discount, "Discount Rate", "Discount Rate"), (certificates, "Certificates of Deposit Rate", "Certificates of Deposit Rate"))
    return RateCurve("policy", _named(parts), values, POLICY_RATE_STYLE, title="Policy Rate", holds=holding(values, holds_of("policy")),
                     parts=parts)


def no_policy_target() -> RateCurve | None:
    """Return Norway's policy rate (batch 14.3, decision 215 (4)): Norges Bank's credit facility rate, daily from 1986-03-03, then its sight deposit rate, the key policy rate, from 1993-06-11, as the BIS joins them (``no_data``); None, with a warning, if the BIS fails with nothing baked.

    A day's rate holds until the next day's (``holds_of("policy")``). The
    credit facility rate's 30 and 50 % of 1986-05 and 17 to 25 % of 1992-11
    and 12, the krone's defences, are drawn as published.
    """
    try:
        credit, deposit = no_policy_rates()
    except Exception as exc:
        print(f"  Warning: the BIS's policy rate of Norges Bank unavailable ({exc}); not drawn.")
        return None
    values = _clean(pd.concat([credit, deposit]))
    parts = _parts((credit, "Credit Facility Rate", "Credit Facility Rate"), (deposit, "Sight Deposit Rate", "Sight Deposit Rate"))
    return RateCurve("policy", _named(parts), values, POLICY_RATE_STYLE, title="Policy Rate", holds=holding(values, holds_of("policy")),
                     parts=parts)


def no_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return None, with a note (decision 215 (5)): Norway's overnight rate, NOWA, is published on Norges Bank's data host alone, which the program does not ask."""
    print("  Note: no Norwegian overnight rate is drawn: NOWA is published on Norges Bank's data host alone, which is not asked.")
    return None


def se_policy_target() -> RateCurve | None:
    """Return Sweden's policy rate (batch 14.3): the Riksbank's discount rate, daily from 1907-11-11, its marginal rate from 1987-01-30 and its policy rate from 1994-06-01 (``se_data``); None, with a warning, if they are not to be had.

    A day's rate holds until the next day's (``holds_of("policy")``). The
    marginal rate's 500 % of 1992-09, the krona's defence, is drawn as published.
    """
    try:
        discount, marginal, policy = se_policy_rates()
    except Exception as exc:
        print(f"  Warning: the Riksbank's policy rate unavailable ({exc}); not drawn.")
        return None
    values = _clean(pd.concat([discount, marginal, policy]))
    parts = _parts((discount, "Discount Rate", "Discount Rate"), (marginal, "Marginal Rate", "Marginal Rate"), (policy, "Policy Rate", "Policy Rate"))
    return RateCurve("policy", _named(parts), values, POLICY_RATE_STYLE, title="Policy Rate", holds=holding(values, holds_of("policy")),
                     parts=parts)


def se_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return Sweden's overnight rate (batch 14.3): SWESTR, the Riksbank's, daily from 2021-09-01 (``se_data``); None, with a warning, if it is not to be had."""
    try:
        values = _clean(se_overnight_rates())
    except Exception as exc:
        print(f"  Warning: the Riksbank's SWESTR unavailable ({exc}); not drawn.")
        return None
    return RateCurve("policy_market", OVERNIGHT_RATE_NAMED.format("SWESTR"), values, style, title="Policy Rate", holds=holding(values, holds_of("policy_market")))


def nz_policy_target() -> RateCurve | None:
    """Return New Zealand's policy rate (batch 14.3): the overnight cash rate, daily from 1985-01-04, and the Official Cash Rate from 1999-03-17, two named parts of the BIS's one series (``nz_data``); None, with a warning, if the BIS fails with nothing baked.

    A day's rate holds until the next day's (``holds_of("policy")``). The first
    is a market's, 265 % on 1985-03-08, and is drawn as published.
    """
    try:
        overnight, official = nz_policy_rates()
    except Exception as exc:
        print(f"  Warning: the BIS's policy rate of the Reserve Bank of New Zealand unavailable ({exc}); not drawn.")
        return None
    values = _clean(pd.concat([overnight, official]))
    if values.empty:
        return None
    parts = _parts((overnight, "Overnight Cash Rate", "Overnight Cash Rate"), (official, "Official Cash Rate", "Official Cash Rate"))
    return RateCurve("policy", _named(parts), values, POLICY_RATE_STYLE, title="Policy Rate", holds=holding(values, holds_of("policy")), parts=parts)


def nz_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return New Zealand's market rate (batch 14.3): the IMF's money market rate, monthly from 1999-03, each across its month (``nz_data``); None, with a warning, if the IMF fails with nothing baked."""
    try:
        values = _clean(nz_money_market_rate())
    except Exception as exc:
        print(f"  Warning: the IMF's money market rate of New Zealand unavailable ({exc}); not drawn.")
        return None
    if values.empty:
        return None
    return RateCurve("policy_market", "Money Market Rate (monthly)", values, style, title="Policy Rate",
                     holds=holding(values, holds_of("policy_monthly_average")))


def is_policy_target() -> RateCurve | None:
    """Return Iceland's policy rate (batch 14.3): the Central Bank's, daily from 1998-03-02, its instruments in turn as the BIS joins them (``is_data``); None, with a warning, if the BIS fails with nothing baked."""
    try:
        values = _clean(is_policy_rates())
    except Exception as exc:
        print(f"  Warning: the BIS's policy rate of the Central Bank of Iceland unavailable ({exc}); not drawn.")
        return None
    if values.empty:
        return None
    return RateCurve("policy", "Central Bank of Iceland Policy Rate", values, POLICY_RATE_STYLE, title="Policy Rate", holds=holding(values, holds_of("policy")))


def is_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return Iceland's overnight rate (batch 14.3): the OECD's, between banks, monthly from 1998-06, each across its month (``is_data``); None, with a warning, if FRED fails with nothing baked."""
    try:
        values = _clean(is_overnight_rate())
    except Exception as exc:
        print(f"  Warning: FRED's overnight rate of Iceland unavailable ({exc}); not drawn.")
        return None
    if values.empty:
        return None
    return RateCurve("policy_market", "Overnight Interbank Rate (monthly)", values, style, title="Policy Rate",
                     holds=holding(values, holds_of("policy_monthly_average")))


def _ce_policy_target(key: str, *names: str) -> RateCurve | None:
    """Return Poland's, Czechia's, Hungary's or Romania's policy rate (batch 14.3), daily, as the BIS joins its central bank's (``ce_data.policy_rates``), its parts by ``names``; None, with a warning, if the BIS fails with nothing baked.

    A day's rate holds until the next day's (``holds_of("policy")``).
    """
    try:
        rates = ce_policy_rates(key)
    except Exception as exc:
        print(f"  Warning: the BIS's {nation_by_key(key).adjective} policy rate unavailable ({exc}); not drawn.")
        return None
    values = _clean(pd.concat(rates))
    if values.empty:
        return None
    parts = _parts(*((part, name, name) for part, name in zip(rates, names))) if len(names) > 1 else ()
    return RateCurve("policy", _named(parts) if parts else names[0], values, POLICY_RATE_STYLE, title="Policy Rate", holds=holding(values, holds_of("policy")), parts=parts)


def pl_policy_target() -> RateCurve | None:
    """Return Poland's policy rate (batch 14.3): Narodowy Bank Polski's Lombard rate, daily from 1993-01-16, and its reference rate from 1998-02-26, two named parts of the BIS's one series (``_ce_policy_target``): the line steps from 27 to 24 % between them."""
    return _ce_policy_target("pl", "Lombard Rate", "Reference Rate")


def cz_policy_target() -> RateCurve | None:
    """Return Czechia's policy rate (batch 14.3), daily from 1995-12-08: the Czech National Bank's two-week repo rate, before 1998, the BIS says, an approximation of its stance (``_ce_policy_target``)."""
    return _ce_policy_target("cz", "Czech National Bank Policy Rate")


def hu_policy_target() -> RateCurve | None:
    """Return Hungary's policy rate (batch 14.3), daily from 1987-01-02: the Magyar Nemzeti Bank's deposit or bill rates by turns (``_ce_policy_target``)."""
    return _ce_policy_target("hu", "Magyar Nemzeti Bank Policy Rate")


def ro_policy_target() -> RateCurve | None:
    """Return Romania's policy rate (batch 14.3), daily from 2003-01-06 (``_ce_policy_target``)."""
    return _ce_policy_target("ro", "National Bank of Romania Policy Rate")


def _ce_policy_market(key: str, style: dict, named: str, *, alone: str | None = None) -> RateCurve | None:
    """Return Poland's, Czechia's, Hungary's or Romania's overnight rate (batch 14.3) as one curve: Eurostat's monthly averages of the day-to-day rate, then its central bank's days (``ce_data.overnight_rates``); None, with a warning, if neither is baked.

    Each part holds as it was observed, a month's average across its month, a
    day's rate across its day. ``named``: the days' name in "Overnight Rate
    (monthly avg., POLONIA from 2005-01)"; with ``alone``, a rate that is not said to be of one night (Romania's), its own name
    beside the months'.
    """
    try:
        months, days = (_clean(part) for part in ce_overnight_rates(key))
    except Exception as exc:
        print(f"  Warning: {nation_by_key(key).adjective} overnight rate unavailable ({exc}); not drawn.")
        return None
    monthly = "monthly avg." if alone is None else OVERNIGHT_RATE_NAMED.format("monthly avg.")
    named_in = OVERNIGHT_RATE_NAMED if alone is None else "{}"
    parts = _parts((months, monthly, monthly), (days, alone or named, named))
    holds = pd.concat([holding(months, holds_of("policy_monthly_average")), holding(days, holds_of("policy_market"))])
    return RateCurve("policy_market", named_in.format(_named(parts)), pd.concat([months, days]), style, title="Policy Rate", holds=holds, parts=parts, named_in=named_in)


def pl_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return Poland's overnight rate (batch 14.3): monthly averages from 1995-01, POLONIA, Narodowy Bank Polski's, daily from 2005-01-24 (``_ce_policy_market``)."""
    return _ce_policy_market("pl", style, "POLONIA")


def cz_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return Czechia's overnight rate (batch 14.3): monthly averages from 1993-01, 71.5 % in 1997-05, CZEONIA, the Czech National Bank's, daily from 2002-01-02 (``_ce_policy_market``)."""
    return _ce_policy_market("cz", style, "CZEONIA")


def hu_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return Hungary's overnight rate (batch 14.3): monthly averages from 1993-01, HUFONIA, the Magyar Nemzeti Bank's, daily from 2002-01-02 (``_ce_policy_market``)."""
    return _ce_policy_market("hu", style, "HUFONIA")


def ro_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return Romania's market rate (batch 14.3): monthly averages of the day-to-day rate from 1999-02, 114 % in 1999-04, then the average rate of each day's deals between banks, its central bank's, from 2005-01-03, not named overnight, for the bank does not say that they are (``_ce_policy_market``)."""
    return _ce_policy_market("ro", style, "Interbank Deals (daily avg.)", alone="Interbank Rate (the day's deals, avg.)")


def kr_policy_target() -> RateCurve | None:
    """Return South Korea's policy rate (batch 14.3, decision 260): the Bank of Korea's base rate, daily from 1999-05-06, the target for the overnight call rate to 2008-03-06, one line, as the BIS joins them without a step (``kr_data``); None, with a warning, if the BIS fails with nothing baked.

    A day's rate holds until the next day's (``holds_of("policy")``).
    """
    try:
        values = _clean(kr_policy_rates())
    except Exception as exc:
        print(f"  Warning: the BIS's policy rate of the Bank of Korea unavailable ({exc}); not drawn.")
        return None
    if values.empty:
        return None
    return RateCurve("policy", "Bank of Korea Base Rate", values, POLICY_RATE_STYLE, title="Policy Rate", holds=holding(values, holds_of("policy")))


def kr_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return South Korea's overnight rate (decision 260): the call rate's monthly averages, the OECD's on FRED, from 1991-01, each across its month; None, with a warning, if FRED fails with nothing baked."""
    try:
        values = _clean(kr_call_rate())
    except Exception as exc:
        print(f"  Warning: FRED's South Korean call rate unavailable ({exc}); not drawn.")
        return None
    if values.empty:
        return None
    return RateCurve("policy_market", OVERNIGHT_RATE_NAMED.format("Call Rate, monthly avg."), values, style, title="Policy Rate",
                     holds=holding(values, holds_of("policy_monthly_average")))


def in_policy_target() -> RateCurve | None:
    """Return India's policy rate (batch 14.3, decision 264): the Reserve Bank of India's Bank Rate, daily from 1946-01-01, then its repo rate from 2001-04-03, as the BIS joins them (``in_data``); None, with a warning, if the BIS fails with nothing baked.

    A day's rate holds until the next day's (``holds_of("policy")``), but the
    last for its own day alone, not to the chart's end as another nation's:
    India's days reach the BIS weeks late (measured 2026-12-24: they ended with
    2026-10-19 at 5.5 %, and the Reserve Bank had raised the rate on 2026-12-04),
    and the Bank's own weeks after them, which the daily job brings, end with
    the last Friday it published. The line steps from 7 to 8.5 % where the one
    rate gives way to the other.
    """
    try:
        bank, repo = in_policy_rates()
    except Exception as exc:
        print(f"  Warning: the BIS's policy rate of the Reserve Bank of India unavailable ({exc}); not drawn.")
        return None
    values = _clean(pd.concat([bank, repo]))
    if values.empty:
        return None
    holds = holding(values, holds_of("policy"))
    holds.iloc[-1] = _OBSERVED_PERIODS["day"]
    parts = _parts((bank, "Bank Rate", "Bank Rate"), (repo, "Repo Rate", "Repo Rate"))
    return RateCurve("policy", _named(parts), values, POLICY_RATE_STYLE, title="Policy Rate", holds=holds, parts=parts)


def in_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return India's overnight rate (decision 264): the call money rate's weighted average by the month, the Reserve Bank of India's, from 2010-04, each across its month (``in_data``; FRED's series of that name is the Bank Rate); None, with a warning, if it is not baked."""
    try:
        values = _clean(in_call_rate())
    except Exception as exc:
        print(f"  Warning: the Reserve Bank of India's call rate unavailable ({exc}); not drawn.")
        return None
    return RateCurve("policy_market", OVERNIGHT_RATE_NAMED.format("Call Rate, monthly avg."), values, style, title="Policy Rate",
                     holds=holding(values, holds_of("policy_monthly_average")))


def cn_policy_target() -> RateCurve | None:
    """Return China's one-year lending rate (batch 14.3, decision 271): the benchmark lending rate, daily from 1996-01-01, then the loan prime rate from 2019-08-20, as the BIS joins them under the name of a policy rate (``cn_data``); None, with a warning, if the BIS fails with nothing baked.

    Named for what it is, never a policy rate: the central bank's own rate
    stands well below it (``config.LENDING_RATE_ALONE``). A day's rate holds until
    the next day's, across the BIS's one gap too (2025-03-20 to 04-19, the same
    rate before and after), but the last for its own day alone, as India's:
    a change after the BIS's last day would be missed.
    """
    try:
        benchmark, prime = cn_lending_rates()
    except Exception as exc:
        print(f"  Warning: the BIS's one-year lending rate of China unavailable ({exc}); not drawn.")
        return None
    values = _clean(pd.concat([benchmark, prime]))
    if values.empty:
        return None
    holds = holding(values, holds_of("policy"))
    holds.iloc[-1] = _OBSERVED_PERIODS["day"]
    parts = _parts(*((part, name, name) for part, name in zip((benchmark, prime), CN_LENDING_RATES)))
    return RateCurve("policy", _named(parts), values, POLICY_RATE_STYLE, title="Lending Rate", holds=holds, parts=parts)


def cn_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return None, with a note (decision 271): no source of China's overnight rate may be read by a program; FRED's series of that name is the central bank's lending rate to banks (``cn_data``)."""
    print("  Note: no Chinese overnight rate is drawn: none is published where a program may read it.")
    return None


def mx_policy_target() -> RateCurve | None:
    """Return Mexico's policy rate (batch 14.3): Banco de México's target for the overnight rate, daily from 2008-01-21, when it began to set one (``mx_data``); None, with a warning, if it is not to be had.

    A day's rate holds until the next day's (``holds_of("policy")``).
    """
    try:
        values = _clean(mx_policy_rates())
    except Exception as exc:
        print(f"  Warning: Banco de México's target rate unavailable ({exc}); not drawn.")
        return None
    if values.empty:
        return None
    return RateCurve("policy", "Banco de México Target Rate", values, POLICY_RATE_STYLE, title="Policy Rate", holds=holding(values, holds_of("policy")))


def mx_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return Mexico's overnight rate (batch 14.3): the bank funding rate, daily from 1998-11-03, then the overnight TIIE funding rate from 2006-01-02 (``mx_data``); None, with a warning, if they are not to be had."""
    try:
        older, funding = mx_overnight_rates()
    except Exception as exc:
        print(f"  Warning: Banco de México's overnight TIIE funding rate unavailable ({exc}); not drawn.")
        return None
    values = _clean(pd.concat([older, funding]))
    parts = _parts((older, "Bank Funding Rate", "Bank Funding Rate"), (funding, "TIIE", "TIIE"))
    return RateCurve("policy_market", OVERNIGHT_RATE_NAMED.format(_named(parts)), values, style, title="Policy Rate",
                     holds=holding(values, holds_of("policy_market")), parts=parts, named_in=OVERNIGHT_RATE_NAMED)


def za_policy_target() -> RateCurve | None:
    """Return South Africa's policy rate (batch 14.3): the Bank Rate, daily from 1983-12-12, the repo rate as set at auctions from 1998-03-09, then the repo rate the Reserve Bank sets, from 1999-11-25, three named parts of the BIS's one series (``za_data``); None, with a warning, if the BIS fails with nothing baked.

    A day's rate holds until the next day's (``holds_of("policy")``).
    """
    try:
        bank, auctions, repo = za_policy_rates()
    except Exception as exc:
        print(f"  Warning: the BIS's policy rate of the South African Reserve Bank unavailable ({exc}); not drawn.")
        return None
    values = _clean(pd.concat([bank, auctions, repo]))
    if values.empty:
        return None
    parts = _parts((bank, "Bank Rate", "Bank Rate"), (auctions, "Repo Rate (at auction)", "Repo Rate (at auction)"), (repo, "Repo Rate", "Repo Rate"))
    return RateCurve("policy", _named(parts), values, POLICY_RATE_STYLE, title="Policy Rate", holds=holding(values, holds_of("policy")), parts=parts)


def za_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return South Africa's market rate (batch 14.3): the IMF's money market rate, monthly from 1976-04, each across its month (``za_data``); None, with a warning, if the IMF fails with nothing baked.

    Named as the IMF names it, not as an overnight rate: the IMF gives no
    definition of it. FRED's "call money" rate is the policy rate.
    """
    try:
        values = _clean(za_money_market_rate())
    except Exception as exc:
        print(f"  Warning: the IMF's money market rate of South Africa unavailable ({exc}); not drawn.")
        return None
    if values.empty:
        return None
    return RateCurve("policy_market", "Money Market Rate (monthly)", values, style, title="Policy Rate",
                     holds=holding(values, holds_of("policy_monthly_average")))


def br_policy_target() -> RateCurve | None:
    """Return Brazil's policy rate (batch 14.3): its central bank's target for the Selic rate, daily from 1999-03-05, when it began to set one (``br_data``); None, with a warning, if it is not to be had.

    A day's rate holds until the next day's (``holds_of("policy")``).
    """
    try:
        values = _clean(br_policy_rates())
    except Exception as exc:
        print(f"  Warning: the Central Bank of Brazil's target for the Selic rate unavailable ({exc}); not drawn.")
        return None
    if values.empty:
        return None
    return RateCurve("policy", "Selic Target", values, POLICY_RATE_STYLE, title="Policy Rate", holds=holding(values, holds_of("policy")))


def br_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return Brazil's overnight rate (batch 14.3): the Selic, daily from 1995-01-02 (``br_data``); None, with a warning, if it is not to be had."""
    try:
        values = _clean(br_overnight_rates())
    except Exception as exc:
        print(f"  Warning: the Central Bank of Brazil's Selic rate unavailable ({exc}); not drawn.")
        return None
    if values.empty:
        return None
    return RateCurve("policy_market", OVERNIGHT_RATE_NAMED.format("Selic"), values, style, title="Policy Rate",
                     holds=holding(values, holds_of("policy_market")))


def ch_policy_target() -> RateCurve | None:
    """Return Switzerland's policy rate (batch 14.3): the Swiss National Bank's discount rate, daily from 1946-01-01, the middle of its target range for the three-month Libor from 2000-01-03, and the SNB policy rate from 2019-06-13 (``ch_data``); None, with a warning, if they are not to be had.

    A day's rate holds until the next day's (``holds_of("policy")``).
    """
    try:
        discount, middle, policy = ch_policy_rates()
    except Exception as exc:
        print(f"  Warning: the Swiss National Bank's policy rate unavailable ({exc}); not drawn.")
        return None
    values = _clean(pd.concat([discount, middle, policy]))
    parts = _parts((discount, "SNB Discount Rate", "SNB Discount Rate"), (middle, "Middle of the SNB's Target Range", "Middle of the Target Range"),
                   (policy, "SNB Policy Rate", "SNB Policy Rate"))
    return RateCurve("policy", _named(parts), values, POLICY_RATE_STYLE, title="Policy Rate", holds=holding(values, holds_of("policy")),
                     parts=parts)


def ch_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return None, with a note (batch 14.3): Switzerland's overnight rate, SARON, belongs to the exchange, SIX, and the bank's terms keep anyone from taking it from its pages; the call money rate stands well apart from it (``ch_data``)."""
    print("  Note: no Swiss overnight rate is drawn: SARON belongs to SIX, the Swiss exchange, and is not free to use.")
    return None


def dk_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return Denmark's overnight rate (decision 212 (5)): pre-DESTR, the Nationalbank's trial of it, from 2017-03-01, then DESTR from 2022-04-01 (``dk_data``); None, with a warning, if Statistics Denmark fails with nothing baked."""
    try:
        trial, destr = dk_overnight_rates()
    except Exception as exc:
        print(f"  Warning: Statistics Denmark's DESTR unavailable ({exc}); not drawn.")
        return None
    values = _clean(pd.concat([trial, destr]))
    parts = _parts((trial, "pre-DESTR", "pre-DESTR"), (destr, "DESTR", "DESTR"))
    return RateCurve("policy_market", OVERNIGHT_RATE_NAMED.format(_named(parts)), values, style, title="Policy Rate",
                     holds=holding(values, holds_of("policy_market")), parts=parts, named_in=OVERNIGHT_RATE_NAMED)


def de_policy_market(style: dict = POLICY_RATE_STYLE) -> RateCurve | None:
    """Return the euro area's overnight rate: EONIA until €STR begins, then €STR (``DE_ESTR``); None if both fail.

    Either alone is drawn, with a warning, if the other fails (EONIA ends
    2021-12-31, €STR begins 2019-10-01).
    """
    found: dict[str, pd.Series] = {}
    for name, source, stopped in (("EONIA", DE_EONIA, DE_EONIA_ENDED), ("€STR", DE_ESTR, None)):
        try:
            found[name] = _clean(ecb_series(*source, revised=False, stopped=stopped))
        except Exception as exc:
            print(f"  Warning: ECB {name} ({source[0]}.{source[1]}) unavailable ({exc}).")
    if not found:
        print("  Warning: no euro area overnight rate; not drawn.")
        return None
    empty = next(iter(found.values())).iloc[:0]
    eonia, estr = found.get("EONIA", empty), found.get("€STR", empty)
    if not estr.empty:
        eonia = eonia.loc[eonia.index < estr.index[0]]
    values = pd.concat([eonia, estr])
    parts = _parts((eonia, "EONIA", "EONIA"), (estr, "€STR", "€STR"))
    return RateCurve("policy_market", OVERNIGHT_RATE_NAMED.format(_named(parts)), values, style, title="Policy Rate",
                     holds=holding(values, holds_of("policy_market")), parts=parts, named_in=OVERNIGHT_RATE_NAMED)


def _de_mortgage(term: str) -> pd.Series:
    """Return one German mortgage band's monthly rate, dated by each month's first day; the Bundesbank's before ``DE_MORTGAGE_JOIN``, where the band has them.

    Its label says nothing of the join, as the UK's standard variable rate's
    does not (``_uk_mortgage``); the help page says where it joins. Rates laid
    end to end, as published, unscaled: a rate has no level to carry.
    """
    monthly = ecb_mortgage_series(DE_MORTGAGE_FLOW, DE_MORTGAGE_SERIES[term], DE_MORTGAGE_UNIT, ECB_MORTGAGE_KEYS)
    values = _clean(monthly.set_axis(monthly.index.to_period("M").start_time))
    if term not in DE_MORTGAGE_HISTORY:
        return values
    history = _baked(DE_MORTGAGE_HISTORY[term])
    return pd.concat([history.loc[history.index < DE_MORTGAGE_JOIN], values.loc[values.index >= DE_MORTGAGE_JOIN]])


def _euro_mortgage(country: str, term: str) -> pd.Series:
    """Return one mortgage band's monthly rate of a euro-area nation after Germany, or of Denmark (the ECB's, ``EURO_MORTGAGE_SERIES``), dated by each month's first day, as Germany's are."""
    monthly = ecb_mortgage_series(DE_MORTGAGE_FLOW, EURO_MORTGAGE_SERIES[country][term], DE_MORTGAGE_UNIT, ECB_MORTGAGE_KEYS)
    values = _clean(monthly.set_axis(monthly.index.to_period("M").start_time))
    return values.loc[EURO_MORTGAGE_FROM.get((country, term)):]


def cdn_mortgage_history() -> pd.Series:
    """Return the CMHC conventional 5-year mortgage lending rate, monthly from 1951 (StatCan 34-10-0145).

    Batch 19.2: drawn from its bake alone (``ratesplot/data/statcan/``),
    with no request. The chart draws it only before Canada's posted 5-year
    rate begins (Valet's, 1975-01-01, ``mortgage_rate``), so a recent part
    would never be drawn; the daily job re-bakes it, as every series. Not
    baked: the table's Canada rows, checked, not trusted
    (``cdn_data.statcan_download``): the one vector declared, in percent,
    one row per month; anything else raises (and the caller warns). Each
    month is dated by its first day.
    """
    values = read_series(STATCAN_BAKED_SOURCE, CDN_MORTGAGE_HISTORY_VECTOR)
    if values is None:
        values = statcan_download(CDN_MORTGAGE_HISTORY_TABLE)[CDN_MORTGAGE_HISTORY_VECTOR]
    return _clean(values.rename(None).rename_axis(None))


def _mortgage_style(term: str) -> dict:
    """Return a mortgage term's line style, coloured as its yield term (or its own colour)."""
    yield_term = MORTGAGE_TERMS[term][1]
    colour = TERM_COLORS[yield_term] if yield_term is not None else MORTGAGE_OWN_COLORS[term]
    if term == "prime":
        return PRIME_RATE_STYLE | {"color": colour}
    variable = term.endswith("v") or term in ("tracker", "var")
    return (VARIABLE_MORTGAGE_STYLE if variable else MORTGAGE_STYLE) | {"color": colour}


def mortgage_rate(term: str, country: str | None = None, margin: float = 0.0) -> RateCurve | None:
    """Return one mortgage term's rate (``config.MORTGAGE_TERMS``) for ``country``, or None with a warning if its source fails.

    A baked series (the Bank of England's, the Bank of Canada's, FRED's:
    batch 19.2) is drawn from its bake when its source fails, with the
    bake's warning.
    ``country``: one of the term's countries, its only one when not given
    (the prime rate is Canada's, the U.S.' and South Africa's, whose days
    are worked out: ``za_data.prime_rates``). Canada's 5-year: the posted
    weekly rate, carried back before it begins by the monthly CMHC rate
    (with a warning, and from 1975 only, if that fails). A term of
    ``config.MORTGAGE_MARGINS`` is drawn plus ``margin`` points (the prime
    rate: ``PlotConfig.prime_margin``, batch 9.4; the UK tracker, Bank Rate
    plus ``PlotConfig.tracker_margin``, batch 9.5); the others take none.
    """
    assert margin == 0 or term in MORTGAGE_MARGINS, (term, margin)
    countries, yield_term = MORTGAGE_TERMS[term]
    if country is None:
        (country,) = countries
    label = _mortgage_label(term, country, margin)
    code = {
        "us": US_MORTGAGE_SERIES, "cdn": CDN_MORTGAGE_SERIES, "uk": UK_MORTGAGE_SERIES, "de": DE_MORTGAGE_SERIES, **EURO_MORTGAGE_SERIES,
        "no": NO_MORTGAGE_SERIES, "in": {"new": f"Reserve Bank of India {RBI_HOUSING_LOANS}"},
        "mx": {"15": f"Banco de México {MX_MORTGAGE_RATE}"}, "za": {"prime": f"IMF {ZA_PRIME_KEY}"},
        "br": {"new": f"Central Bank of Brazil {BR_HOME_LOAN_RATE}"}, "ch": {term: f"Swiss National Bank {code}" for term, code in CH_MORTGAGE_SERIES.items()},
    }[country][term]
    try:
        if country == "uk":
            values = _uk_mortgage(term)
        elif country == "de":
            values = _de_mortgage(term)
        elif country in EURO_MORTGAGE_SERIES:
            values = _euro_mortgage(country, term)
        elif country == "no":
            values = _clean(no_mortgage_rates(term))
        elif country == "in":
            values = _clean(in_mortgage_rates())
        elif country == "mx":
            values = _clean(mx_mortgage_rates())
        elif country == "za":
            values = _clean(za_prime_rates())
        elif country == "br":
            values = _clean(br_home_loan_rates())
        elif country == "ch":
            values = _clean(ch_mortgage_rates(term))
        else:
            values = _fred(code) if country == "us" else _valet(code)
    except Exception as exc:
        print(f"  Warning: {label} ({code}) unavailable ({exc}); not drawn.")
        return None
    # The prime rates are announced, and so is the tracker (Bank Rate's
    # changes); the mortgage rates are surveys and averages, observed weekly
    # or monthly (``config.SERIES_KINDS``).
    holds = holding(values, holds_of(term if term in ("prime", "tracker") else f"mortgage_{country}"))
    if country == "cdn" and term == "5":
        try:
            history = cdn_mortgage_history()
        except Exception as exc:
            print(
                f"  Warning: StatCan {CDN_MORTGAGE_HISTORY_TABLE} (5-year mortgage rate before "
                f"{values.index[0]:%Y-%m-%d}) unavailable ({exc}); drawn from then only."
            )
        else:
            history = history.loc[history.index < values.index[0]]
            values = pd.concat([history, values])
            holds = pd.concat([holding(history, holds_of("mortgage_cdn_history")), holds])
    if margin:
        values = values + margin
    color_of = YIELD_TERMS[yield_term] if yield_term is not None else None
    # South Africa's prime rate, its one term, is no mortgage rate, so the title names it for what it is (batch 14.3).
    title = _LABELS_OF_ITS_OWN[term, country] if country == "za" else "Mortgage Rates"
    return RateCurve(f"mortgage_{term}", label, values, _mortgage_style(term), title=title, color_of=color_of,
                     holds=holds)


def warn_none_drawn(country: str, curve: str, why: str) -> None:
    """Warn that a nation's chart draws no ``curve`` of a chosen list, ``why`` naming what it has.

    Terry, 2026-10-07, of a list for every chart that leaves a shown nation
    none of its terms (``-c --yields:7,20``): "plot no yields in that case,
    but issue a warning message". The same words for a nation's own list
    of none (``--cdn:yields:none``), which is how the window and the page
    hold that case, so the command line's log and theirs read alike.
    """
    print(f"  Warning: no {curve} on the {nation_by_key(country).adjective} chart: {why}.")


def spread_label(pair: tuple[str, str]) -> str:
    """Return a spread's legend label: ``("10y", "2y")`` -> "10Y–2Y Spread"."""
    return f"{pair[0].upper()}–{pair[1].upper()} Spread"


def yield_spreads(country: str, yields: pd.DataFrame, config: PlotConfig) -> list[RateCurve]:
    """Return the chosen spreads (``config.spread_pairs``), each the first term's yield less the second's.

    Taken from the country's prepared yields, so with --cur they run on to
    the day's quotes. A value is drawn where both terms have one, and its
    line is broken where either has a gap, as theirs are
    (``plotting._broken_at_gaps``, decision 203). Canada's yields are
    monthly before 2001, so its spreads are steps there, as its yields are. A pair with a term the country has no yield for is named and
    left out, and the colours go to the pairs drawn, in order; with none of
    the pairs its terms make, one warning says so, for a nation with two terms or more.
    """
    nation = nation_by_key(country)
    if not nation.view("spread_pairs", config.spread_pairs):
        # Its market terms (batch 51.4 (b)): a made-up real rate is never in a spread. With fewer than two no spread could
        # be drawn whatever were chosen (Italy's 10-year alone), so nothing is said (54.26, decision 233).
        terms = [term for term in nation.yield_terms if term not in MADE_UP_TERMS]
        if len(terms) >= 2:
            warn_none_drawn(country, "spread", f"no spread chosen is of two of its yield terms ({','.join(terms)})")
        return []
    if yields.empty:
        return []
    frame = yields.set_index(DATE_COLUMN) if DATE_COLUMN in yields.columns else yields
    curves = []
    for pair in config.spread_pairs:
        first, second = (YIELD_TERMS[term] for term in pair)
        if first not in frame.columns or second not in frame.columns:
            name = nation_by_key(country).adjective
            print(f"  Note: no {name} {first if first not in frame.columns else second} yield; no {spread_label(pair)} on this chart.")
            continue
        values = _clean(_difference(frame, first, second, yields.attrs.get(BESIDE_MONTHS_ATTR, {})))
        # Coloured by its place among the spreads drawn, so a pair left off
        # takes no colour: Canada's chart of 7y-1m,10y-2y draws its 10y-2y
        # as its chart of 10y-2y alone does (options.nation_view).
        style = SPREAD_STYLE | {"color": SPREAD_COLORS[len(curves) % len(SPREAD_COLORS)]}
        steps_until = CANADIAN_YIELD_HIST_END if country == "cdn" else _steps_until(yields, (first, second))
        key = f"spread_{pair[0]}-{pair[1]}"
        curves.append(RateCurve(key, spread_label(pair), values, style, steps_until, spread=True, title="Spreads",
                                months_broken=bool(yields.attrs.get(MONTHS_BROKEN_ATTR)), quoted_after=yields.attrs.get(QUOTED_AFTER_ATTR)))
    return curves


def _difference(frame: pd.DataFrame, first: str, second: str, beside: Mapping[str, Mapping[str, Mapping[pd.Timestamp, float]]]) -> pd.Series:
    """The yields ``first`` less ``second``, by date; in the months one of them is monthly and the other daily, a figure a month, of the same month (``uk_data.BESIDE_MONTHS_ATTR``; 50.4): an average less an average, a month's end less a month's end, on that day; less an average, where the month has no more."""
    values = frame[first] - frame[second]
    for monthly, daily, sign in ((first, second, 1.0), (second, first, -1.0)):
        figures = pd.Series(beside.get(monthly, {}).get(daily, {}), dtype=float)
        if figures.empty:
            continue
        # To the day its own daily figures begin, which need not be a month's first (the UK's 20-year's, 1992-02-11).
        daily_from = frame.loc[frame.index > figures.index[-1], monthly].first_valid_index()
        until = figures.index[-1] + pd.offsets.MonthBegin(1) if daily_from is None else daily_from
        inside = (values.index >= figures.index[0]) & (values.index < until)
        months = frame.index.intersection(figures.index)
        values = pd.concat([values.loc[~inside], sign * (frame[monthly].reindex(months) - figures.reindex(months))]).sort_index()
    return values


def _steps_until(yields: pd.DataFrame, columns: tuple[str, str]) -> pd.Timestamp | None:
    """Return the last date a spread is monthly: where the later of its two terms' monthly history ends (None: neither has one).

    The UK's 10- and 20-year are monthly averages before their daily par
    yields begin (``uk_data.fetch_uk_yields``), and Germany's terms are
    end-of-month values before their daily ones (``de_data.fetch_de_yields``),
    so a spread of them is too. Empty for the U.S., whose yields carry no
    such record.
    """
    assert YIELD_HISTORY_ATTR == DE_YIELD_HISTORY_ATTR  # one record, read alike for both nations
    through = [date for column, date in yields.attrs.get(YIELD_HISTORY_ATTR, {}).items() if column in columns]
    return max(through) if through else None


class _Announcing(NamedTuple):
    """A nation whose policy target is read from its bank's announcements too (``_ANNOUNCING``)."""

    releases: Callable[[pd.Timestamp], Releases]  # given the series' last day, which the Federal Reserve's reads past
    called: str  # what the releases are called when they fail
    series: str  # the bank's own series of the target, as the messages name it
    published: Callable[[], pd.Series]  # that series, the target's last part, which the announcements are joined to
    feed: str  # the releases' address
    bank: str  # whose they are, as the page names it
    read: Callable[[bytes], Releases]  # the feed's reader


# Each nation whose policy target is read from its bank's announcements too
# (batch 32, decision 83). The U.S. since 32.7 (decision 213): FRED's range
# had a change's day on the morning it took effect until it missed the rise
# in effect 2026-12-10; its target is a range, joined by ``_announced_range``,
# and ``published`` gives its upper limit, which ends it as the lower does.
# The ECB's is to be seen at its next change.
_ANNOUNCING: dict[str, _Announcing] = {
    "cdn": _Announcing(lambda _last: boc_releases(CDN_BANK_RATE_ABOVE_TARGET), "Bank of Canada press releases",
                       f"Valet's {CDN_TARGET_SERIES}", lambda: _valet(CDN_TARGET_SERIES),
                       BOC_PRESS_RELEASES_FEED, "the Bank of Canada", lambda body: read_boc_feed(body, CDN_BANK_RATE_ABOVE_TARGET)),
    "uk": _Announcing(lambda _last: boe_releases(), "Bank of England news", f"the Bank of England's {UK_POLICY_SERIES}",
                      lambda: _clean(iadb_series(UK_POLICY_SERIES)), BOE_NEWS_FEED, "the Bank of England", read_boe_feed),
    "us": _Announcing(fed_releases, "Federal Reserve press releases",
                      f"FRED's {US_TARGET_RANGE_SERIES[0]} and {US_TARGET_RANGE_SERIES[1]}",
                      lambda: _fred(US_TARGET_RANGE_SERIES[1]), FED_MONETARY_FEED, "the Federal Reserve", fed_feed_alone),
}


def _announcing_at(feed: str) -> _Announcing:
    """The record of the nation whose bank's announcements are at address ``feed``."""
    return next(announcing for announcing in _ANNOUNCING.values() if announcing.feed == feed)


def announcing_bank(feed: str) -> str:
    """Whose announcements address ``feed`` holds: "the Bank of Canada"."""
    return _announcing_at(feed).bank


def announcements_called(feed: str) -> str:
    """What the message log calls the announcements at address ``feed``: "Bank of Canada press releases"."""
    return _announcing_at(feed).called


def announces_a_change(feed: str, body: bytes, last: pd.Timestamp) -> bool:
    """Whether ``body``, read at address ``feed``, names a change of rate in effect after ``last`` (``announced.says_a_change_after``).

    For the web page, to draw again only where a feed its visitor's browser
    read changes the chart. Raises where ``body`` is not the feed.
    """
    if b"<item" not in body:
        raise ValueError("no releases in it")
    return says_a_change_after(_announcing_at(feed).read(body), last)


def _announced_values(
    country: str, published: pd.Series, end: pd.Timestamp, say: Callable[[str], None] = print
) -> tuple[pd.Series, pd.Timestamp | None]:
    """Return ``published``, nation ``country``'s policy target, with the changes its bank has announced and it does not have yet, and the first such day (None: none added).

    Asked only where a chart ending ``end`` reaches past the series' last
    day (``announced.announcements_needed``), for a nation in
    ``_ANNOUNCING`` (``announced.joined`` says what is read and checked). If
    the releases cannot be had, the series alone, with a warning. ``say``:
    where the messages go. Releases not had from their source, or had only
    as a last good copy, are noted in the drawing (``http.note_unread``), for
    the web page to say so and to ask the visitor's browser for them.
    """
    if country not in _ANNOUNCING or not announcements_needed(published, end):
        return published, None
    found = _releases(country, published.index[-1], say)
    if found is None:
        return published, None
    return joined(published, found, _ANNOUNCING[country].series, end, say)


@asked_fresh()  # never answered by a young copy (batch 54.8 (b), safeguard 1)
def _releases(country: str, last: pd.Timestamp, say: Callable[[str], None]) -> Releases | None:
    """Nation ``country``'s bank's releases past ``last``, its series' last day; None, with a warning, if they cannot be had (``_announced_values``)."""
    announcing = _ANNOUNCING[country]
    try:
        found = announcing.releases(last)
    except Exception as exc:
        note_unread(announcing.feed, last)
        say(f"  Warning: {announcing.called} unavailable ({exc}); a change announced since "
            f"{last:%Y-%m-%d} is not drawn.")
        return None
    if failed_in_this_drawing(announcing.feed):  # a last good copy answered: an announcement since is not in it
        note_unread(announcing.feed, last)
    return found


def _announced_range(
    country: str, lower: pd.Series, upper: pd.Series, end: pd.Timestamp, say: Callable[[str], None] = print
) -> tuple[pd.Series, pd.Series, pd.Timestamp | None]:
    """``_announced_values`` for a target that is a range (the U.S.', 32.7): its limits with the changes announced, and the first such day (``announced.joined_range``)."""
    found = _releases(country, upper.index[-1], say)
    if found is None:
        return lower, upper, None
    return joined_range(lower, upper, found, _ANNOUNCING[country].series, end, say)


def with_announced(country: str, curve: RateCurve | None, end: pd.Timestamp) -> RateCurve | None:
    """Return ``curve``, a nation's policy target, with the changes its bank has announced and its series does not have yet (batch 32).

    Each change added (``_announced_values``) holds until changed, as the
    series' values do, and is drawn from the day it takes effect whenever
    the End reaches it. A range (the U.S.', ``RateCurve.upper``; 32.7) gets
    both its limits (``_announced_range``).
    """
    if curve is None or country not in _ANNOUNCING or not announcements_needed(curve.values, end):
        return curve
    assert curve.holds is not None, curve.label
    if curve.upper is not None:
        assert curve.upper.index[-1] == curve.values.index[-1], curve.label  # the limits end together (us_policy_target)
        values, upper, first = _announced_range(country, curve.values, curve.upper, end)
    else:
        (values, first), upper = _announced_values(country, curve.values, end), None
    if first is None:
        return curve
    added = values.loc[values.index >= first]
    return replace(curve, values=values, upper=upper if upper is not None else curve.upper,
                   holds=pd.concat([curve.holds, holding(added, holds_of("policy"))]), announced=first)


# The curves that follow a nation's policy target (batch 32.5, decision 90),
# each a mortgage term of an announcing nation: how far above the target it
# stands, and its own series as the messages name it. The UK tracker is Bank
# Rate itself (its margin is added by ``mortgage_rate``); Canada's prime rate
# is the chartered banks' own, measured against the target
# (``CDN_PRIME_ABOVE_TARGET``).
_FOLLOWERS: dict[tuple[str, str], tuple[float, str]] = {
    ("uk", "tracker"): (0.0, f"the Bank of England's {UK_MORTGAGE_SERIES['tracker']}"),
    ("cdn", "prime"): (CDN_PRIME_ABOVE_TARGET, f"Valet's {CDN_MORTGAGE_SERIES['prime']}"),
}


def with_followed(
    country: str, term: str, curve: RateCurve | None, margin: float, end: pd.Timestamp, target_drawn: bool
) -> RateCurve | None:
    """Return ``curve``, mortgage term ``term``, with the policy target's changes after its last day if it follows the target (``_FOLLOWERS``; batch 32.5).

    Decision 90 (Terry, 2026-10-28): an announced change of policy rate
    carries to the curves that follow it. Asked only where a chart ending
    ``end`` reaches past the curve's last day: the target's series, with
    the changes its bank has announced (``_announced_values``); each of its
    changes after the curve's last day is carried to the curve, the
    distance above the target plus ``margin`` (the curve's own, already in
    its values), from the day it takes effect, held until changed, and drawn
    and named as announced (``RateCurve.announced``) until the curve's own
    series has it. Canada's prime rate, weekly, carries a change for a week
    or so (Valet dates it by the Wednesday after), so the change in the
    target's own series as well as the one announced. Carried only while the
    curve stood that distance above the target on its last day; otherwise a
    warning, and the curve alone. Where the chart draws the target too
    (``target_drawn``), the messages about the releases are its, not said
    twice.
    """
    if curve is None or (country, term) not in _FOLLOWERS or not announcements_needed(curve.values, end):
        return curve
    above, own = _FOLLOWERS[(country, term)]
    announcing = _ANNOUNCING[country]
    last = curve.values.index[-1]
    try:
        target = announcing.published()
    except Exception as exc:
        print(f"  Warning: {announcing.series} unavailable ({exc}); a change of the policy target since "
              f"{last:%Y-%m-%d} is not carried to {curve.label}.")
        return curve
    target, _first = _announced_values(country, target, end, (lambda _said: None) if target_drawn else print)
    in_force = target.loc[target.index <= last]
    if in_force.empty:
        return curve
    changes: list[tuple[pd.Timestamp, float]] = []
    rate = float(in_force.iloc[-1])
    for day, value in target.loc[target.index > last].items():
        if abs(float(value) - rate) > 1e-9:
            rate = float(value)
            changes.append((pd.Timestamp(day), rate))
    if not changes:
        return curve
    stood = float(curve.values.iloc[-1]) - margin - float(in_force.iloc[-1])
    if abs(stood - above) > 1e-9:
        print(f"  Warning: {curve.label} stood {stood:.2f} above the policy target on {last:%Y-%m-%d}, not {above:.2f}; "
              f"the target's change from {changes[0][0]:%Y-%m-%d} is not carried to it.")
        return curve
    added = pd.Series([rate + above + margin for _day, rate in changes], index=pd.DatetimeIndex([day for day, _rate in changes]))
    for day, value in added.items():
        drawn = f"; not yet in {own}" if day <= end else ", takes effect after the chart ends; not drawn"
        print(f"  Note: {curve.label}: {value:.2f}% from {day:%Y-%m-%d}, the policy target's change carried to it{drawn}.")
    return replace(curve, values=pd.concat([curve.values, added]), holds=pd.concat([curve.holds, holding(added, holds_of(term))]),
                   announced=added.index[0])


# Each nation's policy terms (batch 9.1).
# The euro area's nations after Germany (batch 14.3): the ECB's main refinancing rate, and the euro area's market
# rate, as Germany's; the European Union's the same two, named as the euro area's.
# Each asked of its source at every drawing, never answered by a young copy kept on disk (batch 54.8 (b), safeguard 1:
# a rate decision shown as soon as it is published), as the banks' announcements are (``_releases``).
_POLICY_TARGETS = {key: asked_fresh()(target) for key, target in {
    "us": us_policy_target, "cdn": cdn_policy_target, "uk": uk_policy_target, "de": de_policy_target,
    **dict.fromkeys(EURO_NATION_KEYS, euro_policy_target), "jp": jp_policy_target, "au": au_policy_target,
    "dk": dk_policy_target, "no": no_policy_target, "kr": kr_policy_target, "in": in_policy_target, "cn": cn_policy_target,
    "mx": mx_policy_target, "za": za_policy_target, "br": br_policy_target, "ch": ch_policy_target, "se": se_policy_target,
    "nz": nz_policy_target, "is": is_policy_target, "eu": eu_policy_target,
    "pl": pl_policy_target, "cz": cz_policy_target, "hu": hu_policy_target, "ro": ro_policy_target,
}.items()}
_POLICY_MARKETS = {key: asked_fresh()(market) for key, market in {
    "us": us_policy_market, "cdn": cdn_policy_market, "uk": uk_policy_market, "de": de_policy_market,
    **dict.fromkeys(EURO_NATION_KEYS, de_policy_market), "jp": jp_policy_market, "au": au_policy_market,
    "dk": dk_policy_market, "no": no_policy_market, "kr": kr_policy_market, "in": in_policy_market, "cn": cn_policy_market,
    "mx": mx_policy_market, "za": za_policy_market, "br": br_policy_market, "ch": ch_policy_market, "se": se_policy_market,
    "nz": nz_policy_market, "is": is_policy_market, "eu": eu_policy_market,
    "pl": pl_policy_market, "cz": cz_policy_market, "hu": hu_policy_market, "ro": ro_policy_market,
}.items()}
# FRED's, which the U.S. chart's request of many (``plotting.prepare_us``) asks outside those functions.
never_reused(US_MARKET_SERIES, US_MONTHLY_EFFECTIVE_SERIES, US_TARGET_SERIES, *US_TARGET_RANGE_SERIES)
# The nations whose overnight market rate is their policy rate (Japan's call rate, decision 188 (3)): with "target"
# chosen, "market" draws nothing more.
_MARKET_IS_TARGET = ("jp",)

# How far ahead a blank End looks for a policy target's value (batch 32.4):
# a change takes effect on the day of its announcement (the Bank of
# England's) or the day after (the Bank of Canada's), so a year holds every
# change announced, and none is announced that far ahead.
_TARGET_LOOK_AHEAD = pd.Timedelta(days=366)


def draws_policy_target(config: PlotConfig) -> bool:
    """Whether a nation's chart (``config``, its ``PlotConfig.for_nation``) draws its policy target (``rate_curves``)."""
    return config.policy_rates and "target" in config.policy_terms


def draws_announced(country: str, config: PlotConfig) -> bool:
    """Whether nation ``country``'s chart (``config``, its ``PlotConfig.for_nation``) draws its policy target or a curve that follows it (``_FOLLOWERS``; batch 32.4, 32.5)."""
    return draws_policy_target(config) or (
        config.mortgages and any((country, term) in _FOLLOWERS for term in config.mortgage_terms)
    )


# The nations whose bank gives its target no day after today's (Banco de México's, 2026-12-24): there is nothing to learn of a
# blank End from it, and asking it alone would be one request more than the one its chart's series are asked in (``mx_data``).
# And Brazil's, whose bank does give days to come, to that of its next decision, at today's rate: none after today is
# read (``bcb_data``). The Swiss National Bank's ends with the working day before,
# and so does the Riksbank's.
_TARGET_NEVER_AHEAD = frozenset({"mx", "br", "ch", "se"})


def policy_target_last(country: str) -> pd.Timestamp | None:
    """Return the last day nation ``country``'s policy target holds a value, the changes its bank has announced with it (batch 32.4).

    The day a blank End reaches (``plotting.resolve_end``): later than today
    only for a change announced to take effect after it (``with_announced``),
    or a bank's own series dated ahead; a curve that follows the target
    carries the change from the same day (``with_followed``, 32.5). For a
    nation in ``_ANNOUNCING``, the target's last part alone, which its
    announcements are joined to and which ends it, so a chart drawing only a
    curve that follows the target asks for no other part. None where the
    target has no values, or never one after today (``_TARGET_NEVER_AHEAD``).
    """
    if country in _TARGET_NEVER_AHEAD:
        return None
    today = pd.Timestamp.today().normalize()
    with downloads_of(_policy_downloads(country)):  # the first to ask for them with a blank End, before ``rate_curves`` (54.24)
        if country in _ANNOUNCING:
            values, _first = _announced_values(country, _ANNOUNCING[country].published(), today + _TARGET_LOOK_AHEAD)
            return None if values.empty else values.index[-1]
        curve = _POLICY_TARGETS[country]()
    return None if curve is None or curve.values.empty else curve.values.index[-1]


def _policy_downloads(country: str) -> str:
    """The message log's name for the downloads of nation ``country``'s policy rates and its bank's announcements."""
    return f"{nation_by_key(country).adjective} policy rate"


def us_rate_series(config: PlotConfig) -> list[tuple[str, bool]]:
    """The FRED series ``rate_curves`` reads for the U.S. chart of ``config``, as ``us_data.fred_ahead`` takes them: the policy rate's, the mortgage rates', the consumer prices' for --inflation."""
    series = []
    if config.policy_rates:
        series += [US_MARKET_SERIES] if "market" in config.policy_terms else []
        series += [*US_TARGET_RANGE_SERIES, US_MONTHLY_EFFECTIVE_SERIES] if "target" in config.policy_terms else []
    if config.mortgages:
        series += [US_MORTGAGE_SERIES[term] for term in config.mortgage_terms if "us" in MORTGAGE_TERMS[term][0]]
    series += [US_CPI_SERIES_ID] if config.inflation else []
    return [(series_id, series_id in _US_REVISED_SERIES) for series_id in series]


def rate_curves(country: str, yields: pd.DataFrame, config: PlotConfig) -> list[RateCurve]:
    """Return one country's chosen curves for the yield axis ("cdn", "us", "uk" or "de"), in drawing order.

    ``yields`` is the country's prepared yield frame (date-indexed for
    Canada, the UK and Germany, a ``DATE`` column for the U.S.), which the spreads are taken from.
    Each curve is fetched whole (from its first observation) and cut to the
    window when drawn, so the automatic start sees where it begins.
    """
    curves: list[RateCurve | None] = []
    adjective = nation_by_key(country).adjective
    if config.policy_rates and not config.policy_terms:
        warn_none_drawn(country, "policy rate", f"none of its policy terms ({','.join(POLICY_TERMS)}) is chosen")
    elif config.policy_rates:
        with downloads_of(_policy_downloads(country)):
            # The market rate first, so the target's steps are drawn over its
            # daily moves (the legend lists the target first); drawn as the
            # policy rate was before batch 9.1 when it is drawn alone.
            market = "market" in config.policy_terms
            if market and country in _MARKET_IS_TARGET and "target" in config.policy_terms:
                print(f"  Note: the {adjective} policy rate is its overnight call rate, drawn once.")
                market = False
            if market:
                style = POLICY_MARKET_STYLE if "target" in config.policy_terms else POLICY_RATE_STYLE
                curves.append(_POLICY_MARKETS[country](style))
            if "target" in config.policy_terms:
                curves.append(with_announced(country, _POLICY_TARGETS[country](), config.end))
    if config.mortgages:
        terms = [term for term in config.mortgage_terms if country in MORTGAGE_TERMS[term][0]]
        if not terms:
            own = ",".join(nation_by_key(country).mortgage_terms)
            # A nation with no mortgage rate at all (Japan, Australia, South Korea, China, New Zealand, Iceland, the European Union) is warned of only where the line names the rates
            # (batch 54.35, decision 241: "Quiet it"); with them on by default, from 9.50 to 9.51 at every drawing.
            if own or config.mortgages_named:
                warn_none_drawn(country, "mortgage rate", f"none of its mortgage terms ({own}) is chosen" if own
                                else "none is drawn for it (no source on a host the program asks)")
        else:
            with downloads_of(f"{adjective} mortgage rates"):
                for term in terms:
                    margin = getattr(config, MORTGAGE_MARGINS[term]) if term in MORTGAGE_MARGINS else 0.0
                    curve = mortgage_rate(term, country, margin)
                    curves.append(with_followed(country, term, curve, margin, config.end, draws_policy_target(config)))
    if config.spreads:
        curves += yield_spreads(country, yields, config)
    if config.inflation:
        # Drawn last, so its dots lie over the spreads' thick lines (the legend
        # lists it after the policy rate: plotting.yield_axis_legend).
        with downloads_of(f"{adjective} consumer prices"):
            curves.append(projected_inflation(inflation_rate(country), country, config))
    chosen = []
    for curve in curves:
        if curve is None:
            continue
        if curve.values.empty:
            print(f"  Warning: {curve.label}: the source returned no values; not drawn.")
        elif curve.first > config.end:
            print(f"  Note: {curve.label} begins {curve.first:%Y-%m-%d}, after the chart ends; not drawn.")
        else:
            chosen.append(curve)
    return chosen
