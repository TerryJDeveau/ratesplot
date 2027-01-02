"""Export chart (batch 11.1): a chart as an image, or the data it shows, the format by the file's extension.

Terry asked for "Save image" in place of "Save PNG", offering PNG, JPG and
PDF (2026-10-08 and 2026-10-12, decision 22), then for "Export chart",
writing as well "exactly the time series data shown in the window, with
formats implied by the file extension: XLSX, CSV, and TSV" (2026-10-21,
decision 46). The window's Export chart button, the web page's download
and the command line's --save:FILE all come here.

* An image (``IMAGE_FORMATS``): made by ``saved_files`` since batch 55, by the
  saved files' settings; at their defaults a PNG and a JPG hold the drawn
  chart's own dots, a PDF and an SVG the same figure as lines and text, sharp
  at any size.
* The data (``DATA_FORMATS``, ``chart_data``): the first row the chart's
  title, the second its subtitle (the dates), then the Reserve Bank of India,
  China's sources, the World Bank and others named where their figures are
  among them, as they ask
  (``_acknowledged``), ending
  with the version that wrote it unless --no-ver (batch 37.2), the third each column's name
  (the date, then each curve as its legend names it), the fourth each
  column's unit in brackets, the values from the fifth. A row for each date
  in the window on which any curve drawn has a point. Each column holds the
  value its line shows on that date (Terry: "The exported file should have
  values that match what the series lines portray for each date within the
  time window selected"): a curve drawn as steps, the value in force; one
  drawn as a line, the line between its two points, straight as the axis
  draws it (on a log axis, in the logarithm; on one of multiples, 54.41, in
  the multiple's, the values in per cent); blank where the chart has no
  line for it (before it begins, after it ends, in a gap). A value outside
  the axis limits is written, an intraday quote is its yield's last row
  (dated by its day, unmarked), the projections to today are written when
  drawn; the regression segments are not (a fit, not a series). The U.S.
  target range is two columns, its lower and upper limits. Full precision.
  XLSX is one sheet, the chart shown; "XLSX-global" (``every_chart``) a sheet
  for each chart drawn.

Which line is which curve is not read from the figure's labels, which hide
a curve's later pieces as "_nolegend_" (Canada's daily yields after the
monthly history, the band's upper limit alike): plotting marks each piece
it draws with its column's name and axis (``mark_series``), an attribute no
renderer reads, so the charts are unchanged. The subtitle is marked too
(``mark_subtitle``).
"""

from __future__ import annotations

import csv
import dataclasses
import io
import os
import re
import time
from collections.abc import Callable, Iterable, Sequence
from functools import reduce
from typing import NamedTuple

import matplotlib.dates as mdates
import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.text import Text

from .axes import MULTIPLE_SCALE, NOTHING_LEFT, as_plain
from .br_data import BANKS_GDP_TO
from .ce_data import AKK_FROM, BNR_YIELDS_FROM, OVERNIGHT_FROM, polonia_named
from .commodities import ALBERTA_CODES, MONTHLY_CODES, OLDER_PRICES, ORE_IRON_PERCENT, ORE_SPOT_FROM, WORKED_OUT_WITHIN, months_drawn, worked_out_months
from .companies import FUND_PRICED, holders_named
from .config import AKK_NAMED, ASSET_CODES, COMPANY_NAMES, COMPANY_SHARE_CURVES, BANXICO_NAMED, BNR_NAMED, BNR_YIELDS_NAMED, BR, BR_BANK_NAMED, BR_BANK_NAMED_ALONE, BR_TREASURY_NAMED, CH, CN, CNB_NAMED, CN_LENDING_RATES, COMPARE_KEY, CZ, HU, IN, IS, LISTED_BY_LISTING, LISTED_LABEL, MASTER_SYMBOLS, METAL_CODES, MNB_NAMED, MX, NBP_NAMED, OWN_PRICES_SUFFIX, PAYMENTS_BALANCE_LABELS, PAYMENTS_LABELS, PESO_RATE_ON_FRED_FROM, PL, RIKSBANK_NAMED, RO, SE, SNB_NAMED, STATICE_NAMED, MADE_UP_NOMINAL, TRUE_NATIONS, UK_SWAPS_FROM, US, YIELD_TERMS, ZA, ZA_TREASURY_NAMED, MasterConversion, PlotConfig, compare_kind, compare_spread, nation_by_key, unit_words, with_compared_units
from . import private_data
from .config import PRIVATE_INDEXES
from .measures import months_read
from .metals import IMF_MONTHS
from .uk_curves import UK_PAR_TERMS, par_yields_named, two_sources_named
from .version import version_text
from .za_data import PRIME_ABOVE_POLICY, PRIME_WORKED_OUT_FROM, ZA_TREASURY_FROM

# The file's extension -> matplotlib's format name.
IMAGE_FORMATS = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".pdf": "pdf", ".svg": "svg"}
DATA_FORMATS = (".xlsx", ".csv", ".tsv")
FORMATS = (*IMAGE_FORMATS, *DATA_FORMATS)
# The choices offered by the window's dialog and the page's menu, in this
# order: (caption, extension, every chart drawn). XLSX twice: the chart
# shown, or a workbook with a sheet for each chart ("XLSX-global", decision 46).
EXPORT_CHOICES: tuple[tuple[str, str, bool], ...] = (
    ("PNG image", ".png", False),
    ("JPG image", ".jpg", False),
    ("PDF document", ".pdf", False),
    ("SVG drawing", ".svg", False),
    ("XLSX workbook, this chart", ".xlsx", False),
    ("XLSX-global workbook, every chart", ".xlsx", True),
    ("CSV, comma-separated", ".csv", False),
    ("TSV, tab-separated", ".tsv", False),
)
MIME_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".pdf": "application/pdf",
    ".svg": "image/svg+xml",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".csv": "text/csv",
    ".tsv": "text/tab-separated-values",
}

# The marks plotting puts on what it draws: on each piece of a curve, its
# column's (name, axis); on the figure, its subtitle's Text, and the currency
# its amounts are in when it is converted to the master's (batch 30).
_SERIES_ATTR = "_ratesplot_export_series"
_SUBTITLE_ATTR = "_ratesplot_export_subtitle"
_CURRENCY_ATTR = "_ratesplot_amounts_currency"
_PRICE_BASE_ATTR = "_ratesplot_price_base"
# On a line whose points are its figures, nothing known between them (a company's market value at each quarter's end, 14.0).
_FIGURES_ALONE_ATTR = "_ratesplot_figures_alone"
_HELD_END_ATTR = "_ratesplot_held_end"
_CONVERTED_ATTR = "_ratesplot_converted"
_TAKEN_FROM_ATTR = "_ratesplot_taken_from"
# The comparison chart's (batch 26): a zoom or a pan on it moves the dates alone.
_DATES_ONLY_ATTR = "_ratesplot_dates_only"
YIELD_AXIS = "yield"
MACRO_AXIS = "macro"
# The consumer price index's (batch 13.4), whichever axis it is drawn on: this,
# then its unit, "index, 2002 = 100", never the amounts'. The unit goes with
# the curve, not with the chart's key: the comparison chart draws several
# nations' indexes, each rebased (``compare._rebased``).
INDEX_AXIS_PREFIX = "index:"
# The population's (batch 13.5), whichever axis it is drawn on: "persons".
POPULATION_AXIS = "population"
# The population density's (batch 54.6), on the comparison chart alone: "persons per km²".
DENSITY_AXIS = "density"
# An exchange rate's (batch 14.2): this, then its unit, "CAD per USD", or
# "index, 2000-01-03 = 100" where several are drawn at 100 on their first date.
FX_AXIS_PREFIX = "fx:"
# Each currency as a column's unit names it (the axis's own symbol is "$"
# for the U.S., which alone in a file says too little): the symbols a chart
# in the master currency writes (config.MASTER_SYMBOLS, the same four).
_CURRENCY_UNITS = MASTER_SYMBOLS


