"""The comparison chart (batch 26, a prototype): one measure, a curve for each nation ticked, on a chart after theirs.

Terry, 2026-11-11 (decision 146), choosing batch 26 from the plan's Later
batches: "Let's try your proposals. It will be like a prototype. I don't have
a clear vision of how to design it." The proposals: a tab "Compare" after the
nations' tabs, in the window and on the page; ``--compare:MEASURE`` on the
command line; the measures that share a unit across nations
(``config.COMPARE_MEASURES``): a yield term, the policy rate, inflation; debt,
GDP and interest, as amounts in one currency or as % of GDP under -r; the
population. Since batch 54.55 (decision 294) the debt at market value too, and
how far it lies above or below the face value.

How it is drawn. Each nation ticked is prepared by its own ``prepare_*``
(``plotting.COUNTRIES``) with every curve off but the one compared
(``solo_config``), and that curve drawn by its own chart's drawer: a yield
term by the nation's yield drawer, the policy rate and inflation by
``plotting.add_rate_lines``, an amount or the population by
``plotting.add_macro_line``. So each is drawn as on the nation's own chart:
its monthly history in steps, its daily values, its projection to today
(faint), the U.S. target range as a band. Its lines are then given the
nation's colour (``config.COMPARE_COLOURS``) and named for it: "Canada" in
the legend, "Canada: 10-Year Yield" in Export chart and the hover read-out.
The axes, the legend, the title, -l and --reg are those of the nations'
charts (``axes.apply_axes_formatting``, ``legend.finish_legend_and_title``,
``regression.add_regression_segments``). The downloads are the nations'
charts' own, kept for the drawing by the window and the page, so the chart
asks no source for anything new (but for market value over face value).

The population density (batch 54.6, ``_as_density``) is the population's
curve over the land area of the territory it counts, a cited table
(``land.LAND_AREAS``) that asks no source either: it steps where the
territory changes, as the population does.

What a nation's chart chooses for itself (its panel: its terms, its limits,
its levels) does not reach this chart, which compares one measure on the
choices shared by every chart. Min, Max, Top and Bottom are the nations', so
this chart's axes are fitted to its curves and a zoom or a pan on it moves
the dates alone (``export.mark_dates_only``). The amounts are the aggregate
(general government) gross debt and its interest, per person under -p, at
constant prices under --constant (each nation's at its own prices), in the
master currency or the U.S. dollar where none is chosen, each nation's
converted at the rate of the End date (``fx.rate``, as batch 30 converts a
chart), or under --no-end-rates each amount at its own date's (54.18), each
rate said in the message log. GDP under -r, which divides by it,
is compared as an amount. The population is a count, the same under every
measure. A nation that lacks the measure (Spain has no 2-year yield), or
whose source fails, is left off with a line in the log saying why.

The front ends draw this chart after the nations' as one more of ``CHARTS``,
by ``build_chart``; ``PlotConfig.show_compare`` chooses it as ``show_cdn``
chooses Canada's.

Two transforms of the curves as drawn: each nation's TTM change, --ttm
(batch 47.3, ``_ttm_change``), and the difference from a base nation, --base
(batch 26.3, ``_against_base``), the first before the second where both are
asked for.

The exchange rates (batch 54.1, ``_draw_fx``) are a currency's, not a
nation's: a curve for each currency ticked, the euro once, each its units
per unit of the reference (``compared_fx_reference``: the base nation's
currency, else the master's, else the U.S. dollar; decision 230), set to 100 on
its first date in the window, in its currency's colour as on the nations'
charts. A base nation chooses the reference alone: its currency has no
curve, and none is drawn against it.

The shares of the nations' total (batch 54.3, --base-total, ``_shares``), in
place of a base nation: each nation's debt, GDP, interest or population as a
share of the total of the nations drawn, in %, on the yield axis, over the
dates every nation has; nominal amounts each converted to the U.S. dollar at
each date's rate (``fx.units_per_unit``), at the End's under --constant, as
the amounts compared are. --ttm then gives each share's change in points.

A spread (batch 54.5 (b), ``_draw_spread``) is a pair of market terms,
"10y-2y": each nation's drawn as its chart draws it (``rates.yield_spreads``,
``plotting.add_rate_lines``), monthly steps where a term is monthly, broken
where either term has a gap, on the yield axis, but without the shading of its
inverted stretches, which a dozen nations' would pile on one another: a 0 line
marks where a spread changes sign, as a balance's does. A nation without both
terms is left off. Its value, its difference from a base nation's and its
TTM change are written in points, as a spread is quoted ("+36 pts").

The debt at market value (batch 54.55) is each nation's own line of its
"Market value" box, South Korea's one line, and the U.S.' with the states' and
local governments' part at face value; a nation with none published is left
off. Market value over face value (``_draw_gap``) is no nation's chart's: the
Bank for International Settlements' own pair for every nation that has both
(``market_value.market_over_face``), which this chart alone asks for, in
percent of the face value at each quarter's end, on the yield axis with 0
marked, joined by straight lines and not carried on past the last quarter
known, its difference from a base nation's and its TTM change in points.

Large percentages (54.41): where the differences from a base nation, or the
TTM changes, are in per cent and enough of the curves go far
(``changes.wants_multiples``, asked at every drawing of what is drawn from
Start to End), all of them are drawn as multiples on a logarithmic axis, both
sides alike: "Multiple of Canada (Log Scale)", "Multiple of a Year Earlier".
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from functools import partial, reduce

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.artist import Artist
from matplotlib.axes import Axes
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.dates import get_epoch
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter

from . import companies, http, quote_stretch
from .commodities import OLDER_PRICES
from .axes import (
    ExtraAxis,
    apply_axes_formatting,
    format_currency,
    format_fx,
    format_index,
    format_index_tick,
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
    Change,
    change_label,
    in_its_unit,
    in_place_of,
    is_upper,
    mark_rates_left,
    pieces_of,
    read_as_multiples,
    says_projected,
    signed_amount,
    signed_percent,
    to_ttm_change,
    value_at,
    values_in_window,
    wants_multiples,
    with_held_end,
)
from .console import this_thread_output_to
from .endlabels import ValueFormatter
from .config import (
    REVENUE_MEASURES,
    CANVAS_DPI,
    CDN,
    CN,
    COMPARED_FX_MIN_PAD_DECADES,
    COMPARE_COLOURS,
    COMPARE_IN_PART,
    LISTED_COLUMN,
    COMPARE_DEFAULT_CURRENCY,
    COMPARE_KEY,
    COMPARE_MORTGAGE_TERMS,
    CURRENCY_SYMBOLS,
    DATE_COLUMN,
    DE,
    DENSITY_AXIS_LABEL,
    DENSITY_LABEL,
    DK,
    EU,
    EUROPEAN_UNION_KEY,
    EUROPEAN_UNION_MEMBERS,
    EQUITIES,
    PRICED_KEYS,
    PRIVATE_INDEXES,
    PRIVATE_METADATA,
    ASSET_CODES,
    ASSET_SHORT_NAMES,
    COMPANIES,
    COMPANIES_MEASURE,
    COMPANY_BEFORE_LABEL,
    COMPANY_METADATA,
    COMPANY_NAMES,
    REAL_COMPANIES_MEASURE,
    REAL_SHARES_MEASURE,
    SHARES_MEASURE,
    SHARES_METADATA,
    COMMODITIES,
    COMMODITIES_MEASURE,
    COMMODITY_NAMES,
    COMMODITY_SHORT_NAMES,
    COMMODITY_UNITS,
    REAL_COMMODITIES_MEASURE,
    NO,
    ES,
    FI,
    FR,
    IE,
    IN,
    IT,
    JP,
    KR,
    LENDING_RATE_ALONE,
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
    AU,
    NL,
    PT,
    DEFAULT_DEBT_AGGREGATES,
    FX_AXIS_LABEL_REBASED,
    FX_COLOURS,
    FX_REAL_AXIS_LABEL_REBASED,
    FX_REAL_LABEL_REBASED,
    FX_REBASED_EACH,
    FX_STYLE,
    FX_TITLE_MANY,
    REAL_FX_MEASURE,
    GAP_AXIS_LABEL,
    HANDED_OVER_TO,
    MACRO_PLOT_STYLES,
    MADE_UP_TERMS,
    MARKET_VALUE_ALONE,
    MARKET_TIMEZONE,

    PROJECTION_KEY_COLOR,
    PAYMENTS_BALANCE_LABELS,
    PAYMENTS_CREDITS_COLUMN,
    PAYMENTS_DEBITS_COLUMN,
    PROJECTION_LABEL_PREFIX,
    SERIES_KINDS,
    SPREAD_COMPARE_AXIS_LABEL,
    UK,
    US,
    YEARS_TO_COME_STYLE,
    YIELD_LINE_STYLE,
    YIELD_TERMS,
    CountryMetadata,
    MasterConversion,
    Nation,
    PlotConfig,
    base_total_refusal,
    compare_kind,
    compare_spread,
    compare_title,
    each_dates_rate,
    measure_title_suffix,
    nation_by_key,
    projection_label,
    years_to_come_label,
    COMMODITY_METADATA,
    XAG,
    XAU,
    XPD,
    XPT,
    rate_label,
    with_compared_units,
)
from .export import DENSITY_AXIS, FX_AXIS_PREFIX, INDEX_AXIS_PREFIX, YIELD_AXIS, mark_amounts_currency, mark_converted, mark_dates_only, mark_figures_alone, mark_price_base, mark_series, series_of
from .frames import filter_to_date_range
from .fx import EURO_FROM, fred_ahead_for, money_of, units_per_unit
from .hover import attach as attach_hover
from .hover import remark as remark_reading
from .land import population_density
from .market_value import BIS_FACE_AND_MARKET, gap_ahead, market_over_face
from .latest import LEVEL_ATTR, PROJECTION_ATTR, QUOTE_TIME_ATTR, projections_drawn
from .listed import listed_value
from .legend import finish_legend_and_title
from .measures import PRICE_BASE_ATTR
from .rates import cut_to
from .real_fx import adjusted_for_inflation
from .plotting import (
    COUNTRIES,
    PRIVATE_COUNTRIES,
    say_private,
    EXTRA_CURVES_ATTR,
    Country,
    ExtraCurve,
    add_macro_line,
    add_rate_lines,
    conversion_to,
    drawn_date_span,
    extra_points,
    commodity_curves,
    company_curves,
    draw_join,
    show_alone,
    share_curves,
    standing,
    last_piece,
    mark_quote_time,
    rate_said,
    warn_series_coverage,
    yield_axis_legend,
    metals_now,
    named_for_older_price,
    note_prices,
    note_worked_out,
    reference_words,
    older_price_drawn,
)
from .plotting import build_figure as build_nation_figure
# The nations' charts' own helpers, shared rather than copied: how a rate's end
# label is written (a band as its range), a plain window kept on its monitor, and
# a series' first date in the window (each exchange rate's 100, batch 54.1), the mark of a yield less later
# inflation's years to come (batch 54.5).
from .plotting import _YEARS_TO_COME_ATTR, _end_label_format, _first_in_window, _kept_on_its_monitor
from .regression import RateLabel, add_regression_segments
from .regression import legend_entry as regression_legend_entry
from .targets import offers, why_not_offered


@dataclass(frozen=True)
class CompareChart:
    """The comparison chart as the front ends' loops take a chart: its key (its tab's, ``frontend.TAB_TITLES``) and the PlotConfig field that chooses it."""

    key: str = COMPARE_KEY
    show_field: str = "show_compare"


CHART = CompareChart()
# Every chart a drawing can show, in tab order: the nations', then the comparison chart.
CHARTS: tuple[Country | CompareChart, ...] = (*COUNTRIES, *PRIVATE_COUNTRIES, CHART)

# Every curve of the nations' charts, off: the comparison chart turns one on (``solo_config``).
_EVERY_CURVE_OFF = dict(
    include_yield=False, policy_rates=False, inflation=False, mortgages=False, spreads=False,
    include_debt=False, include_gdp=False, include_interest=False, include_listed=False, payments=False, price_index=False,
    population=False, share_prices=False, fx=False, fx_adjusted=False,
    own_prices=False,  # the United States' chart's alone (58.2): nations are compared at consumer prices
)
# Every curve solid on this chart, where each is one measure and its colour says
# whose: inflation's dots, GDP's and interest's dashes and the real yields'
# (which tell them from the yields on a nation's chart) would only blur four
# curves together. Canada's federal debt alone before its aggregate keeps its
# dots, which mark a change of what is counted, as on Canada's chart.
_SOLID = {"linestyle": "-"}
# The kinds of measure in a currency, which -r, -p, --constant and the master currency act on: the amounts, and the
# balance of payments' balances (batch 47.4).
_AMOUNTS = ("amount", "balance")
# The words of each balance (batch 47.4): its column, its name in the legend's place and Export chart, the axis's.
_BALANCES = {
    "current": ("TTM Current Account Balance ($)", PAYMENTS_BALANCE_LABELS["current"], "TTM current account balance"),
    "trade": ("TTM Trade Balance ($)", PAYMENTS_BALANCE_LABELS["trade"], "TTM trade balance"),
}
# The nations' metadata by key (their words in the title), and by currency (the
# right axis's label and its ticks' symbol for amounts in that currency).
_METADATA = {metadata.key: metadata for metadata in (CDN, US, UK, DE, FR, PT, IT, ES, NL, JP, AU, FI, IE, DK, NO, KR, IN, CN, MX, ZA, BR, CH, SE, NZ, IS, PL, CZ, HU, RO, EU, XAU, XAG, XPT, XPD, *COMMODITY_METADATA)}
_METADATA |= COMPANY_METADATA
_METADATA_BY_CURRENCY = {nation_by_key(metadata.key).currency: metadata for metadata in _METADATA.values()}
_METADATA |= SHARES_METADATA | PRIVATE_METADATA  # their words alone: an amount is never in one (batch 57)


def build_chart(chart: Country | CompareChart, config: PlotConfig) -> Figure:
    """Draw one of ``CHARTS`` on a new Agg figure: a nation's (``plotting.build_figure``) or the comparison chart (``build_figure``)."""
    if isinstance(chart, CompareChart):
        return build_figure(config)
    return build_nation_figure(chart, config)


