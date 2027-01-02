#!/usr/bin/env python3
"""Check every curve drawn on the yield axis against its sources, point by point.

Terry, 2026-10-12, of the "jitter" in the policy rates: was it a design
choice or a bug, and "we need to take steps to ensure that whatever caused it
... is not also lurking in other parts of the code, causing data
hallucinations that are not so obvious to the naked eye". The jitter was the
market overnight rates as published (measured 2026-10-13); this tool makes
that check permanent.

Each case below is drawn through the program's own drawing
(``plotting.build_figure``), and every point of every line on the yield axis
(each yield term, the policy rate, each mortgage rate) is matched with the
sources that curve is made from, read on their own through the program's
lowest-level readers (FRED, the Bank of Canada's Valet, the Bank of
England's database, the Bundesbank, the ECB, Statistics Canada) and from its
built-in history:

* the source's value on the point's date: OK (a monthly rate the program
  dates by its month's first day is matched within its month);
* the value of the source's last observation before that date, carried:
  allowed for the line's first point (the value in effect at the window's
  start) and within the source's limit after that (a yield over a holiday:
  a few days; an observed rate's last value across its own period, batch
  17.3: up to a week; an announced rate, which holds until it changes and
  is drawn on to the chart's end: no limit);
* anything else is a drawn value no source has: FAIL.

A band (the U.S. target range, batch 9.1) is checked as one curve: its
upper limits, drawn unlabelled after its lower, against the same sources.
A curve joined from several sources is found by the label the window gives
it (``rates.legend_label``).

A spread is checked against the two yields drawn with it, point by point,
and its line never runs straight across a gap of more than DAILY_YIELD_GAP
(decision 203: it breaks where either of its yields does). A yield less the inflation target (batch 51.4 (b)) is
checked likewise against the nominal yield drawn with it, less its central bank's target on each date as written
out here from the banks' statements (``made_up_target``), never before the first. A yield less later inflation (batch
51.6) so too, less the average yearly rise of the nation's price index over the term's years after the date, worked out
here from the index read on its own (``made_up_later``), and its dots where that term runs past the index's last month
and only there. Each line is reported with the sources that explain it and the dates each
covers, so every join and stand-in is in the open, and with its carried
points (how many, the longest). The right-axis curves are derived (four-
quarter sums, splices, projections to the chart's end): they are listed with
their dates, not compared; but on a chart in the master currency (batch
30), each is compared point by point with the same chart drawn without it,
times the rate of its End date worked out here on its own (``fx.rate``):
every amount its own currency's times that one rate. The consumer price
index (batch 13.4), on the right axis or on its own axis outside it, is
compared point by point with its source read here on its own: each point
its month's index, every month of it in the window drawn.

Daily values (batch 42.2, on by default) draw a smooth series' line between
its figures, which no source has by design: every case is drawn with
--no-daily, and the cases named ``daily_*`` (which give --daily) check each
line Daily values fill in (inflation, the price index, the population)
against the same line drawn without them: each point a figure, or on the
straight line by days between the two figures around it (``check_filled``).
The cases named ``daily_constant*`` check the amounts at constant prices with
Daily values on: each the same chart's amount in current prices, drawn with
Daily values too, over the price index filled in on the day the amount is
observed, times the base month's index (``check_daily_constant``). Added
2026-11-22, after 9.5 found France's constant prices drawn blank in 9.3 and
9.4 with Daily values on, which no case drew.

Usage (from the project root)::

    python tools/check_drawn_values.py               # every case, downloads from out/download_cache
    python tools/check_drawn_values.py --live        # fresh downloads (a few minutes)
    python tools/check_drawn_values.py --only us_1985,ca_2015
    python tools/check_drawn_values.py --list

The drawing and the sources read the same downloads (the regression cache,
or one live download each), so the check is of what the program does to
them, never of a difference between two fetches. Except the Bank of
England's series, the Bank of Canada's, FRED's, the ECB's and the
Bundesbank's (batch 19.2):
the drawing reads their baked history and asks for the recent part only, and
they are checked against each source's whole series, so the check covers
the bake too; a regression cache whose whole downloads are older than the bake then
lacks the bake's newest values, or has values since revised (run it on a
copy without them, fetched again).
Exit code 1 on any FAIL.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import functools
import math
import re
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import side_by_side  # noqa: E402
from regress_charts import PINNED_END, install_disk_cache  # noqa: E402

from ratesplot import au_data, banxico_data, baked, bcb_data, bis_data, cdn_data, cli, de_data, dk_data, euro_data, http, imf_data, jp_data, no_data, rates, uk_curves, uk_data, us_data  # noqa: E402
from ratesplot.bake import ecb_baked_series  # noqa: E402
from ratesplot.cdn_hist_yields import build_cdn_hist_yields  # noqa: E402
from ratesplot.compare import build_figure as build_comparison  # noqa: E402
from ratesplot.de_archive_data import (  # noqa: E402
    EMBEDDED_DE_DISCOUNT_RATE_CHANGES,
    EMBEDDED_DE_WEST_CPI_ALL_HOUSEHOLDS,
    EMBEDDED_DE_WEST_CPI_FOUR_PERSON,
    EMBEDDED_DE_WEST_POPULATION,
    EMBEDDED_DE_WEST_POPULATION_AT_UNIFICATION,
)
from ratesplot.cdn_archive_data import EMBEDDED_CDN_POPULATION_HISTORY  # noqa: E402
from ratesplot.config import (  # noqa: E402
    ECB_BAKE_TIMEOUT_SECONDS,
    ECB_HOST,
    BOC_FINANCIAL_MARKET_TABLE,
    DAILY_YIELD_GAP,
    POPULATION_LABEL,
    PRICE_INDEX_ADJUSTED_LABEL,
    PRICE_INDEX_LABEL,
    SEASONALLY_ADJUSTED_NATIONS,
    STATCAN_CDN_CPI_SA_TABLE,
    STATCAN_CDN_CPI_SA_VECTOR,
    STATCAN_CDN_POPULATION_TABLE,
    STATCAN_CDN_POPULATION_VECTOR,
    TESOURO_RATES_URL,
    YIELD_TERMS,
    nation_by_key,
)
from ratesplot.console import this_thread_output_to  # noqa: E402
from ratesplot.export import series_of  # noqa: E402
from ratesplot.fx import rate  # noqa: E402
from ratesplot.joins import embedded_frame  # noqa: E402
from ratesplot.plotting import COUNTRIES, build_figure, resolve_start  # noqa: E402
from ratesplot.uk_archive_data import (  # noqa: E402
    EMBEDDED_UK_BANK_RATE_HISTORY,
    EMBEDDED_UK_CPI_HISTORY,
    EMBEDDED_UK_MORTGAGE_HISTORY,
    EMBEDDED_UK_POPULATION_HISTORY,
)

# Two readings of one download are the same floats; anything else is a different value.
TOLERANCE = 1e-9
# A daily yield may be carried over a holiday or a missing print (the
# program's own fills are three rows or fewer); longer is a gap filled.
DAILY_CARRY_DAYS = 7
# A monthly value may be carried to the next when one month is missing.
MONTHLY_CARRY_DAYS = 62
# Canada's 3-month was the treasury-bill auction average, one value every
# second week, its values carried up to six business days (found by this
# tool, 2026-10-13); since batch 9.2 it is the daily market yield from 2001,
# the auctions only in December 2000, so the daily limit holds for both.
# Daily values (batch 42.2, 8.11; on by default) draw a smooth series between
# its figures, on the straight line by days: points no source has, by design.
# Every case is drawn with them off, which draws each figure as it is (the
# regression set at 8.11: every chart with them off identical to 8.9's), and
# a case naming --daily (its token is later, so it wins) checks the filled-in
# lines against that drawing instead (``check_filled``).
NO_DAILY = "--no-daily"
# How far beyond a --daily case's window its reference is drawn (``check_filled``): far enough to hold the figure
# on each side of either edge, whose straight line the edge's point is on.
FILLED_MARGIN_DAYS = 62
# The half month a run of monthly figures is held past its first and last figure's pinned day (batch 42.2).
HALF_MONTH_DAYS = 16
# Days counted from here (``filled_index``), a Timestamp in seconds: subtracted from dates in microseconds or
# nanoseconds it keeps theirs, so 1600's dates stay in range.
DAY_COUNT_EPOCH = pd.Timestamp("1970-01-01").as_unit("s")

# Each case: a name and the command line drawn (the pinned end and --no-daily added).
# Chosen to cross every join the yield axis has: Canada's PDF history to
# Valet (2001), the monthly Bank Rate to the weekly (1980), the Bank Rate to
# the overnight target (1996-02) and the weekly to the daily target (2001),
# CORRA's start (1997-08), the CMHC rate before the posted 5-year; the U.S.
# 20-year's gap (1987-1993), the fed funds monthly average to the target
# (1982-09) and the target to its range (2008-12); the UK's built-in yields,
# Bank Rate and variable mortgage rate to the Bank of England's series;
# Germany's built-in 10-year to the fitted curve (1972), the ECB's fixed rate
# to the minimum bid rate and back (2000-2008), EONIA to €STR (2019-10); and
# recent windows with every term, mortgage, both policy terms and the
# default spreads.
CASES: dict[str, list[str]] = {
    "ca_1960": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "-c", "-s:1960", "--e:1985", "--policy", "--mo:5"],
    "ca_1995": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "-c", "-s:1995", "--e:2005", "--po:target,market", "--mo:5,3,1,prime"],
    # The 2-year added in batch 50.2 (decision 189): no longer a default term, and the default spread 10y-2y is
    # explained from the yields drawn.
    "ca_2015": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--y:1m,3m,1y,2y,3y,10y,30y,r30", "-c", "-s:2015", "--po:target,market",
                "--mo:5,3,1,5v,prime", "--sp"],
    # Batch 9.3: every Canadian term across the start of the five new ones
    # (2001-01-02), and spreads of them.
    "ca_terms": ["--no-label", "--gdp", "--debt", "--interest", "-c", "-s:2000-06-01", "--y:1m,3m,6m,1,2,3,5,7,10,30", "--sp:7y-1m,3y-6m"],
    "us_1985": ["--no-label", "--gdp", "--debt", "--interest", "-u", "-s:1985", "--e:1995", "--y:3m,6m,1,2,5,7,10,20,30", "--policy", "--mo:30,15"],
    "us_2000": ["--no-label", "--gdp", "--debt", "--interest", "-u", "-s:2000", "--e:2008", "--y:1m,3m,6m,1,2,5,7,10,20,30", "--sp:30y-10y,30y-2y"],
    "us_2015": ["--no-label", "--gdp", "--debt", "--interest", "-u", "-s:2015", "--y:1m,3m,6m,1,2,5,7,10,20,30", "--po:target,market", "--mo:30,15", "--sp"],
    # Batch 13.6: the U.S. 3-year (FRED DGS3) and a spread of it.
    "us_3y": ["--no-label", "--gdp", "--debt", "--interest", "-u", "-s:2015", "--y:2,3,5", "--sp:5y-3y"],
    # Batch 9.1: the U.S. target across its three parts, and the market rate.
    "us_policy": ["--no-label", "--gdp", "--debt", "--interest", "-u", "-s:1978", "--no-yield", "--po:target,market"],
    # Batch 9.4: the prime rates plus a margin, each nation's own (the U.S.'
    # from FRED DPRIME, daily from 1955-08; Canada's below its prime).
    "prime_margin": ["--nations:ca,us", "--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "-s:2005", "--mo:5v,30,prime", "--us:prime:0.5", "--cdn:prime:-0.25"],
    "uk_1970": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:gb", "-s:1970", "--e:1990", "--policy", "--mo:svr"],
    "uk_2015": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:gb", "-s:2015", "--po:target,market", "--mo:2f,3f,5f,svr", "--sp:10-5"],
    # 50.4 (14.13): the yields of the Bank's curves, the bills before the swaps, the two misprinted days; and spreads of them, by the month while either term is.
    "uk_curves": ["--no-label", "--na:gb", "-s:1974", "--y:1m,3m,1,2,3,5,7,10,20,30,i7,i30", "--no-gdp", "--no-debt", "--no-interest"],
    "uk_spreads": ["--no-label", "--na:gb", "-s:1974-06-15", "--y:3m,2,5,10,20,30", "--sp:10-2,10-3m,2-3m,20-10,10-5,30-10", "--no-gdp", "--no-debt", "--no-interest"],
    "uk_spreads_cut": ["--no-label", "--na:gb", "-s:1985-03-20", "--e:1992-08-10", "--y:3m,2,10", "--sp:10-2,2-3m", "--no-gdp", "--no-debt", "--no-interest"],
    # Batch 9.5: the UK tracker, Bank Rate plus its margin, from where it begins (1997-01).
    "uk_tracker": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:gb", "-s:1996-06-01", "--policy", "--mo:svr,tracker", "--uk:tracker:1.25"],
    "de_1965": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de", "-s:1965", "--e:1980"],
    # Batch 9.6: the Bundesbank's discount rate, then the ECB's rate from 1999.
    "de_policy": ["--no-label", "--gdp", "--debt", "--interest", "--na:de", "-s:1985", "--e:2004", "--policy", "--no-yield"],
    "de_1998": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:de", "-s:1998", "--e:2010", "--po:target,market", "--mo:1-5,5-10,over10"],
    "de_2015": ["--no-label", "--gdp", "--debt", "--interest", "--na:de", "-s:2015", "--y:1,2,3,5,7,10,20,30", "--po:target,market", "--mo:1-5,5-10,over10", "--sp"],
    # Batch 30: the master currency, its charts' right axes against the same
    # charts without it: U.S. dollars on all four, the yields unchanged; per
    # capita in Canadian dollars; euros in 1970, at the older rates through
    # the pound (M14 over M15) for the Canadian dollar and the mark.
    "master_usd": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:ca,us,gb,de", "-s:2010", "--master:usd", "--po"],
    "master_cad_p": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb", "-s:1990", "-p", "--master:cad"],
    "master_eur_1970": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ca,de", "-s:1955", "--e:1970", "--master:eur"],
    # Batch 13.1: the inflation curve, each month's rise worked out here from
    # its index (the UK's: the millennium index, then the ONS's own rate from
    # 1989), across the U.S.' missing 2025-10 and the UK's join.
    "inflation": ["--no-label", "--gdp", "--debt", "--interest", "--na:ca,us,gb,de", "-s:1985", "--inf", "--no-yield"],
    # Batch 13.2: the amounts at constant prices against the same charts in
    # current prices, the index worked out here: from 1910 (each nation's
    # index beginning inside the window, the UK's join in 1988, France's,
    # Portugal's, Italy's, Spain's, the Netherlands', Finland's, Ireland's and Denmark's in 1996, Norway's in 2000), per capita
    # from 1990, and in the master currency (both checks).
    "constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:ca,us,gb,de,fr,pt,it,es,nl,fi,ie,dk,no", "-s:1910", "--constant", "--no-yield"],
    "constant_pc": ["--no-label", "--gdp", "--debt", "--interest", "--na:ca,us,gb,de,fr,pt,it,es,nl,fi,ie,dk,no", "-s:1990", "--constant", "-p", "--no-yield"],
    "constant_master": ["--no-label", "--gdp", "--debt", "--interest", "--na:ca,us", "-s:2005", "--constant", "--master:usd", "--no-yield"],
    # Batches 54.17 and 54.18: Canada's amounts in USD each at its own date's rate, in steps, filled in, and at constant
    # prices at its month's average (``check_each_rate``); a chart of TTM changes worked out again from the curves
    # themselves (``check_ttm``), in steps and with Daily values.
    "each_rate": ["--no-label", "--gdp", "--debt", "--interest", "--na:ca,us", "-s:2005", "--master:usd", "--no-end-rates"],
    "each_rate_daily": ["--no-label", "--gdp", "--debt", "--na:ca,us", "-s:2005", "--master:usd", "--no-end-rates", "--daily"],
    # 13.1: France's in USD, by the franc before 1999, not the mark, and by the euro from then.
    "each_rate_euro": ["--no-label", "--gdp", "--debt", "--na:us,fr", "-s:1980", "--master:usd", "--no-end-rates"],
    "each_rate_constant": ["--no-label", "--debt", "--na:ca,us", "-s:2005", "--master:usd", "--no-end-rates", "--constant"],
    "ttm": ["--no-label", "--gdp", "--debt", "--interest", "--yields:2y,10y", "--policy", "--inflation", "--cpi", "--na:ca,us,gb", "-s:2000", "--ttm"],
    # Large changes as multiples (54.41): the won's rates of 1997 and 1998, debt and GDP on the left axis with the policy rate.
    "ttm_multiples": ["--no-label", "--gdp", "--debt", "--policy", "--fx", "--na:us,jp,kr", "-s:1996", "--e:2004-12-31", "--ttm"],
    "ttm_daily_r": ["--no-label", "--debt", "--interest", "-r", "--yields:10y", "--pop", "--na:ca,de", "-s:2005", "--ttm", "--daily"],
    "ttm_own": ["--no-label", "--debt:fn", "--interest", "--own", "--yields:10y", "--pop", "--na:ca,us", "-s:2005", "--ttm"],  # batch 58.1
    "listed": ["--no-label", "--listed", "--debt", "--yields:10y", "--na:ca,us,ch", "-s:2005"],  # 25.1: by the quarter, by the year, carried on by share prices
    "ttm_month_ends": ["--no-label", "--yields:3m,10y", "--sp:10y-3m", "--debt", "--na:gb,hu", "-s:1976", "--e:2010-06", "--ttm"],  # 50.4's second reader
    "ttm_listed": ["--no-label", "--listed", "--yields:10y", "--na:ca,ch", "-s:2005", "--ttm"],
    # 58.2: U.S. debt and interest at the prices each level of government pays, GDP at consumer prices, by steps and filled in.
    "us_own_prices": ["--no-label", "--na:us", "--debt:fpmn", "--interest", "--gdp", "--constant:own", "--no-yield", "--no-daily", "-s:1950"],
    "us_own_prices_pc": ["--no-label", "--na:us", "--debt", "--agg:gross,market", "--interest", "--gdp", "-p", "--constant:own", "--no-yield", "--daily", "-s:1950"],
    "us_own_prices_1990": ["--no-label", "--na:us", "--debt:fn", "--gdp", "--constant:own", "--no-yield", "--daily", "-s:1970", "--e:1990-04-10"],
    # Batch 13.4: the consumer price index, each point its month's index read
    # here: alone on the right axis from 1910 (each nation's index beginning
    # inside the window, the UK's join in 1988, France's in 1996), and seasonally adjusted on its
    # own axis outside the amounts per capita (the UK's and France's unadjusted, named so).
    "cpi": ["--no-label", "--na:ca,us,gb,de,fr,pt,it,es,nl,fi,ie,dk,no", "-s:1910", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "cpi_sa": ["--no-label", "--gdp", "--debt", "--interest", "--na:ca,us,gb,de,fr,pt,it,es,nl,fi,ie,dk,no", "-s:1945", "--cpi:sa", "-p", "--no-yield"],
    # Batch 16: West Germany's prices, each month's index and rise worked out here,
    # the two joins (1962-01, 1991-01) inside the window.
    "de_inflation_1949": ["--no-label", "--na:de", "-s:1949", "--inf"],
    "de_cpi_1948": ["--no-label", "--na:de", "-s:1948", "--cpi"],
    # Batch 16: Germany's mortgage bands across the Bundesbank's older rates and the join to the ECB's (2003-01).
    "de_mortgages_1982": ["--no-label", "--na:de", "-s:1982", "--e:2006", "--mo:1-5,5-10,over10"],
    # 9.10, decision 178: the euro nations' 10-year yields from their own sources (until then this tool read every
    # nation after Germany as Germany, though no case drew one): France's from 1960, Portugal's from 1993-07,
    # Italy's from 1980, Eurostat's convergence yield before the OECD's first month (1991-03); each must be drawn from
    # where its sources begin. Spain's from 1980, the OECD's (decision 180); the Netherlands' from 1959, the OECD's
    # (decision 182).
    # Finland's from 1987-11, Eurostat's convergence yield alone (decision 210); Ireland's from 1970-12, the OECD's
    # (decision 211).
    # Denmark's from 1983-06, Eurostat's as Finland's (decision 212); Norway's from 1985-01, the OECD's (decision 215).
    "euro_yields": ["--no-label", "--na:fr,pt,it,es,nl,fi,ie,dk,no", "-s:1960", "--y:10"],
    # 9.8, decision 176: the euro nations' variable rate beside their fixed bands, each nation's read as its own
    # (Italy's since 9.9, decision 177; Spain's since 9.11, decision 180; the Netherlands' since 9.12, decision 182;
    # Finland's, decision 210; Ireland's, decision 211, its 1-to-5-year rate with a gap from 2003 to 2017-06;
    # Denmark's, decision 212, of loans in kroner).
    "euro_mortgages": ["--no-label", "--na:de,fr,pt,it,es,nl,fi,ie,dk", "-s:2000", "--mo:var,1-5,5-10,over10"],
    # 9.13: Portugal's five daily terms from BPstat, over their whole span (the gaps before 2003 breaks) and with Daily
    # values on (a market yield is not filled in: each line read day by day as drawn).
    "pt_daily_yields": ["--no-label", "--na:pt", "-s:1993", "--y:2,3,5,7,10", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_pt_yields": ["--no-label", "--na:pt", "-s:2010", "--y:2,3,5,7,10", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    # 9.14: France's eight daily terms from Webstat, the 10-year the OECD's monthly averages before 2004-11 (from 2000,
    # so the join is in the window), and with Daily values on.
    "fr_daily_yields": ["--no-label", "--na:fr", "-s:2000", "--y:1,2,3,5,7,10,20,30", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_fr_yields": ["--no-label", "--na:fr", "-s:2010", "--y:1,2,3,5,7,10,20,30", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    # 9.25 (batch 51.3): Spain's three daily terms from the Banco de España, the 10-year the OECD's monthly averages
    # before 1991-11-11 (from 1985, so the join and the 3- and 5-year's gaps before 1996 are in the window), and with
    # Daily values on.
    "es_daily_yields": ["--no-label", "--na:es", "-s:1985", "--y:3,5,10", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_es_yields": ["--no-label", "--na:es", "-s:2010", "--y:3,5,10", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    # Its three spreads from 1985: 5y-3y daily from 1988-09; 10y-3y and 10y-5y with the 10-year monthly before 1991-11-11.
    "es_spreads": ["--no-label", "--na:es", "-s:1985", "--y:3,5,10", "--sp:10y-3y,10y-5y,5y-3y", "--no-debt", "--no-gdp", "--no-interest"],
    # Batch 16: Germany's GDP from 1950, each figure worked out here across every join (1960, 1970, 1991), in euros
    # and per person (the published figures to 1959; West Germany's population through 1990 and 1991); and per
    # person beside a yield, where a figure first shows on a later chart date (1959's on 1960-01-01).
    "de_gdp_1950": ["--no-label", "--na:de", "-s:1950", "--e:2000", "--gdp"],
    "de_gdp_1950_pc": ["--no-label", "--na:de", "-s:1950", "--e:2000", "--gdp", "-p"],
    "de_gdp_1950_pc_yield": ["--no-label", "--na:de", "-s:1950", "--e:2000", "--gdp", "-p", "--y:10"],
    "population": ["--no-label", "--na:ca,us,gb,de", "-s:1700", "--population", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "population_pc": ["--no-label", "--gdp", "--debt", "--interest", "--na:ca,us,gb,de", "-s:1960", "--pop", "-p", "--no-yield"],
    # Batch 13.3: the real yields, each nation's every one; Canada's monthly from 1991, then daily; the UK's
    # 20-year with its gaps; Germany's worked out here again, from each bond's own answer; and a spread of two.
    "real_yields": ["--no-label", "--na:ca,us,gb,de", "-s:1985", "--y:r5,r7,r10,r20,r30", "--no-gdp", "--no-debt", "--no-interest"],
    "real_breakeven": ["--no-label", "--na:us,gb,de", "-s:2012", "--y:10,r10", "--sp:10y-r10", "--no-gdp", "--no-debt", "--no-interest"],
    # Batch 16: Germany's debt from 1950, in total and by level, each figure worked out here across every join (1991 or
    # 2000), in euros, per person (the published figures to 1959; West Germany's population at 1990) and over GDP; and
    # per person beside a yield, where a figure first shows on a later chart date (1960's on 1961-01-01).
    "de_debt_1950": ["--no-label", "--na:de", "-s:1950", "--e:2003", "--debt"],
    "de_debt_1950_pc": ["--no-label", "--na:de", "-s:1950", "--e:2003", "--debt", "-p"],
    "de_debt_1950_r": ["--no-label", "--na:de", "-s:1950", "--e:2003", "--debt", "-r"],
    "de_debt_1950_pc_yield": ["--no-label", "--na:de", "-s:1950", "--e:2003", "--debt", "-p", "--y:10"],
    "de_debt_levels": ["--no-label", "--na:de", "-s:1950", "--e:2003", "--debt:fpm"],
    "de_debt_levels_pc": ["--no-label", "--na:de", "-s:1950", "--e:2003", "--debt:fpm", "-p"],
    # Batch 16 (16.6): Germany's interest from 1970, in total and by level, each figure worked out here across every
    # join (1991, 1995, 2002), in euros, per person (West Germany's population at 1990) and over GDP; and per person
    # beside a yield. Since 16.7 the total's start in 1965 draws the older edition's years to 1969.
    "de_interest_1970": ["--no-label", "--na:de", "-s:1965", "--e:2005", "--interest"],
    "de_interest_1970_pc": ["--no-label", "--na:de", "-s:1965", "--e:2005", "--interest", "-p"],
    "de_interest_1970_r": ["--no-label", "--na:de", "-s:1965", "--e:2005", "--interest", "-r"],
    "de_interest_1970_pc_yield": ["--no-label", "--na:de", "-s:1965", "--e:2005", "--interest", "-p", "--y:10"],
    "de_interest_levels": ["--no-label", "--na:de", "-s:1965", "--e:2005", "--interest", "--debt:fpm", "--no-debt"],
    "de_interest_levels_pc": ["--no-label", "--na:de", "-s:1965", "--e:2005", "--interest", "--debt:fpm", "--no-debt", "-p"],
    # 16.7: the total from 1950, across the older edition's years (the step at 1960) and its join at 1970, in euros,
    # per person (over GDP's people of the same narrow territory to 1959) and over GDP; starting before the first
    # figure, which must not be drawn early; and per person beside a yield.
    "de_interest_1950": ["--no-label", "--na:de", "-s:1950", "--e:1975", "--interest"],
    "de_interest_1950_pc": ["--no-label", "--na:de", "-s:1950", "--e:1975", "--interest", "-p"],
    "de_interest_1950_r": ["--no-label", "--na:de", "-s:1950", "--e:1975", "--interest", "-r"],
    "de_interest_1950_pc_yield": ["--no-label", "--na:de", "-s:1950", "--e:1975", "--interest", "-p", "--y:10"],
    # Batch 42.2: Daily values on (the case's --daily wins over --no-daily), each line they fill in checked against the
    # same line drawn without them (``check_filled``): inflation on the yield axis and the price index on its own axis,
    # each month pinned at its middle, across the U.S.' missing 2025-10 (a break) and to the End's straight line; the
    # price index seasonally adjusted, the UK's join (1988-89) inside; the population cut at the window's edges.
    "daily_inflation_cpi": ["--no-label", "--gdp", "--debt", "--interest", "--na:ca,us,gb,de,fr,pt,it,es,nl,fi,ie,dk,no", "-s:2015", "--inf", "--cpi", "--no-yield", "--daily"],
    "daily_cpi_sa": ["--no-label", "--na:ca,us,gb,de,fr,pt,it,es,nl,fi,ie,dk,no", "-s:1985", "--cpi:sa", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "daily_population": ["--no-label", "--na:ca,us,gb,de,fr,pt,it,es,nl,fi,ie,dk,no", "-s:1960", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    # Daily values with --constant (2026-11-22, after 9.5 found France's amounts at constant prices drawn blank in 9.3
    # and 9.4, and amounts before an index began drawn): each amount the same chart's in current prices, drawn with
    # Daily values too, over the index filled in on the day it is observed (``check_daily_constant``): from 1900, the
    # amounts of Canada and the UK beginning before their indexes (1914-01, 1914-07), France's join (1996-01) inside;
    # and per capita from 1990.
    "daily_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:ca,us,gb,de,fr,pt,it,es,nl,fi,ie,dk,no", "-s:1900", "--constant", "--no-yield", "--daily"],
    "daily_constant_pc": ["--no-label", "--gdp", "--debt", "--interest", "--na:ca,us,gb,de,fr,pt,it,es,nl,fi,ie,dk,no", "-s:1990", "--constant", "-p", "--no-yield", "--daily"],
    # 14.3, decision 190: Japan's sources, each read whole: its eight daily terms from 1974 and with Daily values on, its
    # call rate as target and as market (collateralized monthly from 1960, uncollateralized from 1985-07, daily from
    # 1998), its prices (the IMF's index, its rise worked out here), its amounts at constant prices, its population.
    "jp_yields": ["--no-label", "--na:jp", "-s:1974", "--y:1,2,3,5,7,10,20,30", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_jp_yields": ["--no-label", "--na:jp", "-s:2010", "--y:1,2,3,5,7,10,20,30", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "jp_policy": ["--no-label", "--na:jp", "-s:1960", "--po:target", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "jp_market": ["--no-label", "--na:jp", "-s:1960", "--po:market", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "jp_prices": ["--no-label", "--na:jp", "-s:1955", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_jp_prices": ["--no-label", "--na:jp", "-s:2015", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "jp_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:jp", "-s:1980", "--constant", "--no-yield"],
    "daily_jp_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:jp", "-s:1980", "--constant", "--no-yield", "--daily"],
    # 54.37, decision 253: Japan's debt at face value and at market value, each point worked out here from the BIS's and the
    # Bank's own answers (``check_face_and_market``), the March figures' ramp to 1997 Q4 included.
    "jp_debts": ["--no-label", "--na:jp", "-s:1980", "--debt", "--agg:gross,market"],
    "jp_population": ["--no-label", "--na:jp", "-s:1960", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    # 14.3, decision 195: Australia's sources, each read whole: its four terms from 1969 (month-end before 1995, the
    # 2-, 3- and 5-year's gap of 2013) and with Daily values on, its cash rate target and interbank rate, its prices (the
    # quarterly index held for its months, the monthly one from 2024-04, its rise worked out here), its amounts at
    # constant prices, its population.
    "au_yields": ["--no-label", "--na:au", "-s:1969", "--y:2,3,5,10", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_au_yields": ["--no-label", "--na:au", "-s:2010", "--y:2,3,5,10", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "au_policy": ["--no-label", "--na:au", "-s:1990", "--po:target", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "au_market": ["--no-label", "--na:au", "-s:1976", "--po:market", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    # Denmark's policy rate, the discount rate then the certificates of deposit's from 1992-04-01, and its overnight rate,
    # pre-DESTR then DESTR from 2022-04-01 (decision 212).
    "dk_policy": ["--no-label", "--na:dk", "-s:1987", "--po:target", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "dk_market": ["--no-label", "--na:dk", "-s:2017", "--po:market", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    # Norway's policy rate, the BIS's: the credit facility rate, then the deposit rate from 1993-06-11, the 50 % of
    # 1986-05 inside the window; its four mortgage bands, Statistics Norway's from 2013-12 (decision 215).
    "no_policy": ["--no-label", "--na:no", "-s:1986", "--po:target", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "no_mortgages": ["--no-label", "--na:no", "-s:2013", "--mo:var,1-3,3-5,over5", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "au_prices": ["--no-label", "--na:au", "-s:1948", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_au_prices": ["--no-label", "--na:au", "-s:2015", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "au_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:au", "-s:1988", "--constant", "--no-yield"],
    "daily_au_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:au", "-s:1988", "--constant", "--no-yield", "--daily"],
    "au_debts": ["--no-label", "--na:au", "-s:1988", "--debt", "--agg:gross,market"],  # 54.37, as Japan's
    # 54.55, decision 294: the fifteen nations' debt at market value (Poland's, Czechia's and Hungary's since 11.2), each point worked out here from FRED's whole series and
    # Statistics Canada's whole table (``market_values``); and the two comparisons, every nation's line: at market value in U.S.
    # dollars at the End's rate, and market over face value from the BIS's own pair (``check_compared_values``).
    "market_values": ["--no-label", "--na:ca,us,gb,de,fr,pt,it,es,nl,fi,ie,dk,no,ch,se,pl,cz,hu", "-s:1940", "--debt", "--agg:market", "--no-yield"],
    "compared_market": ["--no-label", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,ch,se,pl,cz,hu", "-s:1940", "--com:market", "--no-yield"],
    "compared_gap": ["--no-label", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,ch,se,pl,cz,hu", "-s:1940", "--com:gap", "--no-yield"],
    "au_population": ["--no-label", "--na:au", "-s:1960", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    # 14.3, decision 260: South Korea's sources, each read whole: its 10-year from 2000-10 and it less the Bank of Korea's
    # targets, its policy rate (the BIS's) and its call rate, its prices (the IMF's index, its rise worked out here), its
    # amounts at constant prices, its population; and its amounts worked out here from the BIS's, the IMF's and FRED's own
    # answers (``check_worked_out``): the debt, the four quarters' GDP, general government's interest and central
    # government's before 2007, the levels, the current account and trade in won.
    "kr_yields": ["--no-label", "--na:kr", "-s:1998", "--y:10,t10,i10", "--no-debt", "--no-gdp", "--no-interest"],
    "kr_policy": ["--no-label", "--na:kr", "-s:1999", "--po:target", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "kr_market": ["--no-label", "--na:kr", "-s:1990", "--po:market", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "kr_prices": ["--no-label", "--na:kr", "-s:1951", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_kr_prices": ["--no-label", "--na:kr", "-s:2015", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "kr_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:kr", "-s:1960", "--constant", "--no-yield"],
    "daily_kr_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:kr", "-s:1960", "--constant", "--no-yield", "--daily"],
    "kr_population": ["--no-label", "--na:kr", "-s:1960", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "kr_amounts": ["--no-label", "--gdp", "--debt", "--interest", "--na:kr", "-s:1960", "--no-yield"],
    "kr_amounts_levels": ["--no-label", "--debt:fm", "--interest", "--na:kr", "-s:2000", "--no-yield"],
    "kr_amounts_current": ["--no-label", "--na:kr", "-s:1976", "--pay", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "kr_amounts_trade": ["--no-label", "--na:kr", "-s:1976", "--pay:trade", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    # 14.3, decision 264: India's, as South Korea's: its yields, the 10-year the Reserve Bank of India's to 2004, the IMF's to
    # 2011-11 and the OECD's after, the others the Reserve Bank's, and those less its target; its policy rate's two parts (the
    # BIS's, then the Reserve Bank's weeks), which ends with them, its call rate and housing loans' rate, its prices, its
    # amounts at constant prices, its population; and its amounts worked out here (``check_worked_out``): the debt, the four
    # quarters' GDP joined at 2005-Q1, interest, the levels, the current account and trade in rupees. The Reserve Bank's
    # figures from the program's own files, read here on their own: no check asks it anything.
    "in_yields": ["--no-label", "--na:in", "-s:1995", "--y:1,2,3,5,7,10,20,30,t5,t10,t30,i10", "--no-debt", "--no-gdp", "--no-interest"],
    "in_market": ["--no-label", "--na:in", "-s:2009", "--po:market", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "in_mortgages": ["--no-label", "--na:in", "-s:2019", "--mo:new", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "in_spreads": ["--no-label", "--na:in", "-s:1995", "--y:2,10,30", "--sp:10-2,30-10", "--no-debt", "--no-gdp", "--no-interest"],
    "in_policy": ["--no-label", "--na:in", "-s:1946", "--po:target", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "in_prices": ["--no-label", "--na:in", "-s:1957", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_in_prices": ["--no-label", "--na:in", "-s:2010", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "in_constant": ["--no-label", "--gdp", "--debt", "--na:in", "-s:1981", "--constant", "--no-yield"],
    "daily_in_constant": ["--no-label", "--gdp", "--debt", "--na:in", "-s:1981", "--constant", "--no-yield", "--daily"],
    "in_population": ["--no-label", "--na:in", "-s:1960", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "in_amounts": ["--no-label", "--gdp", "--debt", "--interest", "--na:in", "-s:1981", "--no-yield"],
    "in_amounts_levels": ["--no-label", "--debt:fp", "--interest", "--na:in", "-s:1990", "--no-yield"],
    "in_amounts_current": ["--no-label", "--na:in", "-s:1975", "--pay", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "in_amounts_trade": ["--no-label", "--na:in", "-s:1975", "--pay:trade", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    # Batch 51.5, decision 203: spreads broken where either of their yields has a gap (``runs_across_gaps``): the U.S.'
    # pairs with the 20-year over its gap of 1987-1993, Portugal's over its 2-year's and 5-year's gaps to 2003.
    "spread_gaps": ["--no-label", "--na:us,pt", "-s:1980", "--e:2005", "--y:2,5,10,20", "--sp:10y-2y,5y-2y,10y-5y,20y-10y,20y-5y",
                    "--no-debt", "--no-gdp", "--no-interest"],
    # Batch 51.4 (b) (decision 206): the made-up real rate, every one offered, beside its nominal term on each of the twelve
    # nations that have one, from before every bank's first target: each point the nominal drawn less the target its bank
    # set in force that day, as written out here from the banks' own statements (``made_up_target``), none before.
    "less_target": ["--no-label", "--na:ca,de,fr,pt,it,es,nl,jp,au,fi,ie,no", "-s:1988", "--y:5,7,10,20,30,t5,t7,t10,t20,t30",
                    "--no-gdp", "--no-debt", "--no-interest"],
    # Batch 51.6 (decision 209): the second made-up real rate, every one offered, beside its nominal term on every nation,
    # from before every index and every nominal yield of its kind: each point the nominal drawn less the index's average
    # yearly rise over the term's years after it, as worked out here (``made_up_later``), those still to come at the
    # bank's target today with the index's usual seasonal swing, dotted from the first month whose term isn't over. And
    # on a chart ending in 2005, whose terms' years are read past its End.
    "less_later": ["--no-label", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no", "-s:1910", "--y:5,7,10,20,30,i5,i7,i10,i20,i30",
                   "--no-gdp", "--no-debt", "--no-interest"],
    "less_later_2005": ["--no-label", "--na:us,gb,jp", "-s:1990", "--e:2005", "--y:5,10,20,i5,i10,i20", "--no-gdp", "--no-debt", "--no-interest"],
    # 14.3, decisions 271 and 272: China's, as India's: its yields day by day and those less later inflation, which end where
    # no term is over; its lending rate, which ends with the BIS's days; its prices, July 2020 mended; its amounts at constant
    # prices, its population; and its amounts worked out here (``check_worked_out``): the official debt and the IMF's estimate,
    # the four quarters' GDP, interest, the levels, the current account and trade in yuan. The Ministry of Finance's and the
    # World Bank's figures from the program's own files, read here on their own: no check asks them anything.
    "cn_yields": ["--no-label", "--na:cn", "-s:2006", "--y:3m,6m,1,2,3,5,7,10,30,i5,i7,i10", "--no-debt", "--no-gdp", "--no-interest"],
    "cn_policy": ["--no-label", "--na:cn", "-s:1996", "--po:target", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "cn_spreads": ["--no-label", "--na:cn", "-s:2006", "--y:2,10,30", "--sp:10-2,30-10", "--no-debt", "--no-gdp", "--no-interest"],
    "cn_prices": ["--no-label", "--na:cn", "-s:1986", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_cn_prices": ["--no-label", "--na:cn", "-s:2010", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "cn_constant": ["--no-label", "--gdp", "--debt", "--na:cn", "-s:1992", "--constant", "--no-yield"],
    "daily_cn_constant": ["--no-label", "--gdp", "--debt", "--na:cn", "-s:1992", "--constant", "--no-yield", "--daily"],
    "cn_population": ["--no-label", "--na:cn", "-s:1960", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "cn_amounts": ["--no-label", "--gdp", "--debt", "--agg:gross,imf", "--interest", "--na:cn", "-s:1992", "--no-yield"],
    "cn_amounts_levels": ["--no-label", "--debt:fm", "--interest", "--na:cn", "-s:2002", "--no-yield"],
    "cn_amounts_current": ["--no-label", "--na:cn", "-s:2005", "--pay", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "cn_amounts_trade": ["--no-label", "--na:cn", "-s:2005", "--pay:trade", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    # 14.3: Mexico's: its yields, the bonds' worked out here from Banco de México's prices a coupon at a time, the auctions'
    # months before them, and the days left out for a wrong price, by the rule worked out here; its rates; its prices, the IMF's
    # scaled before 1969; its amounts at constant prices, its population; and its amounts worked out here (``check_worked_out``):
    # the federal debt before general government's, GDP by the year and then four quarters', twelve months' interest from the
    # sums since January, the levels, the current account and trade in pesos, at Banco de México's rate before FRED's.
    "mx_yields": ["--no-label", "--na:mx", "-s:1978", "--y:1m,3m,6m,1,2,3,5,10,20,30,r10,r20,r30,t5,i5,i10,i20,i30", "--no-debt", "--no-gdp", "--no-interest"],
    "mx_policy": ["--no-label", "--na:mx", "-s:1998", "--po:target,market", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "mx_mortgage": ["--no-label", "--na:us,mx", "-s:2004", "--mo:15", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "mx_spreads": ["--no-label", "--na:mx", "-s:2001", "--y:3m,1,10", "--sp:10-1,10-3m", "--no-debt", "--no-gdp", "--no-interest"],
    "mx_prices": ["--no-label", "--na:mx", "-s:1957", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_mx_prices": ["--no-label", "--na:mx", "-s:1965", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "mx_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:mx", "-s:1957", "--constant", "--no-yield"],
    "daily_mx_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:mx", "-s:1957", "--constant", "--no-yield", "--daily"],
    "mx_population": ["--no-label", "--na:mx", "-s:1960", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "mx_amounts": ["--no-label", "--gdp", "--debt", "--agg:gross,public", "--interest", "--na:mx", "-s:1950", "--no-yield"],
    "mx_amounts_levels": ["--no-label", "--debt:fp", "--interest", "--na:mx", "-s:1977", "--no-yield"],
    "mx_amounts_current": ["--no-label", "--na:mx", "-s:1979", "--pay", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "mx_amounts_trade": ["--no-label", "--na:mx", "-s:1979", "--pay:trade", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    # 14.3: South Africa's: its two yields, the bill's missing month, less the target and less later inflation; its policy rate in
    # three parts from 1983-12-12 and the money market rate; its prime rate at the months' ends to 2001-08 and by the day after,
    # worked out here from the policy rate and held against the IMF's month ends, plain and less a margin; its spread; its prices
    # from 1922; its amounts at constant prices, its population; and its amounts worked out here (``check_worked_out``): both
    # debts, GDP with the older series brought to the newer's level, the interest by fiscal years and by twelve months, the current
    # account and trade in rand, at the OECD's monthly rate before 1980.
    "za_yields": ["--no-label", "--na:za", "-s:1957", "--y:3m,10,t10,i10", "--no-debt", "--no-gdp", "--no-interest"],
    "za_policy": ["--no-label", "--na:za", "-s:1976", "--po:target,market", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "za_prime": ["--no-label", "--na:za", "-s:1957", "--mo", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "za_prime_margin": ["--no-label", "--na:za", "-s:2001", "--za:prime:-0.5", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "za_spreads": ["--no-label", "--na:za", "-s:1957", "--y:3m,10", "--sp", "--no-debt", "--no-gdp", "--no-interest"],
    "za_prices": ["--no-label", "--na:za", "-s:1922", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_za_prices": ["--no-label", "--na:za", "-s:1922", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "za_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:za", "-s:1946", "--constant", "--no-yield"],
    "daily_za_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:za", "-s:1946", "--constant", "--no-yield", "--daily"],
    "za_population": ["--no-label", "--na:za", "-s:1960", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "za_amounts": ["--no-label", "--gdp", "--debt", "--agg:gross,general", "--interest", "--na:za", "-s:1946", "--no-yield"],
    "za_amounts_current": ["--no-label", "--na:za", "-s:1960", "--pay", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "za_amounts_trade": ["--no-label", "--na:za", "-s:1960", "--pay:trade", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    # 14.3: Brazil's: its eight yields, each day's bond picked here from the lines of its Treasury's whole file, two less later
    # inflation; its spreads, broken where the 1- and 2-year have no bond; its target for the Selic and the Selic; its home loans
    # beside India's; its prices; its amounts at constant prices, its population; and its amounts worked out here
    # (``check_worked_out``): both debts, GDP by its central bank's months and then the IMF's quarters, the interest, the levels,
    # the states' and municipalities' by subtraction, the current account and trade in reais.
    "br_yields": ["--no-label", "--na:br", "-s:2004", "--y:1,2,5,10,r5,r10,r20,r30,i5,i10", "--no-debt", "--no-gdp", "--no-interest"],
    "br_spreads": ["--no-label", "--na:br", "-s:2004", "--y:1,2,5,10,r10", "--sp:10-2,10-1,10-r10", "--no-debt", "--no-gdp", "--no-interest"],
    "br_policy": ["--no-label", "--na:br", "-s:1990", "--po:target,market", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "br_mortgage": ["--no-label", "--na:in,br", "-s:2010", "--mo:new", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "br_prices": ["--no-label", "--na:br", "-s:1990", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_br_prices": ["--no-label", "--na:br", "-s:1990", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "br_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:br", "-s:1995", "--constant", "--no-yield"],
    "daily_br_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:br", "-s:1995", "--constant", "--no-yield", "--daily"],
    "br_population": ["--no-label", "--na:br", "-s:1960", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "br_amounts": ["--no-label", "--gdp", "--debt", "--agg:gross,bcb", "--interest", "--na:br", "-s:1990", "--no-yield"],
    "br_amounts_levels": ["--no-label", "--debt:fp", "--interest", "--na:br", "-s:2005", "--no-yield"],
    "br_amounts_current": ["--no-label", "--na:br", "-s:1990", "--pay", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "br_amounts_trade": ["--no-label", "--na:br", "-s:1990", "--pay:trade", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    # 14.3: Switzerland's: its eight yields, the 10-year of three sources, and four less later inflation; its spreads; its policy
    # rate's three parts; its five mortgage rates, beside the UK's; its prices; its amounts at constant prices, its population; and
    # its amounts worked out here (``check_worked_out``): the debt by year ends and then quarters, GDP by the IMF's years and then
    # Eurostat's quarters, the interest, the levels, two of them together, the current account and trade.
    "ch_yields": ["--no-label", "--na:ch", "-s:1955", "--y:1,2,3,5,7,10,20,30,i5,i7,i10,i20", "--no-debt", "--no-gdp", "--no-interest"],
    "ch_spreads": ["--no-label", "--na:ch", "-s:1986", "--y:2,10,30", "--sp:10-2,30-10", "--no-debt", "--no-gdp", "--no-interest"],
    "ch_policy": ["--no-label", "--na:ch", "-s:1940", "--po:target", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "ch_mortgage": ["--no-label", "--na:gb,ch", "-s:1980", "--mo:var,2f,3f,5f,10f", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "ch_prices": ["--no-label", "--na:ch", "-s:1950", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_ch_prices": ["--no-label", "--na:ch", "-s:1950", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "ch_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:ch", "-s:1980", "--constant", "--no-yield"],
    "daily_ch_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:ch", "-s:1980", "--constant", "--no-yield", "--daily"],
    "ch_population": ["--no-label", "--na:ch", "-s:1960", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "ch_amounts": ["--no-label", "--gdp", "--debt", "--interest", "--na:ch", "-s:1980", "--no-yield"],
    "ch_amounts_levels": ["--no-label", "--debt:fpm", "--interest", "--na:ch", "-s:1990", "--no-yield"],
    "ch_amounts_levels_n": ["--no-label", "--debt:fn", "--interest", "--na:ch", "-s:1990", "--no-yield"],
    "ch_amounts_current": ["--no-label", "--na:ch", "-s:1980", "--pay", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "ch_amounts_trade": ["--no-label", "--na:ch", "-s:1980", "--pay:trade", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    # 14.3: Sweden's: its bills and bonds, less its target and less later inflation; its spreads; its policy rate's three parts and
    # SWESTR; its three mortgage rates; its prices; its amounts at constant prices, its population; and its amounts worked out here
    # (``check_worked_out``): the debt by the ECB's year end and Eurostat's quarters, GDP by the IMF's years and then Eurostat's
    # quarters, the interest, the levels, the current account and trade.
    "se_yields": ["--no-label", "--na:se", "-s:1983", "--y:1m,3m,6m,2,5,7,10,t5,t7,i5,i7,i10", "--no-debt", "--no-gdp", "--no-interest"],
    "se_target": ["--no-label", "--na:se", "-s:1990", "--y:10,t10", "--no-debt", "--no-gdp", "--no-interest"],
    "se_spreads": ["--no-label", "--na:se", "-s:1983", "--y:3m,2,10", "--sp:10-2,10-3m", "--no-debt", "--no-gdp", "--no-interest"],
    "se_policy": ["--no-label", "--na:se", "-s:1900", "--po:target", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "se_market": ["--no-label", "--na:se", "-s:2021", "--po:market", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "se_mortgage": ["--no-label", "--na:se", "-s:2000", "--mo:var,1-5,5-10", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "se_prices": ["--no-label", "--na:se", "-s:1950", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_se_prices": ["--no-label", "--na:se", "-s:1950", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "se_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:se", "-s:1980", "--constant", "--no-yield"],
    "daily_se_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:se", "-s:1980", "--constant", "--no-yield", "--daily"],
    "se_population": ["--no-label", "--na:se", "-s:1990", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "se_amounts": ["--no-label", "--gdp", "--debt", "--interest", "--na:se", "-s:1980", "--no-yield"],
    "se_amounts_levels": ["--no-label", "--debt:fm", "--interest", "--na:se", "-s:1990", "--no-yield"],
    "se_amounts_current": ["--no-label", "--na:se", "-s:1980", "--pay", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "se_amounts_trade": ["--no-label", "--na:se", "-s:1980", "--pay:trade", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    # 14.3: New Zealand's: its two yields by the month, less its target and less later inflation; its spread; its policy rate's two
    # parts and its money market rate; its prices by the quarter; its amounts at constant prices, its population; and its amounts
    # worked out here (``check_worked_out``): the BIS's debt, GDP by the IMF's years and then its quarters, the interest and the
    # levels by the fiscal year, the current account and trade in its dollars.
    "nz_yields": ["--no-label", "--na:nz", "-s:1970", "--y:3m,10,t10,i10", "--no-debt", "--no-gdp", "--no-interest"],
    "nz_spreads": ["--no-label", "--na:nz", "-s:1978", "--y:3m,10", "--sp", "--no-debt", "--no-gdp", "--no-interest"],
    "nz_policy": ["--no-label", "--na:nz", "-s:1984", "--po:target,market", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "nz_prices": ["--no-label", "--na:nz", "-s:1920", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_nz_prices": ["--no-label", "--na:nz", "-s:1920", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "nz_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:nz", "-s:1980", "--constant", "--no-yield"],
    "daily_nz_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:nz", "-s:1980", "--constant", "--no-yield", "--daily"],
    "nz_population": ["--no-label", "--na:nz", "-s:1960", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "nz_amounts": ["--no-label", "--gdp", "--debt", "--interest", "--na:nz", "-s:1980", "--no-yield"],
    "nz_amounts_levels": ["--no-label", "--debt:fm", "--interest", "--na:nz", "-s:1970", "--no-yield"],
    "nz_amounts_current": ["--no-label", "--na:nz", "-s:1990", "--pay", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "nz_amounts_trade": ["--no-label", "--na:nz", "-s:1990", "--pay:trade", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    # 14.3: Iceland's: its real 10-year and its stopped 5-year, less its target and less later inflation; the one less the other, typed;
    # its policy rate and its overnight rate; its prices from 1939; its amounts at constant prices, its population; and its amounts worked
    # out here: debt by the IMF's years and then Statistics Iceland's, GDP and interest by years and then by four quarters, the levels,
    # the current account and trade.
    "is_yields": ["--no-label", "--na:is", "-s:1990", "--y:5,r10,t5,i5", "--no-debt", "--no-gdp", "--no-interest"],
    "is_spreads": ["--no-label", "--na:is", "-s:1990", "--y:5,r10", "--sp:5-r10", "--no-debt", "--no-gdp", "--no-interest"],
    "is_policy": ["--no-label", "--na:is", "-s:1997", "--po:target,market", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "is_prices": ["--no-label", "--na:is", "-s:1938", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_is_prices": ["--no-label", "--na:is", "-s:1938", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "is_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:is", "-s:1980", "--constant", "--no-yield"],
    "daily_is_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:is", "-s:1980", "--constant", "--no-yield", "--daily"],
    "is_population": ["--no-label", "--na:is", "-s:1960", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "is_amounts": ["--no-label", "--gdp", "--debt", "--interest", "--na:is", "-s:1980", "--no-yield"],
    "is_amounts_levels": ["--no-label", "--debt:fm", "--interest", "--na:is", "-s:1995", "--no-yield"],
    "is_amounts_current": ["--no-label", "--na:is", "-s:1990", "--pay", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "is_amounts_trade": ["--no-label", "--na:is", "-s:1990", "--pay:trade", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    # 14.3: the European Union's: its members' average 10-year, less the euro area's target and less later inflation, its years to come at
    # that target; the euro area's policy rate and overnight rate; its prices from 1999-12;
    # its amounts at constant prices, its population; and its amounts worked out here: debt by the ECB's year ends and then Eurostat's
    # quarters, GDP, interest by years and then by four quarters, the three levels, the current account and trade with the world outside it.
    "eu_yields": ["--no-label", "--na:eu", "-s:2000", "--y:10,t10,i10", "--no-debt", "--no-gdp", "--no-interest"],
    "eu_policy": ["--no-label", "--na:eu", "-s:1998", "--po:target,market", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "eu_prices": ["--no-label", "--na:eu", "-s:1999", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_eu_prices": ["--no-label", "--na:eu", "-s:1999", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "eu_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:eu", "-s:1995", "--constant", "--no-yield"],
    "daily_eu_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:eu", "-s:1995", "--constant", "--no-yield", "--daily"],
    "eu_population": ["--no-label", "--na:eu", "-s:1995", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "eu_amounts": ["--no-label", "--gdp", "--debt", "--interest", "--na:eu", "-s:1995", "--no-yield"],
    "eu_amounts_levels": ["--no-label", "--debt:fpm", "--interest", "--na:eu", "-s:1995", "--no-yield"],
    "eu_amounts_rest": ["--no-label", "--debt:n", "--interest", "--na:eu", "-s:1995", "--no-yield"],
    "eu_amounts_current": ["--no-label", "--na:eu", "-s:1998", "--pay", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "eu_amounts_trade": ["--no-label", "--na:eu", "-s:1998", "--pay:trade", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    # 14.3: Poland's, Czechia's, Hungary's and Romania's: every yield, less its target and less later inflation, Hungary's month ends and Romania's
    # months of its 10-year before their days; the policy rate, Poland's in two, and the overnight rate by the month and then the day; the mortgage
    # rates, Poland's of 1 to 5 years from 2021-05; the prices, the BIS's or FRED's before Eurostat's; at constant prices; the population; the amounts
    # worked out here (``ce_amounts``), Hungary's debt before 1995 the BIS's, their levels, the current account and trade; the spreads; in złotys and in dollars.
    "pl_yields": ["--no-label", "--na:pl", "-s:2000", "--y:10,t10,i10", "--no-debt", "--no-gdp", "--no-interest"],
    "pl_policy": ["--no-label", "--na:pl", "-s:1990", "--po:target,market", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "pl_mortgage": ["--no-label", "--na:pl", "-s:2000", "--mo:var,1-5", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "pl_prices": ["--no-label", "--na:pl", "-s:1980", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_pl_prices": ["--no-label", "--na:pl", "-s:1980", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "pl_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:pl", "-s:1980", "--constant", "--no-yield"],
    "daily_pl_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:pl", "-s:1980", "--constant", "--no-yield", "--daily"],
    "pl_population": ["--no-label", "--na:pl", "-s:1995", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "pl_amounts": ["--no-label", "--gdp", "--debt", "--interest", "--na:pl", "-s:1980", "--no-yield"],
    "pl_amounts_levels": ["--no-label", "--debt:fm", "--interest", "--na:pl", "-s:1995", "--no-yield"],
    "pl_amounts_current": ["--no-label", "--na:pl", "-s:1990", "--pay", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "pl_amounts_trade": ["--no-label", "--na:pl", "-s:1990", "--pay:trade", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "cz_yields": ["--no-label", "--na:cz", "-s:2000", "--y:10,t10,i10", "--no-debt", "--no-gdp", "--no-interest"],
    "cz_policy": ["--no-label", "--na:cz", "-s:1990", "--po:target,market", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "cz_mortgage": ["--no-label", "--na:cz", "-s:2000", "--mo:var,1-5,5-10,over10", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "cz_prices": ["--no-label", "--na:cz", "-s:1980", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_cz_prices": ["--no-label", "--na:cz", "-s:1980", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "cz_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:cz", "-s:1994", "--constant", "--no-yield"],
    "daily_cz_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:cz", "-s:1994", "--constant", "--no-yield", "--daily"],
    "cz_population": ["--no-label", "--na:cz", "-s:1995", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "cz_amounts": ["--no-label", "--gdp", "--debt", "--interest", "--na:cz", "-s:1994", "--no-yield"],
    "cz_amounts_levels": ["--no-label", "--debt:fm", "--interest", "--na:cz", "-s:1995", "--no-yield"],
    "cz_amounts_current": ["--no-label", "--na:cz", "-s:1990", "--pay", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "cz_amounts_trade": ["--no-label", "--na:cz", "-s:1990", "--pay:trade", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "hu_yields": ["--no-label", "--na:hu", "-s:1996", "--y:3m,6m,1,3,5,10,20,t5,t10,t20,i5,i10,i20", "--no-debt", "--no-gdp", "--no-interest"],
    "hu_policy": ["--no-label", "--na:hu", "-s:1985", "--po:target,market", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "hu_mortgage": ["--no-label", "--na:hu", "-s:2000", "--mo:var,1-5,5-10,over10", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "hu_prices": ["--no-label", "--na:hu", "-s:1980", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_hu_prices": ["--no-label", "--na:hu", "-s:1980", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "hu_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:hu", "-s:1969", "--constant", "--no-yield"],
    "daily_hu_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:hu", "-s:1969", "--constant", "--no-yield", "--daily"],
    "hu_population": ["--no-label", "--na:hu", "-s:1995", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "hu_amounts": ["--no-label", "--gdp", "--debt", "--interest", "--na:hu", "-s:1969", "--no-yield"],
    "hu_amounts_levels": ["--no-label", "--debt:fm", "--interest", "--na:hu", "-s:1995", "--no-yield"],
    "hu_amounts_current": ["--no-label", "--na:hu", "-s:1990", "--pay", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "hu_amounts_trade": ["--no-label", "--na:hu", "-s:1990", "--pay:trade", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "ro_yields": ["--no-label", "--na:ro", "-s:2005", "--y:6m,1,3,5,10,t5,t10,i5,i10", "--no-debt", "--no-gdp", "--no-interest"],
    "ro_policy": ["--no-label", "--na:ro", "-s:1998", "--po:target,market", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "ro_mortgage": ["--no-label", "--na:ro", "-s:2000", "--mo:var,1-5", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "ro_prices": ["--no-label", "--na:ro", "-s:1980", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "daily_ro_prices": ["--no-label", "--na:ro", "-s:1980", "--inf", "--cpi", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "ro_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:ro", "-s:1980", "--constant", "--no-yield"],
    "daily_ro_constant": ["--no-label", "--gdp", "--debt", "--interest", "--na:ro", "-s:1980", "--constant", "--no-yield", "--daily"],
    "ro_population": ["--no-label", "--na:ro", "-s:1995", "--pop", "--no-yield", "--no-debt", "--no-gdp", "--no-interest", "--daily"],
    "ro_amounts": ["--no-label", "--gdp", "--debt", "--interest", "--na:ro", "-s:1980", "--no-yield"],
    "ro_amounts_levels": ["--no-label", "--debt:fm", "--interest", "--na:ro", "-s:1995", "--no-yield"],
    "ro_amounts_current": ["--no-label", "--na:ro", "-s:1990", "--pay", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "ro_amounts_trade": ["--no-label", "--na:ro", "-s:1990", "--pay:trade", "--no-yield", "--no-debt", "--no-gdp", "--no-interest"],
    "hu_spreads": ["--no-label", "--na:hu", "-s:1996", "--y:3m,3,10", "--sp:10-3m,10-3", "--no-debt", "--no-gdp", "--no-interest"],
    "ro_spreads": ["--no-label", "--na:ro", "-s:2005", "--y:6m,3,10", "--sp:10-3,10-6m", "--no-debt", "--no-gdp", "--no-interest"],
    "four_master": ["--no-label", "--na:us,pl,cz,hu,ro", "-s:1995", "--gdp", "--debt", "--no-yield", "--master:pln"],
    "four_master_usd": ["--no-label", "--na:pl,cz,hu,ro", "-s:1980", "--gdp", "--interest", "--no-yield", "--master:usd"],
}


# ---------------------------------------------------------------------------
# Sources, read on their own
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Source:
    """One source a curve is drawn from, as published (or as built into the program)."""

    name: str
    read: Callable[[], pd.Series]
    monthly: bool = False  # matched within its month (the program dates monthly rates by the month's first day)
    carry_days: int | None = DAILY_CARRY_DAYS  # longest carry allowed after one of its observations; None: no limit


def _clean(values: pd.Series) -> pd.Series:
    values = pd.to_numeric(values, errors="coerce").dropna()
    values.index = pd.DatetimeIndex(values.index).normalize()
    return values.sort_index()


def fred(series_id: str, **kwargs) -> Source:
    def read() -> pd.Series:
        # FRED's whole series, not its bake and recent part (``us_data.fred_series``), which the drawing reads.
        frame = http.fetch_fred_csv(series_id)
        return _clean(frame.set_index(frame.columns[0])[series_id])

    return Source(f"FRED {series_id}", read, **kwargs)


def valet(code: str, **kwargs) -> Source:
    # Valet's whole series, not its bake and recent part (``boc_valet_series``), which the drawing reads.
    return Source(f"Valet {code}", lambda: _clean(cdn_data.valet_download(code)), **kwargs)


def valet_group(group: str, code: str, **kwargs) -> Source:
    # The group whole, from the date the drawing reads it from, not its bake and recent part (``boc_valet_group``).
    return Source(f"Valet {code}", lambda: _clean(cdn_data.valet_group_download(group, cdn_data.BOC_START_DATE)[code]), **kwargs)


def iadb(code: str, **kwargs) -> Source:
    # The database's whole series, not its bake and recent part (``iadb_series``), which the drawing reads.
    return Source(f"Bank of England {code}", lambda: _clean(uk_data.iadb_download(code)), **kwargs)


def webstat(key: str, **kwargs) -> Source:
    # Webstat's whole series (9.14), not its bake and recent part (``euro_data.webstat_series``), which the drawing reads.
    return Source(f"Webstat {key}", lambda: _clean(euro_data.webstat_download(key)), **kwargs)


def bde(code: str, **kwargs) -> Source:
    # The Banco de España's whole table (9.25), not its bake and recent part (``euro_data.bde_series``), which the
    # drawing reads.
    return Source(f"Banco de España {code}", lambda: _clean(euro_data.bde_download((code,))[code].dropna()), **kwargs)


def bpstat(series_id: str, **kwargs) -> Source:
    # BPstat's whole series (9.13), not its bake and recent part (``euro_data.bpstat_series``), which the drawing reads.
    return Source(f"BPstat {series_id}", lambda: _clean(euro_data.bpstat_download(series_id)), **kwargs)


# Banco de México's series (batch 14.3), written out here, not taken from ``mx_data``: a term's bill, or its bond's days left,
# clean price and coupon; the auctions' monthly means before 2003-05-16; the unit the real bonds are paid in; the rest.
MX_BILLS = {"1-Month": "SF45470", "3-Month": "SF45471", "6-Month": "SF45472", "1-Year": "SF45473", "2-Year": "SF349889"}
MX_BONDS = {
    "3-Year": ("SF45427", "SF45448", "SF45475"), "5-Year": ("SF45428", "SF45450", "SF45476"), "10-Year": ("SF45430", "SF45454", "SF45478"),
    "20-Year": ("SF45431", "SF45456", "SF45479"), "30-Year": ("SF60720", "SF60721", "SF60723"), "10-Year Real": ("SF45432", "SF45458", "SF45480"),
    "20-Year Real": ("SF50761", "SF50765", "SF50763"), "30-Year Real": ("SF50762", "SF50767", "SF50764"),
}
MX_MONTHS = {"1-Month": "SF282", "3-Month": "SF3338", "6-Month": "SF3270", "1-Year": "SF3367", "3-Year": "SF17990", "5-Year": "SF18608", "10-Year": "SF30057"}
MX_DAILY_FROM = pd.Timestamp("2003-05-16")
MX_OTHERS = ("SP68257", "SF61745", "SF331451", "SF43773", "SF43426", "SP1", "SG72", "SF63528")


@functools.cache
def _sie_whole() -> dict[str, pd.Series]:
    """Every series read of Banco de México's, whole, in three requests, not their bakes and recent parts (``banxico_data.sie_series``), which the drawing reads."""
    ids = sorted({*MX_BILLS.values(), *MX_MONTHS.values(), *MX_OTHERS, *(code for bond in MX_BONDS.values() for code in bond)})
    found: dict[str, pd.Series] = {}
    for first in range(0, len(ids), 20):
        found |= banxico_data.sie_download(tuple(ids[first : first + 20]))
    return found