def mark_series(line: Line2D, name: str, axis: str) -> Line2D:
    """Record that ``line`` is (a piece of) the curve exported as ``name``, on ``axis`` (``YIELD_AXIS``, ``MACRO_AXIS``, ``INDEX_AXIS_PREFIX`` and its unit, ``POPULATION_AXIS``)."""
    setattr(line, _SERIES_ATTR, (name, axis))
    return line


def series_of(line: Line2D) -> tuple[str, str] | None:
    """The curve ``line`` is (a piece of), as ``mark_series`` marked it: ``(name, axis)``; None if it is not marked."""
    return getattr(line, _SERIES_ATTR, None)


def mark_figures_alone(line: Line2D) -> Line2D:
    """Record that ``line`` is known at its own points alone (a company's market value, or a rate in one, at the quarters' ends; 14.0): a data file has them and no value between, though the line is drawn on."""
    setattr(line, _FIGURES_ALONE_ATTR, True)
    return line


def figures_alone(line: Line2D) -> bool:
    """Whether ``mark_figures_alone`` marked ``line``."""
    return getattr(line, _FIGURES_ALONE_ATTR, False)


def mark_held_end(line: Line2D) -> Line2D:
    """Record that the last point of ``line``, drawn in steps, is no reading: its last level held on to the day the curve's own days begin (``plotting._held_to_the_days``)."""
    setattr(line, _HELD_END_ATTR, True)
    return line


def held_end(line: Line2D) -> bool:
    """Whether ``mark_held_end`` marked ``line``."""
    return getattr(line, _HELD_END_ATTR, False)


def mark_converted(line: Line2D, conversion: MasterConversion | None) -> Line2D:
    """Record the ``conversion`` of the amounts ``line`` draws, at the End's rate or each at its own date's (batch 30, 54.18); None where none is left in its figures: a change or a difference in per cent between two amounts at the End's rate."""
    setattr(line, _CONVERTED_ATTR, conversion)
    return line


def converted(line: Line2D) -> MasterConversion | None:
    """The conversion ``mark_converted`` recorded for ``line``."""
    return getattr(line, _CONVERTED_ATTR, None)


def mark_taken_from(line: Line2D, days: np.ndarray) -> Line2D:
    """Record the dates (matplotlib's day numbers) of the figures that ``line``'s are taken from: its changes', now and a year before (``changes.to_ttm_change``), or those of two amounts whose rates its differences in per cent still hold (``changes.mark_rates_left``)."""
    setattr(line, _TAKEN_FROM_ATTR, days)
    return line


def mark_subtitle(figure: Figure, text: Text) -> None:
    """Record ``text`` as ``figure``'s subtitle, the second row of its exported data."""
    setattr(figure, _SUBTITLE_ATTR, text)


def mark_amounts_currency(figure: Figure, currency: str | None) -> None:
    """Record the currency ``figure``'s amounts are drawn in when not its nation's own (the master's, batch 30); None for its own."""
    setattr(figure, _CURRENCY_ATTR, currency)


def marked_amounts_currency(figure: Figure) -> str | None:
    """The currency ``mark_amounts_currency`` recorded for ``figure``: the master's on a chart converted to it, else None."""
    return getattr(figure, _CURRENCY_ATTR, None)


def mark_dates_only(figure: Figure) -> None:
    """Record that a zoom or a pan on ``figure`` moves its dates alone (the comparison chart, batch 26: its y axes follow its curves, and the limits' fields are the nations')."""
    setattr(figure, _DATES_ONLY_ATTR, True)


def marked_dates_only(figure: Figure) -> bool:
    """Whether ``mark_dates_only`` marked ``figure``."""
    return getattr(figure, _DATES_ONLY_ATTR, False)


def mark_price_base(figure: Figure, month: pd.Timestamp | None) -> None:
    """Record the month whose consumer prices ``figure``'s amounts are in (--constant, batch 13.2); None for current prices."""
    setattr(figure, _PRICE_BASE_ATTR, month)


def marked_price_base(figure: Figure) -> pd.Timestamp | None:
    """The month ``mark_price_base`` recorded for ``figure``, or None: its amounts in current prices."""
    return getattr(figure, _PRICE_BASE_ATTR, None)


def amounts_currency(figure: Figure, nation_key: str) -> str:
    """The currency ``figure``'s amounts are drawn in: the master's where ``mark_amounts_currency`` said so, else nation ``nation_key``'s own."""
    return marked_amounts_currency(figure) or nation_by_key(nation_key).currency


def format_of(path: str) -> str | None:
    """Return the export format a file name asks for, its extension in lower case (".png"); None if none is offered."""
    suffix = path[path.rfind("."):].lower() if "." in path.replace("\\", "/").rsplit("/", 1)[-1] else ""
    return suffix if suffix in FORMATS else None


@dataclasses.dataclass(frozen=True)
class ChartData:
    """The data a chart shows, as exported: its title and subtitle, each column's name and unit, and the rows."""

    title: str
    subtitle: str
    names: tuple[str, ...]  # each curve's column, after the date's
    units: tuple[str, ...]  # each curve's unit, without brackets
    dates: tuple[pd.Timestamp, ...]
    values: tuple[tuple[float | None, ...], ...]  # a row for each date, a value (or None) for each curve


@dataclasses.dataclass
class _Piece:
    """One drawn piece of a curve: its points (dates as matplotlib's day numbers), drawn as steps or not, the value a logarithmic axis counts from (0; -100 % on one of multiples), None on a linear one, and whether it is known at its points alone (``mark_figures_alone``)."""

    x: np.ndarray
    y: np.ndarray
    steps: bool
    log_from: float | None
    alone: bool = False


# What the logarithm is taken of on each logarithmic scale: the value less this.
_LOG_FROM = {"log": 0.0, MULTIPLE_SCALE: NOTHING_LEFT}


def _pieces(figure: Figure) -> dict[tuple[str, str], list[_Piece]]:
    """Each marked curve's drawn pieces, curves in drawing order, each curve's pieces by their first date."""
    curves: dict[tuple[str, str], list[_Piece]] = {}
    for ax in figure.axes:
        for line in ax.get_lines():
            mark = series_of(line)
            if mark is None:
                continue
            xy = np.asarray(line.get_xydata(), dtype=float)  # dates already as day numbers
            xy = xy[:-1] if held_end(line) else xy  # the day it is held to is the next piece's
            if not len(xy):
                continue
            steps = line.get_drawstyle().startswith("steps")
            curves.setdefault(mark, []).append(_Piece(xy[:, 0], xy[:, 1], steps, _LOG_FROM.get(line.axes.get_yscale()), figures_alone(line)))
    for pieces in curves.values():
        pieces.sort(key=lambda piece: piece.x[0])
    return curves


def _values_on(pieces: list[_Piece], days: np.ndarray) -> np.ndarray:
    """The value a curve's line shows on each of ``days`` (day numbers): NaN where it shows none.

    A piece drawn as steps holds each value until its next point, and its
    last value until the curve's next piece begins (Canada's monthly yields
    until its daily ones); a piece drawn as a line joins its points straight
    as the axis draws them (in the logarithm on a log axis). A point whose
    value is NaN is a break in the line. A piece known at its points alone
    (a company's market value) shows none on any other day.
    """
    out = np.full(len(days), np.nan)
    for index, piece in enumerate(pieces):
        later = pieces[index + 1].x[0] if index + 1 < len(pieces) else None
        last = piece.x[-1] if not piece.steps or later is None else later
        inside = (days >= piece.x[0]) & ((days <= last) if not piece.steps or later is None else (days < last))
        inside &= np.isnan(out)  # the earlier piece keeps a date both reach (a projection begins on its data's last day)
        if not inside.any():
            continue
        when = days[inside]
        at = np.searchsorted(piece.x, when, side="right") - 1  # the last point on or before each date
        if piece.alone:
            out[inside] = np.where(piece.x[at] == when, piece.y[at], np.nan)
            continue
        if piece.steps:
            out[inside] = piece.y[at]
            continue
        exact = piece.x[at] == when
        result = np.full(len(when), np.nan)
        result[exact] = piece.y[at[exact]]
        between = ~exact & (at + 1 < len(piece.x))
        left, right = at[between], at[between] + 1
        x0, x1 = piece.x[left], piece.x[right]
        y0, y1 = piece.y[left], piece.y[right]
        share = (when[between] - x0) / (x1 - x0)
        if piece.log_from is not None:
            with np.errstate(invalid="ignore", divide="ignore"):
                log0, log1 = np.log(y0 - piece.log_from), np.log(y1 - piece.log_from)
                result[between] = np.exp(log0 + share * (log1 - log0)) + piece.log_from
        else:
            result[between] = y0 + share * (y1 - y0)
        out[inside] = result
    return out


