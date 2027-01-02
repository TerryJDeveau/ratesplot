"""Chart construction: line drawing, per-country plot assembly, and run drivers.

Both country charts share one layout: yield curves on the left (linear %)
axis, the three macro curves on a right log twin axis (dollars; with -r debt
and interest as % of GDP; with -p dollars per person; see ``measures``; with
--debt:LETTERS one debt and one interest line per level of government), an auto-placed
legend, a title and a subtitle naming the dates the drawn data cover (which
can be narrower than the axis), with -l each line's last value at its
end, and with --reg straight pieces fitted to the right-axis curves, each
labelled with its growth in %/yr. With --policy, --mortgages and --spreads
the yield axis has their curves too (``ratesplot.rates``, ``add_rate_lines``).
Only the yield-line style differs: the Canadian pre-2001 history is monthly
and drawn as steps.

Without --start the charts begin on ``config.DEFAULT_START_FLOOR``, or
on the first date on which every chosen curve has data if that is later
(``resolve_start``), the same date for both countries.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from functools import partial, wraps
from typing import Callable, Hashable, Iterable, Mapping, NamedTuple, Sequence

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.artist import Artist
from matplotlib.axes import Axes
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.legend import Legend
from matplotlib.legend_handler import HandlerBase
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

from .axes import (
    ExtraAxis,
    apply_axes_formatting,
    colour_axis,
    format_a_share,
    format_currency,
    format_fx,
    format_index,
    format_index_tick,
    format_inflation,
    format_multiple,
    format_percent,
    format_population,
    format_spread,
    format_yield,
    move_lines,
)
from .baked import chart_ending
from .changes import (
    A_YEAR_EARLIER,
    IN_MULTIPLES,
    IN_PERCENT,
    IN_POINTS,
    MULTIPLES_AXIS_LABEL,
    PERCENT_AXIS_LABEL,
    POINTS_AXIS_LABEL,
    SAME_QUARTER_DAYS,
    Change,
    change_label,
    first_with_a_year_before,
    in_its_unit,
    in_place_of,
    read_as_multiples,
    to_ttm_change,
    values_in_window,
    wants_multiples,
)
from .cdn_data import (
    align_cdn_macro,
    cdn_series_earliest,
    fetch_cdn_components,
    fetch_cdn_debt,
    fetch_cdn_gdp,
    fetch_cdn_interest,
    fetch_cdn_population,
    fetch_cdn_yields,
)
from . import companies, equities, http, private_data, quote_stretch
from .commodities import AECO_FROM, AVERAGE_PRICE_FROM, DAILY_FROM, GAS_MONTHS_FROM, HENRY_HUB_FROM, MMBTU_PER_MCF, OLDER_PRICES, OLD_WTI_SERIES, ORE_IRON_PERCENT, ORE_SPOT_FROM, QUOTED_IN, WORKED_OUT_WITHIN, WTI_SPOT_FROM, by_the_month, grouped, left_out, month_span, older_price_words
from .config import (
    AU,
    CANADIAN_YIELD_HIST_END,
    CANVAS_DPI,
    CDN,
    CN,
    DATE_COLUMN,
    DEBT_AGGREGATE_WORDS,

    DAILY_YIELD_GAP,
    DEFAULT_CANVAS_PX,
    EARLIEST_DATA_START,
    MACRO_PLOT_STYLES,
    macro_style,
    PAYMENTS_BALANCE_COLUMN,
    PAYMENTS_COLUMNS,
    PAYMENTS_SHADING,

    PAYMENTS_SHADING_LABELS,
    MIN_WINDOW_DAYS,
    MORTGAGE_LEGEND_ORDER,
    MX,
    ZA,
    BR,
    CH,
    SE,
    NZ,
    IS,
    PL,
    CZ,
    HU,
    RO,
    EU,
    NOMINAL_YIELD_TERMS,

    PRICE_INDEX_ADJUSTED_LABEL,
    PRICE_INDEX_ADJUSTED_TITLE,
    PRICE_INDEX_AXIS_LABEL,
    PRICE_INDEX_BASES,
    PRICE_INDEX_LABEL,
    PRICE_INDEX_STYLE,
    PRICE_INDEX_TITLE,
    EQUITIES,
    NATION_SHARES_STYLE,
    POPULATION_AXIS_LABEL,
    POPULATION_LABEL,
    POPULATION_STYLE,
    POPULATION_TITLE,
    FX_AXIS_LABEL,
    FX_AXIS_LABEL_EACH,
    FX_COLOURS,
    FX_REAL_AXIS_LABEL,
    FX_REAL_AXIS_LABEL_EACH,
    FX_REAL_LABEL,
    FX_REAL_LABEL_REBASED,
    FX_REAL_TITLE,
    FX_STYLE,
    FX_TITLE,
    FX_TITLE_MANY,
    HANDED_OVER_TO,
    MARKET_VALUE_ALONE,

    SEASONALLY_ADJUSTED_NATIONS,
    SERIES_KINDS,
    PROJECTION_KEY_COLOR,
    PROJECTION_LABEL_PREFIX,
    LESS_LATER_STYLE,
    LESS_LATER_TERMS,
    LIMIT_FIELDS,
    LESS_TARGET_STYLE,
    LESS_TARGET_TERMS,
    REAL_YIELD_STYLE,
    REAL_YIELD_TERMS,
    SPREAD_AXIS_LABEL,

    TERM_COLORS,
    DE,
    DK,
    METAL_CODES,
    COMMODITY_NAMES,
    COMPARE_COLOURS,
    Nation,
    unit_words,
    FIRST_CLOSE_BY,
    COMMODITIES_AXIS_LABEL,
    SHARES_AXIS_LABEL,
    SHARES_AXIS_LABEL_IN,
    SHARES_LABEL,
    SHARES_METADATA,
    COMPANY_ALONE_STYLE,
    COMPANY_AXIS_IN,
    COMPANY_AXIS_LABEL,
    COMPANY_AXIS_LABEL_EACH,
    COMPANY_BEFORE_LABEL,
    COMPANY_BEFORE_STYLE,
    COMPANY_COLOURS,
    COMPANY_LABEL,
    COMPANY_METADATA,
    COMPANY_NAMES,
    COMPANY_PER_SHARE,
    COMPANY_REAL_AXIS_LABEL,
    COMPANY_REAL_AXIS_LABEL_EACH,
    COMPANY_REAL_LABEL,
    COMPANY_SHARE_AXIS,
    COMPANY_SHARE_CURVES,
    COMPANY_SHARE_LABEL,
    COMPANY_SHARE_REAL_AXIS,
    COMPANY_STYLE,
    COMPANY_TITLE,
    CURRENCY_SYMBOLS,
    ASSET_CODES,
    ASSET_SHORT_NAMES,
    PRIVATE_COLOURS,
    PRIVATE_METADATA,
    PRIVATE_NOTICE_PT,
    SHARES_REAL_LABEL,
    SHARES_STYLE,
    SHARES_TITLE,
    COMMODITY_SHORT_NAMES,
    COMMODITY_UNITS,
    NO,
    ES,
    FI,
    FR,
    IE,
    IN,
    IT,
    JP,
    KR,
    NL,
    PT,
    UK,
    US,
    YIELD_LINE_STYLE,
    YIELD_TERMS,
    CountryMetadata,
    MasterConversion,
    PlotConfig,
    nation_by_key,
    payments_balance_label,
    yield_label,
    projection_label,
    ttm_title,
    YEARS_TO_COME_STYLE,
    years_to_come_label,
    COMMODITY_METADATA,
    XAG,
    XAU,
    XPD,
    XPT,
    FX_PER_UNIT,
    company_price,
    currency_words,
    rate_label,
)
from .endlabels import ValueFormatter
from .export import (
    FX_AXIS_PREFIX,
    INDEX_AXIS_PREFIX,
    MACRO_AXIS,
    POPULATION_AXIS,
    YIELD_AXIS,
    mark_amounts_currency,
    figures_alone,
    mark_dates_only,
    gas_worked_out_months,
    mark_converted,
    mark_figures_alone,
    mark_held_end,
    mark_price_base,
    mark_series,
    series_of,
)
from .frames import filter_to_date_range
from .fx import EURO_FROM, Rate, code_of, fred_ahead_for, money_of, own_before_euro, rate, units_per_unit, units_per_usd_history
from .metal_quotes import MetalQuote, quotes_of_the_moment
from . import monitors
from .hover import attach as attach_hover
from .hover import detach as detach_hover
from .hover import mark as mark_reading
from .hover import mark_quote
from .http import download_cache_on, downloads_of, in_parallel, silent_pass, stop_if_left_behind, task_for_nation
from .joins import align_macro
from .latest import (
    LEVEL_ATTR,
    PROJECTION_ATTR,
    QUOTED_AFTER_ATTR,
    QUOTE_TIME_ATTR,
    STEERED_ATTR,
    extend_cdn_yields,
    extend_us_yields,
    market_debt_for_projection,
    observed_through,
    project_series,
    project_to_now,
    projections_drawn,
)
from .legend import finish_legend_and_title, note_entry, quote_time_text
from .market_value import market_value_earliest
from .level_prices import LEVEL_PRICES_FROM, own_prices
from .measures import OWN_PRICES_ATTR, PRICE_BASE_ATTR, express
from .listed import fetch_listed, listed_earliest, share_prices
from .payments import fetch_payments, payments_earliest, trade_for_projection, us_payments_series
from .prices import consumer_prices, no_index_note
from .rates import (
    HELD,
    INFLATION_KEY,
    RateCurve,
    cut_to,
    draws_announced,
    filled_through,
    held_steps,
    in_window,
    legend_label,
    policy_target_last,
    projection_points,
    projection_start,
    rate_curves,
    us_rate_series,
    warn_none_drawn,
)
from .real_fx import Priced, adjusted_by_own_prices, adjusted_for_inflation, at_newest_prices, over_consumer_prices
from .refresh import Ended as RefreshEnded
from .refresh import Ticker, forget_old_downloads
from .refresh import attach as attach_refresh
from .revenue import fetch_own_revenue, revenue_earliest
from .regression import RateLabel, add_regression_segments
from .regression import legend_entry as regression_legend_entry
from .de_data import (
    fetch_de_components,
    fetch_de_debt,
    fetch_de_gdp,
    fetch_de_interest,
    fetch_de_population,
    fetch_de_yields,
    de_series_earliest,
    west_german_own_populations,
)
from .euro_data import (
    EUROSTAT_NATIONS,
    CZECHIA,
    DENMARK,
    EUROPEAN_UNION,
    HUNGARY,
    FINLAND,
    FRANCE,
    IRELAND,
    ITALY,
    NETHERLANDS,
    NORWAY,
    SWEDEN,
    POLAND,
    PORTUGAL,
    ROMANIA,
    SPAIN,
    EuroNation,
    fetch_components,
    fetch_debt,
    fetch_gdp,
    fetch_interest,
    fetch_population,
    fetch_yields,
    series_earliest,
)
from . import au_data, br_data, ch_data, cn_data, in_data, jp_data, is_data, kr_data, mx_data, nz_data, za_data
from .de_data import MONTHS_BROKEN_ATTR
from .uk_data import (
    YIELD_HISTORY_ATTR,
    fetch_uk_components,
    fetch_uk_debt,
    fetch_uk_gdp,
    fetch_uk_interest,
    fetch_uk_population,
    fetch_uk_yields,
    uk_series_earliest,
)
from .targets import YEARS_TO_COME_ATTR, first_days, market_config, with_made_up_rates
from .us_data import (
    US_FRED_TOGETHER,
    fetch_us_macro,
    fetch_us_population,
    fetch_us_yields,
    fred_ahead,
    fred_ahead_keys,
    us_chart_series,
    us_series_earliest,
)

YieldLineDrawer = Callable[[Axes, pd.DataFrame, PlotConfig], list[Line2D]]
# A chart's inputs prepared and the config they were prepared for, as
# ``draw_country`` takes them: (yields, macro, rates, config). A plain
# window's automatic refresh hands one to its window's thread (batch 11.3).
Prepared = tuple[pd.DataFrame, pd.DataFrame, list, PlotConfig]


# ---------------------------------------------------------------------------
# Console warnings about coverage
# ---------------------------------------------------------------------------


def warn_series_coverage(start_date: pd.Timestamp, series_earliest: dict[str, pd.Timestamp]) -> None:
    """Warn when the requested start precedes a source's first observation."""
    late_series = [(name, earliest) for name, earliest in series_earliest.items() if start_date < earliest]
    if not late_series:
        return

    print(f"  Warning: requested start {start_date.date()} is earlier than the first available observation for:")
    for name, earliest in late_series:
        print(f"    • {name} begins {earliest.date()}")


# The right axis's measures, by the word that names each in a coverage warning's
# name (before its bracket: "Federal CDN Public Debt", "TTM Nominal GDP", "GDP /
# Interest", "Gross debt"), and the field that says the chart draws it; GDP's
# also while it divides (-r, ``needs_gdp``). A name with none of the words is a yield's, always kept.
_COVERAGE_MEASURES = (("debt", "include_debt"), ("gdp", "needs_gdp"), ("interest", "include_interest"))


def drawn_inputs(series_earliest: dict[str, pd.Timestamp], config: PlotConfig) -> dict[str, pd.Timestamp]:
    """Return the inputs of ``series_earliest`` the chart draws: a name of debt, GDP or interest only while it is (batch 50.5).

    Decision 194 (Terry, 2026-12-01): each nation's list named its debt, GDP
    and interest under --no-debt --no-gdp too, so the warning that a Start
    comes before a curve's first figure named curves not drawn.
    """
    def drawn(name: str) -> bool:
        words = name.split(" (")[0].lower()
        named = [field for word, field in _COVERAGE_MEASURES if word in words]
        return not named or any(getattr(config, field) for field in named)

    return {name: first for name, first in series_earliest.items() if drawn(name)}


def inputs_earliest(key: str, config: PlotConfig) -> dict[str, pd.Timestamp]:
    """Return nation ``key``'s inputs that its chart draws, each with its first observation, for the coverage warning (batch 50.5).

    A made-up real rate by its nominal term's input, and by its bank's first target (batch 51.4 (b)) or its index's
    first month (51.6; ``targets.first_days``).
    """
    market = market_config(key, config, quiet=True)
    if key in EUROSTAT_NATIONS:
        earliest = series_earliest(EUROSTAT_NATIONS[key], market)
    else:
        earliest = {
            "cdn": cdn_series_earliest, "us": us_series_earliest, "uk": uk_series_earliest,
            "de": de_series_earliest, "jp": jp_data.series_earliest, "au": au_data.series_earliest,
            "kr": kr_data.series_earliest, "in": in_data.series_earliest, "cn": cn_data.series_earliest,
            "mx": mx_data.series_earliest, "za": za_data.series_earliest, "br": br_data.series_earliest,
            "ch": ch_data.series_earliest,
            "nz": nz_data.series_earliest,
            "is": is_data.series_earliest,
        }[key](market)
    # Debt at market value by its own first figure, and alone where it is drawn without the debt at face value (batch 54.55).
    at_market = market_value_earliest(key, config)
    if at_market and not {"gross", "net"} & set(nation_by_key(key).view("debt_aggregates", config.debt_aggregates)):
        earliest = {name: first for name, first in earliest.items() if "debt" not in name.split(" (")[0].lower()}
    return drawn_inputs(earliest | at_market | first_days(key, config, earliest), config) | revenue_earliest(key, config)


def warn_macro_limits_coverage(
    df_macro: pd.DataFrame, macro_columns: Iterable[str], config: PlotConfig
) -> None:
    """Warn when explicit ``--top``/``--bottom`` limits hide all or part of a right-axis curve."""
    if df_macro.empty or not config.has_explicit_macro_limits:
        return

    def limit_text(value: float | None) -> str:
        if value is None:
            return "None"
        return format_percent(value) if config.in_percent else format_currency(value, "")

    limits_text = f"--bottom:{limit_text(config.macro_bottom)}, --top:{limit_text(config.macro_top)}"
    bottom = config.macro_bottom if config.macro_bottom is not None else float("-inf")
    top = config.macro_top if config.macro_top is not None else float("inf")

    for column in macro_columns:
        series = df_macro[column].dropna() if column in df_macro.columns else pd.Series(dtype=float)
        if series.empty:
            continue
        low, high = series.min(), series.max()
        if low > top or high < bottom:
            print(f"  Warning: Right-axis curve '{column}' cannot be shown at all within limits {limits_text}.")
        elif low < bottom or high > top:
            print(f"  Warning: Right-axis curve '{column}' is only shown for part of its range due to limits {limits_text}.")


# ---------------------------------------------------------------------------
# Line drawing
# ---------------------------------------------------------------------------


def add_macro_line(
    ax: Axes,
    data: pd.DataFrame,
    *,
    enabled: bool,
    column: str,
    label: str,
    style: dict,
    value_format: ValueFormatter,
    strength: float,
    projected_from: pd.Timestamp | None = None,
    axis: str = MACRO_AXIS,
    filled: bool = False,
    amount: ValueFormatter | None = None,
) -> Line2D | None:
    """Plot one macro series if it is enabled and has data; return the (legend) line or ``None``.

    ``axis``: the axis Export chart names its unit by, the amounts' unless
    given (the consumer price index's, ``INDEX_AXIS_PREFIX``, batch 13.4).

    ``amount``: how the hover read-out writes a change of the series (batch
    44, ``hover.mark``): an amount's size in its own unit; None for a
    series in percent (under -r), its changes in bp or pp.

    ``filled`` (Daily values, batch 42.2): the series is filled in between
    its observations (``joins.carried``, ``rates.filled_through``), so it is
    drawn straight through its rows, not in steps, and read day by day.

    With ``projected_from`` (--projections, ``latest.project_to_now``) the rows after
    that date are a projection, not data: they are drawn as a straight,
    fainter continuation, as strong as ``strength`` (the setting
    "projection-strength"), hidden from the legend, after the curve's steps.
    Each piece is marked as the curve ``label`` for Export chart
    (``export.mark_series``), the projection with it, and for the hover
    read-out with ``value_format``, the projection's value "≈" as its end
    label's (``hover.mark``).
    """
    if not enabled or data.empty or column not in data.columns or not data[column].notna().any():
        return None
    if filled:
        style = {key: value for key, value in style.items() if key != "drawstyle"}
    if projected_from is None:
        (line,) = ax.plot(data[DATE_COLUMN], data[column], label=label, **style)
        mark_reading(line, value_format, daily=filled, amount=amount)
        return mark_series(line, label, axis)

    observed = data.loc[data[DATE_COLUMN] <= projected_from]
    ahead = data.loc[data[DATE_COLUMN] >= projected_from]
    faint = {key: value for key, value in style.items() if key != "drawstyle"} | {"alpha": strength}

    def projected_format(value: float) -> str:
        return PROJECTION_LABEL_PREFIX + value_format(value)

    if not observed[column].notna().any():
        # The window lies wholly in the projection.
        (line,) = ax.plot(ahead[DATE_COLUMN], ahead[column], label=label, **faint)
        mark_reading(line, projected_format, projected=True, amount=amount)
        return mark_series(line, label, axis)
    (line,) = ax.plot(observed[DATE_COLUMN], observed[column], label=label, **style)
    mark_series(line, label, axis)
    mark_reading(line, value_format, daily=filled, amount=amount)
    (projection,) = ax.plot(ahead[DATE_COLUMN], ahead[column], label="_projection", **faint)
    mark_series(projection, label, axis)
    mark_reading(projection, projected_format, projected=True, amount=amount)
    return line


# A yield's monthly figures, and a spread's taken from them, drawn as their
# kind is (batch 42.1, ``config.SERIES_KINDS``): each across its month.
_MONTHLY_YIELD = SERIES_KINDS["yield_monthly"].drawstyle


def _yield_style(column: str, config: PlotConfig, nation_key: str) -> dict:
    """Return the line style of one yield column: its term's own colour.

    Since batch 50.2 (decision 189) every chart: the defaults became seven terms
    with r30, which the colour cycle below would draw solid in a colour of its
    own. The cycle's first five colours are the old five's ``TERM_COLORS``, so
    a chart drawing those five is drawn as before. Until then:

    With the default terms (no --yields:LIST) the lines take matplotlib's
    colour cycle in drawing order, as they always have, so those charts are
    unchanged; the cycle's colours are the default terms' ``TERM_COLORS``
    when all five are drawn. With terms chosen, each term has its own
    colour, so the 10-year is red however few are drawn. The terms are
    those the nation has (Canada's chart of ``--yields:3m,2,5,10,20,30``
    draws the default five), so a chart is coloured alike whether its terms
    were chosen for both charts or for it alone (``options.nation_view``).
    """
    term = next(key for key, name in YIELD_TERMS.items() if name == column)
    dashes = (
        REAL_YIELD_STYLE if term in REAL_YIELD_TERMS else LESS_TARGET_STYLE if term in LESS_TARGET_TERMS
        else LESS_LATER_STYLE if term in LESS_LATER_TERMS else {}
    )
    return YIELD_LINE_STYLE | {"color": TERM_COLORS[term]} | dashes


# A piece of a yield less later inflation whose term's years are not all over
# carries the target they are taken at: ``draw_country`` says so in the legend.
_YEARS_TO_COME_ATTR = "_ratesplot_years_to_come"


def _draw_yield_pieces(
    ax: Axes, column: str, pieces: list[tuple[pd.Series, dict]], yields: pd.DataFrame, config: PlotConfig, nation_key: str
) -> Line2D | None:
    """Draw one yield column's ``pieces``, each with its form (``_MONTHLY_YIELD``'s steps, or {} for a line); return its legend line, the first drawn, or None.

    Every piece is in the column's colour and marked as the one curve, the
    first alone in the legend. A yield less later inflation (batch 51.6) is
    drawn apart from the first month whose term's years are not all over
    (``yields.attrs[targets.YEARS_TO_COME_ATTR]``): in finer dots
    (``YEARS_TO_COME_STYLE``), read out as "1.78% (years to come at 2%)".
    """
    target, firsts = yields.attrs.get(YEARS_TO_COME_ATTR, (None, {}))
    first_to_come = firsts.get(column)
    label = yield_label(column, nation_key, config.start, config.end)
    legend_line: Line2D | None = None
    for values, form in pieces:
        parts = [(values, False)] if first_to_come is None else _apart_to_come(values, first_to_come, steps=bool(form))
        parts = [(part, to_come) for part, to_come in parts if not part.empty]
        for place, (part, to_come) in enumerate(parts, start=1):
            style = _yield_style(column, config, nation_key) | form | (YEARS_TO_COME_STYLE if to_come else {})
            if legend_line is not None:
                style |= {"color": legend_line.get_color()}
            (line,) = ax.plot(part.index, part.to_numpy(), label=label if legend_line is None else "_nolegend_", **style)
            mark_series(line, label, YIELD_AXIS)
            area = nation_by_key(nation_key).rates_area
            mark_reading(line, partial(_years_to_come_reading, target=target, area=area) if to_come else format_yield, quoted=True)
            if values.attrs.get(_HELD_ATTR) and place == len(parts):  # of the stretches the later alone ends at the point held
                mark_held_end(line)
            if not form:
                quote_stretch.mark(line, yields.attrs.get(QUOTED_AFTER_ATTR))
            if to_come:
                setattr(line, _YEARS_TO_COME_ATTR, target)
            legend_line = legend_line or line
    return legend_line


def _apart_to_come(values: pd.Series, first: pd.Timestamp, *, steps: bool) -> list[tuple[pd.Series, bool]]:
    """``values`` as the stretch before ``first`` and the one from it (batch 51.6), each with whether it is the later.

    Together they draw what the whole would: steps parted as an announced
    rate's are (``_apart_at``), a line's later stretch begun at the earlier's
    last point.
    """
    before, after = values.loc[values.index < first], values.loc[values.index >= first]
    if not before.empty and not after.empty:
        before, after = _apart_at(values, first) if steps else (before, pd.concat([before.iloc[-1:], after]))
    return [(before, False), (after, True)]


def _years_to_come_reading(value: float, *, target: str, area: str = "") -> str:
    """How the read-out writes a yield less later inflation where some of its term's years are still to come: "1.78% (years to come at 2%)", "2.41% (years to come at 3%, 2.5% from 2028)", or "(years to come at the euro area's 2%)" where the target is an ``area``'s (``Nation.rates_area``)."""
    whose = f"the {area}'s " if area else ""
    return f"{format_yield(value)} (years to come at {whose}{target})"


def _broken_at_gaps(series: pd.Series) -> pd.Series:
    """Return a daily yield with a blank value in each gap longer than ``DAILY_YIELD_GAP``: a break in its line, not a straight line across.

    The U.S.' yields have their gaps' rows, without a value; the others have
    no row for a day without one, so a line drawn from them would run straight
    across any gap (the UK's real 20-year has none from 1988-10 to 1992-04,
    batch 13.3). A spread's daily values too (``add_rate_lines``, decision
    203): it has a value only where both its yields do, so it breaks wherever
    either of them does (Spain's 5y–3y over the 5-year's gap of 1990).

    Before the quote of the moment too, where its source is that late: what is drawn across is a line of its own,
    which gives no figure for the days between (``quote_stretch``).
    """
    gaps = series.index.to_series().diff() > DAILY_YIELD_GAP
    if not gaps.any():
        return series
    blanks = pd.Series(float("nan"), index=series.index[gaps] - pd.Timedelta(days=1), dtype=float)
    return pd.concat([series, blanks]).sort_index()


def _broken_at_missing_months(series: pd.Series) -> pd.Series:
    """Return a monthly series drawn as steps with each run of months ended at its last month's end and a blank value after it, where the month after is missing (India's yields, ``de_data.MONTHS_BROKEN_ATTR``)."""
    starts = pd.DatetimeIndex(series.index)
    after = starts[:-1] + pd.offsets.MonthBegin(1)
    ends = after[starts[1:] > after]
    if ends.empty:
        return series
    held = pd.Series(series.reindex(ends - pd.offsets.MonthBegin(1)).to_numpy(), index=ends - pd.Timedelta(seconds=1), dtype=float)
    return pd.concat([series, held, pd.Series(float("nan"), index=ends, dtype=float)]).sort_index()


# The longest from the first day of the last month a yield is known by alone to the first of its own days across which that month's level is drawn on: the
# month, and at most half of the next (the UK's 20-year: January 1992's average, then its days from 1992-02-11). A longer gap stays one.
_LEVEL_HELD_FOR = pd.Timedelta(days=45)
# In the attrs of such a series: its last point is no figure of that day's (``export.mark_held_end``, which its line gets).
_HELD_ATTR = "held_to_the_days"


def _held_to_the_days(monthly: pd.Series, daily: pd.Series) -> pd.Series:
    """``monthly``, drawn as steps, with its last level held on to the first day of ``daily``, the line drawn after it, where that day comes within ``_LEVEL_HELD_FOR`` of the month's first.

    A month's figure stands for its whole month. Until 2027-01-02 its step ended at its own date, mostly the month's
    first day, and nothing was drawn from there to the first of the days; a saved file had the level all along
    (``export._values_on``). The point added is no reading (``_HELD_ATTR``).
    """
    if monthly.empty or daily.empty or pd.isna(monthly.iloc[-1]):
        return monthly
    last, first = monthly.index[-1], daily.index[0]
    if first <= last or first - last.to_period("M").start_time > _LEVEL_HELD_FOR:
        return monthly
    held = pd.concat([monthly, pd.Series([monthly.iloc[-1]], index=pd.DatetimeIndex([first]))])
    held.attrs[_HELD_ATTR] = True
    return held


def add_canadian_yield_lines(ax: Axes, yields: pd.DataFrame, config: PlotConfig) -> list[Line2D]:
    """Plot Canadian yield curves: monthly history as steps, daily live data as lines.

    ``yields`` is date-indexed. Each tenor is split at ``CANADIAN_YIELD_HIST_END``
    (``add_stepped_yield_lines``).
    """
    return add_stepped_yield_lines(ax, yields, config, "cdn", lambda _column: CANADIAN_YIELD_HIST_END)


def add_uk_yield_lines(ax: Axes, yields: pd.DataFrame, config: PlotConfig) -> list[Line2D]:
    """Plot the UK's yields: each term's monthly history as steps, then its own days (``uk_data.fetch_uk_yields``)."""
    through = dict(yields.attrs.get(YIELD_HISTORY_ATTR, {}))
    return add_stepped_yield_lines(ax, yields, config, "uk", through.get)


