"""Bank of England / Office for National Statistics data pipelines for the UK chart (batch 3).

Sources, measured from Terry's laptop on 2026-10-06 (the cloud copy cannot
reach them; ``tools/uk_fixtures/README.md`` holds the measurements):

* Yields: the Bank of England's fitted **par** gilt yields, daily, from its
  statistical database (IADB): 5-year from 1993-12, 10-year from 1993-11,
  20-year from 2000-01. Before them, the monthly average gilt yields of the
  Bank's "A millennium of macroeconomic data", baked (``uk_archive_data``):
  the 10-year from 1935 and the 20-year from 1963, drawn as steps, as
  Canada's monthly history is. Par rather than zero-coupon yields: the
  millennium's are redemption yields of real gilts, which the par curve
  follows (a par yield is the coupon a gilt priced at par would pay) and the
  zero-coupon curve does not, by up to 0.9 points in 1979-1981; and the
  market quotes the 10-year as a gilt's yield. The 1-, 2-, 3-, 7- and
  30-year, which the database lacks, are par yields worked out from the
  Bank's spot curve, and the 1- and 3-month its curve of overnight index
  swaps (50.4, ``uk_curves``); before that curve the 3-month is the yield of
  Treasury bills (``bill_yields``).
* Debt: general government consolidated gross debt (ONS BKPX, the
  Maastricht measure, the counterpart of Canada's general government gross
  debt), monthly from 1975-03. Before it the millennium's national debt
  (end of each financial year, from 1690/91), a different quantity (central
  government's debt), so a curve of its own, drawn dotted until BKPX begins,
  as Canada's federal debt before 1933 is; the two meet within 3 % (£52.1bn
  and £53.7bn at 31 March 1975). Beside it, public sector net debt
  excluding the public sector banks (ONS HF6W, the UK's headline measure),
  monthly from 1975-03 (Terry, 2026-10-06: "add net too").
* GDP: at market prices, current prices, seasonally adjusted (ONS YBHA),
  quarterly from 1955, summed over four quarters, its latest quarter from the
  GDP first quarterly estimate until the national accounts carry it
  (``ONS_SOONER``, batch 43.3); before it the millennium's annual composite
  estimate, from 1700, joined as Canada's history is.
* Interest: general government interest and dividends paid to the private
  sector and the rest of the world (ONS NMYX), consolidated as Canada's and
  the U.S.'s aggregates are, quarterly from 1946, summed over four quarters.
* Levels (``--debt:LETTERS``): central government (f) and local government
  (m; n is the same, the only level that is not central). The devolved
  governments are inside central government in the UK accounts, so there is
  no "p" level. Central debt ONS BKPW (monthly from 1975), local MDYT
  (quarterly from 1966); central interest NMFX, local NUGW (from 1946).
  Debt one level owes another is netted out of the consolidated total
  (BKPX), so the levels add up to more than it.
* Population: UK resident population (ONS EBAQ, mid-year estimates
  interpolated quarterly, from 1955); before it the millennium's estimates
  (Great Britain 1707-1800, with all of Ireland 1801-1921, with Northern
  Ireland only from 1922: the step in 1922 is Ireland's independence).

Every figure is dated by the day it describes: a stock at the end of its
month or quarter, a four-quarter sum at the end of its last quarter. Values
are in pounds (and persons): ONS gives most series in £m, HF6W in £bn and
the population in thousands; each series' unit is checked against the one
measured, so a change of unit fails rather than shifting a curve a
thousandfold.

The Bank of England database's series and the ONS's (batch 19.2,
``iadb_series``, ``ons_series``): their history is in ``ratesplot/data/boe/``
and ``ratesplot/data/ons/``, and a drawing takes from the source only the
recent part. The ONS cannot be asked for part of a series, so it is asked
for the whole, as before, and only its last 24 months are taken. If a source
fails, the baked history alone, with a warning.
"""

from __future__ import annotations

import io
from datetime import datetime
from collections.abc import Iterable
from functools import partial

import pandas as pd

from .config import (
    BILLION,
    BOE_IADB_FROM,
    BOE_IADB_URL,
    DATE_COLUMN,
    GDP_COLUMN,
    MILLION,
    ONS_TIMESERIES_URL,
    POPULATION_COLUMN,
    RECENT_PART_REVISED,
    RECENT_PART_UNREVISED,
    THOUSAND,
    UK_DEBT_COLUMN,
    UK_INTEREST_COLUMN,
    UK_MARKET_DEBT_COLUMN,
    UK_NATIONAL_DEBT_COLUMN,
    UK_NET_DEBT_COLUMN,
    UK_SWAPS_FROM,
    YIELD_TERMS,
    PlotConfig,
    component_column,
    nation_by_key,
)
from .baked import read_series, with_recent_part
from .http import downloads_of, uk_get
from .joins import CARRIED_ATTR, chain, embedded_frame, ttm_sum
from .market_value import with_market_value
from .uk_curves import BOE_BAKED_SOURCE, UK_CURVE_EARLIEST, UK_PAR_TERMS, UK_REAL_EARLIEST, UK_REAL_TERMS, UK_SWAP_TERMS, curve_of, curve_series
from .uk_archive_data import (
    EMBEDDED_UK_10Y_HISTORY,
    EMBEDDED_UK_20Y_HISTORY,
    EMBEDDED_UK_DEBT_HISTORY,
    EMBEDDED_UK_GDP_HISTORY,
    EMBEDDED_UK_POPULATION_HISTORY,
)