def _macro_unit(figure: Figure, config: PlotConfig, nation_key: str) -> str:
    """The right axis's unit in a data file: "% of TTM GDP", or its amounts' currency (the master's on a chart converted to it), per person under -p, at one month's prices under --constant ("C$ at 2026-09 prices")."""
    # A currency marked under -r is the comparison chart's GDP, -r's divisor, compared as an amount (batch 26).
    if config.relative and marked_amounts_currency(figure) is None:
        return "% of TTM GDP"
    if config.own_revenue and marked_amounts_currency(figure) is None:
        return "% of own TTM revenue"
    code = amounts_currency(figure, nation_key)
    currency = unit_words(code) if code in ASSET_CODES else _CURRENCY_UNITS.get(code, code)
    unit = f"{currency} per person" if config.per_capita else currency
    month = marked_price_base(figure)
    return unit if month is None else f"{unit} at {month:%Y-%m} prices"


def _unit(axis: str, figure: Figure, config: PlotConfig, nation_key: str) -> str:
    """The unit of a curve drawn on ``axis``: "%" on the yield axis, "persons" for the population, a price index's or an exchange rate's own (batch 14.2), else the amounts' (``_macro_unit``)."""
    if axis == YIELD_AXIS:
        return "%"
    if axis == POPULATION_AXIS:
        return "persons"
    if axis == DENSITY_AXIS:
        return "persons per km²"
    for prefix in (INDEX_AXIS_PREFIX, FX_AXIS_PREFIX):
        if axis.startswith(prefix):
            return axis.removeprefix(prefix)
    return _macro_unit(figure, config, nation_key)


def _with_version(subtitle: str, config: PlotConfig) -> str:
    """The subtitle a data file writes: the chart's, then "; v7.9, build: 1a2b3c4", or the chart's alone under --no-ver.

    Terry, 2026-11-03: "The current way that the subtitle line is written in
    --sav:XLSX/CSV/TSV is how it should be when --no-ver is specified.
    Otherwise (-v, --ver, or default) add the following string to the end of
    the subtitle line: '; vnn.mm, build: xxxxxx'." From the window's and the
    page's Export chart too: "the default should be to include them".
    """
    if config.version is False:
        return subtitle
    return f"{subtitle}; {version_text()}" if subtitle else version_text()


def _is_reserve_bank_of_indias(name: str, axis: str) -> bool:
    """Whether India's curve ``name`` on ``axis`` is of a kind the Reserve Bank of India publishes: a rate but inflation, interest, or a level's debt."""
    return (axis == YIELD_AXIS and not name.startswith("Inflation")) or "Interest Paid" in name or "Indian Public Debt" in name


def _is_chinas_yield(name: str, axis: str) -> bool:
    """Whether China's curve ``name`` on ``axis`` is a yield, one less inflation, or a spread, not inflation or the bank lending rate."""
    return axis == YIELD_AXIS and not name.startswith(("Inflation", *CN_LENDING_RATES))


def _is_chinas_interest(name: str, _axis: str) -> bool:
    """Whether China's curve ``name`` is interest paid, a level's or the whole."""
    return "Interest Paid" in name or "General Budget Interest" in name


def _is_chinas_central_debt(name: str, _axis: str) -> bool:
    """Whether China's curve ``name`` is its official debt or central government's, which is in it."""
    return "(official)" in name or name.startswith("Central Chinese Public Debt")


def _is_chinas_ministrys(name: str, axis: str) -> bool:
    """Whether China's curve ``name`` on ``axis`` holds the Ministry of Finance's figures: a yield, its official debt or a level's, interest."""
    return _is_chinas_yield(name, axis) or _is_chinas_central_debt(name, axis) or "Chinese Public Debt" in name or _is_chinas_interest(name, axis)


def _is_banco_de_mexicos(name: str, axis: str) -> bool:
    """Whether Mexico's curve ``name`` on ``axis`` is Banco de México's: a yield, a rate or inflation, the price index, or federal interest."""
    return axis == YIELD_AXIS or name.startswith("Consumer price index") or ("Interest Paid" in name and "State & Municipal" not in name)


def _is_mexicos_world_bank_debt(name: str, _axis: str) -> bool:
    """Whether Mexico's curve ``name`` is the World Bank's: general government's debt, the public sector's, or the states' and municipalities'."""
    return name.startswith(("Mexican General Government Debt", "Mexican Public Sector Debt", "State & Municipal Mexican Public Debt"))


def _is_south_africas_world_bank_debt(name: str, _axis: str) -> bool:
    """Whether South Africa's curve ``name`` is the World Bank's: general government's debt, which the comparison never draws."""
    return name.startswith("South African General Government Debt")


def _is_brazils_banks_rate(name: str, axis: str) -> bool:
    """Whether Brazil's curve ``name`` on ``axis`` is a rate of its central bank's: the Selic's target, the Selic, or the home loans'."""
    return axis == YIELD_AXIS and name.startswith(("Selic Target", "Overnight Rate", "Housing Loans"))


def _is_brazils_treasurys(name: str, axis: str) -> bool:
    """Whether Brazil's curve ``name`` on ``axis`` is its Treasury's: a yield, one less inflation, or a spread."""
    return axis == YIELD_AXIS and not name.startswith("Inflation") and not _is_brazils_banks_rate(name, axis)


def _is_brazils_banks_amount(name: str, _axis: str) -> bool:
    """Whether Brazil's curve ``name`` holds its central bank's amounts: the debt by its measure, or GDP, whose first months are its."""
    return "central bank's measure" in name or "GDP" in name


# The balance of payments' curves by name, a pair's credits and debits and its balance (``config.PAYMENTS_LABELS``).
_PAYMENTS_NAMES = (*(name for pair in PAYMENTS_LABELS.values() for name in pair), *PAYMENTS_BALANCE_LABELS.values())


def _is_swiss_national_banks(name: str, axis: str) -> bool:
    """Whether Switzerland's curve ``name`` on ``axis`` is the Swiss National Bank's: a yield, a spread, a rate, or the balance of payments."""
    return (axis == YIELD_AXIS and not name.startswith("Inflation")) or name.startswith(_PAYMENTS_NAMES)


def _is_riksbanks(name: str, axis: str) -> bool:
    """Whether Sweden's curve ``name`` on ``axis`` is the Riksbank's: a yield, a spread, or its policy or overnight rate; the mortgage rates are the ECB's."""
    return axis == YIELD_AXIS and not name.startswith("Inflation") and "Mortgage" not in name


def _is_dallas_feds(name: str, _axis: str) -> bool:
    """Whether the U.S. curve ``name`` holds the Dallas Fed's figures: the debt with the federal part at market value (batch 54.55)."""
    return "market value" in name


def _is_an_overnight_rate(name: str, axis: str) -> bool:
    """Whether Poland's, Czechia's, Hungary's or Romania's curve ``name`` on ``axis`` is its overnight rate, its own central bank's (``rates._ce_policy_market``)."""
    return axis == YIELD_AXIS and name.startswith(("Overnight Rate", "Interbank Rate"))


def _is_a_bond_yield(name: str, axis: str) -> bool:
    """Whether Hungary's or Romania's curve ``name`` on ``axis`` is a yield, one less inflation, or a spread: not a policy, overnight or mortgage rate, nor inflation."""
    return axis == YIELD_AXIS and not _is_an_overnight_rate(name, axis) and not name.startswith("Inflation") and "Mortgage" not in name and "Policy Rate" not in name


