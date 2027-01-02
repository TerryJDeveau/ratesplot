"""The Government of Alberta's prices of its crude oil and natural gas, read by the bake alone (56.10, 2027-01-02): no drawing asks Alberta anything.

Terry, 2027-01-02: "whether we can add two new commodities: Canadian/Alberta crude oil and NG". No daily
price of either was found that a program may read and keep, so both are by the month. What was looked at,
every source's terms and the measurements: ``G:\\Research\\Claude\\ratesplot_b5610\\SURVEY.md``.

What is read, each under the name of its baked file (``ratesplot/data/alberta/``; ``commodities`` draws them):

* ``WCS``: Western Canadian Select at Hardisty, U.S. dollars a barrel, the settlement price of each month of
  production, which is not the mean of that month's days. From 2009-01 the yearly files "BVM components"
  (Bitumen Valuation Methodology; ``parse_components``), one PDF a year, a month added to it about the 20th
  of the next. From 2005-01 to 2008-12 the Alberta Economic Dashboard's (``parse_dashboard``), which is the same
  figure for figure in the 214 months both had on 2027-01-02, and a month behind. Chosen over the dashboard
  throughout because the files are sooner, and under an open licence; ``check_sources`` holds the two together.
* ``AECO``: what gas sold for at the AB-NIT hub, which traders still call AECO, Canadian dollars a gigajoule
  to three decimals: the "Alberta Market Price from NGX" of the "Monthly reference price calculations"
  (``parse_calculation``), a PDF a month from 2011-01. It is neither the average of the days' prices nor the price
  agreed the month before: ICE NGX averages every sale of gas delivered there in the month, whether struck by
  the day or for the month, each counted by its volume (its "Business Rules for Calculating the Alberta
  Market Price", 2018-02-23).
* ``ARP``: the Alberta Natural Gas Reference Price, 1994-01 to 2010-12, and the average market price before it,
  from 1988-01, Canadian dollars a gigajoule to the cent, from the dashboard: history, asked for once. Until
  2010 it was the average of what all Alberta's gas sold for less its transport; since 2011 it is the price above
  less transport and the pipeline's fuel; the calculations of 2010 and before hold no AB-NIT price.

How it is asked (``bake_asker.Asker``): python-requests' own headers, one request at a time, 11 seconds between two,
since open.alberta.ca's robots.txt asks for 10 (read 2027-01-02; it keeps programs off ``/api/``, so a file is
found from the page that lists it); ``REQUESTS_A_RUN`` a run at most; and nothing at all but for a month whose
figure is due (``is_due``). A refusal is taken as no. A page or a file that is not as this module knows it raises, and
so does a month ``LATE`` overdue: the file stays as it was and the daily job's run is marked failed.

Terms: the open.alberta.ca files are under the Open Government Licence - Alberta (https://open.alberta.ca/licence);
the dashboard's under alberta.ca's own (https://www.alberta.ca/disclaimer): copied "for non-commercial use without
charge", unmodified, the government named. So every figure is baked as published, and what is mended is
mended in ``commodities``.
"""
from __future__ import annotations

import html
import io
import json
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import NamedTuple

import pandas as pd

from . import bake_asker
from .bake_asker import NotYet
from .commodities import ALBERTA_OUT, ALBERTA_REFERENCE_SERIES, WCS_SERIES
from .config import ALBERTA_DASHBOARD_URL, ALBERTA_PUBLICATIONS_URL
from .http import alberta_get

# The dashboard's tables, and what each calls the series read.
DASHBOARD_TABLES = {WCS_SERIES: ("OilPrices", "WCS", "$US/bbl"), ALBERTA_REFERENCE_SERIES: ("NaturalGasPrices", "NatGas", "$CDN/GJ")}
# The first month of the yearly files, before which the dashboard's are read, and the first and the last of what is kept of each.
COMPONENTS_FROM = pd.Timestamp("2009-01-01")
DASHBOARD_KEPT = {
    WCS_SERIES: (pd.Timestamp("2005-01-01"), pd.Timestamp("2008-12-01")),
    ALBERTA_REFERENCE_SERIES: (pd.Timestamp("1988-01-01"), pd.Timestamp("2010-12-01")),
}
# The page that lists the yearly files of oil prices, and a year's page of the months' calculations of the gas price.
COMPONENTS_PAGE = ALBERTA_PUBLICATIONS_URL + "bvm-components"
CALCULATIONS_PAGE = ALBERTA_PUBLICATIONS_URL + "monthly-reference-price-calculations-{year}"
# A month this long past the day its figure should have been out is a fault, and no longer waited for.
LATE = pd.Timedelta(days=21)
SPACING_SECONDS = 11
REQUESTS_A_RUN = 6
# The whole history at once, where a file is missing: by hand alone, 40 minutes of it on 2027-01-02.
HISTORY_REQUESTS = 400

