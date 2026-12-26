"""The Swiss National Bank's figures (batch 14.3): how its data portal's cubes and its interest rate feed are asked for by the bake alone, and how a drawing reads what was baked. Switzerland's own readers, over it, are ``ch_data``'s.

* The portal (``config.SNB_CUBE_URL``): a "cube" of figures as CSV, fields between
  semicolons, a row a figure, its date and the codes it is under; three lines
  before the header, the second the cube's edition, the moment it was published.
  Only what is read is asked for (``dimSel``), from a date on: the yields whole,
  with every issuer's, took 91 s (2026-12-26), these eight terms' some 20.
* The feed (``config.SNB_RATES_FEED_URL``), RSS: the last four or five working
  days of the bank's rates, the 10-year yield among them, the day before's out by
  12:38 UTC. ⚠ SARON is in it too, and in the policy rate's cube: SIX's figure,
  which the bank's terms let nobody take from it, so it is passed over here.

⚑ **No drawing asks the bank.** Its help
(https://data.snb.ch/en/help_api) asks that the addresses of its data not be used
to look for new data, but ``lastUpdate``, 65 bytes; the yields come out once a
month; and the portal answered 503 for a time while it was being measured. So the
daily job alone asks: of each cube its ``lastUpdate``, and its figures only where
their edition is not the one the baked files name (``edition_held``), then the
feed (``bake.bake_snb_history``). A drawing reads the files, or the newest the job
has made, on GitHub (``snb_series``).

Terms (https://data.snb.ch/en/disclaimer_copyright, read 2026-12-26): its figures
"may be saved, translated (with reference to the source), transmitted or used in
other ways, for non-commercial purposes". The bank is named with them, and beside
the baked files (``LICENCE.txt``).
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass
from urllib.parse import urlencode
from xml.etree import ElementTree

import pandas as pd

from .baked import data_file, newest_bake, read_series
from .config import DATE_COLUMN, SNB_CUBE_URL, SNB_RATES_FEED_URL
from .http import PUBLISHED_BAKE_OF, snb_get

# The baked files, ``ratesplot/data/snb/CODE.csv``, each named by its cube and the codes it is under.
SNB_BAKED_SOURCE = "snb"


@dataclass(frozen=True)
class Cube:
    """A cube of the portal's, and what is read of it."""

    name: str
    dimensions: tuple[tuple[str, ...], ...]  # the codes read of each of its dimensions, in their order
    first: str  # the period its whole is asked from, as the portal writes a day, a month or a quarter
    # How much of a cube already baked is asked again with a new edition: None, all of it, being small and revised.
    again: pd.DateOffset | None
    # How soon after a series' last date the next can be out: no drawing looks for the job's newer copy before it.
    next_after: pd.DateOffset

    @property
    def keys(self) -> tuple[tuple[str, ...], ...]:
        """Every combination of the codes read, a series each."""
        keys: tuple[tuple[str, ...], ...] = ((),)
        for codes in self.dimensions:
            keys = tuple((*key, code) for key in keys for code in codes)
        return keys

    def code(self, key: tuple[str, ...]) -> str:
        """The baked file's name of the series ``key``: "rendeiduebd.CHF.10J"."""
        return ".".join((self.name, *key))

    @property
    def codes(self) -> tuple[str, ...]:
        """The baked files' names of all its series."""
        return tuple(self.code(key) for key in self.keys)