# ``Datefrom`` names the month in English (``iadb_date``); strftime's %b
# would follow the machine's locale.
_ENGLISH_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

# Chart column -> IADB code of the Bank of England's daily nominal par yield,
# and its first day (measured 2026-10-06).
UK_YIELD_SERIES = {"5-Year": "IUDSNPY", "10-Year": "IUDMNPY", "20-Year": "IUDLNPY"}
UK_YIELD_EARLIEST = {
    "5-Year": pd.Timestamp("1993-12-01"),
    "10-Year": pd.Timestamp("1993-11-01"),
    "20-Year": pd.Timestamp("2000-01-04"),
}
# The terms of the database's par yields (config.YIELD_TERMS keys), in their order.
UK_YIELD_TERMS = tuple(term for term, column in YIELD_TERMS.items() if column in UK_YIELD_SERIES)
# The baked monthly history of a term, drawn as steps before its daily series begins.
_YIELD_HISTORY = {"10-Year": EMBEDDED_UK_10Y_HISTORY, "20-Year": EMBEDDED_UK_20Y_HISTORY}
# The 3-month before the swaps' curve (``uk_curves``) begins: the Bank's month-end rate of discount of 3-month Treasury
# bills, from 1975-01; it stopped with 2017-06. A discount is a part of the sum repaid, so the yield, on what the bill
# costs, is higher (``bill_yields``): 16.97 for the 16.28 of 1980-03.
UK_BILLS_SERIES = "IUMAJNB"
UK_BILLS_EARLIEST = pd.Timestamp("1975-01-31")
_BILL_DAYS = 91
_YEAR_DAYS = 365
# Two days on which the Bank's par yields are misprints at all three terms: 0.15 to 0.43 points from the par yields of its
# own curve, which runs on smoothly from the day before to the day after, and equals them to 0.01 on both of those. Each
# by what is published and what is drawn, the curve's (``uk_curves.par_yields``; 2027-01-01).
_PAR_MISPRINTS = {
    "5-Year": {"2003-09-12": (4.8220, 4.3911), "2006-12-18": (4.7861, 4.9404)},
    "10-Year": {"2003-09-12": (4.9666, 4.6254), "2006-12-18": (4.5190, 4.6860)},
    "20-Year": {"2003-09-12": (4.9011, 4.7110), "2006-12-18": (4.2278, 4.3975)},
}
# Where ``fetch_uk_yields`` records, in the frame's ``attrs``, the last date
# of each column's monthly history ({column: date}), which is drawn as steps.
YIELD_HISTORY_ATTR = "monthly_history_through"
# Where it records what a spread sets against a term's monthly figure while the other term is daily (50.4): the other's
# average of that month, or its last figure in it where the monthly ones are month ends' (the bills'); beside these, the
# other's average of the month too, where it has no more. {monthly column: {other column: {the monthly figure's date:
# figure}}}, plain figures: pandas compares attrs by value.
BESIDE_MONTHS_ATTR = "beside_months"
MONTH_ENDS = ("3-Month",)
_NO_VALUES = pd.Series(dtype=float, index=pd.DatetimeIndex([], name=DATE_COLUMN))
# Short forward-fill of the daily yields: bridges a holiday or a missing
# print in one term, so a spread has a value on the days the other has (as
# for Canada's), never more than this many rows.
_DAILY_FILL_LIMIT = 3