class _Source(NamedTuple):
    """One of the sources a data file names (``_ACKNOWLEDGED``)."""

    key: str  # the nation the figures are of
    words: str
    is_its: Callable[[str, str], bool]  # whether a curve of the nation's chart, by its name and axis, is theirs
    measures: frozenset[str]  # the comparison's measures that are, by kind ("yield") or name ("interest")
    first: pd.Timestamp | None = None  # the first day of their figures and the last, where another's stand before or after them
    last: pd.Timestamp | None = None

    def drawn_in(self, config: PlotConfig) -> bool:
        """Whether a chart of ``config`` reaches any day of theirs."""
        return (self.first is None or self.first <= config.end) and (self.last is None or config.start <= self.last)


# The sources a data file names in its second row where it holds their figures: the nation they are of, their words, whether a
# curve of the nation's chart (its name and axis) is theirs, and the comparison's measures that are, by kind ("yield") or
# name ("interest"). The Reserve Bank of India's terms let its figures be reproduced with acknowledgement (decision 264,
# Terry, 2026-12-24); China's Ministry of Finance asks to be named (decision 271), the World Bank's licence and the statistics
# bureau's terms too (its yearbook has one year end of central government's debt and the newest years' interest), and the
# IMF's figures of China's interest are named with theirs (decision 272). Banco de México's terms ask that it be named with
# its address (batch 14.3). Brazil's Treasury's and central bank's open data are under a licence that asks to be named with them
# (batch 14.3), the central bank's debt and GDP by its leave to reproduce its site, the source named. The Swiss National Bank's
# figures may be used for non-commercial purposes, the source named (batch 14.3, ``snb_data``); the Riksbank's freely, the source
# named, SWESTR's conditions stated (batch 14.3, ``se_data``, beside its files); Statistics Iceland's under CC BY 4.0, a sum of its
# figures said to be one (batch 14.3, ``is_data``); the Dallas Fed's figures may be reproduced, the Bank credited (batch 54.55,
# ``us_data``). Poland's, Czechia's, Hungary's and Romania's own offices let their figures be used if they
# are named (batch 14.3, ``ce_data``), Narodowy Bank Polski with the day its figures are as at, and Romania's yields said to be midpoints.
_ACKNOWLEDGED = tuple(_Source(*source) for source in (
    (US.key, "the Federal Reserve Bank of Dallas", _is_dallas_feds, frozenset({"market"})),
    (IN.key, "the Reserve Bank of India, as it published them", _is_reserve_bank_of_indias,
     frozenset({"yield", "spread", "policy", "mortgage", "interest"})),
    (CN.key, "China's Ministry of Finance", _is_chinas_ministrys, frozenset({"yield", "spread", "debt", "interest"})),
    (CN.key, "the World Bank", _is_chinas_central_debt, frozenset({"debt"})),
    (CN.key, "China's National Bureau of Statistics", lambda *curve: _is_chinas_central_debt(*curve) or _is_chinas_interest(*curve), frozenset({"debt", "interest"})),
    (CN.key, "the IMF", _is_chinas_interest, frozenset({"interest"})),
    (MX.key, BANXICO_NAMED, _is_banco_de_mexicos, frozenset({"yield", "spread", "policy", "mortgage", "inflation", "cpi", "interest"})),
    (MX.key, "the World Bank", _is_mexicos_world_bank_debt, frozenset({"debt"})),
    (ZA.key, "the World Bank", _is_south_africas_world_bank_debt, frozenset()),
    (ZA.key, ZA_TREASURY_NAMED, lambda name, _axis: "National Government Interest" in name, frozenset({"interest"})),
    (BR.key, BR_TREASURY_NAMED, _is_brazils_treasurys, frozenset({"yield", "spread"})),
    (BR.key, BR_BANK_NAMED, _is_brazils_banks_rate, frozenset({"policy", "mortgage"})),
    (BR.key, BR_BANK_NAMED_ALONE, _is_brazils_banks_amount, frozenset({"gdp"})),
    (CH.key, f"the {SNB_NAMED}", _is_swiss_national_banks, frozenset({"yield", "spread", "policy", "mortgage", "current", "trade"})),
    (SE.key, f"{RIKSBANK_NAMED}", _is_riksbanks, frozenset({"yield", "spread", "policy"})),
    (IS.key, f"{STATICE_NAMED}, whose figures of securities and loans are added up", lambda name, _axis: "Debt" in name, frozenset({"debt"})),
    # From each one's first day, the months before it being Eurostat's; the Magyar Nemzeti Bank's yields are those of the month ends before the ÁKK's days.
    (PL.key, NBP_NAMED, _is_an_overnight_rate, frozenset(), OVERNIGHT_FROM[PL.key]),
    (CZ.key, f"the {CNB_NAMED}", _is_an_overnight_rate, frozenset(), OVERNIGHT_FROM[CZ.key]),
    (HU.key, f"the {AKK_NAMED}", _is_a_bond_yield, frozenset({"yield", "spread"}), AKK_FROM),
    (HU.key, f"the {MNB_NAMED}", _is_a_bond_yield, frozenset({"yield", "spread"}), None, AKK_FROM - pd.Timedelta(days=1)),
    (HU.key, f"the {MNB_NAMED}", _is_an_overnight_rate, frozenset(), OVERNIGHT_FROM[HU.key]),
    (RO.key, f"the {BNR_YIELDS_NAMED} (each yield the midpoint of their bid and ask)", _is_a_bond_yield, frozenset({"yield", "spread"}), BNR_YIELDS_FROM),
    (RO.key, f"the {BNR_NAMED}", _is_an_overnight_rate, frozenset(), OVERNIGHT_FROM[RO.key]),
))


# Whose figures each nation's listed companies' value is (25.1; ``listed_sources``): every one of them asks to be named, the World
# Bank's licence too (CC BY 4.0), and what was done to them said.
_LISTED_NAMED = dict.fromkeys(LISTED_BY_LISTING, "the World Bank (the companies on each nation's exchanges, turned from U.S. dollars at each year's last rate)") | {
    "us": "the Federal Reserve Board (the shares of funds taken out of its total)", "jp": "the Bank of Japan", "eu": "Eurostat",
}
_LISTED_NAMED_ELSE = "the OECD (Financial balance sheets, listed shares)"


def _listed_named(names: Iterable[str], config: PlotConfig, nation_key: str) -> list[str]:
    """Whose figures of the listed companies' value the curves ``names`` hold, each source once: a nation's chart's, or on the comparison of it those of the nations drawn."""
    names = list(names)
    if nation_key != COMPARE_KEY:
        drawn = [nation_key] if any(name.startswith(LISTED_LABEL) for name in names) else []
    elif config.compare_measure == "listed":
        drawn = [nation.key for nation in TRUE_NATIONS if any(name.startswith(nation.name) for name in names)]
    else:
        drawn = []
    return list(dict.fromkeys(_LISTED_NAMED.get(key, _LISTED_NAMED_ELSE) for key in drawn))


# An exchange rate's curve that is of the peso ("MXN per USD", "CAD per MXN").
_PESO_RATE = re.compile(r"\bMXN per |per MXN\b")
# One that holds the price of a commodity drawn by the month, in whole ("CAD per tonne Copper", "MMBtu Japan LNG per bbl Brent"; 56.2 (b)) or before its daily
# prices (gold, silver, platinum, palladium; Terry, 2026-12-28; the Henry Hub's, 56.5), by its code: the World Bank's, whose licence, CC BY 4.0, asks that it be named, the IMF's, or the Government of Alberta's, whose licence asks it too (56.10).
_BY_THE_MONTH = {code: re.compile(rf"\b{re.escape(unit_words(code))}\b") for code in (*METAL_CODES, "HHG", *MONTHLY_CODES)}
# One adjusted for inflation, on a nation's chart or the comparison (54.54; ``config.FX_REAL_LABEL``, ``FX_REAL_LABEL_REBASED``),
# or its change ("..., TTM % change").
_REAL_RATE = re.compile(r" per .*(?: at \d{4}-\d{2} prices|, inf\. adj\.)")

