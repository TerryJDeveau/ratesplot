"""Iceland (batch 14.3): its readers, Statistics Iceland's yearly debt, Eurostat's national accounts, the IMF's, the BIS's and FRED's.

Surveyed 2026-12-26 (``G:\\Research\\Claude\\ratesplot_s143_iceland``: ``survey.md``,
every answer in its ``data``); amounts in krónur. Each series is the only one a
program may read, or the best of those it may:

* ⚠ **The 10-year yield is a real one** (``fetch_yields``, the term "r10"): the
  IMF's government bond yield (``IS_REAL_YIELD_KEY``), monthly from 1992-01, is
  that of index-linked bonds, whose payments rise with consumer prices: 2.9 %
  beside bills at 8 %. FRED's "10-Year: Main" for Iceland (``IRLTLT01ISM156N``)
  is the same series, stopped at 2022-08, under a name that does not say so. Nine
  months are missing, 2022-09 to 2023-05, a break. ⚠ Eight more are misprints: the
  IMF's 1992-05 and 1995-05 to 1995-10 stand 3.0 points over the OECD's, which are
  drawn in their place (``REAL_YIELD_FROM_OECD``), and its 2025-10 is 0.026, between
  2.93 and 2.60, a fraction for a percentage, left out (``REAL_YIELD_BLANKS``). No nominal 10-year that a
  program may read is published: the Central Bank's site keeps its own from
  programs (its robots.txt), and is never asked.
* The 5-year yield, nominal: the OECD's "2 to 9-Year" rate on FRED
  (``IS_MEDIUM_YIELD_SERIES``), monthly, 1993-11 to 2022-08, when it stopped, so
  read from its bake alone. ⚠ Which maturity it is, the source does not say.
* The policy rate (``policy_rates``): the BIS's daily series
  (``bis_data.bis_policy_series``) from 1998-03-02; by its note four of the
  Central Bank's instruments in turn: 7-day collateralised lending to 2009-03-31,
  the current account to 2009-09, the mean of that and of the 28-day certificates
  of deposit to 2014-05-20, the 7-day term deposit since. 18 % from 2008-10-28.
* The overnight rate (``overnight_rate``): the OECD's on FRED
  (``IS_OVERNIGHT_SERIES``), monthly from 1998-06.
* Consumer prices (``fetch_consumer_prices``): the BIS's long series
  (``IS_CPI_KEY``), the national index, monthly from 1939-01. Eurostat's
  harmonised index begins in 2015-12, leaves out the owner's housing, and rises 1
  to 3 points a year less; the Central Bank's target is of the national one.
* Debt (``fetch_debt``), by the year, at its last day: general government's debt
  securities and loans from 1998 (Statistics Iceland's ``THJ05181``), and before
  it the IMF's gross debt from 1982 (``IS_OLDER_DEBT_KEY``), its World Economic
  Outlook's, equal to Statistics Iceland's from 1998 to 2025. ⚠ That database
  ends in forecasts, so nothing after 1997 of it is baked. ⚠ From 265 billion at
  the end of 1998 to 498 a year later: the state's Housing Financing Fund, begun
  1999-01-01, counts as government from then on, so a break in what is counted,
  not a borrowing. There are no quarters of it.
* Interest (``fetch_interest``): Eurostat's quarters from 2002, four summed, and
  before them its years 1998 to 2001, which its quarters add up to since.
* The two levels (``fetch_components``), central and local: Statistics Iceland's
  debt (``THJ05281``, ``THJ05381``) from 1998, Eurostat's interest as general
  government's.
* GDP (``fetch_gdp``): Eurostat's quarters from 1995, four summed; before them the
  IMF's years from 1980 (``IS_OLDER_GDP_KEY``), equal to them from 1995.
* The balance of payments (``payments_quarters``): Eurostat's quarters in krónur
  from 1995-Q1; it has no months.
* Population (``fetch_population``): the World Bank's midyear estimates on FRED
  (``IS_POPULATION_SERIES``), yearly from 1960, each year dated by its middle.
* The króna (``fx``): the OECD's mean of each month on FRED
  (``CCUSMA02ISM618N``), from 1957-01; the Federal Reserve gives no daily rate.

Statistics Iceland's three tables change once a year and its service answers 429
to requests close together, so the bake alone asks it (``statice_download``;
``http.statice_post``, 8 s apart), and every drawing reads the bake, or the daily
job's newer copy on GitHub (``baked.newest_bake``). No mortgage rate: the IMF's
"lending rate" is the banks' average of all their loans.
"""
from __future__ import annotations