# ONS series: CDID -> (the path of its time-series page, the unit its
# description gives, the multiplier to pounds or persons, 1 for a rate in
# percent). MDYT's description
# (dataset EDP) has no unit: it is £m, as the EDP tables say, and its 2026 Q2
# value (£138,883m) is the right size beside BKPX's £3,183,350m.
ONS_SERIES = {
    "BKPX": ("/economy/governmentpublicsectorandtaxes/publicsectorfinance/timeseries/bkpx/pusf", "m", MILLION),
    "BKPW": ("/economy/governmentpublicsectorandtaxes/publicsectorfinance/timeseries/bkpw/pusf", "m", MILLION),
    "MDYT": ("/economy/governmentpublicsectorandtaxes/publicspending/timeseries/mdyt/edp", "", MILLION),
    "HF6W": ("/economy/governmentpublicsectorandtaxes/publicsectorfinance/timeseries/hf6w/pusf", "bn", BILLION),
    "NMYX": ("/economy/governmentpublicsectorandtaxes/publicsectorfinance/timeseries/nmyx/pusf", "m", MILLION),
    "NMFX": ("/economy/governmentpublicsectorandtaxes/publicsectorfinance/timeseries/nmfx/pusf", "m", MILLION),
    "NUGW": ("/economy/governmentpublicsectorandtaxes/publicsectorfinance/timeseries/nugw/pusf", "m", MILLION),
    "YBHA": ("/economy/grossdomesticproductgdp/timeseries/ybha/ukea", "m", MILLION),
    "EBAQ": ("/economy/grossdomesticproductgdp/timeseries/ebaq/ukea", ",000", THOUSAND),
    # The ONS's own 12-month rate of the CPI, monthly from 1989-01, in percent
    # (batch 13.1, --inflation): taken as published, not computed from the
    # index (D7BT, 2015 = 100), since the ONS computes it from the unrounded
    # index. Measured 2026-11-03: the rise of D7BT's published index, rounded
    # to a tenth, differs from D7G7 in 190 of 453 months, by up to 0.19.
    "D7G7": ("/economy/inflationandpriceindices/timeseries/d7g7/mm23", "%", 1.0),
    # The CPI itself, all items, 2015 = 100, monthly from 1988-01, to a tenth
    # (batch 13.2, --constant; measured 2026-11-03): the millennium index
    # (uk_archive_data, also 2015 = 100) before it, within 0.04 % where they meet.
    "D7BT": ("/economy/inflationandpriceindices/timeseries/d7bt/mm23", "Index, base year = 100", 1.0),
    # The balance of payments (batch 23, --payments; ``ratesplot.payments``),
    # dataset PNBP, quarterly from 1955 Q1, seasonally adjusted, £m a quarter
    # (not at annual rates): the current account's credits and debits (HBON
    # less HBOO is the balance, HBOP, exactly) and total trade's exports and
    # imports of goods and services. Measured 2026-11-11.
    "HBON": ("/economy/nationalaccounts/balanceofpayments/timeseries/hbon/pnbp", "m", MILLION),
    "HBOO": ("/economy/nationalaccounts/balanceofpayments/timeseries/hboo/pnbp", "m", MILLION),
    "IKBH": ("/economy/nationalaccounts/balanceofpayments/timeseries/ikbh/pnbp", "m", MILLION),
    "IKBI": ("/economy/nationalaccounts/balanceofpayments/timeseries/ikbi/pnbp", "m", MILLION),
}
# The frequency the program reads of each ONS series (``ons_series``): a
# debt at the end of each month where the ONS has months (BKPX, BKPW and
# HF6W, from 1975), else of each quarter (MDYT has none); the interest, GDP
# and the population by quarter. Measured 2026-10-22; declared, so that a
# series whose months stop is refused (and drawn from its bake) rather than
# drawn by quarter unseen. These are baked (batch 19.2) under
# ``ratesplot/data/ons/`` (``tools/bake_archives.py --only ons``), a file
# each, named by the CDID; one request answers every frequency of a series.
ONS_SERIES_READ = {
    "BKPX": "months",
    "BKPW": "months",
    "MDYT": "quarters",
    "HF6W": "months",
    "NMYX": "quarters",
    "NMFX": "quarters",
    "NUGW": "quarters",
    "YBHA": "quarters",
    "EBAQ": "quarters",
    "D7G7": "months",
    "D7BT": "months",
    "HBON": "quarters",
    "HBOO": "quarters",
    "IKBH": "quarters",
    "IKBI": "quarters",
}
# The same series in a dataset the ONS publishes sooner (batch 43.3,
# ``_with_sooner_quarters``): GDP (YBHA) in the GDP first quarterly estimate
# (dataset PN2), about six weeks after each quarter, about six weeks before
# the quarterly national accounts (UKEA) carry it; trade's exports and
# imports (IKBH, IKBI) in the monthly UK trade release (MRET), a quarter whole
# with its third month, about six weeks after it, against the balance of
# payments (PNBP) at the end of the next quarter. Measured 2026-11-18: each
# equal to the dataset the program reads in every quarter both hold (YBHA in
# 286 from 1955, IKBH and IKBI in 118 from 1997), and a quarter later (2026
# Q3, released 2026-11-12, where UKEA and PNBP end at Q2, released 2026-09-30).
# Only its quarters after the series' last are taken: the main dataset stays
# the record, its revisions of earlier quarters reaching the chart when it
# carries them. Not baked: only those quarters are read.
ONS_SOONER = {
    "YBHA": "/economy/grossdomesticproductgdp/timeseries/ybha/pn2",
    "IKBH": "/economy/nationalaccounts/balanceofpayments/timeseries/ikbh/mret",
    "IKBI": "/economy/nationalaccounts/balanceofpayments/timeseries/ikbi/mret",
}
ONS_BAKED_SOURCE = "ons"
UK_DEBT_SERIES = "BKPX"
UK_NET_DEBT_SERIES = "HF6W"
UK_INTEREST_SERIES = "NMYX"
UK_GDP_SERIES = "YBHA"
UK_INFLATION_SERIES = "D7G7"
UK_CPI_SERIES = "D7BT"
UK_POPULATION_SERIES = "EBAQ"
# Levels of government (--debt:LETTERS): central "f", local "m". "n" (every
# level but the central one) is local government too, drawn as "m" (the UK's
# level synonym in config.NATIONS); there is no "p".
_LEVEL_DEBT_SERIES = {"f": "BKPW", "m": "MDYT"}
_LEVEL_INTEREST_SERIES = {"f": "NMFX", "m": "NUGW"}
# Local government's debt was counted at the financial year's end from 1975 to
# 1986: the ONS gives each March's figure for the three quarters after it too
# (MDYT, measured 2026-12-25: 35 of 35). Those are no observations of their
# own: under -r and -p each year's ratio is March's.
_LOCAL_DEBT_CARRIED = (pd.Timestamp("1975-06-30"), pd.Timestamp("1986-09-30"))

