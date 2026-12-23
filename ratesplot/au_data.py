"""Australia (batch 14.3, decisions 194 and 195): its readers, on hosts the program had not asked before (Terry's decision 194).

The sources, measured 2026-12-01 from Buddug (the probe and the build's own
measurement, ``G:\\Research\\Claude\\ratesplot_au``), each with python-requests'
own headers (``config.AU_SESSION``), never varied; the ABS's data API with
the one header it documents for its CSV answer (``config.ABS_API_SESSION``):

* Yields (decision 195 (1)): the Reserve Bank's table F2, Australian
  Government bonds at 2, 3, 5 and 10 years, interpolated. Daily from
  2013-05-20 (the 10-year; the 2-, 3- and 5-year from 2013-09-02) in the
  table's CSV (``RBA_F2_CSV_URL``, 200 KB), read whole; before it the
  Bank's old .xls history, baked once (``ratesplot/data/rbahist``, never
  asked by a drawing or the daily job): daily from 1995-01-03 to 2013-05-17,
  and each month's last business day before 1995 (the 10-year from 1969-07,
  the 5-year 1972-01, the 3-year 1992-06; the 2-year has no month before its
  first day). The 2-, 3- and 5-year have no figure from 2013-05-20 to
  2013-08-30: a break in their lines. The indexed bond is left out, its term
  not constant (decision 195 (2)).
* The policy rate (decision 195 (3)): the Reserve Bank's cash rate target,
  daily from 1990-01-23 (F1, ``FIRMMCRTD``), and the interbank overnight cash
  rate as its market rate, daily from 1976-04-07 (``FIRMMCRID``): the table's
  CSV from 2011-01-04, the old .xls history before, baked once as the yields'.
* Debt at face value, the default (batch 54.37; Terry, 2026-12-23, decision
  253): the BIS's nominal total credit to general government (loans and debt
  securities), on FRED (``QAUGANXDCA``), billions of dollars, quarterly from
  1988-Q2: 1,514.5 at 2026-Q2. The figure is known for each June alone: the
  BIS works out the quarters between, and may carry the newest on with the
  IMF's forecasts (its documentation,
  https://www.bis.org/statistics/totcredit/credgov_doc.pdf, 2026-12-07).
* Debt at market value (``--aggregate:market``; decision 195 (4)): general
  government's loans and debt securities in
  the ABS's financial accounts (5232.0, table 28), amounts outstanding at each
  quarter's end, held by all counterparty sectors, $ million, from 1988-Q2:
  one name paper, bonds issued in Australia and offshore, short- and long-term
  loans. Its levels (``--debt:LETTERS``): the national government (table 30)
  and state and local government together (table 32), each consolidated within
  itself, the whole across them (the levels add up to more by their loans
  to each other: 0.2 % in 2026-Q2, up to 22 % in 1989 and 1990), at market
  value alone.
* Interest (decision 195 (5)): general government's interest payable on its
  debt (5206.0, table 17, "other interest", leaving out the interest on
  unfunded superannuation), $ million a quarter, from 1959-Q3; its levels'
  from 1972-Q3 (tables 18 and 19, state and local's to others and to the
  Commonwealth). Four quarters' sums.
* GDP, the population and the balance of payments (decision 195 (6)): the
  ABS's data API, original figures. GDP at current prices a quarter
  (``ANA_AGG``), four quarters' sums, from 1959-Q3. The estimated resident
  population at each quarter's end (``ERP_Q``) from 1981-Q3, and before it the
  World Bank's figure each June 30 on FRED (``POPTOTAUA647NWDB``, from 1960),
  within 0.05 % of the ABS's June figure in the 44 years both have. The balance of
  payments (``BOP``) a quarter from 1959-Q3: credits are goods and services,
  primary and secondary income credits; debits the three debits (the ABS's
  negative, read as amounts). Four quarters' sums, as the others' quarters.
* Consumer prices (decision 195 (7)): the ABS's quarterly index (2011-12 =
  100) from 1948-Q3 stopped with 2025-Q3; its monthly index (Sep 2025 = 100)
  begins 2024-04. The quarterly index is scaled to the monthly one at
  2024-Q2, the monthly one's first whole quarter, and each quarter's figure
  held for its three months, so the index is monthly throughout; from
  2024-04, the monthly index.

The spreadsheets (debt, interest) are read by the bake alone and kept current
by the daily job, which finds each release's folder on its latest-release
page (decision 195 (8)): a drawing reads their bake. Every other series is
baked too (``ratesplot/data/rba``, ``abs``, ``absxl``, and FRED's with
FRED's), so a drawing asks for its recent part alone (``baked.with_recent_part``).
No mortgage rate (Terry, 2026-12-01, decision 195 (9)); no quote of the day.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import re

import pandas as pd

from .baked import frame_with_recent_part, read_series, with_recent_part
from .config import (
    ABS_DATA_URL,
    ABS_RELEASE_PAGES,
    ABS_SITE,
    AU_DEBT_COLUMN,
    AU_INTEREST_COLUMN,
    AU_MARKET_DEBT_COLUMN,
    COMPONENT_LETTERS,
    DATE_COLUMN,
    GDP_COLUMN,
    MILLION,
    POPULATION_COLUMN,
    RBA_CSV_URLS,
    RECENT_PART_REVISED,
    RECENT_PART_UNREVISED,
    PlotConfig,
    component_column,
    nation_by_key,
)
from .de_data import YIELD_HISTORY_ATTR
from .de_data import _DAILY_FILL_LIMIT  # Germany's daily yields' fill: a longer gap is a break
from .http import abs_api_get, au_get, au_page_get, downloads_of
from .us_data import fred_quarter_ends, fred_series

# The baked files of each new source: ``ratesplot/data/rba/CODE.csv`` (the Reserve Bank's tables' CSVs, kept by the
# daily job), ``rbahist/CODE.csv`` (its old .xls history, baked once), ``abs/KEY.csv`` (the data API's series),
# ``absxl/ID.csv`` (the spreadsheets' series, by their Series ID).
RBA_BAKED_SOURCE = "rba"
RBA_HISTORY_SOURCE = "rbahist"
ABS_BAKED_SOURCE = "abs"
ABS_SHEETS_SOURCE = "absxl"

# The program's yield columns Australia has: the Reserve Bank's daily series of each, and its month's (before 1995).
AU_YIELD_COLUMNS = {"2-Year": "FCMYGBAG2D", "3-Year": "FCMYGBAG3D", "5-Year": "FCMYGBAG5D", "10-Year": "FCMYGBAG10D"}
AU_YIELD_MONTHLY = {column: code[:-1] for column, code in AU_YIELD_COLUMNS.items()}
# Each term's first value (measured 2026-12-01), for the coverage warning.
AU_YIELD_EARLIEST = {
    "2-Year": pd.Timestamp("1995-01-03"), "3-Year": pd.Timestamp("1992-06-30"), "5-Year": pd.Timestamp("1972-01-31"),
    "10-Year": pd.Timestamp("1969-07-31"),
}
# The Reserve Bank's two tables read: (table, its series read).
RBA_TABLES = {"f2": tuple(AU_YIELD_COLUMNS.values()), "f1": ("FIRMMCRTD", "FIRMMCRID")}
RBA_CASH_RATE_TARGET = "FIRMMCRTD"  # the cash rate target, daily from 1990-01-23
RBA_INTERBANK_RATE = "FIRMMCRID"  # the interbank overnight cash rate, daily from 1976-04-07
# Market yields and rates, never revised: the recent part two months, the table's CSV read whole all the same.
RBA_RECENT_PART = RECENT_PART_UNREVISED
_RBA_DATE = re.compile(r"^\d{1,2}-[A-Z][a-z]{2}-\d{4}$")

# The ABS's data API series read: (dataflow with its version, key); each baked file named by the flow and the key
# ("ANA_AGG.M3.GPM.10.AUS.Q").
ABS_GDP = ("ANA_AGG,1.0.0", "M3.GPM.10.AUS.Q")  # GDP at current prices, original, $ million a quarter
ABS_POPULATION = ("ERP_Q,1.0.0", "1.3.TOT.AUS.Q")  # estimated resident population, persons, each quarter's end
ABS_CPI_QUARTERLY = ("CPI,1.1.0", "1.10001.10.50.Q")  # all groups, weighted average of eight capitals, 2011-12 = 100
ABS_CPI_MONTHLY = ("CPI,2.0.0", "1.10001.10.50.M")  # the monthly CPI, all groups, Australia, Sep 2025 = 100
# The balance of payments (BOP, current prices, original, $ million a quarter): each pair's credits and debits.
ABS_PAYMENTS_FLOW = "BOP,1.0.0"
ABS_PAYMENTS = {
    "current": (("110", "8710", "8110"), ("120", "8720", "8210")),
    "trade": (("110",), ("120",)),
}
ABS_CPI_STOPPED = pd.Timestamp("2025-09-30")  # the quarterly index's last quarter, 2025-Q3, dated by its last day
AU_PAYMENTS_EARLIEST = pd.Timestamp("1959-09-30")


def abs_code(flow: str, key: str) -> str:
    """The name of one ABS API series' baked file: the flow without its version, then the key ("CPI.1.10001.10.50.M")."""
    return f"{flow.split(',')[0]}.{key}"


