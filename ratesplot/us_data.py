"""Federal Reserve (FRED) data pipelines for the U.S. chart.

All U.S. inputs come from FRED CSV downloads. Yields are daily; the macro
series are quarterly and are forward-filled onto the daily yield dates by
``plotting`` after fetching. FRED dates a quarterly figure by the quarter's
first day; here each is dated by the quarter's last day, the day it
describes (``frames.at_quarter_end``). State and local apart are yearly (BEA
interest, and Census debt baked into ``us_archive_data``); they split the
quarterly state-and-local figures (``_split_state_and_local_interest``,
``_split_state_and_local_debt``).

Every FRED series the program reads is baked (batch 19.2, ``fred_series``):
its history is in ``ratesplot/data/fred/``, and a drawing asks FRED only for
the recent part; ``rates`` and ``cdn_data`` read theirs through it too.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

import numpy as np
import pandas as pd

from .baked import recent_start, with_recent_part
from .config import (
    REVENUE_COLUMNS,
    BILLION,
    COMPONENT_LETTERS,
    DATE_COLUMN,
    GDP_COLUMN,
    MILLION,
    LISTED_COLUMN,
    PAYMENTS_COLUMNS,
    POPULATION_COLUMN,
    RECENT_PART_REVISED,
    RECENT_PART_UNREVISED,
    THOUSAND,
    US_DEBT_COLUMN,
    US_INTEREST_COLUMN,
    US_MARKET_DEBT_COLUMN,
    SERIES_KINDS,
    YIELD_TERMS,
    PlotConfig,
    SeriesKind,
    component_column,
    macro_column_kind,
    nation_by_key,
)
from .frames import at_middle_of_month, at_quarter_end
from .http import download_cache_on, downloads_of, fetch_fred_csv, fetch_fred_together, fred_asked_live, fred_key, published_bake_key
from .joins import REPEATS_ATTR, repeats
from .joins import carried as carried_onto_rows
from .latest import extend_us_federal_debt, observed_through, project_to_now
from .us_archive_data import EMBEDDED_US_DEBT_BY_LEVEL

# Chart column -> FRED constant-maturity Treasury yield series, and its first
# observation (FRED, measured 2026-10-06; the 3-year, batch 13.6, 2026-11-03),
# in the order of config.YIELD_TERMS. The five default terms always; the
# others when --yields:LIST names them.
US_YIELD_SERIES = {
    "1-Month": "DGS1MO",
    "3-Month": "DGS3MO",
    "6-Month": "DGS6MO",
    "1-Year": "DGS1",
    "2-Year": "DGS2",
    "3-Year": "DGS3",
    "5-Year": "DGS5",
    "7-Year": "DGS7",
    "10-Year": "DGS10",
    "20-Year": "DGS20",
    "30-Year": "DGS30",
    # The real yields (batch 13.3): the Treasury's inflation-indexed securities
    # at a constant maturity, daily, FRED's copy of its real yield curve;
    # measured 2026-11-04, each with a row on the same days as the DGS series.
    "5-Year Real": "DFII5",
    "7-Year Real": "DFII7",
    "10-Year Real": "DFII10",
    "20-Year Real": "DFII20",
    "30-Year Real": "DFII30",
}
US_YIELD_EARLIEST = {
    "1-Month": pd.Timestamp("2001-07-31"),
    "3-Month": pd.Timestamp("1981-09-01"),
    "6-Month": pd.Timestamp("1981-09-01"),
    "1-Year": pd.Timestamp("1962-01-02"),
    "2-Year": pd.Timestamp("1976-06-01"),
    "3-Year": pd.Timestamp("1962-01-02"),
    "5-Year": pd.Timestamp("1962-01-02"),
    "7-Year": pd.Timestamp("1969-07-01"),
    "10-Year": pd.Timestamp("1962-01-02"),
    "20-Year": pd.Timestamp("1962-01-02"),
    "30-Year": pd.Timestamp("1977-02-15"),
    "5-Year Real": pd.Timestamp("2003-01-02"),
    "7-Year Real": pd.Timestamp("2003-01-02"),
    "10-Year Real": pd.Timestamp("2003-01-02"),
    "20-Year Real": pd.Timestamp("2004-07-27"),
    "30-Year Real": pd.Timestamp("2010-02-22"),
}

# FRED's daily yields have a row for every business day, empty on holidays,
# and the outer join of the terms adds each other's dates. A fill of this many
# rows bridges a holiday or a missing print, as Canada's does (cdn_data); a
# longer gap stays a gap. Filled without a limit until 2026-10-13, the 20-year
# was drawn flat at 7.39 % from 1987 to 1993, years in which it was not
# published (found by tools/check_drawn_values.py).
_US_YIELD_FILL_ROWS = 3

# First observation of each U.S. input other than the yields, used to warn
# when ``--start`` is earlier (``us_series_earliest`` adds the chosen yields).
US_SERIES_EARLIEST = {
    # Where each source's coverage begins: the start of its first quarter, though
    # that quarter's value is dated at its end. A start inside that quarter is
    # not asking for anything before the source, so it is not warned about.
    "Federal debt (GFDEBTN)": pd.Timestamp("1966-01-01"),
    "GDP / Interest (GDP, A180RC1…)": pd.Timestamp("1947-01-01"),
}


US_DEBT_SERIES_ID = "GFDEBTN"               # federal debt, total public, $ millions
US_STATE_LOCAL_DEBT_SERIES_ID = "SLGSDODNS"  # state & local debt securities, $ millions
# The market value of gross federal debt, $ billions, monthly from 1942 (batch 54.55): the Federal Reserve Bank of Dallas's, each
# month's figure its last business day's, the part no market prices (a quarter to a half of it since 1942) valued at the marketable
# part's price (its page, read 2026-12-26: https://www.dallasfed.org/research/econdata/govdebt). Its terms let its data be
# reproduced, not for private gain, the Bank credited (https://www.dallasfed.org/fed/disclaimer; ``export._ACKNOWLEDGED``).
US_FEDERAL_MARKET_VALUE_SERIES_ID = "MVGFD027MNFRBDAL"
# Interest payments, SAAR $ billions, quarterly from 1947. The aggregate is all
# levels of government, as the Canadian one is. BEA's general-government
# interest (NIPA table 3.1) is exactly federal (3.2) plus state and local
# (3.3), which are the "f" and "n" lines of --interest:LETTERS. The
# state-and-local series is the total; Y705RC1 leaves out the interest paid
# abroad (about 1 % of it since 2008).
US_INTEREST_SERIES_ID = "A180RC1Q027SBEA"
US_FEDERAL_INTEREST_SERIES_ID = "A091RC1Q027SBEA"
US_STATE_LOCAL_INTEREST_SERIES_ID = "B111RC1Q027SBEA"
# State and local interest apart (NIPA tables 3.20 and 3.21, the "p" and "m"
# lines) are annual only, from 1959, $ billions; see _split_state_and_local_interest.
US_STATE_INTEREST_SERIES_ID = "W756RC1A027NBEA"
US_LOCAL_INTEREST_SERIES_ID = "W856RC1A027NBEA"
US_GDP_SERIES_ID = "GDP"                    # nominal GDP, SAAR $ billions
US_POPULATION_SERIES_ID = "B230RC0Q173SBEA"  # population (mid-period), thousands, quarterly from 1947
# The consumer price index for all urban consumers, all items, 1982-84 = 100,
# not seasonally adjusted, monthly from 1913-01 (batch 13.1, --inflation).
# Measured 2026-11-03: 1,365 rows to 2026-09, one without a value, 2025-10
# (the BLS collected no October prices during the federal shutdown).
US_CPI_SERIES_ID = "CPIAUCNS"
# The same index seasonally adjusted, monthly from 1947-01, on the same base
# (batch 13.4, the price index on the right axis). Measured 2026-11-03: 956
# rows to 2026-09, one without a value, 2025-10, as the unadjusted index; each
# year's mean within 0.08 % of the unadjusted index's. Revised: the BLS
# recomputes five years of seasonal factors with each January's figures.
US_CPI_SA_SERIES_ID = "CPIAUCSL"

# The message log's name for the U.S. chart's FRED series asked together before they are read (batch 54.8 (a),
# ``plotting.prepare_us``): one request, or two past 12 series, in place of one for each.
US_FRED_TOGETHER = "FRED U.S. series, asked together"

# FRED's series are baked (batch 19.2) under ``ratesplot/data/fred/``
# (``tools/bake_archives.py --only fred``): the U.S. series here and in
# ``rates``, and Canada's GDP (``cdn_data``, when Statistics Canada fails).
FRED_BAKED_SOURCE = "fred"


def fred_series(series_id: str, *, revised: bool, stopped: pd.Timestamp | None = None) -> pd.DataFrame:
    """Return one FRED series as ``http.fetch_fred_csv`` gives it (a ``DATE`` column and ``series_id``): its baked history, then its recent part.

    Batch 19.2 (``ratesplot.baked``): the history is in
    ``ratesplot/data/fred/``, and only the last two months are asked for, or
    the last 24 if FRED's source revises the series (``revised``: GDP,
    debt, interest, population, the surveys' mortgage rates; each caller
    says which); a series not yet baked is asked for whole. A series that
    has stopped (``stopped``, its last value's date, declared by the caller:
    batch 19.3) is its bake alone, with no request (``baked.with_recent_part``).
    If FRED fails, the baked history alone, to its last value, with a warning. The rows
    FRED lists without a value (its holidays) are kept, as in a whole
    download: the yields' gap-filling counts them (``_US_YIELD_FILL_ROWS``).
    Measured 2026-10-22: the bake joined to its recent part is FRED's whole
    answer, row for row. On the web page, which asks FRED nothing (batch 54.20,
    ``http.ask_fred_live``), the bake alone, the newest the daily job has made
    (``baked.newer_published``).
    """

    def fetch(since: pd.Timestamp | None) -> pd.Series:
        frame = fetch_fred_csv(series_id, since=since)
        return frame.set_index(DATE_COLUMN)[series_id]

    values = with_recent_part(
        FRED_BAKED_SOURCE, series_id, f"FRED {series_id}", fetch, RECENT_PART_REVISED if revised else RECENT_PART_UNREVISED,
        stopped=stopped, bake_only=not fred_asked_live(),
    )
    return values.rename(series_id).rename_axis(DATE_COLUMN).reset_index()


def fred_quarter_ends(series_id: str, unit: float, *, stopped: pd.Timestamp | None = None) -> pd.Series:
    """One quarterly FRED series another nation's figures are read from (revised), times ``unit``, each quarter dated by its last day (FRED dates it by its first): Japan's GDP, and Japan's and Australia's debt at face value (batch 54.37); ``stopped`` as ``fred_series`` takes it."""
    frame = fred_series(series_id, revised=True, stopped=stopped)
    values = pd.to_numeric(frame.set_index(DATE_COLUMN)[series_id], errors="coerce").dropna() * unit
    return values.set_axis(pd.DatetimeIndex(pd.DatetimeIndex(values.index) + pd.offsets.QuarterEnd(0), name=DATE_COLUMN))


def fred_rates(series_id: str, *, stopped: pd.Timestamp | None = None) -> pd.Series:
    """One FRED series of market rates or prices another nation's chart draws (not revised), as FRED dates it, a month by its first day, a day by itself: South Korea's and India's yields and rates, theirs and China's exchange rates; ``stopped`` as ``fred_series`` takes it."""
    frame = fred_series(series_id, revised=False, stopped=stopped)
    values = pd.to_numeric(frame.set_index(DATE_COLUMN)[series_id], errors="coerce").dropna()
    return values.set_axis(pd.DatetimeIndex(values.index, name=DATE_COLUMN))


# A year's midyear population is dated by its middle (FRED dates it by its first day).
_MIDYEAR = pd.DateOffset(months=6)


def fred_midyear_population(series_id: str) -> pd.Series:
    """One nation's population by the World Bank's midyear estimates on FRED (revised), each year dated by its middle: South Korea's, India's, China's, Mexico's, South Africa's, Brazil's, Switzerland's and New Zealand's."""
    frame = fred_series(series_id, revised=True)
    values = pd.to_numeric(frame.set_index(DATE_COLUMN)[series_id], errors="coerce").dropna()
    middles = pd.DatetimeIndex(values.index) + _MIDYEAR
    return values.set_axis(pd.DatetimeIndex(middles, name=DATE_COLUMN)).rename(POPULATION_COLUMN)


def fred_ahead(series: Iterable[tuple[str, bool] | tuple[str, bool, pd.Timestamp | None]]) -> None:
    """Ask FRED for the recent parts of ``series`` together (batch 54.8 (a), ``http.fetch_fred_together``), each ``(series_id, revised)`` or ``(series_id, revised, stopped)`` as ``fred_series`` takes it, before they are read in turn.

    Each from the day ``fred_series`` would ask it from (``baked.recent_start``),
    so reading it finds it kept; one with none to ask (stopped, not baked,
    or the chart ending long before it) is left to its reading. Nothing
    when the downloads are not kept.
    """
    if not download_cache_on():
        return
    fetch_fred_together(_ahead_wanted(series))


def _ahead_wanted(series: Iterable[tuple[str, bool] | tuple[str, bool, pd.Timestamp | None]]) -> list[tuple[str, pd.Timestamp]]:
    """Each of ``series`` (as ``fred_ahead`` takes them) with a recent part to ask, and the day it is asked from."""
    wanted = []
    for series_id, revised, *stopped in series:
        start = recent_start(FRED_BAKED_SOURCE, series_id, RECENT_PART_REVISED if revised else RECENT_PART_UNREVISED,
                             stopped=stopped[0] if stopped else None)
        if start is not None:
            wanted.append((series_id, start))
    return wanted


def fred_ahead_keys(series: Iterable[tuple[str, bool] | tuple[str, bool, pd.Timestamp | None]]) -> list[tuple]:
    """The cache keys of the requests ``fred_ahead(series)`` makes, for the wait line to count before they are made
    (batch 53.4, ``plotting.listed_ahead``); none when the downloads are not kept, as it then asks none together. Where
    FRED is not asked (the web page), the requests of GitHub that reading them makes in their place (9.48)."""
    if not download_cache_on():
        return []
    if not fred_asked_live():
        return [published_bake_key(FRED_BAKED_SOURCE, series_id) for series_id in dict.fromkeys(each for each, _ in _ahead_wanted(series))]
    return [fred_key(series_id, start) for series_id, start in dict.fromkeys(_ahead_wanted(series))]


def us_chart_series(config: PlotConfig, market: PlotConfig) -> list[tuple[str, bool]]:
    """The FRED series of the U.S. chart of ``config`` this module reads, as ``fred_ahead`` takes them: the yields of ``market`` (``plotting.market_config``), debt, interest and GDP (``us_macro_series``), the population for -p and --population."""
    series = [(US_YIELD_SERIES[label], False) for label in market.fetched_yield_columns if label in US_YIELD_SERIES]
    series += us_macro_series(config) if config.has_macro_series else []
    series += [(US_POPULATION_SERIES_ID, True)] if config.per_capita or config.population else []
    return series


def us_series_earliest(config: PlotConfig) -> dict[str, pd.Timestamp]:
    """Return the first observation of the U.S. inputs, by name, for the coverage warning.

    The yields are those of the chosen terms, as before --yields:LIST, even
    with the yield curves off (the warning has always listed them), and
    those the spreads are taken from.
    """
    terms = set(config.yield_terms) | ({term for pair in config.spread_pairs for term in pair} if config.spreads else set())
    columns = [column for term, column in YIELD_TERMS.items() if term in terms and column in US_YIELD_SERIES]
    yields = {f"{column} Yield ({US_YIELD_SERIES[column]})": US_YIELD_EARLIEST[column] for column in columns}
    return {**yields, **US_SERIES_EARLIEST}


@downloads_of("FRED Treasury yields")
def fetch_us_yields(config: PlotConfig) -> pd.DataFrame:
    """Return the chosen U.S. Treasury yield curves as a ``DATE``-column frame from ``config.start``.

    The columns are those drawn and those the spreads are taken from
    (``config.fetched_yield_columns``). Series are outer-joined on date and
    forward-filled over a few rows (``_US_YIELD_FILL_ROWS``) so holidays in
    one tenor do not create gaps in the others; a longer gap in a source is
    left a gap, drawn as a break in its line. A chosen term the U.S. does not
    have is named, as the other nations' are (the 3-year was one from batch
    9.3 until 13.6; none since).
    """
    chosen = [column for column in config.fetched_yield_columns if column in US_YIELD_SERIES]
    absent = [column for column in config.yield_columns if column not in US_YIELD_SERIES]
    if absent and len(absent) < len(config.yield_columns):  # none left: plotting._warn_no_yields
        print(f"  Note: no U.S. {', '.join(absent)} yield; the U.S. chart is drawn without it.")
    if not chosen:
        return pd.DataFrame()
    fred_ahead((US_YIELD_SERIES[label], False) for label in chosen)  # asked together (batch 54.8 (a))

    # Yields are market quotes, not revised: two months asked for (batch 19.2).
    frames = [
        fred_series(US_YIELD_SERIES[label], revised=False).set_index(DATE_COLUMN).rename(columns={US_YIELD_SERIES[label]: label})
        for label in chosen
    ]
    data = pd.concat(frames, axis=1).sort_index().ffill(limit=_US_YIELD_FILL_ROWS).reset_index()
    return data.loc[data[DATE_COLUMN] >= config.start]


@downloads_of("FRED population")
def fetch_us_population() -> pd.Series | None:
    """Return the U.S. population (persons, quarterly, from 1947) for -p, or None if it is neither baked nor answered by FRED.

    BEA's mid-period population, the one it divides by for per-capita GDP.
    It starts with the GDP and interest series (1947), so nothing earlier is
    needed; debt starts later (1966).
    """
    try:
        frame = fred_series(US_POPULATION_SERIES_ID, revised=True)
    except Exception as exc:
        print(f"  Warning: U.S. population ({US_POPULATION_SERIES_ID}) unavailable ({exc}).")
        return None
    dates = pd.DatetimeIndex(frame[DATE_COLUMN], name=DATE_COLUMN)
    people = pd.Series(frame[US_POPULATION_SERIES_ID].to_numpy(dtype=float) * THOUSAND, index=dates, name=POPULATION_COLUMN)
    return people.dropna()


def _fetch_fred_quarterly(series_id: str, column: str, multiplier: int) -> pd.DataFrame:
    """Fetch one quarterly FRED series (debt or GDP, revised: ``fred_series``) and return ``[DATE, column]`` in dollars, dated by each quarter's end."""
    frame = fred_series(series_id, revised=True)
    frame[column] = frame[series_id] * multiplier
    frame[DATE_COLUMN] = at_quarter_end(frame[DATE_COLUMN])
    return frame[[DATE_COLUMN, column]]