def build_figure(config: PlotConfig) -> Figure:
    """Fetch, prepare and draw the comparison chart on a new Agg figure, without pyplot, as ``plotting.build_figure`` draws a nation's."""
    figure = Figure(figsize=config.figsize_inches, dpi=CANVAS_DPI)
    FigureCanvasAgg(figure)
    draw_compare(figure.subplots(), config)
    if private := private_compared(config):
        say_private(figure, config, private)
    return figure


def run_compare(config: PlotConfig) -> None:
    """Show the comparison chart in a matplotlib window (``--no-gui``), with the hover read-out unless --no-hover.

    No automatic refresh (--auto-refresh) in this prototype: it is drawn once.
    """
    figure, ax_yield = plt.subplots(figsize=config.figsize_inches)
    config = _kept_on_its_monitor(figure, config)
    draw_compare(ax_yield, config)
    if config.hover:
        attach_hover(figure)
    plt.show()
    print("Comparison chart finished.\n")


def solo_config(config: PlotConfig) -> PlotConfig:
    """The choices every nation is prepared with for the comparison chart: the shared ones, with the measure's curve the only one on.

    No nation's own choices (``nation_settings``) and no axis limits; the
    aggregate gross debt (no levels of government); no master currency, the
    amounts being converted by ``_in_currency``. -r, -p and --constant are
    kept for the amounts alone: GDP under -r is compared as an amount, and
    the rates and the population are drawn without them, so no population
    or price index is read for them. Under --ttm (batch 47.3) each nation is
    prepared from a year before Start, so that the window's first year has
    its change (``_ttm_change`` cuts the curves at Start again).
    """
    measure = config.compare_measure
    kind = compare_kind(measure)
    curves = dict(_EVERY_CURVE_OFF)
    if kind == "yield":
        curves |= {"include_yield": True, "yield_terms": (measure,)}
    elif kind == "spread":
        # Batch 54.5 (b): the pair alone, its yields fetched for it (``PlotConfig.fetched_yield_columns``), none drawn;
        # its two terms the yield terms too, so the coverage warning names no other (``cdn_series_earliest``).
        pair = compare_spread(measure)
        curves |= {"spreads": True, "spread_pairs": (pair,), "yield_terms": pair}
    elif measure == "policy":
        curves |= {"policy_rates": True, "policy_terms": ("target",)}
    elif measure == "mortgage":
        # Every nation's headline term: each nation keeps the one it has (``Nation.setting``).
        curves |= {"mortgages": True, "mortgage_terms": tuple(term for term, _words in COMPARE_MORTGAGE_TERMS.values())}
    elif measure == "inflation":
        curves |= {"inflation": True}
    elif kind == "index":
        curves |= {"price_index": True, "price_index_adjusted": False}
    elif measure == "market":
        curves |= {"include_debt": True}  # batch 54.55: the debt at market value alone (``debt_aggregates`` below)
    elif kind == "amount":
        curves |= {f"include_{measure}": True}
    elif kind == "balance":
        curves |= {"payments": True, "payments_items": (measure,)}
    elif kind == "fx":
        curves |= {"fx": True}  # batch 54.1: no nation is prepared for it (``_draw_fx``)
    elif kind in ("gap", "commodities", "shares", "companies"):
        pass  # batches 54.55, 56.3 and 57, and 14.0: no nation is prepared for it (``_draw_gap``, ``_draw_commodities``, ``_draw_shares``, ``_draw_companies``)
    else:
        curves |= {"population": True}
    amounts = {} if kind in _AMOUNTS else {"relative": False, "per_capita": False, "constant_prices": False}
    if measure == "gdp":
        amounts = {"relative": False}
    if measure not in REVENUE_MEASURES:  # no government's (batch 58.1)
        amounts = amounts | {"own_revenue": False}
    if config.ttm_change and config.start is not None:
        amounts |= {"start": config.start - pd.DateOffset(years=1)}
    return replace(
        config,
        **curves,
        **amounts,
        nation_settings=(),
        compared=True,
        components="",
        debt_aggregates=("market",) if measure == "market" else DEFAULT_DEBT_AGGREGATES,
        master_currency=None,
        master_conversion=None,
        yield_ymin=None,
        yield_ymax=None,
        macro_bottom=None,
        macro_top=None,
        macro_bottom_currency=None,
        macro_top_currency=None,
    )


def compared_currency(config: PlotConfig) -> str | None:
    """The currency the comparison chart's amounts are in: the master's, else the base nation's, else ``COMPARE_DEFAULT_CURRENCY``; None where it draws no amount, or a share of GDP.

    Decision 231 (Terry, 2026-12-18, on Claude's advice that a master ticked
    on purpose is never overridden by a base: "Yes, I agree ... This is an
    improvement"): the base nation's currency second; up to 9.50 the
    master's, else USD. Seen in the balances against a base with no master,
    their differences in the base's currency; an amount against a base is a
    ratio, the same in any one currency. A master no nation drawn is in is
    not applied, as on the nations' charts (``PlotConfig.master_in_effect``).
    """
    config = with_compared_units(config)
    solo = solo_config(config)
    if compare_kind(config.compare_measure) not in _AMOUNTS or solo.in_percent:
        return None
    if config.master_in_effect:
        return config.master_in_effect
    if config.base_nation is not None:
        return nation_by_key(config.base_nation).currency
    return COMPARE_DEFAULT_CURRENCY


def compared_fx_reference(config: PlotConfig) -> str:
    """The currency the comparison's exchange rates are quoted in (batch 54.1): the base nation's, else the master's, else ``COMPARE_DEFAULT_CURRENCY``.

    Terry, 2026-12-15: "If a ‘Base Nation’ is selected, use it as the
    denominator for the exchange rate ratios. If no ‘Base Nation’ is
    selected, but a ‘Master currency’ is selected, then use that. If neither
    is specified, then use USD." Each line is another currency's units per
    unit of the reference, "CAD per JPY" against Japan's yen (decision 230;
    Terry, 2026-12-17: "as in tab-nation per XXX"; 9.42 to 9.50 drew the
    inverse), so a rising line is that currency losing value against it.
    """
    if config.base_nation is not None:
        return nation_by_key(config.base_nation).currency
    return config.master_in_effect or COMPARE_DEFAULT_CURRENCY


def drawn_from(config: PlotConfig) -> tuple:
    """What the comparison chart of ``config``, its dates found, is drawn from, for two drawings to be compared (54.39, ``redraw.basis``).

    Every nation's settings for it (``solo_config``, which leaves out the
    nations' own choices, limits and curves), Start (``solo_config`` moves it
    under --ttm), and the two currencies that hang on the choices left out.
    """
    units = with_compared_units(config)
    return solo_config(units), config.start, compared_currency(config), compared_fx_reference(units)


def _in_currency(solo: PlotConfig, nation: Nation, currency: str, *, by_date: bool = False) -> PlotConfig | None:
    """``solo`` with nation ``nation``'s amounts converted to ``currency`` at the End's rate (``fx.rate``), as batch 30's master currency is, or with ``by_date`` (--no-end-rates, 54.18) each at its own date's; None where no rate is known.

    ``plotting.in_master_currency`` converts only while the master has effect
    on the nations' charts (``PlotConfig.master_for``); here every nation not
    already in ``currency`` is converted, whichever nations are ticked. Of those
    in euros, before 1999 only Germany's money was what the euro stands for
    here, its mark: another's is converted into it wherever its rate then
    counts (13.1), as its share prices are (``equities.in_currency``), so the
    nations stand to one another as they do in U.S. dollars.
    """
    money = money_of(nation.key)
    before_euro = (solo.start is None or solo.start < EURO_FROM) if by_date else solo.end < EURO_FROM
    if money == currency or (nation.currency == currency and not before_euro):
        return solo
    found = conversion_to(currency, money, solo, by_date=by_date)
    if found is None:
        print(f"  Warning: no {nation.currency} to {currency} rate on or before {solo.end:%Y-%m-%d}; {nation.name} is left off the comparison.")
        return None
    print(f"  {nation.name} in {currency}{rate_said(found)}.")
    return replace(solo, master_conversion=found)


@dataclass
class _Drawn:
    """One nation's curve on the comparison chart, as drawn: what the legend, -l and --reg need of it."""

    nation: Nation
    handles: list[Artist]  # its legend entry: its first line (a rate's is made once it has its colour, from ``pairs``)
    end_labels: list[tuple[Line2D, ValueFormatter]]  # (line, formatter) for -l
    config: PlotConfig  # the nation's, as prepared
    fitted: list[tuple[Line2D, str]] = field(default_factory=list)  # (line, column) for --reg: an amount's or the population's
    frame: pd.DataFrame | None = None  # the frame --reg fits ``fitted`` from
    projected: dict = field(default_factory=dict)  # column -> its data's last date (--projections)
    projection_drawn: bool = False  # a projection to today drawn faint: the legend's grey entry says what it is
    held_level: bool = False  # that projection a debt's held level at its last figure (54.25, ``latest.LEVEL_ATTR``)
    pairs: list = field(default_factory=list)  # a rate's (line, RateCurve), as ``plotting.add_rate_lines`` gives them
    artists: set = field(default_factory=set)  # every line and band it drew (batch 26.3: each made a difference from the base's)