# A share-price index's curve ("Canadian shares in CAD, inf. adj."; batch 57): the OECD's, which asks to be cited.
_SHARE_PRICES = re.compile(r"\bshares in \S")
# One that holds the peso's rate, Mexico's index in another currency or another's in pesos; and one adjusted for inflation.
_PESO_SHARES = re.compile(r"^Mexican shares in (?!MXN\b)|^(?!Mexican ).*\bshares in MXN\b")
_REAL_SHARES = re.compile(r"(?:\bshares|" + "|".join(re.escape(index.name) for index in PRIVATE_INDEXES) + r") in \S.*, inf\. adj\.")
_REAL_PESO_SHARES = re.compile(r"\bshares in MXN, inf\. adj\.")
# A company's market value adjusted for inflation (14.0), "Nvidia market value in CAD at 2026-11 prices"; and one in pesos.
# A company's market value, and what is drawn of its share (14.1): "Nvidia share price in USD", "Nvidia TTM earnings per share in USD".
_OF_A_COMPANY = rf" (?:market value|{'|'.join(re.escape(each.words) for each in COMPANY_SHARE_CURVES)})"
_REAL_COMPANY = re.compile(rf"{_OF_A_COMPANY} in \S.* at \d{{4}}-\d{{2}} prices")
_REAL_PESO_COMPANY = re.compile(rf"{_OF_A_COMPANY} in MXN at \d{{4}}-\d{{2}} prices")
_SHARE_CURVES = {each.measure: re.compile(rf" {re.escape(each.words)} in \S") for each in COMPANY_SHARE_CURVES}
OECD_SHARES_NAMED = "the OECD (Financial market, share prices)"
# A figure that a company's market value is in (14.0): the value itself, "Nvidia market value in CAD"; a rate or a value in a company, "CAD per Nvidia",
# "Nvidia per USD", "Apple market value in Nvidia", "Canadian shares in Nvidia"; amounts in one as the master are told by their currency.
_COMPANY_WORDS = "|".join(re.escape(name) for name in sorted(COMPANY_NAMES.values(), key=len, reverse=True))
_COMPANY_FIGURES = re.compile(rf" market value in \S|\b(?:{_COMPANY_WORDS}) per |(?: per | in )(?:{_COMPANY_WORDS})\b")
_ESTIMATED = re.compile(r"before listing, estimated")
# The debt or interest of the U.S. states alone, or of the local governments alone (58.2): "State US Public Debt at Own Prices".
_STATE_OR_LOCAL = re.compile(r"(?:State|Local) (?!&)")
SEC_NAMED = "companies' and money managers' reports to the U.S. Securities and Exchange Commission"


# The source of Alberta's two prices, as its licence asks it to be said.
ALBERTA_NAMED = "the Government of Alberta (Open Government Licence - Alberta)"


def _monthly_prices_named(curves: Iterable[tuple[str, str]], config: PlotConfig, amounts_in: str | None) -> list[str]:
    """Whose monthly averages of commodities' prices ``curves`` hold: "the World Bank", "the IMF" (palladium's), the Government of Alberta (WCS's and AECO's), each once.

    A monthly commodity's are wherever it is drawn; a metal's and the U.S. gas's where the window
    holds a day its price is a month's average (``commodities.months_drawn``), a year
    earlier where the lines are changes over a year (--ttm). ``amounts_in``, the
    commodity a chart's amounts are drawn in (the master, "tonne Wheat"): they
    are worked out from its price on the End, or on each date.
    """
    curves, named = list(curves), []
    for code, pattern in _BY_THE_MONTH.items():
        priced = any(pattern.search(name) for name, _axis in curves)
        if not priced and not (code == amounts_in and any(axis == MACRO_AXIS for _name, axis in curves)):
            continue
        if code not in MONTHLY_CODES:
            first, last = months_drawn(code)
            begins = config.start if priced or not config.end_rates else config.end
            if (begins - pd.DateOffset(years=1) if config.ttm else begins) > last or config.end < first:
                continue
        named.append("the IMF" if code in IMF_MONTHS else ALBERTA_NAMED if code in ALBERTA_CODES else "the World Bank")
    return sorted(set(named), reverse=True)


def _acknowledged(curves: Iterable[tuple[str, str]], config: PlotConfig, nation_key: str, amounts_in: str | None = None) -> str:
    """The sources of ``_ACKNOWLEDGED`` whose figures ``curves`` (each its name and axis) hold, as a data file's subtitle says it: "with figures of the Reserve Bank of India, as it published them"; on the comparison, those of the nations drawn, the measure being theirs. A nation's own are named together; "" for none."""
    curves = list(curves)
    if nation_key == COMPARE_KEY:
        kinds = {config.compare_measure, compare_kind(config.compare_measure)}
        sources = [source for source in _ACKNOWLEDGED
                   if kinds & source.measures and any(name.startswith(nation_by_key(source.key).name) for name, _axis in curves)]
    else:
        sources = [source for source in _ACKNOWLEDGED if source.key == nation_key and any(source.is_its(name, axis) for name, axis in curves)]
    found = list(dict.fromkeys((source.key, polonia_named() if source.words == NBP_NAMED else source.words) for source in sources if source.drawn_in(config)))
    # South Africa's interest is its National Treasury's from 2024-07 alone (batch 14.3).
    if config.end < ZA_TREASURY_FROM and (ZA.key, ZA_TREASURY_NAMED) in found:
        found.remove((ZA.key, ZA_TREASURY_NAMED))
    # Brazil's GDP is its central bank's to 1996-11 alone; and the bank is named once.
    if (BR.key, BR_BANK_NAMED_ALONE) in found and (
        (BR.key, BR_BANK_NAMED) in found or (config.start > BANKS_GDP_TO and not any("central bank's measure" in name for name, _axis in curves))
    ):
        found.remove((BR.key, BR_BANK_NAMED_ALONE))
    # The peso's rate before FRED's is Banco de México's too, on any nation's chart (batch 14.3, ``fx``), and so are the
    # prices one adjusted for inflation is worked out from, at any date (54.54).
    if (MX.key, BANXICO_NAMED) not in found and any(
            _PESO_RATE.search(name) and (config.start < PESO_RATE_ON_FRED_FROM or _REAL_RATE.search(name))
            or _PESO_SHARES.search(name) and config.start < PESO_RATE_ON_FRED_FROM or _REAL_PESO_SHARES.search(name)
            or _REAL_PESO_COMPANY.search(name) for name, _axis in curves):
        found.append((MX.key, BANXICO_NAMED))
    found += [("", words) for words in _monthly_prices_named(curves, config, amounts_in) if all(words != each for _key, each in found)]
    found += [("", words) for words in _listed_named((name for name, _axis in curves), config, nation_key)]
    if any(_SHARE_PRICES.search(name) for name, _axis in curves):
        found.append(("", OECD_SHARES_NAMED))
    if _holds_a_company(curves, amounts_in) or any(_of_its_share(curves).values()):
        found.append(("", _sec_named(_companies_in(curves, amounts_in))))
    if private := tuple(index for index in PRIVATE_INDEXES if any(name.startswith(f"{index.name} in ") for name, _axis in curves)):
        found.append(("", private_data.notice(private)))  # batch 57.1: whose they are, and that they are for the user alone
    named: dict[str, list[str]] = {}
    for key, words in found:
        named.setdefault(key, []).append(words)
    return "; ".join("with figures of " + " and ".join(filter(None, (", ".join(words[:-1]), words[-1]))) for words in named.values())


def _holds_a_company(curves: Iterable[tuple[str, str]], amounts_in: str | None) -> bool:
    """Whether a curve is a company's market value or is priced in one (14.0), ``amounts_in`` the currency the chart's amounts are in."""
    return amounts_in in COMPANY_NAMES or any(_COMPANY_FIGURES.search(name) for name, _axis in curves)