def _fetch_billions(series_id: str) -> pd.Series:
    """Fetch one FRED series in $ billions (interest, revised: ``fred_series``) and return it in dollars, indexed by date."""
    frame = fred_series(series_id, revised=True)
    dates = pd.DatetimeIndex(frame[DATE_COLUMN], name=DATE_COLUMN)
    return pd.Series(frame[series_id].to_numpy(dtype=float) * BILLION, index=dates, name=series_id)


def _ttm_interest(saar: pd.Series, column: str) -> pd.DataFrame:
    """Return quarterly SAAR interest (dollars, dated as FRED dates it) as a TTM ``[DATE, column]`` frame.

    SAAR is already annualised, so the TTM level is the 4-quarter mean. It is
    dated by the end of its last quarter.
    """
    ttm = saar.rolling(4, min_periods=4).mean().rename(column)
    return ttm.set_axis(at_quarter_end(ttm.index)).reset_index()


def _split_state_and_local_interest(state_and_local: pd.Series) -> tuple[pd.Series, pd.Series, int]:
    """Split quarterly state-and-local interest (SAAR) into ``(state, local, last_year)``.

    BEA publishes state and local interest apart only annually (from 1959),
    and the two add up to the annual mean of the quarterly total. Every
    quarter of a year is split by that year's state share, so the TTM at each
    fourth quarter is exactly the published annual figure, while the quarters
    keep the movements of the total. Quarters after ``last_year``, the last
    annual figures, use its share; quarters before 1959 are missing.
    """
    state = _fetch_billions(US_STATE_INTEREST_SERIES_ID)
    local = _fetch_billions(US_LOCAL_INTEREST_SERIES_ID)
    share = (state / (state + local)).dropna()
    share.index = share.index.year
    last_year = int(share.index.max())
    years = state_and_local.index.year
    state_share = pd.Series(years.where(years <= last_year, last_year), index=state_and_local.index).map(share)
    return state_and_local * state_share, state_and_local * (1.0 - state_share), last_year