# The yields of the Confederation's bonds, by the day, at eight terms ("J", Jahre): one a month, the days to the month's end.
YIELDS = Cube("rendeiduebd", (("CHF",), ("1J", "2J", "3J", "5J", "7J", "10J", "20J", "30J")), "1988-01-01", pd.DateOffset(years=2), pd.DateOffset(days=28))
# The bank's policy rate ("Leitzins"), by the day from its first, 2019-06-13, to the working day before.
POLICY_RATE = Cube("snbgwdzid", (("LZ",),), "2019-06-13", pd.DateOffset(years=2), pd.DateOffset(days=2))
# The mortgage rates the banks publish, their mean ("M"): variable ("MV") and fixed for 2, 3, 5 and 10 years; by the month, out a month later.
MORTGAGES = Cube("zikrepro", (("M",), ("MV", "20", "30", "50", "10")), "1980-01", None, pd.DateOffset(months=3))
# The balance of payments by the quarter: goods ("T0"), services ("T4"), primary and secondary income ("T7", "T9"), receipts
# ("E") and expenses ("A"), millions of francs; out some twelve weeks after the quarter, and revised.
PAYMENTS = Cube("bopcurrq", (("T0", "T4", "T7", "T9"), ("E", "A")), "1983-Q1", None, pd.DateOffset(months=5))
CUBES = (YIELDS, POLICY_RATE, MORTGAGES, PAYMENTS)
CUBE_OF = {code: cube for cube in CUBES for code in cube.codes}
# The feed's 10-year yield, by its name in it, and its baked file: every day the job has read, so the days since the yields' cube ends.
FEED_YIELD = "R10"
FEED_CODE = f"interestRates.{FEED_YIELD}"
# As ``next_after``: a day's yield is in the feed the next working day, before the job runs.
FEED_NEXT_AFTER = pd.DateOffset(days=2)
SNB_CODES = (*CUBE_OF, FEED_CODE)

_CENTRAL_BANKS_FEED = "{http://www.cbwiki.net/wiki/index.php/Specification_1.2/}"
_QUARTER = re.compile(r"(\d{4})-Q([1-4])")
# A baked file's edition, as its comment gives it (``edition_line``), and as the portal writes it in its CSV.
_EDITION_LINE = re.compile(r"^# Edition of (\d{4}-\d{2}-\d{2} \d{2}:\d{2})", re.MULTILINE)


# ---------------------------------------------------------------------------
# Asked by the bake alone
# ---------------------------------------------------------------------------


def _period(text: str) -> pd.Timestamp:
    """The date a period of the portal's is baked under: a day itself, a month's first day, a quarter's last."""
    quarter = _QUARTER.fullmatch(text)
    if quarter:
        return pd.Period(f"{quarter[1]}Q{quarter[2]}", freq="Q").end_time.normalize()
    return pd.to_datetime(text, format="%Y-%m-%d" if len(text) == 10 else "%Y-%m")


def _as_asked(cube: Cube, day: pd.Timestamp) -> str:
    """``day`` as the portal's ``fromDate`` names it in ``cube``: "2024-11-30" of a cube by the day."""
    assert len(cube.first) == 10, cube.name
    return f"{day:%Y-%m-%d}"


def parse_cube(content: bytes, cube: Cube) -> tuple[str, dict[str, pd.Series]]:
    """Return the edition of an answer of the portal's, "2026-12-01 14:30", and the series read of ``cube``, by baked name, oldest first, a date without a figure left out.

    Figures under other codes are passed over. Another cube, other columns, a
    series without a figure and a date given twice raise.
    """
    rows = list(csv.reader(io.StringIO(content.decode("utf-8-sig")), delimiter=";"))
    if len(rows) < 5 or rows[0] != ["CubeId", cube.name] or rows[1][:1] != ["PublishingDate"]:
        raise ValueError(f"expected the Swiss National Bank's cube {cube.name}, found {rows[:2]}")
    header = ["Date", *(f"D{number}" for number in range(len(cube.dimensions))), "Value"]
    if rows[3] != header:
        raise ValueError(f"expected the cube {cube.name}'s columns {header}, found {rows[3]}")
    found: dict[tuple[str, ...], dict[str, float]] = {key: {} for key in cube.keys}
    for period, *key, value in rows[4:]:
        figures = found.get(tuple(key))
        if figures is None or value == "":
            continue
        if period in figures:
            raise ValueError(f"the cube {cube.name} gives {period} of {'.'.join(key)} twice")
        figures[period] = float(value)
    series = {}
    for key, figures in found.items():
        if not figures:
            raise ValueError(f"the cube {cube.name} gives no figure of {'.'.join(key)}")
        days = pd.DatetimeIndex([_period(period) for period in figures], name=DATE_COLUMN)
        series[cube.code(key)] = pd.Series(list(figures.values()), index=days, dtype=float, name=cube.code(key)).sort_index()
    return rows[1][1], series


