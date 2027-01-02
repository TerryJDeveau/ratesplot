"""Synthetic stand-ins for every download the program makes, for a machine with no route to the sources.

The cloud copy of this project (Claude Code on the web) has so far had FRED,
the Bank of Canada, Statistics Canada, the Treasury and CNBC all refused by
its network policy (2026-10-06). The values here are made up, smooth
plausible paths plus seeded noise, but they are deterministic and in each
source's own format (FRED frames, Valet CSV, StatCan table ZIPs and WDS JSON), so:

* two program trees fed the same synthetic data can be compared byte for
  byte (``tools/regress_charts.py --synthetic``, ``tools/verify_web.py
  --synthetic``): a change proved neutral there is neutral in the code,
  though not shown against real data;
* new curves can be seen drawn, at plausible sizes, before the real data are
  reachable. They are never evidence about the data themselves.

``synth(key)`` answers one ``ratesplot.http._cached`` key: ``("fred", ID)``
-> DataFrame; ``("canadian", url, params)``, ``("uk", url, params)`` and
``("de", url, params)`` -> Response (the UK's: the Bank of England
database's CSV and the ONS's JSON, in the layouts saved from the laptop in
tools/uk_fixtures; batch 3. Germany's: the Bundesbank's CSV, the ECB's
csvdata and Eurostat's JSON-stat, as saved in tools/de_fixtures; batch 4). A source with no
synthetic answer (the Treasury, CNBC) raises, as a failed download would,
and the program falls back with its usual warning. The series end in
September 2026, past the regression set's pinned end, so a pinned chart
never asks for them. ``install_synthetic_cache`` puts ``synth`` behind the
regression tool's disk cache and refuses every real request, and gives the
program a synthetic bake of the series it has baked (batch 19.2,
``install_synthetic_bake``).

Add a source here when the program reads a new one (its key is printed by
the "no synthetic answer" line).
"""

from __future__ import annotations

import contextlib
import csv
import functools
import hashlib
import importlib
import io
import itertools
import json
import pickle
import re
import struct
import sys
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import requests

# The U.S. short rate's path (percent) and the 10y-less-short slope's, as
# anchors joined by straight lines; every synthetic yield, policy and
# mortgage rate is built from the two, so they move together as real ones do.
_SHORT = [
    ("1934-01-01", 0.8), ("1946-01-01", 0.4), ("1954-07-01", 1.0), ("1960-01-01", 3.5), ("1970-01-01", 7.5),
    ("1974-07-01", 11.0), ("1977-01-01", 4.7), ("1981-01-01", 17.0), ("1986-01-01", 7.0), ("1989-03-01", 9.8),
    ("1993-01-01", 3.0), ("2000-06-01", 6.5), ("2003-06-01", 1.0), ("2006-07-01", 5.25), ("2008-12-15", 0.1),
    ("2015-12-01", 0.15), ("2019-01-01", 2.4), ("2020-04-01", 0.05), ("2022-03-01", 0.1), ("2023-08-01", 5.33),
    ("2024-09-01", 5.1), ("2025-12-31", 3.9), ("2026-09-30", 3.6),
]
_SLOPE = [
    ("1934-01-01", 2.0), ("1966-01-01", 0.5), ("1969-06-01", -0.6), ("1972-01-01", 1.5), ("1973-08-01", -1.0),
    ("1975-06-01", 2.0), ("1979-01-01", -1.5), ("1981-06-01", -2.0), ("1982-12-01", 2.5), ("1989-03-01", -0.3),
    ("1992-06-01", 3.5), ("2000-09-01", -0.6), ("2003-06-01", 3.0), ("2006-12-01", -0.5), ("2008-12-01", 2.5),
    ("2013-01-01", 2.0), ("2019-08-01", -0.3), ("2021-01-01", 1.2), ("2023-06-01", -1.6), ("2024-12-01", 0.1),
    ("2026-09-30", 0.6),
]


def _anchors(points: list[tuple[str, float]], dates: pd.DatetimeIndex) -> np.ndarray:
    """Return the anchored path at ``dates`` (straight between anchors; flat beyond them)."""
    xs = np.array([pd.Timestamp(d).as_unit("ns").value for d, _ in points], dtype=float)
    ys = np.array([v for _, v in points], dtype=float)
    return np.interp(dates.as_unit("ns").asi8.astype(float), xs, ys)


def _rng(name: str) -> np.random.Generator:
    """A generator seeded by ``name``, so each series has its own noise, the same on every run."""
    return np.random.default_rng(int(hashlib.sha1(name.encode()).hexdigest()[:8], 16))


def _noise(name: str, n: int, scale: float) -> np.ndarray:
    """A smooth seeded wander: a random walk pulled back toward zero."""
    steps = _rng(name).normal(0.0, scale, n)
    out = np.empty(n)
    level = 0.0
    for i, step in enumerate(steps):
        level = 0.97 * level + step
        out[i] = level
    return out


def _yield_path(name: str, dates: pd.DatetimeIndex, years: float, offset: float = 0.0) -> np.ndarray:
    """A yield of term ``years``: the short rate plus its share of the slope, plus noise; two decimals."""
    short = _anchors(_SHORT, dates) + offset
    slope = _anchors(_SLOPE, dates)
    shape = (1 - np.exp(-years / 3.0)) / (1 - np.exp(-10 / 3.0))
    value = short + slope * shape + _noise(name, len(dates), 0.03)
    return np.round(np.maximum(value, 0.01), 2)


def _growth(dates: pd.DatetimeIndex, first: float, last: float, name: str) -> np.ndarray:
    """A level growing geometrically from ``first`` to ``last`` (debt, GDP, interest), with 1 % noise."""
    t = (dates - dates[0]).days.to_numpy(dtype=float)
    span = max(t[-1], 1.0)
    base = first * (last / first) ** (t / span)
    return base * (1 + 0.01 * _noise(name, len(dates), 0.2))


# FRED's daily series: each yield's term in years, and each series' first day.
_TENOR_YEARS = {
    "DGS1MO": 1 / 12, "DGS3MO": 0.25, "DGS6MO": 0.5, "DGS1": 1, "DGS2": 2, "DGS3": 3, "DGS5": 5, "DGS7": 7,
    "DGS10": 10, "DGS20": 20, "DGS30": 30, "DFII5": 5, "DFII7": 7, "DFII10": 10, "DFII20": 20, "DFII30": 30,
}
# The real yields (batch 13.3) run this far below the nominal ones (each its own noise, whose floor keeps it above zero).
_REAL_OFFSET = -2.0
_DAILY_START = {
    "DFII5": "2003-01-02", "DFII7": "2003-01-02", "DFII10": "2003-01-02", "DFII20": "2004-07-27", "DFII30": "2010-02-22",
    "DGS1MO": "2001-07-31", "DGS3MO": "1981-09-01", "DGS6MO": "1981-09-01", "DGS1": "1962-01-02",
    "DGS2": "1976-06-01", "DGS3": "1962-01-02", "DGS5": "1962-01-02", "DGS7": "1969-07-01", "DGS10": "1962-01-02",
    "DGS20": "1962-01-02", "DGS30": "1977-02-15", "DFF": "1954-07-01", "T10Y2Y": "1976-06-01",
    "T10Y3M": "1982-01-04", "DPRIME": "1955-08-04",
}
_GROWTH = {  # id -> (start, freq, first, last), FRED's units
    "GDP": ("1947-01-01", "QS", 243.0, 31_500.0),
    "GFDEBTN": ("1966-01-01", "QS", 320_000.0, 37_200_000.0),
    "SLGSDODNS": ("1945-10-01", "QS", 16_000.0, 3_350_000.0),
    # The prices each level of government pays (58.2), 2017 = 100, by the quarter and by the year.
    "B822RG3Q086SBEA": ("1947-01-01", "QS", 7.2, 139.3),
    "B823RG3Q086SBEA": ("1947-01-01", "QS", 9.7, 133.2),
    "B829RG3Q086SBEA": ("1947-01-01", "QS", 5.2, 143.1),
    "B822RG3A086NBEA": ("1929-01-01", "YS", 5.0, 131.5),
    "B823RG3A086NBEA": ("1929-01-01", "YS", 6.2, 128.9),
    "B829RG3A086NBEA": ("1929-01-01", "YS", 3.4, 133.3),
    "A180RC1Q027SBEA": ("1947-01-01", "QS", 4.6, 1_650.0),
    "A091RC1Q027SBEA": ("1947-01-01", "QS", 4.2, 1_250.0),
    "B111RC1Q027SBEA": ("1947-01-01", "QS", 0.4, 400.0),
    "W756RC1A027NBEA": ("1959-01-01", "YS", 0.6, 170.0),
    "W856RC1A027NBEA": ("1959-01-01", "YS", 1.2, 230.0),
    "B230RC0Q173SBEA": ("1947-01-01", "QS", 144_000.0, 343_000.0),
    "NGDPSAXDCCAQ": ("1961-01-01", "QS", 40_000.0, 3_200_000.0),
    # Japan's GDP (billions of yen, SAAR) and population (batch 14.3).
    "JPNNGDP": ("1994-01-01", "QS", 500_000.0, 680_000.0),
    "POPTOTJPA647NWDB": ("1960-01-01", "YS", 94_000_000.0, 124_000_000.0),
    # Japan's and Australia's debt at face value, the BIS's (batch 54.37), billions.
    "QJPGANXDCA": ("1997-10-01", "QS", 400_000.0, 1_300_000.0),
    "QAUGANXDCA": ("1988-04-01", "QS", 94.0, 1_515.0),
    # Debt at market value (batch 54.55): the Dallas Fed's of the federal debt, billions of dollars, by the month; the BIS's of
    # seventeen nations, and its face values that no nation's chart draws, for the comparison of the two, billions of each currency.
    "MVGFD027MNFRBDAL": ("1942-01-01", "MS", 63.0, 38_200.0),
    "QAUGAMXDCA": ("1988-04-01", "QS", 95.96, 1_482.0),
    "QCAGAMXDCA": ("1990-01-01", "QS", 509.1, 3_273.0),
    "QCAGANXDCA": ("1990-01-01", "QS", 505.5, 3_392.0),
    "QCHGAMXDCA": ("1995-10-01", "QS", 175.4, 222.9),
    "QCZGAMXDCA": ("1998-10-01", "QS", 262.0, 3_722.0),
    "QCZGANXDCA": ("1998-10-01", "QS", 256.0, 3_842.0),
    "QDEGAMXDCA": ("1998-10-01", "QS", 1235.0, 2_726.0),
    "QDEGANXDCA": ("2000-01-01", "QS", 1266.0, 2_925.0),
    "QDKGAMXDCA": ("1995-01-01", "QS", 751.2, 810.4),
    "QDKGANXDCA": ("2000-01-01", "QS", 733.7, 857.4),
    "QESGAMXDCA": ("1995-01-01", "QS", 257.9, 1_726.0),
    "QESGANXDCA": ("1995-01-01", "QS", 261.6, 1_763.0),
    "QFIGAMXDCA": ("1998-10-01", "QS", 65.34, 244.0),
    "QFIGANXDCA": ("2000-01-01", "QS", 62.61, 259.6),
    "QFRGAMXDCA": ("1998-10-01", "QS", 920.8, 3_356.0),
    "QFRGANXDCA": ("2000-01-01", "QS", 854.8, 3_596.0),
    "QGBGAMXDCA": ("1966-01-01", "QS", 16.7, 2_712.0),
    "QGBGANXDCA": ("1966-01-01", "QS", 16.7, 3_183.0),
    "QHUGAMXDCA": ("1969-10-01", "QS", 70.6, 628_000.0),
    "QIEGAMXDCA": ("1998-10-01", "QS", 47.32, 190.8),
    "QIEGANXDCA": ("2000-01-01", "QS", 43.63, 205.9),
    "QITGAMXDCA": ("1995-01-01", "QS", 953.9, 3_210.0),
    "QITGANXDCA": ("2000-01-01", "QS", 1345.0, 3_209.0),
    "QJPGAMXDCA": ("1997-10-01", "QS", 489800.0, 1_168_000.0),
    "QNLGAMXDCA": ("1998-10-01", "QS", 280.4, 492.7),
    "QNLGANXDCA": ("2000-01-01", "QS", 255.4, 523.8),
    "QNOGAMXDCA": ("1995-10-01", "QS", 315.3, 3_403.0),
    "QNOGANXDCA": ("2000-01-01", "QS", 319.1, 3_427.0),
    "QPLGAMXDCA": ("1998-10-01", "QS", 236.0, 2_582.0),
    "QPLGANXDCA": ("1998-10-01", "QS", 233.0, 2_598.0),
    "QPTGAMXDCA": ("1995-01-01", "QS", 53.06, 288.4),
    "QPTGANXDCA": ("2000-01-01", "QS", 68.74, 293.7),
    "QSEGAMXDCA": ("1996-01-01", "QS", 1336.0, 2_365.0),
    "QSEGANXDCA": ("1996-01-01", "QS", 1302.0, 2_396.0),
    "QUSGAMXDCA": ("1945-10-01", "QS", 270.2, 34_670.0),
    "QUSGANXDCA": ("1945-10-01", "QS", 263.4, 36_660.0),
    # Australia's population before the ABS's quarters (batch 14.3).
    "POPTOTAUA647NWDB": ("1960-01-01", "YS", 10_300_000.0, 27_200_000.0),
    # South Korea's debt at market value (the BIS's, billions of won), GDP (millions of won, a quarter's own) and
    # population (batch 14.3, decision 260).
    "QKRGAMXDCA": ("1990-10-01", "QS", 15_000.0, 1_250_000.0),
    "NGDPNSAXDCKRQ": ("1960-01-01", "QS", 49_000.0, 870_000_000.0),
    "POPTOTKRA647NWDB": ("1960-01-01", "YS", 25_000_000.0, 51_700_000.0),
    # India's debt at face value (the BIS's, billions of rupees), GDP (millions of rupees, a quarter's own), its GDP before
    # it (rupees, its path aimed to meet the newer at 2005 once divided by 1.0391) and population (batch 14.3, decision 264).
    "QINGANXDCA": ("1981-01-01", "QS", 717.0, 295_000.0),
    "NGDPNSAXDCINQ": ("2004-04-01", "QS", 6_950_000.0, 89_800_000.0),
    "INDGDPNQDSMEI": ("1996-04-01", "QS", 2.88e12, 66.1e12),
    "POPTOTINA647NWDB": ("1960-01-01", "YS", 436_000_000.0, 1_464_000_000.0),
    # China's debt by the IMF's estimate (the BIS's, billions of yuan) and population (batch 14.3, decision 271).
    "QCNGANXDCA": ("1995-10-01", "QS", 1_320.0, 146_000.0),
    "POPTOTCNA647NWDB": ("1960-01-01", "YS", 667_000_000.0, 1_407_000_000.0),
    # Mexico's federal debt (the BIS's, billions of pesos) and population (batch 14.3).
    "QMXGANXDCA": ("1990-10-01", "QS", 343.0, 18_159.0),
    "POPTOTMXA647NWDB": ("1960-01-01", "YS", 36_725_000.0, 131_947_000.0),
    # South Africa's national government's debt (the BIS's, billions of rand), its GDP before the IMF's (rand, a quarter's
    # own) and population (batch 14.3).
    "QZAGANXDCA": ("1946-10-01", "QS", 1.3, 6_206.0),
    "ZAFGDPNQDSMEI": ("1960-01-01", "QS", 1.48e9, 1.754e12),
    "POPTOTZAA647NWDB": ("1960-01-01", "YS", 16_440_000.0, 64_747_000.0),
    # Brazil's debt (the BIS's, billions of reais) and population (batch 14.3).
    "QBRGANXDCA": ("1998-01-01", "QS", 398.0, 12_633.0),
    "POPTOTBRA647NWDB": ("1960-01-01", "YS", 72_388_000.0, 212_812_000.0),
    # Switzerland's debt (the BIS's, billions of francs) and population (batch 14.3).
    "QCHGANXDCA": ("1990-10-01", "QS", 97.5, 205.6),
    "POPTOTCHA647NWDB": ("1960-01-01", "YS", 5_327_800.0, 9_110_000.0),
    # New Zealand's debt (the BIS's, billions of its dollars) and population (batch 14.3).
    "QNZGANXDCA": ("1989-10-01", "QS", 22.6, 238.7),
    "POPTOTNZA647NWDB": ("1960-01-01", "YS", 2_371_800.0, 5_324_700.0),
    # Iceland's population (batch 14.3).
    "POPTOTISA647NWDB": ("1960-01-01", "YS", 175_600.0, 391_900.0),
    # Hungary's debt before Eurostat's (the BIS's, billions of forints; batch 14.3), its path aimed to meet Eurostat's at 1995.
    "QHUGANXDCA": ("1969-10-01", "QS", 69.94, 630_000.0),
}
_GROWTH_ENDS = {"INDGDPNQDSMEI": "2023-07-01", "ZAFGDPNQDSMEI": "2023-07-01"}  # the series that have stopped
# The balance of payments (batch 23, ``ratesplot.payments``): id -> (start, end, first, last, sign), quarterly, FRED's
# units: BPM6 in millions from 1999 (and its trade each month from 1992); BPM5 in billions 1960 to 2014-Q1 (stopped), its debits negative. BOPBCA,
# the older balance, is made from BOPX and BOPM in ``fred``, with net transfers paid of a billion a quarter.
_PAYMENTS = {
    "IEAX": ("1999-01-01", "2026-04-01", 330_000.0, 1_300_000.0, 1),
    "IEAM": ("1999-01-01", "2026-04-01", 370_000.0, 1_500_000.0, 1),
    "IEAXGS": ("1999-01-01", "2026-04-01", 240_000.0, 790_000.0, 1),
    "IEAMGS": ("1999-01-01", "2026-04-01", 280_000.0, 1_000_000.0, 1),
    # The trade each month (batch 43.3), to the BPM6 quarters' last month, so none of its quarters is newer than theirs.
    "BOPTEXP": ("1992-01-01", "2026-06-01", 50_000.0, 264_000.0, 1),
    "BOPTIMP": ("1992-01-01", "2026-06-01", 52_000.0, 334_000.0, 1),
    # Their last values aimed so that each path meets its BPM6 series' first value at the join, 1999-Q1.
    "BOPX": ("1960-01-01", "2014-01-01", 7.0, 1_390.0, 1),
    "BOPM": ("1960-01-01", "2014-01-01", 5.5, 1_870.0, -1),
    "BOPXGS": ("1960-01-01", "2014-01-01", 6.0, 990.0, 1),
    "BOPMGS": ("1960-01-01", "2014-01-01", 5.0, 1_320.0, -1),
}


def _quarter_points(values: np.ndarray) -> np.ndarray:
    """An announced rate from a path: rounded to quarter points, never below zero."""
    return np.maximum(np.round(values * 4) / 4, 0.0)


# The exchange rates (batch 18.3, ``ratesplot.fx``): id -> (start, end, freq,
# first, last), FRED's units, drifting from the first to the last.
_FX = {
    "DEXCAUS": ("1971-01-04", "2026-09-30", "B", 1.01, 1.39),
    "DEXUSUK": ("1971-01-04", "2026-09-30", "B", 2.39, 1.34),
    "DEXUSEU": ("1999-01-04", "2026-09-30", "B", 1.18, 1.16),
    "EXGEUS": ("1971-01-01", "2001-12-01", "MS", 3.64, 2.19),
    "DEXJPUS": ("1971-01-04", "2026-09-30", "B", 358.0, 147.0),
    "DEXUSAL": ("1971-01-04", "2026-09-30", "B", 1.19, 0.66),
    "DEXDNUS": ("1971-01-04", "2026-09-30", "B", 7.49, 6.90),
    "DEXNOUS": ("1971-01-04", "2026-09-30", "B", 7.14, 9.97),
    # The won, daily, and its monthly averages, which the program reads before the daily rate begins (decision 260).
    "DEXKOUS": ("1981-04-13", "2026-09-30", "B", 675.0, 1_390.0),
    "CCUSMA02KRM618N": ("1957-01-01", "2026-09-01", "MS", 50.0, 1_390.0),
    "DEXINUS": ("1973-01-02", "2026-09-30", "B", 8.0, 92.0),  # the rupee (decision 264)
    "DEXCHUS": ("1981-01-02", "2026-09-30", "B", 1.53, 6.7),  # the yuan (decision 271)
    "DEXMXUS": ("1993-11-08", "2026-09-30", "B", 3.15, 20.1),  # the peso (batch 14.3)
    # The rand, daily, and its monthly averages, read before the daily rate begins (batch 14.3).
    "DEXSFUS": ("1980-01-02", "2026-09-30", "B", 0.8271, 17.7),
    "CCUSMA02ZAM618N": ("1957-01-01", "2026-09-01", "MS", 0.7143, 17.0),
    "DEXBZUS": ("1995-01-02", "2026-09-30", "B", 0.844, 5.4),  # the real (batch 14.3)
    "DEXSZUS": ("1971-01-04", "2026-09-30", "B", 4.318, 0.868),  # the Swiss franc (batch 14.3)
    "DEXSDUS": ("1971-01-04", "2026-09-30", "B", 5.17, 10.5),  # the Swedish krona (batch 14.3)
    "DEXUSNZ": ("1971-01-04", "2026-09-30", "B", 1.114, 0.58),  # the New Zealand dollar (batch 14.3)
    # The energy prices (56.2), dollars a barrel, a gallon and an MMBtu.
    "DCOILWTICO": ("1986-01-02", "2026-09-30", "B", 25.6, 86.0), "DCOILBRENTEU": ("1987-05-20", "2026-09-30", "B", 18.6, 92.0),
    "DGASNYH": ("1986-06-02", "2026-09-30", "B", 0.42, 2.3), "DDFUELNYH": ("2006-06-14", "2026-09-30", "B", 2.08, 3.4),
    "DHHNGSP": ("1997-01-07", "2026-09-30", "B", 3.82, 3.1),
    "CCUSMA02ISM618N": ("1957-01-01", "2026-09-01", "MS", 0.1629, 123.7),  # the Icelandic króna (batch 14.3), by the month alone
}

@dataclass(frozen=True, eq=False)
class _EuroSynthetic:
    """A euro-area nation's made-up series (batch 14.3, ``ratesplot.euro_data``): its paths, first and last values, in each source's units.

    ``key`` begins each series' seed ("fr_debt"), so a nation's answers stay
    the same when another is added.
    """

    key: str
    geo: str
    offset: float  # its yields' and mortgage rates' place against the U.S.' path
    yield_series: str
    yield_from: str
    cpi_series: str
    cpi_last: str
    cpi_path: tuple[float, float]
    sector_shares: dict[str, float]
    eurostat_paths: dict[str, tuple[str, float, float]]  # dataset: (first period, first value, last value)
    hicp_path: tuple[float, float]
    yearly_interest_path: tuple[float, float]
    gfs_early_path: tuple[float, float]  # the ECB's year ends 1995 to 1999
    payments_paths: dict[tuple[str, str], tuple[float, float]]  # (item, flow): a quarter's flow, first and last
    payments_from: str  # its first quarter
    months_from: str  # its first month
    mortgage_bands: tuple[str, ...] = ("I", "O", "P")  # the ECB's bands of its mortgage rates (rates.EURO_MORTGAGE_SERIES)
    # Eurostat's convergence-criterion yield, first and last, monthly from ``convergence_from`` (decision 178: Italy's,
    # before its FRED yield; decision 210: Finland's, with no FRED yield), or None.
    yield_history_path: tuple[float, float] | None = None
    convergence_from: str = "1980-01"
    yearly_interest_from: int = 1995  # the first year of its yearly accounts (Finland's 1975)
    # Daily yields on BPstat (9.13, Portugal's), Webstat (9.14, France's) or the Banco de España's table (9.25, Spain's),
    # by series id: (term in years, first day, gaps as (first, last) days with no value); Portugal's ``yield_series``
    # then empty, no FRED yield; France's and Spain's 10-year FRED's monthly before its daily one.
    daily_yields: dict[str, tuple[float, str, tuple[tuple[str, str], ...]]] = field(default_factory=dict)
    daily_source: str = "bpstat"  # the service of ``daily_yields`` (``euro_data.EuroNation.daily_source``)
    currency: str = "EUR"  # of its loans, in the keys of its mortgage rates (Denmark's DKK)
    hicp_from: str = "1996-01"  # the harmonised index's first month (Norway's 2000-01)
    ecb_annual: bool = True  # the ECB's year ends asked (its GFS); Norway's none (decision 215)
    levels_by_quarter: bool = False  # its levels' interest from Eurostat's quarters, not its yearly accounts (Sweden's, 14.3)
    cpi_from: str = "1955-01-01"  # the first month of its national consumer price index
    years_before_quarters: bool = False  # general government's yearly interest too, before its quarters (Poland's, 14.3)
    overnight_from: str = ""  # Eurostat's monthly day-to-day rate from this month (``_ce_overnight``), or none (Poland's, 14.3)
    nothing_to: dict[str, str] = field(default_factory=dict)  # a sector's interest, 0 to this quarter (Romania's local one, 14.3)


# The European Union as the ECB codes it, by Eurostat's code of it (batch 14.3); a nation's code is the same in both.
_ECB_AREAS = {"EU27_2020": "B6"}
_OF_ECB_AREA = {area: geo for geo, area in _ECB_AREAS.items()}