from collections.abc import Callable

import pandas as pd

from .baked import newest_bake, read_series
from .bis_data import BIS_PRICES_FLOW, bis_code, bis_policy_series, bis_prices_series
from .config import DATE_COLUMN, GDP_COLUMN, IS_DEBT_COLUMN, IS_INTEREST_COLUMN, STATICE_NAMED, STATICE_TABLE_URL, PlotConfig, component_column
from .de_data import EUROSTAT_BAKED_SOURCE, GENERAL_GOVERNMENT, ICELAND_GEO, MONTHS_BROKEN_ATTR, YIELD_HISTORY_ATTR, eurostat_code, eurostat_names, eurostat_series
from .http import PUBLISHED_BAKE_OF, downloads_of, statice_post, warn_once
from .imf_data import IMF_BAKED_SOURCE, IMF_INTEREST_RATES_FLOW, IMF_OUTLOOK_FLOW, imf_frame
from .joins import ttm_sum
from .us_data import FRED_BAKED_SOURCE, fred_midyear_population, fred_rates

# The yields: the index-linked 10-year (the IMF's), and the OECD's "2 to 9-Year" on FRED, stopped, drawn as the 5-year.
IS_REAL_YIELD_KEY = "ISL.S13BOND_RT_PT_A_PT.M"
IS_MEDIUM_YIELD_SERIES = "IRLTMT01ISM156N"
MEDIUM_YIELD_STOPPED = pd.Timestamp("2022-08-01")
# The OECD's copy of the index-linked yield on FRED, read from its bake for the months the IMF misprints, 3.0 points too high
# (found 2026-12-26); and the month whose figure, 0.02643, is no percentage, which no other source gives.
IS_REAL_YIELD_OECD_SERIES = "IRLTLT01ISM156N"
REAL_YIELD_FROM_OECD = pd.DatetimeIndex(["1992-05-01", *pd.date_range("1995-05-01", "1995-10-01", freq="MS")])
REAL_YIELD_BLANKS = pd.DatetimeIndex(["2025-10-01"])
IS_YIELD_EARLIEST = {"5-Year": pd.Timestamp("1993-11-01"), "10-Year Real": pd.Timestamp("1992-01-01")}
_YIELD_SOURCES = {"5-Year": "OECD, 2 to 9 years, monthly to 2022-08", "10-Year Real": "IMF, index-linked, monthly"}
IS_OVERNIGHT_SERIES = "IRSTCI01ISM156N"
IS_POPULATION_SERIES = "POPTOTISA647NWDB"
IS_FRED_SERIES = (IS_MEDIUM_YIELD_SERIES, IS_REAL_YIELD_OECD_SERIES, IS_OVERNIGHT_SERIES, IS_POPULATION_SERIES)
# The BIS's keys: the policy rate's of ``WS_CBPOL``, the consumer prices' of ``WS_LONG_CPI`` (an index).
IS_POLICY_KEY = "D.IS"
IS_CPI_KEY = "M.IS.628"
IS_CPI_CODE = bis_code(IS_CPI_KEY, BIS_PRICES_FLOW)
# The IMF's World Economic Outlook, by the year, and the last year read of each.
IS_OLDER_DEBT_KEY = "ISL.GGXWDG.A"
OLDER_DEBT_TO = pd.Timestamp("1997-12-31")
IS_OLDER_GDP_KEY = "ISL.NGDP.A"
OLDER_GDP_TO = pd.Timestamp("1994-12-31")
# Every series of the IMF's read, by dataflow, the keys one request asks (for the bake).
IS_IMF_READ: dict[str, tuple[str, ...]] = {
    IMF_INTEREST_RATES_FLOW: (IS_REAL_YIELD_KEY,),
    IMF_OUTLOOK_FLOW: (IS_OLDER_DEBT_KEY, IS_OLDER_GDP_KEY),
}
# Eurostat's sectors by level; and the last of its years of interest drawn, its quarters being summed from then on.
IS_LEVEL_SECTORS = {"f": "S1311", "m": "S1313"}
YEARLY_INTEREST_TO = pd.Timestamp("2001-12-31")

