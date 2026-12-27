"""Each nation's land area, for the population density compared (batch 54.6): a cited table, no source asked.

Terry, 2026-12-15 (decision 216): "the population of each nation is divided
by the land area officially pertaining to that nation (which itself can change
over time, although usually it doesn't change much in modern times, for the
nations we are tracking)"; ruled the same day to be built as proposed: "a cited
table of land areas, no source asked: one figure a territory and span, its steps
on each population series' own joins, the FAO's definition, each figure with its
citation".

The definition (FAO): a country's total area without its inland waters, the
major rivers and lakes. The figure of today's territory is the FAO's latest
where the FAO counts the territory the population series counts, for the whole
of that territory's span: the FAO's own series moves from year to year by
re-measurement (Canada's by -2 % in 2021), which is no change of territory. An
earlier territory's is today's less, or with, the part that joined or left.

The area is the one of the people counted, so that the two match:

* France's population (Eurostat's, the national accounts') counts its five
  overseas regions; the FAO's land area leaves them out (538,950 km²), so
  Eurostat's, which has them, is used.
* Norway's population counts those resident in a municipality of the mainland;
  the FAO's land area has Svalbard and Jan Mayen in it (364,270 km²), so the
  Norwegian Mapping Authority's of the mainland is used. Denmark's and the
  Netherlands' leave out Greenland, the Faroes and the Caribbean in both.
* The U.S.' population counts Alaska and Hawaii from 1960.
* Canada's estimates from 1867 are of the territory of today without
  Newfoundland and Labrador (3,689,000 in 1871, the census's 3,689,257 with
  the parts not yet in Confederation), which they count from 1949.

A nation added needs its rows here: ``tools/check_land.py`` fails without them.
"""

from __future__ import annotations

from typing import NamedTuple

import numpy as np
import pandas as pd


class LandArea(NamedTuple):
    """The land area of the territory a nation's population series counts from ``since`` until the next one's."""

    since: str  # a date, or "" from the series' beginning
    km2: float
    territory: str
    source: str


# The FAO's land area of each country's own territory, its latest year: FAOSTAT, "Land Use", through the World Bank's
# indicator AG.LND.TOTL.K2 (api.worldbank.org, updated 2026-12-16, read 2026-12-23).
_FAO = "FAO, 2024 (World Bank AG.LND.TOTL.K2)"
# The parts that joined or left.
# Statistics Canada, 2021 Census, table 98-10-0001-01.
_NEWFOUNDLAND_AND_LABRADOR = 358_170.0
# U.S. Census Bureau, State Area Measurements, 2010.
_ALASKA, _HAWAII = 1_477_953.0, 16_635.0
# Office for National Statistics, Standard Area Measurements, December 2024 (Eurostat's reg_area3 has 13,798 for 2023).
_NORTHERN_IRELAND = 13_793.0
_IRELAND = 68_890.0  # the FAO's, the 26 counties
_UNITED_KINGDOM = 241_930.0
_CANADA = 8_788_700.0
_UNITED_STATES = 9_147_420.0

_EUROSTAT_2026 = "Eurostat, reg_area3, land area, 2026"

