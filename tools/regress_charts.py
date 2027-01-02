#!/usr/bin/env python3
"""Render the whole regression set of charts headless and compare it with an earlier run.

Every case in ``CASES`` goes through ``tools/verify_charts.run`` (``plt.show``
replaced by a PNG writer), all in this one process, into ``OUTDIR/NAME/chart_N.png``.
``--e:2026-09-01`` is put first on every command line so live data cannot drift
between runs; a case's own ``--e:`` still wins, as the last occurrence always does.

Downloads are cached on disk (``--cache``, default ``out/download_cache``), one
pickle per request, so a "before" and an "after" run see byte-identical data and
only the first run touches the network. Delete the folder to fetch fresh data.

--cur is on by default. With the end pinned in the past, the only newer values
it adds are the U.S. Treasury's daily federal debt after FRED's last quarter
(cached like the rest); intraday quotes are never fetched for such a window,
and nothing is projected to today. ``--extra=--no-cur`` renders every case
without it. The quotes and projections need a live run ending today.

Usage (from the project root)::

    python tools/regress_charts.py out/before --commit HEAD     # the last commit, working tree untouched
    <make a change>
    python tools/regress_charts.py out/after --compare out/before

    python tools/regress_charts.py out/x --only default,c_r     # a few cases
    python tools/regress_charts.py --list                       # the case names

``--synthetic`` feeds every case made-up data in each source's own format
(``tools/synthetic_sources.py``, kept in ``out/synthetic_cache``) and refuses
the network: for a machine that cannot reach the sources, such as the cloud
copy. Two runs with it prove a change neutral in the code, not against real
data, and its charts show nothing about the data themselves.

``--commit REV`` exports that revision with ``git archive`` into ``out/tree_REV``
and renders from it; ``--root DIR`` renders from any other tree.

``--compare DIR`` pairs each case's charts with the earlier run's by what they
hold, then by file number (``verdicts``): where a case draws one chart more,
every chart after it has another number and is still the same chart. Each is
reported as

* IDENTICAL, with "moved" and its earlier file name where that is another;
* DIFFER: changed;
* NEW: the earlier run has no such chart ("NEW CASE" where it has none of the case);
* LOST: the earlier run's, drawn no more, by its file name there.

The exit code is 1 unless every chart is identical and none moved, is new or is
lost: a new chart is no fault, but one to look at. (Paired by file number alone
until 2026-12-27, 11.0's seven cases that had only gained a chart read DIFFER
and MISSING, and a lost chart was not reported.) ``--drawn`` compares the charts
OUTDIR already holds, drawing nothing::

    python tools/regress_charts.py out/after --compare out/before --drawn

The cases are this tree's, whichever version draws them, so an earlier one
(``--commit``, or ``--root`` with ``--as-earlier``) can be given an option or a
value it has not. Its parser is asked first: a case it refuses is drawn by its
own set's line for that case, and is a new case where its set has none; the
line under the case says which (``earlier_line``). A case refused by the tree
being checked ends the run, exit 2. (Until 2026-12-28 any refusal did: 11.2
refused 11.3's oil, and what stood after it in the part was never compared.)
"""

from __future__ import annotations

import argparse
import collections
import contextlib
import hashlib
import importlib
import importlib.util
import io
import json
import pickle
import re
import subprocess
import sys
import tarfile
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np
import requests
import urllib3
from PIL import Image

# This tool's own copy, imported before an exported tree's tools/ is put on
# the path: an older tree has none, and the data must be the same for both.
import side_by_side  # noqa: E402
import synthetic_sources  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PINNED_END = "--e:2026-09-01"