def draw_compare(ax_yield: Axes, config: PlotConfig) -> None:
    """Draw the comparison chart (lines, axes, title, legend) onto ``ax_yield``'s figure: one curve for each nation ticked, of ``config.compare_measure``.

    As ``plotting.draw_country``, on any figure: a pyplot one (``run_compare``)
    or a bare Agg one (``build_figure``). See the module's docstring.
    """
    figure = ax_yield.figure
    config = with_compared_units(config)
    measure = config.compare_measure
    kind = compare_kind(measure)
    solo = solo_config(config)
    currency = compared_currency(config)
    ax_macro = ax_yield.twinx()
    # A balance (batch 47.4) on the yield axis too: linear, since it changes sign, where the amounts' axis is log; a
    # spread (54.5 (b)) where the nations' charts draw it; market value over face value (54.55) as a balance.
    on_left = kind in ("yield", "spread", "rate", "balance", "gap")
    pair = compare_spread(measure)
    print(f"--- the comparison chart: {compare_title(measure)}")
    drawn: list[_Drawn] = []
    quotes: list[pd.Timestamp] = []
    price_base: pd.Timestamp | None = None
    extra_axis: ExtraAxis | None = None
    # A base nation (batch 26.3): drawn first, ticked or not, and every curve on the yield axis, in percent; one that
    # cannot be drawn leaves the comparison drawn without a base. The TTM change (batch 47.3) on the yield axis too.
    base_key = config.base_nation
    ttm = config.ttm_change
    # The shares of the nations' total (batch 54.3), in place of a base: drawn on the yield axis too, where the measure
    # adds up (``config.base_total_refusal``); nominal amounts left in each nation's currency, to be converted at each
    # date's rate (``_shares``), those at constant prices at the End's, as the amounts compared are.
    shares = config.shares_of_total and base_key is None
    if shares:
        why = base_total_refusal(measure, solo.relative, solo.per_capita, solo.own_revenue)
        if why is not None:
            print(f"  Note: the shares of the nations' total are not drawn: {why}.")
            shares = False
    per_date = shares and kind == "amount" and not solo.constant_prices
    whose = "companies'" if kind == "companies" else "nations'"  # the total they are shares of

    def prepare_one(country: Country) -> tuple[PlotConfig, tuple] | None:
        """One nation's settings and what ``Country.prepare`` returns for them; None, with a note, where it has no such curve."""
        nation = nation_by_key(country.key)
        if kind == "yield" and measure in MADE_UP_TERMS and not offers(nation.key, measure, compared=True):
            why = why_not_offered(nation.key, measure, compared=True)
            print(f"  Note: {nation.name} has no {YIELD_TERMS[measure]}: {why}; it is left off the comparison.")
            return None
        if kind == "yield" and measure not in nation.yield_terms and measure not in MADE_UP_TERMS:
            print(f"  Note: {nation.name} has no {YIELD_TERMS[measure]} yield; it is left off the comparison.")
            return None
        lacked = [term for term in pair or () if term not in nation.yield_terms]
        if lacked:  # a spread (batch 54.5 (b)) needs both its terms: told before anything is read
            print(f"  Note: {nation.name} has no {YIELD_TERMS[lacked[0]]} yield; it is left off the comparison.")
            return None
        if kind == "gap" and nation.key in MARKET_VALUE_ALONE:
            print(f"  Note: {nation.name}'s debt is published at market value alone, so none lies over it; it is left off the comparison.")
            return None
        if (measure == "market" and "market" not in nation.debt_aggregates and nation.key not in MARKET_VALUE_ALONE) or (
                kind == "gap" and nation.key not in BIS_FACE_AND_MARKET):
            print(f"  Note: no market value of {nation.name}'s debt is published; it is left off the comparison.")
            return None
        own = solo if currency is None or per_date else _in_currency(solo, nation, currency, by_date=not (config.end_rates or shares))
        if own is None:
            return None
        if measure == "policy" and nation.key in LENDING_RATE_ALONE:
            print(f"  Note: {nation.name}'s chart has a bank lending rate, not its central bank's policy rate; it is left off the comparison.")
            return None
        if measure == "mortgage" and nation.key not in COMPARE_MORTGAGE_TERMS:
            print(f"  Note: {nation.name} has no mortgage rate; it is left off the comparison.")
            return None
        if measure == "mortgage":
            # Its own headline term alone: another nation's may be one of its bands too (France's over 10 years is Germany's).
            own = replace(own, mortgage_terms=(COMPARE_MORTGAGE_TERMS[nation.key][0],))
        try:
            if kind == "gap":  # from the BIS's own pair, no nation's chart's
                with chart_ending(own.end):
                    return own, (None, market_over_face(nation.key), None)
            return own, country.prepare(own)
        except Exception as exc:  # that nation alone; the others are drawn
            why, trace = http.not_drawn(exc)
            if trace is not None:
                print(trace)
            print(f"  Warning: {nation.name} is left off the comparison: {why}")
            return None

    prepared: dict[str, tuple[list[str], tuple[PlotConfig, tuple] | None]] = {}

    def prepare_side_by_side(countries: list[Country]) -> None:
        """Prepare the nations at once, a thread each (54.39): this chart may be the first drawn, no other having made its downloads.

        Each one's lines for the log are held until it is drawn, so the log
        reads as if they had been prepared in turn. Only where downloads are
        kept, as ``plotting._download_side_by_side``.
        """
        if len(countries) < 2 or not http.download_cache_on():
            return

        def task(country: Country, said: list[str]) -> tuple[PlotConfig, tuple] | None:
            with this_thread_output_to(said.append):
                return prepare_one(country)

        lines: list[list[str]] = [[] for _ in countries]
        # Named as this chart's downloads, not the nations' own (the wait line learns each chart's).
        done = http.in_parallel([http.task_for_nation(COMPARE_KEY, partial(task, country, said)) for country, said in zip(countries, lines)])
        for country, said, outcome in zip(countries, lines, done):
            if isinstance(outcome, Exception):  # nothing ``prepare_one`` expects: as it would have been raised in turn
                raise outcome
            prepared[country.key] = (said, outcome)

    def draw_one(country: Country, macro_axis: Axes) -> _Drawn | None:
        """One nation's curve of the measure, drawn, coloured and named for it; None, with a note, where it has none."""
        nonlocal price_base, extra_axis
        nation = nation_by_key(country.key)
        said, ready = prepared[country.key] if country.key in prepared else ([], prepare_one(country))
        print("".join(said), end="")
        if ready is None:
            return None
        own, (yields, macro, rates) = ready
        before = _artists(ax_yield, ax_macro)
        if kind in ("yield", "spread"):
            # A spread runs on to the day's quotes, as the yields it is taken from do.
            curve = _draw_yield(country, ax_yield, yields, own, nation) if kind == "yield" else _draw_spread(ax_yield, rates, own, nation)
            quote_time = yields.attrs.get(QUOTE_TIME_ATTR)
            if curve is not None and quote_time is not None:
                quotes.append(quote_time)
        elif kind == "rate":
            curve = _draw_rate(ax_yield, rates, own, nation)
        elif kind == "amount":
            curve = _draw_amount(macro_axis, macro, own, nation, country.metadata, nation.currency if per_date else currency, rests_on)
            if price_base is None:  # --constant: the month the amounts are in, the same for every nation
                price_base = macro.attrs.get(PRICE_BASE_ATTR)
        elif kind == "gap":
            curve = _draw_gap(ax_yield, macro, own, nation)
        elif kind == "balance":
            curve = _draw_balance(ax_yield, macro, own, nation, currency)
            if price_base is None:
                price_base = macro.attrs.get(PRICE_BASE_ATTR)
        else:  # the population, or the price index (batch 47.4), each the curve of the nation's extra axis
            curve, extra = _draw_count(macro_axis, macro, own, nation)
            if curve is not None and extra_axis is None and macro_axis is ax_macro:
                extra_axis = ExtraAxis(ax_macro, extra.axis_label, extra.tick_format)
        if curve is None:
            print(f"  Note: {nation.name} has no {compare_title(measure).lower()} in the window; it is left off the comparison.")
            return None
        curve.artists = _artists(ax_yield, ax_macro) - before
        _as_nation(curve.artists, nation)
        if curve.pairs:
            # A rate's legend entry made now, in the nation's colour: the U.S. target range's a band's key.
            curve.handles = yield_axis_legend([], curve.pairs[:1], nation.key)
        # A mortgage rate named with its term (batch 47.4): "United Kingdom (2-year fixed)".
        in_brackets = COMPARE_MORTGAGE_TERMS[nation.key][1] if measure == "mortgage" else COMPARE_IN_PART.get((measure, nation.key))
        named = f"{nation.name} ({in_brackets})" if in_brackets else nation.name
        for handle in curve.handles:
            handle.set_label(named)
        return curve

    if config.commodity_base_idle:  # gold or silver, the exchange rates' (54.13) and the commodities' prices' (56.3) alone
        print(f"  Note: {nation_by_key(config.base_nations[0]).name} is a base of the exchange rates and of the commodities' prices alone; the comparison is drawn without a base.")
    # The exchange rates (batch 54.1): a curve for each currency, not each nation, by a drawer of their own; a base
    # nation their reference alone, drawn neither flat nor against.
    fx_reference = compared_fx_reference(config) if kind == "fx" else None
    older = ""
    if fx_reference is not None:
        drawn, extra_axis, older = _draw_fx(ax_yield if ttm else ax_macro, config, solo, fx_reference, ttm)
        base_key = None
    # The commodities' prices (56.3) and the share prices (batch 57), the same way: a curve for each, none of a nation's own chart's.
    in_one = ""
    if kind == "commodities":
        drawn, extra_axis, in_one = _draw_commodities(ax_yield if ttm else ax_macro, config, solo)
        # What the title says of the commodity they are in, where it is another price at first (the gas's, iron ore's).
        older = next(filter(None, (older_price_drawn(in_one, curve.frame.set_index(DATE_COLUMN).iloc[:, 0], solo) for curve in drawn)), "")
        base_key = None
    if kind == "shares":
        drawn, extra_axis, in_one = _draw_shares(ax_yield if ttm else ax_macro, config, solo)
        base_key = None
    if kind == "companies":  # 14.0, the same way; on the yield axis as shares of the companies' total
        drawn, extra_axis, in_one = _draw_companies(ax_yield if ttm or shares else ax_macro, config, solo, listed_alone=ttm or shares, shares=shares)
        base_key = None
    by_own_drawer = fx_reference is not None or kind in ("commodities", "shares", "companies")
    ticked = [] if by_own_drawer else [
        country for country in COUNTRIES if country.key not in PRICED_KEYS and getattr(config, country.show_field) and country.key != base_key]
    # The shares of the total (batch 14.3): the European Union's figures hold its members', so with one of them ticked it would be
    # counted twice.
    members = [nation_by_key(country.key).name for country in ticked if country.key in EUROPEAN_UNION_MEMBERS]
    if shares and members and any(country.key == EUROPEAN_UNION_KEY for country in ticked):
        named = members[0] if len(members) == 1 else f"{', '.join(members[:-1])} and {members[-1]}"
        print(f"  Note: {nation_by_key(EUROPEAN_UNION_KEY).name} is left off the shares: its figures hold those of {named}, which would count twice in the total.")
        ticked = [country for country in ticked if country.key != EUROPEAN_UNION_KEY]
    if kind == "gap":
        with chart_ending(solo.end):
            gap_ahead([*([base_key] if base_key is not None else []), *(country.key for country in ticked)])
    rests_on: pd.Timestamp | None = None
    if measure == "listed" and (base_key is not None or shares):
        rests_on = _rests_on([base_key] if base_key is not None else [country.key for country in ticked], config, "the differences from the base end" if base_key is not None else "the shares end")
    prepare_side_by_side([country for country in COUNTRIES if country.key == base_key] + ticked)
    if base_key is not None:
        base_country = next(country for country in COUNTRIES if country.key == base_key)
        base_curve = draw_one(base_country, ax_yield)
        if base_curve is None:
            print(f"  Note: {nation_by_key(base_key).name}, the base nation, cannot be drawn; the comparison is drawn without a base.")
            base_key = None
        else:
            drawn.append(base_curve)
    if base_key is None and config.base_nation is not None and not by_own_drawer:
        # The base that could not be drawn is drawn as any other nation ticked, as it was tried in the nations' turn.
        ticked = [country for country in COUNTRIES if country in ticked or (country.key == config.base_nation and getattr(config, country.show_field))]
    for country in ticked:
        http.stop_if_left_behind()
        curve = draw_one(country, ax_yield if base_key or ttm or shares else ax_macro)
        if curve is not None:
            drawn.append(curve)
    if shares and drawn:
        on_left = True
        drawn = _shares(drawn, solo.end if per_date else None, whose)
    # A measure in percent (a yield, a rate, market over face value, a share of GDP under -r or of the nations' total) changes, and
    # differs, in percentage points; an amount, GDP, the population or the price index in per cent. A TTM change, in
    # either, differs from the base's in points. A balance (batch 47.4) differs from the base's in its currency, and
    # changes against the size of its year-ago value.
    points = kind in ("yield", "spread", "rate", "gap") or (kind in _AMOUNTS and solo.in_percent) or shares
    balance_format = None
    if kind == "balance" and not points:
        balance_format = partial(format_currency, prefix=CURRENCY_SYMBOLS[currency])
    # How a change or a difference is written: a balance's in its currency, a spread's in points as it is quoted
    # (batch 54.5 (b): "+36 pts"), any other's in percent or percentage points.
    written = format_spread if kind == "spread" else balance_format
    change = IN_POINTS if points else IN_PERCENT
    if written is not None:
        change = in_its_unit(written, amount=balance_format is not None)
    for curve in drawn:
        for line in _drawn_lines(curve):
            mark_converted(line, curve.config.master_conversion)
    rebased_on = None
    if kind == "index" and not ttm and drawn:
        rebased_on = _rebased(drawn)  # each index 100 at the first date every nation has one
    if ttm:
        on_left = True
        _ttm_change(drawn, change, config.start)
    if base_key is not None:
        on_left = True
        _against_base(ax_yield, drawn, points or (ttm and balance_format is None), written, change.amount)
    # Differences or changes in per cent that go far, drawn as multiples (54.41); a TTM change's difference from the
    # base's is in points.
    in_percent = not points and balance_format is None and (base_key is not None) != ttm
    multiples = in_percent and _as_multiples(drawn, ax_macro, config, against_base=base_key is not None)
    for curve in drawn:
        for line in _drawn_lines(curve):
            show_alone(line)
        quote_stretch.join(_drawn_lines(curve))
        quote_stretch.readable_ends(_drawn_lines(curve))
    if rebased_on is not None and extra_axis is not None:
        extra_axis = extra_axis._replace(label=f"Consumer price index ({rebased_on} = 100)")

    # The axes as the nations' charts set them, for the one family of curves drawn; against a base or as TTM
    # changes, the yield axis alone, in percent, its label saying what; the dates from Start, not the year before
    # --ttm prepared from.
    measured = replace(solo, price_base=price_base, start=config.start)
    # Each amount at its own date's rate (--no-end-rates, batch 54.18): the axis's label says so.
    by_date = "" if currency is None or config.end_rates or shares else each_dates_rate(solo.constant_prices)
    if by_date:
        measured = replace(measured, master_conversion=MasterConversion(
            currency, currency, 1.0, solo.end, "", pd.Series(dtype=float), monthly=solo.constant_prices))
    in_currency = balance_format is not None or (not ttm and base_key is None and not shares)  # amounts, or a balance's differences
    mark_amounts_currency(figure, currency if in_currency else None)
    mark_price_base(figure, price_base)
    mark_dates_only(figure)
    metadata = _METADATA_BY_CURRENCY[currency] if currency is not None else US
    if currency is not None:
        metadata = replace(metadata, currency_prefix=CURRENCY_SYMBOLS[currency])
    if base_key is None and not ttm and not shares and kind not in ("balance", "gap"):
        left_label = SPREAD_COMPARE_AXIS_LABEL if kind == "spread" else None  # no yield beside the spreads (54.5 (b))
        apply_axes_formatting(ax_yield, ax_macro, measured, metadata, left_label, () if extra_axis is None else (extra_axis,))
    elif multiples:
        dated = "" if not by_date else f", {by_date}" if base_key else f", in {CURRENCY_SYMBOLS[currency]} {by_date}"
        label = MULTIPLES_AXIS_LABEL.format(drawn[0].nation.name if base_key else A_YEAR_EARLIER, dated)
        apply_axes_formatting(ax_yield, ax_macro, replace(measured, **_EVERY_CURVE_OFF), metadata, None,
                              (ExtraAxis(ax_macro, label, format_multiple, multiples=True),))
    else:
        on_yield_axis = replace(measured, **(_EVERY_CURVE_OFF | {"include_yield": True, "yield_terms": ("10y",)}))
        in_its_currency = currency if balance_format is not None else None
        if base_key:
            label = _base_axis_label(drawn[0].nation, points, ttm, in_its_currency, by_date)
        elif shares:
            label = (SHARES_TTM_AXIS_LABEL if ttm else SHARES_AXIS_LABEL).format(whose=whose)
        elif ttm:
            label = _ttm_axis_label(points, in_its_currency, f"{CURRENCY_SYMBOLS[currency]} {by_date}" if by_date else "")
        elif kind == "gap":
            label = GAP_AXIS_LABEL
        else:
            label = _balance_axis_label(measure, measured, currency, by_date)
        apply_axes_formatting(ax_yield, ax_macro, on_yield_axis, metadata, label)
        if balance_format is not None:
            # A balance's ticks in its currency (or in percent under -r, the yield axis's own), on both sides.
            for ax in (ax_yield, ax_macro):
                ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _pos: balance_format(value)))
    # --reg: each nation's amount or population fitted by straight pieces, now that the axis limits are set; none
    # against a base or as TTM changes, whose curves are not the series the segments fit.
    rate_labels: list[RateLabel] = []
    if measured.regression and base_key is not None and kind in ("amount", "count"):
        print("  Note: --reg draws no segments on a comparison against a base nation.")
    elif measured.regression and shares:
        print(f"  Note: --reg draws no segments on the shares of the {whose} total.")
    elif measured.regression and ttm and kind in ("amount", "count", "fx", "commodities", "shares", "companies"):
        print("  Note: --reg draws no segments on the comparison's TTM changes.")
    elif measured.regression and kind == "balance":
        print("  Note: --reg draws no segments on the balances, which change sign (its pieces fit a log axis).")
    elif measured.regression and kind == "gap":
        print("  Note: --reg draws no segments on market value over face value, which changes sign (its pieces fit a log axis).")
    if measured.regression and not on_left:
        for curve in drawn:
            rate_labels += add_regression_segments(ax_macro, curve.frame, curve.fitted, curve.projected, curve.config)
    handles = [handle for curve in drawn for handle in curve.handles]
    # A yield less later inflation's years to come (batch 54.5): one grey entry says what the finer dots are, as on a
    # nation's chart; each nation's at its own bank's target today.
    taken_at = sorted({getattr(line, _YEARS_TO_COME_ATTR) for curve in drawn for line in _drawn_lines(curve)
                       if hasattr(line, _YEARS_TO_COME_ATTR)})
    if taken_at:
        handles.append(Line2D(
            [], [], color=PROJECTION_KEY_COLOR, linewidth=YIELD_LINE_STYLE["linewidth"] * measured.line_scale,
            label=years_to_come_label(taken_at[0]) if len(taken_at) == 1 else YEARS_TO_COME_EACH, **YEARS_TO_COME_STYLE,
        ))
    if any(curve.projection_drawn for curve in drawn):
        width = max(style["linewidth"] for style in MACRO_PLOT_STYLES.values()) * measured.line_scale
        words = projection_label({LISTED_COLUMN} if measure == "listed" else frozenset(), level=any(curve.held_level for curve in drawn), alone=measure == "listed")
        handles.append(Line2D([], [], color=PROJECTION_KEY_COLOR, linewidth=width, alpha=measured.setting("projection-strength"), label=words))
    if rate_labels:
        handles.append(regression_legend_entry(measured, rate_labels))
    quote_time = max(quotes) if quotes else None
    if quote_time is not None:
        mark_quote_time(figure, quote_time, MARKET_TIMEZONE)
    if fx_reference is not None:
        # One commodity in the other has no prices to be adjusted by (54.54).
        adjusted = measure == REAL_FX_MEASURE and (not drawn or fx_reference not in ASSET_CODES or any(not curve.nation.asset for curve in drawn))
        title = short_title = _fx_title(drawn, fx_reference, ttm, adjusted) + (f" ({older})" if older else "")
    else:
        title, short_title = _titles(drawn, measure, measured, drawn[0].nation if base_key else None,
                                     (points or balance_format is not None) if ttm else None, shares, in_one)
        if older:
            title, short_title = (f"{each} ({older})" for each in (title, short_title))
    finish_legend_and_title(
        ax_yield,
        [handles, []] if on_left else [[], handles],
        title,
        measured,
        drawn_date_span((ax_yield, ax_macro)),
        [label for curve in drawn for label in curve.end_labels] if measured.end_labels else [],
        quote_time,
        rate_labels,
        MARKET_TIMEZONE,
        short_title,
        None,
    )
    if kind in ("balance", "spread", "gap") and base_key is None:
        # 0 marked (batch 47.4), a balance changing sign, or a spread (54.5 (b)) in place of the shading of its
        # inverted stretches, or market value over face value (54.55), 0 where the two are one; drawn last, since a line across the axes in their own fractions would count as data from
        # 1970 in the dates the subtitle gives (``drawn_date_span``).
        ax_yield.axhline(0.0, color="black", linewidth=0.8 * measured.line_scale, zorder=1, label="_nolegend_")
    note_worked_out(figure, config)