def add_de_yield_lines(ax: Axes, yields: pd.DataFrame, config: PlotConfig) -> list[Line2D]:
    """Plot Germany's yields: each term's monthly values as steps, then its daily ones (``de_data.fetch_de_yields``)."""
    through = dict(yields.attrs.get(YIELD_HISTORY_ATTR, {}))
    return add_stepped_yield_lines(ax, yields, config, "de", through.get)


def add_euro_yield_lines(ax: Axes, yields: pd.DataFrame, config: PlotConfig, *, key: str) -> list[Line2D]:
    """Plot a euro-area nation's yields (``euro_data``, France's ``key`` "fr"): each term's monthly averages as steps, Portugal's and France's daily yields as lines (``euro_data.fetch_yields``)."""
    through = dict(yields.attrs.get(YIELD_HISTORY_ATTR, {}))
    return add_stepped_yield_lines(ax, yields, config, key, through.get)


add_fr_yield_lines = partial(add_euro_yield_lines, key="fr")
add_pt_yield_lines = partial(add_euro_yield_lines, key="pt")
add_it_yield_lines = partial(add_euro_yield_lines, key="it")
add_es_yield_lines = partial(add_euro_yield_lines, key="es")
add_nl_yield_lines = partial(add_euro_yield_lines, key="nl")
add_fi_yield_lines = partial(add_euro_yield_lines, key="fi")
add_ie_yield_lines = partial(add_euro_yield_lines, key="ie")
add_dk_yield_lines = partial(add_euro_yield_lines, key="dk")
add_no_yield_lines = partial(add_euro_yield_lines, key="no")
# Japan (batch 14.3): its daily yields, drawn as a euro-area nation's daily ones are.
add_jp_yield_lines = partial(add_euro_yield_lines, key="jp")
# Australia (batch 14.3): its month-end yields before 1995 as steps, its daily ones after, as a euro-area nation's.
add_au_yield_lines = partial(add_euro_yield_lines, key="au")
# South Korea (batch 14.3): its monthly averages as steps, as Norway's.
add_kr_yield_lines = partial(add_euro_yield_lines, key="kr")
# India (batch 14.3): the same.
add_in_yield_lines = partial(add_euro_yield_lines, key="in")
# China (batch 14.3): daily throughout, a longer holiday than ``DAILY_YIELD_GAP`` a break.
add_cn_yield_lines = partial(add_euro_yield_lines, key="cn")
# Mexico (batch 14.3): the auctions' monthly means as steps, a month without one a break, then daily.
add_mx_yield_lines = partial(add_euro_yield_lines, key="mx")
# South Africa (batch 14.3): its two monthly yields as steps, a month missing a break.
add_za_yield_lines = partial(add_euro_yield_lines, key="za")
# Brazil (batch 14.3): daily throughout, more days without a bond of the term than ``DAILY_YIELD_GAP`` a break.
add_br_yield_lines = partial(add_euro_yield_lines, key="br")
# Switzerland (batch 14.3): the 10-year's months before 1988 as steps, then the days of every term.
add_ch_yield_lines = partial(add_euro_yield_lines, key="ch")
# Sweden (batch 14.3): daily throughout, its four weeks without a figure in 1990 a break.
add_se_yield_lines = partial(add_euro_yield_lines, key="se")
# New Zealand (batch 14.3): its two monthly yields as steps, a month missing a break.
add_nz_yield_lines = partial(add_euro_yield_lines, key="nz")
# Iceland (batch 14.3): the same, its real 10-year and its stopped 5-year.
add_is_yield_lines = partial(add_euro_yield_lines, key="is")
# Poland and Czechia (batch 14.3): the monthly average as steps, as Denmark's. Hungary: its month ends to 2001 as steps, then the days. Romania: its
# 10-year's months to 2010 as steps, then the days of every term.
add_pl_yield_lines = partial(add_euro_yield_lines, key="pl")
add_cz_yield_lines = partial(add_euro_yield_lines, key="cz")
add_hu_yield_lines = partial(add_euro_yield_lines, key="hu")
add_ro_yield_lines = partial(add_euro_yield_lines, key="ro")
# The European Union (batch 14.3): its members' monthly average as steps.
add_eu_yield_lines = partial(add_euro_yield_lines, key="eu")


def add_stepped_yield_lines(
    ax: Axes,
    yields: pd.DataFrame,
    config: PlotConfig,
    nation_key: str,
    history_through: Callable[[str], pd.Timestamp | None],
) -> list[Line2D]:
    """Plot one nation's date-indexed yields: each column's monthly history as steps, its daily data as a line.

    ``history_through(column)`` is the last date of that column's monthly
    history (None: it has none). The daily segment reuses the history
    segment's colour and is hidden from the legend so each tenor appears once
    (``_draw_yield_pieces``). The last month's level reaches the first day
    (``_held_to_the_days``).
    """
    if not config.yield_columns or yields.empty:
        return []

    data = filter_to_date_range(yields.reset_index(), DATE_COLUMN, config).set_index(DATE_COLUMN)
    if data.empty:
        return []

    legend_lines: list[Line2D] = []
    for column in config.yield_columns:
        if column not in data.columns:
            continue
        series = data[column].dropna()
        through = history_through(column)
        historical = series.loc[:through] if through is not None else series.iloc[:0]
        current = series.loc[series.index > through] if through is not None else series
        if yields.attrs.get(MONTHS_BROKEN_ATTR):
            historical = _broken_at_missing_months(historical)
        line = _draw_yield_pieces(ax, column, [(_held_to_the_days(historical, current), _MONTHLY_YIELD), (_broken_at_gaps(current), {})], yields, config, nation_key)
        if line is not None:
            legend_lines.append(line)

    return legend_lines


def add_us_yield_lines(ax: Axes, yields: pd.DataFrame, config: PlotConfig) -> list[Line2D]:
    """Plot U.S. yield curves as ordinary daily time-series lines.

    ``yields`` has a ``DATE`` column (FRED frames are not date-indexed). They
    come as one table, a column each: one with no figure in the dates drawn
    (the 1-month before 2001-07) is left out, as every other curve is, or the
    legend would name a line that isn't there (batch 59.3). Every weekday has
    its row, so a gap in the rows is a source late before the quote of the moment.
    """
    if not config.yield_columns or yields.empty:
        return []

    data = filter_to_date_range(yields, DATE_COLUMN, config).set_index(DATE_COLUMN)
    there = [column for column in config.yield_columns if column in data.columns and data[column].notna().any()]
    drawn = [_draw_yield_pieces(ax, column, [(_broken_at_gaps(data[column]), {})], yields, config, "us") for column in there]
    return [line for line in drawn if line is not None]


def add_rate_lines(
    ax: Axes, rates: Iterable[RateCurve], config: PlotConfig, yield_lines: Iterable[Line2D] = (), *,
    shade_inversions: bool = True,
) -> list[tuple[Line2D, RateCurve]]:
    """Plot the yield axis's other curves (``ratesplot.rates``); return each drawn curve's legend line with it.

    A rate is drawn as ``rates.held_steps`` says (batch 17.3): each value
    across what it applies to, an announced rate on to the chart's end; a
    rate with no value applying in the window is left off with a note. A
    spread is drawn from the value in effect at the window's start
    (``rates.in_window``). Where ``steps_until`` is set, the part up to it is
    drawn as steps and the rest as a line in the same colour, the last month's
    level held on to the rest's first day (``_held_to_the_days``), as the Canadian
    yields are. A spread's daily line (the rest, or the whole without
    ``steps_until``) is broken where either of its yields has a gap, as the
    yields' own lines are (``_broken_at_gaps``). A spread's stretches below zero (an inverted curve) are
    shaded between it and zero, in its colour, unless ``shade_inversions`` is False (the comparison chart's
    spreads, batch 54.5 (b), whose 0 line takes the shading's place). A curve with ``color_of`` (a
    mortgage) takes the colour of that yield's line among ``yield_lines``
    when it is drawn, so the two match whatever colour the yield was given.
    A band (``RateCurve.upper``, the U.S. target range) gets its upper
    limits drawn and the space between shaded (``_add_band``), and its
    legend entry shows the band (``_BandKey``). The legend
    names the parts of a joined curve the window shows (``rates.legend_label``).
    Each part is marked for Export chart under that name; a band's as its
    lower limit, its upper limits another curve (``export.mark_series``);
    and for the hover read-out, a spread's values in points as its end label
    writes them, the others' in percent (``hover.mark``). A change drawn from
    its bank's announcement (``RateCurve.announced``, batch 32) is a piece of
    its own from that day, its riser with it, read out as "2.50% (announced)".
    """
    yield_colours = {line.get_label(): line.get_color() for line in yield_lines}
    drawn: list[tuple[Line2D, RateCurve]] = []
    for curve in rates:
        # Daily values (batch 42.2): a smooth curve (inflation) filled in
        # between its months' middles, drawn straight and read day by day.
        kind = SERIES_KINDS.get(curve.key)
        filled = config.daily and kind is not None and kind.filled_in
        if filled:
            values = filled_through(curve.values, curve.key, config)
        else:
            values = in_window(curve.values, config) if curve.holds is None else held_steps(curve, config)
        if values.empty:
            before = curve.values.loc[curve.values.index < config.start]
            if curve.holds is not None and not before.empty:
                print(f"  Note: {curve.label}: no value applies in the window; its last before it is "
                      f"{format_yield(before.iloc[-1])} on {before.index[-1]:%Y-%m-%d}; not drawn.")
            continue
        style = curve.style
        if filled:
            style = {key: value for key, value in style.items() if key != "drawstyle"}
        if curve.color_of is not None and f"{curve.color_of} Yield" in yield_colours:
            style = style | {"color": yield_colours[f"{curve.color_of} Yield"]}
        reading = _reading(curve)
        # The read-out's change (batch 44): a rate set by announcement gives its last change, looked up in its whole
        # series, so a stretch from the chart's start gives the change before the window.
        set_rate = _set_by_announcement(curve)
        history = curve.values if set_rate else None
        # Inflation carried on to today (batch 43.1): its figures, then the projection, faint.
        projection = None if curve.projected is None else _apart_projected(curve, config, filled)
        if curve.projected is not None and projection is None:
            curve = replace(curve, projected=None)  # none of the projection in the window: drawn as published
        if curve.announced is not None:
            published, announced = _apart_at(values, curve.announced)
            parts = [(published, style, reading, False), (announced, style, _announced_reading, False)]
        elif projection is not None:
            faint = {key: value for key, value in style.items() if key != "drawstyle"} | {"alpha": config.setting("projection-strength")}
            parts = [(projection[0], style, reading, False), (projection[1], faint, _projected_reading(reading), True)]
        elif curve.steps_until is None:
            parts = [(_broken_at_gaps(values) if curve.spread else values, style, reading, False)]
        else:
            monthly = values.loc[values.index <= curve.steps_until]
            if curve.months_broken:
                monthly = _broken_at_missing_months(monthly)
            daily = values.loc[values.index > curve.steps_until]
            parts = [(_held_to_the_days(monthly, daily), style | _MONTHLY_YIELD, reading, False),
                     (_broken_at_gaps(daily) if curve.spread else daily, style, reading, False)]
        name = legend_label(curve, config)
        exported = f"{name}, lower limit" if curve.upper is not None else name
        first: Line2D | None = None
        for part, part_style, part_reading, projected in parts:
            if part.empty:
                continue
            # The second part in the first's colour, and only the first in the legend.
            colour = {} if first is None else {"color": first.get_color()}
            label = name if first is None else "_nolegend_"
            (drawn_line,) = ax.plot(part.index, part.to_numpy(), label=label, **(part_style | colour))
            mark_series(drawn_line, exported, YIELD_AXIS)
            # A spread runs on to the day's quotes, as the yields it is taken from do; a projection is read day by day.
            mark_reading(drawn_line, part_reading, quoted=curve.spread, daily=filled and not projected, projected=projected,
                         set_rate=set_rate, history=history)
            if part.attrs.get(_HELD_ATTR):
                mark_held_end(drawn_line)
            quote_stretch.mark(drawn_line, curve.quoted_after)
            first = first or drawn_line
            setattr(first, _LAST_PIECE_ATTR, drawn_line)  # where its end label starts (``last_piece``)
            if curve.spread and shade_inversions:
                as_steps = part_style.get("drawstyle") == "steps-post"
                ax.fill_between(
                    part.index, part.to_numpy(), 0.0, where=part.to_numpy() < 0, interpolate=not as_steps,
                    step="post" if as_steps else None, color=drawn_line.get_color(), alpha=config.setting("inversion-strength"),
                    linewidth=0, label="_nolegend_",
                )
        if first is not None and curve.upper is not None:
            if _add_band(ax, curve, values, config, style | {"color": first.get_color()}, f"{name}, upper limit"):
                setattr(first, _BAND_ATTR, config.setting("range-strength"))  # its legend entry shows the band (yield_axis_legend)
        if first is not None:
            drawn.append((first, curve))
    return drawn


def _apart_at(values: pd.Series, first: pd.Timestamp) -> tuple[pd.Series, pd.Series]:
    """``values``, a rate's drawn steps (``rates.held_steps``), as the stretch before ``first`` and the stretch from it.

    Each is drawn to where the other begins: the earlier held to the later's
    first point, and the riser there drawn with the later (it starts from the
    earlier's last value), so the two draw what the whole did.
    """
    before = values.loc[values.index < first]
    after = values.loc[values.index >= first]
    if before.empty or after.empty:
        return before, after
    held = pd.Series([before.iloc[-1]], index=pd.DatetimeIndex([after.index[0]]))
    return pd.concat([before, held]), pd.concat([held, after])


def _apart_projected(curve: RateCurve, config: PlotConfig, filled: bool) -> tuple[pd.Series, pd.Series] | None:
    """The points that draw a curve carried on to today (``RateCurve.projected``, batch 43.1): its figures', and its projection's; None where the projection falls outside the window.

    The figures are drawn as ever (``filled_through`` with Daily values,
    ``held_steps`` without), to the point where the last one's line ends (its
    month's middle filled in, its month's last instant in steps:
    ``rates.projection_start``), and the projection goes on from there in the
    same form, through each projected month to the End
    (``rates.projection_points``). A curve lacking the index's last month
    (the U.S.' 2026-10) is drawn whole, its projection a run of its own.
    """
    start = curve.projected
    form = "middles" if filled else "steps"
    observed = curve.values.loc[curve.values.index <= start]
    if filled:
        points = filled_through(observed, curve.key, config)
    else:
        points = held_steps(replace(curve, values=observed, holds=curve.holds.loc[observed.index], projected=None), config)
    last = None
    if start in observed.index:
        last = (projection_start(start, form), float(observed.loc[start]))
        points = points.loc[points.index <= last[0]]
    projection = projection_points(last, curve.values.loc[curve.values.index > start], config, form=form)
    return None if projection.empty else (points, projection)


def _projected_reading(reading: ValueFormatter) -> ValueFormatter:
    """How the read-out and an end label write a projected value: "≈" before it (``config.PROJECTION_LABEL_PREFIX``)."""
    return lambda value: PROJECTION_LABEL_PREFIX + reading(value)


def _set_by_announcement(curve: RateCurve) -> bool:
    """Whether ``curve`` is a rate set by announcement (``config.SET_BY_ANNOUNCEMENT``: a policy rate, a prime rate, a tracker), as its holds say.

    Its values hold until the next (``rates.HELD``) where it is: the U.S.
    policy rate's monthly averages before its target (1982-09) are a part
    of it, so any held value makes the curve one.
    """
    return curve.holds is not None and bool((curve.holds == HELD).any())


def _announced_reading(value: float) -> str:
    """How the read-out writes a rate drawn from its bank's announcement (batch 32): "2.50% (announced)"."""
    return f"{format_yield(value)} (announced)"


def _add_band(ax: Axes, curve: RateCurve, lower: pd.Series, config: PlotConfig, style: dict, exported: str) -> bool:
    """Draw a band's upper limits as a step line in ``style`` and shade it (batch 9.1, the U.S. target range).

    ``lower`` is the curve as drawn (``rates.held_steps``); the upper limits
    are stepped on the same dates. The upper line is drawn only where the two
    differ, and from the point before each such stretch, so it leaves the
    lower line where the band begins; where they are equal (a single target)
    the shading has no height. Neither is in the legend; the lower line's
    entry shows the band instead (``_BandKey``). The upper line is marked for
    Export chart as ``exported`` (``export.mark_series``). A change drawn
    from the bank's announcement (``RateCurve.announced``, 32.7) parts the
    upper line as the lower is parted, read out as "4.25% (announced)".
    Returns whether any band was drawn: none in a window of single targets
    only.
    """
    upper = held_steps(curve, config, curve.upper)
    apart = ((upper - lower).abs() > 1e-9).to_numpy()  # NaN (a break) is not apart
    if not apart.any():
        return False
    edge = apart | np.append(apart[1:], False)
    drawn = upper.where(edge)
    # A change announced (batch 32.7, the U.S. range): its upper limits a piece of their own, read out as announced.
    pieces = [(drawn, format_yield)] if curve.announced is None else list(zip(_apart_at(drawn, curve.announced), (format_yield, _announced_reading)))
    for piece, reading in pieces:
        if piece.empty:
            continue
        (line,) = ax.plot(piece.index, piece.to_numpy(), label="_nolegend_", **style)
        mark_series(line, exported, YIELD_AXIS)
        mark_reading(line, reading, set_rate=_set_by_announcement(curve), history=curve.upper)
    ax.fill_between(
        upper.index, lower.to_numpy(), upper.to_numpy(), step="post", color=style["color"], alpha=config.setting("range-strength"),
        linewidth=0, label="_nolegend_",
    )
    return True


# A rate curve drawn with its band (``_add_band``): its first line carries
# this attribute, how strongly the band is drawn, and its legend entry is a ``_BandKey``.
_BAND_ATTR = "_ratesplot_band"
# A rate curve drawn in pieces (``add_rate_lines``): its first line, the
# legend's, carries its last piece, where its end label (-l) starts.
_LAST_PIECE_ATTR = "_ratesplot_last_piece"


def last_piece(line: Line2D) -> Line2D:
    """The last piece of the rate curve whose legend line is ``line`` (``add_rate_lines``): ``line`` itself if it is drawn whole.

    The end label (-l) reads the curve's end from it (``endlabels``, which
    takes in the curve's other pieces after it). Found 2026-10-29 by Terry:
    on Canada's chart ending the day its new target took effect, the
    announced piece's riser and the published piece's last point were on
    the same date, the published piece won the tie, and the label at the
    riser's foot read 2.25 where the line rose to 2.50. A tie is not given
    to the later piece in general: a band's upper limits are hidden pieces
    in the same colour, which end on the same date as its lower.
    """
    return getattr(line, _LAST_PIECE_ATTR, line)


class _BandKey(Line2D):
    """A band's legend entry (batch 24.4): its lower line's look, drawn by ``_BandKeyHandler``.

    Terry, 2026-10-24 (decision 58): the target range's entry "shows the band
    as the chart draws it, the shaded range with the line along its floor,
    not a plain line". Made from the drawn line after the line widths are
    scaled, so the floor matches the chart's line.
    """

    @classmethod
    def like(cls, line: Line2D) -> "_BandKey":
        key = cls([], [])
        key.update_from(line)  # colour, width, dashes and the label
        setattr(key, _BAND_ATTR, getattr(line, _BAND_ATTR))
        return key


class _BandKeyHandler(HandlerBase):
    """Draws a ``_BandKey`` in its legend sample: the shading at the chart's alpha, the line along its floor."""

    def create_artists(self, legend, orig_handle, xdescent, ydescent, width, height, fontsize, trans):
        left, bottom = -xdescent, -ydescent
        shading = Rectangle(
            (left, bottom), width, height, facecolor=orig_handle.get_color(), alpha=getattr(orig_handle, _BAND_ATTR), linewidth=0,
            transform=trans,
        )
        floor = Line2D([left, left + width], [bottom, bottom])
        floor.update_from(orig_handle)
        floor.set_drawstyle("default")  # the chart's steps, a straight stroke here
        floor.set_transform(trans)
        return [shading, floor]


# Matplotlib finds a legend entry's handler by its type, so every legend draws
# a _BandKey this way; no other kind of entry is affected.
Legend.update_default_handler_map({_BandKey: _BandKeyHandler()})


def _reading(curve: RateCurve) -> ValueFormatter:
    """Return how a rate curve's value is written, in its end label and the read-out: a spread in points, inflation to a tenth (batch 13.1), any other as a yield."""
    if curve.spread:
        return format_spread
    return format_inflation if curve.key == INFLATION_KEY else format_yield


def _end_label_format(curve: RateCurve, config: PlotConfig) -> ValueFormatter:
    """Return how a rate curve's end label (-l) writes its last value: a spread in points, a band as its range ("3.75–4.00%").

    The label stands at the band's lower limit, the end of its legend line.
    A curve carried on to today (inflation, batch 43.1) ends in its
    projection: "≈" before the value.
    """
    if curve.projected is not None:
        return _projected_reading(_reading(curve))
    if curve.upper is None or curve.spread:
        return _reading(curve)
    upper = held_steps(curve, config, curve.upper).dropna()
    lower = held_steps(curve, config).dropna()
    if not upper.empty and abs(upper.iloc[-1] - lower.iloc[-1]) > 1e-9:
        top = float(upper.iloc[-1])
        return lambda value: f"{format_yield(value).removesuffix('%')}–{format_yield(top)}"
    return format_yield


def yield_axis_legend(yield_lines: list[Line2D], rate_lines: list[tuple[Line2D, RateCurve]], key: str) -> list[Line2D]:
    """Return the yield axis's legend entries on nation ``key``'s chart: the mortgages, the yields longest term first, the policy rate, inflation, the spreads.

    Batch 17.2 (Terry, 2026-10-15): the longer terms higher in the legend,
    "sorting downward to the shorter terms. Most of the time, this would echo
    the vertical placement of the curves in the plot". The mortgages likewise
    (``config.MORTGAGE_LEGEND_ORDER``), and first since batch 52.3 (Terry,
    2026-12-08: "put them higher-up in the legend than the other rates,
    since they typically are higher in the plotted time series"): above
    the yields too, which they run above. The spreads keep their order, since
    each one's colour goes by its place (``rates.yield_spreads``). Only the
    legend is ordered: the lines are drawn as before, so where they cross,
    the same one is on top. A curve drawn with its band (the U.S. target
    range) is entered as the band (``_BandKey``, batch 24.4).
    """
    # The real yields after the nominal ones, which they run below (batch 13.3); the made-up real rates after them
    # (batch 51.4 (b)), the target's and then later inflation's (51.6).
    terms = (
        *reversed(NOMINAL_YIELD_TERMS), *reversed(REAL_YIELD_TERMS), *reversed(LESS_TARGET_TERMS), *reversed(LESS_LATER_TERMS)
    )
    # By the name without what it says in brackets, which goes by the window (``config.YIELD_WORDS``).
    plain = lambda name: name.partition(" (")[0]  # noqa: E731
    longest_first = {plain(yield_label(YIELD_TERMS[term], key)): rank for rank, term in enumerate(terms)}
    yields = sorted(yield_lines, key=lambda line: longest_first.get(plain(line.get_label()), len(longest_first)))

    def place(item: tuple[Line2D, RateCurve]) -> tuple[int, int]:
        key = item[1].key
        if key.startswith("mortgage_"):
            return 1, MORTGAGE_LEGEND_ORDER.index(key.removeprefix("mortgage_"))
        if key.startswith("policy"):
            return 0, int(key == "policy_market")  # the target, then the market rate (batch 9.1)
        if key == INFLATION_KEY:
            return 0, 2  # after the policy rates, as its box follows theirs (batch 13.1)
        return 2, 0

    entries = [(_BandKey.like(line) if getattr(line, _BAND_ATTR, False) else line, curve) for line, curve in sorted(rate_lines, key=place)]
    mortgages = [entry for entry, curve in entries if curve.key.startswith("mortgage_")]
    return mortgages + yields + [entry for entry, curve in entries if not curve.key.startswith("mortgage_")]


def drawn_date_span(axes: Iterable[Axes]) -> tuple[pd.Timestamp, pd.Timestamp] | None:
    """Return the first and last dates at which any line on ``axes`` has a value, or None if none does.

    This is the span the subtitle names. It can be narrower than the axis
    (``--start``/``--end``), which is kept as requested: e.g. ``-s:1900`` on
    a series that begins in 1919 shows 1900 onwards but reports 1919.
    """
    first, last = math.inf, -math.inf
    for ax in axes:
        for line in ax.get_lines():
            xy = np.asarray(line.get_xydata(), dtype=float)  # dates already converted to numbers
            xy = xy[np.isfinite(xy).all(axis=1)]
            if len(xy):
                first, last = min(first, xy[:, 0].min()), max(last, xy[:, 0].max())
    if first > last:
        return None
    return tuple(pd.Timestamp(mdates.num2date(value).replace(tzinfo=None)).normalize() for value in (first, last))


def mark_quote_time(figure: Figure, quote_time: pd.Timestamp, zone: str | None) -> None:
    """Record for the hover read-out when ``figure``'s intraday quotes were taken: their day (Toronto's, as they are dated) and their time in ``zone``, as the subtitle writes it."""
    mark_quote(figure, quote_time, quote_time_text(quote_time, quote_time.tz_localize(None).normalize(), zone))


# ---------------------------------------------------------------------------
# Chart assembly
# ---------------------------------------------------------------------------