def _census_state_debt_share() -> pd.Series | None:
    """Return the state share of state and local debt at each Census fiscal year end, or None if not baked.

    Dated by the fiscal year end the Census stamps it with, 30 June: the day
    of the Fed's second-quarter level, as that is dated here.
    """
    state, local = (dict(EMBEDDED_US_DEBT_BY_LEVEL.get(key, [])) for key in ("p", "m"))
    if not state or not local:
        return None
    share = (pd.Series(state) / (pd.Series(state) + pd.Series(local))).dropna()
    share.index = pd.DatetimeIndex(pd.to_datetime(share.index))
    return share.sort_index()


def _split_state_and_local_debt(
    dates: pd.Series, state_and_local: pd.Series, config: PlotConfig
) -> tuple[pd.Series, pd.Series] | None:
    """Split quarterly state-and-local debt (indexed like ``dates``) into ``(state, local)``; None if not baked.

    The Census counts state and local debt apart once a year. Its state
    share is interpolated linearly in time between fiscal years (and across
    the years before 1952 that it skips) and applied to the Fed's quarterly
    total, so state plus local is the total exactly and each fiscal year's
    share is the Census's. After the last fiscal year its share is held,
    with a warning; before the first (1902) there is none.
    """
    share = _census_state_debt_share()
    if share is None:
        print("  Warning: U.S. state and local debt apart have not been baked (tools/bake_archives.py); not drawn.")
        return None
    last = share.index.max()
    if config.end >= last + pd.offsets.QuarterEnd(1):  # a chart reaching the next quarter's figure
        print(
            f"  Warning: U.S. state and local debt are counted apart only yearly, to fiscal {last.year}; "
            f"later quarters split the combined figure by fiscal {last.year}'s shares."
        )
    when = pd.DatetimeIndex(pd.to_datetime(dates)).as_unit("ns").asi8
    known = share.index.as_unit("ns").asi8
    # np.interp holds the last share after it; before the first there is none.
    values = np.interp(when, known, share.to_numpy(dtype=float))
    values[when < known[0]] = np.nan
    state_share = pd.Series(values, index=dates.index)
    return state_and_local * state_share, state_and_local * (1.0 - state_share)