def _artists(*axes: Axes) -> set[Artist]:
    """The lines and filled areas on ``axes``: those a nation's drawing adds are recoloured for it (``_as_nation``)."""
    return {artist for ax in axes for artist in (*ax.get_lines(), *ax.collections)}


def _as_nation(added: set[Artist], nation: Nation) -> None:
    """Give the lines and bands a nation's curve added its colour, and its name where it is exported and read out ("Canada: 10-Year Yield").

    Its legend entry is named after this (``draw_compare``); every other
    label is hidden from the legend, which has one entry for each nation.
    """
    colour = COMPARE_COLOURS[nation.key]
    for artist in added:
        artist.set_color(colour)
        if isinstance(artist, Line2D):
            if not artist.get_label().startswith("_"):
                artist.set_label("_nolegend_")
            marked = series_of(artist)
            if marked is not None:
                mark_series(artist, f"{nation.name}: {marked[0]}", marked[1])


# The legend's grey entry for the years to come where the nations' banks' targets differ (batch 54.5).
YEARS_TO_COME_EACH = "Years to come at each bank's target"


def _draw_yield(country: Country, ax: Axes, yields: pd.DataFrame, own: PlotConfig, nation: Nation) -> _Drawn | None:
    """A yield term, by the nation's own yield drawer (its monthly history in steps, its daily data as a line), solid (``_SOLID``).

    A yield less later inflation's years to come keep their finer dots (batch 54.5), which say they are taken at the
    target, not measured.
    """
    before = len(ax.get_lines())
    lines = country.draw_yield_lines(ax, yields, own)
    if not lines:
        return None
    for line in ax.get_lines()[before:]:
        if not hasattr(line, _YEARS_TO_COME_ATTR):
            line.set_linestyle(_SOLID["linestyle"])
    return _Drawn(nation, lines[:1], [(lines[0], format_yield)], own)


def _draw_spread(ax: Axes, rates: list, own: PlotConfig, nation: Nation) -> _Drawn | None:
    """A spread (batch 54.5 (b)), by ``plotting.add_rate_lines`` as the nation's chart draws it: its monthly stretch in steps, broken at gaps; without the shading of its inverted stretches (``draw_compare`` draws a 0 line)."""
    pairs = add_rate_lines(ax, [curve for curve in rates if curve.spread], own, shade_inversions=False)
    if not pairs:
        return None
    line, curve = pairs[0]
    return _Drawn(nation, [], [(last_piece(line), _end_label_format(curve, own))], own, pairs=pairs)


def _draw_rate(ax: Axes, rates: list, own: PlotConfig, nation: Nation) -> _Drawn | None:
    """The policy rate or inflation, by ``plotting.add_rate_lines``: held in steps, a change announced drawn from its day, the U.S. target range a band; solid (``_SOLID``)."""
    pairs = add_rate_lines(ax, [replace(curve, style=curve.style | _SOLID) for curve in rates], own)
    if not pairs:
        return None
    line, curve = pairs[0]
    return _Drawn(nation, [], [(last_piece(line), _end_label_format(curve, own))], own, pairs=pairs,
                  projection_drawn=curve.projected is not None)  # inflation carried on (batch 43.1)