def draw_country(
    ax_yield: Axes,
    yields: pd.DataFrame,
    macro: pd.DataFrame,
    rates: list[RateCurve],
    config: PlotConfig,
    metadata: CountryMetadata,
    draw_yield_lines: YieldLineDrawer,
) -> None:
    """Draw one country's complete chart (lines, axes, title, legend) onto ``ax_yield``'s figure.

    Works on any figure: a pyplot one (``plot_country``) or a bare Agg one
    (``build_figure``), so the window and the GUI draw identical charts.
    """
    quote_time = yields.attrs.get(QUOTE_TIME_ATTR)  # --cur: when the day's quotes were taken, if any
    priced = nation_by_key(metadata.key).priced  # a commodity's chart (54.14) or a share-price index's (batch 57): its price alone
    projected = projections_drawn(macro)  # --projections: {column: date its data end}
    # A chart in the master currency (batch 30): its amounts written with the
    # master's symbol, on the axis, the end labels and the hover read-out;
    # the figure says which currency, for Export chart and a zoom's limits.
    if config.master_conversion is not None:
        metadata = replace(metadata, currency_prefix=config.master_conversion.symbol)
    mark_amounts_currency(ax_yield.figure, None if config.master_conversion is None else config.master_conversion.currency)
    # At constant prices (batch 13.2) the month the amounts are in, known
    # once the index is read (``measures.in_constant_prices``): it words the
    # axis label and the title, and the figure says it for Export chart.
    if config.constant_prices:
        config = replace(config, price_base=macro.attrs.get(PRICE_BASE_ATTR), own_prices=macro.attrs.get(OWN_PRICES_ATTR, False))
    mark_price_base(ax_yield.figure, config.price_base)
    # Under --ttm (batch 54.17) every line is drawn from a year before Start, then made its change (``_as_ttm_changes``).
    window, config = config, from_a_year_before(config)
    if config.ttm:
        print(f"  TTM % change: each curve's change over the twelve months to each date, read from {config.start:%Y-%m-%d}, a year before Start.")
        if nation_by_key(metadata.key).company:  # whose quarter of a year before may have ended some days sooner (14.1)
            config = replace(config, start=config.start - pd.Timedelta(days=SAME_QUARTER_DAYS))
    yield_lines = draw_yield_lines(ax_yield, yields, config)
    # Policy and mortgage rates and spreads (ratesplot.rates): on the yield
    # axis, listed with the yields. A spread's change below 0 is no inversion, so none is shaded.
    stop_if_left_behind()  # between a chart's slow steps, and within them (``regression``, ``legend``): it ends once other choices are drawn (54.39)
    rate_lines = add_rate_lines(ax_yield, rates, config, yield_lines, shade_inversions=not config.ttm)

    stop_if_left_behind()
    ax_macro = ax_yield.twinx()
    macro_in_range = filter_to_date_range(macro, DATE_COLUMN, config)
    right_changes = _ChangeAxes(ax_yield, ax_macro, config, metadata) if config.ttm else None
    macro_lines: list[Line2D] = []
    macro_keys_drawn: list[str] = []
    macro_columns_drawn: list[str] = []
    # How a right-axis value is written, as its tick labels write them:
    # dollars, or percent of GDP under -r (the end labels, the hover read-out).
    macro_format = format_percent if config.in_percent else partial(format_currency, prefix=metadata.currency_prefix)
    # The aggregate debt's column is missing only when its source failed; in
    # a window before it begins (the UK's to 1900) it is there, empty.
    aggregate_debt = metadata.debt_column in macro.columns
    for style_key, enabled, column, label in metadata.macro_specs(config, aggregate_debt=aggregate_debt):
        if not enabled or not _has_values(macro_in_range, column):
            continue
        line = add_macro_line(
            ax_macro if right_changes is None else right_changes.axes_of(right_changes.unit_of(style_key)),
            macro_in_range,
            enabled=enabled,
            column=column,
            label=label,
            style=macro_style(metadata, style_key),
            value_format=macro_format,
            strength=config.setting("projection-strength"),
            projected_from=projected.get(column),
            filled=config.daily and SERIES_KINDS[style_key].filled_in,
            # A change in the read-out (batch 44): in the amounts' currency, with its percentage; under -r in bp or pp.
            amount=None if config.in_percent else macro_format,
        )
        if line is not None:
            macro_lines.append(line)
            macro_keys_drawn.append(style_key)
            macro_columns_drawn.append(column)
    payments_filled = config.daily and SERIES_KINDS["payments_credits"].filled_in
    shading: tuple[str, ...] = ()  # the colours the gap between the balance of payments' curves has
    if right_changes is None:
        shading = _shade_payments_gap(ax_macro, macro_in_range, macro_columns_drawn, projected, config.setting("payments-strength"), filled=payments_filled)
    elif all(column in macro_columns_drawn for column in PAYMENTS_COLUMNS):
        # Their balance as a curve, not a shading (54.46; Terry, 2026-12-24: "a separate curve for the difference": the shading
        # stands in for a balance on "the log axis that can never go through zero. The TTM % doesn't have that issue"). As the
        # pair is drawn and measured, faint from the earlier of its two curves' last data; made its change with the rest below.
        balance = macro_in_range[[DATE_COLUMN]].assign(**{PAYMENTS_BALANCE_COLUMN: macro_in_range[PAYMENTS_COLUMNS[0]] - macro_in_range[PAYMENTS_COLUMNS[1]]})
        ends = [projected[column] for column in PAYMENTS_COLUMNS if column in projected]
        if ends:
            projected = projected | {PAYMENTS_BALANCE_COLUMN: min(ends)}
        line = add_macro_line(
            right_changes.axes_of(right_changes.unit_of("payments_balance")),
            balance,
            enabled=True,
            column=PAYMENTS_BALANCE_COLUMN,
            label=payments_balance_label(config),
            style=MACRO_PLOT_STYLES["payments_balance"],
            value_format=macro_format,
            strength=config.setting("projection-strength"),
            projected_from=projected.get(PAYMENTS_BALANCE_COLUMN),
            filled=payments_filled,
            amount=None if config.in_percent else macro_format,
        )
        if line is not None:
            macro_lines.append(line)
            macro_keys_drawn.append("payments_balance")
            macro_columns_drawn.append(PAYMENTS_BALANCE_COLUMN)

    # The extra axes' curves (``ExtraCurve``; two kinds at most, nearest the
    # chart first, batch 14.1): the first takes the right axis when no curve of
    # it is chosen, and every other an axis of its own outside it, but for a
    # curve of a group already drawn, which shares its axis (--fx's currencies,
    # 14.2); each drawn the same either way, and under every measure (never divided).
    drawn_extras: list[_DrawnExtra] = []
    group_axes: dict[str, ExtraAxis] = {}
    for extra in macro.attrs.get(EXTRA_CURVES_ATTR, ()):
        # Daily values (batch 42.2) and a projection to today (43.1): ``extra_points``.
        extra_frame = pd.DataFrame({DATE_COLUMN: extra.values.index, extra.label: extra.values.to_numpy()})  # its figures, --reg's
        extra_in_range, extra_from = extra_points(extra, config)
        shared = group_axes.get(extra.axis_group) if extra.axis_group is not None else None
        right_free = not config.has_macro_series and all(drawn.axis.axes is not ax_macro for drawn in drawn_extras)
        if right_changes is not None:
            if not _has_values(extra_in_range, extra.label):
                continue
            ax_extra = right_changes.axes_of(_ChangeAxes.PERCENT)  # its changes in per cent, as the amounts' are
        else:
            # On a linear axis (a company's earnings, 14.1) the left one, which nothing else has on such a chart, once the right one is taken.
            ax_extra = shared.axes if shared is not None else ax_macro if right_free else ax_yield if extra.linear else ax_yield.twinx()
        extra_line = add_macro_line(
            ax_extra,
            extra_in_range,
            enabled=True,
            column=extra.label,
            label=extra.label,
            style=extra.style,
            value_format=extra.value_format,
            strength=config.setting("projection-strength"),
            projected_from=extra_from,
            axis=extra.export_axis,
            filled=config.daily and SERIES_KINDS[extra.kind].filled_in,
            # A change in the read-out (batch 44): a count or an index's points, to three figures as the amounts
            # are written ("+512K", "+1.96", "+0.0323"), with its percentage.
            amount=format_population,
        )
        if extra_line is not None:
            draw_join(ax_extra, extra, config)
            if extra.figures_alone:
                mark_figures_alone(extra_line)
            limits = (config.macro_bottom, config.macro_top) if priced and ax_extra is ax_macro else (None, None)  # its own Bottom and Top (54.14)
            axis = shared if shared is not None else ExtraAxis(ax_extra, extra.axis_label, extra.tick_format, limits=limits, linear=extra.linear)
            if extra.axis_group is not None:
                group_axes[extra.axis_group] = axis
            drawn_extras.append(_DrawnExtra(extra, extra_line, axis, extra_from, extra_frame))
        elif ax_extra not in (ax_macro, ax_yield) and shared is None:
            ax_extra.remove()  # nothing of the curve in the window
    if priced and nation_by_key(metadata.key).company and right_changes is None:
        drawn_extras = _with_limits_that_hold(drawn_extras, ax_macro)
    # Each axis once, nearest the chart first.
    extra_axes = list({id(drawn.axis.axes): drawn.axis for drawn in drawn_extras}.values())
    # --ttm (batch 54.17): every curve made its change, cut at Start; what is left of each, on the axes of the changes'
    # units, takes the place of what was drawn.
    config = window
    for line in (line for axis in ax_yield.figure.axes for line in axis.get_lines()):
        if (series_of(line) or ("", ""))[1] == MACRO_AXIS:
            mark_converted(line, config.master_conversion)
    axes_config = config
    changed: _Changed | None = None
    if right_changes is not None:
        spreads = {legend_label(curve, config) for _line, curve in rate_lines if curve.spread}
        changed = _as_ttm_changes(ax_yield, right_changes, spreads, config.start)
        yield_lines = [line for line in map(changed.left_of, yield_lines) if line is not None]
        rate_lines = [(line, curve) for line, curve in ((changed.left_of(line), curve) for line, curve in rate_lines) if line is not None]
        amounts = [(line, *named) for line, *named in zip(map(changed.left_of, macro_lines), macro_keys_drawn, macro_columns_drawn) if line is not None]
        macro_lines, macro_keys_drawn, macro_columns_drawn = ([amount[place] for amount in amounts] for place in range(3))
        drawn_extras = [drawn._replace(line=line) for drawn, line in ((drawn, changed.left_of(drawn.line)) for drawn in drawn_extras) if line is not None]
        # Large percentages as multiples (54.41), which take the right axis: the lines may change axes here.
        changed = _with_multiples(right_changes, changed, [*zip(macro_keys_drawn, macro_lines), *((drawn.curve.kind, drawn.line) for drawn in drawn_extras)], config)
        amounts_drawn = [line for line, key in zip(macro_lines, macro_keys_drawn) if key not in _PAYMENTS_CURVES]
        extra_axes = right_changes.drawn(amounts_drawn)
        axis_of = {id(axis.axes): axis for axis in extra_axes}  # a curve in per cent on the left axis, beside multiples, is on none of these
        drawn_extras = [drawn._replace(axis=axis_of.get(id(drawn.line.axes), drawn.axis)) for drawn in drawn_extras]
        # The right side is all changes, each unit's axis one of ``extra_axes``; no amounts' log axis is made.
        axes_config = replace(config, include_debt=False, include_gdp=False, include_interest=False, include_listed=False, payments=False)
        if any(line.axes is ax_yield for line in macro_lines + [drawn.line for drawn in drawn_extras]):
            axes_config = replace(axes_config, include_yield=True, yield_terms=("10y",))  # the left axis has curves of its own, whatever is chosen on it
        mark_dates_only(ax_yield.figure)  # a zoom moves the dates alone: Min, Max, Top and Bottom are the curves' own
    quote_stretch.join(ax_yield.get_lines())  # now that each line is what the chart shows
    quote_stretch.readable_ends(ax_yield.get_lines())
    outer_axes = [axis.axes for axis in extra_axes if axis.axes not in (ax_macro, ax_yield)]
    extra_lines = [drawn.line for drawn in drawn_extras]
    for line in extra_lines:
        show_alone(line)

    # A break in the inflation curve says why, in the message log (batch 40.3).
    price_index = next((drawn.curve for drawn in drawn_extras if drawn.curve.kind == "price_index"), None)
    index_note = no_index_note(
        metadata.key,
        config.start,
        config.end,
        next((curve.values for curve in rates if curve.key == INFLATION_KEY), None),
        price_index.values if price_index is not None and config.draws_price_index else None,
    )
    if index_note is not None:
        print(f"  Note: {index_note}.")

    stop_if_left_behind()
    # The left axis says "Spread" when one is drawn.
    left_label = SPREAD_AXIS_LABEL if any(curve.spread for _line, curve in rate_lines) else None
    right_lines = macro_lines + extra_lines
    if changed is not None:
        in_percent_left = [line for line in right_lines if line.axes is ax_yield and changed.change_of(line) is IN_PERCENT]
        left_label = right_changes.left_label(bool(in_percent_left), any(line in amounts_drawn for line in in_percent_left))
    apply_axes_formatting(ax_yield, ax_macro, axes_config, metadata, left_label, extra_axes)
    if outer_axes:
        _place_outside(outer_axes, ax_macro, config)
    _colour_lone_axes(
        [(axes, [line for line in right_lines if line.axes is axes]) for axes in (ax_macro, *outer_axes)],
        len(yield_lines) + len(rate_lines) + len(macro_lines) + len(extra_lines),
        None if config.has_left_axis_series or any(line.axes is ax_yield for line in right_lines) else ax_yield,
    )
    for drawn in drawn_extras:
        if drawn.curve.linear and changed is None and drawn.line.axes is ax_yield:
            colour_axis(ax_yield, drawn.line.get_color(), left=True)  # its own there, as a right axis of one series is its (14.1)
    warn_macro_limits_coverage(macro_in_range, macro_columns_drawn, config)
    # --reg: each right-axis curve fitted by straight pieces on its log axis,
    # drawn now that the axis limits (which set the tolerance) are known; their
    # rate labels wait for the final layout (ratesplot.regression).
    rate_labels: list[RateLabel] = []
    if config.regression and changed is not None:
        print("  Note: --reg draws no segments on the TTM changes.")
    elif config.regression:
        rate_labels = add_regression_segments(ax_macro, macro, zip(macro_lines, macro_columns_drawn), projected, config)
        for drawn in drawn_extras:
            if drawn.curve.estimated:
                continue
            if drawn.curve.linear:
                print(f"  Note: no segments are fitted to {drawn.curve.label}, which can fall below zero and stands on a linear axis.")
                continue
            # On its own axis, whose height gives its tolerance (batch 13.4); its figures alone, not its projection.
            extra_projected = {} if drawn.curve.projected_from is None else {drawn.curve.label: drawn.curve.projected_from}
            rate_labels += add_regression_segments(drawn.axis.axes, drawn.frame, [(drawn.line, drawn.curve.label)], extra_projected, config)
    # -l: every drawn curve gets its last value at its end, written as its
    # axis writes values: yields in percent, right-axis curves as the tick
    # labels there (dollars, or percent of GDP under -r); a projected value
    # (--projections) reads "≈".
    end_labels: list[tuple[Line2D, ValueFormatter]] = []
    if config.end_labels:
        end_labels = [(line, format_yield) for line in yield_lines] + [
            (last_piece(line), _end_label_format(curve, config)) for line, curve in rate_lines
        ] + [
            (line, (lambda value, fmt=macro_format: PROJECTION_LABEL_PREFIX + fmt(value)) if column in projected else macro_format)
            for line, key, column in zip(macro_lines, macro_keys_drawn, macro_columns_drawn)
            if HANDED_OVER_TO.get(key) not in macro_keys_drawn
        ] + [
            (drawn.line, drawn.curve.value_format if drawn.drawn_from is None else _projected_reading(drawn.curve.value_format))
            for drawn in drawn_extras if not _named_by_the_listed(drawn.curve, [other.curve for other in drawn_extras])
        ]
        if changed is not None:
            end_labels = [(line, change_label(formatter, changed.change_of(line))) for line, formatter in end_labels]
    # One legend entry says what the faint stretches are, a right-axis curve's, an extra axis's or inflation's (batch
    # 43.1). Made after the line widths are scaled (apply_axes_formatting), so it matches them.
    legend_macro = [line for line in right_lines if line.axes is not ax_yield]
    if (
        any(column in projected for column in macro_columns_drawn)
        or any(drawn.drawn_from is not None for drawn in drawn_extras)
        or any(curve.projected is not None for _line, curve in rate_lines)
    ):
        width = max(style["linewidth"] for style in MACRO_PLOT_STYLES.values()) * config.line_scale
        steered = set(macro.attrs.get(STEERED_ATTR, [])) & set(macro_columns_drawn)
        label = projection_label(steered, level=bool(set(macro.attrs.get(LEVEL_ATTR, [])) & set(macro_columns_drawn)),
                                 beside_market=metadata.market_debt_column in macro_columns_drawn,
                                 alone=steered == {column for column in macro_columns_drawn if column in projected}
                                 and all(drawn.drawn_from is None for drawn in drawn_extras) and all(curve.projected is None for _line, curve in rate_lines))
        legend_macro.append(Line2D([], [], color=PROJECTION_KEY_COLOR, linewidth=width, alpha=config.setting("projection-strength"), label=label))
    if rate_labels:
        legend_macro.append(regression_legend_entry(config, rate_labels))
    if shading:
        pair = [line for line, key in zip(macro_lines, macro_keys_drawn) if key in _PAYMENTS_STYLES]
        _add_shading_entries(legend_macro, pair, shading, PAYMENTS_SHADING_LABELS[config.payments_items[0]], config.setting("payments-strength"))
    legend_yield = yield_axis_legend(yield_lines, rate_lines, metadata.key) + [line for line in right_lines if line.axes is ax_yield]
    if any(axis.multiples for axis in extra_axes):
        _note_axes([*legend_yield, *legend_macro], ax_yield, ax_macro, outer_axes)
    # A yield less later inflation whose term's years are not all over (batch 51.6): one entry says what the finer dots are.
    taken_at = [getattr(line, _YEARS_TO_COME_ATTR) for line in ax_yield.get_lines() if hasattr(line, _YEARS_TO_COME_ATTR)]
    if taken_at:
        legend_yield.append(Line2D([], [], color=PROJECTION_KEY_COLOR, linewidth=YIELD_LINE_STYLE["linewidth"] * config.line_scale,
                                   label=years_to_come_label(taken_at[0], nation_by_key(metadata.key).rates_area), **YEARS_TO_COME_STYLE))
    # The title names only what is on the chart, and the subtitle only the
    # dates it covers; the legend keeps yields and macro curves as separate
    # column groups. In the title the spreads come straight after the yields
    # they are taken from (Terry, 2026-10-12), then the policy and mortgage
    # rates in their drawing order (a stable sort). The title names the
    # nation by its adjective; the form with its short name ("CDN") is drawn
    # only where the first would shrink a lot (batch 22, finish_legend_and_title).
    title_parts = dict(
        yields_drawn=bool(yield_lines),
        macro_keys_drawn=macro_keys_drawn,
        config=config,
        rate_titles=[curve.title for _line, curve in sorted(rate_lines, key=lambda item: not item[1].spread)],
        extra_titles=list(dict.fromkeys(drawn.curve.title for drawn in drawn_extras)),
    )
    title = metadata.title_for(**title_parts)
    short_title = metadata.title_for(**title_parts, short=True)
    if changed is not None and changed.any:
        title, short_title = (ttm_title(each, in_percent=changed.in_percent, in_points=changed.in_points) for each in (title, short_title))
    if priced:
        currencies = [drawn.curve.currency for drawn in drawn_extras]
        if nation_by_key(metadata.key).company:
            title = short_title = company_title(metadata.title_nation, [drawn.curve for drawn in drawn_extras], config)
        elif nation_by_key(metadata.key).shares_of:
            title = short_title = shares_title(metadata, currencies, any(drawn.curve.label.endswith(SHARES_REAL_LABEL.format(label="")) for drawn in drawn_extras))
        else:
            title = short_title = commodity_title(metadata, currencies, next((drawn.curve.price_base for drawn in drawn_extras), None),
                                                  next(filter(None, (older_price_drawn(nation_by_key(metadata.key).currency, drawn.curve.values, from_a_year_before(config)) for drawn in drawn_extras)), ""))
        if changed is not None and changed.any:
            title = short_title = ttm_title(title, in_percent=changed.in_percent, in_points=changed.in_points)
        mark_dates_only(ax_yield.figure)  # a zoom moves the dates alone
    if quote_time is not None and (yield_lines or priced):
        # The hover read-out gives a quote's time on its day, as the subtitle does.
        mark_quote_time(ax_yield.figure, quote_time, nation_by_key(metadata.key).market_timezone)
    finish_legend_and_title(
        ax_yield,
        [legend_yield, legend_macro],
        title,
        config,
        drawn_date_span((ax_yield, ax_macro) + tuple(axis.axes for axis in extra_axes)),
        end_labels,
        quote_time if yield_lines or priced else None,
        rate_labels,
        nation_by_key(metadata.key).market_timezone,
        short_title,
        (lambda: _place_outside(outer_axes, ax_macro, config)) if outer_axes else None,
    )
    note_worked_out(ax_yield.figure, config)


def _with_limits_that_hold(drawn_extras: list[_DrawnExtra], right: Axes) -> list[_DrawnExtra]:
    """A company's curves with its Top and Bottom passed over, and said, where they hold none of what its ``right`` axis shows (14.1): that is its market value, or with that unticked a share's price, and limits typed for the one would blank the other. On a log axis one not above zero is none."""
    there = [drawn for drawn in drawn_extras if drawn.axis.axes is right]
    if not there or there[0].axis.limits == (None, None):
        return drawn_extras
    given = there[0].axis.limits
    limits = given if there[0].axis.linear else tuple(None if limit is not None and limit <= 0 else limit for limit in given)
    bottom, top = (-np.inf if limits[0] is None else limits[0]), (np.inf if limits[1] is None else limits[1])
    values = np.concatenate([np.asarray(drawn.line.get_ydata(), dtype=float) for drawn in there])
    if not ((values >= bottom) & (values <= top)).any():
        limits = (None, None)
    if limits != given:
        print(f"  Note: Top or Bottom is passed over: the right axis shows {there[0].axis.label}, and nothing of it is within them.")
    return [drawn._replace(axis=drawn.axis._replace(limits=limits)) if drawn.axis.axes is right else drawn for drawn in drawn_extras]


def _has_values(data: pd.DataFrame, column: str) -> bool:
    """Whether ``column`` of ``data`` has a value to draw (``add_macro_line`` draws none without)."""
    return not data.empty and column in data.columns and bool(data[column].notna().any())


# The balance of payments' two curves, by their styles' keys (``config.MACRO_PLOT_STYLES``).
_PAYMENTS_STYLES = ("payments_credits", "payments_debits")
# With their balance, a curve among the TTM changes (54.46): those whose changes are in their currency.
_PAYMENTS_CURVES = (*_PAYMENTS_STYLES, "payments_balance")


class _ChangeAxes:
    """The right side of a nation's chart of TTM changes (--ttm, batch 54.17): a linear axis for each unit the changes are in, the first drawn on the right axis, any other on an axis of its own outside it.

    In per cent, debt, GDP, interest, the price index, the population and the
    exchange rates, on one axis, so that their rates of growth are read
    against each other; in percentage points, the amounts as % of GDP; in
    their currency, the balance of payments' two curves and their balance
    (Terry, 2026-12-18, 54.17; the balance a curve since 54.46). Where a kind
    of those in per cent goes far, its curves are drawn as multiples, on the
    right axis, and the others' axis is the left one, or with rates there one
    of its own next outside the right one (54.41, ``give_right_to_multiples``).
    """

    PERCENT, POINTS, AMOUNT, MULTIPLES = "percent", "points", "amount", "multiples"

    def __init__(self, ax_yield: Axes, ax_macro: Axes, config: PlotConfig, metadata: CountryMetadata) -> None:
        self._ax_yield, self._ax_macro, self._config = ax_yield, ax_macro, config
        self._axes: dict[str, Axes] = {}
        self._metadata = metadata
        amount_format = partial(format_currency, prefix=metadata.currency_prefix)
        self._changes = {self.PERCENT: IN_PERCENT, self.POINTS: IN_POINTS, self.AMOUNT: in_its_unit(amount_format, amount=True)}
        formats = {self.PERCENT: format_percent, self.POINTS: format_index_tick, self.AMOUNT: amount_format, self.MULTIPLES: format_multiple}
        # A true minus, as matplotlib writes the left axis's.
        self._tick_formats = {unit: lambda value, write=write: write(value).replace("-", "−", 1) for unit, write in formats.items()}

    def unit_of(self, style_key: str) -> str:
        """The unit of an amount's changes: percentage points under -r and --own-revenue, else its currency for the balance of payments' two, per cent for any other."""
        if self._config.in_percent:
            return self.POINTS
        return self.AMOUNT if style_key in _PAYMENTS_CURVES else self.PERCENT

    def axes_of(self, unit: str) -> Axes:
        """The axis of ``unit``, made when first asked for."""
        if unit not in self._axes:
            self._axes[unit] = self._ax_yield.twinx() if self._axes else self._ax_macro
        return self._axes[unit]

    def curves(self) -> list[tuple[Axes, Change]]:
        """Each axis with how the curves on it are changed."""
        return [(axes, self._changes[unit]) for unit, axes in self._axes.items()]

    def give_right_to_multiples(self, others: Iterable[Line2D]) -> None:
        """Make the axis in per cent the axis of multiples (54.41): the right one, whichever it was; ``others``, the curves in per cent that stay in even steps, on the left where no rate is, else on an axis of their own.

        Terry, 2026-12-24: the new axis is "a logarithmic right axis (for the
        whole subset of such series, while the left percentage axis remains for
        the complementary subset that doesn't meet the qualifications)"; where
        there is none, both sides are the multiples', "unless there are other
        series that want a right axis, in which case it would just take the
        right axis, and leave the left for others". So where nothing is on the
        left, the first other unit's curves take it; any others stay on axes
        of their own outside the right one. With rates on the left, whose
        changes are in points, those in per cent do not share it: "Their own
        axis" (Terry, the same day, on two pictures; decision 270), the next
        outside the multiples'.
        """
        multiples = self._axes.pop(self.PERCENT)
        others = list(others)
        if others and self._ax_yield.get_lines():
            self._axes = {self.PERCENT: self._ax_yield.twinx()} | self._axes
            move_lines(others, self._axes[self.PERCENT])
        else:
            move_lines(others, self._ax_yield)
        if multiples is not self._ax_macro:
            inner = next(unit for unit, axes in self._axes.items() if axes is self._ax_macro)
            on_right, large = list(self._ax_macro.get_lines()), list(multiples.get_lines())
            move_lines(on_right, multiples)
            move_lines(large, self._ax_macro)
            self._axes[inner] = multiples
        if not self._ax_yield.get_lines():
            unit = next((unit for unit, axes in self._axes.items() if axes.get_lines()), None)
            if unit is not None:
                outside = self._axes[unit]
                move_lines(list(outside.get_lines()), self._ax_yield)
                outside.remove()
                self._axes[unit] = self._ax_yield
        self._axes = {self.MULTIPLES: self._ax_macro} | self._axes

    def left_label(self, percent: bool, amounts_in_percent: bool) -> str:
        """The left axis's label by what is on it: the rates' changes in percentage points, or, with no rate, others in per cent (beside multiples, 54.41)."""
        return self._label(self.PERCENT, amounts_in_percent) if percent else POINTS_AXIS_LABEL

    def drawn(self, amounts: list[Line2D]) -> list[ExtraAxis]:
        """The axes with a change left on them, nearest the chart first; one with none is taken off. ``amounts``: debt's, GDP's and interest's lines, whose axis says at what rate they are converted."""
        kept = []
        for unit, axes in self._axes.items():
            if any(series_of(line) is not None for line in axes.get_lines()):
                multiples = unit == self.MULTIPLES
                label = self._label(unit, any(line.axes is axes for line in amounts))
                kept.append(ExtraAxis(axes, label, self._tick_formats[unit], linear=not multiples, multiples=multiples))
            elif axes is self._ax_macro:
                axes.yaxis.set_visible(False)  # another unit's axis stands outside it
            else:
                axes.remove()
        return kept

    def _label(self, unit: str, amounts_in_percent: bool) -> str:
        conversion = self._config.master_conversion
        if unit == self.POINTS:
            return f"TTM change in % of {'own TTM revenue' if self._config.own_revenue else 'TTM GDP'} (percentage points)"
        if unit == self.AMOUNT:
            own = self._metadata.macro_axis_label(self._config).replace(" – Log Scale", "").replace(" (Log Scale)", "")
            return f"TTM Change in {own}"
        # A currency's own change is in the amounts' at each date's rate (54.18), and the axis says so.
        dated = f"amounts in {conversion.symbol} {conversion.rate_text}" if amounts_in_percent and conversion is not None and conversion.by_date is not None else ""
        if unit == self.MULTIPLES:
            return MULTIPLES_AXIS_LABEL.format(A_YEAR_EARLIER, f", {dated}" if dated else "")
        return f"{PERCENT_AXIS_LABEL} ({dated})" if dated else PERCENT_AXIS_LABEL


@dataclass(frozen=True)
class _Changed:
    """A nation's curves made their TTM changes (``_as_ttm_changes``): by each line drawn, what is left of its curve and how it was changed."""

    curves: dict[int, tuple[list[Line2D], Change]]  # id(line) -> its curve's pieces left, its change

    def left_of(self, line: Line2D) -> Line2D | None:
        """The piece that stands for ``line``'s curve in the legend: itself, else the first left of it, named as it was; None where the curve is gone."""
        kept, change = self.curves[id(line)]
        left = in_place_of(line, kept, change)
        if left is None:
            return None
        if left is not line:
            left.set_label(line.get_label())
        setattr(left, _LAST_PIECE_ATTR, kept[-1])
        setattr(left, _BAND_ATTR, False)  # a range is its midpoint now: a plain line in the legend
        return left

    def pieces_of(self, line: Line2D) -> list[Line2D]:
        return self.curves[id(line)][0]

    def change_of(self, line: Line2D) -> Change:
        return self.curves[id(line)][1]

    def in_multiples(self, lines: Iterable[Line2D]) -> _Changed:
        """The same changes, those of ``lines``' curves written as multiples (54.41)."""
        curves = {id(self.curves[id(line)][0]) for line in lines}
        return _Changed({key: (kept, IN_MULTIPLES if id(kept) in curves else change) for key, (kept, change) in self.curves.items()})

    @property
    def any(self) -> bool:
        return self.in_percent or self.in_points

    @property
    def in_percent(self) -> bool:
        return any(kept and not change.differs for kept, change in self.curves.values())

    @property
    def in_points(self) -> bool:
        return any(kept and change.differs for kept, change in self.curves.values())