# The euro area's nations after Germany, by Eurostat's code. France's (batch 14.3): no state level, the social security
# funds no level of the chart; its yields and mortgage rates between Germany's and the U.S.'.
_EURO = {
    "FR": _EuroSynthetic(
        key="fr", geo="FR", offset=-0.6, yield_series="IRLTLT01FRM156N", yield_from="1960-01-01",
        cpi_series="FRACPIALLMINMEI", cpi_last="2025-03-01", cpi_path=(7.43, 120.38),
        sector_shares={"S13": 1.0, "S1311": 0.80, "S1313": 0.08, "S1314": 0.12},
        eurostat_paths={
            "gov_10q_ggdebt": ("2000Q1", 870_000, 3_416_000),
            "gov_10q_ggnfa": ("1995Q1", 9_800, 17_200),
            "namq_10_gdp": ("1980Q1", 74_000, 760_000),
            "namq_10_pe": ("1980Q1", 55_100, 68_700),
        },
        hicp_path=(64.0, 101.2), yearly_interest_path=(39_000, 60_100), gfs_early_path=(663_000, 804_000),
        payments_paths={
            ("CA", "CRE"): (120_000, 399_000), ("CA", "DEB"): (110_000, 406_000),
            ("GS", "CRE"): (85_000, 274_000), ("GS", "DEB"): (80_000, 270_000),
        },
        payments_from="1999Q1", months_from="2008-01", mortgage_bands=("I", "O", "P", "F"),  # F, its variable rate, 9.8
        # Its eight daily terms on Webstat (9.14), from Webstat's first days; one gap of a week in the 20-year, so a
        # break is drawn.
        daily_yields={
            **{f"FM.D.FR.EUR.FR2.BB.FRMOYTEC{years}.HSTA": (years, "2004-11-03", ()) for years in (1, 2, 3, 5, 7, 10)},
            "FM.D.FR.EUR.FR2.BB.FRMOYTEC20.HSTA": (20, "2004-11-03", (("2012-05-07", "2012-05-14"),)),
            "FM.D.FR.EUR.FR2.BB.FRMOYTEC30.HSTA": (30, "2006-10-02", ()),
        },
        daily_source="webstat",
    ),
    # Portugal's (batch 14.3, decision 175): the same shapes, its yields and mortgage rates above France's; its central
    # government's debt above general government's, as Eurostat's is (each subsector consolidated within it alone).
    "PT": _EuroSynthetic(
        key="pt", geo="PT", offset=0.3, yield_series="", yield_from="1993-07-16",
        cpi_series="PRTCPIALLMINMEI", cpi_last="2025-04-01", cpi_path=(1.0, 123.5),
        sector_shares={"S13": 1.0, "S1311": 1.07, "S1313": 0.04, "S1314": 0.01},
        eurostat_paths={
            "gov_10q_ggdebt": ("2000Q1", 62_000, 294_000),
            "gov_10q_ggnfa": ("1999Q1", 900, 1_400),
            "namq_10_gdp": ("1995Q1", 21_000, 81_000),
            "namq_10_pe": ("1995Q1", 10_000, 10_880),
        },
        hicp_path=(52.7, 105.1), yearly_interest_path=(4_100, 6_000), gfs_early_path=(36_000, 52_000),
        payments_paths={
            ("CA", "CRE"): (6_000, 45_000), ("CA", "DEB"): (7_500, 46_000),
            ("GS", "CRE"): (5_000, 37_000), ("GS", "DEB"): (7_000, 37_300),
        },
        payments_from="1996Q1", months_from="1996-01", mortgage_bands=("I", "O", "P", "F"),
        # Its five daily terms (9.13), from BPstat's first days, with two of BPstat's gaps, so a break is drawn.
        daily_yields={
            "12099454": (2, "1993-07-16", (("2002-07-17", "2003-02-13"),)),
            "12099455": (3, "1993-07-16", ()),
            "12099457": (5, "1994-02-04", ()),
            "12099458": (7, "1993-07-16", (("2015-02-03", "2016-04-19"),)),
            "12099459": (10, "1993-07-16", ()),
        },
    ),
    # Italy's (batch 14.3, decision 177): the same shapes, its yields and mortgage rates above Portugal's; its central
    # government owing nearly all of general government's debt.
    "IT": _EuroSynthetic(
        key="it", geo="IT", offset=0.6, yield_series="IRLTLT01ITM156N", yield_from="1991-03-01",
        cpi_series="ITACPIALLMINMEI", cpi_last="2025-03-01", cpi_path=(2.9, 122.5),
        sector_shares={"S13": 1.0, "S1311": 0.98, "S1313": 0.033, "S1314": 0.0001},
        eurostat_paths={
            "gov_10q_ggdebt": ("2000Q1", 1_300_000, 3_208_000),
            "gov_10q_ggnfa": ("1999Q1", 19_000, 28_700),
            "namq_10_gdp": ("1995Q1", 230_000, 577_000),
            "namq_10_pe": ("1995Q1", 56_800, 58_950),
        },
        hicp_path=(54.3, 106.2), yearly_interest_path=(100_000, 87_000), gfs_early_path=(1_150_000, 1_280_000),
        payments_paths={
            ("CA", "CRE"): (60_000, 240_000), ("CA", "DEB"): (55_000, 241_000),
            ("GS", "CRE"): (50_000, 198_000), ("GS", "DEB"): (45_000, 186_000),
        },
        payments_from="1995Q1", months_from="2008-01", mortgage_bands=("I", "O", "P", "F"),
        yield_history_path=(14.0, 4.7),
    ),
    # Spain's (batch 14.3, decision 180): the same shapes, its yields and mortgage rates between France's and
    # Portugal's; a state level (S1312, its autonomous communities), its quarters from 1995.
    "ES": _EuroSynthetic(
        key="es", geo="ES", offset=0.1, yield_series="IRLTLT01ESM156N", yield_from="1980-01-01",
        cpi_series="ESPCPIALLMINMEI", cpi_last="2025-03-01", cpi_path=(1.6, 125.5),
        sector_shares={"S13": 1.0, "S1311": 0.915, "S1312": 0.20, "S1313": 0.012, "S1314": 0.077},
        eurostat_paths={
            "gov_10q_ggdebt": ("1995Q1", 280_000, 1_763_000),
            "gov_10q_ggnfa": ("1995Q1", 6_000, 13_200),
            "namq_10_gdp": ("1995Q1", 110_000, 441_000),
            "namq_10_pe": ("1995Q1", 39_300, 49_850),
        },
        hicp_path=(50.5, 105.9), yearly_interest_path=(24_000, 40_400), gfs_early_path=(300_000, 370_000),
        payments_paths={
            ("CA", "CRE"): (35_000, 212_000), ("CA", "DEB"): (37_000, 203_000),
            ("GS", "CRE"): (30_000, 168_000), ("GS", "DEB"): (33_000, 153_000),
        },
        payments_from="1993Q1", months_from="2008-01", mortgage_bands=("I", "O", "P", "F"),
        # Its three daily terms in the Banco de España's table (9.25), from the table's first days, with its gaps: the
        # 10-year's one figure of 1989-07-18 before none until 1991-11-11 (drawn from there, ``EuroNation.daily_from``),
        # and a month in the 3-year, so a break is drawn.
        daily_yields={
            "D_G0B1F0ZN": (3, "1987-08-03", (("1995-01-25", "1995-02-23"),)),
            "D_G0B1F0ZO": (5, "1988-09-12", ()),
            "D_G0B1F0ZP": (10, "1989-07-18", (("1989-07-19", "1991-11-10"),)),
        },
        daily_source="bde",
    ),
    # The Netherlands' (batch 14.3, decision 182): the same shapes, its yields and mortgage rates a little below
    # Spain's; no state level; its balance of payments from 2003-Q2 (its months never asked: none exist).
    "NL": _EuroSynthetic(
        key="nl", geo="NL", offset=-0.3, yield_series="IRLTLT01NLM156N", yield_from="1959-01-01",
        cpi_series="NLDCPIALLMINMEI", cpi_last="2025-04-01", cpi_path=(15.8, 134.7),
        sector_shares={"S13": 1.0, "S1311": 1.11, "S1313": 0.101, "S1314": 0.0056},
        eurostat_paths={
            "gov_10q_ggdebt": ("2000Q1", 255_000, 524_000),
            "gov_10q_ggnfa": ("1999Q1", 4_300, 2_400),
            "namq_10_gdp": ("1995Q1", 80_000, 304_000),
            "namq_10_pe": ("1995Q1", 15_430, 18_170),
        },
        hicp_path=(50.0, 104.8), yearly_interest_path=(17_000, 8_500), gfs_early_path=(241_000, 230_000),
        payments_paths={
            ("CA", "CRE"): (105_000, 364_000), ("CA", "DEB"): (101_000, 347_000),
            ("GS", "CRE"): (74_000, 260_000), ("GS", "DEB"): (66_000, 230_000),
        },
        payments_from="2003Q2", months_from="2008-01", mortgage_bands=("I", "O", "P", "F"),
    ),
    # Finland's (batch 14.3, decision 210): the same shapes, its mortgage rates a little above the Netherlands'; its
    # 10-year Eurostat's alone, no FRED yield; its levels' interest by year from 1975.
    "FI": _EuroSynthetic(
        key="fi", geo="FI", offset=-0.2, yield_series="", yield_from="1987-11-01",
        cpi_series="FINCPIALLMINMEI", cpi_last="2025-03-01", cpi_path=(5.2, 123.0),
        sector_shares={"S13": 1.0, "S1311": 0.85, "S1313": 0.153, "S1314": 0.005},
        eurostat_paths={
            "gov_10q_ggdebt": ("2000Q1", 62_600, 259_600),
            "gov_10q_ggnfa": ("1999Q1", 950, 1_345),
            "namq_10_gdp": ("1990Q1", 21_500, 72_300),
            "namq_10_pe": ("1990Q1", 4_970, 5_663),
        },
        hicp_path=(58.4, 103.3), yearly_interest_path=(104, 4_560), gfs_early_path=(54_000, 56_500),
        payments_paths={
            ("CA", "CRE"): (9_000, 43_400), ("CA", "DEB"): (8_500, 42_100),
            ("GS", "CRE"): (8_000, 34_600), ("GS", "DEB"): (6_700, 32_900),
        },
        payments_from="1995Q1", months_from="2006-01", mortgage_bands=("I", "O", "P", "F"),
        yield_history_path=(10.5, 3.8), convergence_from="1987-11", yearly_interest_from=1975,
    ),
    # Ireland's (batch 14.3, decision 211): the same shapes, its yields and mortgage rates a little above Finland's; its
    # balance of payments from 2002 (its months never asked: none exist); no mortgage rate for over 10 years.
    "IE": _EuroSynthetic(
        key="ie", geo="IE", offset=0.1, yield_series="IRLTLT01IEM156N", yield_from="1970-12-01",
        cpi_series="IRLCPIALLMINMEI", cpi_last="2025-04-01", cpi_path=(4.2, 122.0),
        sector_shares={"S13": 1.0, "S1311": 1.03, "S1313": 0.075, "S1314": 0.0},
        eurostat_paths={
            "gov_10q_ggdebt": ("2000Q1", 43_600, 205_900),
            "gov_10q_ggnfa": ("2002Q1", 520, 724),
            "namq_10_gdp": ("1995Q1", 13_150, 161_500),
            "namq_10_pe": ("1995Q1", 3_597, 5_539),
        },
        hicp_path=(55.9, 105.0), yearly_interest_path=(2_815, 2_928), gfs_early_path=(43_500, 43_200),
        payments_paths={
            ("CA", "CRE"): (40_000, 325_700), ("CA", "DEB"): (39_500, 306_000),
            ("GS", "CRE"): (31_000, 242_400), ("GS", "DEB"): (26_000, 180_600),
        },
        payments_from="2002Q1", months_from="2008-01", mortgage_bands=("I", "O", "F"),
    ),
    # Denmark's (batch 14.3, decision 212), beside the euro area: the same shapes in kroner, its 10-year Eurostat's alone
    # as Finland's, its price index from 1967, its balance of payments from 2005; its policy rates ``statbank``'s.
    "DK": _EuroSynthetic(
        key="dk", geo="DK", offset=-0.2, yield_series="", yield_from="1983-06-01",
        cpi_series="DNKCPIALLMINMEI", cpi_last="2025-04-01", cpi_path=(10.9, 120.3),
        sector_shares={"S13": 1.0, "S1311": 0.755, "S1313": 0.328, "S1314": 0.0004},
        eurostat_paths={
            "gov_10q_ggdebt": ("2000Q1", 733_700, 857_400),
            "gov_10q_ggnfa": ("1999Q1", 12_670, 5_720),
            "namq_10_gdp": ("1995Q1", 254_000, 805_000),
            "namq_10_pe": ("1995Q1", 5_217, 6_042),
        },
        hicp_path=(58.0, 103.1), yearly_interest_path=(61_800, 24_800), gfs_early_path=(740_000, 704_700),
        payments_paths={
            ("CA", "CRE"): (205_300, 675_300), ("CA", "DEB"): (199_600, 576_900),
            ("GS", "CRE"): (168_700, 577_000), ("GS", "DEB"): (150_200, 497_900),
        },
        payments_from="2005Q1", months_from="2005-01", mortgage_bands=("I", "O", "P", "F"),
        yield_history_path=(14.3, 3.2), convergence_from="1983-06", currency="DKK",
    ),
    # Norway's (batch 14.3, decision 215), beside the euro area: the same shapes in kroner, its 10-year the OECD's on
    # FRED from 1985, its debt from 2000 with no year ends of the ECB's, its interest from 2002, its GDP from 1978, its
    # harmonised index from 2000-01, its balance of payments from 2012 (its months never asked: none exist), no ECB
    # mortgage rates (Statistics Norway's, ``ssb``); its policy rate the BIS's (``bis``).
    "NO": _EuroSynthetic(
        key="no", geo="NO", offset=0.4, yield_series="IRLTLT01NOM156N", yield_from="1985-01-01",
        cpi_series="NORCPIALLMINMEI", cpi_last="2025-04-01", cpi_path=(7.24, 137.0),
        sector_shares={"S13": 1.0, "S1311": 0.74, "S1313": 0.26},
        eurostat_paths={
            "gov_10q_ggdebt": ("2000Q1", 319_100, 3_427_400),
            "gov_10q_ggnfa": ("2002Q1", 7_000, 23_500),
            "namq_10_gdp": ("1978Q1", 56_400, 1_464_400),
            "namq_10_pe": ("1995Q1", 4_351, 5_635),
        },
        hicp_path=(54.6, 104.2), yearly_interest_path=(25_300, 81_700), gfs_early_path=(1.0, 1.0),
        payments_paths={
            ("CA", "CRE"): (380_900, 961_900), ("CA", "DEB"): (259_200, 681_800),
            ("GS", "CRE"): (323_400, 700_300), ("GS", "DEB"): (193_000, 467_100),
        },
        payments_from="2012Q1", months_from="2012-01", mortgage_bands=(), currency="NOK", hicp_from="2000-01",
        ecb_annual=False,
    ),
    # Sweden's (batch 14.3), beside the euro area: the same shapes in kronor, its yields the Riksbank's by the day, bills and
    # bonds, with their weeks without a figure in 1990; its GDP from 1993, the IMF's years before it (``_IMF_SERIES``); its levels'
    # interest by the quarter; its policy and overnight rates the Riksbank's too (``riksbank_series``).
    "SE": _EuroSynthetic(
        key="se", geo="SE", offset=-1.0, yield_series="", yield_from="1985-01-02",
        cpi_series="SWECPIALLMINMEI", cpi_last="2025-03-01", cpi_path=(6.42, 133.0),
        sector_shares={"S13": 1.0, "S1311": 0.605, "S1313": 0.41, "S1314": 0.011},
        eurostat_paths={
            "gov_10q_ggdebt": ("1996Q1", 1_280_000, 2_396_000),
            "gov_10q_ggnfa": ("1995Q1", 24_500, 10_100),
            "namq_10_gdp": ("1993Q1", 398_000, 1_735_000),
            "namq_10_pe": ("1993Q1", 8_700, 10_620),
        },
        hicp_path=(63.0, 101.0), yearly_interest_path=(97_000, 40_800), gfs_early_path=(1_317_000, 1_300_000),
        payments_paths={
            ("CA", "CRE"): (111_000, 1_205_000), ("CA", "DEB"): (124_000, 1_105_000),
            ("GS", "CRE"): (95_000, 920_000), ("GS", "DEB"): (91_000, 870_000),
        },
        payments_from="1992Q1", months_from="2008-01", mortgage_bands=("I", "O", "F"), currency="SEK", levels_by_quarter=True,
        daily_yields={
            code: (years, first, (("1990-01-23", "1990-02-19"),)) for code, years, first in (
                ("SETB1MBENCHC", 1 / 12, "1983-01-03"), ("SETB3MBENCH", 0.25, "1983-01-03"), ("SETB6MBENCH", 0.5, "1984-01-02"),
                ("SEGVB2YC", 2, "1987-01-07"), ("SEGVB5YC", 5, "1985-01-02"), ("SEGVB7YC", 7, "1987-01-02"), ("SEGVB10YC", 10, "1987-01-02"))
        },
        daily_source="riksbank",
    ),
    # The European Union's (batch 14.3), its 27 members as one: the same shapes in euros, its 10-year the convergence yield's average
    # from 2001; a state level; its interest by the quarter from 2002 and by the year from 1995; no index before the harmonised one; no
    # mortgage rate; its balance of payments with the world outside it (``bop_eu6_q``).
    "EU27_2020": _EuroSynthetic(
        key="eu", geo="EU27_2020", offset=0.0, yield_series="", yield_from="2001-01-01",
        cpi_series="", cpi_last="", cpi_path=(0.0, 0.0),
        sector_shares={"S13": 1.0, "S1311": 0.89, "S1312": 0.076, "S1313": 0.062, "S1314": 0.03},
        eurostat_paths={
            "gov_10q_ggdebt": ("2000Q1", 5_252_000, 15_951_000),
            "gov_10q_ggnfa": ("2002Q1", 72_400, 114_500),
            "namq_10_gdp": ("1995Q1", 1_519_000, 4_939_000),
            "namq_10_pe": ("1995Q1", 424_900, 452_700),
        },
        hicp_path=(53.9, 104.0), hicp_from="1999-12", yearly_interest_path=(334_900, 356_400), gfs_early_path=(4_447_000, 5_100_000),
        payments_paths={
            ("CA", "CRE"): (276_000, 1_523_000), ("CA", "DEB"): (284_000, 1_424_000),
            ("GS", "CRE"): (219_000, 1_162_000), ("GS", "DEB"): (218_000, 1_031_000),
        },
        payments_from="1999Q1", months_from="2008-01", mortgage_bands=(), yield_history_path=(5.34, 4.2), convergence_from="2001-01",
    ),
    # Poland's, Czechia's, Hungary's and Romania's (batch 14.3), beside the euro area: the same shapes, each in its own money. Poland's
    # and Czechia's 10-year Eurostat's alone; Hungary's yields the ÁKK's by the day, Romania's its central bank's, the 10-year's months
    # Eurostat's before them (``ce_series``). Interest by the year from 1995 and by the quarter from 1999 in the first three, by the
    # quarter from 1995 in Romania, its levels' too, the local one 0 to 1999. Hungary's debt by the quarter from 1995, no year ends.
    "PL": _EuroSynthetic(
        key="pl", geo="PL", offset=1.5, yield_series="", yield_from="2001-01-01",
        cpi_series="POLCPIALLMINMEI", cpi_from="1989-01-01", cpi_last="2025-03-01", cpi_path=(6.0, 157.0),
        sector_shares={"S13": 1.0, "S1311": 0.995, "S1313": 0.05, "S1314": 0.01},
        eurostat_paths={
            "gov_10q_ggdebt": ("2000Q1", 268_900, 2_598_000),
            "gov_10q_ggnfa": ("1999Q1", 5_900, 27_200),
            "namq_10_gdp": ("1995Q1", 79_100, 1_044_000),
            "namq_10_pe": ("1995Q1", 38_268, 37_185),
        },
        hicp_path=(27.95, 104.3), yearly_interest_path=(19_360, 98_130), gfs_early_path=(164_000, 264_000),
        payments_paths={
            ("CA", "CRE"): (77_500, 564_100), ("CA", "DEB"): (91_700, 590_600),
            ("GS", "CRE"): (71_000, 523_700), ("GS", "DEB"): (77_500, 500_400),
        },
        payments_from="2004Q1", months_from="2004-01", mortgage_bands=("I", "F"), currency="PLN",
        yield_history_path=(10.43, 6.18), convergence_from="2001-01", years_before_quarters=True, overnight_from="1995-01",
    ),
    "CZ": _EuroSynthetic(
        key="cz", geo="CZ", offset=0.0, yield_series="", yield_from="2000-04-01",
        cpi_series="", cpi_last="", cpi_path=(0.0, 0.0),
        sector_shares={"S13": 1.0, "S1311": 1.01, "S1313": 0.024, "S1314": 0.001},
        eurostat_paths={
            "gov_10q_ggdebt": ("2000Q1", 348_800, 3_842_000),
            "gov_10q_ggnfa": ("1999Q1", 4_930, 30_470),
            "namq_10_gdp": ("1995Q1", 354_000, 2_288_000),
            "namq_10_pe": ("1995Q1", 10_332, 10_910),
        },
        hicp_path=(36.71, 102.1), yearly_interest_path=(15_900, 111_500), gfs_early_path=(216_600, 340_500),
        payments_paths={
            ("CA", "CRE"): (122_900, 1_678_600), ("CA", "DEB"): (111_800, 1_746_000),
            ("GS", "CRE"): (117_300, 1_509_400), ("GS", "DEB"): (107_000, 1_404_100),
        },
        payments_from="1993Q1", months_from="2004-01", mortgage_bands=("I", "O", "P", "F"), currency="CZK",
        yield_history_path=(6.34, 5.24), convergence_from="2000-04", years_before_quarters=True, overnight_from="1993-01",
    ),
    "HU": _EuroSynthetic(
        key="hu", geo="HU", offset=2.5, yield_series="", yield_from="1997-02-28",
        cpi_series="HUNCPIALLMINMEI", cpi_from="1980-01-01", cpi_last="2025-04-01", cpi_path=(2.975, 171.9),
        sector_shares={"S13": 1.0, "S1311": 1.007, "S1313": 0.0065, "S1314": 0.001},
        eurostat_paths={
            "gov_10q_ggdebt": ("1995Q1", 4_395_000, 67_864_000),
            "gov_10q_ggnfa": ("1999Q1", 194_500, 845_700),
            "namq_10_gdp": ("1995Q1", 1_262_000, 23_546_000),
            "namq_10_pe": ("1995Q1", 10_334, 9_456),
        },
        hicp_path=(16.85, 103.0), yearly_interest_path=(510_600, 3_306_600), gfs_early_path=(1.0, 1.0),
        payments_paths={
            ("CA", "CRE"): (475_100, 18_782_000), ("CA", "DEB"): (616_700, 18_903_000),
            ("GS", "CRE"): (423_600, 16_310_000), ("GS", "DEB"): (508_500, 15_547_000),
        },
        payments_from="1995Q1", months_from="2008-01", mortgage_bands=("I", "O", "P", "F"), currency="HUF", ecb_annual=False,
        years_before_quarters=True, overnight_from="1993-01",
        daily_yields={
            f"BENCHMARK.{tenor}": (years, "2020-05-20" if tenor == "20Y" else "2002-01-03", ()) for tenor, years in (
                ("3M", 0.25), ("6M", 0.5), ("12M", 1), ("3Y", 3), ("5Y", 5), ("10Y", 10), ("20Y", 20))
        },
        daily_source="akk",
    ),
    "RO": _EuroSynthetic(
        key="ro", geo="RO", offset=2.5, yield_series="", yield_from="2005-04-01",
        cpi_series="", cpi_last="", cpi_path=(0.0, 0.0),
        sector_shares={"S13": 1.0, "S1311": 1.011, "S1313": 0.026, "S1314": 0.001},
        eurostat_paths={
            "gov_10q_ggdebt": ("2000Q1", 13_510, 1_196_000),
            "gov_10q_ggnfa": ("1995Q1", 35, 16_280),
            "namq_10_gdp": ("1995Q1", 1_461, 587_400),
            "namq_10_pe": ("1995Q1", 22_712, 19_041),
        },
        hicp_path=(1.69, 110.5), yearly_interest_path=(170, 60_000), gfs_early_path=(503, 12_500),
        payments_paths={
            ("CA", "CRE"): (2_908, 209_600), ("CA", "DEB"): (3_310, 249_900),
            ("GS", "CRE"): (2_618, 183_600), ("GS", "DEB"): (3_100, 209_500),
        },
        payments_from="1999Q1", months_from="2007-01", mortgage_bands=("I", "F"), currency="RON", levels_by_quarter=True,
        yield_history_path=(6.75, 6.42), convergence_from="2005-04", overnight_from="1999-02", nothing_to={"S1313": "1999-Q4"},
        daily_yields={f"TSFZ_{tenor}": (years, "2011-01-10", ()) for tenor, years in (("6M", 0.5), ("12M", 1), ("3Y", 3), ("5Y", 5), ("10Y", 10))},
        daily_source="bnr",
    ),
}
# Each nation's FRED series, by code.
_EURO_YIELDS = {euro.yield_series: euro for euro in _EURO.values() if euro.yield_series}
# Each daily yield on BPstat (9.13), by series id: its nation, and its term, first day and gaps.
_BPSTAT_YIELDS = {series_id: (euro, term) for euro in _EURO.values() if euro.daily_source == "bpstat"
                  for series_id, term in euro.daily_yields.items()}
# Each daily yield on Webstat (9.14), by series key, as BPstat's.
_WEBSTAT_YIELDS = {key: (euro, term) for euro in _EURO.values() if euro.daily_source == "webstat"
                   for key, term in euro.daily_yields.items()}
# Each daily yield in the Banco de España's table (9.25), by series code, as BPstat's.
_BDE_YIELDS = {code: (euro, term) for euro in _EURO.values() if euro.daily_source == "bde"
               for code, term in euro.daily_yields.items()}
# Each daily yield of the Riksbank's (Sweden's, 14.3), by series, as BPstat's.
_RIKSBANK_YIELDS = {code: (euro, term) for euro in _EURO.values() if euro.daily_source == "riksbank"
                    for code, term in euro.daily_yields.items()}
# Hungary's and Romania's (14.3), by their baked files' names, as BPstat's.
_CE_YIELDS = {code: (euro, term) for euro in _EURO.values() if euro.daily_source in ("akk", "bnr")
              for code, term in euro.daily_yields.items()}
_EURO_CPIS = {euro.cpi_series: euro for euro in _EURO.values() if euro.cpi_series}

# Every FRED series ``fred`` answers.
# South Korea's monthly averages (batch 14.3, decision 260): the OECD's 10-year and call rate, each from its first month as
# a yield of so many years, a little above the U.S.'.
_KR_OFFSET = 0.9
_KR_RATES = {"IRLTLT01KRM156N": ("2000-10-01", 10), "IRSTCI01KRM156N": ("1991-01-01", 0)}
# India's (decision 264): the OECD's 10-year, and the IMF's rate of a government bond before it, stopped, each its first and
# last month, further above the U.S.'.
_IN_OFFSET = 3.0
_IN_RATES = {"INDIRLTLT01STM": ("2011-12-01", "2026-09-01"), "INTGSBINM193N": ("1960-01-01", "2017-05-01")}
# South Africa's (batch 14.3): the OECD's 10-year, further above the U.S.' still.
_ZA_OFFSET = 4.5
_ZA_RATES = {"IRLTLT01ZAM156N": "1957-01-01"}
# New Zealand's (batch 14.3): the OECD's 10-year, a little above the U.S.', the month it lacks among them.
_NZ_OFFSET = 1.0
_NZ_RATES = {"IRLTLT01NZM156N": ("1970-01-01", "1979-09-01")}
# Iceland's (batch 14.3): the OECD's "2 to 9-Year" and overnight rates, each its first and last month and its term; and the yield of
# its index-linked bonds, the OECD's copy (stopped) and the IMF's, one path (``_is_real``).
_IS_OFFSET = 4.0
_IS_RATES = {"IRLTMT01ISM156N": ("1993-11-01", "2022-08-01", 5), "IRSTCI01ISM156N": ("1998-06-01", "2026-09-01", 0)}
_IS_REAL_COPY = "IRLTLT01ISM156N"
_FRED_IDS = (
    "FEDFUNDS", "DFEDTAR", "DFEDTARL", "DFEDTARU", "MORTGAGE30US", "MORTGAGE15US", "CPIAUCNS", "CPIAUCSL", *_GROWTH, *_DAILY_START, *_FX, *_KR_RATES, *_IN_RATES, *_ZA_RATES, *_NZ_RATES, *_IS_RATES, _IS_REAL_COPY, "IRLTLT01CHM156N",
    *_PAYMENTS, "BOPBCA",
    *(code for euro in _EURO.values() for code in (euro.cpi_series, euro.yield_series) if code),
)


def _is_real(months: pd.DatetimeIndex) -> np.ndarray:
    """The yield of Iceland's index-linked bonds on ``months`` (batch 14.3), the same whichever are asked for: its 10-year's path less 5 points, below zero at its lowest."""
    whole = pd.date_range("1992-01-01", "2026-12-01", freq="MS")
    return np.round(pd.Series(_yield_path("ISL real", whole, 10, _IS_OFFSET) - 5.0, index=whole).reindex(months).to_numpy(), 4)


def fred(series_id: str) -> pd.DataFrame:
    """Return one FRED series as ``http.fetch_fred_csv`` returns it: ``DATE`` and the series' values.

    Whole, whatever date it is asked from (a key ``("fred", ID, SINCE)``,
    batch 19.2), as the Bank of England's and Valet's are: the program cuts
    what it asked for.
    """
    if series_id == "FEDFUNDS":
        # The effective rate's monthly average (batch 9.1).
        dates = pd.date_range("1954-07-01", "2026-09-01", freq="MS")
        values = np.round(np.maximum(_anchors(_SHORT, dates), 0.04), 2)
    elif series_id in ("DFEDTAR", "DFEDTARL", "DFEDTARU"):
        # The target, every calendar day, then its range a quarter point wide.
        first, last = ("1982-09-27", "2008-12-15") if series_id == "DFEDTAR" else ("2008-12-16", "2026-09-30")
        dates = pd.date_range(first, last, freq="D")
        values = _quarter_points(_anchors(_SHORT, dates)) + (0.25 if series_id == "DFEDTARU" else 0.0)
    elif series_id == "CPIAUCNS":
        # The consumer price index (batch 13.1), monthly from 1913, three decimals as FRED gives it.
        dates = pd.date_range("1913-01-01", "2026-09-01", freq="MS")
        values = np.round(_growth(dates, 9.8, 337.0, series_id), 3)
    elif series_id == "CPIAUCSL":
        # The same index seasonally adjusted (batch 13.4), monthly from 1947.
        dates = pd.date_range("1947-01-01", "2026-09-01", freq="MS")
        values = np.round(_growth(dates, 21.5, 336.3, series_id), 3)
    elif series_id in _EURO_YIELDS:
        # A euro-area nation's 10-year (batch 14.3): the OECD's monthly average, each month's first day.
        euro = _EURO_YIELDS[series_id]
        dates = pd.date_range(euro.yield_from, "2026-09-01", freq="MS")
        values = _yield_path(series_id, dates, 10, euro.offset)
    elif series_id in _KR_RATES:
        start, years = _KR_RATES[series_id]
        dates = pd.date_range(start, "2026-09-01", freq="MS")
        values = _yield_path(series_id, dates, years, _KR_OFFSET)
    elif series_id in _IN_RATES:
        dates = pd.date_range(*_IN_RATES[series_id], freq="MS")
        values = _yield_path(series_id, dates, 10, _IN_OFFSET)
    elif series_id in _ZA_RATES:
        dates = pd.date_range(_ZA_RATES[series_id], "2026-09-01", freq="MS")
        values = _yield_path(series_id, dates, 10, _ZA_OFFSET)
    elif series_id in _NZ_RATES:
        start, lacking = _NZ_RATES[series_id]
        dates = pd.date_range(start, "2026-09-01", freq="MS")
        values = np.where(dates == lacking, np.nan, _yield_path(series_id, dates, 10, _NZ_OFFSET))
    elif series_id in _IS_RATES:
        start, end, years = _IS_RATES[series_id]
        dates = pd.date_range(start, end, freq="MS")
        values = _yield_path(series_id, dates, years, _IS_OFFSET)
    elif series_id == _IS_REAL_COPY:
        dates = pd.date_range("1992-01-01", "2022-08-01", freq="MS")
        values = _is_real(dates)
    elif series_id == "IRLTLT01CHM156N":
        # Switzerland's 10-year by the month (batch 14.3), the OECD's, on the path of its bank's days (``_ch_yield``).
        dates = pd.date_range("1955-01-01", "2026-08-01", freq="MS")
        values = _ch_yield(10, dates)
    elif series_id in _EURO_CPIS:
        # A euro-area nation's national consumer price index (batch 14.3's third stage), 2015 = 100, from 1955-01, or its
        # own first month, to its stop, as many decimals as FRED gives it.
        euro = _EURO_CPIS[series_id]
        dates = pd.date_range(euro.cpi_from, euro.cpi_last, freq="MS")
        values = _growth(dates, *euro.cpi_path, series_id)
    elif series_id in _GROWTH:
        start, freq, first, last = _GROWTH[series_id]
        end = _GROWTH_ENDS.get(series_id, "2026-07-01" if freq == "QS" else "2025-01-01")
        dates = pd.date_range(start, end, freq=freq)
        values = np.round(_growth(dates, first, last, series_id), 1)
    elif series_id in _PAYMENTS:
        start, end, first, last, sign = _PAYMENTS[series_id]
        dates = pd.date_range(start, end, freq="MS" if series_id.startswith("BOPT") else "QS")
        values = sign * np.round(_growth(dates, first, last, series_id), 3 if first < 1_000 else 0)
    elif series_id == "BOPBCA":
        credits, debits = (fred(code).set_index("DATE")[code] for code in ("BOPX", "BOPM"))
        dates, values = credits.index, np.round((credits + debits - 1.0).to_numpy(), 3)
    elif series_id in _FX:
        start, end, freq, first, last = _FX[series_id]
        dates = pd.bdate_range(start, end) if freq == "B" else pd.date_range(start, end, freq=freq)
        values = np.round(_growth(dates, first, last, series_id), 4)
    elif series_id in _DAILY_START or series_id.startswith("MORTGAGE"):
        if series_id.startswith("MORTGAGE"):
            start = "1971-04-02" if series_id == "MORTGAGE30US" else "1991-08-30"
            dates = pd.date_range(start, "2026-10-01", freq="W-THU")
            margin = 1.7 if series_id == "MORTGAGE30US" else 1.0
            values = _yield_path(series_id, dates, 10) + margin
        else:
            dates = pd.bdate_range(_DAILY_START[series_id], "2026-09-30")
            if series_id == "DFF":
                values = np.round(np.maximum(_anchors(_SHORT, dates) + _noise("DFF", len(dates), 0.01), 0.04), 2)
            elif series_id == "DPRIME":
                # The banks' prime loan rate (batch 9.4): by convention the policy rate plus 3 points.
                values = np.round(np.maximum(_anchors(_SHORT, dates), 0.0) + 3.0, 2)
            elif series_id in ("T10Y2Y", "T10Y3M"):
                other = "DGS2" if series_id == "T10Y2Y" else "DGS3MO"
                ten, short = fred("DGS10").set_index("DATE")["DGS10"], fred(other).set_index("DATE")[other]
                both = (ten - short).dropna()
                both = both.loc[both.index >= dates[0]]
                dates, values = both.index, np.round(both.to_numpy(), 2)
            else:
                values = _yield_path(series_id, dates, _TENOR_YEARS[series_id], _REAL_OFFSET if series_id.startswith("DFII") else 0.0)
    else:
        raise KeyError(f"no synthetic FRED series {series_id}")
    return pd.DataFrame({"DATE": dates, series_id: np.asarray(values, dtype=float)})


def _response(content: bytes) -> requests.Response:
    """A successful Response with ``content`` as its body, as ``http.canadian_get`` returns one."""
    response = requests.Response()
    response._content = content
    response.status_code = 200
    response.encoding = "utf-8"
    return response


def _valet_csv(columns: dict[str, np.ndarray], dates: pd.DatetimeIndex) -> bytes:
    """A Valet CSV: a metadata block, then "date" and one column per series (``http.parse_boc_csv``)."""
    lines = ['"TERMS AND CONDITIONS"', '"https://www.bankofcanada.ca/terms/"', "", '"SERIES"', "", '"OBSERVATIONS"']
    lines.append(",".join(['"date"'] + [f'"{name}"' for name in columns]))
    for i, day in enumerate(dates):
        lines.append(",".join([f'"{day:%Y-%m-%d}"'] + [("" if np.isnan(v[i]) else f'"{v[i]:.2f}"') for v in columns.values()]))
    return "\n".join(lines).encode()


# Canadian yields run this far above the U.S. ones. Valet series: code ->
# (first day, frequency, term in years for the yield shape (0: the short rate
# itself, a policy rate), margin above that yield).
_CDN_OFFSET = 0.3
_VALET_SERIES = {
    "V80691303": ("2000-12-01", "B", 0.25, 0.0),
    "TB.CDN.90D.MID": ("2001-01-02", "B", 0.25, 0.0),
    "TB.CDN.30D.MID": ("2001-01-02", "B", 1 / 12, 0.0),
    "TB.CDN.180D.MID": ("2001-01-02", "B", 0.5, 0.0),
    "TB.CDN.1Y.MID": ("2001-01-02", "B", 1, 0.0),
    "V122530": ("1935-03-01", "MS", 0.0, 0.25),
    # Batch 9.1: the weekly Bank Rate and the daily overnight target, in
    # quarter points (``valet``), the target a quarter point below.
    "V80691310": ("1980-01-02", "W-WED", 0.0, 0.25),
    "CBC20210": ("2001-01-01", "B", 0.0, 0.0),
    "AVG.INTWO": ("1997-01-02", "B", 0.0, 0.0),
    "V80691335": ("1975-01-01", "W-WED", 10, 2.4),
    "V80691334": ("1980-01-02", "W-WED", 3, 2.6),
    "V80691333": ("1980-01-02", "W-WED", 1, 2.7),
    "BROKER_AVERAGE_5YR_VRM": ("2011-01-05", "W-WED", 0.25, 0.9),
    "V80691311": ("1975-01-01", "W-WED", 0.0, 2.2),
}


def valet(url: str, params: tuple) -> bytes:
    """Return a Valet response body: the benchmark-yield group, or one series, whole whatever its ``start_date``.

    Whole: each series' noise is drawn day by day from its first date, so an
    answer cut at a later date would give other values on the same days. As
    the Bank of England's (``iadb``), the program cuts what it asked for
    (batch 19.2). The starts the program asked for before then (2000-12-01
    for the group and the bills, 1900-01-01 for the rates) precede or equal
    each synthetic series' first day, so its earlier answers are unchanged.
    """
    del params  # every answer whole (above)
    if "group/bond_yields_benchmark" in url:
        dates = pd.bdate_range("2000-12-01", "2026-08-31")
        columns = {
            code: _yield_path("cdn" + code, dates, years, _CDN_OFFSET)
            for code, years in (
                ("BD.CDN.2YR.DQ.YLD", 2), ("BD.CDN.3YR.DQ.YLD", 3), ("BD.CDN.5YR.DQ.YLD", 5), ("BD.CDN.7YR.DQ.YLD", 7),
                ("BD.CDN.10YR.DQ.YLD", 10), ("BD.CDN.LONG.DQ.YLD", 30),
            )
        }
        columns["BD.CDN.RRB.DQ.YLD"] = _yield_path("cdnBD.CDN.RRB.DQ.YLD", dates, 30, _CDN_OFFSET + _REAL_OFFSET)
        return _valet_csv(columns, dates)
    code = url.rstrip("/").split("/")[-2]
    first, freq, years, margin = _VALET_SERIES[code]
    dates = pd.bdate_range(first, "2026-08-31") if freq == "B" else pd.date_range(first, "2026-08-31", freq=freq)
    if code in ("V80691310", "CBC20210"):
        values = _quarter_points(_anchors(_SHORT, dates) + _CDN_OFFSET - 0.4) + margin
    elif years == 0:
        values = np.round(np.maximum(_anchors(_SHORT, dates) + _CDN_OFFSET - 0.4, 0.25) + margin, 2)
    else:
        values = _yield_path("cdn" + code, dates, years, _CDN_OFFSET) + margin
    return _valet_csv({code: values}, dates)