def _draw_amount(
    ax: Axes, macro: pd.DataFrame, own: PlotConfig, nation: Nation, metadata: CountryMetadata, currency: str | None, rests_on: pd.Timestamp | None = None
) -> _Drawn | None:
    """Debt (at face or at market value), GDP, interest or the listed companies' value, by ``plotting.add_macro_line``, as the nation's chart draws it but solid (``_SOLID``): Canada's and Mexico's federal debt alone before its aggregate dotted, and South Korea's central government's interest and China's general budgets' before their general government's, the projection faint."""
    measure = own.compare_measure
    # At market value (54.55): the box's line, or South Korea's one debt, which is at market value.
    keys = {"debt": ("debt", "federal_debt"), "market": ("debt", "market_debt"), "gdp": ("gdp",), "interest": ("interest", "central_interest"), "listed": ("listed",)}[measure]
    macro_format = format_percent if own.in_percent else partial(format_currency, prefix=CURRENCY_SYMBOLS[currency])
    projected = projections_drawn(macro)
    if rests_on is not None:  # what it is drawn against is worked out from this date on (``_rests_on``), and so is it
        projected = {column: min(start, rests_on) for column, start in projected.items()}
    in_range = filter_to_date_range(macro, DATE_COLUMN, own)
    aggregate_debt = metadata.debt_column in macro.columns
    lines: list[tuple[Line2D, str]] = []
    drawn_keys: list[str] = []
    for style_key, enabled, column, label in metadata.macro_specs(own, aggregate_debt=aggregate_debt):
        if style_key not in keys:
            continue
        line = add_macro_line(
            ax,
            in_range,
            enabled=enabled,
            column=column,
            label=label,
            style=MACRO_PLOT_STYLES[style_key] | ({} if style_key in ("federal_debt", "central_interest") else _SOLID),
            value_format=macro_format,
            strength=own.setting("projection-strength"),
            projected_from=projected.get(column),
            filled=own.daily and SERIES_KINDS[style_key].filled_in,
            # A change in the read-out (batch 44), as on the nation's chart: in the amounts' currency, under -r in bp or pp.
            amount=None if own.in_percent else macro_format,
        )
        if line is not None:
            lines.append((line, column))
            drawn_keys.append(style_key)
    if not lines:
        return None
    end_labels = [
        (line, (lambda value, fmt=macro_format: PROJECTION_LABEL_PREFIX + fmt(value)) if column in projected else macro_format)
        for (line, column), key in zip(lines, drawn_keys) if HANDED_OVER_TO.get(key) not in drawn_keys
    ]
    return _Drawn(nation, [lines[0][0]], end_labels, own, fitted=lines, frame=macro, projected=projected,
                  projection_drawn=any(column in projected for _line, column in lines),
                  held_level=any(column in macro.attrs.get(LEVEL_ATTR, []) for _line, column in lines))


def _rests_on(keys: list[str], config: PlotConfig, whose: str) -> pd.Timestamp | None:
    """The date from which a comparison of the listed companies' value against the nations ``keys`` (the base alone, or every one summed) rests on a value carried on by share prices: the earliest of their last figures; None where none is.

    For this measure alone (25.1): a figure of it may be two years old, India's, where the other amounts' projections run a
    quarter or two. With an End in the past nothing is carried on, and the curves end there: the log says whose figure ends them.
    """
    lasts = {key: values.index[-1] for key in keys if (values := listed_value(key)) is not None}
    if not lasts:
        return None
    first = min(lasts, key=lasts.get)
    if config.projections and config.quotes_can_reach:
        return lasts[first]
    if lasts[first] < config.end:
        print(f"  Note: {whose} at {lasts[first]:%Y-%m-%d}, {nation_by_key(first).name}'s last figure.")
    return None


def _draw_balance(ax: Axes, macro: pd.DataFrame, own: PlotConfig, nation: Nation, currency: str | None) -> _Drawn | None:
    """A balance of payments' balance (batch 47.4): the pair --payments draws, credits less debits, by ``plotting.add_macro_line`` as the pair is drawn, solid.

    Measured as the pair is (-r, -p, --constant, the currency), so the
    balance is too; carried on to today, faint, from the earlier of its two
    curves' last data (--projections, as GDP is). Drawn on the yield axis
    (``draw_compare``), whose scale is linear: a balance changes sign.
    """
    measure = own.payments_items[0]
    column, label, _axis = _BALANCES[measure]
    if PAYMENTS_CREDITS_COLUMN not in macro.columns or PAYMENTS_DEBITS_COLUMN not in macro.columns:
        return None
    macro_format = format_percent if own.in_percent else partial(format_currency, prefix=CURRENCY_SYMBOLS[currency])
    in_range = filter_to_date_range(macro, DATE_COLUMN, own)
    frame = pd.DataFrame({DATE_COLUMN: in_range[DATE_COLUMN],
                          column: in_range[PAYMENTS_CREDITS_COLUMN] - in_range[PAYMENTS_DEBITS_COLUMN]})
    projected_from = [when for name, when in macro.attrs.get(PROJECTION_ATTR, {}).items() if name in (PAYMENTS_CREDITS_COLUMN, PAYMENTS_DEBITS_COLUMN)]
    projected = {column: min(projected_from)} if projected_from else {}
    line = add_macro_line(
        ax,
        frame,
        enabled=True,
        column=column,
        label=label,
        style=MACRO_PLOT_STYLES["payments_credits"] | _SOLID,
        value_format=macro_format,
        strength=own.setting("projection-strength"),
        projected_from=projected.get(column),
        filled=own.daily and SERIES_KINDS["payments_credits"].filled_in,
        amount=None if own.in_percent else macro_format,  # a change in the read-out, as the pair's
    )
    if line is None:
        return None
    end_label = (lambda value: PROJECTION_LABEL_PREFIX + macro_format(value)) if projected else macro_format
    return _Drawn(nation, [line], [(line, end_label)], own, projected=projected, projection_drawn=bool(projected))


def _draw_gap(ax: Axes, values: pd.Series, own: PlotConfig, nation: Nation) -> _Drawn | None:
    """Market value over face value (batch 54.55), in percent of the face value at each quarter's end (``values``, ``market_value.market_over_face``): straight lines through its points, from Start or the first of them to the last or the End."""
    label = compare_title(own.compare_measure)
    # From its first quarter's first day, as the nations' charts warn of a quarter's figure: a Start inside it asks for nothing before it.
    warn_series_coverage(own.start, {f"{nation.name}: debt at both values (BIS)": values.index[0].to_period("Q").start_time})
    points = cut_to(values, own.start, own.end)
    style = {"linewidth": MACRO_PLOT_STYLES["debt"]["linewidth"]} | SERIES_KINDS["market_over_face"].drawstyle
    written = partial(signed_percent, places=1)
    line = add_macro_line(
        ax, pd.DataFrame({DATE_COLUMN: points.index, label: points.to_numpy()}), enabled=True, column=label, label=label, style=style,
        value_format=written, strength=own.setting("projection-strength"), axis=YIELD_AXIS,
    )
    return None if line is None else _Drawn(nation, [line], [(line, written)], own)


def _balance_axis_label(measure: str, config: PlotConfig, currency: str | None, by_date: str = "") -> str:
    """The yield axis's label for the balances (batch 47.4): "TTM current account balance (US$)", "... (% of GDP)", per person, at constant prices; "(US$ at each date's rate)" (``by_date``, 54.18)."""
    words = _BALANCES[measure][2]
    if config.relative:
        return f"{words} (% of GDP)"
    unit = CURRENCY_SYMBOLS[currency] if currency is not None else "$"
    per = " per person" if config.per_capita else ""
    constant = ", constant prices" if config.constant_prices else ""
    return f"{words}{per} ({unit}{f' {by_date}' if by_date else ''}{constant})"


def _rebased(drawn: list[_Drawn]) -> str | None:
    """Rebase each nation's price index to 100 at the first date in the window where every nation drawn has a value (batch 47.4); that date, "2015-01-01", or None.

    So the curves start together and part by their inflation since (decision
    154; alternative: a fixed year at 100, or each index on its own base). A
    curve is scaled whole, its projection with it; its read-out and line
    label write the rebased index, and Export chart its unit, "index,
    2015-01-01 = 100". One with no value on that date (it had ended) keeps its
    own base, and its unit says so.
    """
    firsts = []
    for curve in drawn:
        points = [np.asarray(line.get_xydata(), dtype=float) for line in _drawn_lines(curve)]
        finite = [xy[np.isfinite(xy[:, 1]), 0] for xy in points]
        finite = [xs for xs in finite if len(xs)]
        if finite:
            firsts.append(min(float(xs.min()) for xs in finite))
    if not firsts:
        return None
    common = max(firsts)
    seconds = int(round(common * 86400.0))
    on = str((np.datetime64(get_epoch(), "s") + np.timedelta64(seconds, "s")).astype("datetime64[D]"))
    for curve in drawn:
        lines = _drawn_lines(curve)
        at = value_at(lines, np.array([common]))[0] if lines else np.nan
        if not np.isfinite(at) or at <= 0:
            continue
        for line in lines:
            xy = np.asarray(line.get_xydata(), dtype=float)
            line.set_ydata(xy[:, 1] * (100.0 / at))
            marked = series_of(line)
            if marked is not None:
                mark_series(line, marked[0], f"{INDEX_AXIS_PREFIX}index, {on} = 100")
    return on


def _as_density(extra: ExtraCurve, nation: Nation) -> ExtraCurve:
    """The population's curve ``extra`` as the nation's density (batch 54.6): its estimates, and its projection, over the land area of the territory each counts (``land.population_density``)."""
    return replace(
        extra,
        values=population_density(nation.key, extra.values),
        label=DENSITY_LABEL,
        title=DENSITY_LABEL,
        axis_label=DENSITY_AXIS_LABEL,
        export_axis=DENSITY_AXIS,
        kind="density",
    )


def _draw_count(ax: Axes, macro: pd.DataFrame, own: PlotConfig, nation: Nation) -> tuple[_Drawn | None, ExtraCurve | None]:
    """The population or its density (batch 54.6), by ``plotting.add_macro_line``, as the nation's chart draws it on its extra axis (``plotting.extra_points``): through its points, filled in with daily values, carried on to today faint (batch 43.1)."""
    # The solo config draws the measure's curve alone, so the nation's extra axes hold that one (batch 14.1).
    extra: ExtraCurve | None = next(iter(macro.attrs.get(EXTRA_CURVES_ATTR, ())), None)
    if extra is None:
        return None, None
    if own.compare_measure == "density":
        extra = _as_density(extra, nation)
    frame = pd.DataFrame({DATE_COLUMN: extra.values.index, extra.label: extra.values.to_numpy()})  # its figures, --reg's
    in_range, drawn_from = extra_points(extra, own)
    line = add_macro_line(
        ax, in_range, enabled=True, column=extra.label, label=extra.label, style=extra.style,
        value_format=extra.value_format, projected_from=drawn_from, strength=own.setting("projection-strength"), axis=extra.export_axis,
        filled=own.daily and SERIES_KINDS[extra.kind].filled_in,
        amount=format_population,  # a change in the read-out (batch 44), as on the nation's chart
    )
    if line is None:
        return None, extra
    end_label = extra.value_format if drawn_from is None else (lambda value: PROJECTION_LABEL_PREFIX + extra.value_format(value))
    # Its figures alone fitted by --reg; the legend's grey entry where a projection is drawn.
    projected = {} if extra.projected_from is None else {extra.label: extra.projected_from}
    return _Drawn(nation, [line], [(line, end_label)], own, fitted=[(line, extra.label)], frame=frame, projected=projected,
                  projection_drawn=drawn_from is not None), extra


def _fx_currencies(config: PlotConfig, reference: str) -> dict[str, Nation]:
    """The currencies the comparison's exchange rates are drawn for (batch 54.1): each ticked nation's once, in the nations' order, the reference's left out; each with the first nation ticked in it."""
    found: dict[str, Nation] = {}
    for nation in config.as_currencies:  # gold and silver among them (54.38), under --treat-as-currency (56.1)
        if nation.currency != reference:
            found.setdefault(nation.currency, nation)
    return found