def _as_ttm_changes(ax_yield: Axes, right: _ChangeAxes, spreads: set[str], start: pd.Timestamp) -> _Changed:
    """Make every curve drawn its change over the twelve months to each date, from ``start`` on (``changes.to_ttm_change``; batch 54.17).

    The yield axis's in percentage points, a spread's (``spreads``, by name)
    in points as it is quoted; the right side's as their axis says. A curve
    is its pieces, told by the name they are exported by, a band's two limits
    together; the bands (the U.S. target range's shading) are taken off.
    """
    curves: dict[int, tuple[list[Line2D], Change]] = {}
    for axes, axis_change in [(ax_yield, IN_POINTS), *right.curves()]:
        named: dict[str, list[Line2D]] = {}
        for line in axes.get_lines():
            named.setdefault(series_of(line)[0].removesuffix(", lower limit").removesuffix(", upper limit"), []).append(line)
        bands = list(axes.collections)
        for name, lines in named.items():
            change = in_its_unit(format_spread) if axes is ax_yield and name in spreads else axis_change
            lines = sorted((line for line in lines if len(line.get_xydata())), key=lambda line: float(np.nanmin(np.asarray(line.get_xydata(), dtype=float)[:, 0])))
            kept = to_ttm_change(lines, bands, change, start)
            bands = []
            curves |= {id(line): (kept, change) for line in lines}
    return _Changed(curves)


def _add_shading_entries(entries: list[Artist], pair: Sequence[Line2D], shading: Iterable[str], words: Mapping[str, str], strength: float) -> None:
    """Put a patch of each colour of ``shading``, drawn as strongly as on the chart, named by ``words``, in the legend's ``entries``, right after the balance of payments' curves ``pair`` (54.46)."""
    after = max(place for place, entry in enumerate(entries) if any(entry is line for line in pair)) + 1
    entries[after:after] = [
        Rectangle((0, 0), 1, 1, facecolor=PAYMENTS_SHADING[name], alpha=strength, linewidth=0, label=words[name]) for name in shading
    ]


def _kind_judged(style_key: str) -> str:
    """The kind a curve is judged with (54.41): "debt" for every debt (a level's, net, at market value), "interest" for every interest, else its own key."""
    return next((kind for kind in ("debt", "interest") if kind in style_key.split("_")), style_key)


def _with_multiples(right: _ChangeAxes, changed: _Changed, named: Iterable[tuple[str, Line2D]], config: PlotConfig) -> _Changed:
    """Draw as multiples the changes in per cent of each kind whose curves go far in the window (``changes.wants_multiples``, 54.41); how every curve is then changed.

    ``named``: each right-side curve's line with its style's or kind's key.
    Debt's curves are judged together, as are GDP's, interest's, the price
    index's, the population's and the exchange rates'. Where none goes far,
    nothing moves.
    """
    kinds: dict[str, list[Line2D]] = {}
    for style_key, line in named:
        if changed.change_of(line) is IN_PERCENT:
            kinds.setdefault(_kind_judged(style_key), []).append(line)
    large = {
        kind for kind, lines in kinds.items()
        if wants_multiples((values_in_window(changed.pieces_of(line), config.start, config.end) for line in lines), config)
    }
    if not large:
        return changed
    multiples, others = ([piece for kind, lines in kinds.items() if (kind in large) == wanted for line in lines for piece in changed.pieces_of(line)]
                         for wanted in (True, False))
    read_as_multiples(multiples)
    right.give_right_to_multiples(others)
    return changed.in_multiples(multiples)


def _note_axes(entries: Iterable[Artist], ax_yield: Axes, ax_macro: Axes, outer: Sequence[Axes]) -> None:
    """Have each curve's legend entry name its axis, on a chart of multiples with curves on another axis too (54.41); nothing where one axis has them all.

    Terry, 2026-12-24: "if a chart has both a regular percentage series and a
    'multiple of' axis on the chart at the same time, the legend should
    specify somehow which axis each legend entry takes (where there would
    otherwise be confusion)". The grey entries (a projection's) are no curve's.
    ``outer``: the axes outside the right one, nearest first; of two, the
    first is the middle one of the three on the right.
    """
    names = {id(ax_yield): "left axis", id(ax_macro): "right axis"} | {
        id(axes): "outer right axis" if place == len(outer) else "middle right axis" for place, axes in enumerate(outer, start=1)
    }
    curves = [entry for entry in entries if entry.axes is not None]
    if all(entry.axes is ax_macro for entry in curves):
        return
    for entry in curves:
        note_entry(entry, names[id(entry.axes)])


def _shade_payments_gap(
    ax: Axes, macro: pd.DataFrame, columns_drawn: list[str], projected: dict, strength: float, *, filled: bool = False
) -> tuple[str, ...]:
    """Shade the gap between the balance of payments' two curves (batch 23): light green where credits are above debits, light pink where below. The colours drawn, by their names in ``PAYMENTS_SHADING``, for the legend (54.46).

    Plan 23 (Terry, 2026-10-24): "the area between them shaded light green
    while more comes in than goes out, light pink while the reverse". In
    steps, as the curves are, behind them; to the end of their observations,
    not across a projection to today (--projections), which is drawn faint.
    Not fitted by --reg (decision 62), and not marked for Export chart or the
    hover read-out. ``filled`` (Daily values, batch
    42.2): the curves are straight between their rows, and so is the
    shading, which changes colour where they cross.
    """
    if not all(column in columns_drawn for column in PAYMENTS_COLUMNS):
        return ()
    credits_column, debits_column = PAYMENTS_COLUMNS
    observed_until = min((projected[column] for column in PAYMENTS_COLUMNS if column in projected), default=None)
    rows = macro.dropna(subset=list(PAYMENTS_COLUMNS))
    if observed_until is not None:
        rows = rows.loc[rows[DATE_COLUMN] <= observed_until]
    if rows.empty:
        return ()
    return _shade_gap(ax, rows[DATE_COLUMN].to_numpy(), rows[credits_column].to_numpy(dtype=float),
                      rows[debits_column].to_numpy(dtype=float), strength, filled=filled)


def _shade_gap(ax: Axes, x: np.ndarray, credits: np.ndarray, debits: np.ndarray, strength: float, *, filled: bool) -> tuple[str, ...]:
    """Shade the gap between ``credits`` and ``debits`` at the dates ``x`` (``_shade_payments_gap``): straight between them where ``filled``, else each held to the next. The names of the colours that show.

    A colour shows where its curve is the higher one for some time: not where
    the two only touch, nor, where values are held, on the last date alone.
    """
    lasting = slice(None) if filled and len(x) > 1 else slice(-1)
    shown = tuple(name for name, above in (("surplus", credits > debits), ("deficit", credits < debits)) if above[lasting].any())
    if filled:
        for name, where in (("surplus", credits >= debits), ("deficit", credits <= debits)):
            if where.any():
                ax.fill_between(
                    x, credits, debits, where=where, interpolate=True,
                    color=PAYMENTS_SHADING[name], alpha=strength, linewidth=0, zorder=1, label=f"_payments_{name}",
                )
        return shown
    # Each value held from its date to the next, as two points (the steps
    # written out): matplotlib's own steps with ``where`` leave out the last
    # step of each stretch, a gap wherever the sign changes.
    x = np.column_stack([x, np.append(x[1:], x[-1])]).ravel()
    credits, debits = np.repeat(credits, 2), np.repeat(debits, 2)
    for name, where in (("surplus", credits >= debits), ("deficit", credits < debits)):
        if where.any():
            ax.fill_between(
                x, credits, debits, where=where, interpolate=False,
                color=PAYMENTS_SHADING[name], alpha=strength, linewidth=0, zorder=1, label=f"_payments_{name}",
            )
    return shown


def _colour_lone_axes(right_axes: list[tuple[Axes, list[Line2D]]], curves_drawn: int, mirror: Axes | None) -> None:
    """A right axis holding one series takes that series' colour, unless it is the only series on the chart (batch 40.1).

    Terry, 2026-11-05. A series is a curve as it was drawn: its projected
    stretch and its --reg pieces are the same series, each level of government
    is one, and a curve with nothing in the chart's dates is not drawn. Debt is
    black, so an axis with debt alone looks as it did. ``mirror``: the left axis
    where it repeats the first of ``right_axes`` (nothing on the left), which
    goes with it.
    """
    if curves_drawn > 1:
        for position, (axes, lines) in enumerate(right_axes):
            if len(lines) == 1:
                colour_axis(axes, lines[0].get_color())
                if position == 0 and mirror is not None:
                    colour_axis(mirror, lines[0].get_color(), left=True)


def _place_outside(outer: Sequence[Axes], ax_macro: Axes, config: PlotConfig) -> None:
    """Set each extra axis in ``outer`` outward: the first past the right axis's tick labels and label (batch 13.4), each other past the one before it (14.1).

    By the width those take as drawn, so the scales never overlap, whatever
    the width of the amounts' labels, plus ``EXTRA_AXIS_GAP_PT``. The axis's
    own extent places its label first; a label's extent read alone is where
    it was before (measured 2026-11-03: over the ticks). An axis's extent
    is read once the one before it is placed, its spine's position setting
    where its labels are.
    """
    figure = ax_macro.figure
    renderer = figure.canvas.get_renderer()
    edge = ax_macro.get_window_extent(renderer).x1
    right = ax_macro.yaxis.get_tightbbox(renderer).x1
    for ax_extra in outer:
        width_pt = (right - edge) * 72.0 / figure.dpi
        ax_extra.spines["right"].set_position(("outward", max(width_pt, 0.0) + EXTRA_AXIS_GAP_PT * config.font_scale))
        right = ax_extra.yaxis.get_tightbbox(renderer).x1


def _kept_on_its_monitor(figure: Figure, config: PlotConfig) -> PlotConfig:
    """Show a plain window at the default size on its monitor; return the config to draw its chart with (batch 39).

    Terry, 2026-11-03, of NG_analysis's charts, "as ratesplot, but shrink any
    dimension (preserving aspect) that would blow past the monitor edge, after
    moving to the optimum corner first. Probably should ask for this change in
    ratesplot too." The default canvas on a monitor of 2160 px at 125 % needs
    2560 px (matplotlib scales the figure by the monitor's). A plain window is
    never remembered, so only its default size is in question.

    The window is shown before its chart is drawn, to see where it opens and at
    what scale, and a chart too large is drawn at the size that fits rather than
    the window made smaller afterwards: a layout is made once, for one size (in
    NG_analysis the axis label was clipped). A size given with ``-dim`` is kept as
    asked for; ``-dim`` naming the default size itself cannot be told from it.
    Only Tk's windows, this program's own default: another backend's, or Agg's
    none, is left as it comes.
    """
    manager = figure.canvas.manager
    window = getattr(manager, "window", None)
    if (config.width_px, config.height_px) != DEFAULT_CANVAS_PX or not hasattr(window, "winfo_rootx"):
        return config
    manager.show()
    scale = monitors.fit_window(window, figure.canvas.get_tk_widget())
    if scale >= 1.0:
        return config
    config = replace(config, width_px=round(config.width_px * scale), height_px=round(config.height_px * scale))
    figure.set_size_inches(*config.figsize_inches, forward=True)
    return config


def plot_country(
    yields: pd.DataFrame,
    macro: pd.DataFrame,
    rates: list[RateCurve],
    config: PlotConfig,
    metadata: CountryMetadata,
    draw_yield_lines: YieldLineDrawer,
    refreshed: Callable[[Ticker], Prepared | None] | None = None,
) -> None:
    """Build one country's chart on a pyplot figure and show it in a matplotlib window, with the hover read-out unless --no-hover.

    With ``refreshed`` (--auto-refresh, batch 11.3) the chart is drawn afresh
    every ``config.refresh_minutes`` from what it returns, its inputs
    prepared again (``refresh.attach``), until the window is closed.
    """
    figure, ax_yield = plt.subplots(figsize=config.figsize_inches)
    config = _kept_on_its_monitor(figure, config)
    draw_country(ax_yield, yields, macro, rates, config, metadata, draw_yield_lines)
    if config.hover:
        attach_hover(figure)

    def draw_again(prepared: Prepared) -> None:
        detach_hover(figure)
        figure.clear()
        # At the size this window's chart was drawn at (_kept_on_its_monitor): the config comes from the command line again.
        drawn = replace(prepared[3], width_px=config.width_px, height_px=config.height_px)
        draw_country(figure.subplots(), *prepared[:3], drawn, metadata, draw_yield_lines)
        if prepared[3].hover:
            attach_hover(figure)
        figure.canvas.draw_idle()

    if refreshed is not None:
        attach_refresh(figure, config.refresh_minutes, refreshed, draw_again)
    plt.show()


# ---------------------------------------------------------------------------
# Data preparation and run drivers
# ---------------------------------------------------------------------------


def _with_chart_end(
    prepare: Callable[[PlotConfig], tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]],
) -> Callable[[PlotConfig], tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]]:
    """``prepare`` with its chart's end in force (``baked.chart_ending``): a recent part beginning more than a year after the chart ends is not asked for.

    Plan 19.2 (b): "A chart ending before that part fetches nothing." Every
    caller of a nation's preparation gets it: each drawing, the automatic
    start's trial pass and the downloads made side by side.
    """

    @wraps(prepare)
    def prepared(config: PlotConfig) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
        with chart_ending(config.end):
            return prepare(config)

    return prepared


# The curves on the extra axes, carried from a nation's preparation to its
# drawing in the macro frame's attrs, as the projections are: a tuple of
# ``ExtraCurve``, nearest the chart first, empty when none is drawn (two at
# most beside no amount, one beside an amount: ``options.check_right_axis_kinds``,
# batch 14.1).
EXTRA_CURVES_ATTR = "extra_curves"
# The gap between the right axis's labels and the extra axis outside them
# (batch 13.4), and between one extra axis's labels and the next (14.1), in
# points on the default canvas.
EXTRA_AXIS_GAP_PT = 6.0


@dataclass(frozen=True, eq=False)
class ExtraCurve:
    """A curve on an extra axis (the consumer price index, batch 13.4; the population, 13.5; each on an axis of its own, 14.1; the exchange rates, 14.2, on one), and how it is written.

    Compared by identity (``eq=False``): pandas compares a frame's attrs when
    it joins frames, and a Series has no truth value.
    """

    values: pd.Series  # date-indexed
    label: str  # in the legend, and its column in the frame the drawing makes of it
    title: str  # its phrase in the chart's title
    axis_label: str
    style: dict
    value_format: ValueFormatter  # its end label and read-out
    tick_format: ValueFormatter
    export_axis: str  # what Export chart names its unit by (``export._unit``)
    kind: str  # its key of ``config.SERIES_KINDS`` (batch 42.1)
    held_across_month: bool = False  # a monthly figure in steps: its last drawn across its month (``_held_across_its_month``)
    # Carried on to today (batch 43.1, ``latest.project_series``): the date its
    # figures end, its values after it a projection (``extra_points``).
    projected_from: pd.Timestamp | None = None
    # The curves of one group share one axis (--fx's currencies, batch 14.2),
    # its label and ticks the first's; None: an axis of its own.
    axis_group: str | None = None
    currency: str = ""  # the currency an exchange rate is of (--fx), for a commodity's title (54.14)
    # The month whose prices the exchange rates are at (--fx:real, 54.54), the same for each of a chart's; None as quoted.
    price_base: pd.Timestamp | None = None
    # A company's value before its listing (14.0), an estimate: no segments are fitted to it, no TTM change is taken of it, and
    # the line at the chart's edge is named by the listed one after it where the window holds that. ``join``: its last estimate and
    # the first listed figure, the stretch between them drawn dashed too but holding no figure (``draw_join``), for the second is no estimate.
    estimated: bool = False
    join: pd.Series | None = None
    # A company's value or a rate in one (14.0): known at its own dates, the quarters' ends, alone (``export.mark_figures_alone``).
    figures_alone: bool = False
    # What can fall below zero (a company's earnings, 14.1): its axis is linear, the left one where another curve has the right one.
    linear: bool = False


class _DrawnExtra(NamedTuple):
    """An extra axis's curve as ``draw_country`` drew it (batch 14.1): the curve, its line, its axis, where its drawn projection begins (None: none drawn), and its figures as a frame, --reg's."""

    curve: ExtraCurve
    line: Line2D
    axis: ExtraAxis
    drawn_from: pd.Timestamp | None
    frame: pd.DataFrame


def extra_points(extra: ExtraCurve, config: PlotConfig) -> tuple[pd.DataFrame, pd.Timestamp | None]:
    """The points that draw ``extra`` in the window, as a frame (its label the column), and the point from which they are its projection (None: none drawn).

    Daily values (batch 42.2): the price index filled in between its
    months' middles, the population (a count on a date, drawn through its
    points either way) carried to the window's edges on its line. In steps,
    the price index's last month held across it. A projection
    (``ExtraCurve.projected_from``, batch 43.1) goes on from where the last
    figure's line ends (``rates.projection_start``: a month's middle filled
    in, its month's last instant in steps, the population's own date), in
    the same form, to the End (``rates.projection_points``). Used by the
    nation's chart and the comparison's (``compare._draw_count``).
    """
    kind = SERIES_KINDS[extra.kind]
    filled = config.daily and kind.filled_in
    monthly = kind.period is not None
    start = extra.projected_from
    values = extra.values if start is None else extra.values.loc[extra.values.index <= start]
    if filled:
        points = filled_through(values, extra.kind, config) if monthly else cut_to(values.dropna().sort_index(), config.start, config.end)
        frame = pd.DataFrame({DATE_COLUMN: points.index, extra.label: points.to_numpy()})
    else:
        frame = filter_to_date_range(pd.DataFrame({DATE_COLUMN: values.index, extra.label: values.to_numpy()}), DATE_COLUMN, config)
        if extra.held_across_month and start is None:
            frame = _held_across_its_month(frame, extra.label, config)
    if start is None:
        return frame, None
    form = ("middles" if filled else "steps") if monthly else "points"
    last = (projection_start(start, form), float(extra.values.loc[start]))
    projection = projection_points(last, extra.values.loc[extra.values.index > start], config, form=form)
    if projection.empty:
        return extra_points(replace(extra, projected_from=None), config)  # none of it in the window
    ahead = pd.DataFrame({DATE_COLUMN: projection.index, extra.label: projection.to_numpy()})
    return pd.concat([frame.loc[frame[DATE_COLUMN] < last[0]], ahead], ignore_index=True), last[0]


def _held_across_its_month(frame: pd.DataFrame, column: str, config: PlotConfig) -> pd.DataFrame:
    """``frame`` with its last value carried across its month, or to the chart's End if that comes first.

    A line in steps gives its last point no width, so a month's figure would
    show only once the next month's has come. The inflation curve's rule
    (decision 44, ``rates.held_steps``): an observed value to the end of its own
    period, and no further.
    """
    if frame.empty or pd.isna(frame[column].iloc[-1]):
        return frame
    last = frame[DATE_COLUMN].iloc[-1]
    until = min(last + pd.DateOffset(months=1), config.end)
    if until <= last:
        return frame
    return pd.concat([frame, frame.iloc[[-1]].assign(**{DATE_COLUMN: until})], ignore_index=True)


def _price_index(key: str, config: PlotConfig) -> ExtraCurve | None:
    """Nation ``key``'s consumer price index for --cpi (batch 13.4; ``prices.consumer_prices``); None without --cpi.

    The index monthly, each month dated by its first day. Under --cpi:sa the
    adjusted index where one is drawn (``SEASONALLY_ADJUSTED_NATIONS``); where
    none is, the unadjusted one, with a note naming the nation (the UK's: the
    ONS publishes none), its legend and title saying which it is. The coverage warning names it where the chart begins
    before it. With --projections, on a chart reaching today, carried on past
    its last month (batch 43.1, ``latest.project_series``).
    """
    if not config.draws_price_index:
        return None
    adjusted = config.price_index_adjusted and key in SEASONALLY_ADJUSTED_NATIONS
    if config.price_index_adjusted and not adjusted:
        # The ONS's own words for the UK; a nation's named otherwise (54.21: the UK's words were written on every chart).
        print("  Note: the ONS publishes no seasonally adjusted consumer price index; the UK's chart draws its "
              "index not seasonally adjusted." if key == "uk" else
              f"  Note: no seasonally adjusted consumer price index is drawn on the {nation_by_key(key).adjective} chart; "
              "it draws its index not seasonally adjusted.")
    index = consumer_prices(key, adjusted=adjusted)
    warn_series_coverage(config.start, {"Consumer price index (--cpi)": index.index[0]})
    index, projected_from = project_series(
        index, config, "price_index", "the consumer price index" + (" (seas. adj.)" if adjusted else ""), adjusted=adjusted
    )
    return ExtraCurve(
        index,
        label=PRICE_INDEX_ADJUSTED_LABEL if adjusted else PRICE_INDEX_LABEL,
        title=PRICE_INDEX_ADJUSTED_TITLE if adjusted else PRICE_INDEX_TITLE,
        axis_label=PRICE_INDEX_AXIS_LABEL.format(base=PRICE_INDEX_BASES[key]),
        style=PRICE_INDEX_STYLE,
        value_format=format_index,
        tick_format=format_index_tick,
        export_axis=f"{INDEX_AXIS_PREFIX}index, {PRICE_INDEX_BASES[key]}",
        kind="price_index",
        held_across_month=SERIES_KINDS["price_index"].period == "month",  # its kind's period (batch 42.1)
        projected_from=projected_from,
    )


def _extra_curves(
    key: str, config: PlotConfig, population: pd.Series | None, population_from: pd.Timestamp | None = None
) -> tuple[ExtraCurve, ...]:
    """Nation ``key``'s curves on the extra axes, nearest the chart first: the price index (--cpi), then the population (--population, batch 13.5), which -p reads too, then the share prices (--stocks, 25), then the exchange rates (--fx, 14.2); empty without any.

    Two kinds of unit on the right at most (batch 14.1,
    ``options.check_right_axis_kinds``): where no amount is drawn, the first
    on the right axis, the second outside it.
    """
    index = _price_index(key, config)
    count = _population_curve(config, population, population_from)
    return tuple(curve for curve in (index, count) if curve is not None) + _nation_shares(key, config) + _fx_curves(key, config)


def _nation_shares(key: str, config: PlotConfig) -> tuple[ExtraCurve, ...]:
    """Nation ``key``'s share prices for --stocks (batch 25): its index as the block Equities' own chart draws it (``share_curves``), one line, at 100 on the first date in the window; none without --stocks.

    In the nation's currency, or the master's while one has effect (``PlotConfig.shares_currency``), and over consumer
    prices where the chart's amounts are (--constant), its name saying so. On the European Union's chart the euro area's
    index, named so, as its policy rate is (``Nation.rates_area``). A market's price, so nothing fills it in or carries it on.
    """
    currency = config.shares_currency(key)
    if not currency:
        return ()
    index = next(each for each in EQUITIES if each.shares_of == key)
    area = nation_by_key(key).rates_area
    curves = share_curves([(index, currency)], config, adjusted=config.constant_prices, by_nation=True)
    for _index, curve in curves:
        if config.constant_prices and currency in ASSET_CODES:
            print(f"  Note: {curve.label}: a commodity or a company has no consumer prices, so Inflation adjusted leaves the line as it is.")
        if _first_in_window(curve.values, config) is None:
            print(f"  Note: {curve.label}: no figure in the window; not drawn.")
    return tuple(
        replace(
            curve,
            title=" ".join(filter(None, ("Inflation Adjusted" if curve.label.endswith(SHARES_REAL_LABEL.format(label="")) else "", area.title(), SHARES_TITLE))),
            style=curve.style | NATION_SHARES_STYLE,
        )
        for _index, curve in curves
    )


def _listed(names: Sequence[str]) -> str:
    """"CAD", "CAD & USD", "CAD, USD & Silver"."""
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} & {names[-1]}"


def shares_title(metadata: CountryMetadata, currencies: Sequence[str], adjusted: bool) -> str:
    """A share-price index's chart's title (batch 57): "Canadian Share Price Index in CAD & USD"; adjusted for inflation "Inflation Adjusted Canadian Share Price Index in CAD & USD"."""
    name = f"{metadata.title_nation} {SHARES_TITLE}"
    if not currencies:
        return f"{name}: no figure in the window"
    return f"{'Inflation Adjusted ' if adjusted else ''}{name} in {_listed([ASSET_SHORT_NAMES.get(currency, currency) for currency in currencies])}"


def company_title(name: str, curves: Sequence[ExtraCurve], config: PlotConfig) -> str:
    """A company's chart's title (14.0), of the ``curves`` drawn: "Nvidia Market Value in CAD & USD", "Nvidia Share Price, Earnings & Revenue per Share in USD" (14.1); adjusted for inflation "Inflation Adjusted Nvidia Market Value in CAD & USD at 2026-11 Prices"."""
    if not curves:
        chosen = [COMPANY_TITLE.lower()] * config.company_value + ["figure of a share"] * any(getattr(config, each.field) for each in COMPANY_SHARE_CURVES)
        return f"{name}: no {' or '.join(chosen)} in the window" if chosen else f"{name}: no curve chosen"
    shares = {each.title: each.kind for each in COMPANY_SHARE_CURVES}
    said: dict[tuple[str, ...], list[str]] = {}  # what is drawn, by the currencies it is in
    for titles in ((COMPANY_TITLE,), tuple(shares)):
        drawn = [curve for curve in curves if curve.title in titles]
        if drawn:
            named = [title for title in titles if any(curve.title == title for curve in drawn)]
            *first, last = named
            if first and last.endswith(COMPANY_PER_SHARE) and first[-1].endswith(COMPANY_PER_SHARE):  # "Earnings & Revenue per Share"
                first[-1] = first[-1].removesuffix(COMPANY_PER_SHARE)
            said.setdefault(tuple(dict.fromkeys(curve.currency for curve in drawn)), []).extend([*first, last])
    title = f"{name} {', '.join(f'{_listed(named)} in {_listed([ASSET_SHORT_NAMES.get(currency, currency) for currency in currencies])}' for currencies, named in said.items())}"
    price_base = next((curve.price_base for curve in curves if curve.price_base is not None), None)
    return title if price_base is None else FX_REAL_TITLE.format(title=title, month=f"{price_base:%Y-%m}")


def commodity_title(metadata: CountryMetadata, currencies: Sequence[str], price_base: pd.Timestamp | None = None, older: str = "") -> str:
    """A commodity's chart's title (54.14): "Gold Price per Troy Ounce in CAD, USD & Silver"; adjusted for inflation (54.54) "Inflation Adjusted Gold Price per Troy Ounce in CAD & USD at 2026-11 Prices"; the Henry Hub's (56.5) and iron ore's with ``older``, ``commodities.older_price_words``, in brackets after it."""
    name = metadata.title_nation
    if not currencies:
        return f"{name}: no price in the window"
    names = [ASSET_SHORT_NAMES.get(currency, currency) for currency in currencies]
    title = f"{name} Price per {COMMODITY_UNITS[nation_by_key(metadata.key).currency].one} in {_listed(names)}"
    title = title if price_base is None else FX_REAL_TITLE.format(title=title, month=f"{price_base:%Y-%m}")
    return f"{title} ({older})" if older else title


def reference_words(currency: str) -> str:
    """A rate's reference as an axis label names it: "USD", or "Troy Ounce of Gold" (54.13), or "Nvidia", a whole company (14.0)."""
    if currency in COMPANY_NAMES:
        return COMPANY_NAMES[currency]
    return FX_PER_UNIT.format(unit=COMMODITY_UNITS[currency].one, commodity=COMMODITY_SHORT_NAMES[currency]) if currency in COMMODITY_NAMES else currency


def metals_now(currencies: Iterable[str], config: PlotConfig) -> dict[str, MetalQuote]:
    """The prices of the moment of the commodities among ``currencies``, for a chart that draws them to today (--cur; 54.13, ``metal_quotes.quotes_of_the_moment``); none otherwise."""
    wanted = [currency for currency in currencies if currency in METAL_CODES]
    return quotes_of_the_moment(wanted) if wanted and config.current and config.quotes_can_reach else {}


def older_price_drawn(code: str, values: pd.Series, config: PlotConfig) -> str:
    """What is said of ``values``, a line's rates with the commodity ``code`` on either side, where one it is drawn from is of its older price, another than its name says (the gas's wellhead price, 56.5; ``commodities.older_price_words``), "" where none is.

    By the first rate used, not by Start: the line's own first where that is
    later (gas in New York diesel begins in 2006). ``config`` reads from a year
    before Start under --ttm (``from_a_year_before``), whose first changes are
    from that year's prices.
    """
    return "" if values.empty else older_price_words(code, max(config.start, values.index[0]), config.end)


