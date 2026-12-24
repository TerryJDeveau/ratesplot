"""South Korea (batch 14.3, decision 260): its readers, FRED's series and the IMF's, on hosts the program already asks.

Its 10-year yield is a monthly average, as Norway's is (Terry, 2026-12-23,
decision 258: "Monthly, like Norway"). The sources, surveyed 2026-12-24
(``G:\\Research\\Claude\\ratesplot_s143_korea``: ``survey.md``, every answer in
its ``data``); amounts in won:

* The 10-year yield: the OECD's long-term rate on FRED
  (``IRLTLT01KRM156N``), a monthly average dated by each month's first day,
  from 2000-10, none missing. Nothing before it: the IMF's older rate for a
  government bond is the yield on National Housing Bonds (it equals the
  OECD's "Housing Bonds" to 0.001 by year from 1999), another bond.
* The policy rate (``policy_rates``): the BIS's daily series
  (``no_data.bis_policy_series``, Norway's reader with another key), from
  1999-05-06: the Bank of Korea's target for the overnight call rate, from
  2008-03-07 its base rate, both 5 % at the join, and the BIS calls both the
  base rate, so one line. Equal to the Bank's own dates on all 4,541 days
  from 2008-08-07.
* The overnight rate (``call_rate``): the call rate's monthly average, the
  OECD's on FRED (``IRSTCI01KRM156N``), from 1991-01; +0.004 point from the
  policy rate's monthly mean on average over 331 months, 0.23 at most.
* Debt (``fetch_debt``): the BIS's total credit to general government on FRED
  (``QKRGAMXDCA``), billions of won, at each quarter's end from 1990-Q4, at
  **market value**: the BIS has no nominal one for Korea (its documentation,
  https://www.bis.org/statistics/totcredit/credgov_doc.pdf, page 6). Before
  2002-Q4 it is a straight line between year ends, each year's four changes
  equal, at 0.56 to 0.57 of the IMF's yearly debt; it climbs to 0.93 of it by
  2010, so part of the rise from 2003 to 2010 is a change in what is counted.
  Drawn as published.
* Interest (``fetch_interest``): the IMF's Government Finance Statistics,
  statement of operations, interest payable (``G24_T``), each year's sum at
  its last day: general government (``S13``) from 2007, and before it central
  government's (``S1321``, its social security funds in it) from 1972, a curve
  of its own name, not scaled (general government's was 1.034 of it in 2007).
  General government's rises 44 % from 2011 to 2012, where the debt rose about
  13 %: the source's, probably its accounts' new basis, left as published.
  The last year is 2024; no quarters are published.
* Levels of government (``fetch_components``): central (``S1321``) and local
  (``S1313MIXED``), the IMF's, yearly at each year's end: the debt, loans and
  debt securities (``GFS_BS``, ``F4_L_SP`` + ``F3_L_SP``), from 2012, the
  interest from 2007, the first year of general government's. The debt is at
  nominal value (general government's own two items are within 0.3 % of its
  nominal debt less accounts payable in 2024), so the levels do not add up to
  the total, the BIS's at market value.
* GDP (``fetch_gdp``): the IMF's quarters on FRED (``NGDPNSAXDCKRQ``), millions
  of won, not seasonally adjusted, each a quarter's own, from 1960-Q1; the
  trailing year is their sum (3,159.4 trillion won at 2026-Q3).
* The balance of payments (``payments_quarters``): the IMF's (BPM6), quarterly
  from 1976-Q1, not seasonally adjusted, in U.S. dollars: goods and services,
  primary and secondary income, credits and debits; credits less debits equal
  the current account in all 202 quarters. Into won at each quarter's mean of
  the daily rate (FRED ``DEXKOUS``, from 1981-04-13), before 1981-Q2 at the mean
  of the OECD's monthly averages (``CCUSMA02KRM618N``, from 1957-01), 0.19 %
  from the daily rate's monthly means on average.
* Consumer prices (``fetch_consumer_prices``): the IMF's index, all items,
  2020 = 100, monthly from 1951-08, not seasonally adjusted, read as Japan's.
* Population (``fetch_population``): the World Bank's midyear estimates on FRED
  (``POPTOTKRA647NWDB``), yearly from 1960, each year dated by its middle, as
  Japan's.

No mortgage rate: the Bank of Korea's is in its own statistics service alone,
which the program does not ask, and the IMF's lending rate is of loans of all
kinds. No quote during the day extends the yield, as none extends the other
nations' monthly averages (Norway's, Finland's, Ireland's).

Every series is baked (``ratesplot/data/imf``, ``bis``, and FRED's with FRED's),
so a drawing asks for its recent part alone. The IMF is asked for the series a
chart draws, by their keys, never for a whole dataflow, which its terms leave
to its permission; it lists years without a value, which are left out.
"""
from __future__ import annotations