def abs_payments_key(item: str) -> str:
    """The BOP key of one item: current prices, original, a quarter."""
    return f"1.{item}.10.Q"


ABS_PAYMENT_ITEMS = tuple(sorted({item for pair in ABS_PAYMENTS.values() for side in pair for item in side}))
# Every ABS API series read (for the bake): (flow, key).
ABS_SERIES_READ = (
    ABS_GDP, ABS_POPULATION, ABS_CPI_QUARTERLY, ABS_CPI_MONTHLY,
    *((ABS_PAYMENTS_FLOW, abs_payments_key(item)) for item in ABS_PAYMENT_ITEMS),
)

# The ABS's spreadsheets: each workbook's release (``config.ABS_RELEASE_PAGES``) and file name, and the series read
# of it, by Series ID, $ million.
ABS_SHEETS = {
    # 5232.0 table 28, general government: one name paper, bonds issued in Australia and offshore, short- and
    # long-term loans and placements; liabilities, amounts outstanding at the quarter's end, all counterparty sectors.
    "debt": ("finance", "5232028.xlsx", ("A3416708F", "A3403130F", "A3399971L", "A3422282W", "A3402380C")),
    # Table 30, the national government's, the same five.
    "debt_f": ("finance", "5232030.xlsx", ("A3426527F", "A3429809J", "A3431234W", "A3429833J", "A3427856L")),
    # Table 32, state and local government's: no bonds issued offshore.
    "debt_n": ("finance", "5232032.xlsx", ("A3424715C", "A3426545K", "A3430703J", "A3428981T")),
    # 5206.0 table 17, general government's income account: property income payable, interest, other interest.
    "interest": ("income", "5206017_Gen_Govt_Income_Account.xlsx", ("A2302108X",)),
    # Table 18, the national government's other interest.
    "interest_f": ("income", "5206018_Nat_Gen_Govt_Income_Account.xlsx", ("A2302143F",)),
    # Table 19, state and local's other interest, to other sectors and to the Commonwealth.
    "interest_n": ("income", "5206019_StateLocal_Gen_Govt_Income_Account.xlsx", ("A2302175X", "A2302174W")),
}
# The chart's levels (--debt:LETTERS): the national government, and state and local government together.
AU_LEVELS = {"f": "_f", "n": "_n"}