_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
# An amount as the calculations write one, below zero too: "$3.685", "-$0.002", "$-0.002", "($0.002)".
_AMOUNT = r"(\(?-?\$?-?\d[\d,]*\.\d+\)?)"
# What is read of a calculation, from its text without blanks: the gas price's part is its first.
_CALCULATION_LINES = {
    "market price": rf"AlbertaMarketPrice(?:\(AMP\))?fromNGX{_AMOUNT}",
    "deduction": rf"Intra-AlbertaTransportationDeduction(?:\(IATD\))?{_AMOUNT}",
    "fuel factor": r"PipelineFuel/LossFactor(\d\.\d+)",
    "price before amendments": rf"PriceBefore(?:SpecialAdjustment|Amendments){_AMOUNT}",
    "reference price": rf"(?m)^ReferencePrice{_AMOUNT}",
}
# The months whose file draws its words as shapes, with no text in it but its title: their figures read by eye from the page, 2027-01-02, and held to
# the same sum. Another such month stops the bake, and its line is added here.
READ_BY_EYE = {
    pd.Timestamp(month): dict(zip(_CALCULATION_LINES, figures, strict=True))
    for month, figures in (("2020-12-01", (2.615, 0.166, 0.985, 2.411, 2.41)), ("2021-08-01", (3.029, 0.195, 0.982, 2.783, 2.78)),
                           ("2021-09-01", (3.418, 0.194, 0.978, 3.153, 3.15)), ("2021-10-01", (4.298, 0.195, 0.979, 4.014, 4.01)))
}


@dataclass
class Asker(bake_asker.Asker):
    """The run's requests of the Government of Alberta (``bake_asker.Asker``)."""

    get: Callable[[str], bytes] = lambda url: alberta_get(url).content
    requests_a_run: int = REQUESTS_A_RUN
    spacing: float = SPACING_SECONDS


class Calculation(NamedTuple):
    """A month's gas prices, Canadian dollars a gigajoule: the market price at AB-NIT, and the reference price worked out from it."""

    market: float
    reference: float


# ---------------------------------------------------------------------------
# When a month is due
# ---------------------------------------------------------------------------


def is_due(series: str, month: pd.Timestamp, today: pd.Timestamp) -> bool:
    """Whether ``month``'s figure of ``series`` may be out on ``today`` (``commodities.ALBERTA_OUT``)."""
    return today >= month + ALBERTA_OUT[series]


def lacking(series: str, month: pd.Timestamp, today: pd.Timestamp, where: str) -> Exception:
    """What to raise where ``where`` has no figure of ``series`` for ``month``: that it isn't out yet, or, ``LATE`` after it should have been, a fault."""
    said = f"{where} has nothing for {month:%Y-%m}"
    if today > month + ALBERTA_OUT[series] + LATE:
        return ValueError(f"{said}, due {month + ALBERTA_OUT[series]:%Y-%m-%d}: has the page changed, or has the series ended?")
    return NotYet(f"{said} yet")


# ---------------------------------------------------------------------------
# The pages and the files
# ---------------------------------------------------------------------------


def files_listed(page: bytes) -> dict[str, str]:
    """The PDFs of its own that a page of open.alberta.ca lists, each title's address ("October 2026", "BVM components : 2026"); raises where it lists none."""
    found = re.findall(r'<a class="heading" href="(https://open\.alberta\.ca/[^"]+\.pdf)" title="([^"]*)"', page.decode("utf-8", "replace"))
    if not found:
        raise ValueError("Alberta's page lists no PDF: it isn't as the program knows it")
    return {re.sub(r"\s+", " ", html.unescape(title)).strip(): html.unescape(address) for address, title in found}


def dashboard_address(series: str) -> str:
    """The address of the dashboard's table that holds ``series``, whole."""
    return ALBERTA_DASHBOARD_URL.format(table=DASHBOARD_TABLES[series][0])


def components_title(year: int) -> str:
    """What the page of the yearly files calls ``year``'s."""
    return f"BVM components : {year}"


def month_title(month: pd.Timestamp) -> str:
    """What a year's page calls ``month``'s calculation, and the calculation itself: "October 2026"."""
    return f"{_MONTHS[month.month - 1]} {month.year}"


def pdf_lines(content: bytes) -> list[str]:
    """The lines of a PDF's first page, as they stand on it from the top."""
    import pdfplumber  # the bake alone reads it: not in requirements.txt

    with pdfplumber.open(io.BytesIO(content)) as document:
        return (document.pages[0].extract_text() or "").splitlines()