from xml.etree import ElementTree

import pandas as pd

from .baked import frame_with_recent_part, read_series, with_recent_part
from .config import (
    COMPONENT_LETTERS,
    DATE_COLUMN,
    GDP_COLUMN,
    IMF_SDMX_URL,
    KR_CENTRAL_INTEREST_COLUMN,
    KR_DEBT_COLUMN,
    KR_INTEREST_COLUMN,
    POPULATION_COLUMN,
    RECENT_PART_REVISED,
    PlotConfig,
    component_column,
)
from .de_data import YIELD_HISTORY_ATTR
from .fx import FX_KRW_PER_USD
from .http import downloads_of, jp_get
from .jp_data import IMF_BAKED_SOURCE, IMF_CPI_FLOW, parse_imf_monthly
from .no_data import bis_policy_series
from .us_data import FRED_BAKED_SOURCE, fred_quarter_ends, fred_series

# FRED: the 10-year yield and the call rate (percent, monthly averages), general government's debt at market value
# (the BIS's, billions of won), GDP (millions of won, a quarter's own), the population (persons, yearly) and the won
# before the daily rate begins (won per U.S. dollar, monthly averages).
KR_YIELD_SERIES = {"10-Year": "IRLTLT01KRM156N"}
KR_YIELD_EARLIEST = {"10-Year": pd.Timestamp("2000-10-01")}
KR_CALL_RATE_SERIES = "IRSTCI01KRM156N"
KR_DEBT_SERIES = "QKRGAMXDCA"
KR_GDP_SERIES = "NGDPNSAXDCKRQ"
KR_POPULATION_SERIES = "POPTOTKRA647NWDB"
KR_OLDER_WON_SERIES = "CCUSMA02KRM618N"
KR_FRED_SERIES = (*KR_YIELD_SERIES.values(), KR_CALL_RATE_SERIES, KR_DEBT_SERIES, KR_GDP_SERIES, KR_POPULATION_SERIES, KR_OLDER_WON_SERIES)
_BILLION = 1e9
_MILLION = 1e6
# The first quarter the daily rate reaches into (from 1981-04-13): its mean from there, the monthly averages' before.
_DAILY_WON_FROM = pd.Timestamp("1981-06-30")
# A year's midyear population is dated by its middle (FRED dates it by its first day).
_MIDYEAR = pd.DateOffset(months=6)

# The BIS's daily policy rate of Korea (``no_data``), its key of ``WS_CBPOL``.
KR_POLICY_KEY = "D.KR"

# The IMF's dataflows, each with the dimensions its keys are made of, in their order; and the keys read.
IMF_BOP_FLOW = "IMF.STA,BOP"
IMF_OPERATIONS_FLOW = "IMF.STA,GFS_SOO"
IMF_BALANCE_SHEET_FLOW = "IMF.STA,GFS_BS"
_GFS_DIMENSIONS = ("COUNTRY", "SECTOR", "GFS_GRP", "INDICATOR", "TYPE_OF_TRANSFORMATION", "FREQUENCY")
_IMF_DIMENSIONS = {
    IMF_BOP_FLOW: ("COUNTRY", "BOP_ACCOUNTING_ENTRY", "INDICATOR", "UNIT", "FREQUENCY"),
    IMF_OPERATIONS_FLOW: _GFS_DIMENSIONS,
    IMF_BALANCE_SHEET_FLOW: _GFS_DIMENSIONS,
}
KR_CPI_KEY = "KOR.CPI._T.IX.M"
_INTEREST_KEY = "KOR.{sector}.G2M.G24_T.XDC.A"
_DEBT_KEY = "KOR.{sector}.BS.{item}.XDC.A"
_PAYMENTS_KEY = "KOR.{side}.{item}.USD.Q"
GENERAL_GOVERNMENT_SECTOR = "S13"
# The chart's levels (--debt:LETTERS): central government, its social security funds in it, and local government.
KR_LEVEL_SECTORS = {"f": "S1321", "m": "S1313MIXED"}
CENTRAL_GOVERNMENT_SECTOR = KR_LEVEL_SECTORS["f"]
# A level's debt: debt securities and loans, stocks at the year's end.
DEBT_ITEMS = ("F3_L_SP", "F4_L_SP")
# The balance of payments: each pair's items, whose credits and debits are added up; and the two sides' codes.
KR_PAYMENTS_ITEMS = {"current": ("GS", "IN1", "IN2"), "trade": ("GS",)}
KR_PAYMENTS_SIDES = ("CD_T", "DB_T")
KR_PAYMENTS_EARLIEST = pd.Timestamp("1976-01-01")
# General government's interest begins with 2007, central government's drawn before it.
KR_INTEREST_FROM = pd.Timestamp("2007-12-31")