# FRED: the World Bank's population, each June 30 (the ABS's June figure), before the ABS's quarters; general
# government's debt at face value (the BIS's nominal total credit to it, billions of dollars, batch 54.37).
AU_POPULATION_SERIES = "POPTOTAUA647NWDB"
AU_FACE_VALUE_DEBT_SERIES = "QAUGANXDCA"
_BILLION = 1e9

# The first observation of each input but the yields, for the coverage warning.
AU_SERIES_EARLIEST = {
    "Gross debt (quarterly)": pd.Timestamp("1988-06-30"),
    "TTM Nominal GDP (ABS national accounts)": pd.Timestamp("1960-06-30"),
    "TTM Interest Paid (ABS national accounts)": pd.Timestamp("1960-06-30"),
}


def series_earliest(config: PlotConfig) -> dict[str, pd.Timestamp]:
    """Return the first observation of Australia's inputs, by name, for the coverage warning: the chosen yields it has, then the rest."""
    earliest = {
        f"{column} Yield (Reserve Bank of Australia)": AU_YIELD_EARLIEST[column]
        for column in config.fetched_yield_columns if column in AU_YIELD_COLUMNS
    }
    return {**earliest, **AU_SERIES_EARLIEST}


# ---------------------------------------------------------------------------
# The Reserve Bank's tables
# ---------------------------------------------------------------------------