def _draw_fx(ax: Axes, config: PlotConfig, own: PlotConfig, reference: str, ttm: bool) -> tuple[list[_Drawn], ExtraAxis | None, str]:
    """The exchange rates compared (batch 54.1): a curve for each currency ticked but the reference, on ``ax``; with the axis they share.

    Terry, 2026-12-15: "Add ‘Exchange Rates’ to the ‘Compare Nations’ tab and
    have it work the same way that exchange rates currently work on the
    national tabs", ruled the same day with "the normalized to 100 at the
    start of the window method as present, so it serves a different purpose"
    from the nations' charts' rates as quoted (54.2). So each is its units
    per unit of the reference (decision 230; ``fx.units_per_unit``, Valet's
    days after FRED's last to the End), set to 100 on its first date in the
    window (``plotting._first_in_window``), on a log axis, as --fx drew two
    or more from 14.2 to 54.2; one currency too, the chart comparing their
    moves rather than their levels. The axis names the date where every
    currency's is the same, else "First Date" (the euro's from 1999). Drawn
    as a nation's chart draws them (``plotting.add_macro_line``,
    ``extra_points``), in each currency's colour (``FX_COLOURS``), named
    "CAD per USD" in the legend, Export chart and the read-out. Under --ttm
    (``ttm``) each is drawn as quoted, from a year before Start (``own``),
    for ``_ttm_change`` to make its change in per cent. A currency with no
    rate by the End is left off, with a line in the log saying why. FRED's
    rates are asked together first (``fx.fred_ahead_for``).

    --compare:rfx (54.54): each adjusted for the consumer prices of both its
    currencies first (``real_fx.adjusted_for_inflation``), and named so; the
    month whose prices it is at goes unsaid, since at 100 on its first date,
    or as a change, a line is the same at any month's.

    Third, what the title says of the reference where that is the Henry Hub's
    gas, or iron ore, and a line drawn holds its older price (56.5, ``plotting.older_price_drawn``).
    """
    rates: dict[str, tuple[Nation, pd.Series]] = {}
    currencies = _fx_currencies(config, reference)
    if not currencies:
        print(f"  Note: the exchange rates compared draw nothing: no nation ticked is in another currency than {reference}.")
    with chart_ending(own.end):  # a chart that ended long ago asks nothing for the recent part (19.2 (b))
        fred_ahead_for((reference, *currencies))  # FRED's rates asked together, then read in turn
    quotes = metals_now((reference, *currencies), own)
    note_prices((reference, *currencies), own)
    for other, nation in currencies.items():
        label = rate_label(other, reference)
        with chart_ending(own.end):
            values = standing(units_per_unit(other, reference, until=own.end, quotes=quotes), own, other, reference)
        if values.empty:
            print(f"  Warning: no exchange rate of {label}; it is left off the comparison.")
            continue
        rates[other] = (nation, values)
    adjusted: frozenset[str] = frozenset()
    if config.compare_measure == REAL_FX_MEASURE:
        real = adjusted_for_inflation({other: values for other, (_nation, values) in rates.items()}, reference, own.end)
        rates = {other: (currencies[other], values) for other, values in real.values.items() if not values.empty}
        adjusted = real.adjusted
    for other, (_nation, values) in rates.items():
        warn_series_coverage(config.start, {f"{rate_label(other, reference)} (the comparison)": values.index[0]})
    firsts = {} if ttm else {other: _first_in_window(values, config) for other, (_nation, values) in rates.items()}
    shared_first = set(firsts.values())
    base_words = f"{next(iter(shared_first)):%Y-%m-%d}" if len(shared_first) == 1 and None not in shared_first else FX_REBASED_EACH
    axis_label = (FX_REAL_AXIS_LABEL_REBASED if adjusted else FX_AXIS_LABEL_REBASED).format(base=base_words)
    if reference in COMPANY_NAMES:  # a company's market value in each currency (14.0)
        axis_label = axis_label.replace(FX_TITLE_MANY, f"Market Value of {reference_words(reference)}")
    if reference in COMMODITY_NAMES:  # the price of an ounce in each currency (54.13)
        axis_label = axis_label.replace(FX_TITLE_MANY, f"Price of {COMMODITY_UNITS[reference].article} {reference_words(reference)}")
    drawn: list[_Drawn] = []
    axis: ExtraAxis | None = None
    older = ""
    for other, (nation, values) in rates.items():
        label = unit = rate_label(other, reference)
        if other in adjusted:
            label = FX_REAL_LABEL_REBASED.format(rate=label)
        label = named_for_older_price(label, (other,), values, own)
        said = older_price_drawn(reference, values, own) if reference in OLDER_PRICES else ""  # by its title, for every line
        if not ttm:
            first = firsts[other] if firsts[other] is not None else values.index[0]
            values = values / float(values.loc[first]) * 100.0
            unit = f"index, {first:%Y-%m-%d} = 100"
        extra = ExtraCurve(
            values,
            label=label,
            title=FX_TITLE_MANY,
            axis_label=axis_label,
            style=FX_STYLE | {"color": FX_COLOURS[other]},
            value_format=format_fx if ttm else format_index,
            tick_format=format_index_tick,
            export_axis=FX_AXIS_PREFIX + unit,
            kind="fx",
            axis_group="fx",
            figures_alone=other in COMPANY_NAMES or reference in COMPANY_NAMES,
        )
        frame = pd.DataFrame({DATE_COLUMN: values.index, label: values.to_numpy()})  # its figures, --reg's
        in_range, drawn_from = extra_points(extra, own)
        before = _artists(ax)
        line = add_macro_line(
            ax, in_range, enabled=True, column=label, label=label, style=extra.style, value_format=extra.value_format,
            projected_from=drawn_from, strength=own.setting("projection-strength"), axis=extra.export_axis, filled=own.daily and SERIES_KINDS["fx"].filled_in,
            amount=format_population,  # a change in the read-out (batch 44), as on the nations' charts
        )
        if line is None:
            print(f"  Note: {label} has no rate in the window; it is left off the comparison.")
            continue
        if extra.figures_alone:
            mark_figures_alone(line)
        older = older or said
        if axis is None:
            axis = ExtraAxis(ax, axis_label, format_index_tick, COMPARED_FX_MIN_PAD_DECADES)
        # Its lines kept, as ``draw_compare`` keeps a nation's: ``_ttm_change`` reads them there.
        drawn.append(_Drawn(nation, [line], [(line, extra.value_format)], own, fitted=[(line, label)], frame=frame,
                            artists=_artists(ax) - before))
    return drawn, axis, older


def private_compared(config: PlotConfig) -> list[Nation]:
    """The private indexes on the comparison chart of ``config`` (batch 57.1): those drawn, where it compares share prices."""
    if compare_kind(config.compare_measure) != "shares":
        return []
    return [index for index in PRIVATE_INDEXES if index.key in config.private_indexes]


def _draw_shares(ax: Axes, config: PlotConfig, own: PlotConfig) -> tuple[list[_Drawn], ExtraAxis | None, str]:
    """The share prices compared (batch 57): the index of every nation ticked and every index ticked in the block Equities, on ``ax``; with the axis they share, and the one currency they are converted to ("": each in its own).

    Converted where a base nation or a master currency is chosen, the base's first, as the exchange rates' reference
    is. Each at 100 on the first date in the window all have (``plotting.share_curves``), in its nation's colour; the euro
    area's where the European Union is ticked. Under --ttm ``own`` begins a year before Start.
    """
    ticked = [index for index in EQUITIES if getattr(config, index.show_field) or getattr(config, nation_by_key(index.shares_of).show_field)]
    ticked += private_compared(config)  # batch 57.1: each at its days' closes, among the others' months
    one = nation_by_key(config.base_nation).currency if config.base_nation is not None else config.master_in_effect
    if not ticked:
        print("  Note: the share prices compared draw nothing: no nation and no share index is ticked.")
    with chart_ending(own.end):
        curves = share_curves([(index, one or index.currency) for index in ticked], own, adjusted=config.compare_measure == REAL_SHARES_MEASURE, by_nation=True, all_in_one=bool(one))
    drawn, axis = _draw_at_100(ax, curves, own)
    return drawn, axis, one or ""


def _draw_commodities(ax: Axes, config: PlotConfig, own: PlotConfig) -> tuple[list[_Drawn], ExtraAxis | None, str]:
    """The commodities' prices compared (56.3): each commodity ticked in the block Commodities, on ``ax``, all in one currency; with the axis they share, and that currency.

    Terry, 2027-01-01, his yes to "Commodity prices side by side on the Compare tab". A measure of its own, since among
    the exchange rates compared a commodity's line falls as it gains. The base nation's currency, or the commodity that is the base, else the master's, else U.S.
    dollars, as the exchange rates' reference is; that commodity has no line. Each at 100 on the first date in the window
    all have (``plotting.commodity_curves``), in its own colour, named by its name alone, the axis and the title saying
    what it is in. Under --ttm ``own`` begins a year before Start.
    """
    ticked = [commodity for commodity in COMMODITIES if getattr(config, commodity.show_field)]
    one = nation_by_key(config.base_nation).currency if config.base_nation is not None else config.master_in_effect or COMPARE_DEFAULT_CURRENCY
    if not ticked:
        print("  Note: the commodity prices compared draw nothing: no commodity is ticked.")
    elif any(commodity.currency == one for commodity in ticked):
        print(f"  Note: {COMMODITY_NAMES[one]} is what the prices compared are in; it has no line.")
    with chart_ending(own.end):
        curves = commodity_curves([commodity for commodity in ticked if commodity.currency != one], one, own, adjusted=config.compare_measure == REAL_COMMODITIES_MEASURE)
    drawn, axis = _draw_at_100(ax, curves, own)
    for curve in drawn:
        for line in curve.handles:  # its name on the chart; a saved file's and the read-out's keep the currency and the unit
            line.set_label(line.get_label().replace(rate_label(one, curve.nation.currency), COMMODITY_NAMES[curve.nation.currency], 1))
    return drawn, axis, one


def _draw_at_100(ax: Axes, curves: Sequence[tuple[Nation, ExtraCurve]], own: PlotConfig) -> tuple[list[_Drawn], ExtraAxis | None]:
    """Draw on ``ax`` the curves of things priced, each at 100 on one date (``share_curves``, ``commodity_curves``), and return them with the axis they share; one with no figure in the window is left off, with a note."""
    drawn: list[_Drawn] = []
    axis: ExtraAxis | None = None
    for index, extra in curves:
        frame = pd.DataFrame({DATE_COLUMN: extra.values.index, extra.label: extra.values.to_numpy()})  # its figures, --reg's
        in_range, _projected = extra_points(extra, own)
        before = _artists(ax)
        line = add_macro_line(
            ax, in_range, enabled=True, column=extra.label, label=extra.label, style=extra.style, value_format=extra.value_format,
            strength=own.setting("projection-strength"), axis=extra.export_axis, filled=False, amount=format_population,
        )
        if line is None:
            print(f"  Note: {index.name} has no figure in the window; it is left off the comparison.")
            continue
        if extra.figures_alone:
            mark_figures_alone(line)
        if axis is None:
            axis = ExtraAxis(ax, extra.axis_label, format_index_tick, COMPARED_FX_MIN_PAD_DECADES)
        drawn.append(_Drawn(index, [line], [(line, extra.value_format)], own, fitted=[(line, extra.label)], frame=frame, artists=_artists(ax) - before))
    return drawn, axis


def _draw_companies(ax: Axes, config: PlotConfig, own: PlotConfig, *, listed_alone: bool, shares: bool = False) -> tuple[list[_Drawn], ExtraAxis | None, str]:
    """The companies' market values compared (14.0): each company ticked in the block Companies, on ``ax``, all in one currency; with the axis they share, and that currency.

    The base nation's currency, else the master's, else U.S. dollars, as the exchange rates' reference is. Each in its
    own colour, named by its name alone, the axis and the title saying what it is of; what it was worth before its
    listing dashed, in an entry of its own (``plotting.company_curves``). ``listed_alone``: without that, for the TTM
    changes and for the shares of the companies' total, which an estimate has no place in. Those (``shares``) are taken
    in U.S. dollars whatever the master, a share being the same in any currency and a company its own master still one
    of the total; on the dates every company drawn has a figure, so that no value between two quarters' ends goes in.
    Under --ttm ``own`` begins a year before Start.
    """
    ticked = [company for company in COMPANIES if getattr(config, company.show_field)]
    one = nation_by_key(config.base_nation).currency if config.base_nation is not None else config.master_in_effect or COMPARE_DEFAULT_CURRENCY
    if shares:
        one = COMPARE_DEFAULT_CURRENCY
    if not ticked:
        print("  Note: the market values compared draw nothing: no company is ticked.")
    ticked = [company for company in ticked if company.currency != one]
    with chart_ending(own.end):
        curves = company_curves([(company, one) for company in ticked], own, adjusted=config.compare_measure == REAL_COMPANIES_MEASURE, by_company=True, listed_alone=listed_alone)
    if listed_alone:
        kept = []
        for company, extra in curves:
            figures = extra.values.index
            if len(figures) and figures[-1] < figures[0] + (pd.DateOffset(years=1) if config.ttm else pd.Timedelta(days=1)):
                begins = companies.market_value(company.currency).index[0]
                print(f"  Note: {company.name}'s listed figures begin on {begins:%Y-%m-%d} and are too few for this chart; it is left off the comparison.")
            else:
                kept.append((company, extra))
        curves = kept
    if shares and curves:
        common = reduce(pd.DatetimeIndex.intersection, (extra.values.index for _company, extra in curves))
        latest, extra = max(curves, key=lambda curve: curve[1].values.index[0])
        if (first := extra.values.index[0]) > own.start and len(curves) > 1:
            print(f"  {latest.name}'s first figure, {first:%Y-%m-%d}, is the latest; the shares are taken on the dates all of them have one.")
        curves = [(company, replace(extra, values=extra.values.loc[common])) for company, extra in curves]
    drawn: dict[str, _Drawn] = {}
    axis: ExtraAxis | None = None
    for company, extra in curves:
        in_range, _projected = extra_points(extra, own)
        before = _artists(ax)
        line = add_macro_line(
            ax, in_range, enabled=True, column=extra.label, label=extra.label, style=extra.style, value_format=extra.value_format,
            strength=own.setting("projection-strength"), axis=extra.export_axis, filled=False, amount=format_population,
        )
        if line is None:
            if not extra.estimated:
                print(f"  Note: {company.name} has no listed figure in the window.")
            continue
        draw_join(ax, extra, own)
        mark_figures_alone(line)
        line.set_label(COMPANY_BEFORE_LABEL.format(label=company.name) if extra.estimated else company.name)
        if axis is None:
            axis = ExtraAxis(ax, extra.axis_label, extra.tick_format)
        curve = drawn.setdefault(company.key, _Drawn(company, [], [], own, frame=pd.DataFrame({DATE_COLUMN: extra.values.index, extra.label: extra.values.to_numpy()})))
        curve.handles.append(line)
        curve.artists |= _artists(ax) - before
        if not extra.estimated:  # --reg's, and the name at the chart's edge
            curve.fitted.append((line, extra.label))
        if not extra.estimated or not curve.end_labels:
            curve.end_labels.append((line, extra.value_format))
    return list(drawn.values()), axis, one


