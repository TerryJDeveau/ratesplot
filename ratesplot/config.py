"""Application constants, per-country chart metadata, HTTP session, and PlotConfig.

Everything tunable lives here so the data and plotting modules contain logic
only. Numeric literals that affect chart appearance (padding, font sizes,
default limits) are deliberately centralised rather than scattered through the
plot functions.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Iterable, NamedTuple

import pandas as pd
import requests

from .settings import NOT_DRAWN_BY, SAVED_FILES, Changed, value_in

# ---------------------------------------------------------------------------
# Canvas and date defaults
# ---------------------------------------------------------------------------

# Without --start the chart begins where the last of the chosen curves begins
# (plotting.resolve_start). It is found by preparing the data from this date;
# it is also the first date the page's calendar and its "Earlier" button
# reach. Terry, 2026-10-06 (batch 3): as early as pandas allows, with a
# small margin. pandas' timestamps (nanoseconds) begin 1677-09-21; 1680-01-01
# leaves two years, and precedes every series: the UK's national debt (1691)
# and GDP (1700), Canada's from Confederation (1867). Spans longer than
# pandas' 292-year Timedelta are added as date offsets
# (frontend.move_dates_updates). Before batch 3 it was 1867-01-01; no Canadian
# or U.S. curve begins before that, so their automatic start is as it was.
EARLIEST_DATA_START = pd.Timestamp("1680-01-01")
# The earliest date a chart may show, and so the earliest Start or End given,
# and the first day the calendars, "Earlier", "Zoom out" and the wheel reach
# (Terry, 2026-10-26, plan 28.3: "make the earliest legal date 1600-01-01 ...
# it can be useful to have a nice round number as the left-most label on the
# date axis"). It is before pandas' nanosecond timestamps begin (1677-09-21),
# so a date this early must never be cast to nanoseconds (batch 28.3, which
# found the date axis's margin doing so). The data are still prepared from
# EARLIEST_DATA_START, before which no series begins.
EARLIEST_DATE = pd.Timestamp("1600-01-01")
# Without --start the chart begins no earlier than this date (Terry,
# 2026-10-06: he kept setting the start by hand, "so maybe just making the
# default 2000 is just as good as anything else"). The start is the later of
# this date and the first date on which every chosen curve has data, so a
# curve that begins after it is still not cut at the left. A chart ending
# before this date takes the automatic start alone. Any date before
# EARLIEST_DATA_START (e.g. "1500-01-01") restores the fully automatic start
# of 2026-09-29, as Terry asked: a setting, not a hard-coded year.
DEFAULT_START_FLOOR = pd.Timestamp("2000-01-01")
# The shortest window: --end at least this many days after --start.
MIN_WINDOW_DAYS = 7
DEFAULT_CANVAS_PX = (2048, 1536)
CANVAS_DPI = 100
MIN_CANVAS_PX = 800
# The largest canvas, each way (batch 55; Terry, 2026-12-24: "with certain bookends to avoid garbage and crashes"): until
# then 60,000 x 45,000 was asked for as readily, some 11 GB. Measured on Buddug that day, a U.S. chart from 1990 with its
# amounts, seven yields and --reg: at 8,192 each way 32 s and 0.4 GB more than at the default size, 5.3 MB as a PNG; at
# 4,096 x 3,072, 6 s and 0.1 GB more. Pillow warns of a picture over 89 million pixels; this is 67.
MAX_CANVAS_PX = 8192
# The web page's own, for one chart each way and for all the charts of a visit together: its server is one of Streamlit
# Community Cloud's, with 1 to 2.7 GB for every visitor, and each chart kept holds 4 bytes a pixel. A chart asked for
# larger is drawn at its shape within them (``PlotConfig.for_page``), never smaller than the default size.
PAGE_MAX_CANVAS_PX = 4096
PAGE_MAX_TOTAL_MEGAPIXELS = 64


def _today() -> pd.Timestamp:
    """Return today's date as a midnight Timestamp (the default chart end)."""
    return pd.Timestamp.today().normalize()


# The factory Start (batch 54.19; Terry, 2026-12-18: "Date window -- 2026-01-01 to today", "Fixed 2026-01-01"), held
# while it is no more than 24 months back; after that, 1 January of last year, so the window is always 12 to 24 months
# long ("the start of the year that is more than 12 months in the past, but less than 24 months in the past"). The
# automatic start of before, the first date on which every chosen curve has data (no earlier than
# DEFAULT_START_FLOOR), is --start:auto.
FACTORY_START = pd.Timestamp("2026-01-01")


def default_start(end: pd.Timestamp | None = None, settings: Changed = ()) -> pd.Timestamp:
    """The Start where none is given, for a chart ending at ``end`` (today if None): FACTORY_START, or 1 January of the year before when that lies between 12 and 24 months back.

    On 1 January itself no year begins strictly between 12 and 24 months back, so the day before's Start holds, two
    years back: the first change is 2028-01-02, to 2027-01-01. An End given alone moves the window with it: where
    FACTORY_START leaves less than MIN_WINDOW_DAYS before the End, the year's rule alone, from the End.
    A date set in ``settings`` (batch 55, "start") stays where it is, but for an End so soon after it.
    """
    end = _today() if end is None else end
    year = end.year - 2 if (end.month, end.day) == (1, 1) else end.year - 1
    by_year = pd.Timestamp(year=year, month=1, day=1)
    own = value_in(settings, "start") if any(name == "start" for name, _value in settings) else None
    start = max(FACTORY_START, by_year) if own is None else own
    return start if (end - start).days >= MIN_WINDOW_DAYS else by_year


# ---------------------------------------------------------------------------
# Axis behaviour
# ---------------------------------------------------------------------------

# Fallback limits used when an axis has no data or the data span is degenerate,
# and for the other end when only one end of the right axis is pinned. The
# right axis has one per measure: dollars, percent of GDP (-r), dollars per
# person (-p).
DEFAULT_YIELD_YLIM = (-0.3, 7.5)
DEFAULT_MACRO_YLIM = (10_000_000_000, 100_000_000_000_000)
DEFAULT_RELATIVE_YLIM = (0.1, 1_000.0)
# Of own revenue (batch 58.1): Japan's central government owed 1,618 % of its own in 2012, past the 1,000 % that suits shares of GDP.
DEFAULT_OWN_REVENUE_YLIM = (0.1, 10_000.0)
DEFAULT_PER_CAPITA_YLIM = (1.0, 1_000_000.0)
# The amounts' fallbacks for a currency whose unit is small, multiplied (batch 50.5, decision 194): set for a currency
# worth about a hundredth of a dollar or less, so a nation's amounts stay inside them with one end set. The yen's are a
# hundred times the others' (Japan's debt, ¥1,273.8 trillion in 2026-Q2, is past the 100 trillion that suits the
# dollar, the pound and the euro). Percent of GDP is no currency's and takes none. The won's too (decision 260): its
# GDP, ₩3,159 trillion in 2026-Q3, and its interest, ₩36.8 trillion in 2024, lie inside ₩1 trillion to ₩10,000 trillion.
# The rupee's ten times (decision 264): India's debt, ₹295.5 trillion in 2026-Q2, was ₹0.7 trillion in 1981, so they lie
# inside ₹100 billion to ₹1,000 trillion. The yuan's ten times too (decision 271): China's debt and GDP passed
# CN¥100 trillion in 2020 to 2023, and were CN¥1.3 and 2.7 trillion when their figures begin.
# The peso needs none (batch 14.3): from 1990 Mexico's debt, GDP and interest lie between MX$80 billion and MX$38 trillion.
# Nor the rand: from 1990 South Africa's lie between R12 billion and R8.5 trillion.
# Nor the real: from 1995 Brazil's lie between R$1 billion (its states' interest) and R$14 trillion.
# Nor the franc: Switzerland's lie between CHF500 million (its municipalities' interest) and CHF900 billion.
# Nor the krona: Sweden's lie between SKr2 billion (its municipalities' interest) and SKr7 trillion.
# Nor the New Zealand dollar: New Zealand's lie between NZ$140 million (its local governments' interest) and NZ$460 billion.
# Nor the króna: Iceland's lie between IKr1 billion (its municipalities' interest) and IKr5.2 trillion.
# Nor the złoty, the koruna or the leu: from 1995 Poland's lie between zł0.9 billion (its municipalities' interest) and zł4.1 trillion, Czechia's
# between Kč0.9 billion and Kč8.9 trillion, Romania's debt and GDP between lei0.5 billion and lei2.1 trillion. The forint's ten times: Hungary's
# GDP, Ft90.4 trillion in 2026-Q3, is at the edge of the 100 trillion that suits the dollar.
MACRO_YLIM_SCALES = {"JPY": 100.0, "KRW": 100.0, "INR": 10.0, "CNY": 10.0, "HUF": 10.0}

# Yield axis (linear): padding is a fraction of the *displayed* span, clamped
# to an absolute minimum so a flat series still gets visible breathing room.
YIELD_BOTTOM_PAD_FRACTION = 0.015
YIELD_TOP_PAD_FRACTION = 0.04
YIELD_MIN_BOTTOM_PAD = 0.02
YIELD_MIN_TOP_PAD = 0.08

# Macro axis (log10): padding is expressed in decades.
MACRO_PAD_FRACTION = 0.05
MACRO_MIN_PAD_DECADES = 0.05
# The Compare tab's exchange rates, each 100 on its first date, move a few per cent in a year: the floor above, 12 % of a
# value each side, meant for amounts in dollars, left them two fifths of the height (54.28; Terry, 2026-12-23, shown the
# chart both ways: "Trim the space"). Theirs is 2.3 % each side.
COMPARED_FX_MIN_PAD_DECADES = 0.01

# Date axis: small symmetric pad so lines do not touch the plot border.
DATE_PAD_FRACTION = 0.015
MIN_DATE_PAD_DAYS = 1

# Font sizes in points, as designed for the default 2048 x 1536 canvas. Every
# use multiplies them by ``PlotConfig.font_scale`` so other canvas sizes keep
# the same proportions (a fixed 24 pt title overflowed a 1100 px canvas).
TITLE_FS = 24
LABEL_FS = 22
TICK_FS = 18
LEGEND_FS = 16
# Gap between a y-axis label and its tick labels, in points (scaled like the fonts).
AXIS_LABEL_PAD_PT = 8

# Lower bound on ``PlotConfig.font_scale``. Linear scaling would take the
# 800 px minimum canvas to 0.39 (7 pt tick labels, about 10 px tall); 0.5
# keeps them legible. At the floor the title may still be too wide, so it is
# also shrunk to fit on its own (see ``legend.finish_legend_and_title``).
MIN_FONT_SCALE = 0.5
# The web page on a narrow screen (batch 28.4; Terry, 2026-10-28, chose a
# higher floor for the font scale, for the page alone): below this width, in
# the browser's pixels, the page draws on PHONE_CANVAS_PX unless a size is
# typed, and never with text smaller than PHONE_FONT_SCALE of its default
# size (``PlotConfig.font_floor``). Measured 2026-10-28 with the chart shown
# 370 px wide, as a phone shows it: at the floor of 0.5 the legend and ticks
# could not be read; at 0.8 they could, and a busy chart's legend (the UK's
# rates) still left its curves in view; at 1.0 it covered much of them. The
# smallest canvas allowed (MIN_CANVAS_PX each side) is square, which suits a
# phone held upright. The command line and the window are unchanged.
PHONE_WIDTH_PX = 700
PHONE_CANVAS_PX = (800, 800)
PHONE_FONT_SCALE = 0.8
# The web page's address on Streamlit Community Cloud (``web-deploy`` in the
# skill): the window writes the chart's address on it under its command line
# (batch 31.3, ``options.chart_link``), so the same chart opens on the page.
WEB_PAGE_ADDRESS = "https://ratesplot.streamlit.app/"

# Regression segments (--reg, ratesplot.regression): how far a piece's line
# may lie from any observation it covers, as a percentage of the right axis's
# height (in log terms, so the same distance on the picture everywhere).
# 0.3 % (Terry, 2026-10-12, "after some testing", decision 30; 1 % until
# batch 8) is about 4 px on the default canvas, within the piece's own
# width. --reg:TOL sets it (PlotConfig.regression_tolerance).
DEFAULT_REGRESSION_TOLERANCE_PCT = 0.3
# With no --reg:TOL a curve that swings gets more (54.43; Terry, 2026-12-24: "a more dynamic default formula", for "the
# main trend lines, not ... every little almost invisible jiggle"): this times its typical swing in a year times the
# square root of the years it spans (``regression.swing_tolerance``), where that is more. A curve that wanders strays from
# a straight line by its yearly swing times the root of the time, so the pieces come out as about the same share of the
# picture whatever the window. Chosen by eye on four currencies against the yen from 1971: 542 pieces at 0.3 %, 85 at 0.14,
# 63 at 0.18, 52 at 0.22, where turns that show are passed over.
REGRESSION_SWING_FACTOR = 0.18
# What the tolerance's field shows in grey, and takes, for that default ("--reg:auto").
AUTO_REGRESSION_TOLERANCE = "auto"
# ...but never less than this percentage of the value (ln 1.01 for 1 %), with
# --reg:TOL too: below it, on a window of a year or two, the pieces would
# follow each quarter's noise.
MIN_REGRESSION_TOLERANCE_PCT = 1.0

# ---------------------------------------------------------------------------
# Networking
# ---------------------------------------------------------------------------

HTTP_TIMEOUT_SECONDS = 90
HTTP_POST_TIMEOUT_SECONDS = 60
# Statistics Canada's table ZIPs. A requests timeout is the longest silence
# allowed (before the first byte, or between two), not the whole download.
# Measured 2026-09-30 over 42 downloads of the 4 live and 11 archived tables:
# the first byte came within 1.4 s and no silence lasted 0.2 s. So 30 s is
# some twenty times the worst seen, and a request StatCan accepts and never
# answers (one did, 2026-09-30) is given up after 30 s rather than 90.
STATCAN_TIMEOUT_SECONDS = 30
# A request is asked once more, this long after it failed, only when its
# connection was dropped or reset part way or the server answered with an
# error status of its own (5xx); never after a 404 or other 4xx, an outage
# page, a bot check, a refused connection or a timeout, which the same request
# seconds later does not get past (batch 19.3, Terry's decision 52,
# 2026-10-22: "one retry after 2 s"; ``http._with_retries``). Before it a
# request had 4 attempts (FRED's 3), 2, 4 and 8 s apart, a 404 among the
# failures retried. On record then: one recovery (a Bundesbank download broken
# off part way, 2026-10-06, on its first retry); every retry failed for two
# Valet 404s and two FRED outage pages; the daily job's 9 runs, about 500
# requests, had no failed attempt.
RETRY_WAIT_SECONDS = 2
# How long a request that failed with a server's error (5xx) after its retry, or a host not answering, is not asked
# again by later drawings (54.39 (b), ``http._hold``): its last good copy or bake drawn meanwhile.
FAILURE_HELD_SECONDS = 600
# How old a kept download may be before it is fetched again: on the web page
# for every drawing (it serves every visitor from one process for days), in
# the window at Refresh (F5). The regular sources publish at most once a day
# (yields in the afternoon, Debt to the Penny the next morning), so an hour
# shows each new figure within an hour at most, and the visitor who comes
# after a quiet hour waits for the downloads (about 10 s). Intraday quotes
# are never kept (``http.latest_get(cached=False)``).
DOWNLOAD_MAX_AGE_SECONDS = 3600
# The live sources' baked history (batch 19.2, ``ratesplot.baked``): how far
# before a baked series' last date each drawing asks its source again, so
# that late values and revisions in that span arrive. Terry's figures in
# 19.2's plan: about two months for market and announced rates, which are
# not revised, and 24 months for figures that are (GDP, debt, interest,
# population; survey results such as quoted mortgage rates). None of the
# Bank of England's nine series changed a value between 2026-10-06 and
# 2026-10-21 (measured).
RECENT_PART_UNREVISED = pd.DateOffset(months=2)
RECENT_PART_REVISED = pd.DateOffset(months=24)
# How far past its last day a chart may read a series (19.2 (b): a chart that
# ends before a recent part asks nothing for it; ``baked.chart_ending``): up
# to one of the series' periods. A rate observed over a month is dated by the
# month's last day and drawn across the month (the Bank of England's quoted
# mortgage rates, the ECB's German ones), and a value per person on a chart's
# last day may lie between the population's figure before it and the one
# after. Measured 2026-10-23 on 66 charts, each series altered from a day
# after the chart's end on: 10 charts read values dated after their end,
# none from 92 days after it on. A year, not the 92 days measured, since no
# live series is published less often than yearly: it holds for any chart.
CHART_READS_PAST_END = pd.DateOffset(years=1)

FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
# FRED's API (batch 54.20, Terry's decision 232, 2026-12-20): from 2026-12-18 or 19 its graph CSV answers programs with
# Akamai's "Access Denied" page (403) after 8 to 10 s, a bot check never to be got past. Its API answers one series a
# request at once, with a key: each user's own (FRED's terms: "All users of an application shall use their own API
# key"), Terry's in his window and command line (his user variable) and in the daily job (the repository's secret),
# never the web page's, which draws FRED's series from the daily bake (``http.ask_fred_live``). The key goes in the
# address, FRED's only way of taking it, so an address with it is never printed, logged or written (``http.fred_api_key``).
FRED_API_URL = "https://api.stlouisfed.org/fred/series/observations"
FRED_KEY_VARIABLE = "FRED_API_KEY"
# What FRED's terms of use ask an application for others to show, and the terms, linked beside it (the page, the help).
FRED_NOTICE = "This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis."
FRED_TERMS_URL = "https://fred.stlouisfed.org/docs/api/terms_of_use.html"
# The daily job's bake of a series as the repository on GitHub holds it now (54.20's page part, 9.48; public, no key):
# the web page reads FRED's series there (``baked.newer_published``), since the cloud does not pull the job's commits
# into the page's own copy (found live 2026-12-22), which stays as its last Reboot left it. Each file answered in about
# 0.1 s (all 71 in 9.0 s, Buddug, 2026-12-22). Any drawing reads there too the series whose sources the job alone may ask,
# once their bake may be behind (``baked.newest_bake``, decision 271). GitHub lets a copy of one stand for 5 minutes. The page has the deployed
# file to fall back on, so a hanging answer is not waited for long.
PUBLISHED_BAKE_URL = "https://raw.githubusercontent.com/TerryJDeveau/ratesplot/main/ratesplot/data/{source}/{code}.csv"
GITHUB_RAW_HOST = "raw.githubusercontent.com"
PUBLISHED_BAKE_TIMEOUT_SECONDS = 10
BOC_GROUP_URL = "https://www.bankofcanada.ca/valet/observations/group/{group}/csv"
BOC_SERIES_URL = "https://www.bankofcanada.ca/valet/observations/{series_code}/csv"
STATCAN_TABLE_URL = "https://www150.statcan.gc.ca/n1/tbl/csv/{table_id}-eng.zip"
STATCAN_WDS_URL = "https://www150.statcan.gc.ca/t1/wds/rest/getDataFromVectorsAndLatestNPeriods"
# Vectors' values from a date (a table's recent part, batch 19.2), by
# reference period. The end is required (406 without one); 9999-12-31, after
# any period, is accepted (measured 2026-10-22).
STATCAN_WDS_RANGE_URL = "https://www150.statcan.gc.ca/t1/wds/rest/getDataFromVectorByReferencePeriodRange"
STATCAN_WDS_RANGE_END = "9999-12-31"
# A table read whole from the same service, where its ZIP meets Cloudflare's check (9.15, ``cdn_data.statcan_whole``):
# from a day before any period. Measured 2026-11-24 for all 33 vectors read, the earliest from 1914: every period,
# float for float as the ZIPs and the bake give them.
STATCAN_WDS_WHOLE_START = "1800-01-01"
# The host of the three: checked once a day, its series given stand-ins on a day it fails (batch 49, ``http.DAILY_CHECKED_HOSTS``).
STATCAN_HOST = "www150.statcan.gc.ca"
# The IMF's SDMX 2.1 data service (no key; Terry's decision 169, 2026-11-19): a flow and a series key, from a
# ``startPeriod``; its answer structure-specific XML, each figure in units (``SCALE`` only how it is shown). Its
# Quarterly Government Finance Statistics hold Canada's interest as Statistics Canada's own (batch 49's second stage).
IMF_SDMX_URL = "https://api.imf.org/external/sdmx/2.1/data/{flow}/{key}"
# The OECD's SDMX service (no key; 60 requests an hour): the revenue table of its annual government accounts (Table 12), a key
# of its dimensions, answered as CSV (``revenue_sources``).
OECD_REVENUE_URL = "https://sdmx.oecd.org/public/rest/data/OECD.SDD.NAD,DSD_NASEC10@DF_TABLE12_REV,/{key}"
# The OECD's share-price indexes (batch 57), every area's by the month in one answer (its financial market table, 2015 = 100).
OECD_SHARES_URL = "https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_FINMARK,4.0/{key}"
# The OECD's financial balance sheets (Table 720), by the quarter and by the year: the value of the listed shares (``listed_sources``, 25.1).
OECD_BALANCE_SHEET_URLS = {
    "Q": "https://sdmx.oecd.org/public/rest/data/OECD.SDD.NAD,DSD_NASEC20@DF_T720R_Q,/{key}",
    "A": "https://sdmx.oecd.org/public/rest/data/OECD.SDD.NAD,DSD_NASEC20@DF_T720R_A,/{key}",
}
IMF_QGFS_FLOW = "IMF.STA,QGFS,12.0.0"
# The Banco de Portugal's BPstat data service (no key; Terry's decisions 179 and 183, 2026-11-23): one dataset of a
# domain, a series chosen by ``series_ids``, from ``obs_since`` (an ISO day); its answer JSON-stat 2.0
# (``euro_data.parse_bpstat``). Portugal's daily yields (``euro_data.PORTUGAL``).
BPSTAT_DATA_URL = "https://bpstat.bportugal.pt/data/v1/domains/{domain}/datasets/{dataset}/"
# The Banque de France's Webstat (Terry's decisions 169, 179 and 183; his key, 2026-11-24): the export of its dataset
# of observations, one series chosen by ``series_key``, from a day (``time_period_start``); its answer a JSON list of
# rows (``euro_data.parse_webstat``). France's daily yields (``euro_data.FRANCE``). It answers nothing without a key,
# sent in each request's header alone and never written anywhere: read from the environment variable named here
# (``http.webstat_key``). Its terms: 10,000 requests a day, nothing more asked after a 429 (``http.RATE_LIMITED_HOSTS``).
WEBSTAT_EXPORT_URL = "https://webstat.banque-france.fr/api/explore/v2.1/catalog/datasets/observations/exports/json"
WEBSTAT_HOST = "webstat.banque-france.fr"
WEBSTAT_KEY_VARIABLE = "WEBSTAT_API_KEY"
# Banco de México's data service, the SIE (batch 14.3; Terry's token, 2026-12-24): up to 20 series by their ids, whole, or
# from one day to another, both ends needed; its answer JSON (``banxico_data.parse_sie``). Mexico's yields, rates,
# prices and interest (``mx_data``). It answers nothing without a token, each user's own, sent in each request's
# ``Bmx-Token`` header alone and never written anywhere: read from the environment variable named here
# (``http.banxico_token``). Its limits: 200 requests in five minutes, 10,000 a day. Its terms (read 2026-12-24,
# https://www.banxico.org.mx/footer-en/disclaimer-usage-policies-ban.html) let the public "use and reproduce the
# information", its source named with its address, so ``BANXICO_NAMED`` stands wherever its figures are written out.
BANXICO_SERIES_URL = "https://www.banxico.org.mx/SieAPIRest/service/v1/series/{ids}/datos"
BANXICO_HOST = "www.banxico.org.mx"
BANXICO_TOKEN_VARIABLE = "BOM_QUERY_TOKEN"
BANXICO_NAMED = f"Banco de México ({BANXICO_HOST})"
# The Banco de España's statistics (no key; batch 51.3, decision 202, under Terry's standing yes to sources whose terms
# allow programs, 2026-11-24): each table of its Boletín Estadístico as one CSV, whole, the day's figures added each
# business day (``euro_data.parse_bde``). Table ti_1_3, the secondary market's yields, holds Spain's daily yields
# (``euro_data.SPAIN``). Its legal notice allows any use that reproduces the figures faithfully and names the Bank.
BDE_TABLE_URL = "https://www.bde.es/webbe/es/estadisticas/compartido/datos/csv/{table}.csv"
# Japan (batch 14.3, decision 188; Terry's decision 183, 2026-11-23: two hosts the program had not asked, a few plain
# requests each, never varying headers). The Ministry of Finance's JGB yields at constant maturities, daily: the
# history to the last month's end and the current month to the day before, two CSV files (``jp_data.parse_mof_csv``).
MOF_HISTORY_URL = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv"
MOF_CURRENT_URL = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv"
# The Bank of Japan's statistics API (no key): ``getDataCode`` of one database's series, several codes a request, from
# a ``startDate`` (``YYYYMM``; ``YYYYQQ`` for a quarterly series, ``YYYY`` for an annual one, measured 2026-11-26); its
# answer CSV (``jp_data.parse_boj_csv``). Japan's call rate, flow of funds and balance of payments.
BOJ_DATA_URL = "https://www.stat-search.boj.or.jp/api/v1/getDataCode"
# Australia (batch 14.3, decisions 194 and 195; Terry, 2026-12-01: the Reserve Bank, the ABS and the AOFM allowed, a
# few plain requests each, never varying headers). The Reserve Bank's tables F1 and F2 as CSV, read whole: the
# daily cash rates from 2011 and bond yields from 2013 (``au_data.parse_rba_csv``); their old .xls history is baked
# once, by the bake alone (``RBA_HISTORY_URLS``, read with xlrd).
RBA_CSV_URLS = {
    "f1": "https://www.rba.gov.au/statistics/tables/csv/f1-data.csv",
    "f2": "https://www.rba.gov.au/statistics/tables/csv/f2-data.csv",
}
RBA_HISTORY_URLS = {
    "f1": "https://www.rba.gov.au/statistics/tables/xls-hist/f01dhist.xls",
    "f2": "https://www.rba.gov.au/statistics/tables/xls-hist/f02dhist.xls",
    "f2m": "https://www.rba.gov.au/statistics/tables/xls-hist/f02histhist.xls",
}
# The ABS's data API (no key): one dataflow's series by key, from a ``startPeriod`` (2024-Q3, 2024-10); its answer
# SDMX-CSV, asked by the Accept header the ABS documents (``ABS_API_SESSION``; ``au_data.parse_abs_csv``).
# Australia's GDP, population, balance of payments and consumer prices. Its robots.txt answers CloudFront's
# "Request blocked" page while its data answers: not a refusal of the data (measured 2026-12-01).
ABS_DATA_URL = "https://data.api.abs.gov.au/rest/data/{flow}/{key}"
# The ABS's site: the latest release of the financial accounts (5232.0: debt) and of the national accounts'
# income (5206.0: interest), each page linking its spreadsheets in the release's folder (``au_data.release_folder``).
ABS_SITE = "https://www.abs.gov.au"
ABS_RELEASE_PAGES = {
    "finance": ABS_SITE + "/statistics/economy/national-accounts/australian-national-accounts-finance-and-wealth/latest-release",
    "income": ABS_SITE + "/statistics/economy/national-accounts/australian-national-accounts-national-income-expenditure-and-product/latest-release",
}

# Statistics Denmark's data API (no key; Terry's decision 205, 2026-12-09; CC BY 4.0, the source named with the table's
# code): one table's cells by the codes of its variables, CSV (``dk_data``). Denmark's policy and overnight rates, its
# table DNRENTD.
STATBANK_DATA_URL = "https://api.statbank.dk/v1/data/{table}/CSV"

# Norway's two hosts first asked for it (batch 14.3, decision 215; allowed by Terry's decision 205, 2026-12-09), no key:
# the BIS's data API, a flow's series by its key, CSV (``bis_data``: Norway's, South Korea's, India's, China's and South
# Africa's, the central bank policy rates' daily series, and South Africa's of its long series of consumer prices); Statistics Norway's (PxWeb), a table's cells asked by a POST of its codes, JSON-stat (``no_data``:
# Norway's mortgage rates, its table 10748; CC BY 4.0, the source named with the table's code).
BIS_DATA_URL = "https://stats.bis.org/api/v1/data/{flow}/{key}/all"
# The same flow as one file for downloading, on the BIS's data portal (its page of them, https://data.bis.org/bulkdownload;
# robots.txt open): a zip of one CSV, a row a series of every country, its periods across. The bake's second route, asked
# only when the API fails, which answered 503 to every request from 2026-12-24 01:13 UTC (``bis_data.bis_bulk_download``).
BIS_BULK_URL = "https://data.bis.org/static/bulk/{flow}_csv_col.zip"
SSB_TABLE_URL = "https://data.ssb.no/api/v0/en/table/{table}"

# India's (batch 14.3, decision 264, its second stage; Terry, 2026-12-24): the Reserve Bank of India's pages and its
# documents. Asked by the bake alone (``rbi_data``), a few pages a run; no drawing asks either host anything.
RBI_PAGES_URL = "https://www.rbi.org.in/Scripts/"
RBI_DOCUMENTS_URL = "https://rbidocs.rbi.org.in/"

# The Government of Alberta's (56.10): its publications, whose pages list the files of its oil and gas prices, and the tables of its
# Economic Dashboard. Asked by the bake alone (``alberta_data``), once a month's figure is due; no drawing asks either host anything.
ALBERTA_PUBLICATIONS_URL = "https://open.alberta.ca/publications/"
ALBERTA_DASHBOARD_URL = "https://api.economicdata.alberta.ca/data?table={table}"

# China's (batch 14.3, decision 271; Terry, 2026-12-24): the Ministry of Finance's government bond yield curve, the days
# from one to another, a year at most, as the workbook its history page's own Download button gives
# (http://zwgls.mof.gov.cn/zt/gzsylqs/ is a frame around these pages, which the central depository, ChinaBond, runs for
# it). Asked by the bake alone (``mofcn_data``), once a run; no drawing asks it anything. ⚠ Nothing else on that host:
# ChinaBond's own curves there (``cbweb-mn``) may not be reproduced.
MOFCN_CURVE_URL = (
    "https://yield.chinabond.com.cn/cbweb-czb-web/czb/historyDown"
    "?startDate={first:%Y-%m-%d}&endDate={last:%Y-%m-%d}&gjqx=0&locale=en_US&nameType=1&qxmc=1"
)
# The ministry's own pages of debt (decision 272; Terry, 2026-12-24: "Yes, official debt"), by the bake alone too, six a run
# at most: the monthly releases of local government debt, the ten newest listed; and the budget department's front page,
# which links to each year's final accounts.
MOFCN_RELEASES_URL = "https://zwgls.mof.gov.cn/tjsj/"
MOFCN_BUDGET_URL = "http://yss.mof.gov.cn/"
# The World Bank's Quarterly Public Sector Debt database (its API's source 20), one series of a country, every period
# (``qpsd_data``: China's central government debt). By the bake alone: it takes half a minute to a minute to answer. CC BY 4.0.
QPSD_URL = "https://api.worldbank.org/v2/sources/20/country/{country}/series/{series}/time/all?format=json&per_page=400"
# The World Bank's yearly indicators, several nations' in one answer (25.1: the value of the companies on each nation's exchanges), under CC BY 4.0.
WORLD_BANK_INDICATOR_URL = "https://api.worldbank.org/v2/country/{countries}/indicator/{indicator}?format=json&per_page=2000"

# Brazil's two (batch 14.3), neither with a key, both under the Open Database License (ODbL): use and republication free,
# the source and the licence named, and a table made from them under it too. Its Treasury's file of the rates of every
# bond on offer to small investors, each day since 2004-12-31, newest first, 14.8 MB whole, which the daily job alone asks
# for (``tesouro_data``); and its central bank's series (SGS), one a request, between two days (``bcb_data``). Read 2026-12-25:
# https://www.tesourotransparente.gov.br/ckan/dataset/taxas-dos-titulos-ofertados-pelo-tesouro-direto and
# https://www.bcb.gov.br/acessoinformacao/politicaprivacidade, which lets the bank's figures be reproduced, the source named.
TESOURO_RATES_URL = (
    "https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-484a-4a59-8184-7676580c81e3/resource/"
    "796d2059-14e9-44e3-80c9-2d9e30b405c1/download/precotaxatesourodireto.csv"
)
BCB_SERIES_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados"
# The daily ones of the central bank's series read, by number, the others monthly: their addresses don't say (``http``).
BCB_DAILY_SERIES = frozenset({"432", "1178"})
# Each as the message log, a data file and a picture's properties name it (``br_data``, ``export``): the licence with it for what
# is published under it; the central bank's debt and GDP, which its open data don't list, by its leave to reproduce its site.
BR_TREASURY_NAMED = "Tesouro Nacional (Tesouro Transparente), Open Database License"
BR_BANK_NAMED_ALONE = "Banco Central do Brasil"
BR_BANK_NAMED = f"{BR_BANK_NAMED_ALONE}, Open Database License"
# Switzerland's (batch 14.3): the Swiss National Bank's data portal, a cube of figures by its name, and the feed of its rates,
# neither with a key; asked by the bake alone (``snb_data``, which says why), and its name wherever its figures are given (the
# message log, a data file, a picture's properties). Its terms, read 2026-12-26 (https://data.snb.ch/en/disclaimer_copyright):
# "may be saved, translated (with reference to the source), transmitted or used in other ways, for non-commercial purposes".
SNB_CUBE_URL = "https://data.snb.ch/api/cube/{cube}"
SNB_RATES_FEED_URL = "https://www.snb.ch/public/rss/en/interestRates"
SNB_NAMED = "Swiss National Bank"
# Sweden's (batch 14.3): the Riksbank's interest rates, a series by its number from one day to another, and SWESTR, its overnight
# rate, both JSON with no key; asked by the bake alone (``se_data``, which says why), and its name wherever its figures are given.
# Its terms, read 2026-12-26: the data "may be freely adapted and used", "you must always state that Sveriges Riksbank is the source".
RIKSBANK_RATES_URL = "https://api.riksbank.se/swea/v1/Observations/{code}/{first}/{last}"
RIKSBANK_SWESTR_URL = "https://api.riksbank.se/swestr/v1/all/{code}?fromDate={first}&toDate={last}"
RIKSBANK_NAMED = "Sveriges Riksbank"
# Iceland's (batch 14.3): Statistics Iceland's tables (PxWeb, no key), asked by the bake alone (``is_data``, which says why), and
# its name wherever its figures are given. Its terms, read 2026-12-26: CC BY 4.0, itself named as the author; figures worked out
# from its own are to be said to be so.
STATICE_TABLE_URL = "https://px.hagstofa.is/pxen/api/v1/en/Efnahagur/fjaropinber/{folder}/{table}.px"
STATICE_NAMED = "Statistics Iceland"
# Poland's, Czechia's, Hungary's and Romania's own offices (batch 14.3), none with a key, asked by the bake alone (``ce_data``, which
# says what each gives), and each one's name wherever its figures are given (the message log, a data file, a picture's properties,
# the help). Their terms, read 2026-12-27, let the figures be used if the office is named:
# https://static.nbp.pl/dokumenty/regulaminy/regulamin_nbppl_en.pdf (with the day they were obtained and what was changed),
# https://www.cnb.cz/en/privacy-statement-and-disclaimer/disclaimer-copyright/, https://www.akk.hu/hu/jogi-nyilatkozatok,
# https://www.mnb.hu/en/the-central-bank/practical-issues/disclaimer and https://www.bnr.ro/2281-termeni-si-conditii.
NBP_POLONIA_URL = "https://static.nbp.pl/dane/polonia/Stawka_POLONIA.xlsx"
CNB_CZEONIA_URL = "https://www.cnb.cz/en/financial-markets/money-market/czeonia-reference-interest-rate/yearly.txt?calendarYear={year}"
AKK_BENCHMARK_URL = "https://documents.akk.hu/history/{book}.xlsx"
MNB_HUFONIA_URL = "https://www.mnb.hu/letoltes/hufonia.xls"
MNB_MONTH_ENDS_URL = "https://statisztika.mnb.hu/timeseries/en0904_benchmark.xls"
BNR_TABLE_URL = "https://www.bnr.ro/idbfiles?cid={table}&dfrom={first}&dto=&period=all&format=CSV"
NBP_NAMED = "Narodowy Bank Polski (nbp.pl)"
CNB_NAMED = "Czech National Bank"
AKK_NAMED = "Government Debt Management Agency (ÁKK)"
MNB_NAMED = "Magyar Nemzeti Bank"
BNR_NAMED = "National Bank of Romania"
# Romania's yields are named as both the bank's, which organises their fixing, and LSEG's, which works it out (Terry, 2026-12-27).
BNR_YIELDS_NAMED = f"{BNR_NAMED} and LSEG"
# Gold and silver (54.13, 10.0; ``metals``, which says what each is read for), four hosts first asked for them, none
# with a key: Frankfurter's daily rates, a blend of central banks'; gold-api.com, a price of the moment; Poland's central
# bank, its gold price (zlotys a gram) and its dollar rate, for a span "2026-10-20/2026-12-23" of 93 days at most; the
# World Bank's page of commodity markets, which names its workbook of monthly prices; and the U.S. Geological Survey's
# Data Series 140, silver, a workbook that no longer changes.
FRANKFURTER_URL = "https://api.frankfurter.dev/v2/rates"
GOLD_API_URL = "https://api.gold-api.com/price/{metal}"
NBP_GOLD_URL = "https://api.nbp.pl/api/cenyzlota/{span}/"
NBP_DOLLAR_URL = "https://api.nbp.pl/api/exchangerates/rates/a/usd/{span}/"
# Silver's, platinum's and palladium's second source (56.2 (c)): Russia's central bank, a metal's price (rubles a gram) and its dollar rate, any span.
BANK_OF_RUSSIA_METALS_URL = "https://www.cbr.ru/scripts/xml_metall.asp"
BANK_OF_RUSSIA_DOLLAR_URL = "https://www.cbr.ru/scripts/XML_dynamic.asp"
WORLD_BANK_COMMODITY_PAGE = "https://www.worldbank.org/en/research/commodity-markets"
USGS_SILVER_URL = (
    "https://d9-wret.s3.us-west-2.amazonaws.com/assets/palladium/production/s3fs-public/media/files/ds140-silver-2021.xlsx"
)

# Each source's name in the message log, by the host its requests go to: a
# source that fails gets one warning per drawing, which names it once (batch
# 19.4, Terry's decision 53, 2026-10-22; ``http.drawing_downloads``). Each
# label its series and downloads are named by begins with it ("FRED DGS10",
# "Statistics Canada table 36100467"), and is listed without it there.
SOURCE_NAMES = {
    "fred.stlouisfed.org": "FRED",
    "www.bankofcanada.ca": "Bank of Canada",
    "www150.statcan.gc.ca": "Statistics Canada",
    "www.bankofengland.co.uk": "Bank of England",
    "www.ons.gov.uk": "ONS",
    "data-api.ecb.europa.eu": "ECB",
    "api.db.nomics.world": "DBnomics",
    "ec.europa.eu": "Eurostat",
    "api.statistiken.bundesbank.de": "Bundesbank",
    "www.bundesbank.de": "Bundesbank",
    "home.treasury.gov": "U.S. Treasury",
    "api.fiscaldata.treasury.gov": "U.S. Treasury",
    "quote.cnbc.com": "CNBC",
    "www2.census.gov": "Census Bureau",
    "api.imf.org": "IMF",
    "sdmx.oecd.org": "OECD",
    "bpstat.bportugal.pt": "Banco de Portugal",
    WEBSTAT_HOST: "Banque de France",
    "www.bde.es": "Banco de España",
    "www.mof.go.jp": "Ministry of Finance",
    "www.stat-search.boj.or.jp": "Bank of Japan",
    "www.rba.gov.au": "Reserve Bank of Australia",
    "data.api.abs.gov.au": "ABS",
    "www.abs.gov.au": "ABS",
    "api.statbank.dk": "Statistics Denmark",
    "stats.bis.org": "BIS",
    "data.bis.org": "BIS",
    "data.ssb.no": "Statistics Norway",
    "www.rbi.org.in": "Reserve Bank of India",
    "rbidocs.rbi.org.in": "Reserve Bank of India",
    "yield.chinabond.com.cn": "China's Ministry of Finance",
    "zwgls.mof.gov.cn": "China's Ministry of Finance",
    "yss.mof.gov.cn": "China's Ministry of Finance",
    "api.worldbank.org": "World Bank",
    BANXICO_HOST: "Banco de México",
    "www.tesourotransparente.gov.br": "Brazil's Treasury",
    "api.bcb.gov.br": "Central Bank of Brazil",
    "data.snb.ch": SNB_NAMED,
    "www.snb.ch": SNB_NAMED,
    "api.riksbank.se": "Riksbank",
    "px.hagstofa.is": STATICE_NAMED,
    "static.nbp.pl": NBP_NAMED,
    "www.cnb.cz": CNB_NAMED,
    "documents.akk.hu": AKK_NAMED,
    "www.mnb.hu": MNB_NAMED,
    "statisztika.mnb.hu": MNB_NAMED,
    "www.bnr.ro": BNR_NAMED,
    "api.frankfurter.dev": "Frankfurter",
    "api.gold-api.com": "gold-api.com",
    "www.cbr.ru": "Bank of Russia",
    "api.nbp.pl": "Poland's central bank",
    "www.worldbank.org": "World Bank",
    "thedocs.worldbank.org": "World Bank",
    "d9-wret.s3.us-west-2.amazonaws.com": "U.S. Geological Survey",
    "open.alberta.ca": "Government of Alberta",
    "api.economicdata.alberta.ca": "Government of Alberta",
    "www.federalreserve.gov": "Federal Reserve",
    GITHUB_RAW_HOST: "GitHub",
}

_BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-CA,en;q=0.9",
}
# Single session for the Canadian providers (Bank of Canada, Statistics Canada)
# so TCP connections are reused across the several downloads per run. FRED is
# deliberately *not* routed through this session: see ``http.fetch_fred_csv``.
CANADIAN_SESSION = requests.Session()
CANADIAN_SESSION.headers.update(_BROWSER_HEADERS)
# The sources of the latest values (--cur, ``ratesplot.latest``): U.S. Treasury
# and the quote feed. A session of their own, so a problem there cannot
# disturb the Canadian downloads.
LATEST_SESSION = requests.Session()
LATEST_SESSION.headers.update(_BROWSER_HEADERS)
# The UK's sources (Bank of England, ONS): a session of their own, as the
# latest values have, with a browser's headers, which both require.
UK_SESSION = requests.Session()
UK_SESSION.headers.update(_BROWSER_HEADERS | {"Accept-Language": "en-GB,en;q=0.9"})
# Germany's sources (Deutsche Bundesbank, the ECB, Eurostat; batch 4): a
# session of their own, with a browser's headers, as they were measured with
# from Terry's laptop (2026-10-06).
DE_SESSION = requests.Session()
DE_SESSION.headers.update(_BROWSER_HEADERS | {"Accept-Language": "en-GB,en;q=0.9,de;q=0.8"})
# The Banco de Portugal's BPstat (9.13): a session of its own with python-requests' own headers, the request it was
# measured with (2026-11-23). No browser's headers were tried: its robots.txt sent curl a refusal page, and no header
# was varied to get past it.
BPSTAT_SESSION = requests.Session()
# The Banque de France's Webstat (9.14): a session of its own with python-requests' own headers, as it was measured
# (2026-11-24); its key goes in each request's header, never in the session's (``http.webstat_get``).
WEBSTAT_SESSION = requests.Session()
# The Banco de España (batch 51.3): a session of its own with python-requests' own headers, as it was measured
# (2026-12-02); never varied.
BDE_SESSION = requests.Session()
# Japan's sources (batch 14.3, decision 188): the Ministry of Finance and the Bank of Japan, two hosts first asked for
# it, and the IMF for its consumer prices (South Korea's, India's and China's figures too, ``imf_data``): a session of their own with
# python-requests' own headers, the requests the probe of 2026-11-26 was made with; never varied.
JP_SESSION = requests.Session()
# The Reserve Bank of India's pages, for the bake (``rbi_data``): python-requests' own headers, never varied.
RBI_SESSION = requests.Session()
# China's Ministry of Finance's, for the bake too (``mofcn_data``): the same.
MOFCN_SESSION = requests.Session()
# The World Bank's data API, for the bake alone (``qpsd_data``): the same.
QPSD_SESSION = requests.Session()
# The Government of Alberta's files, for the bake alone (``alberta_data``): the same.
ALBERTA_SESSION = requests.Session()
# Banco de México's data service (``banxico_data``): the same; its token goes in each request's header, never in the
# session's (``http.banxico_get``).
BANXICO_SESSION = requests.Session()
# Brazil's Treasury and central bank (``tesouro_data``, ``bcb_data``): the same, with no key.
BR_SESSION = requests.Session()
# The Swiss National Bank's portal and feed, for the bake alone (``snb_data``): the same.
SNB_SESSION = requests.Session()
# The Riksbank's two services, for the bake alone (``se_data``): the same.
RIKSBANK_SESSION = requests.Session()
# Statistics Iceland's tables, for the bake alone (``is_data``): the same.
STATICE_SESSION = requests.Session()
# Poland's, Czechia's, Hungary's and Romania's own offices, for the bake alone (``ce_data``): the same.
CE_SESSION = requests.Session()
# Australia's sources (batch 14.3, decision 194): the Reserve Bank and the ABS's site, with python-requests' own
# headers, as the probe of 2026-12-01 asked them; the ABS's data API with the one header it documents for its CSV
# answer, as the probe asked it. Never varied.
AU_SESSION = requests.Session()
# The daily bake read from GitHub (9.48), with python-requests' own headers.
GITHUB_SESSION = requests.Session()
ABS_API_SESSION = requests.Session()
ABS_API_SESSION.headers.update({"Accept": "application/vnd.sdmx.data+csv"})
# Statistics Denmark (batch 14.3, decision 212): a session of its own with python-requests' own headers, as it was
# measured (2026-12-10); never varied.
DK_SESSION = requests.Session()
# Norway's (batch 14.3, decision 215): the BIS and Statistics Norway, a session of their own with python-requests' own
# headers, as they were measured (2026-12-15); never varied.
NO_SESSION = requests.Session()
# Gold and silver's (54.13): a session of their own with python-requests' own headers, as they were measured
# (2026-12-23); never varied. Their prices of the moment go through LATEST_SESSION, as the yields' quotes do.
METALS_SESSION = requests.Session()
# The OECD's data service (batch 58.1: government revenue by level), asked by the bake alone, with python-requests' own headers,
# as it was measured (2026-12-28); never varied.
OECD_SESSION = requests.Session()
# The U.S. Securities and Exchange Commission's filings (the companies' values, 14.0), for the bake alone. It refuses a client that
# doesn't name itself ("Undeclared Automated Tool", 403), and asks for a contact address: a generic name and none, Terry's ruling of 2026-12-29.
SEC_SESSION = requests.Session()
SEC_SESSION.headers.update({"User-Agent": "generic-statistics-survey/1.0", "Accept-Encoding": "gzip, deflate"})
# The Federal Reserve Board's site (batch 32.7, decision 213): its monetary press releases' feed, a decision's
# statement and its implementation note, with python-requests' own headers, as they were measured (2026-12-15);
# never varied.
FED_SESSION = requests.Session()
# The quote feed is an extra: one quick try (asked once more only as every
# request is, RETRY_WAIT_SECONDS), then the chart is drawn without it (with a
# warning).
LATEST_QUOTE_TIMEOUT_SECONDS = 20

# ---------------------------------------------------------------------------
# Data sources and units
# ---------------------------------------------------------------------------

# The Bank of Canada Valet API is only needed from the point where the
# transcribed historical yield table (which ends 2000-12) stops. A one-month
# overlap is kept so forward-filling across the join sees the last live values.
BOC_START_DATE = "2000-12-01"
CANADIAN_YIELD_HIST_END = pd.Timestamp("2000-12-31")

# Live StatCan tables, and the vector the program reads of each
# (cdn_data.STATCAN_SERIES_READ; the GFS table's 22 are cdn_data.GFS_VECTORS).
# Measured 2026-10-22. Their history is baked (batch 19.2): a drawing asks
# Statistics Canada's WDS for the last 24 months only.
STATCAN_CDN_DEBT_TABLE = "36100467"       # general government gross debt, quarterly
STATCAN_CDN_GDP_TABLE = "36100104"        # GDP at market prices, SAAR, quarterly
STATCAN_CDN_INTEREST_TABLE = "10100015"   # consolidated government interest, quarterly
STATCAN_CDN_DEBT_VECTOR = "v111463452"    # "Debt"; also the WDS fallback's vector
# Its debt securities as they are in it, and at market value (batch 54.55): one for the other in the debt is the debt at market value.
STATCAN_CDN_SECURITIES_VECTOR = "v111463458"
STATCAN_CDN_SECURITIES_MARKET_VECTOR = "v111463459"
STATCAN_CDN_GDP_VECTOR = "v62305783"      # current prices, SAAR, GDP at market prices
# The CMHC conventional 5-year mortgage lending rate, monthly from 1951
# (rates.cdn_mortgage_history), which carries Canada's posted 5-year rate back.
CDN_MORTGAGE_HISTORY_TABLE = "34100145"
CDN_MORTGAGE_HISTORY_VECTOR = "v733833"
# The consumer price index, all items, Canada, monthly from 1914, 2002 = 100,
# not seasonally adjusted (batch 13.1, --inflation; measured 2026-11-03: 1,353
# months to 2026-09, none without a value). The Bank of Canada's copy begins
# only in 1995.
STATCAN_CDN_CPI_TABLE = "18100004"
STATCAN_CDN_CPI_VECTOR = "v41690973"
# The same index seasonally adjusted, monthly from 1992, 2002 = 100 (batch
# 13.4, the price index on the right axis; measured 2026-11-03: 417 months to
# 2026-09, none without a value; each year's mean within 0.05 % of the
# unadjusted index's). Its seasonal factors are revised each year; a revision
# older than a recent part's 24 months reaches the bake by the daily job.
STATCAN_CDN_CPI_SA_TABLE = "18100006"
STATCAN_CDN_CPI_SA_VECTOR = "v41690914"
# Canada's balance of payments (batch 23, --payments; ``ratesplot.payments``),
# quarterly, seasonally adjusted, millions of dollars a quarter (not at annual
# rates). 36-10-0018, the international accounts under BPM6, from 1981-Q1;
# before 1981 the archived table under BPM5 (ARCHIVED_CDN_PAYMENTS_TABLE
# below). Measured 2026-11-11: both tables label the vectors alike
# ("Receipts, seasonally adjusted" or "Payments, seasonally adjusted"; "Total
# current account" or "Goods and services"), one row per quarter, every
# quarter with a value.
STATCAN_CDN_PAYMENTS_TABLE = "36100018"
# Each pair's (receipts, payments) vectors, by ``PAYMENTS_ITEMS``.
STATCAN_CDN_PAYMENTS_VECTORS = {"current": ("v61915244", "v61915273"), "trade": ("v61915245", "v61915274")}
# Canada's trade each month (batch 43.3c, ``payments._with_cdn_monthly_quarters``),
# seasonally adjusted, millions of dollars a month, all countries: goods on a
# balance of payments basis (12-10-0011, from 1997) and total services
# (12-10-0144, from 2007), each (exports, imports). Released about five weeks
# after each month, so a quarter's three months about three weeks before the
# balance of payments carries it. Measured 2026-11-24: goods' and services'
# three months together equal "Goods and services" (v61915245, v61915274)
# within a million in 69 and 67 of the 78 quarters from 2007, at most 0.6 %
# apart (the latest quarters, which the monthly release has revised since);
# both end 2026-09 (released 2026-11-04), the quarterly 2026 Q2. Only the
# whole quarters after the quarterly vectors' last are taken, read from the
# WDS from the month after it: not baked, never the tables' ZIPs.
STATCAN_CDN_MONTHLY_TRADE_VECTORS = (("v87008955", "v1105277795"), ("v87008839", "v1105277805"))

# Archived (terminated) StatCan tables. They no longer change, so the bake
# (``tools/bake_archives.py``) downloads them once and writes the required rows
# into ``ratesplot/cdn_archive_data.py``. URLs are kept for auditability.
ARCHIVED_CDN_INTEREST_TABLE = "36100245"
ARCHIVED_CDN_FEDERAL_DEBT_TABLE = "36100533"
ARCHIVED_CDN_PROV_LOCAL_DEBT_TABLE = "36100534"
ARCHIVED_CDN_INTEREST_URL = STATCAN_TABLE_URL.format(table_id=ARCHIVED_CDN_INTEREST_TABLE)
ARCHIVED_CDN_FEDERAL_DEBT_URL = STATCAN_TABLE_URL.format(table_id=ARCHIVED_CDN_FEDERAL_DEBT_TABLE)
ARCHIVED_CDN_PROV_LOCAL_DEBT_URL = STATCAN_TABLE_URL.format(table_id=ARCHIVED_CDN_PROV_LOCAL_DEBT_TABLE)
# The same balance sheet split by level (provincial + local = 36100534 exactly),
# for the debt components (--debt:p, --debt:m).
ARCHIVED_CDN_PROVINCIAL_DEBT_TABLE = "36100535"
ARCHIVED_CDN_LOCAL_DEBT_TABLE = "36100536"
# The balance of payments under BPM5 (batch 23), 1946-Q1 to 2012-Q2, archived,
# no longer updated: read only before 1981, where 36-10-0018 takes over. The
# (receipts, payments) vectors of each pair, by ``PAYMENTS_ITEMS``, labelled
# as 36-10-0018's are. Baked whole into ``cdn_archive_data`` and never asked
# for again (Terry, 2026-11-11; it had been baked among the live tables).
ARCHIVED_CDN_PAYMENTS_TABLE = "36100047"
ARCHIVED_CDN_PAYMENTS_URL = STATCAN_TABLE_URL.format(table_id=ARCHIVED_CDN_PAYMENTS_TABLE)
ARCHIVED_CDN_PAYMENTS_VECTORS = {"current": ("v114364", "v114397"), "trade": ("v114365", "v114398")}

# Older history, also baked (see ``ratesplot.bake``).
# National accounts on the 1968 SNA basis, the source of GDP and government
# interest before 1961: annual from 1926, quarterly (SAAR) from 1947 for GDP
# and from 1950 for interest (the quarterly table is blank before that).
HISTORICAL_CDN_GDP_ANNUAL_TABLE = "36100150"
HISTORICAL_CDN_GDP_QUARTERLY_TABLE = "36100137"
HISTORICAL_CDN_INTEREST_ANNUAL_TABLE = "36100177"
HISTORICAL_CDN_INTEREST_QUARTERLY_TABLE = "36100142"
# Historical Statistics of Canada (StatCan 11-516-X), section H: federal debt
# from 1867, provincial and local debt from 1933 (1933, 1937, 1939, 1941,
# 1943, then yearly from 1945). Plain CSV files, not StatCan tables, in a
# folder per section ("sectionh"), named by the section's letter and the
# first and last series they hold.
HSC_URL = "https://www150.statcan.gc.ca/n1/pub/11-516-x/section{section}/{series}-eng.csv"
HSC_FEDERAL_DEBT_SERIES = "H35_51"
HSC_PROVINCIAL_DEBT_SERIES = "H382_397"
HSC_LOCAL_DEBT_SERIES = "H398_403"
# Section J: foreign exchange rates 1913-1977, Canadian dollars per unit of
# each currency (batch 18.4). ``fx`` reads J562, the U.S. dollar's annual
# average, for 1913 to 1962 (see there).
HSC_EXCHANGE_RATE_SERIES = "J560_567"
HSC_CAD_PER_USD = "J562"
# Bank of Canada financial market statistics (monthly, last Wednesday). Its
# average yields for the 1-3 and 3-5 year bands stand in for the 2- and 5-year
# benchmarks before those begin (1982-06 and 1980-11), as the 5-10 year and
# over-10 year bands already do for the 10- and 30-year history.
BOC_FINANCIAL_MARKET_TABLE = "10100122"
# Population: annual estimates from 1867 (baked), quarterly from 1946 (live).
HISTORICAL_CDN_POPULATION_TABLE = "17100063"
STATCAN_CDN_POPULATION_TABLE = "17100009"
STATCAN_CDN_POPULATION_VECTOR = "v1"

# Archive splice tuning: the median live/archived ratio is estimated over their
# overlap up to this year, and the last ``ARCHIVE_SPLICE_YEARS`` of the archive
# are ramped geometrically toward that ratio.
ARCHIVE_CALIBRATION_END_YEAR = 1994
ARCHIVE_SPLICE_YEARS = 5
ARCHIVE_BEGIN_MARKER = "# BEGIN AUTO-GENERATED CANADIAN ARCHIVE DATA"
ARCHIVE_END_MARKER = "# END AUTO-GENERATED CANADIAN ARCHIVE DATA"

# U.S. state and local government debt apart (Census Bureau), baked into
# ``ratesplot/us_archive_data.py``: the historical database of national totals
# (fiscal years 1902-2008, an Access file, no longer updated, read from its
# extract ``tools/us_fixtures/census_hist_fin_debt.csv``; plan item 23.3), then
# each later year's estimates by state and type of government (fixed-width
# text; 2009-2010 on the old site, later years inside each year's "Individual
# Unit File" ZIP). The daily job bakes a new year when the Census lists one.
CENSUS_HIST_FIN_URL = "https://www2.census.gov/programs-surveys/gov-finances/datasets/historical/hist_fin.zip"
CENSUS_OLD_ESTIMATES_URL = "https://www2.census.gov/govs/estimate/"
CENSUS_TABLES_URL = "https://www2.census.gov/programs-surveys/gov-finances/tables/"
US_ARCHIVE_BEGIN_MARKER = "# BEGIN AUTO-GENERATED U.S. ARCHIVE DATA"
US_ARCHIVE_END_MARKER = "# END AUTO-GENERATED U.S. ARCHIVE DATA"

# The UK (batch 3, 2026-10-06): the Bank of England's statistical database
# (IADB: Bank Rate, quoted mortgage rates), its curves of gilt yields (50.6,
# ``uk_curves``) and the Office for
# National Statistics (debt, interest, GDP, population), both read live; the
# Bank's "A millennium of macroeconomic data" (no longer updated) baked into
# ``ratesplot/uk_archive_data.py``. Spans measured from Terry's laptop
# 2026-10-06 (tools/uk_fixtures/README.md).
BOE_IADB_URL = "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp"
# The database answers a request from this date; from 1950 or 1960 it
# redirects to its error page 905 instead (measured 2026-10-06). No series
# read from it begins before 1975.
BOE_IADB_FROM = "01/Jan/1975"
# The Bank's yield-curve files (batch 13.3, the real spot curve), on its
# Yield curves page, not in the database. Measured 2026-11-04: the archive
# (25 MB, a workbook per span, 1985 on) holds the months finished; the
# current month's days are only in the other (191 KB).
BOE_REAL_CURVE_ARCHIVE_URL = "https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/glcrealddata.zip"
# Its nominal curve's (39 MB, from 1979) and its overnight index swaps' (12 MB, from 2009), measured 2027-01-01 (50.4).
BOE_NOMINAL_CURVE_ARCHIVE_URL = "https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/glcnominalddata.zip"
BOE_SWAP_CURVE_ARCHIVE_URL = "https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/oisddata.zip"
BOE_LATEST_CURVES_URL = "https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/latest-yield-curve-data.zip"
ONS_TIMESERIES_URL = "https://www.ons.gov.uk{path}/data"
UK_MILLENNIUM_URL = (
    "https://www.bankofengland.co.uk/-/media/boe/files/statistics/research-datasets/"
    "a-millennium-of-macroeconomic-data-for-the-uk.xlsx"
)
UK_ARCHIVE_BEGIN_MARKER = "# BEGIN AUTO-GENERATED UK ARCHIVE DATA"
UK_ARCHIVE_END_MARKER = "# END AUTO-GENERATED UK ARCHIVE DATA"

# Germany (batch 4, 2026-10-07): the Deutsche Bundesbank's time-series
# database (yields), the ECB Data Portal (key interest rates, bank lending
# rates, annual debt) and Eurostat (quarterly debt, interest, GDP,
# population), all read live; the Bundesbank's yield on public debt
# securities before 1972 (a frozen series) baked into
# ``ratesplot/de_archive_data.py``. Spans measured from Terry's laptop
# 2026-10-06 (tools/de_fixtures/README.md).
BUNDESBANK_SERIES_URL = "https://api.statistiken.bundesbank.de/rest/download/{flow}/{key}"
# The same database's SDMX web service: asked with format=csv&lang=en, the
# same CSV as the download above (the same text, for a whole series), but it
# reads startPeriod, which the download ignores (measured 2026-10-22). Batch
# 19.2 asks it for a series' recent part (``de_data.bundesbank_download``).
BUNDESBANK_DATA_URL = "https://api.statistiken.bundesbank.de/rest/data/{flow}/{key}"
# The Bundesbank's old download, where the series of its former database
# (BBK01) that were never moved to the new one are kept, frozen at 2020-04.
BUNDESBANK_OLD_SERIES_URL = "https://www.bundesbank.de/statistic-rmi/StatisticDownload"
# The Federal Statistical Office's long series of consumer prices from 1948,
# its last edition (December 2022), read by the German bake alone (batch 16).
# Its robots.txt asks for 30 s between requests, which the bake waits
# (``bake._destatis_content``).
DESTATIS_CPI_LONG_SERIES_URL = (
    "https://www.destatis.de/DE/Themen/Wirtschaft/Preise/Verbraucherpreisindex/Publikationen/"
    "Downloads-Verbraucherpreise/verbraucherpreisindex-lange-reihen-xlsx-5611103.xlsx?__blob=publicationFile"
)
# West Germany's GDP (batch 16), read by the German bake alone: the "Statistischer
# Bericht" on the national accounts (50 MB), table 81000-117, the years from 1950;
# and Fachserie 18 Reihe S.27, the quarters of 1970 to 1991 after the revision of 2005.
DESTATIS_NATIONAL_ACCOUNTS_URL = (
    "https://www.destatis.de/DE/Themen/Wirtschaft/Volkswirtschaftliche-Gesamtrechnungen-Inlandsprodukt/Publikationen/"
    "Downloads-Inlandsprodukt/statistischer-bericht-2180120.xlsx?__blob=publicationFile"
)
DESTATIS_REVISED_QUARTERS_URL = (
    "https://www.destatis.de/DE/Themen/Wirtschaft/Volkswirtschaftliche-Gesamtrechnungen-Inlandsprodukt/Publikationen/"
    "Downloads-Inlandsprodukt/inlandsprodukt-revidiert-vierteljahr-2189027919005.xlsx?__blob=publicationFile"
)
# Germany's public debt by level (batch 16), read by the German bake alone: Fachserie 14
# Reihe 5, 2021, sheet 1.1.1, West Germany's from 1950, all of Germany's from 1991.
DESTATIS_PUBLIC_DEBT_URL = (
    "https://www.destatis.de/DE/Themen/Staat/Oeffentliche-Finanzen/Schulden-Finanzvermoegen/Publikationen/"
    "Downloads-Schulden/schulden-oeffentlicher-haushalte-2140500217005.xlsx?__blob=publicationFile"
)
# Germany's interest paid, in total and by level (batch 16, 16.6), read by the German bake
# alone: Fachserie 18 Reihe S.29, West Germany's years of 1970 to 1991 after the revision of
# 2005; and Fachserie 18 Reihe 1.4, its 2025 edition (published 2026-09-03), all of
# Germany's from 1991. Each workbook's sheets 3.4.3.2, 3.4.3.4, 3.4.3.5 and 3.4.3.6.
DESTATIS_REVISED_YEARS_URL = (
    "https://www.destatis.de/DE/Themen/Wirtschaft/Volkswirtschaftliche-Gesamtrechnungen-Inlandsprodukt/Publikationen/"
    "Downloads-Inlandsprodukt/inlandsprodukt-revidiert-jahr-2189029919005.xlsx?__blob=publicationFile"
)
DESTATIS_DETAILED_YEARS_URL = (
    "https://www.destatis.de/DE/Themen/Wirtschaft/Volkswirtschaftliche-Gesamtrechnungen-Inlandsprodukt/Publikationen/"
    "Downloads-Inlandsprodukt/inlandsprodukt-endgueltig-xlsx-2180140.xlsx?__blob=publicationFile"
)
# The Bundesbank's "Lange Zeitreihen" of 2020-09-01, a PDF with data to 2019,
# read by the German bake alone, for West Germany's population before Eurostat's
# begins (batch 16).
BUNDESBANK_LONG_SERIES_PDF_URL = (
    "https://www.bundesbank.de/resource/blob/846346/6bfc076ef91cdb9d0600f257da83ca28/mL/2020-10-02-12-56-47-lange-zeitreihen-data.pdf"
)
ECB_SERIES_URL = "https://data-api.ecb.europa.eu/service/data/{flow}/{key}"
# How long a drawing waits for the ECB (54.33): it answers in 4 s on a good day, but in a slow spell (each day but one
# from 2026-12-17 to 12-22) in 25 to 55 s or not in 90, whatever is asked; its bake, a day old at most, is there to draw.
ECB_TIMEOUT_SECONDS = 30
# A month's mortgage rates are not published before this many days after its end (54.33): 31 at the least by the ECB's
# calendar (euro area bank interest rate statistics, the reference months 2026-02 to 2027-02).
ECB_MORTGAGE_RATES_DAYS = 28
# The daily job's patience with the ECB (54.33): each of its requests waited for a short while and, not answered, made again
# later, for this long in all, first and in the second pass. Of 67 requests sampled on 2026-12-22, 45 % were answered in 45 s
# and 60 % in 180, so trying again after 45 s has an answer in 72 s on average, after 180 s in 112 (a request made again was
# answered in 2 to 5 s where the one before had hung 180). The job has 30 minutes for everything, and takes 6 without the ECB.
ECB_HOST = "data-api.ecb.europa.eu"
ECB_BAKE_TIMEOUT_SECONDS = 45
ECB_BAKE_PAUSE_SECONDS = 10
ECB_BAKE_PASS_SECONDS = 420
ECB_BAKE_SECOND_PASS_SECONDS = 240
# DBnomics's copy of the ECB's data (``ecb_stand_ins``): its data under the Open Database License, each source's own
# terms with it (docs.db.nomics.world/legal-terms, read 2026-12-22).
DBNOMICS_SERIES_URL = "https://api.db.nomics.world/v22/series"
EUROSTAT_DATASET_URL = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{dataset}"
DE_ARCHIVE_BEGIN_MARKER = "# BEGIN AUTO-GENERATED GERMAN ARCHIVE DATA"
DE_ARCHIVE_END_MARKER = "# END AUTO-GENERATED GERMAN ARCHIVE DATA"

# The latest values (--cur), newer than the regular series (see ratesplot.latest).
# U.S. Treasury's daily par yield curve: the source of FRED's DGS series,
# posted the same afternoon, where FRED follows a business day or more later.
TREASURY_YIELD_CURVE_URL = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{year}/all"
)
# U.S. Treasury's "Debt to the Penny": total public debt outstanding each
# business day, one day behind; FRED's quarterly GFDEBTN is its quarter-end value.
TREASURY_DEBT_TO_PENNY_URL = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/debt_to_penny"
# CNBC's quote feed (the one cnbc.com's own pages read): intraday government
# bond yields for both countries, a few minutes old. Unofficial, so it may
# change without notice; the chart is then drawn without it, with a warning.
CNBC_QUOTE_URL = "https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol"
# Quotes are timed in New York / Toronto time (both markets' hours), and so
# dated by Toronto's day, as the chart's end is; each chart's subtitle gives
# their time in its own market's zone (Nation.market_timezone, batch 10.3).
MARKET_TIMEZONE = "America/Toronto"
# Chart column -> CNBC symbol, per country (``plotting.Country.key``): the
# yields intraday quotes extend (--cur, ratesplot.latest). Only the columns a
# chart draws are asked for (--yields:LIST); the U.S. terms outside the
# default five are CNBC's symbols of the same pattern, not yet seen answering
# from here (the cloud copy has no route to the feed), but for US3Y, seen
# answering from Buddug 2026-11-03 (batch 13.6: "U.S. 3 Year Treasury").
# Moved here from ``latest`` in batch 11.3: the automatic refresh's rule
# reads it too (``PlotConfig.quoted_columns``).
QUOTE_SYMBOLS = {
    "us": {
        "1-Month": "US1M", "3-Month": "US3M", "6-Month": "US6M", "1-Year": "US1Y", "2-Year": "US2Y",
        "3-Year": "US3Y", "5-Year": "US5Y", "7-Year": "US7Y", "10-Year": "US10Y", "20-Year": "US20Y", "30-Year": "US30Y",
    },
    # Canada's (batch 9.3: CA1M, CA6M, CA1Y and CA3Y seen answering
    # 2026-10-20; CA7Y answers empty, so the 7-year ends on its last official day).
    "cdn": {
        "1-Month": "CA1M", "3-Month": "CA3M", "6-Month": "CA6M", "1-Year": "CA1Y", "2-Year": "CA2Y",
        "3-Year": "CA3Y", "5-Year": "CA5Y", "10-Year": "CA10Y", "30-Year": "CA30Y",
    },
    # The UK's bond terms (batch 3; seen answering from the laptop 2026-10-06,
    # tools/uk_fixtures; the 1-, 2-, 3-, 7- and 30-year from Buddug 2027-01-01,
    # 50.4). Not GB1M-GB or GB3M-GB: those are gilt repo rates, not yields.
    "uk": {
        "1-Year": "GB1Y-GB", "2-Year": "GB2Y-GB", "3-Year": "GB3Y-GB", "5-Year": "GB5Y-GB", "7-Year": "GB7Y-GB",
        "10-Year": "GB10Y-GB", "20-Year": "GB20Y-GB", "30-Year": "GB30Y-GB",
    },
    # Germany's terms (batch 4; all seen answering from the laptop
    # 2026-10-06, tools/de_fixtures; the 3-year, DE3Y-DE, from Buddug
    # 2026-11-27, batch 50.2). CNBC does not know DE3M-DE. Quotes of
    # Bunds, against the Bundesbank's fitted zero-coupon curve: used as they
    # are, as the UK's are (a few basis points apart on the day measured).
    "de": {
        "1-Year": "DE1Y-DE", "2-Year": "DE2Y-DE", "3-Year": "DE3Y-DE", "5-Year": "DE5Y-DE", "7-Year": "DE7Y-DE",
        "10-Year": "DE10Y-DE", "20-Year": "DE20Y-DE", "30-Year": "DE30Y-DE",
    },
}
# Gold and silver (54.13 and 54.14, 10.0), platinum and palladium (56.2 (c), 11.6): their codes in ISO 4217, a troy ounce the
# unit, their names, and CNBC's symbols for the price of the moment (seen answering from Buddug 2026-12-23 and 28).
METAL_CODES = ("XAU", "XAG", "XPT", "XPD")
METAL_NAMES = {"XAU": "Gold", "XAG": "Silver", "XPT": "Platinum", "XPD": "Palladium"}
METAL_QUOTE_SYMBOLS = {metal: f"{metal}=" for metal in METAL_CODES}
# Every commodity with a chart of its price (56.2, 11.3), in the order of the boxes and tabs (56.6): the metals, copper the World
# Bank's and the other base metals by the month; the energy prices, the EIA's by the day, Alberta's oil and gas
# by the month (56.10) and the World Bank's gas in Europe and Japan and coal; the World Bank's grains, soybeans, coffee, cocoa, sugar, cotton and beef (``commodities``); each by a code of the program's own, none a currency's in
# ISO 4217, now or ever (BRE was Brazil's, so Brent is BRT; COP is Colombia's and MZE was Mozambique's, so copper is CPR and
# maize MAZ; NIC was Nicaragua's and BEF Belgium's, so nickel is NKL and beef BEE). Its name on its box, its tab and its lines, and in full in its chart's title.
COMMODITY_NAMES = {
    **METAL_NAMES, "CPR": "Copper", "ALU": "Aluminium", "NKL": "Nickel", "ZNC": "Zinc", "LED": "Lead", "TIN": "Tin", "IRO": "Iron ore",
    "WTI": "WTI crude oil", "BRT": "Brent crude oil", "WCS": "WCS crude oil", "GSL": "NYH gasoline", "DSL": "NYH diesel",
    "HHG": "Henry Hub NG", "AEC": "AECO NG", "EUG": "Europe NG", "LNG": "Japan LNG", "COA": "Coal", "WHT": "Wheat", "RIC": "Rice", "SOY": "Soybeans", "MAZ": "Maize",
    "COF": "Coffee", "COC": "Cocoa", "SUG": "Sugar", "CTN": "Cotton", "BEE": "Beef",
}
# Its name after its unit, and in a list of currencies: "CAD per bbl WTI", "Barrels of WTI" (56.6).
COMMODITY_SHORT_NAMES = COMMODITY_NAMES | {"WTI": "WTI", "BRT": "Brent", "WCS": "WCS"}
COMMODITY_CODES = tuple(COMMODITY_NAMES)
COMMODITY_TITLES = {
    "WTI": "WTI Crude Oil", "BRT": "Brent Crude Oil", "WCS": "WCS Crude Oil", "GSL": "New York Harbor Gasoline", "DSL": "New York Harbor Diesel", "HHG": "Henry Hub Natural Gas",
    "AEC": "AECO Natural Gas",
    "WHT": "U.S. Hard Red Winter Wheat", "RIC": "Thai Rice", "SOY": "U.S. Soybeans", "MAZ": "U.S. Maize", "EUG": "European Natural Gas",
    "LNG": "Japan Liquefied Natural Gas", "IRO": "Iron Ore", "COA": "Australian Coal", "COF": "Arabica Coffee", "SUG": "World Sugar",
}


class CommodityUnit(NamedTuple):
    """What a commodity is priced by (56.2): the unit it is quoted in."""

    symbol: str  # after an amount and in a rate's name: "10.7B oz", "CAD per oz Gold"
    one: str  # in a title or an axis label: "Gold Price per Troy Ounce"
    many: str  # an axis of amounts: "Troy Ounces of Gold"
    article: str  # "Price of a Troy Ounce", "Price of an MMBtu"
    box: str  # on a base's box: "Gold (troy oz)"


_TROY_OUNCE = CommodityUnit("oz", "Troy Ounce", "Troy Ounces", "a", "troy oz")
_BARREL = CommodityUnit("bbl", "Barrel", "Barrels", "a", "barrel")
_GALLON = CommodityUnit("gal", "U.S. Gallon", "U.S. Gallons", "a", "U.S. gallon")
_MMBTU = CommodityUnit("MMBtu", "MMBtu", "MMBtu", "an", "MMBtu")
_TONNE = CommodityUnit("tonne", "Tonne", "Tonnes", "a", "tonne")  # "t" is an amount's trillion
_KILOGRAM = CommodityUnit("kg", "Kilogram", "Kilograms", "a", "kg")
COMMODITY_UNITS = {
    **dict.fromkeys(METAL_CODES, _TROY_OUNCE), "WTI": _BARREL, "BRT": _BARREL, "WCS": _BARREL, "GSL": _GALLON, "DSL": _GALLON, "HHG": _MMBTU, "AEC": _MMBTU,
    "CPR": _TONNE, "WHT": _TONNE, "RIC": _TONNE, "SOY": _TONNE, "MAZ": _TONNE, "EUG": _MMBTU, "LNG": _MMBTU,
    "ALU": _TONNE, "NKL": _TONNE, "ZNC": _TONNE, "LED": _TONNE, "TIN": _TONNE, "IRO": _TONNE, "COA": _TONNE, "COF": _KILOGRAM, "COC": _KILOGRAM, "SUG": _KILOGRAM, "CTN": _KILOGRAM, "BEE": _KILOGRAM,
}
# A commodity's name in a text, the longest first, for what sets it in italics (decision 243; ``axes.in_italics``, the window, the page).
COMMODITY_WORDS = "|".join(sorted({*COMMODITY_NAMES.values(), *COMMODITY_SHORT_NAMES.values(), *COMMODITY_TITLES.values()}, key=len, reverse=True))
# The largest companies (batch 57, 14.0; Terry, 2026-12-26: "some of the most highly-capitalized global corporations"), each by its market
# value (``companies``), in the order of their boxes and tabs: the sixteen largest at 2026-09-30 whose figures are at the SEC, the largest
# first, then the two listed in 2026 that Terry named, then the four largest whose share counts are not there (2026-12-30; ``companies_abroad``;
# SK hynix is listed in New York too, since 2026-07-10). The list is looked at once a year and changed by a version. Each by its share's
# symbol in New York, or by its name where its exchange gives a number alone (2222, 005930, 0700); every class of its shares counted. It is the
# company's code where a currency's stands (AMD's is the Armenian dram's too, which the program has not).
COMPANY_NAMES = {
    "NVDA": "Nvidia", "AAPL": "Apple", "GOOG": "Alphabet", "MSFT": "Microsoft", "AMZN": "Amazon", "TSM": "TSMC", "META": "Meta", "AVGO": "Broadcom",
    "TSLA": "Tesla", "MU": "Micron", "LLY": "Eli Lilly", "BRK": "Berkshire Hathaway", "AMD": "AMD", "JPM": "JPMorgan Chase", "WMT": "Walmart",
    "ASML": "ASML", "SPCX": "SpaceX", "ANT": "Anthropic",
    "ARAMCO": "Saudi Aramco", "SAMSUNG": "Samsung", "SKHY": "SK hynix", "TENCENT": "Tencent",
}
COMPANY_CODES = tuple(COMPANY_NAMES)
# Its colour, on the comparison and where it stands among the currencies: 24 or more from each other (CIEDE2000), Nvidia's its own green; the last four 18 or more from every other.
COMPANY_COLOURS = {
    "NVDA": "#78c000", "AAPL": "#786060", "GOOG": "#0078f0", "MSFT": "#00c0d8", "AMZN": "#d8a800", "TSM": "#780000", "META": "#7800f0", "AVGO": "#f048f0",
    "TSLA": "#f00060", "MU": "#006060", "LLY": "#906000", "BRK": "#600048", "AMD": "#007800", "JPM": "#303000", "WMT": "#909078", "ASML": "#a8a8c0",
    "SPCX": "#003060", "ANT": "#f07848",
    "ARAMCO": "#848400", "SAMSUNG": "#846cb4", "SKHY": "#d80c00", "TENCENT": "#b42490",
}
# What has a price in U.S. dollars and stands where a currency does: a commodity's unit, or a whole company.
ASSET_CODES = COMMODITY_CODES + COMPANY_CODES
ASSET_SHORT_NAMES = COMMODITY_SHORT_NAMES | COMPANY_NAMES
METAL_PRICE = "Price"  # what the feed quotes of one, where a nation's chart names its yields (``PlotConfig.quoted_columns``)
# The feed's quotes are at most this old: a Friday's last quotes on the Tuesday
# after a long weekend. A window ending earlier than that cannot use them, so
# they are not fetched for it, and nothing is projected to today in it
# (``PlotConfig.quotes_can_reach``). Moved here from ``latest`` in batch 28.1:
# the window and the page grey what it leaves with nothing to do.
QUOTE_MAX_AGE_DAYS = 4
# The automatic refresh (--auto-refresh:MIN, batch 11.3; ratesplot.refresh):
# every 5 minutes when no value is given, and never more often, on the web
# page or anywhere else (Terry, 2026-10-08 and 2026-10-12, decision 23); at
# least once a day, since a longer wait is no refresh.
DEFAULT_AUTO_REFRESH_MINUTES = 5
MIN_AUTO_REFRESH_MINUTES = 5
MAX_AUTO_REFRESH_MINUTES = 24 * 60
# The markets' hours for the automatic refresh: Monday to Friday, from the
# first hour up to the second, in the zone of each chart's market
# (Nation.market_timezone). Within them each refresh draws again; outside
# them only when a quote has changed (plan 11.3). A working day's hours in
# each centre, ending where the U.S. quotes become the next day's session
# (``latest._NEXT_SESSION_HOUR``); a public holiday is not known, and is
# refreshed as a working day.
MARKET_HOURS = (8, 17)
# Bank of Canada: Government of Canada treasury bills and domestic marketable
# bonds outstanding, the total (real return bonds with their inflation
# adjustment), dollars, each business day, a few days behind; from 2025. It is
# the Fiscal Monitor's "market debt payable in Canadian currency" to within
# 0.5 %, months sooner. The series holds the current year; each earlier year
# is the same name with "_YYYY" added.
BOC_CDN_MARKET_DEBT_SERIES = "DOM_DBT_OUTSTANDING_AMOUNT_INF_ADJ_TOTAL"

# Unit multipliers. StatCan tables and FRED's GFDEBTN/SLGSDODNS report millions;
# FRED's GDP and interest series report billions; its population, thousands.
THOUSAND = 1_000
MILLION = 1_000_000
BILLION = 1_000_000_000

# The rate fixed when the euro replaced the mark (1998-12-31): marks per euro. Here, not in
# ``fx``, so the data modules may convert a source's marks without importing it.
DEM_PER_EUR = 1.95583
# The euro's first day: the program's euro before it is the German mark, and the other euro nations' amounts are in the
# currencies they had then (``fx.OWN_CURRENCY``).
EURO_FROM = pd.Timestamp("1999-01-01")

# ---------------------------------------------------------------------------
# Column names shared across data and plotting layers
# ---------------------------------------------------------------------------

DATE_COLUMN = "DATE"
YIELD_COLUMNS = ("3-Month", "2-Year", "5-Year", "10-Year", "30-Year")

# Yield terms (--yields:LIST): the short form a term is written in -> its
# column. Shortest first, which is the drawing and legend order. The five of
# YIELD_COLUMNS are drawn by default and are the only ones with Canada's
# history before 2001. Canada has all but the 20-year (batch 9.3: the 1- and
# 6-month, 1-, 3- and 7-year from 2001; see cdn_data.CDN_YIELD_COLUMNS); the
# U.S. all of them, the 3-year since batch 13.6 (FRED's DGS series; see
# us_data.US_YIELD_SERIES). Then the market's real yields (batch 13.3; Terry,
# 2026-11-04: terms of their own, a row of boxes among the terms, written r10;
# no inflation switch on the nominal yields, plan 13.3), each from the
# inflation-linked bonds of its term: the U.S. all five (FRED's DFII series),
# the UK all five (the Bank of England's real spot curve), Germany r5 r7 r10
# (between its inflation-linked bonds, de_data.DE_REAL_TERMS), Canada r30
# alone, its Real Return Bond's long-term yield, as its long benchmark is the
# 30-year.
YIELD_TERMS = {
    "1m": "1-Month",
    "3m": "3-Month",
    "6m": "6-Month",
    "1y": "1-Year",
    "2y": "2-Year",
    "3y": "3-Year",
    "5y": "5-Year",
    "7y": "7-Year",
    "10y": "10-Year",
    "20y": "20-Year",
    "30y": "30-Year",
    "r5": "5-Year Real",
    "r7": "7-Year Real",
    "r10": "10-Year Real",
    "r20": "20-Year Real",
    "r30": "30-Year Real",
    # The made-up real rate (batch 51.4 (b); Terry, 2026-12-09, decision 206: "Yes, the target"): the nominal term's
    # yield less the inflation target its central bank had in force that day (ratesplot.targets), offered only where a
    # nation has the nominal term and no market real yield of it (Nation.yield_terms); never the market's rN. Named
    # whole, its column its legend's name (yield_label).
    "t5": "5-Year Yield Less Target",
    "t7": "7-Year Yield Less Target",
    "t10": "10-Year Yield Less Target",
    "t20": "20-Year Yield Less Target",
    "t30": "30-Year Yield Less Target",
    # The second one (batch 51.6; Terry, 2026-12-09, decision 209: "Yes, build it"): the nominal term's yield less the
    # inflation of its own term's years to come, as measured since, the years not yet over taken at today's target
    # (ratesplot.later_inflation): what a bond bought that day and held to its end earned above inflation, and no
    # market's rN. Every nation, for each of its nominal terms of 5 to 30 years (_with_less_later).
    "i5": "5-Year Yield Less Later Inflation",
    "i7": "7-Year Yield Less Later Inflation",
    "i10": "10-Year Yield Less Later Inflation",
    "i20": "20-Year Yield Less Later Inflation",
    "i30": "30-Year Yield Less Later Inflation",
}
# The factory settings (batch 54.19; Terry, 2026-12-20: "the default bond yield term for all nations set to the 1
# year, or closest term to it, and no other. I realize now that I should have said 10 year"): the 10-year alone,
# which every nation has but Iceland (its own is r10, ``Nation.own_defaults``). Before: 1m 3m 1y 3y 10y 30y r30 (batch 50.2, decision
# 189), each nation lacking one a near term of its own (Nation.own_defaults); before that 3m 2y 5y 10y 30y.
DEFAULT_YIELD_TERMS = ("10y",)
REAL_YIELD_TERMS = ("r5", "r7", "r10", "r20", "r30")
REAL_YIELD_ROW = "real"  # their row of boxes' caption (options._YIELD_CHOICES)
# Batches 51.4 (b) and 51.6: the made-up real rates, written t10 and i10 (t10y and i10y read too), each drawn from its
# nominal term.
LESS_TARGET_TERMS = ("t5", "t7", "t10", "t20", "t30")
LESS_TARGET_ROW = "less target"  # their row of boxes' caption, under the real row
LESS_LATER_TERMS = ("i5", "i7", "i10", "i20", "i30")
# Their row's caption, under the target's: short, since "less later inflation" widened the list by 39 px or more and the
# U.S. panel's lists then took a second row at 1,728 px (measured 2026-12-09); the legend names them whole.
LESS_LATER_ROW = "less inflation"
MADE_UP_TERMS = (*LESS_TARGET_TERMS, *LESS_LATER_TERMS)
MADE_UP_NOMINAL = {term: f"{term[1:]}y" for term in MADE_UP_TERMS}
MADE_UP_COLUMNS = tuple(YIELD_TERMS[term] for term in MADE_UP_TERMS)
NOMINAL_YIELD_TERMS = tuple(term for term in YIELD_TERMS if term not in REAL_YIELD_TERMS and term not in MADE_UP_TERMS)
# The terms a market quotes, nominal and real: every term but the made-up ones (the Compare tab's, --spreads').
MARKET_YIELD_TERMS = (*NOMINAL_YIELD_TERMS, *REAL_YIELD_TERMS)


# The yields that are worked out from what their source publishes, or are another instrument's than a government's bond: what
# the legend says of one in brackets, by nation and column, each part from its first day (None: from the beginning). The UK's
# (50.4): par yields from the Bank of England's spot curve, and its short rates, the bills' to 2008 and then the overnight
# index swaps'.
UK_SWAPS_FROM = pd.Timestamp("2009-01-01")
# The UK's terms that are published monthly averages at first: the last of these, by its month's first day, and the first of their own days, which are worked out (50.6).
UK_MONTHS_TO = {"10-Year": pd.Timestamp("1978-12-01"), "20-Year": pd.Timestamp("1992-01-01")}
UK_DAYS_FROM = {"10-Year": pd.Timestamp("1979-01-02"), "20-Year": pd.Timestamp("1992-02-11")}
YIELD_WORDS = {
    "uk": {
        **dict.fromkeys(("1-Year", "2-Year", "3-Year", "5-Year", "7-Year", "30-Year"), (("worked out", None),)),
        **{column: (("", None, UK_MONTHS_TO[column] + pd.Timedelta(days=1)), ("worked out", UK_DAYS_FROM[column] - pd.Timedelta(days=1))) for column in UK_MONTHS_TO},
        "1-Month": (("OIS", None),), "3-Month": (("Treasury Bills", None), ("OIS", UK_SWAPS_FROM)),
    },
}


# A nation's terms that are no yield of its bonds: with these alone drawn, the title doesn't name its bonds (``metadata``'s ``yield_title``).
SHORT_TERMS_ALONE = {"uk": (("1m", "3m"), "UK Short-Term Yields")}


def yield_label(column: str, key: str, start: pd.Timestamp | None = None, end: pd.Timestamp | None = None) -> str:
    """The legend's name of a yield column on nation ``key``'s chart: "10-Year Yield", "10-Year Real Yield"; a made-up real rate's its column, "10-Year Yield Less Target", or "10-Year Yield Less Euro Area Target" where the target is that of an area the nation is not (``Nation.rates_area``).

    One of ``YIELD_WORDS`` says what it is: "2-Year Yield (worked out)"; of
    two parts, those a chart from ``start`` to ``end`` holds: "3-Month Yield
    (Treasury Bills, OIS from 2009)", or "3-Month Yield (OIS)" from 2010. A
    part with no words is as published: "10-Year Yield (worked out from 1979)".
    A part is (its words, the day before its first, and the day after its last
    where that isn't the next one's).
    """
    if column in MADE_UP_COLUMNS:
        return column.replace("Less Target", less_target_words(key))
    parts = YIELD_WORDS.get(key, {}).get(column, ())
    ends = [part[2] if len(part) > 2 else following[1] for part, following in zip(parts, (*parts[1:], ("", None)))]
    held = [(words, since) for (words, since, *_end), until in zip(parts, ends) if (until is None or start is None or start < until) and (since is None or end is None or end > since)]  # the day itself a holiday
    said = ", ".join(words if not place else f"{words} from {since:%Y}" for place, (words, since) in enumerate(held) if words)
    return f"{column} Yield ({said})" if said else f"{column} Yield"


def less_target_words(key: str) -> str:
    """How nation ``key``'s chart says of a yield that the inflation target is taken from it: "Less Target"; the European Union's, "Less Euro Area Target"."""
    area = nation_by_key(key).rates_area
    return f"Less {area.title()} Target" if area else "Less Target"


def _with_less_later(*terms: str) -> tuple[str, ...]:
    """A nation's yield terms ``terms``, and after them a yield less later inflation for each nominal one of 5 to 30 years (batch 51.6, decision 209): every nation has a consumer price index."""
    return (*terms, *(term for term in LESS_LATER_TERMS if MADE_UP_NOMINAL[term] in terms))


GDP_COLUMN = "TTM Nominal GDP ($)"
CDN_DEBT_COLUMN = "Total Canadian Debt ($)"
# Before 1933 only federal debt is recorded; it is a separate curve, not part of
# the aggregate, because it is only about half of it (53 % in 1933).
CDN_FEDERAL_DEBT_COLUMN = "Federal Canadian Debt ($)"
POPULATION_COLUMN = "Population"
CDN_INTEREST_COLUMN = "TTM Interest Payable ($)"
US_DEBT_COLUMN = "Total Aggregate Debt ($)"
US_INTEREST_COLUMN = "TTM Interest Payments ($)"
# Debt at market value beside the debt at face value, when chosen (--aggregate:market): the nations' that have had it since
# batch 54.55 (decision 294), as Japan's and Australia's below.
CDN_MARKET_DEBT_COLUMN = "Canadian Debt at Market Value ($)"
US_MARKET_DEBT_COLUMN = "US Debt, Federal at Market Value ($)"  # the states' and local governments' in it at face value
UK_MARKET_DEBT_COLUMN = "UK Debt at Market Value (£)"
DE_MARKET_DEBT_COLUMN = "German Debt at Market Value (€)"
FR_MARKET_DEBT_COLUMN = "French Debt at Market Value (€)"
PT_MARKET_DEBT_COLUMN = "Portuguese Debt at Market Value (€)"
IT_MARKET_DEBT_COLUMN = "Italian Debt at Market Value (€)"
ES_MARKET_DEBT_COLUMN = "Spanish Debt at Market Value (€)"
NL_MARKET_DEBT_COLUMN = "Dutch Debt at Market Value (€)"
FI_MARKET_DEBT_COLUMN = "Finnish Debt at Market Value (€)"
IE_MARKET_DEBT_COLUMN = "Irish Debt at Market Value (€)"
DK_MARKET_DEBT_COLUMN = "Danish Debt at Market Value (DKr)"
NO_MARKET_DEBT_COLUMN = "Norwegian Debt at Market Value (NKr)"
SE_MARKET_DEBT_COLUMN = "Swedish Debt at Market Value (SKr)"
CH_MARKET_DEBT_COLUMN = "Swiss Debt at Market Value (CHF)"
UK_DEBT_COLUMN = "Total UK Debt (£)"
# Before general government debt begins (1975), the national debt alone: a
# curve of its own, dotted, as Canada's federal debt before 1933 is.
UK_NATIONAL_DEBT_COLUMN = "UK National Debt (£)"
# The UK's headline debt, beside the gross (Terry, 2026-10-06: "add net too").
UK_NET_DEBT_COLUMN = "UK Net Debt (£)"
# --aggregate:LIST (batch 10.4; Terry, 2026-10-13 and 2026-10-14, decision
# 33): the aggregate debt drawn, "gross" (general government gross debt, which
# every nation has) and "net" (the UK's public sector net debt excluding the
# public sector banks). Gross alone by default: gross debt is what the other
# charts draw, and the measure international comparisons use. Before, the UK
# drew both whenever debt was drawn (batch 3). "market" (batch 54.37; Terry,
# 2026-12-23, decision 253): the gross debt with its bonds at market prices,
# Japan's and Australia's, whose "gross" is at face value, as the other
# nations' is (before, the market value was all they had), and since batch
# 54.55 (decision 294; Terry, 2026-12-26: "All that have it") every nation's
# that has one published, eighteen more (``ratesplot.market_value``). "imf" (decision
# 272; Terry, 2026-12-24: "Yes, official debt"): China's debt as the IMF's
# staff estimate it, part of what the local governments' financing vehicles
# owe in it, beside its "gross", the official debt. "public" (decision 274;
# Terry, 2026-12-24: "General + public sector"): Mexico's public sector's gross
# debt, that of Pemex, the electricity company and the development banks in it,
# beside its "gross", general government's. "general" (batch 14.3): South
# Africa's general government debt, every kind of liability in it, beside its
# "gross", which is the national government's alone. "bcb" (batch 14.3): Brazil's general government debt by its central
# bank's measure (Banco Central do Brasil), beside its "gross", the BIS's.
DEBT_AGGREGATES = ("gross", "net", "market", "imf", "public", "general", "bcb")
DEFAULT_DEBT_AGGREGATES = ("gross",)
# The nations whose "policy rate", as the BIS publishes it, is a bank lending rate, not the central bank's own (decision
# 271: China's one-year lending rate, about 1.75 points above its central bank's own by press accounts): drawn under
# its own name on the nation's chart, left off the comparison of policy rates.
LENDING_RATE_ALONE = ("cn",)
CN_LENDING_RATES = ("1-Year Benchmark Lending Rate", "1-Year Loan Prime Rate")  # its two parts, before and from 2019-08-20
# The nations whose one debt, their "gross", is at market value (decision 260: the BIS has no nominal one for Korea), so
# that --aggregate:market draws what it names there, without a note.
MARKET_VALUE_ALONE = ("kr",)
# Each as a message names it, before "debt".
DEBT_AGGREGATE_WORDS = {"gross": "gross", "net": "net", "market": "market-value", "imf": "IMF-estimated", "public": "public sector", "general": "separate general government", "bcb": "central-bank-measured"}
UK_INTEREST_COLUMN = "TTM UK Interest Paid (£)"
DE_DEBT_COLUMN = "Total German Debt (€)"
DE_INTEREST_COLUMN = "TTM German Interest Paid (€)"
FR_DEBT_COLUMN = "Total French Debt (€)"
FR_INTEREST_COLUMN = "TTM French Interest Paid (€)"
PT_DEBT_COLUMN = "Total Portuguese Debt (€)"
PT_INTEREST_COLUMN = "TTM Portuguese Interest Paid (€)"
IT_DEBT_COLUMN = "Total Italian Debt (€)"
IT_INTEREST_COLUMN = "TTM Italian Interest Paid (€)"
ES_DEBT_COLUMN = "Total Spanish Debt (€)"
ES_INTEREST_COLUMN = "TTM Spanish Interest Paid (€)"
NL_DEBT_COLUMN = "Total Dutch Debt (€)"
NL_INTEREST_COLUMN = "TTM Dutch Interest Paid (€)"
FI_DEBT_COLUMN = "Total Finnish Debt (€)"
FI_INTEREST_COLUMN = "TTM Finnish Interest Paid (€)"
IE_DEBT_COLUMN = "Total Irish Debt (€)"
IE_INTEREST_COLUMN = "TTM Irish Interest Paid (€)"
DK_DEBT_COLUMN = "Total Danish Debt (DKr)"
DK_INTEREST_COLUMN = "TTM Danish Interest Paid (DKr)"
NO_DEBT_COLUMN = "Total Norwegian Debt (NKr)"
NO_INTEREST_COLUMN = "TTM Norwegian Interest Paid (NKr)"
# Japan (batch 14.3, decision 188): no interest is drawn (none quarterly), its column named for the kinds alone.
JP_DEBT_COLUMN = "Total Japanese Debt (¥)"
JP_MARKET_DEBT_COLUMN = "Japanese Debt at Market Value (¥)"  # beside it when chosen (--aggregate:market, batch 54.37)
JP_INTEREST_COLUMN = "TTM Japanese Interest Paid (¥)"
# Australia (batch 14.3, decision 195).
AU_DEBT_COLUMN = "Total Australian Debt (A$)"
AU_MARKET_DEBT_COLUMN = "Australian Debt at Market Value (A$)"  # as Japan's
AU_INTEREST_COLUMN = "TTM Australian Interest Paid (A$)"
# South Korea (batch 14.3, decision 260): general government's interest from
# 2007, and before it central government's alone, a curve of its own, dotted,
# as the UK's national debt before 1975 is. The code, not the won's sign: the
# message log names a column where it projects it, and Windows' Western code
# page, which a log written to a file takes, has no ₩.
KR_DEBT_COLUMN = "Total South Korean Debt (KRW)"
KR_INTEREST_COLUMN = "TTM South Korean Interest Paid (KRW)"
KR_CENTRAL_INTEREST_COLUMN = "TTM South Korean Central Government Interest Paid (KRW)"
# India (batch 14.3, decision 264): the code, not ₹, as the won's.
IN_DEBT_COLUMN = "Total Indian Debt (INR)"
IN_INTEREST_COLUMN = "TTM Indian Interest Paid (INR)"
# China (batch 14.3, decisions 271 and 272): the code, as the won's; the official debt, and beside it when chosen
# (--aggregate:imf) the IMF staff's estimate; general government's interest from 2018, and before it the general budgets'
# alone, a curve of its own, dotted, as South Korea's central government's is.
CN_DEBT_COLUMN = "Total Chinese Debt (CNY)"
CN_IMF_DEBT_COLUMN = "Chinese Debt, IMF Estimate (CNY)"
CN_INTEREST_COLUMN = "TTM Chinese Interest Paid (CNY)"
CN_BUDGET_INTEREST_COLUMN = "TTM Chinese General Budget Interest Paid (CNY)"
# Mexico (batch 14.3): general government's debt from 2008, and before it the federal government's alone, a curve of its
# own, as the UK's national debt is; the interest the federal government's throughout.
MX_DEBT_COLUMN = "Total Mexican Debt (MXN)"
MX_FEDERAL_DEBT_COLUMN = "Mexican Federal Debt (MXN)"
MX_PUBLIC_DEBT_COLUMN = "Mexican Public Sector Debt (MXN)"  # beside general government's when chosen (--aggregate:public, decision 274)
MX_INTEREST_COLUMN = "TTM Mexican Federal Interest Paid (MXN)"
# South Africa (batch 14.3): the national government's debt and interest, and beside its debt when chosen
# (--aggregate:general) general government's.
ZA_DEBT_COLUMN = "South African National Debt (ZAR)"
ZA_GENERAL_DEBT_COLUMN = "South African General Government Debt (ZAR)"
ZA_INTEREST_COLUMN = "TTM South African National Interest Paid (ZAR)"
# The newest months of South Africa's interest are its National Treasury's, whose terms ask that it be named wherever its figures
# are given: in the message log (``za_data.fetch_interest``), a data file and a picture's properties (``export``).
ZA_TREASURY_NAMED = "the National Treasury, Republic of South Africa"
# Brazil (batch 14.3): general government's debt as the BIS gives it, and beside it when chosen (--aggregate:bcb) by its central
# bank's own measure.
BR_DEBT_COLUMN = "Total Brazilian Debt (BRL)"
BR_BANK_DEBT_COLUMN = "Brazilian Debt by the Central Bank's Measure (BRL)"
BR_INTEREST_COLUMN = "TTM Brazilian Interest Payable (BRL)"
# Switzerland (batch 14.3).
CH_DEBT_COLUMN = "Total Swiss Debt (CHF)"
CH_INTEREST_COLUMN = "TTM Swiss Interest Payable (CHF)"
# Sweden (batch 14.3).
SE_DEBT_COLUMN = "Total Swedish Debt (SKr)"
SE_INTEREST_COLUMN = "TTM Swedish Interest Paid (SKr)"
# New Zealand (batch 14.3).
NZ_DEBT_COLUMN = "Total New Zealand Debt (NZD)"
NZ_INTEREST_COLUMN = "TTM New Zealand Interest Paid (NZD)"
# Iceland (batch 14.3).
IS_DEBT_COLUMN = "Total Icelandic Debt (IKr)"
IS_INTEREST_COLUMN = "TTM Icelandic Interest Paid (IKr)"
# Poland, Czechia, Hungary and Romania (batch 14.3).
PL_DEBT_COLUMN = "Total Polish Debt (PLN)"
PL_INTEREST_COLUMN = "TTM Polish Interest Paid (PLN)"
PL_MARKET_DEBT_COLUMN = "Polish Debt at Market Value (PLN)"
CZ_DEBT_COLUMN = "Total Czech Debt (CZK)"
CZ_INTEREST_COLUMN = "TTM Czech Interest Paid (CZK)"
CZ_MARKET_DEBT_COLUMN = "Czech Debt at Market Value (CZK)"
HU_DEBT_COLUMN = "Total Hungarian Debt (HUF)"
HU_INTEREST_COLUMN = "TTM Hungarian Interest Paid (HUF)"
HU_MARKET_DEBT_COLUMN = "Hungarian Debt at Market Value (HUF)"
RO_DEBT_COLUMN = "Total Romanian Debt (RON)"
RO_INTEREST_COLUMN = "TTM Romanian Interest Paid (RON)"
# The European Union (batch 14.3).
EU_DEBT_COLUMN = "Total EU Debt (€)"
EU_INTEREST_COLUMN = "TTM EU Interest Paid (€)"

# --payments[:LIST] (batch 23; Terry, 2026-10-24, decisions 61 and 62): the
# money coming into a nation against the money going out, as two curves on the
# right axis in the nation's currency, each the sum over the trailing twelve
# months, the gap between them shaded. Two pairs, one at a time: "current", the
# current account's credits against its debits (goods, services, primary and
# secondary income), whose gap is the current account balance; "trade",
# exports against imports of goods and services, whose gap is the trade
# balance. Not gross inflows against gross outflows over the whole statement,
# which balance by construction (``ratesplot.payments``). The pair's two
# columns are the same for either item (only one is drawn at a time).
PAYMENTS_ITEMS = ("current", "trade")
DEFAULT_PAYMENTS_ITEMS = ("current",)

# The comparison chart (batch 26, a prototype; Terry, 2026-11-11, decision
# 146): one measure, a curve for each nation ticked, on a chart of its own
# after the nations' (``ratesplot.compare``). Each measure by the name
# --compare:NAME spells it (a leading part will do), with the kind of curve it
# is: a yield term ("yield"), a rate on the yield axis ("rate"), an amount on
# the right axis, measured by -r, -p, --constant and converted to one
# currency ("amount"), or a count ("count", never divided); and the phrase
# that follows the nations in its title. The yield terms are YIELD_TERMS'.
COMPARE_KEY = "compare"
COMPARE_TAB_TITLE = "Compare"
REAL_FX_MEASURE = "rfx"  # the exchange rates adjusted for inflation, compared (54.54)
COMMODITIES_MEASURE = "commodities"  # the commodities' prices compared (56.3)
REAL_COMMODITIES_MEASURE = "rcommodities"  # the same adjusted for inflation
SHARES_MEASURE = "shares"  # the share prices compared (batch 57)
REAL_SHARES_MEASURE = "rshares"  # the same adjusted for inflation
COMPANIES_MEASURE = "companies"  # the companies' market values compared (14.0)
REAL_COMPANIES_MEASURE = "rcompanies"  # the same adjusted for inflation
COMPARE_OTHER_MEASURES = {
    "policy": ("rate", "Policy Rates"),
    # Batch 47.4 (Terry's item 5 of 2026-11-17, decision 154): each nation's
    # headline mortgage rate (COMPARE_MORTGAGE_TERMS), on the yield axis.
    "mortgage": ("rate", "Mortgage Rates"),
    "inflation": ("rate", "Inflation"),
    # Batch 47.4: each nation's consumer price index, not seasonally adjusted,
    # rebased to 100 at the window's first common date ("index", on the log
    # axis the nations' charts give it).
    "cpi": ("index", "Consumer Price Indexes"),
    "debt": ("amount", "Aggregate Public Debt"),
    # Batch 54.55 (decision 294; Terry, 2026-12-26: "Yes, add it"): each nation's own line of its "Market value" box, South
    # Korea's one line, measured as the debt is; and market value over face value in percent, from the Bank for International
    # Settlements' own pair for every nation (``market_value.market_over_face``), on a linear axis with 0 marked ("gap").
    "market": ("amount", "Aggregate Public Debt at Market Value"),
    "gap": ("gap", "Public Debt, Market over Face Value"),
    "gdp": ("amount", "TTM GDP"),
    # Named in full since batch 26.2 (Terry, 2026-11-12: "Just “Interest” is too vague"; was "Interest Outlays").
    "interest": ("amount", "TTM Interest Paid on Public Debt"),
    "listed": ("amount", "Listed Companies' Value"),  # 25.1
    "population": ("count", "Population"),
    # Batch 54.6 (Terry's request of 2026-12-15, decision 216): the population over the land area of the territory it
    # counts (``land.LAND_AREAS``), in persons per km², on a log axis; a count too, never divided by -r or -p.
    "density": ("count", "Population Density"),
    # Batch 54.1 (Terry's request of 2026-12-15, decision 216): the exchange rates, a curve for each currency ticked
    # (the euro once), its units per unit of the reference, the base nation's currency, else the master's, else USD
    # (decision 230: "CAD per JPY"), each at 100 on its first date in the window, on a log axis ("fx", ``compare._draw_fx``).
    "fx": ("fx", "Exchange Rates"),
    # 54.54: the same, each adjusted for the consumer prices of both its currencies (``real_fx``); "r" as in r10.
    REAL_FX_MEASURE: ("fx", "Inflation Adjusted Exchange Rates"),
    # 56.3 (14.12): the price of each commodity ticked, all in one currency, each at 100 on the first date in the window they all
    # have, on a log axis ("commodities", ``compare._draw_commodities``), and the same adjusted for consumer prices.
    COMMODITIES_MEASURE: ("commodities", "Commodity Prices"),
    REAL_COMMODITIES_MEASURE: ("commodities", "Inflation Adjusted Commodity Prices"),
    # Batch 57: the share-price index of each nation ticked and of each index ticked in the block Equities, each at 100 on the first
    # date in the window they all have, on a log axis ("shares", ``compare._draw_shares``), and the same adjusted for consumer prices.
    "shares": ("shares", "Share Prices"),
    REAL_SHARES_MEASURE: ("shares", "Inflation Adjusted Share Prices"),
    # 14.0: the market value of each company ticked in the block Companies, all in one currency ("companies",
    # ``compare._draw_companies``), which add up; and the same adjusted for consumer prices.
    COMPANIES_MEASURE: ("companies", "Market Values"),
    REAL_COMPANIES_MEASURE: ("companies", "Inflation Adjusted Market Values"),
    # Batch 47.4: the balance of payments as each nation's balance, money in
    # less money out over the trailing year, the pair --payments draws
    # ("balance": an amount that changes sign, on a linear axis with 0 marked).
    "current": ("balance", "TTM Current Account Balances"),
    "trade": ("balance", "TTM Trade Balances"),
}
# The made-up real rates, left out at first (batch 51.4 (b), decision 206; 51.6, decision 209), compared since batch 54.5
# (Terry, 2026-12-15: "Allow t<year> rates ... on the compare tab", decision 216): a t-term for every nation whose
# central bank sets an inflation target, a market real yield of the term or not ("(b) t10 for all";
# ``targets.offers``), an i-term for every nation with the nominal term.
COMPARE_MEASURES = (*MARKET_YIELD_TERMS, *MADE_UP_TERMS, *COMPARE_OTHER_MEASURES)
# The spreads compared (batch 54.5 (b); Terry, 2026-12-15: "Allow ... all spreads on the compare tab"): any pair of two
# market terms, written as --spreads writes it, "10y-2y" (``compare_spread``), so they are not in COMPARE_MEASURES:
# the Compare tab's boxes offer each pair the nations' spread lists offer (``options._COMPARE_SPREADS``), and the
# command line any other (--compare:7y-1m). Kind "spread": each nation's drawn as its chart draws it, broken at gaps, on
# the yield axis, with a 0 line in place of the shading of its inverted stretches (``compare._draw_spread``).
DEFAULT_COMPARE_MEASURES = ("10y",)
# The kinds of measure a commodity can be the base of (54.13, 56.3): each currency's price of an ounce of gold, each commodity's.
COMMODITY_BASED = ("fx", "commodities")
# The comparison's own measure of amounts (batch 51.2, decision 199), in the order of the nations' fields: the
# PlotConfig fields of its three, and the nations' fields each stands in for.
COMPARE_UNIT_FIELDS = ("compare_relative", "compare_per_capita", "compare_constant", "compare_own_revenue")
NATION_UNIT_FIELDS = ("relative", "per_capita", "constant_prices", "own_revenue")
# The amounts compared that have a government behind them, which its own revenue divides (--own-revenue, batch 58.1): not GDP,
# nor a balance of payments.
REVENUE_MEASURES = ("debt", "market", "interest")


class Units(NamedTuple):
    """The comparison's measure of amounts, in the order of ``COMPARE_UNIT_FIELDS``."""

    relative: bool
    per_capita: bool
    constant: bool
    own_revenue: bool

    def in_percent(self, measure: str) -> bool:
        """Whether ``measure`` is compared as a percentage: of GDP, which GDP itself is not, or of revenue, which the ``REVENUE_MEASURES`` alone are."""
        return (self.relative and measure != "gdp") or (self.own_revenue and measure in REVENUE_MEASURES)


def compared_units(own: tuple[bool | None, ...], nations: tuple[bool, ...]) -> Units:
    """The comparison's (% of GDP, per capita, constant prices, % of own revenue) from its own, each None where not given, and the nations'.

    % of GDP excludes the other two, as the nations' -r does: the comparison's own % of GDP ticked unticks its other
    two, and one of those ticked unticks its % of GDP, before the nations' fill what is left unsaid. So
    ``-p --compare-relative`` compares shares of GDP, and ``-r --compare-per-capita`` amounts per person. % of own
    revenue (batch 58.1) excludes the others as % of GDP does.
    """
    relative, per_capita, constant, own_revenue = own
    if relative or own_revenue:
        per_capita = False if per_capita is None else per_capita
        constant = False if constant is None else constant
        relative = False if relative is None else relative
        own_revenue = False if own_revenue is None else own_revenue
    elif per_capita or constant:
        relative = False if relative is None else relative
        own_revenue = False if own_revenue is None else own_revenue
    return Units(*(given if given is not None else theirs for given, theirs in zip((relative, per_capita, constant, own_revenue), nations)))
# Each nation's headline mortgage rate on the comparison chart (batch 47.4, decision 154: no term is common to all
# four), its MORTGAGE_TERMS key and the words the legend gives it: "United Kingdom (2-year fixed)". Canada's 5-year
# conventional (posted) rate, the U.S. 30-year fixed, the UK's 2-year fixed at 75 % loan to value, Germany's fixed
# for over 5 and up to 10 years.
COMPARE_MORTGAGE_TERMS = {
    "cdn": ("5", "5-year conventional"),
    "us": ("30", "30-year fixed"),
    "uk": ("2f", "2-year fixed"),
    "de": ("5-10", "fixed 5 to 10 years"),
    # France (batch 14.3): most of its housing loans are fixed for over ten years.
    "fr": ("over10", "fixed over 10 years"),
    # Portugal (batch 14.3, decision 175): its variable rate, the one band complete from 2000 (MORTGAGE_TERMS["var"]).
    "pt": ("var", "variable rate"),
    # Italy (batch 14.3, decision 177): fixed for over ten years, as France's, complete from 2000-01 (the ECB publishes
    # Italy's volume of new housing loans in total alone, so the bands' shares were not measured).
    "it": ("over10", "fixed over 10 years"),
    # Spain (batch 14.3, decision 180): its variable rate, as Portugal's, complete from 2000-01 with no month-to-month
    # change over 1 point, where its 5-to-10-year band jumps by up to 2 points (the ECB publishes Spain's volume of new
    # housing loans in total alone, so the bands' shares were not measured).
    "es": ("var", "variable rate"),
    # The Netherlands (batch 14.3, decision 182): fixed for 5 to 10 years, as Germany's, the longest band complete from
    # 2000-01 (over 10 years begins 2003-01; the ECB publishes the Netherlands' volume of new housing loans in total
    # alone, so the bands' shares were not measured).
    "nl": ("5-10", "fixed 5 to 10 years"),
    # Finland (batch 14.3, decision 210): its variable rate, what most of its borrowers take (94% of new housing loans
    # in 2026-01 had a Euribor as their reference rate: the Bank of Finland), complete from 2000-01.
    "fi": ("var", "variable rate"),
    # Ireland (batch 14.3, decision 211): its variable rate, the one band complete from 2000-01 and the only one the ECB
    # publishes from 2003 to 2017-06. Now 94% of new agreements are at a fixed rate (the Central Bank of Ireland,
    # 2026-10), about nine tenths of new lending fixed for over 1 to 5 years (worked out from the ECB's total rate).
    "ie": ("var", "variable rate"),
    # Denmark (batch 14.3, decision 212): fixed for over ten years, the largest part of the mortgage banks' new lending to
    # households in every year from 2014 to 2024 (Statistics Denmark's DNRNURI: 45 to 77%; 31% in 2026), complete from
    # 2003-01, no month moving a point.
    "dk": ("over10", "fixed over 10 years"),
    # Norway (batch 14.3, decision 215): its floating rate (fixed for up to 3 months), almost all of its new lending
    # (the total within 0.12 point of it in every month from 2013-12; Statistics Norway's table 10748).
    "no": ("var", "floating rate"),
    # India (batch 14.3, decision 264): the one rate the Reserve Bank of India publishes of new housing loans.
    "in": ("new", "new loans"),
    # Mexico (batch 14.3): the one rate Banco de México publishes, a mean of those lenders offer.
    "mx": ("15", "15-year, offered"),
    # South Africa none, though it has the term "prime" (batch 14.3): its prime lending rate is what home loans are priced
    # from, not what they cost.
    # Brazil (batch 14.3): the one mean rate of every new housing loan, as India's.
    "br": ("new", "new loans"),
    # Switzerland (batch 14.3): fixed for 10 years, the longest of the terms read, as the rates of the other nations whose loans
    # are mostly fixed; the rate the banks publish, not what is paid.
    "ch": ("10f", "10-year fixed, published"),
    # Sweden (batch 14.3): its variable rate, or one fixed for up to a year: 89 % of new housing loans by amount in 2026.
    "se": ("var", "variable rate"),
    # Poland, Czechia, Hungary and Romania (batch 14.3): fixed for over one and up to five years, the largest part of each one's new
    # housing loans over the last twelve months, by the ECB's amounts to 2026-10: 58, 90, 71 and 72 %.
    **{key: ("1-5", "fixed 1 to 5 years") for key in ("pl", "cz", "hu", "ro")},
}
# The currency the amounts are compared in when no master currency is chosen
# (--master, batch 30) and no base nation (decision 231, ``compare.compared_currency``): every nation's converted at
# the End's rate.
COMPARE_DEFAULT_CURRENCY = "USD"
# A nation's curve that is not of what the comparison's measure is of the others', named in brackets after the nation's in
# the legend, as each mortgage rate is: Mexico's interest, the federal government's alone (batch 14.3), South Africa's debt
# and interest, the national government's, the U.S. debt at market value, the states' and local governments' part of it at
# face value (batch 54.55), and the European Union's policy rate and the target taken from its 10-year yield, the euro
# area's (Terry, 2026-12-27; ``Nation.rates_area``).
COMPARE_IN_PART = {
    ("interest", "mx"): "federal", ("debt", "za"): "national", ("interest", "za"): "national",
    ("market", "us"): "state & local at face value",
    ("policy", "eu"): "euro area's rate", ("t10", "eu"): "euro area's target",
}
# Each nation's colour on the comparison chart: red for Canada and blue for
# the U.S., the first two of matplotlib's cycle as they are of the yields';
# purple for the UK, near-black for Germany, orange for France, green for Portugal, cyan for Italy, olive for Spain,
# brown for the Netherlands (batch 14.3), pink for Japan (decision 188), gold for Australia (decision 195), dark teal
# for Finland (decision 210: of the colours tried, the farthest from the others by CIEDE2000, 27 from the nearest,
# where the closest pair before it, Spain's and Australia's, is 16 apart), dark olive for Ireland (decision 211, chosen
# the same way: 27 from Portugal's, the nearest), burgundy for Denmark (decision 212: of those tried that a thin line
# shows well, the farthest, 21 from the Netherlands'), navy for Norway (decision 215, chosen the same way: 22 from the
# UK's, the nearest; the blue of its flag), periwinkle for South Korea (decision 260, chosen the same way, of the colours
# light enough to stand off the dark ones and dark enough for a thin line: 21 from Japan's and the U.S.', the nearest),
# ochre for India (decision 264, chosen the same way: 20 from the Netherlands', the nearest, 21 from France's; a light
# coral 20 from Japan's shows a thin line less well), raspberry for China (decision 271, chosen the same way: 20 from
# Denmark's, Japan's and Canada's, the nearest; a grey and a light coral, 3 and 1 farther, show a thin line less well),
# dark green for Mexico (batch 14.3, chosen the same way: 20 from Ireland's, the nearest, 21 from Finland's), sea green for
# South Africa (batch 14.3, chosen the same way: 18 from Italy's and Portugal's, the nearest; a light coral, 2 farther, shows a
# thin line less well, and a dark brown, as far, lies beside the Netherlands' and India's), that dark brown for Brazil
# (batch 14.3: 18 from the Netherlands', 19 from India's, the nearest; the light coral, 2 farther, is 16 from Canada's red as thin
# lines show the two, where the brown is 25), khaki for Switzerland (batch 14.3: 18 from Australia's, the nearest, and 17 from
# Australia's and India's as thin lines show them; the light coral, 2 farther, is 16 from Canada's red and the Netherlands' brown
# so, and a grey, as far, reads as a faded curve), ultramarine for Sweden (batch 14.3: 16 from the UK's, the nearest, thin or
# thick; a light coral, 3 farther, is 17 from Canada's red as a thin line), magenta for New Zealand (batch 14.3: 14 from China's,
# the nearest; a light rose, 2 farther, is too pale for a thin line, and the greys read as faded), maroon for Iceland (batch 14.3: 15 from Brazil's, the nearest, 17 from Canada's red), sage
# green for the European Union (batch 14.3: 15 from Finland's, the nearest, and 22 or more from those likeliest beside it, Canada's, the U.S.',
# the UK's, Germany's, France's, Italy's, Spain's, China's and Japan's; a slate blue, as far from the nearest, read as Germany's as a thin line), and four chosen
# together (batch 14.3), each far from all these and from the other three: petrol blue for Czechia, dusty rose for Hungary, 15 from the
# nearest, moss green for Poland, 12 from Spain's, Ireland's and Portugal's, 16 from the European Union's, and lavender for Romania, 12 from South Korea's and 14 from
# Japan's (two greys, 3 farther, read as each other, as Germany's and as a projection's as thin lines). A nation added later gets one.
COMPARE_COLOURS = {
    "cdn": "#d62728", "us": "#1f77b4", "uk": "#7b3fa0", "de": "#2b2b2b", "fr": "#ff7f0e", "pt": "#2ca02c", "it": "#17becf",
    "es": "#bcbd22", "nl": "#8c564b", "jp": "#e377c2", "au": "#d4a017", "fi": "#00695c",
    "ie": "#606000", "dk": "#800040", "no": "#002060", "kr": "#9080f0", "in": "#a06000", "cn": "#e00070", "mx": "#004000",
    "za": "#00b090", "br": "#603000", "ch": "#a09070", "se": "#1800f0", "nz": "#e000e0",
    "is": "#800000",
    "pl": "#789018", "cz": "#004860", "hu": "#d89090", "ro": "#a090c0",
    "eu": "#608060",
}
# The base nation (batch 26.3; Terry, 2026-11-12, decision 147: "a “Base
# nation” option ... One of the nations should be “on” by default"): drawn
# flat at 0, the others "% plus or minus around it". The U.S. by default, the
# comparison's amounts being in its dollar by default; a choice remembered as
# every choice is.
DEFAULT_BASE_NATIONS = ("us",)


def compare_spread(measure: str) -> tuple[str, str] | None:
    """The pair of yield terms a comparison measure is, a spread's (batch 54.5 (b)): "10y-2y" -> ("10y", "2y"); None for any other measure."""
    first, dash, second = measure.partition("-")
    return (first, second) if dash and first in YIELD_TERMS and second in YIELD_TERMS else None


def compare_kind(measure: str) -> str:
    """The kind of curve a comparison measure is (``COMPARE_OTHER_MEASURES``): "yield", "spread", "rate", "amount", "count", "index", "balance", "gap", "fx", "commodities", "shares" or "companies"."""
    if compare_spread(measure) is not None:
        return "spread"
    return "yield" if measure in YIELD_TERMS else COMPARE_OTHER_MEASURES[measure][0]


def compare_title(measure: str) -> str:
    """The phrase after the nations in a comparison chart's title: "10-Year Yields", "Policy Rates", "Population"; a made-up real rate's (batch 54.5) "10-Year Yields Less Target", "10-Year Yields Less Later Inflation"; a spread's (54.5 (b)) "10Y–2Y Spreads", as its legend names one."""
    pair = compare_spread(measure)
    if pair is not None:
        return f"{pair[0].upper()}–{pair[1].upper()} Spreads"
    if measure in MADE_UP_TERMS:
        return f"{YIELD_TERMS[MADE_UP_NOMINAL[measure]]} Yields {YIELD_TERMS[measure].split(' Yield ', 1)[1]}"
    return f"{YIELD_TERMS[measure]} Yields" if measure in YIELD_TERMS else COMPARE_OTHER_MEASURES[measure][1]


# Batch 54.3 (Terry, 2026-12-15, decision 216): the measures whose nations' total has a meaning, amounts that add up.
# Yields, rates, the price index, the exchange rates and anything per person or as % of GDP do not add; a balance of
# payments changes sign, so a share of the balances' total can be meaningless.
BASE_TOTAL_MEASURES = ("debt", "market", "gdp", "interest", "listed", "population")


def base_total_refusal(measure: str, relative: bool, per_capita: bool, own_revenue: bool = False) -> str | None:
    """Why the comparison of ``measure`` cannot be drawn as shares of the nations' total (batch 54.3), a clause to follow "Greyed because"; None where it can.

    ``relative`` and ``per_capita``: the comparison's -r and -p as they act on it. GDP is compared as an amount under
    -r (``compare.solo_config``) and the population under neither, so neither refuses them.
    """
    if measure in (COMPANIES_MEASURE, REAL_COMPANIES_MEASURE):  # the companies' total (14.0), which no -r or -p touches
        return None
    if measure not in BASE_TOTAL_MEASURES:
        return "a total has a meaning only for amounts that add up (debt, GDP, interest, the listed companies' value and the population), and the measure compared is not one"
    if measure == "population":
        return None
    if relative and measure != "gdp":
        return "shares of GDP do not add up across nations"
    if own_revenue and measure in REVENUE_MEASURES:
        return "percentages of each government's revenue do not add up across nations"
    if per_capita:
        return "amounts per person do not add up across nations"
    return None


# --listed (25.1; Terry, 2026-12-26: "the total value of a nations companies is good. Let's try it"): the market value of a
# nation's listed companies (``ratesplot.listed``), a column of one name for every nation, as the balance of payments' are. By
# residence, but for those whose accounts don't give it, theirs being by listing, on the nation's exchanges; Iceland has none.
LISTED_COLUMN = "Listed Companies' Value ($)"
LISTED_LABEL = "Listed Companies' Value"
LISTED_BY_LISTING = ("au", "kr", "in", "cn", "za", "br", "ch", "nz")
LISTED_NONE = ("is",)
# What the legend says after the label, in brackets, and the comparison after the nation's name.
LISTED_IN_BRACKETS = dict.fromkeys(LISTED_BY_LISTING, "by place of listing") | {"ie": "with multinationals seated there"}
COMPARE_IN_PART |= {("listed", key): words for key, words in LISTED_IN_BRACKETS.items()}


def listed_label(key: str) -> str:
    """The legend's name of the value of nation ``key``'s listed companies: "Listed Companies' Value (by place of listing)"."""
    words = LISTED_IN_BRACKETS.get(key)
    return LISTED_LABEL if words is None else f"{LISTED_LABEL} ({words})"


PAYMENTS_CREDITS_COLUMN = "TTM Credits ($)"
PAYMENTS_DEBITS_COLUMN = "TTM Debits ($)"
PAYMENTS_COLUMNS = (PAYMENTS_CREDITS_COLUMN, PAYMENTS_DEBITS_COLUMN)
# Credits less debits, taken where it is drawn: a nation's chart of TTM changes (54.46).
PAYMENTS_BALANCE_COLUMN = "TTM Balance ($)"
# Each pair's legend labels (credits, debits) and its phrase in the title.
PAYMENTS_LABELS = {
    "current": ("TTM Current Account Credits", "TTM Current Account Debits"),
    "trade": ("TTM Exports", "TTM Imports"),
}
# Each pair's balance, on the Compare tab (batch 47.4) and among a nation's TTM changes (54.46).
PAYMENTS_BALANCE_LABELS = {"current": "TTM Current Account Balance", "trade": "TTM Trade Balance"}
# "and" within the pair, as "Public Debt and Interest Outlays" is, since the
# title joins its phrases with commas and an ampersand.
PAYMENTS_TITLES = {
    "current": "TTM Current Account Credits and Debits",
    "trade": "TTM Exports and Imports",
}

# ---------------------------------------------------------------------------
# Chart styling and per-country metadata
# ---------------------------------------------------------------------------

YIELD_LINE_STYLE = {"linewidth": 1.2, "alpha": 0.9}
# A longer gap than this between a daily yield's values is drawn as a break in
# its line, and in a spread taken from it (plotting._broken_at_gaps, decision
# 203): longer than any weekend with holidays
# (FRED's and Valet's largest are 4 and 5 days, measured 2026-11-04). None is made before the quote of the moment, however late the source.
DAILY_YIELD_GAP = pd.Timedelta(days=10)
# A real yield (batch 13.3): its nominal term's colour (TERM_COLORS), so the
# real 10-year reads beside the nominal one, in long dashes; shorter dashes
# of the same colours are the mortgages'.
REAL_YIELD_STYLE = {"linestyle": (0, (6, 2))}
# A made-up real rate (batch 51.4 (b), decision 206): its nominal term's colour in short dashes, apart from the real
# yields' long ones and the mortgages' (matplotlib's "--", about 3.7 on and 1.6 off).
LESS_TARGET_STYLE = {"linestyle": (0, (2, 1.5))}
# The yield less later inflation (batch 51.6, decision 209): a dash and two dots, apart from the variable mortgage's
# dash and dot; from the first month whose term is not yet over, finer dots, the legend saying once what they are.
LESS_LATER_STYLE = {"linestyle": (0, (5, 1.3, 1, 1.3, 1, 1.3))}
YEARS_TO_COME_STYLE = {"linestyle": (0, (1, 1.2))}


def years_to_come_label(target: str, area: str = "") -> str:
    """The grey legend entry's words for a yield less later inflation where some of its term's years are still to come: "Years to come at the 2% target", "... at the 3% target, 2.5% from 2028" where its bank has set the next one (``targets.target_words``), or "... at the euro area's 2% target" where it is an ``area``'s (``Nation.rates_area``)."""
    whose = f"{area}'s " if area else ""
    now, comma, then = target.partition(", ")
    return f"Years to come at the {whose}{now} target{comma}{then}"


# The left axis's label (PlotConfig.left_axis_label): with the yields drawn,
# or else with only other rates on it (--policy, --mortgages).
YIELD_AXIS_LABEL = "Bond Yield (%)"
RATE_AXIS_LABEL = "Rate (%)"

# Each kind of series' type and timing (batch 42.1; Terry's item 1 of
# 2026-11-10, decision 125): how a series behaves between its observations
# and after its last, and what an observation's date stands for. Every
# series drawn, and every one added later, has its kind here.
#
# Three types:
# - set by announcement: a policy rate, and the rates that follow it (the
#   prime rates, the UK tracker): the value in force each day, held until the
#   next announcement; known, not forecast.
# - market: bond yields, real yields, spreads, the surveyed mortgage rates,
#   the market's overnight rate; later exchange rates and stock indexes: not
#   filled in between observations, and not projected (fresher figures come
#   from the quotes).
# - smooth: debt, GDP, interest, the balance of payments, the population, the
#   price index and the inflation rate taken from it: filled in between
#   observations (42.2) and projected past the last (--projections).
# The fourth combination, projected but not filled in, can't occur: two known
# points on either side pin a value down at least as well as one point
# projected ahead. A series filled in but not projected needs no type of its
# own: a switch of its own turns its projection off (43.2).
#
# The timing, a property of its own: a moment (debt at a quarter's end, a
# day's closing yield, a population estimate) or a period, named by its
# length (a month's price index, a week's or a month's surveyed rate, the
# day an overnight rate is paid for). A sum over a window ending at its date
# (the TTM sums; a year's figure in the older history) is a period, the
# window's, dated by its last day (``frames.at_quarter_end``; 42.3).
#
# Before batch 42 the timing showed only in the drawing: steps for a value
# held across its period or to the next announcement (decision 44). One
# drawing that rule doesn't give is kept by ``held``: a moment drawn held to
# the next observation, in steps (debt, as drawn before 42.2). The population,
# a moment too, is drawn through its points, as -p divides by it
# (``measures.population_on``).
SET_BY_ANNOUNCEMENT = "set by announcement"
MARKET = "market"
SMOOTH = "smooth"
SERIES_TYPES = (SET_BY_ANNOUNCEMENT, MARKET, SMOOTH)
# A period's names: a day, a week, a month, a quarter's flow, a year's, and a
# sum over the twelve months its date ends.
PERIODS = ("day", "week", "month", "quarter", "year", "12 months")


@dataclass(frozen=True)
class SeriesKind:
    """One kind of series' type and timing (``SERIES_KINDS``; batch 42.1)."""

    type: str  # one of SERIES_TYPES
    period: str | None = None  # one of PERIODS; None: a moment
    # A moment drawn held to the next observation, in steps (see above); a
    # period's value and a set rate are always held.
    held: bool = False
    # A market value (25.1): filled in between its observations as a debt is, but carried on past the last
    # by its nation's share prices (``latest.project_to_now``), a price having no pace.
    priced: bool = False

    def __post_init__(self) -> None:
        assert self.type in SERIES_TYPES, self.type
        assert self.period is None or self.period in PERIODS, self.period
        assert not self.held or self.period is None, "a period's value is held whatever ``held`` says"

    @property
    def filled_in(self) -> bool:
        """True for a series filled in between its observations (42.2): a smooth one."""
        return self.type == SMOOTH

    @property
    def projected(self) -> bool:
        """True for a series projected past its last observation (--projections): a smooth one."""
        return self.type == SMOOTH

    @property
    def is_debt(self) -> bool:
        """True for a debt, at any level, gross or net: a smooth series held at each moment's figure to the next (54.25), and no market value (25.1)."""
        return self.type == SMOOTH and self.held and not self.priced

    @property
    def in_steps(self) -> bool:
        """True for a series drawn in steps, each value held across its period, to the next announcement or (``held``) to the next observation."""
        return self.type == SET_BY_ANNOUNCEMENT or self.period is not None or self.held

    @property
    def drawstyle(self) -> dict:
        """Its line's drawing, merged into its style: steps, or nothing (matplotlib's straight segments)."""
        return {"drawstyle": "steps-post"} if self.in_steps else {}


# Each kind, by the key its curve's style or ``RateCurve.holds`` names it by.
# The mortgage rates by nation, as each nation's are surveyed: the U.S.' (the
# Freddie Mac survey) and Canada's posted rates weekly, before them Canada's
# monthly CMHC rate; the UK's quoted rates and Germany's rates on new loans
# monthly averages. The levels of debt and interest (``debt_f`` ...) take the
# aggregate's kind (below, with their styles).
SERIES_KINDS = {
    # The yield axis.
    "yield": SeriesKind(MARKET),  # a day's closing yield, or the day's quote (--cur)
    # A monthly figure before a term's daily ones begin: Canada's to 2001, the
    # UK's monthly averages, Germany's month-end values, each drawn across its month.
    "yield_monthly": SeriesKind(MARKET, "month"),
    "real_yield": SeriesKind(MARKET),
    "spread": SeriesKind(MARKET),
    "policy": SeriesKind(SET_BY_ANNOUNCEMENT),
    "policy_monthly_average": SeriesKind(MARKET, "month"),  # the fed funds rate before its target (1982-09)
    "policy_market": SeriesKind(MARKET, "day"),  # the rate paid for one night, held across its day
    "prime": SeriesKind(SET_BY_ANNOUNCEMENT),
    "tracker": SeriesKind(SET_BY_ANNOUNCEMENT),
    "mortgage_us": SeriesKind(MARKET, "week"),
    "mortgage_cdn": SeriesKind(MARKET, "week"),
    "mortgage_cdn_history": SeriesKind(MARKET, "month"),
    "mortgage_uk": SeriesKind(MARKET, "month"),
    "mortgage_de": SeriesKind(MARKET, "month"),
    "mortgage_fr": SeriesKind(MARKET, "month"),
    "mortgage_pt": SeriesKind(MARKET, "month"),
    "mortgage_it": SeriesKind(MARKET, "month"),
    "mortgage_es": SeriesKind(MARKET, "month"),
    "mortgage_nl": SeriesKind(MARKET, "month"),
    "mortgage_fi": SeriesKind(MARKET, "month"),
    "mortgage_ie": SeriesKind(MARKET, "month"),
    "mortgage_dk": SeriesKind(MARKET, "month"),
    "mortgage_no": SeriesKind(MARKET, "month"),
    "mortgage_in": SeriesKind(MARKET, "month"),
    "mortgage_mx": SeriesKind(MARKET, "month"),
    "mortgage_br": SeriesKind(MARKET, "month"),
    "mortgage_ch": SeriesKind(MARKET, "month"),  # at the month's end, drawn across it as Germany's month-end yields are
    "mortgage_se": SeriesKind(MARKET, "month"),
    "mortgage_pl": SeriesKind(MARKET, "month"),
    "mortgage_cz": SeriesKind(MARKET, "month"),
    "mortgage_hu": SeriesKind(MARKET, "month"),
    "mortgage_ro": SeriesKind(MARKET, "month"),
    "inflation": SeriesKind(SMOOTH, "month"),  # a month's 12-month rise, taken from the price index
    # The right axis: stocks are moments, flows the sums of their windows.
    "debt": SeriesKind(SMOOTH, held=True),
    "federal_debt": SeriesKind(SMOOTH, held=True),
    "net_debt": SeriesKind(SMOOTH, held=True),
    "market_debt": SeriesKind(SMOOTH, held=True),
    "second_debt": SeriesKind(SMOOTH, held=True),
    # Market value over face value, compared (batch 54.55): a moment, each quarter's end, but as a price is: joined by
    # straight lines, neither filled in by the day nor carried on past the last quarter known.
    "market_over_face": SeriesKind(MARKET),
    "gdp": SeriesKind(SMOOTH, "12 months"),
    "interest": SeriesKind(SMOOTH, "12 months"),
    "central_interest": SeriesKind(SMOOTH, "12 months"),  # South Korea's before 2007 (decision 260), China's before 2018
    "listed": SeriesKind(SMOOTH, held=True, priced=True),  # the listed companies' value at a quarter's or a year's end (25.1)
    # Never drawn: what debt and interest are a percentage of under --own-revenue (batch 58.1, ``revenue``).
    "own_revenue": SeriesKind(SMOOTH, "12 months"),
    "payments_credits": SeriesKind(SMOOTH, "12 months"),
    "payments_debits": SeriesKind(SMOOTH, "12 months"),
    "payments_balance": SeriesKind(SMOOTH, "12 months"),
    # The extra axis.
    "price_index": SeriesKind(SMOOTH, "month"),
    "population": SeriesKind(SMOOTH),
    "density": SeriesKind(SMOOTH),  # the population's, over a land area (batch 54.6)
    # An exchange rate (--fx, batch 14.2): a day's rate, or before FRED's daily rates a month's or a year's
    # average, each held to the next.
    "fx": SeriesKind(MARKET, held=True),
    # A nation's share prices (batch 57): an index's average over a month.
    "shares": SeriesKind(MARKET, "month"),
    # A company's market value (14.0): at a quarter's end, a price at a moment. Joined by straight lines with Daily values, held in
    # steps without, as debt is; no figure is filled in between two, so the read-out and an exported file hold the quarters' alone.
    "companies": SeriesKind(MARKET, held=True),
    # Of a share of it (14.1): its price then, and what it earned and took in over the twelve months to the end of each of the company's
    # own quarters, drawn as its value is: a company's results have no pace to be filled in or carried on by.
    "company_price": SeriesKind(MARKET, held=True),
    "company_earnings": SeriesKind(MARKET, "12 months"),
    "company_revenue": SeriesKind(MARKET, "12 months"),
}


def _one_drawstyle(*keys: str) -> dict:
    """The drawing shared by the kinds ``keys``, for a style they share (the mortgage rates')."""
    drawings = {tuple(SERIES_KINDS[key].drawstyle.items()) for key in keys}
    assert len(drawings) == 1, keys
    return SERIES_KINDS[keys[0]].drawstyle


# The yields' styles, above, are a day's figures drawn straight; their
# monthly figures take "yield_monthly"'s steps where they are drawn
# (``plotting.add_stepped_yield_lines``).
assert not SERIES_KINDS["yield"].drawstyle and not SERIES_KINDS["real_yield"].drawstyle


# --policy (ratesplot.rates): a step line, as a policy rate holds until it is
# changed; dark brown, a colour no yield term has, a little thicker than the
# yields so it reads as the anchor of the curve. (Dark gold at first: on
# real data it was hard to tell from the 2-year's orange where they cross;
# Terry chose dark brown, 2026-10-06.)
POLICY_RATE_STYLE = {"color": "#5c4033", "linewidth": 1.8} | SERIES_KINDS["policy"].drawstyle
# --policy:LIST (batch 9.1; Terry, decision 27, 2026-10-13): each central
# bank's official rate ("target", the default) and the market's overnight rate
# around it ("market": the effective fed funds rate, CORRA, SONIA, €STR), which
# moves day to day (the "jitter" Terry asked about, 2026-10-12). Every nation
# has both. The market rate alone is drawn as the policy rate was before
# (POLICY_RATE_STYLE); with the target, thin and pale beside the target's
# steps: the policy brown at 60 % on white, given as a colour of its own, not
# as transparency, since the end labels take a hidden line of a curve's colour
# and dashes for a piece of it (``endlabels._curve_end``), and the target's
# band has one.
POLICY_TERMS = ("target", "market")
DEFAULT_POLICY_TERMS = ("target",)
POLICY_MARKET_STYLE = POLICY_RATE_STYLE | {"color": "#9d8c85", "linewidth": 0.8} | SERIES_KINDS["policy_market"].drawstyle
# The U.S. target range (from 2008-12-16) is drawn as a band between its two
# limits, each a step line in the policy rate's style, shaded between them.
POLICY_BAND_ALPHA = 0.25
# --inflation (batch 13.1; Terry asked 2026-10-12, planned 2026-10-14): each
# nation's 12-month rise in consumer prices, on the yield axis, dotted in a
# colour of its own (the plan's words): deep pink, which no yield term, policy
# rate, mortgage or spread has, the default yields being blue, orange, green,
# red and purple and the policy rate brown. Monthly steps, each month's rise
# across its own month, as an observed value is drawn (decision 44); a little
# thicker than the yields, so the dots read.
INFLATION_STYLE = {"color": "#ff1493", "linewidth": 2.0, "linestyle": ":"} | SERIES_KINDS["inflation"].drawstyle
# --cpi[:sa] (batch 13.4): the consumer price index on an axis of its
# own, in the inflation curve's deep pink, solid, so the two read as one
# measure (a slope of the index is the rise the inflation curve shows), and
# as thick as the right-axis curves it is listed with. Monthly steps, each
# month's index across its own month, as an observed value is drawn
# (decision 44).
PRICE_INDEX_STYLE = {"color": "#ff1493", "linewidth": 2.5} | SERIES_KINDS["price_index"].drawstyle
# The index drawn (--cpi[:sa]): its legend label, title phrase
# and axis label, and its unit in Export chart's data, which names each nation's base as its
# statistics office states it (``PRICE_INDEX_BASES``).
PRICE_INDEX_LABEL = "Consumer price index"
PRICE_INDEX_ADJUSTED_LABEL = "Consumer price index, seasonally adjusted"
PRICE_INDEX_TITLE = "Consumer Price Index"
PRICE_INDEX_ADJUSTED_TITLE = "Seasonally Adjusted Consumer Price Index"
PRICE_INDEX_AXIS_LABEL = "Consumer Price Index ({base}, Log Scale)"
PRICE_INDEX_BASES = {
    "us": "1982-84 = 100", "cdn": "2002 = 100", "uk": "2015 = 100", "de": "2020 = 100", "fr": "2025 = 100", "pt": "2025 = 100",
    "it": "2025 = 100", "es": "2025 = 100", "nl": "2025 = 100", "jp": "2020 = 100", "au": "Sep 2025 = 100",
    "fi": "2025 = 100", "ie": "2025 = 100", "dk": "2025 = 100",
    "no": "2025 = 100", "kr": "2020 = 100", "in": "2024 = 100", "cn": "2010 = 100", "mx": "2nd half of Jul 2018 = 100",
    "za": "2010 = 100", "br": "Dec 1993 = 100", "ch": "Dec 2025 = 100",
    "se": "2025 = 100",
    "nz": "Q2 2017 = 100",
    "is": "2010 = 100",
    "pl": "2025 = 100", "cz": "2025 = 100", "hu": "2025 = 100", "ro": "2025 = 100",
    "eu": "2025 = 100",
}
# The nations whose statistics office publishes a seasonally adjusted index
# (--cpi:sa): every nation but the UK and France (Eurostat's harmonised index,
# batch 14.3, is unadjusted).
SEASONALLY_ADJUSTED_NATIONS = ("us", "cdn", "de")
# --population (batch 13.5, decision 43): each nation's population on the same
# extra axis, in dark goldenrod, which no other curve has, as thick as the
# right-axis curves it is listed with. Not steps: an estimate is a count on one
# date, not a value held across a period, and between two of them -p divides by
# a straight line on the log scale (``measures.population_on``), which this is.
POPULATION_STYLE = {"color": "#b8860b", "linewidth": 2.5} | SERIES_KINDS["population"].drawstyle
POPULATION_LABEL = "Population"
POPULATION_TITLE = "Population"
POPULATION_AXIS_LABEL = "Population (Persons, Log Scale)"
# The population density compared (batch 54.6): the Compare tab's alone, drawn as the population is.
DENSITY_LABEL = "Population Density"
DENSITY_AXIS_LABEL = "Population Density (Persons per km² of Land, Log Scale)"
# --fx (batch 14.2; Terry asked 2026-10-06): the exchange rates of the other
# ticked nations' currencies against the chart's own, as units of each per
# unit of the chart's currency ("CAD per USD" on the U.S. chart; decision 230,
# Terry, 2026-12-18: "it should be <tab-currency> per USD", the way up 54.2
# had drawn reversed), on a log axis of their own, each as quoted (batch 54.2;
# Terry, 2026-12-15: "show the absolute other-nation/tab-nation exchange
# rates, not normalized to 100 at the start of the time window"), so with two
# or more the axis reads "Units of Each Currency per USD (Log Scale)". A line
# rising is that currency losing value against the chart's. From 14.2 to 54.2
# two or more were each set to 100 on its first date drawn, since the rates
# differ widely (157 yen against 0.75 pounds per dollar): the Compare tab's
# exchange rates are (54.1). Under a master currency the master is the
# reference on every chart but its own, which draws one line, the chart's
# currency per unit of the master (``PlotConfig.fx_reference``). Each currency in a colour no other curve has (the comparison
# chart's colours for the nations are the default yields' blue, red and
# purple; the Canadian dollar's first try, chocolate, was too near the 2-year
# yield's orange), thinner than the amounts, a day's rate being jagged; held to
# the next rate, in steps, so an older month's or year's average spans its period.
FX_COLOURS = {
    "USD": "#008b8b", "CAD": "#283593", "GBP": "#a0336e", "EUR": "#5b6c2f", "JPY": "#b22222",  # the yen: firebrick (14.3)
    "AUD": "#b8860b",  # the Australian dollar: dark goldenrod (decision 195)
    "DKK": "#204040",  # the Danish krone: dark slate (decision 212)
    "NOK": "#a0a0e0",  # the Norwegian krone: lavender (decision 215, chosen as the Danish krone's was)
    "KRW": "#e08080",  # the won: light coral (decision 260, chosen as the krone's was: 24 from the nearest, silver's)
    "INR": "#00c080",  # the rupee: emerald (decision 264, chosen as the won's was: 24 from the nearest, the U.S. dollar's)
    "CNY": "#20a0e0",  # the yuan: sky blue (decision 271, chosen as the won's was: 22 from the nearest, the krone's)
    "MXN": "#604000",  # the peso: brown (batch 14.3, chosen as the won's was: 22 from the nearest, the euro's)
    "ZAR": "#e020e0",  # the rand: magenta (batch 14.3, chosen as the won's was: 21 from the nearest, the pound's)
    "BRL": "#80a000",  # the real: olive green (batch 14.3, chosen as the won's was: 21 from the nearest, the euro's)
    "CHF": "#606080",  # the Swiss franc: slate (batch 14.3, chosen as the won's was: 18 from the nearest, the Canadian dollar's)
    "SEK": "#004000",  # the Swedish krona: dark green (batch 14.3, chosen as the won's was: 18 from the nearest, the euro's)
    "NZD": "#e06000",  # the New Zealand dollar: orange (batch 14.3, chosen as the won's was: 18 from the nearest, the Australian dollar's)
    "ISK": "#600020",  # the Icelandic króna: burgundy (batch 14.3, chosen as the won's was: 17 from the nearest, the pound's)
    # The złoty: purple, the koruna: brown, the forint: blue, the leu: pink (batch 14.3, four chosen together: 15 from the nearest).
    "PLN": "#780090", "CZK": "#906048", "HUF": "#0060f0", "RON": "#f078c0",
    "XAU": "#e6a800",  # gold and silver (54.14): their own, brighter than the Australian dollar's goldenrod; a commodity's chart's one line too (54.44)
    "XAG": "#8a8a8a",
    # Platinum and palladium (11.6), chosen together the same way, 16 from the nearest: their own light greys are 11 from silver's.
    "XPT": "#0c3c60", "XPD": "#545448",
    # The energy prices (56.2), five chosen together, as the four above were.
    "WTI": "#006048", "BRT": "#9000f0", "GSL": "#f09060", "DSL": "#18c000", "HHG": "#30c0d8",
    # The monthly ones (11.5), seven chosen together the same way: 13 from the nearest.
    "CPR": "#603048", "WHT": "#c0a878", "RIC": "#60c0a8", "SOY": "#006078", "MAZ": "#f03060", "EUG": "#0078d8", "LNG": "#9060c0",
    # Twelve more (14.12), chosen together, far from the other commodities first, which the comparison draws side by side (56.3): 13 from the nearest.
    "ALU": "#aabbbb", "NKL": "#668877", "ZNC": "#88bbff", "LED": "#dd99ff", "TIN": "#ccaabb", "IRO": "#aa4400",
    "COA": "#663322", "COF": "#887744", "COC": "#996677", "SUG": "#bbbb00", "CTN": "#008844", "BEE": "#ff3322",
    # Alberta's two (56.10), chosen the same way, 14 from the nearest, and 18 or more from the other oils and gases, beside which they are compared.
    "WCS": "#993344", "AEC": "#dd3399",
} | COMPANY_COLOURS
# FRED's first day of the peso's rate (DEXMXUS); before it Banco de México's own (``fx._older``).
PESO_RATE_ON_FRED_FROM = pd.Timestamp("1993-11-08")
FX_STYLE = {"linewidth": 1.5} | SERIES_KINDS["fx"].drawstyle
FX_LABEL = "{other} per {reference}"  # the other currency's units per unit of the reference (decision 230)
FX_TITLE = "Exchange Rate"
FX_TITLE_MANY = "Exchange Rates"
FX_AXIS_LABEL = "{other} per {reference} (Log Scale)"
FX_AXIS_LABEL_EACH = "Units of Each Currency per {reference} (Log Scale)"
# On a commodity's chart, or against one (54.13, 54.14): "per Troy Ounce of Gold", "per Barrel of WTI".
FX_PER_UNIT = "{unit} of {commodity}"
# Each at 100 on its first date drawn, as --fx drew two or more from 14.2 to 54.2: the Compare tab's (54.1).
FX_AXIS_LABEL_REBASED = "Exchange Rates ({base} = 100, Log Scale)"
# The base where the currencies' first dates drawn differ (one beginning
# after the Start: the euro's rate in 1948).
FX_REBASED_EACH = "First Date"
# Adjusted for inflation (--fx:real and --compare:rfx, 54.54; ``real_fx``): the axis, the title, and each line's name, all
# saying so, and at which month's prices as the amounts' do ("Aggregate Public Debt at 2026-09 Prices"). The month is left
# out of the comparison's, each line being at 100 on its first date there, where the prices it is written at cancel.
FX_REAL_TITLE = "Inflation Adjusted {title} at {month} Prices"
FX_REAL_AXIS_LABEL = "Inf. Adj. {other} per {reference} at {month} Prices (Log Scale)"
FX_REAL_AXIS_LABEL_EACH = "Inf. Adj. Units of Each Currency per {reference} at {month} Prices (Log Scale)"
FX_REAL_AXIS_LABEL_REBASED = f"Inf. Adj. {FX_AXIS_LABEL_REBASED}"
FX_REAL_LABEL = "{rate} at {month} prices"
FX_REAL_LABEL_REBASED = "{rate}, inf. adj."
# The commodities' prices compared (56.3), each line at 100 on the first date drawn that all of them have: "in USD", "in Troy Ounces of Gold".
COMMODITIES_AXIS_LABEL = "Commodity Prices in {unit} ({base} = 100, Log Scale)"
# The share-price indexes (batch 57), each line at 100 on the first date drawn that all of them have.
SHARES_STYLE = {"linewidth": 1.5} | SERIES_KINDS["shares"].drawstyle
SHARES_TITLE = "Share Price Index"
SHARES_LABEL = "{name} in {unit}"  # "Canadian shares in CAD", "Canadian shares in oz Gold"
SHARES_REAL_LABEL = "{label}, inf. adj."
# The latest day of a month a daily index may begin on and have the month whole: the first close of a year has come by the 4th.
FIRST_CLOSE_BY = 4
SHARES_AXIS_LABEL = "Share Prices ({base} = 100, Log Scale)"
SHARES_AXIS_LABEL_IN = "Share Prices in {unit} ({base} = 100, Log Scale)"
# On its nation's own chart (--stocks, batch 25): a spring green, of those tried one of the farthest (CIEDE2000) from
# everything that chart can draw beside it, 20 from the 5-year yield's green, the nearest; a nation's colour on the Compare tab is a
# yield's here. As thick as a monthly line wants to be beside the amounts' thick ones.
NATION_SHARES_STYLE = {"color": "#00dc78", "linewidth": 2.0}
# The companies' market values (14.0): worked out, price times shares, at each quarter's end. What a company was worth before its listing
# is an estimate from what its shares were sold or valued at, dashed (Terry, 2026-12-29: "a way to estimate their enterprise value prior to
# IPO as a dashed line"), and so named wherever it is written.
COMPANY_STYLE = {"linewidth": 1.8}
COMPANY_BEFORE_STYLE = {"linewidth": 1.8, "linestyle": (0, (4, 2.5))}
COMPANY_ALONE_STYLE = {"marker": "o", "markersize": 5.0}  # a line with one figure to show (``plotting.show_alone``)
COMPANY_TITLE = "Market Value"
COMPANY_LABEL = "{name} market value in {unit}"  # "Nvidia market value in CAD"
COMPANY_REAL_LABEL = "{label} at {month} prices"
COMPANY_BEFORE_LABEL = "{label}, before listing, estimated"
COMPANY_AXIS_LABEL = "Market Value in {unit} (Log Scale)"
COMPANY_AXIS_LABEL_EACH = "Market Value in Each Currency (Log Scale)"
# Under "Also treat as currency" a value in other companies ("1.15" of them), and one in ounces or barrels, has an axis of its own beside
# the one in money, which is trillions away: on one axis each line would be flat.
COMPANY_AXIS_IN = {"companies_goods": ("Market Value in {unit} (Log Scale)", "Market Value in Each Commodity (Log Scale)"), "companies_firms": ("Market Value in {unit} (Log Scale)", "Market Value in Each Company (Log Scale)")}
COMPANY_REAL_AXIS_LABEL = "Inf. Adj. Market Value in {unit} at {month} Prices (Log Scale)"
COMPANY_REAL_AXIS_LABEL_EACH = "Inf. Adj. Market Value in Each Currency at {month} Prices (Log Scale)"


class CompanyShareCurve(NamedTuple):
    """One of the curves of a company's share (14.1), beside its market value on its own chart."""

    measure: str  # as ``companies.per_share`` names it
    field: str  # the PlotConfig field that draws it
    kind: str  # its key of ``SERIES_KINDS``
    words: str  # in its legend's name: "Nvidia share price in USD"
    title: str  # in the chart's title, with others "Earnings & Revenue per Share"
    axis: str  # in its axis's label
    colour: str
    linear: bool = False  # on a linear axis of its own, the left one beside another curve


# Terry, 2026-12-26: "for drawing just curves, ‘Share price’, ‘Earnings per share’, and ‘Revenue per share’ may be selectable as well."
# The price and the revenue are on one log axis, a gap between them the price paid for a dollar of revenue; the earnings on a linear one,
# which can show a loss. The three colours are 15 or more (CIEDE2000) from every company's and from the main currencies', and dark enough for an axis's labels.
COMPANY_SHARE_CURVES = (
    CompanyShareCurve("price", "company_price", "company_price", "share price", "Share Price", "Share Price", "#001818"),
    CompanyShareCurve("revenue", "company_revenue", "company_revenue", "TTM revenue per share", "Revenue per Share", "TTM Revenue per Share", "#00a878"),
    # Last, so that the left axis is its where another curve has the right one.
    CompanyShareCurve("earnings", "company_earnings", "company_earnings", "TTM earnings per share", "Earnings per Share", "TTM Earnings per Share", "#d87890", linear=True),
)
COMPANY_PER_SHARE = " per Share"  # said once in a title that names two of them: "Revenue & Earnings per Share"
COMPANY_SHARE_LABEL = "{name} {words} in {unit}"  # "Nvidia TTM earnings per share in USD"
COMPANY_SHARE_AXIS = "{names} in {unit}"  # "Share Price & TTM Revenue per Share in USD (Log Scale)"
COMPANY_SHARE_REAL_AXIS = "Inf. Adj. {names} in {unit} at {month} Prices"
# --mortgages (ratesplot.rates): the terms, as written on the command line ->
# the countries that have them and the yield term whose colour they take (None:
# no yield of that term, so a colour of their own, MORTGAGE_OWN_COLORS). In
# this order on the chart. "5v" is Canada's 5-year variable rate; "prime" each
# country's banks' prime rate: Canada's chartered banks', which Canadian
# variable-rate mortgages are priced from (Terry, 2026-10-06: the 3-year and
# 6-month variable mortgages are popular in Canada, and have no series of
# their own; prime in their place), and since batch 9.4 the U.S. banks' prime
# loan rate, which prices home-equity lines (Terry, 2026-10-08), and South
# Africa's banks' prime lending rate, which home loans are priced from there too
# (batch 14.3), its one term, ticked at the start. One term for all, as "10" is
# each country's 10-year yield: --mo:prime draws each chart's own prime rate.
MORTGAGE_TERMS = {
    "30": (("us",), "30y"),
    # Mexico's too (batch 14.3): the mean of the rates lenders offer on a 15-year loan at a fixed rate, Banco de México's,
    # monthly from 2004-12, none missing, ticked at the start; its legend says that they are offers.
    "15": (("us", "mx"), None),
    "5": (("cdn",), "5y"),
    # The 3-year yield's colour (batch 9.3), which is the colour the 3-year
    # mortgage had as its own before Canada had a 3-year yield.
    "3": (("cdn",), "3y"),
    "1": (("cdn",), "1y"),
    "5v": (("cdn",), "5y"),
    "prime": (("cdn", "us", "za"), None),
    # The UK (batch 3): the Bank of England's quoted rates for new loans at
    # 75 % loan to value, fixed for 2, 3 or 5 years, and the standard
    # variable rate (SVR) a fixed rate reverts to. Written with an "f" so
    # they are not Canada's 5 and 3 (posted rates of other lenders).
    # Switzerland's too (batch 14.3), and its 10-year: the mean of the rates the banks publish for a new loan fixed for 2, 3,
    # 5 or 10 years, the Swiss National Bank's, at each month's end from 2007-12, none missing; its legends say that they are
    # published, not paid. The 10-year ticked at the start.
    "2f": (("uk", "ch"), "2y"),
    "3f": (("uk", "ch"), "3y"),
    "5f": (("uk", "ch"), "5y"),
    "10f": (("ch",), "10y"),
    "svr": (("uk",), None),
    # The UK tracker (batch 9.5, Terry's decision 26): Bank Rate plus a
    # margin (``MORTGAGE_MARGINS``), from 1997, when the Bank of England's
    # quoted tracker rate begins (``rates.UK_TRACKER_FROM``).
    "tracker": (("uk",), None),
    # Germany (batch 4): the MFI interest rates on new housing loans to
    # households (ECB), by initial rate fixation: over 1 and up to 5 years,
    # over 5 and up to 10, over 10. Named by the band, as the statistics
    # are; coloured as the yield of the band's top (the 20-year for over 10).
    # France, Portugal, Italy, Spain, the Netherlands and Finland (batch 14.3): the same three bands of the same
    # statistics. Ireland (decision 211): the first two; the ECB has no Irish rate for over 10 years. Denmark (decision
    # 212): all three, its loans in kroner.
    # Sweden (batch 14.3): the first two, from 2005-08; the ECB's rate for over 10 years ended in 2010-07.
    # Czechia and Hungary (batch 14.3): all three, their loans in koruny and forints. Poland and Romania: the first alone, what most of
    # their borrowers take, ticked at the start as in the other two; ⚠ Poland's has no figure in 63 of the 64 months from 2016-01 to 2021-04. Over 5
    # years Poland's have none in five months of six since 2016, and Romania's of 5 to 10 years ended in 2023-08.
    "1-5": (("de", "fr", "pt", "it", "es", "nl", "fi", "ie", "dk", "se", "pl", "cz", "hu", "ro"), "5y"),
    "5-10": (("de", "fr", "pt", "it", "es", "nl", "fi", "ie", "dk", "se", "cz", "hu"), "10y"),
    "over10": (("de", "fr", "pt", "it", "es", "nl", "fi", "dk", "cz", "hu"), "20y"),
    # Norway (batch 14.3, decision 215): its own bands, Statistics Norway's table 10748, new loans secured on dwellings
    # to households by the period the rate is fixed for: 1 to 3 years, 3 to 5 years, over 5 years, each from 2013-12,
    # none missing (measured 2026-12-15). Coloured as the yield of the band's top, over 5 years the 10-year's.
    "1-3": (("no",), "3y"),
    "3-5": (("no",), "5y"),
    "over5": (("no",), "10y"),
    # Portugal's variable rate (batch 14.3, decision 175): the same statistics' band of a variable rate or a fixation
    # of up to one year (the ECB's F), complete from 2000-01, where Portugal's fixed bands miss 57 months and jump by
    # up to 8.7 points before 2013 (measured 2026-11-22). Coloured as the yield of its top, the 1-year, as the bands
    # are; drawn dash-dotted, as a variable rate. Germany's and France's too since 9.8 (Terry, 2026-11-22: "Yes, add
    # var"; decision 176), offered beside their fixed bands, not ticked at the start: each complete from 2000-01, its
    # largest month-to-month change 0.69 points, the ECB's estimates to 2002-12 as their fixed bands' are. Italy's
    # the same way (decision 177): complete from 2000-01, its largest month-to-month change 0.81 points. Spain's
    # (decision 180): complete from 2000-01, its largest month-to-month change 0.86 points, ticked at the start. The
    # Netherlands' (decision 182): complete from 2000-01, its largest month-to-month change 0.58 points, offered.
    # Finland's (decision 210): complete from 2000-01, its largest month-to-month change 0.91 points, ticked at the start.
    # Ireland's (decision 211): complete from 2000-01, its largest 0.63 points, ticked at the start beside 1-5.
    # Denmark's (decision 212): complete from 2003-01, its largest 1.94 points (2014-12), offered.
    # Norway's (decision 215): its floating rate (fixed for up to 3 months), Statistics Norway's, from 2013-12, none
    # missing, ticked at the start.
    # Switzerland's (batch 14.3): the rate the banks publish for a loan at a variable rate, their mean, from 1980-01, none
    # missing, offered: it follows neither the policy rate nor the market closely.
    # Sweden's (batch 14.3): from 2005-08, none missing, its largest month-to-month change 1.66 points (2008-12), ticked at the
    # start.
    # Poland's, Czechia's, Hungary's and Romania's (batch 14.3): offered beside what they are fixed for.
    "var": (("de", "fr", "pt", "it", "es", "nl", "fi", "ie", "dk", "no", "ch", "se", "pl", "cz", "hu", "ro"), "1y"),
    # India (batch 14.3, decision 264): the scheduled commercial banks' weighted average rate on fresh rupee loans
    # sanctioned for housing, whatever period it is fixed for (most float), from 2020-04, none missing. A colour of its own.
    # Brazil's too (batch 14.3): the mean rate of every new loan to persons for housing, its central bank's, from 2011-03,
    # none missing, mostly lent at regulated rates. Each ticked at the start.
    "new": (("in", "br"), None),
}
DEFAULT_MORTGAGE_TERMS = ("30", "5")
# The terms drawn plus a margin in points, each with a box beside its tick
# (batch 9.4, the prime rate; batch 9.5, the UK tracker): term -> the
# PlotConfig field holding the margin. The options, the controls and the
# drawing take them from here.
MORTGAGE_MARGINS = {"prime": "prime_margin", "tracker": "tracker_margin"}
# The tracker's margin by default, in points over Bank Rate (Terry, decision
# 26): about the Bank of England's quoted lifetime tracker less Bank Rate at
# its end (IUMBV24, 1.71 in 2025-03, its last month; median 1.68 in
# 2022-2025, 0.99 in 1997-2007, 2.44 in 2010-2019; measured 2026-10-21).
DEFAULT_TRACKER_MARGIN = 1.75
# The legend lists each nation's mortgage terms longest first, then its
# variable and prime rates, as it lists the yields longest first (batch 17.2,
# Terry 2026-10-15: "this would echo the vertical placement of the curves");
# they are drawn, and written on the command line, in MORTGAGE_TERMS' order.
MORTGAGE_LEGEND_ORDER = (
    "30", "15", "5", "3", "1", "5v", "prime", "10f", "5f", "3f", "2f", "svr", "tracker", "over10", "5-10", "1-5", "over5", "3-5", "1-3", "var", "new",
)
assert sorted(MORTGAGE_LEGEND_ORDER) == sorted(MORTGAGE_TERMS)
# The SVR has the prime rate's colour, a variable base rate as it is; the
# tracker the policy rate's brown, Bank Rate plus a margin as it is. (The
# 3-year mortgages, Canada's and the UK's, had dark slate here, #2f4f4f,
# until the 3-year yield took that colour in batch 9.3; they take the
# 3-year's colour now, as the other terms take theirs.)
# India's and Brazil's rate on new housing loans has the U.S. 15-year's olive, which no Indian or Brazilian yield has.
MORTGAGE_OWN_COLORS = {"15": "#556b2f", "prime": "#696969", "svr": "#696969", "tracker": POLICY_RATE_STYLE["color"], "new": "#556b2f"}
# Dashed steps (a posted or surveyed rate holds until the next), thinner than
# the policy rate; the variable rates dash-dotted: Canada's, as it shares the
# 5-year's colour, and the UK tracker, as it shares the policy rate's.
MORTGAGE_STYLE = {"linewidth": 1.5, "linestyle": "--"} | _one_drawstyle(
    "mortgage_us", "mortgage_cdn", "mortgage_cdn_history", "mortgage_uk", "mortgage_de", "mortgage_fr", "mortgage_pt", "mortgage_it", "prime",
    "tracker", "mortgage_es", "mortgage_nl", "mortgage_fi", "mortgage_ie", "mortgage_dk", "mortgage_no", "mortgage_in", "mortgage_mx", "mortgage_br", "mortgage_ch",
    "mortgage_se", "mortgage_pl", "mortgage_cz", "mortgage_hu", "mortgage_ro",
)
VARIABLE_MORTGAGE_STYLE = MORTGAGE_STYLE | {"linestyle": "-."}
# The prime rate: dotted, a base rate rather than a mortgage of a term.
PRIME_RATE_STYLE = MORTGAGE_STYLE | {"linestyle": ":", "linewidth": 1.8}
# --spreads[:LIST] (ratesplot.rates): pairs of yield terms, the first less the
# second, in percentage points. Drawn thick in colours no yield term, rate or
# right-axis curve has, one per pair in the order given (then round again),
# with their inverted stretches shaded (SPREAD_INVERSION_ALPHA). When one is
# drawn the left axis is "Yield and Spread (%)".
# Terry, 2026-11-26 (batch 50.2, decision 189): "The default spread should be 10y-2y for all nations" where they
# have both terms; 10y-3m and 30y-10y, ticked with it before, still offered (options._SPREAD_CHOICES).
DEFAULT_SPREADS = (("10y", "2y"),)
# Nine colours (batch 54.7, Terry, 2026-12-15: "When a lot of spreads are shown on the same chart, several of them
# have very similar colours"), one for each spread a nation offers, chosen by CIEDE2000: at least 19.1 apart (26.3
# among the first five) and 13.1 from any yield term's. Five before, indigo and navy 7.9 apart, teal the 3-year's own
# and maroon 2.2 from interest's. Indigo kept first, so a chart of one spread (the default 10y-2y) is unchanged.
SPREAD_COLORS = ("#4b0082", "#ee00ff", "#888822", "#aa2244", "#009977", "#5577ff", "#664400", "#dd6666", "#7722ff")
SPREAD_STYLE = {"linewidth": 2.5} | SERIES_KINDS["spread"].drawstyle
SPREAD_AXIS_LABEL = "Yield and Spread (%)"
# The comparison chart's left axis when a spread is compared (batch 54.5 (b)): spreads alone, no yield beside them.
SPREAD_COMPARE_AXIS_LABEL = "Yield Spread (%)"
# And when the debts' market value over their face value is (batch 54.55).
GAP_AXIS_LABEL = "Market value of the debt above or below its face value (%)"


# ---------------------------------------------------------------------------
# Nations: what each one has (batch 2, 2026-10-06)
# ---------------------------------------------------------------------------

# The nations' currencies, by ISO 4217 code, and the symbol each chart's
# right axis writes its amounts with (``CountryMetadata.currency_prefix``),
# which the window and the page also show right of a nation's Top and Bottom
# boxes (batch 18.1, Terry 2026-10-14: "a $ (or other national currency
# symbol) drawn to the right of the Top/Bot value boxes").
CURRENCY_SYMBOLS = {"CAD": "C$", "USD": "$", "GBP": "£", "EUR": "€", "JPY": "¥", "AUD": "A$", "DKK": "DKr", "NOK": "NKr", "KRW": "₩", "INR": "₹", "CNY": "CN¥", "MXN": "MX$", "ZAR": "R", "BRL": "R$", "CHF": "CHF", "SEK": "SKr", "NZD": "NZ$", "ISK": "IKr", "PLN": "zł", "CZK": "Kč", "HUF": "Ft", "RON": "lei"} | {code: unit.symbol for code, unit in COMMODITY_UNITS.items()} | {code: code for code in COMPANY_CODES}
# A commodity's symbol, its unit, stands after the amount, "10.7B oz" (54.14; ``axes.format_currency``).
# A company's, its share's symbol, too: "7.12 NVDA" is what 7.12 companies of Nvidia's size are worth (14.0).
SYMBOLS_AFTER = frozenset(unit.symbol for unit in COMMODITY_UNITS.values()) | frozenset(COMPANY_CODES)
# The symbol a chart converted to another nation's currency writes its
# amounts with (--master, batch 30): unmistakable there, "US$" on the
# Canadian chart, where "$" alone would read as Canadian dollars; the U.S.
# chart keeps its "$" (plan 30.1's note).
MASTER_SYMBOLS = {**CURRENCY_SYMBOLS, "USD": "US$"}


def currency_words(currency: str) -> str:
    """A currency as an axis label or a title names it: its code, or for a commodity its unit and name, "Troy Ounces of Gold" (54.14); for a company "Nvidia Market Values" (14.0)."""
    if currency in COMPANY_NAMES:
        return f"{COMPANY_NAMES[currency]} Market Values"
    return f"{COMMODITY_UNITS[currency].many} of {COMMODITY_SHORT_NAMES[currency]}" if currency in COMMODITY_NAMES else currency


def company_price(rate: float) -> str:
    """What one company is worth where ``rate`` of it is one unit of a currency (14.0): "4.842T" for 2.0652e-13, which says nothing to a reader."""
    value = 1.0 / rate
    size, letter = next(((size, letter) for size, letter in ((1e12, "T"), (1e9, "B")) if value >= size), (1e6, "M"))
    return f"{value / size:.4g}{letter}"


def unit_words(currency: str) -> str:
    """One unit of a currency as a rate names it: its code ("CAD"), or for a commodity "oz Gold" ("CAD per oz Gold"; Terry, 2026-12-17: "one troy oz in each case"); a company whole, "CAD per Nvidia" (14.0)."""
    if currency in COMPANY_NAMES:
        return COMPANY_NAMES[currency]
    return f"{COMMODITY_UNITS[currency].symbol} {COMMODITY_SHORT_NAMES[currency]}" if currency in COMMODITY_NAMES else currency


def rate_label(other: str, reference: str) -> str:
    """An exchange rate's name: "CAD per USD", "CAD per oz Gold", "oz Silver per oz Gold"."""
    return FX_LABEL.format(other=unit_words(other), reference=unit_words(reference))


# The terms an axis title is written short with, and each in full: drawn in full wherever the title then fits its axis (54.45;
# Terry, 2026-12-24: "if there is ample room, spell out 'Inflation Adjusted'"; ``legend._spell_out_axis_titles``).
AXIS_TITLE_TERMS = {"Inf. Adj.": "Inflation Adjusted"}


def amounts_axis_label(currency: str, *, per_capita: bool = False, month: str | None = None, rate: str | None = None) -> str:
    """The right axis's label for amounts in ``currency``, its code named once, at the start (batch 40.5; Terry, 2026-11-05).

    "Nominal USD (Log Scale)", "Nominal USD per Capita (Log Scale)". At
    constant prices (--constant, batch 13.2), with the month of the consumer
    price index the amounts are expressed in (``PlotConfig.price_base``): "Inf.
    Adj. CAD at 2026-09 Prices (Log Scale)", drawn "Inflation Adjusted CAD …"
    where that fits the axis (``AXIS_TITLE_TERMS``). On a chart converted to the master
    currency (--master, batch 30), the master's code, with its rate
    (``MasterConversion.rate_text``): "Nominal USD (at 0.72134 per CAD,
    2026-10-16 – Log Scale)".
    """
    currency = currency_words(currency)
    kind = "Nominal" if month is None else "Inf. Adj."
    per = " per Capita" if per_capita else ""
    prices = "" if month is None else f" at {month} Prices"
    scale = "Log Scale" if rate is None else f"{rate} – Log Scale"
    return f"{kind} {currency}{per}{prices} ({scale})"


def each_dates_rate(monthly: bool) -> str:
    """The words for amounts each converted at its own date's rate (batch 54.18), or at constant prices at its month's average."""
    return "at each month's average rate" if monthly else "at each date's rate"


@dataclass(frozen=True)
class MasterConversion:
    """One chart's amounts in the master currency (--master, batch 30): the currency, and the rate they were converted at.

    ``rate`` is units of ``currency`` per unit of the nation's own
    (``own``), the latest on or before the chart's End (``fx.rate``);
    ``dated`` is its date (a cross rate's older one) and ``source`` the
    series it is from. Set by ``plotting.chart_config`` on that chart's
    config alone (``PlotConfig.master_conversion``).

    ``by_date`` (--no-end-rates, batch 54.18): the rates on every date there
    is one, date-indexed, each amount then converted at its own date's
    (``measures.in_master_currency``), or, ``monthly``, at its month's average
    (amounts at constant prices); None, every amount at ``rate``. A limit in
    another currency is converted at ``rate``, the End's, either way.
    """

    currency: str
    own: str
    rate: float
    dated: pd.Timestamp
    source: str
    by_date: pd.Series | None = field(default=None, compare=False, repr=False)
    monthly: bool = False

    @property
    def symbol(self) -> str:
        """The symbol the chart writes its amounts with ("US$")."""
        return MASTER_SYMBOLS[self.currency]

    @property
    def rate_text(self) -> str:
        """The rate as the axis label gives it, the currency's code being named before it: "at 0.72134 per CAD, 2026-10-16"; "at each date's rate", "at each month's average rate" (54.18)."""
        if self.by_date is not None:
            return each_dates_rate(self.monthly)
        if self.currency in COMPANY_NAMES:
            return f"at {company_price(self.rate)} {self.own} each, {self.dated:%Y-%m-%d}"
        return f"at {self.rate:.5g} per {self.own}, {self.dated:%Y-%m-%d}"


@dataclass(frozen=True)
class Nation:
    """What one nation's chart can draw, and how the command line names it.

    The capabilities decide the controls in its panel (only its own yield
    terms and mortgage terms are offered) and what a choice made for every
    nation means for it (a term it lacks is left off its chart, with a note).
    Adding a nation means one of these, its CountryMetadata, its fetchers
    and its ``plotting.Country``.
    """

    key: str  # as plotting.Country.key and CountryMetadata.key
    name: str  # in messages and on its panel
    codes: tuple[str, ...]  # the prefixes that name it on the command line ("--us:top:20t"), lower case
    yield_terms: tuple[str, ...]  # the YIELD_TERMS keys it has a series for
    adjective: str  # in messages: "no Canadian 7-Year yield"
    # Drawn when the command line names no nation. Canada and the U.S. are,
    # as they always were, and the UK since batch 54.19 (Terry's factory
    # settings: "Country selection -- Canada, USA, UK"); a nation added later
    # is drawn only when asked for (batch 3: every existing command line draws
    # what it drew).
    shown_by_default: bool = True
    # Its own value of a list in PER_NATION_FIELDS, used while that list is
    # at the default for every chart (_LIST_DEFAULTS), where the default
    # would draw little or nothing on its chart: (field, value) pairs. With
    # none, the default is simply viewed as far as its chart has the terms.
    own_defaults: tuple[tuple[str, object], ...] = ()
    # Codes that name it in --nations:LIST only, never in front of a value:
    # there they would spell another option (batch 4: "--de:fp" is --debt:fp).
    list_only_codes: tuple[str, ...] = ()
    # The time zone of its main financial centre, in which its chart's
    # subtitle gives the time of the day's quotes (batch 10.3, Terry
    # 2026-10-08: London time on the UK's chart, not EDT). The quotes are
    # still dated by Toronto's day (MARKET_TIMEZONE), as the chart's end is.
    market_timezone: str = MARKET_TIMEZONE
    # The aggregate debts it has (DEBT_AGGREGATES): gross, the UK net too
    # (batch 10.4), Japan and Australia theirs at market value too (batch
    # 54.37) and eighteen more nations (54.55, 14.3), China the IMF's estimate (decision 272), Mexico the public
    # sector's (decision 274), South Africa, whose gross is the national
    # government's, general government's, Brazil its central bank's measure. A nation with one has nothing to choose, so its
    # panel offers no box for it.
    debt_aggregates: tuple[str, ...] = DEFAULT_DEBT_AGGREGATES
    # Its levels of government (--debt:LETTERS; batch 10.5, Terry
    # 2026-10-13: "offering only the series that nation has"): the boxes in
    # its panel, (letter, caption), named for its governments, in the
    # plan's order, each caption its legend's name of the level
    # (``CountryMetadata.level_names``; Terry, 2026-10-23: "Länder" and
    # "State & Local", not the plan's "States" and "Non-federal"); and
    # letters that mean one of them on its chart
    # (synonym, letter): the UK's "n", all but central government, is its
    # local government, "m". None for South Africa, whose provinces and
    # municipalities owe about 1 % of the national debt: its panel has no such list.
    level_boxes: tuple[tuple[str, str], ...] = ()
    level_synonyms: tuple[tuple[str, str], ...] = ()
    # Boxes its panel offers in a list beyond those the list offers every nation, (field, values) pairs: Spain's 5y-3y
    # in its spreads (Terry, 2026-12-17, decision 227), its short spread having no 2-year. A row of their own after the
    # list's rows (``frontend.choice_rows``), and boxes of the Compare tab's too (``options._COMPARE_SPREADS``).
    own_boxes: tuple[tuple[str, tuple[str, ...]], ...] = ()
    # The currency its amounts are in (a key of CURRENCY_SYMBOLS).
    currency: str = ""
    # Its overnight market's rate, as its "market" policy box names it,
    # "market (CORRA)" (batch 24.5; Terry, 2026-10-24, decision 59): the box
    # says which rate it draws, as the legend does ("Overnight Rate (CORRA)").
    overnight_rate: str = ""
    # What its "target" policy box is captioned where the rate it draws is no central bank's (``LENDING_RATE_ALONE``:
    # China's "lending rate"); "" for "target".
    official_rate: str = ""
    # The area its policy rate, overnight rate and inflation target are of, where that is not the nation: "euro area" for the
    # European Union (Terry, 2026-12-27: "Yes, add it, labelled as the euro area's"; "Add the €STR too, unticked, labelled the
    # same way"; "add the 10-year yield less the ECB's 2% inflation target"), 21 of whose 27 members use the euro and six have
    # currencies and central banks of their own (https://www.ecb.europa.eu/euro/intro/html/index.en.html, read 2026-12-27).
    # Its curves' names say so (``rates.of_its_area``, ``yield_label``, ``years_to_come_label``). "" for every other nation,
    # the euro area's among them.
    rates_area: str = ""
    # Gold and silver (54.14, 10.0): no nation, but shown as one wherever the program lists the nations (Terry,
    # 2026-12-18: "Gold and Silver will always appears as tick boxes in the main ‘Country selection’ group"): a box (in a
    # block of their own since 56.1), a tab, a chart, a panel with the master currency's box and the axis limits. Its
    # chart holds the exchange rates alone, the price of a unit of it (``COMMODITY_UNITS``), with --fx or without. The energy
    # prices since 56.2, as the two are.
    commodity: bool = False
    # A nation's share-price index (batch 57, 12.0; Terry, 2026-12-26: "a third parallel block ... much like the ‘Commodities’
    # block, but for ‘Equities’"): the key of the nation it is of ("cdn"; the euro area's stands under the European Union's), ""
    # for what is none. No nation either, with a box, a tab and a chart of its price alone, but no currency: ``currency`` is the
    # one it is quoted in, and nothing is priced in it (Terry: a company would be a currency by its market value, not by a price).
    shares_of: str = ""
    # One of the largest companies (batch 57, 14.0), a commodity in form: a box, a tab and a chart of its market value alone, and a
    # currency by it (Terry, 2026-12-26: "market value would be the default measure, and maybe the only one used as a ‘currency’"),
    # one unit the whole company, its code (``COMPANY_NAMES``) the ``currency``.
    company: bool = False
    # An index that may not be published (batch 57.1, ``PRIVATE_INDEXES``): FRED's code of it, and who owns it; "" for every other.
    private: str = ""
    owner: str = ""

    @property
    def priced(self) -> bool:
        """True for a commodity, a share-price index and a company: no nation, its chart its price alone."""
        return self.asset or bool(self.shares_of)

    @property
    def asset(self) -> bool:
        """True for a commodity and a company (14.0): what is no nation's currency and may stand among the currencies all the same."""
        return self.commodity or self.company

    @property
    def drawn_alone(self) -> str:
        """What the chart of one ``priced`` draws, for a sentence: "price alone, on the right axis", or a company's "market value and figures of a share, no yields" (14.1)."""
        return "market value and figures of a share, no yields" if self.company else "price alone, on the right axis"

    @property
    def currency_symbol(self) -> str:
        """The symbol its chart writes its amounts with ("C$"), shown right of its Top and Bottom boxes."""
        return CURRENCY_SYMBOLS[self.currency]

    @property
    def level_letters(self) -> tuple[str, ...]:
        """The letters its chart draws a level for, its synonyms included."""
        return tuple(letter for letter, _caption in self.level_boxes) + tuple(synonym for synonym, _letter in self.level_synonyms)

    @property
    def prefix(self) -> str:
        """The code written in front of its values in messages ("cdn", "ger"): its key, if that is a prefix."""
        prefixes = [code for code in self.codes if code not in self.list_only_codes]
        return self.key if self.key in prefixes else prefixes[0]

    @property
    def mortgage_terms(self) -> tuple[str, ...]:
        """The MORTGAGE_TERMS keys it has, in their order."""
        return tuple(term for term, (countries, _yield) in MORTGAGE_TERMS.items() if self.key in countries)

    @property
    def show_field(self) -> str:
        """The PlotConfig field that chooses its chart ("show_cdn")."""
        return f"show_{self.key}"

    def view(self, field: str, value: object) -> object:
        """Return what a list in ``field`` draws on this nation's chart: the yield and mortgage terms it has, the spreads of them.

        A term or pair it lacks is left off its chart (with a note), so two
        lists with the same view draw the same chart (a spread's colour goes
        by its place among those drawn, ``rates.yield_spreads``). The
        default list for every chart draws the nation's own default where it
        has one (``own_defaults``). The aggregate debts: those it has, and
        its gross debt where the list names none of them (``--aggregate:net``
        on Canada's chart; batch 10.4). The levels: those it has, a synonym
        as the level it means (the UK's "n" as "m"), in COMPONENT_LETTERS
        order; none where it has none of them, so its chart draws its
        aggregate lines, with a note (the UK and "p"; batch 10.5), as it
        draws its gross debt where it has none of the aggregates named. Top's
        and Bottom's currency: none where it is the nation's own (batch
        18.3). Any other field is its value.
        """
        own = dict(self.own_defaults)
        if field in own and value == _LIST_DEFAULTS[field]:
            return own[field]
        if field in LIMIT_CURRENCY_FIELDS:
            # A limit in its own currency is one without a currency (batch 18.3).
            return None if value == self.currency else value
        if field == "debt_aggregates":
            return tuple(item for item in value if item in self.debt_aggregates) or self.debt_aggregates[:1]
        if field == "components":
            synonyms = dict(self.level_synonyms)
            levels = {synonyms.get(letter, letter) for letter in value if letter in self.level_letters}
            return "".join(letter for letter in COMPONENT_LETTERS if letter in levels)
        if field == "yield_terms":
            return tuple(term for term in value if term in self.yield_terms)
        if field == "mortgage_terms":
            return tuple(term for term in value if term in self.mortgage_terms)
        if field == "spread_pairs":
            return tuple(pair for pair in value if all(term in self.yield_terms for term in pair))
        return value


# In drawing order, as plotting.COUNTRIES. The codes are ISO 3166 two-letter
# codes, plus the program's own "cdn", Germany's "ger", and each nation's ISO
# 3166 three-letter code; "usa" too, the U.S.' sign on cars in international
# traffic (an oval, the UN's conventions), as "cdn", "aus", "fin" and "irl" are
# the others' (Terry, 2026-12-15, decision 220: those signs accepted where they
# clash with nothing; the one-letter signs, D, F, P, I, E, J, N, are left out:
# "--d", "--e" and "--p" are other options).
# Their market zones (batch 10.3): Toronto, New York (the same clock),
# London (GMT, BST in summer) and Frankfurt (CET, CEST; the time-zone
# database's Europe/Berlin).
# Each nation's mortgage band of its own since batch 54.19 (Terry, 2026-12-18: "only one mortgage rate, whichever is
# most popular in that nation"): its headline rate on the comparison chart (COMPARE_MORTGAGE_TERMS, each chosen with its
# reason), but Ireland's over 1 to 5 years, what most of its borrowers take now, for the variable rate that chart takes
# for its span. The bands' shares of new loans were not measured (the ECB's API timed out on 2026-12-22): Spain's and
# Portugal's variable rates and Denmark's over 10 years are to check against the ECB's volumes. Canada and the U.S. take
# the list for every chart (DEFAULT_MORTGAGE_TERMS), Japan, Australia, South Korea, China, New Zealand, Iceland and the European Union have none.
NATIONS: tuple[Nation, ...] = (
    # Canada: all terms but the 20-year (the Bank of Canada has none); the
    # U.S.: all of them (the 3-year, FRED's DGS3, since batch 13.6). Their real
    # yields (batch 13.3): Canada's one Real Return Bond yield, the U.S.' five.
    # Each nation's made-up real rates (batch 51.4 (b), decision 206): t5 to t30 where it has the nominal term and no
    # market real yield of it (Canada t5 t7 t10, Germany t20 t30, France, Japan and India all five, Portugal t5 t7 t10, Spain
    # and Australia t5 t10, Italy, the Netherlands, Finland, Ireland, Norway and South Korea t10; the U.S. and the UK none, and Denmark none,
    # its central bank holding the krone to the euro with no inflation target of its own, nor China, whose has none; Mexico t5 alone,
    # its real yields being of 10, 20 and 30 years; South Africa t10; Brazil none, having a real yield of 5 and of 10; Switzerland none, its central bank aiming at no figure; Sweden t5 t7 t10; New Zealand t10; Iceland t5 alone, its 10-year being a real one; Poland and Czechia t10, Hungary t5 t10 t20, Romania t5 t10; the European Union t10, the euro area's target), each from its nominal
    # term less its central bank's inflation target (ratesplot.targets). And after them, for every nation, i5 to i30 for each
    # nominal term of 5 to 30 years it has (batch 51.6, decision 209; _with_less_later), but China's and Switzerland's i30, no 30-year
    # term of their yields being over before 2036 and 2027-12.
    Nation(
        "cdn", "Canada", ("ca", "cdn", "can"),
        _with_less_later(*(term for term in NOMINAL_YIELD_TERMS if term != "20y"), "r30", "t5", "t7", "t10"), "Canadian",
        market_timezone="America/Toronto", currency="CAD", overnight_rate="CORRA", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Federal"), ("p", "Provincial"), ("m", "Municipal"), ("n", "Non-federal")),
    ),
    Nation(
        "us", "United States", ("us", "usa"), _with_less_later(*MARKET_YIELD_TERMS), "U.S.",
        market_timezone="America/New_York", currency="USD", overnight_rate="fed funds", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Federal"), ("p", "State"), ("m", "Local"), ("n", "State & Local")),
    ),
    # Batch 3: drawn only when asked for, so every existing command line
    # draws what it drew. Its own defaults, since the defaults for every
    # chart would draw two of its three yield terms, none of its mortgage
    # terms and none of its spreads: all three terms, all its mortgage terms
    # (Terry, 2026-10-08, batch 10.2: for nations other than Canada and the
    # U.S., all ticked; the standard variable rate alone before; the tracker
    # with them since batch 9.5, as the plan said: "five UK mortgage lines
    # when mortgages are ticked"), the 10y-5y and 20y-10y spreads. Every nominal
    # term but the 6-month since 50.4 (14.13), the 5-, 10- and 20-year alone before.
    Nation(
        "uk", "United Kingdom", ("gb", "uk", "gbr"),
        _with_less_later("1m", "3m", "1y", "2y", "3y", "5y", "7y", "10y", "20y", "30y", *REAL_YIELD_TERMS), "UK",
        market_timezone="Europe/London", currency="GBP", debt_aggregates=("gross", "net", "market"), overnight_rate="SONIA",
        # Central and local government: the devolved governments are inside
        # central government in its accounts (CountryMetadata UK, uk_data).
        level_boxes=(("f", "Central"), ("m", "Local")), level_synonyms=(("n", "m"),),
        # Its own default since batch 54.19 (the factory settings): its 2-year fixed mortgage, the one most taken. Its yields the
        # 10-year, every chart's (its own 5y 10y 20y r30 from batch 50.2 until then); its spread 10y-2y, every chart's, since
        # it has a 2-year (50.4, 14.13; 10y-5y until then).
        own_defaults=(("mortgage_terms", ("2f",)),),
    ),
    # Batch 4: drawn only when asked for, as the UK is. Its code "de" names it
    # in --nations only: "--de" is --debt and "--de:fp" --debt:fp, so a value
    # for Germany alone is written "--ger:max:8" (or "--deu:max:8", its ISO
    # three-letter code; Terry, 2026-10-07: "--deu:max:6 is ok"). Its own defaults, which are
    # what the defaults for every chart draw on its chart (it has no 3-month
    # yield), given so that no default chart notes the 3-month's absence;
    # and all three fixation bands as its mortgage rates (batch 10.2, as the
    # UK's; its usual fixation, 5 to 10 years, alone before).
    Nation(
        "de", "Germany", ("de", "ger", "deu"),
        _with_less_later("1y", "2y", "3y", "5y", "7y", "10y", "20y", "30y", "r5", "r7", "r10", "t20", "t30"), "German",
        shown_by_default=False, list_only_codes=("de",), market_timezone="Europe/Berlin", currency="EUR",
        overnight_rate="€STR", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Federal"), ("p", "Länder"), ("m", "Local"), ("n", "Länder & Local")),
        # Since batch 54.19 (the factory settings) its mortgage fixed over 5 and up to 10 years, its yields the 10-year,
        # every chart's (its own 1y 3y 10y 30y from batch 50.2 until then).
        own_defaults=(
            ("mortgage_terms", ("5-10",)),
            ("spread_pairs", (("10y", "2y"),)),
        ),
    ),
    # Batch 14.3 (decision 171): drawn only when asked for, as the UK and
    # Germany are; named by --nations:fr (or fra, its ISO three-letter code),
    # a value for it alone "--fr:max:8". Eight daily yields from the Banque
    # de France's Webstat since 9.14 (decision 185): its constant-maturity
    # OAT yields at 1, 2, 3, 5, 7, 10, 20 and 30 years, from 2004-11 (the
    # 30-year 2006-10), the 10-year the OECD's monthly averages before, from
    # 1960. Since batch 50.2 (Terry, 2026-11-26, decision 189) the 1-, 3-,
    # 10- and 30-year ticked at the start and 10y-2y its spread, so its
    # default chart starts 2006-10-02, the 30-year's first day (before, the
    # 10-year alone and no spread, decision 185, kept the start). Its levels:
    # central and local government (France has no state level; the social
    # security funds are no level of the chart, as Germany's). Its mortgage
    # bands are Germany's (the ECB's).
    Nation(
        "fr", "France", ("fr", "fra"),
        _with_less_later("1y", "2y", "3y", "5y", "7y", "10y", "20y", "30y", *LESS_TARGET_TERMS), "French",
        shown_by_default=False, market_timezone="Europe/Paris", currency="EUR", overnight_rate="€STR", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("mortgage_terms", ("over10",)),
            ("spread_pairs", (("10y", "2y"),)),
        ),
    ),
    # Portugal (batch 14.3, decision 175): as France, on the same code
    # (ratesplot.euro_data); named by --nations:pt (or prt), a value for it
    # alone "--pt:max:8". Five daily yields from the Banco de Portugal's
    # BPstat since 9.13 (decision 183): 2, 3, 5, 7 and 10 years, from 1993-07
    # (the 5-year 1994-02); 2, 3 and 10 ticked at the start since batch 50.2
    # (2, 5 and 10 before) and 10y-2y its
    # spread, as Germany's pattern. Central and local government (no state
    # level); the variable rate ticked at the start, Germany's three fixed
    # bands offered beside it.
    Nation(
        "pt", "Portugal", ("pt", "prt"), _with_less_later("2y", "3y", "5y", "7y", "10y", "t5", "t7", "t10"), "Portuguese",
        shown_by_default=False, market_timezone="Europe/Lisbon", currency="EUR", overnight_rate="€STR", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("mortgage_terms", ("var",)),
            ("spread_pairs", (("10y", "2y"),)),
        ),
    ),
    # Italy (batch 14.3, decision 177): as France, on the same code
    # (ratesplot.euro_data); named by --nations:it (or ita), a value for it
    # alone "--it:max:8". Its monthly 10-year from 1980 (Eurostat's, the OECD's
    # from 1991-03: decision 178); central
    # and local government (no state level); Germany's three fixed bands
    # ticked at the start, complete from 2003 as theirs are, the variable
    # rate offered beside them.
    Nation(
        "it", "Italy", ("it", "ita"), _with_less_later("10y", "t10"), "Italian",
        shown_by_default=False, market_timezone="Europe/Rome", currency="EUR", overnight_rate="€STR", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("mortgage_terms", ("over10",)),
            ("spread_pairs", ()),
        ),
    ),
    # Spain (batch 14.3, decision 180): as France, on the same code
    # (ratesplot.euro_data); named by --nations:es (or esp), a value for it
    # alone "--es:max:8". Three daily yields from the Banco de España since
    # 9.25 (batch 51.3, decision 202): its State bonds' yields on the
    # secondary market at 3, 5 and 10 years (the 3-year from 1987-08, the
    # 5-year 1988-09, the 10-year 1991-11, the OECD's monthly averages before,
    # from 1980); 3 and 10 ticked at the start and 10y-3y its spread, by plan
    # batch 50.2's rule (no 1-year, no 2-year, no 30-year). Central,
    # regional (the autonomous communities, Eurostat's state level) and
    # local government, as Germany's, "n" the regional and local together;
    # the variable rate ticked at the start, as Portugal's, the three fixed
    # bands offered beside it.
    Nation(
        "es", "Spain", ("es", "esp"), _with_less_later("3y", "5y", "10y", "t5", "t10"), "Spanish",
        shown_by_default=False, market_timezone="Europe/Madrid", currency="EUR", overnight_rate="€STR", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Central"), ("p", "Regional"), ("m", "Local"), ("n", "Regional & Local")),
        own_defaults=(
            ("mortgage_terms", ("var",)),
            ("spread_pairs", (("10y", "3y"),)),
        ),
        # 5y-3y a box of its panel, as 10y-3y is (decision 227): its help had said so since 51.3, with no box.
        own_boxes=(("spread_pairs", ("5y-3y",)),),
    ),
    # The Netherlands (batch 14.3, decision 182): as France, on the same
    # code (ratesplot.euro_data); named by --nations:nl (or nld), a value
    # for it alone "--nl:max:8". The OECD's monthly 10-year from 1959;
    # central and local government; the three fixed bands ticked at the
    # start, as Germany's, France's and Italy's, the variable rate offered.
    Nation(
        "nl", "Netherlands", ("nl", "nld"), _with_less_later("10y", "t10"), "Dutch",
        shown_by_default=False, market_timezone="Europe/Amsterdam", currency="EUR", overnight_rate="€STR", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("mortgage_terms", ("5-10",)),
            ("spread_pairs", ()),
        ),
    ),
    # Japan (batch 14.3, decision 188): drawn only when asked for, as every
    # nation after Canada and the U.S.; named by --nations:jp (or jpn), a
    # value for it alone "--jp:max:8". Its own readers (ratesplot.jp_data):
    # the Ministry of Finance's daily yields at 1, 2, 3, 5, 7, 10, 20 and 30
    # years (1 to 7 from 1974, the 10-year 1986, the 30-year 1999); 1, 3,
    # 10 and 30 ticked at the start and 10y-2y its spread, as plan batch
    # 50.2 sets each nation's (all four begin before 2000, so the automatic
    # start is not moved). Central and local government (the social security funds
    # are no level of the chart, as Germany's). No mortgage rate (its
    # source, the Japan Housing Finance Agency, is a host not asked). Its
    # policy rate the call rate, which is its overnight rate too.
    Nation(
        "jp", "Japan", ("jp", "jpn"),
        _with_less_later("1y", "2y", "3y", "5y", "7y", "10y", "20y", "30y", *LESS_TARGET_TERMS), "Japanese",
        shown_by_default=False, market_timezone="Asia/Tokyo", currency="JPY", overnight_rate="call rate",
        debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("mortgage_terms", ()),
            ("spread_pairs", (("10y", "2y"),)),
        ),
    ),
    # Australia (batch 14.3, decision 195): drawn only when asked for;
    # named by --nations:au (or aus), a value for it alone "--aus:max:8"
    # (au only in --nations, as Germany's de: --au is --auto-refresh).
    # Its own readers (ratesplot.au_data): the Reserve Bank's yields at 2,
    # 3, 5 and 10 years, daily from 1995 (the 10-year monthly from 1969);
    # 2, 3 and 10 ticked at the start and 10y-2y its spread, as plan batch
    # 50.2 sets each nation's (the 2-year its shortest). The national
    # government and state and local government together, "n" as
    # Canada's non-federal. No mortgage rate (Terry, 2026-12-01). Its
    # policy rate the cash rate target, the interbank overnight cash rate
    # its market rate.
    Nation(
        "au", "Australia", ("au", "aus"), _with_less_later("2y", "3y", "5y", "10y", "t5", "t10"), "Australian",
        shown_by_default=False, list_only_codes=("au",), market_timezone="Australia/Sydney", currency="AUD",
        overnight_rate="cash rate", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "National"), ("n", "State & local")),
        own_defaults=(
            ("mortgage_terms", ()),
            ("spread_pairs", (("10y", "2y"),)),
        ),
    ),
    # Finland (batch 14.3, decision 210): as the Netherlands, on the same
    # code (ratesplot.euro_data); named by --nations:fi (or fin), a value
    # for it alone "--fi:max:8". Eurostat's monthly 10-year from 1987-11;
    # central and local government; the variable mortgage rate ticked at
    # the start, as Portugal's and Spain's, the three fixed bands offered.
    Nation(
        "fi", "Finland", ("fi", "fin"), _with_less_later("10y", "t10"), "Finnish",
        shown_by_default=False, market_timezone="Europe/Helsinki", currency="EUR", overnight_rate="€STR", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("mortgage_terms", ("var",)),
            ("spread_pairs", ()),
        ),
    ),
    # Ireland (batch 14.3, decision 211): as Finland, on the same code
    # (ratesplot.euro_data); named by --nations:ie (or irl), a value for
    # it alone "--ie:max:8". The OECD's monthly 10-year from 1970-12;
    # central and local government; the variable mortgage rate and the
    # one fixed for over 1 to 5 years ticked at the start, the first the
    # one without a gap, the second what most borrowers take now.
    Nation(
        "ie", "Ireland", ("ie", "irl"), _with_less_later("10y", "t10"), "Irish",
        shown_by_default=False, market_timezone="Europe/Dublin", currency="EUR", overnight_rate="€STR", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("mortgage_terms", ("1-5",)),
            ("spread_pairs", ()),
        ),
    ),
    # Denmark (batch 14.3, decision 212): not of the euro area, its krone
    # and its policy rate its own (ratesplot.dk_data), the rest on the same
    # code (ratesplot.euro_data); named by --nations:dk (or dnk), a value
    # for it alone "--dk:max:8". Eurostat's monthly 10-year from 1983-06;
    # central and local government; the mortgage rates fixed for over 1 to
    # 5 years and for over 10 ticked at the start, neither moving a point in
    # a month, the other two offered.
    Nation(
        "dk", "Denmark", ("dk", "dnk"), _with_less_later("10y"), "Danish",
        shown_by_default=False, market_timezone="Europe/Copenhagen", currency="DKK", overnight_rate="DESTR", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("mortgage_terms", ("over10",)),
            ("spread_pairs", ()),
        ),
    ),
    # Norway (batch 14.3, decision 215): not of the European Union, its
    # krone and its policy rate its own (ratesplot.no_data), the rest on the
    # same code (ratesplot.euro_data); named by --nations:no (or nor), a
    # value for it alone "--nor:max:8", never "--no:", which would spell the
    # --no-... options. The OECD's monthly 10-year from 1985-01; central and
    # local government; its floating mortgage rate ticked at the start, the
    # three fixed bands offered; no overnight rate (NOWA is on Norges Bank's
    # data host only), so its "market" box says none.
    Nation(
        "no", "Norway", ("no", "nor"), _with_less_later("10y", "t10"), "Norwegian",
        shown_by_default=False, list_only_codes=("no",), market_timezone="Europe/Oslo", currency="NOK", overnight_rate="none", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("mortgage_terms", ("var",)),
            ("spread_pairs", ()),
        ),
    ),
    # South Korea (batch 14.3, decision 260): its own readers
    # (ratesplot.kr_data), FRED's series and the IMF's; named by
    # --nations:kr (or kor, or rok), a value for it alone "--kr:max:8". The
    # OECD's monthly 10-year from 2000-10; central and local government,
    # yearly; its debt at market value alone, the BIS having no nominal one,
    # so it has one aggregate debt and no box for it; its overnight rate the
    # call rate; no mortgage rate (the Bank of Korea's is in its own
    # statistics service, a host not asked).
    Nation(
        "kr", "South Korea", ("kr", "kor", "rok"), _with_less_later("10y", "t10"), "South Korean",
        shown_by_default=False, market_timezone="Asia/Seoul", currency="KRW", overnight_rate="call rate",
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("mortgage_terms", ()),
            ("spread_pairs", ()),
        ),
    ),
    # India (batch 14.3, decision 264): its own readers (ratesplot.in_data),
    # FRED's series, the BIS's, the IMF's, and the Reserve Bank of India's as
    # the bake reads them (its second stage); named by --nations:in (or ind),
    # a value for it alone "--ind:max:8", never "--in:", a leading part of
    # --interest and --inflation. Its yields monthly, the 10-year from
    # 1996-05, the others with gaps; the Centre and the states, yearly; the
    # call rate; the one rate published of new housing loans ticked at the
    # start.
    Nation(
        "in", "India", ("in", "ind"),
        _with_less_later("1y", "2y", "3y", "5y", "7y", "10y", "20y", "30y", "t5", "t7", "t10", "t20", "t30"), "Indian",
        shown_by_default=False, list_only_codes=("in",), market_timezone="Asia/Kolkata", currency="INR", overnight_rate="call rate",
        level_boxes=(("f", "Central"), ("p", "State")),
        own_defaults=(
            ("mortgage_terms", ("new",)),
        ),
    ),
    # China (batch 14.3, decision 271): its own readers (ratesplot.cn_data),
    # FRED's series, the BIS's, the IMF's, and the Ministry of Finance's
    # yields as the bake reads them; named by --nations:cn (or chn), a value
    # for it alone "--cn:max:8". Daily yields at nine terms from 2006-03; no
    # inflation target of its central bank's, so no yield less target, and
    # the yields less later inflation end where their terms do; a one-year
    # lending rate for a policy rate, and no overnight rate or mortgage rate
    # on a source a program may read. The official debt ("gross") and the
    # IMF's estimate of it; central and local government.
    Nation(
        "cn", "China", ("cn", "chn"),
        ("3m", "6m", "1y", "2y", "3y", "5y", "7y", "10y", "30y", "i5", "i7", "i10"), "Chinese",
        shown_by_default=False, market_timezone="Asia/Shanghai", currency="CNY", overnight_rate="none", official_rate="lending rate",
        debt_aggregates=("gross", "imf"),
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("mortgage_terms", ()),
        ),
    ),
    # Mexico (batch 14.3): its own readers (ratesplot.mx_data), Banco de
    # México's data service, by Terry's token or from the daily bake, FRED's
    # series, the IMF's, and the World Bank's debt from its bake; named by
    # --nations:mx (or mex), a value for it alone "--mx:max:12". Daily yields
    # from 2003-05, the bills' to 2 years as published and the bonds' worked
    # out from their daily prices, the real ones of 10, 20 and 30 years too;
    # its spread 10y-1y, since its 2-year begins in 2022; the federal
    # government, and the states and municipalities together ("n", all but the
    # federal, is they); general government's debt ("gross") and the public
    # sector's (decision 274); the overnight TIIE; the one mortgage rate ticked at
    # the start.
    Nation(
        "mx", "Mexico", ("mx", "mex"),
        _with_less_later("1m", "3m", "6m", "1y", "2y", "3y", "5y", "10y", "20y", "30y", "r10", "r20", "r30", "t5"), "Mexican",
        shown_by_default=False, market_timezone="America/Mexico_City", currency="MXN", overnight_rate="TIIE",
        debt_aggregates=("gross", "public"),
        level_boxes=(("f", "Federal"), ("p", "State & Municipal")), level_synonyms=(("n", "p"),),
        own_defaults=(
            ("mortgage_terms", ("15",)),
            ("spread_pairs", (("10y", "1y"),)),
        ),
    ),
    # South Africa (batch 14.3): its own readers (ratesplot.za_data), FRED's
    # series, the IMF's, the BIS's, and the World Bank's debt from its bake;
    # named by --nations:za (or zaf), a value for it alone "--za:max:12". Two
    # yields, monthly from 1957: the 3-month bill's and the 10-year's; its
    # spread 10y-3m, having no 2-year; the national government's debt ("gross")
    # and general government's; no levels of government; the money market rate,
    # which the IMF doesn't define; the prime lending rate ticked at the start.
    Nation(
        "za", "South Africa", ("za", "zaf"), _with_less_later("3m", "10y", "t10"), "South African",
        shown_by_default=False, market_timezone="Africa/Johannesburg", currency="ZAR", overnight_rate="money market",
        debt_aggregates=("gross", "general"),
        own_defaults=(
            ("mortgage_terms", ("prime",)),
            ("spread_pairs", (("10y", "3m"),)),
        ),
    ),
    # Brazil (batch 14.3): its own readers (ratesplot.br_data), its Treasury's
    # daily bond rates, its central bank's series, FRED's and the IMF's; named
    # by --nations:br (or bra), a value for it alone "--br:max:16". Drawn from
    # 1995, the first whole year of the real. Its shortest yield the 1-year, no
    # 3-month bill being sold; general government's debt by the BIS ("gross")
    # and by its central bank; two levels, as Mexico's.
    Nation(
        "br", "Brazil", ("br", "bra"), _with_less_later("1y", "2y", "5y", "10y", "r5", "r10", "r20", "r30"), "Brazilian",
        shown_by_default=False, market_timezone="America/Sao_Paulo", currency="BRL", overnight_rate="Selic",
        debt_aggregates=("gross", "bcb"),
        level_boxes=(("f", "Federal"), ("p", "State & Municipal")), level_synonyms=(("n", "p"),),
        own_defaults=(
            ("mortgage_terms", ("new",)),
        ),
    ),
    # Switzerland (batch 14.3): its own readers (ratesplot.ch_data), the
    # Swiss National Bank's figures as the daily job bakes them, FRED's,
    # Eurostat's, the IMF's and the BIS's; named by --nations:ch (or che), a
    # value for it alone "--ch:max:4". Daily yields at eight terms from 1988,
    # the 10-year by the month from 1955; no inflation target of its central
    # bank's, so no yield less target, and no 30-year less later inflation;
    # no overnight rate, SARON not being free to use; three levels, as
    # Germany's and Spain's.
    Nation(
        "ch", "Switzerland", ("ch", "che"),
        ("1y", "2y", "3y", "5y", "7y", "10y", "20y", "30y", "i5", "i7", "i10", "i20"), "Swiss",
        shown_by_default=False, market_timezone="Europe/Zurich", currency="CHF", overnight_rate="none", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Federal"), ("p", "Cantonal"), ("m", "Municipal"), ("n", "Cantonal & Municipal")),
        own_defaults=(
            ("mortgage_terms", ("10f",)),
        ),
    ),
    # Sweden (batch 14.3): of the European Union but not the euro area, its krona, its yields and its policy and overnight rates
    # the Riksbank's as the daily job bakes them (ratesplot.se_data), the rest on the euro nations' code (ratesplot.euro_data);
    # named by --nations:se (or swe), a value for it alone "--swe:max:8", never "--se:", which would spell --settings. Daily
    # yields from 1983 (bills) and 1985 (bonds), none over ten years; its variable mortgage rate, what nearly all take, ticked at
    # the start.
    Nation(
        "se", "Sweden", ("se", "swe"), _with_less_later("1m", "3m", "6m", "2y", "5y", "7y", "10y", "t5", "t7", "t10"), "Swedish",
        shown_by_default=False, list_only_codes=("se",), market_timezone="Europe/Stockholm", currency="SEK", overnight_rate="SWESTR", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("mortgage_terms", ("var",)),
        ),
    ),
    # New Zealand (batch 14.3): its own readers (ratesplot.nz_data), FRED's series, the IMF's and the BIS's; named by
    # --nations:nz (or nzl), a value for it alone "--nz:max:8". Two yields, by the month: the 3-month bill's from 1978 and the
    # 10-year's from 1970, so its spread 10y-3m, having no 2-year; consumer prices by the quarter; its levels, central and local,
    # and its interest by the fiscal year; no mortgage rate, its Reserve Bank's alone.
    Nation(
        "nz", "New Zealand", ("nz", "nzl"), _with_less_later("3m", "10y", "t10"), "New Zealand",
        shown_by_default=False, market_timezone="Pacific/Auckland", currency="NZD", overnight_rate="money market",
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("mortgage_terms", ()),
            ("spread_pairs", (("10y", "3m"),)),
        ),
    ),
    # Iceland (batch 14.3): its own readers (ratesplot.is_data), Eurostat's, Statistics Iceland's, the IMF's, the BIS's and
    # FRED's; named by --nations:is (or isl), a value for it alone "--is:max:8". ⚠ Its one long yield that a program may read is
    # that of index-linked bonds, a real one, so its chart begins with r10, no 10-year of its own; the 5-year is the OECD's "2 to
    # 9-Year", stopped at 2022-08; its debt by the year; no mortgage rate.
    Nation(
        "is", "Iceland", ("is", "isl"), _with_less_later("5y", "r10", "t5"), "Icelandic",
        shown_by_default=False, market_timezone="Atlantic/Reykjavik", currency="ISK", overnight_rate="overnight",
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("yield_terms", ("r10",)),
            ("mortgage_terms", ()),
        ),
    ),
    # Poland, Czechia, Hungary and Romania (batch 14.3): of the European Union but not the euro area, on the euro nations' code
    # (ratesplot.euro_data), each with its own money, its policy rate the BIS's, its overnight rate its own central bank's as the daily job
    # bakes it (ratesplot.ce_data). Poland's and Czechia's 10-year by the month, Eurostat's; Hungary's yields daily from 2002, its debt
    # agency's, and at the month ends from 1997; Romania's daily from 2011, the midpoints of its central bank's fixing, its 10-year by the month
    # from 2005. Each named by its two letters and its three, "--cz:max:8", but Poland's three, "pol", in --nations and --base alone: "--pol" begins
    # --policy. Their mortgage rate fixed for 1 to 5 years ticked at the start. Hungary's spread 10y-3m and Romania's 10y-3y, neither having a 2-year.
    Nation(
        "pl", "Poland", ("pl", "pol"), _with_less_later("10y", "t10"), "Polish",
        shown_by_default=False, list_only_codes=("pol",), market_timezone="Europe/Warsaw", currency="PLN", overnight_rate="POLONIA", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("mortgage_terms", ("1-5",)),
            ("spread_pairs", ()),
        ),
    ),
    Nation(
        "cz", "Czechia", ("cz", "cze"), _with_less_later("10y", "t10"), "Czech",
        shown_by_default=False, market_timezone="Europe/Prague", currency="CZK", overnight_rate="CZEONIA", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("mortgage_terms", ("1-5",)),
            ("spread_pairs", ()),
        ),
    ),
    Nation(
        "hu", "Hungary", ("hu", "hun"), _with_less_later("3m", "6m", "1y", "3y", "5y", "10y", "20y", "t5", "t10", "t20"), "Hungarian",
        shown_by_default=False, market_timezone="Europe/Budapest", currency="HUF", overnight_rate="HUFONIA", debt_aggregates=("gross", "market"),
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("mortgage_terms", ("1-5",)),
            ("spread_pairs", (("10y", "3m"),)),
        ),
    ),
    Nation(
        "ro", "Romania", ("ro", "rou"), _with_less_later("6m", "1y", "3y", "5y", "10y", "t5", "t10"), "Romanian",
        shown_by_default=False, market_timezone="Europe/Bucharest", currency="RON", overnight_rate="interbank",
        level_boxes=(("f", "Central"), ("m", "Local")),
        own_defaults=(
            ("mortgage_terms", ("1-5",)),
            ("spread_pairs", (("10y", "3y"),)),
        ),
    ),
    # The European Union (batch 14.3, decision 244; Terry, 2026-12-22: the 27 as one), after its nations: today's 27 members at
    # every date, never the UK, on the euro nations' code from Eurostat's and the ECB's own figures of them together
    # (ratesplot.euro_data); named by --nations:eu (or eu27), a value for it alone "--eu:max:8". Its 10-year the members'
    # average, by the month from 2001, no bond that trades; its debt the members' added up, not the Union's own bonds; its policy
    # rate, overnight rate and inflation target the euro area's, named so (``rates_area``); no mortgage rate, the ECB's being
    # the euro area's; three levels, as Spain's.
    Nation(
        "eu", "European Union", ("eu", "eu27"), _with_less_later("10y", "t10"), "EU",
        shown_by_default=False, market_timezone="Europe/Brussels", currency="EUR", overnight_rate="€STR", rates_area="euro area",
        level_boxes=(("f", "Central"), ("p", "State"), ("m", "Local"), ("n", "State & Local")),
        own_defaults=(
            ("mortgage_terms", ()),
            ("spread_pairs", ()),
        ),
    ),
    # Gold and silver (54.13, 54.14; Terry, 2026-12-17 and 18), last: no nation (``Nation.commodity``), named by ISO 4217's
    # codes or by name, --nations:xau or --nations:gold, their own limits --xau:top:5000. Quoted in New York's hours.
    Nation("xau", "Gold", ("xau", "gold"), (), "gold", shown_by_default=False, currency="XAU", overnight_rate="none", commodity=True),
    Nation("xag", "Silver", ("xag", "silver"), (), "silver", shown_by_default=False, currency="XAG", overnight_rate="none", commodity=True),
    # Platinum and palladium (56.2 (c), 11.6), the same way.
    Nation("xpt", "Platinum", ("xpt", "platinum"), (), "platinum", shown_by_default=False, currency="XPT", overnight_rate="none", commodity=True),
    Nation("xpd", "Palladium", ("xpd", "palladium"), (), "palladium", shown_by_default=False, currency="XPD", overnight_rate="none", commodity=True),
    Nation("cpr", "Copper", ("cpr", "copper"), (), "copper", shown_by_default=False, currency="CPR", overnight_rate="none", commodity=True),
    # The other base metals and iron ore, by the month as copper is (56.2 (d), 14.12; Terry, 2027-01-01: "I also want to go ahead with more commodities").
    Nation("alu", "Aluminium", ("alu", "aluminum", "aluminium"), (), "aluminium", shown_by_default=False, currency="ALU", overnight_rate="none", commodity=True),
    Nation("nkl", "Nickel", ("nkl", "nickel"), (), "nickel", shown_by_default=False, currency="NKL", overnight_rate="none", commodity=True),
    Nation("znc", "Zinc", ("znc", "zinc"), (), "zinc", shown_by_default=False, currency="ZNC", overnight_rate="none", commodity=True),
    Nation("led", "Lead", ("led", "lead"), (), "lead", shown_by_default=False, currency="LED", overnight_rate="none", commodity=True),
    Nation("tin", "Tin", ("tin",), (), "tin", shown_by_default=False, currency="TIN", overnight_rate="none", commodity=True),
    Nation("iro", "Iron ore", ("iro", "ironore"), (), "iron ore", shown_by_default=False, currency="IRO", overnight_rate="none", commodity=True),
    # The EIA's daily spot prices of energy (56.2, 11.3; Terry, 2026-12-26: "Things like food, metals, and energy strike me as being the
    # most heavily followed and globally relevant"), each in the unit it is quoted in (``COMMODITY_UNITS``).
    # The World Bank's monthly averages (56.2 (b), 11.5): copper with the metals, gas in Europe and Japan with the Henry Hub's,
    # the grains and soybeans last (56.6; Terry, 2026-12-28).
    Nation("wti", "WTI crude oil", ("wti",), (), "WTI crude oil", shown_by_default=False, currency="WTI", overnight_rate="none", commodity=True),
    Nation("brt", "Brent crude oil", ("brt", "brent"), (), "Brent crude oil", shown_by_default=False, currency="BRT", overnight_rate="none", commodity=True),
    # Alberta's, by the month (56.10; Terry, 2027-01-02: "two new commodities: Canadian/Alberta crude oil and NG"), each with its kind.
    Nation("wcs", "WCS crude oil", ("wcs",), (), "WCS crude oil", shown_by_default=False, currency="WCS", overnight_rate="none", commodity=True),
    Nation("gsl", "NYH gasoline", ("gsl", "gasoline"), (), "NYH gasoline", shown_by_default=False, currency="GSL", overnight_rate="none", commodity=True),
    Nation("dsl", "NYH diesel", ("dsl", "diesel"), (), "NYH diesel", shown_by_default=False, currency="DSL", overnight_rate="none", commodity=True),
    Nation("hhg", "Henry Hub NG", ("hhg", "henryhub"), (), "Henry Hub NG", shown_by_default=False, currency="HHG", overnight_rate="none", commodity=True),
    Nation("aec", "AECO NG", ("aec", "aeco"), (), "AECO NG", shown_by_default=False, currency="AEC", overnight_rate="none", commodity=True),
    Nation("eug", "Europe NG", ("eug", "europegas"), (), "Europe NG", shown_by_default=False, currency="EUG", overnight_rate="none", commodity=True),
    Nation("lng", "Japan LNG", ("lng", "japanlng"), (), "Japan LNG", shown_by_default=False, currency="LNG", overnight_rate="none", commodity=True),
    Nation("coa", "Coal", ("coa", "coal"), (), "coal", shown_by_default=False, currency="COA", overnight_rate="none", commodity=True),
    Nation("wht", "Wheat", ("wht", "wheat"), (), "wheat", shown_by_default=False, currency="WHT", overnight_rate="none", commodity=True),
    Nation("ric", "Rice", ("ric", "rice"), (), "rice", shown_by_default=False, currency="RIC", overnight_rate="none", commodity=True),
    Nation("soy", "Soybeans", ("soy", "soybeans"), (), "soybeans", shown_by_default=False, currency="SOY", overnight_rate="none", commodity=True),
    Nation("maz", "Maize", ("maz", "corn", "maize"), (), "maize", shown_by_default=False, currency="MAZ", overnight_rate="none", commodity=True),
    Nation("cof", "Coffee", ("cof", "coffee"), (), "coffee", shown_by_default=False, currency="COF", overnight_rate="none", commodity=True),
    Nation("coc", "Cocoa", ("coc", "cocoa"), (), "cocoa", shown_by_default=False, currency="COC", overnight_rate="none", commodity=True),
    Nation("sug", "Sugar", ("sug", "sugar"), (), "sugar", shown_by_default=False, currency="SUG", overnight_rate="none", commodity=True),
    Nation("ctn", "Cotton", ("ctn", "cotton"), (), "cotton", shown_by_default=False, currency="CTN", overnight_rate="none", commodity=True),
    Nation("bee", "Beef", ("bee", "beef"), (), "beef", shown_by_default=False, currency="BEE", overnight_rate="none", commodity=True),
)


def _share_index(nation: Nation) -> Nation:
    """The share-price index of ``nation`` (batch 57): "Canadian shares", its code "eqca"; the European Union's place holds the euro area's, whose index it is."""
    code, name = ("ea", "Euro area") if nation.key == "eu" else (nation.codes[0], nation.adjective)
    return Nation(
        f"eq{code}", f"{name} shares", (f"eq{code}",), (), f"{name} shares",
        shown_by_default=False, market_timezone=nation.market_timezone, currency=nation.currency, overnight_rate="none", shares_of=nation.key)


# The nations' share-price indexes after them all (batch 57), in the nations' order.
NATIONS += tuple(_share_index(nation) for nation in NATIONS if not nation.commodity)
# The largest companies after those (14.0), by their shares' symbols and names (``--companies:nvda,apple``).
_COMPANY_WORDS = {"GOOG": ("goog", "googl", "alphabet"), "BRK": ("brk", "berkshire"), "TSM": ("tsm", "tsmc"), "LLY": ("lly", "lilly"), "JPM": ("jpm", "jpmorgan"), "AMD": ("amd",), "ASML": ("asml",), "META": ("meta",),
                  "ARAMCO": ("aramco", "saudiaramco"), "SAMSUNG": ("samsung",), "SKHY": ("skhy", "skhynix", "hynix"), "TENCENT": ("tencent",)}
NATIONS += tuple(
    Nation(code.lower(), name, _COMPANY_WORDS.get(code, (code.lower(), name.lower())), (), name, shown_by_default=False, currency=code, overnight_rate="none", company=True)
    for code, name in COMPANY_NAMES.items()
)
# The commodities (56.1, the block of their own), their keys ("xau"), the
# share-price indexes (batch 57), both together, and the
# nations proper: every one but these.
COMMODITIES = tuple(nation for nation in NATIONS if nation.commodity)
COMMODITY_KEYS = tuple(nation.key for nation in COMMODITIES)
EQUITIES = tuple(nation for nation in NATIONS if nation.shares_of)
EQUITY_KEYS = tuple(nation.key for nation in EQUITIES)
COMPANIES = tuple(nation for nation in NATIONS if nation.company)
COMPANY_KEYS = tuple(nation.key for nation in COMPANIES)
PRICED = COMMODITIES + EQUITIES + COMPANIES
PRICED_KEYS = COMMODITY_KEYS + EQUITY_KEYS + COMPANY_KEYS
TRUE_NATIONS = tuple(nation for nation in NATIONS if not nation.priced)
# The share-price indexes whose owners allow no copying (batch 57.1; FRED: "Copyrighted: Pre-approval required"), drawn by the window alone
# once its Private data is open (``private_data``). ⚑ They stand in none of the lists above and have no option, so nothing that walks those
# (the page, the command line, the bake, what is remembered) meets one; ``PlotConfig.private_indexes`` names those drawn. The codes are what
# a command line might call them, to be refused in words.
PRIVATE_INDEXES = tuple(
    Nation(key, name, codes, (), name, shown_by_default=False, market_timezone="America/New_York", currency="USD", overnight_rate="none",
           shares_of="us", private=series, owner=owner)
    for key, name, codes, series, owner in (
        ("sp500", "S&P 500", ("sp500", "s&p500", "s&p", "spx"), "SP500", "S&P Dow Jones Indices LLC"),
        ("dow", "Dow Jones Industrial Average", ("dow", "djia", "dji"), "DJIA", "S&P Dow Jones Indices LLC"),
        ("nasdaq", "Nasdaq Composite", ("nasdaq", "nasdaqcom", "ixic"), "NASDAQCOM", "NASDAQ OMX Group, Inc."),
        ("nasdaq100", "Nasdaq-100", ("nasdaq100", "nasdaq-100", "ndx"), "NASDAQ100", "NASDAQ OMX Group, Inc."),
    )
)
PRIVATE_KEYS = tuple(index.key for index in PRIVATE_INDEXES)
# Their lines' colours, beside any nation's on the comparison: 46 or more from each other (CIEDE2000), 20 or more from Canada's, the
# U.S.', the UK's, Germany's, France's, Japan's, China's and the European Union's, and 9 or more from every other's in ``COMPARE_COLOURS``.
PRIVATE_COLOURS = {"sp500": "#601818", "dow": "#48c000", "nasdaq": "#90a8f0", "nasdaq100": "#004830"}
# Their owners' notices under a chart that holds one, in points at the default size.
PRIVATE_NOTICE_PT = 8


def nation_by_code(code: str, *, prefix: bool = False) -> Nation | None:
    """Return the nation a code names ("ca", "CDN", "us"), or None; with ``prefix``, only a code allowed in front of a value."""
    code = code.lower()
    return next(
        (nation for nation in NATIONS if code in nation.codes and not (prefix and code in nation.list_only_codes)), None
    )


def nation_by_key(key: str) -> Nation | None:
    """Return the nation with this key ("cdn"), or a private index (batch 57.1), or None."""
    return next((nation for nation in (*NATIONS, *PRIVATE_INDEXES) if nation.key == key), None)


# The euro area's nations after Germany (batch 14.3), drawn on Germany's code paths by ``euro_data`` (its
# ``EURO_NATIONS``, the same keys): the euro area's policy rates, the ECB's mortgage bands, Eurostat's series.
EURO_NATION_KEYS = ("fr", "pt", "it", "es", "nl", "fi", "ie")
# Europe's nations drawn on the same code from the same Eurostat series, the euro area's and those with a currency and a
# central bank of their own (``euro_data.EUROSTAT_NATIONS``, the same keys): Denmark (decision 212), Norway (215), Sweden, Poland, Czechia, Hungary and Romania (14.3), and the European Union as one.
EUROSTAT_NATION_KEYS = (*EURO_NATION_KEYS, "dk", "no", "se", "pl", "cz", "hu", "ro", "eu")
# The European Union's key, and those of its members the program draws (batch 14.3): its figures hold theirs, so the shares of the
# nations' total leave it off while a member is ticked (``compare.draw_compare``).
EUROPEAN_UNION_KEY = "eu"
EUROPEAN_UNION_MEMBERS = ("de", *EURO_NATION_KEYS, "dk", "se", "pl", "cz", "hu", "ro")


# The currency Top and Bottom are given in (batch 18.3): None for the chart's
# own, else an ISO code of CURRENCY_SYMBOLS, converted at each drawing.
LIMIT_CURRENCY_FIELDS = ("macro_top_currency", "macro_bottom_currency")
# The choices that can differ by nation (PlotConfig.for_nation): the yield
# axis's lists, the axis limits (Top and Bottom are in each nation's own
# currency unless given in another, so a limit right for one is wrong for the
# other), the aggregate debts (batch 10.4: every nation has a choice but South Korea, India, New Zealand, Iceland and the European Union), and the
# levels of government (batch 10.5, each nation's own in its panel).
PER_NATION_FIELDS = (
    "yield_terms", "mortgage_terms", "spread_pairs", "yield_ymin", "yield_ymax", "macro_bottom", "macro_top",
    "prime_margin", "policy_terms", "tracker_margin", "debt_aggregates", "components", *LIMIT_CURRENCY_FIELDS,
)
# The defaults of the lists a nation may have its own default of (Nation.own_defaults).
_LIST_DEFAULTS = {
    "yield_terms": DEFAULT_YIELD_TERMS,
    "mortgage_terms": DEFAULT_MORTGAGE_TERMS,
    "spread_pairs": DEFAULT_SPREADS,
}
# The colour of each yield term when the terms are chosen (--yields:LIST,
# --no-yields:LIST). The five default terms have the colours matplotlib's
# colour cycle gives them when all five are drawn (blue, orange, green, red,
# purple), and the other five the rest of that palette. Without a choice of
# terms the lines still take the cycle in drawing order, as they always have,
# so those charts are unchanged (plotting._yield_style).
TERM_COLORS = {
    "3m": "#1f77b4",
    "2y": "#ff7f0e",
    "5y": "#2ca02c",
    "10y": "#d62728",
    "30y": "#9467bd",
    "1m": "#8c564b",
    "6m": "#e377c2",
    "1y": "#7f7f7f",
    "7y": "#bcbd22",
    "20y": "#17becf",
    # The 11th term (batch 9.3), past the palette's ten. Teal since batch 50.2
    # (decision 189), the 3-year being a default beside the 1-year: its dark
    # slate before (#2f4f4f) read as the 1-year's grey. Teal stands apart from
    # the defaults' brown, blue, grey, red and purple, and from Portugal's 2y.
    "3y": "#008080",
    # The real yields (batch 13.3): their nominal terms' colours, in REAL_YIELD_STYLE's dashes.
    "r5": "#2ca02c",
    "r7": "#bcbd22",
    "r10": "#d62728",
    "r20": "#17becf",
    "r30": "#9467bd",
    # The made-up real rates (batch 51.4 (b)): their nominal terms' colours, in LESS_TARGET_STYLE's dashes.
    "t5": "#2ca02c",
    "t7": "#bcbd22",
    "t10": "#d62728",
    "t20": "#17becf",
    "t30": "#9467bd",
    # The yields less later inflation (batch 51.6): the same colours, in LESS_LATER_STYLE's dash and dots.
    "i5": "#2ca02c",
    "i7": "#bcbd22",
    "i10": "#d62728",
    "i20": "#17becf",
    "i30": "#9467bd",
}

# The same three semantic macro curves are drawn on both country charts, plus
# (Canada only) federal debt alone before the aggregate begins: dotted, so the
# drop in level where it hands over reads as a change of coverage.
MACRO_PLOT_STYLES = {
    "debt": {"color": "black", "linewidth": 2.5},
    "federal_debt": {"color": "black", "linewidth": 2.5, "linestyle": ":"},
    "gdp": {"color": "darkgreen", "linewidth": 2.5, "linestyle": "-."},
    "interest": {"color": "darkred", "linewidth": 2.5, "linestyle": "--"},
    # Central government's interest alone, before general government's begins (South Korea's to 2007, decision 260), or the
    # general budgets' (China's to 2018, decision 272):
    # interest's colour, dotted, as the federal debt alone is.
    "central_interest": {"color": "darkred", "linewidth": 2.5, "linestyle": ":"},
    # Net debt (the UK's, batch 3), drawn with gross debt: solid as debt is,
    # in slate grey, a colour no other right-axis curve has.
    "net_debt": {"color": "#708090", "linewidth": 2.5},
    # Debt at market value (Japan's and Australia's, batch 54.37; eighteen more
    # nations', 54.55), beside the debt at face value as the UK's net is beside
    # its gross, so in its style; the UK, which has both, draws it in a colour
    # of its own (``macro_style``).
    "market_debt": {"color": "#708090", "linewidth": 2.5},
    # A nation's second debt beside its first, the same: China's as the IMF estimates it, Mexico's public sector's, South Africa's
    # general government's, Brazil's by its central bank's measure; the comparison draws the first alone, so the two never meet.
    "second_debt": {"color": "#708090", "linewidth": 2.5},
    # The balance of payments (batch 23): money in and money out, in colours
    # no other right-axis curve has (debt black, GDP dark green, interest dark
    # red, net debt slate, the levels blue, brown, orange and teal), solid, so
    # that the shading between them carries the sign (PAYMENTS_SHADING).
    "payments_credits": {"color": "#6a3d9a", "linewidth": 2.5},
    "payments_debits": {"color": "#b8860b", "linewidth": 2.5},
    # Their balance, a curve of its own among the TTM changes alone (54.46), whose axis is linear and passes through 0, where
    # the amounts' log axis cannot: a blue 63 (CIELAB) from the nearest of the charts' other colours, the Canadian dollar's.
    "payments_balance": {"color": "#1818f0", "linewidth": 2.5},
    # The value of the listed companies (25.1): a sky blue, of those tried the farthest from the right axis's thick lines and the
    # thin ones together (CIEDE2000): 20 from the slate, the nearest of the first, 18 from the 3-month yield's blue.
    "listed": {"color": "#00aaff", "linewidth": 2.5},
}
# A curve that hands over to another at nearly its level, where the other begins: its end has no label of its own (-l)
# while the other is drawn, which would lie on it. South Korea's central government's interest stands 3 % under its
# general government's at the end of 2007 (decision 260); a debt alone (``federal_debt``) stops well under the total.
HANDED_OVER_TO = {"central_interest": "interest"}
# Each drawn as its kind is (batch 42.1): in steps, each value held to the next.
MACRO_PLOT_STYLES = {key: style | SERIES_KINDS[key].drawstyle for key, style in MACRO_PLOT_STYLES.items()}
# The debt at market value on a chart with a net debt too, the UK's (batch 54.55): the slate stays the net debt's there, drawn in
# it since batch 3. A coral, of the colours tried the farthest (CIEDE2000) from the thick lines it stands among and the thin ones
# together: 28 from the slate, 29 from interest's dark red and from the credits' purple, 17 from the 10-year's red, the nearest.
MARKET_DEBT_BESIDE_NET = "#e08080"


def macro_style(metadata: CountryMetadata, style_key: str) -> dict:
    """The style of one right-axis curve of a nation's chart: its key's in ``MACRO_PLOT_STYLES``, with a colour of its own for a debt at market value where the nation has a net debt too (``MARKET_DEBT_BESIDE_NET``)."""
    style = MACRO_PLOT_STYLES[style_key]
    return style | {"color": MARKET_DEBT_BESIDE_NET} if style_key == "market_debt" and metadata.net_debt_column is not None else style

# The gap between the balance of payments' two curves (batch 23, plan 23):
# light green where more comes in than goes out (credits above debits), light
# pink where the reverse (plotting.draw_country). Not fitted by --reg
# (decision 62). In the legend, each colour the chart has, since 54.46 (``PAYMENTS_SHADING_LABELS``).
PAYMENTS_SHADING = {"surplus": "#90ee90", "deficit": "#ffb6c1"}
PAYMENTS_SHADING_ALPHA = 0.45
# What each colour is called in the legend (54.46; Terry, 2026-12-24: "say something like 'excess of debits over credits' and/or
# 'excess of credits over debits'"), by the pair drawn. Under --ttm nothing is shaded: the balance is a curve (``payments_balance``).
PAYMENTS_SHADING_LABELS = {
    "current": {"surplus": "Excess of credits over debits", "deficit": "Excess of debits over credits"},
    "trade": {"surplus": "Excess of exports over imports", "deficit": "Excess of imports over exports"},
}

# Components of debt and interest (--debt:LETTERS / --interest:LETTERS): f
# federal, n non-federal (provincial + local), p provincial or state (s is
# accepted for it), m municipal (local). Drawing order, and one colour each;
# debt lines are solid and interest lines dashed, as for the aggregates. The
# colours are darker than the thin yield lines' and avoid GDP's green.
COMPONENT_LETTERS = ("f", "n", "p", "m")
COMPONENT_SYNONYMS = {"s": "p"}
COMPONENT_COLORS = {"f": "#1f3a93", "n": "#8b4513", "p": "#d35400", "m": "#008080"}
# Each level is of its aggregate's kind (batch 42.1), and drawn as it is.
SERIES_KINDS.update(
    {f"{kind}_{letter}": SERIES_KINDS[kind] for kind in ("debt", "interest") for letter in COMPONENT_LETTERS}
)
MACRO_PLOT_STYLES.update(
    {
        f"{kind}_{letter}": {"color": color, "linewidth": 2.5, "linestyle": linestyle} | SERIES_KINDS[f"{kind}_{letter}"].drawstyle
        for kind, linestyle in (("debt", "-"), ("interest", "--"))
        for letter, color in COMPONENT_COLORS.items()
    }
)


# --cur on a chart reaching today: each right-axis curve's stretch from its last
# data to today, projected like a debt clock (ratesplot.latest.project_to_now),
# is drawn straight and fainter in the curve's own colour and dashes; one grey
# legend entry says what the faint stretches are, and their end labels read "≈".
# Canadian debt, when steered by the Government of Canada's market debt, is
# not straight, and the entry says so. "The recent pace" since batch 43.2's
# later stage (8.27): debt at its pace over the year before, a sum over a
# trailing year (GDP, interest, the balance of payments) over the half year.
# A debt that jumps about from quarter to quarter (Norway's) is held level at
# its last figure (54.25, ``latest.LEVEL_ATTR``), and the entry says so.
PROJECTION_ALPHA = 0.4
PROJECTION_LABEL = "Projected at the recent pace"
PROJECTION_LABEL_STEERED = "Projected; debt follows market debt"
# Beside the debt at market value (batch 54.55), a line of its own that nothing steers, "market debt" would read as that line.
PROJECTION_LABEL_STEERED_AT_FACE = "Projected; debt at face value follows the bonds outstanding"
# The current account's credits and debits, when steered by trade (batch 43.3,
# ``latest._trade_steered``), are not straight either.
PROJECTION_LABEL_TRADE = "Projected; credits and debits follow trade"
PROJECTION_LABEL_LEVEL = ", or held level"  # after any of the three
PROJECTION_LISTED = "companies' value follows share prices"  # after them all, or alone (25.1, ``latest._share_price_steered``)
PROJECTION_KEY_COLOR = "0.35"
PROJECTION_LABEL_PREFIX = "≈"


def projection_label(steered: set[str] | frozenset[str], level: bool = False, beside_market: bool = False, alone: bool = False) -> str:
    """The grey legend entry's words for a chart whose drawn curves ``steered`` are steered (``latest.STEERED_ATTR``): debt by market debt, the balance of payments' pair by trade (batch 43.3), the listed companies' value by share prices (25.1; ``alone``, nothing else being projected), or none. ``level``: a drawn debt is held level (``latest.LEVEL_ATTR``, 54.25)."""
    listed = LISTED_COLUMN in steered
    if set(steered) == {LISTED_COLUMN} and alone:
        return f"Projected; {PROJECTION_LISTED}"
    trade = set(steered) & set(PAYMENTS_COLUMNS)
    debt = set(steered) - trade - {LISTED_COLUMN}
    by_debt = PROJECTION_LABEL_STEERED_AT_FACE if beside_market else PROJECTION_LABEL_STEERED  # ``beside_market``: the debt at market value drawn too
    if debt and trade:
        words = f"{by_debt}, credits and debits trade"
    elif trade:
        words = PROJECTION_LABEL_TRADE
    else:
        words = by_debt if debt else PROJECTION_LABEL
    return words + (PROJECTION_LABEL_LEVEL if level else "") + (f"; {PROJECTION_LISTED}" if listed else "")

# --spreads: a spread's inverted stretches (below zero) are shaded between it
# and zero in its own colour, this opaque (plotting.add_rate_lines).
SPREAD_INVERSION_ALPHA = 0.2


# General government, all its levels together, where a level's letter would name one of them (batch 58.1).
GENERAL_LEVEL = "all"


def revenue_column(letter: str) -> str:
    """Return the macro frame's column for the revenue of the twelve months of one level of government, or of all together (``GENERAL_LEVEL``; --own-revenue, batch 58.1)."""
    return f"Own Revenue [{letter}] ($)"


REVENUE_COLUMNS = tuple(revenue_column(letter) for letter in (GENERAL_LEVEL, *COMPONENT_LETTERS))


def component_column(kind: str, letter: str) -> str:
    """Return the column holding one level's ``kind`` ("debt" or "interest"), e.g. ``"Debt [f] ($)"``."""
    return f"{kind.capitalize()} [{letter}] ($)"


# Wording for -r (debt and interest as a percentage of GDP) and -p (per
# person): the right axis label, and what is added to the legend labels and
# to the title's macro phrase. The -p axis label is per country (its currency).
RELATIVE_AXIS_LABEL = "Percent of TTM GDP (Log Scale)"
RELATIVE_LABEL_SUFFIX = " / TTM GDP"
RELATIVE_TITLE_SUFFIX = " as % of TTM GDP"
# --own-revenue (batch 58.1): each level of government over its own government's revenue, the aggregates over general government's.
REVENUE_AXIS_LABEL = "Percent of Own TTM Revenue (Log Scale)"
REVENUE_LABEL_SUFFIX = " / Own TTM Revenue"
REVENUE_TITLE_SUFFIX = " as % of Own TTM Revenue"
PER_CAPITA_SUFFIX = " per Capita"
# Ends the name of a government's debt or interest at the prices of what it buys itself (--constant:own, 58.2); the title and the axis name the month.
OWN_PRICES_SUFFIX = " at Own Prices"
# Ends the title when debt or interest is drawn for more than one level of
# government; the legend names the levels (Terry, 2026-09-27: the title need
# not repeat the legend where that makes it awkward).
LEVELS_TITLE_SUFFIX = " by Level of Government"


def _measure_suffixes(config: PlotConfig) -> tuple[str, str]:
    """Return ``(legend_suffix, title_suffix)`` for the measure ``config`` asks for ("" for dollars).

    At constant prices (batch 13.2) the title ends "at 2026-09 Prices", after
    "per Capita" when both; the legend's names stay as they are (the axis
    and the title say it once), but for GDP's "Nominal" (``macro_specs``).
    """
    if config.relative:
        return RELATIVE_LABEL_SUFFIX, RELATIVE_TITLE_SUFFIX
    if config.own_revenue:
        return REVENUE_LABEL_SUFFIX, REVENUE_TITLE_SUFFIX
    legend_suffix = PER_CAPITA_SUFFIX if config.per_capita else ""
    prices = "" if config.price_base is None else f" at {config.price_base:%Y-%m} Prices"
    return legend_suffix, legend_suffix + prices


def measure_title_suffix(config: PlotConfig) -> str:
    """The end of a title naming amounts in the measure ``config`` asks for (``_measure_suffixes``): " as % of TTM GDP", " per Capita", "" for amounts (the comparison chart's, batch 26)."""
    return _measure_suffixes(config)[1]


def ttm_title(title: str, *, in_percent: bool, in_points: bool) -> str:
    """A chart's title where its curves are drawn as their TTM changes (--ttm): ", TTM % Change" after it where every change is in per cent, ", TTM Change" where none is, ", TTM Changes" where both are drawn (a nation's chart, batch 54.17)."""
    return title + (", TTM Changes" if in_percent and in_points else ", TTM % Change" if in_percent else ", TTM Change")


def _with_suffix(label: str, suffix: str) -> str:
    """Add ``suffix`` to a legend label, before a closing parenthetical such as "(pre-1933)"."""
    if suffix and label.endswith(")") and " (" in label:
        head, _, tail = label.rpartition(" (")
        return f"{head}{suffix} ({tail}"
    return label + suffix


def _with_suffixes(specs: Iterable[tuple[str, bool, str, str]], suffix: str, config: PlotConfig) -> tuple[tuple[str, bool, str, str], ...]:
    """``specs`` (``CountryMetadata.macro_specs``), each label with the measure's ``suffix``; a government's debt or interest at its own prices says so too (``OWN_PRICES_SUFFIX``)."""
    own = OWN_PRICES_SUFFIX if config.own_prices else ""
    return tuple(
        (key, enabled, column, _with_suffix(label, suffix + (own if key.startswith(("debt", "market_debt", "interest")) else "")))
        for key, enabled, column, label in specs
    )


def _without_years(label: str) -> str:
    """Return a legend label without its closing parenthetical: "UK National Debt (pre-1975)" -> "UK National Debt"."""
    if label.endswith(")") and " (" in label:
        return label.rpartition(" (")[0]
    return label


@dataclass(frozen=True)
class CountryMetadata:
    """Labels, column names and title wording for one country's chart.

    ``*_label`` strings appear in the legend; ``*_title`` strings are the
    phrases assembled into the chart title for whichever series were drawn.
    Under -r and -p both are qualified (see ``_measure_suffixes``).
    """

    key: str
    country_name: str
    currency_prefix: str
    yield_title: str
    debt_column: str
    debt_label: str
    debt_title: str
    interest_column: str
    interest_label: str
    interest_title: str = "Interest Outlays"
    gdp_column: str = GDP_COLUMN
    gdp_label: str = "TTM Nominal GDP"
    # GDP's legend label at constant prices (--constant, batch 13.2), where
    # "Nominal" would be wrong; "Real GDP" is kept for the statistics
    # offices' own measure (deflated by GDP's prices, not consumers').
    constant_gdp_label: str = "TTM GDP"
    gdp_title: str = "TTM GDP"
    # Federal debt alone, for the years before the aggregate exists (None: no such curve).
    federal_debt_column: str | None = None
    federal_debt_label: str = ""
    federal_debt_title: str = ""
    # Central government's interest alone, for the years before general
    # government's (South Korea's to 2007, decision 260), or the general
    # budgets' alone (China's to 2018, decision 272); None: no such curve.
    central_interest_column: str | None = None
    central_interest_label: str = ""
    central_interest_title: str = ""
    # Net debt, drawn with the debt curve when chosen (--aggregate:LIST,
    # batch 10.4; None: no such curve). ``net_debt_title`` names it beside
    # gross debt ("Net Debt"), ``net_debt_alone_title`` without it, naming
    # the nation as the gross debt's phrase does.
    net_debt_column: str | None = None
    net_debt_label: str = ""
    net_debt_title: str = ""
    net_debt_alone_title: str = ""
    # Gross debt with its bonds at market prices, drawn with the debt curve
    # when chosen (batch 54.37; None: no such curve), its titles as net debt's.
    market_debt_column: str | None = None
    market_debt_label: str = ""
    market_debt_title: str = ""
    market_debt_alone_title: str = ""
    # A second debt of a nation's own, drawn with the debt curve when chosen by
    # its word in DEBT_AGGREGATES (China's as the IMF's staff estimate it, "imf",
    # decision 272; Mexico's public sector's, "public", decision 274; South
    # Africa's general government's, "general"; Brazil's by its central bank's
    # measure, "bcb"; None: no such curve), its titles as net debt's.
    second_debt: str = ""
    second_debt_column: str | None = None
    second_debt_label: str = ""
    second_debt_title: str = ""
    second_debt_alone_title: str = ""
    # The word the title phrases name the nation by, its adjective
    # ("Canadian", "German"; "US" and "UK" as they are), kept only in a
    # title's first phrase (batch 21, title_for). Terry, 2026-10-22 (batch
    # 22, decision 50): "the long-form adjectival form is to be preferred in
    # general ... only using the abbreviation when useful to keep the title
    # font size from having to shrink by a lot". The legend's labels keep
    # their own wording ("Aggregate CDN Public Debt").
    title_nation: str = ""
    # The short form put in place of ``title_nation`` in the first phrase
    # where the adjective would shrink the title a lot (title_for's
    # ``short``, chosen by legend.finish_legend_and_title): "CDN" for Canada
    # (Terry: "CDN is preferred, but for other nations use the international
    # standard"), for every other nation its ISO 3166-1 three-letter code
    # ("DEU"). "" for a nation whose word is short already ("US", "UK").
    # A nation added later gets both forms (decision 50).
    title_short: str = ""
    # Components (--debt:LETTERS): the name of each level, and the wording
    # around a name ("{}" is replaced by it, or in a title by nothing).
    level_names: tuple[tuple[str, str], ...] = (
        ("f", "Federal"), ("n", "Non-federal"), ("p", "Provincial"), ("m", "Municipal"),
    )
    component_debt_label: str = "{} Public Debt"
    component_interest_label: str = "{} TTM Interest Payable"
    component_debt_title: str = "{} Public Debt"
    component_interest_title: str = "{} Interest Outlays"

    def level_name(self, letter: str) -> str:
        """Return the name of level ``letter`` ("f" -> "Federal")."""
        return dict(self.level_names)[letter]

    def macro_axis_label(self, config: PlotConfig) -> str:
        """Return the right (macro) axis label for the measure ``config`` asks for (``amounts_axis_label``)."""
        if config.relative:
            return RELATIVE_AXIS_LABEL
        if config.own_revenue:
            return REVENUE_AXIS_LABEL
        master = config.master_conversion
        return amounts_axis_label(
            nation_by_key(self.key).currency if master is None else master.currency,
            per_capita=config.per_capita,
            month=None if config.price_base is None else f"{config.price_base:%Y-%m}",
            rate=None if master is None else master.rate_text,
        )

    def macro_specs(self, config: PlotConfig, *, aggregate_debt: bool = True) -> tuple[tuple[str, bool, str, str], ...]:
        """Return ``(style_key, enabled, column, label)`` for each macro curve, in legend order.

        Under -r GDP is the denominator and is not drawn itself. With
        components chosen, each of debt and interest is one line per level
        instead of the aggregate (and the federal-only debt before 1933 is
        simply the start of the federal line).

        ``aggregate_debt`` False: the aggregate's source failed, so the debt
        alone is drawn past the years its label gives and is named without
        them ("UK National Debt", not "UK National Debt (pre-1975)", when the
        ONS's gross debt fails and the national debt runs to 2016).

        The aggregate debts are those chosen that the nation has
        (``--aggregate:LIST``, ``Nation.view``; batch 10.4): gross debt, with
        the debt alone before it (Canada's federal debt to 1933, the UK's
        national debt to 1975), the UK's net debt, the debt at market
        value of the nations that have one (batch 54.37), China's by the
        IMF's estimate (decision 272), Mexico's public sector's (decision
        274), South Africa's general government's, and Brazil's by its central
        bank's measure.
        """
        suffix = _measure_suffixes(config)[0]
        gdp_label = self.gdp_label if config.price_base is None else self.constant_gdp_label
        # The levels it has, a synonym as the level it means (the UK's "n" as
        # "m"); none of them, its aggregate lines (batch 10.5, ``Nation.view``).
        letters = nation_by_key(self.key).view("components", config.components)
        if letters:
            specs = [
                (f"debt_{letter}", config.include_debt, component_column("debt", letter),
                 self.component_debt_label.format(self.level_name(letter)))
                for letter in letters
            ]
            specs.append(("gdp", config.draws_gdp, self.gdp_column, gdp_label))
            specs += [
                (f"interest_{letter}", config.include_interest, component_column("interest", letter),
                 self.component_interest_label.format(self.level_name(letter)))
                for letter in letters
            ]
            specs += _listed_specs(self.key, config) + _payments_specs(config)
            return _with_suffixes(specs, suffix, config)
        aggregates = nation_by_key(self.key).view("debt_aggregates", config.debt_aggregates)
        gross = config.include_debt and "gross" in aggregates
        specs = [
            ("debt", gross, self.debt_column, self.debt_label),
            ("gdp", config.draws_gdp, self.gdp_column, gdp_label),
            ("interest", config.include_interest, self.interest_column, self.interest_label),
        ]
        if self.central_interest_column is not None:
            # Chosen with interest, whose years before it it covers; listed after it (decision 260).
            specs.append(("central_interest", config.include_interest, self.central_interest_column, self.central_interest_label))
        if self.net_debt_column is not None:
            # Chosen with the debt curve, when among the aggregates; listed after gross debt.
            net = config.include_debt and "net" in aggregates
            specs.insert(1, ("net_debt", net, self.net_debt_column, self.net_debt_label))
        if self.market_debt_column is not None:
            # As net debt is (batch 54.37): chosen with the debt curve, listed after the debt at face value.
            market = config.include_debt and "market" in aggregates
            specs.insert(1, ("market_debt", market, self.market_debt_column, self.market_debt_label))
        if self.second_debt_column is not None:
            # The same (decision 272): listed after the nation's first.
            specs.insert(1, ("second_debt", config.include_debt and self.second_debt in aggregates, self.second_debt_column, self.second_debt_label))
        if self.federal_debt_column is not None:
            # Chosen with gross debt, whose years before it it covers; listed
            # straight after it. Without the aggregate it is named by its
            # legend label less the years, not by its title phrase, which may
            # word the nation differently (batch 22: "Federal Canadian Public
            # Debt" in a title).
            label = self.federal_debt_label if aggregate_debt else _without_years(self.federal_debt_label)
            specs.insert(1, ("federal_debt", gross, self.federal_debt_column, label))
        specs += _listed_specs(self.key, config) + _payments_specs(config)
        return _with_suffixes(specs, suffix, config)

    def title_for(
        self,
        *,
        yields_drawn: bool,
        macro_keys_drawn: Iterable[str],
        config: PlotConfig,
        rate_titles: Iterable[str] = (),
        extra_titles: Iterable[str] = (),
        short: bool = False,
    ) -> str:
        """Compose the chart title from the series that were actually drawn.

        ``extra_titles`` name the extra axes' curves drawn (batch 13.4; two at
        most, 14.1), last, after the right axis's curves and outside their -r
        or -p qualifier, which does not apply to them: "...; Aggregate Public
        Debt per Capita; Consumer Price Index", "Canada: Consumer Price Index
        & Population".

        Parts are joined with commas and a final ampersand, e.g.
        ``"U.S. Treasury Yields, Aggregate Public Debt & TTM GDP"``.
        Federal debt alone is named only when the aggregate is not drawn.
        Under -r and -p the macro phrase is qualified and set off from the
        yields by a semicolon, since the qualifier does not apply to them:
        ``"Canadian Benchmark Yields; Aggregate Public Debt & Interest
        Outlays as % of TTM GDP"``. ``rate_titles`` name the yield axis's other
        curves drawn (``ratesplot.rates``), after the yields, in the order
        given (the spreads first, ``plotting.draw_country``): "U.S. Treasury
        Yields, Spreads, Policy Rate, Aggregate Public Debt …".

        A title whose first phrase does not name the nation begins with it
        (batch 17.6, Terry 2026-10-20: every chart "should have the nation
        that pertains to the tab that it is plotted on included somewhere near
        the beginning of the main title"): "Canada: Policy Rate", "United
        States: TTM GDP & Interest Outlays". The yield and debt phrases name
        it ("Canadian Benchmark Yields", "Aggregate US Public Debt"), so a
        title beginning with one has no such prefix.

        The nation is named once (batch 21, Terry 2026-10-21: "once the
        country is identified in the main title, don't repeat it"): every
        phrase after the first drops it ("Aggregate Canadian Public Debt"
        becomes "Aggregate Public Debt"), and so after "Canada: " does every
        phrase. The legend keeps its labels, which name each series whole.

        ``short``: the first phrase names the nation by ``title_short``
        ("CDN Benchmark Yields"), the form drawn only where the adjective
        would shrink the title a lot (batch 22, decision 50). A nation with
        no short form, or a title beginning "Canada: ", is the same either way.

        With a real yield drawn (batch 13.3) the yields' phrase leaves off what
        it says of the nominal ones' source ("(Svensson fitted)"), which is not
        so of the real ones, and with only real yields drawn it says so: "German
        Federal Real Yields". With only made-up real rates drawn (batch 51.4 (b)) it
        says "Yields Less Target", their source's parenthesis kept after it, as they
        are drawn from its nominal yields: "German Federal Yields Less Target
        (Svensson fitted)"; "Yields Less Later Inflation" with only those (batch
        51.6), "Yields Less Target and Less Later Inflation" with both kinds.

        The terms judged are those the chart draws, the list as this nation
        views it (``Nation.view``), not the list as given: ``--yields:10y,r30``
        draws Germany's 10-year alone, and its title keeps "(Svensson fitted)"
        (batch 54.19: with no nation keeping a yield list of its own, a list for
        every chart naming a real term reached nations that lack it).

        The UK's 1- and 3-month, bills' and swaps' (50.4), are no gilt's: with
        only those drawn, "UK Short-Term Yields" (``SHORT_TERMS_ALONE``). Its
        monthly averages are of actual gilts, not of the fitted curve: a chart
        that ends before any chosen term's own days keeps "UK Gilt Yields" alone.
        """
        yield_phrase = self.yield_title
        nation = nation_by_key(self.key)
        terms = tuple(nation.view("yield_terms", config.yield_terms)) if nation is not None else tuple(config.yield_terms)
        short_terms, short_title = SHORT_TERMS_ALONE.get(self.key, ((), ""))
        if terms and all(term in short_terms for term in terms):
            yield_phrase = short_title
        elif self.key == "uk" and config.end is not None and all(
            config.end < UK_DAYS_FROM.get(YIELD_TERMS[MADE_UP_NOMINAL.get(term, term)], UK_DAYS_FROM["10-Year"]) for term in terms if term not in short_terms
        ):
            yield_phrase = yield_phrase.split(" (")[0]
        real_drawn = [term for term in terms if term in REAL_YIELD_TERMS]
        if real_drawn:
            yield_phrase = yield_phrase.split(" (")[0]
            if len(real_drawn) == len(terms):
                yield_phrase = yield_phrase.replace(" Yields", " Real Yields")
        made_up_drawn = [term for term in terms if term in MADE_UP_TERMS]
        if made_up_drawn and len(made_up_drawn) == len(terms):
            less = [words for words, terms in ((less_target_words(self.key), LESS_TARGET_TERMS), ("Less Later Inflation", LESS_LATER_TERMS))
                    if any(term in terms for term in made_up_drawn)]
            head, bracket, source = yield_phrase.partition(" (")
            yield_phrase = f"{head} {' and '.join(less)}{bracket}{source}"
        drawn = set(macro_keys_drawn)
        if "debt" in drawn:
            drawn.discard("federal_debt")
        if "interest" in drawn:
            drawn.discard("central_interest")
        # The balance of payments' pair is one phrase, after the other amounts
        # (batch 23): "TTM Exports and Imports".
        payments_parts = [PAYMENTS_TITLES[config.payments_items[0]]] if drawn & set(_PAYMENTS_KEYS) else []
        drawn -= {*_PAYMENTS_KEYS, "payments_balance"}  # the pair's phrase does for its balance (54.46)
        macro_titles = {
            "debt": self.debt_title,
            "federal_debt": self.federal_debt_title,
            # Beside gross debt "Net Debt"; without it, named whole (batch 10.4).
            "net_debt": self.net_debt_title if "debt" in drawn else self.net_debt_alone_title,
            "market_debt": self.market_debt_title if "debt" in drawn else self.market_debt_alone_title,
            "second_debt": self.second_debt_title if "debt" in drawn else self.second_debt_alone_title,
            "gdp": self.gdp_title,
            "interest": self.interest_title,
            "central_interest": self.central_interest_title,
            "listed": LISTED_LABEL,
        }
        # Component lines ("debt_f", "interest_p" …). A single level is named,
        # "Federal Canadian Public Debt"; with more, the legend names them and
        # the title ends "… by Level of Government" (after the -r / -p
        # qualifier, set off by a comma). Debt and interest split alike are
        # named once, after GDP: "TTM GDP & Canadian Public Debt and Interest
        # Outlays by Level of Government", "Federal Canadian Public Debt and
        # Interest Outlays" (the phrases as built; "Canadian" is dropped below
        # unless it comes first).
        levels = {
            kind: [letter for letter in COMPONENT_LETTERS if f"{kind}_{letter}" in drawn] for kind in ("debt", "interest")
        }
        split = [kind for kind in ("debt", "interest") if levels[kind]]
        by_level = any(len(levels[kind]) > 1 for kind in split)
        names = {kind: "" if by_level else self.level_name(levels[kind][0]) for kind in split}
        templates = {"debt": self.component_debt_title, "interest": self.component_interest_title}
        # The phrases that name the nation: the yields' and the debt's.
        naming = {yield_phrase, self.debt_title, self.federal_debt_title} | (
            {self.net_debt_alone_title, self.market_debt_alone_title, self.second_debt_alone_title} - {""})
        if len(split) == 2 and names["debt"] == names["interest"]:
            both = templates["debt"].format(names["debt"]).strip() + " and " + templates["interest"].format("").strip()
            naming.add(both)
            macro_parts = [macro_titles[key] for key in ("gdp", "listed") if key in drawn] + [both]
        else:
            for kind in split:
                drawn.add(kind)
                macro_titles[kind] = templates[kind].format(names[kind]).strip()
            naming.add(macro_titles["debt"])
            macro_parts = [macro_titles[key] for key in macro_titles if key in drawn]
        macro_parts += payments_parts
        levels_suffix = LEVELS_TITLE_SUFFIX if by_level else ""
        yield_parts = ([yield_phrase] if yields_drawn else []) + list(dict.fromkeys(rate_titles))
        index_parts = [title for title in extra_titles if title]
        parts = yield_parts + macro_parts + index_parts
        if not parts:
            chosen = config.draws_price_index or config.population or config.share_prices  # by the month: a short window can hold no figure of theirs
            return f"{self.country_name}: no figure in the window" if chosen else f"{self.country_name}: no series selected"
        nation = "" if parts[0] in naming else f"{self.country_name}: "
        # The nation named once: the first phrase keeps it (when it names it,
        # nothing else does); every later phrase that names it drops it.
        parts = [
            part if index == 0 or part not in naming else _nation_word_replaced(part, self.title_nation, "")
            for index, part in enumerate(parts)
        ]
        if short and self.title_short and not nation:
            parts[0] = _nation_word_replaced(parts[0], self.title_nation, self.title_short)
        yield_parts, macro_parts, index_parts = (
            parts[: len(yield_parts)], parts[len(yield_parts) : len(parts) - len(index_parts)], parts[len(parts) - len(index_parts) :]
        )
        title_suffix = _measure_suffixes(config)[1]
        if title_suffix and macro_parts:
            macro_phrase = _join_title_parts(macro_parts) + title_suffix + ("," if levels_suffix else "") + levels_suffix
            return nation + "; ".join(yield_parts + [macro_phrase] + index_parts)
        if levels_suffix and index_parts:
            # "... by Level of Government" qualifies the macro phrase alone.
            return nation + "; ".join([_join_title_parts(yield_parts + macro_parts) + levels_suffix] + index_parts)
        return nation + _join_title_parts(parts) + levels_suffix


# The balance of payments' two curves' style keys (MACRO_PLOT_STYLES), credits first.
_PAYMENTS_KEYS = ("payments_credits", "payments_debits")


def _listed_specs(key: str, config: PlotConfig) -> list[tuple[str, bool, str, str]]:
    """The ``macro_specs`` entry of the value of nation ``key``'s listed companies (25.1), after its interest."""
    return [("listed", config.draws_listed, LISTED_COLUMN, listed_label(key))]


def _payments_specs(config: PlotConfig) -> list[tuple[str, bool, str, str]]:
    """The balance of payments' two ``macro_specs`` entries (batch 23): the pair chosen, credits then debits, after every other amount."""
    labels = PAYMENTS_LABELS[config.payments_items[0]]
    return [(key, config.draws_payments, column, label) for key, column, label in zip(_PAYMENTS_KEYS, PAYMENTS_COLUMNS, labels)]


def payments_balance_label(config: PlotConfig) -> str:
    """The balance's name where it is a curve of its own (54.46), in the pair's measure as the pair's are: "TTM Current Account Balance", "... / TTM GDP", "... per Capita"."""
    return _with_suffix(PAYMENTS_BALANCE_LABELS[config.payments_items[0]], _measure_suffixes(config)[0])


def _nation_word_replaced(phrase: str, nation: str, word: str) -> str:
    """Return a title phrase with the word that names the nation replaced by ``word``, or dropped when it is "".

    "Aggregate Canadian Public Debt" -> "Aggregate Public Debt" (``word`` "")
    or "Aggregate CDN Public Debt" (``word`` "CDN"). The nation's own word
    may be two, "South Korean".
    """
    words, own = phrase.split(" "), nation.split(" ")
    at = next((place for place in range(len(words)) if words[place : place + len(own)] == own), None)
    if at is None:
        raise ValueError(f"title phrase {phrase!r} does not name the nation by {nation!r}")
    words[at : at + len(own)] = [word] if word else []
    return " ".join(words)


def _join_title_parts(parts: list[str]) -> str:
    """Join title phrases with commas and a final ampersand: "A, B & C"."""
    if len(parts) == 1:
        return parts[0]
    return f"{', '.join(parts[:-1])} & {parts[-1]}"


def _at_market_value(column: str, named: str, title: str | None = None) -> dict[str, str]:
    """A nation's four fields of its debt at market value (``CountryMetadata``): its column, and ``named``, the debt as the legend names it; ``title``, as the title does where the two differ (batch 54.55)."""
    return {
        "market_debt_column": column, "market_debt_label": f"{named} (market value)",
        "market_debt_title": "Debt at Market Value", "market_debt_alone_title": f"{title or named} at Market Value",
    }


CDN = CountryMetadata(
    key="cdn",
    country_name="Canada",
    currency_prefix=CURRENCY_SYMBOLS["CAD"],
    # The titles name the nation by its adjective, the legend by CDN (batch 22).
    yield_title="Canadian Benchmark Yields",
    title_nation="Canadian",
    title_short="CDN",
    debt_column=CDN_DEBT_COLUMN,
    debt_label="Aggregate CDN Public Debt",
    debt_title="Aggregate Canadian Public Debt",
    # Its debt securities at market value, the rest of it as at face value (Statistics Canada's; batch 54.55).
    **_at_market_value(CDN_MARKET_DEBT_COLUMN, "Aggregate CDN Public Debt", "Aggregate Canadian Public Debt"),
    interest_column=CDN_INTEREST_COLUMN,
    interest_label="TTM Interest Payable",
    federal_debt_column=CDN_FEDERAL_DEBT_COLUMN,
    federal_debt_label="Federal CDN Public Debt (pre-1933)",
    federal_debt_title="Federal Canadian Public Debt",
    component_debt_label="{} CDN Public Debt",
    component_debt_title="{} Canadian Public Debt",
)

US = CountryMetadata(
    key="us",
    country_name="United States",
    currency_prefix=CURRENCY_SYMBOLS["USD"],
    yield_title="U.S. Treasury Yields",
    # "U.S." in the yields' phrase, which always comes first; "US" in the rest.
    title_nation="US",
    debt_column=US_DEBT_COLUMN,
    debt_label="Aggregate US Public Debt",
    debt_title="Aggregate US Public Debt",
    # The federal debt alone is at market value: none is published of the states' and local governments' (batch 54.55).
    market_debt_column=US_MARKET_DEBT_COLUMN,
    market_debt_label="Aggregate US Public Debt (market value; state & local at face value)",
    market_debt_title="Debt with Federal at Market Value",
    market_debt_alone_title="Aggregate US Public Debt with Federal at Market Value",
    interest_column=US_INTEREST_COLUMN,
    interest_label="TTM Interest Payable",
    # FRED has federal and state-and-local debt and interest quarterly; state
    # and local apart are yearly (Census debt, BEA interest) and split the
    # quarterly combined figures (see us_data).
    level_names=(("f", "Federal"), ("n", "State & Local"), ("p", "State"), ("m", "Local")),
    component_debt_label="{} US Public Debt",
    component_debt_title="{} US Public Debt",
)

UK = CountryMetadata(
    key="uk",
    country_name="United Kingdom",
    currency_prefix=CURRENCY_SYMBOLS["GBP"],
    # The Bank of England's fitted par yields (monthly averages of gilt
    # redemption yields before them): the title says which kind they are.
    yield_title="UK Gilt Yields (fitted par)",
    title_nation="UK",
    debt_column=UK_DEBT_COLUMN,
    debt_label="UK General Government Gross Debt",
    debt_title="UK General Government Gross Debt",
    **_at_market_value(UK_MARKET_DEBT_COLUMN, "UK General Government Debt"),
    interest_column=UK_INTEREST_COLUMN,
    # ONS NMYX: interest (and the odd dividend) the government sector pays
    # outside itself, so consolidated as the other aggregates are. The label
    # does not say so, as Canada's and the U.S.' do not: "consolidated" only
    # where it tells a figure from an unconsolidated one a reader could ask
    # for (Terry, 2026-10-28, batch 31.5), and the UK offers no such total.
    interest_label="TTM Interest Paid",
    federal_debt_column=UK_NATIONAL_DEBT_COLUMN,
    federal_debt_label="UK National Debt (pre-1975)",
    federal_debt_title="UK National Debt",
    # ONS HF6W: public sector net debt excluding the public sector banks,
    # the UK's own headline measure, beside gross general government debt
    # when chosen (batch 10.4).
    net_debt_column=UK_NET_DEBT_COLUMN,
    net_debt_label="UK Public Sector Net Debt (ex banks)",
    net_debt_title="Net Debt",
    net_debt_alone_title="UK Public Sector Net Debt",
    # Central and local government only: the devolved governments are inside
    # central government in the UK accounts, so there is no "p" level, and
    # the non-central level "n" is local government (ratesplot.uk_data).
    level_names=(("f", "Central"), ("n", "Local"), ("p", "Devolved"), ("m", "Local")),
    component_debt_label="{} UK Public Debt",
    component_debt_title="{} UK Public Debt",
)

DE = CountryMetadata(
    key="de",
    country_name="Germany",
    currency_prefix=CURRENCY_SYMBOLS["EUR"],
    # The Bundesbank's Svensson term structure: zero-coupon yields fitted to
    # the Federal securities' prices; the title says which kind they are.
    yield_title="German Federal Yields (Svensson fitted)",
    title_nation="German",
    title_short="DEU",
    debt_column=DE_DEBT_COLUMN,
    debt_label="German General Government Gross Debt",
    debt_title="German General Government Gross Debt",
    **_at_market_value(DE_MARKET_DEBT_COLUMN, "German General Government Debt"),
    interest_column=DE_INTEREST_COLUMN,
    # D.41 payable by general government, consolidated (less than the sum of
    # its subsectors' by 0.2 % on average, 2002-2026); not said in the label,
    # as for the UK (batch 31.5).
    interest_label="TTM Interest Payable",
    # Bund, Länder, Gemeinden (ratesplot.de_data); the social security funds
    # are no level of the chart.
    level_names=(("f", "Federal"), ("n", "Länder & Local"), ("p", "Länder"), ("m", "Local")),
    component_debt_label="{} German Public Debt",
    component_debt_title="{} German Public Debt",
)

# France (batch 14.3, ratesplot.euro_data): the OECD's monthly 10-year (on
# FRED); Eurostat's debt, interest, GDP and population, Germany's queries
# with FR in place of DE.
FR = CountryMetadata(
    key="fr",
    country_name="France",
    currency_prefix=CURRENCY_SYMBOLS["EUR"],
    # The Banque de France's daily yields of its OATs at constant maturity
    # (Webstat's TEC series, 9.14); the 10-year the OECD's monthly average
    # before 2004-11.
    yield_title="French OAT Yields (constant maturity)",
    title_nation="French",
    title_short="FRA",
    debt_column=FR_DEBT_COLUMN,
    debt_label="French General Government Gross Debt",
    debt_title="French General Government Gross Debt",
    **_at_market_value(FR_MARKET_DEBT_COLUMN, "French General Government Debt"),
    interest_column=FR_INTEREST_COLUMN,
    # D.41 payable by general government, consolidated, as Germany's.
    interest_label="TTM Interest Payable",
    # État and the administrations publiques locales; no state level, and
    # the social security funds are no level of the chart (as Germany's).
    level_names=(("f", "Central"), ("n", "Local"), ("p", "Regional"), ("m", "Local")),
    component_debt_label="{} French Public Debt",
    component_debt_title="{} French Public Debt",
)

# Portugal (batch 14.3, decision 175, ratesplot.euro_data): as France.
PT = CountryMetadata(
    key="pt",
    country_name="Portugal",
    currency_prefix=CURRENCY_SYMBOLS["EUR"],
    # The Banco de Portugal's daily yields of its fixed-rate Treasury bonds by
    # residual maturity (BPstat, 9.13); the OECD's monthly 10-year before.
    yield_title="Portuguese Treasury Bond Yields",
    title_nation="Portuguese",
    title_short="PRT",
    debt_column=PT_DEBT_COLUMN,
    debt_label="Portuguese General Government Gross Debt",
    debt_title="Portuguese General Government Gross Debt",
    **_at_market_value(PT_MARKET_DEBT_COLUMN, "Portuguese General Government Debt"),
    interest_column=PT_INTEREST_COLUMN,
    # D.41 payable by general government, consolidated, as Germany's.
    interest_label="TTM Interest Payable",
    # Central and local government; no state level, and the social security
    # funds are no level of the chart (as France's).
    level_names=(("f", "Central"), ("n", "Local"), ("p", "Regional"), ("m", "Local")),
    component_debt_label="{} Portuguese Public Debt",
    component_debt_title="{} Portuguese Public Debt",
)

# Italy (batch 14.3, decision 177, ratesplot.euro_data): as France.
IT = CountryMetadata(
    key="it",
    country_name="Italy",
    currency_prefix=CURRENCY_SYMBOLS["EUR"],
    # The OECD's long-term rate: the 10-year benchmark bond's yield, a
    # monthly average.
    yield_title="Italian Government 10-Year Yield (monthly average)",
    title_nation="Italian",
    title_short="ITA",
    debt_column=IT_DEBT_COLUMN,
    debt_label="Italian General Government Gross Debt",
    debt_title="Italian General Government Gross Debt",
    **_at_market_value(IT_MARKET_DEBT_COLUMN, "Italian General Government Debt"),
    interest_column=IT_INTEREST_COLUMN,
    # D.41 payable by general government, consolidated, as Germany's.
    interest_label="TTM Interest Payable",
    # Central and local government; no state level, and the social security
    # funds are no level of the chart (as France's).
    level_names=(("f", "Central"), ("n", "Local"), ("p", "Regional"), ("m", "Local")),
    component_debt_label="{} Italian Public Debt",
    component_debt_title="{} Italian Public Debt",
)

# Spain (batch 14.3, decision 180, ratesplot.euro_data): as France, with a regional level.
ES = CountryMetadata(
    key="es",
    country_name="Spain",
    currency_prefix=CURRENCY_SYMBOLS["EUR"],
    # The Banco de España's daily yields of the State's bonds on the
    # secondary market (batch 51.3); the OECD's monthly 10-year before 1991-11.
    yield_title="Spanish Government Bond Yields",
    title_nation="Spanish",
    title_short="ESP",
    debt_column=ES_DEBT_COLUMN,
    debt_label="Spanish General Government Gross Debt",
    debt_title="Spanish General Government Gross Debt",
    **_at_market_value(ES_MARKET_DEBT_COLUMN, "Spanish General Government Debt"),
    interest_column=ES_INTEREST_COLUMN,
    # D.41 payable by general government, consolidated, as Germany's.
    interest_label="TTM Interest Payable",
    # Central, regional (the autonomous communities: Eurostat's state
    # government, S1312) and local government, as Germany's federal, Länder
    # and local; the social security funds are no level of the chart.
    level_names=(("f", "Central"), ("n", "Regional & Local"), ("p", "Regional"), ("m", "Local")),
    component_debt_label="{} Spanish Public Debt",
    component_debt_title="{} Spanish Public Debt",
)

# The Netherlands (batch 14.3, decision 182, ratesplot.euro_data): as France.
NL = CountryMetadata(
    key="nl",
    country_name="Netherlands",
    currency_prefix=CURRENCY_SYMBOLS["EUR"],
    # The OECD's long-term rate: the 10-year benchmark bond's yield, a
    # monthly average.
    yield_title="Dutch Government 10-Year Yield (monthly average)",
    title_nation="Dutch",
    title_short="NLD",
    debt_column=NL_DEBT_COLUMN,
    debt_label="Dutch General Government Gross Debt",
    debt_title="Dutch General Government Gross Debt",
    **_at_market_value(NL_MARKET_DEBT_COLUMN, "Dutch General Government Debt"),
    interest_column=NL_INTEREST_COLUMN,
    # D.41 payable by general government, consolidated, as Germany's.
    interest_label="TTM Interest Payable",
    # Central and local government; no state level, and the social security
    # funds are no level of the chart (as France's).
    level_names=(("f", "Central"), ("n", "Local"), ("p", "Regional"), ("m", "Local")),
    component_debt_label="{} Dutch Public Debt",
    component_debt_title="{} Dutch Public Debt",
)

# Japan (batch 14.3, decision 188, ratesplot.jp_data).
JP = CountryMetadata(
    key="jp",
    country_name="Japan",
    currency_prefix=CURRENCY_SYMBOLS["JPY"],
    # The Ministry of Finance's yields at constant maturities, daily.
    yield_title="Japanese Government Bond Yields (constant maturity)",
    title_nation="Japanese",
    title_short="JPN",
    debt_column=JP_DEBT_COLUMN,
    # General government's loans and debt securities at face value, the BIS's
    # (batch 54.37, decision 253); at market value, when chosen, the Bank of
    # Japan's flow of funds, not consolidated (jp_data).
    debt_label="Japanese General Government Debt (face value)",
    debt_title="Japanese General Government Debt",
    market_debt_column=JP_MARKET_DEBT_COLUMN,
    market_debt_label="Japanese General Government Debt (market value)",
    market_debt_title="Debt at Market Value",
    market_debt_alone_title="Japanese General Government Debt at Market Value",
    interest_column=JP_INTEREST_COLUMN,
    interest_label="TTM Interest Paid",
    # Central and local government; the social security funds are no level
    # of the chart (as Germany's).
    level_names=(("f", "Central"), ("n", "Local"), ("p", "Regional"), ("m", "Local")),
    component_debt_label="{} Japanese Public Debt",
    component_debt_title="{} Japanese Public Debt",
)

# Australia (batch 14.3, decision 195, ratesplot.au_data).
AU = CountryMetadata(
    key="au",
    country_name="Australia",
    currency_prefix=CURRENCY_SYMBOLS["AUD"],
    # The Reserve Bank's yields on Australian Government bonds, interpolated.
    yield_title="Australian Government Bond Yields",
    title_nation="Australian",
    title_short="AUS",
    debt_column=AU_DEBT_COLUMN,
    # General government's loans and debt securities at face value, the BIS's
    # (batch 54.37, decision 253); at market value, when chosen, the ABS's
    # financial accounts (au_data).
    debt_label="Australian General Government Debt (face value)",
    debt_title="Australian General Government Debt",
    market_debt_column=AU_MARKET_DEBT_COLUMN,
    market_debt_label="Australian General Government Debt (market value)",
    market_debt_title="Debt at Market Value",
    market_debt_alone_title="Australian General Government Debt at Market Value",
    interest_column=AU_INTEREST_COLUMN,
    interest_label="TTM Interest Paid",
    # The national government, and state and local government together.
    level_names=(("f", "National"), ("n", "State and Local"), ("p", "State"), ("m", "Local")),
    component_debt_label="{} Australian Public Debt",
    component_debt_title="{} Australian Public Debt",
)

# Finland (batch 14.3, decision 210, ratesplot.euro_data): as France.
FI = CountryMetadata(
    key="fi",
    country_name="Finland",
    currency_prefix=CURRENCY_SYMBOLS["EUR"],
    # Eurostat's long-term rate (the EMU convergence criterion): a government
    # bond's yield at about ten years, a monthly average.
    yield_title="Finnish Government 10-Year Yield (monthly average)",
    title_nation="Finnish",
    title_short="FIN",
    debt_column=FI_DEBT_COLUMN,
    debt_label="Finnish General Government Gross Debt",
    debt_title="Finnish General Government Gross Debt",
    **_at_market_value(FI_MARKET_DEBT_COLUMN, "Finnish General Government Debt"),
    interest_column=FI_INTEREST_COLUMN,
    # D.41 payable by general government, consolidated, as Germany's.
    interest_label="TTM Interest Payable",
    # Central and local government; no state level, and the social security
    # funds are no level of the chart (as France's).
    level_names=(("f", "Central"), ("n", "Local"), ("p", "Regional"), ("m", "Local")),
    component_debt_label="{} Finnish Public Debt",
    component_debt_title="{} Finnish Public Debt",
)

# Ireland (batch 14.3, decision 211, ratesplot.euro_data): as France.
IE = CountryMetadata(
    key="ie",
    country_name="Ireland",
    currency_prefix=CURRENCY_SYMBOLS["EUR"],
    # The OECD's long-term interest rate, the government's 10-year bonds, a
    # monthly average.
    yield_title="Irish Government 10-Year Yield (monthly average)",
    title_nation="Irish",
    title_short="IRL",
    debt_column=IE_DEBT_COLUMN,
    debt_label="Irish General Government Gross Debt",
    debt_title="Irish General Government Gross Debt",
    **_at_market_value(IE_MARKET_DEBT_COLUMN, "Irish General Government Debt"),
    interest_column=IE_INTEREST_COLUMN,
    # D.41 payable by general government, consolidated, as Germany's.
    interest_label="TTM Interest Payable",
    # Central and local government; no state level, and the social security
    # funds owe nothing.
    level_names=(("f", "Central"), ("n", "Local"), ("p", "Regional"), ("m", "Local")),
    component_debt_label="{} Irish Public Debt",
    component_debt_title="{} Irish Public Debt",
)

# Denmark (batch 14.3, decision 212, ratesplot.euro_data): as France, in kroner.
DK = CountryMetadata(
    key="dk",
    country_name="Denmark",
    currency_prefix=CURRENCY_SYMBOLS["DKK"],
    # Eurostat's long-term rate (the EMU convergence criterion), as
    # Finland's: a government bond's yield at about ten years, a monthly
    # average.
    yield_title="Danish Government 10-Year Yield (monthly average)",
    title_nation="Danish",
    title_short="DNK",
    debt_column=DK_DEBT_COLUMN,
    debt_label="Danish General Government Gross Debt",
    debt_title="Danish General Government Gross Debt",
    **_at_market_value(DK_MARKET_DEBT_COLUMN, "Danish General Government Debt"),
    interest_column=DK_INTEREST_COLUMN,
    # D.41 payable by general government, consolidated, as Germany's.
    interest_label="TTM Interest Payable",
    # Central and local government; no state level, and the social security
    # funds are no level of the chart (as France's).
    level_names=(("f", "Central"), ("n", "Local"), ("p", "Regional"), ("m", "Local")),
    component_debt_label="{} Danish Public Debt",
    component_debt_title="{} Danish Public Debt",
)

# Norway (batch 14.3, decision 215, ratesplot.euro_data): as France, in kroner.
NO = CountryMetadata(
    key="no",
    country_name="Norway",
    currency_prefix=CURRENCY_SYMBOLS["NOK"],
    # The OECD's long-term interest rate, the government's 10-year bonds, a
    # monthly average (as Ireland's).
    yield_title="Norwegian Government 10-Year Yield (monthly average)",
    title_nation="Norwegian",
    title_short="NOR",
    debt_column=NO_DEBT_COLUMN,
    debt_label="Norwegian General Government Gross Debt",
    debt_title="Norwegian General Government Gross Debt",
    **_at_market_value(NO_MARKET_DEBT_COLUMN, "Norwegian General Government Debt"),
    interest_column=NO_INTEREST_COLUMN,
    # D.41 payable by general government, consolidated, as Germany's.
    interest_label="TTM Interest Payable",
    # Central and local government; no state level, and no social security
    # funds (both empty in Eurostat's tables).
    level_names=(("f", "Central"), ("n", "Local"), ("p", "Regional"), ("m", "Local")),
    component_debt_label="{} Norwegian Public Debt",
    component_debt_title="{} Norwegian Public Debt",
)

# South Korea (batch 14.3, decision 260, ratesplot.kr_data).
KR = CountryMetadata(
    key="kr",
    country_name="South Korea",
    currency_prefix=CURRENCY_SYMBOLS["KRW"],
    # The OECD's long-term interest rate, the government's 10-year bonds, a
    # monthly average (as Norway's).
    yield_title="South Korean Government 10-Year Yield (monthly average)",
    title_nation="South Korean",
    title_short="KOR",
    debt_column=KR_DEBT_COLUMN,
    # General government's loans and debt securities at market value, the only
    # valuation the BIS has for Korea, so named as Japan's is where it is drawn
    # alone.
    debt_label="South Korean General Government Debt (market value)",
    debt_title="South Korean General Government Debt at Market Value",
    interest_column=KR_INTEREST_COLUMN,
    interest_label="TTM Interest Payable",
    # Central government's alone, before general government's begins with 2007.
    central_interest_column=KR_CENTRAL_INTEREST_COLUMN,
    central_interest_label="TTM Central Government Interest (pre-2007)",
    central_interest_title="Central Government Interest Outlays",
    # Central government, its social security funds in it, and local government.
    level_names=(("f", "Central"), ("n", "Local"), ("p", "Regional"), ("m", "Local")),
    component_debt_label="{} South Korean Public Debt",
    component_debt_title="{} South Korean Public Debt",
)

# India (batch 14.3, decision 264, ratesplot.in_data).
IN = CountryMetadata(
    key="in",
    country_name="India",
    currency_prefix=CURRENCY_SYMBOLS["INR"],
    # The 10-year a monthly average from 2005 (the OECD's, before it the
    # IMF's), a month-end yield before; the other terms month-end yields.
    yield_title="Indian Government Bond Yields (monthly)",
    title_nation="Indian",
    title_short="IND",
    debt_column=IN_DEBT_COLUMN,
    # The liabilities of the central and state governments at face value, the
    # BIS's, named as Japan's and Australia's from the same source.
    debt_label="Indian General Government Debt (face value)",
    debt_title="Indian General Government Debt",
    interest_column=IN_INTEREST_COLUMN,
    interest_label="TTM Interest Paid",
    # The Centre, and the states and union territories with a legislature.
    level_names=(("f", "Central"), ("n", "State"), ("p", "State"), ("m", "Local")),
    component_debt_label="{} Indian Public Debt",
    component_interest_label="{} TTM Interest Paid",
    component_debt_title="{} Indian Public Debt",
)

# China (batch 14.3, decision 271, ratesplot.cn_data).
CN = CountryMetadata(
    key="cn",
    country_name="China",
    currency_prefix=CURRENCY_SYMBOLS["CNY"],
    # The Ministry of Finance's curve, daily.
    yield_title="Chinese Government Bond Yields",
    title_nation="Chinese",
    title_short="CHN",
    # The official debt: the central government's and local governments' by
    # law; when chosen, the IMF staff's yearly estimate, which takes in part of
    # what the local governments' financing vehicles owe, the BIS's figures.
    debt_column=CN_DEBT_COLUMN,
    debt_label="Chinese General Government Debt (official)",
    debt_title="Chinese General Government Debt",
    second_debt="imf",
    second_debt_column=CN_IMF_DEBT_COLUMN,
    second_debt_label="Chinese General Government Debt (IMF estimate)",
    second_debt_title="Debt by the IMF's Estimate",
    second_debt_alone_title="Chinese General Government Debt by the IMF's Estimate",
    interest_column=CN_INTEREST_COLUMN,
    interest_label="TTM Interest Paid",
    # Without what local governments pay on their special debt, known from 2018.
    central_interest_column=CN_BUDGET_INTEREST_COLUMN,
    central_interest_label="TTM General Budget Interest (pre-2018)",
    central_interest_title="General Budget Interest Outlays",
    level_names=(("f", "Central"), ("n", "Local"), ("p", "Provincial"), ("m", "Local")),
    component_debt_label="{} Chinese Public Debt",
    component_interest_label="{} TTM Interest Paid",
    component_debt_title="{} Chinese Public Debt",
)

# Mexico (batch 14.3, ratesplot.mx_data).
MX = CountryMetadata(
    key="mx",
    country_name="Mexico",
    currency_prefix=CURRENCY_SYMBOLS["MXN"],
    # The bills' (Cetes) and the bonds' (Mbonos, Udibonos).
    yield_title="Mexican Government Yields",
    title_nation="Mexican",
    title_short="MEX",
    debt_column=MX_DEBT_COLUMN,
    debt_label="Mexican General Government Debt",
    debt_title="Mexican General Government Debt",
    # The federal government's alone, for the years before the general
    # government's is published.
    federal_debt_column=MX_FEDERAL_DEBT_COLUMN,
    federal_debt_label="Mexican Federal Debt (pre-2008)",
    federal_debt_title="Mexican Federal Debt",
    # When chosen, the public sector's (decision 274): general government's and
    # that of Pemex, the electricity company and the development banks.
    second_debt="public",
    second_debt_column=MX_PUBLIC_DEBT_COLUMN,
    second_debt_label="Mexican Public Sector Debt (incl. Pemex, state banks)",
    second_debt_title="Public Sector Debt",
    second_debt_alone_title="Mexican Public Sector Debt",
    # The federal government's financing cost: the states' and municipalities'
    # interest, 5 to 11 % of it more, is published once a year.
    interest_column=MX_INTEREST_COLUMN,
    interest_label="TTM Federal Interest Paid",
    interest_title="Federal Interest Outlays",
    level_names=(("f", "Federal"), ("n", "State & Municipal"), ("p", "State & Municipal"), ("m", "Municipal")),
    component_debt_label="{} Mexican Public Debt",
    component_interest_label="{} TTM Interest Paid",
    component_debt_title="{} Mexican Public Debt",
)

# South Africa (batch 14.3, ratesplot.za_data).
ZA = CountryMetadata(
    key="za",
    country_name="South Africa",
    currency_prefix=CURRENCY_SYMBOLS["ZAR"],
    # The 91-day bill's and that of bonds of about 10 years, both by the month.
    yield_title="South African Government Yields (monthly)",
    title_nation="South African",
    title_short="ZAF",
    # The BIS's "general government", which is the national government's, so
    # named for what it is.
    debt_column=ZA_DEBT_COLUMN,
    debt_label="South African National Government Debt",
    debt_title="South African National Government Debt",
    # When chosen, general government's, the World Bank's: bonds, loans,
    # payables and pension schemes.
    second_debt="general",
    second_debt_column=ZA_GENERAL_DEBT_COLUMN,
    second_debt_label="South African General Government Debt (every liability)",
    second_debt_title="General Government Debt",
    second_debt_alone_title="South African General Government Debt",
    # The national government's, 95 % of general government's.
    interest_column=ZA_INTEREST_COLUMN,
    interest_label="TTM National Government Interest Paid",
    interest_title="National Government Interest Outlays",
)

# Brazil (batch 14.3, ratesplot.br_data).
BR = CountryMetadata(
    key="br",
    country_name="Brazil",
    currency_prefix=CURRENCY_SYMBOLS["BRL"],
    # The bills' and bonds' at fixed rates (LTN, NTN-F) and the real bonds' (NTN-B).
    yield_title="Brazilian Government Yields",
    title_nation="Brazilian",
    title_short="BRA",
    # The BIS's, every Treasury bond its central bank holds in it, as in other
    # nations' figures.
    debt_column=BR_DEBT_COLUMN,
    debt_label="Brazilian General Government Debt",
    debt_title="Brazilian General Government Debt",
    # When chosen, by the central bank's measure, the one Brazil quotes: of the
    # bonds it holds only those lent out against deposits.
    second_debt="bcb",
    second_debt_column=BR_BANK_DEBT_COLUMN,
    second_debt_label="Brazilian General Government Debt (central bank's measure)",
    second_debt_title="Debt by the Central Bank's Measure",
    second_debt_alone_title="Brazilian General Government Debt by the Central Bank's Measure",
    # Gross and as it accrues, the IMF's.
    interest_column=BR_INTEREST_COLUMN,
    interest_label="TTM Interest Payable",
    level_names=(("f", "Federal"), ("n", "State & Municipal"), ("p", "State & Municipal"), ("m", "Municipal")),
    component_debt_label="{} Brazilian Public Debt",
    component_debt_title="{} Brazilian Public Debt",
)

# Switzerland (batch 14.3, ratesplot.ch_data).
CH = CountryMetadata(
    key="ch",
    country_name="Switzerland",
    currency_prefix=CURRENCY_SYMBOLS["CHF"],
    # The Confederation's bonds', by the Swiss National Bank's curve; the
    # OECD's monthly 10-year before 1988.
    yield_title="Swiss Government Bond Yields",
    title_nation="Swiss",
    title_short="CHE",
    debt_column=CH_DEBT_COLUMN,
    debt_label="Swiss General Government Debt",
    debt_title="Swiss General Government Debt",
    **_at_market_value(CH_MARKET_DEBT_COLUMN, "Swiss General Government Debt"),
    interest_column=CH_INTEREST_COLUMN,
    # D.41 payable by general government, as Germany's.
    interest_label="TTM Interest Payable",
    level_names=(("f", "Federal"), ("n", "Cantonal & Municipal"), ("p", "Cantonal"), ("m", "Municipal")),
    component_debt_label="{} Swiss Public Debt",
    component_debt_title="{} Swiss Public Debt",
)

# Sweden (batch 14.3, ratesplot.euro_data): as France, in kronor.
SE = CountryMetadata(
    key="se",
    country_name="Sweden",
    currency_prefix=CURRENCY_SYMBOLS["SEK"],
    # The state's bills and bonds, the Riksbank's daily figures.
    yield_title="Swedish Government Bond Yields",
    title_nation="Swedish",
    title_short="SWE",
    debt_column=SE_DEBT_COLUMN,
    debt_label="Swedish General Government Gross Debt",
    debt_title="Swedish General Government Gross Debt",
    **_at_market_value(SE_MARKET_DEBT_COLUMN, "Swedish General Government Debt"),
    interest_column=SE_INTEREST_COLUMN,
    # D.41 payable by general government, consolidated, as Germany's.
    interest_label="TTM Interest Payable",
    # Central and local government; no state level (S1312 is empty).
    level_names=(("f", "Central"), ("n", "Local"), ("p", "Regional"), ("m", "Local")),
    component_debt_label="{} Swedish Public Debt",
    component_debt_title="{} Swedish Public Debt",
)

# New Zealand (batch 14.3, ratesplot.nz_data).
NZ = CountryMetadata(
    key="nz",
    country_name="New Zealand",
    currency_prefix=CURRENCY_SYMBOLS["NZD"],
    # The Treasury bill's and that of bonds of about 10 years, both by the month.
    yield_title="New Zealand Government Yields (monthly)",
    title_nation="New Zealand",
    title_short="NZL",
    debt_column=NZ_DEBT_COLUMN,
    debt_label="New Zealand General Government Debt",
    debt_title="New Zealand General Government Debt",
    interest_column=NZ_INTEREST_COLUMN,
    # Of a fiscal year, to 30 June, at its last day.
    interest_label="TTM Interest Payable",
    level_names=(("f", "Central"), ("n", "Local"), ("p", "Regional"), ("m", "Local")),
    component_debt_label="{} New Zealand Public Debt",
    component_debt_title="{} New Zealand Public Debt",
)

# Iceland (batch 14.3, ratesplot.is_data).
IS = CountryMetadata(
    key="is",
    country_name="Iceland",
    currency_prefix=CURRENCY_SYMBOLS["ISK"],
    yield_title="Icelandic Government Yields (monthly)",
    title_nation="Icelandic",
    title_short="ISL",
    debt_column=IS_DEBT_COLUMN,
    debt_label="Icelandic General Government Debt",
    debt_title="Icelandic General Government Debt",
    interest_column=IS_INTEREST_COLUMN,
    interest_label="TTM Interest Payable",
    level_names=(("f", "Central"), ("n", "Local"), ("p", "Regional"), ("m", "Local")),
    component_debt_label="{} Icelandic Public Debt",
    component_debt_title="{} Icelandic Public Debt",
)



def _central_european(key: str, name: str, adjective: str, short: str, currency: str, yield_title: str, debt_column: str, interest_column: str, market_debt_column: str | None = None) -> CountryMetadata:
    """The words of Poland's, Czechia's, Hungary's or Romania's chart (batch 14.3, ``euro_data``, ``ce_data``), the same but for the nation's: as France's, in its own money; Romania's debt has no market value published."""
    return CountryMetadata(
        key=key, country_name=name, currency_prefix=CURRENCY_SYMBOLS[currency], yield_title=yield_title, title_nation=adjective, title_short=short,
        debt_column=debt_column, debt_label=f"{adjective} General Government Gross Debt", debt_title=f"{adjective} General Government Gross Debt",
        interest_column=interest_column,
        interest_label="TTM Interest Payable",  # D.41 payable by general government, consolidated, as Germany's
        # Central and local government; no state level (S1312 is empty).
        level_names=(("f", "Central"), ("n", "Local"), ("p", "Regional"), ("m", "Local")),
        component_debt_label=f"{{}} {adjective} Public Debt", component_debt_title=f"{{}} {adjective} Public Debt",
        **(_at_market_value(market_debt_column, f"{adjective} General Government Debt") if market_debt_column is not None else {}),
    )


# Eurostat's long-term rate (the EMU convergence criterion), as Denmark's.
PL = _central_european("pl", "Poland", "Polish", "POL", "PLN", "Polish Government 10-Year Yield (monthly average)", PL_DEBT_COLUMN, PL_INTEREST_COLUMN, PL_MARKET_DEBT_COLUMN)
CZ = _central_european("cz", "Czechia", "Czech", "CZE", "CZK", "Czech Government 10-Year Yield (monthly average)", CZ_DEBT_COLUMN, CZ_INTEREST_COLUMN, CZ_MARKET_DEBT_COLUMN)
HU = _central_european("hu", "Hungary", "Hungarian", "HUN", "HUF", "Hungarian Government Bond Yields", HU_DEBT_COLUMN, HU_INTEREST_COLUMN, HU_MARKET_DEBT_COLUMN)
RO = _central_european("ro", "Romania", "Romanian", "ROU", "RON", "Romanian Government Bond Yields", RO_DEBT_COLUMN, RO_INTEREST_COLUMN)

# The European Union (batch 14.3, ratesplot.euro_data): its 27 members together.
EU = CountryMetadata(
    key="eu",
    country_name="European Union",
    currency_prefix=CURRENCY_SYMBOLS["EUR"],
    # Eurostat's long-term rate (the EMU convergence criterion), as Denmark's: here the members' average.
    yield_title="EU 10-Year Government Yield (its members' average, monthly)",
    title_nation="EU",
    title_short="EU",
    debt_column=EU_DEBT_COLUMN,
    debt_label="EU General Government Gross Debt",
    debt_title="EU General Government Gross Debt",
    interest_column=EU_INTEREST_COLUMN,
    interest_label="TTM Interest Payable",
    # State government (S1312): Germany's, Austria's, Belgium's and Spain's.
    level_names=(("f", "Central"), ("n", "State & Local"), ("p", "State"), ("m", "Local")),
    component_debt_label="{} EU Public Debt",
    component_debt_title="{} EU Public Debt",
)


def _commodity_metadata(key: str, currency: str) -> CountryMetadata:
    """A commodity's words (54.14): its chart draws no amount, so the debt's and interest's columns name nothing; its currency words the amounts of a chart in it."""
    name = COMMODITY_NAMES[currency]
    return CountryMetadata(
        key=key, country_name=name, currency_prefix=CURRENCY_SYMBOLS[currency], yield_title="", debt_column="", debt_label="",
        debt_title="", interest_column="", interest_label="", title_nation=COMMODITY_TITLES.get(currency, name),
    )


XAU = _commodity_metadata("xau", "XAU")
XAG = _commodity_metadata("xag", "XAG")
XPT = _commodity_metadata("xpt", "XPT")
XPD = _commodity_metadata("xpd", "XPD")
# Every other commodity's metadata, in the order of their boxes.
COMMODITY_METADATA = tuple(_commodity_metadata(code.lower(), code) for code in COMMODITY_CODES if code not in METAL_CODES)
HHG = next(each for each in COMMODITY_METADATA if each.key == "hhg")


def _shares_metadata(nation: Nation) -> CountryMetadata:
    """A share-price index's words (batch 57): "Canadian", "CDN" in a title; its chart draws no amount."""
    own = next(each for each in (CDN, US, UK, DE, FR, PT, IT, ES, NL, JP, AU, FI, IE, DK, NO, KR, IN, CN, MX, ZA, BR, CH, SE, NZ, IS, PL, CZ, HU, RO, EU) if each.key == nation.shares_of)
    euro_area = nation.shares_of == EU.key
    return CountryMetadata(
        key=nation.key, country_name=nation.name, currency_prefix=CURRENCY_SYMBOLS[nation.currency], yield_title="", debt_column="", debt_label="",
        debt_title="", interest_column="", interest_label="", title_nation="Euro Area" if euro_area else own.title_nation, title_short="EA" if euro_area else own.title_short,
    )


SHARES_METADATA = {nation.key: _shares_metadata(nation) for nation in EQUITIES}
# A company's words (14.0): "Nvidia" in a title; its currency words the amounts of a chart in it.
COMPANY_METADATA = {
    company.key: CountryMetadata(
        key=company.key, country_name=company.name, currency_prefix=CURRENCY_SYMBOLS[company.currency], yield_title="", debt_column="", debt_label="",
        debt_title="", interest_column="", interest_label="", title_nation=company.name, title_short=company.name,
    )
    for company in COMPANIES
}
# The private indexes' words (batch 57.1): "S&P 500" in a title.
PRIVATE_METADATA = {
    index.key: CountryMetadata(
        key=index.key, country_name=index.name, currency_prefix=CURRENCY_SYMBOLS[index.currency], yield_title="", debt_column="", debt_label="",
        debt_title="", interest_column="", interest_label="", title_nation=index.name, title_short=index.name,
    )
    for index in PRIVATE_INDEXES
}


def macro_column_kind(column: str) -> SeriesKind:
    """The kind (``SERIES_KINDS``, batch 42.1) of the series a right-axis column holds, for any nation; a column untagged is an error.

    The projection to today reads it (``latest.project_to_now``): only a
    smooth series is projected.
    """
    keys = {component_column(kind, letter): f"{kind}_{letter}" for kind in ("debt", "interest") for letter in COMPONENT_LETTERS}
    keys |= dict(zip(PAYMENTS_COLUMNS, _PAYMENTS_KEYS)) | {LISTED_COLUMN: "listed"}
    keys |= {revenue_column(letter): "own_revenue" for letter in (GENERAL_LEVEL, *COMPONENT_LETTERS)}
    for metadata in (CDN, US, UK, DE, FR, PT, IT, ES, NL, JP, AU, FI, IE, DK, NO, KR, IN, CN, MX, ZA, BR, CH, SE, NZ, IS, PL, CZ, HU, RO, EU):
        keys |= {metadata.debt_column: "debt", metadata.gdp_column: "gdp", metadata.interest_column: "interest"}
        if metadata.federal_debt_column is not None:
            keys[metadata.federal_debt_column] = "federal_debt"
        if metadata.central_interest_column is not None:
            keys[metadata.central_interest_column] = "central_interest"
        if metadata.net_debt_column is not None:
            keys[metadata.net_debt_column] = "net_debt"
        if metadata.market_debt_column is not None:
            keys[metadata.market_debt_column] = "market_debt"
        if metadata.second_debt_column is not None:
            keys[metadata.second_debt_column] = "second_debt"
    assert column in keys, f"{column!r} has no kind in SERIES_KINDS"
    return SERIES_KINDS[keys[column]]


# ---------------------------------------------------------------------------
# Runtime configuration
# ---------------------------------------------------------------------------

# What a commodity's chart draws of the choices for every chart (54.14): its price, which is the exchange rates' curves alone, with
# --fx or without (56.1), in no measure of amounts.
_COMMODITY_CURVES = dict(
    fx=True,
    include_yield=False, policy_rates=False, inflation=False, mortgages=False, spreads=False, include_debt=False, include_gdp=False,
    include_interest=False, include_listed=False, payments=False, price_index=False, population=False, share_prices=False, relative=False, own_revenue=False, per_capita=False, constant_prices=False, own_prices=False,
)
# Min, Max, Bottom and Top, and the currencies of the last two.
# The axis limits', which a zoom or a pan of a chart sets with its dates.
LIMIT_FIELDS = ("yield_ymin", "yield_ymax", "macro_bottom", "macro_top", "macro_bottom_currency", "macro_top_currency")


@dataclass(frozen=True)
class PlotConfig:
    """All runtime choices used by the data and plotting layers.

    Built once by ``cli.parse_args`` and passed down, so no module reads
    mutable global state to find out what the user asked for.
    """

    # None (--start:auto): DEFAULT_START_FLOOR, or the first date on which
    # every chosen curve has a value if that is later (Terry, 2026-09-29 and
    # 2026-10-06), found from the data by plotting.resolve_start before the
    # charts are prepared; nothing downstream of it sees None. The default
    # since batch 54.19 the factory Start (``default_start``), a moving default
    # as the End's is; until then the automatic start.
    start: pd.Timestamp | None = field(default_factory=default_start)
    end: pd.Timestamp = field(default_factory=_today)
    # True when no End was given (--end; the window's or the page's field
    # blank), as options.config_from_choices sets it: the End is today until
    # plotting.resolve_end makes it the latest day a series drawn holds, if
    # later (batch 32.4). False for a PlotConfig built directly, whose end is
    # taken as given.
    end_blank: bool = False
    width_px: int = DEFAULT_CANVAS_PX[0]
    height_px: int = DEFAULT_CANVAS_PX[1]
    # The least font scale (``font_scale``): MIN_FONT_SCALE but on the web
    # page on a narrow screen (batch 28.4); no option sets it.
    font_floor: float = MIN_FONT_SCALE
    yield_ymin: float | None = None
    yield_ymax: float | None = None
    macro_bottom: float | None = None
    macro_top: float | None = None
    # --top:USD20t (batch 18.3): the currency Top and Bottom are given in, an
    # ISO code of CURRENCY_SYMBOLS; None, the chart's own. Converted to the
    # chart's own at the rate of its end date when it is drawn (plotting).
    macro_bottom_currency: str | None = None
    macro_top_currency: str | None = None
    # --master:CODE (batch 30, decisions 77 and 78): every chart's amounts in
    # this currency (an ISO code of CURRENCY_SYMBOLS), converted at the rate
    # of its End date, while a chart in that currency is drawn with another
    # (``master_for``); None, each chart in its own currency. It changes only
    # the units a chart is drawn and read out in: Top and Bottom keep the
    # currency they are set in, converted for drawing as every amount is.
    master_currency: str | None = None
    # One chart's conversion to the master currency, set on that chart's
    # config alone by plotting.chart_config, which asks for the rate once;
    # never by an option. None on the choices' config, and on a chart drawn
    # in its own currency.
    master_conversion: MasterConversion | None = None
    # A nation prepared for the comparison chart (``compare.solo_config``; batch 54.5, decision 216): it then makes a
    # yield less target wherever its central bank sets a target, a market real yield of the term or not
    # (``targets.offers``). Never by an option; False on every nation's own chart.
    compared: bool = False
    include_yield: bool = True
    # --policy: each country's policy rate on the yield axis (ratesplot.rates);
    # additive, not under the curve rule.
    policy_rates: bool = True
    # --policy:LIST (batch 9.1): which of POLICY_TERMS, the official rate
    # ("target") and the market's overnight rate ("market"). Per nation
    # (--us:policy:market).
    policy_terms: tuple[str, ...] = DEFAULT_POLICY_TERMS
    # --inflation (batch 13.1): each country's 12-month rise in consumer
    # prices on the yield axis (ratesplot.rates); additive, as --policy is.
    inflation: bool = True
    # --mortgages[:LIST]: mortgage rates on the yield axis, the terms of
    # MORTGAGE_TERMS chosen (each drawn on the chart of its country); additive.
    mortgages: bool = True
    mortgage_terms: tuple[str, ...] = DEFAULT_MORTGAGE_TERMS
    # True where the line names the mortgage rates (--mortgages, a list of their terms for every chart or for one
    # nation's), as the series rule reads it (``options.series_named``; batch 54.35, decision 241, Terry, 2026-12-22:
    # "Quiet it"). A nation with no mortgage rate at all is warned of only then: with the rates on by default and
    # nothing naming them (the factory settings) Japan and Australia draw none in silence. Not compared: it changes
    # the message log, never a chart, and a line written back shortest may leave a default unnamed.
    mortgages_named: bool = field(default=False, compare=False)
    # --prime:MARGIN (batch 9.4): the prime rate drawn plus this many points
    # (negative allowed), for the variable mortgages priced from it; 0 draws
    # the prime rate itself, as before. Per nation (--cdn:prime:-0.25).
    prime_margin: float = 0.0
    # --tracker:MARGIN (batch 9.5): the UK tracker drawn at Bank Rate plus
    # this many points (negative allowed). Per nation (--uk:tracker:2); only
    # the UK has a tracker.
    tracker_margin: float = DEFAULT_TRACKER_MARGIN
    # --spreads[:LIST]: yield spreads on the yield axis, each a pair of
    # YIELD_TERMS keys (the first less the second); additive. Their terms are
    # fetched even when the yields are not drawn.
    spreads: bool = False
    spread_pairs: tuple[tuple[str, str], ...] = DEFAULT_SPREADS
    # --yields:LIST / --no-yields:LIST: the yield terms drawn, as keys of
    # YIELD_TERMS in that order. A term a country has no series for is
    # simply not drawn on its chart, with a note (Canada has no 20-year,
    # Germany no 1-, 3- or 6-month: Nation.yield_terms).
    yield_terms: tuple[str, ...] = DEFAULT_YIELD_TERMS
    include_debt: bool = False
    include_gdp: bool = False
    include_interest: bool = False
    # --listed (25.1): the market value of the nation's listed companies (``ratesplot.listed``), an amount beside them; a flag, off
    # until named, measured as the other amounts are but under --own-revenue, being no government's, and fitted by --reg.
    include_listed: bool = False
    # --payments[:LIST] (batch 23): the balance of payments' pair on the right
    # axis, the item of PAYMENTS_ITEMS chosen (one at a time, decision 61); a
    # flag, off until named, measured as the other amounts are (-r, -p,
    # --constant, --master) and fitted by --reg (decision 62).
    payments: bool = False
    payments_items: tuple[str, ...] = DEFAULT_PAYMENTS_ITEMS
    # --cpi[:sa] (batch 13.4): each nation's consumer price index on an axis
    # of its own (log, in index points), seasonally adjusted where published
    # with price_index_adjusted (--cpi:sa, which has no effect without
    # price_index); additive, as --inflation is. The same under -r, -p and
    # --constant: the index is never divided.
    price_index: bool = False
    price_index_adjusted: bool = False
    # --population (batch 13.5): each nation's population on an axis of its
    # own, in persons; beside --cpi only where no amount is drawn, two kinds of
    # unit on the right at most (batch 14.1, ``options.check_right_axis_kinds``;
    # before it never with --cpi, decision 43); never divided either.
    population: bool = False
    # --stocks (batch 25; Terry, 2026-12-26: "an independent feature of each national chart"): each nation's share-price
    # index (``equities``) on an axis of its own, as its own chart in the block Equities draws it, at 100 on the first date in the
    # window; in the master's currency where one has effect (``shares_currency``) and over consumer prices under
    # --constant, as the amounts beside it are; never divided by GDP or a head.
    share_prices: bool = False
    # --fx (batch 14.2): the other ticked nations' currencies against each
    # chart's own on an axis of their own (``fx_currencies``), a third kind of
    # unit on the right (``options.right_axis_kinds``); never divided either.
    fx: bool = False
    # --fx:real (54.54): each of them adjusted for the consumer prices of both its currencies (``real_fx``), on the
    # nations' charts and the commodities'; no effect without fx. Apart from constant_prices, which is the amounts' alone.
    # The comparison's are a measure of their own (REAL_FX_MEASURE).
    fx_adjusted: bool = False
    # --compare[:MEASURE] (batch 26, a prototype, decision 146): a chart after
    # the nations' comparing them on one measure of COMPARE_MEASURES, one at a
    # time; a flag, off until named, as --payments is. It changes no nation's chart.
    compare: bool = False
    compare_measures: tuple[str, ...] = DEFAULT_COMPARE_MEASURES
    # --base[:NATION] (batch 26.3, decision 147): the comparison drawn against
    # one nation, flat at 0, the others above or below it; a flag, off until
    # named, with its nation, one at a time (the U.S. by default).
    base: bool = False
    base_nations: tuple[str, ...] = DEFAULT_BASE_NATIONS
    # --base-total (batch 54.3, decision 216): each nation's share of the total of the nations drawn, in %, in place of
    # a base nation (``compare._shares``); a flag, off until named, that --base excludes (``check_base``).
    base_total: bool = False
    # --ttm (batch 47.3, decision 154): each curve's change over the twelve
    # months to each date in place of the curve, in % or in percentage points,
    # on the comparison and, since batch 54.17, on every nation's chart; a
    # flag, off until named.
    ttm: bool = False
    # --no-end-rates (batch 54.18; Terry, 2026-12-18): each amount converted to
    # another currency at its own date's exchange rate, in place of the End
    # date's for all of them; on by default.
    end_rates: bool = True
    # The comparison's own -r, -p and --constant (batch 51.2; Terry, 2026-12-01, decision 199: the Compare tab's own
    # As % of GDP, Per capita and Inflation adjusted, apart from the nations'): --compare-relative,
    # --compare-per-capita and --compare-constant, each with a --no- form; None where not given, the nations' then
    # (``compare_units``), so a line from before 9.24 compares as it did.
    compare_relative: bool | None = None
    compare_per_capita: bool | None = None
    compare_constant: bool | None = None
    compare_own_revenue: bool | None = None
    show_cdn: bool = True
    show_us: bool = True
    # The UK's chart (batch 3): only when asked for (--uk, --nations:gb).
    show_uk: bool = True
    # Germany's chart (batch 4): only when asked for (--ger, --nations:de).
    show_de: bool = False
    # France's chart (batch 14.3): only when asked for (--nations:fr).
    show_fr: bool = False
    # Portugal's chart (batch 14.3): only when asked for (--nations:pt).
    show_pt: bool = False
    # Italy's chart (batch 14.3): only when asked for (--nations:it).
    show_it: bool = False
    # Spain's chart (batch 14.3): only when asked for (--nations:es).
    show_es: bool = False
    # The Netherlands' chart (batch 14.3): only when asked for (--nations:nl).
    show_nl: bool = False
    # Japan's chart (batch 14.3): only when asked for (--nations:jp).
    show_jp: bool = False
    # Australia's chart (batch 14.3): only when asked for (--nations:au).
    show_au: bool = False
    # Finland's chart (batch 14.3): only when asked for (--nations:fi).
    show_fi: bool = False
    # Ireland's chart (batch 14.3): only when asked for (--nations:ie).
    show_ie: bool = False
    # Denmark's chart (batch 14.3): only when asked for (--nations:dk).
    show_dk: bool = False
    # Norway's chart (batch 14.3): only when asked for (--nations:no).
    show_no: bool = False
    # South Korea's chart (batch 14.3): only when asked for (--nations:kr).
    show_kr: bool = False
    # India's chart (batch 14.3): only when asked for (--nations:in).
    show_in: bool = False
    # China's chart (batch 14.3): only when asked for (--nations:cn).
    show_cn: bool = False
    # Mexico's chart (batch 14.3): only when asked for (--nations:mx).
    show_mx: bool = False
    # South Africa's chart (batch 14.3): only when asked for (--nations:za).
    show_za: bool = False
    # Brazil's chart (batch 14.3): only when asked for (--nations:br).
    show_br: bool = False
    # Switzerland's chart (batch 14.3): only when asked for (--nations:ch).
    show_ch: bool = False
    # Sweden's chart (batch 14.3): only when asked for (--nations:se).
    show_se: bool = False
    # New Zealand's chart (batch 14.3): only when asked for (--nations:nz).
    show_nz: bool = False
    # Iceland's chart (batch 14.3): only when asked for (--nations:is).
    show_is: bool = False
    # Poland's, Czechia's, Hungary's and Romania's charts (batch 14.3): only when asked for (--nations:pl,cz,hu,ro).
    show_pl: bool = False
    show_cz: bool = False
    show_hu: bool = False
    show_ro: bool = False
    # The European Union's chart (batch 14.3): only when asked for (--nations:eu).
    show_eu: bool = False
    # Gold's and silver's charts (54.14), drawn with --fx or without since 56.1: only when asked for (--commodities:gold,silver).
    show_xau: bool = False
    show_xag: bool = False
    show_xpt: bool = False  # platinum's and palladium's (56.2 (c))
    show_xpd: bool = False
    show_wti: bool = False  # the EIA's energy prices (56.2)
    show_brt: bool = False
    show_gsl: bool = False
    show_dsl: bool = False
    show_hhg: bool = False
    show_cpr: bool = False  # the World Bank's monthly prices (56.2 (b))
    show_wht: bool = False
    show_ric: bool = False
    show_soy: bool = False
    show_maz: bool = False
    show_wcs: bool = False
    show_aec: bool = False
    show_eug: bool = False
    show_lng: bool = False
    show_alu: bool = False
    show_nkl: bool = False
    show_znc: bool = False
    show_led: bool = False
    show_tin: bool = False
    show_iro: bool = False
    show_coa: bool = False
    show_cof: bool = False
    show_coc: bool = False
    show_sug: bool = False
    show_ctn: bool = False
    show_bee: bool = False
    # The share-price indexes' charts (batch 57), in the nations' order: only when asked for (--equities:ca,us).
    show_eqca: bool = False
    show_equs: bool = False
    show_eqgb: bool = False
    show_eqde: bool = False
    show_eqfr: bool = False
    show_eqpt: bool = False
    show_eqit: bool = False
    show_eqes: bool = False
    show_eqnl: bool = False
    show_eqjp: bool = False
    show_eqau: bool = False
    show_eqfi: bool = False
    show_eqie: bool = False
    show_eqdk: bool = False
    show_eqno: bool = False
    show_eqkr: bool = False
    show_eqin: bool = False
    show_eqcn: bool = False
    show_eqmx: bool = False
    show_eqza: bool = False
    show_eqbr: bool = False
    show_eqch: bool = False
    show_eqse: bool = False
    show_eqnz: bool = False
    show_eqis: bool = False
    show_eqpl: bool = False
    show_eqcz: bool = False
    show_eqhu: bool = False
    show_eqro: bool = False
    show_eqea: bool = False
    # The largest companies' charts (14.0), in their boxes' order: only when asked for (--companies:nvda,aapl).
    show_nvda: bool = False
    show_aapl: bool = False
    show_goog: bool = False
    show_msft: bool = False
    show_amzn: bool = False
    show_tsm: bool = False
    show_meta: bool = False
    show_avgo: bool = False
    show_tsla: bool = False
    show_mu: bool = False
    show_lly: bool = False
    show_brk: bool = False
    show_amd: bool = False
    show_jpm: bool = False
    show_wmt: bool = False
    show_asml: bool = False
    show_spcx: bool = False
    show_ant: bool = False
    show_aramco: bool = False
    show_samsung: bool = False
    show_skhy: bool = False
    show_tencent: bool = False
    # The private indexes drawn (batch 57.1), by key, in ``PRIVATE_INDEXES``' order. ⚑ Not a choice (``options.Choices``): the window alone
    # fills it in, once Private data is open, after the choices are read; so nothing written from the choices can name one.
    private_indexes: tuple[str, ...] = ()
    # --treat-as-currency (56.1): a commodity ticked stands among the currencies ticked, on another commodity's chart
    # (``fx_currencies``) and among the exchange rates compared (``currencies_compared``). Its own chart, a base of gold
    # (--base:gold) and a master of it (--master:XAU) are the same with it off. Off by default since 11.3 (Terry, 2026-12-28:
    # "we will probably want it off by default after there are more than four commodities"); on in 11.0 to 11.2.
    commodities_as_currencies: bool = False
    # --treat-companies-as-currency (14.0; Terry, 2026-12-26: "the individual companies should be usable as a currency if
    # ‘Also use as currency’ is ticked"): the same for the companies, each by its market value.
    companies_as_currencies: bool = False
    # What a company's chart draws (14.1; Terry, 2026-12-26: "market value would be the default measure"): its value, and of one share
    # its price, its earnings and its revenue over twelve months (``COMPANY_SHARE_CURVES``). The same for every company; the
    # comparison and a company as a currency are its value whatever these say.
    company_value: bool = True
    company_price: bool = False
    company_earnings: bool = False
    company_revenue: bool = False
    # --debt:LETTERS / --interest:LETTERS: the levels of government to split
    # debt and interest into, as letters from COMPONENT_LETTERS in that order
    # ("" = the aggregate lines).
    components: str = ""
    # --aggregate:LIST (batch 10.4): which aggregate debts are drawn
    # (DEBT_AGGREGATES), when debt is and no level is chosen. Per nation
    # (--uk:aggregate:gross,net); only the UK has net debt, only Japan and
    # Australia theirs at market value (Nation.view).
    debt_aggregates: tuple[str, ...] = DEFAULT_DEBT_AGGREGATES
    # -r: debt and interest as a percentage of TTM GDP, on a log percent axis;
    # GDP itself is not drawn.
    relative: bool = False
    # --own-revenue (batch 58.1; Terry, 2026-12-28: "debt and interest as % of each level's own revenue"): debt and interest as a
    # percentage of the revenue of the twelve months of the government that owes it (``revenue``), on -r's log percent axis; GDP
    # and the balance of payments, no government's, are not drawn. Never with any of the other three.
    own_revenue: bool = False
    # -p: GDP, debt and interest per person, still on a log dollar axis. At
    # most one of relative / per_capita is set (options.config_from_choices).
    per_capita: bool = False
    # --constant (batch 13.2): GDP, debt and interest at the consumer prices
    # of one month, the last on or before the End that the nation's index
    # has (ratesplot.measures, in_constant_prices); with -p or without, never
    # with -r (a share of GDP is free of inflation already).
    constant_prices: bool = False
    # --constant:own (58.2; Terry, 2027-01-01: "U.S. federal, state and local debt adjusted by each level's own prices"): the
    # United States' debt and interest at the prices of what the government that owes them buys (``level_prices``), in place of
    # consumer prices; no effect without constant_prices, nor on another nation's chart or the comparison's. On a chart's own
    # config, whether its amounts are so (plotting.draw_country).
    own_prices: bool = False
    # That month, set on a chart's config by plotting.draw_country once its
    # index is read (prepare_*), never by an option; None on the choices'
    # config, and on a chart in current prices. It words the axis label and
    # the title ("at 2026-09 Prices", _measure_suffixes).
    price_base: pd.Timestamp | None = None
    # -l: print each drawn line's last value at its right-hand end, in the
    # line's colour; the date axis is widened to make room (ratesplot.endlabels).
    end_labels: bool = True
    # --reg: fit each drawn right-axis curve with the fewest straight pieces on
    # its log axis, each labelled with its growth in %/yr (ratesplot.regression).
    regression: bool = False
    # --reg:TOL: the pieces' tolerance, in percent of the right axis's height;
    # None = DEFAULT_REGRESSION_TOLERANCE_PCT, or more on a curve that swings (REGRESSION_SWING_FACTOR). Never below
    # MIN_REGRESSION_TOLERANCE_PCT of the value (ratesplot.regression).
    regression_tolerance: float | None = None
    # Choices for one nation only ("--us:top:20t"): (nation key, ((field,
    # value), ...)) for each nation with any, the fields among
    # PER_NATION_FIELDS. Every other nation, and every field not named,
    # takes the value above. See ``for_nation``.
    nation_settings: tuple[tuple[str, tuple[tuple[str, object], ...]], ...] = ()
    # --cur (on unless --no-cur): extend the regular series with the latest
    # values from faster sources, down to intraday quotes (ratesplot.latest).
    current: bool = True
    # --projections (on unless --no-projections): carry each right-axis curve
    # from its last observation to today (latest.project_to_now). Its own
    # switch since batch 11 (Terry, 2026-10-27, decision 72: "a clean break
    # between controlling projections with --projections and current quotes
    # with --current"); --cur turned both on and off before.
    projections: bool = True
    # --daily (on unless --no-daily, batch 42.2; Terry, decision 125): each
    # smooth series (``SeriesKind.filled_in``) filled in between its
    # observations, drawn straight through them and read day by day; off,
    # drawn as before, each value held to the next.
    daily: bool = True
    # --hover (on unless --no-hover, batch 11.2): the read-out by the pointer
    # resting on a line, in the window, on the web page and in the plain
    # matplotlib windows (ratesplot.hover). It draws nothing on the chart, so
    # the front ends do not draw again when only it changes (``same_chart``).
    hover: bool = True
    # --auto-refresh[:MIN] (batch 11.3, off by default): every MIN minutes
    # (None: DEFAULT_AUTO_REFRESH_MINUTES) what Refresh does, in the window, on
    # the web page and in the plain matplotlib windows, and the --save files
    # written again (ratesplot.refresh). It draws nothing on the chart, so the
    # front ends do not draw again when only it changes (``same_chart``).
    auto_refresh: bool = False
    auto_refresh_minutes: int | None = None
    # --version (batch 11.7): True prints the version and, without --save, ends
    # the run with nothing drawn (cli.main). --no-ver (batch 37.2): False leaves
    # the version out of the saved data's subtitle (export.chart_data); None,
    # neither given, has it there. The window and the page keep False, having no
    # control for it, and write it in their command line and address (Terry, 2026-11-03).
    version: bool | None = None
    # --rem and --no-rem (batch 38.1; Terry, 2026-11-03): both "Remember my" boxes
    # at the start of the window or a visit (frontend.boxes_at_start), and,
    # True on a run with no window, the choices written to the settings the
    # window would read (cli.main). None, neither given. No chart reads it.
    remember: bool | None = None
    # Open the interactive window (ratesplot.gui) rather than plain matplotlib windows.
    gui: bool = True
    # --save:FILE (batch 11.1): write the charts to FILE, the format by its
    # extension, and open no window (cli.save_charts).
    save: str | None = None
    # --about-file:FILE (batch 55): print what a saved file holds and end the
    # run, nothing drawn (cli.main, file_reader).
    about_file: str | None = None
    # --settings:NAME=VALUE,... (batch 55): the program's own rules that are
    # changed, and to what, as shown (``settings.parse_settings``); none, each
    # at its default. ``setting`` gives the value in force of any of them.
    settings: Changed = ()

    def setting(self, name: str) -> object:
        """The value in force of the program's setting ``name`` (``settings.SETTINGS``), as the program uses it: the one chosen, else its default."""
        return value_in(self.settings, name)

    @property
    def drawn_settings(self) -> Changed:
        """The settings changed that a chart is drawn by, whatever the other choices are: not the default size and Start, which act through the fields they fill in, nor the saved files' (``Setting.draws``)."""
        return tuple((name, value) for name, value in self.settings if name not in NOT_DRAWN_BY)

    def saved_with(self, settings: Changed) -> PlotConfig:
        """These choices, a chart's as it was drawn, with the saved files' settings as they are now, among ``settings``: a change of theirs draws nothing again."""
        kept = tuple((name, value) for name, value in self.settings if name not in SAVED_FILES)
        return replace(self, settings=kept + tuple((name, value) for name, value in settings if name in SAVED_FILES))

    def for_page(self, charts: int) -> PlotConfig:
        """These choices as the web page draws them with so many ``charts``: a canvas larger than its server can hold at its shape, smaller (``PAGE_MAX_CANVAS_PX``, ``PAGE_MAX_TOTAL_MEGAPIXELS``)."""
        area, least = self.width_px * self.height_px, DEFAULT_CANVAS_PX[0] * DEFAULT_CANVAS_PX[1]
        allowed = max(PAGE_MAX_TOTAL_MEGAPIXELS * 1e6 / max(1, charts), least)
        share = min(1.0, PAGE_MAX_CANVAS_PX / max(self.width_px, self.height_px), (allowed / area) ** 0.5)
        if share == 1.0:
            return self
        return replace(self, width_px=max(MIN_CANVAS_PX, int(self.width_px * share)), height_px=max(MIN_CANVAS_PX, int(self.height_px * share)))

    def for_nation(self, key: str) -> PlotConfig:
        """Return the config one nation's chart is drawn with: these choices, with that nation's own over them.

        A list still at the default for every chart takes the nation's own
        default, if it has one (``Nation.own_defaults``).
        """
        own: dict[str, object] = {}
        for nation, overrides in self.nation_settings:
            if nation == key and overrides:
                own = dict(overrides)
        nation = nation_by_key(key)
        for field_name, value in nation.own_defaults if nation is not None else ():
            if field_name not in own and getattr(self, field_name) == _LIST_DEFAULTS[field_name]:
                own[field_name] = value
        if nation is not None and nation.priced:
            # A commodity's chart, or a share-price index's (54.14; Terry, 2026-12-18: "The Gold and Silver tabs will only show the exchange rates
            # curves, even if other curves show on the other tabs"); a limit given for every chart is an amount's.
            own = _COMMODITY_CURVES | dict.fromkeys(LIMIT_FIELDS) | own
        return replace(self, **own) if own else self

    @property
    def nations_drawn(self) -> list[Nation]:
        """The nations whose charts are drawn, in their order, the commodities among them.

        A commodity's since 56.1 with the exchange rates drawn or not (Terry,
        2026-12-26); from 54.14 it waited on them.
        """
        return [nation for nation in NATIONS if getattr(self, nation.show_field)]

    @property
    def as_currencies(self) -> list[Nation]:
        """The nations drawn whose currencies are gathered where the ticked currencies are, in their order: the commodities among them under --treat-as-currency alone (56.1), the companies under --treat-companies-as-currency (14.0); a share-price index never (batch 57)."""
        return [nation for nation in self.nations_drawn
                if not nation.priced or (nation.commodity and self.commodities_as_currencies) or (nation.company and self.companies_as_currencies)]

    @property
    def draws_rates(self) -> bool:
        """True when a chart of a nation's or a commodity's holds exchange rates: under --fx, or with a commodity's drawn, whose price is one in each currency (56.1)."""
        return self.fx or bool(self.private_indexes) or any(nation.priced for nation in self.nations_drawn)

    @property
    def as_currency_brings_nothing(self) -> str | None:
        """Return why --treat-as-currency can change no chart, or None when it may (56.1): a clause to follow "Greyed because"."""
        return self._as_currencies_bring_nothing("commodities_as_currencies", [nation for nation in self.nations_drawn if nation.commodity], "commodity")

    @property
    def companies_as_currency_bring_nothing(self) -> str | None:
        """The same of --treat-companies-as-currency (14.0)."""
        return self._as_currencies_bring_nothing("companies_as_currencies", [nation for nation in self.nations_drawn if nation.company], "company")

    def _as_currencies_bring_nothing(self, field_name: str, ticked: list[Nation], what: str) -> str | None:
        """Why the box ``field_name`` can change no chart, with ``ticked`` the commodities or the companies (``what``) ticked.

        It acts on the chart of another thing priced, where no master currency
        quotes that in itself alone (``fx_reference``), and on the exchange
        rates compared, where the one ticked is not their reference.
        """
        if not ticked:
            return f"no {what} is ticked"
        with_them, without = (replace(self, **{field_name: counted}) for counted in (True, False))
        if any(with_them.fx_reference(nation.key) != without.fx_reference(nation.key) for nation in self.nations_drawn if nation.priced):
            return None
        if self.compares_rates:
            reference = nation_by_key(self.base_nation).currency if self.base_nation is not None else with_them.master_in_effect
            if any(nation.currency != reference for nation in ticked):
                return None
        return f"it acts on the charts of another commodity, of a share index and of a company, and on the exchange rates compared, and no {what}'s curve would go on any"

    @property
    def compares_rates(self) -> bool:
        """True when the comparison chart draws the exchange rates (--compare:fx), gold's and silver's among them where ticked (54.38; ``as_currencies``), with --fx or without."""
        return self.compare and compare_kind(self.compare_measure) == "fx"

    @property
    def show_compare(self) -> bool:
        """True when the comparison chart is drawn (--compare, batch 26), as ``show_cdn`` is for Canada's: the front ends' loops read both alike (``compare.CHARTS``)."""
        return self.compare

    @property
    def compare_measure(self) -> str:
        """The measure the comparison chart draws (--compare:MEASURE, one at a time)."""
        return self.compare_measures[0]

    @property
    def base_nation(self) -> str | None:
        """The nation the comparison chart is drawn against, by key (--base:NATION, batch 26.3); None without a base or a comparison.

        Gold or silver (54.13) is the reference of the exchange rates compared
        alone, and since 56.3 what the commodities' prices compared are in: with
        another measure, no base (Terry, 2026-12-17: "If ‘Exchange rates’ is not
        selected, they would be greyed-out").
        """
        if not (self.compare and self.base) or self.commodity_base_idle:
            return None
        return self.base_nations[0]

    @property
    def commodity_base_idle(self) -> bool:
        """Whether the base chosen is a commodity and the measure compared is neither of the two a commodity is a base of, the exchange rates (54.13) and the commodities' prices (56.3)."""
        return self.compare and self.base and self.base_nations[0] in COMMODITY_KEYS and compare_kind(self.compare_measure) not in COMMODITY_BASED

    @property
    def shares_of_total(self) -> bool:
        """True where the comparison chart is asked to draw each nation's share of the nations' total (--base-total, batch 54.3); ``compare.draw_compare`` still draws the measure itself where ``base_total_refusal`` gives a reason."""
        return self.compare and self.base_total

    @property
    def ttm_change(self) -> bool:
        """True where the comparison chart draws each nation's TTM change (--ttm, batch 47.3), not the measure itself."""
        return self.compare and self.ttm

    @property
    def in_percent(self) -> bool:
        """True where debt and interest are drawn as a percentage: of GDP (-r), or of their own government's revenue (--own-revenue, batch 58.1)."""
        return self.relative or self.own_revenue

    @property
    def compare_units(self) -> Units:
        """The comparison's -r, -p, --constant and --own-revenue (batch 51.2, 58.1): its own where given, else the nations' (``compared_units``)."""
        return compared_units(
            (self.compare_relative, self.compare_per_capita, self.compare_constant, self.compare_own_revenue),
            (self.relative, self.per_capita, self.constant_prices, self.own_revenue),
        )

    def same_chart(self, other: PlotConfig | None) -> bool:
        """Whether ``other`` draws the same charts as this: it may differ in what draws nothing, the hover read-out (batch 11.2) and the automatic refresh (11.3)."""
        if other is None:
            return False
        neither = {"hover": True, "auto_refresh": False, "auto_refresh_minutes": None}
        return replace(self, **neither, settings=self.drawn_settings) == replace(other, **neither, settings=other.drawn_settings)

    @property
    def master_brings_nothing(self) -> str | None:
        """Return why --master can change no chart, or None when it may (batch 30): a clause to follow "Greyed because".

        Plan 30.1 and 30.2: it takes effect while a nation of the master's
        currency is drawn with at least one other, and the box is greyed
        "while fewer than two nations are ticked, while -r has effect, and
        while no chart draws an amount". Judged without a master chosen (the
        window's and the page's boxes, ``frontend.idle_control_reasons``) the
        first three alone; with one, also a master no chart drawn is in (its
        nation unticked: "its currency is not applied while it is not
        drawn"). With --fx drawn (batch 54.2) the master is the exchange
        rates' reference on every chart but its own (``fx_reference``), under
        % of GDP and with no amount drawn too: only the amounts' conversion
        stops there (``master_for``). So it is with a comparison drawn in it
        (``compared_in_master``, 9.55): the nations' charts draw no amount at
        first since 9.50, and the box was greyed, and the page's master left
        out, under a comparison the master names the currency of. One nation's
        amounts compared are drawn in it too. Share prices (batch 25) are
        drawn in it as the rates are, under % of GDP too (``shares_currency``).

        Gold or silver as the master (54.14) is in effect while its box is
        ticked, with the exchange rates drawn or not, and so with one nation's
        chart, whose amounts are then in ounces. A commodity's own chart is quoted
        in the master (``fx_reference``), with --fx or without (56.1).
        """
        shown = self.nations_drawn
        if len(shown) < 2 and not self.compared_in_master:
            return "only one nation's chart is drawn"
        # The exchange rates or the share prices drawn: a second currency ticked.
        fx = ((self.draws_rates or self.share_prices) and len({nation.currency for nation in shown}) > 1) or self.compared_in_master
        if self.relative and not fx:
            return "% of GDP is in effect, and a share of GDP is in no currency"
        if self.own_revenue and not fx:
            return "% of own revenue is in effect, and a share of revenue is in no currency"
        if not self.has_macro_series and not fx:
            return "no chart draws debt, GDP, interest, the listed companies' value, share prices or exchange rates, the amounts it converts and the rates it quotes"
        if not self.amounts_in_a_currency and not fx:
            return "a TTM % change is the same in any currency while every amount is converted at the End date's exchange rate"
        if self.master_currency is not None and not any(nation.currency == self.master_currency for nation in shown):
            return f"no chart in {self.master_currency} is drawn"
        return None

    @property
    def amounts_in_a_currency(self) -> bool:
        """Whether the nations' charts draw anything on the right axis that the currency it is in changes (batch 54.17).

        No amount, and under -r a share of GDP, is in none; nor is an
        amount's TTM % change at one rate for every date. The balance of
        payments' changes are in a currency, and at each date's rate
        (--no-end-rates) every change is.
        """
        if self.in_percent or not self.has_macro_series:
            return False
        return not self.ttm or self.draws_payments or not self.end_rates

    @property
    def end_rates_bring_nothing(self) -> str | None:
        """Return why "Use End date exchange rates" (--end-rates, batch 54.18) can change no chart, or None when it may: a clause to follow "Greyed because".

        It acts where an amount is converted: a nation's chart in the
        master currency (``master_for``), or the comparison's amounts and
        balances of nations in more than one currency, or of one in another
        than the comparison's; before 1999 also of euro nations alone, each
        but Germany in its own currency then (13.1). Not the shares of the nations' total, always
        at each date's rate (at the End's at constant prices, 54.3).
        """
        shown = self.nations_drawn
        if any(self.for_nation(nation.key).master_for(nation.key) is not None for nation in shown):
            return None
        if self.show_compare and compare_kind(self.compare_measure) in ("amount", "balance"):
            measured = not self.compare_units.in_percent(self.compare_measure)
            shares = self.shares_of_total and self.compared_total_refusal is None
            based = nation_by_key(self.base_nation).currency if self.base_nation is not None else None
            currency = self.master_in_effect or based or COMPARE_DEFAULT_CURRENCY
            if measured and not shares and {nation.currency for nation in shown if not nation.priced} | ({based} if based else set()) != {currency}:
                return None
            first = self.start if self.start is None or not self.ttm_change else self.start - pd.DateOffset(years=1)  # a change's year before
            if measured and not shares and (first is None or first < EURO_FROM) and ({nation.key for nation in shown} | {self.base_nation}) & {*EURO_NATION_KEYS, "eu"}:
                return None
        return "no amount drawn is converted to another currency"

    @property
    def compared_total_refusal(self) -> str | None:
        """Why the measure compared is not drawn as shares of the nations' total (``base_total_refusal``), None where it can be."""
        units = self.compare_units
        return base_total_refusal(self.compare_measure, units.relative, units.per_capita, units.own_revenue)

    @property
    def compared_in_master(self) -> bool:
        """Whether the comparison chart draws what a master currency names the currency of (9.55): a balance, debt, GDP or interest as amounts, or the exchange rates with no base nation (``compare.compared_currency``, ``compare.compared_fx_reference``).

        Not a share of GDP, nor an amount as a share of the nations' total,
        against a base nation or as its TTM change, each the same in any one
        currency; nor the rates of nations all in one currency, which quoted
        in it have no curve. At each date's rate (--no-end-rates, 54.18) a TTM
        change is a currency's own, against a base or not.
        """
        if not self.show_compare:
            return False
        measure = self.compare_measure
        kind = compare_kind(measure)
        if kind == "fx":
            currencies = {nation.currency for nation in self.as_currencies}
            if self.master_currency in {nation.currency for nation in self.nations_drawn}:  # gold's own, though it is no curve (56.1)
                currencies.add(self.master_currency)
            return self.base_nation is None and len(currencies) > 1
        if kind == "commodities":  # each price in U.S. dollars, or all in the master's currency (56.3)
            return self.base_nation is None and self.master_currency != COMPARE_DEFAULT_CURRENCY and any(
                nation.commodity and nation.currency != self.master_currency for nation in self.nations_drawn)
        if kind == "shares":  # each index in its own currency, or all in the master's (batch 57)
            return self.base_nation is None and len({nation.currency for nation in self.nations_drawn if not nation.asset}) > 1
        if kind == "companies":  # each value in U.S. dollars, or all in the master's currency (14.0); as shares of their total the same in any
            return self.base_nation is None and any(nation.company for nation in self.nations_drawn) and self.master_currency != COMPARE_DEFAULT_CURRENCY and not (
                self.shares_of_total and self.compared_total_refusal is None)
        if kind not in ("amount", "balance") or self.compare_units.in_percent(measure):
            return False
        # Asked for as shares that do not add up, the measure itself is drawn (54.3).
        shares = self.shares_of_total and self.compared_total_refusal is None
        if kind == "balance":
            return True
        if shares:
            return False
        return not self.end_rates if self.ttm_change else self.base_nation is None

    @property
    def compared_segments_fitted(self) -> bool:
        """Whether --reg fits its segments to the comparison chart's curves (54.50), as ``compare.draw_compare`` does: an amount, the population, its density, the price index or the exchange rates, drawn as they are.

        Not against a base nation (the exchange rates' base is their
        reference alone), as shares of the nations' total or as TTM changes,
        nor to a yield, a rate, a spread or a balance (``compared_segments_refusal``).
        """
        return self.show_compare and self.compared_segments_refusal is None

    @property
    def compared_segments_refusal(self) -> str | None:
        """What the comparison chart draws that --reg fits no segments to, words to follow "no segments are fitted to"; None where it fits them (54.50)."""
        measure = self.compare_measure
        kind = compare_kind(measure)
        if self.ttm_change:
            return "the comparison's TTM changes"
        if kind in ("fx", "commodities", "shares") or (kind == "companies" and not self.shares_of_total):
            return None
        if kind == "companies":
            return "shares of the companies' total"
        if kind not in ("amount", "count", "index"):
            return "the measure compared"
        if self.base_nation is not None:
            return "a comparison against a base nation"
        if self.shares_of_total and self.compared_total_refusal is None:
            return "shares of the nations' total"
        return None

    @property
    def compared_smooth(self) -> bool:
        """Whether the comparison chart draws a smooth series (``SeriesKind``), which --daily fills in and --projections carries on to today (54.50): an amount, a balance, the population, its density, the price index or inflation."""
        return self.show_compare and (
            self.compare_measure == "inflation" or compare_kind(self.compare_measure) in ("amount", "balance", "count", "index"))

    @property
    def master_in_effect(self) -> str | None:
        """The master currency while it can change a chart (``master_brings_nothing``), else None: a master no chart drawn is in is not applied, on the comparison either (9.55; until then the command line alone compared in it, the window and the page in US$)."""
        return self.master_currency if self.master_brings_nothing is None else None

    def master_for(self, key: str) -> str | None:
        """Return the master currency nation ``key``'s chart is converted to, or None while it is drawn in its own (batch 30).

        Each chart but those in the master's own currency, while the master
        has effect (``master_brings_nothing``); so under -r, or on charts
        drawing no amount, no rate is asked for (Terry, 2026-10-21: no
        request a drawing does not need). Those two said here since --fx gives
        the master effect without them (batch 54.2, ``fx_reference``).
        """
        nation = nation_by_key(key)
        if self.master_currency is None or nation is None or nation.currency == self.master_currency:
            return None
        if not self.amounts_in_a_currency:
            return None
        return self.master_in_effect

    @property
    def adjusts_shares_alone(self) -> bool:
        """True when --constant acts on the nations' share prices (batch 25) and on no amount: then no index is read for the amounts, nor anything said of them."""
        return self.constant_prices and self.share_prices and not self.has_macro_series

    def shares_currency(self, key: str) -> str:
        """The currency nation ``key``'s share prices are drawn in on its own chart (--stocks, batch 25): the master's while it has effect, else the nation's; "" where they are not drawn."""
        nation = nation_by_key(key)
        if not self.share_prices or nation is None or nation.priced:
            return ""
        return self.master_in_effect or nation.currency

    @property
    def refresh_minutes(self) -> int:
        """Return the minutes between automatic refreshes (--auto-refresh:MIN; batch 11.3)."""
        return DEFAULT_AUTO_REFRESH_MINUTES if self.auto_refresh_minutes is None else self.auto_refresh_minutes

    def quoted_columns(self, key: str) -> tuple[str, ...]:
        """Return the yield columns of nation ``key``'s chart that intraday quotes extend (--cur): those fetched that the feed quotes (``QUOTE_SYMBOLS``).

        The spreads' terms among them: a spread runs on to the day's quotes,
        as the yields it is taken from do (plotting).
        """
        nation = nation_by_key(key)
        if nation is not None and nation.priced:
            # Its price of the moment (54.14, ``metals``), on its own chart and among the exchange rates compared (54.38).
            # The four metals' alone: the feed quotes the energy's futures, not the spot price drawn (56.2).
            return (METAL_PRICE,) if nation.currency in METAL_CODES and nation in self.nations_drawn else ()
        symbols = QUOTE_SYMBOLS.get(key, {})
        return tuple(column for column in self.for_nation(key).fetched_yield_columns if column in symbols)

    @property
    def quotes_can_reach(self) -> bool:
        """True when the window ends late enough for the day's quotes to fall in it (``QUOTE_MAX_AGE_DAYS``), and so for a projection to today."""
        today = pd.Timestamp.now(tz=MARKET_TIMEZONE).tz_localize(None).normalize()
        return self.end >= today - pd.Timedelta(days=QUOTE_MAX_AGE_DAYS)

    @property
    def current_brings_nothing(self) -> str | None:
        """Return why --cur can add nothing to these charts, or None when it may (batch 28.1).

        It adds the day's quotes to each nation's yields, in a window they can
        reach (``quotes_can_reach``); and to the U.S. chart the Treasury's
        daily yields and debt after FRED's last values, at any End later than
        those, which only a drawing can tell. So it is never idle while the
        U.S. chart is shown. Measured 2026-10-28: with End 2026-09-01 the U.S.
        chart differs with and without it, Canada's and the UK's do not.
        """
        if self.quotes_can_reach or self.show_us:
            return None
        return f"the End date, {self.end:%Y-%m-%d}, is too early for the day's quotes, and no U.S. chart is shown"

    @property
    def refresh_brings_nothing(self) -> str | None:
        """Return why an automatic refresh can bring nothing new to these charts, or None when it can (batch 11.3).

        Plan 11.3 (Terry): greyed "when it can bring nothing new: --cur off,
        End not today, or no yields on any chart shown (only yields have
        intraday quotes, now, but when new series are added later that have
        them, this would apply to them also)". So the rule asks for a curve
        the quotes extend (``quoted_columns``): the spreads count, since a
        spread runs on to the day's quotes. An End after today keeps it, as
        the day's quotes are drawn there too. The window and the page grey
        the box out (``options.auto_refresh_idle``); the command line draws
        once, with this reason (``cli``).
        """
        if not self.current:
            return "the intraday quotes are off (--no-cur)"
        if self.end < _today():
            return f"the End date, {self.end:%Y-%m-%d}, is before today"
        if not any(self.quoted_columns(nation.key) for nation in self.nations_drawn):
            return "no chart shown has a yield with intraday quotes, or a precious metal's price"
        return None

    @property
    def figsize_inches(self) -> tuple[float, float]:
        """Return the configured pixel canvas converted to inches for Matplotlib."""
        return self.width_px / CANVAS_DPI, self.height_px / CANVAS_DPI

    @property
    def font_scale(self) -> float:
        """Return the factor applied to every font size and font-related spacing.

        Exactly 1.0 on the default canvas, so the default chart is unchanged.
        Otherwise it is the smaller of the width and height ratios to the
        default. That way a wide, short canvas is scaled for the height it
        lacks, and a tall, narrow one for the width. It never goes below
        ``font_floor`` (``MIN_FONT_SCALE``, or ``PHONE_FONT_SCALE`` on the web
        page on a narrow screen). Canvases larger than the default scale up,
        so text does not shrink to a speck on a 4096 px render.
        """
        ratio = min(self.width_px / DEFAULT_CANVAS_PX[0], self.height_px / DEFAULT_CANVAS_PX[1])
        return max(self.font_floor, ratio)

    @property
    def line_scale(self) -> float:
        """Return the factor applied to line widths, grid lines, tick marks and the axes frame.

        On canvases larger than the default it equals ``font_scale``, so a
        4096 px render is a true enlargement rather than big text over
        hairlines. It never goes below 1.0: the default yield lines are
        1.2 pt, only about 1.7 px, and thinning them on a small canvas
        would make them fade.
        """
        return max(1.0, self.font_scale)

    @property
    def yield_columns(self) -> tuple[str, ...]:
        """Return the yield columns drawn, in drawing order; none when the yield curves are off."""
        return tuple(YIELD_TERMS[term] for term in self.yield_terms) if self.include_yield else ()

    @property
    def fetched_yield_columns(self) -> tuple[str, ...]:
        """Return the yield columns to fetch: those drawn, and those the spreads are taken from, in drawing order.

        A made-up real rate (batches 51.4 (b), 51.6) is fetched as its nominal term, which it is drawn from (``targets``).
        """
        spread_terms = {term for pair in self.spread_pairs for term in pair} if self.spreads else set()
        drawn = set(self.yield_terms) if self.include_yield else set()
        asked = {MADE_UP_NOMINAL.get(term, term) for term in drawn | spread_terms}
        return tuple(column for term, column in YIELD_TERMS.items() if term in asked)

    @property
    def has_left_axis_series(self) -> bool:
        """True when at least one curve on the left (yield) axis is chosen: the yields, or a curve of ``ratesplot.rates``."""
        return self.include_yield or self.policy_rates or self.inflation or self.mortgages or self.spreads

    @property
    def left_axis_label(self) -> str:
        """Return the left axis's label for the curves chosen on it: "Rate (%)" when the yields are not among them."""
        return YIELD_AXIS_LABEL if self.include_yield else RATE_AXIS_LABEL

    @property
    def draws_gdp(self) -> bool:
        """True when the GDP curve is drawn: selected, and not the -r denominator, nor under --own-revenue (batch 58.1)."""
        return self.include_gdp and not self.in_percent

    @property
    def draws_listed(self) -> bool:
        """True when the value of the listed companies is drawn (25.1): selected, and not under --own-revenue, being no government's."""
        return self.include_listed and not self.own_revenue

    @property
    def draws_payments(self) -> bool:
        """True when the balance of payments' pair is drawn: selected, and not under --own-revenue, being no government's (batch 58.1)."""
        return self.payments and not self.own_revenue

    @property
    def needs_gdp(self) -> bool:
        """True when GDP must be fetched: to draw it, or to divide debt, interest, the listed companies' value or the balance of payments by it (-r)."""
        return self.draws_gdp or (self.relative and (self.include_gdp or self.include_debt or self.include_interest or self.include_listed or self.payments))

    @property
    def has_macro_series(self) -> bool:
        """True when at least one curve on the right (log) axis is drawn: debt, GDP, interest, the listed companies' value (25.1) or the balance of payments (batch 23)."""
        return self.include_debt or self.draws_gdp or self.include_interest or self.draws_listed or self.draws_payments

    @property
    def draws_price_index(self) -> bool:
        """True when the consumer price index is drawn (--cpi, batch 13.4): on the right axis when no curve of ``has_macro_series`` is, else on an axis outside it."""
        return self.price_index

    @property
    def draws_a_curve(self) -> bool:
        """True when a curve is drawn on either axis of a chart: False for charts titled "no series selected", which neither front end remembers."""
        return self.has_left_axis_series or self.has_macro_series or self.draws_price_index or self.population or self.share_prices or self.draws_rates

    def fx_currencies(self, key: str) -> tuple[str, ...]:
        """The currencies whose rates --fx draws on nation ``key``'s chart (batch 14.2): every other ticked nation's, once each, in the nations' order, the chart's own left out; none without --fx.

        A commodity's chart (54.14), with --fx or without (56.1): each ticked
        nation's currency and the other commodity where the commodities count as
        currencies (``as_currencies``), or the U.S. dollar with neither. A
        nation's leaves the commodities
        out: the commodity's own chart draws that rate the way up a price is
        read, and 0.0003 of an ounce per dollar would stretch the log axis of
        the others by four decades.
        """
        nation = nation_by_key(key)
        if nation.company:  # its market value (14.0) in U.S. dollars, then in each other currency ticked
            return tuple(dict.fromkeys((COMPARE_DEFAULT_CURRENCY, *(other.currency for other in self.as_currencies if other != nation))))
        if nation.shares_of:  # a share-price index (batch 57): its own currency, then each other ticked
            return tuple(dict.fromkeys((nation.currency, *(other.currency for other in self.as_currencies))))
        if not (self.fx or nation.commodity):
            return ()
        others = tuple(dict.fromkeys(
            other.currency for other in self.as_currencies if other.currency != nation.currency and (nation.commodity or not other.asset)))
        return others or ((COMPARE_DEFAULT_CURRENCY,) if nation.commodity else ())

    def fx_reference(self, key: str) -> tuple[str, tuple[str, ...]]:
        """The currency nation ``key``'s exchange rates are quoted in, and those quoted per unit (batch 54.2); no others without --fx.

        Terry, 2026-12-15: "If ‘Use XXX as the master currency’ is ticked, on
        the XXX national tab show the exchange rate series of all the other
        nations, but on the other national tabs, only show one series: the
        tab-nation / XXX." So while the master has effect
        (``master_brings_nothing``) a chart in another currency draws one
        rate, its own per unit of the master ("CAD per USD", decision 230); a
        chart in the master's currency, or any chart with no master, each
        other currency ticked (``fx_currencies``) per unit of its own. A
        commodity's chart is its price whatever the master (54.14): in the
        master's currency alone, "USD per oz Gold".
        """
        own = nation_by_key(key).currency
        master = self.master_in_effect
        if nation_by_key(key).shares_of:  # the index itself, in the master's currency alone or in each (batch 57)
            return key.upper(), self.fx_currencies(key) if master is None else (master,)
        if nation_by_key(key).asset and master is not None and master != own:
            return own, (master,)
        if self.fx and master is not None and master != own:
            return master, (own,)
        return own, self.fx_currencies(key)

    @property
    def has_explicit_macro_limits(self) -> bool:
        """True when the user pinned either end of the right axis."""
        return self.macro_bottom is not None or self.macro_top is not None

    def default_macro_ylim(self, currency: str = "") -> tuple[float, float]:
        """Return the right axis's fallback limits, in the units of its measure, for a chart whose own currency is ``currency``.

        The amounts' defaults are scaled for a currency with a small unit
        (``MACRO_YLIM_SCALES``, batch 50.5: the yen's a hundred times the
        others'). On a chart in the master currency (batch 30) they are the
        nation's own converted, so that its lines stay where they are when
        the master changes, only the ticks, labels and read-outs changing
        (plan 30.1): one of Top and Bottom pinned leaves the other end at
        this default (``axes.set_macro_ylim``).
        """
        if self.in_percent:
            return DEFAULT_OWN_REVENUE_YLIM if self.own_revenue else DEFAULT_RELATIVE_YLIM
        low, high = DEFAULT_PER_CAPITA_YLIM if self.per_capita else DEFAULT_MACRO_YLIM
        scale = MACRO_YLIM_SCALES.get(currency, 1.0)
        if self.master_conversion is not None:
            scale *= self.master_conversion.rate
        return low * scale, high * scale


# Whether a private index's chart is drawn (batch 57.1), as ``show_compare`` is read for the comparison's: what the front ends' loops over the
# charts ask by its name ("show_sp500"), and no field, so that no choice sets it.
for _index in PRIVATE_INDEXES:
    setattr(PlotConfig, _index.show_field, property(lambda self, key=_index.key: key in self.private_indexes))
del _index


def with_compared_units(config: PlotConfig) -> PlotConfig:
    """``config`` with the comparison's own -r, -p and --constant in the nations' fields (batch 51.2, decision 199).

    The Compare tab's own As % of GDP, Per capita and Inflation adjusted, the nations' where none is given
    (``PlotConfig.compare_units``): the comparison then reads the three fields as it did when they were the
    nations' alone, so a line from before 9.24 draws as it did.
    """
    units = dict(zip(NATION_UNIT_FIELDS, config.compare_units))
    return config if all(getattr(config, name) == value for name, value in units.items()) else replace(config, **units)