# Statistics Iceland's tables of financial assets and liabilities, by sector: each one's folder and name, and the rows added
# up to a debt, by how each begins: securities and all loans, not the insurance reserves and accounts payable (the IMF's
# gross debt is the same sum). A local government issues no securities, so its table has no such row.
STATICE_BAKED_SOURCE = "statice"
STATICE_TABLES = {"THJ05181": "fjarmal_opinber/fjarmal_opinber", "THJ05281": "fjarmal_rikissjods", "THJ05381": "fjarmal_sveitarf"}
_DEBT_ROWS = ("3313 ", "33x4 ")
_STATICE_UNIT = "Million ISK"
_MILLION = 1e6
GENERAL_DEBT = "THJ05181.DEBT"
IS_LEVEL_DEBTS = {"f": "THJ05281.DEBT", "m": "THJ05381.DEBT"}
STATICE_SERIES = {GENERAL_DEBT: "General government", IS_LEVEL_DEBTS["f"]: "Central government", IS_LEVEL_DEBTS["m"]: "Local government"}
# The year after a baked one may be out this long after it: 2025's was by 2026-12, the IMF's by September.
NEXT_AFTER = pd.DateOffset(months=14)

# The first observation of each input but the yields, for the coverage warning.
IS_SERIES_EARLIEST = {
    "Icelandic General Government Debt (the IMF's years from 1982, Statistics Iceland's from 1998)": pd.Timestamp("1982-12-31"),
    "TTM Nominal GDP (the IMF's years from 1980, Eurostat's quarters from 1995)": pd.Timestamp("1980-12-31"),
    "TTM Icelandic Interest Payable (Eurostat's years from 1998, its quarters from 2002)": pd.Timestamp("1998-12-31"),
}
IS_PAYMENTS_EARLIEST = pd.Timestamp("1995-01-01")


def series_earliest(config: PlotConfig) -> dict[str, pd.Timestamp]:
    """Return the first observation of Iceland's inputs, by name, for the coverage warning: the chosen yields it has, then the rest."""
    earliest = {f"{column} Yield ({_YIELD_SOURCES[column]})": IS_YIELD_EARLIEST[column] for column in config.fetched_yield_columns if column in IS_YIELD_EARLIEST}
    return {**earliest, **IS_SERIES_EARLIEST}


# ---------------------------------------------------------------------------
# Statistics Iceland, for the bake alone
# ---------------------------------------------------------------------------