def _zip(table_id: str, frame: pd.DataFrame) -> bytes:
    """A StatCan table ZIP: the data CSV and a metadata CSV (``cdn_data.statcan_zip_table_with_metadata``)."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(f"{table_id}.csv", frame.to_csv(index=False))
        archive.writestr(f"{table_id}_MetaData.csv", "Cube Title\nsynthetic\n")
    return buffer.getvalue()


# The vector of each series of the synthetic tables that the program reads: the real ones
# (cdn_data.STATCAN_SERIES_READ, measured 2026-10-22), so that a selection by the table's labels
# finds the vector declared, as in the real tables (19.2's Statistics Canada stage). A series not
# read gets a made-up vector from 900000001 on. Each table also has its unit and scale (UOM,
# SCALAR_FACTOR, SCALAR_ID), as the real ones.
_STATCAN_GFS_VECTORS = {
    ("Consolidated government", "Interest"): "v52531011",
    ("Federal government", "Interest"): "v52531068",
    ("Federal government", "Special drawing rights (SDRs), liabilities"): "v1563966091",
    ("Federal government", "Currency and deposits, liabilities"): "v52531103",
    ("Federal government", "Debt securities, liabilities"): "v52531104",
    ("Federal government", "Loans, liabilities"): "v52531105",
    ("Federal government", "Insurance and pension schemes, liabilities"): "v52531107",
    ("Federal government", "Other accounts payable, liabilities"): "v52531108",
    ("Provincial and territorial government", "Interest"): "v52531125",
    ("Provincial and territorial government", "Special drawing rights (SDRs), liabilities"): "v1563966095",
    ("Provincial and territorial government", "Currency and deposits, liabilities"): "v52531160",
    ("Provincial and territorial government", "Debt securities, liabilities"): "v52531161",
    ("Provincial and territorial government", "Loans, liabilities"): "v52531162",
    ("Provincial and territorial government", "Insurance and pension schemes, liabilities"): "v52531164",
    ("Provincial and territorial government", "Other accounts payable, liabilities"): "v52531165",
    ("Local government", "Interest"): "v52531182",
    ("Local government", "Special drawing rights (SDRs), liabilities"): "v1563966099",
    ("Local government", "Currency and deposits, liabilities"): "v52531217",
    ("Local government", "Debt securities, liabilities"): "v52531218",
    ("Local government", "Loans, liabilities"): "v52531219",
    ("Local government", "Insurance and pension schemes, liabilities"): "v52531221",
    ("Local government", "Other accounts payable, liabilities"): "v52531222",
}
# The balance of payments' (batch 23): table -> (its quarters, {(side, account): (vector, first, last value)}),
# millions a quarter, the real vectors (config.STATCAN_CDN_PAYMENTS_VECTORS). The archived 36-10-0047 is
# baked into cdn_archive_data and asked for by nothing synthetic (Terry, 2026-11-11).
_STATCAN_PAYMENTS = {
    "36100018": (("1981-01-01", "2026-04-01"), {
        ("Receipts, seasonally adjusted", "Total current account"): ("v61915244", 26_400, 330_000),
        ("Payments, seasonally adjusted", "Total current account"): ("v61915273", 30_000, 338_000),
        ("Receipts, seasonally adjusted", "Goods and services"): ("v61915245", 23_700, 270_000),
        ("Payments, seasonally adjusted", "Goods and services"): ("v61915274", 23_000, 276_000),
    }),
}
_MILLIONS = {"UOM": "Dollars", "SCALAR_FACTOR": "millions", "SCALAR_ID": 6}
_UNITS = {"SCALAR_FACTOR": "units", "SCALAR_ID": 0}
# Canada's trade each month (batch 43.3c): goods on a balance of payments basis (12-10-0011, from 1997) and total
# services (12-10-0144, from 2007), millions a month, to 2026-09, a quarter past the balance of payments; each line
# (exports, imports) about a third of the quarterly "Goods and services" at its end.
_STATCAN_MONTHLY_TRADE = {
    "12100011": ("1997-01-01", {"v87008955": (16_000, 72_000), "v87008839": (15_000, 74_000)}),
    "12100144": ("2007-01-01", {"v1105277795": (5_500, 18_000), "v1105277805": (7_000, 18_500)}),
}
# The tables the WDS's answers are drawn from (``statcan_wds``); the Real Return Bonds' 10-10-0122, asked of the
# WDS only by the bake's fallback (9.15), its vector in no other table; the monthly trade's, asked of the WDS alone.
_STATCAN_TABLES = ("36100467", "36100104", "10100015", "17100009", "34100145", "18100004", "18100006", *_STATCAN_PAYMENTS, "10100122",
                   *_STATCAN_MONTHLY_TRADE)


def statcan(table_id: str) -> bytes:
    """Return a StatCan table ZIP with the columns and members the program selects on (millions; persons; percent)."""
    quarters = pd.date_range("1990-01-01", "2026-04-01", freq="QS")
    ref = [f"{d:%Y-%m}" for d in quarters]
    if table_id == "36100467":
        values = _growth(quarters, 780_000, 3_600_000, "cdn_debt")
        frame = pd.DataFrame({"REF_DATE": ref, "GEO": "Canada", "Estimates": "Debt", **_MILLIONS, "VECTOR": "v111463452",
                              "VALUE": np.round(values, 0)})
        other = frame.assign(Estimates="Gross debt to GDP", UOM="Percent", **_UNITS, VECTOR="v900000001", VALUE=60.0)
        # Its debt securities, as counted in it and at market value (batch 54.55).
        held = "Financial liabilities, securities other than shares"
        securities = frame.assign(Estimates=held, VECTOR="v111463458", VALUE=np.round(values * 0.70, 0))
        priced = frame.assign(Estimates=f"{held}, market value", VECTOR="v111463459", VALUE=np.round(values * 0.70 * (1 + 0.1 * np.sin(np.arange(len(values)) / 9)), 0))
        return _zip(table_id, pd.concat([frame, securities, priced, other]))
    if table_id == "36100104":
        q = pd.date_range("1961-01-01", "2026-04-01", freq="QS")
        values = _growth(q, 42_000, 3_150_000, "cdn_gdp")
        frame = pd.DataFrame({
            "REF_DATE": [f"{d:%Y-%m}" for d in q], "GEO": "Canada",
            "Prices": "Current prices", "Seasonal adjustment": "Seasonally adjusted at annual rates",
            "Estimates": "Gross domestic product at market prices", **_MILLIONS, "VECTOR": "v62305783", "VALUE": np.round(values, 0),
        })
        return _zip(table_id, frame)
    if table_id == "10100015":
        rows = []
        sectors = {
            "Consolidated government": 1.0, "Federal government": 0.5,
            "Provincial and territorial government": 0.42, "Local government": 0.08,
        }
        items = {
            "Interest": (11_000, 21_000),
            "Debt securities, liabilities": (500_000, 2_400_000),
            "Loans, liabilities": (60_000, 250_000),
            "Currency and deposits, liabilities": (20_000, 60_000),
            "Special drawing rights (SDRs), liabilities": (1_000, 20_000),
            "Insurance and pension schemes, liabilities": (100_000, 500_000),
            "Other accounts payable, liabilities": (40_000, 200_000),
        }
        made_up = itertools.count(900000002)
        for sector, share in sectors.items():
            for item, (first, last) in items.items():
                values = _growth(quarters, first * share, last * share, sector + item)
                rows.append(pd.DataFrame({
                    "REF_DATE": ref, "GEO": "Canada", "Government sectors": sector,
                    "Statement of government operations and balance sheet": item, **_MILLIONS,
                    "VECTOR": _STATCAN_GFS_VECTORS.get((sector, item)) or f"v{next(made_up)}", "VALUE": np.round(values, 0),
                }))
        return _zip(table_id, pd.concat(rows))
    if table_id == "17100009":
        q = pd.date_range("1946-01-01", "2026-07-01", freq="QS")
        values = _growth(q, 12_000_000, 41_700_000, "cdn_pop")
        frame = pd.DataFrame({"REF_DATE": [f"{d:%Y-%m}" for d in q], "GEO": "Canada", "UOM": "Persons", **_UNITS, "VECTOR": "v1",
                              "VALUE": np.round(values, 0)})
        return _zip(table_id, frame)
    if table_id == "34100145":
        months = pd.date_range("1951-01-01", "2026-08-01", freq="MS")
        values = _yield_path("cdn_mortgage5", months, 10, _CDN_OFFSET) + 2.0
        frame = pd.DataFrame({
            "REF_DATE": [f"{d:%Y-%m}" for d in months], "GEO": "Canada", "DGUID": "2016A000011124",
            "UOM": "Percent", **_UNITS, "VECTOR": "v733833", "VALUE": values,
        })
        return _zip(table_id, frame)
    if table_id == "18100004":
        # The consumer price index (batch 13.1), monthly from 1914, 2002 = 100, to a tenth.
        months = pd.date_range("1914-01-01", "2026-09-01", freq="MS")
        values = _growth(months, 6.0, 170.0, "cdn_cpi")
        frame = pd.DataFrame({
            "REF_DATE": [f"{d:%Y-%m}" for d in months], "GEO": "Canada", "Products and product groups": "All-items",
            "UOM": "2002=100", **_UNITS, "VECTOR": "v41690973", "VALUE": np.round(values, 1),
        })
        return _zip(table_id, frame)
    if table_id == "18100006":
        # The same index seasonally adjusted (batch 13.4), monthly from 1992.
        months = pd.date_range("1992-01-01", "2026-09-01", freq="MS")
        values = _growth(months, 84.0, 170.0, "cdn_cpi_sa")
        frame = pd.DataFrame({
            "REF_DATE": [f"{d:%Y-%m}" for d in months], "GEO": "Canada", "Products and product groups": "All-items",
            "UOM": "2002=100", **_UNITS, "VECTOR": "v41690914", "VALUE": np.round(values, 1),
        })
        return _zip(table_id, frame)
    if table_id == "10100122":
        # The Real Return Bonds' long-term yield (batch 13.3), monthly from 1991-11, its months before that blank.
        months = pd.date_range("1962-01-01", "2026-09-01", freq="MS")
        values = _yield_path("cdn_rrb", months, 30, _CDN_OFFSET + _REAL_OFFSET)
        frame = pd.DataFrame({
            "REF_DATE": [f"{d:%Y-%m}" for d in months], "GEO": "Canada", "Rates": "Real return bonds, long-term",
            "UOM": "Percent", **_UNITS, "VECTOR": "v122553", "VALUE": np.where(months >= pd.Timestamp("1991-11-01"), values, np.nan),
        })
        return _zip(table_id, frame)
    if table_id in _STATCAN_PAYMENTS:
        # The balance of payments (batch 23): 36-10-0018 from 1981.
        (first, last), lines = _STATCAN_PAYMENTS[table_id]
        q = pd.date_range(first, last, freq="QS")
        rows = [
            pd.DataFrame({
                "REF_DATE": [f"{d:%Y-%m}" for d in q], "GEO": "Canada", "Receipts, payments and balances": side,
                "Current account": account, **_MILLIONS, "VECTOR": vector, "VALUE": np.round(_growth(q, low, high, table_id + vector), 0),
            })
            for (side, account), (vector, low, high) in lines.items()
        ]
        return _zip(table_id, pd.concat(rows))
    if table_id in _STATCAN_MONTHLY_TRADE:
        first, lines = _STATCAN_MONTHLY_TRADE[table_id]
        months = pd.date_range(first, "2026-09-01", freq="MS")
        rows = [
            pd.DataFrame({"REF_DATE": [f"{d:%Y-%m}" for d in months], "GEO": "Canada", **_MILLIONS, "VECTOR": vector,
                          "VALUE": np.round(_growth(months, low, high, table_id + vector), 0)})
            for vector, (low, high) in lines.items()
        ]
        return _zip(table_id, pd.concat(rows))
    raise KeyError(f"no synthetic StatCan table {table_id}")


def _statcan_rows(vector: str) -> pd.DataFrame:
    """The rows of one vector in the synthetic tables, as the table's CSV gives them."""
    for table_id in _STATCAN_TABLES:
        with zipfile.ZipFile(io.BytesIO(statcan(table_id))) as archive:
            table = pd.read_csv(io.BytesIO(archive.read(f"{table_id}.csv")), low_memory=False)
        rows = table.loc[table["VECTOR"].eq(vector)]
        if not rows.empty:
            return rows
    raise KeyError(f"no synthetic StatCan vector {vector}")


def statcan_wds(params: tuple) -> bytes:
    """Return a WDS answer to getDataFromVectorByReferencePeriodRange: each vector asked, whole whatever its start (the program trims).

    In WDS's own form (``cdn_data._statcan_wds_range``): a list of {"status", "object"}, each object
    with its vectorId and vectorDataPoint list (refPer, value, scalarFactorCode, ...).
    """
    asked = dict(params)["vectorIds"].replace('"', "").split(",")
    answer = []
    for vector_id in asked:
        rows = _statcan_rows(f"v{vector_id}")
        points = [
            {"refPer": ref if len(ref) > 7 else f"{ref}-01", "value": float(value), "decimals": 0,
             "scalarFactorCode": int(scale), "symbolCode": 0, "statusCode": 0}
            for ref, value, scale in zip(rows["REF_DATE"].astype(str), rows["VALUE"], rows["SCALAR_ID"])
        ]
        answer.append({"status": "SUCCESS", "object": {"vectorId": int(vector_id), "vectorDataPoint": points}})
    return json.dumps(answer).encode()


# The UK (batch 3): gilt yields run this far above the U.S. ones; the Bank
# of England's database series: code -> (first day, "B" daily or "ME" month
# end, term in years (0: the short rate, Bank Rate), margin above it).
_UK_OFFSET = 0.6
_IADB_SERIES = {
    "IUDBEDR": ("1975-01-02", "B", 0, 0.25),
    "IUDSOIA": ("1997-01-02", "B", 0, 0.2),  # SONIA (batch 9.1), just under Bank Rate
    "IUMBV34": ("1995-01-31", "ME", 2, 1.2),
    "IUMBV37": ("1995-01-31", "ME", 3, 1.25),
    "IUMBV42": ("1995-01-31", "ME", 5, 1.3),
    "IUMTLMV": ("1995-01-31", "ME", 0, 3.0),
    "IUMAJNB": ("1975-01-31", "ME", 0, -0.1),  # the Treasury bills' discount (50.4), to 2017-06 (``iadb``)
}
# ONS series: CDID -> (unit as its description gives it, first period,
# "stock" or "flow", first and last value in that unit, and whether it has
# months). Flows are per quarter; stocks at the period's end.
_ONS_SERIES = {
    "BKPX": ("m", "1975-01-01", "stock", 53_670, 3_195_774, True),
    "BKPW": ("m", "1975-01-01", "stock", 41_319, 3_181_031, True),
    "MDYT": ("", "1966-01-01", "stock", 7_832, 138_883, False),
    "HF6W": ("bn", "1975-01-01", "stock", 52.1, 2_985.5, True),
    "NMYX": ("m", "1946-01-01", "flow", 135, 33_518, False),
    "NMFX": ("m", "1946-01-01", "flow", 124, 33_146, False),
    "NUGW": ("m", "1946-01-01", "flow", 11, 372, False),
    "YBHA": ("m", "1955-01-01", "flow", 4_645, 787_197, False),
    "EBAQ": (",000", "1955-01-01", "stock", 50_901, 69_628, False),
    # The CPI's 12-month rate (batch 13.1): a rate in percent, months only (``ons``).
    "D7G7": ("%", "1989-01-01", "rate", 2.5, 2.5, True),
    # The CPI's index (batch 13.2), 2015 = 100, monthly from 1988 (``ons``).
    "D7BT": ("Index, base year = 100", "1988-01-01", "stock", 48.4, 144.1, True),
    # The balance of payments (batch 23): the current account's credits and debits, exports and imports, £m a quarter.
    "HBON": ("m", "1955-01-01", "flow", 1_200, 362_755, False),
    "HBOO": ("m", "1955-01-01", "flow", 1_150, 382_687, False),
    "IKBH": ("m", "1955-01-01", "flow", 900, 244_417, False),
    "IKBI": ("m", "1955-01-01", "flow", 950, 257_191, False),
}


def iadb(params: tuple) -> bytes:
    """A Bank of England database CSV (``CSVF=TN``): DATE, then the series asked for, dates "01 Sep 2026"."""
    code = dict(params)["SeriesCodes"]
    first, freq, years, margin = _IADB_SERIES[code]
    dates = pd.bdate_range(first, "2026-10-02") if freq == "B" else pd.date_range(first, "2017-06-30" if code == "IUMAJNB" else "2026-08-31", freq="ME")
    if years == 0:
        values = np.round(np.maximum(_anchors(_SHORT, dates) + _UK_OFFSET - 0.5, 0.1) + margin, 2)
    else:
        values = np.round(_yield_path("uk" + code, dates, years, _UK_OFFSET) + margin, 4)
    lines = [f"DATE,{code}"] + [f"{day:%d %b %Y},{value:g}" for day, value in zip(dates, values)]
    return "\n".join(lines).encode()


# The Bank of England's real spot curve (batch 13.3): years -> its first day,
# and the span with none from (its 20-year's gap, as the Bank's has one).
_UK_REAL_YEARS = {5: "1985-01-02", 7: "1985-01-02", 10: "1985-01-02", 20: "1986-06-09", 30: "2016-01-04"}
_UK_REAL_GAP = ("1988-10-05", "1992-04-29")


def uk_real_curve() -> pd.DataFrame:
    """The real spot curve, a date-indexed column per ``years``, to the last day the synthetic Bank of England has."""
    dates = pd.bdate_range("1985-01-02", "2026-10-02")
    frame = pd.DataFrame(index=dates)
    for years, first in _UK_REAL_YEARS.items():
        frame[years] = np.where(dates >= pd.Timestamp(first), _yield_path(f"ukreal{years}", dates, years, _UK_OFFSET + _REAL_OFFSET), np.nan)
    frame.loc[_UK_REAL_GAP[0] : _UK_REAL_GAP[1], 20] = np.nan
    return frame


@functools.cache
def uk_nominal_curve() -> pd.DataFrame:
    """The nominal spot curve (50.4), a date-indexed column a half-year to 30: each year's path, the halves between two; past 25 years from 2016 alone, as the Bank's is, and blank at the half-year on Fridays."""
    dates = pd.bdate_range("1979-01-02", "2026-10-02")
    years = np.arange(0.5, 30.5, 0.5)
    ends = {year: _yield_path(f"uknom{year}", dates, year, _UK_OFFSET) for year in (1, 2, 3, 5, 7, 10, 20, 30)}
    table = np.column_stack(list(ends.values()))
    values = np.array([np.interp(years, list(ends), row) for row in table])
    frame = pd.DataFrame(np.round(values, 6), index=dates, columns=years)
    frame.loc[frame.index < "2016-01-04", frame.columns > 25] = np.nan
    frame.loc[frame.index.weekday == 4, 0.5] = np.nan
    return frame


def uk_swap_curve() -> pd.DataFrame:
    """The curve of overnight index swaps (50.4), a date-indexed column a month to 6: a little over the short rate."""
    dates = pd.bdate_range("2009-01-02", "2026-10-02")
    short = np.maximum(_anchors(_SHORT, dates) + _UK_OFFSET - 0.5, 0.1)
    return pd.DataFrame({float(month): np.round(short + 0.01 * month, 6) for month in range(1, 7)}, index=dates)


# Each curve's workbooks (``uk_curves.CURVES``): how their names begin -> the curve, and the archive that holds it.
_UK_CURVES = {"GLC Real": (uk_real_curve, "glcrealddata"), "GLC Nominal": (uk_nominal_curve, "glcnominalddata"), "OIS": (uk_swap_curve, "oisddata")}


def _uk_curve_zip(url: str) -> bytes:
    """One of the Bank's yield-curve zips: a workbook for each curve it holds, its sheet of the spot curve (``uk_curves.parse_curve``).

    An archive holds its curve's days to the bake's end, the current month's file
    every curve's after it: so the join gives the whole answer, as for the others.
    """
    import openpyxl

    latest = "latest-yield-curve-data" in url
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, (curve, address) in _UK_CURVES.items():
            if not latest and address not in url:
                continue
            frame = curve()
            frame = frame.loc[frame.index > SYNTHETIC_BAKE_END] if latest else frame.loc[frame.index <= SYNTHETIC_BAKE_END]
            book = openpyxl.Workbook(write_only=True)
            if name == "OIS":  # by months, on the short end's sheet, beside a spot curve by years
                book.create_sheet("4. spot curve").append(["years:", *(each / 2 for each in range(1, 11))])
            sheet = book.create_sheet("3. spot, short end" if name == "OIS" else "4. spot curve")
            real = name == "GLC Real"
            sheet.append(["years:", *([2.5, *frame.columns, 40] if real else frame.columns)])
            for day, row in frame.iterrows():
                cells = [None if np.isnan(value) else float(value) for value in row]
                sheet.append([day.to_pydatetime(), *([None, *cells, None] if real else cells)])
            workbook = io.BytesIO()
            book.save(workbook)
            archive.writestr(f"{name} daily data {'current month' if latest else '_1979 to present'}.xlsx", workbook.getvalue())
    return buffer.getvalue()


def ons(cdid: str) -> bytes:
    """An ONS time series's JSON: its description (with the unit) and lists of months, quarters and years."""
    unit, first, kind, low, high, has_months = _ONS_SERIES[cdid]
    if kind == "rate":
        # Months only, to a tenth, wandering around ``low``, as D7G7 is given.
        months = pd.date_range(first, "2026-09-01", freq="MS")
        rates = np.round(low + _noise("uk" + cdid, len(months), 0.3), 1)
        return json.dumps({
            "description": {"title": f"synthetic {cdid}", "unit": unit, "cdid": cdid},
            "months": [{"date": f"{d.year} {d:%b}".upper(), "value": f"{v:.1f}", "label": ""} for d, v in zip(months, rates)],
            "quarters": [],
            "years": [],
        }).encode()
    quarters = pd.date_range(first, "2026-04-01", freq="QS")
    values = _growth(quarters, low, high, "uk" + cdid)

    def row(date: str, value: float) -> dict:
        return {"date": date, "value": f"{value:.1f}" if unit == "bn" else f"{value:.0f}", "label": date}

    data = {
        "description": {"title": f"synthetic {cdid}", "unit": unit, "cdid": cdid},
        "quarters": [row(f"{d.year} Q{d.quarter}", v) for d, v in zip(quarters, values)],
        "months": [],
        "years": [],
    }
    if has_months:
        months = pd.date_range(first, "2026-08-01", freq="MS")
        monthly = _growth(months, low, high * 1.004, "ukm" + cdid)
        data["months"] = [row(f"{d.year} {d:%b}".upper(), v) for d, v in zip(months, monthly)]
    return json.dumps(data).encode()


# Germany (batch 4): Bund yields run this far below the U.S. ones. The
# Bundesbank's term structure: term code -> (years, first month of the
# end-of-month series, first day of the daily one).
_DE_OFFSET = -1.2
_BUNDESBANK_TERMS = {
    "R01XX": (1, "1972-09", "1997-08-01"), "R02XX": (2, "1972-09", "1997-08-01"), "R03XX": (3, "1972-09", "1997-08-01"),
    "R05XX": (5, "1972-09", "1997-08-01"), "R07XX": (7, "1972-09", "1997-08-01"), "R10XX": (10, "1972-09", "1997-08-01"),
    "R15XX": (15, "1986-06", "1997-08-01"), "R20XX": (20, "1986-06", "1997-08-01"), "R30XX": (30, "2000-01", "2000-08-01"),
}
# The balance of payments' monthly items (batch 23), millions of euros a month: (side, item) -> first and
# last month's level, near the Bundesbank's own (measured 2026-11-11).
_DE_PAYMENTS_LEVELS = {
    ("C", "G"): (4_600, 106_000), ("C", "S"): (860, 37_000), ("C", "IN1"): (590, 21_000), ("C", "IN2"): (100, 5_200),
    ("D", "G"): (3_900, 93_000), ("D", "S"): (1_170, 48_000), ("D", "IN1"): (340, 12_000), ("D", "IN2"): (520, 9_500),
}
# The inflation-linked Federal bonds' real yields (batch 13.3): ISIN -> first day, last day.
_DE_LINKED_BONDS = {
    "DE0001030542": ("2012-03-22", "2023-04-12"), "DE0001030567": ("2015-03-10", "2026-04-10"), "DE0001030559": ("2014-04-08", "2026-10-02"),
    "DE0001030583": ("2021-02-09", "2026-10-02"), "DE0001030575": ("2015-06-12", "2026-10-02"),
}


def bundesbank(url: str) -> bytes:
    """A Bundesbank series CSV: its key and metadata lines, then ``date,value,flag`` ("." on days without a value).

    The same answer from its download (``/rest/download/``) and its SDMX web
    service (``/rest/data/``, batch 19.2), whole, whatever period it is asked
    from (``startPeriod``), as the other baked sources' answers are: the
    program cuts what it asked for.
    """
    key = re.split(r"/rest/(?:download|data)/", url)[1].replace("/", ".", 1)
    if key.startswith("BBDP1."):
        # The consumer price index (batch 13.1), monthly from 1991, 2020 = 100, to a tenth; seasonally
        # adjusted (batch 13.4) under key M.DE.Y...
        months = pd.date_range("1991-01-31", "2026-10-31", freq="ME")
        values = _growth(months, 60.5, 126.4, "de_cpi_sa" if ".M.DE.Y." in key else "de_cpi")
        lines = [f'"",{key},{key}_FLAGS', '"",synthetic consumer price index,', "unit,2020=100,", "unit multiplier,One,"]
        lines += [f"{day:%Y-%m},{value:.1f}," for day, value in zip(months, values)]
        return ("\ufeff" + "\n".join(lines)).encode()
    if key.startswith("BBFBOPV."):
        # A balance of payments item (batch 23), monthly from 1971-01, millions of euros a month, to three places.
        side, item = key.split(".")[8], key.split(".")[9]
        months = pd.date_range("1971-01-31", "2026-08-31", freq="ME")
        values = _growth(months, *_DE_PAYMENTS_LEVELS[(side, item)], "de_bop" + side + item)
        lines = [f'"",{key},{key}_FLAGS', f'"",synthetic Current account / {item} / {side},', "unit,Euro,", "unit multiplier,Millions,"]
        lines += [f"{day:%Y-%m},{value:.3f}," for day, value in zip(months, values)]
        return ("﻿" + "\n".join(lines)).encode()
    if key.startswith("BBSSY."):
        # An inflation-linked bond's real yield (batch 13.3), each business day of its life.
        isin = key.split(".")[5]
        first, last = _DE_LINKED_BONDS[isin]
        dates = pd.bdate_range(first, last)
        values = _yield_path("de" + isin, dates, 10, _DE_OFFSET + _REAL_OFFSET / 2)
        lines = [f'"",{key},{key}_FLAGS', f'"",synthetic {isin} / Yield,', "unit,Prozent,", "unit multiplier,One,"]
        lines += [f"{day:%Y-%m-%d},{value:.4f}," for day, value in zip(dates, values)]
        return ("\ufeff" + "\n".join(lines)).encode()
    frequency, term = key.split(".")[1], key.split(".")[9]
    years, first_month, first_day = _BUNDESBANK_TERMS[term]
    if frequency == "M":
        dates = pd.date_range(first_month, "2026-09-30", freq="ME")
        labels = [f"{day:%Y-%m}" for day in dates]
    else:
        dates = pd.date_range(first_day, "2026-10-02", freq="D")
        labels = [f"{day:%Y-%m-%d}" for day in dates]
    values = np.round(_yield_path("de" + key, dates, years, _DE_OFFSET), 2)
    lines = [f'"",{key},{key}_FLAGS', f'"",synthetic {term} / {frequency},', "BBK_UNIT_ENG,percent,", "unit multiplier,One,"]
    for day, label, value in zip(dates, labels, values):
        weekend = frequency == "D" and day.dayofweek >= 5
        lines.append(f"{label},.,No value available" if weekend else f"{label},{value:.2f},")
    return ("\ufeff" + "\n".join(lines)).encode()


def _ecb_change_days(name: str, margin: float) -> pd.Series:
    """A key rate on the days it changed: the short rate less ``margin``, in quarter points, from 1999."""
    months = pd.date_range("1999-01-01", "2026-09-01", freq="MS")
    path = np.maximum(np.round((_anchors(_SHORT, months) - margin) * 4) / 4, 0.0)
    rates = pd.Series(path, index=months)
    return rates.loc[rates.ne(rates.shift())]


# Every ECB series ``ecb`` answers, as (flow, key, unit): the key rates, EONIA and €STR, the
# three mortgage bands and the annual debt (rates.DE_*, de_data.ECB_ANNUAL_DEBT).
_ECB_SERIES = (
    ("FM", "B.U2.EUR.4F.KR.MRR_FR.LEV", "PCPA"),
    ("FM", "B.U2.EUR.4F.KR.MRR_MBR.LEV", "PCPA"),
    ("EON", "D.EONIA_TO.RATE", "PC"),
    ("EST", "B.EU000A2X2A25.WT", "PC"),
    ("MIR", "M.DE.B.A2C.I.R.A.2250.EUR.N", "PCPA"),
    ("MIR", "M.DE.B.A2C.O.R.A.2250.EUR.N", "PCPA"),
    ("MIR", "M.DE.B.A2C.P.R.A.2250.EUR.N", "PCPA"),
    ("MIR", "M.DE.B.A2C.F.R.A.2250.EUR.N", "PCPA"),  # Germany's variable rate (9.8, decision 176)
    ("GFS", "A.N.DE.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC"),
    # The euro-area nations' after Germany (batch 14.3: rates.EURO_MORTGAGE_SERIES, euro_data's ecb_annual_debt), baked
    # from France's fourth stage; Norway has neither (decision 215).
    *(series for geo, euro in _EURO.items() for series in (
        *(("MIR", f"M.{geo}.B.A2C.{band}.R.A.2250.{euro.currency}.N", "PCPA") for band in euro.mortgage_bands),
        *((("GFS", f"A.N.{_ECB_AREAS.get(geo, geo)}.W0.S13.S1.C.L.LE.GD.T._Z.XDC._T.F.V.N._T", "XDC"),) if euro.ecb_annual else ()),
    )),
    # The euro's reference rates (batch 14.3, ``fx.ECB_RATES_READ``), each in the unit of its currency.
    *(("EXR", f"D.{currency}.EUR.SP00.A", currency) for currency in ("PLN", "CZK", "HUF", "RON", "USD")),
)
# Each one's first and last value, 1999-01-04 to 2026-09-30.
_ECB_RATES = {"PLN": (4.07, 4.42), "CZK": (35.1, 24.5), "HUF": (251.5, 365.6), "RON": (1.31, 5.35), "USD": (1.179, 1.07)}


def ecb_together(url: str) -> bytes:
    """An ECB answer of one key or of many asked together (54.33: a dimension's codes joined by "+"): each series the ECB has among them, one after another."""
    flow, key = url.split("/service/data/")[1].split("/", 1)
    if "+" not in key:
        return ecb(url)
    wanted = [set(codes.split("+")) for codes in key.split(".")]
    answers = [ecb(f"https://data-api.ecb.europa.eu/service/data/{flow}/{known}") for each, known, _unit in _ECB_SERIES
               if each == flow and len(parts := known.split(".")) == len(wanted) and all(part in codes for part, codes in zip(parts, wanted))]
    return answers[0] + b"".join(answer.split(b"\n", 1)[1] for answer in answers[1:])