def _companies_in(curves: Iterable[tuple[str, str]], amounts_in: str | None) -> set[str]:
    """The companies, by their codes, whose values, rates or shares' figures are among ``curves``, with ``amounts_in`` where it is one."""
    named = " | ".join(name for name, _axis in curves if _COMPANY_FIGURES.search(name) or any(its.search(name) for its in _SHARE_CURVES.values()))
    return {code for code, name in COMPANY_NAMES.items() if code == amounts_in or re.search(rf"\b{re.escape(name)}\b", named)}


def _sec_named(codes: set[str]) -> str:
    """Whose reports the figures of ``codes`` are from: ``SEC_NAMED``, or with those of companies whose own reports are not there (``FUND_PRICED``)."""
    if not codes & FUND_PRICED:
        return SEC_NAMED
    if codes <= FUND_PRICED:
        return "index funds' reports to the U.S. Securities and Exchange Commission and the companies' own reports"
    return "companies', money managers' and index funds' reports to the U.S. Securities and Exchange Commission and other companies' own reports"


def _of_its_share(curves: Iterable[tuple[str, str]]) -> dict[str, bool]:
    """Which of the curves of a company's share (14.1, ``COMPANY_SHARE_CURVES``) are among ``curves``, by what each measures."""
    names = [name for name, _axis in curves]
    return {measure: any(its.search(name) for name in names) for measure, its in _SHARE_CURVES.items()}


def _holds_uk_term(curves: Iterable[tuple[str, str]], config: PlotConfig, nation_key: str, term: str) -> bool:
    """Whether a file holds the UK's yield of ``term``, or a curve taken from it: a spread, one less later inflation, or the comparison of any of these."""
    names = [name for name, axis in curves if axis == YIELD_AXIS]
    if nation_key == COMPARE_KEY:
        measure = config.compare_measure
        pair = compare_spread(measure)
        return any(name.startswith(nation_by_key("uk").name) for name in names) and term in (pair or (MADE_UP_NOMINAL.get(measure, measure),))
    if nation_key != "uk":
        return False
    return any(name.startswith(f"{YIELD_TERMS[term]} Yield") or term.upper() in name.partition(" Spread")[0].split("–") for name in names)


def _holds_uk_spread(curves: Iterable[tuple[str, str]], config: PlotConfig, nation_key: str, pair: tuple[str, str]) -> bool:
    """Whether a file holds the UK's spread ``pair`` (terms), on its chart or among the nations compared by it."""
    if nation_key == COMPARE_KEY:
        return compare_spread(config.compare_measure) == pair and _holds_uk_term(curves, config, nation_key, pair[0])
    return nation_key == "uk" and any(name.startswith("–".join(pair).upper() + " Spread") for name, axis in curves if axis == YIELD_AXIS)


def _uk_par_years(curves: Iterable[tuple[str, str]], config: PlotConfig, nation_key: str) -> str:
    """Which of the UK's yields a file holds are par yields worked out (50.4, 50.6, ``uk_curves``): "2- and 30-year yields", "2-year yield", "10-year yield from 1979"; "" for none (``uk_curves.par_yields_named``)."""
    held = [column for column, years in UK_PAR_TERMS.items() if _holds_uk_term(curves, config, nation_key, f"{years}y")]
    return par_yields_named(held, config.start - pd.DateOffset(years=int(config.ttm)), config.end)  # a change over twelve months holds the year before the Start too


def gas_worked_out_months(figure: Figure, config: PlotConfig) -> str:
    """The months whose worked-out price of AECO's gas (56.10) the figures ``figure`` shows in ``config``'s window hold, as a text ("1995-12, 2002-03"); "" for none. What the log, a data file and a picture's Sources field say.

    A price or a rate of the gas, a share index or a company in it (by the curve's name), and an amount at its own
    date's rate, is at the price of the month each of its points falls in, and under --ttm, or in per cent of a base
    nation's, of the months of the figures it is taken from (at constant prices, ``measures.months_read``). An amount
    at the End's rate is at that rate's.
    """
    first, last = (mdates.date2num(pd.Timestamp(day).to_pydatetime()) for day in (config.start, config.end))
    months: list[pd.DatetimeIndex] = []
    for line in (line for axes in figure.axes for line in axes.get_lines()):
        mark, conversion = series_of(line), converted(line)
        in_gas = conversion is not None and conversion.currency == "AEC"
        if mark is None or not (in_gas or _BY_THE_MONTH["AEC"].search(mark[0])):
            continue
        x, y = np.asarray(line.get_xydata(), dtype=float).T
        known = x[np.isfinite(y) & (x >= first) & (x <= last)]
        if not len(known):
            continue
        if in_gas and conversion.by_date is None:
            months.append(pd.DatetimeIndex([conversion.dated]))
            continue
        days = np.unique(getattr(line, _TAKEN_FROM_ATTR, known))
        days = pd.DatetimeIndex(mdates.num2date(days[np.isfinite(days)])).tz_localize(None)
        months.append(months_read(days, conversion.by_date, monthly=conversion.monthly, filled=config.daily) if in_gas else days)
    return worked_out_months(reduce(pd.DatetimeIndex.append, months)) if months else ""


def _gas_worked_out(figure: Figure, config: PlotConfig) -> str:
    """What a data file and a picture's Sources field say of those months (``gas_worked_out_months``), "" for none."""
    months, (rms, worst) = gas_worked_out_months(figure, config), WORKED_OUT_WITHIN
    return (f"AECO NG's price of {months} worked out from Alberta's reference price, the transport, marketing and fuel taken off it put back as in the months on either side: "
            f"in trials within C${rms:.2f} a gigajoule (RMS), C${worst:.2f} at worst") if months else ""


def _said_worked_out(curves: Iterable[tuple[str, str]], config: PlotConfig, nation_key: str, amounts_in: str | None = None, title: str = "", gas: str = "") -> str:
    """What a data file's subtitle says of a curve whose values no source publishes, "" for none: the months of AECO's gas worked out (``gas``, ``_gas_worked_out``), the UK's yields of its curve (50.4, ``uk_curves``), the companies' market values (14.0), South Africa's prime lending rate from the day it is worked out from its policy rate (batch 14.3, ``za_data.prime_rates``), and the exchange rates adjusted for inflation (54.54, ``real_fx``)."""
    curves, said = list(curves), []
    if nation_key == ZA.key and config.end >= PRIME_WORKED_OUT_FROM and any(name.startswith("Prime Lending Rate") for name, _axis in curves):
        said.append(f"the prime lending rate from {PRIME_WORKED_OUT_FROM:%Y-%m-%d} worked out as the policy rate plus {PRIME_ABOVE_POLICY:.2f} points")
    if (years := _uk_par_years(curves, config, nation_key)):
        said.append(f"the UK's {years} worked out, as par yields, from the Bank of England's spot curve")
    pairs = [pair for pair in (("20y", "10y"), ("20y", "5y")) if _holds_uk_spread(curves, config, nation_key, pair)]
    if (spreads := two_sources_named(pairs, config.start - pd.DateOffset(years=int(config.ttm)), config.end)):
        said.append(f"the UK's {spreads} from 1979 to 1992-01 of two sources: the 20-year's published average of each month less the curve's average of the other term")
    # A change over twelve months holds the year before the Start too.
    if _holds_uk_term(curves, config, nation_key, "3m") and config.start - pd.DateOffset(years=int(config.ttm)) < UK_SWAPS_FROM:
        said.append("the UK's 3-month yield before 2009 worked out from its Treasury bills' rate of discount")
    swaps = [months for months in ("1", "3") if _holds_uk_term(curves, config, nation_key, f"{months}m")]
    if swaps and config.end > UK_SWAPS_FROM:
        said.append(f"the UK's {'- and '.join(swaps)}-month yield{'s' if len(swaps) > 1 else ''} from 2009 worked out from the Bank of England's curve of overnight index swaps, no government's yield")
    if any(OWN_PRICES_SUFFIX in name for name, _axis in curves):  # 58.2
        together = " (the states' and the local governments', taken apart, with that of the two together)" if any(OWN_PRICES_SUFFIX in name and _STATE_OR_LOCAL.match(name) for name, _axis in curves) else ""
        said.append(f"debt and interest at own prices: each level's adjusted for inflation with the U.S. Bureau of Economic Analysis' price index of what that level of government buys{together}, not consumer prices")
    if any(_REAL_RATE.search(name) for name, _axis in curves):
        prices = nation_key == COMPARE_KEY and compare_kind(config.compare_measure) == "commodities"  # 56.3
        said.append("the commodities' prices adjusted for inflation worked out from the prices quoted and the currency's consumer prices" if prices
                    else "the exchange rates adjusted for inflation worked out from the rates quoted and each currency's consumer prices")
    if any(OLDER_PRICES["IRO"][0] in said_there for said_there in (title, *(name for name, _axis in curves))):  # as the chart's own words say it
        said.append(f"iron ore's price before {ORE_SPOT_FROM:%Y} worked out for a tonne of ore {ORE_IRON_PERCENT} % iron, from Brazil's contract price per 1 % of iron")
    if gas:
        said.append(gas)
    if any(name.startswith(LISTED_LABEL) for name, _axis in curves) or (nation_key == COMPARE_KEY and config.compare_measure == "listed"):
        if config.projections and config.quotes_can_reach:
            said.append("the listed companies' value after its last figure worked out from each nation's share prices, the OECD's")
    if any(_REAL_SHARES.search(name) for name, _axis in curves):
        said.append("the share prices adjusted for inflation worked out from the indexes published and consumer prices")
    holders = holders_named(_companies_in(curves, amounts_in))
    if _holds_a_company(curves, amounts_in):
        said.append(f"a company's market value worked out: a share's price at the quarter's end, from {holders} reports, times the shares outstanding, from its own")
    of_its_share = _of_its_share(curves)
    if of_its_share["price"]:
        said.append(f"a share's price at the quarter's end from {holders} reports, in the shares of today")
    if of_its_share["earnings"]:
        said.append("earnings per share over twelve months added up from the company's reports, as first filed, in the shares of today")
    if of_its_share["revenue"]:
        said.append("revenue per share worked out: twelve months' revenue in the company's reports, as first filed, over the average diluted shares, a fourth quarter's estimated where the company doesn't state it, in the shares of today")
    if any(_REAL_COMPANY.search(name) for name, _axis in curves):
        said.append("a company's figures adjusted for inflation with the consumer prices of the currency each is in")
    if any(_ESTIMATED.search(name) for name, _axis in curves):
        said.append("before its listing an estimate, from what some of its shares were sold or valued at")
    return "; ".join(said)