LAND_AREAS: dict[str, tuple[LandArea, ...]] = {
    "cdn": (
        LandArea("", _CANADA - _NEWFOUNDLAND_AND_LABRADOR, "Canada without Newfoundland and Labrador",
                 f"{_FAO}, less Newfoundland and Labrador (Statistics Canada, 2021 Census, 98-10-0001-01)"),
        LandArea("1949-04-01", _CANADA, "Canada", _FAO),
    ),
    "us": (
        LandArea("", _UNITED_STATES - _ALASKA - _HAWAII, "the United States without Alaska and Hawaii",
                 f"{_FAO}, less Alaska and Hawaii (Census Bureau, State Area Measurements, 2010)"),
        LandArea("1960-01-01", _UNITED_STATES, "the United States", _FAO),
    ),
    "uk": (
        LandArea("", _UNITED_KINGDOM - _NORTHERN_IRELAND, "Great Britain",
                 f"{_FAO}, less Northern Ireland (ONS, Standard Area Measurements, 2024)"),
        LandArea("1801-01-01", _UNITED_KINGDOM + _IRELAND, "the United Kingdom with all of Ireland", f"{_FAO}, the UK's and Ireland's"),
        LandArea("1922-01-01", _UNITED_KINGDOM, "the United Kingdom", _FAO),
    ),
    "de": (
        LandArea("", 244_280.0, "West Germany with West Berlin and the Saarland", "The World Factbook 1990, West Germany"),
        LandArea("1990-10-03", 349_430.0, "Germany", _FAO),
    ),
    "fr": (LandArea("", 633_886.0, "France with its five overseas regions", "Eurostat, reg_area3, land area, 2024"),),
    "pt": (LandArea("", 91_605.6, "Portugal", _FAO),),
    "it": (LandArea("", 295_720.0, "Italy", _FAO),),
    "es": (LandArea("", 499_685.5, "Spain", _FAO),),
    "nl": (LandArea("", 33_670.0, "the Netherlands", _FAO),),
    "jp": (LandArea("", 364_500.0, "Japan", _FAO),),
    "au": (LandArea("", 7_688_287.0, "Australia", _FAO),),
    "fi": (LandArea("", 304_000.0, "Finland", _FAO),),
    "ie": (LandArea("", 68_890.0, "Ireland", _FAO),),
    "dk": (LandArea("", 40_000.0, "Denmark", _FAO),),
    "no": (LandArea("", 304_034.0, "mainland Norway", "Norwegian Mapping Authority, 2026 (Statistics Norway, table 09280)"),),
    "kr": (LandArea("", 97_600.0, "South Korea", _FAO),),
    # The FAO's area takes in land India claims and doesn't administer, so its density comes out about 4 % low (said in the help).
    "in": (LandArea("", 2_973_190.0, "India", _FAO),),
    # Taken to be the mainland's, without Hong Kong, Macao and Taiwan, as the population is: no page read says so (2026-12-24).
    "cn": (LandArea("", 9_388_210.0, "China", _FAO),),
    "mx": (LandArea("", 1_943_950.0, "Mexico", _FAO),),
    # Today's, with the homelands of 1976 to 1994, as its population series counts them throughout.
    "za": (LandArea("", 1_213_090.0, "South Africa", _FAO),),
    "br": (LandArea("", 8_358_140.0, "Brazil", _FAO),),
    "ch": (LandArea("", 39_509.6, "Switzerland", _FAO),),
    "se": (LandArea("", 407_270.0, "Sweden", _FAO),),
    "nz": (LandArea("", 263_310.0, "New Zealand", _FAO),),
    "is": (LandArea("", 100_830.0, "Iceland", _FAO),),
    "pl": (LandArea("", 307_236.0, "Poland", _EUROSTAT_2026),),
    "cz": (LandArea("", 77_212.0, "Czechia", _EUROSTAT_2026),),
    "hu": (LandArea("", 91_248.0, "Hungary", _EUROSTAT_2026),),
    "ro": (LandArea("", 234_270.0, "Romania", _EUROSTAT_2026),),
    # With France's overseas regions, as its population counts them.
    "eu": (LandArea("", 4_101_431.0, "the European Union's 27 members", "Eurostat, reg_area3, land area, 2024"),),
}


def land_area_on(key: str, dates: pd.DatetimeIndex) -> np.ndarray:
    """Nation ``key``'s land area in km² on each of ``dates``: the territory's its population series counts then."""
    areas = LAND_AREAS[key]
    starts = pd.DatetimeIndex([area.since for area in areas[1:]])
    return np.array([area.km2 for area in areas])[starts.searchsorted(dates, side="right")]


def population_density(key: str, population: pd.Series) -> pd.Series:
    """Nation ``key``'s persons per km² of land at each of ``population``'s dates: each estimate, and each day it is carried on to, over the land area of the territory it counts."""
    return population / land_area_on(key, pd.DatetimeIndex(population.index))