def named_for_older_price(label: str, pair: tuple[str, ...], values: pd.Series, config: PlotConfig) -> str:
    """``label``, of the line ``values``, and where a commodity of ``commodities.OLDER_PRICES`` is one of ``pair``, the rate's two currencies, and its older price is in it, that (56.5): "MMBtu Henry Hub NG per bbl WTI (U.S. Wellhead Price before 1989)"; ``config`` as in ``older_price_drawn``."""
    words = "; ".join(filter(None, (older_price_drawn(code, values, config) for code in pair if code in OLDER_PRICES)))
    return f"{label} ({words})" if words else label


def note_prices(currencies: Iterable[str], config: PlotConfig) -> None:
    """Say in the log what the chart's prices of commodities are where they are not what their names say: those left out (``note_left_out``), or drawn at a group's average (``note_grouped``), and the older ones of WTI, the Henry Hub's gas (56.5), iron ore and AECO's gas (56.10)."""
    currencies = tuple(currencies)
    note_left_out(currencies, config)
    note_grouped(currencies, config)
    if "WTI" in currencies and config.start < WTI_SPOT_FROM:
        print(f"  Note: {COMMODITY_NAMES['WTI']}'s price is the month's average to 1983-03 (FRED {OLD_WTI_SERIES}; posted prices to 1973), "
              "the nearest future of the New York Mercantile Exchange from 1983-04-04, and the daily spot price from 1986-01-02.")
    if "HHG" in currencies and config.start < DAILY_FROM["HHG"]:
        years = "by the year to 1959, from the EIA; " if config.start < GAS_MONTHS_FROM else ""
        before = f"the average U.S. wellhead price before 1989 ({years}over {MMBTU_PER_MCF}, a thousand cubic feet to a million Btu), then the Henry Hub's, " if config.start < HENRY_HUB_FROM else ""
        print(f"  Note: {COMMODITY_NAMES['HHG']}'s price is {before}by the month to 1996-12 (World Bank), and the daily spot price from 1997-01-07.")
    if "IRO" in currencies and config.start < ORE_SPOT_FROM:
        print(f"  Note: {COMMODITY_NAMES['IRO']}'s price is the yearly contract price of Brazilian ore, f.o.b. Brazil, before 2006 (given in U.S. cents per 1 % of iron, here times {ORE_IRON_PERCENT}, "
              "for a tonne of the ore priced next), then the spot price by the month, landed in China.")
    if "AEC" in currencies and config.start < AECO_FROM:
        before = "the average market price of Alberta's gas to 1993-12, " if config.start < AVERAGE_PRICE_FROM else ""
        print(f"  Note: {COMMODITY_NAMES['AEC']}'s price is {before}the average price of all Alberta's gas, by volume, before 2011, then AECO's own (AB-NIT), "
              "each the month's average, from the Government of Alberta.")


def note_worked_out(figure: Figure, config: PlotConfig) -> None:
    """Say in the log which months of AECO's gas, whose price the figures drawn on ``figure`` are at, no figure is published for (56.10, ``export.gas_worked_out_months``); nothing where there are none."""
    if months := gas_worked_out_months(figure, config):
        rms, worst = WORKED_OUT_WITHIN
        print(f"  Note: {COMMODITY_NAMES['AEC']}'s price of {months} is worked out, no figure of theirs being published: the month's reference price with the transport, marketing and fuel "
              f"taken off it put back as in the months on either side; in trials within C${rms:.2f} a gigajoule (RMS), C${worst:.2f} at worst.")


def note_left_out(currencies: Iterable[str], config: PlotConfig) -> None:
    """Say in the log which prices of the commodities among ``currencies`` the window holds but the chart does not draw (56.2, ``commodities.left_out``), and why: WTI's of 2020-04-20, platinum's and palladium's of 2009-04-09, iron ore's of 1965-05."""
    for currency in currencies:
        for day, price in left_out(currency, config.start, config.end).items():
            monthly = by_the_month(currency, day)
            why = "a log axis shows nothing at or below zero" if price <= 0 else f"a misprint of its source's, far from the {'months' if monthly else 'days'} before and after it"
            dollars = "Canadian dollars" if QUOTED_IN.get(currency) == "CAD" else "dollars"
            print(f"  Note: {COMMODITY_NAMES[currency]}'s price of {day:{'%Y-%m' if monthly else '%Y-%m-%d'}}, {price:,.2f} {dollars}, is left out: {why}.")


def note_grouped(currencies: Iterable[str], config: PlotConfig) -> None:
    """Say in the log which months' prices of the commodities among ``currencies`` the window draws at their average, one of them being at or below zero (56.10, ``commodities.grouped``), and what each was."""
    for currency in currencies:
        for group in grouped(currency):
            first, last = group.index[0], group.index[-1]
            if last < config.start or first > config.end:
                continue
            each = ", ".join(f"{month:%Y-%m} {price:.3f}" for month, price in group.items())
            print(f"  Note: {COMMODITY_NAMES[currency]}'s prices of {first:%Y-%m} to {last:%Y-%m} are drawn at their average, C${group.mean():.3f} a gigajoule, since a log axis shows nothing at or below zero: {each}.")


def _fx_curves(key: str, config: PlotConfig, quotes: Mapping[str, MetalQuote] | None = None) -> tuple[ExtraCurve, ...]:
    """Nation ``key``'s exchange rates for --fx (batch 14.2): units of each other currency per unit of the reference (``PlotConfig.fx_reference``, ``fx.units_per_unit``); none without --fx.

    Terry, 2026-10-06: "the exchange rates of all the tabbed nations against
    the current tab's currency, on a dimensionless log scale on the right".
    Each as quoted (batch 54.2; Terry, 2026-12-15: "not normalized to 100 at
    the start of the time window"; each was set to 100 from 14.2 to 54.2
    where two or more were drawn), so --reg gives each one's rise or fall in
    %/yr; each the other currency per unit of the reference, "CAD per USD"
    on the U.S. chart (decision 230; Terry, 2026-12-18: "it should be
    <tab-currency> per USD"; 9.41 to 9.50 drew "USD per CAD" there). The
    reference is the chart's own currency, or the master's under a master,
    where a chart in another currency draws one line, its own per unit of the
    master. All on one axis (``ExtraCurve.axis_group``), its label the
    rate's with one line, "Units of Each Currency per USD" with more. The
    coverage warning names one where the chart begins before it (the euro's
    from 1948-06-21). Each line in its other currency's colour, so it keeps
    it on every chart. Gold's and silver's charts are this alone (54.14,
    ``prepare_commodity``), "CAD per oz Gold", and where one holds a single line
    (one currency ticked, or a master) the line is in the commodity's colour
    (54.44; Terry, 2026-12-24: "nice to have them also coloured in Gold and
    Silver there"); several keep their currencies' colours, since shades of
    one could not be told apart. ``quotes``, their prices of the moment, asked
    for here where not given.

    Under --fx:real (54.54) each adjusted for the consumer prices of both its
    currencies (``real_fx.adjusted_for_inflation``), to the End's: it begins
    where both their price indexes do, which the coverage warning says, and
    the axis, the title and its name say at which month's prices it is.
    """
    if not config.fx:
        return ()
    nation = nation_by_key(key)
    reference, others = config.fx_reference(key)
    if not others:
        print(f"  Note: --fx draws nothing on {nation.name}'s chart: no other nation ticked is in another currency.")
        return ()
    fred_ahead_for((reference, *others))  # FRED's rates asked together (batch 54.1), then read in turn
    quotes = metals_now((reference, *others), config) if quotes is None else quotes
    note_prices((reference, *others), config)
    rates: dict[str, pd.Series] = {}
    for other in others:
        # Valet's days after FRED's last, to the End (batch 51.1), and a commodity's price of the moment.
        values = standing(units_per_unit(other, reference, until=config.end, quotes=quotes), config, other, reference)
        label = rate_label(other, reference)
        if values.empty:
            print(f"  Warning: no exchange rate of {label}; it is not drawn.")
            continue
        rates[other] = values
    adjusted: frozenset[str] = frozenset()
    price_base = None
    if config.fx_adjusted:
        real = adjusted_for_inflation(rates, reference, config.end)
        rates, adjusted, price_base = {other: values for other, values in real.values.items() if not values.empty}, real.adjusted, real.month
    for other, values in rates.items():
        warn_series_coverage(config.start, {f"{rate_label(other, reference)} (--fx{':real' if other in adjusted else ''})": values.index[0]})
    many = len(rates) > 1
    curves = []
    per = reference_words(reference)
    title = FX_TITLE_MANY if many else FX_TITLE
    if price_base is not None:
        month = f"{price_base:%Y-%m}"
        title = FX_REAL_TITLE.format(title=title, month=month)
    # What part of a company an ounce buys is billionths: on an axis of its own (14.0), away from the currencies'.
    groups = {group: [other for other in rates if (other in COMPANY_NAMES) == (group == "fx_firms")] for group in ("fx", "fx_firms")}
    axis_labels = {}
    for group, inside in groups.items():
        axis_label = FX_AXIS_LABEL_EACH if len(inside) > 1 else FX_AXIS_LABEL
        if price_base is not None:
            axis_label = (FX_REAL_AXIS_LABEL_EACH if len(inside) > 1 else FX_REAL_AXIS_LABEL).replace("{month}", month)
        axis_labels[group] = axis_label.replace("Each Currency", "Each Company") if group == "fx_firms" else axis_label
    for other, values in rates.items():
        label = rate_label(other, reference)
        if other in adjusted:
            label = FX_REAL_LABEL.format(rate=label, month=month)
        group = "fx_firms" if other in COMPANY_NAMES else "fx"
        # On a commodity's own chart the title says its own.
        label = named_for_older_price(label, tuple(code for code in (other, reference) if not (nation.commodity and code == nation.currency)), values, config)
        curves.append(
            ExtraCurve(
                values,
                label=label,
                title=title,
                axis_label=axis_labels[group].format(other=COMPANY_NAMES.get(other) or currency_words(other), reference=per),
                style=FX_STYLE | {"color": FX_COLOURS[reference if nation.commodity and not many else other]},
                value_format=format_fx,
                tick_format=format_index_tick,
                export_axis=FX_AXIS_PREFIX + label,
                kind="fx",
                axis_group=group,
                currency=other,
                price_base=price_base,
                figures_alone=other in COMPANY_NAMES or reference in COMPANY_NAMES,
            )
        )
    return tuple(curves)


def prepare_commodity(config: PlotConfig, *, key: str) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """A commodity's chart's inputs (54.14): its price in each currency, --fx's curves, and nothing else; its quote's time where they hold one."""
    _require_start(config)
    print(f"--- {nation_by_key(key).name}")
    reference, others = config.fx_reference(key)
    with chart_ending(config.end):
        quotes = metals_now((reference, *others), config)
        curves = _fx_curves(key, config, quotes)
    yields = pd.DataFrame()
    yields.attrs[QUOTE_TIME_ATTR] = quotes[reference].when if reference in quotes and quotes[reference].day <= config.end else None
    macro = pd.DataFrame({DATE_COLUMN: pd.DatetimeIndex([])})
    macro.attrs[EXTRA_CURVES_ATTR] = curves
    return yields, macro, []


def _firsts_drawn(drawn: Mapping[Hashable, pd.Series], config: PlotConfig) -> dict[Hashable, pd.Timestamp]:
    """Each line's first date in the window, those with none left out, which set no date for the others: a price by the month in a window of some days that holds no 1st. Every line's first date where none has one."""
    inside = {key: first for key, series in drawn.items() if (first := _first_in_window(series, config)) is not None}
    return inside or {key: series.index[0] for key, series in drawn.items()}


def _hundred_together(drawn: Mapping[Hashable, pd.Series], firsts: Mapping[Hashable, pd.Timestamp], by_day: set, end: pd.Timestamp) -> tuple[pd.Timestamp | None, dict[Hashable, float]]:
    """The date on which lines compared are all at 100, that of the one that begins last, and each one's value there; None with no line.

    ``firsts``: each one's first date in the window (``_firsts_drawn``). ``by_day``: those of daily figures. Beside lines of months'
    averages, one of these stands at 100 on the average of its days in that month, as they do, and begins at its
    first whole month; with none of months, or no whole month of them all by ``end``, on the day itself.
    """
    since = max(firsts.values(), default=None)
    by_day = by_day if set(firsts) - by_day else set()
    if by_day:
        whole = dict(firsts)
        for key in by_day & set(firsts):
            month = firsts[key].to_period("M").start_time
            whole[key] = month if firsts[key].day <= FIRST_CLOSE_BY else month + pd.DateOffset(months=1)
        latest = max(whole.values())
        since, by_day = (latest, by_day) if latest <= end else (since, set())
    values = {}
    for key, series in drawn.items():
        days = series.loc[(series.index >= since) & (series.index < since + pd.DateOffset(months=1))] if key in by_day else series.iloc[:0]
        values[key] = float(days.mean() if len(days) else series.asof(since))
    return since, values


# A rate stood where its next date is further on than this (``standing``).
_STOOD = pd.Timedelta(days=62)


def standing(values: pd.Series, config: PlotConfig, *codes: str) -> pd.Series:
    """``values``, a rate between ``codes`` by date, with its value at the window's two ends too where it then stood for more than two months with no date of its own inside (56.3, 56.9): gold's price by law, 35 dollars from 1934-01-31 to 1959, silver's by the year, the mark's parities, the Canadian dollar's years.

    Gold's and silver's last is held to the day before their months begin. A company's value, known at its quarters'
    ends alone, and a month's average stand for nothing but their date; an average whose next price is a day's comes
    up to five weeks before it.
    """
    if values.empty or config.start is None or any(code in COMPANY_NAMES or by_the_month(code, config.end) and code not in METAL_CODES for code in codes):
        return values
    begun = [month_span(code)[0] for code in codes if code in METAL_CODES]
    last_old = max(begun) - pd.Timedelta(days=1) if begun and max(begun) > values.index[0] else None
    held = {}
    for day in (config.start, config.end, last_old):
        if day is None or not config.start <= day <= config.end:
            continue
        stood, following = values.loc[:day], values.index[values.index > day]
        if stood.empty or stood.index[-1] == day:
            continue
        if following[0] - stood.index[-1] > _STOOD if len(following) else last_old is not None and day <= last_old:
            held[day] = float(stood.iloc[-1])
    return pd.concat([values, pd.Series(held, dtype=float)]).sort_index() if held else values


def commodity_curves(wanted: Sequence[Nation], currency: str, config: PlotConfig, *, adjusted: bool) -> list[tuple[Nation, ExtraCurve]]:
    """The curves of commodities' prices compared (56.3), each in ``currency``, every one at 100 on the first date in the window all of them have, on one axis.

    Each is a price as its own chart has it (``fx.units_per_unit``; "CAD per oz Gold" in an exported file), so a line
    rises as the commodity gains, where among the exchange rates compared it falls. What the lines are at 100 on and
    at which date: ``_hundred_together``; one priced by the day beside one by the month, on its average of that month.
    The month of the End is read whole, as every month's average is, and the lines then cut at the End. A price that
    stood for years is in the window all the while (``standing``). ``adjusted``: over the consumer prices of
    ``currency`` first (``real_fx.over_consumer_prices``), a month's average over that month's; in another commodity, or
    in a company, which have none, as it is. The log says what a price leaves out.
    """
    codes = tuple(each.currency for each in wanted)
    whole = config.end + pd.offsets.MonthEnd(0)
    fred_ahead_for((currency, *codes))  # FRED's asked together, then read in turn
    quotes = metals_now((currency, *codes), config)
    note_prices((currency, *codes), config)
    prices: dict[str, pd.Series] = {}
    real = False
    for code in codes:
        values = standing(units_per_unit(currency, code, until=whole, quotes=quotes), config, currency, code)
        if values.loc[:config.end].empty:
            print(f"  Warning: no price of {COMMODITY_NAMES[code]} in {currency} by the End; it is not drawn.")
            continue
        prices[code] = values
    if adjusted and prices and currency not in ASSET_CODES:
        prices, real = over_consumer_prices(prices, currency, config.end), True
    firsts = _firsts_drawn(prices, config)
    latest = max(firsts.values(), default=None)
    # By the day where the month they are at 100 in isn't whole among its months' averages; in a company's value, at its quarters' ends, none is.
    by_day = set() if currency in COMPANY_NAMES else {code for code in prices if not by_the_month(code, latest + pd.offsets.MonthEnd(0))}
    since, at_base = _hundred_together(prices, firsts, by_day, config.end)
    prices = {code: values.loc[:config.end] for code, values in prices.items()}
    base = "" if since is None else f"{since:%Y-%m-%d}"
    axis_label = COMMODITIES_AXIS_LABEL.format(unit=currency_words(currency), base=base)
    if real:
        axis_label = f"Inf. Adj. {axis_label}"
    curves = []
    for nation in wanted:
        code = nation.currency
        if code not in prices:
            continue
        label = rate_label(currency, code)
        label = FX_REAL_LABEL_REBASED.format(rate=label) if real else label
        warn_series_coverage(config.start, {f"{label} (the comparison)": prices[code].index[0]})
        curves.append((nation, ExtraCurve(
            prices[code] / at_base[code] * 100.0,
            label=named_for_older_price(label, (code,), prices[code], config),
            title=COMMODITY_NAMES[code],
            axis_label=axis_label,
            style=FX_STYLE | {"color": FX_COLOURS[code]},
            value_format=format_index,
            tick_format=format_index_tick,
            export_axis=f"{FX_AXIS_PREFIX}index, {base} = 100",
            kind="fx",
            axis_group="fx",
            currency=currency,
            figures_alone=currency in COMPANY_NAMES,
        )))
    return curves


def share_curves(wanted: Sequence[tuple[Nation, str]], config: PlotConfig, *, adjusted: bool, by_nation: bool, all_in_one: bool = False) -> list[tuple[Nation, ExtraCurve]]:
    """The curves of share-price indexes, each (``config.EQUITIES``) in a currency (batch 57): every one at 100 on the first date in the window all of them have, on one axis.

    An index has no unit and its base year is the OECD's choice, so what a line shows is how many times over the
    price of the shares has changed since the chart begins, for a holder counting in that currency
    (``equities.in_currency``). The date is that of the line that begins last, as the price indexes compared have it
    (``compare._rebased``), so that the lines are read against each other from it on; the axis names it.
    ``adjusted``: over consumer prices first, and so named: its nation's own for an index in its own currency (Italy's
    before 1999 was in lire), else that currency's; the month whose prices they are goes
    unsaid, a line at 100 on its first date being the same at any. ``by_nation``: each in its nation's colour (the
    comparison, or a chart's one line), else its currency's. The log says what an index leaves out. ``all_in_one``:
    all are converted to one currency (``equities.in_currency``). A private index, by the day, beside monthly ones
    is at 100 on the average of its days in the first month, as they are, and begins at the first whole month it has.
    """
    converted = {code for index, currency in wanted if currency != index.currency for code in (currency, index.currency)}
    if converted:
        fred_ahead_for(tuple(converted))  # FRED's rates asked together, then read in turn
    values: dict[tuple[str, str], Priced] = {}
    missing = set()
    for index in dict.fromkeys(index for index, _currency in wanted):
        try:
            omitted = equities.left_out(index.shares_of, config.start, config.end) if config.start is not None and not index.private else ""
        except ValueError as exc:  # its file gone: the others are drawn
            print(f"  Warning: {exc}; not drawn.")
            missing.add(index)
            continue
        if omitted:
            print(f"  Note: {index.name}: the OECD's figures {omitted}, are left out.")
    for index, currency in wanted:
        if index in missing:
            continue
        if index.private:  # batch 57.1: by the day, read from FRED now
            try:
                series = private_data.in_currency(index, currency, config.end)
            except Exception as failure:
                if not by_nation:  # its own chart: not drawn, and why
                    raise
                print(f"  Warning: {index.name}: {http.not_drawn(failure)[0]}; it is left off the comparison.")
                missing.add(index)
                continue
        else:
            series = equities.in_currency(index.shares_of, currency, config.end, all_in_one=all_in_one)
        if series.empty:
            print(f"  Warning: no figure of {index.name} in {currency} by the End; it is not drawn.")
            continue
        own = currency == index.currency and not all_in_one and index.shares_of != "eu"  # the euro area's: the euro's
        values[index.key, currency] = Priced(currency, series, index.shares_of if own else "", not index.private)
    real: frozenset = frozenset()
    drawn = {key: each.values for key, each in values.items()}
    if adjusted:
        drawn, real = adjusted_by_own_prices(values, config.end)
    drawn = {key: series for key, series in drawn.items() if not series.empty}
    since, at_base = _hundred_together(drawn, _firsts_drawn(drawn, config), {key for key in drawn if not values[key].monthly}, config.end)
    base = "" if since is None else f"{since:%Y-%m-%d}"
    units = {currency for _key, currency in drawn}
    foreign = len(units) == 1 and any(index.currency not in units for index, _currency in wanted)
    axis_label = SHARES_AXIS_LABEL_IN.format(unit=currency_words(next(iter(units))), base=base) if foreign else SHARES_AXIS_LABEL.format(base=base)
    if real:
        axis_label = f"Inf. Adj. {axis_label}"
    curves = []
    for index, currency in wanted:
        key = index.key, currency
        if key not in drawn:
            continue
        label = SHARES_LABEL.format(name=index.name, unit=unit_words(currency))
        label = SHARES_REAL_LABEL.format(label=label) if key in real else label
        warn_series_coverage(config.start, {label: drawn[key].index[0]})
        own_colour = PRIVATE_COLOURS[index.key] if index.private else COMPARE_COLOURS[index.shares_of]
        colour = own_colour if by_nation or len(drawn) == 1 else FX_COLOURS[currency]
        curves.append((index, ExtraCurve(
            drawn[key] / at_base[key] * 100.0,
            label=label,
            title=SHARES_TITLE,
            axis_label=axis_label,
            style=SHARES_STYLE | {"color": colour},
            value_format=format_index,
            tick_format=format_index_tick,
            export_axis=f"{FX_AXIS_PREFIX}index, {base} = 100",
            kind="shares",
            axis_group="shares",
            currency=currency,
            held_across_month=not index.private and currency not in COMPANY_NAMES,
            figures_alone=currency in COMPANY_NAMES,
        )))
    return curves


def prepare_shares(config: PlotConfig, *, key: str) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """A share-price index's chart's inputs (batch 57): the index in its own currency and in each other ticked, or in the master's alone, and nothing else."""
    _require_start(config)
    index = nation_by_key(key)
    print(f"--- {index.name}")
    _code, currencies = config.fx_reference(key)
    with chart_ending(config.end):
        curves = share_curves([(index, currency) for currency in currencies], config, adjusted=config.fx_adjusted, by_nation=False)
    macro = pd.DataFrame({DATE_COLUMN: pd.DatetimeIndex([])})
    macro.attrs[EXTRA_CURVES_ATTR] = tuple(curve for _index, curve in curves)
    return pd.DataFrame(), macro, []


def show_alone(line: Line2D) -> None:
    """Make a line known at its points alone (``export.mark_figures_alone``) that has one left a dot (Anthropic's listed value until its first quarter's end is filed, 14.0; the one change over a year in a short window), its point twice over: a line of one point draws nothing, and the hover read-out, the window's and the page's, reads the stretches between points. Called once whatever is drawn is what the chart shows."""
    if not figures_alone(line):
        return
    x, y = (np.asarray(each) for each in line.get_data())
    known = np.isfinite(y.astype(float))
    if len(np.unique(x[known])) == 1:
        line.set_data(np.repeat(x[known][:1], 2), np.repeat(y[known][:1], 2))
        line.set(**COMPANY_ALONE_STYLE)


def draw_join(ax: Axes, curve: ExtraCurve, config: PlotConfig) -> None:
    """Draw the dashed stretch from a company's last estimate to its first listed figure, where the window holds both (14.0): marked as no curve, so that neither the read-out nor a saved file takes the listing's own figure for an estimate."""
    if curve.join is not None and curve.join.index[0] >= config.start and curve.join.index[-1] <= config.end:
        ax.plot(curve.join.index, curve.join.to_numpy(), label="_join", **{key: value for key, value in curve.style.items() if key not in ("marker", "markersize")})


def _named_by_the_listed(curve: ExtraCurve, drawn: Sequence[ExtraCurve]) -> bool:
    """Whether ``curve`` is a company's estimates whose listed line, in the same currency, is among ``drawn`` and takes the end label (14.0)."""
    return curve.estimated and any(COMPANY_BEFORE_LABEL.format(label=other.label) == curve.label for other in drawn)


def _company_axis(currency: str) -> str:
    """The axis (``ExtraCurve.axis_group``) a company's market value in ``currency`` stands on: money's, the commodities' or the other companies' (``COMPANY_AXIS_IN``)."""
    return "companies_firms" if currency in COMPANY_NAMES else "companies_goods" if currency in COMMODITY_NAMES else "companies"


def company_curves(wanted: Sequence[tuple[Nation, str]], config: PlotConfig, *, adjusted: bool, by_company: bool, listed_alone: bool = False) -> list[tuple[Nation, ExtraCurve]]:
    """The curves of companies' market values (batch 57, 14.0), each company (``config.COMPANIES``) in a currency, on one axis, but for those in commodities or in other companies (``_company_axis``): from its listing, or 1993-12, at each quarter's end; before it, where there are estimates, those, dashed, and a dashed stretch from the last to the value at the listing.

    Each figure is turned into the currency at its own day's rate (``fx.units_per_unit``). Joined by straight lines
    with Daily values, held in steps without, as debt is; no figure stands between two quarters' ends in either, so
    the read-out gives the figures worked out and no other. A line ends at its last figure: nothing carries it on to
    today (``companies``). One figure alone, Anthropic's until its first quarter's end is filed, is a dot (``show_alone``). In another
    company the listed line has the dates both have a figure; an estimate, few and on days of its own, is over the
    other's last figure by then. ``adjusted``: each at the
    consumer prices of the last month published by the End, of its currency (``real_fx.at_newest_prices``).
    ``listed_alone``: without the estimates, for the TTM changes and the shares of a total, in which they have no place.
    ``by_company``: each in its company's colour (the comparison, or a chart's one line), else its currency's. The log
    says what the estimates in the window rest on.
    """
    codes = [currency for _company, currency in wanted if currency not in ASSET_CODES]
    fred_ahead_for(tuple(dict.fromkeys(codes)))  # FRED's rates asked together, then read in turn
    values: dict[tuple[str, str, bool], tuple[str, pd.Series]] = {}
    for company, currency in wanted:
        try:
            listed = units_per_unit(currency, company.currency, until=config.end)
            before = pd.Series(dtype=float) if listed_alone else companies.estimated_value(company.currency, config.end)
        except ValueError as failure:  # its file gone: the others are drawn
            print(f"  Warning: {failure}; not drawn.")
            continue
        if not before.empty and currency != "USD":
            per_usd = units_per_usd_history(currency, config.end)
            before = (before * per_usd.reindex(per_usd.index.union(before.index)).ffill().reindex(before.index)).dropna()
        if listed.empty and before.empty:
            print(f"  Warning: {company.name} has no market value in {currency} by the End; it is not drawn.")
        for estimated, series in ((False, listed), (True, before)):
            if not series.empty:
                values[company.key, currency, estimated] = currency, series
    month, real = None, frozenset()
    if adjusted:
        done = at_newest_prices(values, config.end)
        values, real, month = {key: (key[1], series) for key, series in done.values.items() if not series.empty}, done.adjusted, done.month
    said = {"month": f"{month:%Y-%m}"} if real else {}
    groups: dict[str, list[str]] = {}  # the axes: money's, the goods' and the companies' under "Also treat as currency"
    for _key, currency, _estimated in values:
        groups.setdefault(_company_axis(currency), []).append(currency)
    axis_labels = {}
    for group, inside in groups.items():
        alone, each = COMPANY_AXIS_IN.get(group) or ((COMPANY_REAL_AXIS_LABEL, COMPANY_REAL_AXIS_LABEL_EACH) if real else (COMPANY_AXIS_LABEL, COMPANY_AXIS_LABEL_EACH))
        axis_labels[group] = (each if len(set(inside)) > 1 else alone).format(unit=COMPANY_NAMES.get(inside[0]) or currency_words(inside[0]), **said)
    alone = len({(key, currency) for key, currency, _estimated in values}) == 1
    curves = []
    begins: dict[str, pd.Timestamp] = {}
    for company, currency in wanted:
        for estimated in (False, True):
            key = company.key, currency, estimated
            if key not in values:
                continue
            series = values[key][1]
            label = COMPANY_LABEL.format(name=company.name, unit=unit_words(currency))
            label = COMPANY_REAL_LABEL.format(label=label, **said) if key in real else label
            if estimated:
                label = COMPANY_BEFORE_LABEL.format(label=label)
            elif (company.key, currency, True) not in values:
                begins[label] = series.index[0]
            join = None
            if estimated and (listed := values.get((company.key, currency, False))) is not None:
                join = pd.concat([series.iloc[-1:], listed[1].iloc[:1]])
            style = (COMPANY_BEFORE_STYLE if estimated else COMPANY_STYLE) | {"color": COMPANY_COLOURS[company.currency] if by_company or alone else FX_COLOURS[currency]}
            if estimated:  # its own dates are few, and shown
                style |= {"marker": "o", "markersize": 3.0}
            if not config.daily and not estimated:
                style |= SERIES_KINDS["companies"].drawstyle
            curves.append((company, ExtraCurve(
                series,
                label=label,
                title=COMPANY_TITLE,
                axis_label=axis_labels[_company_axis(currency)],
                style=style,
                value_format=partial(format_currency, prefix=CURRENCY_SYMBOLS[currency]),
                tick_format=format_population,
                export_axis=f"{FX_AXIS_PREFIX}{unit_words(currency)}" + (f", {month:%Y-%m} prices" if key in real else ""),
                kind="companies",
                axis_group=_company_axis(currency),
                currency=currency,
                price_base=month if key in real else None,
                estimated=estimated,
                join=join,
                figures_alone=True,
            )))
    warn_series_coverage(config.start, begins)
    lasts = {company.name: curve.values.index[-1] for company, curve in curves if not curve.estimated}
    if lasts:
        # With the company its value is given in, where it is another's (``companies_as_currencies``, or as the master).
        holders = companies.holders_named(code for company, curve in curves if not curve.estimated for code in (company.currency, curve.currency) if code in COMPANY_NAMES)
        print(f"  Market values worked out: a share's price at each quarter's end, from {holders} reports to the U.S. Securities and Exchange Commission, times the shares outstanding; to {max(lasts.values()):%Y-%m-%d}.")
    if any(curve.estimated for _company, curve in curves):
        for company in dict.fromkeys(company for company, curve in curves if curve.estimated):
            said_of = companies.estimates_said(company.currency, config.start, config.end)
            if said_of:
                print(f"  {company.name} before its listing is an estimate, all of its shares at the price some were sold or valued at: {said_of}.")
    return curves