def parse_rba_csv(content: bytes) -> pd.DataFrame:
    """Return one of the Reserve Bank's table CSVs as a frame: a column per Series ID, each day dated by itself.

    Read as cp1252 (its title holds an en dash). The ids are the row whose
    first field is "Series ID"; a data row is one whose first field is a date
    ``20-May-2013``; an empty field is no value. A file with no data row raises.
    """
    text = content.decode("cp1252", errors="replace")
    rows = list(csv.reader(io.StringIO(text)))
    ids = next((row for row in rows if row and row[0].strip() == "Series ID"), None)
    if ids is None:
        raise ValueError("expected the Reserve Bank's row starting 'Series ID'")
    names = [name.strip() for name in ids]
    data = [row for row in rows if row and _RBA_DATE.match(row[0].strip())]
    if not data:
        raise ValueError("the Reserve Bank's table holds no day")
    frame = pd.DataFrame([row[: len(names)] + [""] * (len(names) - len(row)) for row in data], columns=names)
    days = pd.to_datetime(frame.pop("Series ID").str.strip(), format="%d-%b-%Y")
    values = frame.apply(lambda column: pd.to_numeric(column.str.strip(), errors="coerce"))
    return values.set_axis(pd.DatetimeIndex(days, name=DATE_COLUMN)).sort_index()


def rba_download(table: str) -> pd.DataFrame:
    """Ask the Reserve Bank for table ``table``'s CSV ("f2"), whole: the series this module reads of it."""
    return parse_rba_csv(au_get(RBA_CSV_URLS[table]).content)[list(RBA_TABLES[table])]


def rba_frame(table: str) -> pd.DataFrame:
    """Return the series read of one Reserve Bank table: their bake (``ratesplot/data/rba``), then the recent part of its CSV."""
    codes = list(RBA_TABLES[table])
    return frame_with_recent_part(RBA_BAKED_SOURCE, codes, f"Reserve Bank of Australia table {table.upper()}",
                                  lambda start: rba_download(table), RBA_RECENT_PART)


def rba_history(code: str) -> pd.Series:
    """One series of the Reserve Bank's old .xls history (``ratesplot/data/rbahist``), read from its bake alone; empty if not baked."""
    values = read_series(RBA_HISTORY_SOURCE, code)
    return values.dropna() if values is not None else pd.Series(dtype=float, name=code)


def _joined(older: pd.Series, newer: pd.Series) -> pd.Series:
    """``older`` before ``newer``'s first date, then ``newer``."""
    newer = newer.dropna()
    if newer.empty:
        return older.dropna()
    return pd.concat([older.dropna().loc[lambda s: s.index < newer.index[0]], newer])


def rba_daily(code: str, current: pd.DataFrame) -> pd.Series:
    """One daily series: its old .xls history (``rbahist``), then the table CSV's (``current``, ``rba_frame``)."""
    return _joined(rba_history(code), current[code] if code in current else pd.Series(dtype=float)).rename(code)