def sie(code: str, **kwargs) -> Source:
    return Source(f"Banco de México {code}", lambda: _clean(_sie_whole()[code]), **kwargs)


@functools.cache
def mx_bond_yield(column: str) -> pd.Series:
    """A Mexican bond's yield worked out here from its price, in percent to 4 decimals: every coupon still to come (182/360 of its rate, 182 days apart) and the face value discounted one by one, less the interest accrued, met by Newton's steps."""
    days, clean, coupon = (_clean(_sie_whole()[code]) for code in MX_BONDS[column])
    table = pd.concat([days, clean, coupon], axis=1, keys=["days", "clean", "coupon"]).dropna()
    price = table["clean"] / _clean(_sie_whole()["SP68257"]).reindex(table.index) if column.endswith("Real") else table["clean"]
    left, paid = table["days"].to_numpy(), table["coupon"].to_numpy() * 182 / 360
    first = (left - 1) % 182 + 1  # days to the next coupon
    dues = first[:, None] + 182.0 * np.arange(int(left.max() // 182) + 1)[None, :]
    flows = np.where(dues <= left[:, None], paid[:, None] + np.where(dues == left[:, None], 100.0, 0.0), 0.0)
    accrued = paid * (182 - first) / 182
    rate = np.full(len(table), 0.04)  # of one 182-day period
    for _ in range(50):
        worth = flows * (1 + rate[:, None]) ** (-dues / 182)
        rate += (worth.sum(axis=1) - accrued - price.to_numpy()) / (worth * dues / 182).sum(axis=1) * (1 + rate)
    return pd.Series(np.round(rate * 360 / 182 * 100, 4), index=table.index)


@functools.cache
def mx_wrong_days() -> dict[str, set[pd.Timestamp]]:
    """The days each fixed-rate bond's price is taken as wrong, worked out here: its yield a quarter point or more from the day before's and the day after's, both above or both below, and another term's less than 0.05 that way."""
    terms = [column for column in MX_BONDS if not column.endswith("Real")]
    apart: dict[str, dict[pd.Timestamp, float]] = {}
    for column in terms:
        values = mx_bond_yield(column)
        steps = {}
        for at in range(1, len(values) - 1):
            before, after = values.iloc[at] - values.iloc[at - 1], values.iloc[at] - values.iloc[at + 1]
            steps[values.index[at]] = min(before, after) if before > 0 and after > 0 else max(before, after) if before < 0 and after < 0 else 0.0
        steps |= {values.index[0]: 0.0, values.index[-1]: 0.0}
        apart[column] = steps
    found = {}
    for column in terms:
        found[column] = {
            day for day, off in apart[column].items()
            if abs(off) >= 0.25 and any((apart[other][day] if off > 0 else -apart[other][day]) < 0.05 for other in terms if other != column and day in apart[other])
        }
    return found


def bundesbank(column: str, frequency: str, **kwargs) -> Source:
    key = de_data.DE_YIELD_SERIES[column]
    name = f"Bundesbank {key}, {'end of month' if frequency == 'M' else 'daily'}"
    # The Bundesbank's whole series, not its bake and recent part (``de_data.bundesbank_series``), which the drawing reads.
    flow, series = de_data.BUNDESBANK_TERM_STRUCTURE_FLOW, de_data.term_structure_key(column, frequency)
    return Source(name, lambda: _clean(de_data.bundesbank_download(flow, series)), **kwargs)


def ecb(flow: str, key: str, unit: str, **kwargs) -> Source:
    # The ECB's whole series, not its bake and recent part (``de_data.ecb_series``), which the drawing reads. Asked
    # with every other of its flow, in one request (54.33), which the cases share: the ECB is slow to answer any.
    def read() -> pd.Series:
        keys = [other for each, other, _unit in ecb_baked_series().values() if each == flow]
        for tries_left in range(5, -1, -1):  # as the bake does: a request that hangs is made again (``bake._ecb_by_flow``)
            try:
                return _clean(de_data.ecb_download_together(flow, keys, unit, timeout=ECB_BAKE_TIMEOUT_SECONDS)[key])
            except Exception as failure:  # noqa: BLE001 - the last one is raised
                if not tries_left or not http.may_pass(failure):
                    raise
                http.ask_again(ECB_HOST)
        raise AssertionError("the last try returns or raises")

    return Source(f"ECB {flow}.{key}", read, **kwargs)


def statcan(table: str, vector: str, name: str, **kwargs) -> Source:
    # The table's ZIP, whole, not the vector's bake (``rates.cdn_mortgage_history``), which the drawing reads.
    return Source(f"StatCan {table} ({name})", lambda: _clean(cdn_data.statcan_download(table)[vector]), **kwargs)


def built_in(name: str, rows: list, **kwargs) -> Source:
    """History built into the program (baked or transcribed), as ``joins.embedded_frame`` reads it."""

    def read() -> pd.Series:
        frame = embedded_frame(rows, "value")
        return _clean(frame["value"]) if frame is not None else pd.Series(dtype=float)

    return Source(f"built in: {name}", read, **kwargs)


def built_in_cdn_yield(column: str) -> Source:
    return Source(
        "built in: Bank of Canada PDF tables 1919-2000",
        lambda: _clean(build_cdn_hist_yields()[column]) if column in build_cdn_hist_yields().columns else pd.Series(dtype=float),
        carry_days=MONTHLY_CARRY_DAYS,
    )


@functools.cache
def uk_curve_points(name: str) -> pd.DataFrame:
    """One of the Bank of England's spot curves ("REAL", "NOMINAL", "SWAPS") as its two files give it, whole, a column a maturity: not the bake and recent part (``uk_curves.curve_series``), and nothing made of it."""
    curve = replace(getattr(uk_curves, name), made=lambda spot, _terms: spot)
    whole = pd.concat([uk_curves.curve_archive(curve), uk_curves.curve_latest(curve)]).sort_index()
    return whole.loc[~whole.index.duplicated()]  # kept answers of two days may share a month


def uk_par_yield(years: int) -> pd.Series:
    """The coupon, paid in halves, at which a gilt of ``years`` years is worth 100 on the nominal curve (50.4), found here a day at a time by pricing two gilts and the line between: not by ``uk_curves.par_yields``' sum."""
    found = {}
    for day, row in uk_curve_points("NOMINAL").iterrows():
        points = {float(time): value for time, value in row.items() if value == value}
        if float(years) not in points:
            continue
        if 0.5 not in points:  # the line through the next two; with no 1-year either, the next point's for both
            points[0.5] = 2 * points[1.0] - points[1.5] if 1.0 in points else points[1.5]
        points.setdefault(1.0, points[1.5])
        today = [math.exp(-half / 2 * points[half / 2] / 100) for half in range(1, 2 * years + 1)]
        price = [sum(coupon / 2 * worth for worth in today) + 100 * today[-1] for coupon in (0.0, 10.0)]
        found[day] = round(10.0 * (100 - price[0]) / (price[1] - price[0]), 4)
    return pd.Series(found, dtype=float)


# The UK's terms that are monthly averages before the curve's days (50.6), each from the day its own are drawn.
UK_DAYS_FROM = {"10-Year": "1979-01-02", "20-Year": "1992-02-11"}


def uk_curve_term(column: str) -> Source:
    """A yield of the Bank of England's curves: a real one as published, a nominal one or a swap's rate worked out here again (50.4)."""
    if column in uk_curves.UK_REAL_TERMS:
        years = uk_curves.UK_REAL_TERMS[column]
        return Source(f"Bank of England real spot curve, {years} years", lambda: _clean(uk_curve_points("REAL")[years]))
    if column in uk_curves.UK_PAR_TERMS:
        years = uk_curves.UK_PAR_TERMS[column]
        return Source(f"Bank of England nominal spot curve, the par yield of {years} years", lambda: _clean(uk_par_yield(years)).loc[UK_DAYS_FROM.get(column) :])
    months = uk_curves.UK_SWAP_TERMS[column]
    return Source(f"Bank of England curve of overnight index swaps, {months} months",
                  lambda: _clean(uk_curve_points("SWAPS")[months].map(lambda rate: round((math.exp(rate / 100 * months / 12) - 1) * 1200 / months, 4))))


def uk_bills() -> Source:
    """The UK's 3-month before 2009: what 100 less the discount of 91 days earns on its cost in a year, by the month's last day."""

    def read() -> pd.Series:
        discount = _clean(uk_data.iadb_download(uk_data.UK_BILLS_SERIES)).loc[:"2008-12-31"]
        costs = 100 - discount * 91 / 365
        return ((100 / costs - 1) * 100 * 365 / 91).round(4).set_axis(discount.index + pd.offsets.MonthEnd(0))

    return Source(f"Bank of England {uk_data.UK_BILLS_SERIES}, as a yield", read, carry_days=MONTHLY_CARRY_DAYS)


def uk_months(column: str) -> pd.Series:
    """The published monthly averages of a term before its days are drawn, to the month before the one they begin in (50.6)."""
    values = _clean(embedded_frame(uk_data._YIELD_HISTORY[column], "value")["value"])
    return values.loc[values.index < pd.Timestamp(UK_DAYS_FROM[column]).replace(day=1)]


def uk_spread_by_months(first: str, second: str) -> pd.Series:
    """Two of the UK's yields, one less the other, in the months either is monthly (50.4): each month's average less its average, or its end less its end, on its last day, where the 3-month's bills are one of them, the other's average where the month has no more; from the sources whole."""
    histories = {column: uk_months(column) for column in UK_DAYS_FROM} | {"3-Month": uk_bills().read()}
    monthly, days = {}, {}
    for column in (first, second):
        days[column] = uk_curve_term(column).read()
        monthly[column] = {day.to_period("M"): value for day, value in histories.get(column, pd.Series(dtype=float)).items()}
    by_ends = "3-Month" in (first, second)
    found = {}
    for month in sorted(set(monthly[first]) | set(monthly[second])):
        sides = []
        for column in (first, second):
            inside = [value for day, value in days[column].loc[month.start_time : month.end_time].items()] if month not in monthly[column] else [monthly[column][month]]
            alone = month in monthly[first] and month in monthly[second]
            sides.append(None if not inside else inside[-1] if by_ends and not alone and month in monthly.get("3-Month", {}) else sum(inside) / len(inside))
        if None not in sides:
            found[month.end_time.normalize() if by_ends else month.start_time] = sides[0] - sides[1]
    return pd.Series(found, index=pd.DatetimeIndex(list(found)), dtype=float)


def de_real_term(column: str) -> Source:
    """A German real yield worked out here again, a day at a time, from each bond's whole answer: the same rule, not ``de_data.real_yield_at``."""
    years = de_data.DE_REAL_TERMS[column]

    def read() -> pd.Series:
        bonds = {isin: _clean(de_data.bundesbank_download(de_data.DE_LINKED_BOND_FLOW, de_data.linked_bond_key(isin))) for isin in de_data.DE_LINKED_BONDS}
        table = pd.DataFrame(bonds).sort_index().ffill(limit=3)
        values: dict[pd.Timestamp, float] = {}
        for day, row in table.iterrows():
            points = sorted(
                ((de_data.DE_LINKED_BONDS[isin].redeemed - day).days / 365.25, value)
                for isin, value in row.items() if pd.notna(value) and (de_data.DE_LINKED_BONDS[isin].redeemed - day).days / 365.25 >= 1.0
            )
            below = [point for point in points if point[0] <= years]
            above = [point for point in points if point[0] >= years]
            if below and above:
                (low, first), (high, second) = below[-1], above[0]
                values[day] = first if high == low else first + (second - first) * (years - low) / (high - low)
        return pd.Series(values, dtype=float)

    return Source(f"between the inflation-linked bonds, {years:g} years", read)


# The euro area's nations after Germany (batch 14.3): FRED's copy of the OECD's 10-year, and, where a nation's reaches
# back before it (decision 178: Italy's), Eurostat's convergence-criterion yield and the OECD's first month, before which
# it is drawn; written out here, not taken from the program's ``euro_data``.
EURO_YIELDS = {
    "fr": ("IRLTLT01FRM156N", None),
    "it": ("IRLTLT01ITM156N", ("IT", pd.Timestamp("1991-03-01"))),
    "es": ("IRLTLT01ESM156N", None),
    "nl": ("IRLTLT01NLM156N", None),
    "ie": ("IRLTLT01IEM156N", None),
    "no": ("IRLTLT01NOM156N", None),  # decision 215
    "kr": ("IRLTLT01KRM156N", None),  # decision 260: no euro nation, but its 10-year the OECD's as theirs
}
# India's 10-year (decision 264): the OECD's, before its first month the IMF's from the first it is drawn from, and before that
# the Reserve Bank of India's month-end one, whose other terms are drawn throughout (written out here, not taken from
# ``in_data``).
IN_YIELDS = ("INDIRLTLT01STM", "INTGSBINM193N", pd.Timestamp("2005-01-01"), pd.Timestamp("2011-12-01"))
IN_RBI_TERMS = {f"{years}-Year": f"YIELD.{years}Y" for years in (1, 2, 3, 5, 7, 10, 20, 30)}


def baked_file(folder: str, code: str, whose: str, **kwargs) -> Source:
    """A series only the daily job may ask its source for, from the file that job bakes, read here on its own."""
    def read() -> pd.Series:
        frame = pd.read_csv(ROOT / "ratesplot" / "data" / folder / f"{code}.csv", comment="#", index_col=0, parse_dates=True)
        return _clean(frame.iloc[:, 0])

    return Source(f"{whose} {code} (baked)", read, **kwargs)


def rbi(code: str, **kwargs) -> Source:
    """One of the Reserve Bank of India's series (``baked_file``)."""
    return baked_file("rbi", code, "Reserve Bank of India", **kwargs)


# China's (decisions 271 and 272), written out here, not taken from ``cn_data``: the ministry's terms by their files' names, and
# the first day of what the BIS gives as its policy rate, the loan prime rate.
CN_TERMS = {"3-Month": "3M", "6-Month": "6M", **{f"{years}-Year": f"{years}Y" for years in (1, 2, 3, 5, 7, 10, 30)}}


def mofcn(code: str, **kwargs) -> Source:
    """One of China's Ministry of Finance's series (``baked_file``)."""
    return baked_file("mofcn", code, "Ministry of Finance of China", **kwargs)


# The nations whose 10-year is Eurostat's convergence-criterion yield alone (decision 210: Finland's; 212: Denmark's; 14.3: the
# European Union's, Poland's and Czechia's), by Eurostat's code.
EUROSTAT_YIELDS = {"fi": "FI", "dk": "DK", "eu": "EU27_2020", "pl": "PL", "cz": "CZ"}
# Portugal's daily yields since 9.13: BPstat's series of each term (written out here, not taken from ``euro_data``).
BPSTAT_YIELDS = {
    "pt": {"2-Year": "12099454", "3-Year": "12099455", "5-Year": "12099457", "7-Year": "12099458", "10-Year": "12099459"},
}
# France's daily yields since 9.14: Webstat's series of each term, and the first day of the 10-year's (measured
# 2026-11-24), before which the OECD's monthly 10-year (``EURO_YIELDS``) is drawn (written out here, not taken from
# ``euro_data``).
WEBSTAT_YIELDS = {
    "fr": {column: f"FM.D.FR.EUR.FR2.BB.FRMOYTEC{column.split('-')[0]}.HSTA"
           for column in ("1-Year", "2-Year", "3-Year", "5-Year", "7-Year", "10-Year", "20-Year", "30-Year")},
}
WEBSTAT_DAILY_FROM = pd.Timestamp("2004-11-03")
# Spain's daily yields since 9.25: the Banco de España's series of each term in its table ti_1_3, and the first day the
# 10-year's is drawn from (its one figure of 1989-07-18 left out), before which the OECD's monthly 10-year
# (``EURO_YIELDS``) is drawn (written out here, not taken from ``euro_data``).
BDE_YIELDS = {
    "es": {"3-Year": "D_G0B1F0ZN", "5-Year": "D_G0B1F0ZO", "10-Year": "D_G0B1F0ZP"},
}
BDE_DAILY_FROM = pd.Timestamp("1991-11-11")


def eurostat_yield(geo: str, **kwargs) -> Source:
    """Eurostat's convergence-criterion yield (``irt_lt_mcby_m``), its whole answer, not the program's bake; each month dated by its first day."""

    def read() -> pd.Series:
        values = de_data.parse_jsonstat(de_data.eurostat_download("irt_lt_mcby_m", geo=geo), "MCBY", "int_rt")
        values.index = pd.DatetimeIndex(values.index).to_period("M").to_timestamp()
        return _clean(values)

    return Source(f"Eurostat irt_lt_mcby_m {geo}", read, **kwargs)


# Japan (batch 14.3, decision 190): the Ministry's column of each term, written out here, not taken from ``jp_data``;
# each source asked whole through the program's own downloaders, not the bake and recent part the drawing reads.
JP_MOF_COLUMNS = {"1-Year": "1Y", "2-Year": "2Y", "3-Year": "3Y", "5-Year": "5Y", "7-Year": "7Y", "10-Year": "10Y",
                  "20-Year": "20Y", "30-Year": "30Y"}
JP_CALL_DAILY_FROM = pd.Timestamp("1998-01-01")
JP_CALL_UNCOLLATERALIZED_FROM = pd.Timestamp("1985-07-01")


@functools.cache
def _mof_whole() -> pd.DataFrame:
    """The Ministry's two files whole (``jp_data.mof_download``), read once for every term."""
    return jp_data.mof_download(None)


def mof(column: str, **kwargs) -> Source:
    code = JP_MOF_COLUMNS[column]
    return Source(f"Ministry of Finance JGB {code}", lambda: _clean(_mof_whole()[code]), **kwargs)


def boj(db: str, code: str, **kwargs) -> Source:
    return Source(f"Bank of Japan {db} {code}", lambda: _clean(jp_data.boj_download(db, [code])[code]), **kwargs)


def imf_jp_cpi(**kwargs) -> Source:
    return Source("IMF JPN.CPI._T.IX.M", lambda: _clean(imf_data.imf_monthly_download("JPN.CPI._T.IX.M")), **kwargs)


def jp_call_rate() -> list[Source]:
    """Japan's call rate (its policy rate and its overnight rate, decision 190): daily from 1998-01-05, the monthly averages before."""
    return [
        boj("FM01", "STRDCLUCON"),
        within(boj("FM02", "STRACLUCON", monthly=True, carry_days=MONTHLY_CARRY_DAYS), "Bank of Japan STRACLUCON before 1998-01",
               start=JP_CALL_UNCOLLATERALIZED_FROM, end=JP_CALL_DAILY_FROM),
        within(boj("FM02", "STRACLCOON", monthly=True, carry_days=MONTHLY_CARRY_DAYS), "Bank of Japan STRACLCOON before 1985-07",
               end=JP_CALL_UNCOLLATERALIZED_FROM),
    ]


# Australia (batch 14.3, decision 195): the Reserve Bank's series of each term, written out here, not taken from
# ``au_data``; its table CSVs asked whole, its old .xls history read from its bake (built into the program).
AU_RBA_DAILY = {"2-Year": "FCMYGBAG2D", "3-Year": "FCMYGBAG3D", "5-Year": "FCMYGBAG5D", "10-Year": "FCMYGBAG10D"}
AU_DAILY_FROM = pd.Timestamp("1995-01-03")


@functools.cache
def _rba_whole(table: str) -> pd.DataFrame:
    """One of the Reserve Bank's table CSVs whole (``au_data.rba_download``), read once for every series."""
    return au_data.rba_download(table)


def rba(table: str, code: str, **kwargs) -> Source:
    return Source(f"Reserve Bank of Australia {table.upper()} {code}", lambda: _clean(_rba_whole(table)[code]), **kwargs)


def rba_history(code: str, **kwargs) -> Source:
    return Source(f"built in: the Reserve Bank's old history {code}", lambda: _clean(baked.read_series("rbahist", code)), **kwargs)


def abs_whole(flow: str, key: str) -> pd.Series:
    """One ABS data API series asked whole (``au_data.abs_download``)."""
    return _clean(au_data.abs_download(flow, key)[f"{flow.split(',')[0]}.{key}"])


def au_price_source() -> Source:
    """Australia's consumer price index read on its own: the ABS's quarterly and monthly indexes asked whole, joined by the program's own rule (``au_data.with_quarterly_index``)."""
    return Source("ABS CPI quarterly (scaled, held for its months) and monthly",
                  lambda: au_data.with_quarterly_index(abs_whole("CPI,1.1.0", "1.10001.10.50.Q"), abs_whole("CPI,2.0.0", "1.10001.10.50.M")))


# Denmark's official and overnight rates (batch 14.3, decision 212): Statistics Denmark's series, each with the days it
# is drawn on, written out here, not taken from ``dk_data``; its table asked whole, once.
DK_CERTIFICATES_FROM = pd.Timestamp("1992-04-01")
DK_DESTR_FROM = pd.Timestamp("2022-04-01")


@functools.cache
def _statbank_whole() -> pd.DataFrame:
    """Statistics Denmark's table of the rates whole (``dk_data.statbank_download``), read once for every series."""
    return dk_data.statbank_download(dk_data.STATBANK_SERIES_READ)


def statbank(code: str, **kwargs) -> Source:
    return Source(f"Statistics Denmark DNRENTD {code}", lambda: _clean(_statbank_whole()[code]), **kwargs)


# Norway's policy rate and mortgage rates (batch 14.3, decision 215): the BIS's series, with the first day of its deposit
# rate, and Statistics Norway's four bands by the table's codes, each written out here, not taken from ``no_data``; each
# asked whole, once.
NO_DEPOSIT_FROM = pd.Timestamp("1993-06-11")
NO_SSB_BANDS = {"var": "10748.08", "1-3": "10748.10", "3-5": "10748.11", "over5": "10748.06"}


@functools.cache
def _bis_whole() -> pd.Series:
    """The BIS's daily policy rate of Norway whole (``bis_data.bis_download``), read once."""
    return bis_data.bis_download("D.NO")


@functools.cache
def _ssb_whole() -> pd.DataFrame:
    """Statistics Norway's table 10748, its four bands whole (``no_data.ssb_download``), read once for every band."""
    return no_data.ssb_download()


def bis_no(**kwargs) -> Source:
    return Source("BIS WS_CBPOL D.NO", lambda: _clean(_bis_whole()), **kwargs)


def ssb(term: str, **kwargs) -> Source:
    code = NO_SSB_BANDS[term]
    return Source(f"Statistics Norway {code}", lambda: _clean(_ssb_whole()[code]), **kwargs)


# South Korea's (batch 14.3, decision 260): the BIS's policy rate and the IMF's series asked whole, once each, their keys
# written out here, not taken from ``kr_data``.
@functools.cache
def _bis_kr_whole() -> pd.Series:
    """The BIS's daily policy rate of South Korea whole: its API's (``bis_data.bis_download``), or its bulk file's where the API fails, as it did from 2026-12-24."""
    try:
        return bis_data.bis_download("D.KR")
    except Exception as exc:
        print(f"  note: the BIS's API failed ({exc}); its bulk file read", file=sys.__stdout__)
        return bis_data.bis_bulk_download(["D.KR"])["D.KR"]


@functools.cache
def _imf_whole(flow: str, keys: tuple[str, ...]) -> pd.DataFrame:
    """A nation's ``keys`` of one of the IMF's dataflows, whole, in one request (``imf_data.imf_download``)."""
    return imf_data.imf_download(flow, list(keys))


# India's (batch 14.3, decision 264), as South Korea's, written out here, not taken from ``in_data``.
IN_REPO_FROM = pd.Timestamp("2001-04-03")


@functools.cache
def _bis_in_whole() -> pd.Series:
    """The BIS's daily policy rate of India whole: its API's, or its bulk file's where the API fails."""
    try:
        return bis_data.bis_download("D.IN")
    except Exception as exc:
        print(f"  note: the BIS's API failed ({exc}); its bulk file read", file=sys.__stdout__)
        return bis_data.bis_bulk_download(["D.IN"])["D.IN"]


def imf_in_cpi(**kwargs) -> Source:
    return Source("IMF IND.CPI._T.IX.M", lambda: _clean(imf_data.imf_monthly_download("IND.CPI._T.IX.M")), **kwargs)


@functools.cache
def in_amounts() -> dict[str, pd.Series]:
    """India's right-axis curves in rupees, by the words that end or make up their names, each worked out here on its own from the sources' whole answers.

    Debt: the BIS's at face value on FRED, billions, each quarter at its last
    day. GDP: four quarters' sums, the newer series' (millions) from its first
    whole year, 2005-Q1, before it the older one's (rupees) over 1.0391. The
    balance of payments: the IMF's dollars, each quarter times the mean rupees
    per dollar over it (FRED's daily rate), four quarters added up. Interest
    and the levels: the Reserve Bank of India's fiscal years at 31 March, the
    levels' interest from the total's first.
    """
    def ends(code: str, unit: float) -> pd.Series:
        values = fred(code).read() * unit
        return values.set_axis(values.index.to_period("Q").end_time.normalize())

    def four(quarters: pd.Series) -> pd.Series:
        rows = quarters.sort_index()
        return pd.Series([rows.iloc[at - 3 : at + 1].sum() for at in range(3, len(rows))], index=rows.index[3:])

    newer, older = four(ends("NGDPNSAXDCINQ", 1e6)), four(ends("INDGDPNQDSMEI", 1.0)) / 1.0391
    found = {
        "Indian General Government Debt (face value)": ends("QINGANXDCA", 1e9),
        "TTM Nominal GDP": pd.concat([older.loc[:"2004-12-31"], newer.loc["2005-03-31":]]),
        "TTM Interest Paid": rbi("INTEREST.GENERAL").read(),
        **{f"{name} TTM Interest Paid": rbi(f"INTEREST.{code}").read().loc["1997-03-31":] for name, code in (("Central", "CENTRE"), ("State", "STATES"))},
        **{f"{name} Indian Public Debt": rbi(f"DEBT.{code}").read() for name, code in (("Central", "CENTRE"), ("State", "STATES"))},
    }
    flows = _imf_whole("IMF.STA,BOP", tuple(f"IND.{side}.{item}.USD.Q" for side in ("CD_T", "DB_T") for item in ("GS", "IN1", "IN2")))
    daily = fred("DEXINUS").read()
    rate = pd.Series([daily.loc[quarter.start_time : quarter.end_time].mean() for quarter in pd.PeriodIndex(flows.index, freq="Q")], index=flows.index)
    for side, whole, trade in (("CD_T", "TTM Current Account Credits", "TTM Exports"), ("DB_T", "TTM Current Account Debits", "TTM Imports")):
        found[whole] = four(sum(flows[f"IND.{side}.{item}.USD.Q"] for item in ("GS", "IN1", "IN2")) * rate)
        found[trade] = four(flows[f"IND.{side}.GS.USD.Q"] * rate)
    return found


# China's (batch 14.3, decisions 271 and 272), written out here, not taken from ``cn_data``.
@functools.cache
def _bis_cn_whole() -> pd.Series:
    """The BIS's daily lending rate of China whole: its API's, or its bulk file's where the API fails."""
    try:
        return bis_data.bis_download("D.CN")
    except Exception as exc:
        print(f"  note: the BIS's API failed ({exc}); its bulk file read", file=sys.__stdout__)
        return bis_data.bis_bulk_download(["D.CN"])["D.CN"]


def imf_cn_cpi(**kwargs) -> Source:
    """The IMF's index of China's consumer prices, July 2020 as the National Bureau of Statistics had it: 0.6 % over June's."""
    def read() -> pd.Series:
        values = _clean(imf_data.imf_monthly_download("CHN.CPI._T.SRP_IX.M")).copy()
        if abs(values["2020-07-01"] / values["2020-06-01"] - 1.006) > 0.005:
            values["2020-07-01"] = values["2020-06-01"] * 1.006
        return values

    return Source("IMF CHN.CPI._T.SRP_IX.M", read, **kwargs)


@functools.cache
def cn_amounts() -> dict[str, pd.Series]:
    """China's right-axis curves in yuan, by the words that end or make up their names, each worked out here on its own from the sources' whole answers and the two files only the daily job writes.

    Debt: the central government's (the World Bank's, the ends of 2022 and of
    2026-Q2 the ministry's) and local governments' wherever both have the
    quarter's end; the IMF's estimate the BIS's on FRED, billions. GDP: four
    quarters' sums of the IMF's. Interest: the central and the local general
    budget's (the IMF's to 2021, the statistical yearbook's after, 10^8 yuan)
    and, from 2018, local governments' special debt's; the levels from the
    same. The balance of payments: the IMF's dollars, each quarter times the
    mean yuan per dollar over it (FRED's daily rate), four quarters added up.
    """
    def ends(code: str, unit: float) -> pd.Series:
        values = fred(code).read() * unit
        return values.set_axis(values.index.to_period("Q").end_time.normalize())

    def four(quarters: pd.Series) -> pd.Series:
        rows = quarters.sort_index()
        return pd.Series([rows.iloc[at - 3 : at + 1].sum() for at in range(3, len(rows))], index=rows.index[3:])

    central = baked_file("qpsd", "CHN.DP.DOD.DECT.CR.CG", "World Bank").read()
    for day, value in (("2022-12-31", 258_692.76e8), ("2026-06-30", 43_926.2e9)):
        if pd.Timestamp(day) not in central.index:
            central[pd.Timestamp(day)] = value
    central, local, special = central.sort_index(), mofcn("DEBT.LOCAL").read(), mofcn("INTEREST.LOCAL.SPECIAL").read()
    paid = _imf_whole("IMF.STA,GFS_SOO", ("CHN.S1311B.G2M.G24_T.XDC.A", "CHN.S1313MIXED.G2M.G24_T.XDC.A"))
    later = {"S1311B": (6567.60, 7000.06, 7623.19, 8255.46), "S1313MIXED": (4849.77, 4916.68, 5316.11, 5315.95)}
    budgets = {}
    for sector, figures in later.items():
        values = _clean(paid[f"CHN.{sector}.G2M.G24_T.XDC.A"])
        years = pd.Series({pd.Timestamp(2022 + at, 12, 31): figure * 1e8 for at, figure in enumerate(figures)})
        budgets[sector] = pd.concat([values, years.loc[years.index > values.index[-1]]]).loc[lambda each: each > 0]
    general, own = (budgets["S1311B"] + budgets["S1313MIXED"]).dropna().loc["2005":], budgets["S1313MIXED"]
    found = {
        "Chinese General Government Debt (official)": (central + local).dropna(),
        "Chinese General Government Debt (IMF estimate)": ends("QCNGANXDCA", 1e9),
        "TTM Nominal GDP": four(_clean(_imf_whole("IMF.STA,QNEA", ("CHN.B1GQ.V.NSA.XDC.Q",))["CHN.B1GQ.V.NSA.XDC.Q"])),
        "TTM Interest Paid": (general + special).dropna(),
        "TTM General Budget Interest (pre-2018)": general.loc[:"2018-12-31"],
        "Central Chinese Public Debt": central, "Local Chinese Public Debt": local,
        "Central TTM Interest Paid": budgets["S1311B"], "Local TTM Interest Paid": (own + special).dropna(),
    }
    flows = _imf_whole("IMF.STA,BOP", tuple(f"CHN.{side}.{item}.USD.Q" for side in ("CD_T", "DB_T") for item in ("GS", "IN1", "IN2")))
    daily = fred("DEXCHUS").read()
    rate = pd.Series([daily.loc[quarter.start_time : quarter.end_time].mean() for quarter in pd.PeriodIndex(flows.index, freq="Q")], index=flows.index)
    for side, whole, trade in (("CD_T", "TTM Current Account Credits", "TTM Exports"), ("DB_T", "TTM Current Account Debits", "TTM Imports")):
        found[whole] = four(sum(flows[f"CHN.{side}.{item}.USD.Q"] for item in ("GS", "IN1", "IN2")) * rate)
        found[trade] = four(flows[f"CHN.{side}.GS.USD.Q"] * rate)
    return found


def mx_price_source(**kwargs) -> Source:
    """Mexico's index of consumer prices (batch 14.3): Banco de México's copy, and before its first month the IMF's times the ratio of the two in that month."""
    def read() -> pd.Series:
        own, older = _clean(_sie_whole()["SP1"]), _clean(imf_data.imf_monthly_download("MEX.CPI._T.SRP_IX.M"))
        return pd.concat([older.loc[older.index < own.index[0]] / older[own.index[0]] * own.iloc[0], own])

    return Source("Banco de México SP1, the IMF's MEX.CPI._T.SRP_IX.M before 1969", read, **kwargs)


@functools.cache
def mx_amounts() -> dict[str, pd.Series]:
    """Mexico's right-axis curves in pesos (batch 14.3), by their names, each worked out here on its own from the sources' whole answers, the World Bank's from the file the daily job writes.

    Debt: general government's, the World Bank's; the federal government's,
    the BIS's on FRED (billions), to the first of those. GDP: the IMF's
    yearly figures to 1992, then four quarters' sums. Federal interest over
    twelve months: the year's sum so far, and the last year's whole less its
    sum to the same month. The states' and municipalities': the two together,
    from 2008. The balance of payments: the IMF's dollars, each quarter times
    the mean pesos per dollar over it, FRED's daily rate from its first day,
    Banco de México's before.
    """
    def four(quarters: pd.Series) -> pd.Series:
        rows = quarters.sort_index()
        return pd.Series([rows.iloc[at - 3 : at + 1].sum() for at in range(3, len(rows))], index=rows.index[3:])

    general = baked_file("qpsd", "MEX.DP.DOD.DECT.CR.GG", "World Bank").read()
    federal = fred("QMXGANXDCA").read() * 1e9
    federal = federal.set_axis(federal.index.to_period("Q").end_time.normalize())
    quarters = four(_clean(_imf_whole("IMF.STA,QNEA", ("MEX.B1GQ.V.NSA.XDC.Q",))["MEX.B1GQ.V.NSA.XDC.Q"]))
    years = _clean(_imf_whole("IMF.FAD,GDD", ("MEX.B1GQ_V_XDC.A",))["MEX.B1GQ_V_XDC.A"])
    so_far = _clean(_sie_whole()["SG72"])
    interest = {}
    for month, value in so_far.items():
        if month.month == 12:
            interest[month] = value
        elif month.year > so_far.index[0].year:
            interest[month] = value + so_far[pd.Timestamp(month.year - 1, 12, 1)] - so_far[month - pd.DateOffset(years=1)]
    interest = pd.Series({month + pd.offsets.MonthEnd(0): value * 1e6 for month, value in interest.items()})
    states = _imf_whole("IMF.STA,GFS_SOO", ("MEX.S1312MIXED.G2M.G24_T.XDC.A", "MEX.S1313MIXED.G2M.G24_T.XDC.A"))
    found = {
        "Mexican Public Sector Debt (incl. Pemex, state banks)": baked_file("qpsd", "MEX.DP.DOD.DECT.CR.PS", "World Bank").read(),
        "Mexican General Government Debt": general, "Mexican Federal Debt (pre-2008)": federal.loc[: general.index[0]],
        "TTM Nominal GDP": pd.concat([years.loc[:"1992"], quarters]), "TTM Federal Interest Paid": interest,
        "Federal Mexican Public Debt": federal, "State & Municipal Mexican Public Debt": baked_file("qpsd", "MEX.DP.DOD.DECT.CR.BC", "World Bank").read(),
        "Federal TTM Interest Paid": interest, "State & Municipal TTM Interest Paid": (states.iloc[:, 0] + states.iloc[:, 1]).dropna().loc["2008":],
    }
    flows = _imf_whole("IMF.STA,BOP", tuple(f"MEX.{side}.{item}.USD.Q" for side in ("CD_T", "DB_T") for item in ("GS", "IN1", "IN2")))
    newer, older = fred("DEXMXUS").read(), _clean(_sie_whole()["SF63528"])
    daily = pd.concat([older.loc[older.index < newer.index[0]], newer])
    rate = pd.Series([daily.loc[quarter.start_time : quarter.end_time].mean() for quarter in pd.PeriodIndex(flows.index, freq="Q")], index=flows.index)
    for side, whole, trade in (("CD_T", "TTM Current Account Credits", "TTM Exports"), ("DB_T", "TTM Current Account Debits", "TTM Imports")):
        found[whole] = four(sum(flows[f"MEX.{side}.{item}.USD.Q"] for item in ("GS", "IN1", "IN2")) * rate)
        found[trade] = four(flows[f"MEX.{side}.GS.USD.Q"] * rate)
    return found


# South Africa's (batch 14.3), written out here, not taken from ``za_data``: the days its policy rate is drawn from and its parts
# begin, the prime rate over it and the day it is worked out from, and the IMF's three rates' keys.
ZA_POLICY_PARTS = (("the Bank Rate", "1983-12-12", "1998-03-09"), ("the repo rate at auction", "1998-03-09", "1999-11-25"), ("the repo rate", "1999-11-25", None))
ZA_PRIME_FROM, ZA_PRIME_OVER = pd.Timestamp("2001-09-05"), 3.5
ZA_RATES = {"3-Month": "ZAF.GSTBILY_RT_PT_A_PT.M", "market": "ZAF.MMRT_RT_PT_A_PT.M", "prime": "ZAF.MFS162_RT_PT_A_PT.M"}


@functools.cache
def _bis_za_whole(flow: str, key: str) -> pd.Series:
    """A series of the BIS's of South Africa (or Switzerland, New Zealand, Iceland, Poland, Czechia, Hungary or Romania) whole: its API's, or its bulk file's where the API fails."""
    try:
        return bis_data.bis_download(key, flow=flow)
    except Exception as exc:
        print(f"  note: the BIS's API failed ({exc}); its bulk file read", file=sys.__stdout__)
        return bis_data.bis_bulk_download([key], flow)[key]


def imf_za_rate(what: str, **kwargs) -> Source:
    """One of the IMF's monthly rates of South Africa, each month dated by its last day."""
    return Source(f"IMF {ZA_RATES[what]}", lambda: _clean(_imf_whole("IMF.STA,MFS_IR", tuple(ZA_RATES.values()))[ZA_RATES[what]]), **kwargs)


def za_prime_by_day() -> pd.Series:
    """South Africa's prime lending rate worked out here: the policy rate plus 3.5 on each of its days from 2001-09-05; an error where one of the IMF's month ends since isn't that."""
    policy, months = _clean(_bis_za_whole("WS_CBPOL", "D.ZA")), imf_za_rate("prime").read()
    apart = [day for day, value in months.loc[ZA_PRIME_FROM:].items() if abs(value - policy.loc[:day].iloc[-1] - ZA_PRIME_OVER) > 1e-6]
    if apart:
        raise ValueError(f"the IMF's prime rate of South Africa is not the policy rate plus {ZA_PRIME_OVER:g} at {apart[0]:%Y-%m-%d}")
    return policy.loc[ZA_PRIME_FROM:] + ZA_PRIME_OVER


def bis_za_cpi(**kwargs) -> Source:
    return Source("BIS WS_LONG_CPI M.ZA.628", lambda: _clean(_bis_za_whole("WS_LONG_CPI", "M.ZA.628")), **kwargs)


@functools.cache
def za_amounts() -> dict[str, pd.Series]:
    """South Africa's right-axis curves in rand (batch 14.3), by their names, each worked out here on its own from the sources' whole answers, the World Bank's from the file the daily job writes.

    Debt: the national government's, the BIS's on FRED (billions); general
    government's, the World Bank's, from 2016-Q1. GDP: four quarters of the
    IMF's; before the end of 1993 four of the OECD's on FRED, times the
    IMF's four of 1993 over the OECD's. Interest: a fiscal year's at 31 March
    of the year after the one the IMF names it by, central government's to the
    one that began in 1989, budgetary central government's after; from 2005-03
    the months' last twelve, the IMF's to 2024-06 and then the National
    Treasury's, from the program's file of them. The balance of payments: the
    IMF's dollars, each quarter times the mean rand per dollar over it, FRED's
    daily rate from 1980, the OECD's monthly mean before.
    """
    def ends(code: str, unit: float) -> pd.Series:
        values = fred(code).read() * unit
        return values.set_axis(values.index.to_period("Q").end_time.normalize())

    def last(rows: pd.Series, count: int) -> pd.Series:
        rows = rows.sort_index()
        return pd.Series([rows.iloc[at - count + 1 : at + 1].sum() for at in range(count - 1, len(rows))], index=rows.index[count - 1 :])

    newer, older = _clean(_imf_whole("IMF.STA,QNEA", ("ZAF.B1GQ.V.NSA.XDC.Q",))["ZAF.B1GQ.V.NSA.XDC.Q"]), ends("ZAFGDPNQDSMEI", 1.0)
    level = sum(newer.loc["1993-01-01":"1993-12-31"]) / sum(older.loc["1993-01-01":"1993-12-31"])
    before = last(older, 4) * level
    years = _imf_whole("IMF.STA,GFS_SOO", ("ZAF.S1311B.G2M.G24_T.XDC.A", "ZAF.S1321.G2M.G24_T.XDC.A"))
    fiscal = {pd.Timestamp(day.year + 1, 3, 31): row.iloc[0 if day.year >= 1990 else 1] for day, row in years.iterrows()}
    paid = _clean(_imf_whole("IMF.STA,QGFS", ("ZAF.SSUC.S1311B.G24_TCB_XDC.M",))["ZAF.SSUC.S1311B.G24_TCB_XDC.M"])
    statements = baked_file("zatreasury", "ZAF.DEBT_SERVICE_COSTS", "National Treasury").read()
    months = last(pd.concat([paid, statements.loc[statements.index > paid.index[-1]]]), 12)
    interest = pd.Series({**{day: value for day, value in fiscal.items() if not months.index[0] <= day <= months.index[-1]}, **months.to_dict()}).dropna().sort_index()
    found = {
        "South African National Government Debt": ends("QZAGANXDCA", 1e9),
        "South African General Government Debt (every liability)": baked_file("qpsd", "ZAF.DP.DOD.DECT.CR.GG", "World Bank").read().loc["2016-03-31":],
        "TTM Nominal GDP": pd.concat([before.loc[:"1993-09-30"], last(newer, 4)]), "TTM National Government Interest Paid": interest,
    }
    flows = _imf_whole("IMF.STA,BOP", tuple(f"ZAF.{side}.{item}.USD.Q" for side in ("CD_T", "DB_T") for item in ("GS", "IN1", "IN2")))
    daily, monthly = fred("DEXSFUS").read(), fred("CCUSMA02ZAM618N").read()
    rate = pd.Series([(daily if quarter.year >= 1980 else monthly).loc[quarter.start_time : quarter.end_time].mean()
                      for quarter in pd.PeriodIndex(flows.index, freq="Q")], index=flows.index)
    for side, whole, trade in (("CD_T", "TTM Current Account Credits", "TTM Exports"), ("DB_T", "TTM Current Account Debits", "TTM Imports")):
        found[whole] = last(sum(flows[f"ZAF.{side}.{item}.USD.Q"] for item in ("GS", "IN1", "IN2")) * rate, 4)
        found[trade] = last(flows[f"ZAF.{side}.GS.USD.Q"] * rate, 4)
    return found


# Brazil's (batch 14.3), written out here, not taken from ``br_data`` or ``tesouro_data``: the first day anything but prices is
# drawn from; each term's kind of bond, and the years left wanted, least and most, in tenths, so that a limit is exact.
BR_FROM = pd.Timestamp("1995-01-01")
_BR_FIXED, _BR_COUPONS, _BR_REAL = "Tesouro Prefixado", "Tesouro Prefixado com Juros Semestrais", "Tesouro IPCA+ com Juros Semestrais"
BR_TERMS = {
    "1-Year": (_BR_FIXED, 10, 5, 16), "2-Year": (_BR_FIXED, 20, 15, 26), "5-Year": (_BR_COUPONS, 50, 30, 70), "10-Year": (_BR_COUPONS, 100, 68, 110),
    "5-Year Real": (_BR_REAL, 50, 30, 75), "10-Year Real": (_BR_REAL, 100, 65, 140), "20-Year Real": (_BR_REAL, 200, 160, 250), "30-Year Real": (_BR_REAL, 300, 250, 410),
}


@functools.cache
def _br_bonds() -> dict[tuple[str, str], list[tuple[datetime.date, int]]]:
    """Brazil's Treasury's whole file read here a line at a time: by kind of bond and day, each one's maturity and its two rates' sum in hundredths, so that nothing is rounded; none with a rate of 0.06 or less, nor the bond due 2021-01-01 before 2010-03-05."""
    def day_of(text: str) -> datetime.date:
        day, month, year = map(int, text.split("/"))
        return datetime.date(year, month, day)

    head, *lines = http.br_get(TESOURO_RATES_URL).content.decode("latin-1").splitlines()
    if not head.startswith("Tipo Titulo;Data Vencimento;Data Base;Taxa Compra Manha;Taxa Venda Manha"):
        raise ValueError("Brazil's Treasury gave no file of rates")
    found: dict[tuple[str, str], list[tuple[datetime.date, int]]] = {}
    for line in lines:
        kind, due, day, buying, selling, *_prices = line.split(";")
        rates_of = [round(float(text.replace(".", "").replace(",", ".")) * 100) for text in (buying, selling) if text]
        if len(rates_of) == 2 and min(rates_of) > 6 and not (kind == _BR_COUPONS and due == "01/01/2021" and day_of(day) < datetime.date(2010, 3, 5)):
            found.setdefault((kind, day), []).append((day_of(due), sum(rates_of)))
    return found


def br_yield(column: str) -> Source:
    """Brazil's yield of a term worked out here: each day the bond of its kind nearest the term, within its limits, the sooner due of two as near; the 10-year from 2007-01-17."""
    wanted_kind, wanted, least, most = BR_TERMS[column]

    def read() -> pd.Series:
        values = {}
        for (kind, text), bonds in _br_bonds().items():
            if kind == wanted_kind:
                day = datetime.date(int(text[6:]), int(text[3:5]), int(text[:2]))
                # In thousandths of a day, a tenth of a year of 365.25 days being 36,525 of them.
                near = [(abs((due - day).days * 1000 - wanted * 36_525), due, both) for due, both in bonds if least * 36_525 <= (due - day).days * 1000 <= most * 36_525]
                if near:
                    values[pd.Timestamp(day)] = min(near)[2] / 200
        found = pd.Series(values).sort_index()
        return found.loc["2007-01-17":] if column == "10-Year" else found

    return Source(f"the {column} worked out from Brazil's Treasury's file", read)


def bcb(code: str, **kwargs) -> Source:
    """A series of the Central Bank of Brazil's, whole, from 1995."""
    return Source(f"Central Bank of Brazil {code}", lambda: _clean(bcb_data.sgs_download(code)).loc[BR_FROM:], **kwargs)


def imf_br_cpi(**kwargs) -> Source:
    return Source("IMF BRA.CPI._T.IX.M from 1994-12", lambda: _clean(imf_data.imf_monthly_download("BRA.CPI._T.IX.M")).loc["1994-12-01":], **kwargs)


@functools.cache
def br_amounts() -> dict[str, pd.Series]:
    """Brazil's right-axis curves in reais (batch 14.3), by their names, each worked out here on its own from the sources' whole answers.

    Debt: the BIS's on FRED (billions), at each quarter's last day; its
    central bank's (millions), at each month's. GDP: twelve of the central
    bank's months from 1995 to 1996-11, then four of the IMF's quarters.
    Interest: four quarters of general government's. The levels: the bonds
    and loans of the federal government, and general government's less those;
    twelve months of the federal government's interest, and four quarters of
    general government's less its. The balance of payments: the IMF's
    dollars, each quarter times the mean reais per dollar over it on FRED.
    """
    def last(rows: pd.Series, count: int) -> pd.Series:
        rows = rows.sort_index()
        return pd.Series([rows.iloc[at - count + 1 : at + 1].sum() for at in range(count - 1, len(rows))], index=rows.index[count - 1 :])

    def month_ends(code: str) -> pd.Series:
        values = bcb(code).read() * 1e6
        return values.set_axis(values.index + pd.offsets.MonthEnd(0))

    debt = fred("QBRGANXDCA").read() * 1e9
    quarters = last(_clean(_imf_whole("IMF.STA,QNEA", ("BRA.B1GQ.V.NSA.XDC.Q",))["BRA.B1GQ.V.NSA.XDC.Q"]), 4)
    flows = _imf_whole("IMF.STA,QGFS", ("BRA.SOO.S13.G24_T_XDC.Q", "BRA.SOO.S1311B.G24_T_XDC.Q"))
    general, federal = (flows[f"BRA.SOO.{sector}.G24_T_XDC.Q"] for sector in ("S13", "S1311B"))
    months = _clean(_imf_whole("IMF.STA,QGFS", ("BRA.SOO.S1311B.G24_T_XDC.M",))["BRA.SOO.S1311B.G24_T_XDC.M"])
    owed = _imf_whole("IMF.STA,QGFS", tuple(f"BRA.BS.{sector}.{item}_L_SP_XDC.Q" for sector in ("S13", "S1321") for item in ("F3", "F4")))
    owed_by = {sector: (owed[f"BRA.BS.{sector}.F3_L_SP_XDC.Q"] + owed[f"BRA.BS.{sector}.F4_L_SP_XDC.Q"]).dropna() for sector in ("S13", "S1321")}
    found = {
        "Brazilian General Government Debt": debt.set_axis(debt.index.to_period("Q").end_time.normalize()),
        "Brazilian General Government Debt (central bank's measure)": month_ends("13761"),
        "TTM Nominal GDP": pd.concat([last(month_ends("4380"), 12).loc[:"1996-11-30"], quarters]), "TTM Interest Payable": last(general.dropna(), 4),
        "Federal Brazilian Public Debt": owed_by["S1321"], "State & Municipal Brazilian Public Debt": (owed_by["S13"] - owed_by["S1321"]).dropna(),
        "Federal TTM Interest Payable": last(months, 12), "State & Municipal TTM Interest Payable": last((general - federal).dropna(), 4),
    }
    payments = _imf_whole("IMF.STA,BOP", tuple(f"BRA.{side}.{item}.USD.Q" for side in ("CD_T", "DB_T") for item in ("GS", "IN1", "IN2"))).loc[BR_FROM:]
    daily = fred("DEXBZUS").read()
    rate = pd.Series([daily.loc[quarter.start_time : quarter.end_time].mean() for quarter in pd.PeriodIndex(payments.index, freq="Q")], index=payments.index)
    for side, whole, trade in (("CD_T", "TTM Current Account Credits", "TTM Exports"), ("DB_T", "TTM Current Account Debits", "TTM Imports")):
        found[whole] = last(sum(payments[f"BRA.{side}.{item}.USD.Q"] for item in ("GS", "IN1", "IN2")) * rate, 4)
        found[trade] = last(payments[f"BRA.{side}.GS.USD.Q"] * rate, 4)
    return found


# Switzerland's (batch 14.3), written out here, not taken from ``ch_data`` or ``snb_data``: the first day of the bank's yields, before
# which the OECD's months are drawn; the policy rate's parts; the bank's codes of the mortgage terms.
CH_DAILY_FROM, CH_RANGE_FROM, CH_OWN_FROM = pd.Timestamp("1988-01-04"), pd.Timestamp("2000-01-01"), pd.Timestamp("2019-06-13")
CH_MORTGAGES = {"var": "MV", "2f": "20", "3f": "30", "5f": "50", "10f": "10"}


def snb(code: str, **kwargs) -> Source:
    """One of the Swiss National Bank's series (``baked_file``)."""
    return baked_file("snb", code, "Swiss National Bank", **kwargs)


def imf_ch_cpi(**kwargs) -> Source:
    return Source("IMF CHE.CPI._T.IX.M", lambda: _clean(imf_data.imf_monthly_download("CHE.CPI._T.IX.M")), **kwargs)


@functools.cache
def ch_amounts() -> dict[str, pd.Series]:
    """Switzerland's right-axis curves in francs (batch 14.3), by their names, each worked out here on its own from the sources' whole answers and, for the balance of payments and the years of GDP, the files the daily job writes.

    Debt: the BIS's on FRED (billions), each December's to 2007, every
    quarter's since. GDP: the IMF's years to 1994, then four of Eurostat's
    quarters. Interest: four quarters of general government's, and of each
    level's. The levels' debts: their debt securities and loans at each year's
    end. The balance of payments: the bank's millions, its parts added up, four
    quarters.
    """
    def four(rows: pd.Series) -> pd.Series:
        rows = rows.sort_index()
        return pd.Series([rows.iloc[at - 3 : at + 1].sum() for at in range(3, len(rows))], index=rows.index[3:])

    def of_eurostat(dataset: str, unit: str, **chosen: str) -> pd.Series:
        return _clean(de_data.parse_jsonstat(de_data.eurostat_download(dataset, geo="CH"), unit, **chosen)) * 1e6

    debt = fred("QCHGANXDCA").read() * 1e9
    debt = debt.set_axis(debt.index.to_period("Q").end_time.normalize())
    years = baked_file("imf", "CHE.NGDP.A", "IMF").read()
    owed = _imf_whole("IMF.STA,GFS_BS", tuple(f"CHE.{sector}.BS.{item}_L_SP.XDC.A" for sector in ("S1311", "S1312MIXED", "S1313MIXED") for item in ("F3", "F4")))
    debts = [owed[f"CHE.{sector}.BS.F3_L_SP.XDC.A"].dropna() + owed[f"CHE.{sector}.BS.F4_L_SP.XDC.A"].dropna() for sector in ("S1311", "S1312MIXED", "S1313MIXED")]
    paid = [of_eurostat("gov_10q_ggnfa", "MIO_NAC", sector=sector) for sector in ("S1311", "S1312", "S1313")]
    found = {
        "Swiss General Government Debt": debt[[day.month == 12 or day.year > 2007 for day in debt.index]],
        "TTM Nominal GDP": pd.concat([years.loc[:"1994-12-31"], four(of_eurostat("namq_10_gdp", "CP_MNAC"))]),
        "TTM Interest Payable": four(of_eurostat("gov_10q_ggnfa", "MIO_NAC", sector="S13")),
    }
    for name, at in (("Federal", (0,)), ("Cantonal", (1,)), ("Municipal", (2,)), ("Cantonal & Municipal", (1, 2))):
        found[f"{name} Swiss Public Debt"] = sum(debts[each] for each in at)
        found[f"{name} TTM Interest Payable"] = four(sum(paid[each] for each in at))
    for side, whole, trade in (("E", "TTM Current Account Credits", "TTM Exports"), ("A", "TTM Current Account Debits", "TTM Imports")):
        parts = {part: snb(f"bopcurrq.{part}.{side}").read() * 1e6 for part in ("T0", "T4", "T7", "T9")}
        found[whole], found[trade] = four(sum(parts.values())), four(parts["T0"] + parts["T4"])
    return found


# New Zealand's (batch 14.3), written out here, not taken from ``nz_data``: the IMF's two rates' keys, the first day of the
# Official Cash Rate, the month its money market rate is drawn from and the first day of its prices.
NZ_RATES = {"3-Month": "NZL.GSTBILY_RT_PT_A_PT.M", "market": "NZL.MMRT_RT_PT_A_PT.M"}
NZ_OCR_FROM, NZ_MARKET_FROM, NZ_PRICES_FROM = pd.Timestamp("1999-03-17"), pd.Timestamp("1999-03-01"), pd.Timestamp("1925-07-01")


def imf_nz_rate(what: str, **kwargs) -> Source:
    """One of the IMF's two monthly rates of New Zealand, each month dated by its last day; its 0 for a month of the money market rate, a blank, left out."""
    def read() -> pd.Series:
        values = _clean(_imf_whole("IMF.STA,MFS_IR", tuple(NZ_RATES.values()))[NZ_RATES[what]])
        return values.loc[values != 0] if what == "market" else values

    return Source(f"IMF {NZ_RATES[what]}", read, **kwargs)


def imf_nz_cpi(**kwargs) -> Source:
    """New Zealand's consumer price index: each quarter's figure put at the first day of each of its three months, from 1925-07."""
    def read() -> pd.Series:
        quarters = _clean(_imf_whole("IMF.STA,CPI", ("NZL.CPI._T.IX.Q",))["NZL.CPI._T.IX.Q"])
        months = {pd.Timestamp(day.year, month, 1): value for day, value in quarters.items() for month in range(3 * ((day.month - 1) // 3) + 1, 3 * ((day.month - 1) // 3) + 4)}
        return pd.Series(months).sort_index().loc[NZ_PRICES_FROM:]

    return Source("IMF NZL.CPI._T.IX.Q, held for its months", read, **kwargs)


@functools.cache
def nz_amounts() -> dict[str, pd.Series]:
    """New Zealand's right-axis curves in its dollars (batch 14.3), by their names, each worked out here on its own from the sources' whole answers and, for the years of GDP, the file the daily job writes.

    Debt: the BIS's on FRED, billions, each quarter at its last day. GDP: the
    IMF's years to 1987, then four of its quarters. Interest and the levels, by
    the IMF: each year at 30 June, 31 March to 1989; the whole's own from 2009,
    before it the two levels' together from 2001; central government's from
    1990 to 2000 its budgetary part's. The balance of payments: the IMF's
    dollars, each quarter times the mean over it of each day's New Zealand
    dollars per U.S. dollar (one over FRED's), four quarters added up.
    """
    def four(rows: pd.Series) -> pd.Series:
        rows = rows.sort_index()
        return pd.Series([rows.iloc[at - 3 : at + 1].sum() for at in range(3, len(rows))], index=rows.index[3:])

    def yearly(flow: str, key: str) -> dict[int, float]:
        keys = NZ_INTEREST if "SOO" in flow else NZ_DEBTS
        return {day.year: value for day, value in _clean(_imf_whole(flow, keys)[key]).items()}

    def dated(years: dict[int, float]) -> pd.Series:
        return pd.Series({pd.Timestamp(f"{year}-06-30" if year >= 1990 else f"{year}-03-31"): value for year, value in sorted(years.items())})

    debt = fred("QNZGANXDCA").read() * 1e9
    whole, central, budgetary, local = (yearly("IMF.STA,GFS_SOO", key) for key in NZ_INTEREST)
    found = {
        "New Zealand General Government Debt": debt.set_axis(debt.index.to_period("Q").end_time.normalize()),
        "TTM Nominal GDP": pd.concat([baked_file("imf", "NZL.NGDP.A", "IMF").read().loc[:"1987-12-31"], four(_clean(_imf_whole("IMF.STA,QNEA", ("NZL.B1GQ.V.NSA.XDC.Q",))["NZL.B1GQ.V.NSA.XDC.Q"]))]),
        "TTM Interest Payable": dated({**{year: central[year] + local[year] for year in range(2001, 2009) if year in central and year in local}, **whole}),
        "Central TTM Interest Payable": dated({**{year: value for year, value in budgetary.items() if 1990 <= year <= 2000}, **central}),
        "Local TTM Interest Payable": dated({year: value for year, value in local.items() if year >= 1992}),
    }
    for name, sector in (("Central", "S1321"), ("Local", "S1313MIXED")):
        bonds, loans = (yearly("IMF.STA,GFS_BS", f"NZL.{sector}.BS.{item}_L_SP.XDC.A") for item in ("F3", "F4"))
        found[f"{name} New Zealand Public Debt"] = dated({year: bonds[year] + loans[year] for year in bonds if year in loans})
    flows = _imf_whole("IMF.STA,BOP", tuple(f"NZL.{side}.{item}.USD.Q" for side in ("CD_T", "DB_T") for item in ("GS", "IN1", "IN2")))
    daily = 1.0 / fred("DEXUSNZ").read()
    rate = pd.Series([daily.loc[quarter.start_time : quarter.end_time].mean() for quarter in pd.PeriodIndex(flows.index, freq="Q")], index=flows.index)
    for side, both, trade in (("CD_T", "TTM Current Account Credits", "TTM Exports"), ("DB_T", "TTM Current Account Debits", "TTM Imports")):
        found[both] = four(sum(flows[f"NZL.{side}.{item}.USD.Q"] for item in ("GS", "IN1", "IN2")) * rate)
        found[trade] = four(flows[f"NZL.{side}.GS.USD.Q"] * rate)
    return found


NZ_INTEREST = tuple(f"NZL.{sector}.G2M.G24_T.XDC.A" for sector in ("S13", "S1321", "S1311B", "S1313MIXED"))
NZ_DEBTS = tuple(f"NZL.{sector}.BS.{item}_L_SP.XDC.A" for sector in ("S1321", "S1313MIXED") for item in ("F3", "F4"))


# Iceland's (batch 14.3), written out here, not taken from ``is_data``: the months of its real yield the IMF misprints, drawn from
# the OECD's copy, and the one left out.
IS_MISPRINTS = tuple(pd.Timestamp(day) for day in ("1992-05-01", "1995-05-01", "1995-06-01", "1995-07-01", "1995-08-01", "1995-09-01", "1995-10-01"))
IS_LEFT_OUT = pd.Timestamp("2025-10-01")


def imf_is_real(**kwargs) -> Source:
    """The yield of Iceland's index-linked bonds, the IMF's, each month dated by its first day; its seven months 3 points too high the OECD's on FRED."""
    def read() -> pd.Series:
        values = _clean(_imf_whole("IMF.STA,MFS_IR", ("ISL.S13BOND_RT_PT_A_PT.M",))["ISL.S13BOND_RT_PT_A_PT.M"])
        values = values.set_axis([pd.Timestamp(day.year, day.month, 1) for day in values.index]).drop(IS_LEFT_OUT)
        copy = fred("IRLTLT01ISM156N").read()
        for day in IS_MISPRINTS:
            values[day] = copy[day]
        return values

    return Source("IMF ISL.S13BOND_RT_PT_A_PT.M, its misprints FRED IRLTLT01ISM156N's", read, **kwargs)


def bis_is_cpi(**kwargs) -> Source:
    """Iceland's consumer price index, monthly, the BIS's."""
    return Source("BIS WS_LONG_CPI M.IS.628", lambda: _clean(_bis_za_whole(bis_data.BIS_PRICES_FLOW, "M.IS.628")), **kwargs)


@functools.cache
def is_amounts() -> dict[str, pd.Series]:
    """Iceland's right-axis curves in krónur (batch 14.3), by their names, each worked out here on its own from Eurostat's whole answers and, for the debts and the years before Eurostat's quarters, the files the daily job writes.

    Debt: the IMF's years to 1997, then Statistics Iceland's year ends, as
    each level's. GDP: the IMF's years to 1994, then four of Eurostat's
    quarters. Interest, general government's and each level's: Eurostat's
    years to 2001, then four of its quarters. The balance of payments: four
    quarters of each flow.
    """
    def four(rows: pd.Series) -> pd.Series:
        rows = rows.sort_index()
        return pd.Series([rows.iloc[at - 3 : at + 1].sum() for at in range(3, len(rows))], index=rows.index[3:])

    def of_eurostat(dataset: str, unit: str, *dimension: str, **chosen: str) -> pd.Series:
        return _clean(de_data.parse_jsonstat(de_data.eurostat_download(dataset, geo="IS"), unit, *dimension, **chosen)) * 1e6

    def held(folder: str, code: str, last: str | None = None) -> pd.Series:
        return baked_file(folder, code, folder).read().loc[:last]

    def paid(sector: str) -> pd.Series:
        return pd.concat([held("eurostat", f"gov_10a_main.IS.{sector}", "2001-12-31") * 1e6, four(of_eurostat("gov_10q_ggnfa", "MIO_NAC", sector=sector))])

    found = {
        "Icelandic General Government Debt": pd.concat([held("imf", "ISL.GGXWDG.A", "1997-12-31"), held("statice", "THJ05181.DEBT")]),
        "TTM Nominal GDP": pd.concat([held("imf", "ISL.NGDP.A", "1994-12-31"), four(of_eurostat("namq_10_gdp", "CP_MNAC"))]),
        "TTM Interest Payable": paid("S13"),
    }
    for name, sector, table in (("Central", "S1311", "THJ05281"), ("Local", "S1313", "THJ05381")):
        found[f"{name} Icelandic Public Debt"] = held("statice", f"{table}.DEBT")
        found[f"{name} TTM Interest Payable"] = paid(sector)
    for name, item, flow in (("TTM Current Account Credits", "CA", "CRE"), ("TTM Current Account Debits", "CA", "DEB"), ("TTM Exports", "GS", "CRE"), ("TTM Imports", "GS", "DEB")):
        found[name] = four(of_eurostat("bop_c6_q", "MIO_NAC", "currency", bop_item=item, stk_flow=flow))
    return found


@functools.cache
def eu_amounts() -> dict[str, pd.Series]:
    """The European Union's right-axis curves in euros (batch 14.3), by their names, each worked out here on its own from Eurostat's and the ECB's whole answers, asked in euros, not in national currency.

    Debt: the ECB's year ends to 1999, then Eurostat's quarters; each level's
    the quarters alone. GDP: four quarters. Interest: Eurostat's years to
    2001, then four of its quarters; each level's its years alone. The
    balance of payments, with the world outside the Union: four quarters of
    each flow, from the table that holds it.
    """
    def four(rows: pd.Series) -> pd.Series:
        rows = rows.sort_index()
        return pd.Series([rows.iloc[at - 3 : at + 1].sum() for at in range(3, len(rows))], index=rows.index[3:])

    def of_eurostat(dataset: str, unit: str, *dimension: str, **chosen: str) -> pd.Series:
        return _clean(de_data.parse_jsonstat(de_data.eurostat_download(dataset, geo="EU27_2020"), unit, *dimension, **chosen)) * 1e6

    def owed(sector: str) -> pd.Series:
        return of_eurostat("gov_10q_ggdebt", "MIO_EUR", sector=sector)

    def paid(sector: str) -> pd.Series:
        return of_eurostat("gov_10a_main", "MIO_EUR", sector=sector)

    year_ends = ecb("GFS", "A.N.B6.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC").read()
    found = {
        "EU General Government Gross Debt": pd.concat([year_ends.loc[:"1999-12-31"], owed("S13")]),
        "TTM Nominal GDP": four(of_eurostat("namq_10_gdp", "CP_MEUR")),
        "TTM Interest Payable": pd.concat([paid("S13").loc[:"2001-12-31"], four(of_eurostat("gov_10q_ggnfa", "MIO_EUR", sector="S13"))]),
    }
    for name, sectors in (("Central", ("S1311",)), ("State", ("S1312",)), ("Local", ("S1313",)), ("State & Local", ("S1312", "S1313"))):
        found[f"{name} EU Public Debt"] = sum(owed(sector) for sector in sectors)
        found[f"{name} TTM Interest Payable"] = sum(paid(sector) for sector in sectors)
    for name, item, flow in (("TTM Current Account Credits", "CA", "CRE"), ("TTM Current Account Debits", "CA", "DEB"), ("TTM Exports", "GS", "CRE"), ("TTM Imports", "GS", "DEB")):
        found[name] = four(of_eurostat("bop_eu6_q", "MIO_EUR", "currency", bop_item=item, stk_flow=flow))
    return found


# Sweden's (batch 14.3), written out here, not taken from ``se_data``: the Riksbank's series of each term, and the first days of its
# marginal rate and its policy rate.
SE_YIELDS = {"1-Month": "SETB1MBENCHC", "3-Month": "SETB3MBENCH", "6-Month": "SETB6MBENCH", "2-Year": "SEGVB2YC", "5-Year": "SEGVB5YC", "7-Year": "SEGVB7YC", "10-Year": "SEGVB10YC"}
SE_MARGINAL_FROM, SE_POLICY_FROM = pd.Timestamp("1987-01-30"), pd.Timestamp("1994-06-01")


def riksbank(code: str, **kwargs) -> Source:
    """One of the Riksbank's series (``baked_file``)."""
    return baked_file("riksbank", code, "Riksbank", **kwargs)


@functools.cache
def se_amounts() -> dict[str, pd.Series]:
    """Sweden's right-axis curves in kronor (batch 14.3), by their names, each worked out here on its own from the sources' whole answers and, for the years of GDP, the file the daily job writes.

    Debt: the ECB's year end of 1995, then Eurostat's quarters. GDP: the IMF's
    years to 1992, then four of Eurostat's quarters. Interest: four quarters of
    general government's, and of each level's. The balance of payments: four
    quarters of each flow.
    """
    def four(rows: pd.Series) -> pd.Series:
        rows = rows.sort_index()
        return pd.Series([rows.iloc[at - 3 : at + 1].sum() for at in range(3, len(rows))], index=rows.index[3:])

    def of_eurostat(dataset: str, unit: str, **chosen: str) -> pd.Series:
        return _clean(de_data.parse_jsonstat(de_data.eurostat_download(dataset, geo="SE"), unit, **chosen)) * 1e6

    quarters = of_eurostat("gov_10q_ggdebt", "MIO_NAC", sector="S13")
    year_ends = ecb("GFS", "A.N.SE.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC").read()
    found = {
        "Swedish General Government Gross Debt": pd.concat([year_ends.loc[year_ends.index < quarters.index[0]], quarters]),
        "TTM Nominal GDP": pd.concat([baked_file("imf", "SWE.NGDP.A", "IMF").read().loc[:"1992-12-31"], four(of_eurostat("namq_10_gdp", "CP_MNAC"))]),
        "TTM Interest Payable": four(of_eurostat("gov_10q_ggnfa", "MIO_NAC", sector="S13")),
    }
    for name, sector in (("Central", "S1311"), ("Local", "S1313")):
        found[f"{name} Swedish Public Debt"] = of_eurostat("gov_10q_ggdebt", "MIO_NAC", sector=sector)
        found[f"{name} TTM Interest Payable"] = four(of_eurostat("gov_10q_ggnfa", "MIO_NAC", sector=sector))
    for name, item, flow in (("TTM Current Account Credits", "CA", "CRE"), ("TTM Current Account Debits", "CA", "DEB"), ("TTM Exports", "GS", "CRE"), ("TTM Imports", "GS", "DEB")):
        found[name] = four(_clean(de_data.parse_jsonstat(de_data.eurostat_download("bop_c6_q", geo="SE"), "MIO_NAC", "currency", bop_item=item, stk_flow=flow)) * 1e6)
    return found


# Poland's, Czechia's, Hungary's and Romania's (batch 14.3), written out here, not taken from ``ce_data`` or ``euro_data``: Hungary's yields by its debt
# agency's names of their terms, whose first day follows its central bank's month ends; Romania's, each the midpoint of a bid and an ask, whose first day
# follows Eurostat's months of the 10-year; each overnight rate's file and first day, after Eurostat's months of it; Poland's first day of its
# reference rate, and its first month of a rate fixed for 1 to 5 years.
HU_YIELDS = {"3-Month": "3M", "6-Month": "6M", "1-Year": "12M", "3-Year": "3Y", "5-Year": "5Y", "10-Year": "10Y", "20-Year": "20Y"}
RO_YIELDS = {"6-Month": "6M", "1-Year": "12M", "3-Year": "3Y", "5-Year": "5Y", "10-Year": "10Y"}
HU_DAILY_FROM, RO_DAILY_FROM = pd.Timestamp("2002-01-03"), pd.Timestamp("2011-01-10")
CE_OVERNIGHT = {"pl": ("nbp", "POLONIA", "2005-01-24"), "cz": ("cnb", "CZEONIA", "2002-01-02"), "hu": ("mnb", "HUFONIA", "2002-01-02"), "ro": ("bnr", "PMZ_RT", "2005-01-03")}
PL_REFERENCE_FROM, PL_FIXED_FROM = pd.Timestamp("1998-02-26"), pd.Timestamp("2021-05-01")
CE_ADJECTIVES = {"pl": "Polish", "cz": "Czech", "hu": "Hungarian", "ro": "Romanian"}


def eurostat_overnight(geo: str, **kwargs) -> Source:
    """Eurostat's day-to-day rate (``irt_st_m``), its whole answer, not the program's bake; each month dated by its first day."""
    def read() -> pd.Series:
        values = de_data.parse_jsonstat(de_data.eurostat_download("irt_st_m", geo=geo), "IRT_DTD", "int_rt")
        values.index = pd.DatetimeIndex(values.index).to_period("M").to_timestamp()
        return _clean(values)

    return Source(f"Eurostat irt_st_m {geo}", read, **kwargs)


@functools.cache
def ce_amounts(nation: str) -> dict[str, pd.Series]:
    """Poland's, Czechia's, Hungary's or Romania's right-axis curves in its own money (batch 14.3), by their names, each worked out here on its own from the sources' whole answers and, for the years of GDP, the file the daily job writes.

    Debt: the ECB's year ends, then Eurostat's quarters from 2000; Hungary's
    the BIS's quarters on FRED to 1994, then Eurostat's from 1995. GDP: the
    IMF's years to 1994, none in Czechia, then four of Eurostat's quarters.
    Interest: Eurostat's years to 1998, then four of its quarters, and each
    level's its years; in Romania four quarters of each, a sum of nothing left
    out. The balance of payments: four quarters of each flow.
    """
    geo, adjective = nation.upper(), CE_ADJECTIVES[nation]

    def four(rows: pd.Series) -> pd.Series:
        rows = rows.sort_index()
        sums = pd.Series([rows.iloc[at - 3 : at + 1].sum() for at in range(3, len(rows))], index=rows.index[3:])
        return sums[sums >= 1.0]

    def of_eurostat(dataset: str, unit: str, *dimension: str, **chosen: str) -> pd.Series:
        return _clean(de_data.parse_jsonstat(de_data.eurostat_download(dataset, geo=geo), unit, *dimension, **chosen)) * 1e6

    def paid(sector: str) -> pd.Series:
        return four(of_eurostat("gov_10q_ggnfa", "MIO_NAC", sector=sector)) if nation == "ro" else of_eurostat("gov_10a_main", "MIO_NAC", sector=sector)

    quarters = of_eurostat("gov_10q_ggdebt", "MIO_NAC", sector="S13")
    if nation == "hu":
        before = fred("QHUGANXDCA").read() * 1e9
        before = before.set_axis(before.index.to_period("Q").end_time.normalize())
    else:
        before = ecb("GFS", f"A.N.{geo}.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC").read()
    sums = four(of_eurostat("namq_10_gdp", "CP_MNAC"))
    if nation != "cz":
        sums = pd.concat([baked_file("imf", {"pl": "POL", "hu": "HUN", "ro": "ROU"}[nation] + ".NGDP.A", "IMF").read().loc[:"1994-12-31"], sums])
    interest = four(of_eurostat("gov_10q_ggnfa", "MIO_NAC", sector="S13"))
    if nation != "ro":
        interest = pd.concat([paid("S13").loc[:"1998-12-31"], interest])
    found = {f"{adjective} General Government Gross Debt": pd.concat([before.loc[before.index < quarters.index[0]], quarters]), "TTM Nominal GDP": sums, "TTM Interest Payable": interest}
    for name, sector in (("Central", "S1311"), ("Local", "S1313")):
        found[f"{name} {adjective} Public Debt"] = of_eurostat("gov_10q_ggdebt", "MIO_NAC", sector=sector)
        found[f"{name} TTM Interest Payable"] = paid(sector)
    for name, item, flow in (("TTM Current Account Credits", "CA", "CRE"), ("TTM Current Account Debits", "CA", "DEB"), ("TTM Exports", "GS", "CRE"), ("TTM Imports", "GS", "DEB")):
        found[name] = four(of_eurostat("bop_c6_q", "MIO_NAC", "currency", bop_item=item, stk_flow=flow))
    return found


def imf_kr_cpi(**kwargs) -> Source:
    return Source("IMF KOR.CPI._T.IX.M", lambda: _clean(imf_data.imf_monthly_download("KOR.CPI._T.IX.M")), **kwargs)


@functools.cache
def kr_amounts() -> dict[str, pd.Series]:
    """South Korea's right-axis curves in won, by the words that end or make up their names, each worked out here on its own from the sources' whole answers.

    Debt: the BIS's at market value on FRED, billions, each quarter at its
    last day. GDP: four quarters' sums, millions. Interest: general
    government's, each year at its last day; central government's before it,
    to the day before general government's first. The levels: central and
    local, the debt securities and loans added up from 2012, the interest
    from 2007. The balance of payments: the IMF's dollars, goods and
    services, primary and secondary income, each quarter times the mean won
    per dollar over it (FRED's daily rate from 1981-Q2, the OECD's monthly
    average before), four quarters added up.
    """
    def ends(code: str, unit: float) -> pd.Series:
        values = fred(code).read() * unit
        return values.set_axis(values.index.to_period("Q").end_time.normalize())

    def four(quarters: pd.Series) -> pd.Series:
        rows = quarters.sort_index()
        return pd.Series([rows.iloc[at - 3 : at + 1].sum() for at in range(3, len(rows))], index=rows.index[3:])

    central, local = "KOR.S1321", "KOR.S1313MIXED"
    interest = _imf_whole("IMF.STA,GFS_SOO", tuple(f"{sector}.G2M.G24_T.XDC.A" for sector in ("KOR.S13", central, local)))
    debt = _imf_whole("IMF.STA,GFS_BS", tuple(f"{sector}.BS.{item}.XDC.A" for sector in (central, local) for item in ("F3_L_SP", "F4_L_SP")))
    general = _clean(interest["KOR.S13.G2M.G24_T.XDC.A"])
    before = _clean(interest[f"{central}.G2M.G24_T.XDC.A"])
    found = {
        "South Korean General Government Debt (market value)": ends("QKRGAMXDCA", 1e9),
        "TTM Nominal GDP": four(ends("NGDPNSAXDCKRQ", 1e6)),
        "TTM Interest Payable": general,
        "TTM Central Government Interest (pre-2007)": before.loc[before.index < general.index[0]],
        **{f"{name} TTM Interest Payable": _clean(interest[f"{sector}.G2M.G24_T.XDC.A"]).loc["2007":] for name, sector in (("Central", central), ("Local", local))},
        **{f"{name} South Korean Public Debt": _clean(debt[f"{sector}.BS.F3_L_SP.XDC.A"]) + _clean(debt[f"{sector}.BS.F4_L_SP.XDC.A"])
           for name, sector in (("Central", central), ("Local", local))},
    }
    flows = _imf_whole("IMF.STA,BOP", tuple(f"KOR.{side}.{item}.USD.Q" for side in ("CD_T", "DB_T") for item in ("GS", "IN1", "IN2")))
    daily, monthly = fred("DEXKOUS").read(), fred("CCUSMA02KRM618N").read()
    won = {quarter: (daily if quarter >= pd.Period("1981Q2") else monthly).loc[quarter.start_time : quarter.end_time].mean()
           for quarter in pd.PeriodIndex(flows.index, freq="Q")}
    rate = pd.Series(list(won.values()), index=flows.index)
    for side, whole, trade in (("CD_T", "TTM Current Account Credits", "TTM Exports"), ("DB_T", "TTM Current Account Debits", "TTM Imports")):
        found[whole] = four(sum(flows[f"KOR.{side}.{item}.USD.Q"] for item in ("GS", "IN1", "IN2")) * rate)
        found[trade] = four(flows[f"KOR.{side}.GS.USD.Q"] * rate)
    return found


def check_worked_out(key: str, line: Drawn, config) -> bool:
    """One of South Korea's, India's, China's, Mexico's, South Africa's, Brazil's, Switzerland's, Sweden's, New Zealand's, Iceland's, Poland's, Czechia's, Hungary's, Romania's or the European Union's right-axis curves (batch 14.3, decisions 260, 264 and 271), in steps: each point the latest figure on or before it (``kr_amounts``, ``in_amounts``, ``cn_amounts``, ``mx_amounts``, ``za_amounts``, ``br_amounts``, ``ch_amounts``, ``se_amounts``, ``nz_amounts``, ``is_amounts``, ``eu_amounts``), the line from the first in the window, every one in it drawn; True if so."""
    with this_thread_output_to(None):
        found = {"kr": kr_amounts, "in": in_amounts, "cn": cn_amounts, "mx": mx_amounts, "za": za_amounts, "br": br_amounts, "ch": ch_amounts, "se": se_amounts, "nz": nz_amounts, "is": is_amounts, "eu": eu_amounts,
                 **{nation: functools.partial(ce_amounts, nation) for nation in CE_ADJECTIVES}}[key]()
    if line.label not in found:
        print(f"  {key:4} {line.label[:44]:44} FAIL  not worked out by this tool: add it to {key}_amounts")
        return False
    return _each_the_latest(key, line, found[line.label].sort_index(), config)


def yield_sources(nation: str, column: str) -> list[Source]:
    """The sources of one nation's yield term, newest first."""
    if nation == "jp":  # 14.3: the Ministry of Finance's, day by day
        return [mof(column)]
    if nation == "au":  # 14.3: the Reserve Bank's, day by day from 1995, each month's last business day before
        code = AU_RBA_DAILY[column]
        return [rba("f2", code), rba_history(code),
                within(rba_history(code[:-1], carry_days=MONTHLY_CARRY_DAYS), f"built in: {code[:-1]} before 1995", end=AU_DAILY_FROM)]
    if nation in BPSTAT_YIELDS:  # 9.13: Portugal's, day by day
        return [bpstat(BPSTAT_YIELDS[nation][column])]
    if nation in BDE_YIELDS:  # 9.25: Spain's, day by day; its 10-year the OECD's monthly before 1991-11-11
        if column != "10-Year":
            return [bde(BDE_YIELDS[nation][column])]
        code, _history = EURO_YIELDS[nation]
        return [within(bde(BDE_YIELDS[nation][column]), f"Banco de España from {BDE_DAILY_FROM:%Y-%m-%d}",
                       start=BDE_DAILY_FROM),
                within(fred(code, monthly=True, carry_days=MONTHLY_CARRY_DAYS),
                       f"FRED {code} before {BDE_DAILY_FROM:%Y-%m-%d}", end=BDE_DAILY_FROM)]
    if nation in WEBSTAT_YIELDS:  # 9.14: France's, day by day; its 10-year the OECD's monthly before
        sources = [webstat(WEBSTAT_YIELDS[nation][column])]
        if column == "10-Year":
            code, _history = EURO_YIELDS[nation]
            sources.append(within(fred(code, monthly=True, carry_days=MONTHLY_CARRY_DAYS),
                                  f"FRED {code} before {WEBSTAT_DAILY_FROM:%Y-%m-%d}", end=WEBSTAT_DAILY_FROM))
        return sources
    if nation in EUROSTAT_YIELDS:  # 14.3: Finland's, Eurostat's alone
        return [eurostat_yield(EUROSTAT_YIELDS[nation], monthly=True, carry_days=MONTHLY_CARRY_DAYS)]
    if nation == "cn":  # decision 271: the ministry's curve, day by day
        return [mofcn(f"YIELD.{CN_TERMS[column]}")]
    if nation == "mx":  # 14.3: the bills' as published, a zero no figure; the bonds' worked out here; the auctions' months before
        if column in MX_BILLS:
            whole = sie(MX_BILLS[column])
            daily = Source(whole.name, lambda: whole.read().loc[lambda values: values != 0])
        else:
            daily = Source(f"the {column} worked out from Banco de México {', '.join(MX_BONDS[column])}", lambda: mx_bond_yield(column))
        if column not in MX_MONTHS:
            return [daily]
        return [daily, within(sie(MX_MONTHS[column], monthly=True, carry_days=MONTHLY_CARRY_DAYS), f"Banco de México {MX_MONTHS[column]} before {MX_DAILY_FROM:%Y-%m-%d}", end=MX_DAILY_FROM)]
    if nation == "br":  # 14.3: each day's bond picked here from the Treasury's file
        return [br_yield(column)]
    if nation == "ch":  # 14.3: the bank's cube, day by day; the 10-year's days after it the feed's, its months before it the OECD's
        cube = snb(f"rendeiduebd.CHF.{column.split('-')[0]}J")
        if column != "10-Year":
            return [cube]
        with this_thread_output_to(None):
            last = cube.read().index[-1]
        return [within(snb("interestRates.R10"), f"the bank's feed after {last:%Y-%m-%d}", start=last + pd.Timedelta(days=1)), cube,
                within(fred("IRLTLT01CHM156N", monthly=True, carry_days=MONTHLY_CARRY_DAYS), f"FRED IRLTLT01CHM156N before {CH_DAILY_FROM:%Y}", end=CH_DAILY_FROM.replace(day=1))]
    if nation == "se":  # 14.3: the Riksbank's, day by day
        return [riksbank(SE_YIELDS[column])]
    if nation == "hu":  # 14.3: the debt agency's, day by day; before them its central bank's month ends, none of 20 years
        days = baked_file("akk", f"BENCHMARK.{HU_YIELDS[column]}", "ÁKK")
        return [days] if column == "20-Year" else [days, baked_file("mnb", f"en0904.{HU_YIELDS[column]}", "Magyar Nemzeti Bank", carry_days=MONTHLY_CARRY_DAYS)]
    if nation == "ro":  # 14.3: the fixing's midpoints, day by day; the 10-year's months before them Eurostat's
        days = baked_file("bnr", f"TSFZ_{RO_YIELDS[column]}", "National Bank of Romania")
        return [days] if column != "10-Year" else [days, within(eurostat_yield("RO", monthly=True, carry_days=MONTHLY_CARRY_DAYS), f"Eurostat irt_lt_mcby_m RO before {RO_DAILY_FROM:%Y-%m-%d}", end=RO_DAILY_FROM)]
    if nation == "is":  # 14.3: the IMF's index-linked yield, the OECD's "2 to 9-Year" on FRED, each by the month
        month = {"monthly": True, "carry_days": MONTHLY_CARRY_DAYS}
        return [imf_is_real(**month) if column == "10-Year Real" else fred("IRLTMT01ISM156N", **month)]
    if nation == "nz":  # 14.3: the OECD's 10-year on FRED, the IMF's Treasury bill, each by the month
        month = {"monthly": True, "carry_days": MONTHLY_CARRY_DAYS}
        return [fred("IRLTLT01NZM156N", **month) if column == "10-Year" else imf_nz_rate(column, **month)]
    if nation == "za":  # 14.3: the OECD's 10-year on FRED, the IMF's 91-day bill, each by the month
        month = {"monthly": True, "carry_days": MONTHLY_CARRY_DAYS}
        return [fred("IRLTLT01ZAM156N", **month) if column == "10-Year" else imf_za_rate(column, **month)]
    if nation == "in":  # decision 264
        month_end = rbi(IN_RBI_TERMS[column], monthly=True, carry_days=MONTHLY_CARRY_DAYS)
        if column != "10-Year":
            return [month_end]
        code, older, first, until = IN_YIELDS
        return [fred(code, monthly=True, carry_days=MONTHLY_CARRY_DAYS), within(month_end, f"{month_end.name} before {first:%Y-%m}", end=first),
                within(fred(older, monthly=True, carry_days=MONTHLY_CARRY_DAYS), f"FRED {older} from {first:%Y-%m} to before {until:%Y-%m}", start=first, end=until)]
    if nation in EURO_YIELDS:  # 9.10: each its own (they fell through to Germany's below)
        code, history = EURO_YIELDS[nation]
        sources = [fred(code, monthly=True, carry_days=MONTHLY_CARRY_DAYS)]
        if history is not None:
            geo, until = history
            sources.append(within(eurostat_yield(geo, monthly=True, carry_days=MONTHLY_CARRY_DAYS),
                                  f"Eurostat irt_lt_mcby_m {geo} before {until:%Y-%m}", end=until))
        return sources
    if nation == "us":
        return [fred(us_data.US_YIELD_SERIES[column])]
    if nation == "cdn":
        if column == cdn_data.BOC_REAL_RETURN_COLUMN:
            # The monthly table to 2000 (dated the month's first day, as the Bank of Canada's PDF tables are), then Valet's.
            monthly = within(
                statcan(BOC_FINANCIAL_MARKET_TABLE, cdn_data.CDN_REAL_RETURN_VECTOR, "Real Return Bonds", carry_days=MONTHLY_CARRY_DAYS),
                "StatCan 10-10-0122 (Real Return Bonds) to 2000", end=pd.Timestamp("2001-01-01"),
            )
            code = next(code for code, name in cdn_data.BOC_BENCHMARK_COLUMNS.items() if name == column)
            return [valet_group(cdn_data.BOC_BENCHMARK_GROUP, code), monthly]
        if column == "3-Month":
            live = [valet(cdn_data.BOC_3M_TBILL_SERIES), valet(cdn_data.BOC_3M_AUCTION_SERIES)]
        elif column in cdn_data.BOC_BILL_SERIES:
            live = [valet(cdn_data.BOC_BILL_SERIES[column])]
        else:
            code = next(code for code, name in cdn_data.BOC_BENCHMARK_COLUMNS.items() if name == column)
            live = [valet_group(cdn_data.BOC_BENCHMARK_GROUP, code)]
        sources = [*live, built_in_cdn_yield(column)]
        if column in cdn_data._YIELD_STAND_INS:
            sources.append(built_in(f"{column} stand-in (term-band average)", cdn_data._YIELD_STAND_INS[column], carry_days=MONTHLY_CARRY_DAYS))
        return sources
    if nation == "uk":
        sources = [uk_curve_term(column)] + ([uk_bills()] if column == "3-Month" else [])
        if column in UK_DAYS_FROM:
            sources.append(Source(f"{column} monthly history", lambda: uk_months(column), carry_days=MONTHLY_CARRY_DAYS))
        return sources
    if column in de_data.DE_REAL_TERMS:
        return [de_real_term(column)]
    sources = [bundesbank(column, "D"), bundesbank(column, "M", carry_days=MONTHLY_CARRY_DAYS)]
    if column in de_data._YIELD_HISTORY:
        sources.append(built_in("yield on public debt securities 1956-2020", de_data._YIELD_HISTORY[column], carry_days=MONTHLY_CARRY_DAYS))
    return sources


def within(source: Source, name: str, start: pd.Timestamp | None = None, end: pd.Timestamp | None = None, less: float = 0.0) -> Source:
    """``source`` from ``start`` and before ``end`` only, less ``less``: the part of it a curve is drawn from."""

    def read() -> pd.Series:
        values = source.read()
        values = values.loc[(values.index >= (start or pd.Timestamp.min)) & (values.index < (end or pd.Timestamp.max))]
        return values - less

    return Source(name, read, source.monthly, source.carry_days)


def policy_sources(nation: str, key: str) -> list[Source]:
    """A policy term's sources (batch 9.1): the official rate's (``key`` "policy") or the market's ("policy_market")."""
    if nation == "eu":  # 14.3: the euro area's, both (Terry, 2026-12-27)
        nation = "de"
    if nation in CE_OVERNIGHT:  # 14.3: the BIS's (set: no limit to its carry), Poland's in two parts; Eurostat's months, then the central bank's days (observed)
        geo = nation.upper()
        if key == "policy_market":
            folder, code, first = CE_OVERNIGHT[nation]
            return [baked_file(folder, code, "its central bank's"), within(eurostat_overnight(geo, monthly=True, carry_days=MONTHLY_CARRY_DAYS), f"Eurostat irt_st_m {geo} before {first}", end=pd.Timestamp(first))]
        whole = Source(f"BIS WS_CBPOL D.{geo}", lambda: _clean(_bis_za_whole("WS_CBPOL", f"D.{geo}")), carry_days=None)
        return [whole] if nation != "pl" else [within(whole, f"{whole.name} from {PL_REFERENCE_FROM:%Y-%m-%d} (the reference rate)", start=PL_REFERENCE_FROM),
                                               within(whole, f"{whole.name} before it (the Lombard rate)", end=PL_REFERENCE_FROM)]
    if nation == "jp":  # 14.3: the call rate, both
        return jp_call_rate()
    if nation == "au":  # 14.3: the cash rate target (announced: no limit to its carry), the interbank rate (observed)
        if key == "policy_market":
            return [rba("f1", "FIRMMCRID"), rba_history("FIRMMCRID")]
        return [rba("f1", "FIRMMCRTD", carry_days=None), rba_history("FIRMMCRTD", carry_days=None)]
    if nation == "dk":  # decision 212: set rates (no limit to their carry), then the overnight rate (observed)
        if key == "policy_market":
            return [statbank("DESNAA"), within(statbank("PDRNAA"), "Statistics Denmark PDRNAA before DESTR", end=DK_DESTR_FROM)]
        return [statbank("OIBNAA", carry_days=None),
                within(statbank("ODKNAA", carry_days=None), "Statistics Denmark ODKNAA before the certificates", end=DK_CERTIFICATES_FROM)]
    if nation == "no":  # decision 215: set rates (no limit to their carry), the credit facility rate before the deposit rate
        if key == "policy_market":
            return []  # none drawn: NOWA is on Norges Bank's data host alone
        whole = bis_no(carry_days=None)
        return [within(whole, f"BIS WS_CBPOL D.NO from {NO_DEPOSIT_FROM:%Y-%m-%d} (the deposit rate)", start=NO_DEPOSIT_FROM),
                within(whole, f"BIS WS_CBPOL D.NO before {NO_DEPOSIT_FROM:%Y-%m-%d} (the credit facility rate)", end=NO_DEPOSIT_FROM)]
    if nation == "kr":  # decision 260: the base rate (set: no limit to its carry), the call rate's monthly averages
        if key == "policy_market":
            return [fred("IRSTCI01KRM156N", monthly=True, carry_days=MONTHLY_CARRY_DAYS)]
        return [Source("BIS WS_CBPOL D.KR", lambda: _clean(_bis_kr_whole()), carry_days=None)]
    if nation == "cn":  # decision 271: two one-year lending rates, which end with the BIS's days; no overnight rate
        if key == "policy_market":
            return []
        whole, since = Source("BIS WS_CBPOL D.CN", lambda: _clean(_bis_cn_whole())), pd.Timestamp("2019-08-20")
        return [within(whole, "BIS WS_CBPOL D.CN from 2019-08-20 (the loan prime rate)", start=since),
                within(whole, "BIS WS_CBPOL D.CN before 2019-08-20 (the benchmark lending rate)", end=since)]
    if nation == "mx":  # 14.3: the target (set: no limit to its carry); the TIIE, the bank funding rate before it (observed)
        if key == "policy_market":
            return [sie("SF331451"), within(sie("SF43773"), "Banco de México SF43773 before the TIIE's first day", end=pd.Timestamp("2006-01-02"))]
        return [sie("SF61745", carry_days=None)]
    if nation == "br":  # 14.3: the target for the Selic rate (set: no limit to its carry), the Selic (observed)
        return [bcb("1178")] if key == "policy_market" else [bcb("432", carry_days=None)]
    if nation == "ch":  # 14.3: three rates (set: no limit to their carry), the BIS's two and then the bank's own; no overnight rate
        if key == "policy_market":
            return []
        whole = Source("BIS WS_CBPOL D.CH", lambda: _clean(_bis_za_whole("WS_CBPOL", "D.CH")), carry_days=None)
        return [snb("snbgwdzid.LZ", carry_days=None), within(whole, "BIS WS_CBPOL D.CH from 2000 (the middle of the target range)", start=CH_RANGE_FROM, end=CH_OWN_FROM),
                within(whole, "BIS WS_CBPOL D.CH before 2000 (the discount rate)", end=CH_RANGE_FROM)]
    if nation == "se":  # 14.3: the Riksbank's three rates in turn (set: no limit to their carry); SWESTR (observed)
        if key == "policy_market":
            return [riksbank("SWESTR")]
        return [within(riksbank("SECBREPOEFF", carry_days=None), "Riksbank SECBREPOEFF (the policy rate)", start=SE_POLICY_FROM),
                within(riksbank("SECBMARGEFF", carry_days=None), "Riksbank SECBMARGEFF (the marginal rate)", start=SE_MARGINAL_FROM, end=SE_POLICY_FROM),
                within(riksbank("SECBDISCEFF", carry_days=None), "Riksbank SECBDISCEFF (the discount rate)", end=SE_MARGINAL_FROM)]
    if nation == "is":  # 14.3: the rate set (no limit to its carry), by the BIS; the OECD's overnight rate on FRED, by the month
        if key == "policy_market":
            return [fred("IRSTCI01ISM156N", monthly=True, carry_days=MONTHLY_CARRY_DAYS)]
        return [Source("BIS WS_CBPOL D.IS", lambda: _clean(_bis_za_whole("WS_CBPOL", "D.IS")), carry_days=None)]
    if nation == "nz":  # 14.3: a market's rate and then the rate set (no limit to their carry); the money market rate by the month
        if key == "policy_market":
            return [within(imf_nz_rate("market", monthly=True, carry_days=MONTHLY_CARRY_DAYS), "IMF NZL.MMRT_RT_PT_A_PT.M from 1999-03", start=NZ_MARKET_FROM)]
        whole = Source("BIS WS_CBPOL D.NZ", lambda: _clean(_bis_za_whole("WS_CBPOL", "D.NZ")), carry_days=None)
        return [within(whole, f"BIS WS_CBPOL D.NZ from {NZ_OCR_FROM:%Y-%m-%d} (the Official Cash Rate)", start=NZ_OCR_FROM),
                within(whole, f"BIS WS_CBPOL D.NZ before {NZ_OCR_FROM:%Y-%m-%d} (the overnight cash rate)", end=NZ_OCR_FROM)]
    if nation == "za":  # 14.3: three rates (set: no limit to their carry), each on its own days; the money market rate by the month
        if key == "policy_market":
            return [imf_za_rate("market", monthly=True, carry_days=MONTHLY_CARRY_DAYS)]
        whole = Source("BIS WS_CBPOL D.ZA", lambda: _clean(_bis_za_whole("WS_CBPOL", "D.ZA")), carry_days=None)
        return [within(whole, f"BIS WS_CBPOL D.ZA from {first} ({name})", start=pd.Timestamp(first), end=None if until is None else pd.Timestamp(until))
                for name, first, until in reversed(ZA_POLICY_PARTS)]
    if nation == "in":  # decision 264: the Bank Rate, then the repo rate, which ends with the last week known (a week's carry at most)
        if key == "policy_market":
            return [rbi("CALL_RATE", monthly=True, carry_days=MONTHLY_CARRY_DAYS)]

        def days_then_weeks() -> pd.Series:
            days, weeks = _clean(_bis_in_whole()), rbi("REPO_RATE").read()
            return pd.concat([days, weeks.loc[weeks.index > days.index[-1]]])

        whole = Source("BIS WS_CBPOL D.IN, then the Reserve Bank's weeks", days_then_weeks)
        return [within(whole, f"BIS WS_CBPOL D.IN from {IN_REPO_FROM:%Y-%m-%d} (the repo rate)", start=IN_REPO_FROM),
                within(whole, f"BIS WS_CBPOL D.IN before {IN_REPO_FROM:%Y-%m-%d} (the Bank Rate)", end=IN_REPO_FROM)]
    if key == "policy_market":
        return {
            "us": lambda: [fred(rates.US_MARKET_SERIES)],
            "cdn": lambda: [valet(rates.CDN_CORRA_SERIES)],
            "uk": lambda: [iadb(rates.UK_MARKET_SERIES)],
            "de": lambda: [ecb(*rates.DE_ESTR), ecb(*rates.DE_EONIA)],
        }[nation]()
    # An announced rate (the targets, the Bank Rates, the ECB's) holds until
    # it changes and is drawn on to the chart's end (batch 17.3): no limit to
    # its carry. The monthly average before the U.S. target is observed.
    if nation == "us":
        return [
            fred(rates.US_TARGET_SERIES, carry_days=None),
            *(fred(code, carry_days=None) for code in rates.US_TARGET_RANGE_SERIES),
            fred(rates.US_MONTHLY_EFFECTIVE_SERIES, monthly=True, carry_days=MONTHLY_CARRY_DAYS),
        ]
    if nation == "cdn":
        # The weekly Bank Rate is the Bank Rate before 1996-02-22, and less a
        # quarter point the overnight target after, until the daily target.
        weekly = valet(rates.CDN_WEEKLY_BANK_RATE_SERIES, carry_days=None)
        since = rates.CDN_TARGET_FROM
        return [
            valet(rates.CDN_TARGET_SERIES, carry_days=None),
            within(weekly, f"{weekly.name} less {rates.CDN_BANK_RATE_ABOVE_TARGET} from {since:%Y-%m-%d}", start=since,
                   less=rates.CDN_BANK_RATE_ABOVE_TARGET),
            within(weekly, f"{weekly.name} before {since:%Y-%m-%d}", end=since),
            valet(rates.CDN_BANK_RATE_SERIES, carry_days=None),
        ]
    if nation == "uk":
        return [iadb(rates.UK_POLICY_SERIES, carry_days=None), built_in("Bank Rate's changes 1833-2017", EMBEDDED_UK_BANK_RATE_HISTORY, carry_days=None)]
    # The ECB's rates are published on the days they change; the program
    # carries each to the next change (a rate holds until it changes). Before
    # them the Bundesbank's discount rate, baked on its change days (batch 9.6).
    return [
        ecb(*rates.DE_POLICY_FIXED, carry_days=None), ecb(*rates.DE_POLICY_MINIMUM_BID, carry_days=None),
        built_in("the Bundesbank's discount rate's changes 1948-1998", EMBEDDED_DE_DISCOUNT_RATE_CHANGES, carry_days=None),
    ]


def rise_of(source: Source, name: str) -> Source:
    """``source``'s rise over 12 months in percent, worked out here on its own: each month's value over the same month's a year before (batch 13.1)."""

    def read() -> pd.Series:
        values = source.read()
        months = values.groupby(values.index.to_period("M")).last()
        year_before = pd.Series(months.to_numpy(), index=months.index + 12)
        rise = (months / year_before.reindex(months.index) - 1.0) * 100.0
        return rise.set_axis(rise.index.to_timestamp()).dropna()

    return Source(name, read, monthly=True, carry_days=MONTHLY_CARRY_DAYS)


def inflation_sources(nation: str) -> list[Source]:
    """The inflation curve's sources (batch 13.1): each nation's index, its rise worked out here; the UK's the ONS's own rate from 1989."""
    if nation == "uk":
        ons = Source("ONS D7G7", lambda: _clean(uk_data.ons_download("D7G7", "months")), monthly=True, carry_days=MONTHLY_CARRY_DAYS)
        millennium = rise_of(built_in("millennium CPI", EMBEDDED_UK_CPI_HISTORY), "built in: millennium CPI, its 12-month rise")
        return [within(millennium, millennium.name, end=pd.Timestamp("1989-01-01")), ons]
    index = {
        "us": lambda: fred(us_data.US_CPI_SERIES_ID),
        "cdn": lambda: statcan("18100004", "v41690973", "CPI"),
        "de": german_price_source,
        "jp": imf_jp_cpi,
        "au": au_price_source,
        "kr": imf_kr_cpi,
        "in": imf_in_cpi,
        "cn": imf_cn_cpi,
        "mx": mx_price_source,
        "za": bis_za_cpi,
        "br": imf_br_cpi,
        "ch": imf_ch_cpi,
        "se": lambda: euro_price_source("se"),
        "eu": lambda: euro_price_source("eu"),
        **{key: functools.partial(euro_price_source, key) for key in CE_ADJECTIVES},
        "nz": imf_nz_cpi,
        "is": bis_is_cpi,
    }[nation]()
    return [rise_of(index, f"{index.name}, its 12-month rise")]


def euro_price_source(nation: str) -> Source:
    """A Eurostat nation's consumer price index read on its own (``euro_price_index``), each month dated by its first day."""
    def read() -> pd.Series:
        values = euro_price_index(*EURO_PRICE_INDEXES[nation])
        return values.set_axis(values.index.to_timestamp())

    geo, older = EURO_PRICE_INDEXES[nation]
    return Source(f"Eurostat prc_hicp_minr {geo}" + (f", {older if older.startswith('BIS ') else 'FRED ' + older} before it" if older else ""), read)


def german_price_source() -> Source:
    """Germany's consumer price index read on its own (batch 16): the Bundesbank's whole series, West Germany's two indexes scaled here to it at the first month each shares with the next."""

    def joined() -> pd.Series:
        unified = _clean(de_data.bundesbank_download(*de_data.DE_CPI_SERIES))
        west = pd.Series({pd.Timestamp(date).to_period("M").end_time.normalize(): value for date, value in EMBEDDED_DE_WEST_CPI_ALL_HOUSEHOLDS})
        four = pd.Series({pd.Timestamp(date).to_period("M").end_time.normalize(): value for date, value in EMBEDDED_DE_WEST_CPI_FOUR_PERSON})
        scaled_west = west * unified.iloc[0] / west.iloc[-1]
        scaled_four = four * scaled_west.iloc[0] / four.iloc[-1]
        return pd.concat([scaled_four.iloc[:-1], scaled_west.iloc[:-1], unified])

    return Source("West Germany's two indexes and Bundesbank BBDP1 CPI", joined)


def mortgage_sources(term: str, nation: str) -> list[Source]:
    """A mortgage term's sources on ``nation``'s chart (the prime rate is Canada's, the U.S.' and South Africa's; the tracker is Bank Rate)."""
    assert nation in rates.MORTGAGE_TERMS[term][0], (term, nation)
    # Announced: drawn on to the chart's end (batch 17.3). The prime rates,
    # and the UK tracker, Bank Rate's own daily values (batch 9.5).
    held = {"carry_days": None} if term in ("prime", "tracker") else {}
    if term == "tracker":
        return [iadb(rates.UK_POLICY_SERIES, **held)]
    if nation == "za":  # 14.3: the IMF's month ends, then the policy rate plus 3.5 by the day, held against them (``za_prime_by_day``)
        return [Source(f"the policy rate plus {ZA_PRIME_OVER:g} from {ZA_PRIME_FROM:%Y-%m-%d}", za_prime_by_day, **held),
                within(imf_za_rate("prime", **held), f"IMF {ZA_RATES['prime']} before {ZA_PRIME_FROM:%Y-%m-%d}", end=ZA_PRIME_FROM)]
    if nation == "us":
        return [fred(rates.US_MORTGAGE_SERIES[term], **held)]
    if nation == "cdn":
        sources = [valet(rates.CDN_MORTGAGE_SERIES[term], **held)]
        if term == "5":
            sources.append(statcan(rates.CDN_MORTGAGE_HISTORY_TABLE, rates.CDN_MORTGAGE_HISTORY_VECTOR, "CMHC rate", carry_days=MONTHLY_CARRY_DAYS))
        return sources
    if nation == "uk":
        sources = [iadb(rates.UK_MORTGAGE_SERIES[term], monthly=True, carry_days=MONTHLY_CARRY_DAYS)]
        if term == "svr":
            sources.append(built_in("variable mortgage rate 1939-2017", EMBEDDED_UK_MORTGAGE_HISTORY, monthly=True, carry_days=MONTHLY_CARRY_DAYS))
        return sources
    if nation == "no":  # decision 215: Statistics Norway's, monthly
        return [ssb(term, monthly=True, carry_days=MONTHLY_CARRY_DAYS)]
    if nation == "mx":  # 14.3: Banco de México's mean of the rates offered, monthly
        return [sie("SF43426", monthly=True, carry_days=MONTHLY_CARRY_DAYS)]
    if nation == "br":  # 14.3: its central bank's mean of every new loan for housing, monthly
        return [bcb("20774", monthly=True, carry_days=MONTHLY_CARRY_DAYS)]
    if nation == "ch":  # 14.3: the Swiss National Bank's mean of the rates published, monthly
        return [snb(f"zikrepro.M.{CH_MORTGAGES[term]}", monthly=True, carry_days=MONTHLY_CARRY_DAYS)]
    if nation == "in":  # decision 264: the Reserve Bank of India's, monthly
        return [rbi("HOUSING_LOANS", monthly=True, carry_days=MONTHLY_CARRY_DAYS)]
    # The euro area's nations after Germany each their own (9.8: until then every euro nation was read as Germany's,
    # though no case drew another's mortgage rates).
    code = rates.DE_MORTGAGE_SERIES[term] if nation == "de" else rates.EURO_MORTGAGE_SERIES[nation][term]
    reported = ecb("MIR", code, "PCPA", monthly=True, carry_days=MONTHLY_CARRY_DAYS)
    if (nation, term) == ("pl", "1-5"):  # 14.3: its months before are scraps
        return [within(reported, f"{reported.name} from {PL_FIXED_FROM:%Y-%m}", start=PL_FIXED_FROM)]
    if nation != "de" or term not in rates.DE_MORTGAGE_HISTORY:
        return [reported]
    # Each source only on its side of the join (batch 16), or a value drawn from the wrong one in 2000-2002 would pass.
    older = built_in(f"the Bundesbank's older rate under {term}", rates.DE_MORTGAGE_HISTORY[term], monthly=True, carry_days=MONTHLY_CARRY_DAYS)
    return [
        replace(reported, read=lambda: (values := reported.read()).loc[values.index >= rates.DE_MORTGAGE_JOIN]),
        replace(older, read=lambda: (values := older.read()).loc[values.index < rates.DE_MORTGAGE_JOIN]),
    ]


# ---------------------------------------------------------------------------
# The drawn lines, and the matching
# ---------------------------------------------------------------------------


@dataclass
class Drawn:
    """One curve as drawn: its label and its points (a curve drawn in two parts is put together)."""

    label: str
    values: pd.Series  # date-indexed, NaN dropped


def drawn_curves(axes) -> list[Drawn]:
    """The labelled curves on ``axes``, each with the unlabelled parts drawn after it in its colour.

    Where a part in steps is held on to the first day of the straight one after it (a yield's last month, and its days:
    ``plotting._held_to_the_days``), the day's own figure is the curve's there, and the level's end no point of its own.
    """
    curves: list[Drawn] = []
    steps = False  # whether the part before was drawn in steps
    for line in axes.get_lines():
        x = line.get_xdata()
        if np.issubdtype(np.asarray(x).dtype, np.floating):  # a TTM change's (54.17), matplotlib's day numbers
            x = pd.Timestamp("1970-01-01") + pd.to_timedelta(x, unit="D")
        x = pd.DatetimeIndex(x).normalize()
        values = pd.Series(np.asarray(line.get_ydata(), dtype=float), index=x).dropna()
        straight = not line.get_drawstyle().startswith("steps")
        if line.get_label() == "_nolegend_" and curves:
            before = curves[-1].values
            if steps and straight and len(before) > 1 and len(values) and before.index[-1] == values.index[0] and before.iloc[-1] == before.iloc[-2]:
                before = before.iloc[:-1]
            curves[-1].values = pd.concat([before, values]).sort_index()
            steps = not straight
        elif not line.get_label().startswith("_"):
            curves.append(Drawn(line.get_label(), values))
            steps = not straight
    return curves


@dataclass
class Result:
    explained: dict[str, list[pd.Timestamp]]  # source name -> the dates its own values explain
    carried: dict[str, list[int]]  # source name -> the gaps (days) of the points carried from it
    failures: list[str]


def match(drawn: pd.Series, sources: list[Source], read: dict[str, pd.Series]) -> Result:
    """Match each drawn point with its sources (see the module's docstring)."""
    result = Result({}, {}, [])
    dates = drawn.index
    unexplained = np.ones(len(drawn), dtype=bool)
    for source in sources:  # a source's own value on the date, the first that has it
        values = read[source.name]
        if values.empty:
            continue
        if source.monthly:
            by_month = values.groupby(values.index.to_period("M")).last()
            found = by_month.reindex(dates.to_period("M")).to_numpy()
        else:
            found = values.groupby(level=0).last().reindex(dates).to_numpy()
        same = unexplained & np.isclose(drawn.to_numpy(), found, rtol=0, atol=TOLERANCE)
        if same.any():
            result.explained[source.name] = list(dates[same])
        unexplained &= ~same
    for position in np.flatnonzero(unexplained):  # else carried from a source's last value before
        date, value = dates[position], drawn.iloc[position]
        for source in sources:
            values = read[source.name]
            if values.empty:
                continue  # a source that could not be read (its note printed): it explains nothing
            earlier = values.loc[values.index < (date.to_period("M").start_time if source.monthly else date)]
            if earlier.empty or not np.isclose(earlier.iloc[-1], value, rtol=0, atol=TOLERANCE):
                continue
            gap = (date - earlier.index[-1]).days
            if position == 0 or source.carry_days is None or gap <= source.carry_days:
                result.carried.setdefault(source.name, []).append(gap if position else 0)
                break
            result.failures.append(f"{date:%Y-%m-%d} {value:g}: {source.name}'s {earlier.index[-1]:%Y-%m-%d} value carried {gap} days")
            break
        else:
            nearest = []
            for source in sources:
                values = read[source.name]
                if not values.empty:
                    at = values.index.get_indexer([date], method="nearest")[0]
                    nearest.append(f"{source.name} {values.index[at]:%Y-%m-%d} {values.iloc[at]:g}")
            result.failures.append(f"{date:%Y-%m-%d} {value:g}: no source has it (nearest: {'; '.join(nearest) or 'none'})")
    return result


def spread_failures(drawn: pd.Series, first: pd.Series, second: pd.Series, *, months_broken: bool = False) -> list[str]:
    """Each drawn spread point against the two yields drawn, at its date; with ``months_broken`` (India's, decision 264, Mexico's before 2003 and South Africa's) the last day of a run of months too, which holds its month's."""
    both = first.groupby(level=0).last() - second.groupby(level=0).last()
    expected = both.reindex(drawn.index)
    if months_broken:
        by_month = both.dropna().groupby(lambda day: day.to_period("M")).first()
        closing = expected.index[expected.isna() & expected.index.is_month_end]
        expected.loc[closing] = by_month.reindex(closing.to_period("M")).to_numpy()
    wrong = ~np.isclose(drawn.to_numpy(), expected.to_numpy(), rtol=0, atol=1e-6)
    return [
        f"{date:%Y-%m-%d} {value:g}: the yields drawn give {want:g}"
        for date, value, want in zip(drawn.index[wrong], drawn[wrong], expected[wrong])
    ]


# Batch 51.4 (b): each nation's central bank's inflation target, written out here on its own from the banks' statements
# read 2026-12-09 (not from ratesplot.targets): the first day each took effect, and how it ran from there.
LESS_TARGET_SUFFIX = " Yield Less Target"
EURO_AREA_TARGET_SUFFIX = " Yield Less Euro Area Target"  # the European Union's, the ECB's target not being of all 27 (2026-12-27)
_ECB_NATIONS = ("de", "fr", "pt", "it", "es", "nl", "fi", "ie", "eu")


# Batch 14.3, read 2026-12-27, each run in a straight line from one day to the next: the Czech National Bank's band at its middle, falling from 3 to 5% in January
# 2002 to 2 to 4% in December 2005, 3% to 2009 and 2% from 2010; the Magyar Nemzeti Bank's for each December to 2006, 3% from 2007; the
# National Bank of Romania's for each December from 2005 to 2012, 2.5% from 2013.
_TARGET_PATHS = {
    "cz": [("2002-01-01", 4.0), ("2005-12-31", 3.0), ("2009-12-31", 3.0), ("2010-01-01", 2.0)],
    "hu": [("2001-12-31", 7.0), ("2002-12-31", 4.5), ("2003-12-31", 3.5), ("2004-12-31", 3.5), ("2005-12-31", 4.0), ("2006-12-31", 3.5), ("2007-01-01", 3.0)],
    "ro": [("2005-12-31", 7.5), ("2006-12-31", 5.0), ("2007-12-31", 4.0), ("2008-12-31", 3.8), ("2009-12-31", 3.5), ("2010-12-31", 3.5), ("2011-12-31", 3.0), ("2012-12-31", 3.0), ("2013-01-01", 2.5)],
}


def made_up_target(nation: str, day: pd.Timestamp) -> float | None:
    """The inflation target of ``nation``'s central bank in force on ``day``, as the bank set it; None before its first."""
    if nation == "cdn":
        # Bank of Canada Review, March 1991: from 26 February 1991, 3% by the end of 1992, 2 1/2 by mid-1994, 2 by the end
        # of 1995, the path between them a straight line as the Bank's chart drew it; before the first the midpoint of
        # the band that chart drew for the interim, 4.8 that day and 3.8 at the end of 1991 (read off it); 2 since.
        steps = [("1991-02-26", 4.8), ("1991-12-31", 3.8), ("1992-12-31", 3.0), ("1994-06-30", 2.5), ("1995-12-31", 2.0)]
        if day < pd.Timestamp(steps[0][0]):
            return None
        for (since, was), (until, becomes) in zip(steps, steps[1:]):
            if day <= pd.Timestamp(until):
                share = (day - pd.Timestamp(since)) / (pd.Timestamp(until) - pd.Timestamp(since))
                return was + (becomes - was) * share
        return 2.0
    if nation == "no":
        # Norges Bank's: "approximately 2.5 per cent" from the mandate of 29 March 2001; "close to 2 per cent" from the
        # Regulation on Monetary Policy in force from 2 March 2018.
        if day < pd.Timestamp("2001-03-29"):
            return None
        return 2.5 if day < pd.Timestamp("2018-03-02") else 2.0
    if nation == "kr":
        # The Bank of Korea's: 9% from April 1998, 3% for 1999, 2.5% for 2000, 3% from 2001 (2.5 to 3.5% in some years,
        # at its middle), 2% from 2016 (its own pages; BIS Papers 31 for the years to 2001).
        since = [("1998-04-01", 9.0), ("1999-01-01", 3.0), ("2000-01-01", 2.5), ("2001-01-01", 3.0), ("2016-01-01", 2.0)]
        return next((value for first, value in reversed(since) if day >= pd.Timestamp(first)), None)
    if nation == "nz":  # agreed with the government, each range at its middle: 0 to 2%, 0 to 3%, 1 to 3% (the New York Fed, 1997; McDermott and Williams, 2018)
        since = [("1990-03-02", 1.0), ("1996-12-10", 1.5), ("2002-09-17", 2.0)]
        return next((value for first, value in reversed(since) if day >= pd.Timestamp(first)), None)
    if nation == "za":  # 3 to 6% for the average of 2002 and after, at its middle; 3% from 12 November 2025 (the Treasury's papers)
        return None if day < pd.Timestamp("2002-01-01") else 4.5 if day < pd.Timestamp("2025-11-12") else 3.0
    if nation in _TARGET_PATHS:
        path = [(pd.Timestamp(date), value) for date, value in _TARGET_PATHS[nation]]
        if day < path[0][0]:
            return None
        for (since, was), (until, becomes) in zip(path, path[1:]):
            if day < until:
                return was + (becomes - was) * ((day - since) / (until - since))
        return path[-1][1]
    if nation == "mx" and day.year in (2001, 2002):  # the aims for December of each
        return {2001: 6.5, 2002: 4.5}[day.year]
    first, value = {
        **{key: ("1999-01-01", 2.0) for key in _ECB_NATIONS},  # the ECB's "below 2%", from its first day of policy
        "jp": ("2013-01-22", 2.0),  # the Bank of Japan's "price stability target"
        "au": ("1993-03-31", 2.5),  # the Reserve Bank of Australia's 2 to 3%, at its midpoint
        "in": ("2016-08-05", 4.0),  # the Reserve Bank of India's, set by its government (2 to 6%)
        "mx": ("2003-01-01", 3.0),  # Banco de México's (±1); the two years before it apart, above
        "is": ("2001-03-27", 2.5),  # the Central Bank of Iceland's, from the joint declaration of that day (two of its speeches)
        "pl": ("2004-01-01", 2.5),  # Narodowy Bank Polski's, a continuous one since 2004 (its own page, read 2026-12-27)
        "se": ("1995-01-01", 2.0),  # the Riksbank's, announced in January 1993 to apply from 1995 (its own page, read 2026-12-26)
    }.get(nation, (None, None))
    if first is None or day < pd.Timestamp(first):
        return None
    return value


def less_target_failures(nation: str, drawn: pd.Series, nominal: pd.Series) -> list[str]:
    """Each point of a made-up real rate against the nominal yield drawn on its date less the target then; none before the first, none lost after."""
    nominal = nominal.groupby(level=0).last()
    failures = []
    for date, value in drawn.groupby(level=0).last().items():
        target = made_up_target(nation, date)
        if target is None:
            failures.append(f"{date:%Y-%m-%d} {value:g}: drawn before the bank's first target")
        elif date not in nominal.index:
            failures.append(f"{date:%Y-%m-%d} {value:g}: no nominal yield drawn that day")
        elif not np.isclose(value, nominal[date] - target, rtol=0, atol=1e-6):
            failures.append(f"{date:%Y-%m-%d} {value:g}: the nominal drawn less the target gives {nominal[date] - target:g}")
    lost = [date for date in nominal.index if made_up_target(nation, date) is not None and date not in drawn.index]
    failures += [f"{date:%Y-%m-%d}: a nominal yield drawn, under a target, with no point here" for date in lost[:3]]
    return failures


# Batch 51.6: the yield less later inflation, worked out here on its own: the target each bank has in force today, read
# from its own page 2026-12-09 (not from ratesplot.targets), and the index read by ``price_index``.
LESS_LATER_SUFFIX = " Yield Less Later Inflation"
_TARGET_TODAY = {"au": 2.5, "is": 2.5, "pl": 2.5, "hu": 3.0, "ro": 2.5, "in": 4.0, "mx": 3.0, "za": 3.0, "br": 3.0, "cn": None, "ch": None}  # the others 2; China's and Switzerland's banks have none, so no month after the index's last


# The target a bank has already set for later: the first month of it (batch 14.3: the Magyar Nemzeti Bank's 2.5% from 2028, decided in September 2026).
_TARGET_TO_COME = {"hu": (pd.Period("2028-01", freq="M"), 2.5)}


def made_up_later(index: pd.Series, month: pd.Period, years: int, target: float | None, to_come: tuple[pd.Period, float] | None = None) -> float | None:
    """The average yearly rise, in percent, of a monthly price ``index`` (by ``Period``) over the ``years`` after ``month``; None before it begins, and without a ``target`` where the years run past its last month.

    A month after its last: the last figure, up ``target`` percent a year (from the month in ``to_come`` on at that one), times how far that calendar month has stood
    from an even rise since the last figure's own month, on average over the eight years before (a geometric mean).
    """
    last = index.index[-1]

    def figure(at: pd.Period) -> float:
        if at in index.index:
            return float(index[at])
        if at < last:  # the U.S.' 2025-10: midway between its neighbours'
            return float(np.sqrt(index[at - 1] * index[at + 1]))
        ahead = (at - last).n
        into = ahead % 12
        apart = []
        for back in range(1, 9):
            since = last - 12 * back
            even = (figure(since + 12) / figure(since)) ** (into / 12)
            apart.append(figure(since + into) / figure(since) / even)
        later = 0 if to_come is None else max(0, min(ahead, (at - to_come[0]).n + 1))  # of the months ahead, those at the next target
        risen = (1 + target / 100) ** ((ahead - later) / 12) * (1 if to_come is None else (1 + to_come[1] / 100) ** (later / 12))
        return float(index[last]) * risen * float(np.prod(apart)) ** (1 / 8)

    if month < index.index[0] or (target is None and month + 12 * years > last):
        return None
    return ((figure(month + 12 * years) / figure(month)) ** (1 / years) - 1) * 100


def less_later_failures(nation: str, axes, label: str, drawn: pd.Series, nominal: pd.Series, years: int) -> list[str]:
    """Each point of a yield less later inflation against the nominal yield drawn on its date less the term's inflation; none before the index, none lost after; its dots where the term isn't over."""
    index = price_index(nation)
    target = _TARGET_TODAY.get(nation, 2.0)
    nominal = nominal.groupby(level=0).last()
    rises: dict[pd.Period, float | None] = {}

    def rise(date: pd.Timestamp) -> float | None:
        month = date.to_period("M")
        if month not in rises:
            rises[month] = made_up_later(index, month, years, target, _TARGET_TO_COME.get(nation))
        return rises[month]

    failures = []
    for date, value in drawn.groupby(level=0).last().items():
        less = rise(date)
        if less is None:
            failures.append(f"{date:%Y-%m-%d} {value:g}: drawn before the price index begins" + ("" if target is not None else ", or where its term isn't over"))
        elif date not in nominal.index:
            failures.append(f"{date:%Y-%m-%d} {value:g}: no nominal yield drawn that day")
        elif not np.isclose(value, nominal[date] - less, rtol=0, atol=1e-6):
            failures.append(f"{date:%Y-%m-%d} {value:g}: the nominal drawn less the later inflation gives {nominal[date] - less:g}")
    lost = [date for date in nominal.index if rise(date) is not None and date not in drawn.index]
    failures += [f"{date:%Y-%m-%d}: a nominal yield drawn, with a price index, with no point here" for date in lost[:3]]
    # Its dots: from the first month whose term runs past the index's last, and every such month.
    first_over = (index.index[-1] - 12 * years + 1).start_time
    owner = None
    for line in axes.get_lines():
        name = line.get_label()
        owner = name if not name.startswith("_") else owner
        if owner != label or (name.startswith("_") and name != "_nolegend_"):
            continue
        dates = pd.DatetimeIndex(line.get_xdata())[~np.isnan(np.asarray(line.get_ydata(), dtype=float))]
        dotted = line._unscaled_dash_pattern[1] is not None and len(line._unscaled_dash_pattern[1]) == 2
        # The two stretches share one point, where they meet.
        wrong = dates[1:][dates[1:] < first_over] if dotted else dates[:-1][dates[:-1] >= first_over]
        if len(wrong):
            failures.append(f"{wrong[0]:%Y-%m-%d}: {'dotted' if dotted else 'not dotted'}, the first term not over being {first_over:%Y-%m}'s")
    return failures


def plain_yield(label: str) -> str:
    """A yield's name in the legend without what it says in brackets ("2-Year Yield (worked out)", 50.4)."""
    return label.partition(" (")[0] if " Yield (" in label else label


def runs_across_gaps(axes, label: str) -> list[str]:
    """Where the curve ``label``'s lines drawn straight (not its monthly steps) join two points more than ``DAILY_YIELD_GAP`` apart with no break between them.

    Its parts as ``drawn_curves`` puts them together: the labelled line and
    the "_nolegend_" lines after it. A spread has a value only where both its
    yields do, so such a run is a gap in one of them drawn across (decision
    203), where the yields' own lines break (``plotting._broken_at_gaps``).
    """
    found: list[str] = []
    owner = None
    for line in axes.get_lines():
        name = line.get_label()
        if not name.startswith("_"):
            owner = name
        elif name != "_nolegend_":
            continue
        if owner != label or line.get_drawstyle() != "default":
            continue
        dates = pd.DatetimeIndex(line.get_xdata())
        values = np.asarray(line.get_ydata(), dtype=float)
        joined = ~np.isnan(values[1:]) & ~np.isnan(values[:-1])
        across = joined & np.asarray((dates[1:] - dates[:-1]) > DAILY_YIELD_GAP)  # as durations: the index's unit varies
        found += [f"drawn straight across {dates[i]:%Y-%m-%d} to {dates[i + 1]:%Y-%m-%d}, a gap in its yields"
                  for i in np.flatnonzero(across)]
    return found


def span(dates: list[pd.Timestamp]) -> str:
    return f"{min(dates):%Y-%m-%d}..{max(dates):%Y-%m-%d} ({len(dates):,})"


def check_case(name: str, tokens: list[str]) -> bool:
    """Draw one case and check every yield-axis curve; print a line per curve; True if none failed."""
    printed: list[str] = []
    with this_thread_output_to(printed.append):
        config = resolve_start(cli.parse_args(["--no-gui", PINNED_END, NO_DAILY, *tokens]))
        figures = {country.key: build_figure(country, config) for country in COUNTRIES if getattr(config, country.show_field)}
        # The curves' labels and kinds, as the drawing prepared them.
        chosen_rates = {country.key: country.prepare(config.for_nation(country.key))[2] for country in COUNTRIES if country.key in figures}
    print(f"== {name}: {' '.join(tokens)} {PINNED_END}{'' if config.daily else ' ' + NO_DAILY}")
    if name.startswith("compared_"):
        return check_compared_values(config)
    if config.ttm:  # no curve is its source's: each is checked against the curve it is the change of
        return all([check_ttm(key, figure, config) for key, figure in figures.items()])
    passed = True
    references = _filled_references(tokens, config, figures) if config.daily else {}
    for key, figure in figures.items():
        curves = {rates.legend_label(curve, config.for_nation(key)): curve for curve in chosen_rates[key]}
        yields = {}
        drawn_lines = drawn_curves(figure.axes[0])
        for line in drawn_lines:
            if plain_yield(line.label).endswith(" Yield"):
                yields[plain_yield(line.label).removesuffix(" Yield")] = line.values
        for line in drawn_lines:
            curve = curves.get(line.label)
            if curve is not None and curve.spread:
                pair = curve.key.removeprefix("spread_").split("-")
                columns = [_column_of(term) for term in pair]
                if any(column not in yields for column in columns):
                    print(f"  {key:4} {line.label[:44]:44} FAIL  a yield it is taken from is not drawn ({', '.join(columns)})")
                    passed = False
                    continue
                months = uk_spread_by_months(*columns) if key == "uk" else pd.Series(dtype=float)
                months = months.loc[max(config.start, months.index[0]) : config.end] if not months.empty else months
                ends = months.index[-1] + pd.Timedelta(days=1) if not months.empty else pd.Timestamp.min
                by_day = line.values.loc[line.values.index >= ends]
                failures = spread_failures(by_day, yields[columns[0]], yields[columns[1]], months_broken=key in ("in", "mx", "za", "nz", "is"))
                if key == "uk":  # every day after the months on which both yields are drawn has its point
                    days = yields[columns[0]].index.intersection(yields[columns[1]].index)
                    missing = days[days >= ends].difference(by_day.index)
                    failures += [f"{len(missing)} days of both yields without a point, from {missing[0]:%Y-%m-%d}"] if len(missing) else []
                by_month = line.values.loc[line.values.index < ends]
                if key == "uk" and (list(by_month.index) != list(months.index) or not np.allclose(by_month, months, rtol=0, atol=1e-6)):
                    wrong = (by_month - months).abs().sort_values(ascending=False)
                    failures.append(f"its {len(by_month)} monthly figures are not the {len(months)} worked out, each month against the same month: {wrong.head(3).to_dict()}")
                failures += runs_across_gaps(figure.axes[0], line.label)
                status = "FAIL" if failures else "OK"
                print(f"  {key:4} {line.label[:44]:44} {status:5} {len(line.values):,} points, each {columns[0]} less {columns[1]} as drawn,"
                      " broken at its yields' gaps")
                for failure in failures[:3]:
                    print(f"         {failure}")
                passed &= not failures
                continue
            less_target = EURO_AREA_TARGET_SUFFIX if key == "eu" else LESS_TARGET_SUFFIX
            if line.label.endswith(less_target):
                column = line.label.removesuffix(less_target)
                if column not in yields:
                    print(f"  {key:4} {line.label[:44]:44} FAIL  its nominal yield is not drawn ({column})")
                    passed = False
                    continue
                failures = less_target_failures(key, line.values, yields[column])
                failures += runs_across_gaps(figure.axes[0], line.label)
                status = "FAIL" if failures else "OK"
                first = f" from {line.values.index[0]:%Y-%m-%d}" if not line.values.empty else ""
                print(f"  {key:4} {line.label[:44]:44} {status:5} {len(line.values):,} points{first}, each the {column} drawn less"
                      " its bank's target that day, broken at its gaps")
                for failure in failures[:3]:
                    print(f"         {failure}")
                passed &= not failures
                continue
            if line.label.endswith(LESS_LATER_SUFFIX):
                column = line.label.removesuffix(LESS_LATER_SUFFIX)
                if column not in yields:
                    print(f"  {key:4} {line.label[:44]:44} FAIL  its nominal yield is not drawn ({column})")
                    passed = False
                    continue
                failures = less_later_failures(key, figure.axes[0], line.label, line.values, yields[column], int(column.split("-")[0]))
                failures += runs_across_gaps(figure.axes[0], line.label)
                status = "FAIL" if failures else "OK"
                first = f" from {line.values.index[0]:%Y-%m-%d}" if not line.values.empty else ""
                print(f"  {key:4} {line.label[:44]:44} {status:5} {len(line.values):,} points{first}, each the {column} drawn less"
                      " the inflation of its term's years, dotted where they aren't over")
                for failure in failures[:3]:
                    print(f"         {failure}")
                passed &= not failures
                continue
            if plain_yield(line.label).endswith(" Yield"):
                sources = yield_sources(key, plain_yield(line.label).removesuffix(" Yield"))
            elif curve is not None and curve.key in ("policy", "policy_market"):
                sources = policy_sources(key, curve.key)
            elif curve is not None and curve.key == rates.INFLATION_KEY and config.daily:
                passed &= check_filled(key, line, references.get(key, {}).get(line.label), monthly=True)
                continue
            elif curve is not None and curve.key == rates.INFLATION_KEY:
                sources = inflation_sources(key)
            elif curve is not None and curve.key.startswith("mortgage_"):
                term = curve.key.removeprefix("mortgage_")
                sources = mortgage_sources(term, key)
                field = rates.MORTGAGE_MARGINS.get(term)
                margin = getattr(config.for_nation(key), field) if field else 0.0
                if margin:
                    # The prime rate (batch 9.4) and the UK tracker (9.5) are drawn plus their margins: their sources so, too.
                    sources = [
                        Source(f"{source.name} {margin:+g}", lambda read=source.read: read() + margin, source.monthly, source.carry_days)
                        for source in sources
                    ]
            else:
                print(f"  {key:4} {line.label[:44]:44} FAIL  not known to this tool: add its sources")
                passed = False
                continue
            read = {}
            with this_thread_output_to(None):
                for source in sources:
                    try:
                        read[source.name] = source.read()
                    except Exception as exc:  # reported, never swallowed
                        read[source.name] = pd.Series(dtype=float)
                        print(f"  {key:4} {line.label[:44]:44} note  {source.name} could not be read ({exc})", file=sys.__stdout__)
            result = match(line.values, sources, read)
            if line.label.endswith(" Yield") and (key in EURO_YIELDS or key in EUROSTAT_YIELDS or key in BPSTAT_YIELDS or key in WEBSTAT_YIELDS or key in BDE_YIELDS or key in ("in", "cn", "mx", "za", "br", "ch", "se", "nz", "is", "hu", "ro")) and not line.values.empty:
                # 9.10: a euro yield is drawn from where its sources begin in the window (a join lost would leave out its
                # first years, and every point left would still match).
                begins = min((values.index[0] for values in read.values() if not values.empty), default=None)
                wanted = max(begins, config.start).to_period("M") if begins is not None else None
                if wanted is not None and line.values.index[0].to_period("M") > wanted:
                    result.failures.append(f"drawn from {line.values.index[0]:%Y-%m}, its sources from {wanted}")
                if key == "br":  # every day with a bond of the term drawn, no other
                    with this_thread_output_to(None):
                        lacking = set(br_yield(line.label.removesuffix(" Yield")).read().loc[config.start : config.end].index) - set(line.values.index)
                    if lacking:
                        result.failures.append(f"days with a bond not drawn: {len(lacking)}, {sorted(f'{day:%Y-%m-%d}' for day in lacking)[:6]}")
                if key == "mx" and (column := line.label.removesuffix(" Yield")) in MX_BONDS:
                    # Every day with a price drawn but those whose price is wrong, by the rule worked out here.
                    with this_thread_output_to(None):
                        priced, wrong = mx_bond_yield(column), mx_wrong_days().get(column, set())
                    lacking = set(priced.loc[config.start : config.end].index) - set(line.values.index)
                    if lacking != {day for day in wrong if config.start <= day <= config.end}:
                        result.failures.append(f"days with a price not drawn {sorted(f'{day:%Y-%m-%d}' for day in lacking)[:6]}, those whose price is wrong {sorted(f'{day:%Y-%m-%d}' for day in wrong)[:6]}")
            parts = [f"{source} {span(dates)}" for source, dates in result.explained.items()]
            carried = [f"{len(gaps):,} carried from {source} (longest {max(gaps)} days)" for source, gaps in result.carried.items()]
            status = "FAIL" if result.failures else "OK"
            print(f"  {key:4} {line.label[:44]:44} {status:5} {len(line.values):,} points: {'; '.join(parts + carried) or 'none'}")
            for failure in result.failures[:5]:
                print(f"         {failure}")
            if len(result.failures) > 5:
                print(f"         ... {len(result.failures) - 5:,} more")
            passed &= not result.failures
        for axis in figure.axes[1:]:  # the right axis, and the extra axis outside it (batch 13.4)
            for line in drawn_curves(axis):
                if line.label in (PRICE_INDEX_LABEL, PRICE_INDEX_ADJUSTED_LABEL, POPULATION_LABEL) and config.daily:
                    reference = references.get(key, {}).get(line.label)
                    passed &= check_filled(key, line, reference, monthly=line.label != POPULATION_LABEL)
                elif line.label in (PRICE_INDEX_LABEL, PRICE_INDEX_ADJUSTED_LABEL):
                    passed &= check_price_index(key, line, config)
                elif line.label == POPULATION_LABEL:
                    passed &= check_population(key, line, config)
                elif name.startswith("de_gdp_") and axis is figure.axes[1] and "GDP" in line.label:
                    passed &= check_german_gdp(key, line, config)
                elif name.startswith("de_debt_") and axis is figure.axes[1] and "Debt" in line.label:
                    passed &= check_german_debt(key, line, config)
                elif name.startswith("de_interest_") and axis is figure.axes[1] and "Interest" in line.label:
                    passed &= check_german_interest(key, line, config)
                elif name == "market_values" and axis is figure.axes[1]:
                    passed &= _each_the_latest(key, line, market_values(key), config) if "(market value" in line.label else _not_at_market(key, line)
                elif name in ("jp_debts", "au_debts") and axis is figure.axes[1]:
                    passed &= check_face_and_market(key, line, config)
                elif name.startswith(("kr_amounts", "in_amounts", "cn_amounts", "mx_amounts", "za_amounts", "br_amounts", "ch_amounts", "se_amounts", "nz_amounts", "is_amounts", "eu_amounts", *(f"{nation}_amounts" for nation in CE_ADJECTIVES))) and axis is figure.axes[1]:
                    passed &= check_worked_out(key, line, config)
                elif axis is figure.axes[1] and not line.values.empty and config.master_currency is None and not config.constant_prices:
                    print(f"  {key:4} {line.label[:44]:44} right axis, derived (not compared): {span(list(line.values.index))}")
        if config.master_currency is not None:
            passed &= (check_master if config.end_rates else check_each_rate)(key, figure, config)
        if config.constant_prices and config.end_rates:
            passed &= (check_daily_constant if config.daily else check_constant)(key, figure, config)
    # The drawing's warnings, each with the bulleted lines under it (the curves
    # it names), once: the curves were prepared twice, for the chart and above.
    blocks: list[list[str]] = []
    for text in "".join(printed).splitlines():
        if "Warning" in text:
            blocks.append([text.strip()])
        elif blocks and text.strip().startswith("•") and blocks[-1]:
            blocks[-1].append(text.strip())
        elif blocks and blocks[-1]:
            blocks.append([])  # the block ended
    for block in dict.fromkeys(tuple(block) for block in blocks if block):
        print("\n".join(f"  | {text}" for text in block))
    return passed


def check_master(key: str, figure, config) -> bool:
    """A chart in the master currency (batch 30): each right-axis curve the same chart's without it, times its End's rate; True if every point is.

    The yield axis is checked above as on any chart. The rate is worked out
    here from ``fx.rate`` (the nation's currency to the master's on the End
    date), 1 on the master's own chart and where the master changes nothing.
    """
    nation = nation_by_key(key)
    target = config.master_for(key)
    with this_thread_output_to(None):
        plain = build_figure(next(country for country in COUNTRIES if country.key == key), replace(config, master_currency=None))
        found = rate(nation.currency, target, config.end) if target else None
    factor = found.value if found is not None else 1.0
    passed = True
    plain_curves = {line.label: line.values for line in drawn_curves(plain.axes[1])}
    for line in drawn_curves(figure.axes[1]):
        if line.values.empty:
            continue
        before = plain_curves.get(line.label)
        if before is None or not before.index.equals(line.values.index):
            print(f"  {key:4} {line.label[:44]:44} FAIL  not drawn on the same dates without the master currency")
            passed = False
            continue
        worst = float(((line.values / (before * factor)) - 1.0).abs().max())
        ok = worst <= TOLERANCE
        passed &= ok
        print(
            f"  {key:4} {line.label[:44]:44} {'OK' if ok else 'FAIL':5} {len(line.values):,} points, each its own currency's "
            f"x {factor:.5g} {target or nation.currency} per {nation.currency} (largest departure {worst:.1e})"
        )
    return passed


def check_each_rate(key: str, figure, config) -> bool:
    """A chart converted at each date's rate (--no-end-rates, batch 54.18): each right-axis point the same chart's own-currency curve on its date times the rate in force, worked out here from FRED's Canadian dollars per U.S. dollar; at constant prices, times the mean of its month's rates. True if every point is.

    Canada's chart in USD, from 1971 on, where that series has every rate; the U.S.' own, unchanged. France's (13.1): the francs a dollar
    was worth in each month to 1998-12 (FRED EXFRUS, the program's file), 6.55957 a euro, then FRED's U.S. dollars per euro, and on the
    three days before its first, 1999-01-04, the franc's of 1998-12, the last.
    """
    with this_thread_output_to(None):
        plain = build_figure(next(country for country in COUNTRIES if country.key == key), replace(config, master_currency=None))
        published = us_data.fred_series("DEXCAUS", revised=False).set_index("DATE")["DEXCAUS"].dropna()
        euro = us_data.fred_series("DEXUSEU", revised=False).set_index("DATE")["DEXUSEU"].dropna() if key == "fr" else None
    per_dollar = 1.0 / published  # the whole of the End's month, as its price index is
    if euro is not None:
        francs = pd.read_csv(ROOT / "ratesplot" / "data" / "g5" / "EXFRUS.csv", comment="#", index_col="date", parse_dates=True)["value"].dropna()
        per_dollar = pd.concat([6.55957 / francs, euro])  # U.S. dollars per euro
    passed = True
    plain_curves = {line.label: line.values for line in drawn_curves(plain.axes[1])}
    for line in drawn_curves(figure.axes[1]):
        if line.values.empty:
            continue
        own = plain_curves[line.label]
        dates = line.values.index
        if key == "us":
            expected, said = own.reindex(dates), "its own currency's, unchanged"
        else:
            filled = own.reindex(own.index.union(dates))
            filled = filled.interpolate(method="time") if config.daily else filled.ffill()
            if config.constant_prices:
                means = per_dollar.groupby(per_dollar.index.to_period("M")).mean()
                rates_then, said = means.reindex(dates.to_period("M")).to_numpy(), "its month's mean rate"
            else:
                rates_then, said = per_dollar.reindex(per_dollar.index.union(dates)).ffill().reindex(dates).to_numpy(), "that day's rate"
            expected = filled.reindex(dates) * rates_then
            said = f"its own currency's x {said} ({len(set(np.round(rates_then, 9))):,} rates)"
        off = (line.values / expected - 1.0).abs()
        worst = float(off.max()) if expected.notna().all() else float("inf")
        ok = worst <= TOLERANCE
        passed &= ok
        print(f"  {key:4} {line.label[:44]:44} {'OK' if ok else 'FAIL':5} {len(line.values):,} points, each {said} (largest departure {worst:.1e})")
        for when in dates[~(off <= TOLERANCE)][:3]:
            print(f"         {when:%Y-%m-%d}: drawn {line.values[when]:g}, worked out {expected[when]:g}")
    return passed


def check_ttm(key: str, figure, config) -> bool:
    """A nation's chart of TTM changes (--ttm, batch 54.17): each point worked out again from the same chart drawn without it, from a year before; True if every point is.

    Now against the same calendar day a year before (29 February's, the 28th; a month-end figure's, that month's end): in points on the yield axis, under -r and --own-revenue,
    in per cent otherwise, the price index's, the population's and the exchange rates' always, on whichever axis (54.41: the
    left one where another kind is drawn as multiples, itself still in per cent). The value of a curve's part in steps (Canada's
    yields to 2000) is the one in force; of another, on the straight line between the points either side; of the U.S.
    target range, the middle of its two limits.
    """
    start = pd.Timestamp(config.start)
    with this_thread_output_to(None):
        plain = build_figure(next(country for country in COUNTRIES if country.key == key),
                             replace(config, ttm=False, start=start - pd.DateOffset(years=1)))
    curves: dict[str, list[tuple[pd.Series, bool, bool]]] = {}  # each curve's parts: its values, in steps, a range's upper limit
    on_the_yield_axis = {line.label for line in drawn_curves(plain.axes[0])}  # drawn without --ttm: what changes in points
    for axis in plain.axes:
        label = None
        for line in axis.get_lines():
            named = series_of(line)
            if named is None:
                continue
            label = line.get_label() if not line.get_label().startswith("_") else label
            values = pd.Series(np.asarray(line.get_ydata(), dtype=float), index=pd.DatetimeIndex(line.get_xdata()).normalize()).dropna()
            if not values.empty:
                values = values.loc[~values.index.duplicated(keep="last")].sort_index()
                curves.setdefault(label, []).append((values, line.get_drawstyle().startswith("steps"), named[0].endswith(", upper limit")))

    def value_on(dates: pd.DatetimeIndex, parts: list[tuple[pd.Series, bool, bool]], upper: bool = False) -> np.ndarray:
        found = pd.Series(np.nan, index=dates.unique())  # 28 February's twice: 29 February's year-ago day too
        for values, stepped, is_upper in parts:
            if is_upper == upper:
                every = values.reindex(values.index.union(found.index)).loc[values.index[0]:values.index[-1]]
                every = every.ffill() if stepped else every.interpolate(method="time")
                found = every.reindex(found.index).combine_first(found)
        on = found.reindex(dates).to_numpy()
        if upper or not any(is_upper for *_values, is_upper in parts):
            return on
        limit = value_on(dates, parts, upper=True)
        return np.where(np.isfinite(limit), (on + limit) / 2, on)

    passed = True
    drawn = [line for axis in figure.axes for line in drawn_curves(axis)]
    for line in drawn:
        if line.values.empty:
            continue
        points = line.values.loc[~line.values.index.duplicated(keep="last")]
        if line.label not in curves:
            print(f"  {key:4} {line.label[:44]:44} FAIL  no curve of that name drawn without --ttm")
            passed = False
            continue
        dates = points.index
        before = dates - pd.DateOffset(years=1)
        for values, stepped, _upper in curves[line.label]:
            if stepped and len(values) > 2 and values.index[1:-1].is_month_end.all():
                before = before.where(~(dates.is_month_end & (dates >= values.index[0]) & (dates <= values.index[-1])), before + pd.offsets.MonthEnd(0))
        now, then = (value_on(on, curves[line.label]) for on in (dates, before))
        never_points = line.label in (PRICE_INDEX_LABEL, PRICE_INDEX_ADJUSTED_LABEL, POPULATION_LABEL) or " per " in line.label
        in_points = line.label in on_the_yield_axis or (config.in_percent and not never_points)
        expected = now - then if in_points else (now / then - 1.0) * 100.0
        off = np.abs(points.to_numpy() - expected)
        worst = float(np.nanmax(off)) if np.isfinite(expected).all() else float("inf")
        ok = worst <= 1e-6 and dates[0] >= start
        passed &= ok
        print(f"  {key:4} {line.label[:44]:44} {'OK' if ok else 'FAIL':5} {len(points):,} points, each the change {'in points' if in_points else 'in per cent'} "
              f"on the same day a year before, {span(list(dates))} (largest departure {worst:.1e})")
        for when in dates[~(off <= 1e-6)][:3]:
            print(f"         {when:%Y-%m-%d}: drawn {points[when]:g}, worked out {expected[dates.get_loc(when)]:g}")
    missing = [label for label, parts in curves.items() if parts[-1][0].loc[start:].size > 1 and label not in {line.label for line in drawn}]
    if missing:
        print(f"  {key:4} FAIL  no change drawn of {', '.join(missing)}")
    return passed and not missing


def price_index(nation: str) -> pd.Series:
    """A nation's consumer price index read on its own (batch 13.2), by month (a ``Period`` index): FRED's, Statistics Canada's, the Bundesbank's whole series; the UK's built-in millennium index, then the ONS's D7BT from its first month; France's, Portugal's and Italy's (batch 14.3) ``euro_price_index``."""
    if nation == "uk":
        ons = _clean(uk_data.ons_download("D7BT", "months"))
        millennium = built_in("millennium CPI", EMBEDDED_UK_CPI_HISTORY).read()
        values = pd.concat([millennium.loc[millennium.index < ons.index[0].replace(day=1)], ons])
    elif nation in EURO_PRICE_INDEXES:
        return euro_price_index(*EURO_PRICE_INDEXES[nation])
    else:
        values = {
            "us": fred(us_data.US_CPI_SERIES_ID),
            "cdn": statcan("18100004", "v41690973", "CPI"),
            "de": german_price_source(),
            "jp": imf_jp_cpi(),
            "au": au_price_source(),
            "kr": imf_kr_cpi(),
            "in": imf_in_cpi(),
            "cn": imf_cn_cpi(),
            "mx": mx_price_source(),
            "za": bis_za_cpi(),
            "br": imf_br_cpi(),
            "ch": imf_ch_cpi(),
            "nz": imf_nz_cpi(),
            "is": bis_is_cpi(),
        }[nation].read()
    return values.groupby(values.index.to_period("M")).last()


# The euro area's nations after Germany (batch 14.3): each one's Eurostat code and FRED's copy of its national index,
# written out here, not taken from the program's ``euro_data``.
EURO_PRICE_INDEXES = {
    "fr": ("FR", "FRACPIALLMINMEI"), "pt": ("PT", "PRTCPIALLMINMEI"), "it": ("IT", "ITACPIALLMINMEI"), "es": ("ES", "ESPCPIALLMINMEI"),
    "nl": ("NL", "NLDCPIALLMINMEI"), "fi": ("FI", "FINCPIALLMINMEI"), "ie": ("IE", "IRLCPIALLMINMEI"),
    "dk": ("DK", "DNKCPIALLMINMEI"),
    "no": ("NO", "NORCPIALLMINMEI"),
    "se": ("SE", "SWECPIALLMINMEI"),
    "eu": ("EU27_2020", None),  # nothing before the harmonised index (batch 14.3)
    "pl": ("PL", "POLCPIALLMINMEI"), "cz": ("CZ", "BIS M.CZ.628"), "hu": ("HU", "HUNCPIALLMINMEI"), "ro": ("RO", "BIS M.RO.628"),  # the BIS's long series, FRED's being later or none (14.3)
}
# Those whose national index was quarterly until the harmonised one began (decision 211: Ireland's, its figures of
# February, May, August and November), by Eurostat's code.
QUARTERLY_PRICE_INDEXES = ("IE",)


def euro_price_index(geo: str, national_code: str | None) -> pd.Series:
    """A euro-area nation's consumer price index read on its own (batch 14.3: France's, Portugal's, Italy's, Spain's, the Netherlands', Finland's, Ireland's, Denmark's, Norway's, Sweden's, Poland's, Czechia's, Hungary's, Romania's), by month (a ``Period`` index): Eurostat's harmonised index (prc_hicp_minr) whole, and before its first month FRED's copy of the national index (the OECD's) scaled to it at that month (a quarterly one, ``QUARTERLY_PRICE_INDEXES``, each figure its quarter's, scaled at the harmonised one's first middle month of a quarter).

    FRED's series is asked here whole, not read from its bake as the drawing
    reads it (a stopped series, never asked there), so the check covers the
    bake too.
    """
    harmonised = _clean(de_data.parse_jsonstat(de_data.eurostat_download("prc_hicp_minr", geo=geo), "I25"))
    harmonised = harmonised.groupby(harmonised.index.to_period("M")).last()
    if national_code is None:
        return harmonised
    national = _clean(_bis_za_whole(bis_data.BIS_PRICES_FLOW, national_code.removeprefix("BIS "))) if national_code.startswith("BIS ") else fred(national_code).read()
    national = national.groupby(national.index.to_period("M")).last()
    first = join = harmonised.index[0]
    if geo in QUARTERLY_PRICE_INDEXES:
        middles = national[national.index.month % 3 == 2]
        quarters = pd.Series(middles.to_numpy(), index=middles.index.asfreq("Q"))
        months = pd.period_range(quarters.index[0].asfreq("M", "start"), quarters.index[-1].asfreq("M", "end"), freq="M")
        national = pd.Series(quarters.reindex(months.asfreq("Q")).to_numpy(), index=months)
        join = next(month for month in harmonised.index if month.month % 3 == 2)
    older = national * (float(harmonised.loc[join]) / float(national.loc[join]))
    return pd.concat([older.loc[older.index < first], harmonised])


def filled_index(index: pd.Series, dates) -> np.ndarray:
    """``index`` (by month, a ``Period`` index) filled in on each of ``dates`` as Daily values fill it in (batch 42.2); missing before its first month.

    The rule restated from the program's description, not from its code: each
    month's value pinned at its middle (its first day plus half its days,
    rounded down), a straight line by days between two months the index has
    (across a month it lacks, as the U.S.' 2025-10, the line between the months
    either side), the first month's value held from its first day to its
    middle and the last month's after its middle; nothing before the first
    month's first day. Days are counted from an epoch in seconds, so dates in
    any unit (microseconds, nanoseconds) count alike.
    """
    firsts = index.index.to_timestamp()
    pins = firsts + pd.to_timedelta(firsts.days_in_month // 2, unit="D")
    when = pd.DatetimeIndex(dates)

    def days(moments: pd.DatetimeIndex) -> np.ndarray:
        return np.asarray((moments - DAY_COUNT_EPOCH) / pd.Timedelta(days=1), dtype=float)

    values = np.interp(days(when), days(pins), index.to_numpy(dtype=float))
    values[when < firsts[0]] = np.nan
    return values


# The figures equal to the one before them (batch 54.52), which a change of the drawn curve's value cannot show: nation and
# a word of the curve's name, with the months to the figure before and the figures' dates. Found 2026-12-25 in what each
# source publishes, all but the UK's local government debt, whose quarters from 1975 to 1986 only carry March's figure on.
EQUAL_FIGURES = {
    ("cdn", "Federal"): (12, ("1871-12-31", "1872-12-31", "1891-12-31", "1892-12-31", "1896-12-31", "1910-12-31", "1924-12-31")),
    ("uk", "GDP"): (12, ("1928-12-31",)),
    ("uk", "Interest"): (3, ("1949-03-31", "1949-06-30", "1950-03-31", "1950-06-30", "1959-06-30")),
    ("kr", "Central Government Interest"): (12, ("1987-12-31",)),
    ("mx", "Federal Interest"): (1, ("1980-11-30",)),
    ("za", "National Government Debt"): (3, ("1961-03-31",)),
    ("nz", "General Government Debt"): (3, ("2012-03-31",)),  # 2026-12-26
}


def observed_anew(key: str, label: str, values: pd.Series, *, daily: bool) -> pd.Series:
    """Whether each point of a curve in current prices is an amount of its own: a change of value, or a figure equal to the one before it (``EQUAL_FIGURES``): with Daily values each day between the two and the figure's own, otherwise the first point on or after its date."""
    changed = values.ne(values.shift())
    for (nation, word), (months, dates) in EQUAL_FIGURES.items():
        for date in pd.to_datetime(dates) if nation == key and word in label else ():
            if daily:
                changed |= (values.index > date - pd.DateOffset(months=months) + pd.offsets.MonthEnd(0)) & (values.index <= date)
            elif values.index[0] <= date <= values.index[-1]:
                changed.loc[values.index[values.index >= date][0]] = True
    return changed


# What each level of U.S. government pays (58.2): FRED's price indexes by the quarter and by the year, written out here, not
# taken from ``level_prices``, by the first word of a curve's name; the states' and the local governments' is one.
PAID_BY = {"Federal": ("B823RG3Q086SBEA", "B823RG3A086NBEA"), **dict.fromkeys(("State", "Local"), ("B829RG3Q086SBEA", "B829RG3A086NBEA")),
           **dict.fromkeys(("Aggregate", "TTM"), ("B822RG3Q086SBEA", "B822RG3A086NBEA"))}


def paid_index(label: str, *, filled: bool) -> pd.Series:
    """The price index a U.S. curve of debt or interest is divided by under --constant:own, by month (a ``Period`` index): each quarter's for its three months, or a third of the way from one quarter's middle month to the next; a year's before 1947, or a twelfth."""
    quarters, years = (_clean(us_data.fetch_fred_csv(code).set_index("DATE")[code]) for code in PAID_BY[label.split()[0]])
    found: dict[pd.Period, float] = {}
    for year in range(1929, 1947):  # a year's middle is the end of June
        here, before, after = (years.get(pd.Timestamp(year + step, 1, 1), np.nan) for step in (0, -1, 1))
        for month in range(1, 13):
            past = month - 6.5  # months from the year's middle to the month's
            to = after if past > 0 else before
            found[pd.Period(year=year, month=month, freq="M")] = here + (to - here) * abs(past) / 12 if filled and to == to else here
    values = quarters.to_numpy()
    for place, first in enumerate(quarters.index):
        month = pd.Period(first, "M")
        earlier, here, later = values[max(place - 1, 0)], values[place], values[min(place + 1, len(values) - 1)]
        found |= {month: (earlier + 2 * here) / 3, month + 1: here, month + 2: (2 * here + later) / 3} if filled else dict.fromkeys((month, month + 1, month + 2), here)
    return pd.Series(found).sort_index()


def own_base(end: pd.Timestamp) -> pd.Period:
    """The month a chart's amounts are in under --constant:own: the middle one of the last quarter published, on or before the End."""
    quarters = _clean(us_data.fetch_fred_csv("B822RG3Q086SBEA").set_index("DATE")["B822RG3Q086SBEA"])
    return max(month for month in (pd.Period(first, "M") + 1 for first in quarters.index) if month.to_timestamp() <= end)


def check_daily_constant(key: str, figure, config) -> bool:
    """A chart at constant prices with Daily values on (2026-11-22): each right-axis curve against the same chart's in current prices, drawn with Daily values too; True if every point is explained.

    Worked out here on its own: each amount in current prices divided by the
    index filled in (``filled_index``, the index read by ``price_index`` and
    cut to its months on or before the End) on the day the amount is observed,
    times the index of the base month, the last on or before the End. An
    amount is observed where the current-price curve changes value or repeats a
    figure (``observed_anew``), and held
    until its next (a figure carried to the End past its last); the
    window's first point counts as observed on its own day (with Daily values
    an amount changes every day it is filled in: a case whose window began in
    a held stretch would fail here, and need a start elsewhere). Every point
    observed on or after the index's first month's first day must be drawn,
    and none observed before it. Unlike ``check_constant`` (Daily values off,
    each month's index held across it), every line drawn in current prices is
    looked for at constant prices, so a line drawn blank fails (9.3's France).
    """
    with this_thread_output_to(None):
        plain = build_figure(next(country for country in COUNTRIES if country.key == key), replace(config, constant_prices=False, own_prices=False))
        index = price_index(key)
    index = index.loc[index.index <= pd.Period(config.end, "M")]
    if index.empty:
        print(f"  {key:4} no index on or before the End {config.end:%Y-%m-%d}: drawn in current prices")
        return True
    base_month = own_base(config.end) if config.own_prices else index.index[-1]
    consumers, base_value = index, float(index[base_month])
    first_day = index.index[0].to_timestamp()
    drawn = {line.label.replace(" at Own Prices", ""): line.values.dropna() for line in drawn_curves(figure.axes[1])}
    named = sorted(line.label for line in drawn_curves(figure.axes[1]))
    passed = True
    for line in drawn_curves(plain.axes[1]):
        before = line.values.dropna()
        if before.empty:
            continue
        label = line.label.replace("TTM Nominal GDP", "TTM GDP")
        index = consumers
        if config.own_prices and "GDP" not in label:
            index = paid_index(label, filled=True)
        base_value = float(index[base_month])
        first_day = index.index[0].to_timestamp()
        values = drawn.pop(label, pd.Series(dtype=float))
        changed = observed_anew(key, line.label, before, daily=True)  # the first point counts as observed on its own day
        observed = pd.Series(before.index.where(changed), index=before.index).ffill()
        priced = observed >= first_day
        failures: list[str] = []
        extra = values.index.difference(before.index)
        failures += [f"{when:%Y-%m-%d} {values[when]:.6g}: drawn, but not in current prices" for when in extra[:3]]
        early = values.index.intersection(before.index[~priced])
        failures += [f"{when:%Y-%m-%d} {values[when]:.6g}: drawn, though observed {observed[when]:%Y-%m-%d}, before the index begins" for when in early[:3]]
        missing = before.index[priced].difference(values.index)
        failures += [f"{when:%Y-%m-%d}: not drawn, though observed {observed[when]:%Y-%m-%d}, after the index begins" for when in missing[:3]]
        both = values.index.intersection(before.index[priced])
        expected = before[both].to_numpy(dtype=float) * base_value / filled_index(index, observed[both])
        wrong = ~np.isclose(values[both].to_numpy(dtype=float), expected, rtol=TOLERANCE, atol=0)
        failures += [
            f"{when:%Y-%m-%d} {values[when]:.6g}: expected {expected[at]:.6g} (observed {observed[when]:%Y-%m-%d})"
            for at, when in zip(np.flatnonzero(wrong)[:5], both[wrong][:5])
        ]
        held = int((pd.DatetimeIndex(observed[both]) != both).sum())
        ok = not (len(extra) or len(early) or len(missing) or wrong.any())
        passed &= ok
        print(
            f"  {key:4} {label[:44]:44} {'OK' if ok else 'FAIL':5} {len(values):,} points at {base_month} prices "
            f"(index {base_value:g}), each over the index filled in on its day ({held:,} held from an earlier day); "
            f"{int((~priced).sum()):,} not drawn, before the index ({index.index[0]}); {span(list(both)) if len(both) else 'none'}"
        )
        for failure in failures:
            print(f"         {failure}")
        if len(extra) + len(early) + len(missing) + int(wrong.sum()) > len(failures):
            print(f"         ... {len(extra):,} drawn outside current prices, {len(early):,} before the index, "
                  f"{len(missing):,} not drawn, {int(wrong.sum()):,} different in all")
    for label, values in drawn.items():
        if not values.empty:
            print(f"  {key:4} {label[:44]:44} FAIL  not drawn in current prices")
            passed = False
    return passed and _named_own(named, config)


def _named_own(named: list[str], config) -> bool:
    """Whether the right axis's curves, but GDP, say that they are at own prices, and only under --constant:own (58.2)."""
    wrong = [label for label in named if (" at Own Prices" in label) != (config.own_prices and "GDP" not in label)]
    for label in wrong:
        print(f"  {label[:60]} FAIL  its name is wrong about own prices")
    return not wrong


def check_constant(key: str, figure, config) -> bool:
    """A chart at constant prices (batch 13.2): each right-axis curve against the same chart's in current prices; True if every point is explained.

    Worked out here on its own: the index (``price_index``) of the month
    each amount was observed in (the last change of the current-price
    curve on or before the point, or figure it repeats, ``observed_anew``; the latest month published, if its own is
    not), against the index of the last month on or before the End. A
    curve's first run, observed before its first point (or on it, where the
    curve begins inside the window), is matched with the index of any of
    the 15 months to its first point; a point not drawn must be one
    observed before the index begins.
    """
    with this_thread_output_to(None):
        plain = build_figure(next(country for country in COUNTRIES if country.key == key), replace(config, constant_prices=False, own_prices=False))
        index = price_index(key)
    base = index.loc[index.index <= pd.Period(config.end, "M")]
    if base.empty:
        print(f"  {key:4} no index on or before the End {config.end:%Y-%m-%d}: drawn in current prices")
        return True
    base_month = own_base(config.end) if config.own_prices else base.index[-1]
    consumers, base_value = index, float(index[base_month])

    def at(month: pd.Period) -> float:
        known = index.loc[index.index <= month]
        return float(known.iloc[-1]) if not known.empty else np.nan

    passed = True
    plain_curves = {line.label.replace("TTM Nominal GDP", "TTM GDP"): line.values for line in drawn_curves(plain.axes[1])}
    for line in drawn_curves(figure.axes[1]):
        if line.values.empty:
            continue
        before = plain_curves.get(line.label.replace(" at Own Prices", ""))
        index = paid_index(line.label, filled=False) if config.own_prices and "GDP" not in line.label else consumers
        base_value = float(index[base_month])
        if before is None:
            print(f"  {key:4} {line.label[:44]:44} FAIL  not drawn in current prices")
            passed = False
            continue
        changed = observed_anew(key, line.label, before, daily=False)
        changed.iloc[0] = False  # the first point's observation is before the window
        observed = pd.Series(before.index.where(changed), index=before.index).ffill()
        failures: list[str] = []
        first_run = 0
        for when, value in line.values.items():
            if when not in before.index:
                failures.append(f"{when:%Y-%m-%d}: drawn, but not in current prices")
                continue
            ratio = value / before[when]
            seen = observed[when]
            if pd.isna(seen):
                # The first run: observed before its first point, in one of the 15 months before it (or on it,
                # where the curve begins inside the window: Canada's aggregate debt in 1933).
                first = pd.Period(before.index[0], "M")
                months = pd.period_range(first - 15, first, freq="M")
                if not any(abs(ratio / (base_value / at(month)) - 1.0) <= TOLERANCE for month in months):
                    failures.append(f"{when:%Y-%m-%d}: {value:.6g}, no month's index in the 15 before explains it")
                first_run += 1
                continue
            expected = base_value / at(pd.Period(seen, "M"))
            if not abs(ratio / expected - 1.0) <= TOLERANCE:
                failures.append(f"{when:%Y-%m-%d}: {value:.6g}, expected {before[when] * expected:.6g} (observed {seen:%Y-%m-%d})")
        missing = before.index.difference(line.values.index)
        late = [when for when in missing if pd.notna(observed[when]) and pd.Period(observed[when], "M") >= index.index[0]]
        failures += [f"{when:%Y-%m-%d}: not drawn, though observed after the index begins" for when in late[:3]]
        ok = not failures
        passed &= ok
        print(
            f"  {key:4} {line.label[:44]:44} {'OK' if ok else 'FAIL':5} {len(line.values):,} points at {base_month} prices "
            f"(index {base_value:g}), {first_run:,} of them observed before the window; "
            f"{len(missing):,} not drawn, before the index ({index.index[0]})"
        )
        for failure in failures[:5]:
            print(f"         {failure}")
    return passed and _named_own([line.label for line in drawn_curves(figure.axes[1]) if not line.values.empty], config)


def adjusted_price_index(nation: str) -> tuple[str, pd.Series]:
    """A nation's seasonally adjusted consumer price index read on its own (batch 13.4), by month (a ``Period`` index), with its source's name: FRED's, Statistics Canada's, the Bundesbank's whole series."""
    source = {
        "us": fred(us_data.US_CPI_SA_SERIES_ID),
        "cdn": statcan(STATCAN_CDN_CPI_SA_TABLE, STATCAN_CDN_CPI_SA_VECTOR, "CPI, seasonally adjusted"),
        "de": Source("Bundesbank BBDP1 CPI, seasonally adjusted", lambda: _clean(de_data.bundesbank_download(*de_data.DE_CPI_SA_SERIES))),
    }[nation]
    values = source.read()
    return source.name, values.groupby(values.index.to_period("M")).last()


def check_price_index(key: str, line: Drawn, config) -> bool:
    """The consumer price index drawn (batch 13.4): each point its month's index, every month of it in the window drawn; True if so.

    Worked out here on its own: the seasonally adjusted index where --cpi:sa
    draws one (``adjusted_price_index``), else the unadjusted one
    (``price_index``), the UK's under --cpi:sa too; its legend name must say
    which. Each month is dated by its first day; the window takes the months
    whose first day is in it.
    """
    adjusted = config.price_index_adjusted and key in SEASONALLY_ADJUSTED_NATIONS
    wanted = PRICE_INDEX_ADJUSTED_LABEL if adjusted else PRICE_INDEX_LABEL
    if line.label != wanted:
        print(f"  {key:4} {line.label[:44]:44} FAIL  named so, but the index drawn should be named {wanted!r}")
        return False
    try:
        with this_thread_output_to(None):
            name, index = adjusted_price_index(key) if adjusted else (f"{key}'s index, as check_constant reads it", price_index(key))
    except Exception as exc:  # reported, never swallowed
        print(f"  {key:4} {line.label[:44]:44} FAIL  its source could not be read ({exc})")
        return False
    expected = pd.Series(index.to_numpy(dtype=float), index=index.index.to_timestamp())
    return _each_point_is(key, line, expected, config, "the index", f"its month's index ({name}; the index from {index.index[0]})")


def population(nation: str) -> pd.Series:
    """A nation's population read on its own (batch 13.5), in persons, by date: each source's whole series, the older until the newer begins; a quarter dated by its middle, as its reader dates it for -p."""

    def by_middle(quarters: pd.Series) -> pd.Series:
        return quarters.set_axis(pd.DatetimeIndex(quarters.index.to_period("Q").start_time + pd.Timedelta(days=45)))

    if nation == "us":
        return fred(us_data.US_POPULATION_SERIES_ID).read() * 1000.0
    if nation == "au":  # 14.3: the ABS's quarters, each at its end, and before them the World Bank's June figures on FRED
        quarters = abs_whole("ERP_Q,1.0.0", "1.3.TOT.AUS.Q")
        years = fred("POPTOTAUA647NWDB").read()
        years = years.set_axis(years.index + pd.DateOffset(months=5, days=29))
        return pd.concat([years.loc[years.index < quarters.index[0]], quarters])
    if nation in ("jp", "kr", "in", "cn", "mx", "za", "br", "ch", "nz", "is"):  # 14.3: the World Bank's midyear estimates on FRED, each year dated by its middle
        values = fred({"jp": "POPTOTJPA647NWDB", "kr": "POPTOTKRA647NWDB", "in": "POPTOTINA647NWDB", "cn": "POPTOTCNA647NWDB", "mx": "POPTOTMXA647NWDB", "za": "POPTOTZAA647NWDB", "br": "POPTOTBRA647NWDB", "ch": "POPTOTCHA647NWDB", "nz": "POPTOTNZA647NWDB", "is": "POPTOTISA647NWDB"}[nation]).read()
        return values.set_axis(values.index + pd.DateOffset(months=6))
    if nation == "eu":  # 14.3: the same, of the 27
        return by_middle(_clean(de_data.parse_jsonstat(de_data.eurostat_download("namq_10_pe", geo="EU27_2020"), "THS_PER")) * 1000.0)
    if nation == "se" or nation in CE_ADJECTIVES:  # 14.3: Eurostat's quarters alone
        return by_middle(_clean(de_data.parse_jsonstat(de_data.eurostat_download("namq_10_pe", geo=nation.upper()), "THS_PER")) * 1000.0)
    if nation == "cdn":
        older = built_in("Canada's estimates", EMBEDDED_CDN_POPULATION_HISTORY).read()
        newer = statcan(STATCAN_CDN_POPULATION_TABLE, STATCAN_CDN_POPULATION_VECTOR, "population").read()
    elif nation == "uk":
        older = built_in("the Bank of England's estimates", EMBEDDED_UK_POPULATION_HISTORY).read()
        newer = by_middle(_clean(uk_data.ons_download("EBAQ", "quarters")) * 1000.0)
    else:
        annual = _clean(de_data.parse_jsonstat(de_data.eurostat_download("demo_pjan"), "NR"))
        west = built_in("the Bundesbank's long series", EMBEDDED_DE_WEST_POPULATION).read() * 1000.0
        older = pd.concat([west, annual.set_axis(pd.DatetimeIndex(annual.index.to_period("Y").start_time))])
        newer = by_middle(_clean(de_data.parse_jsonstat(de_data.eurostat_download("namq_10_pe"), "THS_PER")) * 1000.0)
    return pd.concat([older.loc[older.index < newer.index[0]], newer])


def check_population(key: str, line: Drawn, config) -> bool:
    """The population drawn (batch 13.5): each point its date's estimate, every estimate in the window drawn, the same under -p; True if so.

    Worked out here on its own (``population``). A count, so never divided.
    """
    try:
        with this_thread_output_to(None):
            people = population(key)
    except Exception as exc:  # reported, never swallowed
        print(f"  {key:4} {line.label[:44]:44} FAIL  its source could not be read ({exc})")
        return False
    return _each_point_is(key, line, people, config, "the population", f"its date's estimate (the estimates from {people.index[0]:%Y-%m-%d})")


def german_gdp() -> tuple[pd.Series, pd.Series, pd.Series]:
    """Germany's TTM GDP worked out here on its own (batch 16), in euros, by the date each describes; with the published figures per person to 1959, and West Germany's annual averages at unification, in persons.

    From the saved extracts of the Federal Statistical Office's tables, read by
    this tool and not by the bake, and Eurostat's whole series: the narrow years to
    1959; the whole territory's 1960 to 1969 raised by the ratio at 1970, in equal
    steps of the logarithm over 1965 to 1969; the four-quarter sums from 1970-12-31,
    until Eurostat's first sum, 1991-12-31; Eurostat's on.
    """
    raw = ROOT / "tools" / "de_fixtures" / "raw"
    with (raw / "destatis_81000_117_gdp.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    def table(territory: str, kind: str, first: int, last: int) -> pd.Series:
        found = {int(row["Jahr"]): float(row["Wert"]) for row in rows if row["Gebiet1"] == territory and row["Merkmal2"] == kind and first <= int(row["Jahr"]) <= last}
        return pd.Series(found, dtype=float)

    def at_year_ends(values: pd.Series) -> pd.Series:
        return values.set_axis(pd.DatetimeIndex([pd.Timestamp(year, 12, 31) for year in values.index]))

    narrow_territory = "Früheres Bundesgebiet (ohne Berlin-West und Saarland)"
    narrow = table(narrow_territory, "in jeweiligen Preisen", 1950, 1959)
    each = table(narrow_territory, "in jeweiligen Preisen je Einwohner", 1950, 1959)
    old = table("Früheres Bundesgebiet", "in jeweiligen Preisen", 1960, 1970)
    with (raw / "destatis_fs18_s27_gdp_q.csv").open(encoding="utf-8", newline="") as file:
        lines = [line for line in csv.reader(file) if "Vj" in line[1]]
    dates = pd.date_range("1970-03-31", "1991-12-31", freq="QE")
    assert len(lines) == len(dates)
    sums = pd.Series([float(line[2]) for line in lines], index=dates).rolling(4).sum().dropna()
    ratio = sums.iloc[0] / old.loc[1970]
    scaled = pd.Series({year: old.loc[year] * ratio ** (max(year - 1965, 0) / 4) for year in range(1960, 1970)})
    quarters = _clean(de_data.parse_jsonstat(de_data.eurostat_download("namq_10_gdp"), de_data.EUROSTAT_QUERIES["namq_10_gdp"][1])) * 1e6
    unified = quarters.rolling(4).sum().dropna()
    west = pd.concat([at_year_ends(narrow), at_year_ends(scaled), sums]) * 1e9
    joined = pd.concat([west.loc[west.index < unified.index[0]], unified])
    averages = pd.Series({pd.Timestamp(date): value * 1000.0 for date, value in EMBEDDED_DE_WEST_POPULATION_AT_UNIFICATION})
    return joined, at_year_ends(each), averages


def german_debts() -> tuple[dict[str, pd.Series], pd.Series]:
    """Germany's debt worked out here on its own (batch 16), in euros, by the date each describes: the total and each level, keyed by the word in its curve's name; with the people the Office's figure per person implies, to 1959

    From the saved extract of the Federal Statistical Office's table, read by this
    tool and not by the bake, and the ECB's and Eurostat's whole series. The total: the
    table's, raised by the ratio at 1991 in equal steps of the logarithm over 1986 to
    1990; the ECB's year ends; Eurostat's quarters. A level: the table's, raised by the
    ratio at the end of 2000 over 1995 to 1999; Eurostat's quarters.
    """
    with (ROOT / "tools" / "de_fixtures" / "raw" / "destatis_fs14_r5_debt.csv").open(encoding="utf-8", newline="") as file:
        lines = [line for line in csv.reader(file) if re.match(r"\d{4}-\d\d-\d\d|\d\d\.\d\d\.\d{4}", line[0])]
    years = [int(re.search(r"\d{4}", line[0]).group()) for line in lines]
    assert years == [*range(1950, 1960), *range(1960, 2001)]
    dates = pd.DatetimeIndex([pd.Timestamp(year, 3 if year < 1960 else 12, 31) for year in years])

    def table(column: int, places: int = 2) -> pd.Series:
        return pd.Series([round(float(line[column]), places) for line in lines], index=dates)

    def raised(office: pd.Series, ratio: float, ramp_from: int) -> pd.Series:
        return office * ratio ** np.clip((office.index.year.to_numpy() - ramp_from) / 4, 0, 1)

    total = table(1) * 1e6
    annual = de_data.ecb_series(*de_data.ECB_ANNUAL_DEBT, revised=True)
    quarters = de_data.eurostat_series("gov_10q_ggdebt", sector="S13")
    older = raised(total.loc[:"1990-12-31"], annual.loc["1991-12-31"] / total.loc["1991-12-31"], 1986)
    debts = {"General Government": pd.concat([older, annual.loc[annual.index < quarters.index[0]], quarters])}
    for word, column, sector in (("Federal", 3, "S1311"), ("Länder", 5, "S1312"), ("Local", 7, "S1313")):
        office = table(column) * 1e6
        live = de_data.eurostat_series("gov_10q_ggdebt", sector=sector)
        debts[word] = pd.concat([raised(office.loc[office.index < live.index[0]], live.loc["2000-12-31"] / office.loc["2000-12-31"], 1995), live])
    return debts, total.loc[:"1959-03-31"] / table(2, 4).loc[:"1959-03-31"]


def german_interest() -> dict[str, pd.Series]:
    """Germany's interest paid worked out here on its own (batch 16, 16.6), in euros, by the year each describes: the total and each level, keyed by the words in its curve's name, the levels first.

    From the saved extracts of the Federal Statistical Office's two publications, read
    by this tool and not by the bake (the spending side's line 40, "Vermögenseinkommen",
    under its year headings), and Eurostat's whole series: the total's years 1950 to 1969
    from the transcription of an older edition (16.7), 1966 to 1969 by the ramp to the
    newer one's 1970; West Germany's years to 1990;
    all of Germany's from 1991 until Eurostat's begin (the total's years from 1995, a
    level's four-quarter sums from 2002); then Eurostat's, the total's years until its
    quarters' first sum (2002).
    """
    raw = ROOT / "tools" / "de_fixtures" / "raw"

    def office(name: str, sheet: str) -> pd.Series:
        with (raw / name).open(encoding="utf-8", newline="") as file:
            rows = [row[1:] for row in csv.reader(file) if row[0] == sheet]
        heading = next(row for row in rows if len(row) > 2 and row[2] == "Gegenstand der Nachweisung")
        paid = next(row for row in rows if len(row) > 2 and row[0] == "40" and row[2] == "Vermögenseinkommen")
        years = {int(cell[:4]): float(paid[column]) for column, cell in enumerate(heading) if re.match(r"\d{4}(\.0)?$|\d{4}-01-01", cell)}
        return pd.Series({pd.Timestamp(year, 12, 31): round(value, 3) * 1e9 for year, value in sorted(years.items())})

    def sums(sector: str) -> pd.Series:
        return de_data.eurostat_series("gov_10q_ggnfa", sector=sector).rolling(4).sum().dropna()

    def joined(sheet: str, live: pd.Series) -> pd.Series:
        west, unified = office("destatis_fs18_s29_interest.csv", sheet), office("destatis_fs18_r14_interest.csv", sheet)
        return pd.concat([west.loc[:"1990-12-31"], unified.loc["1991-12-31":].loc[lambda s: s.index < live.index[0]], live])

    found = {word: joined(sheet, sums(sector)) for word, sheet, sector in (("Federal", "3.4.3.4", "S1311"), ("Länder", "3.4.3.5", "S1312"), ("Local", "3.4.3.6", "S1313"))}
    quarters = sums("S13")
    annual = de_data.eurostat_series("gov_10dd_edpt1", sector="S13", na_item="D41PAY")
    # The total's years before 1970 (16.7): the transcription of Fachserie 18 Reihe S.7's table 23, in
    # millions of DM, read here on its own: without the Saarland and West Berlin to 1959, with them
    # from 1960; at 1.95583 marks per euro; 1966 to 1969 brought towards Reihe S.29's level by the
    # ratio of the two editions' 1970, in equal steps of the logarithm from 1965 (decision 118's ramp,
    # as for GDP's older basis).
    with (raw / "destatis_fs18_s7_interest.csv").open(encoding="utf-8", newline="") as file:
        typed = [row for row in csv.reader(file) if row and re.fullmatch(r"\d{4}", row[0])]
    typed_years = {int(year): float(value) * 1e6 / 1.95583 for year, territory, value in typed
                   if (territory == "mit Saarland und Berlin") == (int(year) >= 1960)}
    ratio = office("destatis_fs18_s29_interest.csv", "3.4.3.2").loc["1970-12-31"] / typed_years[1970]
    early = pd.Series({pd.Timestamp(year, 12, 31): value * ratio ** (max(year - 1965, 0) / 4) for year, value in typed_years.items() if year < 1970})
    found["TTM Interest Payable"] = pd.concat([early, joined("3.4.3.2", pd.concat([annual.loc[annual.index < quarters.index[0]], quarters]))])
    return found


def check_german_debt(key: str, line: Drawn, config) -> bool:
    """Germany's debt or a level's drawn from 1950 (batch 16), each point the latest figure on or before it (``german_debts``), in euros, per person or over GDP; True if so (``_check_german_amount``)."""
    with this_thread_output_to(None):
        debts, office_people = german_debts()
    return _check_german_amount(key, line, config, debts, office_people, "debt")


def check_german_interest(key: str, line: Drawn, config) -> bool:
    """Germany's interest drawn from 1950, or a level's from 1970 (batch 16, 16.6 and 16.7), each point the latest figure on or before it (``german_interest``), in euros, per person or over GDP; True if so (``_check_german_amount``).

    Per person to 1959 over the people GDP's published figures per person imply: the
    interest leaves out the Saarland and West Berlin there, as that GDP does.
    """
    with this_thread_output_to(None):
        interest = german_interest()
        gdp, each, _averages = german_gdp()
    return _check_german_amount(key, line, config, interest, gdp.loc[each.index] / each, "interest")


def _check_german_amount(key: str, line: Drawn, config, amounts: dict[str, pd.Series], office_people: pd.Series | None, what: str) -> bool:
    """Germany's debt or interest, or a level's, drawn from 1950 (batch 16), each point the latest figure on or before it, in euros, per person or over GDP; True if every point is, and every figure in the window drawn.

    ``amounts``: the figures worked out here, keyed by a word of the curve's name (the
    first key in the name is taken). Per person, worked out here on its own: over the
    people the Office's figure implies to 1959 (``office_people``, the debt's); 1990's
    figure over West Germany's annual averages, log-linear between their middles, on its
    own date; any other over the population on the chart date it first shows on. Over
    GDP: over the GDP on that chart date.
    """
    with this_thread_output_to(None):
        gdp, _each, averages = german_gdp()
        people = population("de")
    word = next((word for word in amounts if word in line.label), None)
    if word is None:
        print(f"  {key:4} {line.label[:44]:44} FAIL  no such {what} among those worked out here")
        return False
    figures = amounts[word]
    # A chart starting after a figure draws it carried from its start (16.5): the last on or before
    # the start is in the window too, its value expected on the first date drawn.
    before = figures.index[figures.index <= pd.Timestamp(config.start)]
    first = before[-1] if len(before) else pd.Timestamp(config.start)
    figures = figures.loc[(figures.index >= first) & (figures.index <= pd.Timestamp(config.end))]
    if config.relative:  # no GDP before the first: no ratio there
        figures = figures.loc[figures.index >= gdp.index[0]]
    drawn_dates = line.values.index
    failures: list[str] = []
    missing = [when for when in figures.index if when <= drawn_dates[-1] and not ((drawn_dates >= when) & (drawn_dates < when + pd.Timedelta(days=62))).any()]
    failures += [f"{when:%Y-%m-%d}: a figure, {figures[when]:g}, not drawn" for when in missing[:3]]
    if len(drawn_dates) and drawn_dates[0] < figures.index[0]:
        failures.append(f"{drawn_dates[0]:%Y-%m-%d}: drawn before the first figure, {figures.index[0]:%Y-%m-%d}")

    def log_linear(when: pd.Timestamp, estimates: pd.Series) -> float:
        return float(np.exp(np.interp(when.value, pd.DatetimeIndex(estimates.index).as_unit("ns").asi8, np.log(estimates.to_numpy(dtype=float)))))

    expected: dict[pd.Timestamp, float] = {}
    for when in drawn_dates:
        figure = figures.index[figures.index <= when][-1]
        shown = drawn_dates[drawn_dates >= figure][0]
        if config.relative:
            expected[when] = figures[figure] / gdp[gdp.index[gdp.index <= shown][-1]] * 100.0
        elif not config.per_capita:
            expected[when] = figures[figure]
        elif figure.year < 1960:
            expected[when] = figures[figure] / office_people[figure]
        elif pd.Timestamp("1990-01-01") < figure < pd.Timestamp("1991-12-31"):
            expected[when] = figures[figure] / log_linear(figure, averages)
        else:
            expected[when] = figures[figure] / log_linear(shown, people.sort_index())
    want = pd.Series(expected, dtype=float)
    wrong = want.index[~np.isclose(line.values.to_numpy(), want.to_numpy(), rtol=1e-9, atol=0)]
    failures += [f"{when:%Y-%m-%d} {line.values[when]:g}: expected {want[when]:g}" for when in wrong[:5]]
    ok = not failures
    print(f"  {key:4} {line.label[:44]:44} {'OK' if ok else 'FAIL':5} {len(line.values):,} points, each the latest of {len(figures)} figures worked out here; {span(list(drawn_dates))}")
    for failure in failures:
        print(f"         {failure}")
    return ok


def check_german_gdp(key: str, line: Drawn, config) -> bool:
    """Germany's GDP drawn from 1950 (batch 16), each point the latest figure on or before it, in euros or per person; True if every point is, and every figure in the window drawn.

    Per person, worked out here on its own: the published figure to 1959;
    then the figure over the population on the chart date it first shows on,
    log-linear between ``population``'s estimates; through 1990 and 1991, while
    West Germany's figures run on and the population drawn has reached all of
    Germany's, over West Germany's annual averages, log-linear between their
    middles, 1991's held, on the figure's own date.
    """
    with this_thread_output_to(None):
        gdp, each, averages = german_gdp()
        people = population("de")
    gdp = gdp.loc[(gdp.index >= pd.Timestamp(config.start)) & (gdp.index <= pd.Timestamp(config.end))]
    drawn_dates = line.values.index
    failures: list[str] = []
    # A figure shows on the first chart date on or after it, within two months at the longest; the chart may end first.
    missing = [when for when in gdp.index if when <= drawn_dates[-1] and not ((drawn_dates >= when) & (drawn_dates < when + pd.Timedelta(days=62))).any()]
    failures += [f"{when:%Y-%m-%d}: a figure, {gdp[when]:g}, not drawn" for when in missing[:3]]
    if len(drawn_dates) and drawn_dates[0] < gdp.index[0]:
        failures.append(f"{drawn_dates[0]:%Y-%m-%d}: drawn before the first figure, {gdp.index[0]:%Y-%m-%d}")

    def log_linear(when: pd.Timestamp, estimates: pd.Series) -> float:
        return float(np.exp(np.interp(when.value, pd.DatetimeIndex(estimates.index).as_unit("ns").asi8, np.log(estimates.to_numpy(dtype=float)))))

    expected: dict[pd.Timestamp, float] = {}
    for when in drawn_dates:
        figure = gdp.index[gdp.index <= when][-1]
        shown = drawn_dates[drawn_dates >= figure][0]
        if not config.per_capita:
            expected[when] = gdp[figure]
        elif figure.year < 1960:
            expected[when] = each[figure]
        elif pd.Timestamp("1990-01-01") < figure < pd.Timestamp("1991-12-31"):
            expected[when] = gdp[figure] / log_linear(figure, averages)
        else:
            expected[when] = gdp[figure] / log_linear(shown, people.sort_index())
    want = pd.Series(expected, dtype=float)
    wrong = want.index[~np.isclose(line.values.to_numpy(), want.to_numpy(), rtol=1e-9, atol=0)]
    failures += [f"{when:%Y-%m-%d} {line.values[when]:g}: expected {want[when]:g}" for when in wrong[:5]]
    ok = not failures
    print(f"  {key:4} {line.label[:44]:44} {'OK' if ok else 'FAIL':5} {len(line.values):,} points, each the latest of {len(gdp)} figures worked out here; {span(list(drawn_dates))}")
    for failure in failures:
        print(f"         {failure}")
    return ok


@functools.cache
def face_and_market(key: str) -> dict[str, pd.Series]:
    """Japan's or Australia's debt at face value and at market value (batch 54.37), by the words of its curve's name, worked out here on its own.

    Face value: the BIS's on FRED, asked whole, billions, each quarter at its
    last day. Japan's before 1997 Q4: the Bank's figures of each fiscal year
    (dated here by the March they describe), times the ratio of the two at 1997 Q4 raised to 0, 1/4,
    1/2, 3/4 and 1 from March 1993 to March 1997. Market value: the Bank's
    figures of each fiscal year, then its quarters, 100 million yen; the
    ABS's five series, from their bake (its spreadsheets are read by the bake alone), $ million.
    """
    def quarters_of(code: str) -> pd.Series:
        values = fred(code).read() * 1e9
        return values.set_axis(values.index.to_period("Q").end_time.normalize())

    if key == "au":
        parts = [baked.read_series("absxl", code) for code in ("A3416708F", "A3403130F", "A3399971L", "A3422282W", "A3402380C")]
        return {"(face value)": quarters_of("QAUGANXDCA"), "(market value)": pd.concat(parts, axis=1).dropna().sum(axis=1) * 1e6}
    answers = jp_data.boj_download("FF", ["FOF_FFAS420L200", "FOF_FFAS420L300"]) | jp_data.boj_download("FF", ["FOF_FFYS420L200", "FOF_FFYS420L300"])
    quarters = (answers["FOF_FFAS420L200"] + answers["FOF_FFAS420L300"]).dropna() * 1e8
    marches = (answers["FOF_FFYS420L200"] + answers["FOF_FFYS420L300"]).dropna() * 1e8
    marches = marches.loc[:"1997-03-31"]
    face, join = quarters_of("QJPGANXDCA"), pd.Timestamp("1997-12-31")
    powers = [min(max(day.year - 1993, 0), 4) / 4 for day in marches.index]
    raised = marches * (face[join] / quarters[join]) ** np.array(powers)
    return {"(face value)": pd.concat([raised, face]), "(market value)": pd.concat([marches, quarters])}


def check_face_and_market(key: str, line: Drawn, config) -> bool:
    """Japan's or Australia's debt at face value or at market value (batch 54.37): each point the latest figure on or before it (``face_and_market``), the line from the first in the window, every one in it drawn; True if so."""
    with this_thread_output_to(None):
        found = face_and_market(key)
    word = next((word for word in found if line.label.endswith(word)), None)
    if word is None:
        print(f"  {key:4} {line.label[:44]:44} FAIL  neither at face value nor at market value")
        return False
    return _each_the_latest(key, line, found[word].sort_index(), config)


# FRED's two letters of each nation with both of the BIS's values (batch 54.55).
_BIS_LETTERS = {"cdn": "CA", "us": "US", "uk": "GB", "de": "DE", "fr": "FR", "pt": "PT", "it": "IT", "es": "ES", "nl": "NL", "jp": "JP", "au": "AU",
                "fi": "FI", "ie": "IE", "dk": "DK", "no": "NO", "ch": "CH", "se": "SE", "pl": "PL", "cz": "CZ", "hu": "HU"}


@functools.cache
def _bis_pair(key: str) -> tuple[pd.Series, pd.Series]:
    """The BIS's face value and market value of one nation's debt on FRED, asked whole, in its currency, each quarter at its last day, the market value's quarters with no figure of their own left out (batch 54.55).

    Told here by the figures themselves: the UK's where the two values are
    the same to 0.002 %, Switzerland's to 1999 but the year ends (its quarters
    between lie on a straight line).
    """
    def quarters_of(kind: str) -> pd.Series:
        values = fred(f"Q{_BIS_LETTERS[key]}GA{kind}XDCA").read() * 1e9
        return values.set_axis(values.index.to_period("Q").end_time.normalize())

    face, market = quarters_of("N"), quarters_of("M")
    if key == "uk":
        market = market[(market / face.reindex(market.index) - 1.0).abs() > 2e-5]
    if key == "ch":
        market = market[(market.index.month == 12) | (market.index.year >= 2000)]
    return face, market


@functools.cache
def market_values(key: str) -> pd.Series:
    """One nation's debt at market value as its chart draws it, worked out here from its sources read whole (batches 54.37, 54.55).

    Canada's: the kinds of liability in Statistics Canada's table added up,
    the securities at market value. The U.S.': the Dallas Fed's figure of each
    quarter's last month and the state and local debt of that quarter, or its
    last known. Japan's and Australia's: ``face_and_market``. The others the BIS's.
    """
    if key == "cdn":
        table = cdn_data.statcan_zip_table("36100467")
        table = table.assign(at=pd.to_datetime(table["REF_DATE"].astype(str)) + pd.offsets.QuarterEnd(0)).pivot(index="at", columns="Estimates", values="VALUE")
        kinds = [name for name in table.columns if name.startswith("Financial liabilities") and not name.endswith("securities other than shares")]
        return table[kinds].sum(axis=1, min_count=len(kinds)).dropna() * 1e6
    if key == "us":
        federal = fred("MVGFD027MNFRBDAL").read()
        federal = federal[federal.index.month % 3 == 0]
        federal.index = federal.index + pd.offsets.MonthEnd(0)
        others = fred("SLGSDODNS").read()
        others.index = others.index.to_period("Q").end_time.normalize()
        known = [day for day in federal.index if day in others.index or day > others.index[-1]]
        return pd.Series({day: federal[day] * 1e9 + others.asof(day) * 1e6 for day in known})
    if key in ("jp", "au"):
        return face_and_market(key)["(market value)"].sort_index()
    return _bis_pair(key)[1]


def _not_at_market(key: str, line: Drawn) -> bool:
    """A curve of a chart of the debt at market value alone that says it is something else: a FAIL."""
    print(f"  {key:4} {line.label[:44]:44} FAIL  not the debt at market value")
    return False


def check_compared_values(config) -> bool:
    """The comparisons of batch 54.55, every nation's line worked out here: its debt at market value in U.S. dollars at the End's rate, or the BIS's market value over its face value in percent; True if every point is and no nation is missing."""
    with this_thread_output_to(None):
        figure = build_comparison(config)
    gap = config.compare_measure == "gap"
    for line in list(figure.axes[0].get_lines()):
        if list(line.get_xdata()) == [0, 1]:
            line.remove()  # the 0 line, across the axes: no nation's, which ``drawn_curves`` would add to the last one's
    lines = {line.label.split(" (")[0]: line for line in drawn_curves(figure.axes[0 if gap else 1]) if not line.values.empty}
    passed = True
    for key in _BIS_LETTERS:
        nation = nation_by_key(key)
        line = lines.pop(nation.name, None)
        if line is None:
            print(f"  {key:4} {nation.name:44} FAIL  not drawn")
            passed = False
            continue
        with this_thread_output_to(None):
            if gap:
                face, market = _bis_pair(key)
                figures = ((market / face - 1.0) * 100.0).dropna()
            else:
                found = rate(nation.currency, "USD", config.end)
                figures = market_values(key) * (found.value if found is not None else 1.0)
        if gap:
            passed &= _each_point_is(key, line, figures, config, "the BIS's pair on FRED", "market value over face value")
        else:
            passed &= _each_the_latest(key, line, figures, config)
    zero = [name for name in lines if name]
    if zero:
        print(f"  FAIL  curves of no nation asked for: {zero}")
    return passed and not zero


def _each_the_latest(key: str, line: Drawn, figures: pd.Series, config) -> bool:
    """Each point of ``line`` the latest of ``figures`` on or before it, the line from the first in the window, every one in it drawn; True if so, the outcome printed."""
    dates = line.values.index
    expected = pd.Series(figures.asof(dates).to_numpy(), index=dates)
    wrong = dates[~np.isclose(line.values.to_numpy(), expected.to_numpy(), rtol=1e-9, atol=0)]
    failures = [f"{when:%Y-%m-%d} {line.values[when]:g}: worked out {expected[when]:g}" for when in wrong[:3]]
    within = figures.loc[(figures.index >= pd.Timestamp(config.start)) & (figures.index <= dates[-1])]
    missing = within.index.difference(dates)
    failures += [f"{when:%Y-%m-%d}: a figure, not drawn" for when in missing[:3]]
    if dates[0] != max(pd.Timestamp(config.start), figures.index[0]):
        failures.append(f"drawn from {dates[0]:%Y-%m-%d}, its first figure {figures.index[0]:%Y-%m-%d}")
    print(f"  {key:4} {line.label[:44]:44} {'FAIL' if failures else 'OK':5} {len(dates):,} points, each the latest of {len(within)} figures worked "
          f"out here; {span(list(dates))}")
    for failure in failures:
        print(f"         {failure}")
    return not failures


def _each_point_is(key: str, line: Drawn, expected: pd.Series, config, what: str, said: str) -> bool:
    """Each point of ``line`` its date's value of ``expected``, every value in the chart's window drawn and no other; True if so, the outcome printed."""
    expected = expected.loc[(expected.index >= pd.Timestamp(config.start)) & (expected.index <= pd.Timestamp(config.end))]
    failures: list[str] = []
    extra = line.values.index.difference(expected.index)
    failures += [f"{when:%Y-%m-%d} {line.values[when]:g}: drawn, but {what} has no value there" for when in extra[:3]]
    missing = expected.index.difference(line.values.index)
    failures += [f"{when:%Y-%m-%d}: {what} has {expected[when]:g}, not drawn" for when in missing[:3]]
    both = line.values.index.intersection(expected.index)
    wrong = ~np.isclose(line.values[both].to_numpy(), expected[both].to_numpy(), rtol=0, atol=TOLERANCE)
    failures += [f"{when:%Y-%m-%d} {line.values[when]:g}: {what} has {expected[when]:g}" for when in both[wrong][:5]]
    ok = not failures
    print(
        f"  {key:4} {line.label[:44]:44} {'OK' if ok else 'FAIL':5} {len(line.values):,} points, each {said}; "
        f"{span(list(both)) if len(both) else 'none'}"
    )
    if len(extra) + len(missing) + int(wrong.sum()) > len(failures):
        failures.append(f"... {len(extra):,} drawn outside {what}, {len(missing):,} not drawn, {int(wrong.sum()):,} different in all")
    for failure in failures:
        print(f"         {failure}")
    return ok


def check_filled(key: str, line: Drawn, reference: pd.Series | None, monthly: bool) -> bool:
    """A line drawn with Daily values (batch 42.2) against ``reference``, the same line drawn without them over a window ``FILLED_MARGIN_DAYS`` wider each side; True if every point is one of its figures or on the straight line between the two around it.

    The rule, taken from batch 42.2's description, not from the program's
    code: each figure pinned at its date, a month's at the month's middle (its
    first day plus half its days, rounded down: the 16th of a 31-day month,
    the 15th of February); between two figures a straight line by days;
    within half a month before a run's first figure or after its last (where
    the months begin, end or break) that figure's value held. A month missing
    breaks the line: no point lies between the figures on either side of it
    (the U.S.' 2025-10, the month of the shutdown). The population, a count at
    a moment, has no breaks and is held nowhere. The reference's own figures
    are checked against the sources by the cases drawn without Daily values.
    """
    if reference is None or reference.dropna().empty:
        print(f"  {key:4} {line.label[:44]:44} FAIL  no line of that name drawn without Daily values to check it against")
        return False
    figures = reference.dropna().sort_index()
    if monthly:
        figures = figures.loc[figures.index.day == 1]
        months = pd.PeriodIndex(figures.index, freq="M")
        figures.index = figures.index + pd.to_timedelta(figures.index.days_in_month // 2, unit="D")
    dates, numbers = pd.DatetimeIndex(figures.index), figures.to_numpy(dtype=float)
    half_month = pd.Timedelta(days=HALF_MONTH_DAYS)

    def next_to(before: int, after: int) -> bool:
        """Whether two figures are joined: always for the population, for months only when no month is missing between them."""
        return not monthly or months[after] == months[before] + 1

    failures: list[str] = []
    counts = {"figure": 0, "between": 0, "held": 0}
    points = line.values.dropna()
    for when, value in points.items():
        i = dates.searchsorted(when, side="right")  # the figures on or before ``when`` are dates[:i]
        before = i - 1 if i else None
        after = i if i < len(dates) else None
        joined = before is not None and after is not None and next_to(before, after)
        if before is not None and dates[before] == when:
            kind, expected = "figure", numbers[before]
        elif joined:
            share = (when - dates[before]) / (dates[after] - dates[before])
            kind, expected = "between", numbers[before] + (numbers[after] - numbers[before]) * share
        elif monthly and before is not None and when - dates[before] <= half_month:
            kind, expected = "held", numbers[before]
        elif monthly and after is not None and dates[after] - when <= half_month:
            kind, expected = "held", numbers[after]
        else:
            failures.append(f"{when:%Y-%m-%d} {value:g}: no figure, and no two figures around it, explain it")
            continue
        if np.isclose(value, expected, rtol=TOLERANCE, atol=TOLERANCE):
            counts[kind] += 1
        else:
            failures.append(f"{when:%Y-%m-%d} {value:g}: expected {expected:g} ({kind})")
    ok = not failures
    pinned = "each month at its middle" if monthly else "each estimate at its date"
    print(
        f"  {key:4} {line.label[:44]:44} {'OK' if ok else 'FAIL':5} {len(points):,} points filled in ({pinned}): "
        f"{counts['figure']:,} figures, {counts['between']:,} between two, {counts['held']:,} held half a month; "
        f"{span(list(points.index)) if len(points) else 'none'}"
    )
    for failure in failures[:5]:
        print(f"         {failure}")
    if len(failures) > 5:
        print(f"         ... {len(failures) - 5:,} more")
    return ok


def _filled_references(tokens: list[str], config, keys) -> dict[str, dict[str, pd.Series]]:
    """For a --daily case: each nation's lines drawn without Daily values over the window widened by ``FILLED_MARGIN_DAYS`` each side, by label."""
    margin = pd.Timedelta(days=FILLED_MARGIN_DAYS)
    wider = [f"-s:{pd.Timestamp(config.start) - margin:%Y-%m-%d}", f"--e:{pd.Timestamp(config.end) + margin:%Y-%m-%d}"]
    with this_thread_output_to(None):
        reference = resolve_start(cli.parse_args(["--no-gui", PINNED_END, *tokens, NO_DAILY, *wider]))
        figures = {country.key: build_figure(country, reference) for country in COUNTRIES if country.key in keys}
    return {key: {line.label: line.values for axis in figure.axes for line in drawn_curves(axis)} for key, figure in figures.items()}


def _column_of(term: str) -> str:
    """A spread's term ("10y", "3m", "r10") as its yield column ("10-Year", "3-Month", "10-Year Real")."""
    return YIELD_TERMS[term]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", help="comma-separated case names")
    parser.add_argument("--part", help="I/N: every Nth case from the Ith, for N runs side by side; with --cache and a new folder in "
                                       "place of --live, so that they share each download")
    parser.add_argument("--live", action="store_true", help="fresh downloads instead of the regression cache")
    parser.add_argument("--cache", type=Path, help="download cache folder (default out/download_cache)")
    parser.add_argument("--list", action="store_true", help="list the cases and exit")
    args = parser.parse_args(argv)
    names = side_by_side.part_of(args.only.split(",") if args.only else list(CASES), args.part)
    unknown = [name for name in names if name not in CASES]
    if unknown:
        parser.error(f"unknown case {unknown[0]} (cases: {', '.join(CASES)})")
    if args.list:
        for name in names:
            print(f"{name:10} {' '.join(CASES[name])}")
        return 0
    if args.live:
        http.enable_download_cache()  # one download each, shared by the drawing and the sources
    else:
        install_disk_cache(http, (args.cache or ROOT / "out" / "download_cache").resolve())
    results = [check_case(name, CASES[name]) for name in names]
    print(f"[drawn values] {sum(results)} of {len(results)} case(s) with every yield-axis point explained")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