def ecb(url: str) -> bytes:
    """An ECB csvdata answer: one row per observation, KEY, TIME_PERIOD, OBS_VALUE, its unit and multiplier.

    Whole, whatever period it is asked from (``startPeriod``, batch 19.2),
    as the other baked sources' answers are: the program cuts what it asked for.
    """
    flow, key = url.split("/service/data/")[1].split("/", 1)
    unit_column, unit, multiplier = "UNIT", "PCPA", 0
    if flow == "FM":
        rates = _ecb_change_days("ecb", 1.0)
        variable = (rates.index >= "2000-06-28") & (rates.index < "2008-10-15")
        if key.endswith("MRR_MBR.LEV"):
            chosen = pd.concat([pd.Series([rates.asof(pd.Timestamp("2000-06-28"))], index=[pd.Timestamp("2000-06-28")]),
                                rates.loc[variable & (rates.index > "2000-06-28")],
                                pd.Series([np.nan], index=[pd.Timestamp("2008-10-15")])])
        else:
            chosen = pd.concat([rates.loc[~variable & (rates.index < "2000-06-28")],
                                pd.Series([rates.asof(pd.Timestamp("2008-10-15"))], index=[pd.Timestamp("2008-10-15")]),
                                rates.loc[rates.index > "2008-10-15"]])
        periods, values = [f"{day:%Y-%m-%d}" for day in chosen.index], list(chosen.to_numpy())
    elif flow in ("EON", "EST"):
        # The overnight rates (batch 9.1): EONIA 1999-2021, €STR from 2019-10,
        # 0.085 below it while both were published; in percent ("PC").
        first, last = ("1999-01-04", "2021-12-31") if flow == "EON" else ("2019-10-01", "2026-09-30")
        days = pd.bdate_range(first, last)
        path = np.round(_anchors(_SHORT, days) - 1.1 + _noise("ecb" + flow, len(days), 0.01) - (0.085 if flow == "EST" else 0.0), 3)
        periods, values, unit = [f"{day:%Y-%m-%d}" for day in days], list(path), "PC"
    elif flow == "EXR":
        days, unit = pd.bdate_range("1999-01-04", "2026-09-30"), key.split(".")[1]
        periods, values = [f"{day:%Y-%m-%d}" for day in days], list(np.round(_growth(days, *_ECB_RATES[unit], key), 4))
    elif flow == "MIR":
        months = pd.date_range("2000-01-31", "2026-08-31", freq="ME")
        band = {"F": 1, "I": 3, "O": 10, "P": 20}[key.split(".")[4]]  # F: the variable rate (Portugal's 14.3, Germany's and France's 9.8)
        offset = _EURO[key.split(".")[1]].offset if key.split(".")[1] in _EURO else _DE_OFFSET  # a euro-area nation's bands (batch 14.3)
        values = list(np.round(_yield_path("demir" + key, months, band, offset) + 1.4, 2))
        periods = [f"{day:%Y-%m}" for day in months]
    elif flow == "GFS" and _OF_ECB_AREA.get(key.split(".")[2], key.split(".")[2]) in _EURO:
        # A euro-area nation's year ends (batch 14.3), 1995 to 1999 and on; from 2000 on the Eurostat quarters' path.
        euro = _EURO[_OF_ECB_AREA.get(key.split(".")[2], key.split(".")[2])]
        early = pd.date_range("1995-12-31", "1999-12-31", freq="YE")
        quarters = pd.date_range("2000-03-31", "2026-03-31", freq="QE")
        _first, low, high = euro.eurostat_paths["gov_10q_ggdebt"]
        later = pd.Series(_growth(quarters, low, high, f"{euro.key}_debt"), index=quarters).loc[lambda q: q.index.month == 12]
        years = early.append(later.index)
        values = list(np.round(np.concatenate([_growth(early, *euro.gfs_early_path, f"{euro.key}_gfs_a"), later.to_numpy()]), 0))
        periods, unit_column, unit, multiplier = [str(day.year) for day in years], "UNIT_MEASURE", "XDC", 6
    elif flow == "GFS":
        # Unification doubled the debt in the 1990s; from 2000 the year-ends
        # follow the Eurostat quarters' path (equal on real data).
        early = pd.date_range("1991-12-31", "1999-12-31", freq="YE")
        quarters = pd.date_range("2000-03-31", "2026-03-31", freq="QE")
        later = pd.Series(_growth(quarters, 1_265_509, 2_902_035, "de_debt"), index=quarters).loc[lambda q: q.index.month == 12]
        years = early.append(later.index)
        values = list(np.round(np.concatenate([_growth(early, 618_218, 1_253_598, "de_gfs_a"), later.to_numpy()]), 0))
        periods, unit_column, unit, multiplier = [str(day.year) for day in years], "UNIT_MEASURE", "XDC", 6
    else:
        raise KeyError(f"no synthetic ECB series {flow}.{key}")
    frame = pd.DataFrame({"KEY": f"{flow}.{key}", "TIME_PERIOD": periods, "OBS_VALUE": values,
                          unit_column: unit, "UNIT_MULT": str(multiplier)})
    return frame.to_csv(index=False).encode()


def bpstat_series(series_id: str) -> pd.Series:
    """One synthetic BPstat daily yield (9.13): business days from its first day to 2026-09-30, its gaps left out."""
    euro, (years, first, gaps) = _BPSTAT_YIELDS[series_id]
    dates = pd.bdate_range(first, "2026-09-30")
    for start, end in gaps:
        dates = dates[(dates < start) | (dates > end)]
    return pd.Series(_yield_path(series_id, dates, years, euro.offset), index=dates)


def webstat_series(key: str) -> pd.Series:
    """One synthetic Webstat daily yield (9.14): business days from its first day to 2026-09-30, its gaps left out."""
    euro, (years, first, gaps) = _WEBSTAT_YIELDS[key]
    dates = pd.bdate_range(first, "2026-09-30")
    for start, end in gaps:
        dates = dates[(dates < start) | (dates > end)]
    return pd.Series(_yield_path(key, dates, years, euro.offset), index=dates)


def bde_series(code: str) -> pd.Series:
    """One synthetic daily yield of the Banco de España's table (9.25): business days from its first day to 2026-09-30, its gaps left out."""
    euro, (years, first, gaps) = _BDE_YIELDS[code]
    dates = pd.bdate_range(first, "2026-09-30")
    for start, end in gaps:
        dates = dates[(dates < start) | (dates > end)]
    return pd.Series(_yield_path(code, dates, years, euro.offset), index=dates)


# The Banco de España's months, as its tables write them.
_BDE_MONTHS = ("ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC")


def bde() -> bytes:
    """The Banco de España's table ti_1_3 (``euro_data.parse_bde``), always whole, in its layout: rows naming and
    describing its series, a row for every calendar day ("_" on a day without a figure), its sources and notes; in
    ISO 8859-15, as the Bank's. A series of the real table the program does not read stands first, so a column is
    found by its code."""
    codes = ("D_DTES00B7", *_BDE_YIELDS)
    series = {code: bde_series(code) for code in _BDE_YIELDS}
    first = min(values.index[0] for values in series.values())
    days = pd.date_range(first, "2026-09-30", freq="D")
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(["CÓDIGO DE LA SERIE", *codes])
    writer.writerow(["NÚMERO SECUENCIAL", *(str(80395 + n) for n in range(len(codes)))])
    writer.writerow(["ALIAS DE LA SERIE", *(f"TI_1_3.{n + 1}" for n in range(len(codes)))])
    writer.writerow(["DESCRIPCIÓN DE LA SERIE", *(f"synthetic {code}" for code in codes)])
    writer.writerow(["DESCRIPCIÓN DE LAS UNIDADES", *(["Porcentaje"] * len(codes))])
    writer.writerow(["FRECUENCIA", *(["DIARIA"] * len(codes))])
    for day in days:
        writer.writerow([f"{day.day:02d} {_BDE_MONTHS[day.month - 1]} {day.year}", "_",
                         *(f"{series[code][day]:.3f}" if day in series[code].index else "_" for code in _BDE_YIELDS)])
    writer.writerow(["FUENTE", *([""] * len(codes))])
    writer.writerow(["NOTAS", *([""] * len(codes))])
    return out.getvalue().encode("iso-8859-15")


def webstat(params: tuple) -> bytes:
    """Webstat's export of one series (``euro_data.parse_webstat``): a row for each calendar day, null on a day without
    a value (each weekend and gap), as Webstat's; from the day its query names, or whole."""
    where = dict(params)["where"]
    match = re.fullmatch(r'series_key="([^"]+)"(?: and time_period_start>=date\'(\d{4}-\d{2}-\d{2})\')?', where)
    if match is None:
        raise KeyError(f"no synthetic Webstat answer for {where!r}")
    key, start = match[1], match[2]
    values = webstat_series(key)
    days = pd.date_range(values.index[0], values.index[-1], freq="D")
    if start is not None:
        days = days[days >= start]
    return json.dumps([
        {"series_key": key, "time_period": f"{day:%Y-%m-%d}",
         "obs_value": float(values[day]) if day in values.index else None}
        for day in days
    ]).encode()


def bpstat(params: tuple) -> bytes:
    """BPstat's JSON-stat 2.0 answer for one series (``euro_data.parse_bpstat``), whole whatever day it is asked from."""
    series_id = dict(params)["series_ids"]
    values = bpstat_series(series_id)
    one = {
        "40": ("Periodicity", "4263", "Daily"), "45": ("Residual maturity", "0", "term"),
        "70": ("Unit of measure", "3327", "Percentage"),
    }
    dimension = {dim: {"label": label, "category": {"index": [code], "label": {code: name}}}
                 for dim, (label, code, name) in one.items()}
    dimension["reference_date"] = {"label": "Date", "category": {"index": [f"{day:%Y-%m-%d}" for day in values.index]}}
    return json.dumps({
        "version": "2.0", "class": "dataset", "id": [*one, "reference_date"], "size": [1, 1, 1, len(values)],
        "dimension": dimension, "value": [float(value) for value in values], "status": ["F"] * len(values),
        "extension": {"num_series": 1, "series": [{"id": int(series_id)}]},
    }).encode()


def _jsonstat(label: str, dims: list[tuple[str, list[str]]], value) -> bytes:
    """A JSON-stat 2.0 dataset over ``dims`` (the last is time); ``value(categories)`` gives each cell (None: no value)."""
    sizes = [len(codes) for _dim, codes in dims]
    values = {}
    for flat, combo in enumerate(itertools.product(*[codes for _dim, codes in dims])):
        cell = value(dict(zip([dim for dim, _codes in dims], combo)))
        if cell is not None:
            values[str(flat)] = round(float(cell), 1)
    return json.dumps({
        "version": "2.0", "class": "dataset", "label": label, "id": [dim for dim, _codes in dims], "size": sizes,
        "dimension": {dim: {"category": {"index": {code: i for i, code in enumerate(codes)}}} for dim, codes in dims},
        "value": values,
    }).encode()


# Eurostat: the German series, first and last value (millions of euros,
# thousands of persons, persons) and each sector's share of the total.
_DE_SECTOR_SHARES = {"S13": 1.0, "S1311": 0.70, "S1312": 0.235, "S1313": 0.07, "S1314": 0.005}
_EUROSTAT_URL = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
# Every Eurostat series the program reads, by its baked file's name (de_data.eurostat_code): its
# dataset, the categories chosen and the nation (de_data.EUROSTAT_SERIES_READ_BY_GEO; batch 19.2,
# France's from batch 14.3's fourth stage).
_EUROSTAT_SERIES = {
    **{f"{dataset}.{sector}": (dataset, {"sector": sector}, "DE")
       for dataset in ("gov_10q_ggdebt", "gov_10q_ggnfa") for sector in ("S13", "S1311", "S1312", "S1313")},
    "gov_10dd_edpt1.D41PAY.S13": ("gov_10dd_edpt1", {"sector": "S13", "na_item": "D41PAY"}, "DE"),
    "namq_10_gdp": ("namq_10_gdp", {}, "DE"),
    "namq_10_pe": ("namq_10_pe", {}, "DE"),
    "demo_pjan": ("demo_pjan", {}, "DE"),
    **{code: series for geo in _EURO for code, series in (
        *((f"gov_10q_ggdebt.{geo}.{sector}", ("gov_10q_ggdebt", {"sector": sector}, geo)) for sector in ("S13", "S1311", "S1313")),
        (f"gov_10q_ggnfa.{geo}.S13", ("gov_10q_ggnfa", {"sector": "S13"}, geo)),
        *((f"{dataset}.{geo}.{sector}", (dataset, {"sector": sector}, geo))
          for dataset in ("gov_10q_ggnfa" if _EURO[geo].levels_by_quarter else "gov_10a_main",) for sector in ("S1311", "S1313")),
        (f"namq_10_gdp.{geo}", ("namq_10_gdp", {}, geo)),
        (f"namq_10_pe.{geo}", ("namq_10_pe", {}, geo)),
        (f"prc_hicp_minr.{geo}", ("prc_hicp_minr", {}, geo)),
        *((f"{dataset}.{item}.{geo}.{flow}", (dataset, {"bop_item": item, "stk_flow": flow}, geo))
          for dataset in (("bop_eu6_q",) if geo == "EU27_2020" else ("bop_c6_q", "bop_c6_m")) for item in ("CA", "GS") for flow in ("CRE", "DEB")),
    )},
    # The European Union's state level, and its interest by the year before the quarters (batch 14.3).
    **{f"{dataset}.EU27_2020.{sector}": (dataset, {"sector": sector}, "EU27_2020")
       for dataset, sector in (("gov_10q_ggdebt", "S1312"), ("gov_10a_main", "S1312"), ("gov_10a_main", "S13"))},
    # Italy's 10-year before the OECD's (decision 178), Finland's whole (210); a tree whose de_data has no such query
    # skips it.
    **{f"irt_lt_mcby_m.{geo}": ("irt_lt_mcby_m", {}, geo) for geo, euro in _EURO.items() if euro.yield_history_path},
    # General government's yearly interest before its quarters, and the day-to-day rate by the month (Poland's and the three after it, 14.3).
    **{f"gov_10a_main.{geo}.S13": ("gov_10a_main", {"sector": "S13"}, geo) for geo, euro in _EURO.items() if euro.years_before_quarters},
    **{f"irt_st_m.{geo}": ("irt_st_m", {}, geo) for geo, euro in _EURO.items() if euro.overnight_from},
    "prc_hicp_minr.EA": ("prc_hicp_minr", {}, "EA"),  # the euro area's prices (54.54), the bake's alone
}
# Switzerland's (batch 14.3), baked apart, a tree before it reading none: each dataset's first quarter, first and last figure in
# millions of francs; each sector's share of its interest.
_CH_EUROSTAT = {"gov_10q_ggnfa": ("1995Q1", 1_950, 540), "namq_10_gdp": ("1995Q1", 101_500, 223_900)}
_CH_SECTOR_SHARES = {"S13": 1.0, "S1311": 0.46, "S1312": 0.28, "S1313": 0.25, "S1314": 0.01}
# Iceland's (batch 14.3), baked apart too: each dataset's first and last period, first and last figure in millions of krónur; each
# sector's share of its interest; its balance of payments' items.
_IS_EUROSTAT = {"gov_10q_ggnfa": ("2002Q1", "2026Q2", 12_000, 58_000), "gov_10a_main": ("1998", "2025", 24_000, 230_000), "namq_10_gdp": ("1995Q1", "2026Q2", 112_000, 1_310_000)}
_IS_SECTOR_SHARES = {"S13": 1.0, "S1311": 0.86, "S1312": 0.0, "S1313": 0.145, "S1314": 0.0}
_IS_PAYMENTS = {("CA", "CRE"): (38_000, 560_000), ("CA", "DEB"): (39_000, 600_000), ("GS", "CRE"): (36_000, 505_000), ("GS", "DEB"): (34_000, 515_000)}


def _euro_payments(euro: _EuroSynthetic, dataset: str, query: dict) -> bytes:
    """A euro-area nation's ``bop_c6_q`` (quarters from its first to 2026-Q2) or ``bop_c6_m`` (months from its first to 2026-09, each a third of its quarter's path), the query's items and flows (batch 14.3's second stage); the European Union's ``bop_eu6_q`` as the first, unadjusted."""
    items, flows = list(query["bop_item"]), list(query["stk_flow"])
    quarters = pd.period_range(euro.payments_from, "2026Q3", freq="Q")
    paths = {
        key: dict(zip(quarters, _growth(quarters.to_timestamp(how="end"), low, high, f"{euro.key}_bop_{key[0]}_{key[1]}")))
        for key, (low, high) in euro.payments_paths.items()
    }
    if dataset in ("bop_c6_q", "bop_eu6_q"):
        periods, frequency, share = list(quarters[:-1]), "Q", 1.0
        times = [f"{p.year}-Q{p.quarter}" for p in periods]
    else:
        periods, frequency, share = list(pd.period_range(euro.months_from, "2026-09", freq="M")), "M", 1 / 3
        times = [f"{p.year}-{p.month:02d}" for p in periods]
    by_time = dict(zip(times, periods))
    dims = [
        ("freq", [frequency]), ("currency", [query["currency"]]), ("bop_item", items), ("sector10", [query["sector10"]]),
        ("sectpart", [query["sectpart"]]), *((("s_adj", [query["s_adj"]]),) if "s_adj" in query else ()), ("stk_flow", flows), ("partner", [query["partner"]]),
        ("geo", [euro.geo]), ("time", times),
    ]
    return _jsonstat(dataset, dims, lambda c: paths[(c["bop_item"], c["stk_flow"])][by_time[c["time"]].asfreq("Q")] * share)


def eurostat(url: str, params: tuple) -> bytes:
    """A Eurostat JSON-stat answer for the query the program sends (``de_data.EUROSTAT_QUERIES``).

    Whole, whatever period it is asked from (``sinceTimePeriod``, batch 19.2),
    as the other baked sources' answers are: the program cuts what it asked for.
    """
    dataset = url.rstrip("/").rsplit("/", 1)[1]
    query = dict(params)
    unit = query.get("unit", "NR")
    quarters = lambda first, last: [f"{p.year}-Q{p.quarter}" for p in pd.period_range(first, last, freq="Q")]  # noqa: E731
    fixed = [(dim, [query[dim]]) for dim in ("na_item", "s_adj", "age", "sex", "coicop18") if dim in query]
    geo = query.get("geo", "DE")
    common = [("freq", ["Q"]), ("unit", [unit]), *fixed, ("geo", [geo])]

    def path(name: str, periods: list[str], first: float, last: float) -> dict[str, float]:
        dates = pd.DatetimeIndex([pd.Period(period.replace("-", ""), freq="Q" if "Q" in period else "Y").end_time.normalize() for period in periods])
        return dict(zip(periods, _growth(dates, first, last, name)))

    if geo == "EA":
        times = [f"{month.year}-{month.month:02d}" for month in pd.period_range("1996-01", "2026-09", freq="M")]
        index = dict(zip(times, _growth(pd.PeriodIndex(times, freq="M").to_timestamp(), 55.0, 104.0, "ea_hicp")))
        return _jsonstat("HICP", [("freq", ["M"]), ("unit", [unit]), *fixed, ("geo", [geo]), ("time", times)], lambda c: index[c["time"]])
    if geo == "CH":  # Switzerland's (batch 14.3, ``ratesplot.ch_data``): its interest by sector, which adds up, and its GDP
        first, low, high = _CH_EUROSTAT[dataset]
        times = quarters(first, "2026Q2" if dataset.startswith("namq") else "2026Q1")
        total = path(f"ch_{dataset}", times, low, high)
        if dataset == "namq_10_gdp":
            return _jsonstat(dataset, [*common, ("time", times)], lambda c: total[c["time"]])
        dims = [*common[:2], ("sector", list(_CH_SECTOR_SHARES)), *common[2:], ("time", times)]
        return _jsonstat(dataset, dims, lambda c: total[c["time"]] * _CH_SECTOR_SHARES[c["sector"]])
    if geo == "IS":  # Iceland's (batch 14.3, ``ratesplot.is_data``): the same, its interest by the year too, and its balance of payments
        if dataset == "bop_c6_q":
            times = quarters("1995Q1", "2026Q2")
            flows = {key: path(f"is_bop_{key[0]}_{key[1]}", times, *ends) for key, ends in _IS_PAYMENTS.items()}
            dims = [("freq", ["Q"]), ("currency", [query["currency"]]), ("bop_item", list(query["bop_item"])), *((dim, [query[dim]]) for dim in ("sector10", "sectpart")),
                    ("stk_flow", list(query["stk_flow"])), ("partner", [query["partner"]]), ("geo", [geo]), ("time", times)]
            return _jsonstat(dataset, dims, lambda c: flows[(c["bop_item"], c["stk_flow"])][c["time"]])
        first, last, low, high = _IS_EUROSTAT[dataset]
        times = quarters(first, last) if "Q" in first else [str(year) for year in range(int(first), int(last) + 1)]
        total = path(f"is_{dataset}", times, low, high)
        if dataset == "namq_10_gdp":
            return _jsonstat(dataset, [*common, ("time", times)], lambda c: total[c["time"]])
        dims = [("freq", ["Q" if "Q" in first else "A"]), ("unit", [unit]), ("sector", list(_IS_SECTOR_SHARES)), *fixed, ("geo", [geo]), ("time", times)]
        return _jsonstat(dataset, dims, lambda c: total[c["time"]] * _IS_SECTOR_SHARES[c["sector"]])
    if geo in _EURO:
        # A euro-area nation after Germany (batch 14.3): its own paths, the same shapes as Germany's answers.
        euro = _EURO[geo]
        shares = euro.sector_shares
        if dataset == "irt_lt_mcby_m" and euro.yield_history_path:
            # The convergence-criterion yield (decisions 178 and 210): monthly, its measure in int_rt.
            months = pd.period_range(euro.convergence_from, "2026-09", freq="M")
            times = [f"{month.year}-{month.month:02d}" for month in months]
            level = dict(zip(times, np.round(_growth(months.to_timestamp(), *euro.yield_history_path, f"{euro.key}_mcby"), 3)))
            dims = [("freq", ["M"]), ("int_rt", ["MCBY"]), ("geo", [geo]), ("time", times)]
            return _jsonstat("EMU convergence criterion series", dims, lambda c: level[c["time"]])
        if dataset == "irt_st_m" and euro.overnight_from:
            # The money market's day-to-day rate (batch 14.3): monthly averages, its measure in int_rt.
            months = pd.period_range(euro.overnight_from, "2026-09", freq="M")
            times = [f"{month.year}-{month.month:02d}" for month in months]
            level = dict(zip(times, np.round(_ce_overnight(geo, months.to_timestamp() + pd.Timedelta(days=14)), 2)))
            dims = [("freq", ["M"]), ("int_rt", ["IRT_DTD"]), ("geo", [geo]), ("time", times)]
            return _jsonstat("Money market interest rates", dims, lambda c: level[c["time"]])
        if dataset == "prc_hicp_minr":
            months = pd.period_range(euro.hicp_from, "2026-09", freq="M")
            times = [f"{month.year}-{month.month:02d}" for month in months]
            index = dict(zip(times, _growth(months.to_timestamp(), *euro.hicp_path, f"{euro.key}_hicp")))
            return _jsonstat("HICP", [("freq", ["M"]), ("unit", [unit]), *fixed, ("geo", [geo]), ("time", times)], lambda c: index[c["time"]])
        if dataset == "gov_10a_main":
            # Each subsector's yearly interest (its levels' interest), to 2025.
            times = [str(year) for year in range(euro.yearly_interest_from, 2026)]
            yearly = path(f"{euro.key}_gov_10a_main", times, *euro.yearly_interest_path)
            dims = [("freq", ["A"]), ("unit", [unit]), ("sector", list(shares)), *fixed, ("geo", [geo]), ("time", times)]
            return _jsonstat(dataset, dims, lambda c: yearly[c["time"]] * shares[c["sector"]])
        if dataset in ("bop_c6_q", "bop_c6_m", "bop_eu6_q"):
            return _euro_payments(euro, dataset, query)
        first, low, high = euro.eurostat_paths[dataset]
        times = quarters(first, "2026Q2" if dataset.startswith("namq") else "2026Q1")
        total = path(f"{euro.key}_{dataset}", times, low, high)
        if dataset.startswith("gov_10q"):
            dims = [*common[:2], ("sector", list(shares)), *common[2:], ("time", times)]
            nothing = euro.nothing_to if dataset == "gov_10q_ggnfa" else {}
            return _jsonstat(dataset, dims, lambda c: 0.0 if c["time"] <= nothing.get(c["sector"], "") else total[c["time"]] * shares[c["sector"]])
        return _jsonstat(dataset, [*common, ("time", times)], lambda c: total[c["time"]])
    if dataset == "gov_10q_ggdebt":
        times = quarters("2000Q1", "2026Q1")
        total = path("de_debt", times, 1_265_509, 2_902_035)
        dims = [*common[:2], ("sector", list(_DE_SECTOR_SHARES)), *common[2:], ("time", times)]
        return _jsonstat("Quarterly government debt", dims, lambda c: total[c["time"]] * _DE_SECTOR_SHARES[c["sector"]] * (1.01 if c["sector"] != "S13" else 1))
    if dataset == "gov_10q_ggnfa":
        times = quarters("2002Q1", "2026Q1")
        total = path("de_interest", times, 16_304, 12_135)
        dims = [*common[:2], ("sector", list(_DE_SECTOR_SHARES)), *common[2:], ("time", times)]
        return _jsonstat("Quarterly non-financial accounts", dims, lambda c: total[c["time"]] * _DE_SECTOR_SHARES[c["sector"]])
    if dataset == "gov_10dd_edpt1":
        times = [str(year) for year in range(1995, 2026)]
        interest = path("de_interest_a", times, 69_498, 49_544)
        dims = [("freq", ["A"]), ("unit", [unit]), ("sector", ["S13"]), ("na_item", ["D41PAY", "GD"]), ("geo", ["DE"]), ("time", times)]
        return _jsonstat("Government deficit/surplus, debt", dims, lambda c: interest[c["time"]] if c["na_item"] == "D41PAY" else None)
    if dataset == "namq_10_gdp":
        times = quarters("1991Q1", "2026Q2")
        gdp = path("de_gdp", times, 358_976, 1_151_030)
        return _jsonstat("GDP", [*common, ("time", times)], lambda c: gdp[c["time"]])
    if dataset == "namq_10_pe":
        times = quarters("1991Q1", "2026Q2")
        people = path("de_pop_q", times, 79_777, 83_337)
        return _jsonstat("Population", [*common, ("time", times)], lambda c: people[c["time"]])
    if dataset == "demo_pjan":
        times = [str(year) for year in range(1960, 2026)]
        # West Germany to 1990, then unified Germany: two paths, a step between.
        west = path("de_pop_w", times, 55_257_088, 62_679_035 * 62_679_035 / 55_257_088)
        unified = path("de_pop_u", times, 75_000_000, 83_577_140)
        dims = [("freq", ["A"]), ("unit", ["NR"]), *fixed, ("geo", ["DE"]), ("time", times)]
        return _jsonstat("Population on 1 January", dims, lambda c: west[c["time"]] if int(c["time"]) <= 1990 else unified[c["time"]])
    raise KeyError(f"no synthetic Eurostat dataset {dataset}")


# Japan (batch 14.3, decision 190, ``ratesplot.jp_data``): its yields, call rate, flow of funds, balance of payments and
# consumer prices, each in its source's own layout, its rates well below the U.S.' as Japan's are.
_JP_OFFSET = -2.5
_JP_TERMS = {"1Y": (1, "1974-09-24"), "2Y": (2, "1974-09-24"), "3Y": (3, "1974-09-24"), "4Y": (4, "1974-09-24"),
             "5Y": (5, "1974-09-24"), "6Y": (6, "1974-09-24"), "7Y": (7, "1974-09-24"), "8Y": (8, "1974-09-24"),
             "9Y": (9, "1974-09-24"), "10Y": (10, "1986-07-05"), "15Y": (15, "1991-08-30"), "20Y": (20, "1986-12-01"),
             "25Y": (25, "2004-03-22"), "30Y": (30, "1999-09-02"), "40Y": (40, "2007-11-06")}
# The Ministry's history file runs to the last month's end, its current month's file from the month's first day.
_MOF_CURRENT_FROM = pd.Timestamp("2026-09-01")
_FF_SECTOR_SHARES = {"0": 1.0, "1": 0.86, "2": 0.13}
_FF_ITEM_SHARES = {"200": 0.3, "300": 0.7}
_BOJ_PAYMENTS = {  # 100 million yen a month, first and last
    "BPBP6JYNEX": (40_000.0, 105_000.0), "BPBP6JYNIM": (32_000.0, 108_000.0), "BPBP6JYNSC": (5_000.0, 26_000.0),
    "BPBP6JYNSD": (6_500.0, 29_000.0), "BPBP6JYNPIC": (5_500.0, 45_000.0), "BPBP6JYNPID": (2_000.0, 14_000.0),
    "BPBP6JYNSIC": (300.0, 3_000.0), "BPBP6JYNSID": (1_000.0, 6_000.0),
}


def _jgb_frame() -> pd.DataFrame:
    """The Ministry's every term on every business day from 1974-09-24 to 2026-09-30, none before its first day."""
    days = pd.bdate_range("1974-09-24", "2026-09-30")
    frame = pd.DataFrame(index=days)
    for term, (years, first) in _JP_TERMS.items():
        values = pd.Series(_yield_path(f"JGB{term}", days, years, _JP_OFFSET), index=days)
        frame[term] = values.where(days >= pd.Timestamp(first))
    return frame


def mof(url: str) -> bytes:
    """One of the Ministry's two CSV files (``jp_data.parse_mof_csv``): a title line, the header, a row a business day,
    "-" before a term's first day; the history to 2026-08-31, the current month's file 2026-09."""
    frame = _jgb_frame()
    current = url.endswith("/jgbcme.csv")
    frame = frame.loc[frame.index >= _MOF_CURRENT_FROM] if current else frame.loc[frame.index < _MOF_CURRENT_FROM]
    lines = ["Interest Rate (synthetic)," + "," * (len(_JP_TERMS) - 1), "Date," + ",".join(_JP_TERMS)]
    for day, row in frame.iterrows():
        cells = ["-" if pd.isna(value) else f"{value:.3f}" for value in row]
        lines.append(f"{day.year}/{day.month}/{day.day}," + ",".join(cells))
    if current:
        lines += ["," * len(_JP_TERMS), '"  (a note, as the Ministry ends its current month\'s file with one)"']
    return ("\r\n".join(lines) + "\r\n").encode("cp932")


def boj_values(code: str) -> tuple[pd.Series, str]:
    """One synthetic Bank of Japan series and its frequency as the Bank names it."""
    if code == "STRDCLUCON":
        dates = pd.bdate_range("1998-01-05", "2026-09-30")
        values = np.round(np.maximum(_anchors(_SHORT, dates) + _JP_OFFSET, -0.08), 3)
        return pd.Series(values, index=dates), "DAILY"
    if code in ("STRACLUCON", "STRACLCOON"):
        dates = pd.date_range("1985-07-01" if code == "STRACLUCON" else "1960-01-01", "2026-09-01", freq="MS")
        margin = 0.05 if code == "STRACLCOON" else 0.0
        return pd.Series(np.round(np.maximum(_anchors(_SHORT, dates) + _JP_OFFSET + margin, -0.08), 3), index=dates), "MONTHLY"
    if code.startswith("FOF_FF"):
        share = _FF_SECTOR_SHARES[code[-5]] * _FF_ITEM_SHARES[code[-3:]]
        if code.startswith("FOF_FFAS"):
            dates = pd.date_range("1997-10-01", "2026-04-01", freq="QS")
            return pd.Series(np.round(_growth(dates, 4_500_000.0 * share, 12_700_000.0 * share, code)), index=dates), "QUARTERLY"
        dates = pd.date_range("1979-01-01", "2025-01-01", freq="YS")
        return pd.Series(np.round(_growth(dates, 1_000_000.0 * share, 12_600_000.0 * share, code)), index=dates), "ANNUAL(MAR)"
    first, last = _BOJ_PAYMENTS[code]
    dates = pd.date_range("1996-01-01", "2026-09-01", freq="MS")
    return pd.Series(np.round(_growth(dates, first, last, code), 3), index=dates), "MONTHLY"


def _boj_period(day: pd.Timestamp, frequency: str) -> str:
    """A period as the Bank writes it: a day YYYYMMDD, a month YYYYMM, a quarter YYYYQQ, a year YYYY."""
    return {"DAILY": f"{day:%Y%m%d}", "MONTHLY": f"{day:%Y%m}", "QUARTERLY": f"{day:%Y}{day.quarter:02d}"}.get(frequency, f"{day:%Y}")


def boj(params: tuple) -> bytes:
    """The Bank's ``getDataCode`` answer for the codes asked (``jp_data.parse_boj_csv``), whole whatever period it is asked from."""
    asked = dict(params)
    lines = ["STATUS,200", "MESSAGEID,M181000I", "MESSAGE,Successfully completed", f"PARAMETER,DB,{asked['db']}", "NEXTPOSITION,",
             "SERIES_CODE,NAME_OF_TIME_SERIES,UNIT,FREQUENCY,CATEGORY,LAST_UPDATE,SURVEY_DATES,VALUES"]
    for code in asked["code"].split(","):
        values, frequency = boj_values(code)
        lines += [f"{code},synthetic {code},units,{frequency},synthetic,20260930,{_boj_period(day, frequency)},{value}"
                  for day, value in values.items()]
    return ("\n".join(lines) + "\n").encode()


def imf_cpi() -> bytes:
    """The IMF's SDMX answer of Japan's consumer price index (``imf_data.parse_imf_monthly``), monthly 1955-01 to 2026-09, to one decimal."""
    dates = pd.date_range("1955-01-01", "2026-09-01", freq="MS")
    values = np.round(_growth(dates, 15.0, 114.5, "JPN.CPI"), 1)
    observations = "".join(f'<Obs TIME_PERIOD="{day:%Y}-M{day:%m}" OBS_VALUE="{value}"/>' for day, value in zip(dates, values))
    return ('<?xml version="1.0" encoding="UTF-8"?><message:StructureSpecificData '
            'xmlns:message="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message"><message:DataSet>'
            f'<Series>{observations}</Series></message:DataSet></message:StructureSpecificData>').encode()