def company_share_curves(company: Nation, currency: str, config: PlotConfig, *, adjusted: bool, listed_alone: bool = False, value_drawn: bool = True) -> list[ExtraCurve]:
    """The curves chosen of a share of ``company`` in ``currency`` (14.1, ``COMPANY_SHARE_CURVES``): its price at each quarter's end, before the listing dashed, what some were sold or valued at; its revenue and its earnings over the twelve months to the end of each of the company's own quarters.

    Every figure in the shares of today (``companies.per_share``) and turned into the currency at its own day's rate, so that
    price over earnings is the same in each. In one currency, where the market value has a line for each ticked: three curves for each
    would be more than a chart can show. Drawn as the market value is (``company_curves``), whose log lines name what the estimates
    rest on where it is drawn (``value_drawn``). None in another company, a share being billionths of it.
    """
    chosen = [each for each in COMPANY_SHARE_CURVES if getattr(config, each.field)]
    if not chosen:
        return []
    if currency in COMPANY_NAMES:
        print(f"  Note: a share of {company.name} is billionths of {COMPANY_NAMES[currency]}: its price, earnings and revenue are not drawn in it.")
        return []

    def in_currency(values: pd.Series, own: str) -> pd.Series:
        if values.empty or own == currency:
            return values
        rate = units_per_unit(currency, own, until=config.end)
        return (values * rate.reindex(rate.index.union(values.index)).ffill().reindex(values.index)).dropna()

    values: dict[tuple[str, bool], tuple[str, pd.Series]] = {}
    for each in chosen:
        try:
            figures = in_currency(companies.per_share(company.currency, each.measure, config.end), companies.REPORTED_IN.get((company.currency, each.measure), "USD"))
        except ValueError as failure:  # its file gone: the others are drawn
            print(f"  Warning: {failure}; not drawn.")
            continue
        if figures.empty:
            print(f"  Note: {company.name} has no {each.words} by the End.")
        else:
            values[each.measure, False] = currency, figures
        before = pd.Series(dtype=float) if listed_alone or each.measure != companies.PRICE else in_currency(companies.estimated_price(company.currency, config.end), "USD")
        if not before.empty:
            values[each.measure, True] = currency, before
    month, real = None, frozenset()
    if adjusted and values:
        done = at_newest_prices(values, config.end, "figures of a share")
        values, real, month = {key: (currency, series) for key, series in done.values.items() if not series.empty}, done.adjusted, done.month
    unit, said = unit_words(currency), {"month": f"{month:%Y-%m}"} if real else {}
    inside = {key for key, (_currency, series) in values.items() if not series.loc[config.start:config.end].empty}
    curves, begins = [], {}
    for each in chosen:
        beside = [other.axis for other in chosen if other.linear == each.linear and {(other.measure, False), (other.measure, True)} & inside] or [each.axis]
        axis_label = (COMPANY_SHARE_REAL_AXIS if real else COMPANY_SHARE_AXIS).format(names=_listed(beside), unit=currency_words(currency), **said) + ("" if each.linear else " (Log Scale)")
        for estimated in (False, True):
            if (each.measure, estimated) not in values:
                continue
            series = values[each.measure, estimated][1]
            label = COMPANY_SHARE_LABEL.format(name=company.name, words=each.words, unit=unit)
            label = COMPANY_REAL_LABEL.format(label=label, **said) if real else label
            join = None
            if estimated:
                label = COMPANY_BEFORE_LABEL.format(label=label)
                if (each.measure, False) in values:
                    join = pd.concat([series.iloc[-1:], values[each.measure, False][1].iloc[:1]])
            elif (each.measure, True) not in values:
                begins[label] = series.index[0]
            style = (COMPANY_BEFORE_STYLE | {"marker": "o", "markersize": 3.0} if estimated else COMPANY_STYLE) | {"color": each.colour}
            if not config.daily and not estimated:
                style |= SERIES_KINDS[each.kind].drawstyle
            curves.append(ExtraCurve(
                series,
                label=label,
                title=each.title,
                axis_label=axis_label,
                style=style,
                value_format=partial(format_a_share, prefix=CURRENCY_SYMBOLS[currency]),
                tick_format=format_index_tick,
                export_axis=f"{FX_AXIS_PREFIX}{unit} a share" + (f", {month:%Y-%m} prices" if real else ""),
                kind=each.kind,
                axis_group=each.kind if each.linear else "company_share",
                currency=currency,
                price_base=month if real else None,
                estimated=estimated,
                join=join,
                figures_alone=True,
                linear=each.linear,
            ))
    warn_series_coverage(config.start, begins)
    if any(curve.kind == "company_price" and not curve.estimated for curve in curves):
        print(f"  {company.name}'s share price: at each quarter's end, from {companies.holders_named([company.currency])} reports to the U.S. Securities and Exchange Commission, in the shares of today.")
    ends = [curve.values.index[-1] for curve in curves if curve.kind != "company_price"]
    if ends:
        print(f"  {company.name}'s results over twelve months, a share: from its own reports, as first filed, over its average diluted shares, in the shares of today; to {max(ends):%Y-%m-%d}.")
    if not value_drawn and any(curve.estimated for curve in curves) and (rests_on := companies.estimates_said(company.currency, config.start, config.end)):
        print(f"  {company.name}'s share price before its listing is what some shares were sold or valued at: {rests_on}.")
    return curves


def prepare_company(config: PlotConfig, *, key: str) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """A company's chart's inputs: its market value in U.S. dollars and in each other currency ticked, or in the master's alone (14.0), unless it is unticked, and the curves chosen of one share in the first of them (14.1), and nothing else."""
    _require_start(config)
    company = nation_by_key(key)
    print(f"--- {company.name}")
    _code, currencies = config.fx_reference(key)
    with chart_ending(config.end):
        choices = {"adjusted": config.fx_adjusted, "listed_alone": config.ttm}
        curves = [curve for _company, curve in company_curves([(company, currency) for currency in currencies], config, by_company=False, **choices)] if config.company_value else []
        curves += company_share_curves(company, currencies[0], config, value_drawn=config.company_value, **choices)
    macro = pd.DataFrame({DATE_COLUMN: pd.DatetimeIndex([])})
    macro.attrs[EXTRA_CURVES_ATTR] = tuple(curves)
    return pd.DataFrame(), macro, []


def say_private(figure: Figure, config: PlotConfig, indexes: Iterable[Nation]) -> None:
    """Write the owners' notices of the private indexes on ``figure`` (batch 57.1) under its axes, so that a picture saved of it says what it holds; its zoom moves the dates alone, no choice keeping a limit of theirs."""
    words = private_data.notice(tuple(indexes))
    scale = config.font_scale
    figure.text(0.995, 0.004, words, ha="right", va="bottom", fontsize=PRIVATE_NOTICE_PT * scale, color="#555555")
    mark_dates_only(figure)


def add_commodity_yield_lines(ax: Axes, yields: pd.DataFrame, config: PlotConfig) -> list[Line2D]:
    """A commodity's yields: none."""
    return []


def _first_in_window(values: pd.Series, config: PlotConfig) -> pd.Timestamp | None:
    """The date of ``values``' first value on or after the chart's Start (its first value with no Start yet), or None if it has none by the End."""
    inside = values.loc[values.index >= config.start] if config.start is not None else values
    if config.end is not None:
        inside = inside.loc[inside.index <= config.end]
    return None if inside.empty else inside.index[0]


def _population_curve(config: PlotConfig, population: pd.Series | None, population_from: pd.Timestamp | None) -> ExtraCurve | None:
    """The population's curve for --population (batch 13.5); None without it.

    ``population`` None or empty: its source failed, with a warning from its
    reader, and the curve is not drawn. The coverage warning names it where
    the chart begins before it. ``population_from``: the date its estimates
    end, where it is carried on to today (batch 43.1, ``_population``).
    """
    if not config.population or population is None or population.empty:
        return None
    warn_series_coverage(config.start, {"Population (--population)": population.index[0]})
    return ExtraCurve(
        population,
        label=POPULATION_LABEL,
        title=POPULATION_TITLE,
        axis_label=POPULATION_AXIS_LABEL,
        style=POPULATION_STYLE,
        value_format=format_population,
        tick_format=format_population,
        export_axis=POPULATION_AXIS,
        kind="population",
        projected_from=population_from,
    )


def _consumer_prices(key: str, config: PlotConfig) -> tuple[pd.Series | None, pd.Timestamp | None]:
    """Nation ``key``'s consumer price index for --constant (batch 13.2; ``prices.consumer_prices``), or None without it; and the date its figures end where it is carried on to today (batch 43.1), else None.

    Read only where the amounts are drawn at constant prices: --constant is
    off when no right-axis curve is chosen (``options.config_from_choices``), and the
    share prices (batch 25) read their own (``share_curves``).
    The coverage warning names it where the chart begins before it. Carried
    on as the price index drawn is (``latest.project_series``): the amounts
    projected past its last month are divided by the projected index, and
    stay in the prices of its last month published (``measures.in_constant_prices``).
    """
    if not config.constant_prices or config.adjusts_shares_alone:
        return None, None
    index = consumer_prices(key)
    warn_series_coverage(config.start, {"Consumer price index (for --constant)": index.index[0]})
    return project_series(index, config, "price_index", "the consumer price index (for --constant)")


def _population(population: pd.Series | None, config: PlotConfig) -> tuple[pd.Series | None, pd.Timestamp | None]:
    """A nation's population (for -p and --population) carried on to today as its other smooth series are (batch 43.1, ``latest.project_series``), and the date its estimates end; as it is, and None, where it is not.

    Held after its last estimate before (``measures.population_on``); now
    -p divides a projected amount by the projected population, as -r divides
    by projected GDP.
    """
    if population is None or population.empty:
        return population, None
    return project_series(population, config, "population", "the population")


def _projection_notes(macro: pd.DataFrame) -> dict[str, object]:
    """What ``project_to_now`` recorded of ``macro``'s projections in its ``attrs``, for the frame in the chart's measure (``express``) to keep."""
    return {name: macro.attrs[name] for name in (PROJECTION_ATTR, STEERED_ATTR, LEVEL_ATTR) if name in macro.attrs}


def _payments(key: str, config: PlotConfig) -> pd.DataFrame | None:
    """Nation ``key``'s balance of payments pair (--payments, batch 23; ``payments.fetch_payments``), date-indexed; None without --payments or where it is not drawn.

    The coverage warning names it where the chart begins before it. A
    source that fails leaves the chart without the pair, with a warning, as
    a curve whose source fails is left out.
    """
    if not config.draws_payments:
        return None
    earliest = payments_earliest(key)
    if earliest is not None:
        warn_series_coverage(config.start, {"Balance of payments (--payments)": earliest})
    try:
        frame = fetch_payments(key, config.payments_items[0])
    except Exception as exc:  # noqa: BLE001 - any source failure: the chart without the pair
        print(f"  Warning: the balance of payments is unavailable ({exc}); not drawn.")
        return None
    return None if frame is None else frame.set_index(DATE_COLUMN)


def _beside(key: str, config: PlotConfig) -> tuple[pd.DataFrame | None, ...]:
    """What nation ``key``'s chart reads beside its debt, GDP and interest, whatever the nation, each date-indexed and None where the chart has no use for it: the listed companies' value (25.1), the balance of payments' pair, and the revenue its debt and interest are divided by."""
    if config.draws_listed and (earliest := listed_earliest(key)) is not None:
        warn_series_coverage(config.start, {"Listed companies' value (--listed)": earliest})
    return fetch_listed(key, config), _payments(key, config), fetch_own_revenue(key, config)


@_with_chart_end
def prepare_cdn(config: PlotConfig) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """Fetch and align all selected Canadian inputs, in the configured measure; return ``(yields, macro, rates)``.

    With --cur the yields run on to the day's quotes, and the macro curves
    with them; the quotes' time is in ``yields.attrs[QUOTE_TIME_ATTR]``.
    ``rates`` are the yield axis's other chosen curves (``ratesplot.rates``).
    """
    _require_start(config)
    _warn_no_yields("cdn", config)
    _note_gross_debt_drawn("cdn", config)
    warn_series_coverage(config.start, inputs_earliest("cdn", config))
    market = market_config("cdn", config)
    yields, quote_time = extend_cdn_yields(fetch_cdn_yields(market), market)
    yields = with_made_up_rates(yields, "cdn", config)
    rates = rate_curves("cdn", yields, config)
    # A spread is cut where its yields are (from the start): their own coverage is the one warned about.
    warn_series_coverage(config.start, {curve.label: curve.first for curve in rates if not curve.spread})
    if _levels_drawn("cdn", config):
        # Debt and interest by level of government replace the aggregate lines.
        series = (fetch_cdn_components(config), fetch_cdn_gdp(config))
    else:
        series = (fetch_cdn_debt(config), fetch_cdn_gdp(config), fetch_cdn_interest(config))
    series += _beside("cdn", config)
    # --cur on a chart reaching today: each curve carried on from its last data,
    # debt steered by the Government of Canada's market debt (ratesplot.latest),
    # the current account's credits and debits by trade, which the monthly trade release gives a quarter sooner.
    parts = [part for part in series if part is not None]
    observed = {column: observed_through(part[column].dropna().index) for part in parts for column in part.columns}
    history = pd.concat(parts, axis=1) if parts else pd.DataFrame()
    market = market_debt_for_projection(observed, config)
    macro = project_to_now(
        align_cdn_macro(yields, series, config), observed, config, history, market, trade=trade_for_projection("cdn", config),
        share_prices=share_prices("cdn", config),
    )
    projection = _projection_notes(macro)
    population, population_from = _population(fetch_cdn_population() if config.per_capita or config.population else None, config)
    yields.attrs[QUOTE_TIME_ATTR] = quote_time
    prices, prices_from = _consumer_prices("cdn", config)
    expressed = express(macro, config, CDN, population, prices, prices_through=prices_from)
    expressed.attrs.update(projection)
    expressed.attrs[EXTRA_CURVES_ATTR] = _extra_curves("cdn", config, population, population_from)
    return yields, expressed, rates


def us_fred_ahead(config: PlotConfig) -> None:
    """The U.S. chart's FRED series asked together (batch 54.8 (a)), in a request or two, so that each reading finds its own kept: those ``us_data`` reads, the rates' (``rates.us_rate_series``) and the balance of payments' (``payments.us_payments_series``, batch 53.3).

    ``config`` is the U.S. chart's own (``for_nation``). Asked as a drawing
    begins (``resolve_start``), before the End's own reading of the Fed's
    range (``resolve_end``), and again by ``prepare_us``, which then finds
    them kept. Nothing when the downloads are not kept (``us_data.fred_ahead``).
    """
    with chart_ending(config.end), downloads_of(US_FRED_TOGETHER):
        fred_ahead(_us_fred_series(config))


def _us_fred_series(config: PlotConfig) -> list[tuple]:
    """The U.S. chart's FRED series ``us_fred_ahead`` asks together, as ``us_data.fred_ahead`` takes them (``config`` the chart's own)."""
    return [*us_chart_series(config, market_config("us", config, quiet=True)), *us_rate_series(config), *us_payments_series(config)]


def listed_ahead(config: PlotConfig) -> dict[str, list[tuple]]:
    """The requests a drawing of ``config`` lists before it draws, by nation, for the wait line to count (batch 53.4):
    the U.S. chart's FRED series asked together (``us_fred_ahead``), each by the key its request is kept under, those
    with no recent part to ask left out. None when the downloads are not kept, since nothing is then asked together.

    Found live 2026-12-16: four nations with their rates and --payments
    expected 10 s and took 43 s, a drawing of the default charts just before
    having taught the U.S. chart's requests, the series the options add to
    them uncounted. Pure: read from the baked files, asking nothing.
    """
    if not config.show_us or not download_cache_on():
        return {}
    us = config.for_nation("us")
    with chart_ending(us.end):
        return {"us": fred_ahead_keys(_us_fred_series(us))}


@_with_chart_end
def prepare_us(config: PlotConfig) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """Fetch all selected U.S. inputs, trimmed to the end date, in the configured measure; return ``(yields, macro, rates)``.

    With --cur the yields run on to the day's quotes and federal debt daily
    (see ``ratesplot.latest``); the quotes' time is in ``yields.attrs[QUOTE_TIME_ATTR]``.
    ``rates`` are the yield axis's other chosen curves (``ratesplot.rates``).
    """
    _require_start(config)
    _warn_no_yields("us", config)
    _note_gross_debt_drawn("us", config)
    warn_series_coverage(config.start, inputs_earliest("us", config))
    market = market_config("us", config)
    us_fred_ahead(config)  # asked already, as the drawing began, unless the downloads are not kept
    yields, quote_time = extend_us_yields(fetch_us_yields(market), market)
    if not yields.empty:
        yields = yields.loc[yields[DATE_COLUMN] <= config.end]
    yields = with_made_up_rates(yields, "us", config)
    last_yield_date = yields[DATE_COLUMN].max() if not yields.empty else config.end
    rates = rate_curves("us", yields, config)
    # A spread is cut where its yields are (from the start): their own coverage is the one warned about.
    warn_series_coverage(config.start, {curve.label: curve.first for curve in rates if not curve.spread})

    beside = [part.reset_index() for part in _beside("us", config) if part is not None]
    macro = fetch_us_macro(
        config, last_yield_date, beside, trade_for_projection("us", config), share_prices("us", config)
    )
    projection = _projection_notes(macro)
    if not macro.empty:
        macro = macro.loc[macro[DATE_COLUMN] <= config.end]
    population, population_from = _population(fetch_us_population() if config.per_capita or config.population else None, config)
    yields.attrs[QUOTE_TIME_ATTR] = quote_time
    prices, prices_from = _consumer_prices("us", config)
    at_own = own_prices(config, "us") if prices is not None else None
    if at_own is not None:
        warn_series_coverage(config.start, {"Price index of what each level of government buys (for --constant:own)": LEVEL_PRICES_FROM})
    expressed = express(macro, config, US, population, prices, prices_through=prices_from, own_prices=at_own)
    expressed.attrs.update(projection)
    expressed.attrs[EXTRA_CURVES_ATTR] = _extra_curves("us", config, population, population_from)
    return yields, expressed, rates


@_with_chart_end
def prepare_uk(config: PlotConfig) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """Fetch and align all selected UK inputs, in the configured measure; return ``(yields, macro, rates)``.

    As ``prepare_cdn``: date-indexed yields (each term's monthly history
    recorded in ``attrs[uk_data.YIELD_HISTORY_ATTR]``), run on with --cur
    to the day's quotes; the macro curves aligned on their dates and
    projected to a chart's last day as a debt clock is (no market debt
    steers the UK's).
    """
    _require_start(config)
    _warn_no_yields("uk", config)
    _note_gross_debt_drawn("uk", config)
    warn_series_coverage(config.start, inputs_earliest("uk", config))
    market = market_config("uk", config)
    yields, quote_time = extend_cdn_yields(fetch_uk_yields(market), market, "uk", "UK")
    yields = with_made_up_rates(yields, "uk", config)
    rates = rate_curves("uk", yields, config)
    warn_series_coverage(config.start, {curve.label: curve.first for curve in rates if not curve.spread})
    if _levels_drawn("uk", config):
        series = (fetch_uk_components(config), fetch_uk_gdp(config))
    else:
        series = (fetch_uk_debt(config), fetch_uk_gdp(config), fetch_uk_interest(config))
    series += _beside("uk", config)
    parts = [part for part in series if part is not None]
    observed = {column: observed_through(part[column].dropna().index) for part in parts for column in part.columns}
    history = pd.concat(parts, axis=1) if parts else pd.DataFrame()
    aligned = align_macro(yields, series, config)
    # The national debt alone is kept only until general government debt
    # begins, as Canada's federal debt is (cdn_data.align_cdn_macro).
    if UK.federal_debt_column in aligned.columns and UK.debt_column in aligned.columns:
        aligned.loc[aligned[UK.debt_column].notna(), UK.federal_debt_column] = np.nan
    # The current account's credits and debits steered by trade, which the monthly trade release gives a quarter sooner.
    macro = project_to_now(aligned, observed, config, history, trade=trade_for_projection("uk", config), share_prices=share_prices("uk", config))
    projection = _projection_notes(macro)
    population, population_from = _population(fetch_uk_population() if config.per_capita or config.population else None, config)
    yields.attrs[QUOTE_TIME_ATTR] = quote_time
    prices, prices_from = _consumer_prices("uk", config)
    expressed = express(macro, config, UK, population, prices, prices_through=prices_from)
    expressed.attrs.update(projection)
    expressed.attrs[EXTRA_CURVES_ATTR] = _extra_curves("uk", config, population, population_from)
    return yields, expressed, rates


@_with_chart_end
def prepare_de(config: PlotConfig) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """Fetch and align all selected German inputs, in the configured measure; return ``(yields, macro, rates)``.

    As ``prepare_uk``: date-indexed yields (each term's monthly part
    recorded in ``attrs[de_data.YIELD_HISTORY_ATTR]``), run on with --cur
    to the day's quotes; the macro curves aligned on their dates and
    projected to a chart's last day as a debt clock is (no market debt
    steers Germany's).
    """
    _require_start(config)
    _warn_no_yields("de", config)
    _note_gross_debt_drawn("de", config)
    warn_series_coverage(config.start, inputs_earliest("de", config))
    market = market_config("de", config)
    yields, quote_time = extend_cdn_yields(fetch_de_yields(market), market, "de", "German")
    yields = with_made_up_rates(yields, "de", config)
    rates = rate_curves("de", yields, config)
    warn_series_coverage(config.start, {curve.label: curve.first for curve in rates if not curve.spread})
    if _levels_drawn("de", config):
        series = (fetch_de_components(config), fetch_de_gdp(config))
    else:
        series = (fetch_de_debt(config), fetch_de_gdp(config), fetch_de_interest(config))
    series += _beside("de", config)
    parts = [part for part in series if part is not None]
    observed = {column: observed_through(part[column].dropna().index) for part in parts for column in part.columns}
    history = pd.concat(parts, axis=1) if parts else pd.DataFrame()
    aligned = align_macro(yields, series, config)
    macro = project_to_now(aligned, observed, config, history, share_prices=share_prices("de", config))
    projection = _projection_notes(macro)
    population, population_from = _population(fetch_de_population() if config.per_capita or config.population else None, config)
    yields.attrs[QUOTE_TIME_ATTR] = quote_time
    # West Germany's GDP and debt and the population drawn cover other territories before 1960 and at unification (batch 16);
    # the balance of payments' twelve-month sums mix West Germany's months and all of Germany's through 1990-91 (batch 23).
    own_populations = west_german_own_populations(population) if config.per_capita else None
    prices, prices_from = _consumer_prices("de", config)
    expressed = express(macro, config, DE, population, prices, own_populations, prices_through=prices_from)
    expressed.attrs.update(projection)
    expressed.attrs[EXTRA_CURVES_ATTR] = _extra_curves("de", config, population, population_from)
    return yields, expressed, rates


def _euro_preparer(
    nation: EuroNation, metadata: CountryMetadata
) -> Callable[[PlotConfig], tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]]:
    """Return the preparation of a euro-area nation's chart, or Denmark's, Norway's, Sweden's, Poland's, Czechia's, Hungary's, Romania's or the European Union's (batch 14.3, ``euro_data``), named ``prepare_KEY``.

    As ``prepare_de``: date-indexed yields (each monthly term's last date
    recorded in ``attrs[de_data.YIELD_HISTORY_ATTR]``; Portugal's daily since
    9.13, France's since 9.14 after its 10-year's monthly part), not run on
    with --cur (no quote of the nation is read); the macro curves aligned on their dates and projected
    to a chart's last day as Germany's are; the balance of payments is
    Eurostat's quarters (batch 14.3's second stage, ``payments``).
    """
    key = nation.key

    def prepare(config: PlotConfig) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
        _require_start(config)
        _warn_no_yields(key, config)
        _note_gross_debt_drawn(key, config)
        warn_series_coverage(config.start, inputs_earliest(key, config))
        with downloads_of(f"{nation.adjective} yields"):  # several sources' for some (France's, Spain's)
            yields = fetch_yields(nation, market_config(key, config))
        yields = with_made_up_rates(yields, key, config)
        rates = rate_curves(key, yields, config)
        warn_series_coverage(config.start, {curve.label: curve.first for curve in rates if not curve.spread})
        if _levels_drawn(key, config):
            series = (fetch_components(nation, config), fetch_gdp(nation, config))
        else:
            series = (fetch_debt(nation, config), fetch_gdp(nation, config), fetch_interest(nation, config))
        series += _beside(key, config)
        parts = [part for part in series if part is not None]
        observed = {column: observed_through(part[column].dropna().index) for part in parts for column in part.columns}
        history = pd.concat(parts, axis=1) if parts else pd.DataFrame()
        aligned = align_macro(yields, series, config)
        macro = project_to_now(aligned, observed, config, history, share_prices=share_prices(key, config))
        projection = _projection_notes(macro)
        population, population_from = _population(fetch_population(nation) if config.per_capita or config.population else None, config)
        yields.attrs[QUOTE_TIME_ATTR] = None
        prices, prices_from = _consumer_prices(key, config)
        expressed = express(macro, config, metadata, population, prices, None, prices_through=prices_from)
        expressed.attrs.update(projection)
        expressed.attrs[EXTRA_CURVES_ATTR] = _extra_curves(key, config, population, population_from)
        return yields, expressed, rates

    prepare.__name__ = prepare.__qualname__ = f"prepare_{key}"
    prepare.__doc__ = (
        f"Fetch and align all selected {nation.adjective} inputs, in the configured measure; return ``(yields, macro, rates)``"
        " (batch 14.3, ``_euro_preparer``)."
    )
    return _with_chart_end(prepare)


prepare_fr = _euro_preparer(FRANCE, FR)
prepare_pt = _euro_preparer(PORTUGAL, PT)
prepare_it = _euro_preparer(ITALY, IT)
prepare_es = _euro_preparer(SPAIN, ES)
prepare_nl = _euro_preparer(NETHERLANDS, NL)
prepare_fi = _euro_preparer(FINLAND, FI)
prepare_ie = _euro_preparer(IRELAND, IE)
prepare_dk = _euro_preparer(DENMARK, DK)
prepare_no = _euro_preparer(NORWAY, NO)
prepare_se = _euro_preparer(SWEDEN, SE)
prepare_pl = _euro_preparer(POLAND, PL)
prepare_cz = _euro_preparer(CZECHIA, CZ)
prepare_hu = _euro_preparer(HUNGARY, HU)
prepare_ro = _euro_preparer(ROMANIA, RO)
prepare_eu = _euro_preparer(EUROPEAN_UNION, EU)