def parse_statice(answer: dict, table: str) -> pd.Series:
    """Return the debt of one of ``STATICE_TABLES`` from its JSON-stat 2 answer: its securities and loans added up, in krónur, each year dated by its last day.

    The answer must be in millions of krónur, its rows named as ``_DEBT_ROWS``
    says, with loans among them, and each year four figures. A year without a
    figure for each row is left out.
    """
    (unit, rows, years), sizes = answer["id"], answer["size"]
    labels = {name: answer["dimension"][name]["category"] for name in (unit, rows, years)}

    def named(name: str) -> list[str]:
        """The labels of dimension ``name``, in the order its figures stand."""
        index = labels[name]["index"]
        codes = sorted(index, key=index.get) if isinstance(index, dict) else index
        return [labels[name]["label"][code].strip() for code in codes]

    if named(unit) != [_STATICE_UNIT]:
        raise ValueError(f"expected Statistics Iceland's {table} in {_STATICE_UNIT}, found {named(unit)}")
    places = [place for place, label in enumerate(named(rows)) if label.startswith(_DEBT_ROWS)]
    if not any(named(rows)[place].startswith(_DEBT_ROWS[1]) for place in places):
        raise ValueError(f"no row of loans in Statistics Iceland's {table}: {named(rows)}")
    if any(not year.isdigit() or len(year) != 4 for year in named(years)):
        raise ValueError(f"expected years in Statistics Iceland's {table}, found {named(years)[:3]}")
    width = sizes[2]
    figures = pd.DataFrame({place: answer["value"][place * width : (place + 1) * width] for place in places}, dtype=float)
    figures.index = pd.DatetimeIndex([pd.Timestamp(int(year), 12, 31) for year in named(years)], name=DATE_COLUMN)
    return (figures.sum(axis=1, min_count=len(places)) * _MILLION).dropna().sort_index()


def statice_download(code: str) -> pd.Series:
    """Ask Statistics Iceland for one debt of ``STATICE_SERIES``, whole (``parse_statice``): one small table by POST."""
    table = code.split(".")[0]
    every = {"filter": "all", "values": ["*"]}
    query = [{"code": "Eining", "selection": {"filter": "item", "values": ["0"]}}, {"code": "Skipting", "selection": every}, {"code": "Ár", "selection": every}]
    answer = statice_post(STATICE_TABLE_URL.format(folder=STATICE_TABLES[table], table=table), {"query": query, "response": {"format": "json-stat2"}})
    return parse_statice(answer.json(), table).rename(code)


def _statice_debt(code: str) -> pd.Series:
    """One of Statistics Iceland's debts as baked, or as the daily job has baked it since (``baked.newest_bake``): never asked of it; raises where nothing is baked."""
    values = newest_bake(STATICE_BAKED_SOURCE, code, f"Statistics Iceland {code}", PUBLISHED_BAKE_OF.format(what="Statistics Iceland's figures"), newer_after=NEXT_AFTER)
    if values is None or values.dropna().empty:
        raise ValueError("not in the program's history, and Statistics Iceland is not asked")
    warn_once(f"  Note: Iceland's debt from 1998 is worked out from {STATICE_NAMED}'s figures: debt securities and loans, added up.")
    return values.dropna()


# ---------------------------------------------------------------------------
# The yields and the rates
# ---------------------------------------------------------------------------


def _real_yield() -> pd.Series:
    """The IMF's index-linked bond yield, in percent, each month dated by its first day: its misprints from the OECD's copy (``REAL_YIELD_FROM_OECD``), or left out (``REAL_YIELD_BLANKS``, and those months too without the copy)."""
    months = imf_frame(IMF_INTEREST_RATES_FLOW, [IS_REAL_YIELD_KEY])[IS_REAL_YIELD_KEY].dropna()
    months = months.set_axis(pd.DatetimeIndex(pd.DatetimeIndex(months.index).to_period("M").start_time, name=DATE_COLUMN))
    months = months.drop(REAL_YIELD_FROM_OECD.union(REAL_YIELD_BLANKS), errors="ignore")
    try:
        copy = _held(FRED_BAKED_SOURCE, IS_REAL_YIELD_OECD_SERIES)
    except ValueError:
        return months
    return pd.concat([months, copy.loc[copy.index.isin(REAL_YIELD_FROM_OECD)]]).sort_index()


def _held(source: str, code: str, last: pd.Timestamp | None = None) -> pd.Series:
    """A series no drawing asks for, ended or drawn to ``last`` alone, from its bake; raises if it is not baked."""
    values = read_series(source, code)
    if values is None or values.dropna().empty:
        raise ValueError("not in the program's history")
    return values.dropna().loc[:last]