@downloads_of("Reserve Bank of Australia government bond yields")
def fetch_yields(config: PlotConfig) -> pd.DataFrame:
    """Return Australia's chosen yields, date-indexed: each term's month-end values before 1995, then its daily ones, trimmed to the window.

    ``attrs[YIELD_HISTORY_ATTR]`` gives each column's last monthly date
    (drawn as steps). A daily term is carried over a missing day for three
    rows at most, as Germany's are, so a longer gap is a break (the 2-, 3- and
    5-year's summer of 2013). If the Reserve Bank fails with nothing baked, the
    old history alone (to 2013-05-17); none, with a warning.
    """
    chosen = [column for column in config.fetched_yield_columns if column in AU_YIELD_COLUMNS]
    absent = [column for column in config.yield_columns if column not in AU_YIELD_COLUMNS]
    if absent and len(absent) < len(config.yield_columns):  # none left: plotting._warn_no_yields
        print(f"  Note: no Australian {', '.join(absent)} yield; the Australian chart is drawn without it.")
    if not chosen:
        return pd.DataFrame()
    try:
        current = rba_frame("f2")
    except Exception as exc:
        print(f"  Warning: Reserve Bank of Australia table F2 unavailable ({exc}); its old history alone, to 2013.")
        current = pd.DataFrame()
    columns: dict[str, pd.Series] = {}
    history_through: dict[str, pd.Timestamp] = {}
    for column in chosen:
        daily = rba_daily(AU_YIELD_COLUMNS[column], current)
        monthly = rba_history(AU_YIELD_MONTHLY[column])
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
    frame = frame.rename_axis(DATE_COLUMN).loc[config.start : config.end]
    frame.attrs[YIELD_HISTORY_ATTR] = history_through
    return frame


def cash_rates() -> tuple[pd.Series, pd.Series]:
    """The cash rate target (from 1990-01-23) and the interbank overnight cash rate (from 1976-04-07), each daily: the old history, then the table CSV's."""
    try:
        current = rba_frame("f1")
    except Exception as exc:
        print(f"  Warning: Reserve Bank of Australia table F1 unavailable ({exc}); its old history alone, to 2010.")
        current = pd.DataFrame()
    return rba_daily(RBA_CASH_RATE_TARGET, current), rba_daily(RBA_INTERBANK_RATE, current)


# ---------------------------------------------------------------------------
# The ABS's data API
# ---------------------------------------------------------------------------


def _abs_period(text: str) -> pd.Timestamp:
    """The date a period of the ABS's answer is drawn on: a quarter's last day ("2026-Q2"), a month's first ("2026-10")."""
    if "-Q" in text:
        return pd.Period(text.replace("-Q", "Q"), freq="Q").end_time.normalize()
    return pd.Timestamp(f"{text}-01")


def parse_abs_csv(content: bytes, flow: str) -> dict[str, pd.Series]:
    """Return the series of one SDMX-CSV answer of the ABS's data API, by baked name (``abs_code``), each dated by ``_abs_period`` and in units (``UNIT_MULT``).

    Its columns: DATAFLOW, the key's dimensions, TIME_PERIOD, OBS_VALUE, then
    the attributes. An answer with no figure raises.
    """
    rows = list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))
    if not rows:
        raise ValueError(f"the ABS gave no figures of {flow}")
    header = list(rows[0].keys())
    dimensions = header[header.index("DATAFLOW") + 1 : header.index("TIME_PERIOD")]
    found: dict[str, list[tuple[pd.Timestamp, float]]] = {}
    for row in rows:
        value = row.get("OBS_VALUE", "")
        if value in ("", "NaN"):
            continue
        scale = 10.0 ** int(row["UNIT_MULT"]) if row.get("UNIT_MULT") not in (None, "") else 1.0
        key = ".".join(row[dimension] for dimension in dimensions)
        found.setdefault(abs_code(flow, key), []).append((_abs_period(row["TIME_PERIOD"]), float(value) * scale))
    return {
        code: pd.Series([v for _d, v in pairs], index=pd.DatetimeIndex([d for d, _v in pairs], name=DATE_COLUMN), name=code).sort_index()
        for code, pairs in found.items()
    }


def _abs_start(start: pd.Timestamp, key: str) -> str:
    """``startPeriod`` for a series from ``start``: its quarter ("2024-Q3") for a quarterly key, else its month."""
    return f"{start:%Y}-Q{start.quarter}" if key.endswith(".Q") else f"{start:%Y-%m}"


def abs_download(flow: str, key: str, start: pd.Timestamp | None = None) -> dict[str, pd.Series]:
    """Ask the ABS's data API for ``key`` of dataflow ``flow`` ("BOP,1.0.0"; a key may join items with "+") from ``start`` (or every period)."""
    params = {"startPeriod": _abs_start(start, key)} if start is not None else None
    return parse_abs_csv(abs_api_get(ABS_DATA_URL.format(flow=f"ABS,{flow}", key=key), params).content, flow)