# The first observation of each input but the yield, for the coverage warning.
KR_SERIES_EARLIEST = {
    "Debt at market value (BIS, quarterly)": pd.Timestamp("1990-12-31"),
    "TTM Nominal GDP (FRED NGDPNSAXDCKRQ)": pd.Timestamp("1960-12-31"),
    "Interest (IMF, yearly; central government's to 2006)": pd.Timestamp("1972-12-31"),
}


def series_earliest(config: PlotConfig) -> dict[str, pd.Timestamp]:
    """Return the first observation of South Korea's inputs, by name, for the coverage warning: the chosen yields it has, then the rest."""
    earliest = {
        f"{column} Yield (OECD, monthly average)": KR_YIELD_EARLIEST[column]
        for column in config.fetched_yield_columns if column in KR_YIELD_SERIES
    }
    return {**earliest, **KR_SERIES_EARLIEST}


# ---------------------------------------------------------------------------
# FRED's: the yield, the call rate, debt, GDP and the population
# ---------------------------------------------------------------------------


def _fred_rates(series_id: str) -> pd.Series:
    """One FRED series of market rates (not revised), as FRED dates it: a month by its first day, a day by itself."""
    frame = fred_series(series_id, revised=False)
    values = pd.to_numeric(frame.set_index(DATE_COLUMN)[series_id], errors="coerce").dropna()
    return values.set_axis(pd.DatetimeIndex(values.index, name=DATE_COLUMN))


@downloads_of("South Korean yields")
def fetch_yields(config: PlotConfig) -> pd.DataFrame:
    """Return South Korea's 10-year yield, where chosen, date-indexed and trimmed to the window: the OECD's monthly averages (FRED).

    ``attrs[YIELD_HISTORY_ATTR]`` gives its last month, so that all of it is
    drawn as steps, as Norway's is (``plotting.add_stepped_yield_lines``). If
    FRED fails with nothing baked, no yield, with a warning.
    """
    chosen = [column for column in config.fetched_yield_columns if column in KR_YIELD_SERIES]
    absent = [column for column in config.yield_columns if column not in KR_YIELD_SERIES]
    if absent and len(absent) < len(config.yield_columns):  # none left: plotting._warn_no_yields
        print(f"  Note: no South Korean {', '.join(absent)} yield; the South Korean chart is drawn without it.")
    columns: dict[str, pd.Series] = {}
    for column in chosen:
        series_id = KR_YIELD_SERIES[column]
        try:
            columns[column] = _fred_rates(series_id)
        except Exception as exc:
            print(f"  Warning: FRED {series_id} (South Korean {column} yield) unavailable ({exc}); not drawn.")
    if not columns:
        return pd.DataFrame()
    frame = pd.concat(columns, axis=1).sort_index().rename_axis(DATE_COLUMN).loc[config.start : config.end]
    frame.attrs[YIELD_HISTORY_ATTR] = {column: values.index[-1] for column, values in columns.items()}
    return frame


def policy_rates() -> pd.Series:
    """Return the Bank of Korea's policy rate, daily from 1999-05-06: the BIS's (``no_data.bis_policy_series``), one series throughout."""
    return bis_policy_series(KR_POLICY_KEY).dropna()