# A quarter's population is dated this many days after the quarter begins:
# about its middle, where an interpolation of mid-year estimates centres it.
_QUARTER_MIDDLE_DAYS = 45

# First observation of each UK input other than the yields, to warn when
# ``--start`` is earlier (``uk_series_earliest`` adds the chosen yields).
UK_SERIES_EARLIEST = {
    # Interest: NMYX's first quarter (1946 Q1) starts here, though its first
    # four-quarter sum is dated 1946-12-31.
    "TTM UK Interest Paid (NMYX)": pd.Timestamp("1946-01-01"),
}


# ---------------------------------------------------------------------------
# Raw source access
# ---------------------------------------------------------------------------


def parse_iadb_csv(text: str) -> pd.DataFrame:
    """Parse a Bank of England database CSV in its ``CSVF=TN`` layout; date-indexed, one float column per series.

    The layout: ``DATE,CODE1,CODE2,...``, one row per date written
    ``01 Sep 2026``, an empty cell where a series has no value that day. A
    monthly series is dated by the month's last day. Anything else (its
    error page, the ``CSVF=CT`` layout) raises.
    """
    frame = pd.read_csv(io.StringIO(text), dtype=str)
    if frame.empty or frame.columns[0] != "DATE":
        raise ValueError(f"expected a CSV whose first column is DATE, got {list(frame.columns)[:3]}")
    dates = pd.DatetimeIndex(pd.to_datetime(frame["DATE"], format="%d %b %Y"), name=DATE_COLUMN)
    values = frame.drop(columns="DATE").apply(pd.to_numeric, errors="coerce").set_axis(dates)
    if values.index.duplicated().any():
        raise ValueError("a date appears twice")
    return values.sort_index()


def iadb_date(day: pd.Timestamp) -> str:
    """A date as the database's ``Datefrom`` takes it, ``20/Aug/2026``; the month's name in English whatever the locale."""
    return f"{day.day:02d}/{_ENGLISH_MONTHS[day.month - 1]}/{day.year}"


def iadb_download(code: str, date_from: str = BOE_IADB_FROM) -> pd.Series:
    """Ask the Bank of England database for one series from ``date_from`` on (its every value by default); without missing days.

    One request (cached and kept as the others are). A request the database
    cannot serve (an unknown code, a start it refuses) is redirected to its
    error page, which a browser shows as a page: here it raises, naming the
    page, rather than being read as data. So does an answer with no values:
    no series the program reads is empty from any date it asks for.
    """
    params = {
        "csv.x": "yes",
        "Datefrom": date_from,
        "Dateto": "now",
        "SeriesCodes": code,
        "CSVF": "TN",
        "UsingCodes": "Y",
        "VPD": "Y",
        "VFD": "N",
    }
    response = uk_get(BOE_IADB_URL, params)
    if response.history or "ErrorPage" in (response.url or ""):
        raise ValueError(f"the Bank of England database redirected to {response.url} (an error page), not data")
    frame = parse_iadb_csv(response.text)
    if code not in frame.columns:
        raise ValueError(f"the Bank of England database returned no {code} column ({list(frame.columns)})")
    return frame[code].dropna().rename(code)


def iadb_series(code: str, *, revised: bool = False) -> pd.Series:
    """Return one Bank of England database series, without missing days: its baked history, then its recent part from the database.

    Batch 19.2 (``ratesplot.baked``): the history is in
    ``ratesplot/data/boe/``, and only the last two months are asked for
    (``revised``: 24 months, for a series the Bank may revise); a series not
    yet baked is asked for whole, from ``BOE_IADB_FROM``. If the database
    fails, the baked history alone, to its last date, with a warning.
    """
    return with_recent_part(
        BOE_BAKED_SOURCE,
        code,
        f"Bank of England {code}",
        lambda start: iadb_download(code) if start is None else iadb_download(code, iadb_date(start)),
        RECENT_PART_REVISED if revised else RECENT_PART_UNREVISED,
    )


def bill_yields() -> pd.Series:
    """The yields of the UK's 3-month Treasury bills at each month's end, worked out from the Bank's rate of discount (``UK_BILLS_SERIES``), dated by the month's last day, as Hungary's month ends are, to the last month before the swaps' curve; from the bake alone, a series that has stopped."""
    discount = read_series(BOE_BAKED_SOURCE, UK_BILLS_SERIES)
    if discount is None:
        raise ValueError(f"{UK_BILLS_SERIES} is not in the program's history")
    discount = discount.dropna().loc[lambda values: values.index < UK_SWAPS_FROM]
    return (discount / (1.0 - discount / 100.0 * _BILL_DAYS / _YEAR_DAYS)).round(4).rename_axis(DATE_COLUMN)