@_with_chart_end
def prepare_jp(config: PlotConfig) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """Fetch and align all selected Japanese inputs, in the configured measure; return ``(yields, macro, rates)`` (batch 14.3, ``jp_data``).

    As a euro-area nation's (``_euro_preparer``): the Ministry of Finance's
    daily yields, not run on with --cur (no quote of Japan's is read); the
    macro curves aligned on their dates and projected to a chart's last day
    as Germany's are; no interest (none quarterly: decision 188 (9)); the
    balance of payments the Bank of Japan's months, as Germany's.
    """
    _require_start(config)
    _warn_no_yields("jp", config)
    _note_gross_debt_drawn("jp", config)
    warn_series_coverage(config.start, inputs_earliest("jp", config))
    yields = with_made_up_rates(jp_data.fetch_yields(market_config("jp", config)), "jp", config)
    rates = rate_curves("jp", yields, config)
    warn_series_coverage(config.start, {curve.label: curve.first for curve in rates if not curve.spread})
    if _levels_drawn("jp", config):
        series = (jp_data.fetch_components(config), jp_data.fetch_gdp(config))
    else:
        series = (jp_data.fetch_debt(config), jp_data.fetch_gdp(config), jp_data.fetch_interest(config))
    series += _beside("jp", config)
    parts = [part for part in series if part is not None]
    observed = {column: observed_through(part[column].dropna().index) for part in parts for column in part.columns}
    history = pd.concat(parts, axis=1) if parts else pd.DataFrame()
    aligned = align_macro(yields, series, config)
    macro = project_to_now(aligned, observed, config, history, share_prices=share_prices("jp", config))
    projection = _projection_notes(macro)
    population, population_from = _population(jp_data.fetch_population() if config.per_capita or config.population else None, config)
    yields.attrs[QUOTE_TIME_ATTR] = None
    prices, prices_from = _consumer_prices("jp", config)
    expressed = express(macro, config, JP, population, prices, None, prices_through=prices_from)
    expressed.attrs.update(projection)
    expressed.attrs[EXTRA_CURVES_ATTR] = _extra_curves("jp", config, population, population_from)
    return yields, expressed, rates


@_with_chart_end
def prepare_au(config: PlotConfig) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """Fetch and align all selected Australian inputs, in the configured measure; return ``(yields, macro, rates)`` (batch 14.3, ``au_data``).

    As Japan's: the Reserve Bank's yields, month-end before 1995 and daily
    after, not run on with --cur (no quote of Australia's is read); the macro
    curves aligned on their dates and projected to a chart's last day as
    Germany's are; the balance of payments the ABS's quarters.
    """
    _require_start(config)
    _warn_no_yields("au", config)
    _note_gross_debt_drawn("au", config)
    warn_series_coverage(config.start, inputs_earliest("au", config))
    yields = with_made_up_rates(au_data.fetch_yields(market_config("au", config)), "au", config)
    rates = rate_curves("au", yields, config)
    warn_series_coverage(config.start, {curve.label: curve.first for curve in rates if not curve.spread})
    if _levels_drawn("au", config):
        series = (au_data.fetch_components(config), au_data.fetch_gdp(config))
    else:
        series = (au_data.fetch_debt(config), au_data.fetch_gdp(config), au_data.fetch_interest(config))
    series += _beside("au", config)
    parts = [part for part in series if part is not None]
    observed = {column: observed_through(part[column].dropna().index) for part in parts for column in part.columns}
    history = pd.concat(parts, axis=1) if parts else pd.DataFrame()
    aligned = align_macro(yields, series, config)
    macro = project_to_now(aligned, observed, config, history, share_prices=share_prices("au", config))
    projection = _projection_notes(macro)
    population, population_from = _population(au_data.fetch_population() if config.per_capita or config.population else None, config)
    yields.attrs[QUOTE_TIME_ATTR] = None
    prices, prices_from = _consumer_prices("au", config)
    expressed = express(macro, config, AU, population, prices, None, prices_through=prices_from)
    expressed.attrs.update(projection)
    expressed.attrs[EXTRA_CURVES_ATTR] = _extra_curves("au", config, population, population_from)
    return yields, expressed, rates


@_with_chart_end
def prepare_kr(config: PlotConfig) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """Fetch and align all selected South Korean inputs, in the configured measure; return ``(yields, macro, rates)`` (batch 14.3, ``kr_data``).

    As Australia's: the OECD's monthly 10-year, not run on with --cur (no
    quote extends a monthly average, as Norway's); the macro curves aligned
    on their dates and projected to a chart's last day as Germany's are;
    central government's interest gives way to general government's where that
    begins; the balance of payments the IMF's quarters.
    """
    _require_start(config)
    _warn_no_yields("kr", config)
    _note_gross_debt_drawn("kr", config)
    warn_series_coverage(config.start, inputs_earliest("kr", config))
    yields = with_made_up_rates(kr_data.fetch_yields(market_config("kr", config)), "kr", config)
    rates = rate_curves("kr", yields, config)
    warn_series_coverage(config.start, {curve.label: curve.first for curve in rates if not curve.spread})
    if _levels_drawn("kr", config):
        series = (kr_data.fetch_components(config), kr_data.fetch_gdp(config))
    else:
        series = (kr_data.fetch_debt(config), kr_data.fetch_gdp(config), kr_data.fetch_interest(config))
    series += _beside("kr", config)
    parts = [part for part in series if part is not None]
    observed = {column: observed_through(part[column].dropna().index) for part in parts for column in part.columns}
    history = pd.concat(parts, axis=1) if parts else pd.DataFrame()
    aligned = align_macro(yields, series, config)
    # Central government's interest alone is kept only until general government's begins, as the UK's national debt is.
    if KR.central_interest_column in aligned.columns and KR.interest_column in aligned.columns:
        aligned.loc[aligned[KR.interest_column].notna(), KR.central_interest_column] = np.nan
    macro = project_to_now(aligned, observed, config, history, share_prices=share_prices("kr", config))
    projection = _projection_notes(macro)
    population, population_from = _population(kr_data.fetch_population() if config.per_capita or config.population else None, config)
    yields.attrs[QUOTE_TIME_ATTR] = None
    prices, prices_from = _consumer_prices("kr", config)
    expressed = express(macro, config, KR, population, prices, None, prices_through=prices_from)
    expressed.attrs.update(projection)
    expressed.attrs[EXTRA_CURVES_ATTR] = _extra_curves("kr", config, population, population_from)
    return yields, expressed, rates


@_with_chart_end
def prepare_in(config: PlotConfig) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """Fetch and align all selected Indian inputs, in the configured measure; return ``(yields, macro, rates)`` (batch 14.3, ``in_data``).

    As South Korea's, its interest general government's throughout; the
    Reserve Bank of India's figures (yields but the 10-year's, interest, the
    levels) from their bake alone: no drawing asks it anything.
    """
    _require_start(config)
    _warn_no_yields("in", config)
    _note_gross_debt_drawn("in", config)
    warn_series_coverage(config.start, inputs_earliest("in", config))
    yields = with_made_up_rates(in_data.fetch_yields(market_config("in", config)), "in", config)
    rates = rate_curves("in", yields, config)
    warn_series_coverage(config.start, {curve.label: curve.first for curve in rates if not curve.spread})
    if _levels_drawn("in", config):
        series = (in_data.fetch_components(config), in_data.fetch_gdp(config))
    else:
        series = (in_data.fetch_debt(config), in_data.fetch_gdp(config), in_data.fetch_interest(config))
    series += _beside("in", config)
    parts = [part for part in series if part is not None]
    observed = {column: observed_through(part[column].dropna().index) for part in parts for column in part.columns}
    history = pd.concat(parts, axis=1) if parts else pd.DataFrame()
    macro = project_to_now(align_macro(yields, series, config), observed, config, history, share_prices=share_prices("in", config))
    projection = _projection_notes(macro)
    population, population_from = _population(in_data.fetch_population() if config.per_capita or config.population else None, config)
    yields.attrs[QUOTE_TIME_ATTR] = None
    prices, prices_from = _consumer_prices("in", config)
    expressed = express(macro, config, IN, population, prices, None, prices_through=prices_from)
    expressed.attrs.update(projection)
    expressed.attrs[EXTRA_CURVES_ATTR] = _extra_curves("in", config, population, population_from)
    return yields, expressed, rates


@_with_chart_end
def prepare_cn(config: PlotConfig) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """Fetch and align all selected Chinese inputs, in the configured measure; return ``(yields, macro, rates)`` (batch 14.3, ``cn_data``).

    As South Korea's, but daily yields. The Ministry of Finance's figures, the
    World Bank's and the IMF's of interest are from their bake alone: no
    drawing asks the first two anything. The general budgets' interest gives
    way to general government's where that begins.
    """
    _require_start(config)
    _warn_no_yields("cn", config)
    _note_gross_debt_drawn("cn", config)
    warn_series_coverage(config.start, inputs_earliest("cn", config))
    yields = with_made_up_rates(cn_data.fetch_yields(market_config("cn", config)), "cn", config)
    rates = rate_curves("cn", yields, config)
    warn_series_coverage(config.start, {curve.label: curve.first for curve in rates if not curve.spread})
    if _levels_drawn("cn", config):
        series = (cn_data.fetch_components(config), cn_data.fetch_gdp(config))
    else:
        series = (cn_data.fetch_debt(config), cn_data.fetch_gdp(config), cn_data.fetch_interest(config))
    series += _beside("cn", config)
    parts = [part for part in series if part is not None]
    observed = {column: observed_through(part[column].dropna().index) for part in parts for column in part.columns}
    history = pd.concat(parts, axis=1) if parts else pd.DataFrame()
    aligned = align_macro(yields, series, config)
    # The general budgets' interest alone is kept only until general government's begins, as South Korea's central government's.
    if CN.central_interest_column in aligned.columns and CN.interest_column in aligned.columns:
        aligned.loc[aligned[CN.interest_column].notna(), CN.central_interest_column] = np.nan
    macro = project_to_now(aligned, observed, config, history, share_prices=share_prices("cn", config))
    projection = _projection_notes(macro)
    population, population_from = _population(cn_data.fetch_population() if config.per_capita or config.population else None, config)
    yields.attrs[QUOTE_TIME_ATTR] = None
    prices, prices_from = _consumer_prices("cn", config)
    expressed = express(macro, config, CN, population, prices, None, prices_through=prices_from)
    expressed.attrs.update(projection)
    expressed.attrs[EXTRA_CURVES_ATTR] = _extra_curves("cn", config, population, population_from)
    return yields, expressed, rates


@_with_chart_end
def prepare_mx(config: PlotConfig) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """Fetch and align all selected Mexican inputs, in the configured measure; return ``(yields, macro, rates)`` (batch 14.3, ``mx_data``).

    As China's, but that all Banco de México's series of the chart are asked
    for together, with Terry's token, or read from the daily bake without one
    (``mx_data.chart_asked_together``). The World Bank's debts are from their
    bake alone. The federal government's debt gives way to general
    government's where that begins.
    """
    _require_start(config)
    with mx_data.chart_asked_together(config, market_config("mx", config, quiet=True)):
        _warn_no_yields("mx", config)
        _note_gross_debt_drawn("mx", config)
        warn_series_coverage(config.start, inputs_earliest("mx", config))
        yields = with_made_up_rates(mx_data.fetch_yields(market_config("mx", config)), "mx", config)
        rates = rate_curves("mx", yields, config)
        warn_series_coverage(config.start, {curve.label: curve.first for curve in rates if not curve.spread})
        if _levels_drawn("mx", config):
            series = (mx_data.fetch_components(config), mx_data.fetch_gdp(config))
        else:
            series = (mx_data.fetch_debt(config), mx_data.fetch_gdp(config), mx_data.fetch_interest(config))
        series += _beside("mx", config)
        parts = [part for part in series if part is not None]
        observed = {column: observed_through(part[column].dropna().index) for part in parts for column in part.columns}
        history = pd.concat(parts, axis=1) if parts else pd.DataFrame()
        aligned = align_macro(yields, series, config)
        # The federal debt alone is kept only until general government's begins, as the UK's national debt is.
        if MX.federal_debt_column in aligned.columns and MX.debt_column in aligned.columns:
            aligned.loc[aligned[MX.debt_column].notna(), MX.federal_debt_column] = np.nan
        macro = project_to_now(aligned, observed, config, history, share_prices=share_prices("mx", config))
        projection = _projection_notes(macro)
        population, population_from = _population(mx_data.fetch_population() if config.per_capita or config.population else None, config)
        yields.attrs[QUOTE_TIME_ATTR] = None
        prices, prices_from = _consumer_prices("mx", config)
        expressed = express(macro, config, MX, population, prices, None, prices_through=prices_from)
        expressed.attrs.update(projection)
        expressed.attrs[EXTRA_CURVES_ATTR] = _extra_curves("mx", config, population, population_from)
    return yields, expressed, rates


@_with_chart_end
def prepare_za(config: PlotConfig) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """Fetch and align all selected South African inputs, in the configured measure; return ``(yields, macro, rates)`` (batch 14.3, ``za_data``).

    As India's, its debt and interest the national government's; it has no
    levels of government, so its aggregate lines are drawn whatever levels
    are chosen for every chart, with a note. General government's debt from its
    bake alone: no drawing asks the World Bank.
    """
    _require_start(config)
    _warn_no_yields("za", config)
    _note_gross_debt_drawn("za", config)
    warn_series_coverage(config.start, inputs_earliest("za", config))
    yields = with_made_up_rates(za_data.fetch_yields(market_config("za", config)), "za", config)
    rates = rate_curves("za", yields, config)
    warn_series_coverage(config.start, {curve.label: curve.first for curve in rates if not curve.spread})
    _levels_drawn("za", config)  # none: the note alone
    series = (za_data.fetch_debt(config), za_data.fetch_gdp(config), za_data.fetch_interest(config), *_beside("za", config))
    parts = [part for part in series if part is not None]
    observed = {column: observed_through(part[column].dropna().index) for part in parts for column in part.columns}
    history = pd.concat(parts, axis=1) if parts else pd.DataFrame()
    macro = project_to_now(align_macro(yields, series, config), observed, config, history, share_prices=share_prices("za", config))
    projection = _projection_notes(macro)
    population, population_from = _population(za_data.fetch_population() if config.per_capita or config.population else None, config)
    yields.attrs[QUOTE_TIME_ATTR] = None
    prices, prices_from = _consumer_prices("za", config)
    expressed = express(macro, config, ZA, population, prices, None, prices_through=prices_from)
    expressed.attrs.update(projection)
    expressed.attrs[EXTRA_CURVES_ATTR] = _extra_curves("za", config, population, population_from)
    return yields, expressed, rates


@_with_chart_end
def prepare_br(config: PlotConfig) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """Fetch and align all selected Brazilian inputs, in the configured measure; return ``(yields, macro, rates)`` (batch 14.3, ``br_data``).

    As Mexico's, with each source asked by itself. Every series begins in
    1995 or after (``br_data.BRAZIL_FROM``).
    """
    _require_start(config)
    _warn_no_yields("br", config)
    _note_gross_debt_drawn("br", config)
    warn_series_coverage(config.start, inputs_earliest("br", config))
    yields = with_made_up_rates(br_data.fetch_yields(market_config("br", config)), "br", config)
    rates = rate_curves("br", yields, config)
    warn_series_coverage(config.start, {curve.label: curve.first for curve in rates if not curve.spread})
    if _levels_drawn("br", config):
        series = (br_data.fetch_components(config), br_data.fetch_gdp(config))
    else:
        series = (br_data.fetch_debt(config), br_data.fetch_gdp(config), br_data.fetch_interest(config))
    series += _beside("br", config)
    parts = [part for part in series if part is not None]
    observed = {column: observed_through(part[column].dropna().index) for part in parts for column in part.columns}
    history = pd.concat(parts, axis=1) if parts else pd.DataFrame()
    macro = project_to_now(align_macro(yields, series, config), observed, config, history, share_prices=share_prices("br", config))
    projection = _projection_notes(macro)
    population, population_from = _population(br_data.fetch_population() if config.per_capita or config.population else None, config)
    yields.attrs[QUOTE_TIME_ATTR] = None
    prices, prices_from = _consumer_prices("br", config)
    expressed = express(macro, config, BR, population, prices, None, prices_through=prices_from)
    expressed.attrs.update(projection)
    expressed.attrs[EXTRA_CURVES_ATTR] = _extra_curves("br", config, population, population_from)
    return yields, expressed, rates


@_with_chart_end
def prepare_ch(config: PlotConfig) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """Fetch and align all selected Swiss inputs, in the configured measure; return ``(yields, macro, rates)`` (batch 14.3, ``ch_data``).

    As Brazil's, with one debt. The Swiss National Bank is asked nothing: its
    figures are the daily job's (``snb_data``).
    """
    _require_start(config)
    _warn_no_yields("ch", config)
    _note_gross_debt_drawn("ch", config)
    warn_series_coverage(config.start, inputs_earliest("ch", config))
    yields = with_made_up_rates(ch_data.fetch_yields(market_config("ch", config)), "ch", config)
    rates = rate_curves("ch", yields, config)
    warn_series_coverage(config.start, {curve.label: curve.first for curve in rates if not curve.spread})
    if _levels_drawn("ch", config):
        series = (ch_data.fetch_components(config), ch_data.fetch_gdp(config))
    else:
        series = (ch_data.fetch_debt(config), ch_data.fetch_gdp(config), ch_data.fetch_interest(config))
    series += _beside("ch", config)
    parts = [part for part in series if part is not None]
    observed = {column: observed_through(part[column].dropna().index) for part in parts for column in part.columns}
    history = pd.concat(parts, axis=1) if parts else pd.DataFrame()
    macro = project_to_now(align_macro(yields, series, config), observed, config, history, share_prices=share_prices("ch", config))
    projection = _projection_notes(macro)
    population, population_from = _population(ch_data.fetch_population() if config.per_capita or config.population else None, config)
    yields.attrs[QUOTE_TIME_ATTR] = None
    prices, prices_from = _consumer_prices("ch", config)
    expressed = express(macro, config, CH, population, prices, None, prices_through=prices_from)
    expressed.attrs.update(projection)
    expressed.attrs[EXTRA_CURVES_ATTR] = _extra_curves("ch", config, population, population_from)
    return yields, expressed, rates


@_with_chart_end
def prepare_nz(config: PlotConfig) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """Fetch and align all selected New Zealand inputs, in the configured measure; return ``(yields, macro, rates)`` (batch 14.3, ``nz_data``).

    As Switzerland's, with one debt; its interest and its levels by the fiscal
    year, its consumer prices by the quarter.
    """
    _require_start(config)
    _warn_no_yields("nz", config)
    _note_gross_debt_drawn("nz", config)
    warn_series_coverage(config.start, inputs_earliest("nz", config))
    yields = with_made_up_rates(nz_data.fetch_yields(market_config("nz", config)), "nz", config)
    rates = rate_curves("nz", yields, config)
    warn_series_coverage(config.start, {curve.label: curve.first for curve in rates if not curve.spread})
    if _levels_drawn("nz", config):
        series = (nz_data.fetch_components(config), nz_data.fetch_gdp(config))
    else:
        series = (nz_data.fetch_debt(config), nz_data.fetch_gdp(config), nz_data.fetch_interest(config))
    series += _beside("nz", config)
    parts = [part for part in series if part is not None]
    observed = {column: observed_through(part[column].dropna().index) for part in parts for column in part.columns}
    history = pd.concat(parts, axis=1) if parts else pd.DataFrame()
    macro = project_to_now(align_macro(yields, series, config), observed, config, history, share_prices=share_prices("nz", config))
    projection = _projection_notes(macro)
    population, population_from = _population(nz_data.fetch_population() if config.per_capita or config.population else None, config)
    yields.attrs[QUOTE_TIME_ATTR] = None
    prices, prices_from = _consumer_prices("nz", config)
    expressed = express(macro, config, NZ, population, prices, None, prices_through=prices_from)
    expressed.attrs.update(projection)
    expressed.attrs[EXTRA_CURVES_ATTR] = _extra_curves("nz", config, population, population_from)
    return yields, expressed, rates


@_with_chart_end
def prepare_is(config: PlotConfig) -> tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]:
    """Fetch and align all selected Icelandic inputs, in the configured measure; return ``(yields, macro, rates)`` (batch 14.3, ``is_data``).

    As New Zealand's; its debt and its levels' by the year, its interest and
    GDP by the quarter.
    """
    _require_start(config)
    _warn_no_yields("is", config)
    _note_gross_debt_drawn("is", config)
    warn_series_coverage(config.start, inputs_earliest("is", config))
    yields = with_made_up_rates(is_data.fetch_yields(market_config("is", config)), "is", config)
    rates = rate_curves("is", yields, config)
    warn_series_coverage(config.start, {curve.label: curve.first for curve in rates if not curve.spread})
    if _levels_drawn("is", config):
        series = (is_data.fetch_components(config), is_data.fetch_gdp(config))
    else:
        series = (is_data.fetch_debt(config), is_data.fetch_gdp(config), is_data.fetch_interest(config))
    series += _beside("is", config)
    parts = [part for part in series if part is not None]
    observed = {column: observed_through(part[column].dropna().index) for part in parts for column in part.columns}
    history = pd.concat(parts, axis=1) if parts else pd.DataFrame()
    macro = project_to_now(align_macro(yields, series, config), observed, config, history, share_prices=share_prices("is", config))
    projection = _projection_notes(macro)
    population, population_from = _population(is_data.fetch_population() if config.per_capita or config.population else None, config)
    yields.attrs[QUOTE_TIME_ATTR] = None
    prices, prices_from = _consumer_prices("is", config)
    expressed = express(macro, config, IS, population, prices, None, prices_through=prices_from)
    expressed.attrs.update(projection)
    expressed.attrs[EXTRA_CURVES_ATTR] = _extra_curves("is", config, population, population_from)
    return yields, expressed, rates


@dataclass(frozen=True)
class Country:
    """Everything needed to produce one country's chart."""

    key: str  # short name, as used for its tab and output file
    show_field: str  # PlotConfig field that selects it
    metadata: CountryMetadata
    prepare: Callable[[PlotConfig], tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]]
    draw_yield_lines: YieldLineDrawer


# In drawing order (Canadian, then U.S., then the UK's, Germany's, France's, Portugal's, Italy's, Spain's, the
# Netherlands', Japan's, Australia's, Finland's, Ireland's, Denmark's, Norway's, South Korea's, India's, China's,
# Mexico's, South Africa's, Brazil's, Switzerland's, Sweden's, New Zealand's, Iceland's, Poland's, Czechia's, Hungary's, Romania's and the European Union's), as the command line always has.
COUNTRIES: tuple[Country, ...] = (
    Country("cdn", "show_cdn", CDN, prepare_cdn, add_canadian_yield_lines),
    Country("us", "show_us", US, prepare_us, add_us_yield_lines),
    Country("uk", "show_uk", UK, prepare_uk, add_uk_yield_lines),
    Country("de", "show_de", DE, prepare_de, add_de_yield_lines),
    Country("fr", "show_fr", FR, prepare_fr, add_fr_yield_lines),
    Country("pt", "show_pt", PT, prepare_pt, add_pt_yield_lines),
    Country("it", "show_it", IT, prepare_it, add_it_yield_lines),
    Country("es", "show_es", ES, prepare_es, add_es_yield_lines),
    Country("nl", "show_nl", NL, prepare_nl, add_nl_yield_lines),
    Country("jp", "show_jp", JP, prepare_jp, add_jp_yield_lines),
    Country("au", "show_au", AU, prepare_au, add_au_yield_lines),
    Country("fi", "show_fi", FI, prepare_fi, add_fi_yield_lines),
    Country("ie", "show_ie", IE, prepare_ie, add_ie_yield_lines),
    Country("dk", "show_dk", DK, prepare_dk, add_dk_yield_lines),
    Country("no", "show_no", NO, prepare_no, add_no_yield_lines),
    Country("kr", "show_kr", KR, prepare_kr, add_kr_yield_lines),
    Country("in", "show_in", IN, prepare_in, add_in_yield_lines),
    Country("cn", "show_cn", CN, prepare_cn, add_cn_yield_lines),
    Country("mx", "show_mx", MX, prepare_mx, add_mx_yield_lines),
    Country("za", "show_za", ZA, prepare_za, add_za_yield_lines),
    Country("br", "show_br", BR, prepare_br, add_br_yield_lines),
    Country("ch", "show_ch", CH, prepare_ch, add_ch_yield_lines),
    Country("se", "show_se", SE, prepare_se, add_se_yield_lines),
    Country("nz", "show_nz", NZ, prepare_nz, add_nz_yield_lines),
    Country("is", "show_is", IS, prepare_is, add_is_yield_lines),
    Country("pl", "show_pl", PL, prepare_pl, add_pl_yield_lines),
    Country("cz", "show_cz", CZ, prepare_cz, add_cz_yield_lines),
    Country("hu", "show_hu", HU, prepare_hu, add_hu_yield_lines),
    Country("ro", "show_ro", RO, prepare_ro, add_ro_yield_lines),
    Country("eu", "show_eu", EU, prepare_eu, add_eu_yield_lines),
    # Gold, silver, platinum and palladium (54.14, 56.2 (c)), last: with --fx or without since 56.1.
    Country("xau", "show_xau", XAU, partial(prepare_commodity, key="xau"), add_commodity_yield_lines),
    Country("xag", "show_xag", XAG, partial(prepare_commodity, key="xag"), add_commodity_yield_lines),
    *(Country(each.key, f"show_{each.key}", each, partial(prepare_commodity, key=each.key), add_commodity_yield_lines) for each in (XPT, XPD)),
    # The energy prices (56.2) and the monthly ones, as the two are.
    *(Country(each.key, f"show_{each.key}", each, partial(prepare_commodity, key=each.key), add_commodity_yield_lines) for each in COMMODITY_METADATA),
    # The nations' share-price indexes (batch 57), the same way.
    *(Country(key, f"show_{key}", metadata, partial(prepare_shares, key=key), add_commodity_yield_lines) for key, metadata in SHARES_METADATA.items()),
    # The largest companies (14.0), the same way.
    *(Country(key, f"show_{key}", metadata, partial(prepare_company, key=key), add_commodity_yield_lines) for key, metadata in COMPANY_METADATA.items()),
)
# The private indexes' (batch 57.1), apart: the window's alone (``PlotConfig.private_indexes``), and in no dates found nor download made ahead.
PRIVATE_COUNTRIES: tuple[Country, ...] = tuple(
    Country(key, f"show_{key}", metadata, partial(prepare_shares, key=key), add_commodity_yield_lines) for key, metadata in PRIVATE_METADATA.items())


# ---------------------------------------------------------------------------
# The automatic start (no --start)
# ---------------------------------------------------------------------------


def from_a_year_before(config: PlotConfig) -> PlotConfig:
    """``config`` reading, and drawing its lines, from a year before Start where they are made their TTM changes (--ttm, batch 54.17), so that the window's first year has its change; as it is otherwise."""
    if not config.ttm or config.start is None:
        return config
    return replace(config, start=config.start - pd.DateOffset(years=1))


def _require_start(config: PlotConfig) -> None:
    """Refuse a config whose automatic start has not been found yet (``resolve_start``)."""
    if config.start is None:
        raise ValueError("the start date is automatic: call plotting.resolve_start(config) before preparing a chart")


def _note_gross_debt_drawn(country: str, config: PlotConfig) -> None:
    """Note a chart drawing its gross debt where none of the aggregate debts chosen is its own (``--aggregate:net`` on Canada's; batch 10.4)."""
    nation = nation_by_key(country)
    levels = nation.view("components", config.components)
    has = {*nation.debt_aggregates, *(("market",) if country in MARKET_VALUE_ALONE else ())}
    if config.include_debt and not levels and not set(config.debt_aggregates) & has:
        words = " or ".join(DEBT_AGGREGATE_WORDS[item] for item in config.debt_aggregates)
        print(f"  Note: {nation.name} has no {words} debt; its gross debt is drawn.")