def _fetch_us_interest_levels(letters: str, config: PlotConfig) -> list[pd.DataFrame]:
    """Return one TTM ``[DATE, component_column("interest", letter)]`` frame per level in ``letters``.

    Federal interest is required, as the aggregate is; the other levels are
    a refinement, so their failure is a warning.
    """
    frames = []
    if "f" in letters:
        frames.append(_ttm_interest(_fetch_billions(US_FEDERAL_INTEREST_SERIES_ID), component_column("interest", "f")))
    if not set(letters) & set("npm"):
        return frames
    try:
        state_and_local = _fetch_billions(US_STATE_LOCAL_INTEREST_SERIES_ID)
    except Exception as exc:
        print(f"  Warning: state and local interest ({US_STATE_LOCAL_INTEREST_SERIES_ID}) unavailable ({exc}).")
        return frames
    quarterly = {"n": state_and_local}
    if set(letters) & set("pm"):
        try:
            quarterly["p"], quarterly["m"], last_year = _split_state_and_local_interest(state_and_local)
            if config.end.year > last_year:
                print(
                    f"  Warning: U.S. state and local interest are published apart only yearly, to {last_year}; "
                    f"later quarters split the combined figure by {last_year}'s shares."
                )
        except Exception as exc:
            print(
                f"  Warning: state and local interest apart ({US_STATE_INTEREST_SERIES_ID}, "
                f"{US_LOCAL_INTEREST_SERIES_ID}) unavailable ({exc})."
            )
    for letter in letters:
        if letter in quarterly:
            frames.append(_ttm_interest(quarterly[letter], component_column("interest", letter)))
    return frames