def title_of(figure: Figure) -> str:
    """The chart's title, "" for none."""
    return as_plain(figure._suptitle.get_text()) if figure._suptitle is not None else ""


def sources_of(figure: Figure, config: PlotConfig, nation_key: str) -> str:
    """The sources that ask to be named whose figures ``figure`` shows, as ``_acknowledged`` says it, and which months of AECO's gas are no source's (``_gas_worked_out``), "" for none: a saved picture's (``file_properties``)."""
    curves, own, amounts_in = _pieces(figure), config.for_nation(nation_key), marked_amounts_currency(figure)
    return "; ".join(filter(None, (_acknowledged(curves, own, nation_key, amounts_in), _gas_worked_out(figure, own))))


def chart_data(figure: Figure, config: PlotConfig, nation_key: str) -> ChartData:
    """Return the data ``figure`` shows (see the module docstring); ``config`` is the nation's own (``for_nation``)."""
    if nation_key == COMPARE_KEY:
        config = with_compared_units(config)  # its own -r and -p name its amounts' unit, not the nations'
    curves = _pieces(figure)
    start, end = (mdates.date2num(pd.Timestamp(value).to_pydatetime()) for value in (config.start, config.end))
    days = np.unique(np.concatenate([piece.x for pieces in curves.values() for piece in pieces] or [np.empty(0)]))
    days = days[(days >= start) & (days <= end)]
    columns = [_values_on(pieces, days) for pieces in curves.values()]
    units = tuple(_unit(axis, figure, config, nation_key) for _name, axis in curves)
    title = title_of(figure)
    subtitle_text = getattr(figure, _SUBTITLE_ATTR, None)
    subtitle = "; ".join(part for part in (subtitle_text.get_text() if subtitle_text is not None else "", _acknowledged(curves, config, nation_key, marked_amounts_currency(figure)),
                                          _said_worked_out(curves, config, nation_key, marked_amounts_currency(figure), title, _gas_worked_out(figure, config))) if part)
    rows = tuple(
        tuple(None if np.isnan(column[row]) else float(column[row]) for column in columns) for row in range(len(days))
    )
    return ChartData(
        title=title,
        subtitle=_with_version(subtitle, config),
        names=tuple(name for name, _axis in curves),
        units=units,
        dates=tuple(pd.Timestamp(mdates.num2date(day).replace(tzinfo=None)).normalize() for day in days),
        values=rows,
    )


def _table(data: ChartData) -> list[list[object]]:
    """The rows of a data file: title, subtitle, the columns' names, their units, then a row for each date."""
    return [
        [data.title],
        [data.subtitle],
        ["Date", *data.names],
        ["(YYYY-MM-DD)", *(f"({unit})" for unit in data.units)],
        *([date, *values] for date, values in zip(data.dates, data.values)),
    ]


def _text(value: object) -> str:
    """A cell as text: a date as YYYY-MM-DD, a number to 15 significant digits, nothing as blank.

    Fifteen digits are every digit a source's figures have and all a double
    holds exactly, while the binary leftovers of arithmetic go: a spread of
    2.17 less 1.65 is 0.58 here, not 0.5800000000000001 (``repr``).
    """
    if value is None:
        return ""
    if isinstance(value, pd.Timestamp):
        return f"{value:%Y-%m-%d}"
    return format(value, ".15g") if isinstance(value, float) else str(value)