def cube_download(cube: Cube, start: pd.Timestamp | None = None) -> tuple[str, dict[str, pd.Series]]:
    """Ask the portal for the series read of ``cube``, from ``start`` or whole (``parse_cube``); a figure dated before ``start``, if it sends one, is left out."""
    chosen = ",".join(f"D{number}({','.join(codes)})" for number, codes in enumerate(cube.dimensions))
    query = urlencode({"dimSel": chosen, "fromDate": cube.first if start is None else _as_asked(cube, start)}, safe="(),")
    edition, series = parse_cube(snb_get(f"{SNB_CUBE_URL.format(cube=cube.name)}/data/csv/en?{query}").content, cube)
    return edition, series if start is None else {code: values.loc[values.index >= start] for code, values in series.items()}


def parse_edition(content: bytes) -> str:
    """The edition a cube's ``lastUpdate`` names, ``20261201_1430``, as its CSV writes it: "2026-12-01 14:30"."""
    return f"{pd.to_datetime(json.loads(content)['editionDate'], format='%Y%m%d_%H%M'):%Y-%m-%d %H:%M}"


def edition_out(cube: Cube) -> str:
    """Ask the portal which edition of ``cube`` is out (``parse_edition``): the one address it gives for looking whether there is anything new."""
    return parse_edition(snb_get(f"{SNB_CUBE_URL.format(cube=cube.name)}/lastUpdate").content)


def edition_line(edition: str) -> str:
    """The line of a baked file's comment that names its edition."""
    return f"Edition of {edition}, Zurich time"


def edition_held(cube: Cube) -> str | None:
    """The edition the baked files of ``cube`` are of; None if one is lacking or they are not all of one, which has it asked for again."""
    editions = set()
    for code in cube.codes:
        path = data_file(SNB_BAKED_SOURCE, code)
        named = _EDITION_LINE.search(path.read_text(encoding="utf-8")[:2000]) if path.exists() else None
        editions.add(named[1] if named else None)
    return editions.pop() if len(editions) == 1 else None


def parse_feed(content: bytes, name: str = FEED_YIELD) -> pd.Series:
    """Return the rate ``name`` of the bank's feed, in percent, by the day it is of (``cb:period``), oldest first; none, or a day given twice, raises."""
    found: dict[pd.Timestamp, float] = {}
    for rate in ElementTree.fromstring(content).iter(f"{_CENTRAL_BANKS_FEED}interestRate"):
        if rate.findtext(f"{_CENTRAL_BANKS_FEED}rateName") != name:
            continue
        unit = rate.findtext(f"{_CENTRAL_BANKS_FEED}observation/{_CENTRAL_BANKS_FEED}unit")
        value = rate.findtext(f"{_CENTRAL_BANKS_FEED}observation/{_CENTRAL_BANKS_FEED}value")
        day = pd.to_datetime(rate.findtext(f"{_CENTRAL_BANKS_FEED}observationPeriod/{_CENTRAL_BANKS_FEED}period"), format="%Y-%m-%d")
        if unit != "percent" or value is None or day in found:
            raise ValueError(f"the Swiss National Bank's feed gives {name} of {day:%Y-%m-%d} as {value} {unit}, or twice")
        found[day] = float(value)
    if not found:
        raise ValueError(f"the Swiss National Bank's feed gives no {name}")
    return pd.Series(found, dtype=float).rename_axis(DATE_COLUMN).sort_index().rename(FEED_CODE)


def feed_download() -> pd.Series:
    """Ask the bank for its feed and return its days of the 10-year yield (``parse_feed``)."""
    return parse_feed(snb_get(SNB_RATES_FEED_URL).content)


# ---------------------------------------------------------------------------
# Read by a drawing
# ---------------------------------------------------------------------------


def snb_series(code: str) -> pd.Series:
    """Return one of the bank's series as baked: never asked of the bank, whatever is missing (raises where nothing is baked).

    What has come out since the bake of this copy of the program is the daily
    job's, read from GitHub (``baked.newest_bake``), once another figure can be out.
    """
    next_after = FEED_NEXT_AFTER if code == FEED_CODE else CUBE_OF[code].next_after
    values = newest_bake(SNB_BAKED_SOURCE, code, f"Swiss National Bank {code}", PUBLISHED_BAKE_OF.format(what="the Swiss National Bank's figures"),
                         newer_after=next_after)
    if values is None or values.dropna().empty:
        raise ValueError("not in the program's history, and the Swiss National Bank is not asked")
    return values.dropna()


def held_series(code: str) -> pd.Series | None:
    """One of the bank's series as this copy of the program has it, for the bake to add to; None if it is not baked."""
    return read_series(SNB_BAKED_SOURCE, code)