# South Korea's, India's, China's, Mexico's, South Africa's, Brazil's and Switzerland's series of the IMF's (batch 14.3, decisions 260, 264 and 271, ``ratesplot.kr_data``,
# ``in_data``, ``cn_data``, ``mx_data``, ``za_data``, ``br_data``): key -> (first period, last period, first value, last value), won, yuan, pesos, rand, reais or U.S. dollars; the years before a sector's first listed
# without a value, as the IMF's are.
_IMF_SERIES = {
    "KOR.CPI._T.IX.M": ("1951-08", "2026-09", 0.13, 120.0),
    "KOR.S13.G2M.G24_T.XDC.A": ("2007", "2024", 13.9e12, 36.8e12),
    "KOR.S1321.G2M.G24_T.XDC.A": ("1972", "2024", 17e9, 35.5e12),
    "KOR.S1313MIXED.G2M.G24_T.XDC.A": ("2006", "2024", 0.7e12, 1.3e12),
    "KOR.S1321.BS.F3_L_SP.XDC.A": ("2012", "2024", 389e12, 1028e12),
    "KOR.S1321.BS.F4_L_SP.XDC.A": ("2012", "2024", 34e12, 113e12),
    "KOR.S1313MIXED.BS.F3_L_SP.XDC.A": ("2012", "2024", 13e12, 30e12),
    "KOR.S1313MIXED.BS.F4_L_SP.XDC.A": ("2012", "2024", 22e12, 20e12),
    "KOR.CD_T.GS.USD.Q": ("1976-Q1", "2026-Q2", 1.7e9, 340e9),
    "KOR.CD_T.IN1.USD.Q": ("1976-Q1", "2026-Q2", 22e6, 19e9),
    "KOR.CD_T.IN2.USD.Q": ("1976-Q1", "2026-Q2", 100e6, 2.9e9),
    "KOR.DB_T.GS.USD.Q": ("1976-Q1", "2026-Q2", 2.0e9, 226e9),
    "KOR.DB_T.IN1.USD.Q": ("1976-Q1", "2026-Q2", 123e6, 16.5e9),
    "KOR.DB_T.IN2.USD.Q": ("1976-Q1", "2026-Q2", 22e6, 4.0e9),
    "IND.CPI._T.IX.M": ("1957-01", "2026-09", 0.96, 110.0),
    "IND.CD_T.GS.USD.Q": ("1975-Q1", "2026-Q2", 1.3e9, 240e9),
    "IND.CD_T.IN1.USD.Q": ("1975-Q1", "2026-Q2", 50e6, 14e9),
    "IND.CD_T.IN2.USD.Q": ("1975-Q1", "2026-Q2", 200e6, 35e9),
    "IND.DB_T.GS.USD.Q": ("1975-Q1", "2026-Q2", 1.6e9, 285e9),
    "IND.DB_T.IN1.USD.Q": ("1975-Q1", "2026-Q2", 100e6, 25e9),
    "IND.DB_T.IN2.USD.Q": ("1975-Q1", "2026-Q2", 5e6, 4.0e9),
    "CHN.CPI._T.SRP_IX.M": ("1986-01", "2026-09", 26.2, 134.0),
    "CHN.B1GQ.V.NSA.XDC.Q": ("1992-Q1", "2026-Q2", 0.53e12, 37.0e12),
    "CHN.S1311B.G2M.G24_T.XDC.A": ("2002", "2021", 68e9, 591e9),
    "CHN.S1313MIXED.G2M.G24_T.XDC.A": ("2003", "2021", 0.9e9, 460e9),
    "CHN.CD_T.GS.USD.Q": ("2005-Q1", "2026-Q2", 180e9, 1_080e9),
    "CHN.CD_T.IN1.USD.Q": ("2005-Q1", "2026-Q2", 8e9, 75e9),
    "CHN.CD_T.IN2.USD.Q": ("2005-Q1", "2026-Q2", 6e9, 12e9),
    "CHN.DB_T.GS.USD.Q": ("2005-Q1", "2026-Q2", 160e9, 850e9),
    "CHN.DB_T.IN1.USD.Q": ("2005-Q1", "2026-Q2", 12e9, 100e9),
    "CHN.DB_T.IN2.USD.Q": ("2005-Q1", "2026-Q2", 0.6e9, 9e9),
    "MEX.CPI._T.SRP_IX.M": ("1957-01", "2026-08", 0.0092, 199.0),
    "MEX.B1GQ.V.NSA.XDC.Q": ("1993-Q1", "2026-Q2", 0.40e12, 9.4e12),
    "MEX.B1GQ_V_XDC.A": ("1950", "2024", 43e6, 33.7e12),
    "MEX.S1312MIXED.G2M.G24_T.XDC.A": ("1972", "2024", 1e6, 68e9),
    "MEX.S1313MIXED.G2M.G24_T.XDC.A": ("1990", "2024", 0.2e9, 3.8e9),
    "MEX.CD_T.GS.USD.Q": ("1979-Q1", "2026-Q2", 3.4e9, 175e9),
    "MEX.CD_T.IN1.USD.Q": ("1979-Q1", "2026-Q2", 0.2e9, 6e9),
    "MEX.CD_T.IN2.USD.Q": ("1979-Q1", "2026-Q2", 0.1e9, 16e9),
    "MEX.DB_T.GS.USD.Q": ("1979-Q1", "2026-Q2", 3.9e9, 178e9),
    "MEX.DB_T.IN1.USD.Q": ("1979-Q1", "2026-Q2", 1.0e9, 17e9),
    "MEX.DB_T.IN2.USD.Q": ("1979-Q1", "2026-Q2", 5e6, 0.4e9),
    "ZAF.B1GQ.V.NSA.XDC.Q": ("1993-Q1", "2026-Q2", 0.1141e12, 2.13e12),
    "ZAF.SSUC.S1311B.G24_TCB_XDC.M": ("2004-04", "2024-06", 4.0e9, 29.6e9),
    "ZAF.S1311B.G2M.G24_T.XDC.A": ("1990", "2024", 11.3e9, 386e9),
    "ZAF.S1321.G2M.G24_T.XDC.A": ("1972", "2024", 0.232e9, 393e9),
    "ZAF.CD_T.GS.USD.Q": ("1960-Q1", "2026-Q2", 0.55e9, 39e9),
    "ZAF.CD_T.IN1.USD.Q": ("1960-Q1", "2026-Q2", 20e6, 4.3e9),
    "ZAF.CD_T.IN2.USD.Q": ("1960-Q1", "2026-Q2", 10e6, 1.2e9),
    "ZAF.DB_T.GS.USD.Q": ("1960-Q1", "2026-Q2", 0.45e9, 37e9),
    "ZAF.DB_T.IN1.USD.Q": ("1960-Q1", "2026-Q2", 0.1e9, 8.4e9),
    "ZAF.DB_T.IN2.USD.Q": ("1960-Q1", "2026-Q2", 10e6, 1.8e9),
    # Brazil's prices from 1990, not 1979: made up, they do not pass through its hyperinflation, all before what is drawn.
    "BRA.CPI._T.IX.M": ("1990-01", "2026-09", 600.0, 7_700.0),
    "BRA.B1GQ.V.NSA.XDC.Q": ("1996-Q1", "2026-Q2", 189e9, 3.4e12),
    "BRA.CD_T.GS.USD.Q": ("1975-Q1", "2026-Q2", 2.2e9, 112e9),
    "BRA.CD_T.IN1.USD.Q": ("1975-Q1", "2026-Q2", 0.11e9, 11e9),
    "BRA.CD_T.IN2.USD.Q": ("1975-Q1", "2026-Q2", 19e6, 2.0e9),
    "BRA.DB_T.GS.USD.Q": ("1975-Q1", "2026-Q2", 3.5e9, 110e9),
    "BRA.DB_T.IN1.USD.Q": ("1975-Q1", "2026-Q2", 0.6e9, 34e9),
    "BRA.DB_T.IN2.USD.Q": ("1975-Q1", "2026-Q2", 4e6, 0.65e9),
    # Its interest and debts; each of general government's over the federal government's in every quarter, as the IMF's are.
    "BRA.SOO.S13.G24_T_XDC.Q": ("2010-Q1", "2026-Q2", 64e9, 375e9),
    "BRA.SOO.S1311B.G24_T_XDC.Q": ("2006-Q1", "2026-Q2", 38e9, 340e9),
    "BRA.SOO.S1311B.G24_T_XDC.M": ("2006-01", "2026-08", 13e9, 115e9),
    "BRA.BS.S13.F3_L_SP_XDC.Q": ("2010-Q1", "2026-Q2", 2.11e12, 12.13e12),
    "BRA.BS.S13.F4_L_SP_XDC.Q": ("2010-Q1", "2026-Q2", 0.075e12, 0.51e12),
    "BRA.BS.S1321.F3_L_SP_XDC.Q": ("2006-Q1", "2026-Q2", 1.20e12, 11.7e12),
    "BRA.BS.S1321.F4_L_SP_XDC.Q": ("2006-Q1", "2026-Q2", 0.053e12, 0.066e12),
    # Switzerland's (batch 14.3): its prices, its levels' debts, and its GDP by the year, forecasts and all.
    "CHE.CPI._T.IX.M": ("1955-01", "2026-09", 21.7, 101.3),
    "CHE.NGDP.A": ("1980", "2031", 207e9, 1_010e9),
    "SWE.NGDP.A": ("1980", "2031", 593e9, 8_400e9),  # Sweden's (batch 14.3), the same
    "ISL.GGXWDG.A": ("1982", "2031", 11.6e9, 3_300e9), "ISL.NGDP.A": ("1980", "2031", 16.9e9, 6_900e9),  # Iceland's (batch 14.3): its debt too
    # Poland's, Hungary's and Romania's (batch 14.3), the same, each path aimed to come near Eurostat's in 1995; and the four's monthly mean
    # exchange rates, in units of today's money per US dollar, aimed to come near the ECB's in 1999. The bake keeps them to 1994 and 1998.
    "POL.NGDP.A": ("1980", "2031", 30e9, 48e12), "HUN.NGDP.A": ("1980", "2031", 752e9, 530e12), "ROU.NGDP.A": ("1980", "2031", 83e6, 250e12),
    "POL.XDC_USD.PA_RT.M": ("1957-01", "2026-09", 0.0004, 1_370.0), "CZE.XDC_USD.PA_RT.M": ("1993-01", "2026-09", 28.9, 34.0),
    "HUN.XDC_USD.PA_RT.M": ("1968-01", "2026-09", 60.0, 680.0), "ROU.XDC_USD.PA_RT.M": ("1957-01", "2026-09", 0.0006, 150.0),
    "CHE.S1311.BS.F3_L_SP.XDC.A": ("1990", "2025", 12e9, 80e9), "CHE.S1311.BS.F4_L_SP.XDC.A": ("1990", "2025", 24e9, 19e9),
    "CHE.S1312MIXED.BS.F3_L_SP.XDC.A": ("1990", "2025", 9e9, 31e9), "CHE.S1312MIXED.BS.F4_L_SP.XDC.A": ("1990", "2025", 19e9, 24e9),
    "CHE.S1313MIXED.BS.F3_L_SP.XDC.A": ("1990", "2025", 4e9, 9e9), "CHE.S1313MIXED.BS.F4_L_SP.XDC.A": ("1990", "2025", 29e9, 44e9),
    # New Zealand's (batch 14.3): its prices by the quarter, blanks among the first ones; GDP by the quarter, and by the year, forecasts
    # and all; its interest by sector and its levels' debts, by the fiscal year; the balance of payments.
    "NZL.CPI._T.IX.Q": ("1914-Q2", "2026-Q3", 1.45, 136.8),
    "NZL.B1GQ.V.NSA.XDC.Q": ("1987-Q2", "2026-Q2", 15.6e9, 115e9),
    "NZL.NGDP.A": ("1980", "2031", 23.1e9, 560e9),
    "NZL.S13.G2M.G24_T.XDC.A": ("2009", "2025", 2.63e9, 9.41e9), "NZL.S1321.G2M.G24_T.XDC.A": ("1972", "2025", 0.185e9, 7.91e9),
    "NZL.S1311B.G2M.G24_T.XDC.A": ("1990", "2005", 4.7e9, 2.5e9), "NZL.S1313MIXED.G2M.G24_T.XDC.A": ("1978", "2025", 0.06e9, 1.50e9),
    "NZL.S1321.BS.F3_L_SP.XDC.A": ("2002", "2025", 26e9, 178e9), "NZL.S1321.BS.F4_L_SP.XDC.A": ("2002", "2025", 5.7e9, 22e9),
    "NZL.S1313MIXED.BS.F3_L_SP.XDC.A": ("2003", "2025", 0.4e9, 6e9), "NZL.S1313MIXED.BS.F4_L_SP.XDC.A": ("2003", "2025", 1.6e9, 27e9),
    "NZL.CD_T.GS.USD.Q": ("2000-Q1", "2026-Q2", 4.7e9, 17.6e9),
    "NZL.CD_T.IN1.USD.Q": ("2000-Q1", "2026-Q2", 0.35e9, 2.6e9),
    "NZL.CD_T.IN2.USD.Q": ("2000-Q1", "2026-Q2", 0.15e9, 0.4e9),
    "NZL.DB_T.GS.USD.Q": ("2000-Q1", "2026-Q2", 4.4e9, 18.2e9),
    "NZL.DB_T.IN1.USD.Q": ("2000-Q1", "2026-Q2", 1.2e9, 4.6e9),
    "NZL.DB_T.IN2.USD.Q": ("2000-Q1", "2026-Q2", 0.1e9, 0.5e9),
}
# South Africa's, New Zealand's and Iceland's rates of the IMF's, monthly, percent: their first and last months; some lack some, as the IMF's do.
_IMF_RATES = {
    "ZAF.GSTBILY_RT_PT_A_PT.M": ("1957-01", "2026-08"), "ZAF.MMRT_RT_PT_A_PT.M": ("1976-04", "2026-08"), "ZAF.MFS162_RT_PT_A_PT.M": ("1957-01", "2026-08"),
    "NZL.GSTBILY_RT_PT_A_PT.M": ("1978-01", "2026-08"), "NZL.MMRT_RT_PT_A_PT.M": ("1985-01", "2026-08"),
    "ISL.S13BOND_RT_PT_A_PT.M": ("1992-01", "2026-08"),
}
# The periods without a figure of a series: written empty.
_IMF_LACKING = {
    "ZAF.GSTBILY_RT_PT_A_PT.M": ("1987-M09",),
    "NZL.GSTBILY_RT_PT_A_PT.M": ("1985-M02", "1985-M03", "1985-M04", "1985-M05", *(f"1985-M{month:02d}" for month in range(7, 13)),
                                 "1986-M01", "1986-M02", "1986-M03", "1986-M04", "2014-M01", "2015-M01", "2020-M01", "2025-M01"),
    "NZL.S1321.G2M.G24_T.XDC.A": tuple(str(year) for year in range(1989, 2001)),
    "NZL.S1313MIXED.G2M.G24_T.XDC.A": (*(str(year) for year in range(1982, 1992)), "2008"),
    "NZL.S1313MIXED.BS.F3_L_SP.XDC.A": ("2008",), "NZL.S1313MIXED.BS.F4_L_SP.XDC.A": ("2008",),
    "ISL.S13BOND_RT_PT_A_PT.M": tuple(f"{month.year}-M{month.month:02d}" for month in pd.period_range("2022-09", "2023-05", freq="M")),
}
# And the ones the IMF gives a 0, a blank too: all but the second quarters of New Zealand's prices to 1925-Q2, and a month of its
# money market rate.
_IMF_ZEROS = {
    "NZL.CPI._T.IX.Q": tuple(f"{quarter.year}-Q{quarter.quarter}" for quarter in pd.period_range("1914Q3", "1925Q1", freq="Q") if quarter.quarter != 2),
    "NZL.MMRT_RT_PT_A_PT.M": ("2025-M01",),
}
_IMF_DIMENSIONS = {
    "WEO": ("COUNTRY", "INDICATOR", "FREQUENCY"),
    "CPI": ("COUNTRY", "INDEX_TYPE", "COICOP_1999", "TYPE_OF_TRANSFORMATION", "FREQUENCY"),
    "BOP": ("COUNTRY", "BOP_ACCOUNTING_ENTRY", "INDICATOR", "UNIT", "FREQUENCY"),
    "QNEA": ("COUNTRY", "INDICATOR", "PRICE_TYPE", "S_ADJUSTMENT", "TYPE_OF_TRANSFORMATION", "FREQUENCY"),
    "GFS_SOO": ("COUNTRY", "SECTOR", "GFS_GRP", "INDICATOR", "TYPE_OF_TRANSFORMATION", "FREQUENCY"),
    "GFS_BS": ("COUNTRY", "SECTOR", "GFS_GRP", "INDICATOR", "TYPE_OF_TRANSFORMATION", "FREQUENCY"),
    "GDD": ("COUNTRY", "INDICATOR", "FREQUENCY"),
    "MFS_IR": ("COUNTRY", "INDICATOR", "FREQUENCY"),
    "QGFS": ("COUNTRY", "ACCOUNTS", "SECTOR", "INDICATOR", "FREQUENCY"),
    "ER": ("COUNTRY", "INDICATOR", "TYPE_OF_TRANSFORMATION", "FREQUENCY"),
}


def _za_policy(days: pd.DatetimeIndex) -> np.ndarray:
    """South Africa's policy rate on ``days`` (batch 14.3): a rate set in steps, but for the days it was found at auctions, moving by hundredths."""
    path = _anchors(_SHORT, days) + _ZA_OFFSET
    auctions = (days >= "1998-03-09") & (days <= "1999-11-24")
    return np.where(auctions, np.round(path + _anchors([("1998-03-09", 0.0), ("1998-06-22", 6.0), ("1998-07-01", 3.0), ("1999-11-24", 0.0)], days), 2), _quarter_points(path))


def _imf_rate(key: str, periods: pd.PeriodIndex) -> np.ndarray:
    """One of South Africa's, New Zealand's or Iceland's rates of the IMF's: the bill's and the money market's near the policy rate; the prime rate at each month's end the policy rate plus 3.5, but plus 3 before 2001-09; Iceland's index-linked yield with the IMF's misprints, seven months 3 points too high and one a hundredth of itself."""
    months = periods.to_timestamp()
    if key.startswith("ISL."):
        return _is_real(months) * np.where(months == "2025-10-01", 0.01, 1.0) + np.where((months == "1992-05-01") | ((months >= "1995-05-01") & (months <= "1995-10-01")), 3.0, 0.0)
    if "MFS162" in key:
        ends = pd.DatetimeIndex(months + pd.offsets.MonthEnd(0))
        return _za_policy(ends) + np.where(ends >= "2001-09-05", 3.5, 3.0)
    return _yield_path(key, months, 0.25 if "GSTBILY" in key else 0, _NZ_OFFSET if key.startswith("NZL.") else _ZA_OFFSET)


def imf_series(url: str) -> bytes:
    """The IMF's SDMX answer for South Korea's, India's, China's, Mexico's, South Africa's, Brazil's, Switzerland's, Sweden's, New Zealand's, Iceland's, Poland's, Czechia's, Hungary's or Romania's series asked (``imf_data.parse_imf_series``, ``parse_imf_monthly``), whole whatever year is asked from: a ``Series`` a key, its dimensions in its attributes."""
    flow, asked = url.split("/data/", 1)[1].split(",", 1)[1].split("/", 1)
    series = []
    for codes in itertools.product(*(part.split("+") for part in asked.split("."))):
        key = ".".join(codes)
        first, last, *ends = _IMF_SERIES.get(key) or _IMF_RATES[key]
        periods = pd.period_range(first, last, freq=codes[-1] if codes[-1] != "A" else "Y")
        values = _growth(periods.to_timestamp(), *ends, key) if ends else _imf_rate(key, periods)
        names = {"M": "%Y-M%m", "Q": "%Y-Q%q", "A": "%Y"}[codes[-1]]
        rows = [(period.strftime(names), f"{value:.6g}" if codes[-1] == "M" or flow == "CPI" else f"{value:.0f}") for period, value in zip(periods, values)]
        rows = ([(f"{int(first) - 1}", "")] if codes[-1] == "A" else []) + rows
        rows = [(period, "" if period in _IMF_LACKING.get(key, ()) else "0" if period in _IMF_ZEROS.get(key, ()) else value) for period, value in rows]
        attributes = "".join(f' {name}="{code}"' for name, code in zip(_IMF_DIMENSIONS[flow], codes))
        observations = "".join(f'<Obs TIME_PERIOD="{period}"' + (f' OBS_VALUE="{value}"' if value else "") + "/>" for period, value in rows)
        series.append(f"<Series{attributes}>{observations}</Series>")
    return ('<?xml version="1.0" encoding="UTF-8"?><message:StructureSpecificData '
            'xmlns:message="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message"><message:DataSet>'
            f'{"".join(series)}</message:DataSet></message:StructureSpecificData>').encode()


# Australia (batch 14.3, decision 195, ``ratesplot.au_data``): its yields and cash rates, GDP, population, balance of
# payments and consumer prices, each in its source's own layout, its rates a little above the U.S.' as Australia's are.
_AU_OFFSET = 0.8
_AU_DAILY = {"FCMYGBAG2D": 2, "FCMYGBAG3D": 3, "FCMYGBAG5D": 5, "FCMYGBAG10D": 10}
# Each term's first day in the table's CSV (the 2-, 3- and 5-year's gap of 2013 kept), and in its old history.
_AU_CSV_FROM = {"FCMYGBAG2D": "2013-09-02", "FCMYGBAG3D": "2013-09-02", "FCMYGBAG5D": "2013-09-02", "FCMYGBAG10D": "2013-05-20"}
_AU_MONTHLY_FROM = {"FCMYGBAG2": "1995-01-31", "FCMYGBAG3": "1992-06-30", "FCMYGBAG5": "1972-01-31", "FCMYGBAG10": "1969-07-31"}
_AU_ABS = {  # key -> (first period, frequency, first value, last value, UNIT_MULT)
    "M3.GPM.10.AUS.Q": ("1959-07-01", "QS", 1_000.0, 740_000.0, 6),
    "1.3.TOT.AUS.Q": ("1981-07-01", "QS", 14_990_000.0, 27_920_000.0, 0),
    "1.10001.10.50.Q": ("1948-07-01", "QS", 2.5, 143.6, 0),
    "1.10001.10.50.M": ("2024-04-01", "MS", 96.4, 103.9, 0),
    "1.110.10.Q": ("1959-07-01", "QS", 500.0, 176_000.0, 6),
    "1.120.10.Q": ("1959-07-01", "QS", -530.0, -194_000.0, 6),
    "1.8710.10.Q": ("1959-07-01", "QS", 20.0, 32_000.0, 6),
    "1.8720.10.Q": ("1959-07-01", "QS", -60.0, -59_600.0, 6),
    "1.8110.10.Q": ("1959-07-01", "QS", 10.0, 4_900.0, 6),
    "1.8210.10.Q": ("1959-07-01", "QS", -15.0, -5_100.0, 6),
}
# The spreadsheets' series, $ million: (first quarter, first value, last value).
_AU_SHEETS = {
    **dict.fromkeys(("A3416708F", "A3399971L", "A3426527F", "A3431234W", "A3424715C"), ("1988-04-01", 1_000.0, 30_000.0)),
    **dict.fromkeys(("A3403130F", "A3429809J"), ("1988-04-01", 60_000.0, 890_000.0)),
    **dict.fromkeys(("A3422282W", "A3402380C", "A3429833J", "A3427856L", "A3426545K", "A3430703J", "A3428981T"),
                    ("1988-04-01", 8_000.0, 200_000.0)),
    "A2302108X": ("1959-07-01", 40.0, 15_700.0),
    "A2302143F": ("1972-07-01", 200.0, 10_300.0),
    "A2302175X": ("1972-07-01", 150.0, 5_400.0),
    "A2302174W": ("1972-07-01", 30.0, 14.0),
}


def au_yields(code: str, days: pd.DatetimeIndex) -> pd.Series:
    """A synthetic Australian yield of the term ``code`` names ("FCMYGBAG10D", or the monthly "FCMYGBAG10") at ``days``."""
    years = _AU_DAILY[code if code.endswith("D") else code + "D"]
    return pd.Series(_yield_path(f"AU{years}", days, years, _AU_OFFSET), index=days)


def au_cash_rates(days: pd.DatetimeIndex) -> pd.DataFrame:
    """The cash rate target (quarter points) and the interbank overnight cash rate (the target, a few points off it on some days)."""
    target = _quarter_points(_anchors(_SHORT, days) + _AU_OFFSET)
    market = np.round(target + _noise("AU_CASH", len(days), 0.02), 2)
    return pd.DataFrame({"FIRMMCRTD": target, "FIRMMCRID": market}, index=days)


def rba(url: str) -> bytes:
    """One of the Reserve Bank's table CSVs (``au_data.parse_rba_csv``): a title line, rows named in the first column, the
    Series ID row, then a row a business day ``20-May-2013``; an empty field before a series' first day."""
    if url.endswith("/f2-data.csv"):
        days = pd.bdate_range("2013-05-20", "2026-09-30")
        frame = pd.DataFrame({code: au_yields(code, days).where(days >= pd.Timestamp(first)) for code, first in _AU_CSV_FROM.items()})
        title = "F2 CAPITAL MARKET YIELDS \u2013 GOVERNMENT BONDS"
    else:
        frame = au_cash_rates(pd.bdate_range("2011-01-04", "2026-09-30"))
        title = "F1 INTEREST RATES AND YIELDS \u2013 MONEY MARKET"
    codes = list(frame.columns)
    lines = [title, "Title," + ",".join(f"synthetic {code}" for code in codes), "Frequency," + ",".join("Daily" for _ in codes),
             "", "Source," + ",".join("RBA" for _ in codes), "Series ID," + ",".join(codes)]
    for day, row in frame.iterrows():
        lines.append(f"{day:%d-%b-%Y}," + ",".join("" if pd.isna(value) else f"{value:g}" for value in row))
    return ("\r\n".join(lines) + "\r\n").encode("cp1252")


def _abs_period(day: pd.Timestamp, frequency: str) -> str:
    """A period as the ABS writes it: a quarter 2026-Q2, a month 2026-10."""
    return f"{day:%Y}-Q{day.quarter}" if frequency == "QS" else f"{day:%Y-%m}"


def abs_api(url: str) -> bytes:
    """The ABS data API's SDMX-CSV answer for the key asked (``au_data.parse_abs_csv``), an item list joined by "+" answered
    item by item; whole, whatever period it is asked from."""
    flow, key = url.split("/rest/data/")[1].split("/")
    parts = key.split(".")
    keys = [".".join([*parts[:1], item, *parts[2:]]) for item in parts[1].split("+")] if "+" in key else [key]
    names = [f"D{n}" for n in range(len(parts))]
    lines = [",".join(["DATAFLOW", *names, "TIME_PERIOD", "OBS_VALUE", "UNIT_MEASURE", "UNIT_MULT"])]
    for each in keys:
        first, frequency, start, end, multiplier = _AU_ABS[each]
        last = "2025-07-01" if each == "1.10001.10.50.Q" else "2026-09-01" if frequency == "MS" else "2026-04-01"
        dates = pd.date_range(first, last, freq=frequency)
        sign = -1.0 if start < 0 else 1.0
        values = sign * np.round(_growth(dates, abs(start), abs(end), f"ABS{each}"), 2 if multiplier == 0 and start < 1000 else 0)
        for day, value in zip(dates, values):
            lines.append(",".join([flow.replace(",", ":", 1).replace(",", "(") + ")", *each.split("."), _abs_period(day, frequency),
                                    f"{value:.12g}", "AUD", str(multiplier)]))
    return ("\n".join(lines) + "\n").encode()


def au_sheet(code: str) -> pd.Series:
    """One synthetic series of the ABS's spreadsheets, $ million, each quarter dated by its last day."""
    first, start, end = _AU_SHEETS[code]
    quarters = pd.date_range(first, "2026-04-01", freq="QS")
    values = np.round(_growth(quarters, start, end, f"ABSXL{code}"))
    return pd.Series(values, index=pd.DatetimeIndex([day + pd.offsets.QuarterEnd(0) for day in quarters]))


def synth(key: tuple):
    """Return the synthetic answer to one download-cache key; KeyError for a source with none."""
    if key[0] == "fred":
        return fred(key[1])
    tag, url, params = key
    if "raw.githubusercontent.com/" in url:  # the page's (9.48): the synthetic bake's own file, so none newer
        baked = importlib.import_module("ratesplot.baked")
        return _response(baked.data_file(*url.removesuffix(".csv").rsplit("/", 2)[1:]).read_bytes())
    if "bankofcanada.ca/valet" in url:
        return _response(valet(url, params))
    if "statcan.gc.ca/n1/tbl/csv/" in url:
        return _response(statcan(url.rsplit("/", 1)[-1].split("-")[0]))
    if "statcan.gc.ca/t1/wds/rest/getDataFromVectorByReferencePeriodRange" in url:
        return _response(statcan_wds(params))
    if "bankofengland.co.uk/boeapps/database" in url:
        return _response(iadb(params))
    if "bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/" in url:
        return _response(_uk_curve_zip(url))
    if "ons.gov.uk" in url:
        return _response(ons(url.split("/timeseries/")[1].split("/")[0].upper()))
    if "api.statistiken.bundesbank.de/rest/download/" in url or "api.statistiken.bundesbank.de/rest/data/" in url:
        return _response(bundesbank(url))
    if "data-api.ecb.europa.eu/service/data/" in url:
        return _response(ecb_together(url))
    if "ec.europa.eu/eurostat/api/dissemination" in url:
        return _response(eurostat(url, params))
    if "bpstat.bportugal.pt/data/v1/" in url:
        return _response(bpstat(params))
    if "webstat.banque-france.fr/api/explore/" in url:
        return _response(webstat(params))
    if "www.bde.es/webbe/es/estadisticas/compartido/datos/csv/ti_1_3.csv" in url:
        return _response(bde())
    if "mof.go.jp/english/policy/jgbs/" in url:
        return _response(mof(url))
    if "stat-search.boj.or.jp/api/v1/getDataCode" in url:
        return _response(boj(params))
    if "api.imf.org/external/sdmx/2.1/data/IMF.STA,CPI/JPN" in url:
        return _response(imf_cpi())
    if "api.imf.org/external/sdmx/2.1/data/IMF." in url and any(f"/{nation}." in url for nation in ("KOR", "IND", "CHN", "MEX", "ZAF", "BRA", "CHE", "SWE", "NZL", "ISL")):
        return _response(imf_series(url))
    if "rba.gov.au/statistics/tables/csv/" in url:
        return _response(rba(url))
    if "data.api.abs.gov.au/rest/data/" in url:
        return _response(abs_api(url))
    if "api.statbank.dk/v1/data/DNRENTD/CSV" in url:
        return _response(statbank(params))
    if "stats.bis.org/api/v1/data/WS_CBPOL/D.NO/" in url:
        return _response(bis())
    if "stats.bis.org/api/v1/data/WS_CBPOL/D.KR/" in url:
        return _response(bis_kr())
    if "stats.bis.org/api/v1/data/WS_CBPOL/D.IN/" in url:
        return _response(bis_in())
    if "stats.bis.org/api/v1/data/WS_CBPOL/D.CN/" in url:
        return _response(bis_cn())
    if "stats.bis.org/api/v1/data/WS_CBPOL/D.ZA/" in url:
        return _response(bis_za())
    if "stats.bis.org/api/v1/data/WS_CBPOL/D.CH/" in url:
        return _response(bis_ch())
    if "stats.bis.org/api/v1/data/WS_CBPOL/D.NZ/" in url:
        return _response(bis_nz())
    if "stats.bis.org/api/v1/data/WS_CBPOL/D.IS/" in url:
        return _response(bis_is())
    if (asked := re.search(r"stats\.bis\.org/api/v1/data/WS_CBPOL/D\.(PL|CZ|HU|RO)/", url)) is not None:  # their prices, and their offices, no drawing asks for
        return _response(bis_ce(asked[1]))
    if "stats.bis.org/api/v1/data/WS_LONG_CPI/M.IS.628/" in url:
        return _response(bis_is_prices())
    if "stats.bis.org/api/v1/data/WS_LONG_CPI/M.ZA.628/" in url:
        return _response(bis_za_prices())
    if "tesourotransparente.gov.br/" in url:  # the bake asks its first bytes, which the key's tag names (http.br_get); no drawing does
        whole = br_treasury_file()
        return _response(whole[: int(tag.rsplit(" ", 1)[1])] if " first " in tag else whole)
    if "api.bcb.gov.br/dados/serie/bcdata.sgs." in url:
        return _response(br_bank(url, params))
    if "data.ssb.no/api/v0/en/table/10748" in url:  # a POST: its payload the key's third part (http.ssb_post)
        return _response(ssb(json.loads(params)))
    if "banxico.org.mx/SieAPIRest/service/v1/series/" in url:
        return _response(sie(url))
    if "api.frankfurter.dev/v2/rates" in url:
        return _response(frankfurter(params))
    raise KeyError(f"no synthetic source for {key!r}")


# Gold and silver (54.13, ``ratesplot.metals``): a made-up dollar price a troy ounce, one path from which every source
# answers, so that their joins are the program's own.
_METAL_ENDS = {"XAU": (60.0, 3900.0), "XAG": (2.5, 44.0), "XPT": (84.0, 1450.0), "XPD": (24.0, 980.0)}
# The other commodities the World Bank prices by the month (56.2 (b)), the same way: dollars a tonne, a million Btu.
_MONTHLY_ENDS = {"CPR": (700.0, 13000.0), "WHT": (60.0, 280.0), "RIC": (105.0, 510.0), "SOY": (92.0, 520.0), "MAZ": (45.0, 215.0), "EUG": (0.4, 27.0), "LNG": (0.9, 16.5), "HHG": (0.14, 3.1),
                 "ALU": (520.0, 3000.0), "NKL": (1600.0, 15500.0), "ZNC": (250.0, 2900.0), "LED": (200.0, 2000.0), "TIN": (2200.0, 35000.0), "IRO": (11.0, 95.0), "COA": (8.0, 140.0),
                 "COF": (0.95, 8.0), "COC": (0.6, 6.0), "SUG": (0.07, 0.35), "CTN": (0.65, 1.7), "BEE": (0.7, 7.0)}
# Alberta's two (56.10), read from its files alone: U.S. dollars a barrel, Canadian dollars a gigajoule, each file's first month and last.
_ALBERTA_ENDS = {"WCS": (33.0, 62.0, "2005-01-01", "2026-09-01"), "AECO": (3.7, 1.7, "2011-01-01", "2026-08-01"), "MKT": (1.56, 1.9, "1988-01-01", "1993-12-01"),
                 "AVG": (1.9, 3.75, "1994-01-01", "2010-12-01"), "AVGW": (1.8, 3.7, "1994-01-01", "2010-12-01")}