def _mended(column: str, daily: pd.Series) -> pd.Series:
    """A daily par yield with its misprints (``_PAR_MISPRINTS``) put right, where the Bank still publishes them."""
    for day, (published, right) in _PAR_MISPRINTS.get(column, {}).items():
        if abs(daily.get(pd.Timestamp(day), 0.0) - published) < 5e-5:
            daily = daily.copy()
            daily[pd.Timestamp(day)] = right
    return daily


def _ons_date(row: dict, frequency: str) -> pd.Timestamp:
    """Return the last day of the period an ONS row describes: ``1975 Q1`` -> 1975-03-31, ``1975 MAR`` -> 1975-03-31."""
    text = str(row["date"]).strip()
    if frequency == "quarters":
        period = pd.Period(text.replace(" ", ""), freq="Q")
    elif frequency == "months":
        period = pd.Period(datetime.strptime(text.title(), "%Y %b"), freq="M")
    else:
        period = pd.Period(text, freq="Y")
    return period.end_time.normalize()


def parse_ons_series(data: dict, cdid: str, frequency: str) -> pd.Series:
    """Return one frequency ("months", "quarters" or "years") of an ONS time series as a date-indexed float series in its own unit.

    ONS writes values as strings, ``""`` where there is none; each row is
    dated by its period's last day (``_ons_date``). The unit the series'
    description gives must be the one measured (``ONS_SERIES``).
    """
    _path, unit, _multiplier = ONS_SERIES[cdid]
    found = str(data.get("description", {}).get("unit", "")).strip()
    if found != unit:
        raise ValueError(f"ONS {cdid}: expected unit {unit!r}, found {found!r}")
    rows = [row for row in data.get(frequency, []) if str(row.get("value", "")).strip()]
    values = pd.Series(
        [float(str(row["value"]).replace(",", "")) for row in rows],
        index=pd.DatetimeIndex([_ons_date(row, frequency) for row in rows], name=DATE_COLUMN),
        dtype=float,
        name=cdid,
    )
    if values.index.duplicated().any():
        raise ValueError(f"ONS {cdid}: a {frequency[:-1]} appears twice")
    return values.sort_index()


def ons_download(cdid: str, frequency: str) -> pd.Series:
    """Ask the ONS for one time series (``ONS_SERIES``): its every value at ``frequency``, in its own unit; raises if it has none there.

    One request (cached and kept as the others are), which answers every
    frequency of the series, so each frequency asks the same. The ONS cannot
    be asked for a series from a date (measured 2026-10-22, for all nine):
    the time-series page's own filter fields (from-year, from-quarter,
    from-month), given to this JSON, to the CSV download the page links or
    to the beta API's copy of the JSON, are ignored, and the old API was
    retired on 2024-11-25. Every answer is the whole series.
    """
    path, _unit, _multiplier = ONS_SERIES[cdid]
    values = parse_ons_series(uk_get(ONS_TIMESERIES_URL.format(path=path)).json(), cdid, frequency)
    if values.empty:
        raise ValueError(f"ONS {cdid} has no {frequency}")
    return values


def _ons_answer(cdid: str, start: pd.Timestamp | None) -> pd.Series:
    """The ONS's answer for one series at the frequency read (``ons_download``), always whole; ``start`` is the recent part's first date.

    An answer with no value from ``start`` on raises, naming the series: the
    join would otherwise end the series at the bake's values before it.
    """
    values = ons_download(cdid, ONS_SERIES_READ[cdid])
    if start is not None and not (values.index >= start).any():
        raise ValueError(f"the ONS gave no values of {cdid} from {start:%Y-%m-%d}")
    return values


def ons_series(cdid: str) -> pd.Series:
    """Return one ONS series (``ONS_SERIES``) at the frequency the program reads of it (``ONS_SERIES_READ``), in pounds or persons.

    Batch 19.2 (``ratesplot.baked``): its history is in
    ``ratesplot/data/ons/``. The ONS cannot be asked for a series from a
    date (``ons_download``), so a drawing asks for the whole series, as
    before, and takes only its values from 24 months before the bake's last
    value on (every ONS series the program reads is revised: debt, interest,
    GDP, population), the bake's before them: 19.2's plan for a source that
    cannot be asked for a date range. A revision further back reaches the
    chart once the daily re-bake's pull request is merged, as FRED's and
    Eurostat's do. If the ONS fails, the baked history alone, to its last
    value, with a warning; a series not baked is the ONS's whole answer, as
    before 19.2. Raises if the ONS has no values at that frequency and there
    is no bake. A series the ONS publishes sooner in another dataset
    (``ONS_SOONER``) goes on with that dataset's later quarters
    (``_with_sooner_quarters``, batch 43.3).
    """
    _path, _unit, multiplier = ONS_SERIES[cdid]
    values = with_recent_part(
        ONS_BAKED_SOURCE, cdid, f"ONS {cdid}", lambda start: _ons_answer(cdid, start), RECENT_PART_REVISED
    )
    if cdid in ONS_SOONER:
        values = _with_sooner_quarters(cdid, values)
    return values * multiplier