def parse_table(content: bytes, series: str) -> pd.Series:
    """Every month of ``series`` in the dashboard's table, by its first day; raises where the unit is another."""
    _table, kind, unit = DASHBOARD_TABLES[series]
    rows = [{key.strip(): value for key, value in row.items()} for row in json.loads(content)]  # one key has a blank after it, "Type "
    wanted = [row for row in rows if row.get("Type") == kind and row.get("Value") is not None]
    if other := {row.get("Unit") for row in wanted} - {unit}:
        raise ValueError(f"Alberta's dashboard gives {kind} in {', '.join(map(str, other))}, not {unit}")
    values = pd.Series({pd.Timestamp(row["Date"]): float(row["Value"]) for row in wanted}, dtype=float)
    return values.sort_index().rename(series)


def parse_dashboard(content: bytes, series: str) -> pd.Series:
    """What is kept of ``series`` from the dashboard's table (``DASHBOARD_KEPT``); raises where a month is missing."""
    first, last = DASHBOARD_KEPT[series]
    values = parse_table(content, series).loc[first:last]
    if list(values.index) != list(pd.date_range(first, last, freq="MS")):
        raise ValueError(f"Alberta's dashboard lacks a month of {series} from {first:%Y-%m} to {last:%Y-%m}")
    return values


def parse_components(lines: Sequence[str], year: int) -> pd.Series:
    """The price of Western Canadian Select in ``year``'s file, U.S. dollars a barrel, by each month's first day; raises where the table isn't as the files since 2009 have it.

    Its first table has a row a month from January: the exchange rate, the price, and seven figures not read.
    """
    heads = [place for place, line in enumerate(lines) if re.match(rf"{year} \(?\$CDN/\$US\)? \(?\$US/bbl\)? ", line, re.IGNORECASE)]
    above = " ".join(lines[:heads[0]]) if heads else ""
    if "WCS" not in above or "Settlement" not in above:
        raise ValueError(f"Alberta's file of {year} has no table of WCS settlement prices as the program knows it")
    values: dict[pd.Timestamp, float] = {}
    for name, line in zip(_MONTHS, lines[heads[0] + 1:], strict=False):
        row = re.match(rf"{name[:3]} \d\.\d+ (-?\d+\.\d+) ", line)
        if row is None:
            break
        values[pd.Timestamp(year, len(values) + 1, 1)] = float(row.group(1))
    if not values:
        raise ValueError(f"Alberta's file of {year} has no month under its table's heading")
    return pd.Series(values, dtype=float).rename(WCS_SERIES)


def _amount(text: str) -> float:
    """An amount of ``_AMOUNT``'s kinds as a number."""
    figure = float(re.sub(r"[^\d.]", "", text))
    return -figure if "-" in text or "(" in text else figure


def parse_calculation(lines: Sequence[str], month: pd.Timestamp) -> Calculation:
    """``month``'s gas prices from its calculation; raises where it is another month's, lacks a figure, or its own sum doesn't hold.

    The sum, from 2011-01 on: the market price less the deduction for transport, times the pipeline's fuel factor. It is
    worked out again to within the rounding of its figures, so that a misprint of any of them stops the bake (the province's two
    copies of the reference price hold six, ``commodities.ALBERTA_MISPRINTS``). Four months' figures, whose files hold no text,
    were read by eye (``READ_BY_EYE``).
    """
    text = "\n".join(re.sub(r"\s", "", line) for line in lines)  # without blanks: the files' spacing splits words, "Mo nthly", "a nd"
    if re.sub(r"\s", "", month_title(month)) not in "".join(text.splitlines()[:3]):
        raise ValueError(f"Alberta's calculation is not {month_title(month)}'s: {' '.join(lines[:3])[:90]!r}")
    found = dict(READ_BY_EYE.get(month, {}))
    for name, words in _CALCULATION_LINES.items():
        if name in found:
            continue
        figure = re.search(words, text)
        if figure is None:
            drawn = "; it has no text but its title, so its figures are to be read by eye (alberta_data.READ_BY_EYE)" if len(lines) < 6 else ""
            raise ValueError(f"Alberta's calculation of {month:%Y-%m} has no {name} as the program knows it{drawn}")
        found[name] = _amount(figure.group(1))
    worked = (found["market price"] - abs(found["deduction"])) * found["fuel factor"]  # written below zero to 2011-05
    if abs(worked - found["price before amendments"]) > 0.002 + 0.0005 * abs(found["market price"]):
        raise ValueError(f"Alberta's calculation of {month:%Y-%m} doesn't add up: ({found['market price']} - {found['deduction']}) x {found['fuel factor']} is {worked:.3f}, not {found['price before amendments']}")
    return Calculation(found["market price"], found["reference price"])