@downloads_of("Icelandic yields")
def fetch_yields(config: PlotConfig) -> pd.DataFrame:
    """Return Iceland's chosen yields, date-indexed and trimmed to the window: the index-linked 10-year (the IMF's) and the stopped 5-year (the OECD's, on FRED), each month dated by its first day.

    ``attrs[YIELD_HISTORY_ATTR]`` gives each one's last month, so that all of
    it is drawn as steps, and ``attrs[MONTHS_BROKEN_ATTR]`` has a month
    missing break them. A term with nothing to be had is left out, with a
    warning.
    """
    absent = [column for column in config.yield_columns if column not in IS_YIELD_EARLIEST]
    if absent and len(absent) < len(config.yield_columns):  # none left: plotting._warn_no_yields
        print(f"  Note: no Icelandic {', '.join(absent)} yield; Iceland's chart is drawn without it.")
    readers: dict[str, Callable[[], pd.Series]] = {
        "5-Year": lambda: _held(FRED_BAKED_SOURCE, IS_MEDIUM_YIELD_SERIES, MEDIUM_YIELD_STOPPED), "10-Year Real": _real_yield}
    columns: dict[str, pd.Series] = {}
    for column in config.fetched_yield_columns:
        if column not in readers:
            continue
        try:
            columns[column] = readers[column]()
        except Exception as exc:
            print(f"  Warning: Iceland's {column} yield unavailable ({exc}); not drawn.")
    if not columns:
        return pd.DataFrame()
    frame = pd.concat(columns, axis=1).sort_index().rename_axis(DATE_COLUMN).loc[config.start : config.end]
    frame.attrs[YIELD_HISTORY_ATTR] = {column: values.index[-1] for column, values in columns.items()}
    frame.attrs[MONTHS_BROKEN_ATTR] = True
    return frame


def policy_rates() -> pd.Series:
    """Return the Central Bank of Iceland's policy rate, daily from 1998-03-02, as the BIS joins its four instruments (``bis_data.bis_policy_series``)."""
    return bis_policy_series(IS_POLICY_KEY).dropna()


def overnight_rate() -> pd.Series:
    """Return the OECD's overnight interbank rate on FRED, monthly from 1998-06, each month dated by its first day."""
    return fred_rates(IS_OVERNIGHT_SERIES)


# ---------------------------------------------------------------------------
# Debt, GDP, interest, the levels, the balance of payments, the population and consumer prices
# ---------------------------------------------------------------------------


@downloads_of("Statistics Iceland's debt")
def fetch_debt(config: PlotConfig) -> pd.DataFrame | None:
    """Return general government's debt at each year's end, in krónur: Statistics Iceland's from 1998, the IMF's from 1982 before it; either alone, with a warning, if the other is not to be had, None if neither is."""
    if not config.include_debt:
        return None
    parts = []
    for words, read in (("the IMF's Icelandic debt before 1998", lambda: _held(IMF_BAKED_SOURCE, IS_OLDER_DEBT_KEY, OLDER_DEBT_TO)),
                        ("Statistics Iceland's debt", lambda: _statice_debt(GENERAL_DEBT))):
        try:
            parts.append(read())
        except Exception as exc:
            print(f"  Warning: {words} unavailable ({exc}); drawn without it.")
    return pd.concat(parts).rename(IS_DEBT_COLUMN).rename_axis(DATE_COLUMN).to_frame() if parts else None


@downloads_of("Eurostat GDP")
def fetch_gdp(config: PlotConfig) -> pd.DataFrame | None:
    """Return trailing-twelve-month nominal GDP, in krónur: four quarters' sums of Eurostat's from 1995, and the IMF's years from 1980 before them; None, with a warning, if Eurostat fails."""
    if not config.needs_gdp:
        return None
    try:
        sums = ttm_sum(eurostat_series("namq_10_gdp", geo=ICELAND_GEO))
    except Exception as exc:
        print(f"  Warning: Eurostat Icelandic GDP unavailable ({exc}); not drawn.")
        return None
    try:
        sums = pd.concat([_held(IMF_BAKED_SOURCE, IS_OLDER_GDP_KEY, OLDER_GDP_TO), sums])
    except Exception as exc:
        print(f"  Warning: the IMF's Icelandic GDP before 1995 unavailable ({exc}); drawn without it.")
    return sums.rename(GDP_COLUMN).rename_axis(DATE_COLUMN).to_frame()