def _with_sooner_quarters(cdid: str, values: pd.Series) -> pd.Series:
    """``values`` (ONS series ``cdid`` in its own unit) and after its last date the periods of the dataset the ONS publishes it in sooner (``ONS_SOONER``, batch 43.3).

    The sooner dataset's earlier periods are not taken: the main dataset is
    the record. If that dataset fails, ``values`` as they are, with a
    warning naming where the series ends.
    """
    try:
        sooner = parse_ons_series(uk_get(ONS_TIMESERIES_URL.format(path=ONS_SOONER[cdid])).json(), cdid, ONS_SERIES_READ[cdid])
    except Exception as exc:  # noqa: BLE001 - any failure: the series as the main dataset has it
        end = f"{values.index.max():%Y-%m-%d}" if len(values) else "its bake"
        print(f"  Warning: ONS {cdid}'s sooner release unavailable ({exc}); it ends at {end}.")
        return values
    later = sooner.loc[sooner.index > values.index.max()] if len(values) else sooner.iloc[:0]
    return pd.concat([values, later]) if len(later) else values


# ---------------------------------------------------------------------------
# Per-curve fetchers
# ---------------------------------------------------------------------------


def uk_series_earliest(config: PlotConfig) -> dict[str, pd.Timestamp]:
    """Return the first observation of the UK inputs, by name, for the coverage warning.

    The yields are those of the chosen terms the UK has (and the spreads'
    terms), each from its baked history if it has one.
    """
    terms = set(config.yield_terms) | ({term for pair in config.spread_pairs for term in pair} if config.spreads else set())
    earliest: dict[str, pd.Timestamp] = {}
    for term, column in YIELD_TERMS.items():
        if term in terms and column in UK_YIELD_SERIES:
            history = _YIELD_HISTORY.get(column)
            source = "monthly average before the par yield" if history else UK_YIELD_SERIES[column]
            earliest[f"{column} Yield ({source})"] = pd.Timestamp(history[0][0]) if history else UK_YIELD_EARLIEST[column]
        elif term in terms and column in UK_REAL_TERMS:
            earliest[f"{column} Yield (the Bank of England's real spot curve)"] = UK_REAL_EARLIEST[column]
        elif term in terms and column in UK_PAR_TERMS:
            earliest[f"{column} Yield (worked out from the Bank of England's nominal spot curve)"] = UK_CURVE_EARLIEST[column]
        elif term in terms and column in UK_SWAP_TERMS:
            bills = column == "3-Month"
            earliest[f"{column} Yield ({'Treasury bills before the' if bills else 'the'} overnight index swaps)"] = UK_BILLS_EARLIEST if bills else UK_CURVE_EARLIEST[column]
    named = {
        "UK National Debt (alone, before 1975)": EMBEDDED_UK_DEBT_HISTORY,
        "TTM Nominal GDP (UK, annual before 1955)": EMBEDDED_UK_GDP_HISTORY,
    }
    earliest.update({name: pd.Timestamp(rows[0][0]) for name, rows in named.items() if rows})
    return {**earliest, **UK_SERIES_EARLIEST}


@downloads_of("Bank of England gilt yields")
def fetch_uk_yields(config: PlotConfig) -> pd.DataFrame:
    """Return the UK's gilt yields: each term's monthly history, then its daily par yield, date-indexed.

    The columns are the chosen ones the UK has (``config.fetched_yield_columns``),
    trimmed to the window. ``attrs[YIELD_HISTORY_ATTR]`` gives each column's
    last month of history (drawn as steps). A daily series whose recent part
    fails is drawn from its bake (batch 19.2, ``iadb_series``); one neither
    baked nor answered leaves the term drawn from its monthly history alone,
    or left out where it has none, with a warning. A chosen term the UK does
    not have is named. A yield of the Bank's curves (``uk_curves``: the real
    ones, batch 13.3; those the database lacks and the short rates, 50.4) is
    daily, with no history before it but the 3-month's, the Treasury bills'
    (``bill_yields``).
    """
    offered = lambda column: column in UK_YIELD_SERIES or curve_of(column) is not None  # noqa: E731
    chosen = [column for column in config.fetched_yield_columns if offered(column)]
    absent = [column for column in config.yield_columns if not offered(column)]
    if absent and len(absent) < len(config.yield_columns):  # none left: plotting._warn_no_yields
        print(f"  Note: no UK {', '.join(absent)} yield; the UK chart is drawn without it.")
    if not chosen:
        return pd.DataFrame()

    columns: dict[str, pd.Series] = {}
    history_through: dict[str, pd.Timestamp] = {}
    for column in chosen:
        of_a_curve = curve_of(column) is not None
        code = "" if of_a_curve else UK_YIELD_SERIES[column]
        history = bill_yields().to_frame(column) if column == "3-Month" else embedded_frame(_YIELD_HISTORY.get(column, []), column)
        try:
            daily = curve_series(column) if of_a_curve else _mended(column, iadb_series(code))
        except Exception as exc:
            print(f"  Warning: Bank of England {column} {'yield' if of_a_curve else f'par yield ({code})'} unavailable ({exc}); "
                  + ("drawn from its monthly history alone." if history is not None else "drawn without it."))
            daily = _NO_VALUES
        monthly = history[column] if history is not None else _NO_VALUES
        if not daily.empty:
            monthly = monthly.loc[monthly.index < daily.index[0]]
        if monthly.empty and daily.empty:
            continue
        if not monthly.empty:
            history_through[column] = monthly.index[-1]
        columns[column] = pd.concat([monthly, daily]).rename(column)

    if not columns:
        return pd.DataFrame()
    frame = pd.concat(columns.values(), axis=1).sort_index()
    for column in frame.columns:
        daily_part = frame.index > history_through.get(column, pd.Timestamp.min)
        frame.loc[daily_part, column] = frame.loc[daily_part, column].ffill(limit=_DAILY_FILL_LIMIT)
    beside = _beside_months(columns, history_through)
    frame = frame.rename_axis(DATE_COLUMN).loc[config.start : config.end]
    frame.attrs[YIELD_HISTORY_ATTR] = history_through
    frame.attrs[BESIDE_MONTHS_ATTR] = beside
    _note_worked_out(frame.columns)
    return frame