# A month of AECO's at less than zero, which no real one has been, so that the made-up charts draw its group at its average (``level_groups``).
_ALBERTA_BELOW_ZERO = {pd.Timestamp("2024-09-01"): -0.35}
# Governments' revenue over twelve months (batch 58.1), read from its files alone: each nation's general government's first figure
# and last, in its currency, the day of the first, and how its figures are dated (by the quarter, or the year ending then); the
# levels' as shares of it.
_REVENUE_ENDS = {
    "us": (1.1e10, 9.3e12, "1929-12-31", "QE"), "cdn": (1.2e10, 1.4e12, "1961-12-31", "QE"), "uk": (3.7e9, 1.2e12, "1946-12-31", "QE"), "de": (8.7e11, 2.2e12, "1995-12-31", "QE"),
    "fr": (6.2e11, 1.6e12, "1995-12-31", "QE"), "pt": (3.3e10, 1.4e11, "1995-12-31", "QE"), "it": (4.4e11, 1.1e12, "1995-12-31", "QE"), "es": (1.7e11, 7.5e11, "1995-12-31", "QE"),
    "nl": (1.5e11, 5.2e11, "1995-12-31", "QE"), "fi": (7.9e9, 1.5e11, "1975-12-31", "QE"), "ie": (2.1e10, 1.5e11, "1995-12-31", "QE"), "dk": (5.7e11, 1.5e12, "1995-12-31", "QE"),
    "no": (5.2e11, 3.4e12, "1995-12-31", "QE"), "ch": (1.3e11, 3.0e11, "1995-12-31", "QE"), "se": (1.1e12, 3.2e12, "1995-12-31", "QE"), "is": (2.4e11, 2.2e12, "1998-12-31", "QE"),
    "pl": (1.5e11, 1.8e12, "1995-12-31", "QE"), "cz": (6.5e11, 3.6e12, "1995-12-31", "QE"), "hu": (2.7e12, 3.8e13, "1995-12-31", "QE"), "ro": (2.5e9, 7.0e11, "1995-12-31", "QE"),
    "eu": (2.9e12, 8.9e12, "1995-12-31", "QE"), "jp": (1.5e14, 2.3e14, "1994-12-31", "YE"), "kr": (5.4e11, 9.0e14, "1970-12-31", "YE"), "au": (3.3e9, 1.1e12, "1960-06-30", "YE-JUN"),
    "mx": (1.6e12, 8.2e12, "2003-12-31", "YE"), "nz": (2.8e10, 1.7e11, "1987-06-30", "YE-JUN"), "za": (9.1e9, 2.6e12, "1978-03-31", "YE-MAR"), "cn": (4.8e12, 3.3e13, "2005-12-31", "YE"),
    "br": (1.4e12, 5.3e12, "2010-12-31", "QE"), "in": (7.7e11, 7.2e13, "1989-03-31", "YE-MAR"),
}
_REVENUE_SHARES = {"all": 1.0, "f": 0.6, "p": 0.35, "m": 0.25, "n": 0.5}


def metal_prices(metal: str, days: pd.DatetimeIndex) -> pd.Series:
    first, last = (_METAL_ENDS | _MONTHLY_ENDS)[metal]
    every = pd.bdate_range("1960-01-01", "2026-10-01")
    return pd.Series(np.round(_growth(every, first, last, "metal" + metal), 4), index=every).reindex(days, method="ffill")


def alberta_prices(code: str) -> pd.Series:
    """One of Alberta's baked files (``commodities.ALBERTA_SERIES_READ``), every month."""
    first, last, begins, ends = _ALBERTA_ENDS[code]
    months = pd.date_range(begins, ends, freq="MS")
    values = pd.Series(np.round(_growth(months, first, last, "alberta" + code), 2), index=months)
    if code == "AECO":
        values.update(pd.Series(_ALBERTA_BELOW_ZERO))
    if code in ("AVG", "AVGW"):  # the months without a figure, worked out, in the one file, and the others in the other
        without = values.index.isin(pd.DatetimeIndex(importlib.import_module("ratesplot.alberta_data").NO_CALCULATION))
        values = values.loc[without if code == "AVGW" else ~without]
    return values


def frankfurter(params: tuple) -> bytes:
    """Frankfurter's JSON for the metal and days asked, each weekday, Friday's repeated on the weekend, as it does."""
    asked = dict(params)
    days = pd.date_range(asked["from"], min(asked.get("to", "2026-10-01"), "2026-10-01"))
    prices = metal_prices(asked["base"], days)
    return json.dumps([{"date": f"{day:%Y-%m-%d}", "base": asked["base"], "quote": "USD", "rate": float(price)} for day, price in prices.items()]).encode()


# Denmark's policy and overnight rates (batch 14.3, decision 212, ``ratesplot.dk_data``), Statistics Denmark's table
# DNRENTD: each series' first day and last, or None where it goes on; outside them the table gives 0.0000 for the
# overnight rates, ".." for the rest, as it does.
_STATBANK_DAYS = {
    "ODKNAA": ("1987-08-03", None), "OIBNAA": ("1992-04-01", None), "PDRNAA": ("2017-03-01", "2022-03-31"), "DESNAA": ("2022-04-01", None),
}


def statbank(params: tuple) -> bytes:
    """Statistics Denmark's CSV answer for the series asked, whole whatever days are asked (``Tid``), as the other baked sources' are."""
    days = pd.bdate_range("1983-05-10", "2026-09-30")
    official = _quarter_points(_anchors(_SHORT, days) + 0.3)
    lines = ["LAND;OPGOER;INSTRUMENT;TID;INDHOLD"]
    for code in dict(params)["INSTRUMENT"].split(","):
        first, last = (None if day is None else pd.Timestamp(day) for day in _STATBANK_DAYS[code])
        overnight = code in ("PDRNAA", "DESNAA")
        values = np.round(official + _noise("statbank" + code, len(days), 0.01) - 0.05, 4) if overnight else official
        for day, value in zip(days, values):
            within = day >= first and (last is None or day <= last)
            text = f"{value:.4f}" if within else "0.0000" if overnight else ".."
            lines.append(f"DK;E;{code};{day:%YM%mD%d};{text}")
    return ("\ufeff" + "\r\n".join(lines) + "\r\n").encode("utf-8")


# Norway's policy rate (batch 14.3, decision 215, ``ratesplot.no_data``): the BIS's daily series, every calendar day
# from 1986-03-03, NaN on weekends as the BIS gives it; the credit facility rate's 30 and 50 % of 1986-05, as published.
def bis() -> bytes:
    """The BIS's CSV answer for Norway's policy rate (``bis_data.parse_bis_csv``), whole whatever days are asked (``startPeriod``), as the other baked sources' are."""
    days = pd.date_range("1986-03-03", "2026-09-30", freq="D")
    values = pd.Series(_quarter_points(_anchors(_SHORT, days) + 0.8), index=days)
    values["1986-05-05":"1986-05-06"] = 30.0
    values["1986-05-07":"1986-05-11"] = 50.0
    lines = ["FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE"]
    for day, value in values.items():
        lines.append(f"D,NO,{day:%Y-%m-%d},{'NaN' if day.dayofweek >= 5 else f'{value:g}'}")
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def bis_kr() -> bytes:
    """The BIS's CSV answer for South Korea's policy rate (batch 14.3, decision 260), every calendar day from 1999-05-06, NaN on weekends, whole whatever days are asked."""
    days = pd.date_range("1999-05-06", "2026-09-30", freq="D")
    values = pd.Series(_quarter_points(_anchors(_SHORT, days) + _KR_OFFSET), index=days)
    lines = ["FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE"]
    lines += [f"D,KR,{day:%Y-%m-%d},{'NaN' if day.dayofweek >= 5 else f'{value:g}'}" for day, value in values.items()]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


# The Reserve Bank of India's series (batch 14.3, decision 264), each from its first month or fiscal year; the yields without
# the stretches the Bank's tables lack.
_RBI_GAPS = (("2005-04-01", "2008-03-01"), ("2011-07-01", "2013-03-01"))
_RBI_FIRST = {"1Y": "1996-05-01", "10Y": "1996-05-01", "20Y": "2001-05-01", "30Y": "2002-08-01"}
_RBI_YEARLY = {  # its first and last fiscal year's end, first and last value, rupees
    "INTEREST.GENERAL": ("1997-03-31", "2025-03-31", 0.70e12, 16.9e12), "INTEREST.CENTRE": ("1988-03-31", "2026-03-31", 0.11e12, 12.7e12),
    "INTEREST.STATES": ("1988-03-31", "2025-03-31", 0.05e12, 5.6e12), "DEBT.CENTRE": ("1999-03-31", "2025-03-31", 10.1e12, 186e12),
    "DEBT.STATES": ("1999-03-31", "2025-03-31", 4.0e12, 94e12),
}


def rbi_series(code: str) -> pd.Series:
    """One of the Reserve Bank of India's series as the bake holds it (``in_data.RBI_SERIES_READ``)."""
    if code in _RBI_YEARLY:
        first, last, start, end = _RBI_YEARLY[code]
        dates = pd.date_range(first, last, freq="YE-MAR")
        values = np.round(_growth(dates, start, end, code), -7)
    elif code == "REPO_RATE":
        dates = pd.date_range("2026-08-07", "2026-08-28", freq="7D")  # the weeks after the BIS's days (``bis_in``) and one of them
        values = _quarter_points(_anchors(_SHORT, dates) + 1.5)
    elif code.startswith("YIELD."):
        term = code.removeprefix("YIELD.")
        dates = pd.date_range(_RBI_FIRST.get(term, "1996-04-01"), "2026-06-01", freq="MS")
        values = _yield_path(code, dates, int(term[:-1]), _IN_OFFSET)
    else:
        first, last, years, offset = {"CALL_RATE": ("2010-04-01", "2026-06-01", 0, 1.4), "HOUSING_LOANS": ("2020-04-01", "2026-07-01", 10, 4.0)}[code]
        dates = pd.date_range(first, last, freq="MS")
        values = _yield_path(code, dates, years, offset)
    series = pd.Series(values, index=pd.DatetimeIndex(dates, name="DATE"), dtype=float)
    for first, last in _RBI_GAPS if code.startswith("YIELD.") else ():
        series = series.loc[(series.index < first) | (series.index > last)]
    return series


def bis_in() -> bytes:
    """The BIS's CSV answer for India's policy rate (batch 14.3, decision 264), every calendar day from 1946-01-01, NaN on weekends, whole whatever days are asked: to 2026-08-14 alone, before the End the cases are pinned to, as India's days reach the BIS weeks late."""
    days = pd.date_range("1946-01-01", "2026-08-14", freq="D")
    values = pd.Series(_quarter_points(_anchors(_SHORT, days) + 1.5), index=days)
    lines = ["FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE"]
    lines += [f"D,IN,{day:%Y-%m-%d},{'NaN' if day.dayofweek >= 5 else f'{value:g}'}" for day, value in values.items()]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def bis_cn() -> bytes:
    """The BIS's CSV answer for China's lending rate (batch 14.3, decision 271), every calendar day from 1996-01-01, NaN on weekends and over a month without a figure (2025-03-20 to 04-19), whole whatever days are asked: to 2026-08-20, before the End the cases are pinned to."""
    days = pd.date_range("1996-01-01", "2026-08-20", freq="D")
    values = pd.Series(_quarter_points(_anchors(_SHORT, days) + 2.0), index=days)
    lacking = (days.dayofweek >= 5) | ((days >= "2025-03-20") & (days <= "2025-04-19"))
    lines = ["FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE"]
    lines += [f"D,CN,{day:%Y-%m-%d},{'NaN' if none else f'{value:g}'}" for (day, value), none in zip(values.items(), lacking)]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def bis_za() -> bytes:
    """The BIS's CSV answer for South Africa's policy rate (batch 14.3), every calendar day from 1980-12-31, NaN on Sundays alone, as the BIS gives it, whole whatever days are asked."""
    days = pd.date_range("1980-12-31", "2026-09-30", freq="D")
    lines = ["FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE"]
    lines += [f"D,ZA,{day:%Y-%m-%d},{'NaN' if day.dayofweek == 6 else f'{value:g}'}" for day, value in zip(days, _za_policy(days))]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def bis_nz() -> bytes:
    """The BIS's CSV answer for New Zealand's policy rate (batch 14.3), every calendar day from 1985-01-01, NaN on weekends and before 1985-01-04, whole whatever days are asked: to 1999-03-16 a market's rate, moving by hundredths, 265 % at its highest, then one set in steps."""
    days = pd.date_range("1985-01-01", "2026-09-30", freq="D")
    path = _anchors(_SHORT, days) + _NZ_OFFSET
    market = np.round(path + _anchors([("1985-01-01", 5.0), ("1985-03-01", 25.0), ("1985-03-08", 255.0), ("1985-03-20", 8.0), ("1987-04-27", 24.0), ("1999-03-16", 0.0)], days), 2)
    values = np.where(days < "1999-03-17", np.where(days == "1985-03-08", 265.0, market), np.maximum(_quarter_points(path), 0.25))
    lines = ["FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE"]
    lines += [f"D,NZ,{day:%Y-%m-%d},{'NaN' if day.dayofweek >= 5 or day < pd.Timestamp('1985-01-04') else f'{value:g}'}" for day, value in zip(days, values)]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def bis_is() -> bytes:
    """The BIS's CSV answer for Iceland's policy rate (batch 14.3), every calendar day from 1998-03-01, NaN on weekends, whole whatever days are asked: set in steps, 18 % from 2008-10-28 to 2009-03-18, never under 0.75."""
    days = pd.date_range("1998-03-01", "2026-09-30", freq="D")
    values = np.where((days >= "2008-10-28") & (days <= "2009-03-18"), 18.0, np.maximum(_quarter_points(_anchors(_SHORT, days) + _IS_OFFSET), 0.75))
    lines = ["FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE"]
    lines += [f"D,IS,{day:%Y-%m-%d},{'NaN' if day.dayofweek >= 5 else f'{value:g}'}" for day, value in zip(days, values)]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def bis_is_prices() -> bytes:
    """The BIS's CSV answer for Iceland's consumer prices (batch 14.3), the index, monthly from 1939-01, whole whatever months are asked: 37,000 times higher at its end, so ten decimals."""
    months = pd.date_range("1939-01-01", "2026-09-01", freq="MS")
    lines = ["FREQ,REF_AREA,UNIT_MEASURE,TIME_PERIOD,OBS_VALUE"]
    lines += [f"M,IS,628,{month:%Y-%m},{value:.10f}" for month, value in zip(months, _growth(months, 0.00522, 191.0, "M.IS.628"))]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


# Statistics Iceland's three tables (batch 14.3, ``ratesplot.is_data``), for the bake alone: each one's securities and loans at the
# first and last year's end, in millions of krónur; a local government has no securities, so its table no row of them.
_IS_TABLES = {"THJ05181": ((61_000, 2_150_000), (204_000, 650_000)), "THJ05281": ((58_000, 2_080_000), (165_000, 337_000)), "THJ05381": (None, (43_800, 389_600))}


def statice(table: str) -> dict:
    """Statistics Iceland's JSON-stat 2 answer for one of its tables whole, 1998 to 2025: its assets, its liabilities, the securities, all loans and the loans at home and abroad they are made of, and what is no debt; no loan's figure for the year after them, one not yet published."""
    years = pd.date_range("1998-12-31", "2025-12-31", freq="YE")
    securities, loans = (None if ends is None else np.round(_growth(years, *ends, f"{table} {name}")) for name, ends in zip(("securities", "loans"), _IS_TABLES[table]))
    home = np.round(loans * 0.7)
    rows = {"32 Financial assets": loans * 2, "33 Liabilities": loans * 3, **({} if securities is None else {"3313 Securities other than shares": securities}),
            "33x4 Loans": loans, "3314 Domestic loans": home, "3324 Foreign loans": loans - home, "3318 Other accounts payable": loans * 0.2}
    values = [figure for name, row in rows.items() for figure in (*(float(value) for value in row), None if name == "33x4 Loans" else 1.0)]
    codes = [str(day.year) for day in years] + ["2026"]
    return {
        "class": "dataset", "id": ["Eining", "Skipting", "Ár"], "size": [1, len(rows), len(codes)],
        "dimension": {
            "Eining": {"category": {"index": {"0": 0}, "label": {"0": "Million ISK"}}},
            "Skipting": {"category": {"index": {str(place): place for place in range(len(rows))}, "label": {str(place): name for place, name in enumerate(rows)}}},
            "Ár": {"category": {"index": {code: place for place, code in enumerate(codes)}, "label": {code: code for code in codes}}},
        },
        "value": values,
    }


def bis_za_prices() -> bytes:
    """The BIS's CSV answer for South Africa's consumer prices (batch 14.3), the index, monthly from 1922-01, whole whatever months are asked: its columns the policy rates' and the unit's, as its bulk file names it."""
    months = pd.date_range("1922-01-01", "2026-09-01", freq="MS")
    lines = ["FREQ,REF_AREA,UNIT_MEASURE,TIME_PERIOD,OBS_VALUE"]
    lines += [f"M,ZA,628,{month:%Y-%m},{value:.4f}" for month, value in zip(months, _growth(months, 0.85, 221.0, "M.ZA.628"))]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


# Sweden's policy rates and its overnight rate (batch 14.3, ``ratesplot.se_data``): each one's first and last day, the last two
# weeks of a rate still published among the days a recent part is asked for.
_RIKSBANK_RATES = {
    "SECBDISCEFF": ("1907-11-11", "2002-06-28"), "SECBMARGEFF": ("1987-01-30", "1994-05-31"), "SECBREPOEFF": ("1994-06-01", "2026-09-30"),
    "SWESTR": ("2021-09-01", "2026-09-29"),
}


def riksbank_series(code: str) -> pd.Series:
    """One of the Riksbank's series, whole (batch 14.3): a yield as ``bde_series``'; a policy rate in quarter points on a point under the U.S. short rate, the marginal one 500 % on 1992-09-17 and 18; SWESTR a tenth under it, lower on each year's last banking day."""
    if code in _RIKSBANK_YIELDS:
        euro, (years, first, gaps) = _RIKSBANK_YIELDS[code]
        dates = pd.bdate_range(first, "2026-09-30")
        for start, end in gaps:
            dates = dates[(dates < start) | (dates >= end)]
        return pd.Series(_yield_path(code, dates, years, euro.offset), index=dates)
    days = pd.bdate_range(*_RIKSBANK_RATES[code])
    values = pd.Series(np.round((_anchors(_SHORT, days) - 1.0) * 4) / 4, index=days)
    if code == "SECBMARGEFF":
        values["1992-09-17":"1992-09-18"] = 500.0
    if code == "SWESTR":
        values = values - 0.11
        values[values.groupby(values.index.year).tail(1).index[:-1]] = -5.0
    return values


def riksbank(url: str) -> bytes:
    """The Riksbank's answer (``se_data``): of its interest rates the days asked for, of SWESTR's the same with the rest of what it gives of a day; on a bill's first day asked, its 0.0, a blank."""
    swestr = "/swestr/v1/all/" in url
    if swestr:
        code, query = url.split("/all/")[1].split("?")
        first, last = (part.split("=")[1] for part in query.split("&"))
    else:
        code, first, last = url.split("/Observations/")[1].split("/")
    values = riksbank_series(code).loc[first:last]
    if swestr:
        return json.dumps([{"rate": round(value, 3), "date": f"{day:%Y-%m-%d}", "pctl12_5": -0.2, "volume": 32942, "republication": False} for day, value in values.items()]).encode()
    rows = [{"date": f"{day:%Y-%m-%d}", "value": float(value)} for day, value in values.items()]
    if code.startswith("SETB") and rows:
        blank = values.index[0] - pd.offsets.BDay(1)
        rows.insert(0, {"date": f"{blank:%Y-%m-%d}", "value": 0.0})
    return json.dumps(rows).encode()


# Poland's, Czechia's, Hungary's and Romania's (batch 14.3, ``ratesplot.ce_data``): their policy and overnight rates on one path each, the
# U.S. short rate's with this much on it while their inflation came down; the first day of each policy rate.
_CE_OVER = {
    "PL": [("1993-01-16", 30.0), ("1995-01-01", 21.0), ("1998-02-25", 17.0), ("2001-06-01", 11.0), ("2005-01-24", 2.0), ("2010-01-01", 1.5)],
    "CZ": [("1993-01-01", 3.6), ("1997-04-30", 6.0), ("1997-05-15", 65.0), ("1997-07-01", 12.0), ("2002-01-02", 1.5), ("2010-01-01", 0.0)],
    "HU": [("1987-01-02", 3.5), ("1993-01-01", 10.0), ("1995-06-01", 22.0), ("2002-01-02", 7.0), ("2010-01-01", 5.0), ("2020-01-01", 1.0), ("2026-09-30", 2.0)],
    "RO": [("1999-02-01", 94.0), ("1999-04-15", 109.0), ("1999-09-01", 40.0), ("2003-01-06", 18.0), ("2006-01-01", 4.0), ("2015-01-01", 2.0)],
}
_CE_POLICY_FROM = {"PL": "1993-01-16", "CZ": "1995-12-08", "HU": "1987-01-02", "RO": "2003-01-06"}


def _ce_overnight(geo: str, days: pd.DatetimeIndex) -> np.ndarray:
    """The path of one of the four nations' overnight rates on ``days``."""
    return _anchors(_SHORT, days) + _anchors(_CE_OVER[geo], days)


def bis_ce(geo: str) -> bytes:
    """The BIS's CSV answer for one of the four's policy rates, every calendar day from its first, NaN on weekends, whole whatever days are asked: in quarter points, never under 0.05; Poland's 3 points higher to 1998-02-25, the Lombard rate."""
    days = pd.date_range(_CE_POLICY_FROM[geo], "2026-09-30", freq="D")
    values = np.maximum(_quarter_points(_ce_overnight(geo, days)), 0.05) + np.where((geo == "PL") & (days <= "1998-02-25"), 3.0, 0.0)
    lines = ["FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE"]
    lines += [f"D,{geo},{day:%Y-%m-%d},{'NaN' if day.dayofweek >= 5 else f'{value:g}'}" for day, value in zip(days, values)]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def bis_ce_prices(geo: str) -> bytes:
    """The BIS's CSV answer for Czechia's or Romania's consumer prices, the index, monthly from 1990-01 or 1990-10: for the bake alone, no drawing asking for it."""
    first, *ends = {"CZ": ("1990-01-01", 20.96, 171.2), "RO": ("1990-10-01", 0.028171, 210.9)}[geo]
    months = pd.date_range(first, "2026-09-01", freq="MS")
    lines = ["FREQ,REF_AREA,UNIT_MEASURE,TIME_PERIOD,OBS_VALUE"]
    lines += [f"M,{geo},628,{month:%Y-%m},{value:.8f}" for month, value in zip(months, _growth(months, *ends, f"M.{geo}.628"))]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


# The four's own offices, for the bake alone: each overnight rate's nation and first day, and the days of it that its office writes in its own
# way: two for which Narodowy Bank Polski gives the rate of the day before, as text with a star; two without a deal, in Czechia and in Romania.
_CE_OVERNIGHT = {"POLONIA": ("PL", "2005-01-24"), "CZEONIA": ("CZ", "2002-01-02"), "HUFONIA": ("HU", "2002-01-02"), "PMZ_RT": ("RO", "2005-01-03")}
_POLONIA_STARRED = ("2008-10-16", "2009-03-12")
_CE_NO_DEAL = {"CZEONIA": ("2019-01-03", "2020-01-07"), "PMZ_RT": ("2012-05-02", "2026-09-22")}
_CE_LAST = "2026-09-30"


@functools.cache
def ce_series(code: str) -> pd.Series:
    """One of the four nations' own offices' series, whole, by its baked file's name: an overnight rate; a yield by the day, as ``bde_series``'; Hungary's at the month ends ("en0904.10Y"), 1997-02 to 2001-12, the 10-year from 1999-01."""
    if code in _CE_YIELDS:
        euro, (years, first, _gaps) = _CE_YIELDS[code]
        dates = pd.bdate_range(first, _CE_LAST)
        if euro.daily_source == "akk":
            dates = dates.drop(pd.Timestamp("2021-12-31"))  # between the ended workbook's last day and the renewed one's first
        return pd.Series(_yield_path(code, dates, years, euro.offset), index=dates)
    if code.startswith("en0904."):
        euro, (years, _first, _gaps) = _CE_YIELDS[code.replace("en0904", "BENCHMARK")]
        ends = pd.date_range("1999-01-31" if years == 10 else "1997-02-28", "2001-12-31", freq="ME")
        return pd.Series(np.round(_yield_path(code, ends, years, euro.offset) + 4.5, 4), index=ends)
    geo, first = _CE_OVERNIGHT[code]
    days = pd.bdate_range(first, _CE_LAST)
    values = pd.Series(np.round(_ce_overnight(geo, days) + _noise(code, len(days), 0.01), 2), index=days)
    if code == "POLONIA":
        for day in _POLONIA_STARRED:
            values[day] = values.loc[:day].iloc[-2]
    return values.drop(pd.DatetimeIndex(_CE_NO_DEAL.get(code, ())))


def _xls(sheets: dict[str, list[list]]) -> bytes:
    """An old Excel workbook (``.xls``, a BIFF5 stream as ``xlrd`` reads one): each sheet's rows by its name, a cell a number, a day (a Timestamp, in a date's format), text, or None for an empty one."""
    def record(kind: int, content: bytes = b"") -> bytes:
        return struct.pack("<HH", kind, len(content)) + content

    def begins(what: int) -> bytes:
        return record(0x0809, struct.pack("<HHHH", 0x0500, what, 0, 1996))

    def cell(row: int, column: int, value) -> bytes:
        if value is None:
            return b""
        if isinstance(value, str):
            text = value.encode("cp1252")
            return record(0x0204, struct.pack("<HHHH", row, column, 0, len(text)) + text)
        dated = isinstance(value, pd.Timestamp)
        return record(0x0203, struct.pack("<HHHd", row, column, int(dated), (value - pd.Timestamp("1899-12-30")).days if dated else float(value)))

    parts = [begins(0x0010) + b"".join(cell(at, column, value) for at, row in enumerate(rows) for column, value in enumerate(row)) + record(0x000A) for rows in sheets.values()]
    # Its code page, its days from 1900, its two formats of a cell: a number's and a day's (14, Excel's own).
    head = begins(0x0005) + record(0x0042, struct.pack("<H", 1252)) + record(0x0022, struct.pack("<H", 0)) + b"".join(record(0x00E0, struct.pack("<HH12x", 0, form)) for form in (0, 14))
    names = [name.encode("cp1252") for name in sheets]
    at = len(head) + sum(4 + 7 + len(name) for name in names) + 4
    listed = b""
    for name, part in zip(names, parts):
        listed += record(0x0085, struct.pack("<IHB", at, 0, len(name)) + name)
        at += len(part)
    return head + listed + record(0x000A) + b"".join(parts)


def _xlsx(rows) -> bytes:
    """A workbook of one sheet of ``rows``."""
    import openpyxl

    book = openpyxl.Workbook(write_only=True)
    sheet = book.create_sheet("sheet1")
    for row in rows:
        sheet.append(row)
    kept = io.BytesIO()
    book.save(kept)
    return kept.getvalue()


@functools.cache
def ce_office(url: str) -> bytes:
    """An answer of one of the four nations' own offices (``ce_data``), as each gives it: Narodowy Bank Polski's workbook of fractions, two days of it text with a star; a year of the Czech National Bank's text; the ÁKK's workbooks, its 15-year among their terms, the one renewed from 2022 and the ended one; the Magyar Nemzeti Bank's old workbooks, a day of HUFONIA in two sheets and one as text; the National Bank of Romania's tables from the day asked, the newest first, a dash for a day without a deal, a yield as its bid and its ask."""
    if "static.nbp.pl" in url:
        starred = pd.DatetimeIndex(_POLONIA_STARRED)
        return _xlsx([["Data wyliczenia", "Stawka", "Wolumen"], *([day.to_pydatetime(), f"{value:.2f}%*".replace(".", ",") if day in starred else round(value / 100, 6), 1000.0]
                                                                   for day, value in ce_series("POLONIA").items())])
    if "www.cnb.cz" in url:
        year = int(url.split("calendarYear=")[1])
        held = ce_series("CZEONIA")
        days = pd.bdate_range("2002-01-02", _CE_LAST)
        lines = [f"{day:%d %b %Y}|{'500|' + format(held[day], '.2f') if day in held.index else '0|'}" for day in days[days.year == year]]
        return "\n".join(["Date|Volume (CZK mio)|Rate", *lines, ""]).encode("utf-8-sig")
    if "documents.akk.hu" in url:
        ended = url.endswith("BENCHMARK_2021.xlsx")
        terms = {tenor: ce_series(f"BENCHMARK.{tenor}") for tenor in ("3M", "6M", "12M", "3Y", "5Y", "10Y", "20Y")}
        terms = {tenor: values.loc[:"2021-12-30"] if ended else values.loc["2022-01-03":] for tenor, values in terms.items()} | {"15Y": terms["10Y"].loc["2026-09-01":]}
        return _xlsx([["Date", "Settle Date", "Tenor", "Name", "Isin", "Maturity Date", "Yield"],
                      *([day.to_pydatetime(), day.to_pydatetime(), tenor, "2030/A", "HU0000", day.to_pydatetime(), value] for tenor, values in terms.items() for day, value in values.items())])
    if url.endswith("hufonia.xls"):
        values = ce_series("HUFONIA")
        sheets = {f"{year}": [["Date", "HUFONIA"] if year < 2020 else ["dátum", "átlag"], *([day, value] for day, value in values[values.index.year == year].items())] for year in range(2002, 2027)}
        sheets["2010"].append([pd.Timestamp("2011-01-03"), values["2011-01-03"]])
        sheets["2023"] = [[day, f"{value}" if day == pd.Timestamp("2023-04-26") else value] for day, value in sheets["2023"]]
        return _xls({"info": [["HUFONIA"]], **sheets})
    if url.endswith("en0904_benchmark.xls"):
        terms = {"3-month": "3M", "6-month": "6M", "1-year": "12M", "3-year": "3Y", "5-year": "5Y", "10-year": "10Y"}
        months = pd.date_range("1997-02-28", "2002-03-31", freq="ME")  # three months more than are kept
        held = {term: ce_series(f"en0904.{tenor}").reindex(months) for term, tenor in terms.items()}
        for term in held:
            held[term].loc["2002-01-01":] = 9.0
        rows = [["Benchmark yields"], [], [None] * 6 + ["percent"], ["End of the month", *terms]]
        for month in months:
            if month.month == 1:
                rows.append([])  # between two years
            rows.append([f"{month:%B %Y}" if month.month == 1 or month == months[0] else f"{month:%B}", *(None if np.isnan(values[month]) else values[month] for values in held.values())])
        return _xls({"benchmark": [*rows, [], ["Source: ÁKK"]]})
    table, first = re.search(r"cid=(\d+)&dfrom=([\d-]*)&", url).groups()
    first = pd.Timestamp("2000-01-01") if not first else pd.to_datetime(first, format="%d-%m-%Y")
    if table == "606":
        held = ce_series("PMZ_RT")
        days = pd.bdate_range(held.index[0], _CE_LAST)
        names, units, codes = ["Data", "Tranzactii - volum", "Tranzactii - rata dobanzii"], ["", "(mil. lei)", "(% p.a.)"], ["", "PMZ_VT", "PMZ_RT"]
        body = {day: ["500.0", f"{held[day]:.2f}"] if day in held.index else ["-", "-"] for day in days}
    else:
        tenors = ("6M", "12M", "3Y", "5Y", "10Y")
        held = {tenor: ce_series(f"TSFZ_{tenor}") for tenor in tenors}
        names, units, codes = ["Data", *(f"TS {side} {tenor}" for side in ("Bid", "Ask") for tenor in tenors)], ["", *["(%)"] * 10], ["", *(f"TSFZ_{tenor}{side}" for side in ("BID", "ASK") for tenor in tenors)]
        body = {day: [f"{held[tenor][day] + apart:.2f}" for apart in (0.05, -0.05) for tenor in tenors] for day in held["10Y"].index}
    rows = [["Nume clasa statistica:", "a table"], ["Nota:"], [""], names, units, codes, *([f"{day:%Y-%m-%d}", *cells] for day, cells in reversed(body.items()) if day >= first)]
    return ("\n".join(";".join(f'"{cell}"' for cell in row) for row in rows) + "\n").encode("utf-8-sig")


# Switzerland's (batch 14.3, ``ratesplot.snb_data``, ``ch_data``): its policy rate by the BIS, and the Swiss National Bank's cubes
# and feed in their own forms, which the bake alone asks for. Its yields and policy rate a point under the U.S. ones, and not
# held over nothing, so that both stand below it for years, as the real ones did.
_CH_OFFSET = -1.0
_CH_CUBE_ENDS = "2026-06-30"  # the yields' last month's end, before the feed's days
_CH_EDITIONS = {"rendeiduebd": "2026-07-01 14:30", "snbgwdzid": "2026-07-15 10:00", "zikrepro": "2026-07-01 14:30", "bopcurrq": "2026-06-23 09:00"}
_CH_PAYMENTS = {  # millions of francs a quarter, first and last
    "T0.E": (17_000.0, 118_000.0), "T0.A": (19_500.0, 95_000.0), "T4.E": (5_400.0, 42_000.0), "T4.A": (3_300.0, 47_000.0),
    "T7.E": (4_900.0, 48_000.0), "T7.A": (3_500.0, 45_000.0), "T9.E": (420.0, 14_000.0), "T9.A": (810.0, 18_000.0),
}