def abs_series(flow: str, key: str, *, revised: bool, stopped: pd.Timestamp | None = None) -> pd.Series:
    """Return one ABS API series: its bake (``ratesplot/data/abs``), then its recent part (two months, or 24 for a series the ABS revises)."""
    code = abs_code(flow, key)

    def fetch(start: pd.Timestamp | None) -> pd.Series:
        answered = abs_download(flow, key, start)
        if code not in answered and start is None:
            raise ValueError(f"the ABS gave no value of {code}")
        return answered.get(code, pd.Series(dtype=float, name=code))

    return with_recent_part(ABS_BAKED_SOURCE, code, f"ABS {code}", fetch,
                            RECENT_PART_REVISED if revised else RECENT_PART_UNREVISED, stopped=stopped)


@downloads_of("ABS GDP")
def fetch_gdp(config: PlotConfig) -> pd.DataFrame | None:
    """Return trailing-twelve-month nominal GDP: four quarters' sums of GDP at current prices (the ABS's, original), dated by the last quarter's end; None, with a warning, if the ABS fails."""
    if not config.needs_gdp:
        return None
    try:
        quarters = abs_series(*ABS_GDP, revised=True)
    except Exception as exc:
        print(f"  Warning: ABS national accounts (Australian GDP) unavailable ({exc}); not drawn.")
        return None
    return quarters.rolling(4, min_periods=4).sum().dropna().rename(GDP_COLUMN).to_frame()


def payments_quarters(item: str) -> tuple[pd.Series, pd.Series]:
    """Australia's credits and debits of pair ``item``, each a quarter's flow in dollars (the BOP's items added up; its debits negative, read as amounts); a quarter lacking any item is left out."""
    credit_items, debit_items = ABS_PAYMENTS[item]
    sides = []
    for side, sign in ((credit_items, 1.0), (debit_items, -1.0)):
        parts = [abs_series(ABS_PAYMENTS_FLOW, abs_payments_key(code), revised=True) for code in side]
        sides.append(pd.concat(parts, axis=1).sum(axis=1, min_count=len(parts)).dropna() * sign)
    return sides[0], sides[1]


@downloads_of("ABS consumer prices")
def fetch_consumer_prices() -> pd.Series:
    """Return Australia's consumer price index (Sep 2025 = 100), monthly: the quarterly index scaled at 2024-Q2 and held for each month of its quarter, then the monthly index from 2024-04.

    The quarterly index has stopped (2025-Q3): its bake alone. If the
    monthly index fails with nothing baked, raises.
    """
    monthly = abs_series(*ABS_CPI_MONTHLY, revised=False).dropna()
    try:
        quarterly = abs_series(*ABS_CPI_QUARTERLY, revised=False, stopped=ABS_CPI_STOPPED).dropna()
    except Exception as exc:
        print(f"  Warning: ABS quarterly consumer prices (before {monthly.index[0]:%Y-%m}) unavailable ({exc}); drawn without them.")
        return monthly
    return with_quarterly_index(quarterly, monthly)


def with_quarterly_index(quarterly: pd.Series, monthly: pd.Series) -> pd.Series:
    """The quarterly index (dated by each quarter's end) on the monthly one's base, each quarter's figure held for its three months, before the monthly index's first month.

    Scaled at the monthly index's first whole quarter: its three months'
    mean over the quarterly figure. A quarterly index that lacks that quarter
    leaves the monthly index alone.
    """
    first = monthly.index[0]
    quarter = pd.Period(first, freq="Q")
    if first != quarter.start_time:
        quarter += 1
    months = monthly.loc[quarter.start_time : quarter.end_time]
    at = quarter.end_time.normalize()
    if len(months) != 3 or at not in quarterly.index:
        print(f"  Warning: ABS consumer prices: no quarterly figure for {quarter}; the monthly index alone, from {first:%Y-%m}.")
        return monthly
    scale = months.mean() / quarterly.loc[at]
    held = {}
    for day, value in quarterly.items():
        start = pd.Period(day, freq="Q").start_time
        for offset in range(3):
            held[start + pd.DateOffset(months=offset)] = value * scale
    older = pd.Series(held, dtype=float).sort_index()
    return pd.concat([older.loc[older.index < first], monthly]).rename_axis(DATE_COLUMN).rename(monthly.name)