# Name -> command-line arguments. Short and long spans, single series, small and
# large canvases, the history before 1961, and each right-axis measure.
CASES: dict[str, list[str]] = {
    "default": ["--nations:ca,us", "--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30"],
    "u2001": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "-s:2001"],
    "u2001i": ["--no-label", "-u", "-s:2001", "--interest"],
    "c_gd_1990": ["--no-label", "-c", "--gdp", "--debt", "-s:1990"],
    "u_y2019": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "--yield", "-s:2019"],
    "c2015": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-s:2015"],
    "u1980_95": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "-s:1980", "--e:1995"],
    "u2007_10": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "-s:2007", "--e:2010"],
    "u1985_90": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "-s:1985", "--e:1990"],
    "c1100": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-dim:1100", "-s:2005"],
    "c1100sq": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-dim:1100x1100", "-s:1966"],
    "u1400": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "-dim:1400x1000", "-s:2001"],
    "u800": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "-dim:800x800", "-s:2001"],
    "c4096": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-dim:4096x3072", "-s:2015"],
    "c1867": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-s:1867"],
    "c1926": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-s:1926"],
    "c1900_40": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-s:1900", "--e:1940"],
    "c1945_85": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-s:1945", "--e:1985"],
    "c_r": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-r"],
    "u_r": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "-r"],
    "c_r1926": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-r", "-s:1926"],
    "c_r1867_di": ["--no-label", "-c", "-r", "--debt", "--interest", "-s:1867"],
    "u_r_lim": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "-r", "--t:200%", "--b:1%"],
    "c_r1100": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-r", "-dim:1100", "-s:2005"],
    "c_p": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-p"],
    "u_p": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "-p"],
    "c_p1867": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-p", "-s:1867"],
    "c_p_lim": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-p", "--t:200k", "--b:1k", "-s:1990"],
    # Debt and interest by level of government (--debt:LETTERS / --interest:LETTERS).
    "c_lv_fn": ["--no-label", "--start:auto", "-c", "--d:fn", "-i"],
    "c_lv_fpm1926": ["--no-label", "-c", "--debt:fpm", "--interest", "-s:1926"],
    "c_lv_all1990": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "--d:fnpm", "--gdp", "--i", "--yield", "-s:1990"],
    "c_lv_r": ["--no-label", "--start:auto", "-c", "-r", "--d:fpm", "-i"],
    "c_lv_p1867": ["--no-label", "-c", "-p", "--d:f", "-s:1867"],
    "u_lv_fn": ["--no-label", "--start:auto", "-u", "--d:fn", "-i"],
    "u_lv_psm": ["--no-label", "--start:auto", "-u", "--i:psm", "-d"],
    "u_lv_fpm1955": ["--no-label", "-u", "--i:fpm", "-s:1955"],
    "u_lv_d_fsm": ["--no-label", "-u", "--d:fsm", "-i", "-s:1990"],
    "u_lv_r": ["--no-label", "--start:auto", "-u", "-r", "--i:fnpm"],
    "u_lv_dpsm1950": ["--no-label", "-u", "--d:psm", "-s:1950"],
    "u_lv_r_all1970": ["--no-label", "-u", "-r", "--d:fnpm", "-i", "-s:1970"],
    # -l: last values at the line ends (the date axis widens to fit them).
    "l_default": ["--nations:ca,us", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-l"],
    "c_l1867": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-l", "-s:1867"],
    "c_l1900_40": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-l", "-s:1900", "--e:1940"],
    "u_l_y2019": ["--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "-l", "--yield", "-s:2019"],
    "u_l_r": ["--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "-l", "-r"],
    "c_l_p": ["--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-l", "-p"],
    "c_l_lv": ["-c", "-l", "--d:fpm", "-i", "-s:1990"],
    "u_l800": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "-l", "-dim:800x800", "-s:2001"],
    "u_l_top": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "-l", "--t:20t", "-s:2001"],
    # A flat yield curve on a long axis: the yield labels crowd (smaller type, leader lines).
    "u_l2019": ["--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "-l", "--e:2019-09-01"],
    "c_l2019": ["--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "-l", "--e:2019-09-01"],
    # --reg: regression segments with their slopes: long and short spans, each
    # measure, levels, -l, a curve cut off by --top, a small canvas, and the
    # crowded 1930s (short pieces, labels below their pieces).
    "reg_default": ["--nations:ca,us", "--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--reg"],
    "c_reg1867": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "--reg", "-s:1867"],
    "u_reg2007_10": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "--reg", "-s:2007", "--e:2010"],
    "u_reg_r": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "--reg", "-r"],
    "c_reg_p": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "--reg", "-p"],
    "c_reg_l_lv": ["-c", "--reg", "-l", "--d:fpm", "-i", "-s:1990"],
    "u_reg_top": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "--reg", "--t:20t", "-s:2001"],
    "u_reg800": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "--reg", "-dim:800x800", "-s:2001"],
    # --reg:TOL: a coarser and a finer tolerance than the default 1 % of the axis
    # (0.3 % since batch 8).
    "u_reg_tol3": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "--reg:3"],
    "c_reg_tol05": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "--reg:0.5", "-s:1990"],
    # --yields:LIST / --no-yields:LIST: all ten U.S. terms (the five new ones in
    # colours of their own), defaults dropped, and a term Canada does not have.
    "u_y_all_l": ["--gdp", "--debt", "--interest", "-u", "--yields:1m,3m,6m,1,2,5,7,10,20,30", "-l", "-s:2001"],
    "u_noy": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "--no-y:30,3m", "--yield", "-s:2019"],
    "y7_10": ["--nations:ca,us", "--start:auto", "--gdp", "--debt", "--interest", "--yields:7,10", "-l"],
    # --policy: with the default curves and -l; alone over its whole span (the
    # Bank Rate from 1935, CORRA from 1997); the U.S. one with the yields.
    "policy_l": ["--nations:ca,us", "--start:auto", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--policy", "-l"],
    "c_policy_only": ["-c", "--policy", "--no-yield", "--no-gdp", "--no-debt", "--no-interest", "-s:1935", "-l"],
    "u_policy_y1990": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "--policy", "--yield", "-s:1990"],
    # --mortgages[:LIST]: the default terms with -l; every Canadian term over the
    # posted rates' span; the U.S. terms with their yields chosen; and the
    # automatic start set by a mortgage rate alone (the 15-year, 1991).
    "mo_l": ["--nations:ca,us", "--start:auto", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--mo", "-l"],
    "c_mo_all": ["--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "--mo:5,3,1,5v", "--yield", "-s:1975", "-l"],
    "u_mo_y": ["--no-label", "--gdp", "--debt", "--interest", "-u", "--mo:30,15", "--yields:10,30", "-s:1971"],
    "u_mo_auto": ["--no-label", "--start:auto", "-u", "--mo:15", "--no-yield", "--no-gdp", "--no-debt", "--no-interest", "--e:1999"],
    # --spreads[:LIST]: the default pairs with -l; spreads alone, their terms
    # fetched though not drawn; Canada across 2001 (monthly steps, then daily);
    # with -r, where the right axis is a percentage too.
    "sp_l": ["--nations:ca,us", "--start:auto", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--sp", "-l"],
    "u_sp_only": ["-u", "--sp:10-2,10-3m", "--no-yield", "--no-gdp", "--no-debt", "--no-interest", "-s:1976", "-l"],
    "c_sp1990_05": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "-c", "--sp", "-s:1990", "--e:2005"],
    "u_sp_r": ["--no-label", "--start:auto", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "-u", "--sp", "-r"],
    # All three together on both charts.
    "all_rates": ["--nations:ca,us", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--policy", "--mo", "--sp:10-2", "-l", "-s:2015"],
    # Batch 2: values for one nation's chart (--us:..., --cdn:...).
    "nat_limits": ["--nations:ca,us", "--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--us:top:40t", "--us:bottom:5t", "--cdn:max:12", "--min:0", "-s:2010"],
    # Canada's chart of terms both charts were given, with one Canada has had
    # only since 2001 (batch 9.3; before it, only the U.S. had it): coloured
    # by term, as chosen terms are, though the 7-year draws nothing before 2001.
    "c_y_us_terms": ["--no-label", "--gdp", "--debt", "--interest", "-c", "--y:3m,2,5,7,10,30", "-s:1936", "--e:1948"],
    # Canada's chart of spreads given for both charts: the 7y-1m (only the
    # U.S. had both terms until batch 9.3) and the 10y-2y, coloured by place.
    "c_sp_us_pair": ["--no-label", "-c", "--sp:7-1m,10-2", "-s:2015", "--no-gdp", "--no-debt", "--no-interest", "--no-yield"],
    # The prime rate (batch 2), with the variable mortgage it prices and the policy rate.
    "c_prime": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--yield", "-c", "--mo:5,5v,prime", "--policy", "--no-gdp", "--no-debt", "--no-interest", "-s:2005", "-l"],
    # Batch 9.4: each nation's prime rate plus its own margin (the margin in
    # the legend and in the -l labels), and the U.S. prime rate from 1955
    # with the policy rate it is set from.
    "prime_margin": ["--nations:ca,us", "--yields:1m,3m,1y,3y,10y,30y,r30", 
        "--yield", "--mo:5v,30,prime", "--us:prime:0.5", "--cdn:prime:-0.25", "--no-gdp", "--no-debt", "--no-interest", "-s:2015", "-l",
    ],
    "u_prime": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--yield", "-u", "--mo:30,prime", "--policy", "--no-gdp", "--no-debt", "--no-interest", "-s:1955", "--e:1990"],
    "nat_terms": ["--nations:ca,us", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--us:y:7,20", "--cdn:y:2,10", "--us:sp:10-2", "--cdn:sp:30-10", "--cdn:mo:5,3", "-s:2015", "-l"],
    # Batch 9.3: every Canadian term (the 1- and 6-month, 1-, 3- and 7-year from 2001).
    "c_all_terms": ["--no-label", "-c", "--y:1m,3m,6m,1,2,3,5,7,10,30", "--no-gdp", "--no-debt", "--no-interest", "-s:2001"],
    # Batch 3: the UK. Its defaults (the automatic start; its own yield terms);
    # the long history (the 10-year's monthly averages from 1935, debt and GDP
    # from the millennium dataset); the yield axis's other curves with its
    # own default mortgage term and spreads; every mortgage term; Bank Rate
    # and the variable mortgage rate from 1939; each measure; the levels;
    # --reg; all three nations; values for the UK alone; before 1867.
    "uk_default": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:gb"],
    "uk1935_l": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:gb", "-s:1935", "-l"],
    "uk_rates": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--uk:mortgages:2f,3f,5f,svr,tracker", "--gdp", "--debt", "--interest", "--yield", "--na:gb", "--policy", "--mo", "--sp", "-l", "-s:2015"],
    "uk_mo_all": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--yield", "--na:gb", "--mo:2f,3f,5f,svr", "--no-gdp", "--no-debt", "--no-interest", "-s:1990"],
    "uk_svr1939": ["--na:gb", "--mo:svr", "--policy", "--no-yield", "--no-gdp", "--no-debt", "--no-interest", "-s:1939", "-l"],
    "uk_r1900": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:gb", "-r", "-s:1900"],
    "uk_p1950": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:gb", "-p", "-s:1950"],
    "uk_lv": ["--na:gb", "--d:fnpm", "-i", "-s:1990", "-l"],
    "uk_reg1946": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:gb", "--reg", "-s:1946"],
    "all3": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb", "-s:2010"],
    "uk_nat": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--na:gb", "--uk:y:10,20", "--uk:max:9", "--uk:top:5t", "--uk:sp:20-5", "-s:2005"],
    "uk1700_1900": ["--no-label", "--gdp", "--debt", "--interest", "--na:gb", "--no-yield", "-s:1700", "--e:1900"],
    # Batch 4: Germany. Its defaults (the automatic start; its own terms); the
    # 10-year from 1956 (the public debt yield, then the fitted end-of-month
    # values, then daily) with -l; the yield axis's other curves with its own
    # default mortgage band and spreads; every term and band; the ECB rate
    # alone over its span; each measure (per person from 1991, where
    # debt begins); the levels; --reg; all four nations; values for
    # Germany alone, by its prefix --ger: and from --nations:de.
    "de_default": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de"],
    "de1956_l": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de", "-s:1956", "-l"],
    "de_rates": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--ger:mortgages:1-5,5-10,over10", "--gdp", "--debt", "--interest", "--yield", "--na:de", "--policy", "--mo", "--sp", "-l", "-s:2015"],
    "de_all_terms": ["--no-label", "--na:de", "--y:1,2,5,7,10,20,30", "--mo:1-5,5-10,over10", "--no-gdp", "--no-debt", "--no-interest", "-s:1995"],
    # A real term Germany lacks named for every chart (batch 54.19): its 10-year alone drawn, and the title keeps
    # "(Svensson fitted)", which it leaves off only where a real yield is drawn (CountryMetadata.title_for).
    "de_r30_unlisted": ["--na:ca,de", "--yield", "--yields:10y,r30", "-s:2020"],
    "de_policy1999": ["--na:de", "--policy", "--no-yield", "--no-gdp", "--no-debt", "--no-interest", "-s:1999", "-l"],
    "de_r1991": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de", "-r", "-s:1991"],
    "de_p1991": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de", "-p", "-s:1991"],
    "de_lv": ["--na:de", "--d:fnpm", "-i", "-s:2000", "-l"],
    "de_reg1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de", "--reg", "-s:1995"],
    "all4": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "-s:2010"],
    "de_nat": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--na:de", "--ger:y:10,30", "--ger:max:6", "--ger:top:4t", "--ger:sp:30-2", "-s:2005"],
    # Batch 6: the U.S. 20-year was not published 1987-1993, a gap in its line
    # (drawn flat at its last value until 2026-10-13; tools/check_drawn_values.py).
    "u_20y_gap": ["--no-label", "--gdp", "--debt", "--interest", "-u", "-s:1984", "--e:1996", "--y:2,10,20,30", "--policy"],
    # Batch 8: Terry's charts of 2026-10-10 (us_rates_1950-01-01_2026-10-10a, b
    # and c.png), where the rate labels crowded, and his UK chart of 2026-10-13,
    # where monthly debt broke into pieces of a few months; the tolerance there
    # given, so the case stays as it is when the default changes.
    "u_reg_rates1950": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "-u", "-l", "--reg", "--policy", "--mo", "--sp", "-dim:4096x2048", "-s:1950"],
    "u_reg_fed1950": ["--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "-l", "--reg", "--y", "--gdp", "--d:f", "-i", "-s:1950"],
    "u_reg_lv1950": ["--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "-l", "--reg", "--y", "--gdp", "--d:fnpm", "-i", "-dim:4096x3072", "-s:1950"],
    "uk_reg_tol03": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:gb", "-l", "--reg:.3", "--policy", "--mo:2f,3f,5f,svr", "-dim:2048x1950", "-s:1990"],
    # Batch 9.1: both policy terms on every nation's chart, across every join
    # (the U.S. target in 1982 and its range in 2008, Canada's target in 1996
    # and CORRA in 1997, SONIA in 1997, EONIA in 1999 and €STR in 2019); and
    # the market rate alone, which draws what u_policy_y1990 drew before.
    "policy_both": ["--na:ca,us,gb,de", "--po:target,market", "--no-yield", "--no-gdp", "--no-debt", "--no-interest", "-s:1978", "-l"],
    "u_policy_market": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "-u", "--po:market", "--yield", "-s:1990"],
    # Batch 9.5: the UK tracker, Bank Rate plus its margin (in the legend and
    # the -l label), with Bank Rate and the SVR, from before it begins (1997-01).
    "uk_tracker": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", 
        "--yield", "--na:gb", "--mo:svr,tracker", "--uk:tracker:1.25", "--policy", "--no-gdp", "--no-debt", "--no-interest", "-s:1995", "-l",
    ],
    # Batch 9.6: Germany's policy line, the Bundesbank's discount rate from
    # 1948 (baked), then the ECB's rate from 1999, with the yields.
    "de_policy1960": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--yield", "--na:de", "--policy", "--no-gdp", "--no-debt", "--no-interest", "-s:1960", "--e:2005", "-l"],
    # Batch 10.4: the UK's net debt alone (its title phrase names the
    # nation), with -l; and net debt asked for every chart, which Canada,
    # having gross debt alone, answers with its gross debt and a note.
    "uk_net_only": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--gdp", "--interest", "--yield", "--na:gb", "--uk:agg:net", "-s:1990", "-l"],
    "ca_uk_agg_net": ["--no-label", "--gdp", "--interest", "--na:ca,gb", "--agg:net", "--no-yield", "-s:2000"],
    # Batch 10.5: each nation's own levels (the U.S.' none: its aggregates);
    # the UK's "n", its local government, drawn as "m" is; and the UK given
    # none of its levels, which draws its aggregate lines (nothing before).
    "nat_levels": ["--no-label", "--na:ca,us,gb,de", "--cdn:d:fp", "--uk:d:f", "--ger:d:pm", "--debt", "--interest", "-s:2005"],
    "uk_lv_n": ["--no-label", "--na:gb", "--d:fn", "-i", "-s:1990"],
    "uk_lv_p": ["--no-label", "--na:gb", "--d:p", "-i", "-s:1990"],
    # Batch 18.3: Top and Bottom in a currency, converted on each chart at the
    # rate of its end date: U.S. dollars on all four (the end pinned, so the
    # rates of 2026-09-01); euros before the euro (the mark's monthly rate);
    # per capita in pounds; a chart before FRED's rates (left to the axis with
    # a warning until 18.4; since then at M14 over M15, 1965-01).
    "nat_fx": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--top:USD40t", "--bottom:USD1t", "-s:2010"],
    "fx_eur_1990": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,gb", "--top:EUR2t", "--bottom:EUR50b", "-s:1980", "--e:1995"],
    "fx_p": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ca,us", "-p", "--top:GBP100k", "-s:2000"],
    "fx_1960": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "--top:USD100b", "-s:1950", "--e:1965"],
    # Batch 18.4, the older rates: before 1913 the pound by M15 and the
    # Canadian dollar at its gold par; in 1947 a limit in euros left to the
    # axis with a warning (no rate before 1948-06-21), the other converted at
    # J562 and M15; in 1960 euros at the mark's parity of 4.20 on the other
    # three charts (Germany's own limits in euros, its GDP drawn from 1950 since
    # batch 16), with J562 and M15.
    "fx_1912": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,gb", "--top:USD15b", "--bottom:USD50m", "-s:1867", "--e:1912"],
    "fx_1947": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,gb", "--top:EUR20b", "--bottom:USD100m", "-s:1926", "--e:1947"],
    "fx_1960_all": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--top:EUR2t", "--bottom:EUR2b", "-s:1956", "--e:1960"],
    # Batch 30: the master currency, each as master; per capita with --reg;
    # levels with the end labels; one limit pinned on a converted chart, its
    # other end the default converted; a chart before its currency's first
    # rate against the master (the pound against the Canadian dollar before
    # 1858), left in its own with a warning; and two where it changes
    # nothing (-r, one nation), drawn as without it.
    "master_usd": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--master:usd", "-s:2010"],
    "master_cad_p": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb", "--master:cad", "-p", "--reg", "-s:1990"],
    "master_gbp_lv": ["--na:ca,gb", "--master:gbp", "--debt:fm", "-l", "-s:1995"],
    "master_eur_top": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:us,de", "--master:eur", "--us:top:40t", "-s:2005"],
    "master_1850": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,gb", "--master:cad", "-s:1800", "--e:1850"],
    "master_r": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ca,us", "--master:usd", "-r", "-s:2000"],
    "master_one": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "-c", "--master:usd", "-s:2000"],
    # Batch 24.1: crowded small charts where no legend shape fits without
    # covering a line (the only two of the measured cases, 2026-10-27), so
    # the legend takes the fallback: the least busy stretch it can cover.
    "crowd_u800": [
        "--gdp", "--debt", "--interest", "-u", "--yields:1m,3m,6m,1,2,5,7,10,20,30", "--policy:target,market", "--mo", "--sp", "-l", "-dim:800x800", "-s:2015",
    ],
    "crowd_c800": [
        "--gdp", "--debt", "--interest", "-c", "--yields:1m,3m,6m,1,2,5,7,10,20,30", "--policy:target,market", "--mo", "--sp", "-l", "-dim:800x800", "-s:2015",
    ],
    # Batch 13.6: the U.S. 3-year (FRED DGS3) between the 2- and 5-year, with
    # its end label, and Canada's beside it on the same command line.
    "us_3y": ["--na:ca,us", "--y:2,3,5", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:2001"],
    # Batch 13.3: the real yields beside a nominal one on all four, with end labels; alone, the UK's 20-year's
    # breaks showing and each title saying so; beside the amounts under -r; a spread of the nominal less the real.
    "real_four": ["--na:ca,us,gb,de", "--y:10,r5,r10,r30", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1985"],
    "real_alone": ["--no-label", "--na:ca,us,gb,de", "--y:r5,r7,r10,r20,r30", "--no-gdp", "--no-debt", "--no-interest", "-s:1985"],
    "real_amounts": ["--no-label", "--gdp", "--debt", "--interest", "--na:gb,de", "--y:r10", "-r", "-s:2012"],
    "real_breakeven": ["--no-label", "--gdp", "--debt", "--interest", "--na:us,gb", "--y:10,r10", "--sp:10y-r10", "-s:2010"],
    # Batch 13.1: the inflation curve, beside each nation's yields with its end
    # label, and alone from 1910 (each nation from its first month: the U.S.
    # 1914, Canada 1915, the UK 1915-07, Germany 1992, 1949-06 since batch 16).
    "inflation": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:ca,us,gb,de", "--inf", "-l", "-s:2018"],
    "inflation_long": ["--na:ca,us,gb,de", "--inf", "--no-yield", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1910"],
    # Batch 13.2: the amounts at constant prices, with the regression's real
    # growth; per person as well, from 1950; in the master currency; and
    # Canada's from 1900, before its index begins (1914).
    "constant": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--constant", "-l", "--reg", "-s:1990"],
    "constant_pc": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--constant", "-p", "-l", "-s:1950"],
    "constant_master": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ca,us", "--constant", "--master:USD", "-l", "-s:2000"],
    # 58.2: U.S. debt and interest at the prices each level of government pays: by level from the first year beside GDP; the
    # aggregates per person, fitted; the states' and the local governments' in steps to a past End; their changes over a year;
    # beside Canada's, which stays at consumer prices, and the two compared, in Canadian dollars at each month's rate.
    "own_prices_levels": ["--na:us", "--debt:fn", "--interest", "--gdp", "--constant:own", "--no-yield", "-l", "-s:1945"],
    "own_prices_pc_reg": ["--no-label", "--na:us", "--debt", "--agg:gross,market", "--interest", "--gdp", "-p", "--constant:own", "--reg", "--no-yield", "-s:1980"],
    "own_prices_states": ["--na:us", "--debt:pm", "--interest", "--constant:own", "--no-daily", "--no-yield", "-l", "-s:1950", "--e:2010-02-15"],
    "own_prices_ttm": ["--na:us", "--debt:fn", "--constant:own", "--ttm", "--no-yield", "-l", "-s:1990"],
    "own_prices_master": ["--na:ca,us", "--debt", "--gdp", "--constant:own", "--master:CAD", "--no-end-rates", "--com:debt", "--compare-con", "--no-yield", "-l", "-s:1995"],
    "constant_long": ["--no-label", "--gdp", "--debt", "--interest", "-c", "--constant", "--no-yield", "-s:1900"],
    # Batch 13.4: the consumer price index on an axis of its own beside the
    # amounts, with the regression and the end labels; seasonally adjusted,
    # alone on the right axis beside the yields (the UK's unadjusted, named so);
    # per capita at constant prices (the index undivided); alone, from 1913.
    "cpi": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:ca,us,gb,de", "--cpi", "-l", "--reg", "-s:1990"],
    "cpi_sa": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--cpi:sa", "--yield", "-l", "--reg", "-s:2000"],
    # Batch 16: West Germany's prices before 1991, and the rate beside them.
    "de_inflation1949": ["--na:de", "--inf", "--policy", "-l", "-s:1949"],
    "de_cpi1948": ["--na:de", "--cpi", "-l", "--reg", "-s:1948"],
    "cpi_pc": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:ca,us", "--cpi", "-p", "--constant", "-s:1960"],
    "cpi_long": ["--na:us,gb", "--cpi", "--no-yield", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1913"],
    # Batch 13.5: the population on the same axis: the four nations outside the
    # amounts, with -l and --reg; the amounts on both sides (its outer axis's
    # labels the widest); the same under -r, and under -p with --constant; alone
    # over the UK's and Canada's whole span, on the right axis.
    "population": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:ca,us,gb,de", "--population", "-l", "--reg", "-s:1990"],
    "population_amounts": ["--gdp", "--debt", "--interest", "--na:de", "--pop", "--no-yield", "-l", "--reg", "-s:1990"],
    "population_r": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:ca,us", "--pop", "-r", "-s:1960"],
    "population_pc": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:ca,us", "--pop", "-p", "--constant", "-s:1960"],
    "population_long": ["--na:gb,ca", "--pop", "--no-yield", "--no-gdp", "--no-debt", "--no-interest", "-l", "--reg", "-s:1700"],
    # Batch 16: West Germany's population before 1960, alone and beside the amounts.
    "de_population1950": ["--na:de", "--pop", "-l", "--reg", "-s:1950"],
    "de_population_amounts1950": ["--no-label", "--gdp", "--debt", "--interest", "--na:de", "--pop", "-p", "-s:1950"],
    # Batch 16: Germany's mortgage rates back to 1982-06, alone and across the join at 2003-01, with its yields and amounts.
    "de_mortgages1982": ["--na:de", "--mo:1-5,5-10,over10", "-l", "-s:1982"],
    "de_mortgages_join": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:de", "--mo:1-5,5-10,over10", "-l", "-s:1997", "--e:2006"],
    # Batch 36.3: where no shape of the legend fits free. A little of a line
    # covered (12 cells), no limit moved; room made at the top, where the limits
    # are blank; at the bottom, Max set; no limit free, the least busy place.
    "legend_minor": ["--gdp", "--debt", "--interest", "-c", "--y:1m,3m,6m,1,2,5,7,10,20,30", "--policy:target,market", "--mo", "--sp", "-l", "-dim:1280x960", "-s:2000"],
    "legend_room_top": ["--gdp", "--debt", "--interest", "-c", "--y:1m,3m,6m,1,2,5,7,10,20,30", "--policy:target,market", "--mo", "--sp", "-l", "-dim:1600x1200", "-s:2000"],
    "legend_room_bottom": ["--gdp", "--debt", "--interest", "-u", "--y:1m,3m,6m,1,2,5,7,10,20,30", "--policy:target,market", "--mo", "--sp", "-l", "-dim:800x800", "-s:2015", "--max:7.9"],
    "legend_room_none": ["--gdp", "--debt", "--interest", "-u", "--y:1m,3m,6m,1,2,5,7,10,20,30", "--policy:target,market", "--mo", "--sp", "-l", "-dim:800x800", "-s:2015", "--max:7.9", "--min:-2"],
    # Batch 38.2: a series named draws alone; every line above that means more
    # names the rest. alone_policy draws what c_policy_only does.
    "alone_policy": ["-c", "--policy", "-s:1935", "-l"],
    "alone_yields": ["-c", "--y:2,10", "-s:2000", "-l"],
    "alone_cpi": ["-u", "--cpi", "-s:1990", "-l"],
    "gdp_policy": ["-u", "--gdp", "--policy", "-s:2000", "-l"],
    # Batch 16: Germany's GDP from 1950 across its joins, with the regression and
    # the end labels; per person; at unification, in euros and per person; beside the debt.
    "de_gdp1950": ["--na:de", "--gdp", "--y:10", "-l", "--reg", "-s:1950"],
    "de_gdp1950_p": ["--na:de", "--gdp", "-p", "-l", "-s:1950"],
    "de_gdp_unification": ["--no-label", "--na:de", "--gdp", "--debt", "-s:1985", "--e:1996"],
    "de_gdp_unification_p": ["--no-label", "--na:de", "--gdp", "--debt", "-p", "-s:1985", "--e:1996"],
    # Batch 16: Germany's debt from 1950 across its joins, in euros, per person and over
    # GDP; and each level, in euros and per person, across its join at 2000.
    "de_debt1950": ["--na:de", "--debt", "--gdp", "-l", "-s:1950"],
    "de_debt1950_p": ["--na:de", "--debt", "--gdp", "-p", "-l", "-s:1950"],
    "de_debt1950_r": ["--no-label", "--na:de", "--debt", "-r", "-s:1950"],
    "de_levels1950": ["--na:de", "--debt:fpm", "-l", "-s:1950"],
    "de_levels1950_p": ["--na:de", "--debt:fnm", "-p", "-l", "-s:1950", "--e:2005"],
    # Batch 16 (16.6): Germany's interest from 1970 (the total from 1950 since 16.7), West Germany's to 1990, the Office's for all of
    # Germany to 1994, Eurostat's after: in euros beside GDP, per person (West Germany's people at
    # 1990) and over GDP; and each level, in euros and per person, across its join at 2002.
    "de_interest1970": ["--na:de", "--interest", "--gdp", "-l", "-s:1965"],
    "de_interest1970_p": ["--na:de", "--interest", "--gdp", "-p", "-l", "-s:1965", "--e:2000"],
    "de_interest1970_r": ["--no-label", "--na:de", "--interest", "-r", "-s:1965"],
    "de_interest_levels1970": ["--na:de", "--interest", "--debt:fpm", "--no-debt", "-l", "-s:1965"],
    "de_interest_levels1970_p": ["--na:de", "--interest", "--debt:fnm", "--no-debt", "-p", "-l", "-s:1965", "--e:2005"],
    # 16.7: Germany's interest from 1950, the older edition's years to 1969 (the step at 1960),
    # in euros beside GDP, per person (GDP's people of the same narrow territory to 1959) and over GDP.
    "de_interest1950": ["--na:de", "--interest", "--gdp", "-l", "-s:1950", "--e:1980"],
    "de_interest1950_p": ["--na:de", "--interest", "--gdp", "-p", "-l", "-s:1950", "--e:1980"],
    "de_interest1950_r": ["--no-label", "--na:de", "--interest", "-r", "-s:1950", "--e:1980"],
    # Batch 23: the balance of payments: the U.S. current account from 1960 across its join at 1999 (the
    # surplus green, the deficit pink), over GDP, per person at constant prices, and trade fitted by --reg with
    # end labels beside debt and GDP; trade on all four nations (Germany's with a note and no pair until 23's
    # third stage).
    "u_pay1960": ["--no-label", "-u", "--pay", "-s:1960"],
    "u_pay_r": ["--no-label", "-u", "--pay", "-r", "-s:1960"],
    "u_pay_pc": ["--no-label", "-u", "--pay", "-p", "--con", "-s:1985"],
    "u_pay_trade_reg": ["-u", "--pay:trade", "--reg", "-l", "-s:1990"],
    "u_pay_mix": ["-u", "--pay", "--gdp", "--debt", "-l", "-s:1995"],
    "pay_all4": ["--no-label", "--na:ca,us,gb,de", "--pay:trade", "--gdp", "-s:2000"],
    # Batch 23's second stage: Canada's current account from 1946 across its join at 1981, trade over GDP,
    # per person fitted by --reg; the UK's from 1955, trade over GDP with end labels, in U.S. dollars as the
    # master currency; the two side by side with debt and GDP.
    "c_pay1946": ["--no-label", "-c", "--pay", "-s:1946"],
    "c_pay_trade_r": ["--no-label", "-c", "--pay:trade", "-r", "-s:1960"],
    "c_pay_pc_reg": ["--no-label", "-c", "--pay", "-p", "--reg", "-s:1975"],
    "uk_pay1955": ["--no-label", "--na:gb", "--pay", "-s:1955"],
    "uk_pay_trade_r": ["--na:gb", "--pay:trade", "-r", "-l", "-s:1970"],
    "uk_pay_master": ["--no-label", "--na:gb,us", "--pay", "--master:USD", "-s:1990"],
    "c_uk_pay_mix": ["--na:ca,gb", "--pay", "--gdp", "--debt", "-l", "-s:1995"],
    # Batch 23's third stage: Germany's monthly sums from 1971 (West Germany's to 1990-06); trade over GDP with
    # end labels (the sums of all of Germany over West Germany's GDP to 1991-11); per person across unification
    # (each mixed sum over its months' people); in U.S. dollars beside the U.S., fitted by --reg.
    "de_pay1971": ["--no-label", "--na:de", "--pay", "-s:1971"],
    "de_pay_trade_r": ["--na:de", "--pay:trade", "-r", "-l", "-s:1971"],
    "de_pay_pc": ["--no-label", "--na:de", "--pay", "-p", "-s:1985", "--e:1995"],
    "de_pay_master_reg": ["--no-label", "--na:de,us", "--pay", "--master:USD", "--reg", "-s:1999"],
    # Batch 26 (decision 146): the comparison chart, after the nations' charts of each case: the 10-year yields of
    # all four (Canada's monthly history in steps); the policy rates with end labels (the U.S. band); debt as % of
    # GDP fitted by --reg; GDP per person in euros, the master currency.
    "cmp_10y": ["--no-label", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com", "--no-debt", "--no-gdp", "--no-interest", "-s:1995"],
    "cmp_pol_l": ["--na:ca,us,gb,de", "--com:pol", "--policy", "-l", "-s:2015"],
    "cmp_debt_r_reg": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com:debt", "-r", "--reg", "-s:1990"],
    "cmp_gdp_eur_pc": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com:gdp", "--master:EUR", "-p", "-s:1995"],
    # Batch 26.3 (decision 147): against a base nation, flat at 0: the 10-year yields against the U.S., in points;
    # the policy rates against Canada with end labels (the U.S. band made differences); the policy rates against the
    # U.S. unticked (its target range's midpoint); debt against Germany unticked, in US$, as % above or below; debt
    # as % of GDP against the UK, in points, --reg drawing no segments.
    "cmp_10y_base": ["--no-label", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com", "--base", "--no-debt", "--no-gdp", "--no-interest", "-s:1995"],
    "cmp_pol_base_ca_l": ["--na:ca,us,gb,de", "--com:pol", "--base:ca", "--policy", "-l", "-s:2015"],
    "cmp_pol_base_us": ["--no-label", "--na:ca,gb", "--com:pol", "--base", "--policy", "-s:2015"],
    "cmp_debt_base_de": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb", "--com:debt", "--base:de", "-s:1995"],
    "cmp_debt_r_base_gb": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com:debt", "-r", "--base:gb", "--reg", "-s:1990"],
    # Batch 47.2 (Terry, 2026-11-17: "the US CPI on top of the Fed Funds target rate"): the inflation curve ending a
    # month or more before the target range, its end label moved off the range's lines (its own End, after the
    # pinned one: at 2026-09-01 the index's month reaches the chart's end).
    "u_pol_inf_l": ["-u", "--policy", "--inflation", "-l", "-s:2023", "--e:2026-10-15"],
    # Batch 47.3 (decision 154): the TTM changes compared: the 10-year yields in points; the policy rates with end
    # labels (the U.S. target range's midpoint); debt in % with --reg drawing no segments, the projections faint;
    # debt as % of GDP in points against Germany; the population in %.
    "cmp_10y_ttm": ["--no-label", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com", "--ttm", "--no-debt", "--no-gdp", "--no-interest", "-s:2015"],
    "cmp_pol_ttm_l": ["--na:ca,us,gb,de", "--com:pol", "--ttm", "--policy", "-l", "-s:2015"],
    "cmp_debt_ttm_reg": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com:debt", "--ttm", "--reg", "-l", "-s:2005"],
    "cmp_debt_r_ttm_base_de": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb", "--com:debt", "-r", "--ttm", "--base:de", "-s:2005"],
    "cmp_pop_ttm": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com:pop", "--ttm", "-s:1990"],
    # The policy rates' TTM changes against a base, the U.S. target range among them: its band taken off once
    # (Terry's crash of 2026-12-11, "list.remove(x): x not in list"); against the U.S. as the base too.
    "cmp_pol_ttm_base_jp": ["--na:ca,us,gb,de", "--com:pol", "--ttm", "--base:jp", "--policy", "-l", "-s:2015"],
    "cmp_pol_ttm_base_us": ["--no-label", "--na:ca,gb", "--com:pol", "--ttm", "--base", "--policy", "-s:2015"],
    # Batch 47.4 (decision 154): each nation's headline mortgage rate with end labels; the price index rebased to 100,
    # against the U.S. and as TTM changes (each nation's inflation); the current account balance in US$ with end
    # labels and --reg drawing nothing, against Germany unticked, and as TTM changes per person; the trade balance as
    # % of GDP.
    "cmp_mort_l": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com:mortgage", "-l", "-s:2015"],
    "cmp_cpi_l": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com:cpi", "-l", "-s:2000"],
    "cmp_cpi_base": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com:cpi", "--base", "-s:2000"],
    "cmp_cpi_ttm": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com:cpi", "--ttm", "-l", "-s:2019"],
    "cmp_cur_l_reg": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com:current", "-l", "--reg", "-s:2000"],
    "cmp_cur_base_de": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb", "--com:current", "--base:de", "-l", "-s:2000"],
    "cmp_cur_ttm_pc": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com:current", "--ttm", "-p", "-s:2010"],
    "cmp_trade_r": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com:trade", "-r", "-l", "-s:2000"],
    # Batch 14.1: the price index and the population together, with no amount: the index on the right axis, the
    # population on an axis of its own outside it; with yields on the left, end labels and --reg on the four nations;
    # alone, the index seasonally adjusted and mirrored on the left; projected to the End on a short window.
    "cpi_pop_reg": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--cpi", "--pop", "--yield", "-l", "--reg", "-s:1990"],
    "cpi_pop_alone": ["--na:us,gb", "--cpi:sa", "--pop", "-l", "-s:1950"],
    "cpi_pop_proj": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ca,de", "--cpi", "--pop", "--yield", "-l", "-s:2023"],
    # Batch 14.2: the exchange rates (--fx). One currency, its rate as quoted, alone on the right axis, mirrored on the
    # left; four nations beside the yields and the amounts, each currency at 100 on the Start, on an axis outside the
    # right axis; beside the price index with a wide --reg tolerance over FRED's start in 1971 (monthly rates before);
    # 1900 to 1975, the euro beginning in 1948, so each at 100 on its own first date.
    "fx_two": ["--na:ca,us", "--fx", "-l", "-s:1990"],
    "fx_amounts": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--yield", "--debt", "--gdp", "--int", "--fx", "-l", "-s:2005"],
    "fx_cpi_reg": ["--na:ca,gb,de", "--fx", "--cpi", "--reg:8", "-l", "-s:1960"],
    "fx_old": ["--na:ca,us,gb,de", "--fx", "-l", "-s:1900", "--e:1975"],
    # Batch 14.3: France, by its prefix --fr: and from --nations:fr.
    "fr_default": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr"],
    "fr1960_l": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr", "-s:1960", "-l"],
    "fr_rates": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--fr:mortgages:1-5,5-10,over10", "--gdp", "--debt", "--interest", "--yield", "--na:fr", "--policy", "--mo", "-l", "-s:2015"],
    "fr_r1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr", "-r", "-s:1995"],
    "fr_p1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr", "-p", "-s:1995"],
    "fr_lv": ["--na:fr", "--d:fm", "-i", "-s:2000", "-l"],
    "fr_reg1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr", "--reg", "-s:1995"],
    "fr_nat": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:fr", "--fr:max:6", "--fr:top:4t", "-s:2005"],
    "fr_inf_cpi": ["--na:fr", "--inf", "--cpi", "--policy", "-l", "-s:1996"],
    "fr_pop": ["--na:fr", "--pop", "-l", "--reg", "-s:1990"],
    "fr_constant": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr", "--constant", "-p", "-l", "-s:1997"],
    "all5": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de,fr", "-s:2010"],
    "cmp_mort_fr": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de,fr", "--com:mortgage", "-l", "-s:2015"],
    "cmp_fr": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de,fr", "--com", "-s:1990"],
    "fr_fx": ["--na:us,fr", "--fx", "-l", "-s:2000"],
    "fr_master": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:us,fr", "--master:usd", "-s:2010"],
    # Batch 14.3's second stage: France's balance of payments, Eurostat's quarters from 1999.
    "fr_pay1999": ["--no-label", "--na:fr", "--pay", "-s:1999"],
    "fr_pay_trade_r": ["--na:fr", "--pay:trade", "-r", "-l", "-s:1999"],
    "fr_pay_pc_reg": ["--no-label", "--na:fr", "--pay", "-p", "--reg", "-s:2005"],
    "fr_pay_master": ["--no-label", "--na:us,fr", "--pay:trade", "--master:usd", "-s:2008"],
    "pay_all5": ["--no-label", "--na:ca,us,gb,de,fr", "--pay", "-s:2010"],
    "cmp_cur_fr": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de,fr", "--com:current", "-l", "-s:2000"],
    "cmp_trade_base_fr": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:de,gb", "--com:trade", "--base:fr", "-r", "-s:2000"],
    # Batch 14.3's third stage: France's consumer prices before 1996, the national index scaled to the harmonised one.
    "fr_inf_cpi1955": ["--na:fr", "--inf", "--cpi", "-l", "-s:1955"],
    "fr_constant1980": ["--na:fr", "--constant", "--gdp", "-l", "-s:1980"],
    "fr_constant_pc_reg": ["--no-label", "--na:fr", "--constant", "-p", "--gdp", "--reg", "-s:1980"],
    "cmp_cpi_fr": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de,fr", "--com:cpi", "-l", "-s:1960"],
    "cmp_cpi_ttm_fr": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:gb,fr", "--com:cpi", "--ttm", "--base:de", "-s:1970"],
    # Batch 14.3, decision 175: Portugal, on France's code (euro_data), by its prefix --pt: and from --nations:pt.
    "pt_default": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--na:pt"],
    "pt1993_l": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--na:pt", "-s:1993", "-l"],
    "pt_rates": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--gdp", "--debt", "--interest", "--yield", "--na:pt", "--policy", "--mo", "-l", "-s:2003"],
    "pt_mo_all": ["--na:pt", "--mo:var,1-5,5-10,over10", "-l", "-s:2000"],
    "pt_r1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--na:pt", "-r", "-s:1995"],
    "pt_p1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--na:pt", "-p", "-s:1995"],
    "pt_lv": ["--na:pt", "--d:fm", "-i", "-s:1995", "-l"],
    "pt_reg1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--na:pt", "--reg", "-s:1995"],
    "pt_nat": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--gdp", "--debt", "--interest", "--yield", "--na:pt", "--pt:max:9", "--pt:top:400b", "-s:2005"],
    "pt_inf_cpi1955": ["--na:pt", "--inf", "--cpi", "--policy", "-l", "-s:1955"],
    "pt_pop": ["--na:pt", "--pop", "-l", "--reg", "-s:1995"],
    "pt_constant": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--na:pt", "--constant", "-p", "-l", "-s:1997"],
    "pt_constant_reg": ["--no-label", "--na:pt", "--constant", "--gdp", "--reg", "-s:1995"],
    "pt_pay1996": ["--no-label", "--na:pt", "--pay", "-s:1996"],
    "pt_pay_trade_r": ["--na:pt", "--pay:trade", "-r", "-l", "-s:1996"],
    "pt_pay_master": ["--no-label", "--na:us,pt", "--pay:trade", "--master:usd", "-s:2008"],
    "pt_fx": ["--na:us,pt", "--fx", "-l", "-s:2000"],
    "pt_master": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--na:us,pt", "--master:usd", "-s:2010"],
    "all6": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt", "-s:2010"],
    "pay_all6": ["--no-label", "--na:ca,us,gb,de,fr,pt", "--pay", "-s:2010"],
    "cmp_mort_pt": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt", "--com:mortgage", "-l", "-s:2015"],
    "cmp_pt": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--na:fr,pt", "--com", "-s:1995"],
    "cmp_cur_pt": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--na:fr,pt", "--com:current", "-l", "-s:2000"],
    "cmp_cpi_pt": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--na:fr,pt", "--com:cpi", "-l", "-s:1960"],
    "cmp_cpi_ttm_pt": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--na:de,pt", "--com:cpi", "--ttm", "--base:fr", "-s:1970"],
    "cmp_trade_base_pt": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:fr,gb", "--com:trade", "--base:pt", "-r", "-s:2000"],
    # 9.8, decision 176: Germany's and France's variable rate beside their bands, and the three nations' alone.
    "de_mo_var": ["--na:de", "--mo:var,1-5,5-10,over10", "-l", "-s:2000"],
    "fr_mo_var": ["--na:fr", "--mo:var,1-5,5-10,over10", "-l", "-s:2000"],
    "var3": ["--na:de,fr,pt", "--mo:var", "-l", "-s:2010"],
    # Batch 14.3, decision 177: Italy, on the shared code (euro_data), by its prefix --it: and from --nations:it.
    "it_default": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:it"],
    "it1991_l": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:it", "-s:1991", "-l"],
    "it_rates": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--it:mortgages:1-5,5-10,over10", "--gdp", "--debt", "--interest", "--yield", "--na:it", "--policy", "--mo", "-l", "-s:2003"],
    "it_mo_all": ["--na:it", "--mo:var,1-5,5-10,over10", "-l", "-s:2000"],
    "it_r1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:it", "-r", "-s:1995"],
    "it_p1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:it", "-p", "-s:1995"],
    "it_lv": ["--na:it", "--d:fm", "-i", "-s:1995", "-l"],
    "it_reg1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:it", "--reg", "-s:1995"],
    "it_nat": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:it", "--it:max:9", "--ita:top:4t", "-s:2005"],
    "it_inf_cpi1955": ["--na:it", "--inf", "--cpi", "--policy", "-l", "-s:1955"],
    "it_pop": ["--na:it", "--pop", "-l", "--reg", "-s:1995"],
    "it_constant": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:it", "--constant", "-p", "-l", "-s:1997"],
    "it_constant_reg": ["--no-label", "--na:it", "--constant", "--gdp", "--reg", "-s:1995"],
    "it_pay1995": ["--no-label", "--na:it", "--pay", "-s:1995"],
    "it_pay_trade_r": ["--na:it", "--pay:trade", "-r", "-l", "-s:1995"],
    "it_pay_master": ["--no-label", "--na:us,it", "--pay:trade", "--master:usd", "-s:2008"],
    "it_fx": ["--na:us,it", "--fx", "-l", "-s:2000"],
    "it_master": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:us,it", "--master:usd", "-s:2010"],
    "all7": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt,it", "-s:2010"],
    "pay_all7": ["--no-label", "--na:ca,us,gb,de,fr,pt,it", "--pay", "-s:2010"],
    "cmp_mort_it": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt,it", "--com:mortgage", "-l", "-s:2015"],
    "cmp_it": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr,it", "--com", "-s:1995"],
    "cmp_cur_it": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--na:pt,it", "--com:current", "-l", "-s:2000"],
    "cmp_cpi_it": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr,it", "--com:cpi", "-l", "-s:1960"],
    "cmp_cpi_ttm_it": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de,it", "--com:cpi", "--ttm", "--base:fr", "-s:1970"],
    "cmp_trade_base_it": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:fr,gb", "--com:trade", "--base:it", "-r", "-s:2000"],
    "var4": ["--na:de,fr,pt,it", "--mo:var", "-l", "-s:2010"],
    # 9.10, decision 178: Italy's 10-year from 1980, Eurostat's before the OECD's first month (1991-03).
    "it_yield1980": ["--no-label", "--na:it", "--y:10", "-s:1980"],
    "it1980_l": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:it", "-s:1980", "-l"],
    "cmp_10y_it1980": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de,fr,it", "--com", "-s:1980"],
    # Batch 14.3, decision 180: Spain, on the shared code (euro_data), by its prefix --es: and from --nations:es; its
    # regional level (S1312) alone, with the others and in "n"; its trade ending at its quarters.
    "es_default": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:es"],
    "es1980_l": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:es", "-s:1980", "-l"],
    "es_rates": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:es", "--policy", "--mo", "-l", "-s:2003"],
    "es_mo_all": ["--na:es", "--mo:var,1-5,5-10,over10", "-l", "-s:2000"],
    "es_r1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:es", "-r", "-s:1995"],
    "es_p1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:es", "-p", "-s:1995"],
    "es_lv": ["--na:es", "--d:fpm", "-i", "-s:1995", "-l"],
    "es_lv_n": ["--no-label", "--na:es", "--d:fn", "-i", "-p", "-s:1995"],
    "es_lv_p": ["--no-label", "--na:es", "--d:p", "--gdp", "-r", "-s:1995"],
    "es_reg1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:es", "--reg", "-s:1995"],
    "es_nat": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:es", "--es:max:9", "--esp:top:4t", "-s:2005"],
    "es_inf_cpi1954": ["--na:es", "--inf", "--cpi", "--policy", "-l", "-s:1954"],
    "es_pop": ["--na:es", "--pop", "-l", "--reg", "-s:1995"],
    "es_constant": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:es", "--constant", "-p", "-l", "-s:1997"],
    "es_constant_reg": ["--no-label", "--na:es", "--constant", "--gdp", "--reg", "-s:1995"],
    "es_pay1993": ["--no-label", "--na:es", "--pay", "-s:1993"],
    "es_pay_trade_r": ["--na:es", "--pay:trade", "-r", "-l", "-s:1995"],
    "es_pay_master": ["--no-label", "--na:us,es", "--pay:trade", "--master:usd", "-s:2008"],
    "es_fx": ["--na:us,es", "--fx", "-l", "-s:2000"],
    "es_master": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:us,es", "--master:usd", "-s:2010"],
    "all8": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt,it,es", "-s:2010"],
    "pay_all8": ["--no-label", "--na:ca,us,gb,de,fr,pt,it,es", "--pay", "-s:2010"],
    "cmp_mort_es": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt,it,es", "--com:mortgage", "-l", "-s:2015"],
    "cmp_es": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:it,es", "--com", "-s:1995"],
    "cmp_cur_es": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--na:pt,es", "--com:current", "-l", "-s:2000"],
    "cmp_cpi_es": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr,es", "--com:cpi", "-l", "-s:1960"],
    "cmp_trade_base_es": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr,it", "--com:trade", "--base:es", "-r", "-s:2000"],
    "cmp_10y_es1980": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de,it,es", "--com", "-s:1980"],
    "var5": ["--na:de,fr,pt,it,es", "--mo:var", "-l", "-s:2010"],
    # Batch 14.3, decision 182: the Netherlands, on the shared code (euro_data), by its prefix --nl: and from
    # --nations:nl; its 10-year from 1959; its balance of payments from 2003-Q2, both pairs ending at their quarters.
    "nl_default": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:nl"],
    "nl1959_l": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:nl", "-s:1959", "-l"],
    "nl_rates": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--nl:mortgages:1-5,5-10,over10", "--gdp", "--debt", "--interest", "--yield", "--na:nl", "--policy", "--mo", "-l", "-s:2003"],
    "nl_mo_all": ["--na:nl", "--mo:var,1-5,5-10,over10", "-l", "-s:2000"],
    "nl_r1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:nl", "-r", "-s:1995"],
    "nl_p1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:nl", "-p", "-s:1995"],
    "nl_lv": ["--na:nl", "--d:fm", "-i", "-s:1995", "-l"],
    "nl_lv_m": ["--no-label", "--na:nl", "--d:m", "-i", "-p", "-s:1995"],
    "nl_reg1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:nl", "--reg", "-s:1995"],
    "nl_nat": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:nl", "--nl:max:9", "--nld:top:2t", "-s:2005"],
    "nl_inf_cpi1960": ["--na:nl", "--inf", "--cpi", "--policy", "-l", "-s:1960"],
    "nl_pop": ["--na:nl", "--pop", "-l", "--reg", "-s:1995"],
    "nl_constant": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:nl", "--constant", "-p", "-l", "-s:1997"],
    "nl_constant_reg": ["--no-label", "--na:nl", "--constant", "--gdp", "--reg", "-s:1995"],
    "nl_pay2003": ["--no-label", "--na:nl", "--pay", "-s:2003"],
    "nl_pay_trade_r": ["--na:nl", "--pay:trade", "-r", "-l", "-s:2004"],
    "nl_pay_master": ["--no-label", "--na:us,nl", "--pay:trade", "--master:usd", "-s:2008"],
    "nl_fx": ["--na:us,nl", "--fx", "-l", "-s:2000"],
    "nl_master": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:us,nl", "--master:usd", "-s:2010"],
    "all9": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt,it,es,nl", "-s:2010"],
    "all10": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp", "-s:2010"],
    "pay_all9": ["--no-label", "--na:ca,us,gb,de,fr,pt,it,es,nl", "--pay", "-s:2010"],
    "cmp_mort_nl": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt,it,es,nl", "--com:mortgage", "-l", "-s:2015"],
    "cmp_nl": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de,nl", "--com", "-s:1995"],
    "cmp_cur_nl": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:es,nl", "--com:current", "-l", "-s:2004"],
    "cmp_cpi_nl": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr,nl", "--com:cpi", "-l", "-s:1960"],
    "cmp_trade_base_nl": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr,it", "--com:trade", "--base:nl", "-r", "-s:2004"],
    # Batch 14.3, decision 190: Japan, on readers of its own (jp_data), by its prefix --jp: and from --nations:jp; its
    # yields from 1974 (the 10-year 1986, the 30-year 1999), its debt from March 1980 (quarterly from 1997 Q4), its
    # GDP from 1994, its call rate from 1960, its balance of payments from 1996, no interest, no mortgage rate.
    "jp_default": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:jp"],
    "jp1975_l": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:jp", "-s:1975", "-l"],
    "jp_rates": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--yield", "--na:jp", "--policy", "--sp", "-l", "-s:1998"],
    "jp_policy1960": ["--na:jp", "--policy", "--inf", "-l", "-s:1960"],
    "jp_y_all": ["--no-label", "--na:jp", "--y:1,2,3,5,7,10,20,30", "--no-gdp", "--no-debt", "--no-interest", "-s:2024"],
    "jp_r1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:jp", "-r", "-s:1995"],
    "jp_p1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:jp", "-p", "-s:1995"],
    "jp_lv": ["--na:jp", "--d:fm", "-l", "-s:1980"],
    "jp_reg1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:jp", "--reg", "-s:1995"],
    "jp_nat": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--yield", "--na:jp", "--jp:max:5", "--jpn:top:2000t", "-s:2005"],
    "jp_cpi1955": ["--na:jp", "--cpi", "-l", "-s:1955"],
    "jp_constant": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:jp", "--constant", "-p", "-l", "-s:1997"],
    "jp_pay1997": ["--no-label", "--na:jp", "--pay", "-s:1997"],
    "jp_pay_trade_r": ["--na:jp", "--pay:trade", "-r", "-l", "-s:1997"],
    "jp_us_master": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:us,jp", "--master:usd", "-s:2000"],
    "jp_us_fx": ["--no-label", "--na:us,jp", "--fx", "--no-gdp", "--no-debt", "--no-interest", "-s:2000"],
    "cmp_jp": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de,jp", "--com", "-s:1995"],
    "cmp_cur_jp": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de,jp", "--com:current", "-l", "-s:1997"],
    "cmp_cpi_jp": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:us,jp", "--com:cpi", "-l", "-s:1960"],
    "cmp_10y_nl1960": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de,fr,nl", "--com", "-s:1960"],
    "var6": ["--na:de,fr,pt,it,es,nl", "--mo:var", "-l", "-s:2010"],
    # Portugal's daily yields from BPstat (9.13, decision 183): the five terms over their whole span (the gaps before
    # 2003 drawn as breaks), the crisis of 2010-12 day by day with the spread, the last weeks, and the comparison.
    "pt_yields_all": ["--na:pt", "--y:2,3,5,7,10", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1993"],
    "pt_y_sp2010": ["--na:pt", "--sp", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:2010"],
    "pt_y2026": ["--no-label", "--na:pt", "--y:2,3,5,7,10", "--no-gdp", "--no-debt", "--no-interest", "-s:2026"],
    "cmp_10y_pt_daily": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--na:de,fr,pt", "--com", "-s:2010"],
    # 9.14 (decision 185): France's eight daily terms from Webstat, the 10-year the OECD's monthly before 2004-11
    # (the join in the window from 2000, and over its whole span from 1960); its two spreads; the last weeks.
    "fr_yields_all": ["--na:fr", "--y:1,2,3,5,7,10,20,30", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:2000"],
    "fr_y10_1960": ["--no-label", "--na:fr", "--y:10", "--no-gdp", "--no-debt", "--no-interest", "-s:1960"],
    "fr_y_sp2005": ["--na:fr", "--sp:10y-2y,30y-10y", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:2005"],
    "fr_y2026": ["--no-label", "--na:fr", "--y:1,2,3,5,7,10,20,30", "--no-gdp", "--no-debt", "--no-interest", "-s:2026"],
    # Batch 14.3, decision 195: Australia, on readers of its own (au_data), by its prefix --aus: and from
    # --nations:au; its yields month-end before 1995 (the 10-year from 1969), daily after (the 2-, 3- and 5-year's gap of
    # 2013), its debt from 1988, its GDP and interest from 1960, its cash rates from 1976, its consumer prices from 1948
    # (the quarterly index joined to the monthly one in 2024), its balance of payments from 1959, no mortgage rate.
    "au_default": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--aus:yields:2y,3y,10y", "--na:au"],
    "au1970_l": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--aus:yields:2y,3y,10y", "--na:au", "-s:1970", "-l"],
    "au_rates": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--aus:yields:2y,3y,10y", "--gdp", "--debt", "--yield", "--na:au", "--policy", "--sp", "-l", "-s:1998"],
    "au_policy1976": ["--na:au", "--policy:target,market", "--inf", "-l", "-s:1976"],
    "au_y2013": ["--no-label", "--na:au", "--y:2,3,5,10", "--no-gdp", "--no-debt", "--no-interest", "-s:2013", "-e:2014-06-30"],
    "au_y_all": ["--na:au", "--y:2,3,5,10", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1969"],
    "au_r1990": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--aus:yields:2y,3y,10y", "--na:au", "-r", "-s:1990"],
    "au_p1990": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--aus:yields:2y,3y,10y", "--na:au", "-p", "-s:1990"],
    "au_lv": ["--na:au", "--d:fn", "--i:fn", "-l", "-s:1988"],
    "au_reg1990": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--aus:yields:2y,3y,10y", "--na:au", "--reg", "-s:1990"],
    "au_nat": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--aus:yields:2y,3y,10y", "--gdp", "--debt", "--yield", "--na:au", "--aus:max:6", "--aus:top:3t", "-s:2005"],
    "au_cpi1948": ["--na:au", "--cpi", "-l", "-s:1948"],
    "au_inf2020": ["--no-label", "--na:au", "--inf", "--policy", "--no-gdp", "--no-debt", "--no-interest", "-s:2020"],
    "au_constant": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--aus:yields:2y,3y,10y", "--na:au", "--constant", "-p", "-l", "-s:1990"],
    "au_pay1960": ["--no-label", "--na:au", "--pay", "-s:1960"],
    "au_pay_trade_r": ["--na:au", "--pay:trade", "-r", "-l", "-s:1990"],
    "au_us_master": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--aus:yields:2y,3y,10y", "--na:us,au", "--master:usd", "-s:2000"],
    "au_us_fx": ["--no-label", "--na:us,au", "--fx", "--no-gdp", "--no-debt", "--no-interest", "-s:2000"],
    "all11": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--aus:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au", "-s:2010"],
    "cmp_au": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--aus:yields:2y,3y,10y", "--na:jp,au", "--com", "-s:1995"],
    "cmp_cur_au": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--aus:yields:2y,3y,10y", "--na:jp,au", "--com:current", "-l", "-s:1997"],
    "cmp_cpi_au": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--aus:yields:2y,3y,10y", "--na:us,au", "--com:cpi", "-l", "-s:1960"],
    # Batch 51.2 (decision 199): the comparison's own measure of amounts. Its own % of GDP and per capita draw the
    # comparison as cmp_debt_r_reg's -r and cmp_gdp_eur_pc's -p do (the nations' charts in total); the nations per
    # person with the comparison in total; the comparison's balances per person at constant prices, the nations'
    # nominal and in total.
    "cmp_debt_own_r_reg": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com:debt", "--compare-r", "--reg", "-s:1990"],
    "cmp_gdp_eur_own_pc": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com:gdp", "--master:EUR", "--compare-p", "-s:1995"],
    "cmp_debt_pc_own_total": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ca,us", "--com:debt", "-p", "--no-compare-p", "-s:2000"],
    "cmp_cur_own_pc_con": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:us,gb", "--com:current", "--compare-p", "--compare-c", "-s:2000"],
    # Batch 51.3 (decision 202): Spain's daily yields from the Banco de España: its three terms from 1985, the 10-year
    # the OECD's monthly averages before 1991-11-11, the 3- and 5-year's gaps before 1996 breaks; its default spread
    # 10y-3y; its 3-year compared with Portugal's and Germany's.
    "es_daily_1985": ["--no-label", "--na:es", "--y:3,5,10", "--no-debt", "--no-gdp", "--no-interest", "-s:1985"],
    "es_spread": ["--na:es", "--sp", "-l", "-s:2005"],
    "cmp_3y_es": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--na:de,pt,es", "--com:3y", "-s:2000"],
    # Batch 51.4 (b) (decision 206): the made-up real rate, each nominal term less its central bank's inflation target.
    # Canada's three beside their nominal terms and its market r30, from before its first target (1991-02-26), with end
    # labels; the euro area's six from 1995, none before the ECB's start (1999); alone on three charts, each title saying
    # so, Japan's from 2013; beside the amounts under -r; the automatic start not held back by them; the U.S. and the UK,
    # which have the market's real yields, left without, Canada's drawn beside them.
    "less_target_ca": ["--na:ca", "--y:5,10,t5,t7,t10,r30", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1988"],
    "less_target_euro": ["--no-label", "--na:de,fr,pt,it,es,nl", "--y:10,t5,t7,t10,t20,t30", "--no-gdp", "--no-debt", "--no-interest", "-s:1995"],
    "less_target_alone": ["--no-label", "--na:de,jp,au", "--y:t5,t10,t20,t30", "--no-gdp", "--no-debt", "--no-interest", "-s:1990"],
    "less_target_amounts": ["--no-label", "--gdp", "--debt", "--interest", "--na:fr,jp", "--y:10,t10", "-r", "-s:2005"],
    "less_target_auto": ["--no-label", "--start:auto", "--na:jp", "--y:2,10,t10", "--no-gdp", "--no-debt", "--no-interest"],
    "less_target_us_uk": ["--na:ca,us,gb", "--y:10,t10", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:2015"],
    # Batch 51.6 (decision 209): the second made-up real rate, each nominal term less the inflation of its own years, those
    # still to come at today's target. Canada's 30-year, its market r30 and it from 1951, the dots beginning in its monthly
    # steps, with end labels (two dashed curves of one colour); Canada's 5- and 10-year with both made-up rates; the U.S.
    # and the UK, which have no yield less the target; the euro area's six and Japan; alone, the title saying so, and with
    # the target's alone, its title; a chart ending in 2005, every term's years read past its End; beside the amounts
    # under -r; the automatic start not held back by them; a window all in the dots.
    "less_later_ca30": ["--na:ca", "--y:30,r30,i30", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1951"],
    "less_later_ca": ["--na:ca", "--y:5,10,t5,t10,i5,i10", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1975"],
    "less_later_us_uk": ["--na:us,gb", "--y:10,r10,i5,i10,i20,i30", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1935"],
    "less_later_euro": ["--no-label", "--na:de,fr,pt,it,es,nl,jp", "--y:10,i5,i7,i10,i20,i30", "--no-gdp", "--no-debt", "--no-interest", "-s:1970"],
    "less_later_alone": ["--no-label", "--na:au,it", "--y:i5,i10", "--no-gdp", "--no-debt", "--no-interest", "-s:1965"],
    "less_later_both": ["--no-label", "--na:ca,jp", "--y:t10,i10", "--no-gdp", "--no-debt", "--no-interest", "-s:1990"],
    "less_later_2005": ["--na:us,ca", "--y:10,i5,i10,i30", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1990", "-e:2005"],
    "less_later_amounts": ["--no-label", "--gdp", "--debt", "--interest", "--na:us,fr", "--y:10,i10", "-r", "-s:1980"],
    "less_later_auto": ["--no-label", "--start:auto", "--na:gb", "--y:10,i10,i20", "--no-gdp", "--no-debt", "--no-interest"],
    "less_later_dots": ["--na:us", "--y:10,i10", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:2020"],
    # Batch 14.3, decision 210: Finland, on the shared code (euro_data), by its prefix --fi: and from --nations:fi; its
    # 10-year Eurostat's from 1987-11; its GDP from 1990, its levels' interest from 1975, its variable mortgage rate at
    # the start, its balance of payments from 1995, each pair's months after its last quarter; all twelve nations.
    "fi_default": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fi"],
    "fi1985_l": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fi", "-s:1985", "-l"],
    "fi_rates": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:fi", "--policy", "--mo", "-l", "-s:2003"],
    "fi_mo_all": ["--na:fi", "--mo:var,1-5,5-10,over10", "-l", "-s:2000"],
    "fi_r1990": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fi", "-r", "-s:1990"],
    "fi_p1990": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fi", "-p", "-s:1990"],
    "fi_lv": ["--na:fi", "--d:fm", "-i", "-s:1975", "-l"],
    "fi_lv_m": ["--no-label", "--na:fi", "--d:m", "-i", "-p", "-s:1990"],
    "fi_reg1990": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fi", "--reg", "-s:1990"],
    "fi_nat": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:fi", "--fi:max:9", "--fin:top:400b", "-s:2005"],
    "fi_inf_cpi1955": ["--na:fi", "--inf", "--cpi", "--policy", "-l", "-s:1955"],
    "fi_pop": ["--na:fi", "--pop", "-l", "--reg", "-s:1990"],
    "fi_constant": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fi", "--constant", "-p", "-l", "-s:1990"],
    "fi_constant_reg": ["--no-label", "--na:fi", "--constant", "--gdp", "--reg", "-s:1990"],
    "fi_pay1995": ["--no-label", "--na:fi", "--pay", "-s:1995"],
    "fi_pay_trade_r": ["--na:fi", "--pay:trade", "-r", "-l", "-s:1995"],
    "fi_pay_master": ["--no-label", "--na:us,fi", "--pay:trade", "--master:usd", "-s:2008"],
    "fi_fx": ["--na:us,fi", "--fx", "-l", "-s:2000"],
    "fi_made_up": ["--na:fi", "--y:10,t10,i10", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1985"],
    "all12": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--aus:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi", "-s:2010"],
    "cmp_mort_fi": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt,it,es,nl,fi", "--com:mortgage", "-l", "-s:2015"],
    "cmp_fi": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de,fi", "--com", "-s:1990"],
    "cmp_cur_fi": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:nl,fi", "--com:current", "-l", "-s:1996"],
    "cmp_cpi_fi": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr,fi", "--com:cpi", "-l", "-s:1960"],
    "cmp_trade_base_fi": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr,it", "--com:trade", "--base:fi", "-r", "-s:1998"],
    # Batch 14.3, decision 211: Ireland, on the shared code (euro_data), by its prefix --ie: and from --nations:ie; its
    # 10-year from 1970-12, its variable and 1-to-5-year mortgage rates at the start (the second broken 2003 to 2017-06),
    # none over 10 years, its price index quarterly before 1996, its balance of payments by quarters alone from 2002;
    # all thirteen nations.
    "ie_default": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ie"],
    "ie1970_l": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ie", "-s:1970", "-l"],
    "ie_rates": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--ie:mortgages:1-5,var", "--gdp", "--debt", "--interest", "--yield", "--na:ie", "--policy", "--mo", "-l", "-s:2003"],
    "ie_mo_all": ["--na:ie", "--mo:var,1-5,5-10,over10", "-l", "-s:2000"],
    "ie_r1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ie", "-r", "-s:1995"],
    "ie_p1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ie", "-p", "-s:1995"],
    "ie_lv": ["--na:ie", "--d:fm", "-i", "-s:1995", "-l"],
    "ie_lv_m": ["--no-label", "--na:ie", "--d:m", "-i", "-p", "-s:1995"],
    "ie_reg1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ie", "--reg", "-s:1995"],
    "ie_nat": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:ie", "--ie:max:9", "--irl:top:800b", "-s:2005"],
    "ie_inf_cpi1955": ["--na:ie", "--inf", "--cpi", "--policy", "-l", "-s:1955"],
    "ie_cpi1990": ["--na:ie", "--inf", "--cpi", "-l", "-s:1990", "--e:2000"],
    "ie_pop": ["--na:ie", "--pop", "-l", "--reg", "-s:1995"],
    "ie_constant": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ie", "--constant", "-p", "-l", "-s:1995"],
    "ie_pay2002": ["--no-label", "--na:ie", "--pay", "-s:2002"],
    "ie_pay_trade_r": ["--na:ie", "--pay:trade", "-r", "-l", "-s:2002"],
    "ie_pay_master": ["--no-label", "--na:us,ie", "--pay:trade", "--master:usd", "-s:2008"],
    "ie_fx": ["--na:us,ie", "--fx", "-l", "-s:2000"],
    "ie_made_up": ["--na:ie", "--y:10,t10,i10", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1970"],
    "all13": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--aus:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie", "-s:2010"],
    "cmp_mort_ie": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt,it,es,nl,fi,ie", "--com:mortgage", "-l", "-s:2015"],
    "cmp_ie": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:gb,ie", "--com", "-s:1970"],
    "cmp_debt_r_ie": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--na:pt,ie", "--com:debt", "--compare-relative", "-l", "-s:1995"],
    "cmp_cpi_ie": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr,ie", "--com:cpi", "-l", "-s:1960"],
    "cmp_trade_base_ie": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr,it", "--com:trade", "--base:ie", "-r", "-s:2003"],
    # Batch 14.3, decision 212: Denmark, on the shared code (euro_data) with its krone and its own policy rates (dk_data),
    # by its prefix --dk: and from --nations:dk; its 10-year from 1983-06, its discount rate then the certificates of
    # deposit's, pre-DESTR then DESTR, its mortgage bands from 2003, i10 and no t10; the krone as a master currency and
    # against the dollar and the euro; all fourteen nations.
    "dk_default": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:dk"],
    "dk1983_l": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:dk", "-s:1983", "-l"],
    "dk_rates": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--dk:mortgages:1-5,over10", "--gdp", "--debt", "--interest", "--yield", "--na:dk", "--policy", "--mo", "-l", "-s:2003"],
    "dk_policy1987": ["--na:dk", "--policy:target,market", "--inf", "-l", "-s:1987"],
    "dk_policy2015": ["--na:dk", "--policy:target,market", "-l", "-s:2015"],
    "dk_mo_all": ["--na:dk", "--mo:var,1-5,5-10,over10", "-l", "-s:2003"],
    "dk_r1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:dk", "-r", "-s:1995"],
    "dk_p1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:dk", "-p", "-s:1995"],
    "dk_lv": ["--na:dk", "--d:fm", "-i", "-s:1995", "-l"],
    "dk_lv_m": ["--no-label", "--na:dk", "--d:m", "-i", "-p", "-s:1995"],
    "dk_reg1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:dk", "--reg", "-s:1995"],
    "dk_nat": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:dk", "--dk:max:9", "--dnk:top:4t", "-s:2005"],
    "dk_inf_cpi1967": ["--na:dk", "--inf", "--cpi", "--policy", "-l", "-s:1967"],
    "dk_pop": ["--na:dk", "--pop", "-l", "--reg", "-s:1995"],
    "dk_constant": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:dk", "--constant", "-p", "-l", "-s:1995"],
    "dk_pay2005": ["--no-label", "--na:dk", "--pay", "-s:2005"],
    "dk_pay_trade_r": ["--na:dk", "--pay:trade", "-r", "-l", "-s:2005"],
    "dk_pay_master": ["--no-label", "--na:us,dk", "--pay:trade", "--master:usd", "-s:2008"],
    "dk_master": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de,dk", "--master:dkk", "-s:1995"],
    "dk_fx": ["--na:us,dk", "--fx", "-l", "-s:1971"],
    "dk_fx_euro": ["--na:de,dk", "--fx", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1999"],
    "dk_made_up": ["--na:dk", "--y:10,t10,i10", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1980"],
    "all14": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--aus:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk", "-s:2010"],
    "cmp_mort_dk": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt,it,es,nl,fi,ie,dk", "--com:mortgage", "-l", "-s:2015"],
    "cmp_dk": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:nl,dk", "--com", "-s:1980"],
    "cmp_policy_dk": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de,dk", "--com:policy", "-l", "-s:1987"],
    "cmp_debt_r_dk": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fi,dk", "--com:debt", "--compare-relative", "-l", "-s:1995"],
    "cmp_cpi_dk": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr,dk", "--com:cpi", "-l", "-s:1960"],
    "cmp_trade_base_dk": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr,it", "--com:trade", "--base:dk", "-r", "-s:2005"],
    # Batch 14.3, decision 215: Norway, on the shared code (euro_data) with its krone, the BIS's policy rate and
    # Statistics Norway's mortgage rates (no_data), by its prefix --nor: and from --nations:no; its 10-year from 1985-01,
    # its policy rate from 1986-03 (the credit facility rate's 50 % of 1986-05), its four mortgage bands from 2013-12,
    # t10 and i10, no overnight rate; the krone as a master currency and against the dollar and the euro; all fifteen.
    "no_default": ["--no-label", "--start:auto", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:no"],
    "no1985_l": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:no", "-s:1985", "-l"],
    "no_rates": ["--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:no", "--policy", "--mo", "-l", "-s:2013"],
    "no_policy1986": ["--na:no", "--policy:target,market", "--inf", "-l", "-s:1986"],
    "no_policy2015": ["--na:no", "--policy:target,market", "-l", "-s:2015"],
    "no_mo_all": ["--na:no", "--mo:var,1-3,3-5,over5", "-l", "-s:2013"],
    "no_r2002": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:no", "-r", "-s:2002"],
    "no_p2002": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:no", "-p", "-s:2002"],
    "no_lv": ["--na:no", "--d:fm", "-i", "-s:2000", "-l"],
    "no_lv_m": ["--no-label", "--na:no", "--d:m", "-i", "-p", "-s:2000"],
    "no_reg": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:no", "--reg", "-s:2002"],
    "no_nat": ["--no-label", "--yields:1m,3m,1y,3y,10y,30y,r30", "--gdp", "--debt", "--interest", "--yield", "--na:no", "--nor:max:9", "--nor:top:8t", "-s:2005"],
    "no_inf_cpi1955": ["--na:no", "--inf", "--cpi", "--policy", "-l", "-s:1955"],
    "no_pop": ["--na:no", "--pop", "-l", "--reg", "-s:1995"],
    "no_constant": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:no", "--constant", "-p", "-l", "-s:2000"],
    "no_pay2012": ["--no-label", "--na:no", "--pay", "-s:2012"],
    "no_pay_trade_r": ["--na:no", "--pay:trade", "-r", "-l", "-s:2012"],
    "no_pay_master": ["--no-label", "--na:us,no", "--pay:trade", "--master:usd", "-s:2012"],
    "no_master": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:dk,no", "--master:nok", "-s:2000"],
    "no_fx": ["--na:us,no", "--fx", "-l", "-s:1971"],
    "no_fx_euro": ["--na:de,no", "--fx", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1999"],
    "no_made_up": ["--na:no", "--y:10,t10,i10", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1985"],
    "all15": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--aus:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no", "-s:2010"],
    "cmp_mort_no": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt,it,es,nl,fi,ie,dk,no", "--com:mortgage", "-l", "-s:2015"],
    "cmp_no": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:gb,no", "--com", "-s:1980"],
    "cmp_policy_no": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:dk,no", "--com:policy", "-l", "-s:1986"],
    "cmp_debt_r_no": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:dk,no", "--com:debt", "--compare-relative", "-l", "-s:2000"],
    "cmp_cpi_no": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:de,no", "--com:cpi", "-l", "-s:1955"],
    "cmp_trade_base_no": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:fr,it", "--com:trade", "--base:no", "-r", "-s:2012"],
    # Batch 54.1: the exchange rates compared, each at 100 on its first date in the window; the mark before the euro
    # ("First Date"); a master and a base nation their reference; their TTM changes; the U.S. alone, none drawn.
    "cmp_fx_l": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de,jp", "--com:fx", "-l", "-s:2005"],
    "cmp_fx_old_reg": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ca,us,de", "--com:fx", "--reg", "-s:1990"],
    "cmp_fx_master": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com:fx", "--master:EUR", "-s:2015"],
    "cmp_fx_base_jp": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb", "--com:fx", "--base:jp", "-l", "-s:2010"],
    "cmp_fx_ttm_base": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--aus:yields:2y,3y,10y", "--na:ca,us,gb,de,au", "--com:fx", "--ttm", "--base:gb", "-l", "-s:2012"],
    "cmp_fx_us": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:us", "--com:fx", "-s:2015"],
    # Batch 54.6: the population density compared: every nation, its line labels; from 1700 with the segments, over the
    # UK's steps of 1801 and 1922 (the denser Ireland in, then out) and Canada's of 1949; against a base over Germany's of
    # 1990 and the U.S.' of 1960; its TTM changes; two nations carried on to today.
    "cmp_density_l": ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no", "--com:density", "-l", "-s:1960"],
    "cmp_density_old_reg": ["--na:ca,gb", "--com:density", "--reg", "-s:1700"],
    "cmp_density_base_us": ["--na:ca,gb,de", "--com:density", "--base:us", "-l", "-s:1947"],
    "cmp_density_ttm": ["--na:ca,us,de,no", "--com:density", "--ttm", "-l", "-s:1985"],
    "cmp_density_short": ["--na:fr,no", "--com:density", "-s:2015"],
    # Batch 54.5 (a): the made-up real rates compared; t10 for every nation with a target (the U.S., the UK and Germany
    # too, Denmark left off), the years to come in finer dots at one target or at each bank's, a base, the TTM change.
    "cmp_t10_all": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--aus:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,jp,au,dk,no", "--com:t10", "-l", "-s:2000"],
    "cmp_i10_each": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--aus:yields:2y,3y,10y", "--na:ca,us,gb,au", "--com:i10", "-s:1995"],
    "cmp_i30_one": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ca,us", "--com:i30", "-l", "-s:1990"],
    "cmp_t5_base": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--pt:yields:2y,3y,10y", "--na:ca,us,fr,pt", "--com:t5", "--base:us", "-s:2005"],
    "cmp_i10_ttm": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ca,de,jp", "--com:i10", "--ttm", "-s:2010"],
    # Batch 54.5 (b): the spreads compared, a 0 line in place of the shading; Spain left off 10y-2y; Canada's
    # monthly steps before 2001; Spain's 5y-3y broken at its gaps; a base, the TTM change; a typed pair of a real term.
    "cmp_sp_10y2y": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--pt:yields:2y,3y,10y", "--aus:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,pt,es,jp,au", "--com:10y-2y", "-l", "-s:2000"],
    "cmp_sp_10y3m": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ca,us", "--com:10y-3m", "-l", "-s:1990"],
    "cmp_sp_es_gaps": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:es,us", "--com:5y-3y", "-s:1988", "-e:1996"],
    "cmp_sp_base_de": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de,jp", "--com:10y-5y", "--base:de", "-l", "-s:2010"],
    "cmp_sp_ttm": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ca,us,de", "--com:10y-2y", "--ttm", "-l", "-s:2015"],
    "cmp_sp_real": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:us,gb,de", "--com:10y-r10", "-s:2010"],
    # Batch 54.3: each nation's share of the nations' total; nominal debt at each date's rate, GDP at the End's under
    # --constant and under -r (compared as an amount), the population, interest's TTM change in points, a yield refused
    # (drawn as without, a note in the log).
    "cmp_share_debt": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de,fr,jp", "--com:debt", "--base-total", "-l", "-s:2000"],
    "cmp_share_gdp_const": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com:gdp", "--base-total", "--constant", "-s:2005"],
    "cmp_share_gdp_r": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ca,us,jp", "--com:gdp", "-r", "--base-total", "-s:1995"],
    "cmp_share_pop": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--aus:yields:2y,3y,10y", "--na:ca,us,gb,de,fr,it,es,jp,au", "--com:pop", "--base-total", "-l", "-s:1990"],
    "cmp_share_int_ttm": ["--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--uk:yields:5y,10y,20y,r30", "--na:ca,us,gb,de", "--com:interest", "--base-total", "--ttm", "-l", "-s:2012"],
    "cmp_share_refused": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--yields:1m,3m,1y,3y,10y,30y,r30", "--na:ca,us", "--com:10y", "--base-total", "-s:2015"],
    # Batch 54.19, the factory settings: Canada, the U.S. and the UK, the 10-year, the policy rate, inflation and one
    # mortgage rate each, the latest values labelled, from 2026-01-01; every nation's; an End given alone moving the
    # Start back with it (2019-01-01); the automatic start; and the factory with debt added, a series named.
    "factory": [],
    "factory_all15": ["--nations:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no"],
    "factory_end2020": ["--e:2020-06-01"],
    "factory_auto": ["--start:auto"],
    "factory_debt": ["--debt", "--yield", "--policy", "--inflation", "--mortgages"],
    # Batch 54.17, the TTM changes on the nations' charts: every kind of curve, the target range its midpoint; the exchange
    # rates and the price index alone, on one axis; the amounts as
    # % of GDP beside the population, on two right axes; the balance of payments' two curves, their gap shaded; steps without
    # Daily values; the automatic start; limits, a tolerance and segments set aside; the levels of government.
    "ttm_curves": ["--na:ca,us,de", "--gdp", "--debt", "--interest", "--yields:2y,10y", "--policy", "--inflation", "--mortgages", "--spreads:10y-2y",
                   "--cpi", "--ttm", "-l", "-s:2010"],
    "ttm_fx_cpi": ["--no-label", "--na:ca,us,de", "--fx", "--cpi", "--ttm", "-s:1995"],
    "ttm_r_pop": ["--no-label", "--na:ca,us", "--debt", "--interest", "-r", "--pop", "--ttm", "-s:2000"],
    "ttm_pay": ["--na:us,de", "--debt", "--pay", "--ttm", "-l", "-s:2005"],
    "ttm_steps": ["--no-label", "--na:ca,gb", "--gdp", "--debt", "--cpi", "--inflation", "--no-daily", "--ttm", "-s:1995"],
    "ttm_auto": ["--na:ca,us", "--debt", "--yield", "--ttm", "--start:auto"],
    "ttm_limits": ["--no-label", "--na:ca", "--debt", "--yield", "--max:6", "--top:5t", "--reg:2", "--ttm", "-s:2010"],
    "ttm_levels": ["--na:ca", "--d:fpm", "--ttm", "-l", "-s:2000"],
    # Batch 54.18, each amount at its own date's exchange rate: from before the daily rates; with the segments, over more than
    # 84 months, so fitted to one figure a month (54.40); at constant prices, each month's average, the limits in a third
    # currency; as TTM changes, the balance of payments' with them; and on the comparison: debt, against a base, GDP's TTM
    # change, a balance.
    "each_rate": ["--na:ca,us,jp", "--gdp", "--debt", "--master:usd", "--no-end-rates", "-l", "-s:1960"],
    "each_rate_reg": ["--no-label", "--na:ca,us", "--gdp", "--debt", "--fx", "--master:usd", "--no-end-rates", "--reg", "-s:2000"],
    "each_rate_const": ["--na:ca,gb", "--gdp", "--debt", "--constant", "-p", "--master:cad", "--no-end-rates", "--top:USD150k", "--bottom:USD10k", "-l", "-s:1990"],
    "each_rate_const_steps": ["--no-label", "--na:ca,us", "--gdp", "--debt", "--constant", "--no-daily", "--master:usd", "--no-end-rates", "-s:2005"],
    "each_rate_ttm": ["--na:ca,us", "--gdp", "--debt", "--pay", "--ttm", "--master:usd", "--no-end-rates", "-l", "-s:2005"],
    "cmp_each_debt_reg": ["--na:ca,us,gb,jp", "--com:debt", "--no-end-rates", "--reg", "-l", "-s:1990"],
    "cmp_each_base": ["--no-label", "--na:ca,us,gb", "--com:debt", "--base:de", "--no-end-rates", "-s:2000"],
    "cmp_each_gdp_ttm": ["--na:ca,us,gb,jp", "--com:gdp", "--ttm", "--no-end-rates", "-l", "-s:2005"],
    "cmp_each_current": ["--na:ca,gb,de", "--com:current", "--master:cad", "--no-end-rates", "-l", "-s:2005"],
    # 13.1: a euro nation's amounts before 1999 at its own currency's rate: each at its date's, at constant prices, on a chart
    # ended before the euro at its End's, with a limit; compared in U.S. dollars, against Germany, in euros by the mark; and as shares.
    "each_rate_euro": ["--na:us,fr", "--gdp", "--debt", "--master:usd", "--no-end-rates", "-l", "-s:1980"],
    "each_rate_euro_const": ["--no-label", "--na:us,it", "--gdp", "--debt", "--constant", "--master:usd", "--no-end-rates", "-s:1995", "--e:2005"],
    "master_before_euro": ["--na:us,fi", "--gdp", "--debt", "--master:usd", "--fi:top:eur200b", "-l", "-s:1990", "--e:1997-12-31"],
    "cmp_each_euro": ["--na:us,de,fr,it,fi,ie,eu", "--com:gdp", "--no-end-rates", "-l", "-s:1980", "--e:2005"],
    "cmp_each_euro_base": ["--no-label", "--na:fr,fi", "--com:gdp", "--base:de", "--no-end-rates", "-s:1980", "--e:2005"],
    "cmp_share_euro": ["--na:us,de,fr,it", "--com:gdp", "--base-total", "-l", "-s:1995", "--e:2005"],
    # Batch 54.28: segments under a month, labelled with their own rise, the legend saying so.
    "cmp_fx_reg_short": ["--no-label", "--na:us,gb,jp", "--com:fx", "--reg", "-s:2026-01-02"],
    # Batch 54.37 (decision 253): Japan's and Australia's debt at face value and at market value, both from their first
    # figure (Japan's March figures joined to the BIS's at 1997 Q4); market value alone, Canada's too since batch
    # 54.55 (its gross debt with a note before); both as TTM changes of % of GDP; both per person at constant prices, with segments.
    "jp_face_market": ["--na:jp", "--gdp", "--debt", "--yields:10y", "--jp:agg:gross,market", "-l", "-s:1980"],
    "au_face_market": ["--na:au", "--gdp", "--debt", "--interest", "--yields:10y", "--agg:gross,net,market", "-l", "-s:1988"],
    "jp_au_market": ["--no-label", "--na:ca,jp,au", "--debt", "--agg:market", "-s:1995"],
    "jp_market_r_ttm": ["--na:jp", "--debt", "--agg:gross,market", "-r", "--ttm", "-l", "-s:2000"],
    "jp_au_market_p_const": ["--no-label", "--na:jp,au", "--debt", "--agg:gross,market", "-p", "--constant", "--reg", "-s:1990"],
    # Batch 54.55 (decision 294): debt at both values for the UK, with its net debt beside them in the slate the others' market
    # value has, Germany, Canada, the U.S. (from before its face value begins) and Switzerland; as % of GDP; per person at
    # constant prices, with segments; as TTM changes; in steps. Then the comparisons: at market value, a nation without one left
    # off; as % of GDP; at constant prices; its shares of the total; and market over face value, against a base, as TTM changes.
    "uk_face_net_market": ["--na:gb", "--gdp", "--debt", "--interest", "--yields:10y", "--agg:gross,net,market", "-l", "-s:1980"],
    "de_face_market": ["--na:de", "--gdp", "--debt", "--yields:10y", "--agg:gross,market", "-l", "-s:1990"],
    "ca_face_market": ["--na:ca", "--gdp", "--debt", "--interest", "--yields:10y", "--agg:gross,market", "-l", "-s:1985"],
    "us_face_market": ["--na:us", "--gdp", "--debt", "--agg:gross,market", "-l", "-s:1940"],
    "ch_face_market": ["--na:ch", "--debt", "--yields:10y", "--agg:gross,market", "-l", "-s:1988"],
    "face_market_r": ["--no-label", "--na:ca,us,gb,de,ch", "--debt", "--agg:gross,market", "-r", "-s:1980"],
    "face_market_p_const": ["--no-label", "--na:ca,us,gb,de", "--debt", "--agg:gross,market", "-p", "--constant", "--reg", "-s:1985"],
    "face_market_ttm": ["--no-label", "--na:us,gb,fr,it", "--debt", "--agg:gross,market", "--ttm", "-s:1995"],
    "market_steps": ["--no-label", "--na:gb,ch,no", "--debt", "--agg:market", "--no-daily", "-s:1985"],
    "cmp_market": ["--na:ca,us,gb,de,jp,kr,ch,in", "--com:market", "-l", "-s:1985"],
    "cmp_market_r": ["--na:ca,us,gb,de,jp", "--com:market", "--compare-relative", "-l", "-s:1990"],
    "cmp_market_const": ["--na:ca,us,gb,de", "--com:market", "--compare-constant", "--reg", "-l", "-s:1995"],
    "cmp_market_total": ["--no-label", "--na:us,gb,jp,ch", "--com:market", "--base-total", "-s:1995"],
    "cmp_gap": ["--na:ca,us,gb,de,jp,kr,ch,in", "--com:gap", "-l", "-s:1985"],
    "cmp_gap_all": ["--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,ch,se", "--com:gap", "-l", "-s:2000"],
    "cmp_gap_base": ["--na:ca,gb,de", "--com:gap", "--base:us", "-l", "-s:2000"],
    "cmp_gap_ttm": ["--no-label", "--na:us,gb,de", "--com:gap", "--ttm", "-s:2000"],
    # 56.1: the commodities named by --commodities, their charts without --fx, and counted as currencies or not, on the other's
    # chart and among the exchange rates compared, one of them the base. Off by default since 11.3: --treat stands in every
    # case drawn with them so counted, and commodities_default holds what is drawn without it.
    "commodities_default": ["--na:ca,us,gb", "--comm:gold,silver,wti", "--com:fx", "-l", "-s:2010"],
    "commodities": ["--na:ca,us", "--comm:gold,silver", "--treat", "-l", "-s:2000"],
    "commodities_debt": ["--na:us", "--comm:gold", "--debt", "--reg", "-l", "-s:1970"],
    "commodities_alone": ["--no-label", "--comm:gold,silver", "--no-treat", "-s:2015"],
    "commodities_no_treat": ["--na:ca,us", "--comm:gold,silver", "--fx", "--no-treat", "-l", "-s:2000"],
    "cmp_commodities_no_treat": ["--na:ca,us,gb", "--comm:gold,silver", "--com:fx", "--no-treat", "-l", "-s:2010"],
    "cmp_commodities_no_treat_base": ["--na:ca,us,gb", "--comm:gold,silver", "--com:fx", "--base:gold", "--no-treat", "-l", "-s:2010"],
    # 54.13 and 54.14 (10.0): gold and silver. Each metal's chart, today's years and from 1792; its own limits; as TTM
    # changes; alone, in U.S. dollars; as the master at the End's price and at each date's, one with the rates drawn in it;
    # as the base compared, as quoted and as TTM changes; among the currencies compared; and named without --fx, not drawn.
    "metals": ["--na:ca,us,gb,xau,xag", "--treat", "--fx", "-l", "-s:2000"],
    "metals_old_reg": ["--na:us,xau,xag", "--treat", "--fx", "--reg:8", "-l", "-s:1792", "--e:1975"],
    "metals_limits": ["--no-label", "--na:us,de,xau", "--fx", "--xau:top:5000", "--xau:bottom:500", "-s:2015"],
    "metals_ttm": ["--na:ca,us,xau", "--fx", "--ttm", "-l", "-s:2005"],
    "metals_alone": ["--na:gold", "--fx", "-l", "-s:2020"],
    "metals_master": ["--na:ca,us,gb,xau", "--master:gold", "--gdp", "--debt", "--interest", "-l", "-s:1970"],
    "metals_master_each_fx": ["--na:ca,us,xag", "--master:XAG", "--debt", "-p", "--fx", "--no-end-rates", "-l", "-s:1960"],
    "cmp_metals_base": ["--na:ca,us,gb,de", "--com:fx", "--base:gold", "-l", "-s:2005"],
    "cmp_metals_base_ttm": ["--na:ca,jp", "--com:fx", "--base:silver", "--ttm", "-l", "-s:2010"],
    "cmp_metals": ["--na:ca,us,xau,xag", "--treat", "--fx", "--com:fx", "--reg:8", "-l", "-s:2010"],
    "cmp_metals_debt": ["--na:ca,us,xag", "--com:debt", "--master:silver", "-l", "-s:1990"],
    "metals_not_drawn": ["--na:ca,xau", "--debt", "--com:debt", "--base:silver", "-s:2010"],
    # 54.38 (10.1): gold and silver compared without the nations' own exchange rates: with the segments; against a
    # base nation; the two against each other.
    # 54.43: Terry's chart of 2026-12-24, four currencies against the yen from 1971, 542 pieces at 0.3 %; the same tolerance typed.
    "cmp_fx_swings": ["--na:ca,us,gb,de,jp", "--com:fx", "--base:jp", "--reg", "-l", "-s:1950"],
    "cmp_fx_swings_typed": ["--no-label", "--na:us,jp", "--com:fx", "--base:jp", "--reg:0.3", "-s:2010"],
    # 54.44: a metal's tab with one line (a master currency), in the metal's colour.
    "metals_one_line": ["--na:ca,us,gb,xau,xag", "--master:USD", "--fx", "--reg", "-l", "-s:1950"],
    "cmp_metals_no_fx": ["--na:ca,us,gb,de,jp,xau,xag", "--treat", "--com:fx", "--reg", "-l", "-s:2025"],
    "cmp_metals_no_fx_base": ["--na:ca,jp,xau", "--treat", "--com:fx", "--base:jp", "-l", "-s:2015"],
    "cmp_metals_no_fx_ratio": ["--na:us,xau,xag", "--treat", "--com:fx", "--base:gold", "-l", "-s:2000"],
    # Batch 14.3, decision 260: South Korea, on readers of its own (kr_data), by its prefix --kr: and from --nations:kr:
    # the factory settings; everything from 1960 (GDP, central government's interest dotted to 2007, the debt from 1990);
    # its rates (the BIS's, the call rate of 1998); its amounts under each measure; its levels, yearly; its limits; its
    # prices from 1951; the balance of payments in won; the won as a master currency, against the others and compared;
    # t10 and i10; no mortgage rate; all sixteen nations.
    "kr_default": ["--na:kr", "-s:2025"],
    "kr1960_l": ["--gdp", "--debt", "--interest", "--yield", "--na:kr", "-s:1960", "-l"],
    "kr_rates": ["--na:kr", "--gdp", "--debt", "--interest", "--yield", "--policy:target,market", "--inf", "-l", "-s:1990"],
    "kr_policy2015": ["--na:kr", "--policy:target,market", "-l", "-s:2015"],
    "kr_r1990": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:kr", "-r", "-s:1990"],
    "kr_p1990_daily": ["--gdp", "--debt", "--interest", "--na:kr", "-p", "--daily", "-l", "-s:1990"],
    "kr_interest1972": ["--interest", "--na:kr", "-l", "-s:1972", "--e:2005"],
    "kr_lv": ["--na:kr", "--d:fm", "-i", "-s:2000", "-l"],
    "kr_lv_m_r": ["--no-label", "--na:kr", "--d:m", "-i", "-r", "-s:2005"],
    "kr_reg": ["--no-label", "--gdp", "--debt", "--interest", "--na:kr", "--reg", "-s:1975"],
    "kr_ttm": ["--gdp", "--debt", "--interest", "--na:kr", "--ttm", "-l", "-s:1980"],
    "kr_nat": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:kr", "--kr:max:9", "--kor:top:5000t", "-s:2005"],
    "kr_inf_cpi1951": ["--na:kr", "--inf", "--cpi", "-l", "-s:1951"],
    "kr_pop": ["--na:kr", "--pop", "-l", "--reg", "-s:1960"],
    "kr_constant": ["--gdp", "--debt", "--interest", "--na:kr", "--constant", "-p", "-l", "-s:1980"],
    "kr_pay1976": ["--na:kr", "--pay", "-l", "-s:1976"],
    "kr_pay_trade_r": ["--na:kr", "--pay:trade", "-r", "-l", "-s:1990"],
    "kr_master": ["--no-label", "--gdp", "--debt", "--interest", "--na:jp,kr", "--master:krw", "-s:2000"],
    "kr_master_usd": ["--gdp", "--debt", "--interest", "--na:us,kr", "--master:usd", "-l", "-s:2000"],
    "kr_fx": ["--na:ca,us,jp,kr", "--fx", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1981"],
    "kr_made_up": ["--na:kr", "--y:10,t10,i10", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1998"],
    "all16": ["--gdp", "--debt", "--interest", "--yield", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr", "--com:10y", "-l", "-s:2010"],
    "cmp_kr": ["--na:ca,us,jp,kr", "--com:10y", "-l", "-s:2000"],
    "cmp_debt_r_kr": ["--na:ca,us,jp,kr", "--com:debt", "--compare-relative", "-l", "-s:1990"],
    "cmp_interest_kr": ["--na:ca,us,kr", "--com:interest", "-l", "-s:1990"],
    "cmp_t10_kr": ["--na:ca,us,jp,kr", "--com:t10", "-l", "-s:2000"],
    "cmp_policy_kr": ["--na:jp,no,kr", "--com:policy", "-l", "-s:1999"],
    "cmp_density_kr": ["--na:jp,nl,kr", "--com:density", "-l", "-s:1960"],
    "cmp_fx_base_kr": ["--na:ca,us,jp", "--com:fx", "--base:kr", "-l", "-s:2005"],
    # Large percentages as multiples (54.41): the density and GDP against Canada; debt per person against the U.S. at each
    # date's rate; the same GDP over a later window without the U.S., in even steps; gold's and silver's TTM changes about
    # 1980, and the currencies' prices of silver compared; South Korea's of 1997 and 1998, the won's rates as multiples
    # beside debt, GDP and interest on the left axis, with the yields and the policy rate there too, beside the balance
    # of payments in won on the left, or outside where the left is taken; and its later years, all in even steps.
    "mult_density": ["--na:ca,us,gb,de,au,jp", "--com:density", "--base:ca", "-l", "-s:1950"],
    "mult_gdp": ["--na:ca,us,gb,de,au,jp", "--com:gdp", "--base:ca", "-l", "-s:1950"],
    "mult_debt_each": ["--no-label", "--na:ca,us,gb,de,au,jp", "--com:debt", "--base:us", "-p", "--no-end-rates", "-s:1950"],
    "mult_not_gdp": ["--na:ca,gb,au,fr", "--com:gdp", "--base:ca", "-l", "-s:2005"],
    "mult_metals": ["--na:ca,us,gb,xau,xag", "--treat", "--fx", "--ttm", "-l", "-s:1974", "--e:1986"],
    "mult_cmp_silver": ["--na:ca,us,jp", "--com:fx", "--base:silver", "--ttm", "-l", "-s:1974", "--e:1986"],
    "mult_kr": ["--na:ca,us,jp,kr", "--debt", "--gdp", "--interest", "--fx", "--ttm", "-l", "-s:1993", "--e:2005"],
    "mult_kr_rates": ["--na:ca,us,jp,kr", "--debt", "--gdp", "--yield", "--policy", "--fx", "--ttm", "-l", "-s:1993", "--e:2005"],
    "mult_kr_pay": ["--na:us,kr", "--pay", "--fx", "--ttm", "-l", "-s:1993", "--e:2005"],
    "mult_kr_pay_gdp": ["--no-label", "--na:us,kr", "--pay", "--gdp", "--yield", "--fx", "--ttm", "-s:1993", "--e:2005"],
    "mult_kr_r": ["--na:us,kr", "--debt", "-r", "--fx", "--ttm", "-l", "-s:1993", "--e:2005"],
    "mult_not_kr": ["--no-label", "--na:ca,us,jp,kr", "--debt", "--gdp", "--fx", "--ttm", "-s:2001", "--e:2012"],
    # Batch 14.3, decision 264: India, on readers of its own (in_data), by its prefix --ind: and from --nations:in: the
    # factory settings; everything from 1981 (the debt, GDP and interest from 1997, the 10-year from 1996); its rates, the
    # Bank Rate, the repo rate and the call rate; its amounts under each measure; its two levels, yearly; its limits; its
    # prices from 1957; the balance of payments in rupees; the rupee as a master currency, against the others and compared;
    # t10 and i10; all seventeen nations; and the Reserve Bank of India's figures: every term with its gaps, spreads broken
    # there, the housing loans' rate.
    "in_default": ["--na:in", "-s:2025"],
    "in1981_l": ["--gdp", "--debt", "--interest", "--yield", "--na:in", "-s:1981", "-l"],
    "in_rates": ["--na:in", "--gdp", "--debt", "--interest", "--yield", "--policy:target,market", "--inf", "-l", "-s:1990"],
    "in_policy1946": ["--na:in", "--policy", "-l", "-s:1946"],
    "in_r1997": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:in", "-r", "-s:1997"],
    "in_p1990_daily": ["--gdp", "--debt", "--na:in", "-p", "--daily", "-l", "-s:1990"],
    "in_lv": ["--na:in", "--d:fp", "-i", "-s:1996", "-l"],
    "in_reg": ["--no-label", "--gdp", "--debt", "--interest", "--na:in", "--reg", "-s:1981"],
    "in_ttm": ["--gdp", "--debt", "--na:in", "--ttm", "-l", "-s:1981"],
    "in_nat": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:in", "--ind:max:10", "--ind:top:500t", "-s:2005"],
    "in_inf_cpi1957": ["--na:in", "--inf", "--cpi", "-l", "-s:1957"],
    "in_pop": ["--na:in", "--pop", "-l", "--reg", "-s:1960"],
    "in_constant": ["--gdp", "--debt", "--na:in", "--constant", "-p", "-l", "-s:1981"],
    "in_pay1975": ["--na:in", "--pay", "-l", "-s:1975"],
    "in_pay_trade_r": ["--na:in", "--pay:trade", "-r", "-l", "-s:1997"],
    "in_master": ["--no-label", "--gdp", "--debt", "--na:us,in", "--master:inr", "-s:2000"],
    "in_master_usd": ["--gdp", "--debt", "--interest", "--na:us,in", "--master:usd", "-l", "-s:2000"],
    "in_fx": ["--na:ca,us,kr,in", "--fx", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1973"],
    "in_made_up": ["--na:in", "--y:10,t10,i10", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:2004"],
    "all17": ["--gdp", "--debt", "--interest", "--yield", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in", "--com:10y", "-l", "-s:2010"],
    "cmp_in": ["--na:ca,us,kr,in", "--com:10y", "-l", "-s:2000"],
    "cmp_debt_r_in": ["--na:ca,us,kr,in", "--com:debt", "--compare-relative", "-l", "-s:1990"],
    "cmp_t10_in": ["--na:ca,us,kr,in", "--com:t10", "-l", "-s:2000"],
    "cmp_policy_in": ["--na:us,kr,in", "--com:policy", "-l", "-s:1990"],
    "cmp_density_in": ["--na:nl,kr,in", "--com:density", "-l", "-s:1960"],
    "cmp_fx_base_in": ["--na:ca,us,kr", "--com:fx", "--base:in", "-l", "-s:2005"],
    "in_y_all": ["--na:in", "--y:1,2,3,5,7,10,20,30", "-l", "-s:1996"],
    "in_less": ["--na:in", "--y:t5,t30,i5,i20", "-l", "-s:1996"],
    "in_spreads": ["--na:in", "--y:2,10", "--sp:10-2,30-10", "-l", "-s:1996"],
    "in_mo": ["--na:in", "--mo", "--policy:target,market", "--y:10", "-l", "-s:2015"],
    "in_lv_p_r": ["--no-label", "--na:in", "--d:p", "-i", "-r", "-s:1997"],
    "cmp_interest_in": ["--na:ca,us,kr,in", "--com:interest", "--compare-relative", "-l", "-s:1990"],
    "cmp_mort_in": ["--na:ca,us,no,in", "--com:mortgage", "-l", "-s:2015"],
    "cmp_10y2y_in": ["--na:ca,us,in", "--com:10y-2y", "-l", "-s:1996"],
    # Batch 14.3, decisions 271 and 272: China, on readers of its own (cn_data), the last of the nations: the factory settings;
    # everything from 1992; its lending rate and no overnight rate; its amounts under each measure, the interest the general
    # budgets' alone before 2018; the IMF's estimate beside the official debt and alone; central and local government; every
    # yield term, daily; those less later inflation, which end; its limits; its prices from 1986; the balance of payments in
    # yuan; the yuan as a master currency, against the others and compared; left off the policy rates; all eighteen nations.
    "cn_default": ["--na:cn", "-s:2025"],
    "cn1992_l": ["--gdp", "--debt", "--interest", "--yield", "--na:cn", "-s:1992", "-l"],
    "cn_rates": ["--na:cn", "--gdp", "--debt", "--interest", "--yield", "--policy:target,market", "--inf", "-l", "-s:2006"],
    "cn_policy1996": ["--na:cn", "--policy", "-l", "-s:1996"],
    "cn_r2005": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:cn", "-r", "-s:2005"],
    "cn_p2016_daily": ["--gdp", "--debt", "--na:cn", "-p", "--daily", "-l", "-s:2016"],
    "cn_imf": ["--na:cn", "--debt", "--agg:gross,imf", "--gdp", "-l", "-s:1995"],
    "cn_imf_r": ["--no-label", "--na:cn", "--debt", "--agg:imf", "-r", "-s:1995"],
    "cn_lv": ["--na:cn", "--d:fm", "-i", "-s:2002", "-l"],
    "cn_lv_m_r": ["--no-label", "--na:cn", "--d:m", "-i", "-r", "-s:2016"],
    "cn_reg": ["--no-label", "--gdp", "--debt", "--interest", "--na:cn", "--reg", "-s:2005"],
    "cn_ttm": ["--gdp", "--debt", "--interest", "--na:cn", "--ttm", "-l", "-s:2006"],
    "cn_nat": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:cn", "--cn:max:6", "--cn:top:200t", "-s:2005"],
    "cn_inf_cpi1986": ["--na:cn", "--inf", "--cpi", "-l", "-s:1986"],
    "cn_pop": ["--na:cn", "--pop", "-l", "--reg", "-s:1960"],
    "cn_constant": ["--gdp", "--debt", "--interest", "--na:cn", "--constant", "-p", "-l", "-s:2005"],
    "cn_pay2005": ["--na:cn", "--pay", "-l", "-s:2005"],
    "cn_pay_trade_r": ["--na:cn", "--pay:trade", "-r", "-l", "-s:2005"],
    "cn_master": ["--no-label", "--gdp", "--debt", "--na:us,cn", "--master:cny", "-s:2005"],
    "cn_master_usd": ["--gdp", "--debt", "--interest", "--na:us,cn", "--master:usd", "-l", "-s:2005"],
    "cn_fx": ["--na:ca,us,in,cn", "--fx", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1981"],
    "cn_y_all": ["--na:cn", "--y:3m,6m,1,2,3,5,7,10,30", "-l", "-s:2006"],
    "cn_less": ["--na:cn", "--y:10,i5,i7,i10,t10", "-l", "-s:2006"],
    "cn_spreads": ["--na:cn", "--y:2,10", "--sp:10-2,30-10", "-l", "-s:2006"],
    "all18": ["--gdp", "--debt", "--interest", "--yield", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn", "--com:10y", "-l", "-s:2010"],
    "cmp_cn": ["--na:ca,us,in,cn", "--com:10y", "-l", "-s:2006"],
    "cmp_debt_r_cn": ["--na:ca,us,in,cn", "--com:debt", "--compare-relative", "-l", "-s:2000"],
    "cmp_interest_cn": ["--na:ca,us,in,cn", "--com:interest", "--compare-relative", "-l", "-s:2000"],
    "cmp_i10_cn": ["--na:ca,us,cn", "--com:i10", "-l", "-s:2006"],
    "cmp_policy_cn": ["--na:us,in,cn", "--com:policy", "-l", "-s:1996"],
    "cmp_density_cn": ["--na:nl,in,cn", "--com:density", "-l", "-s:1960"],
    "cmp_fx_base_cn": ["--na:ca,us,in", "--com:fx", "--base:cn", "-l", "-s:2005"],
    "cmp_10y2y_cn": ["--na:ca,us,cn", "--com:10y-2y", "-l", "-s:2006"],
    # Batch 14.3: Mexico, on readers of its own (mx_data), the last of the nations: the factory settings; everything from 1990,
    # the federal debt alone before 2008; its target rate and the two parts of its overnight rate; its amounts under each
    # measure; the federal government, and the states and municipalities; every yield term, daily, a month of the 5-year
    # lacking; the auctions' months before them, broken where one had none; its real yields, the 20-year's in two stretches;
    # those less the target and less later inflation; its spreads, 10y-1y its own; its mortgage rate; its limits; its prices from
    # 1957; its GDP from 1950; the balance of payments in pesos at a rate older than FRED's; the peso as a master currency,
    # against the others and compared; its interest compared, the federal government's; all nineteen nations.
    "mx_default": ["--na:mx", "-s:2025"],
    "mx1990_l": ["--gdp", "--debt", "--interest", "--yield", "--na:mx", "-s:1990", "-l"],
    "mx_rates": ["--na:mx", "--gdp", "--debt", "--interest", "--yield", "--policy:target,market", "--inf", "--mo", "-l", "-s:2003"],
    "mx_policy1998": ["--na:mx", "--policy:target,market", "-l", "-s:1998"],
    "mx_r1990": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:mx", "-r", "-s:1990"],
    "mx_p2005_daily": ["--gdp", "--debt", "--na:mx", "-p", "--daily", "-l", "-s:2005"],
    "mx_debt2006": ["--na:mx", "--debt", "-l", "-s:1992", "--e:2006"],
    "mx_lv": ["--na:mx", "--d:fp", "-i", "-s:1990", "-l"],
    "mx_lv_p_r": ["--no-label", "--na:mx", "--d:p", "-i", "-r", "-s:2008"],
    "mx_reg": ["--no-label", "--gdp", "--debt", "--interest", "--na:mx", "--reg", "-s:1995"],
    "mx_ttm": ["--gdp", "--debt", "--interest", "--na:mx", "--ttm", "-l", "-s:1996"],
    "mx_nat": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:mx", "--mx:max:12", "--mx:top:50t", "-s:1995"],
    "mx_inf_cpi1957": ["--na:mx", "--inf", "--cpi", "-l", "-s:1957"],
    "mx_pop": ["--na:mx", "--pop", "-l", "--reg", "-s:1960"],
    "mx_gdp1950": ["--na:mx", "--gdp", "--interest", "-l", "-s:1950"],
    "mx_constant": ["--gdp", "--debt", "--interest", "--na:mx", "--constant", "-p", "-l", "-s:1995"],
    "mx_pay1979": ["--na:mx", "--pay", "-l", "-s:1979"],
    "mx_pay_trade_r": ["--na:mx", "--pay:trade", "-r", "-l", "-s:1994"],
    "mx_master": ["--no-label", "--gdp", "--debt", "--na:us,mx", "--master:mxn", "-s:1995"],
    "mx_master_usd": ["--gdp", "--debt", "--interest", "--na:us,mx", "--master:usd", "-l", "-s:1995"],
    "mx_fx": ["--na:ca,us,cn,mx", "--fx", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1954"],
    "mx_y_all": ["--na:mx", "--y:1m,3m,6m,1,2,3,5,10,20,30", "-l", "-s:2003-06"],
    "mx_y1978": ["--na:mx", "--y:3m,1,3,5,10", "-l", "-s:1978", "--e:2006"],
    "mx_real": ["--na:mx", "--y:10,r10,r20,r30", "-l", "-s:2003"],
    "mx_less": ["--na:mx", "--y:5,t5,i5,i10,i20,i30", "-l", "-s:2000"],
    "mx_spreads": ["--na:mx", "--y:1,10", "--sp", "-l", "-s:2001"],
    "mx_spreads_more": ["--na:mx", "--sp:10-2,30-10,10-5", "-l", "-s:2001"],
    "mx_mortgage": ["--na:us,mx", "--mo:15", "-l", "-s:2004"],
    "all19": ["--gdp", "--debt", "--interest", "--yield", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx", "--com:10y", "-l", "-s:2010"],
    "cmp_mx": ["--na:ca,us,mx", "--com:10y", "-l", "-s:2001"],
    "cmp_r10_mx": ["--na:ca,us,mx", "--com:r10", "-l", "-s:2003"],
    "cmp_debt_r_mx": ["--na:ca,us,mx", "--com:debt", "--compare-relative", "-l", "-s:1990"],
    "cmp_interest_mx": ["--na:ca,us,mx", "--com:interest", "--compare-relative", "-l", "-s:1990"],
    "cmp_mort_mx": ["--na:ca,us,mx", "--com:mortgage", "-l", "-s:2004"],
    "cmp_policy_mx": ["--na:ca,us,mx", "--com:policy", "-l", "-s:2000"],
    "cmp_10y1y_mx": ["--na:ca,us,mx", "--com:10y-1y", "-l", "-s:2001"],
    "cmp_fx_base_mx": ["--na:ca,us,cn", "--com:fx", "--base:mx", "-l", "-s:1990"],
    # Its public sector's debt (decision 274) beside general government's and alone; compared, general government's alone.
    "mx_public": ["--na:mx", "--debt", "--agg:gross,public", "--gdp", "-l", "-s:2000"],
    "mx_public_r": ["--no-label", "--na:mx", "--debt", "--agg:public", "--interest", "-r", "-s:2008"],
    "mx_public_reg_pc": ["--na:mx", "--debt", "--agg:gross,public", "-p", "--reg", "-s:2008"],
    "cmp_debt_public_mx": ["--na:us,mx", "--debt", "--agg:gross,public", "--com:debt", "-l", "-s:2005"],
    # Batch 14.3: South Africa, on readers of its own (za_data), the last of the nations: the factory settings; everything from
    # 1960; its two debts from 1946, before and after general government's begins, and each alone; its rates, the policy rate's
    # three parts and the auctions' spike; the prime rate by the month and then by the day, with a margin, and beside the two
    # others of its term; its yields with the bill's missing month, less the target and less later inflation, its own spread;
    # its amounts under each measure; the interest where the fiscal years give way to the months, and the IMF's to the Treasury's; a level
    # it hasn't; its limits; prices from 1922; the balance of payments at the monthly rate before 1980; the rand as a master
    # currency, against the others from sterling's years and compared; compared, its debt and interest named national, its
    # prime rate no mortgage rate; all twenty nations.
    "za_default": ["--na:za", "-s:2025"],
    "za1960_l": ["--gdp", "--debt", "--interest", "--yield", "--na:za", "-s:1960", "-l"],
    "za_debts1946": ["--na:za", "--debt", "--agg:gross,general", "--gdp", "-l", "-s:1946"],
    "za_general": ["--na:za", "--debt", "--agg:general", "--gdp", "-l", "-s:2012"],
    "za_debts_r": ["--no-label", "--na:za", "--debt", "--agg:gross,general", "--interest", "-r", "-s:2000"],
    "za_rates": ["--na:za", "--gdp", "--debt", "--interest", "--yields:3m,10", "--policy:target,market", "--inf", "--mo", "-l", "-s:1995"],
    "za_policy1976": ["--na:za", "--policy:target,market", "-l", "-s:1976"],
    "za_policy1998": ["--na:za", "--policy:target,market", "--mo", "-l", "-s:1997-06", "--e:2002-06"],
    "za_prime1957": ["--na:za", "--mo", "-l", "-s:1957"],
    "za_prime_margin": ["--na:ca,us,za", "--prime:-0.5", "-l", "-s:1999"],
    "za_y1957": ["--na:za", "--y:3m,10", "-l", "-s:1957"],
    "za_y1987": ["--na:za", "--y:3m,10", "--sp", "-l", "-s:1986", "--e:1990"],
    "za_less": ["--na:za", "--y:10,t10,i10", "-l", "-s:1960"],
    "za_spreads": ["--na:za", "--y:3m,10", "--sp", "-l", "-s:1957"],
    "za_r1960": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:za", "-r", "-s:1960"],
    "za_p2005_daily": ["--gdp", "--debt", "--na:za", "-p", "--daily", "-l", "-s:2005"],
    "za_interest_join": ["--na:za", "--interest", "-l", "-s:2002", "--e:2007"],
    "za_interest_last": ["--na:za", "--interest", "--no-daily", "-l", "-s:2022"],
    "za_lv_none": ["--na:za", "--d:f", "-i", "-s:2005", "-l"],
    "za_reg": ["--no-label", "--gdp", "--debt", "--interest", "--na:za", "--reg", "-s:1980"],
    "za_ttm": ["--gdp", "--debt", "--interest", "--na:za", "--ttm", "-l", "-s:1996"],
    "za_nat": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:za", "--za:max:20", "--za:top:R20t", "-s:1990"],
    "za_inf_cpi1922": ["--na:za", "--inf", "--cpi", "-l", "-s:1922"],
    "za_pop": ["--na:za", "--pop", "-l", "--reg", "-s:1960"],
    "za_constant": ["--gdp", "--debt", "--interest", "--na:za", "--constant", "-p", "-l", "-s:1960"],
    "za_pay1960": ["--na:za", "--pay", "-l", "-s:1960"],
    "za_pay_trade_r": ["--na:za", "--pay:trade", "-r", "-l", "-s:1975"],
    "za_master": ["--no-label", "--gdp", "--debt", "--na:us,za", "--master:zar", "-s:1990"],
    "za_master_usd": ["--gdp", "--debt", "--interest", "--na:us,za", "--master:usd", "-l", "-s:1990"],
    "za_fx": ["--na:ca,us,gb,mx,za", "--fx", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1945"],
    "all20": ["--gdp", "--debt", "--interest", "--yield", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za", "--com:10y", "-l", "-s:2010"],
    "cmp_za": ["--na:ca,us,za", "--com:10y", "-l", "-s:1957"],
    "cmp_t10_za": ["--na:ca,us,za", "--com:t10", "-l", "-s:2000"],
    "cmp_debt_r_za": ["--na:ca,us,za", "--com:debt", "--compare-relative", "-l", "-s:1960"],
    "cmp_interest_za": ["--na:ca,us,mx,za", "--com:interest", "--compare-relative", "-l", "-s:1973"],
    "cmp_mort_za": ["--na:ca,us,za", "--com:mortgage", "-l", "-s:2004"],
    "cmp_policy_za": ["--na:ca,us,za", "--com:policy", "-l", "-s:1984"],
    "cmp_10y3m_za": ["--na:ca,us,za", "--com:10y-3m", "-l", "-s:1982"],
    "cmp_inf_za": ["--na:ca,us,za", "--com:inf", "-l", "-s:1923"],
    "cmp_fx_base_za": ["--na:ca,us,gb", "--com:fx", "--base:za", "-l", "-s:1950"],
    # 54.54: the exchange rates adjusted for inflation, on the nations' charts, the metals' and the comparison: many and
    # one, beside amounts at constant prices, against a master over the mark's months, as changes, with the segments.
    "fx_real": ["--na:ca,us,gb,de,jp,mx,za", "--fx:real", "-l", "-s:1975"],
    "fx_real_reg": ["--no-label", "--na:ca,us", "--fx:real", "--reg", "-s:1950"],
    "fx_real_amounts": ["--na:us,gb", "--debt", "--gdp", "--constant", "--fx:real", "-l", "-s:1990"],
    "fx_real_master": ["--na:ca,us,de", "--fx:real", "--master:USD", "-l", "-s:1955", "--e:2001"],
    "fx_real_ttm": ["--na:us,jp,in", "--fx:real", "--ttm", "-l", "-s:2005"],
    "metals_real": ["--na:ca,us,xau,xag", "--treat", "--fx:real", "-l", "-s:1920"],
    # 56.2: the EIA's energy prices: two oils in two currencies from before either begins; the products and gas, each alone in its currencies;
    # all seven commodities in one another; a master of barrels at each date's rate, before the first; against Brent; adjusted, with segments.
    "energy": ["--na:ca,us", "--comm:wti,brent", "-l", "-s:1985"],
    "energy_products": ["--na:ca,us", "--comm:gasoline,diesel,henryhub", "-l", "-s:1996"],
    "energy_all": ["--comm:gold,silver,wti,brent,gasoline,diesel,henryhub", "--treat", "-l", "-s:2005"],
    "energy_master": ["--na:ca,us", "--comm:wti", "--master:wti", "--debt", "--no-end-rates", "-l", "-s:1980"],
    "cmp_energy_base": ["--na:ca,us,jp", "--comm:wti,henryhub", "--treat", "--com:fx", "--base:brent", "-l", "-s:2000"],
    "energy_real_reg": ["--na:us", "--comm:wti,henryhub", "--treat", "--fx:real", "--reg", "-l", "-s:1986"],
    # 56.2 (b): the World Bank's monthly prices: a metal and the grains, each in three currencies' monthly averages; the gases by the month beside
    # the daily one, in one another; a master of tonnes at each date's rate; against wheat; adjusted, with segments; alone, in dollars.
    "monthly": ["--na:ca,us,jp", "--comm:copper,wheat", "-l", "-s:1960"],
    "monthly_grains": ["--comm:rice,soybeans,maize", "-l", "-s:1955"],
    "monthly_gases": ["--na:us,gb", "--comm:henryhub,europegas,japanlng", "--treat", "-l", "-s:1990"],
    "monthly_master": ["--na:ca,us", "--comm:wheat", "--master:wheat", "--debt", "--no-end-rates", "-l", "-s:1955"],
    "cmp_monthly_base": ["--na:ca,us,jp", "--comm:copper,brent", "--treat", "--com:fx", "--base:wheat", "-l", "-s:1990"],
    "monthly_real_reg": ["--na:us", "--comm:corn,gold", "--treat", "--fx:real", "--reg", "-l", "-s:1960"],
    # 56.5: WTI from 1946 and U.S. gas from 1922, by the year to 1959: each in the other and two currencies, across every join; the wellhead's years alone; compared, and as the
    # base; a master at each date's rate over them; adjusted, with segments.
    "older_energy": ["--na:ca,us", "--comm:wti,henryhub", "--treat", "-l", "-s:1920"],
    "older_energy_wellhead": ["--na:ca", "--comm:henryhub", "-l", "-s:1920", "--e:1988-12"],
    "older_energy_joins": ["--na:ca,us", "--comm:wti", "-l", "-s:1982", "--e:1987-12"],
    "older_energy_master": ["--na:ca,us", "--comm:henryhub", "--master:henryhub", "--debt", "--no-end-rates", "-l", "-s:1915"],
    "older_energy_real_reg": ["--na:us", "--comm:wti", "--fx:real", "--reg", "-l", "-s:1946"],
    "cmp_older_energy": ["--na:ca,us,jp", "--comm:wti,henryhub", "--treat", "--com:fx", "-l", "-s:1950"],
    "cmp_older_energy_base": ["--na:ca,us,jp", "--com:fx", "--base:henryhub", "-l", "-s:1920"],
    # 56.10: Alberta's oil and gas by the month: each in two currencies from before either begins; gas alone over the joins of 1994 and 2011; the two oils and the two gases in
    # one another; a barrel the master at each date's rate; adjusted, with segments; gas beside the Henry Hub's and oil beside WTI compared; against a unit of the gas.
    "alberta": ["--na:ca,us", "--comm:wcs,aeco", "-l", "-s:1986"],
    "alberta_gas_joins": ["--na:ca", "--comm:aeco", "-l", "-s:1992", "--e:2012-12"],
    "alberta_in_one_another": ["--na:ca", "--comm:wti,wcs,henryhub,aeco", "--treat", "-l", "-s:2005"],
    "alberta_master": ["--na:ca,us", "--comm:wcs", "--master:wcs", "--debt", "--no-end-rates", "-l", "-s:2000"],
    "alberta_real_reg": ["--na:ca", "--comm:aeco", "--fx:real", "--reg", "-l", "-s:1988"],
    "cmp_alberta_gas": ["--na:ca", "--comm:henryhub,aeco", "--com:commodities", "-l", "-s:2000"],
    "cmp_alberta_oil": ["--na:us", "--comm:wti,wcs", "--com:commodities", "-l", "-s:2005"],
    "cmp_alberta_base": ["--na:ca,us,jp", "--comm:wti", "--treat", "--com:fx", "--base:aeco", "-l", "-s:2005"],
    # 58.1: debt and interest as % of each government's own revenue: every level of the U.S. and Canada, the U.S.' from the
    # yearly figures of 1929 on; the UK's from 1946; the aggregates of nations read from five sources, India's and South Africa's
    # yearly; New Zealand's levels across its gaps; Japan's by fiscal years; Germany's held; TTM changes; segments and limits; the
    # curves that are no government's left out; the comparison, against a base and changing, and at market value.
    "u_own_lv": ["-u", "--debt:fpmn", "--own", "-l", "-s:1925"],
    "c_own_lv": ["-c", "--debt:fpmn", "--interest", "--own", "-l", "-s:1950"],
    "uk_own_lv": ["--na:gb", "--debt:fm", "--interest", "--own", "-l", "-s:1945"],
    "own_aggregates": ["--na:ca,us,gb,fr,kr", "--debt", "--interest", "--own", "-l", "-s:1990"],
    "own_yearly": ["--na:in,za,mx", "--debt", "--interest", "--own", "-l", "-s:1980"],
    "nz_own_lv": ["--na:nz", "--debt:fm", "--interest", "--own", "-l", "-s:1975"],
    "jp_own_lv": ["--na:jp", "--debt:fm", "--interest", "--own", "-l", "-s:1995"],
    "de_own_held": ["--na:de", "--debt:fpmn", "--own", "--no-daily", "-l", "-s:1990"],
    "own_ttm": ["-c", "-u", "--debt", "--interest", "--own", "--ttm", "-l", "-s:1990"],
    "own_reg_limits": ["-u", "--debt:fn", "--own", "--reg", "--us:top:1000%", "--us:bottom:20%", "-s:1970"],
    "own_left_out": ["-u", "--debt", "--gdp", "--pay", "--yields:10y", "--own", "-s:1960"],
    "cmp_own_debt": ["--na:ca,us,gb,de,jp,au,kr,in,br", "--com:debt", "--compare-own-revenue", "-l", "-s:1990"],
    "cmp_own_interest_base": ["--na:ca,us,gb,de,jp", "--com:interest", "--compare-own-revenue", "--base:us", "-l", "-s:1990"],
    "cmp_own_ttm": ["--na:ca,us,gb,de", "--com:debt", "--compare-own-revenue", "--ttm", "-l", "-s:1995"],
    "cmp_own_market": ["--na:ca,us,gb,de", "--com:market", "--compare-own-revenue", "-l", "-s:1985"],
    # 25.1: the listed companies' value: the U.S.' from 1945 beside debt and GDP; as % of GDP, Ireland's and the 27's; four by the year, India's and
    # Australia's with years left out; held in steps; under a master, with segments; per person at constant prices beside levels; as TTM changes; Iceland, which has
    # none; under own revenue, left out; an End between two figures; the factory window. Compared: as % of GDP, against a base, shares of the total, TTM changes.
    "listed_us": ["-u", "--listed", "--debt", "--gdp", "-l", "-s:1945"],
    "listed_r": ["--na:ca,us,ie,eu", "--listed", "--debt", "-r", "-l", "-s:1980"],
    "listed_yearly": ["--na:ch,in,za,au", "--listed", "--gdp", "-l", "-s:1980"],
    "listed_held": ["--na:jp,mx", "--listed", "--no-daily", "-l", "-s:1985"],
    "listed_master_reg": ["--na:us,gb,jp", "--listed", "--master:USD", "--reg", "-l", "-s:1995"],
    "listed_pc_con": ["--na:de,ro", "--listed", "--debt:fm", "-p", "--con", "-l", "-s:1995"],
    "listed_ttm": ["--na:ca,kr", "--listed", "--debt", "--ttm", "-l", "-s:2000"],
    "listed_none": ["--na:is", "--listed", "--debt", "-s:2010"],
    "listed_own": ["-u", "--debt", "--listed", "--own", "-s:1990"],
    "listed_past": ["--na:pl,br", "--listed", "-l", "-s:2000", "--e:2015-03"],
    "listed_factory": ["--na:us,ch", "--listed", "-l"],
    "cmp_listed_r": ["--na:ca,us,gb,de,jp,ie,ch,in", "--com:listed", "--compare-r", "-l", "-s:2000"],
    "cmp_listed_base": ["--na:us,de,jp,ch", "--com:listed", "--base:us", "--compare-p", "-l", "-s:2000"],
    "cmp_listed_total": ["--na:us,de,jp,cn,kr", "--com:listed", "--base-total", "-l", "-s:2000"],
    "cmp_listed_ttm": ["--na:ca,us,gb", "--com:listed", "--ttm", "-l", "-s:2010"],
    # 56.2 (c): platinum and palladium, their months and their days; all four metals against the dollar; a master of ounces at each date's price; adjusted, with
    # segments; alone, in dollars, over the join and the misprint.
    "platinum": ["--na:ca,us,jp", "--comm:platinum,palladium", "--treat", "-l", "-s:1955"],
    "platinum_join": ["--comm:platinum,palladium", "-l", "-s:2008", "--e:2010-12"],
    "platinum_master": ["--na:ca,us", "--comm:palladium", "--master:palladium", "--debt", "--no-end-rates", "-l", "-s:1985"],
    "cmp_four_metals": ["--na:ca,us,gb", "--comm:gold,silver,platinum,palladium", "--treat", "--com:fx", "-l", "-s:1990"],
    "cmp_platinum_base": ["--na:ca,us,jp", "--comm:gold", "--treat", "--com:fx", "--base:platinum", "-l", "-s:1970"],
    "platinum_real_reg": ["--na:us", "--comm:platinum", "--fx:real", "--reg", "-l", "-s:1960"],
    # 14.12: twelve more by the month (56.2 (d)): the metals, over iron ore's misprint; coal and the food by the kilogram, in two currencies; one the master; gold's, silver's and
    # platinum's old months in another currency, a point a month; and the commodities' prices compared (56.3): by the day and by the month together; in a master's currency over the
    # gas's wellhead years; more than are named; in gold; adjusted, against a base's currency, with segments; as TTM changes; in a company; none ticked.
    "monthly_metals": ["--na:ca,us", "--comm:aluminium,nickel,zinc,lead,tin,ironore", "-l", "-s:1960"],
    "monthly_food": ["--na:ca,us", "--comm:coal,coffee,cocoa,sugar,cotton,beef", "-l", "-s:1960"],
    "monthly_ore_held": ["--comm:ironore", "-l", "-s:1963", "--e:1968-12"],
    "monthly_beef_master": ["--na:ca,us", "--comm:beef", "--master:beef", "--debt", "-l", "-s:1980"],
    "metals_old_months": ["--na:ca,jp", "--comm:gold,silver,platinum", "-l", "-s:1971", "--e:1982-12"],
    "cmp_commodities": ["--na:us", "--comm:gold,silver,copper,wti", "--com:commodities", "-l", "-s:1990"],
    "cmp_commodities_master": ["--na:ca,us", "--comm:gold,wti,henryhub", "--com:commodities", "--master:CAD", "-l", "-s:1975"],
    "cmp_commodities_many": ["--na:us", "--comm:gold,copper,ironore,coal,wheat,coffee,sugar,beef", "--com:commodities", "-l", "-s:1972"],
    "cmp_commodities_gold": ["--na:us", "--comm:gold,silver,wti", "--com:commodities", "--base:gold", "-l", "-s:1970"],
    "cmp_rcommodities_reg": ["--na:ca,us", "--comm:gold,wheat", "--com:rcommodities", "--base:ca", "--reg", "-l", "-s:1960"],
    "cmp_commodities_ttm": ["--na:us", "--comm:copper,brent", "--com:commodities", "--ttm", "-l", "-s:2015"],
    "cmp_commodities_company": ["--na:us", "--comm:gold,copper", "--compan:nvda", "--com:commodities", "--master:NVDA", "-l", "-s:2015"],
    "cmp_commodities_none": ["--na:ca,us", "--com:commodities", "-s:2015"],
    # Batch 57 (12.0): the nations' share-price indexes: two in two currencies; alone, no currency else; a franc before 1999, the euro area's from then, one
    # begun late; the three whose figures are left out in part; in gold, with segments; under a master; adjusted, with segments; as TTM changes; its own limits.
    # Compared: five, each in its own currency; one ticked beside the nations, all in the base's; in a master's; adjusted, with segments; as TTM changes.
    "shares": ["--na:ca,us", "--eq:ca,us", "-l", "-s:2000"],
    "shares_alone": ["--no-label", "--eq:gb", "-s:1990"],
    "shares_franc": ["--na:us,fr", "--eq:fr,ea,ro", "-l", "-s:1960"],
    "shares_faults": ["--na:us", "--eq:br,in,za", "-l", "-s:1955"],
    "shares_gold_reg": ["--na:us", "--eq:us", "--comm:gold", "--treat", "--reg", "-l", "-s:1970"],
    "shares_master": ["--na:ca,us,jp", "--eq:jp", "--master:USD", "-l", "-s:1970"],
    "shares_real_reg": ["--na:ca,us", "--eq:us", "--fx:real", "--reg", "-l", "-s:1960"],
    "shares_ttm": ["--na:ca,us", "--eq:ca", "--ttm", "-l", "-s:2000"],
    "shares_limits": ["--no-label", "--na:ca", "--eq:ca", "--eqca:top:500", "--eqca:bottom:50", "-s:2000"],
    "cmp_shares": ["--na:ca,us,gb,de,jp", "--com:shares", "-l", "-s:2000"],
    "cmp_shares_base": ["--na:ca,us,gb,eu", "--eq:ch", "--com:shares", "--base:us", "-l", "-s:1990"],
    "cmp_shares_master": ["--na:ca,us,jp", "--com:shares", "--master:CAD", "-l", "-s:1980"],
    "cmp_rshares_reg": ["--na:ca,us,gb", "--com:rshares", "--reg", "-l", "-s:1960"],
    "cmp_shares_ttm": ["--na:ca,us", "--com:shares", "--ttm", "-l", "-s:2015"],
    # Batch 25: each nation's share prices on its own chart: beside debt and GDP; beside yields, the start found; alone; converted to a master and over
    # consumer prices, a franc before 1999 among them; beside the price index, both with segments; as TTM changes, the euro area's on the Union's; beside the
    # exchange rates; under % of GDP, where the master acts on them alone; the three nations whose figures are left out in part; in ounces of gold; alone over
    # consumer prices, in lire before 1999.
    "stocks": ["--na:ca,us", "--stocks", "--debt", "--gdp", "-l", "-s:2000"],
    "stocks_yields": ["--na:ca,us,jp", "--yields:10y", "--stocks", "-l", "--start:auto"],
    "stocks_alone": ["--no-label", "--na:gb", "--stocks", "-s:1990"],
    "stocks_master_real": ["--na:ca,us,fr", "--stocks", "--listed", "--master:USD", "--constant", "-l", "-s:1965"],
    "stocks_cpi_reg": ["--na:us,de", "--stocks", "--cpi", "--reg", "-l", "-s:1960"],
    "stocks_ttm": ["--na:ca,eu", "--stocks", "--debt", "--ttm", "-l", "-s:2000"],
    "stocks_fx": ["--na:us,jp", "--stocks", "--fx", "-l", "-s:1971"],
    "stocks_relative_master": ["--na:ca,us", "--stocks", "--debt", "-r", "--master:USD", "-l", "-s:1995"],
    "stocks_faults": ["--na:br,in,za", "--stocks", "-l", "-s:1955"],
    "stocks_gold": ["--na:us", "--stocks", "--comm:gold", "--master:XAU", "-l", "-s:1970"],
    "stocks_real_alone": ["--na:it", "--stocks", "--constant", "-l", "-s:1960"],
    # Batch 57 (14.0): the largest companies' market values: one in two currencies; one alone; three from before their listings;
    # one with two estimates before its listing; the two listed in 2026, to a later End than the others'; in steps; one in another; with gold, segments, both boxes;
    # the U.S. debt in Nvidias; adjusted, with segments; as TTM changes, no estimate among them; its own limits; on a share index's chart.
    # Compared: six named in the title; all eighteen; in the base's currency; in a master that is one of them; adjusted, with segments; as shares of their total;
    # as TTM changes; and among the exchange rates.
    "companies": ["--na:ca,us", "--compan:nvda", "-l", "-s:2000"],
    "companies_alone": ["--no-label", "--compan:jpm", "-s:1999"],
    "companies_before": ["--compan:goog,tsla,spcx", "-l", "-s:1995"],
    "companies_gap": ["--compan:amzn", "-l", "-s:1995"],
    "companies_2026": ["--compan:ant,spcx", "-l", "-s:2015", "--e:2026-12-20"],
    "companies_steps": ["--no-daily", "--na:us,gb", "--compan:aapl,avgo", "-l", "-s:2005"],
    "companies_treat": ["--na:us", "--compan:nvda,aapl", "--treat-c", "-l", "-s:2005"],
    "companies_gold_reg": ["--na:us", "--compan:msft", "--comm:gold", "--treat", "--treat-c", "--reg", "-l", "-s:1999"],
    "companies_debt_in": ["--na:us", "--compan:nvda", "--debt", "--gdp", "--master:NVDA", "-l", "-s:2010"],
    "companies_real_reg": ["--na:ca,us", "--compan:wmt", "--fx:real", "--reg", "-l", "-s:1999"],
    "companies_ttm": ["--na:ca", "--compan:meta", "--ttm", "-l", "-s:2010"],
    # 14.1: a share's price, earnings and revenue: all four curves; from before a listing, steps, in a master's currency adjusted with segments; a loss
    # alone on the right axis; changes, a fiscal year of 52 weeks among them; in euro reports; nothing yet to draw; no curve; what a company as the master leaves out.
    "company_share": ["--compan:nvda,mu,brk", "--share", "--earn", "--reve", "-l", "-s:1999"],
    "company_share_cad": ["--na:ca,us", "--compan:meta,tsla", "--no-daily", "--share", "--earn", "-l", "-s:2007"],
    "company_share_real": ["--na:ca", "--compan:wmt,lly", "--no-mark", "--share", "--reve", "--master:cad", "--fx:real", "--reg", "-l", "-s:1999"],
    "company_earnings": ["--compan:amd,amzn,avgo", "--no-mark", "--earn", "--reg", "-l", "-s:1999"],
    "company_share_ttm": ["--compan:aapl,jpm", "--share", "--earn", "--reve", "--ttm", "-l", "-s:2005"],
    "company_share_abroad": ["--compan:tsm,asml", "--no-mark", "--share", "--earn", "--reve", "-l", "-s:1999"],
    "company_share_new": ["--compan:spcx,ant", "--share", "--earn", "--reve", "-l", "-s:2015", "--e:2026-12-20"],
    # 57.3: from the end of 1993, by the older rules for earnings a share; the oldest compared.
    "company_share_1993": ["--compan:msft,mu,lly,brk", "--share", "--earn", "--reve", "-l", "-s:1993", "--e:2005-12-31"],
    "company_share_1993b": ["--compan:aapl,amd,jpm,wmt", "--share", "--earn", "--reve", "-l", "-s:1993", "--e:2005-12-31"],
    # Those not listed in New York: their values in three currencies; a share's figures in won, yuan and U.S. dollars, a loss among them; one in its own currency; beside American ones.
    "companies_abroad": ["--na:kr,cn", "--compan:aramco,samsung,skhy,tencent", "-l", "-s:2019"],
    "company_share_home": ["--compan:aramco,samsung,skhy,tencent", "--no-mark", "--share", "--earn", "--reve", "-l", "-s:2019"],
    "company_share_won": ["--na:kr", "--compan:samsung", "--share", "--earn", "--reve", "--master:krw", "--ttm", "-l", "-s:2019"],
    # Their years before 2019-09: SK hynix's results by the half-year, a loss, shares split.
    "company_share_2004": ["--compan:samsung,skhy,tencent", "--share", "--earn", "--reve", "-l", "-s:2004", "--e:2019-06-30"],
    # Samsung from 1997: results by the year alone, by the half-year and by the quarter, two losses, revenue by the year to 2008.
    "company_share_1997": ["--compan:samsung", "--share", "--earn", "--reve", "-l", "-s:1997", "--e:2010-12-31"],
    "cmp_companies_abroad": ["--compan:nvda,tsm,aramco,samsung,skhy,tencent", "--com:companies", "-l", "-s:2015"],
    "company_none": ["--compan:goog", "--no-mark", "-s:2010"],
    "company_share_gold": ["--na:us", "--compan:msft,nvda", "--share", "--master:nvda", "-l", "-s:2005"],
    "companies_limits": ["--no-label", "--compan:nvda", "--nvda:top:10t", "--nvda:bottom:1t", "-s:2020"],
    "shares_company": ["--na:us", "--eq:us", "--compan:aapl", "--treat-c", "-l", "-s:2000"],
    "cmp_companies": ["--compan:nvda,aapl,goog,msft,amzn,tsla", "--com:companies", "-l", "-s:1999"],
    "cmp_companies_all": ["--compan:nvda,aapl,goog,msft,amzn,tsm,meta,avgo,tsla,mu,lly,brk,amd,jpm,wmt,asml,spcx,ant", "--com:companies", "-l", "-s:1995", "--e:2026-12-20"],
    "cmp_companies_1993": ["--compan:aapl,msft,mu,lly,brk,amd,jpm,wmt,amzn,tsm,asml", "--com:companies", "-l", "-s:1993", "--e:2003-12-31"],
    "cmp_companies_base": ["--na:ca,us", "--compan:aapl,msft", "--com:companies", "--base:ca", "-l", "-s:2005"],
    "cmp_companies_master": ["--compan:nvda,aapl", "--com:companies", "--master:NVDA", "-l", "-s:2010"],
    "cmp_rcompanies_reg": ["--compan:aapl,wmt", "--com:rcompanies", "--reg", "-l", "-s:1999"],
    "cmp_companies_total": ["--compan:nvda,aapl,goog,msft,amzn,meta,tsla", "--com:companies", "--base-total", "-l", "-s:2010"],
    "cmp_companies_ttm": ["--compan:nvda,aapl,spcx", "--com:companies", "--ttm", "-l", "-s:2015"],
    "cmp_fx_companies": ["--na:ca,us,gb", "--compan:nvda,aapl", "--comm:gold", "--com:fx", "--treat", "--treat-c", "-l", "-s:2010"],
    "cmp_rfx": ["--na:ca,us,gb,de,jp,in,mx,za", "--com:rfx", "-l", "-s:1975"],
    "cmp_rfx_base_reg": ["--na:ca,us,gb,au,cn", "--com:rfx", "--base:jp", "--reg", "-l", "-s:1950"],
    "cmp_rfx_gold": ["--na:ca,us,xag", "--treat", "--com:rfx", "--base:gold", "-l", "-s:1970"],
    "cmp_rfx_ttm": ["--na:ca,us,de,kr,no,dk", "--com:rfx", "--ttm", "-l", "-s:2000"],
    # Batch 14.3: Brazil, on readers of its own (br_data), the last of the nations: the factory settings; everything from 1995,
    # and asked for from 1980; its two debts, the central bank's alone, each a share of GDP; its rates; its yields by the day, the
    # 1- and 2-year's months without a bond, the real ones, less later inflation, its spread; the policy rate from its first day;
    # GDP where the central bank's months give way to the IMF's quarters; its levels, together, as shares and one alone; its
    # amounts under each measure; its limits, reais by their sign; its prices, asked for before what is drawn; the balance of
    # payments; the real as a master currency, against the others, at constant prices and compared; compared, its home loans
    # beside India's; all twenty-one nations.
    "br_default": ["--na:br", "-s:2025"],
    "br1995_l": ["--gdp", "--debt", "--interest", "--yield", "--na:br", "-s:1995", "-l"],
    "br_s1980": ["--na:br", "--gdp", "--debt", "--interest", "--policy", "-s:1980"],
    "br_debts": ["--na:br", "--debt", "--agg:gross,bcb", "--gdp", "-l", "-s:1998"],
    "br_bank": ["--na:br", "--debt", "--agg:bcb", "--gdp", "-l", "-s:2006"],
    "br_debts_r": ["--no-label", "--na:br", "--debt", "--agg:gross,bcb", "--interest", "-r", "-s:2006"],
    "br_rates": ["--na:br", "--gdp", "--debt", "--interest", "--yields:1,2,5,10", "--policy:target,market", "--inf", "--mo", "-l", "-s:1995"],
    "br_y2004": ["--na:br", "--y:1,2,5,10", "-l", "-s:2004-06"],
    "br_y2021": ["--na:br", "--y:1,2,5", "-l", "-s:2021", "--e:2023"],
    "br_real": ["--na:br", "--y:r5,r10,r20,r30", "-l", "-s:2004-06"],
    "br_less": ["--na:br", "--y:5,10,r10,i5,i10", "-l", "-s:2004"],
    "br_policy1999": ["--na:br", "--policy:target,market", "-l", "-s:1998-06", "--e:2003"],
    "br_spreads": ["--na:br", "--y:1,2,10", "--sp:10-2,10-1", "-l", "-s:2005"],
    "br_r1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:br", "-r", "-s:1995"],
    "br_p2005_daily": ["--gdp", "--debt", "--na:br", "-p", "--daily", "-l", "-s:2005"],
    "br_gdp_join": ["--na:br", "--gdp", "--pay", "-l", "-s:1995", "--e:1999"],
    "br_lv": ["--gdp", "--debt", "--interest", "--na:br", "--d:fp", "-l", "-s:2005"],
    "br_lv_r": ["--no-label", "--debt", "--interest", "--na:br", "--d:fp", "-r", "-s:2005"],
    "br_lv_f": ["--na:br", "--d:f", "-i", "--no-daily", "-l", "-s:2020"],
    "br_reg": ["--no-label", "--gdp", "--debt", "--interest", "--na:br", "--reg", "-s:1995"],
    "br_ttm": ["--gdp", "--debt", "--interest", "--na:br", "--ttm", "-l", "-s:1996"],
    "br_nat": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:br", "--br:max:20", "--br:top:R$20t", "-s:2000"],
    "br_inf_cpi1980": ["--na:br", "--inf", "--cpi", "-l", "-s:1980"],
    "br_pop": ["--na:br", "--pop", "-l", "--reg", "-s:1960"],
    "br_constant": ["--gdp", "--debt", "--interest", "--na:br", "--constant", "-p", "-l", "-s:1995"],
    "br_pay1995": ["--na:br", "--pay", "-l", "-s:1995"],
    "br_pay_trade_r": ["--na:br", "--pay:trade", "-r", "-l", "-s:1995"],
    "br_master": ["--no-label", "--gdp", "--debt", "--na:us,br", "--master:brl", "-s:1995"],
    "br_master_usd": ["--gdp", "--debt", "--interest", "--na:us,br", "--master:usd", "-l", "-s:1995"],
    "br_fx": ["--na:ca,us,gb,mx,za,br", "--fx", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1990"],
    "br_fx_real": ["--na:ca,us,br", "--fx:real", "-l", "-s:1995"],
    "all21": ["--gdp", "--debt", "--interest", "--yield", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br", "--com:10y", "-l", "-s:2010"],
    "cmp_br": ["--na:ca,us,za,br", "--com:10y", "-l", "-s:2006"],
    "cmp_r10_br": ["--na:ca,us,gb,mx,br", "--com:r10", "-l", "-s:2004"],
    "cmp_debt_r_br": ["--na:ca,us,mx,za,br", "--com:debt", "--compare-relative", "-l", "-s:1995"],
    "cmp_interest_br": ["--na:ca,us,mx,za,br", "--com:interest", "--compare-relative", "-l", "-s:2005"],
    "cmp_mort_br": ["--na:ca,us,in,br", "--com:mortgage", "-l", "-s:2010"],
    "cmp_policy_br": ["--na:ca,us,mx,br", "--com:policy", "-l", "-s:1998"],
    "cmp_10y2y_br": ["--na:ca,us,br", "--com:10y-2y", "-l", "-s:2006"],
    "cmp_inf_br": ["--na:ca,us,za,br", "--com:inf", "-l", "-s:1994"],
    "cmp_fx_base_br": ["--na:ca,us,gb", "--com:fx", "--base:br", "-l", "-s:1990"],
    "cmp_rfx_br": ["--na:ca,us,mx,za,br", "--com:rfx", "-l", "-s:1995"],
    # Batch 14.3: Switzerland, on readers of its own (ch_data), the last of the nations: the factory settings; everything from 1980,
    # and asked for from 1950; its rates; its yields by the day, negative for years, the 10-year's months before 1988 and the feed's
    # days after the others end; less later inflation, its spreads; the policy rate's three parts, a join of them at a time; its five
    # mortgage rates; its debt by year ends and then quarters; GDP where the IMF's years give way to Eurostat's quarters; its three
    # levels, two of them together, as shares and one alone; its amounts under each measure; its limits, francs by their code; its
    # prices; the balance of payments; the franc as a master currency, against the others, at constant prices and compared;
    # compared, its mortgage rate beside the UK's; all twenty-two nations.
    "ch_default": ["--na:ch", "-s:2025"],
    "ch1980_l": ["--gdp", "--debt", "--interest", "--yield", "--na:ch", "-s:1980", "-l"],
    "ch_s1950": ["--na:ch", "--gdp", "--debt", "--interest", "--policy", "-s:1950"],
    "ch_rates": ["--na:ch", "--gdp", "--debt", "--interest", "--yields:1,2,5,10", "--policy:target,market", "--inf", "--mo", "-l", "-s:2007"],
    "ch_y1988": ["--na:ch", "--y:1,2,3,5,7,10,20,30", "-l", "-s:1986"],
    "ch_y1987": ["--na:ch", "--y:2,10", "-l", "-s:1986-06", "--e:1989-06"],
    "ch_y2026": ["--na:ch", "--y:1,2,10,30", "--policy", "-l", "-s:2026-05"],
    "ch_less": ["--na:ch", "--y:5,10,20,i5,i10,i20", "-l", "-s:1988"],
    "ch_spreads": ["--na:ch", "--y:2,10,30", "--sp:10-2,30-10", "-l", "-s:1986"],
    "ch_policy1946": ["--na:ch", "--policy", "-l", "-s:1946"],
    "ch_policy1999": ["--na:ch", "--policy", "-l", "-s:1998-06", "--e:2001"],
    "ch_policy2019": ["--na:ch", "--policy", "-l", "-s:2019-01", "--e:2020"],
    "ch_mort": ["--na:ch", "--mo:var,2f,3f,5f,10f", "-l", "-s:1980"],
    "ch_debt1990": ["--na:ch", "--debt", "-l", "-s:1990", "--e:2012"],
    "ch_gdp_join": ["--na:ch", "--gdp", "--pay", "-l", "-s:1980", "--e:1999"],
    "ch_r1980": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:ch", "-r", "-s:1980"],
    "ch_p1990_daily": ["--gdp", "--debt", "--na:ch", "-p", "--daily", "-l", "-s:1990"],
    "ch_lv": ["--gdp", "--debt", "--interest", "--na:ch", "--d:fpm", "-l", "-s:1990"],
    "ch_lv_r": ["--no-label", "--debt", "--interest", "--na:ch", "--d:fn", "-r", "-s:1990"],
    "ch_lv_f": ["--na:ch", "--d:f", "-i", "--no-daily", "-l", "-s:2015"],
    "ch_reg": ["--no-label", "--gdp", "--debt", "--interest", "--na:ch", "--reg", "-s:1980"],
    "ch_ttm": ["--gdp", "--debt", "--interest", "--na:ch", "--ttm", "-l", "-s:1990"],
    "ch_nat": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:ch", "--ch:max:8", "--ch:min:-2", "--ch:top:CHF1t", "-s:1980"],
    "ch_inf_cpi1955": ["--na:ch", "--inf", "--cpi", "-l", "-s:1955"],
    "ch_pop": ["--na:ch", "--pop", "-l", "--reg", "-s:1960"],
    "ch_constant": ["--gdp", "--debt", "--interest", "--na:ch", "--constant", "-p", "-l", "-s:1980"],
    "ch_pay1983": ["--na:ch", "--pay", "-l", "-s:1983"],
    "ch_pay_trade_r": ["--na:ch", "--pay:trade", "-r", "-l", "-s:1983"],
    "ch_master": ["--no-label", "--gdp", "--debt", "--na:us,ch", "--master:chf", "-s:1980"],
    "ch_master_usd": ["--gdp", "--debt", "--interest", "--na:us,ch", "--master:usd", "-l", "-s:1980"],
    "ch_fx": ["--na:ca,us,gb,de,br,ch", "--fx", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1965"],
    "ch_fx_real": ["--na:ca,us,ch", "--fx:real", "-l", "-s:1971"],
    "all22": ["--gdp", "--debt", "--interest", "--yield", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch", "--com:10y", "-l", "-s:2010"],
    "cmp_ch": ["--na:ca,us,de,ch", "--com:10y", "-l", "-s:1986"],
    "cmp_i10_ch": ["--na:ca,us,cn,ch", "--com:i10", "-l", "-s:1988"],
    "cmp_debt_r_ch": ["--na:ca,us,de,ch", "--com:debt", "--compare-relative", "-l", "-s:1990"],
    "cmp_interest_ch": ["--na:ca,us,de,ch", "--com:interest", "--compare-relative", "-l", "-s:1995"],
    "cmp_mort_ch": ["--na:ca,us,gb,ch", "--com:mortgage", "-l", "-s:2005"],
    "cmp_policy_ch": ["--na:ca,us,de,ch", "--com:policy", "-l", "-s:1998"],
    "cmp_10y2y_ch": ["--na:ca,us,ch", "--com:10y-2y", "-l", "-s:1988"],
    "cmp_inf_ch": ["--na:ca,us,de,ch", "--com:inf", "-l", "-s:1970"],
    "cmp_current_ch": ["--na:ca,us,de,ch", "--com:current", "--compare-relative", "-l", "-s:1983"],
    "cmp_fx_base_ch": ["--na:ca,us,gb", "--com:fx", "--base:ch", "-l", "-s:1971"],
    "cmp_rfx_ch": ["--na:ca,us,gb,ch", "--com:rfx", "-l", "-s:1971"],
    # Batch 14.3: Sweden, beside the euro area on its code (euro_data), its yields and rates the Riksbank's (se_data), the last of the
    # nations: the factory settings; everything from 1980; its rates; its bonds, and its bills with the 1-month's 99 % of 1992; the four
    # weeks without a yield in 1990; less its target and less later inflation; its spreads; the policy rate's three parts whole, 500 % in
    # them, and a join of them at a time; SWESTR's year ends; its three mortgage rates; GDP where the IMF's years give way to
    # Eurostat's quarters; its two levels, as shares and one alone; its amounts under each measure; its limits, kronor by their mark; its
    # prices; the balance of payments; the krona as a master currency, against the others, at constant prices and compared;
    # compared, its mortgage rate beside Norway's; all twenty-three nations.
    "se_default": ["--na:se", "-s:2025"],
    "se1980_l": ["--gdp", "--debt", "--interest", "--yield", "--na:se", "-s:1980", "-l"],
    "se_rates": ["--na:se", "--gdp", "--debt", "--interest", "--yields:3m,2,5,10", "--policy:target,market", "--inf", "--mo", "-l", "-s:2007"],
    "se_bonds": ["--na:se", "--y:2,5,7,10", "-l", "-s:1984"],
    "se_bills": ["--na:se", "--y:1m,3m,6m", "-l", "-s:1983"],
    "se_y1990": ["--na:se", "--y:3m,2,5,10", "-l", "-s:1989-06", "--e:1990-12"],
    "se_target": ["--na:se", "--y:5,7,10,t5,t7,t10", "-l", "-s:1990"],
    "se_less": ["--na:se", "--y:5,10,i5,i7,i10", "-l", "-s:1987"],
    "se_spreads": ["--na:se", "--y:2,10", "--sp:10-2,10-3m", "-l", "-s:1993"],
    "se_policy1907": ["--na:se", "--policy", "-l", "-s:1907"],
    "se_policy1987": ["--na:se", "--policy", "-l", "-s:1986", "--e:1988"],
    "se_policy1992": ["--na:se", "--policy", "--y:1m,3m,10", "-l", "-s:1992-06", "--e:1993-06"],
    "se_policy2021": ["--na:se", "--policy:target,market", "--y:3m", "-l", "-s:2021"],
    "se_mort": ["--na:se", "--mo:var,1-5,5-10", "-l", "-s:2004"],
    "se_gdp_join": ["--na:se", "--gdp", "--pay", "-l", "-s:1980", "--e:1999"],
    "se_r1980": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:se", "-r", "-s:1980"],
    "se_p1990_daily": ["--gdp", "--debt", "--na:se", "-p", "--daily", "-l", "-s:1990"],
    "se_lv": ["--gdp", "--debt", "--interest", "--na:se", "--d:fm", "-l", "-s:1995"],
    "se_lv_r": ["--no-label", "--debt", "--interest", "--na:se", "--d:fm", "-r", "-s:1995"],
    "se_lv_f": ["--na:se", "--d:f", "-i", "--no-daily", "-l", "-s:2015"],
    "se_reg": ["--no-label", "--gdp", "--debt", "--interest", "--na:se", "--reg", "-s:1980"],
    "se_ttm": ["--gdp", "--debt", "--interest", "--na:se", "--ttm", "-l", "-s:1995"],
    "se_nat": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--policy", "--na:se", "--swe:max:16", "--swe:min:-1", "--swe:top:SKr8t", "-s:1980"],
    "se_inf_cpi1955": ["--na:se", "--inf", "--cpi", "-l", "-s:1955"],
    "se_pop": ["--na:se", "--pop", "-l", "--reg", "-s:1990"],
    "se_constant": ["--gdp", "--debt", "--interest", "--na:se", "--constant", "-l", "-s:1980"],
    "se_pay1992": ["--na:se", "--pay", "-l", "-s:1992"],
    "se_pay_trade_r": ["--na:se", "--pay:trade", "-r", "-l", "-s:1992"],
    "se_master": ["--no-label", "--gdp", "--debt", "--na:us,se", "--master:sek", "-s:1980"],
    "se_master_usd": ["--gdp", "--debt", "--interest", "--na:us,se", "--master:usd", "-l", "-s:1980"],
    "se_fx": ["--na:ca,us,gb,de,dk,no,se", "--fx", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1965"],
    "se_fx_real": ["--na:ca,us,se", "--fx:real", "-l", "-s:1971"],
    "all23": ["--gdp", "--debt", "--interest", "--yield", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se", "--com:10y", "-l", "-s:2010"],
    "cmp_se": ["--na:de,dk,no,fi,ch,se", "--com:10y", "-l", "-s:1987"],
    "cmp_t10_se": ["--na:ca,us,gb,no,se", "--com:t10", "-l", "-s:1994"],
    "cmp_i10_se": ["--na:ca,us,no,se", "--com:i10", "-l", "-s:1987"],
    "cmp_debt_r_se": ["--na:ca,us,de,ch,se", "--com:debt", "--compare-relative", "-l", "-s:1995"],
    "cmp_interest_se": ["--na:ca,us,de,se", "--com:interest", "--compare-relative", "-l", "-s:1995"],
    "cmp_mort_se": ["--na:ca,us,gb,no,se", "--com:mortgage", "-l", "-s:2005"],
    "cmp_policy_se": ["--na:ca,us,gb,no,se", "--com:policy", "-l", "-s:1994-06"],
    "cmp_10y2y_se": ["--na:ca,us,se", "--com:10y-2y", "-l", "-s:1987"],
    "cmp_inf_se": ["--na:ca,us,de,se", "--com:inf", "-l", "-s:1970"],
    "cmp_current_se": ["--na:ca,us,de,se", "--com:current", "--compare-relative", "-l", "-s:1992"],
    "cmp_fx_base_se": ["--na:ca,us,gb,no", "--com:fx", "--base:se", "-l", "-s:1971"],
    "cmp_rfx_se": ["--na:ca,us,gb,se", "--com:rfx", "-l", "-s:1971"],
    # Batch 14.3: New Zealand, on readers of its own (nz_data), the last of the nations: the factory settings; everything from 1980; its
    # rates; its two yields whole, and the bill's missing months; less its target's three steps and less later inflation; its spread;
    # its policy rate whole, 265 % in it, the week it stood there and the join of its two parts; the money market rate; GDP where the
    # IMF's years give way to its quarters; its two levels, as shares and one alone; its amounts under each measure; its limits, its
    # dollars by their mark; its prices by the quarter; the balance of payments; its dollar as a master currency, against the others, at
    # constant prices and compared; compared, left out of the mortgage rates; all twenty-four nations.
    "nz_default": ["--na:nz", "-s:2025"],
    "nz1980_l": ["--gdp", "--debt", "--interest", "--yield", "--na:nz", "-s:1980", "-l"],
    "nz_rates": ["--na:nz", "--gdp", "--debt", "--interest", "--yields:3m,10", "--policy:target,market", "--inf", "-l", "-s:1999-04"],
    "nz_y1970": ["--na:nz", "--y:3m,10", "-l", "-s:1970"],
    "nz_y1985": ["--na:nz", "--y:3m,10", "--sp", "-l", "-s:1984", "--e:1988"],
    "nz_less": ["--na:nz", "--y:10,t10,i10", "-l", "-s:1970"],
    "nz_spreads": ["--na:nz", "--y:3m,10", "--sp", "-l", "-s:1978"],
    "nz_policy1985": ["--na:nz", "--policy:target,market", "-l", "-s:1985"],
    "nz_policy_week": ["--na:nz", "--policy", "--y:3m,10", "-l", "-s:1985", "--e:1985-06"],
    "nz_policy1999": ["--na:nz", "--policy:target,market", "-l", "-s:1998-06", "--e:2001"],
    "nz_gdp_join": ["--na:nz", "--gdp", "-l", "-s:1980", "--e:1995"],
    "nz_r1980": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:nz", "-r", "-s:1980"],
    "nz_p1990_daily": ["--gdp", "--debt", "--na:nz", "-p", "--daily", "-l", "-s:1990"],
    "nz_lv": ["--gdp", "--debt", "--interest", "--na:nz", "--d:fm", "-l", "-s:1972"],
    "nz_lv_r": ["--no-label", "--debt", "--interest", "--na:nz", "--d:fm", "-r", "-s:2000"],
    "nz_lv_f": ["--na:nz", "--d:f", "-i", "--no-daily", "-l", "-s:2010"],
    "nz_reg": ["--no-label", "--gdp", "--debt", "--interest", "--na:nz", "--reg", "-s:1980"],
    "nz_ttm": ["--gdp", "--debt", "--interest", "--na:nz", "--ttm", "-l", "-s:1990"],
    "nz_nat": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--policy", "--na:nz", "--nz:max:30", "--nz:top:NZ$500b", "-s:1980"],
    "nz_inf_cpi1925": ["--na:nz", "--inf", "--cpi", "-l", "-s:1925"],
    "nz_pop": ["--na:nz", "--pop", "-l", "--reg", "-s:1960"],
    "nz_constant": ["--gdp", "--debt", "--interest", "--na:nz", "--constant", "-l", "-s:1980"],
    "nz_pay2000": ["--na:nz", "--pay", "-l", "-s:2000"],
    "nz_pay_trade_r": ["--na:nz", "--pay:trade", "-r", "-l", "-s:2000"],
    "nz_master": ["--no-label", "--gdp", "--debt", "--na:us,nz", "--master:nzd", "-s:1980"],
    "nz_master_usd": ["--gdp", "--debt", "--interest", "--na:us,nz", "--master:usd", "-l", "-s:1980"],
    "nz_fx": ["--na:ca,us,gb,jp,au,nz", "--fx", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1965"],
    "nz_fx_real": ["--na:ca,us,au,nz", "--fx:real", "-l", "-s:1971"],
    "all24": ["--gdp", "--debt", "--interest", "--yield", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se,nz", "--com:10y", "-l", "-s:2010"],
    "cmp_nz": ["--na:ca,us,jp,au,nz", "--com:10y", "-l", "-s:1970"],
    "cmp_t10_nz": ["--na:ca,us,au,nz", "--com:t10", "-l", "-s:1990"],
    "cmp_i10_nz": ["--na:ca,us,au,nz", "--com:i10", "-l", "-s:1970"],
    "cmp_debt_r_nz": ["--na:ca,us,au,nz", "--com:debt", "--compare-relative", "-l", "-s:1989"],
    "cmp_interest_nz": ["--na:ca,us,au,nz", "--com:interest", "--compare-relative", "-l", "-s:2001"],
    "cmp_mort_nz": ["--na:ca,us,nz", "--com:mortgage", "-l", "-s:2004"],
    "cmp_policy_nz": ["--na:ca,us,au,nz", "--com:policy", "-l", "-s:1999-04"],
    "cmp_10y3m_nz": ["--na:ca,us,za,nz", "--com:10y-3m", "-l", "-s:1982"],
    "cmp_inf_nz": ["--na:ca,us,au,nz", "--com:inf", "-l", "-s:1926"],
    "cmp_current_nz": ["--na:ca,us,au,nz", "--com:current", "--compare-relative", "-l", "-s:2000"],
    "cmp_fx_base_nz": ["--na:ca,us,gb,au", "--com:fx", "--base:nz", "-l", "-s:1971"],
    "cmp_rfx_nz": ["--na:ca,us,au,nz", "--com:rfx", "-l", "-s:1971"],
    # Batch 14.3: Iceland, on readers of its own (is_data), the last of the nations: the factory settings, its real 10-year in the
    # 10-year's place; everything from 1980; its rates; its two yields whole, the misprinted months of 1995 and the missing ones of 2022;
    # its 5-year less its target and less later inflation; the one yield less the other, typed; a 10-year asked for that it lacks; its
    # policy rate whole, and through 2008; the overnight rate's peaks; the join of its debts, the step of 1999 in it; its two levels, as
    # shares and one alone; its amounts under each measure; its limits, its krónur by their mark; its prices from 1939; the balance of
    # payments; the króna as a master currency, against the others, at constant prices and compared; compared, left out of the 10-year
    # yields and the mortgage rates; all twenty-five nations.
    "is_default": ["--na:is", "-s:2025"],
    "is1980_l": ["--gdp", "--debt", "--interest", "--yield", "--na:is", "-s:1980", "-l"],
    "is_rates": ["--na:is", "--gdp", "--debt", "--interest", "--yields:5,r10", "--policy:target,market", "--inf", "-l", "-s:2003"],
    "is_y1992": ["--na:is", "--y:5,r10", "-l", "-s:1992"],
    "is_y1995": ["--na:is", "--y:5,r10", "-l", "-s:1994", "--e:1997"],
    "is_y2020": ["--na:is", "--y:5,r10", "-l", "-s:2020"],
    "is_less": ["--na:is", "--y:5,t5,i5", "-l", "-s:1993"],
    "is_spread": ["--na:is", "--y:5,r10", "--sp:5-r10", "-l", "-s:1993"],
    "is_y10": ["--na:is", "--y:5,10", "-l", "-s:2000"],
    "is_policy1998": ["--na:is", "--policy:target,market", "-l", "-s:1998"],
    "is_policy2008": ["--na:is", "--policy", "--y:5,r10", "-l", "-s:2007", "--e:2011"],
    "is_debt_join": ["--na:is", "--debt", "--gdp", "-l", "-s:1980", "--e:2003"],
    "is_r1982": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:is", "-r", "-s:1982"],
    "is_p1990_daily": ["--gdp", "--debt", "--na:is", "-p", "--daily", "-l", "-s:1990"],
    "is_lv": ["--gdp", "--debt", "--interest", "--na:is", "--d:fm", "-l", "-s:1998"],
    "is_lv_r": ["--no-label", "--debt", "--interest", "--na:is", "--d:fm", "-r", "-s:2000"],
    "is_lv_f": ["--na:is", "--d:f", "-i", "--no-daily", "-l", "-s:2010"],
    "is_reg": ["--no-label", "--gdp", "--debt", "--interest", "--na:is", "--reg", "-s:1982"],
    "is_ttm": ["--gdp", "--debt", "--interest", "--na:is", "--ttm", "-l", "-s:1995"],
    "is_nat": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--policy:target,market", "--na:is", "--is:max:20", "--is:top:IKr6t", "-s:1998"],
    "is_inf_cpi1939": ["--na:is", "--inf", "--cpi", "-l", "-s:1939"],
    "is_pop": ["--na:is", "--pop", "-l", "--reg", "-s:1960"],
    "is_constant": ["--gdp", "--debt", "--interest", "--na:is", "--constant", "-l", "-s:1980"],
    "is_pay1995": ["--na:is", "--pay", "-l", "-s:1995"],
    "is_pay_trade_r": ["--na:is", "--pay:trade", "-r", "-l", "-s:1995"],
    "is_master": ["--no-label", "--gdp", "--debt", "--na:us,is", "--master:isk", "-s:1980"],
    "is_master_usd": ["--gdp", "--debt", "--interest", "--na:us,is", "--master:usd", "-l", "-s:1980"],
    "is_fx": ["--na:ca,us,gb,no,se,is", "--fx", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1965"],
    "is_fx_real": ["--na:us,no,se,is", "--fx:real", "-l", "-s:1971"],
    "all25": ["--gdp", "--debt", "--interest", "--yield", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se,nz,is", "--com:10y", "-l", "-s:2010"],
    "cmp_is": ["--na:ca,us,no,is", "--com:10y", "-l", "-s:1992"],
    "cmp_r10_is": ["--na:us,gb,de,mx,br,is", "--com:r10", "-l", "-s:1992"],
    "cmp_t5_is": ["--na:ca,us,se,is", "--com:t5", "-l", "-s:2001"],
    "cmp_debt_r_is": ["--na:us,no,dk,is", "--com:debt", "--compare-relative", "-l", "-s:1982"],
    "cmp_interest_is": ["--na:us,no,se,is", "--com:interest", "--compare-relative", "-l", "-s:1998"],
    "cmp_mort_is": ["--na:ca,us,is", "--com:mortgage", "-l", "-s:2004"],
    "cmp_policy_is": ["--na:us,no,se,is", "--com:policy", "-l", "-s:1998"],
    "cmp_inf_is": ["--na:us,no,se,is", "--com:inf", "-l", "-s:1940"],
    "cmp_current_is": ["--na:us,no,se,is", "--com:current", "--compare-relative", "-l", "-s:1995"],
    "cmp_fx_base_is": ["--na:us,gb,no,se", "--com:fx", "--base:is", "-l", "-s:1971"],
    "cmp_rfx_is": ["--na:us,no,se,is", "--com:rfx", "-l", "-s:1971"],
    # Batch 14.3: the European Union, its 27 members as one, on the euro nations' code, the last of the nations: the factory settings, which
    # draw no mortgage rate and say nothing of it; everything from 1995; its rates, the euro area's policy rate and overnight rate among
    # them, the two alone from before the euro, and the overnight rate alone; its yield whole, less later inflation, its years to come at
    # the euro area's target, and less that target; the joins of its debt and its interest; its three levels, as shares with the state and local ones
    # together, and the state's alone; its amounts under each measure; its limits; its prices from 1999-12; its people; the balance of
    # payments with the world outside it; in dollars; compared beside its members and as their base, its debt, GDP, inflation, density and
    # current account; the shares of a total with its members ticked, itself left off, and without; the policy rates and the yields less
    # the target, its own named as the euro area's, as a base too; the euro once; all twenty-six nations.
    "eu_default": ["--na:eu", "-s:2025"],
    "eu1995_l": ["--gdp", "--debt", "--interest", "--yield", "--na:eu", "-s:1995", "-l"],
    "eu_rates": ["--na:eu", "--gdp", "--debt", "--interest", "--yield", "--policy:target,market", "--inf", "-l", "-s:2003"],
    "eu_policy1998": ["--na:eu", "--po:target,market", "-l", "-s:1998"],
    "eu_market1999": ["--na:eu", "--po:market", "-l", "-s:1999"],
    "eu_y2001": ["--na:eu", "--y:10,i10", "-l", "-s:2001"],
    "eu_t10": ["--na:eu", "--y:10,t10", "-l", "-s:2001"],
    "eu_joins": ["--na:eu", "--debt", "--interest", "-l", "-s:1995", "--e:2005"],
    "eu_r1995": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:eu", "-r", "-s:1995"],
    "eu_p1995_daily": ["--gdp", "--debt", "--na:eu", "-p", "--daily", "-l", "-s:1995"],
    "eu_lv": ["--gdp", "--debt", "--interest", "--na:eu", "--d:fpm", "-l", "-s:1995"],
    "eu_lv_fn_r": ["--no-label", "--debt", "--interest", "--na:eu", "--d:fn", "-r", "-s:2000"],
    "eu_lv_p": ["--na:eu", "--d:p", "-i", "--no-daily", "-l", "-s:2005"],
    "eu_reg": ["--no-label", "--gdp", "--debt", "--interest", "--na:eu", "--reg", "-s:1995"],
    "eu_ttm": ["--gdp", "--debt", "--interest", "--na:eu", "--ttm", "-l", "-s:1995"],
    "eu_nat": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:eu", "--eu:max:8", "--eu:top:30t", "-s:1995"],
    "eu_inf_cpi1999": ["--na:eu", "--inf", "--cpi", "-l", "-s:1999"],
    "eu_pop": ["--na:eu", "--pop", "-l", "--reg", "-s:1995"],
    "eu_constant": ["--gdp", "--debt", "--interest", "--na:eu", "--constant", "-l", "-s:1995"],
    "eu_pay1999": ["--na:eu", "--pay", "-l", "-s:1999"],
    "eu_pay_trade_r": ["--na:eu", "--pay:trade", "-r", "-l", "-s:1999"],
    "eu_master_usd": ["--gdp", "--debt", "--interest", "--na:us,eu", "--master:usd", "-l", "-s:1995"],
    "all26": ["--gdp", "--debt", "--interest", "--yield", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se,nz,is,eu", "--com:10y", "-l", "-s:2010"],
    "cmp_eu": ["--na:us,de,it,eu", "--com:10y", "-l", "-s:2001"],
    "cmp_i10_eu": ["--na:us,de,ch,eu", "--com:i10", "-l", "-s:2001"],
    "cmp_debt_r_eu": ["--na:us,gb,jp,eu", "--com:debt", "--compare-relative", "-l", "-s:1995"],
    "cmp_gdp_eu": ["--na:us,cn,in,eu", "--com:gdp", "-l", "-s:1995"],
    "cmp_base_eu": ["--na:de,fr,it,se", "--com:10y", "--base:eu", "-l", "-s:2001"],
    "cmp_total_eu": ["--na:us,cn,eu", "--com:gdp", "--base-total", "-l", "-s:1996"],
    "cmp_total_members_eu": ["--na:us,de,fr,eu", "--com:gdp", "--base-total", "-l", "-s:1996"],
    "cmp_policy_eu": ["--na:us,de,eu", "--com:policy", "-l", "-s:2001"],
    "cmp_policy_base_eu": ["--na:us,de,se", "--com:policy", "--base:eu", "-l", "-s:2001"],
    "cmp_t10_eu": ["--na:de,eu", "--com:t10", "-l", "-s:2001"],
    "cmp_inf_eu": ["--na:ca,us,gb,eu", "--com:inf", "-l", "-s:2000"],
    "cmp_density_eu": ["--na:us,cn,in,eu", "--com:density", "-l", "-s:1995"],
    "cmp_current_eu": ["--na:us,cn,jp,eu", "--com:current", "-l", "-s:1999"],
    "cmp_fx_eu": ["--na:us,de,gb,eu", "--com:fx", "-l", "-s:1995"],
    # Batch 14.3: Poland, Czechia, Hungary and Romania, beside the euro area on its code (euro_data), their own offices' rates and yields the
    # daily job's (ce_data), before the European Union among the nations. Of each: the factory settings; everything from its first amounts; its rates
    # beside its amounts; its yields whole; less its target and less later inflation, Hungary's years from 2028 at its next one; its policy and
    # overnight rates whole, 71.5 % and 114 % in them; its mortgage rates; its amounts as shares and per person; its two levels, and as
    # shares; its limits by their marks; its prices from before Eurostat's; at constant prices; its balance of payments. Then the joins: the Lombard
    # rate's and the reference rate's, POLONIA's first day, Czechia's crisis of 1997, Hungary's month ends and its days, its debt by the BIS's quarters
    # and Eurostat's, Romania's months of its 10-year and its days, its local interest of nothing left out; their spreads; the four at a time, against
    # the dollar from 1957 too, adjusted for inflation, and in one another's money; compared with each other and with their neighbours, as a base,
    # their shares of a total beside the Union's, itself left off; all thirty nations.
    "pl_default": ["--na:pl", "-s:2025"],
    "pl1980_l": ["--gdp", "--debt", "--interest", "--yield", "--na:pl", "-s:1980", "-l"],
    "pl_rates": ["--na:pl", "--gdp", "--debt", "--interest", "--yields:10", "--policy:target,market", "--inf", "--mo", "-l", "-s:2005"],
    "pl_y2001": ["--na:pl", "--y:10", "-l", "-s:2001"],
    "pl_less": ["--na:pl", "--y:10,t10,i10", "-l", "-s:2001"],
    "pl_policy1993": ["--na:pl", "--policy:target,market", "-l", "-s:1993"],
    "pl_mort": ["--na:pl", "--mo:var,1-5", "-l", "-s:2004"],
    "pl_r": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:pl", "-r", "-s:1980"],
    "pl_p_daily": ["--gdp", "--debt", "--na:pl", "-p", "--daily", "-l", "-s:1995"],
    "pl_lv": ["--gdp", "--debt", "--interest", "--na:pl", "--d:fm", "-l", "-s:1995"],
    "pl_lv_r": ["--no-label", "--debt", "--interest", "--na:pl", "--d:fm", "-r", "-s:1995"],
    "pl_nat": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--policy", "--na:pl", "--pl:max:20", "--pl:top:zł5t", "-s:1980"],
    "pl_inf_cpi1989": ["--na:pl", "--inf", "--cpi", "-l", "-s:1989"],
    "pl_constant": ["--gdp", "--debt", "--interest", "--na:pl", "--constant", "-l", "-s:1980"],
    "pl_pay2004": ["--na:pl", "--pay", "-l", "-s:2004"],
    "pl_pay_trade_r": ["--na:pl", "--pay:trade", "-r", "-l", "-s:2004"],
    "cz_default": ["--na:cz", "-s:2025"],
    "cz1995_l": ["--gdp", "--debt", "--interest", "--yield", "--na:cz", "-s:1995", "-l"],
    "cz_rates": ["--na:cz", "--gdp", "--debt", "--interest", "--yields:10", "--policy:target,market", "--inf", "--mo", "-l", "-s:2006"],
    "cz_y2000": ["--na:cz", "--y:10", "-l", "-s:2000"],
    "cz_less": ["--na:cz", "--y:10,t10,i10", "-l", "-s:2000"],
    "cz_policy1993": ["--na:cz", "--policy:target,market", "-l", "-s:1993"],
    "cz_mort": ["--na:cz", "--mo:var,1-5,5-10,over10", "-l", "-s:2004"],
    "cz_r": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:cz", "-r", "-s:1995"],
    "cz_p_daily": ["--gdp", "--debt", "--na:cz", "-p", "--daily", "-l", "-s:1995"],
    "cz_lv": ["--gdp", "--debt", "--interest", "--na:cz", "--d:fm", "-l", "-s:1995"],
    "cz_lv_r": ["--no-label", "--debt", "--interest", "--na:cz", "--d:fm", "-r", "-s:1995"],
    "cz_nat": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--policy", "--na:cz", "--cz:max:20", "--cz:top:Kč12t", "-s:1995"],
    "cz_inf_cpi1990": ["--na:cz", "--inf", "--cpi", "-l", "-s:1990"],
    "cz_constant": ["--gdp", "--debt", "--interest", "--na:cz", "--constant", "-l", "-s:1995"],
    "cz_pay1993": ["--na:cz", "--pay", "-l", "-s:1993"],
    "cz_pay_trade_r": ["--na:cz", "--pay:trade", "-r", "-l", "-s:1993"],
    "hu_default": ["--na:hu", "-s:2025"],
    "hu1969_l": ["--gdp", "--debt", "--interest", "--yield", "--na:hu", "-s:1969", "-l"],
    "hu_rates": ["--na:hu", "--gdp", "--debt", "--interest", "--yields:3m,1,5,10,20", "--policy:target,market", "--inf", "--mo", "-l", "-s:2007"],
    "hu_y1997": ["--na:hu", "--y:3m,6m,1,3,5,10,20", "-l", "-s:1997"],
    "hu_less": ["--na:hu", "--y:5,10,20,t5,t10,t20,i5,i10,i20", "-l", "-s:2001"],
    "hu_policy1987": ["--na:hu", "--policy:target,market", "-l", "-s:1987"],
    "hu_mort": ["--na:hu", "--mo:var,1-5,5-10,over10", "-l", "-s:2004"],
    "hu_r": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:hu", "-r", "-s:1969"],
    "hu_p_daily": ["--gdp", "--debt", "--na:hu", "-p", "--daily", "-l", "-s:1995"],
    "hu_lv": ["--gdp", "--debt", "--interest", "--na:hu", "--d:fm", "-l", "-s:1995"],
    "hu_lv_r": ["--no-label", "--debt", "--interest", "--na:hu", "--d:fm", "-r", "-s:1995"],
    "hu_nat": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--policy", "--na:hu", "--hu:max:20", "--hu:top:Ft120t", "-s:1969"],
    "hu_inf_cpi1980": ["--na:hu", "--inf", "--cpi", "-l", "-s:1980"],
    "hu_constant": ["--gdp", "--debt", "--interest", "--na:hu", "--constant", "-l", "-s:1969"],
    "hu_pay1995": ["--na:hu", "--pay", "-l", "-s:1995"],
    "hu_pay_trade_r": ["--na:hu", "--pay:trade", "-r", "-l", "-s:1995"],
    "ro_default": ["--na:ro", "-s:2025"],
    "ro1980_l": ["--gdp", "--debt", "--interest", "--yield", "--na:ro", "-s:1980", "-l"],
    "ro_rates": ["--na:ro", "--gdp", "--debt", "--interest", "--yields:6m,3,10", "--policy:target,market", "--inf", "--mo", "-l", "-s:2007"],
    "ro_y2005": ["--na:ro", "--y:6m,1,3,5,10", "-l", "-s:2005"],
    "ro_less": ["--na:ro", "--y:5,10,t5,t10,i5,i10", "-l", "-s:2005"],
    "ro_policy1999": ["--na:ro", "--policy:target,market", "-l", "-s:1999"],
    "ro_mort": ["--na:ro", "--mo:var,1-5", "-l", "-s:2004"],
    "ro_r": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--na:ro", "-r", "-s:1980"],
    "ro_p_daily": ["--gdp", "--debt", "--na:ro", "-p", "--daily", "-l", "-s:1995"],
    "ro_lv": ["--gdp", "--debt", "--interest", "--na:ro", "--d:fm", "-l", "-s:1995"],
    "ro_lv_r": ["--no-label", "--debt", "--interest", "--na:ro", "--d:fm", "-r", "-s:1995"],
    "ro_nat": ["--no-label", "--gdp", "--debt", "--interest", "--yield", "--policy", "--na:ro", "--ro:max:20", "--ro:top:lei3t", "-s:1980"],
    "ro_inf_cpi1990": ["--na:ro", "--inf", "--cpi", "-l", "-s:1990"],
    "ro_constant": ["--gdp", "--debt", "--interest", "--na:ro", "--constant", "-l", "-s:1980"],
    "ro_pay1999": ["--na:ro", "--pay", "-l", "-s:1999"],
    "ro_pay_trade_r": ["--na:ro", "--pay:trade", "-r", "-l", "-s:1999"],
    "pl_policy1998": ["--na:pl", "--policy:target,market", "-l", "-s:1997", "--e:1999"],
    "pl_market2005": ["--na:pl", "--policy:market", "-l", "-s:2004", "--e:2006"],
    "pl_reg": ["--no-label", "--gdp", "--debt", "--interest", "--na:pl", "--reg", "-s:1980"],
    "pl_pop": ["--na:pl", "--pop", "-l", "--reg", "-s:1995"],
    "cz_policy1997": ["--na:cz", "--policy:target,market", "-l", "-s:1996", "--e:1999"],
    "cz_ttm": ["--gdp", "--debt", "--interest", "--na:cz", "--ttm", "-l", "-s:1995"],
    "hu_months": ["--na:hu", "--y:3m,1,5,10", "-l", "-s:1997", "--e:2003"],
    "hu_spreads": ["--na:hu", "--y:3m,3,10", "--sp:10-3m,10-3", "-l", "-s:1997"],
    "hu_debt_join": ["--na:hu", "--debt", "--interest", "-l", "-s:1990", "--e:2000"],
    "hu_lv_f": ["--na:hu", "--d:f", "-i", "--no-daily", "-l", "-s:2015"],
    "ro_join": ["--na:ro", "--y:1,10", "-l", "-s:2010", "--e:2012"],
    "ro_spreads": ["--na:ro", "--y:3,10", "--sp:10-3,10-6m", "-l", "-s:2010"],
    "ro_interest1995": ["--na:ro", "--d:fm", "--interest", "--no-debt", "-l", "-s:1995", "--e:2003"],
    "four_default": ["--na:pl,cz,hu,ro", "-s:2020"],
    "four_fx": ["--na:us,gb,de,pl,cz,hu,ro", "--fx", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1990"],
    "four_fx_1957": ["--na:us,pl,ro", "--fx", "--no-gdp", "--no-debt", "--no-interest", "-l", "-s:1955"],
    "four_fx_real": ["--na:us,de,pl,cz,hu,ro", "--fx:real", "-l", "-s:1995"],
    "four_master_pln": ["--no-label", "--gdp", "--debt", "--na:us,pl,cz", "--master:pln", "-s:1995"],
    "four_master_huf": ["--no-label", "--gdp", "--debt", "--na:us,hu", "--master:huf", "-s:1980"],
    "four_master_usd": ["--gdp", "--debt", "--interest", "--na:us,pl,cz,hu,ro", "--master:usd", "-l", "-s:1980"],
    "all30": ["--gdp", "--debt", "--interest", "--yield", "--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se,nz,is,pl,cz,hu,ro,eu", "--com:10y", "-l", "-s:2010"],
    # Poland's, Czechia's and Hungary's debt at market value (as 54.55), Romania having none.
    "pl_face_market": ["--na:pl", "--gdp", "--debt", "--yields:10y", "--agg:gross,market", "-l", "-s:1995"],
    "cz_face_market": ["--na:cz", "--gdp", "--debt", "--yields:10y", "--agg:gross,market", "-l", "-s:1995"],
    "hu_face_market": ["--na:hu", "--gdp", "--debt", "--yields:10y", "--agg:gross,market", "-l", "-s:1968"],
    "four_face_market_r": ["--no-label", "--na:pl,cz,hu,ro", "--debt", "--agg:gross,market", "-r", "-s:1995"],
    "cmp_market_four": ["--na:de,se,pl,cz,hu,ro", "--com:market", "-l", "-s:1995"],
    "cmp_gap_four": ["--na:de,se,pl,cz,hu,ro", "--com:gap", "-l", "-s:1995"],
    "cmp_four": ["--na:de,eu,pl,cz,hu,ro", "--com:10y", "-l", "-s:1999"],
    "cmp_t10_four": ["--na:de,se,pl,cz,hu,ro", "--com:t10", "-l", "-s:2001"],
    "cmp_i10_four": ["--na:de,se,pl,cz,hu,ro", "--com:i10", "-l", "-s:1999"],
    "cmp_policy_four": ["--na:de,se,pl,cz,hu,ro", "--com:policy", "-l", "-s:1993"],
    "cmp_mort_four": ["--na:de,se,pl,cz,hu,ro", "--com:mortgage", "-l", "-s:2005"],
    "cmp_10y3m_four": ["--na:ca,us,hu", "--com:10y-3m", "-l", "-s:1997"],
    "cmp_inf_four": ["--na:us,de,pl,cz,hu,ro", "--com:inf", "-l", "-s:1995"],
    "cmp_debt_r_four": ["--na:de,eu,pl,cz,hu,ro", "--com:debt", "--compare-relative", "-l", "-s:1995"],
    "cmp_interest_four": ["--na:de,pl,cz,hu,ro", "--com:interest", "--compare-relative", "-l", "-s:1995"],
    "cmp_gdp_p_four": ["--na:de,se,pl,cz,hu,ro", "--com:gdp", "--compare-per-capita", "-l", "-s:1995"],
    "cmp_current_four": ["--na:de,pl,cz,hu,ro", "--com:current", "--compare-relative", "-l", "-s:1995"],
    "cmp_density_four": ["--na:de,se,pl,cz,hu,ro", "--com:density", "-l", "-s:1995"],
    "cmp_base_four": ["--na:de,cz,hu,ro", "--com:10y", "--base:pol", "-l", "-s:2001"],
    "cmp_total_four": ["--na:us,eu,pl,cz,hu,ro", "--com:gdp", "--base-total", "-l", "-s:1996"],
    "cmp_fx_base_four": ["--na:us,de,cz,hu,ro", "--com:fx", "--base:pl", "-l", "-s:1995"],
    "cmp_rfx_four": ["--na:us,de,pl,cz,hu,ro", "--com:rfx", "-l", "-s:1995"],
    # 56.9 (14.13): a month's average whole at an End in mid-month; gold by law and silver by the year in a window with no change of the first; months' averages over their
    # own months' prices, in pesos and for the zloty and the krona; the mark's parity and the Canadian dollar's years, held at both ends.
    "metals_mid_month": ["--na:ca,us", "--comm:gold,copper", "--treat", "-l", "-s:2010", "--e:2013-04-15"],
    "metals_by_law": ["--na:us", "--comm:gold,silver", "--treat", "-l", "-s:1936", "--e:1958-06-15"],
    "copper_real_mx": ["--na:us,mx", "--comm:copper", "--fx:real", "-l", "-s:1987-12", "--e:1995-12-31"],
    "cmp_rfx_1989": ["--na:us,pl,is", "--com:rfx", "-l", "-s:1989", "--e:2000-12-31"],
    "cmp_fx_parities": ["--na:ca,us,de", "--com:fx", "-l", "-s:1950-02", "--e:1960-06-30"],
    # 50.4 (14.13): the UK's ten nominal terms, those worked out from its curve, the bills' and the swaps'; spreads by the month while either term is, then by the day;
    # the swaps alone; two terms less later inflation; and a term and a spread of it compared.
    "uk_curve_terms": ["--na:gb", "--y:1m,3m,1,2,3,5,7,10,20,30", "-l", "-s:1974"],
    "uk_spreads_months": ["--na:gb", "--y:2,10", "--sp:10-2,10-3m,20-10,30-10", "-l", "-s:1978"],
    "uk_short_2012": ["--no-label", "--na:gb", "--y:1m,3m,2", "--sp:2-3m", "-s:2012"],
    "uk_less_later7": ["--na:gb", "--y:7,i7,i30", "-l", "-s:1979"],
    "cmp_2y_uk": ["--na:ca,us,gb,de", "--com:2y", "-l", "-s:1979"],
    "cmp_10y3m_uk": ["--na:ca,us,gb", "--com:10y-3m", "-l", "-s:1975"],
}


# How long a request that met its server's error is left alone, by every process of the cache: the program's own rule
# (``http.FAILURE_HELD_SECONDS``), which the cache below stands in place of. Without it (until 2026-12-28) each was tried
# twice at every drawing, two seconds apart, its host kept from the other jobs meanwhile: with the BIS answering 503, one
# window comparing its thirty nations' charts stood still for half an hour, and two of the page's drawings passed 420 s.
FAILED_FOR_SECONDS = 600


def _noted_failure(note: Path) -> requests.HTTPError | None:
    """The server's error ``note`` holds, if it is of the last ten minutes, to be raised again; None if the request may be made."""
    try:
        if time.time() - note.stat().st_mtime >= FAILED_FOR_SECONDS:
            return None
        status, url, said = json.loads(note.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    response = requests.Response()
    response.status_code, response.url = status, url
    return requests.HTTPError(said, response=response)


def _note_failure(note: Path, failure: Exception) -> None:
    """Note a server's error (5xx) for the other processes; not one a check has made up, whose response never came off a connection."""
    response = getattr(failure, "response", None)
    if isinstance(failure, requests.HTTPError) and response is not None and response.status_code >= 500 and isinstance(response.raw, urllib3.HTTPResponse):
        side_by_side.whole_file(note, json.dumps([response.status_code, response.url, str(failure)]).encode("utf-8"))


def install_disk_cache(http_module, cache_dir: Path) -> bool:
    """Replace the program's in-memory download cache with one pickle per request in ``cache_dir``.

    Returns False (and changes nothing) for a tree older than the cache, which
    then downloads live on every run. Several harnesses, or the parts of one
    (``side_by_side``), may share ``cache_dir`` at the same time: a request
    not in it is made by one of them, the others waiting for its answer; one
    that met a server's error is made again ten minutes later at the earliest.
    """
    if not hasattr(http_module, "_cached"):
        return False
    cache_dir.mkdir(parents=True, exist_ok=True)
    host_of = getattr(http_module, "host_of", lambda _key: "every host")  # a tree before batch 35.1 has none

    def disk_cached(key, download):
        path = cache_dir / (hashlib.sha1(repr(key).encode()).hexdigest() + ".pkl")
        note = path.with_suffix(".failed")
        if path.exists():
            return pickle.loads(path.read_bytes())
        if (failure := _noted_failure(note)) is not None:
            raise failure
        with side_by_side.host_asked_alone(cache_dir, host_of(key)):
            if path.exists():  # another part's, while this one waited
                return pickle.loads(path.read_bytes())
            if (failure := _noted_failure(note)) is not None:
                raise failure
            try:
                result = download()
            except Exception as failure:
                _note_failure(note, failure)
                raise
            side_by_side.whole_file(path, pickle.dumps(result))
            if key[0] == "fred":  # its API's 120 requests a minute, counted by each process alone (http.FRED_API_SPACING_SECONDS)
                time.sleep(getattr(http_module, "FRED_API_SPACING_SECONDS", 0.0))
        return result

    http_module._cached = disk_cached
    return True


def export_commit(revision: str) -> Path:
    """Export ``revision`` with ``git archive`` into ``out/tree_REV`` (reused if already there)."""
    sha = subprocess.run(
        ["git", "rev-parse", "--short", revision], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()
    target = ROOT / "out" / f"tree_{sha}"
    if not (target / "ratesplot").exists():
        archive = subprocess.run(["git", "archive", "--format=tar", sha], cwd=ROOT, capture_output=True, check=True).stdout
        target.mkdir(parents=True, exist_ok=True)
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(target, filter="data")
    return target


def cases_of(tree: Path) -> dict[str, list[str]]:
    """The cases of another tree's own copy of this tool; none if it has no copy."""
    path = tree / "tools" / "regress_charts.py"
    if not path.exists():
        return {}
    spec = importlib.util.spec_from_file_location("regress_charts_of_the_tree", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.CASES


def refusal(parse: Callable[[list[str]], object], line: list[str]) -> str | None:
    """Why ``parse``, a version's reader of its command line, refuses ``line``; None if it takes it.

    Exit 2 alone is a refusal (argparse's, for what it cannot read); any other end of the program is passed on.
    """
    said = io.StringIO()
    try:
        with contextlib.redirect_stderr(said):
            parse(line)
    except SystemExit as end:
        if end.code != 2:
            raise
        return said.getvalue().strip().rpartition("error: ")[2]
    return None


def earlier_line(parse: Callable[[list[str]], object], case: list[str], own: list[str] | None) -> tuple[list[str] | None, list[str]]:
    """The arguments an earlier version draws a case by, and what to say of them where they are not the case's.

    Where it refuses the case's, ``own``, the case in that version's set: a case that has gained something new is still
    compared in what it held before. None, nothing to draw, where its set has no such case: a new one.
    """
    refused = refusal(parse, [PINNED_END, *case])
    if refused is None:
        return case, []
    if own is None:
        return None, [f"Refused by the earlier version, whose set has no such case: {refused}"]
    return own, [f"Refused by the earlier version, drawn by its own set's line, {' '.join(own)}: {refused}"]


def sha256(path: Path) -> bytes:
    return hashlib.sha256(path.read_bytes()).digest()


def charts_in(folder: Path) -> list[Path]:
    """The charts of a case's folder in the order they were drawn (chart_10 after chart_9); none if it is not there."""
    return sorted(folder.glob("chart_*.png"), key=lambda path: int(path.stem.split("_")[1]))


def unlikeness(one: np.ndarray, other: np.ndarray) -> float:
    """How far two charts' pictures (``_small_picture``) are apart, 0 to 255; of two sizes, further than any."""
    return float(np.abs(one - other).mean()) if one.shape == other.shape else 256.0


def _small_picture(path: Path) -> np.ndarray:
    """A chart in greys at a quarter of its width and height: enough to tell which it is, and 27 of them small."""
    with Image.open(path) as picture:
        return np.asarray(picture.convert("L").reduce(4), dtype=np.int16)


def verdicts(earlier: list[Path], later: list[Path]) -> list[str]:
    """What became of each chart of a case, as ``chart_N.png:VERDICT``, in the later run's order, then the lost ones.

    First the charts that hold the same are paired: under the same file name, then under another. What is left on
    both sides are charts that changed: in their order where as many are left of each run, else the likest two
    first, so that the chart added or lost beside them is the one named so. ``tools/run_checks.py`` counts the verdicts.
    """
    contents = {path: sha256(path) for path in (*earlier, *later)}
    was: dict[Path, Path] = {}
    left = list(earlier)
    for same_name in (True, False):
        for path in later:
            if path not in was:
                same = [old for old in left if contents[old] == contents[path] and (old.name == path.name or not same_name)]
                if same:
                    was[path] = same[0]
                    left.remove(same[0])
    identical = set(was)
    unpaired = [path for path in later if path not in was]
    if len(left) == len(unpaired):
        pairs = list(zip(left, unpaired))
    elif left and unpaired:
        pictures = {path: _small_picture(path) for path in (*left, *unpaired)}
        pairs = sorted(((old, path) for old in left for path in unpaired), key=lambda pair: unlikeness(pictures[pair[0]], pictures[pair[1]]))
    else:
        pairs = []
    for old, path in pairs:
        if old in left and path not in was:
            was[path] = old
            left.remove(old)
    found = []
    for path in later:
        verdict = "IDENTICAL" if path in identical else "DIFFER" if path in was else "NEW"
        moved = f"(moved, was {was[path].name})" if path in was and was[path].name != path.name else ""
        found.append(f"{path.name}:{verdict}{moved}")
    return found + [f"{old.name}:LOST" for old in left]


def summed(found: list[str]) -> str:
    """The verdicts of ``verdicts`` counted, in a line: "8 IDENTICAL (2 moved), 1 NEW"."""
    counts = collections.Counter(re.findall(r"\.png:([A-Z]+)", " ".join(found)))
    moved = sum(":IDENTICAL(moved" in verdict for verdict in found)
    parts = [f"{counts[verdict]} {verdict}" + (f" ({moved} moved)" if verdict == "IDENTICAL" and moved else "")
             for verdict in ("IDENTICAL", "DIFFER", "LOST", "NEW") if counts[verdict]]
    return ", ".join(parts) or "no charts compared"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("outdir", type=Path, nargs="?", help="directory to write NAME/chart_N.png into")
    parser.add_argument("--compare", type=Path, help="directory of an earlier run to compare with")
    parser.add_argument("--as-earlier", action="store_true",
                        help="the charts drawn here are the earlier ones and --compare's the later (main's drawn after the branch's)")
    parser.add_argument("--drawn", action="store_true", help="compare the charts OUTDIR already holds; draw nothing")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--commit", help="render from this git revision (exported, working tree untouched)")
    source.add_argument("--root", type=Path, help="render from this project tree")
    parser.add_argument("--only", help="comma-separated case names")
    parser.add_argument("--part", help="I/N: every Nth case from the Ith, for N runs side by side (tools/side_by_side.py)")
    parser.add_argument(
        "--extra", default="", help="tokens added to every case, e.g. --extra=--no-cur to prove a default-on option neutral"
    )
    parser.add_argument("--cache", type=Path, help="download cache folder (default out/download_cache, or out/synthetic_cache)")
    parser.add_argument(
        "--synthetic", action="store_true", help="made-up data in each source's format, no network (tools/synthetic_sources.py)"
    )
    parser.add_argument("--verbose", action="store_true", help="show the program's own output")
    parser.add_argument("--list", action="store_true", help="list the cases and exit")
    args = parser.parse_args(argv)

    if args.list:
        for name, case in CASES.items():
            print(f"{name:12} {' '.join(case)}")
        return 0
    if args.outdir is None:
        parser.error("OUTDIR is required")
    if args.drawn and args.compare is None:
        parser.error("--drawn needs --compare")
    for folder in filter(None, (args.compare, args.outdir if args.drawn else None)):
        if not folder.is_dir():
            parser.error(f"{folder}: no such folder")
    cases = CASES if not args.only else {name: CASES[name] for name in args.only.split(",")}
    if args.compare is not None and not args.only:
        # A case only the folders hold, gone from CASES since (or not yet in this tree's): compared, not drawn. With
        # --drawn, no other case than the folders'.
        folders = [args.compare, *([args.outdir] if args.drawn else [])]
        held = {path.name for folder in folders for path in folder.iterdir() if path.is_dir()}
        cases = {name: case for name, case in cases.items() if name in held or not args.drawn} | {
            name: ["(not in this tree's set)"] for name in sorted(held - CASES.keys())}
    cases = {name: cases[name] for name in side_by_side.part_of(list(cases), args.part)}

    if args.drawn:
        print(f"[regress] comparing {len(cases)} case(s) of {args.outdir}, drawing nothing")
        return report(cases, lambda name, _case: (charts_in(args.outdir / name), []), args.compare, args.as_earlier)

    tree = export_commit(args.commit) if args.commit else (args.root.resolve() if args.root else ROOT)
    sys.path[:0] = [str(tree / "tools"), str(tree)]
    verify_charts = importlib.import_module("verify_charts")
    http = importlib.import_module("ratesplot.http")
    if args.synthetic:
        install = synthetic_sources.install_synthetic_cache
        cache = args.cache or ROOT / "out" / "synthetic_cache"
        print("[regress] SYNTHETIC data (tools/synthetic_sources.py): proves code paths, not the data")
    else:
        install, cache = install_disk_cache, args.cache or ROOT / "out" / "download_cache"
    if not install(http, cache.resolve()):
        print(f"[regress] {tree} has no download cache; downloading live")
    print(f"[regress] rendering {len(cases)} case(s) from {tree}")
    earlier = args.commit is not None or (args.root is not None and args.as_earlier)
    own_cases = cases_of(tree) if earlier else {}
    parse = importlib.import_module("ratesplot.cli").parse_args

    def draw(name: str, case: list[str]) -> tuple[list[Path], list[str]]:
        """Draw a case into its folder: its charts, and the program's warnings (an earlier version's refusal first)."""
        if name not in CASES:
            return [], []
        line, said = earlier_line(parse, case, own_cases.get(name)) if earlier else (case, [])
        output = io.StringIO()
        written: list[Path] = []
        if line is not None:
            with contextlib.nullcontext() if args.verbose else contextlib.redirect_stdout(output):
                written = verify_charts.run(args.outdir / name, [PINNED_END, *line, *args.extra.split()])
        for stale in set(charts_in(args.outdir / name)) - set(written):
            stale.unlink()  # an earlier drawing's into this folder, of more charts: a later run would call it lost
        lines = (line.strip() for line in output.getvalue().splitlines())
        return written, said + [line for line in lines if line.startswith("Warning:") and "requested start" not in line]

    return report(cases, draw, args.compare, args.as_earlier)


def report(cases: dict[str, list[str]], charts_of: Callable[[str, list[str]], tuple[list[Path], list[str]]], compare: Path | None, as_earlier: bool) -> int:
    """Print a line a case (its charts, how they compare with ``compare``'s, its warnings), then the count; return the exit code."""
    found: list[str] = []
    for name, case in cases.items():
        written, warnings = charts_of(name, case)
        status = []
        if compare is not None:
            others = charts_in(compare / name)
            earlier, later = (written, others) if as_earlier else (others, written)
            status = verdicts(earlier, later)
            found += status
            if later and not earlier:
                status = ["NEW CASE", *status]
        print(f"{name:12} {' '.join(case):40} {len(written)} chart(s) {' '.join(status)}")
        for line in warnings:
            print(f"    {line}")
    if compare is None:
        return 0
    same = bool(found) and all(verdict.endswith(":IDENTICAL") for verdict in found)
    kept = not re.search(r":(DIFFER|LOST)", " ".join(found))
    print(f"[regress] {'ALL IDENTICAL' if same else 'EVERY EARLIER CHART IDENTICAL' if found and kept else 'SOME DIFFER'}: {summed(found)}")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