def _beside_months(columns: dict[str, pd.Series], through: dict[str, pd.Timestamp]) -> dict[str, dict[str, dict[pd.Timestamp, float]]]:
    """What ``BESIDE_MONTHS_ATTR`` holds: for each term with a monthly history, each other term's figure of those months from its own daily ones, from whole series, before the window cuts them.

    Beside a month's end (``MONTH_ENDS``), a term that is itself an average
    of the month gives that average: the two are dated by different days of
    the month, so the frame alone has no day that holds both.
    """
    found: dict[str, dict[str, dict[pd.Timestamp, float]]] = {}
    for monthly, last in through.items():
        dated = {month.to_period("M"): month for month in columns[monthly].loc[:last].index}
        for other, values in columns.items():
            if other == monthly:
                continue
            values = values.dropna()
            by_days = values.index > through.get(other, pd.Timestamp.min)
            by_month = values.loc[by_days].groupby(values.index[by_days].to_period("M"))
            figures = (by_month.last() if monthly in MONTH_ENDS else by_month.mean())
            if monthly in MONTH_ENDS and not by_days.all():
                averages = values.loc[~by_days]
                averages = averages.set_axis(averages.index.to_period("M"))
                figures = pd.concat([averages.loc[~averages.index.isin(figures.index)], figures])
            figures = {dated[month]: float(value) for month, value in figures.items() if month in dated}
            if figures:
                found.setdefault(monthly, {})[other] = figures
    return found


def _note_worked_out(columns: Iterable[str]) -> None:
    """Say in the log which of the yields the Bank of England does not publish as they are drawn (50.4): a comparison's and a spread's legend have no room for it."""
    years = [str(UK_PAR_TERMS[column]) for column in UK_PAR_TERMS if column in columns]
    if years:
        listed = f"{'-, '.join(years[:-1])}- and {years[-1]}-year yields are" if len(years) > 1 else f"{years[0]}-year yield is"
        print(f"  Note: the UK's {listed} worked out, as par yields, from the Bank of England's spot curve.")
    if "3-Month" in columns:
        print("  Note: the UK's 3-month yield is its Treasury bills' at each month's end to 2008-12, worked out from their rate of discount, and from 2009 the rate of overnight index swaps, no government's yield.")
    if "1-Month" in columns:
        print("  Note: the UK's 1-month yield is the rate of overnight index swaps, no government's yield.")


@downloads_of("ONS public sector debt")
def fetch_uk_debt(config: PlotConfig) -> pd.DataFrame | None:
    """Return the chosen aggregate debts, monthly: gross debt (BKPX) with the national debt alone before it, and net debt (HF6W); and by quarters the gross debt at market value (the BIS's, ``market_value``, batch 54.55).

    Each only when chosen (``--aggregate:LIST``, batch 10.4; gross alone by
    default, and where the list names none, ``Nation.view``). The national
    debt (``UK_NATIONAL_DEBT_COLUMN``) is kept as it is, a different
    quantity: its years before BKPX's first month. If the ONS fails, BKPX
    and HF6W are drawn from their bake (``ons_series``, batch 19.2); only
    with neither, the national debt alone, to 2017, with a warning, and no
    net debt, with a warning.
    """
    if not config.include_debt:
        return None
    return with_market_value("uk", UK_MARKET_DEBT_COLUMN, config, partial(_gross_and_net_debt, config))


def _gross_and_net_debt(config: PlotConfig) -> pd.DataFrame | None:
    """The ONS's debts chosen, gross and net (``fetch_uk_debt``)."""
    chosen = nation_by_key("uk").view("debt_aggregates", config.debt_aggregates)
    parts: list[pd.DataFrame] = []
    if "gross" in chosen:
        history = embedded_frame(EMBEDDED_UK_DEBT_HISTORY, UK_NATIONAL_DEBT_COLUMN)
        try:
            live = ons_series(UK_DEBT_SERIES).rename(UK_DEBT_COLUMN).to_frame()
        except Exception as exc:
            print(f"  Warning: ONS {UK_DEBT_SERIES} (UK debt) unavailable ({exc}); the national debt alone (to 2017).")
            live = None
        if live is not None:
            parts.append(live)
        if history is not None:
            parts.append(history if live is None else history.loc[history.index < live.index[0]])
    if "net" in chosen:
        try:
            parts.append(ons_series(UK_NET_DEBT_SERIES).rename(UK_NET_DEBT_COLUMN).to_frame())
        except Exception as exc:
            print(f"  Warning: ONS {UK_NET_DEBT_SERIES} (UK net debt) unavailable ({exc}); not drawn.")
    return pd.concat(parts, axis=1).sort_index() if parts else None