def call_rate() -> pd.Series:
    """Return the call rate, what banks pay each other overnight: the OECD's monthly averages (FRED), from 1991-01, each month dated by its first day."""
    return _fred_rates(KR_CALL_RATE_SERIES)


@downloads_of("FRED debt")
def fetch_debt(config: PlotConfig) -> pd.DataFrame | None:
    """Return general government's debt at market value, in won, dated by the quarter's end, from 1990-Q4: the BIS's, on FRED; None, with a warning, if FRED fails with nothing baked."""
    if not config.include_debt:
        return None
    try:
        values = fred_quarter_ends(KR_DEBT_SERIES, _BILLION)
    except Exception as exc:
        print(f"  Warning: FRED {KR_DEBT_SERIES} (South Korean debt) unavailable ({exc}); not drawn.")
        return None
    return values.rename(KR_DEBT_COLUMN).to_frame()


@downloads_of("FRED GDP")
def fetch_gdp(config: PlotConfig) -> pd.DataFrame | None:
    """Return trailing-twelve-month nominal GDP: four quarters' sums (FRED NGDPNSAXDCKRQ, millions of won a quarter), dated by the last quarter's end; None, with a warning, if FRED fails with nothing baked."""
    if not config.needs_gdp:
        return None
    try:
        quarters = fred_quarter_ends(KR_GDP_SERIES, _MILLION)
    except Exception as exc:
        print(f"  Warning: FRED {KR_GDP_SERIES} (South Korean GDP) unavailable ({exc}); not drawn.")
        return None
    return quarters.rolling(4, min_periods=4).sum().dropna().rename(GDP_COLUMN).to_frame()


@downloads_of("FRED population")
def fetch_population() -> pd.Series | None:
    """Return South Korea's population for -p: the World Bank's midyear estimates (FRED), each year dated by its middle, as Japan's; None, with a warning, if FRED fails with nothing baked."""
    try:
        frame = fred_series(KR_POPULATION_SERIES, revised=True)
    except Exception as exc:
        print(f"  Warning: FRED {KR_POPULATION_SERIES} (South Korean population) unavailable ({exc}); not drawn.")
        return None
    values = pd.to_numeric(frame.set_index(DATE_COLUMN)[KR_POPULATION_SERIES], errors="coerce").dropna()
    middles = pd.DatetimeIndex(values.index) + _MIDYEAR
    return values.set_axis(pd.DatetimeIndex(middles, name=DATE_COLUMN)).rename(POPULATION_COLUMN)


# ---------------------------------------------------------------------------
# The IMF's: interest, the levels, the balance of payments and consumer prices
# ---------------------------------------------------------------------------


def _imf_period_end(text: str) -> pd.Timestamp:
    """The last day of a period of the IMF's: a year ("2024") or a quarter ("2026-Q2")."""
    period = pd.Period(text.replace("-Q", "Q"), freq="Q") if "Q" in text else pd.Period(text, freq="Y")
    return period.end_time.normalize()


def parse_imf_series(content: bytes, flow: str) -> dict[str, pd.Series]:
    """Return the yearly or quarterly series of an IMF SDMX answer of ``flow``, by key, each figure in units dated by its period's last day.

    Each ``Series`` element names its dimensions in its attributes, from which
    its key is put together (``_IMF_DIMENSIONS``). A period listed without a
    value (central government's interest from 1971) is left out. An answer
    with no figure raises.
    """
    found: dict[str, pd.Series] = {}
    for element in ElementTree.fromstring(content).iter():
        if element.tag.rsplit("}", 1)[-1] != "Series":
            continue
        key = ".".join(element.get(dimension, "") for dimension in _IMF_DIMENSIONS[flow])
        figures = {_imf_period_end(obs.get("TIME_PERIOD", "")): obs.get("OBS_VALUE") for obs in element.iter("Obs")}
        values = pd.to_numeric(pd.Series(figures, dtype=object), errors="coerce").dropna().astype(float)
        if len(values):
            found[key] = values.set_axis(pd.DatetimeIndex(values.index, name=DATE_COLUMN)).sort_index().rename(key)
    if not found:
        raise ValueError(f"the IMF gave no figures of {flow}")
    return found