def _fx_title(drawn: list[_Drawn], reference: str, ttm: bool, adjusted: bool = False) -> str:
    """The exchange rates' title (batch 54.1): "CAD, GBP & EUR Exchange Rates against USD", ", TTM % Change" after it under --ttm; its short form the same. Adjusted for inflation (54.54), "CAD, GBP & EUR Inflation Adjusted Exchange Rates against USD"."""
    # Against a commodity (54.13): "CAD, USD & GBP per Troy Ounce of Gold".
    against = f"per {reference_words(reference)}" if reference in ASSET_CODES else f"Exchange Rates against {reference}"
    if adjusted:
        against = f"{against}, Inflation Adjusted" if reference in ASSET_CODES else f"Inflation Adjusted {against}"
    phrase = against + (", TTM % Change" if ttm else "")
    currencies = [ASSET_SHORT_NAMES.get(curve.nation.currency, curve.nation.currency) for curve in drawn]
    if not currencies:
        return f"{phrase}: no other currency ticked has a rate"
    named = currencies[0] if len(currencies) == 1 else f"{', '.join(currencies[:-1])} & {currencies[-1]}"
    return f"{named} {phrase}"


def _titles(
    drawn: list[_Drawn], measure: str, config: PlotConfig, base: Nation | None = None, ttm_points: bool | None = None,
    shares: bool = False, in_one: str = "",
) -> tuple[str, str]:
    """The chart's title and its short form: "Canadian, US, UK & German 10-Year Yields", "CDN, US, UK & DEU 10-Year Yields" (decision 50's words for each nation).

    Against a base nation (batch 26.3) the others are named, then the base:
    "Canadian, UK & German 10-Year Yields (base: United States)", short
    "(base: US)"; the base alone where no other is drawn. ``ttm_points``, as
    TTM changes (batch 47.3): the measure's words end ", TTM Change" for a
    measure in percent (True), ", TTM % Change" for the others (False).
    ``shares``, the shares of the nations' total (batch 54.3): ", Shares of
    Their Total" after the measure's words, before the TTM change's. ``in_one``: the currency share prices are all
    converted to, " in USD" after them. The commodities' prices (56.3): "Gold, Silver & Copper Prices in CAD",
    adjusted "Inflation Adjusted Gold & Silver Prices in CAD", more than ``COMPANIES_NAMED`` "Prices of 12 Commodities in CAD".
    """
    unadjusted = {REAL_SHARES_MEASURE: SHARES_MEASURE, REAL_COMPANIES_MEASURE: COMPANIES_MEASURE, REAL_COMMODITIES_MEASURE: COMMODITIES_MEASURE}
    if in_one in ASSET_CODES:  # a commodity or a company has no consumer prices: nothing is adjusted
        measure = unadjusted.get(measure, measure)
    phrase = compare_title(measure) + (measure_title_suffix(config) if compare_kind(measure) in _AMOUNTS else "")
    if in_one and not (shares and compare_kind(measure) == "companies"):  # the share prices all in one currency (batch 57); a share of a total is in none
        phrase += f" in {ASSET_SHORT_NAMES.get(in_one, in_one)}"
    if shares:
        phrase += SHARES_TITLE
    if ttm_points is not None:
        phrase += ", TTM Change" if ttm_points else ", TTM % Change"
    if not drawn:
        kind = compare_kind(measure)
        none = f"{phrase} compared: none of the {kind if kind in ('commodities', 'companies') else 'nations'} ticked has it"
        return none, none

    def joined(words: list[str]) -> str:
        return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} & {words[-1]}"

    named = [curve for curve in drawn if base is None or curve.nation.key != base.key] or drawn
    if compare_kind(measure) == "companies" and len(named) > COMPANIES_NAMED:  # 14.0: eighteen names would leave the title no size
        many = phrase.replace("Market Values", f"Market Values of {len(named)} Companies", 1)
        return many, many
    long = [_METADATA[curve.nation.key].title_nation for curve in named]
    short = [_METADATA[curve.nation.key].title_short or _METADATA[curve.nation.key].title_nation for curve in named]
    if compare_kind(measure) == "commodities":
        first, last = phrase.split("Commodity Prices", 1)  # "Inflation Adjusted " or "", and " in USD", with ", TTM % Change" after it
        if len(named) > COMPANIES_NAMED:
            many = f"{first}Prices of {len(named)} Commodities{last}"
            return many, many
        short = [COMMODITY_SHORT_NAMES[curve.nation.currency] for curve in named]
        return f"{first}{joined(long)} Prices{last}", f"{first}{joined(short)} Prices{last}"
    if base is None:
        return f"{joined(long)} {phrase}", f"{joined(short)} {phrase}"
    own = _METADATA[base.key]
    return f"{joined(long)} {phrase} (base: {base.name})", f"{joined(short)} {phrase} (base: {own.title_short or own.title_nation})"


# ---------------------------------------------------------------------------
# Against a base nation (batch 26.3; Terry, 2026-11-12, decision 147: "That
# nations data would then be a flat line at 0% on the chart, and all the others
# would be % plus or minus around it")
# ---------------------------------------------------------------------------

def _drawn_lines(curve: _Drawn) -> list[Line2D]:
    """A curve's lines with data still drawn, in the order they start."""
    lines = [
        artist for artist in curve.artists
        if isinstance(artist, Line2D) and artist.axes is not None and np.isfinite(np.asarray(artist.get_xydata(), dtype=float)[:, 0]).any()
    ]
    return sorted(lines, key=lambda line: float(np.nanmin(np.asarray(line.get_xydata(), dtype=float)[:, 0])))


def _drawn_bands(curve: _Drawn) -> list[Artist]:
    """A curve's shaded bands (the U.S. target range's) still drawn: one taken off by the TTM change is not taken off again against a base."""
    return [artist for artist in curve.artists if not isinstance(artist, Line2D) and artist.axes is not None]


def _base_axis_label(base: Nation, points: bool, ttm: bool = False, currency: str | None = None, by_date: str = "") -> str:
    """The yield axis's label against a base nation: "Difference from United States (percentage points)", "% above or below Germany"; of TTM changes (batch 47.3), "TTM change, difference from United States (percentage points)"; of balances in a currency (47.4), "Difference from Germany (US$)"; amounts converted at each date's rate (``by_date``, 54.18) say so after the unit."""
    said = f", {by_date}" if by_date else ""
    if ttm:
        unit = "percentage points" if currency is None else CURRENCY_SYMBOLS[currency]
        return f"TTM change, difference from {base.name} ({unit}{said})"
    if currency is not None:
        return f"Difference from {base.name} ({CURRENCY_SYMBOLS[currency]}{said})"
    return f"Difference from {base.name} (percentage points)" if points else f"% above or below {base.name}{f' ({by_date})' if by_date else ''}"


def _against_base(ax: Axes, drawn: list[_Drawn], points: bool, amount_format=None, amount: ValueFormatter | None = None) -> None:
    """Make every curve of ``drawn`` its difference from the first's, the base nation's, which is drawn flat at 0.

    ``points``: a measure in percent (a yield, a rate, a share of GDP under
    -r), its difference in percentage points; otherwise (an amount in a
    currency, GDP, the population) the percentage above or below the base's.
    ``amount_format``, a balance in a currency (batch 47.4): its difference
    in that currency, written by it ("+US$85.2B"), its unit kept for Export;
    ``amount``, how the read-out writes that difference's own change (None in
    bp or pp, a spread's too).
    At each date a curve's value less the base's then in force; before the
    base's first value, or past its last, nothing. Each curve keeps its
    pieces and their steps: a piece is given the base's dates within its own,
    so a change of the base's shows where it falls. The U.S. target range as
    the base: its midpoint; as another's curve, both limits made differences
    and the band between them shaded again. The read-out, Export chart and
    the line labels write the differences ("+0.85%", "Canada: 10-Year Yield,
    less United States").
    """
    base = drawn[0]
    base_lines = _drawn_lines(base)
    # The base's values copied before any line is changed: its own are made 0 first.
    lower = pieces_of([line for line in base_lines if not is_upper(line)])
    upper = pieces_of([line for line in base_lines if is_upper(line)])
    base_dates = np.unique(np.concatenate([xs for xs, _ys, _stepped in lower]))

    def base_at(x: np.ndarray) -> np.ndarray:
        low = value_at(lower, x)
        high = value_at(upper, x) if upper else np.full(len(x), np.nan)
        return np.where(np.isfinite(high), (low + high) / 2.0, low)

    places = 2 if points else 1
    writer = partial(signed_percent, places=places)
    if amount_format is not None:
        writer = partial(signed_amount, amount_format=amount_format)
    differs = points or amount_format is not None
    phrase = "less" if differs else "% above or below"
    for curve in drawn:
        shading = _drawn_bands(curve)
        uppers = {line for line in _drawn_lines(curve) if is_upper(line)}  # told before their names change below
        for line in _drawn_lines(curve):
            if curve is base and line in uppers:
                line.remove()  # the base is one line, at its midpoint
                continue
            xy = np.asarray(line.get_xydata(), dtype=float)
            if curve is base:
                x = xy[:, 0]
                y = np.where(np.isfinite(xy[:, 1]) & np.isfinite(base_at(x)), 0.0, np.nan)
            else:
                x = np.union1d(xy[:, 0], base_dates[(base_dates >= xy[0, 0]) & (base_dates <= xy[-1, 0])])
                own, at_base = value_at([line], x), base_at(x)
                with np.errstate(invalid="ignore", divide="ignore"):
                    y = own - at_base if differs else np.where(at_base > 0, (own / at_base - 1.0) * 100.0, np.nan)
            if not differs:
                mark_rates_left(line, x, None if curve is base else lower, filled=curve.config.daily)
            line.set_data(x, with_held_end(line, y))
            quote_stretch.against(line, base_lines)
            remark_reading(line, writer, amount=amount)
            marked = series_of(line)
            if marked is not None:
                said = "the base" if curve is base else f"{phrase} {base.nation.name}"
                name = marked[0].replace(", lower limit", ", midpoint") if curve is base and uppers else marked[0]  # a range as base
                mark_series(line, f"{name}, {said}", YIELD_AXIS if amount_format is None else marked[1])
        for band in shading:  # a band's shading (the U.S. target range), drawn again between its limits as they now are
            colour, alpha = band.get_facecolor()[0][:3], band.get_alpha()
            band.remove()
            if curve is base:
                continue
            lines = _drawn_lines(curve)
            limits = [line for line in lines if line in uppers]
            if not limits:
                continue
            lows = [line for line in lines if line not in uppers]
            x = np.unique(np.concatenate([np.asarray(line.get_xydata(), dtype=float)[:, 0] for line in lines]))
            low, high = value_at(lows, x), value_at(limits, x)
            ax.fill_between(x, low, high, where=np.isfinite(high), step="post", color=colour, alpha=alpha,
                            linewidth=0, label="_nolegend_")
        # The line labels write the differences, a projected amount's still marked "≈" (PROJECTION_LABEL_PREFIX).
        curve.end_labels = [
            (line, (lambda value: PROJECTION_LABEL_PREFIX + writer(value)) if says_projected(formatter) else writer)
            for line, formatter in curve.end_labels if line.axes is not None
        ]
    # The base's legend entry a plain line in its colour (a band's key no longer stands for anything drawn), under the nation's
    # name alone, but for the European Union's, which keeps its words: "European Union (euro area's rate)" (``COMPARE_IN_PART``).
    first = next((line for line in _drawn_lines(base)), None)
    if first is not None:
        named = base.handles[0].get_label() if base.nation.rates_area else base.nation.name
        base.handles = [Line2D([], [], color=first.get_color(), linewidth=first.get_linewidth(), label=named)]