def _debts_drawn(config: PlotConfig) -> tuple[bool, bool]:
    """Whether debt at face value is drawn, the aggregate or its levels, and whether the aggregate at market value is (``--aggregate:LIST``, batch 54.55)."""
    if not config.include_debt:
        return False, False
    if config.components:  # the levels replace the aggregates, and are at face value
        return True, False
    chosen = nation_by_key("us").view("debt_aggregates", config.debt_aggregates)
    return "gross" in chosen, "market" in chosen


def _debt_at_market_value(state_local: pd.DataFrame | None) -> pd.DataFrame:
    """The aggregate debt with the federal part at market value (batch 54.55): a ``[DATE, US_MARKET_DEBT_COLUMN]`` frame in dollars, by quarters' ends.

    The Dallas Fed's figure of each quarter's last month, and the state and
    local debt at face value, none being published at market value:
    ``state_local``'s figure of that quarter, or where the quarter is past its
    last one, that last one, as the debt at face value takes it. So from the
    end of 1945, by the year to 1951, as the state and local debt is
    published. ``state_local`` None (its source failed): the federal part alone.
    """
    months = fred_series(US_FEDERAL_MARKET_VALUE_SERIES_ID, revised=True)
    dates = pd.DatetimeIndex(months[DATE_COLUMN]) + pd.offsets.MonthEnd(0)
    federal = pd.Series(months[US_FEDERAL_MARKET_VALUE_SERIES_ID].to_numpy(dtype=float) * BILLION, index=dates)
    federal = federal.loc[federal.index.is_quarter_end].dropna()
    total = federal
    if state_local is not None:
        others = state_local.set_index(DATE_COLUMN)["State_Local_Debt"].dropna().sort_index()
        others = others.reindex(others.index.union(federal.index))
        others.loc[others.last_valid_index():] = others.loc[others.last_valid_index():].ffill()
        total = (federal + others).dropna()
    return total.rename_axis(DATE_COLUMN).rename(US_MARKET_DEBT_COLUMN).reset_index()