def _joined_key(keys: list[str]) -> str:
    """The keys of one dataflow as one, each dimension's codes joined by "+" ("KOR.CD_T+DB_T.GS.USD.Q"): they must be every combination of them."""
    parts = [list(dict.fromkeys(codes)) for codes in zip(*(key.split(".") for key in keys))]
    combinations = 1
    for codes in parts:
        combinations *= len(codes)
    assert combinations == len(set(keys)), keys
    return ".".join("+".join(codes) for codes in parts)


def imf_download(flow: str, keys: list[str], start: pd.Timestamp | None = None) -> pd.DataFrame:
    """Ask the IMF for ``keys`` of ``flow`` in one request, from ``start``'s year (or whole): a column a key, each figure dated by its period's last day; every key answered, or a ValueError."""
    params = {"startPeriod": f"{start:%Y}"} if start is not None else None
    answered = parse_imf_series(jp_get(IMF_SDMX_URL.format(flow=flow, key=_joined_key(keys)), params).content, flow)
    missing = [key for key in keys if key not in answered]
    if missing:
        raise ValueError(f"the IMF gave no figures of {', '.join(missing)}")
    return pd.concat([answered[key] for key in keys], axis=1).sort_index()


def imf_frame(flow: str, keys: list[str]) -> pd.DataFrame:
    """Return ``keys`` of one IMF dataflow: their bakes (``ratesplot/data/imf``), then their last 24 months, asked together (one request)."""
    return frame_with_recent_part(IMF_BAKED_SOURCE, keys, f"IMF {_joined_key(keys)}", lambda start: imf_download(flow, keys, start), RECENT_PART_REVISED)


def _central_interest_before_2007() -> pd.Series:
    """Central government's interest from its bake alone (asked whole if not baked), to general government's first year: figures long past revision."""
    key = _INTEREST_KEY.format(sector=CENTRAL_GOVERNMENT_SECTOR)
    values = read_series(IMF_BAKED_SOURCE, key)
    if values is None or values.empty:
        values = imf_download(IMF_OPERATIONS_FLOW, [key])[key]
    return values.dropna().loc[:KR_INTEREST_FROM]


@downloads_of("IMF interest paid")
def fetch_interest(config: PlotConfig) -> pd.DataFrame | None:
    """Return each year's interest payable, in won, at its last day: general government's from 2007, and central government's before it, a column of its own; one whose source fails is left out, with a warning.

    Central government's runs to 2007 too, the year general government's
    begins, so that its line reaches it; from there on ``plotting.prepare_kr``
    blanks it, as the UK's national debt gives way to its gross debt.
    """
    if not config.include_interest:
        return None
    parts: list[pd.Series] = []
    general = _INTEREST_KEY.format(sector=GENERAL_GOVERNMENT_SECTOR)
    for column, name, read in (
        (KR_INTEREST_COLUMN, "general government", lambda: imf_frame(IMF_OPERATIONS_FLOW, [general])[general].dropna()),
        (KR_CENTRAL_INTEREST_COLUMN, "central government before 2007", _central_interest_before_2007),
    ):
        try:
            parts.append(read().rename(column))
        except Exception as exc:
            print(f"  Warning: IMF interest paid (South Korea's {name}) unavailable ({exc}); not drawn.")
    return pd.concat(parts, axis=1).sort_index() if parts else None


def _level_debt(sector: str) -> pd.Series:
    """One level's debt at each year's end, in won: its debt securities and loans added up; a year lacking either is left out."""
    frame = imf_frame(IMF_BALANCE_SHEET_FLOW, [_DEBT_KEY.format(sector=sector, item=item) for item in DEBT_ITEMS])
    return frame.sum(axis=1, min_count=len(DEBT_ITEMS)).dropna()


def _level_interest(sector: str) -> pd.Series:
    """One level's interest payable, each year's sum at its last day, in won, from 2007, where general government's begins."""
    key = _INTEREST_KEY.format(sector=sector)
    return imf_frame(IMF_OPERATIONS_FLOW, [key])[key].dropna().loc[KR_INTEREST_FROM:]