def _ch_yield(years: float, dates: pd.DatetimeIndex) -> np.ndarray:
    """A Swiss yield of term ``years`` on ``dates``, three decimals: one path for the bank's days, its feed's and the OECD's months, never held over 0."""
    shape = (1 - np.exp(-years / 3.0)) / (1 - np.exp(-10 / 3.0))
    days = pd.date_range("1955-01-01", "2026-09-30", freq="D")
    wander = pd.Series(_noise(f"CH{years}", len(days), 0.015), index=days).reindex(dates).to_numpy()
    return np.round(_anchors(_SHORT, dates) + _CH_OFFSET + _anchors(_SLOPE, dates) * shape + wander, 3)


def _ch_policy(days: pd.DatetimeIndex) -> np.ndarray:
    """Switzerland's policy rate on ``days``, in quarter points, below 0 where the path is; the BIS's and the bank's own."""
    return np.round((_anchors(_SHORT, days) + _CH_OFFSET) * 4) / 4


def bis_ch() -> bytes:
    """The BIS's CSV answer for Switzerland's policy rate (batch 14.3), every calendar day from 1946-01-01, NaN on weekends, whole whatever days are asked."""
    days = pd.date_range("1946-01-01", "2026-09-30", freq="D")
    lines = ["FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE"]
    lines += [f"D,CH,{day:%Y-%m-%d},{'NaN' if day.dayofweek >= 5 else f'{value:g}'}" for day, value in zip(days, _ch_policy(days))]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def ch_series(code: str) -> pd.Series:
    """One series of the bank's cubes, by its cube and codes ("rendeiduebd.CHF.10J"), whole: the yields on Mondays and month ends to 1997 and each weekday since, the 30-year from 1997-12-29."""
    cube, key = code.split(".", 1)
    if cube == "rendeiduebd":
        years = int(key.split(".")[1][:-1])
        days = pd.bdate_range("1988-01-04", _CH_CUBE_ENDS)
        month_ends = days[pd.Series(days.month, index=days).diff(-1).ne(0).to_numpy()]
        days = days[(days >= "1998-01-01") | (days.dayofweek == 0) | days.isin(month_ends)]
        days = days[days >= ("1997-12-29" if years == 30 else "1988-01-04")]
        return pd.Series(_ch_yield(years, days), index=days)
    if cube == "snbgwdzid":
        days = pd.bdate_range("2019-06-13", "2026-07-14")
        return pd.Series(_ch_policy(days), index=days)
    if cube == "zikrepro":
        variable = key == "M.MV"
        months = pd.date_range("1980-01-01" if variable else "2007-12-01", "2026-05-01", freq="MS")
        if variable:
            return pd.Series(np.round(np.maximum(_anchors(_SHORT, months) - 1.5, 2.6), 3), index=months)
        return pd.Series(np.round(np.maximum(_ch_yield({"20": 2, "30": 3, "50": 5, "10": 10}[key.split(".")[1]], months) + 1.4, 0.9), 3), index=months)
    quarters = pd.date_range("1983-03-31", "2026-03-31", freq="QE")
    return pd.Series(np.round(_growth(quarters, *_CH_PAYMENTS[key], "CH" + key), 4), index=quarters)


@functools.cache
def snb(url: str) -> bytes:
    """The Swiss National Bank's answer (``snb_data``): a cube's edition, its figures from the date asked, with a row without one and a row of a code the program doesn't read, or the feed of its rates, SARON and an old discount in it."""
    if "/public/rss/en/interestRates" in url:
        days = pd.bdate_range("2026-06-25", "2026-07-15")
        items = []
        for day, value in zip(days, _ch_yield(10, days)):
            for name, rate, unit, period in (("R10", f"{value:.3f}", "percent", day), ("SARH", "0.41", "percent", day), ("Discount", "25", "basis_points", pd.Timestamp("2023-04-13"))):
                items.append(f"<item><title>CH: {rate} {name} {period:%Y-%m-%d} SNB</title><cb:statistics><cb:country>CH</cb:country><cb:interestRate><cb:observation><cb:value>{rate}</cb:value>"
                             f"<cb:unit>{unit}</cb:unit><cb:decimals>3</cb:decimals></cb:observation><cb:rateName>{name}</cb:rateName><cb:observationPeriod><cb:frequency>daily</cb:frequency>"
                             f"<cb:period>{period:%Y-%m-%d}</cb:period></cb:observationPeriod></cb:interestRate></cb:statistics></item>")
        return ('<?xml version="1.0" encoding="UTF-8"?><rss xmlns:cb="http://www.cbwiki.net/wiki/index.php/Specification_1.2/" version="2.0"><channel>' + "".join(items) + "</channel></rss>").encode()
    cube, what = url.split("/cube/")[1].split("/", 1)
    if what == "lastUpdate":
        stamp = _CH_EDITIONS[cube].replace("-", "").replace(" ", "_").replace(":", "")
        return json.dumps({"editionDate": stamp, "publicSinceDate": stamp}).encode()
    query = dict(part.split("=", 1) for part in what.split("?", 1)[1].split("&"))
    dimensions = [codes.split(",") for codes in re.findall(r"D\d\(([^)]*)\)", query["dimSel"])]
    form = {"zikrepro": "%Y-%m", "bopcurrq": None}.get(cube, "%Y-%m-%d")

    def period(day: pd.Timestamp) -> str:
        return f"{day:%Y}-Q{day.quarter}" if form is None else f"{day:{form}}"

    rows = []
    for key in itertools.product(*dimensions):
        values = ch_series(".".join((cube, *key)))
        rows += [(period(day), key, f"{value:g}" if cube != "bopcurrq" else repr(float(value))) for day, value in values.items() if period(day) >= query["fromDate"]]
    if dimensions[-1] == ["LZ"]:
        rows.append((max(rows)[0], ("SARON",), "0.41"))
    else:
        rows.append((min(rows)[0], (dimensions[0][0], "XX"), "9.99"))
    rows.append(("1987-12-31" if form == "%Y-%m-%d" else "1979-12" if form else "1982-Q4", tuple(codes[0] for codes in dimensions), None))
    head = [f'"CubeId";"{cube}"', f'"PublishingDate";"{_CH_EDITIONS[cube]}"', "", ";".join(['"Date"', *(f'"D{at}"' for at in range(len(dimensions))), '"Value"'])]
    body = [";".join([f'"{day}"', *(f'"{code}"' for code in key), "" if value is None else f'"{value}"']) for day, key, value in sorted(rows, key=lambda row: (row[0], row[1]))]
    return ("\ufeff" + "\r\n".join([*head, *body]) + "\r\n").encode("utf-8")


# Brazil's Treasury's file of bond rates and its central bank's series (batch 14.3, ``ratesplot.tesouro_data``, ``bcb_data``,
# ``br_data``). The bonds of each kind: the day of the year they fall due, the years they do, how many years before that they are
# first offered, whether they follow prices. Without the bills due 2023-07-01 and 2024-01-01 the 1-year lacks 2022-07-04 to
# 11-24 and the 2-year the same days a year before, as the Treasury's own do.
_BR_OFFSET, _BR_REAL_OFFSET = 8.0, 2.5
_BR_BONDS = (
    ("Tesouro Prefixado", ("01-01", "07-01"), range(2005, 2031), 3.5, False),
    ("Tesouro Prefixado com Juros Semestrais", ("01-01",), range(2008, 2038, 2), 10.1, False),
    ("Tesouro IPCA+ com Juros Semestrais", ("08-15",), (2008, 2010, 2013, 2015, 2017, 2020, 2022, 2024, 2026, 2028, 2030, 2032, 2035, 2040, 2045, 2050, 2055, 2060), 40.5, True),
)
_BR_NEVER_SOLD = ("2023-07-01", "2024-01-01")
_BR_BANK = {  # number -> (first day, frequency, first value, last value), millions of reais; the rates are worked out in ``br_bank``
    "13761": ("2006-12-01", "MS", 1_336_645.0, 11_268_000.0), "4380": ("1990-02-01", "MS", 34_000.0, 1_140_000.0),
}


@functools.cache
def br_treasury_file() -> bytes:
    """Brazil's Treasury's file whole: the newest day first, a row a bond, decimal commas, Latin-1; some days without a rate, and a kind the program doesn't read."""
    days = pd.bdate_range("2004-12-31", "2026-09-30")
    rows = []
    for kind, due_days, years, offered, real in _BR_BONDS:
        for due in (pd.Timestamp(f"{year}-{day}") for year in years for day in due_days):
            left = (due - days).days.to_numpy() / 365.25
            on_offer = (left > 0.1) & (left < offered)
            if not on_offer.any() or (kind == _BR_BONDS[0][0] and f"{due:%Y-%m-%d}" in _BR_NEVER_SOLD):
                continue
            middle = _yield_path(f"BR{real}", days, np.maximum(left, 0.1), _BR_REAL_OFFSET if real else _BR_OFFSET)  # type: ignore[arg-type]
            rows.append(pd.DataFrame({"day": days, "kind": kind, "due": due, "middle": middle}).loc[on_offer])
    rows.append(pd.DataFrame({"day": days, "kind": "Tesouro Selic", "due": pd.Timestamp("2031-03-01"), "middle": 0.12}))
    table = pd.concat(rows).sort_values(["day", "kind", "due"], ascending=[False, True, True])
    table.loc[(table["day"] == "2010-06-02"), "middle"] = 0.0  # a day without rates: 0 bought and sold
    middle = table["middle"].to_numpy()
    buying, selling = ([f"{value:.2f}".replace(".", ",") for value in np.where(middle == 0, 0.0, middle + side)] for side in (-0.06, 0.06))
    due, day = (table[column].dt.strftime("%d/%m/%Y") for column in ("due", "day"))
    lines = (f"{kind};{end};{on};{low};{high};1.234,50;1.230,25;1.230,25" for kind, end, on, low, high in zip(table["kind"], due, day, buying, selling))
    head = "Tipo Titulo;Data Vencimento;Data Base;Taxa Compra Manha;Taxa Venda Manha;PU Compra Manha;PU Venda Manha;PU Base Manha"
    return ("\n".join([head, *lines]) + "\n").encode("latin-1")


def _br_target(days: pd.DatetimeIndex) -> np.ndarray:
    """The target for the Selic rate on ``days``, in quarter points."""
    return _quarter_points(_anchors(_SHORT, days) + _BR_OFFSET)


@functools.cache
def _br_bank_series(code: str) -> pd.Series:
    """Series ``code`` of the central bank's, whole: the target each calendar day, the Selic a tenth of a point under it each business day, the housing loans' rate by the month, the debt and GDP."""
    if code == "432":
        days = pd.date_range("1999-03-05", "2026-09-30", freq="D")
        values = _br_target(days)
    elif code == "1178":
        days = pd.bdate_range("1986-06-04", "2026-09-30")
        values = np.round(_br_target(days) - 0.1, 2)
    elif code == "20774":
        days = pd.date_range("2011-03-01", "2026-08-01", freq="MS")
        values = np.round(9.0 + _noise("BR20774", len(days), 0.15), 2)
    else:
        first, freq, start, end = _BR_BANK[code]
        days = pd.date_range(first, "2026-08-01", freq=freq)
        values = np.round(_growth(days, start, end, "BR" + code), 1)
    return pd.Series(values, index=days, dtype=float)


def br_bank(url: str, params: tuple) -> bytes:
    """The central bank's JSON answer for the series its address names (``bcb_data.parse_sgs``), between the days asked, or whole."""
    values = _br_bank_series(url.split("sgs.")[1].split("/")[0])
    asked = {name: pd.to_datetime(day, format="%d/%m/%Y") for name, day in params if name != "formato"}
    values = values.loc[asked.get("dataInicial") : asked.get("dataFinal")]
    return json.dumps([{"data": f"{day:%d/%m/%Y}", "valor": f"{value:.2f}"} for day, value in values.items()]).encode()


# China's Ministry of Finance's series and the World Bank's (batch 14.3, decisions 271 and 272): the yields on each weekday but
# in the holidays, one of them longer than a break in a line (2020), and a Saturday worked; the debt at the quarters' ends the
# real files have, two of them apart; the interest by year.
_CN_HOLIDAYS = (("2008-02-06", "2008-02-12"), ("2020-01-24", "2020-02-02"), ("2025-10-01", "2025-10-08"))
_CN_YIELDS_WORKED = ("2008-02-02", "2025-09-28")


def mofcn_series(code: str) -> pd.Series:
    """One of the ministry's series as the bake holds it (``cn_data.MOFCN_SERIES_READ``)."""
    if code.startswith("YIELD."):
        term = code.removeprefix("YIELD.")
        days = pd.bdate_range("2006-03-01", "2026-09-30")
        for first, last in _CN_HOLIDAYS:
            days = days[(days < first) | (days > last)]
        dates = days.union(pd.DatetimeIndex(_CN_YIELDS_WORKED))
        values = np.round(_yield_path(code, dates, int(term[:-1]) / (12 if term.endswith("M") else 1), 0.4), 2)
    elif code == "DEBT.LOCAL":
        dates = pd.DatetimeIndex(["2016-12-31", "2017-12-31", "2018-06-30", "2018-12-31", *pd.date_range("2019-06-30", "2026-06-30", freq="QE")])
        values = np.round(_growth(dates, 15.4e12, 58.8e12, code), -8)
    else:
        dates = pd.date_range("2018-12-31", "2025-12-31", freq="YE")
        values = np.round(_growth(dates, 175e9, 966e9, code), -6)
    return pd.Series(values, index=pd.DatetimeIndex(dates, name="DATE"), dtype=float)


# Mexico's debts of the World Bank's (batch 14.3): general government's, the states' and municipalities', and the public sector's, pesos.
_QPSD_MX = {"MEX.DP.DOD.DECT.CR.GG": (2.59e12, 18.8e12), "MEX.DP.DOD.DECT.CR.BC": (0.18e12, 0.66e12), "MEX.DP.DOD.DECT.CR.PS": (2.86e12, 21.0e12)}
# South Africa's general government's, rand, each quarter from 2010, a fall at 2016-Q1 as the World Bank's has.
_QPSD_ZA = {"ZAF.DP.DOD.DECT.CR.GG": (1.06e12, 6.92e12)}


def qpsd_series(code: str) -> pd.Series:
    """The World Bank's debt of China's central government as the bake holds it: half-years to 2019, then quarters, 2022's last lacking; Mexico's (``_QPSD_MX``), every quarter from 2008; South Africa's (``_QPSD_ZA``), from 2010."""
    if code in _QPSD_ZA:
        dates = pd.date_range("2010-03-31", "2026-03-31", freq="QE")
        values = _growth(dates, *_QPSD_ZA[code], code) * np.where(dates < "2016-01-01", 1.06, 1.0)
        return pd.Series(np.round(values, -5), index=pd.DatetimeIndex(dates, name="DATE"), dtype=float)
    if code in _QPSD_MX:
        dates = pd.date_range("2008-03-31", "2026-03-31", freq="QE")
        return pd.Series(np.round(_growth(dates, *_QPSD_MX[code], code), -5), index=pd.DatetimeIndex(dates, name="DATE"), dtype=float)
    dates = pd.date_range("2009-12-31", "2018-12-31", freq="2QE").union(pd.date_range("2019-06-30", "2026-03-31", freq="QE")).drop(pd.Timestamp("2022-12-31"))
    return pd.Series(np.round(_growth(dates, 6.0e12, 42.3e12, code), -8), index=pd.DatetimeIndex(dates, name="DATE"), dtype=float)


# Banco de México's series (batch 14.3, ``ratesplot.banxico_data``, ``mx_data``), by their ids. The bills' yields, daily: the
# term in years, and the first day. The bonds, daily: the term, the first day, whether real, and each one's part (its days
# left, its clean price or its coupon), a new bond every two years; the yield is ``_yield_path``'s, and the price is worked out
# from it here, a coupon at a time, not by the program's own rule.
_MX_OFFSET, _MX_REAL_OFFSET = 4.0, 0.5
_SIE_BILLS = {"SF45470": (28 / 365, "2003-05-16"), "SF45471": (0.25, "2003-05-16"), "SF45472": (0.5, "2003-05-16"), "SF45473": (1.0, "2003-05-16"),
              "SF349889": (2.0, "2022-10-13")}
_SIE_BONDS = {
    ids: (name, years, first, real) for name, years, first, real, ids in (
        ("MX3", 3, "2003-05-16", False, ("SF45427", "SF45448", "SF45475")), ("MX5", 5, "2003-05-16", False, ("SF45428", "SF45450", "SF45476")),
        ("MX10", 10, "2003-05-16", False, ("SF45430", "SF45454", "SF45478")), ("MX20", 20, "2003-10-30", False, ("SF45431", "SF45456", "SF45479")),
        ("MX30", 30, "2006-10-26", False, ("SF60720", "SF60721", "SF60723")), ("MXR10", 10, "2003-05-16", True, ("SF45432", "SF45458", "SF45480")),
        ("MXR20", 20, "2005-12-29", True, ("SF50761", "SF50765", "SF50763")), ("MXR30", 30, "2005-12-29", True, ("SF50762", "SF50767", "SF50764")),
    )
}
# The days a term has no price: the 5-year a month of 2022, the real 20-year from 2008 to 2021. The days its price is wrong, by
# how many points of yield, one of them in the last two months of the bake, where a drawing asks for it again.
_SIE_NO_PRICE = {"MX5": ("2022-03-07", "2022-04-06"), "MXR20": ("2008-01-09", "2021-04-21")}
_SIE_WRONG = {"MX10": {"2008-12-24": 0.8, "2026-06-12": -0.6}}
# The auctions' monthly means: the term, the first month, and the months without one.
_SIE_MONTHLY = {
    "SF282": (28 / 365, "1982-09-01", ("1983-07-01", "1985-02-01")), "SF3338": (0.25, "1978-01-01", None), "SF3270": (0.5, "1984-09-01", ("1985-07-01", "1987-03-01")),
    "SF3367": (1.0, "1990-11-01", ("1995-03-01", "1995-04-01")), "SF17990": (3, "2000-01-01", None), "SF18608": (5, "2000-05-01", ("2000-06-01", "2000-07-01")),
    "SF30057": (10, "2001-07-01", ("2001-08-01", "2001-09-01")),
}


def _sie_udi() -> pd.Series:
    """The unit the real bonds are paid in, every calendar day, to a week past the others' last."""
    days = pd.date_range("1995-04-04", "2026-10-10", freq="D")
    return pd.Series(np.round(_growth(days, 1.0, 8.9, "SP68257"), 6), index=days)