def delimited_bytes(data: ChartData, delimiter: str) -> bytes:
    """``data`` as CSV (``delimiter`` ",") or TSV ("\\t"): UTF-8 with its byte-order mark, which Excel reads as UTF-8."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=delimiter, lineterminator="\r\n")
    for row in _table(data):
        writer.writerow([_text(value) for value in row])
    return buffer.getvalue().encode("utf-8-sig")


def _cell(value: object) -> object:
    """A cell as a workbook holds it: a date as a date, a number to 15 significant digits, as the CSV's (``_text``).

    openpyxl writes a number to 16 digits (measured 2026-10-27, 3.1.5), which
    keeps the leftovers of arithmetic (0.5800000000000001) and differs from
    the CSV's numbers in the last digit; rounded first, the two files agree.
    """
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    return float(format(value, ".15g")) if isinstance(value, float) else value


def xlsx_bytes(sheets: Sequence[tuple[str, ChartData]]) -> bytes:
    """A workbook with a sheet for each ``(sheet name, data)``: dates as dates shown YYYY-MM-DD, numbers as numbers."""
    from openpyxl import Workbook  # only when a workbook is written: the page installs it, the rest need not
    from openpyxl.styles import Alignment, Font

    # Rows 3 and 4, the columns' names and units, right-justified over the dates
    # and numbers Excel puts on the right (Terry, 2026-11-03, 37.3). Wrapped: a
    # text wider than its column (the widths stop at 40 characters) with a
    # neighbour beside it would otherwise lose its start.
    heads = Alignment(horizontal="right", wrap_text=True)
    book = Workbook()
    book.remove(book.active)
    for sheet_name, data in sheets:
        sheet = book.create_sheet(sheet_name[:31])  # Excel's limit on a sheet's name
        for row in _table(data):
            sheet.append([_cell(value) for value in row])
        sheet["A1"].font = Font(bold=True)
        for row in sheet.iter_rows(min_row=3, max_row=4):
            for cell in row:
                cell.alignment = heads
        for cell in sheet["A"][4:]:
            cell.number_format = "yyyy-mm-dd"
        sheet.column_dimensions["A"].width = 15  # 13 made Excel wrap "(YYYY-MM-DD)", row 4 opening twice as high
        for column in range(2, len(data.names) + 2):
            sheet.column_dimensions[sheet.cell(row=3, column=column).column_letter].width = max(12, min(40, len(data.names[column - 2]) + 2))
        sheet.freeze_panes = "B5"
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()





def data_bytes(extension: str, charts: Sequence[tuple[str, ChartData]]) -> bytes:
    """The data file in ``extension``'s format: a workbook with a sheet per chart, or (CSV, TSV) the one chart's."""
    if extension == ".xlsx":
        return xlsx_bytes(charts)
    if len(charts) != 1:
        raise ValueError(f"a {extension} file holds one chart's data, not {len(charts)}")
    return delimited_bytes(charts[0][1], "," if extension == ".csv" else "\t")


def per_nation_path(path: str, code: str) -> str:
    """``rates.png`` -> ``rates_ca.png``: the command line's file for one nation's chart (decision 46)."""
    dot = path.rfind(".")
    return f"{path[:dot]}_{code}{path[dot:]}"


# The lengths of a number after a name's last underscore that is never
# counted on (batch 33, Terry, 2026-10-28): four digits, a time or a year
# (the program's log: ``ratesplot_log_2026-10-28_1507.txt``; ``report_2026``);
# six and eight, a date or a time written without dashes (``261028``,
# ``150734``, ``20261028``), which counted on would read as the next one.
# The program's chart names end in a date with dashes, never a number
# (``cdn_rates_1981-09-01_2026-09-29.png``).
_NOT_COUNTED = (4, 6, 8)
# The most names refused in one write before the refusal is taken to be the
# folder's, not a file another program holds, and raised (batch 11.3).
_MOST_HELD = 99
# A refused replace is tried again after these pauses (seconds) before the
# file counts as held: a file written a moment before was refused once, in
# one of four runs of check_refresh on 2026-10-28 (Windows' virus scan or
# indexer opening it, most likely), and then written as "_1" for nothing.
# A workbook open in Excel is still held after them.
_HELD_PAUSES = (0.05, 0.1, 0.2)


def _replace(temporary: str, name: str) -> None:
    """``os.replace``, tried again after each of ``_HELD_PAUSES`` while Windows refuses it; the last refusal raised."""
    for pause in _HELD_PAUSES:
        try:
            os.replace(temporary, name)
            return
        except PermissionError:
            time.sleep(pause)
    os.replace(temporary, name)


def _own_number(stem: str) -> tuple[str, str]:
    """``a_3`` -> (``a``, ``3``); a stem whose last underscore is not followed by a number counted on -> (the stem, "")."""
    base, underscore, digits = stem.rpartition("_")
    if underscore and base and digits.isascii() and digits.isdigit() and len(digits) not in _NOT_COUNTED:
        return base, digits
    return stem, ""


def next_path(path: str) -> str:
    """The name after ``path``'s (batches 11.3, 33): ``a.xlsx`` -> ``a_1.xlsx``, ``a_3.xlsx`` -> ``a_4.xlsx``.

    The name's own number is counted on, its width kept (``a_007`` ->
    ``a_008``); a name without one counted on gets ``_1`` (``a_2026`` ->
    ``a_2026_1``). A number that would come out at a length never counted on
    gets a leading zero (``a_999`` -> ``a_01000``), so the program never
    writes a number it would not count on again (Terry).
    """
    folder, name = os.path.split(path)
    stem, extension = os.path.splitext(name)
    base, digits = _own_number(stem)
    number = f"{int(digits) + 1:0{len(digits)}d}" if digits else "1"
    while len(number) in _NOT_COUNTED:
        number = f"0{number}"
    return os.path.join(folder, f"{base}_{number}{extension}") if folder else f"{base}_{number}{extension}"


def _same_file_name(path: str) -> str:
    """``path`` as Windows compares names: absolute, its case and slashes alike."""
    return os.path.normcase(os.path.abspath(path))


class SavedFiles:
    """The files one job saves, each written through a temporary file swapped in, and the names they go under (batches 11.3, 33).

    A job is a command line's run with all its refreshes (--save), or the
    window from its opening to its closing (Export chart, Save message log).

    Plan 11.3's notes (Terry): "Each write goes to a temporary file beside
    the target, which is closed and then swapped in for the old file in one
    step: a viewer never reads a half-written file, and nothing is held open
    between refreshes. If another program holds the old file locked, the
    program says so and appends a version number "_n" to the file name, with
    n starting at 1; it will keep using this same new name, unless that file
    also is found to be locked at some point, only then will n be incremented
    by 1."

    Batch 33 (Terry, 2026-10-28, decision 85): "all the ways of saving a file
    should follow the same rule. If the file already exists, and the current
    job knows that it exists (because it wrote to it previously) then it can
    overwrite with no issue and no warning. But if the file already exists,
    and the current job didn't previously write to it, then it should add an
    increment to the file name ... unless that number is already taken, or
    the file name already has [a number] on the end, then keep incrementing
    until you find an unused number." With an underscore ("let's go with
    underscore"), since the program's names end in dates; every number
    counted on but one of four, six or eight digits (Terry's four, a time or
    a year; six and eight added at his choice, dates without dashes).

    So: a name this job has written is replaced without a word. One it has
    not written that is already there, or one another program holds, gives
    way to the next free name (``next_path``: the name's own number counted
    on, else _1), each name tried skipped while a file has it, and the
    program says which name it wrote. A name the person picked in the
    window's Save As dialog, which asked before replacing it (measured
    2026-10-28, Tk 9.0.4), is replaced as if this job had written it
    (``chosen``). A file is "held" when Windows refuses to replace it
    (``PermissionError``: open in Excel, or read-only); any other failure is
    raised.
    """

    def __init__(self, say: Callable[[str], None] = print) -> None:
        # Where a name went that was not the name given: said once, through ``say``.
        self._say = say
        # The name given -> the name it was last written under.
        self._names: dict[str, str] = {}
        # Every name this job has written, as Windows compares them.
        self._written: set[str] = set()

    def wrote(self, name: str) -> bool:
        """Whether this job has written ``name``."""
        return _same_file_name(name) in self._written

    def free_path(self, target: str) -> str:
        """The name a Save As dialog offers for ``target``: it, or the next name no file has (``next_path``).

        A file this job wrote counts as taken here: the name offered is one
        Windows' dialog need not ask about, so pressing Save never replaces a
        file.
        """
        name = target
        while os.path.exists(name):
            name = next_path(name)
        return name

    def write(self, target: str, data: bytes, chosen: bool = False) -> str:
        """Write ``data`` for ``target`` (``rates_ca.png``) and return the name it went under.

        ``chosen``: the person picked ``target`` and confirmed replacing it,
        so it is tried first, whatever name it went under before.
        """
        name = target if chosen else self._names.get(target, target)
        held: list[str] = []
        taken: list[str] = []
        temporary = f"{target}.{os.getpid()}.tmp"
        with open(temporary, "wb") as output:
            output.write(data)
        try:
            while True:
                mine = self.wrote(name) or (chosen and name == target)
                if not mine and os.path.exists(name):
                    taken.append(name)  # a file this job did not write: never written over
                    name = next_path(name)
                    continue
                try:
                    _replace(temporary, name)
                except PermissionError:
                    held.append(name)
                    if len(held) >= _MOST_HELD:
                        raise  # every name refused: the folder itself, not a file another program holds
                    name = next_path(name)
                    continue
                self._say_where(held, taken, name)
                self._names[target] = name
                self._written.add(_same_file_name(name))
                return name
        finally:
            if os.path.exists(temporary):
                os.remove(temporary)

    def _say_where(self, held: list[str], taken: list[str], name: str) -> None:
        """Say where a file went that did not go under the name tried first: "a.xlsx is already there; written as a_1.xlsx"."""
        if not held and not taken:
            return
        parts = []
        if held:
            parts.append(f"Held by another program: {', '.join(held)}")
        if taken:
            parts.append(f"{', '.join(taken)} {'is' if len(taken) == 1 else 'are'} already there")
        self._say(f"  {'; '.join(parts)}; written as {name}{' instead' if held else ''}.")