def _levels_drawn(country: str, config: PlotConfig) -> str:
    """Return the levels of government a chart draws (``Nation.view``): those chosen that it has.

    None where it has none of them, so its aggregate lines are drawn, with
    a note (batch 10.5: the UK and "p", where it drew nothing for debt and
    interest before).
    """
    nation = nation_by_key(country)
    levels = nation.view("components", config.components)
    if config.components and not levels:
        print(f"  Note: {nation.name} has none of the levels chosen ({config.components}); its aggregate lines are drawn.")
    return levels


def _warn_no_yields(country: str, config: PlotConfig) -> None:
    """Warn when the yield curves are on but the chart has none of the chosen terms (``rates.warn_none_drawn``).

    A chosen term it lacks among others is the fetcher's note; this is the
    case where none is left, so the chart draws no yield.
    """
    nation = nation_by_key(country)
    if config.include_yield and not nation.view("yield_terms", config.yield_terms):
        warn_none_drawn(country, "yield", f"none of its yield terms ({','.join(nation.yield_terms)}) is chosen")


def curve_first_dates(
    yields: pd.DataFrame, macro: pd.DataFrame, rates: list[RateCurve], config: PlotConfig, metadata: CountryMetadata
) -> dict[str, pd.Timestamp]:
    """Return the first date on which each curve ``draw_country`` would draw has a value, by its legend label.

    ``yields`` and ``macro`` are as ``prepare_*`` returns them (the Canadian
    yields are date-indexed, the other frames have a ``DATE`` column). The
    curves are every yield tenor, if yields are chosen, and each chosen
    right-axis curve (``metadata.macro_specs``) in the chosen measure: under
    -r debt begins where both debt and GDP do; the yield axis's other curves
    (``rates``), which are there only when chosen; and the extra axes'
    curves (``ExtraCurve``), there only when chosen too.
    """
    firsts: dict[str, pd.Timestamp] = {}

    def note(frame: pd.DataFrame, dates: pd.DatetimeIndex, column: str, label: str) -> None:
        if column in frame.columns:
            has_value = frame[column].notna().to_numpy()
            if has_value.any():
                firsts[label] = dates[has_value][0]

    if config.yield_columns and not yields.empty:
        dates = pd.DatetimeIndex(yields[DATE_COLUMN] if DATE_COLUMN in yields.columns else yields.index)
        for column in config.yield_columns:
            note(yields, dates, column, yield_label(column, metadata.key, config.start, config.end))
    if not macro.empty:
        dates = pd.DatetimeIndex(macro[DATE_COLUMN])
        for _key, enabled, column, label in metadata.macro_specs(config):
            if enabled:
                note(macro, dates, column, label)
    for curve in rates:
        firsts[curve.label] = curve.first
    extras = macro.attrs.get(EXTRA_CURVES_ATTR, ())
    for extra in extras:
        if any(other.estimated and _named_by_the_listed(other, [extra]) for other in extras):
            continue  # a company's estimates begin before its listed line (14.0)
        if not extra.values.empty:
            firsts[extra.label] = extra.values.index[0]
    return firsts


def end_to_resolve(config: PlotConfig) -> bool:
    """Whether ``config``'s End is blank and could be later than today (``resolve_end``): a chart shown draws its policy target, or a curve that follows it."""
    return config.end_blank and any(
        getattr(config, country.show_field) and draws_announced(country.key, config.for_nation(country.key))
        for country in COUNTRIES
    )


def resolve_end(config: PlotConfig) -> PlotConfig:
    """Return ``config`` with its blank End found (batch 32.4); as it is when --end was given.

    Decision 84 (Terry, 2026-10-28): a blank End is "the greater of the
    latest held date and today's date", the latest held for a series "currently
    on the display (not some other nation, either)", and one End for every
    chart shown: "if one of the ticked nations has to go later than today for a
    blank end date, it would be simpler for everyone if they all did so". Of
    the series drawn only a policy target can hold a value after today: a
    change its bank has announced (batch 32.1, 32.2) or a bank's own series
    dated ahead; the others end by today, but for the curves that follow the
    target, which carry its change from the same day (32.5). So each chart
    shown that draws its target, or a curve following it
    (``rates.draws_announced``), has the target read with its announcements
    (``rates.policy_target_last``), side by side and silently, as the
    automatic start's trial pass is: the drawing reads the same and says what
    it reads. A target that cannot be read is left out here; its chart says
    why.
    """
    if not end_to_resolve(config):
        return config
    targets = [
        country.key for country in COUNTRIES
        if getattr(config, country.show_field) and draws_announced(country.key, config.for_nation(country.key))
    ]
    with silent_pass():
        lasts = in_parallel([task_for_nation(key, partial(policy_target_last, key)) for key in targets])
    latest = max((last for last in lasts if isinstance(last, pd.Timestamp)), default=None)
    if latest is None or latest <= config.end:
        return config
    print(f"End {latest:%Y-%m-%d}, the last day a rate drawn holds (a change announced); a blank End is today or later.")
    return replace(config, end=latest)


def resolve_start(config: PlotConfig, *, front: str | None = None) -> PlotConfig:
    """Return ``config`` with its blank End (``resolve_end``) and its automatic start found; as it is when both were given.

    Terry, 2026-09-29: without -s the start is "the oldest date that fully
    populates the curves that were specified", with no curve missing at the
    left; from that country's curves under -u or -c alone, otherwise from
    both countries' together. So each chosen country is prepared from
    ``EARLIEST_DATA_START``, the first date of each curve it would draw is
    read off (``curve_first_dates``), and the start is the latest of them.
    Terry, 2026-10-06: the start is then no earlier than
    ``DEFAULT_START_FLOOR``, unless the chart ends less than
    ``MIN_WINDOW_DAYS`` after that date; set to a date before
    ``EARLIEST_DATA_START``, the floor never applies and this is the rule of
    2026-09-29. The charts are then
    prepared from the start exactly as with -s set to it (the command line
    and the window keep the downloads for that second pass).

    The trial pass still begins at ``EARLIEST_DATA_START``, not at the floor:
    prepared from the floor, every curve would seem to begin there (the frames
    open with a row carrying the value then in effect), and the U.S. yields on
    the first trading day after it.

    The trial pass runs without --cur, which only adds values after the data
    end. It prints nothing: the real pass fetches the same data and prints
    the same progress and warnings. Only the calling thread's output is
    discarded (``console``): the window's main thread, or another visitor's
    drawing on the web page, prints as before. A curve that begins within
    ``MIN_WINDOW_DAYS`` of the end, or after it, cannot be whole in any
    window: it is left out of the choice (and said so), and drawn from where
    it begins, if at all. A country whose data cannot be prepared at all (a
    source down, 2026-10-21) is left out of the choice, with a warning; its
    chart's own drawing then fails and says why, and the others are drawn.

    The trial pass prepares the chosen nations side by side (batch 19.1,
    ``http.in_parallel``): it makes a drawing's first downloads, which
    mostly wait on the network, and the nations' sources are different
    hosts. Each host still gets one request at a time. With the start given
    there is no trial pass, and the downloads are made side by side all the
    same (``_download_side_by_side``).

    Under --ttm (batch 54.17) a curve counts from a year after its first
    value, where its change over twelve months begins.

    The End is found first, since the automatic start depends on it. Before
    it, the U.S. chart's FRED series are asked together (``us_fred_ahead``,
    batch 54.8 (a)): the End's reading of the Fed's range among them.

    ``front`` (54.39): the chart to be drawn first, the others after it, by
    the window and the page. The dates alone are then found here: with a
    start given nothing is downloaded side by side (``download_others`` does
    it once the front chart is shown), nor are the U.S. series asked, unless
    that chart is the front one or the End or the start needs them.
    """
    if config.show_us and (front in (None, "us") or config.start is None or end_to_resolve(config)):
        us_fred_ahead(config.for_nation("us"))
    config = resolve_end(config)
    if config.start is not None:
        if front is None:
            _download_side_by_side(config)
        return config
    trial = replace(config, start=EARLIEST_DATA_START, current=False)
    firsts: dict[tuple[str, str], pd.Timestamp] = {}  # (country, curve label) -> first date
    unprepared: list[str] = []
    chosen = [country for country in COUNTRIES if getattr(config, country.show_field)]
    with silent_pass():
        prepared = in_parallel([task_for_nation(country.key, partial(country.prepare, trial.for_nation(country.key))) for country in chosen])
        for country, outcome in zip(chosen, prepared):
            if isinstance(outcome, Exception):  # warned of below, out of the silenced pass
                unprepared.append(f"{country.metadata.country_name} ({type(outcome).__name__}: {outcome})")
                continue
            yields, macro, rates = outcome
            own = trial.for_nation(country.key)
            for label, first in curve_first_dates(yields, macro, rates, own, country.metadata).items():
                firsts[(country.metadata.country_name, label)] = first
            for extra in macro.attrs.get(EXTRA_CURVES_ATTR, ()) if config.ttm and nation_by_key(country.key).company else ():
                # Its first change, on a date of its own a year after its first quarter to some days (14.1); a year is added below.
                if (country.metadata.country_name, extra.label) in firsts and (changed := first_with_a_year_before(extra.values.index)) is not None:
                    firsts[(country.metadata.country_name, extra.label)] = changed - pd.DateOffset(years=1)
    if config.ttm:  # a curve's change over twelve months begins a year after the curve (batch 54.17)
        firsts = {curve: first + pd.DateOffset(years=1) for curve, first in firsts.items()}
    for which in unprepared:
        print(f"  Warning: no data could be prepared for the chart of {which}; the start is found without it.")
    # The real yields never hold the automatic start back (batch 50.2; Terry, 2026-11-26, decision 189: "Yes,
    # exempt them"): young markets in every nation (the U.S. 30-year from 2010, the UK's from 2016), one that
    # begins later is drawn from where it begins, the coverage warning naming it. Unless they are all there is.
    # Nor do the made-up real rates, which begin at their bank's first target (batch 51.4 (b)) or at their nation's
    # index (51.6); the message names which were passed over.
    exempt = {
        kind: {yield_label(YIELD_TERMS[term], country.key) for country in chosen for term in terms}
        for kind, terms in (
            ("the real yields", REAL_YIELD_TERMS),
            ("the yields less the target", LESS_TARGET_TERMS),
            ("the yields less later inflation", LESS_LATER_TERMS),
        )
    }
    held = {curve: first for curve, first in firsts.items() if not any(curve[1] in labels for labels in exempt.values())}
    passed_over = [kind for kind, labels in exempt.items() if any(curve[1] in labels for curve in firsts)]
    but_real = f" but {' and '.join(passed_over)}" if held and len(held) < len(firsts) else ""
    if held:
        firsts = held

    has = "has its change over twelve months" if config.ttm else "has data"

    def named(curves: list[tuple[str, str]]) -> str:
        """``5-Year Yield and 10-Year Yield (Canada)``, one bracket per country."""
        countries = dict.fromkeys(country for country, _label in curves)
        return "; ".join(
            f"{' and '.join(label for c, label in curves if c == country)} ({country})" for country in countries
        )

    latest_start = config.end - pd.Timedelta(days=MIN_WINDOW_DAYS)
    whole = {curve: first for curve, first in firsts.items() if first <= latest_start}
    late = [curve for curve, first in firsts.items() if first > latest_start]
    left_out = f"; beginning after {latest_start:%Y-%m-%d}, too late to count for this end: {named(late)}" if late else ""
    if not whole:
        print(f"  Warning: no chosen curve begins by {latest_start:%Y-%m-%d}; the chart shows the last {MIN_WINDOW_DAYS} days{left_out}.")
        return replace(config, start=latest_start)
    start = max(whole.values())
    floor = config.setting("auto-start")
    if start < floor <= latest_start:
        print(f"Start {floor:%Y-%m-%d}, the default start; every chosen curve{but_real} {has} by then{left_out}.")
        return replace(config, start=floor)
    # The curves begin after the floor, or the chart ends too soon after it.
    before_floor = ""
    if floor > latest_start:
        when = "before" if floor > config.end else f"less than {MIN_WINDOW_DAYS} days after"
        before_floor = f" (the chart ends {when} the default start, {floor:%Y-%m-%d})"
    last = [curve for curve, first in whole.items() if first == start]
    print(f"Start {start:%Y-%m-%d}, the first date on which every chosen curve{but_real} {has}{before_floor}; the last to begin: {named(last)}{left_out}.")
    return replace(config, start=start)


def download_others(config: PlotConfig, keys: Iterable[str]) -> None:
    """Make the downloads of the charts ``keys``, those behind the front one (54.39), as ``resolve_start`` makes every chart's where none is drawn first."""
    keys = tuple(keys)
    if "us" in keys:
        us_fred_ahead(config.for_nation("us"))
    _download_side_by_side(config, keys)


def _download_side_by_side(config: PlotConfig, keys: Iterable[str] | None = None) -> None:
    """Make the chosen nations' downloads side by side, before their charts are drawn one after another (batch 19.1); of those of ``keys`` alone, if given.

    For a start given (-s, a shared link's address): without a trial pass,
    each chart would wait on its own downloads in turn. So the nations are
    prepared now, side by side and silently, as the trial pass does, and the
    charts then find their downloads in the cache; a failure is not asked
    for again in the same drawing (``http._cached``). Only with two nations
    or more, and with the download cache on (the window, the web page): a
    command line with -s keeps no downloads, and would make them all twice.
    Without --cur, whose quotes of the moment are never cached.
    """
    chosen = [country for country in COUNTRIES if getattr(config, country.show_field) and (keys is None or country.key in keys)]
    if len(chosen) < 2 or not download_cache_on():
        return
    quiet = from_a_year_before(replace(config, current=False))
    with silent_pass():
        in_parallel([task_for_nation(country.key, partial(country.prepare, quiet.for_nation(country.key))) for country in chosen])


def chart_config(config: PlotConfig, key: str) -> PlotConfig:
    """Return the config nation ``key``'s chart is drawn with: its own choices over the shared ones (``for_nation``), in the currency it is drawn in.

    The master currency's rate asked for once (``in_master_currency``),
    then Top and Bottom in the chart's currency (``limits_in_chart_currency``).
    Every drawing of a chart takes it: the window's, the page's, ``--save``'s
    and the plain windows' (``build_figure``, the ``run_*``, a refresh). The
    automatic start's trial pass and the downloads made side by side take
    the shared config, which converts nothing: a conversion moves no date.
    """
    own = config.for_nation(key)
    if own.ttm:  # TTM changes (batch 54.17): the limits are the curves' own, and each axis fits its changes
        own = replace(own, **dict.fromkeys(LIMIT_FIELDS))
    return limits_in_chart_currency(in_master_currency(own, key), key)


def in_master_currency(config: PlotConfig, key: str) -> PlotConfig:
    """Return nation ``key``'s chart config with its conversion to the master currency (``PlotConfig.master_conversion``; batch 30), if it is converted.

    Plan 30.1: each chart but the master's own, "at the rate of the End
    date, the latest on or before it (fx.rate, as 18.3)", or each amount at
    its own date's (--no-end-rates, 54.18; ``conversion_to``); the message log
    gives the rate as 18.3 gives a limit's. Where no rate is known by the
    End (the pound before 1791, the Canadian dollar before 1858, the euro
    before 1948-06-21) the chart stays in its own currency, with a warning.
    ``config`` is the nation's own (``for_nation``).
    """
    master = config.master_for(key)
    if master is None:
        return replace(config, master_conversion=None) if config.master_conversion is not None else config
    nation = nation_by_key(key)
    found = conversion_to(master, money_of(key), config, by_date=not config.end_rates)
    if found is None:
        print(
            f"  Warning: no {nation.currency} to {master} rate on or before {config.end:%Y-%m-%d}; "
            f"the {nation.adjective} chart is drawn in {nation.currency}, not the master currency."
        )
        return replace(config, master_conversion=None)
    print(f"  The {nation.adjective} chart in {master}, the master currency{rate_said(found)}.")
    return replace(config, master_conversion=found)


def conversion_to(currency: str, own: str, config: PlotConfig, *, by_date: bool) -> MasterConversion | None:
    """The conversion of amounts in ``own`` (a nation's money, ``fx.money_of``) to ``currency`` on ``config``'s chart: at the End's rate, the latest on or before it (``fx.rate``); None where none is known by then.

    ``by_date`` (--no-end-rates, batch 54.18): with the rate on every date
    there is one, for each amount to be converted at its own date's, or at
    constant prices at its month's average (``measures.rates_on``). A chart
    ending before the first rate then takes the first ("whether forward or
    backward in time from the required date"). A euro nation's amounts before
    1999 go by its own currency then (13.1); into the euro itself they are
    converted to that day alone, the two being one since.
    """
    # A chart that ended long ago asks nothing for the recent part (19.2 (b)).
    end = config.end
    with chart_ending(end):
        rates = None
        if by_date:
            fred_ahead_for((currency, own))  # FRED's rates asked together, then read in turn
            rates = units_per_unit(currency, own, until=end).dropna()
        found = rate(own, currency, end)
    code = code_of(own)
    if rates is None or rates.empty:
        return None if found is None else MasterConversion(currency, code, found.value, found.dated, found.source)
    if currency == code:
        before = rates.loc[: EURO_FROM - pd.Timedelta(days=1)]
        rates = pd.concat([before, pd.Series([1.0], index=pd.DatetimeIndex([EURO_FROM]))]) if end >= EURO_FROM else before
    if found is None:
        found = Rate(float(rates.iloc[0]), rates.index[0], "the first there is")
    source = "the euro itself" if currency == code and end >= EURO_FROM else found.source
    if code != own and end >= EURO_FROM > rates.index[0]:
        source = f"{source}; before 1999 {own_before_euro(own.partition(':')[2]).source}"
    return MasterConversion(currency, code, found.value, found.dated, source, rates, monthly=config.constant_prices)


def rate_said(conversion: MasterConversion) -> str:
    """How the message log says at what rate a chart is converted, after its currency: ": 0.72134 USD per CAD on 2026-10-16 (FRED DEXCAUS)"; at each date's (54.18) ", each amount at its own date's rate, from 1971-01-04 to ...", at constant prices its month's average."""
    per = f"{conversion.currency} per {conversion.own}"
    if conversion.currency == conversion.own:  # a euro nation's amounts before 1999, in the euro as the program takes it then (13.1)
        per = f"{conversion.currency} at the German mark's rate per {conversion.own} at its own currency's"
    rates = conversion.by_date
    if conversion.currency in COMPANY_NAMES:  # what one is worth, not the part of it a dollar buys (14.0)
        last = f"{company_price(conversion.rate)} {conversion.own} each on {conversion.dated:%Y-%m-%d} ({conversion.source})"
        return f": {last}" if rates is None else f", each amount at its own date's value of it, from {rates.index[0]:%Y-%m-%d}; {last}"
    if rates is None:
        return f": {conversion.rate:.5g} {per} on {conversion.dated:%Y-%m-%d} ({conversion.source})"
    which = "its month's average rate" if conversion.monthly else "its own date's rate"
    return (f", each amount at {which}: {float(rates.iloc[0]):.5g} {per} on {rates.index[0]:%Y-%m-%d}, the first, "
            f"to {conversion.rate:.5g} on {conversion.dated:%Y-%m-%d} ({conversion.source})")


def limits_in_chart_currency(config: PlotConfig, key: str) -> PlotConfig:
    """Return nation ``key``'s chart config with Top and Bottom in the currency its amounts are drawn in, converted at the rate of its end date (batch 18.3).

    Decision 41 (Terry, 2026-10-20): a limit "written once with its
    currency and converted at each drawing", at the rate of the chart's end
    date, the latest on or before it (``fx.rate``); so a chart with a pinned
    end draws the same every time, and one ending today follows the rate.
    The chart's currency is its own, or the master's on a chart converted
    (batch 30, ``in_master_currency``): a limit with no currency is then in
    the nation's own, converted at the chart's rate, which is not asked for
    again (decision 78: Top and Bottom keep the currency they are set in).
    Only a limit in another currency asks for a rate; the line saying so
    names the rate and its date. Where no rate is known by the end date, the
    limit is left to the axis, with a warning; so are both when Bottom is not
    below Top once converted (the command line compares two limits only in
    the same currency). ``config`` is the nation's own (``for_nation``).
    """
    nation = nation_by_key(key)
    if nation.priced:  # a price in several currencies: its limits are its axis's numbers (54.14)
        return config
    master = config.master_conversion
    target = nation.currency if master is None else master.currency
    money = {nation.currency: money_of(key)}  # the nation's own: a euro nation's before 1999 its own currency then (13.1)
    symbol = nation.currency_symbol if master is None else master.symbol
    limits = {"Top": ("macro_top", "macro_top_currency"), "Bottom": ("macro_bottom", "macro_bottom_currency")}
    changes: dict[str, object] = {}
    for name, (field, currency_field) in limits.items():
        value, currency = getattr(config, field), getattr(config, currency_field)
        if currency is None and master is None:
            continue
        changes[currency_field] = None
        if value is None or config.in_percent or (currency or nation.currency) == target:
            continue
        # As a field writes it ("USD20t"); the result as the axis does ("C$27.8T").
        given = f"{name} {currency or nation.currency}{format_currency(value, '').lower()}"
        if currency is None:
            found = Rate(master.rate, master.dated, master.source)
        else:
            # A chart that ended long ago asks nothing for the recent part (19.2 (b)).
            with chart_ending(config.end):
                found = rate(money.get(currency, currency), money.get(target, target), config.end)
        if found is None:
            print(f"  Warning: no {currency} to {target} rate on or before {config.end:%Y-%m-%d}; {given} is left to the axis.")
            changes[field] = None
            continue
        changes[field] = value * found.value
        print(
            f"  {given} is {format_currency(changes[field], symbol)} on the {nation.adjective} chart: "
            f"{found.value:.5g} {target} per {currency or nation.currency} on {found.dated:%Y-%m-%d} ({found.source})."
        )
    if not changes:
        return config
    converted = replace(config, **changes)
    top, bottom = converted.macro_top, converted.macro_bottom
    if top is not None and bottom is not None and bottom >= top:
        print(f"  Warning: Bottom is not below Top on the {nation.adjective} chart once both are in {target}; both are left to the axis.")
        converted = replace(converted, macro_top=None, macro_bottom=None)
    return converted


def build_figure(country: Country, config: PlotConfig) -> Figure:
    """Fetch, prepare and draw one country's chart on a new Agg figure, without pyplot.

    pyplot keeps global state and drives GUI windows, so it must not be used
    from a worker thread; a bare ``Figure`` with an Agg canvas is safe there
    as long as one thread uses it at a time. The DPI is pinned to
    ``CANVAS_DPI`` so the pixel size is exactly ``width_px`` x ``height_px``.
    An automatic start must be found first (``resolve_start``), once for all
    the charts drawn together.
    """
    # Its own choices over the shared ones, in the currency it is drawn in.
    config = chart_config(config, country.key)
    figure = Figure(figsize=config.figsize_inches, dpi=CANVAS_DPI)
    FigureCanvasAgg(figure)
    ax_yield = figure.subplots()
    yields, macro, rates = country.prepare(from_a_year_before(config))
    draw_country(ax_yield, yields, macro, rates, config, country.metadata, country.draw_yield_lines)
    if nation_by_key(country.key).private:
        say_private(figure, config, (nation_by_key(country.key),))
    return figure


def _refresher(
    key: str, prepare: Callable[[PlotConfig], tuple[pd.DataFrame, pd.DataFrame, list[RateCurve]]], again: Callable[[], PlotConfig] | None
) -> Callable[[Ticker], Prepared | None] | None:
    """What a plain window's automatic refresh draws at each tick (batch 11.3), or None without one.

    ``again`` gives the choices afresh (``cli``: the command line read again,
    so a blank End is today's date). A refresh does what the window's Refresh
    does: the downloads kept over an hour dropped, then the inputs prepared
    again, the quotes of the moment among them; outside market hours only
    when a quote has changed (``refresh.Ticker``). It ends when nothing new
    can come any more.
    """
    if again is None:
        return None

    def refreshed(ticker: Ticker) -> Prepared | None:
        config = again()
        reason = config.refresh_brings_nothing
        if reason is not None:
            raise RefreshEnded(reason)
        if not ticker.due(config):
            return None
        print(f"--- automatic refresh: {forget_old_downloads()}")
        own = chart_config(config, key)
        return (*prepare(from_a_year_before(own)), own)

    return refreshed


def run_cdn(config: PlotConfig, again: Callable[[], PlotConfig] | None = None) -> None:
    """Fetch all selected Canadian inputs and show the Canadian chart in a matplotlib window; ``again``: refreshed (``_refresher``)."""
    config = chart_config(config, CDN.key)
    yields, macro, rates = prepare_cdn(from_a_year_before(config))
    plot_country(yields, macro, rates, config, CDN, add_canadian_yield_lines, _refresher(CDN.key, prepare_cdn, again))
    print("CDN chart finished.\n")


def run_us(config: PlotConfig, again: Callable[[], PlotConfig] | None = None) -> None:
    """Fetch all selected U.S. inputs and show the U.S. chart in a matplotlib window; ``again``: refreshed (``_refresher``)."""
    config = chart_config(config, US.key)
    yields, macro, rates = prepare_us(from_a_year_before(config))
    plot_country(yields, macro, rates, config, US, add_us_yield_lines, _refresher(US.key, prepare_us, again))
    print("US chart finished.\n")


def run_uk(config: PlotConfig, again: Callable[[], PlotConfig] | None = None) -> None:
    """Fetch all selected UK inputs and show the UK's chart in a matplotlib window; ``again``: refreshed (``_refresher``)."""
    config = chart_config(config, UK.key)
    yields, macro, rates = prepare_uk(from_a_year_before(config))
    plot_country(yields, macro, rates, config, UK, add_uk_yield_lines, _refresher(UK.key, prepare_uk, again))
    print("UK chart finished.\n")


def run_de(config: PlotConfig, again: Callable[[], PlotConfig] | None = None) -> None:
    """Fetch all selected German inputs and show Germany's chart in a matplotlib window; ``again``: refreshed (``_refresher``)."""
    config = chart_config(config, DE.key)
    yields, macro, rates = prepare_de(from_a_year_before(config))
    plot_country(yields, macro, rates, config, DE, add_de_yield_lines, _refresher(DE.key, prepare_de, again))
    print("German chart finished.\n")


def run_euro_nation(key: str, config: PlotConfig, again: Callable[[], PlotConfig] | None = None) -> None:
    """Fetch all selected inputs of a euro-area nation (``euro_data``, France's ``key`` "fr") and show its chart in a matplotlib window; ``again``: refreshed (``_refresher``)."""
    country = next(country for country in COUNTRIES if country.key == key)
    config = chart_config(config, key)
    yields, macro, rates = country.prepare(from_a_year_before(config))
    plot_country(yields, macro, rates, config, country.metadata, country.draw_yield_lines, _refresher(key, country.prepare, again))
    print(f"{country.metadata.title_nation} chart finished.\n")


run_fr = partial(run_euro_nation, "fr")
run_pt = partial(run_euro_nation, "pt")
run_it = partial(run_euro_nation, "it")
run_es = partial(run_euro_nation, "es")
run_nl = partial(run_euro_nation, "nl")
run_jp = partial(run_euro_nation, "jp")  # not a euro-area nation, but drawn by its Country the same way
run_au = partial(run_euro_nation, "au")
run_fi = partial(run_euro_nation, "fi")
run_ie = partial(run_euro_nation, "ie")
run_dk = partial(run_euro_nation, "dk")
run_no = partial(run_euro_nation, "no")
run_kr = partial(run_euro_nation, "kr")
run_in = partial(run_euro_nation, "in")
run_cn = partial(run_euro_nation, "cn")
run_mx = partial(run_euro_nation, "mx")
run_za = partial(run_euro_nation, "za")
run_br = partial(run_euro_nation, "br")
run_ch = partial(run_euro_nation, "ch")
run_se = partial(run_euro_nation, "se")
run_nz = partial(run_euro_nation, "nz")
run_is = partial(run_euro_nation, "is")
run_pl = partial(run_euro_nation, "pl")
run_cz = partial(run_euro_nation, "cz")
run_hu = partial(run_euro_nation, "hu")
run_ro = partial(run_euro_nation, "ro")
run_eu = partial(run_euro_nation, "eu")
run_xau = partial(run_euro_nation, "xau")  # gold's and silver's (54.14), the same way
run_xag = partial(run_euro_nation, "xag")
run_xpt = partial(run_euro_nation, "xpt")
run_xpd = partial(run_euro_nation, "xpd")