@downloads_of("ABS population")
def fetch_population() -> pd.Series | None:
    """Return Australia's population for -p: the ABS's estimated resident population at each quarter's end from 1981-Q3, the World Bank's June figures before (FRED); None, with a warning, if the ABS fails."""
    try:
        quarters = abs_series(*ABS_POPULATION, revised=True).dropna()
    except Exception as exc:
        print(f"  Warning: ABS population (Australian) unavailable ({exc}); not drawn.")
        return None
    try:
        frame = fred_series(AU_POPULATION_SERIES, revised=True)
        years = pd.to_numeric(frame.set_index(DATE_COLUMN)[AU_POPULATION_SERIES], errors="coerce").dropna()
        years = years.set_axis(pd.DatetimeIndex(years.index + pd.DateOffset(months=5, days=29), name=DATE_COLUMN))
        quarters = pd.concat([years.loc[years.index < quarters.index[0]], quarters])
    except Exception as exc:
        print(f"  Warning: FRED {AU_POPULATION_SERIES} (Australia's population before {quarters.index[0]:%Y}) unavailable ({exc}); drawn without it.")
    return quarters.rename_axis(DATE_COLUMN).rename(POPULATION_COLUMN)


# ---------------------------------------------------------------------------
# The ABS's spreadsheets: debt and interest
# ---------------------------------------------------------------------------


def release_folder(page: str, content: str, name: str) -> str:
    """The address of workbook ``name`` on a release page's text (its link ``/statistics/.../jun-2026/NAME``); raises if not linked."""
    found = re.findall(r'href="(/statistics/[^"]+/' + re.escape(name) + r')"', content)
    if not found:
        raise ValueError(f"the ABS's {page} release page links no {name}")
    return ABS_SITE + found[0]


def parse_abs_workbook(content: bytes) -> dict[str, pd.Series]:
    """Return every series of an ABS time-series workbook, by Series ID, each quarter dated by its last day, in its unit ($ million).

    Its Data sheets: row 1 the descriptions, then rows named in column A
    (Unit, Series Type, …, Series ID), then a row per period, its date the
    period's last month's first day. A workbook with no Series ID row raises.
    """
    import openpyxl  # in requirements.txt (Export chart's workbooks); only the bake reads these

    book = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    found: dict[str, pd.Series] = {}
    for sheet in book.worksheets:
        if not sheet.title.lower().startswith("data"):
            continue
        rows = list(sheet.iter_rows(values_only=True))
        ids = next((row for row in rows[:15] if row and str(row[0]).strip() == "Series ID"), None)
        if ids is None:
            continue
        data = [row for row in rows if row and isinstance(row[0], (dt.datetime, dt.date))]
        days = pd.DatetimeIndex([pd.Period(row[0], freq="Q").end_time.normalize() for row in data], name=DATE_COLUMN)
        for column, code in enumerate(ids):
            if column == 0 or not code:
                continue
            values = pd.to_numeric(pd.Series([row[column] if column < len(row) else None for row in data], index=days),
                                   errors="coerce")
            found[str(code).strip()] = values.dropna().rename(str(code).strip())
    if not found:
        raise ValueError("expected an ABS time-series workbook (a Data sheet with a 'Series ID' row)")
    return found


def sheets_download(what: str, pages: dict[str, str] | None = None) -> dict[str, pd.Series]:
    """Ask the ABS for workbook ``what`` of ``ABS_SHEETS`` in its latest release: the release page (``pages``: those already read, by name), then the workbook; its series read."""
    page, name, _codes = ABS_SHEETS[what]
    pages = {} if pages is None else pages
    if page not in pages:
        pages[page] = au_page_get(ABS_RELEASE_PAGES[page]).text
    return parse_abs_workbook(au_get(release_folder(page, pages[page], name)).content)