@downloads_of("ONS GDP")
def fetch_uk_gdp(config: PlotConfig) -> pd.DataFrame | None:
    """Return trailing-twelve-month nominal GDP: the annual history joined to the four-quarter sums of YBHA."""
    if not config.needs_gdp:
        return None
    history = embedded_frame(EMBEDDED_UK_GDP_HISTORY, GDP_COLUMN)
    try:
        live = ttm_sum(ons_series(UK_GDP_SERIES)).rename(GDP_COLUMN).to_frame()
    except Exception as exc:
        print(f"  Warning: ONS {UK_GDP_SERIES} (UK GDP) unavailable ({exc}); using the baked history only (to 2016).")
        live = None
    return chain((history, live), GDP_COLUMN, annual_historical=False)


@downloads_of("ONS interest outlays")
def fetch_uk_interest(config: PlotConfig) -> pd.DataFrame | None:
    """Return trailing-twelve-month general government interest (NMYX, four-quarter sums); None, with a warning, if neither the ONS nor its bake gives it."""
    if not config.include_interest:
        return None
    try:
        return ttm_sum(ons_series(UK_INTEREST_SERIES)).rename(UK_INTEREST_COLUMN).to_frame()
    except Exception as exc:
        print(f"  Warning: ONS {UK_INTEREST_SERIES} (UK interest) unavailable ({exc}); not drawn.")
        return None


@downloads_of("ONS debt and interest by level of government")
def fetch_uk_components(config: PlotConfig) -> pd.DataFrame | None:
    """Return debt and TTM interest by level of government (--debt:LETTERS): central "f", local "m" (or "n").

    The UK accounts have no level between them (the devolved governments are
    inside central government): "p" is named and left out. "n", every level
    but the central one, is local government: drawn as "m" is, and once if
    "m" is chosen too (``Nation.view``, the UK's level synonym; batch 10.5:
    before, "n" alone took a colour of its own). A level's series is drawn
    from its bake if the ONS fails (``ons_series``, batch 19.2); one with
    neither is left out, with a warning.
    """
    chosen = config.components
    if "p" in chosen:
        print("  Note: the UK accounts have no provincial or state level (the devolved governments are inside central government); not drawn.")
    if "n" in chosen and "m" in chosen:
        print("  Note: in the UK the non-central level is local government alone: drawn once, as local.")
    columns: list[pd.Series] = []
    for letter in nation_by_key("uk").view("components", chosen):
        if letter not in _LEVEL_DEBT_SERIES:
            continue  # "p" alone, kept by the view, which the UK has not
        for kind, include, series_of in (
            ("debt", config.include_debt, _LEVEL_DEBT_SERIES),
            ("interest", config.include_interest, _LEVEL_INTEREST_SERIES),
        ):
            if not include:
                continue
            cdid = series_of[letter]
            try:
                values = ons_series(cdid) if kind == "debt" else ttm_sum(ons_series(cdid))
            except Exception as exc:
                print(f"  Warning: ONS {cdid} ({kind}, level {letter}) unavailable ({exc}); not drawn.")
                continue
            columns.append(values.rename(component_column(kind, letter)))
    if not columns:
        return None
    frame = pd.concat(columns, axis=1).sort_index()
    frame.attrs[CARRIED_ATTR] = {component_column("debt", "m"): _LOCAL_DEBT_CARRIED}
    return frame


@downloads_of("ONS population")
def fetch_uk_population() -> pd.Series | None:
    """Return the UK population for -p: the baked annual estimates until EBAQ begins, then EBAQ (persons).

    EBAQ interpolates the mid-year estimates to quarters; each quarter is
    dated by its middle, the estimates by 30 June. The two agree where they
    meet (50,946 thousand in 1955 in both), so the baked years simply
    precede the live ones, as Canada's do.
    """
    history = embedded_frame(EMBEDDED_UK_POPULATION_HISTORY, POPULATION_COLUMN)
    try:
        quarterly = ons_series(UK_POPULATION_SERIES)
        middles = quarterly.index.to_period("Q").start_time + pd.Timedelta(days=_QUARTER_MIDDLE_DAYS)
        live = quarterly.set_axis(pd.DatetimeIndex(middles, name=DATE_COLUMN))
    except Exception as exc:
        print(f"  Warning: ONS {UK_POPULATION_SERIES} (UK population) unavailable ({exc}); using the baked estimates only (to 2016).")
        live = None
    parts: list[pd.Series] = []
    if history is not None:
        early = history[POPULATION_COLUMN]
        parts.append(early if live is None or live.empty else early.loc[early.index < live.index.min()])
    if live is not None:
        parts.append(live)
    return pd.concat(parts).sort_index().rename(POPULATION_COLUMN) if parts else None