@downloads_of("IMF debt and interest by level of government")
def fetch_components(config: PlotConfig) -> pd.DataFrame | None:
    """Return debt and interest by level of government (--debt:LETTERS), yearly: central and local government's; the debt at nominal value (a note: the total is at market value). A level whose series fails is left out, with a warning."""
    if config.include_debt:
        print("  Note: South Korea's debt by level of government is at nominal value, its total at market value, so the levels don't add up to it.")
    columns: list[pd.Series] = []
    for letter in COMPONENT_LETTERS:
        if letter not in config.components or letter not in KR_LEVEL_SECTORS:
            continue
        for kind, include, fetch in (("debt", config.include_debt, _level_debt), ("interest", config.include_interest, _level_interest)):
            if not include:
                continue
            try:
                values = fetch(KR_LEVEL_SECTORS[letter])
            except Exception as exc:
                print(f"  Warning: IMF government finance statistics (South Korea's {kind}, level {letter}) unavailable ({exc}); not drawn.")
                continue
            columns.append(values.rename(component_column(kind, letter)))
    return pd.concat(columns, axis=1).sort_index() if columns else None


def won_per_dollar() -> pd.Series:
    """Return the won per U.S. dollar of each quarter, its mean, dated by its last day: the daily rate's from 1981-Q2, the monthly averages' before it.

    The monthly averages are read from their bake alone (asked whole if not
    baked), being drawn on no later than 1981-Q1.
    """
    daily = _fred_rates(FX_KRW_PER_USD).resample("QE").mean().dropna()
    months = read_series(FRED_BAKED_SOURCE, KR_OLDER_WON_SERIES)
    older = (_fred_rates(KR_OLDER_WON_SERIES) if months is None or months.empty else months.dropna()).resample("QE").mean().dropna()
    return pd.concat([older.loc[older.index < _DAILY_WON_FROM], daily.loc[daily.index >= _DAILY_WON_FROM]]).rename_axis(DATE_COLUMN)


def payments_quarters(item: str) -> tuple[pd.Series, pd.Series]:
    """South Korea's credits and debits of pair ``item``, each a quarter's flow in won at the quarter's mean rate, dated by its last day (the IMF's items added up); a quarter lacking any item, or a rate, is left out."""
    items = KR_PAYMENTS_ITEMS[item]
    frame = imf_frame(IMF_BOP_FLOW, [_PAYMENTS_KEY.format(side=side, item=each) for side in KR_PAYMENTS_SIDES for each in items])
    won = won_per_dollar()
    sides = []
    for side in KR_PAYMENTS_SIDES:
        dollars = frame[[_PAYMENTS_KEY.format(side=side, item=each) for each in items]].sum(axis=1, min_count=len(items)).dropna()
        sides.append((dollars * won.reindex(dollars.index)).dropna())
    return sides[0], sides[1]


def imf_cpi_download(start: pd.Timestamp | None = None) -> pd.Series:
    """Ask the IMF for South Korea's consumer price index from ``start``'s year (or whole), read as Japan's (``jp_data.parse_imf_monthly``)."""
    params = {"startPeriod": f"{start:%Y}"} if start is not None else None
    return parse_imf_monthly(jp_get(IMF_SDMX_URL.format(flow=IMF_CPI_FLOW, key=KR_CPI_KEY), params).content, KR_CPI_KEY)


@downloads_of("IMF consumer prices")
def fetch_consumer_prices() -> pd.Series:
    """Return South Korea's consumer price index (2020 = 100), monthly from 1951-08, not seasonally adjusted: the IMF's bake and recent part (revised: 24 months)."""
    return with_recent_part(IMF_BAKED_SOURCE, KR_CPI_KEY, f"IMF {KR_CPI_KEY}", imf_cpi_download, RECENT_PART_REVISED)


# Every series of the IMF's read but consumer prices, by dataflow, the keys one request asks (for the bake).
KR_IMF_READ: dict[str, tuple[str, ...]] = {
    IMF_OPERATIONS_FLOW: tuple(_INTEREST_KEY.format(sector=sector) for sector in (GENERAL_GOVERNMENT_SECTOR, *KR_LEVEL_SECTORS.values())),
    IMF_BALANCE_SHEET_FLOW: tuple(_DEBT_KEY.format(sector=sector, item=item) for sector in KR_LEVEL_SECTORS.values() for item in DEBT_ITEMS),
    IMF_BOP_FLOW: tuple(_PAYMENTS_KEY.format(side=side, item=item) for side in KR_PAYMENTS_SIDES for item in KR_PAYMENTS_ITEMS["current"]),
}