def sheet_sum(what: str) -> pd.Series:
    """The sum of the series of ``ABS_SHEETS[what]``, in dollars, from their bake (``absxl``); a quarter lacking any is left out; raises if one is not baked."""
    _page, _name, codes = ABS_SHEETS[what]
    parts = []
    for code in codes:
        values = read_series(ABS_SHEETS_SOURCE, code)
        if values is None or values.empty:
            raise ValueError(f"ABS series {code} is not baked")
        parts.append(values)
    return pd.concat(parts, axis=1).sum(axis=1, min_count=len(parts)).dropna() * MILLION


@downloads_of("FRED debt")
def _face_value_debt() -> pd.Series:
    """General government's debt at face value, in dollars, dated by the quarter's end, from 1988-Q2: the BIS's, on FRED (batch 54.37)."""
    return fred_quarter_ends(AU_FACE_VALUE_DEBT_SERIES, _BILLION)


@downloads_of("ABS government debt")
def _market_value_debt() -> pd.Series:
    """General government's loans and debt securities in the ABS's financial accounts, in dollars (decision 195 (4)), quarterly from 1988-Q2."""
    return sheet_sum("debt")


def fetch_debt(config: PlotConfig) -> pd.DataFrame | None:
    """Return the chosen aggregate debts of general government (``--aggregate:LIST``, batch 54.37): at face value, the default, and at market value; one whose source fails is left out, with a warning."""
    if not config.include_debt:
        return None
    chosen = nation_by_key("au").view("debt_aggregates", config.debt_aggregates)
    parts: list[pd.Series] = []
    for item, column, read, source in (
        ("gross", AU_DEBT_COLUMN, _face_value_debt, f"FRED {AU_FACE_VALUE_DEBT_SERIES} (Australian debt)"),
        ("market", AU_MARKET_DEBT_COLUMN, _market_value_debt, "ABS financial accounts (Australian debt at market value)"),
    ):
        if item not in chosen:
            continue
        try:
            parts.append(read().rename(column))
        except Exception as exc:
            print(f"  Warning: {source} unavailable ({exc}); not drawn.")
    return pd.concat(parts, axis=1).sort_index() if parts else None


@downloads_of("ABS interest paid")
def fetch_interest(config: PlotConfig) -> pd.DataFrame | None:
    """Return general government's interest payable on its debt (decision 195 (5)), four quarters' sums from 1960-Q2; None, with a warning, if not baked."""
    if not config.include_interest:
        return None
    try:
        quarters = sheet_sum("interest")
    except Exception as exc:
        print(f"  Warning: ABS national accounts (Australian interest) unavailable ({exc}); not drawn.")
        return None
    return quarters.rolling(4, min_periods=4).sum().dropna().rename(AU_INTEREST_COLUMN).to_frame()


@downloads_of("ABS debt and interest by level of government")
def fetch_components(config: PlotConfig) -> pd.DataFrame | None:
    """Return debt and interest by level of government (--debt:LETTERS): the national government's, and state and local government's together; the debt at market value (a note, batch 54.37: at face value there is the total alone). A level whose series is not baked is left out, with a warning."""
    if config.include_debt:
        print("  Note: Australia's debt by level of government is at market value; at face value there is only the total.")
    columns: list[pd.Series] = []
    for letter in COMPONENT_LETTERS:
        if letter not in config.components or letter not in AU_LEVELS:
            continue
        for kind, drawn in (("debt", config.include_debt), ("interest", config.include_interest)):
            if not drawn:
                continue
            try:
                values = sheet_sum(kind + AU_LEVELS[letter])
            except Exception as exc:
                print(f"  Warning: ABS {kind}, level {letter} unavailable ({exc}); not drawn.")
                continue
            if kind == "interest":
                values = values.rolling(4, min_periods=4).sum().dropna()
            columns.append(values.rename(component_column(kind, letter)))
    return pd.concat(columns, axis=1).sort_index() if columns else None


# Every spreadsheet series read (for the bake): (what, Series ID).
ABS_SHEET_SERIES_READ = tuple((what, code) for what, (_page, _name, codes) in ABS_SHEETS.items() for code in codes)