def us_macro_series(config: PlotConfig) -> list[tuple[str, bool]]:
    """The FRED series ``fetch_us_macro`` reads for ``config``, as ``fred_ahead`` takes them (each revised): debt, interest, GDP, by its own tests."""
    series = []
    at_face, at_market = _debts_drawn(config)
    if config.include_debt:
        series += [*([US_DEBT_SERIES_ID] if at_face else []), US_STATE_LOCAL_DEBT_SERIES_ID]
        series += [US_FEDERAL_MARKET_VALUE_SERIES_ID] if at_market else []
    if config.include_interest:
        letters = config.components if config.components else ""
        if not letters:
            series.append(US_INTEREST_SERIES_ID)
        else:
            series += [US_FEDERAL_INTEREST_SERIES_ID] if "f" in letters else []
            series += [US_STATE_LOCAL_INTEREST_SERIES_ID] if set(letters) & set("npm") else []
            series += [US_STATE_INTEREST_SERIES_ID, US_LOCAL_INTEREST_SERIES_ID] if set(letters) & set("pm") else []
    if config.needs_gdp:
        series.append(US_GDP_SERIES_ID)
    return [(series_id, True) for series_id in series]


@downloads_of("FRED debt, GDP, and interest")
def fetch_us_macro(
    config: PlotConfig,
    last_yield_date: pd.Timestamp | None,
    beside: Sequence[pd.DataFrame] = (),
    trade: pd.DataFrame | None = None,
    share_prices: pd.Series | None = None,
) -> pd.DataFrame:
    """Fetch the selected U.S. macro series and align them on one ``DATE`` column.

    Args:
        last_yield_date: When later than the final macro observation, the last
            macro row is repeated at this date so the step curves extend to the
            right edge of the yield data instead of stopping a quarter early.
        beside: What every nation's chart may draw or divide by beside these
            (``plotting._beside``), each a frame with a ``DATE`` column: the
            listed companies' value (25.1); the balance of payments' pair
            (--payments, batch 23), read by
            ``ratesplot.payments``, which reads FRED through this module, so
            ``plotting`` hands it in; and the governments' revenue.
        trade: The trade pair's TTM sums, date-indexed, steering the current
            account's projection (``payments.trade_for_projection``, batch
            43.3), or None.
        share_prices: The index the listed companies' value is carried on by
            (``listed.share_prices``, 25.1), or None.
    """
    if not config.has_macro_series:
        return pd.DataFrame()
    fred_ahead(us_macro_series(config))  # asked together (batch 54.8 (a))

    frames: list[pd.DataFrame] = []

    split = bool(config.components)  # draw federal and non-federal lines instead of the aggregates
    state_local_debt_known = True
    at_face, at_market = _debts_drawn(config)
    if at_face:
        # With --cur, continued daily past FRED's last quarter (ratesplot.latest).
        federal = extend_us_federal_debt(_fetch_fred_quarterly(US_DEBT_SERIES_ID, "Fed_Debt", MILLION), "Fed_Debt", config)
        frames.append(federal)
    if config.include_debt:
        state_local_debt = None
        try:
            state_local_debt = _fetch_fred_quarterly(US_STATE_LOCAL_DEBT_SERIES_ID, "State_Local_Debt", MILLION)
        except Exception as exc:
            # State/local debt is a refinement; without it the chart still shows federal debt.
            print(f"  Warning: state/local debt unavailable ({exc}); using federal debt only.")
            state_local_debt_known = False
        if at_face:
            frames.append(state_local_debt if state_local_debt_known else pd.DataFrame({DATE_COLUMN: federal[DATE_COLUMN], "State_Local_Debt": 0.0}))
        if at_market:
            try:
                frames.append(_debt_at_market_value(state_local_debt))
            except Exception as exc:
                print(f"  Warning: FRED {US_FEDERAL_MARKET_VALUE_SERIES_ID} (federal debt at market value) unavailable ({exc}); not drawn.")

    if config.include_interest:
        if split:
            frames += _fetch_us_interest_levels(config.components, config)
        else:
            frames.append(_ttm_interest(_fetch_billions(US_INTEREST_SERIES_ID), US_INTEREST_COLUMN))

    if config.needs_gdp:
        gdp = _fetch_fred_quarterly(US_GDP_SERIES_ID, "GDP_SAAR", BILLION)
        gdp[GDP_COLUMN] = gdp["GDP_SAAR"].rolling(4, min_periods=4).mean()
        frames.append(gdp[[DATE_COLUMN, GDP_COLUMN]])

    frames += beside

    # The date each drawn curve's data describe up to, for --cur's projection to
    # today (ratesplot.latest). The aggregate debt is known as late as the later
    # of its parts; each level of debt as its source.
    ends = {
        column: observed_through(frame.loc[frame[column].notna(), DATE_COLUMN])
        for frame in frames
        for column in frame.columns.drop(DATE_COLUMN)
    }
    observed = {column: ends[column] for column in (US_MARKET_DEBT_COLUMN, GDP_COLUMN, US_INTEREST_COLUMN, LISTED_COLUMN, *PAYMENTS_COLUMNS, *REVENUE_COLUMNS) if column in ends}
    observed.update({column: date for column, date in ends.items() if column.startswith("Interest [")})
    if at_face:
        parts = [ends.get("Fed_Debt")] + ([ends.get("State_Local_Debt")] if state_local_debt_known else [])
        observed[US_DEBT_COLUMN] = max(date for date in parts if date is not None)
        observed[component_column("debt", "f")] = ends.get("Fed_Debt")
        for letter in "npm":
            observed[component_column("debt", letter)] = ends.get("State_Local_Debt") if state_local_debt_known else None

    if not frames:
        return pd.DataFrame()  # what stands beside them alone, its source failed
    # Outer merge keeps every observation date from every source.
    data = frames[0]
    for frame in frames[1:]:
        data = data.merge(frame, on=DATE_COLUMN, how="outer")
    data = data.sort_values(DATE_COLUMN)
    edges: list[pd.Timestamp] = []
    if config.daily:
        # Daily values (batch 42.2): a row at the window's start and one at its
        # last date (the yields' last day, else the End), so the values there
        # are filled in between the figures around them, a figure past the End
        # among them: a chart ending between two figures reads what a later
        # chart reads there (the frame is cut at the End in prepare_us).
        edges = [config.start] + ([last_yield_date] if last_yield_date is not None else [])
    elif last_yield_date is not None and (data[DATE_COLUMN] > last_yield_date).any():
        # Without them, the row at the last date where a figure lies past it,
        # holding the values in force there (2026-06-30's GDP to a 2026-09-01
        # End, the quarter to 09-30 being cut at the End). The tail below
        # repeats the last row only after the frame's last figure, so such a
        # chart's curves stopped at the figure before, and one drawing no
        # yield and no debt ended its subtitle there (decision 143).
        edges = [last_yield_date]
    until = last_yield_date if last_yield_date is not None else config.end
    if ends.get(LISTED_COLUMN) is not None and ends[LISTED_COLUMN] < until:
        edges.append(ends[LISTED_COLUMN] + pd.Timedelta(days=1))  # blank unless carried on: the value ends at its last figure (below)
    if LISTED_COLUMN in ends and share_prices is not None:
        # The middle of each month its share prices are known for after the listed companies' last figure (25.1): this frame has rows
        # on the figures' dates alone, and carried on over three months it would be one straight line.
        middles = at_middle_of_month(pd.DatetimeIndex(share_prices.index))
        edges += [day for day in middles if ends[LISTED_COLUMN] < day <= until]
    missing = [edge for edge in edges if not (data[DATE_COLUMN] == edge).any()]
    if missing:
        data = pd.concat([data, pd.DataFrame({DATE_COLUMN: missing})], ignore_index=True).sort_values(DATE_COLUMN)

    def held(column: str, kind: SeriesKind) -> pd.Series:
        """One column carried onto every row (``joins.carried``): held to the next value, or filled in with Daily values."""
        return carried_onto_rows(data[column], filled=config.daily and kind.filled_in, dates=data[DATE_COLUMN])

    # The rows each curve is observed on, before any is carried onto the others.
    observed_on = {column: data[column].notna() for column in data.columns.drop(DATE_COLUMN)}
    if at_face:
        # The aggregate where either of its parts is, each level where its source is.
        observed_on[US_DEBT_COLUMN] = observed_on["Fed_Debt"] | observed_on["State_Local_Debt"]
        observed_on[component_column("debt", "f")] = observed_on["Fed_Debt"]
        observed_on.update({component_column("debt", letter): observed_on["State_Local_Debt"] for letter in "npm"})

    if at_face:
        # Debt is a stock: carry the last known level forward. Missing
        # state/local observations contribute zero rather than dropping the row.
        data["Fed_Debt"] = held("Fed_Debt", SERIES_KINDS["debt"])
        state_local = held("State_Local_Debt", SERIES_KINDS["debt"])
        data["State_Local_Debt"] = state_local.fillna(0)
        data[US_DEBT_COLUMN] = data["Fed_Debt"] + data["State_Local_Debt"]
        if split:
            data[component_column("debt", "f")] = data["Fed_Debt"]
            # As a line of its own, unknown state/local debt is missing, not zero.
            if not state_local_debt_known:
                state_local = pd.Series(float("nan"), index=data.index)
            data[component_column("debt", "n")] = state_local
            if set(config.components) & set("pm"):
                parts = _split_state_and_local_debt(data[DATE_COLUMN], state_local, config)
                if parts is not None:
                    data[component_column("debt", "p")], data[component_column("debt", "m")] = parts

    interest_levels = [component_column("interest", letter) for letter in COMPONENT_LETTERS]
    for column in [US_MARKET_DEBT_COLUMN, GDP_COLUMN, US_INTEREST_COLUMN, *interest_levels, LISTED_COLUMN, *PAYMENTS_COLUMNS, *REVENUE_COLUMNS]:
        if column in data:
            data[column] = held(column, macro_column_kind(column))

    repeated = {
        column: repeats(
            data[column].where(rows).set_axis(pd.DatetimeIndex(data[DATE_COLUMN])),
            filled=config.daily and macro_column_kind(column).filled_in,
        )
        for column, rows in observed_on.items()
        if column in data.columns and column not in ("Fed_Debt", "State_Local_Debt")
    }

    # Trim to the window and drop rows where no selected series has a value yet
    # (e.g. the first three quarters before a TTM rolling window is complete).
    history = data.set_index(DATE_COLUMN)  # the whole span, for --cur's projection
    before = data.loc[data[DATE_COLUMN] < config.start]
    data = data.loc[data[DATE_COLUMN] >= config.start].copy()
    # The values in effect when the window starts (the last row before it) are
    # carried to the start, as align_cdn_macro does for Canada. Otherwise a
    # window starting between two quarterly observations began at the next
    # one, and one starting after the last (e.g. 2026-05-01 with the last
    # quarter dated 04-01) had no rows and drew no macro curves at all.
    if not before.empty and (data.empty or data[DATE_COLUMN].iloc[0] > config.start):
        carried = before.iloc[[-1]].copy()
        carried[DATE_COLUMN] = config.start
        data = pd.concat([carried, data], ignore_index=True)
    candidates = [US_DEBT_COLUMN, US_MARKET_DEBT_COLUMN, GDP_COLUMN, US_INTEREST_COLUMN, LISTED_COLUMN, *PAYMENTS_COLUMNS] + [
        component_column(kind, letter) for kind in ("debt", "interest") for letter in COMPONENT_LETTERS
    ]
    macro_columns = [c for c in candidates if c in data.columns]
    data = data.dropna(subset=macro_columns, how="all")

    if last_yield_date is not None and not data.empty and last_yield_date > data[DATE_COLUMN].max():
        tail = data.iloc[[-1]].copy()
        tail[DATE_COLUMN] = last_yield_date
        data = pd.concat([data, tail], ignore_index=True)

    if LISTED_COLUMN in data and observed.get(LISTED_COLUMN) is not None:  # a market value isn't held past its last figure (``joins.align_macro``)
        data.loc[data[DATE_COLUMN] > observed[LISTED_COLUMN], LISTED_COLUMN] = float("nan")
    data.attrs[REPEATS_ATTR] = repeated  # as joins.align_macro records them
    # --cur, on a chart reaching today: carried on from the last data, as a debt clock is.
    return project_to_now(data, observed, config, history, trade=trade, share_prices=share_prices)