def _sie_bond(ids: tuple[str, ...]) -> dict[str, pd.Series]:
    """One term's bonds: the days left, the clean price (in pesos, a real one's times the UDI) and the coupon, by their ids."""
    name, years, first, real = _SIE_BONDS[ids]
    days = pd.bdate_range(first, "2026-09-30")
    if name in _SIE_NO_PRICE:
        days = days[(days < _SIE_NO_PRICE[name][0]) | (days > _SIE_NO_PRICE[name][1])]
    rates = _yield_path(name, days, years, _MX_REAL_OFFSET if real else _MX_OFFSET)
    for day, by in _SIE_WRONG.get(name, {}).items():
        rates[days == pd.Timestamp(day)] += by
    started = (days - pd.Timestamp(first)).days.to_numpy()
    left = (years * 364 - started % 728).astype(float)  # a new bond every two years
    coupon = np.where((started // 728) % 2 == 0, 8.0, 7.5) / (2.0 if real else 1.0)
    period, paid = rates / 100 * 182 / 360, coupon * 182 / 360
    to_next = left - 182 * (np.ceil(left / 182) - 1)
    price = -paid * (182 - to_next) / 182
    for at in range(int(np.ceil(left.max() / 182))):
        due = to_next + 182 * at
        worth = (paid + np.where(due == left, 100.0, 0.0)) / (1 + period) ** (due / 182)
        price = price + np.where(due <= left, worth, 0.0)
    if real:
        price = price * _sie_udi().reindex(days).to_numpy()
    return dict(zip(ids, (pd.Series(part, index=days) for part in (left, np.round(price, 6), coupon))))


def sie_series(code: str) -> pd.Series:
    """One of Banco de México's series whole, NaN where the service writes "N/E"."""
    for ids in _SIE_BONDS:
        if code in ids:
            return _sie_bond(ids)[code]
    if code in _SIE_BILLS:
        years, first = _SIE_BILLS[code]
        days = pd.bdate_range(first, "2026-09-30")
        values = pd.Series(_yield_path(code, days, years, _MX_OFFSET), index=days)
        if code == "SF45473":
            values.loc["2014-12-11":"2014-12-16"] = 0.0  # no figure, as the service has them
        return values
    if code in _SIE_MONTHLY:
        years, first, without = _SIE_MONTHLY[code]
        months = pd.date_range("1978-01-01" if first < "1990" else "1990-01-01" if first < "2000" else "2000-01-01", "2026-09-01", freq="MS")
        values = pd.Series(_yield_path(code, months, years, _MX_OFFSET), index=months).where(months >= first)
        return values if without is None else values.where((months < without[0]) | (months > without[1]))
    if code == "SP68257":
        return _sie_udi()
    if code == "SF61745":  # the target, every calendar day
        days = pd.date_range("2008-01-21", "2026-09-30", freq="D")
        return pd.Series(_quarter_points(_anchors(_SHORT, days) + _MX_OFFSET), index=days)
    if code in ("SF331451", "SF43773"):
        days = pd.bdate_range("2006-01-02" if code == "SF331451" else "1998-11-03", "2026-09-30")
        return pd.Series(np.round(_anchors(_SHORT, days) + _MX_OFFSET + 0.03 + _noise(code, len(days), 0.02), 2), index=days)
    if code == "SF43426":
        months = pd.date_range("2004-01-01", "2026-08-01", freq="MS")
        return pd.Series(np.round(_anchors(_SHORT, months) + 8.0 + _noise(code, len(months), 0.02), 2), index=months).where(months >= "2004-12-01")
    if code == "SP1":  # the IMF's (``_IMF_SERIES``) on another base, a month more, from 1969
        months = pd.date_range("1957-01-01", "2026-09-01", freq="MS")
        imf = pd.period_range(*_IMF_SERIES["MEX.CPI._T.SRP_IX.M"][:2], freq="M")
        index = _growth(imf.to_timestamp(), *_IMF_SERIES["MEX.CPI._T.SRP_IX.M"][2:], "MEX.CPI._T.SRP_IX.M")
        values = pd.Series(np.append(index, index[-1] * 1.004), index=months) * 0.74
        return values.loc["1969":].round(6)
    if code == "SG72":  # the sum since January, millions of pesos
        months = pd.date_range("1977-01-01", "2026-08-01", freq="MS")
        own = pd.Series(np.round(_growth(months, 2.4, 98_000.0, code), 1), index=months)
        return own.groupby(months.year).cumsum().round(1)
    if code == "SF63528":  # the peso's rate since 1954, fixed at first, in present pesos
        days = pd.bdate_range("1954-04-19", "2026-09-30")
        return pd.Series(np.round(_anchors([("1976-08-31", 0.0125), ("1982-02-01", 0.027), ("1988-01-01", 2.2), ("1994-11-30", 3.4), ("1995-12-31", 7.7), ("2026-09-30", 20.1)], days), 5), index=days)
    raise KeyError(f"no synthetic series {code} of Banco de México")


def sie(url: str) -> bytes:
    """The service's JSON answer (``banxico_data.parse_sie``) for the series and the span its address names: a day as "23/12/2026", a comma for the thousands, "N/E" for no figure; a series with none in the span without its "datos"."""
    asked = url.split("/series/", 1)[1].split("/")
    codes, span = asked[0].split(","), asked[2:]
    if len(codes) > 20:
        raise KeyError("Banco de México's service answers at most 20 series a request")
    series = []
    for code in codes:
        values = sie_series(code)
        if span:
            values = values.loc[span[0] : span[1]]
        rows = [{"fecha": f"{day:%d/%m/%Y}", "dato": "N/E" if pd.isna(value) else f"{value:,.6f}"} for day, value in values.items()]
        series.append({"idSerie": code, "titulo": f"synthetic {code}"} | ({"datos": rows} if rows else {}))
    return json.dumps({"bmx": {"series": series}}).encode()


# Norway's mortgage rates (batch 14.3, decision 215, ``ratesplot.no_data``): Statistics Norway's table 10748, each band
# (its code of the variable Rentebinding) as a yield of so many years, monthly from 2013-12.
_SSB_BAND_YEARS = {"08": 0.25, "10": 2.0, "11": 4.0, "06": 10.0}


def ssb(payload: dict) -> bytes:
    """Statistics Norway's JSON-stat 2.0 answer to a POST of table 10748 (``no_data._ssb_query``): the bands asked, in their order, every month whatever months are asked (``Tid``), as the other baked sources' are."""
    chosen = {item["code"]: item["selection"]["values"] for item in payload["query"]}
    months = pd.date_range("2013-12-01", "2026-09-01", freq="MS")
    bands = chosen["Rentebinding"]
    ids = ["Utlanstype", "Sektor", "Rentebinding", "ContentsCode", "Tid"]
    categories = {**{name: chosen[name] for name in ids[:-1]}, "Tid": [f"{month:%Y}M{month:%m}" for month in months]}
    values = [value for band in bands for value in np.round(_yield_path("ssb" + band, months, _SSB_BAND_YEARS[band], 0.4) + 1.6, 2)]
    answer = {
        "version": "2.0", "class": "dataset", "label": "10748: Interest rates on new loans secured on dwellings", "source": "Statistics Norway",
        "id": ids, "size": [len(categories[name]) for name in ids],
        "dimension": {name: {"label": name, "category": {"index": {code: place for place, code in enumerate(categories[name])}}} for name in ids},
        "value": [float(value) for value in values],
    }
    return json.dumps(answer).encode("utf-8")


def _refused(*_args, **_kwargs):
    raise requests.ConnectionError("synthetic data only: real requests are refused")


# Batch 19.2: the program draws the Bank of England's series, the Bank of
# Canada's, FRED's, the ECB's, Eurostat's, the ONS's, the Bundesbank's and Statistics Canada's from their
# baked history (ratesplot/data/boe/, data/boc/, data/fred/, data/ecb/, data/eurostat/, data/ons/,
# data/bbk/, data/statcan/) and takes from the sources only the recent part
# (the ONS is asked for the whole series, which it always sends). With synthetic answers the bake must
# be synthetic too, or a chart would join the real history to a made-up
# recent part. So each series'
# synthetic answer is baked to this date, in a folder of its own, and the
# program reads it from there: the join is drawn, and gives exactly the
# whole synthetic answer, which an older tree (no bake) draws, so the two
# compare byte for byte. ``synth`` answers the recent part with the whole
# series, which the program trims, as a source that ignores the date asked
# for is.
SYNTHETIC_BAKE_END = pd.Timestamp("2026-07-15")


def install_synthetic_bake(folder: Path) -> bool:
    """Bake the synthetic Bank of England, Bank of Canada, FRED, ECB, Eurostat, ONS, Bundesbank and Statistics Canada series, to ``SYNTHETIC_BAKE_END``, into ``folder``, and have the program read its bake there.

    Through the program's own ``baked.write_series``. Returns False, changing
    nothing, for a tree without a bake (before batch 19.2). A tree that bakes
    fewer sources reads none of the others' files, and draws them as before.
    """
    try:
        baked = importlib.import_module("ratesplot.baked")
    except ModuleNotFoundError:
        return False
    uk_data = importlib.import_module("ratesplot.uk_data")
    http = importlib.import_module("ratesplot.http")

    def bake(source: str, code: str, whole: pd.Series) -> None:
        series = whole.dropna().rename(code)
        baked.write_series(folder / source / f"{code}.csv", series.loc[:SYNTHETIC_BAKE_END], f"synthetic {code}, tools/synthetic_sources.py")

    for code in _IADB_SERIES:
        bake(uk_data.BOE_BAKED_SOURCE, code, uk_data.parse_iadb_csv(iadb((("SeriesCodes", code),)).decode())[code])
    # The real spot curve (batch 13.3; a tree before it reads no such file).
    if hasattr(uk_data, "UK_REAL_TERMS"):
        curve = uk_real_curve()
        for column, years in uk_data.UK_REAL_TERMS.items():
            bake(uk_data.BOE_BAKED_SOURCE, f"GLC.REAL.SPOT.{years}", curve[years])
    try:  # its nominal curve's terms and its swaps' (50.4), made by the tree's own sum
        uk_curves = importlib.import_module("ratesplot.uk_curves")
    except ModuleNotFoundError:
        uk_curves = None
    if uk_curves is not None:
        for curve, whole in ((uk_curves.NOMINAL, uk_nominal_curve()), (uk_curves.SWAPS, uk_swap_curve())):
            made = curve.made(whole[list(curve.points)], curve.terms)
            for column in curve.terms:
                bake(uk_curves.BOE_BAKED_SOURCE, uk_curves.curve_code(column), made[column])
    valet_url = "https://www.bankofcanada.ca/valet/observations/"
    group = http.parse_boc_csv(valet(f"{valet_url}group/bond_yields_benchmark/csv", ()).decode())
    for code in group.columns:
        bake("boc", code, pd.to_numeric(group[code], errors="coerce"))
    for code in _VALET_SERIES:
        bake("boc", code, pd.to_numeric(http.parse_boc_csv(valet(f"{valet_url}{code}/csv", ()).decode()).iloc[:, 0], errors="coerce"))
    for code in _FRED_IDS:
        bake("fred", code, fred(code).set_index("DATE")[code])
    for code in _BPSTAT_YIELDS:  # Portugal's daily yields (9.13)
        bake("bpstat", code, bpstat_series(code))
    for code in _WEBSTAT_YIELDS:  # France's daily yields (9.14)
        bake("webstat", code, webstat_series(code))
    for code in _BDE_YIELDS:  # Spain's daily yields (9.25)
        bake("bde", code, bde_series(code))
    de_data = importlib.import_module("ratesplot.de_data")
    for flow, key, unit in _ECB_SERIES:
        answer = ecb(f"https://data-api.ecb.europa.eu/service/data/{flow}/{key}").decode()
        bake("ecb", f"{flow}.{key}", de_data.parse_ecb_csv(answer, f"{flow}.{key}", unit))
    for code, (dataset, chosen, geo) in _EUROSTAT_SERIES.items():
        if dataset not in de_data.EUROSTAT_QUERIES:
            continue  # a tree before the dataset was read (France's, batch 14.3)
        if geo == "EU27_2020" and not hasattr(de_data, "eurostat_query"):
            continue  # a tree before the European Union's chart
        params, unit = de_data.eurostat_query(dataset, geo) if hasattr(de_data, "eurostat_query") else de_data.EUROSTAT_QUERIES[dataset]
        answer = json.loads(eurostat(f"{_EUROSTAT_URL}{dataset}", tuple(sorted((params | {"geo": geo}).items()))))
        # The unit's dimension where it is not ``unit`` (the balance of payments'; a tree before 9.4 takes no such argument).
        dimension = (de_data.EUROSTAT_UNIT_DIMENSIONS.get(dataset, "unit"),) if hasattr(de_data, "EUROSTAT_UNIT_DIMENSIONS") else ()
        bake("eurostat", code, de_data.parse_jsonstat(answer, unit, *dimension, **chosen))
    # The frequency the program reads of each (uk_data.ONS_SERIES_READ): months where the synthetic series has them.
    for cdid, (*_spec, has_months) in _ONS_SERIES.items():
        bake("ons", cdid, uk_data.parse_ons_series(json.loads(ons(cdid)), cdid, "months" if has_months else "quarters"))
    # The Bundesbank's term structure, each term's end-of-month and daily series (a tree before 19.2's
    # Bundesbank stage has no term_structure_key, and reads no Bundesbank file).
    if hasattr(de_data, "term_structure_key"):
        flow = de_data.BUNDESBANK_TERM_STRUCTURE_FLOW
        for column in de_data.DE_YIELD_SERIES:
            for frequency in de_data.TERM_STRUCTURE_FREQUENCIES:
                key = de_data.term_structure_key(column, frequency)
                answer = bundesbank(f"https://api.statistiken.bundesbank.de/rest/data/{flow}/{key}").decode()
                bake(de_data.BUNDESBANK_BAKED_SOURCE, f"{flow}.{key}", de_data.parse_bundesbank_csv(answer))
    # The consumer price indexes (batch 13.1, the seasonally adjusted one 13.4; a tree before either reads no
    # such file).
    for name in ("DE_CPI_SERIES", "DE_CPI_SA_SERIES"):
        if hasattr(de_data, name):
            flow, key = getattr(de_data, name)
            answer = bundesbank(f"https://api.statistiken.bundesbank.de/rest/data/{flow}/{key}").decode()
            units = de_data._BUNDESBANK_UNITS[(flow, key)]
            bake(de_data.BUNDESBANK_BAKED_SOURCE, f"{flow}.{key}", de_data.parse_bundesbank_csv(answer, units))
    # The inflation-linked bonds' real yields (batch 13.3; a tree before it reads no such file).
    if hasattr(de_data, "DE_LINKED_BONDS"):
        for isin in de_data.DE_LINKED_BONDS:
            flow, key = de_data.DE_LINKED_BOND_FLOW, de_data.linked_bond_key(isin)
            answer = bundesbank(f"https://api.statistiken.bundesbank.de/rest/data/{flow}/{key}").decode()
            bake(de_data.BUNDESBANK_BAKED_SOURCE, f"{flow}.{key}", de_data.parse_bundesbank_csv(answer))
    # The balance of payments' items (batch 23's third stage; a tree before it reads no such file).
    for flow, key in getattr(de_data, "DE_PAYMENTS_SERIES", {}).values():
        answer = bundesbank(f"https://api.statistiken.bundesbank.de/rest/data/{flow}/{key}").decode()
        units, multiplier = de_data._BUNDESBANK_UNITS[(flow, key)], de_data._BUNDESBANK_MULTIPLIERS[(flow, key)]
        bake(de_data.BUNDESBANK_BAKED_SOURCE, f"{flow}.{key}", de_data.parse_bundesbank_csv(answer, units, multiplier))
    # Statistics Canada's live tables, each vector read, selected by the program's own labels (a tree before
    # 19.2's Statistics Canada stage has no STATCAN_SERIES_READ, and reads no Statistics Canada file).
    cdn_data = importlib.import_module("ratesplot.cdn_data")
    if hasattr(cdn_data, "STATCAN_SERIES_READ"):
        for table_id in cdn_data.STATCAN_SERIES_READ:
            with zipfile.ZipFile(io.BytesIO(statcan(table_id))) as archive:
                table = pd.read_csv(io.BytesIO(archive.read(f"{table_id}.csv")), low_memory=False)
            for vector, values in cdn_data._statcan_vectors(table, table_id).items():
                bake(cdn_data.STATCAN_BAKED_SOURCE, vector, values)
    # The BIS's and the IMF's readers (``bis_data``, ``imf_data``; in the modules of the nations first read there in a tree before them).
    def readers(module: str, *before: str):
        for name in (module, *before):
            with contextlib.suppress(ModuleNotFoundError):
                return importlib.import_module(f"ratesplot.{name}")
        return None

    bis_data, imf_data = readers("bis_data", "no_data"), readers("imf_data", "kr_data")
    # Japan's (batch 14.3; a tree before it reads no such file).
    try:
        jp_data = importlib.import_module("ratesplot.jp_data")
    except ModuleNotFoundError:
        jp_data = None
    if jp_data is not None:
        terms = pd.concat([jp_data.parse_mof_csv(mof("https://www.mof.go.jp/historical/jgbcme_all.csv")),
                           jp_data.parse_mof_csv(mof("https://www.mof.go.jp/jgbcme.csv"))])
        for code in jp_data.JP_YIELD_COLUMNS.values():
            bake(jp_data.MOF_BAKED_SOURCE, code, terms[code])
        for db, code in jp_data.BOJ_SERIES_READ:
            bake(jp_data.BOJ_BAKED_SOURCE, code, jp_data.parse_boj_csv(boj((("code", code), ("db", db))))[0][code])
        monthly = readers("imf_data", "jp_data")
        bake(monthly.IMF_BAKED_SOURCE, jp_data.IMF_CPI_KEY, monthly.parse_imf_monthly(imf_cpi(), jp_data.IMF_CPI_KEY))
    # Australia's (batch 14.3; a tree before it reads no such file): the tables' CSVs and the data API's series as a
    # drawing reads them, the old history and the spreadsheets, which a drawing reads from their bake alone, directly.
    try:
        au_data = importlib.import_module("ratesplot.au_data")
    except ModuleNotFoundError:
        au_data = None
    if au_data is not None:
        for table in au_data.RBA_TABLES:
            frame = au_data.parse_rba_csv(rba(f"https://www.rba.gov.au/statistics/tables/csv/{table}-data.csv"))
            for code in au_data.RBA_TABLES[table]:
                bake(au_data.RBA_BAKED_SOURCE, code, frame[code])
        history_days = pd.bdate_range("1995-01-03", "2013-05-17")
        for code in _AU_DAILY:
            bake(au_data.RBA_HISTORY_SOURCE, code, au_yields(code, history_days))
        for code, first in _AU_MONTHLY_FROM.items():
            bake(au_data.RBA_HISTORY_SOURCE, code, au_yields(code, pd.date_range(first, "2013-05-31", freq="ME")))
        rates = au_cash_rates(pd.bdate_range("1976-04-07", "2010-12-31"))
        bake(au_data.RBA_HISTORY_SOURCE, "FIRMMCRID", rates["FIRMMCRID"])
        bake(au_data.RBA_HISTORY_SOURCE, "FIRMMCRTD", rates["FIRMMCRTD"].loc["1990-01-23":])
        for flow, key in au_data.ABS_SERIES_READ:
            answered = au_data.parse_abs_csv(abs_api(f"https://data.api.abs.gov.au/rest/data/ABS,{flow}/{key}"), flow)
            bake(au_data.ABS_BAKED_SOURCE, au_data.abs_code(flow, key), answered[au_data.abs_code(flow, key)])
        for _what, code in au_data.ABS_SHEET_SERIES_READ:
            bake(au_data.ABS_SHEETS_SOURCE, code, au_sheet(code))
    # Denmark's rates (batch 14.3, decision 212; a tree before it reads no such file).
    try:
        dk_data = importlib.import_module("ratesplot.dk_data")
    except ModuleNotFoundError:
        dk_data = None
    if dk_data is not None:
        codes = dk_data.STATBANK_SERIES_READ
        table = dk_data.parse_statbank(statbank((("INSTRUMENT", ",".join(codes)),)).decode("utf-8-sig"), codes)
        for code in codes:
            bake(dk_data.STATBANK_BAKED_SOURCE, code, table[code])
    # Norway's policy rate and mortgage rates (batch 14.3, decision 215; a tree before it reads no such file).
    try:
        no_data = importlib.import_module("ratesplot.no_data")
    except ModuleNotFoundError:
        no_data = None
    if no_data is not None:
        bake(bis_data.BIS_BAKED_SOURCE, no_data.BIS_POLICY_CODE, bis_data.parse_bis_csv(bis().decode("utf-8"), no_data.BIS_POLICY_KEY))
        table = no_data.parse_ssb_jsonstat(json.loads(ssb(no_data._ssb_query("*"))))
        for code in no_data.SSB_SERIES_READ:
            bake(no_data.SSB_BAKED_SOURCE, code, table[code])
    # South Korea's series of the IMF's and its policy rate (batch 14.3, decision 260; a tree before it reads no such file).
    try:
        kr_data = importlib.import_module("ratesplot.kr_data")
    except ModuleNotFoundError:
        kr_data = None
    if kr_data is not None:
        address = "https://api.imf.org/external/sdmx/2.1/data/{}/{}"
        bake(monthly.IMF_BAKED_SOURCE, kr_data.KR_CPI_KEY,
             monthly.parse_imf_monthly(imf_series(address.format(monthly.IMF_CPI_FLOW, kr_data.KR_CPI_KEY)), kr_data.KR_CPI_KEY))
        for flow, keys in kr_data.KR_IMF_READ.items():
            for key in keys:
                bake(monthly.IMF_BAKED_SOURCE, key, imf_data.parse_imf_series(imf_series(address.format(flow, key)), flow)[key])
        bake(bis_data.BIS_BAKED_SOURCE, bis_data.bis_code(kr_data.KR_POLICY_KEY),
             bis_data.parse_bis_csv(bis_kr().decode("utf-8"), kr_data.KR_POLICY_KEY))
    # India's (batch 14.3, decision 264; a tree before it reads no such file).
    try:
        in_data = importlib.import_module("ratesplot.in_data")
    except ModuleNotFoundError:
        in_data = None
    if in_data is not None:
        address = "https://api.imf.org/external/sdmx/2.1/data/{}/{}"
        bake(imf_data.IMF_BAKED_SOURCE, in_data.IN_CPI_KEY,
             imf_data.parse_imf_monthly(imf_series(address.format(imf_data.IMF_CPI_FLOW, in_data.IN_CPI_KEY)), in_data.IN_CPI_KEY))
        for flow, keys in in_data.IN_IMF_READ.items():
            for key in keys:
                bake(imf_data.IMF_BAKED_SOURCE, key, imf_data.parse_imf_series(imf_series(address.format(flow, key)), flow)[key])
        bake(bis_data.BIS_BAKED_SOURCE, bis_data.bis_code(in_data.IN_POLICY_KEY),
             bis_data.parse_bis_csv(bis_in().decode("utf-8"), in_data.IN_POLICY_KEY))
        # The Reserve Bank of India's, which a drawing reads from the bake alone (its second stage; a tree before it has none).
        for code in getattr(in_data, "RBI_SERIES_READ", ()):
            bake(in_data.RBI_BAKED_SOURCE, code, rbi_series(code))
    # China's (batch 14.3, decisions 271 and 272; a tree before them reads no such file).
    try:
        cn_data = importlib.import_module("ratesplot.cn_data")
    except ModuleNotFoundError:
        cn_data = None
    if cn_data is not None:
        address = "https://api.imf.org/external/sdmx/2.1/data/{}/{}"
        bake(imf_data.IMF_BAKED_SOURCE, cn_data.CN_CPI_KEY,
             imf_data.parse_imf_monthly(imf_series(address.format(imf_data.IMF_CPI_FLOW, cn_data.CN_CPI_KEY)), cn_data.CN_CPI_KEY))
        for flow, keys in cn_data.CN_IMF_READ.items():
            for key in keys:
                bake(imf_data.IMF_BAKED_SOURCE, key, imf_data.parse_imf_series(imf_series(address.format(flow, key)), flow)[key])
        bake(bis_data.BIS_BAKED_SOURCE, bis_data.bis_code(cn_data.CN_POLICY_KEY),
             bis_data.parse_bis_csv(bis_cn().decode("utf-8"), cn_data.CN_POLICY_KEY))
        for code in cn_data.MOFCN_SERIES_READ:
            bake(cn_data.MOFCN_BAKED_SOURCE, code, mofcn_series(code))
        bake(cn_data.QPSD_BAKED_SOURCE, cn_data.CENTRAL_DEBT_CODE, qpsd_series(cn_data.CENTRAL_DEBT_CODE))
    # Mexico's (batch 14.3; a tree before it reads no such file). Banco de México's by the program's own bake of the made-up
    # answers, so that its wrong prices are left out as the daily job leaves them.
    try:
        mx_data, banxico_data = (importlib.import_module(f"ratesplot.{name}") for name in ("mx_data", "banxico_data"))
    except ModuleNotFoundError:
        mx_data = None
    if mx_data is not None:
        address = "https://api.imf.org/external/sdmx/2.1/data/{}/{}"
        bake(imf_data.IMF_BAKED_SOURCE, mx_data.MX_CPI_KEY,
             imf_data.parse_imf_monthly(imf_series(address.format(imf_data.IMF_CPI_FLOW, mx_data.MX_CPI_KEY)), mx_data.MX_CPI_KEY))
        for flow, keys in mx_data.MX_IMF_READ.items():
            for key in keys:
                bake(imf_data.IMF_BAKED_SOURCE, key, imf_data.parse_imf_series(imf_series(address.format(flow, key)), flow)[key])
        for code in _QPSD_MX:
            bake(mx_data.MX_QPSD_SOURCE, code, qpsd_series(code))
        answers = {code: sie_series(code).dropna() for ids in mx_data.MX_SIE_READ.values() for code in ids}
        yields = {column: mx_data.bond_yield(column, answers) for column in (*mx_data.BONDS, *mx_data.REAL_BONDS)}
        wrong = mx_data.wrong_price_days({column: yields[column] for column in mx_data.BONDS})
        for column, values in yields.items():
            bake(banxico_data.SIE_BAKED_SOURCE, mx_data.yield_code(column), values.drop(wrong.get(column, [])))
        for code, ids in mx_data.MX_SIE_READ.items():
            if ids == (code,):
                bake(banxico_data.SIE_BAKED_SOURCE, code, answers[code])
        # A made-up token, so that a drawing asks as Terry's does, whatever this machine has.
        for module in ("http", "banxico_data", "wait"):
            importlib.import_module(f"ratesplot.{module}").banxico_token = lambda: "synthetic"
    # South Africa's (batch 14.3; a tree before it reads no such file).
    try:
        za_data = importlib.import_module("ratesplot.za_data")
    except ModuleNotFoundError:
        za_data = None
    if za_data is not None:
        address = "https://api.imf.org/external/sdmx/2.1/data/{}/{}"
        for flow, keys in za_data.ZA_IMF_READ.items():
            for key in keys:
                bake(imf_data.IMF_BAKED_SOURCE, key, imf_data.parse_imf_series(imf_series(address.format(flow, key)), flow)[key])
        bake(bis_data.BIS_BAKED_SOURCE, bis_data.bis_code(za_data.ZA_POLICY_KEY),
             bis_data.parse_bis_csv(bis_za().decode("utf-8"), za_data.ZA_POLICY_KEY))
        bake(bis_data.BIS_BAKED_SOURCE, za_data.ZA_CPI_CODE,
             bis_data.parse_bis_csv(bis_za_prices().decode("utf-8"), za_data.ZA_CPI_KEY, bis_data.BIS_PRICES_FLOW))
        bake(za_data.ZA_QPSD_SOURCE, za_data.ZA_GENERAL_DEBT, qpsd_series(za_data.ZA_GENERAL_DEBT))
        months = pd.date_range("2024-04-30", "2026-08-31", freq="ME")  # the National Treasury's, on from the IMF's made-up ones
        bake(za_data.ZA_TREASURY_SOURCE, za_data.ZA_TREASURY_INTEREST, pd.Series(np.round(_growth(months, 29.4e9, 35e9, za_data.ZA_TREASURY_INTEREST), 0), index=months))
    # Brazil's (batch 14.3; a tree before it reads no such file).
    try:
        br_data, bcb_data, tesouro_data = (importlib.import_module(f"ratesplot.{name}") for name in ("br_data", "bcb_data", "tesouro_data"))
    except ModuleNotFoundError:
        br_data = None
    if br_data is not None:
        address = "https://api.imf.org/external/sdmx/2.1/data/{}/{}"
        bake(imf_data.IMF_BAKED_SOURCE, br_data.BR_CPI_KEY,
             imf_data.parse_imf_monthly(imf_series(address.format(imf_data.IMF_CPI_FLOW, br_data.BR_CPI_KEY)), br_data.BR_CPI_KEY))
        for flow, keys in br_data.BR_IMF_REQUESTS:
            for key in keys:
                bake(imf_data.IMF_BAKED_SOURCE, key, imf_data.parse_imf_series(imf_series(address.format(flow, key)), flow)[key])
        for code in (br_data.TARGET_RATE, br_data.SELIC_RATE, br_data.HOME_LOAN_RATE, br_data.BANKS_DEBT, br_data.GDP_MONTHS):
            bake(bcb_data.BCB_BAKED_SOURCE, code, bcb_data.parse_sgs(br_bank(f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados", ()), code))
        offered = tesouro_data.parse_rates(br_treasury_file())
        for column, term in tesouro_data.TERMS.items():
            bake(tesouro_data.TESOURO_BAKED_SOURCE, term.code, tesouro_data.term_yield(column, offered))
    # New Zealand's (batch 14.3; a tree before it reads no such file), the days and years its bake leaves out left out.
    try:
        nz_data = importlib.import_module("ratesplot.nz_data")
    except ModuleNotFoundError:
        nz_data = None
    if nz_data is not None:
        address = "https://api.imf.org/external/sdmx/2.1/data/{}/{}"
        for flow, keys in nz_data.NZ_IMF_READ.items():
            for key in keys:
                values = imf_data.parse_imf_series(imf_series(address.format(flow, key)), flow)[key]
                bake(imf_data.IMF_BAKED_SOURCE, key, values.loc[: nz_data.OLDER_GDP_TO] if key == nz_data.NZ_OLDER_GDP_KEY
                     else values.loc[nz_data.CPI_FROM :] if key == nz_data.NZ_CPI_KEY else values)
        bake(bis_data.BIS_BAKED_SOURCE, bis_data.bis_code(nz_data.NZ_POLICY_KEY), bis_data.parse_bis_csv(bis_nz().decode("utf-8"), nz_data.NZ_POLICY_KEY))
    # Iceland's (batch 14.3; a tree before it reads no such file), the forecasts and later years its bake leaves out left out.
    try:
        is_data = importlib.import_module("ratesplot.is_data")
    except ModuleNotFoundError:
        is_data = None
    if is_data is not None:
        address = "https://api.imf.org/external/sdmx/2.1/data/{}/{}"
        lasts = {is_data.IS_OLDER_DEBT_KEY: is_data.OLDER_DEBT_TO, is_data.IS_OLDER_GDP_KEY: is_data.OLDER_GDP_TO}
        for flow, keys in is_data.IS_IMF_READ.items():
            for key in keys:
                bake(imf_data.IMF_BAKED_SOURCE, key, imf_data.parse_imf_series(imf_series(address.format(flow, key)), flow)[key].loc[: lasts.get(key)])
        bake(bis_data.BIS_BAKED_SOURCE, bis_data.bis_code(is_data.IS_POLICY_KEY), bis_data.parse_bis_csv(bis_is().decode("utf-8"), is_data.IS_POLICY_KEY))
        bake(bis_data.BIS_BAKED_SOURCE, is_data.IS_CPI_CODE, bis_data.parse_bis_csv(bis_is_prices().decode("utf-8"), is_data.IS_CPI_KEY, bis_data.BIS_PRICES_FLOW))
        for dataset, read in de_data.ICELAND_SERIES_READ.items():
            params, unit = de_data.EUROSTAT_QUERIES[dataset]
            answer = json.loads(eurostat(f"{_EUROSTAT_URL}{dataset}", tuple(sorted((params | {"geo": "IS"}).items()))))
            for chosen in read:
                bake("eurostat", de_data.eurostat_code(dataset, **de_data.eurostat_names("IS"), **chosen), de_data.parse_jsonstat(answer, unit, de_data.EUROSTAT_UNIT_DIMENSIONS.get(dataset, "unit"), **chosen))
        for code in is_data.STATICE_SERIES:
            table = code.split(".")[0]
            bake(is_data.STATICE_BAKED_SOURCE, code, is_data.parse_statice(statice(table), table))
    # Sweden's (batch 14.3; a tree before it reads no such file).
    try:
        se_data = importlib.import_module("ratesplot.se_data")
    except ModuleNotFoundError:
        se_data = None
    if se_data is not None:
        for code in se_data.RIKSBANK_CODES:
            bake(se_data.RIKSBANK_BAKED_SOURCE, code, riksbank_series(code))
        key, last = importlib.import_module("ratesplot.euro_data").SWEDEN.older_gdp
        address = f"https://api.imf.org/external/sdmx/2.1/data/{imf_data.IMF_OUTLOOK_FLOW}/{key}"
        bake(imf_data.IMF_BAKED_SOURCE, key, imf_data.parse_imf_series(imf_series(address), imf_data.IMF_OUTLOOK_FLOW)[key].loc[:last])
    # Poland's, Czechia's, Hungary's and Romania's (batch 14.3; a tree before them reads no such file), the years and months its bake leaves
    # out left out.
    try:
        ce_data = importlib.import_module("ratesplot.ce_data")
    except ModuleNotFoundError:
        ce_data = None
    if ce_data is not None:
        for source, codes in (
            (ce_data.NBP_BAKED_SOURCE, (ce_data.POLONIA,)), (ce_data.CNB_BAKED_SOURCE, (ce_data.CZEONIA,)), (ce_data.AKK_BAKED_SOURCE, ce_data.AKK_YIELD_SERIES.values()),
            (ce_data.MNB_BAKED_SOURCE, (ce_data.HUFONIA, *ce_data.MONTH_END_SERIES.values())), (ce_data.BNR_BAKED_SOURCE, (ce_data.INTERBANK, *ce_data.BNR_YIELD_SERIES.values())),
        ):
            for code in codes:
                bake(source, code, ce_series(code))
        for key in ce_data.POLICY_KEYS.values():
            bake(bis_data.BIS_BAKED_SOURCE, bis_data.bis_code(key), bis_data.parse_bis_csv(bis_ce(key.split(".")[1]).decode("utf-8"), key))
        euro_data, fx = (importlib.import_module(f"ratesplot.{name}") for name in ("euro_data", "fx"))
        address = "https://api.imf.org/external/sdmx/2.1/data/{}/{}"
        for nation in (euro_data.POLAND, euro_data.CZECHIA, euro_data.HUNGARY, euro_data.ROMANIA):
            if nation.bis_cpi_history is not None:
                bake(bis_data.BIS_BAKED_SOURCE, bis_data.bis_code(nation.bis_cpi_history, bis_data.BIS_PRICES_FLOW),
                     bis_data.parse_bis_csv(bis_ce_prices(nation.geo).decode("utf-8"), nation.bis_cpi_history, bis_data.BIS_PRICES_FLOW))
            if nation.older_gdp is not None:
                key, last = nation.older_gdp
                bake(imf_data.IMF_BAKED_SOURCE, key, imf_data.parse_imf_series(imf_series(address.format(imf_data.IMF_OUTLOOK_FLOW, key)), imf_data.IMF_OUTLOOK_FLOW)[key].loc[:last])
        for key in fx.IMF_RATES_READ.values():
            flow = imf_data.IMF_EXCHANGE_RATES_FLOW
            bake(imf_data.IMF_BAKED_SOURCE, key, imf_data.parse_imf_series(imf_series(address.format(flow, key)), flow)[key].loc[: fx.IMF_RATES_TO])
    # Switzerland's (batch 14.3; a tree before it reads no such file).
    try:
        ch_data, snb_data = (importlib.import_module(f"ratesplot.{name}") for name in ("ch_data", "snb_data"))
    except ModuleNotFoundError:
        ch_data = None
    if ch_data is not None:
        address = "https://api.imf.org/external/sdmx/2.1/data/{}/{}"
        bake(imf_data.IMF_BAKED_SOURCE, ch_data.CH_CPI_KEY,
             imf_data.parse_imf_monthly(imf_series(address.format(imf_data.IMF_CPI_FLOW, ch_data.CH_CPI_KEY)), ch_data.CH_CPI_KEY))
        for flow, keys in ch_data.CH_IMF_READ.items():
            for key in keys:
                values = imf_data.parse_imf_series(imf_series(address.format(flow, key)), flow)[key]
                bake(imf_data.IMF_BAKED_SOURCE, key, values.loc[: ch_data.OLDER_GDP_TO] if key == ch_data.OLDER_GDP_KEY else values)
        bake(bis_data.BIS_BAKED_SOURCE, bis_data.bis_code(ch_data.CH_POLICY_KEY), bis_data.parse_bis_csv(bis_ch().decode("utf-8"), ch_data.CH_POLICY_KEY))
        for dataset, read in de_data.SWISS_SERIES_READ.items():
            params, unit = de_data.EUROSTAT_QUERIES[dataset]
            answer = json.loads(eurostat(f"{_EUROSTAT_URL}{dataset}", tuple(sorted((params | {"geo": "CH"}).items()))))
            for chosen in read:
                bake("eurostat", de_data.eurostat_code(dataset, geo="CH", **chosen), de_data.parse_jsonstat(answer, unit, **chosen))
        for code in snb_data.CUBE_OF:
            bake(snb_data.SNB_BAKED_SOURCE, code, ch_series(code))
        bake(snb_data.SNB_BAKED_SOURCE, snb_data.FEED_CODE, snb_data.parse_feed(snb("https://www.snb.ch/public/rss/en/interestRates")))
    # Gold's and silver's (54.13; a tree before it reads no such file).
    try:
        metals = importlib.import_module("ratesplot.metals")
    except ModuleNotFoundError:
        metals = None
    if metals is not None:
        for metal, first in metals.FRANKFURTER_FROM.items():
            bake(metals.FRANKFURTER_BAKED_SOURCE, metal, metal_prices(metal, pd.bdate_range(first, "2026-10-01")))
            if metal in getattr(metals, "IMF_MONTHS", {}):  # palladium's, dated by each month's last day (56.2 (c))
                months = metal_prices(metal, pd.date_range("1992-01-01", "2026-09-01", freq="MS"))
                bake(metals.IMF_BAKED_SOURCE, metals.IMF_MONTHS[metal], months.set_axis(months.index + pd.offsets.MonthEnd(0)))
                continue
            bake(metals.WORLD_BANK_BAKED_SOURCE, metal, metal_prices(metal, pd.date_range("1960-01-01", "2026-09-01", freq="MS")))
        for code in _MONTHLY_ENDS:
            bake(metals.WORLD_BANK_BAKED_SOURCE, code, metal_prices(code, pd.date_range({"LNG": "1977-01-01", "COA": "1970-01-01"}.get(code, "1960-01-01"), "2026-09-01", freq="MS")))
        with contextlib.suppress(ModuleNotFoundError):  # a tree before 56.10 reads none of them
            for code in _ALBERTA_ENDS:
                bake("alberta", code, alberta_prices(code))
        # WTI's before its daily spot price (56.5; a tree before it reads neither).
        months, days = pd.date_range("1946-01-01", "1983-03-01", freq="MS"), pd.bdate_range("1983-04-04", "1985-12-31")
        bake("oil", "WTISPLC", pd.Series(np.round(np.linspace(1.2, 29.0, len(months)), 2), index=months))
        bake("oil", "RCLC1", pd.Series(np.round(np.linspace(29.4, 26.3, len(days)), 2), index=days))
        years = pd.date_range("1922-01-01", "1959-01-01", freq="YS")
        bake("oil", "N9190US3_A", pd.Series(np.round(np.linspace(0.11, 0.13, len(years)), 2), index=years))
        bake(uk_data.BOE_BAKED_SOURCE, metals.BOE_GOLD_SERIES, metal_prices("XAU", pd.bdate_range("1979-01-02", metals.BOE_GOLD_ENDED)))
        years = pd.date_range("1833-01-01", "1933-01-01", freq="YS")
        bake("fred", metals.NBER_SILVER_SERIES, pd.Series(np.linspace(1.3, 0.4, len(years)), index=years))
        years = pd.date_range("1900-01-01", "1959-01-01", freq="YS")
        bake(metals.USGS_BAKED_SOURCE, metals.USGS_SILVER_CODE, pd.Series(np.linspace(0.6, 0.9, len(years)), index=years))
    # The nations' share prices and the euro nations' own currencies (batch 57; a tree before it reads neither): the months of the
    # program's files, to 2026-09, each value made up.
    try:
        equities = importlib.import_module("ratesplot.equities")
    except ModuleNotFoundError:
        equities = None
    if equities is not None:
        baked = importlib.import_module("ratesplot.baked")
        made_up: dict[tuple[str, str], pd.Series] = {}  # all read before any is written
        for place, area in enumerate(equities.AREAS.values()):
            months = baked.read_series(equities.OECD_BAKED_SOURCE, area).loc[:"2026-09-01"].index
            wave = 1.0 + 0.2 * np.sin(np.arange(len(months)) / 17.0 + place)
            made_up[equities.OECD_BAKED_SOURCE, area] = pd.Series(np.round(np.geomspace(2.0 + place / 10.0, 180.0 + 5.0 * place, len(months)) * wave, 4), index=months)
        for series, _inverted, factor in equities.OWN_CURRENCY.values():
            months = baked.read_series("g5", series).index
            made_up["g5", series] = pd.Series(np.round(np.linspace(factor * 1.1, factor * 0.85, len(months)), 5), index=months)
        for (source, code), values in made_up.items():
            bake(source, code, values)
    # The largest companies' market values and what they were worth before their listings (14.0): on the days of the program's files, a made-up path, the
    # estimates rising to it; whole, for Anthropic's one figure is of 2026-11.
    try:
        companies = importlib.import_module("ratesplot.companies")
    except ModuleNotFoundError:
        companies = None
    if companies is not None:
        baked = importlib.import_module("ratesplot.baked")
        held = {code: companies.market_value(code).loc[:"2026-12-20"].index for code in companies.COMPANY_CODES}  # all read before any is written
        of_a_share = {}  # 14.1: a share's figures, on their files' own dates
        for code in companies.COMPANY_CODES if hasattr(companies, "share_code") else ():
            for measure in (companies.PRICE, companies.EARNINGS, companies.REVENUE):
                figures = baked.read_series(companies.COMPANIES_BAKED_SOURCE, companies.share_code(code, measure))
                if figures is not None:
                    of_a_share[code, measure] = figures.loc[:"2026-12-20"].index
        table = companies._before_listing().copy()
        for place, (code, days) in enumerate(held.items()):
            wave = 1.0 + 0.3 * np.sin(np.arange(len(days)) / 5.0 + place)
            values = pd.Series(np.round(np.geomspace(4e9 * (place + 1), 5e12 / (place + 1), len(days)) * wave, -6), index=days, name=code)
            baked.write_series(folder / companies.COMPANIES_BAKED_SOURCE / f"{code}.csv", values, f"synthetic {code}, tools/synthetic_sources.py")
            own = table["company"] == code
            table.loc[own, "usd"] = np.round(np.geomspace(values.iloc[0] / 40.0, values.iloc[0] * 0.8, own.sum()), -3)
        for place, ((code, measure), days) in enumerate(of_a_share.items()):
            wave = np.sin(np.arange(len(days)) / 4.0 + place)
            # The earnings fall below zero now and then, as some companies' have.
            made = np.linspace(0.4, 9.0, len(days)) + 1.5 * wave if measure == companies.EARNINGS else np.geomspace(6.0 + place, 400.0 - 4.0 * place, len(days)) * (1.0 + 0.2 * wave)
            made *= [companies.split_between(code, day, pd.Timestamp.max) for day in days]  # as filed, before the splits since
            name = companies.share_code(code, measure)
            baked.write_series(folder / companies.COMPANIES_BAKED_SOURCE / f"{name}.csv", pd.Series(np.round(made, 4), index=days, name=name), f"synthetic {name}, tools/synthetic_sources.py")
        if of_a_share:
            for code in table["company"].unique():
                own = table["company"] == code
                table.loc[own, "price"] = np.round(np.geomspace(0.5, 20.0, own.sum()), 4)
        table.to_csv(folder / companies.COMPANIES_BAKED_SOURCE / f"{companies.BEFORE_LISTING}.csv", index=False)
        companies._before_listing.cache_clear()
    try:
        revenue_sources = importlib.import_module("ratesplot.revenue_sources")
    except ModuleNotFoundError:  # a tree before batch 58.1
        revenue_sources = None
    for key, letter in revenue_sources.REVENUE_READERS if revenue_sources else ():
        first, last, since, every = _REVENUE_ENDS[key]
        days = pd.date_range(since, "2026-06-30", freq=every)
        whole = np.round(_growth(days, first, last, "revenue" + key) * _REVENUE_SHARES[letter])
        bake("revenue", f"{key}_{letter}", pd.Series(whole, index=days))
    # The listed companies' value (25.1), read from its files alone: on the days of the program's files to the last End drawn, a made-up path, a multiple of the
    # nation's revenue above that makes it an amount like its GDP.
    try:
        listed = importlib.import_module("ratesplot.listed")
        listed_readers = importlib.import_module("ratesplot.listed_sources").LISTED_READERS
    except ModuleNotFoundError:  # a tree before 25.1
        listed, listed_readers = None, ()
    if listed is not None:
        baked = importlib.import_module("ratesplot.baked")
        held = {key: baked.read_series(listed.LISTED_BAKED_SOURCE, key).loc[:"2026-06-30"].index for key in listed_readers}  # all read before any is written
        for place, (key, days) in enumerate(held.items()):
            first, last, _since, _every = _REVENUE_ENDS[key]
            wave = 1.0 + 0.25 * np.sin(np.arange(len(days)) / 6.0 + place)
            bake(listed.LISTED_BAKED_SOURCE, key, pd.Series(np.round(_growth(days, 2.0 * first, 4.0 * last, "listed" + key) * wave), index=days))
    baked.DATA_FOLDER = folder
    baked.forget_read_files()
    return True


def install_synthetic_cache(http_module, cache_dir: Path) -> bool:
    """Answer every download from ``synth`` (kept as pickles in ``cache_dir``), and refuse every real request.

    The same interface as ``regress_charts.install_disk_cache``: returns
    False, changing nothing, for a tree older than the program's download
    cache. ``cache_dir`` must not be the real download cache. The synthetic
    bake goes in its ``baked`` folder (``install_synthetic_bake``).
    """
    if not hasattr(http_module, "_cached"):
        return False
    cache_dir.mkdir(parents=True, exist_ok=True)

    def cached(key, _download):
        path = cache_dir / (hashlib.sha1(repr(key).encode()).hexdigest() + ".pkl")
        if path.exists():
            return pickle.loads(path.read_bytes())
        try:
            result = synth(key)
        except KeyError as exc:
            print(f"[synthetic] no synthetic answer for {key!r}", file=sys.stderr)
            raise requests.ConnectionError(str(exc)) from None
        path.write_bytes(pickle.dumps(result))
        return result

    http_module._cached = cached
    install_synthetic_bake(cache_dir / "baked")
    # The quotes (not cached), the bake and anything else that would reach out.
    requests.Session.get = _refused  # type: ignore[assignment]
    requests.Session.post = _refused  # type: ignore[assignment]
    return True