def _as_multiples(drawn: list[_Drawn], ax: Axes, config: PlotConfig, *, against_base: bool) -> bool:
    """Put the curves of ``drawn``, in per cent, on ``ax`` to be drawn as multiples, where enough of them go far in the window (``changes.wants_multiples``, 54.41); whether they were.

    The measure compared is one kind, so its curves are judged together: all
    of them move or none. ``against_base``: the first is the base nation's
    flat line, 1x by definition, which moves with them but isn't counted.
    """
    judged = drawn[1:] if against_base else drawn
    if not wants_multiples((values_in_window(_drawn_lines(curve), config.start, config.end) for curve in judged), config):
        return False
    for curve in drawn:
        lines = _drawn_lines(curve)
        read_as_multiples(lines)
        move_lines(lines, ax)
        curve.end_labels = [(line, change_label(formatter, IN_MULTIPLES)) for line, formatter in curve.end_labels]
    return True


# ---------------------------------------------------------------------------
# The shares of the nations' total (batch 54.3; Terry, 2026-12-15, decision
# 216: "If ticked, this uses the total of the tab nations as the basis for the
# horizontal line in the display. However, don't actually display a horizontal
# line in this case, but show the tab nations' curves as positive percentages
# of the tab-nation total.")
# ---------------------------------------------------------------------------

SHARES_TITLE = ", Shares of Their Total"
# The most companies (14.0) or commodities (56.3) the comparison's title names one by one; more, by their number.
COMPANIES_NAMED = 6
# "nations'", or for the companies' market values "companies'" (14.0).
SHARES_AXIS_LABEL = "Share of the {whose} total (%)"
SHARES_TTM_AXIS_LABEL = "TTM change in share of the {whose} total (percentage points)"
_SHARE_SAID = "share of the {whose} total"


def _day_numbers(index: pd.DatetimeIndex) -> np.ndarray:
    """Dates as matplotlib day numbers, by numpy's datetimes in seconds, as the lines' own x are."""
    seconds = (index.values.astype("datetime64[s]") - np.datetime64(get_epoch(), "s")).astype(np.int64)
    return seconds / 86400.0


def _date_of(x: float) -> str:
    """A matplotlib day number as its date, "2001-03-31"."""
    return str((np.datetime64(get_epoch(), "s") + np.timedelta64(int(round(x * 86400.0)), "s")).astype("datetime64[D]"))


def _usd_per_unit(drawn: list[_Drawn], end: pd.Timestamp) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Each drawn nation's U.S. dollars per unit of its currency on every date its rates give one, by nation key, as day numbers and rates; none for a nation in dollars.

    FRED's rates asked together first (``fx.fred_ahead_for``); Valet's days after FRED's last to the End
    (``fx.units_per_unit``). The dollar is only the common unit: a share is the same in any. A euro nation's
    before 1999 by its own currency then (``fx.money_of``, 13.1).
    """
    currencies = {curve.nation.currency for curve in drawn} - {"USD"}
    found: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    if not currencies:
        return found
    with chart_ending(end):  # a chart that ended long ago asks nothing for the recent part (19.2 (b))
        fred_ahead_for(("USD", *sorted(currencies)))
        for curve in drawn:
            if curve.nation.currency == "USD":
                continue
            values = units_per_unit("USD", money_of(curve.nation.key), until=end).dropna()
            found[curve.nation.key] = (_day_numbers(values.index), values.to_numpy(dtype=float))
            if not values.empty:
                print(f"  {curve.nation.name}: {curve.nation.currency} in USD at each date's rate, from {values.index[0]:%Y-%m-%d}.")
    return found


def _rate_at(rates: tuple[np.ndarray, np.ndarray] | None, x: np.ndarray) -> np.ndarray:
    """The rate in force at each date ``x`` (the last on or before it); 1 with no rates (a nation in dollars), NaN before the first."""
    if rates is None:
        return np.ones(len(x))
    days, values = rates
    at = np.searchsorted(days, x, side="right") - 1
    return np.where(at >= 0, values[np.clip(at, 0, None)] if len(values) else np.nan, np.nan)


def _shares(drawn: list[_Drawn], end: pd.Timestamp | None, whose: str = "nations'") -> list[_Drawn]:
    """Make every curve of ``drawn`` its share of the drawn nations' total, in %; return the curves with a share left.

    ``end``: the End, for nominal amounts converted at each date's rate (``_usd_per_unit``); None where the curves are
    already in one currency (at the End's rate under --constant) or are counts (the population). At each date a
    curve's value, in dollars, over the sum of every nation's then in force (a stepped piece's held to its next point),
    × 100: only where every nation has a value, so the shares begin where the last nation's figures do, which the
    log names. Each piece keeps its steps and its faintness, and is given the other nations' dates within its span, so
    a change of the total shows where it falls. The read-out, Export chart and the line labels give the shares
    ("23.4%"; "Canada: Aggregate Public Debt, share of the nations' total").
    """
    one_of = "company" if whose == "companies'" else "nation"
    rates = _usd_per_unit(drawn, end) if end is not None else {}
    pieces = {id(curve): pieces_of(_drawn_lines(curve)) for curve in drawn}
    dates = np.unique(np.concatenate([xs for each in pieces.values() for xs, _ys, _stepped in each]))
    dates = dates[np.isfinite(dates)]

    def in_dollars(curve: _Drawn, x: np.ndarray, own: np.ndarray | None = None) -> np.ndarray:
        value = value_at(pieces[id(curve)], x) if own is None else own
        return value * _rate_at(rates.get(curve.nation.key), x)

    def total_at(x: np.ndarray) -> np.ndarray:
        return np.sum([in_dollars(curve, x) for curve in drawn], axis=0)  # NaN wherever a nation has none

    # Where the shares begin: the latest of each nation's first figure, or its first rate.
    firsts = []
    for curve in drawn:
        finite = [xs[np.isfinite(ys)] for xs, ys, _stepped in pieces[id(curve)]]
        first = min((float(xs.min()) for xs in finite if len(xs)), default=np.nan)
        what = "figure"
        own_rates = rates.get(curve.nation.key)
        if own_rates is not None and (not len(own_rates[0]) or own_rates[0][0] > first):
            first, what = (own_rates[0][0] if len(own_rates[0]) else np.nan), "exchange rate"
        firsts.append((first, curve.nation, what))
    known = [entry for entry in firsts if np.isfinite(entry[0])]
    if known and len(drawn) > 1:
        first = max(entry[0] for entry in known)
        setters = [f"{nation.name}'s first {what}" for when, nation, what in known if when == first]
        if len(setters) == len(known):
            print(f"  The shares of the {whose} total begin {_date_of(first)}, where every {one_of}'s figures do.")
        else:
            print(f"  The shares of the {whose} total begin {_date_of(first)}, {' and '.join(setters)}.")
    writer = format_percent
    kept: list[_Drawn] = []
    for curve in drawn:
        for line in _drawn_lines(curve):
            xy = np.asarray(line.get_xydata(), dtype=float)
            xs = xy[:, 0][np.isfinite(xy[:, 0])]
            x = np.union1d(xs, dates[(dates >= xs.min()) & (dates <= xs.max())])
            with np.errstate(invalid="ignore", divide="ignore"):
                total = total_at(x)
                y = np.where(total > 0, in_dollars(curve, x, value_at([line], x)) / total * 100.0, np.nan)
            if not np.isfinite(y).any():
                line.remove()  # a piece wholly before the shares begin, or after they end
                continue
            line.set_data(x, y)
            remark_reading(line, writer)
            marked = series_of(line)
            if marked is not None:
                mark_series(line, f"{marked[0]}, {_SHARE_SAID.format(whose=whose)}", YIELD_AXIS)
        if not _drawn_lines(curve):
            print(f"  Note: {curve.nation.name} has no figure while every other {one_of} has one; it is left off the shares.")
            continue
        # The line labels write the shares, a projected amount's still marked "≈" (PROJECTION_LABEL_PREFIX).
        curve.end_labels = [
            (line, (lambda value: PROJECTION_LABEL_PREFIX + writer(value)) if says_projected(formatter) else writer)
            for line, formatter in curve.end_labels if line.axes is not None
        ]
        if any(handle.axes is None for handle in curve.handles):
            # Its legend entry's line taken off (Canada's federal debt alone, before the shares begin): a plain line in
            # its colour, as its first line still drawn.
            first = _drawn_lines(curve)[0]
            curve.handles = [Line2D([], [], color=first.get_color(), linewidth=first.get_linewidth(),
                                    linestyle=first.get_linestyle(), label=curve.handles[0].get_label())]
        kept.append(curve)
    return kept


# ---------------------------------------------------------------------------
# The TTM change (batch 47.3; Terry's item 4 of 2026-11-17, decision 154: "TTM
# % change -- where instead of plotting and comparing the selected series, it
# is the TTM % change in the named series that is compared")
# ---------------------------------------------------------------------------

def _ttm_axis_label(points: bool, currency: str | None = None, dated: str = "") -> str:
    """The yield axis's label for the TTM changes: "TTM change (percentage points)" for a measure in percent, "TTM change (US$)" for a balance (batch 47.4), else "TTM % change"; ``dated``, "US$ at each date's rate" where the amounts are so converted (54.18), the change being a currency's own then."""
    if currency is not None:
        return f"TTM change ({dated or CURRENCY_SYMBOLS[currency]})"
    return POINTS_AXIS_LABEL if points else PERCENT_AXIS_LABEL + (f" ({dated})" if dated else "")


def _ttm_change(drawn: list[_Drawn], change: Change, start: pd.Timestamp | None) -> None:
    """Make every curve of ``drawn`` its change over the twelve months to each date, from Start on (``changes.to_ttm_change``).

    ``change``: a measure in percent (a yield, a rate, a share of GDP under
    -r), in percentage points; a balance (batch 47.4) in its currency, a
    spread in points as it is quoted; any other (an amount, GDP, the
    population) in per cent. The curves were prepared from a year before Start
    (``solo_config``). The read-out, Export chart and the line labels write
    the changes ("+3.4%", "+0.25%", "+US$85.2B"; "Canada: 10-Year Yield, TTM
    change"). Where a curve's first piece lies wholly before Start (Canada's
    monthly yields), its label goes to the first piece left.
    """
    for curve in drawn:
        lines = _drawn_lines(curve)
        if not lines:
            continue
        ranged = any(is_upper(line) for line in lines)
        kept = to_ttm_change(lines, _drawn_bands(curve), change, start)
        # The line labels write the changes, a projected stretch's still marked "≈" (PROJECTION_LABEL_PREFIX).
        labelled = [(in_place_of(line, kept, change), formatter) for line, formatter in curve.end_labels]
        curve.end_labels = [(line, change_label(formatter, change)) for line, formatter in labelled if line is not None]
        if ranged:  # a range's legend entry a plain line in its colour, the band being gone
            first_line = next((line for line in _drawn_lines(curve)), None)
            if first_line is not None:
                curve.handles = [Line2D([], [], color=first_line.get_color(), linewidth=first_line.get_linewidth(),
                                        label=curve.nation.name)]