def _interest(sector: str) -> pd.Series:
    """The interest payable of one of Eurostat's sectors, in krónur: its quarters, four summed, from 2002-Q4, and its years 1998 to 2001 before them, from their bake alone (long past revision)."""
    sums = ttm_sum(eurostat_series("gov_10q_ggnfa", geo=ICELAND_GEO, sector=sector))
    years = _held(EUROSTAT_BAKED_SOURCE, eurostat_code("gov_10a_main", **eurostat_names(ICELAND_GEO), sector=sector), YEARLY_INTEREST_TO)
    return pd.concat([years * _MILLION, sums])  # a baked file is in Eurostat's unit, millions


@downloads_of("Eurostat interest outlays")
def fetch_interest(config: PlotConfig) -> pd.DataFrame | None:
    """Return trailing-twelve-month general government interest payable, in krónur (``_interest``); None, with a warning, if Eurostat fails."""
    if not config.include_interest:
        return None
    try:
        return _interest(GENERAL_GOVERNMENT).rename(IS_INTEREST_COLUMN).rename_axis(DATE_COLUMN).to_frame()
    except Exception as exc:
        print(f"  Warning: Eurostat Icelandic interest unavailable ({exc}); not drawn.")
        return None


@downloads_of("Icelandic debt and interest by level of government")
def fetch_components(config: PlotConfig) -> pd.DataFrame | None:
    """Return debt, by the year, and TTM interest by level of government (--debt:LETTERS): central ("f") and local ("m"); a level whose series fails is left out, with a warning."""
    columns: list[pd.Series] = []
    for letter, sector in IS_LEVEL_SECTORS.items():
        for kind, include, read in (("debt", config.include_debt, lambda: _statice_debt(IS_LEVEL_DEBTS[letter])), ("interest", config.include_interest, lambda: _interest(sector))):
            if letter not in config.components or not include:
                continue
            try:
                columns.append(read().rename(component_column(kind, letter)))
            except Exception as exc:
                print(f"  Warning: Iceland's {kind} (level {letter}) unavailable ({exc}); not drawn.")
    return pd.concat(columns, axis=1).sort_index().rename_axis(DATE_COLUMN) if columns else None


def payments_quarters(item: str) -> tuple[pd.Series, pd.Series]:
    """Iceland's credits and debits of pair ``item``, each a quarter's flow in krónur, dated by its last day (Eurostat's ``bop_c6_q``; it has no months)."""
    asked = {"current": "CA", "trade": "GS"}[item]
    credits, debits = (eurostat_series("bop_c6_q", geo=ICELAND_GEO, bop_item=asked, stk_flow=flow) for flow in ("CRE", "DEB"))
    return credits, debits


@downloads_of("FRED population")
def fetch_population() -> pd.Series | None:
    """Return Iceland's population for -p: the World Bank's midyear estimates (FRED), each year dated by its middle; None, with a warning, if FRED fails with nothing baked."""
    try:
        return fred_midyear_population(IS_POPULATION_SERIES)
    except Exception as exc:
        print(f"  Warning: FRED {IS_POPULATION_SERIES} (Iceland's population) unavailable ({exc}); not drawn.")
        return None


@downloads_of("BIS consumer prices")
def fetch_consumer_prices() -> pd.Series:
    """Return Iceland's consumer price index, not seasonally adjusted, monthly from 1939-01, each month dated by its first day (``bis_data.bis_prices_series``)."""
    return bis_prices_series(IS_CPI_KEY)
