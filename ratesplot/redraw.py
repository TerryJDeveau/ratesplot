"""What a drawing draws, and in what order (54.39): the chart of the tab in front first, the others after it, and none that would come out the same.

Terry, 2026-12-23, six nations' population densities compared, Start changed
from 1600 to 1950: "(1) ... all the relevant data should have already been in
memory, and (2) drawing things like regression line and repainting chart tabs
shouldn't be done for tabs not even shown, making the one that is shown wait
for them to finish. Preloading other tabs chart data is fine in the
background, after the current tab is presented in final form." Every chart was
drawn in the tabs' order, the Compare tab's last: 133 s of drawing for the
six nations' before 3 for the one looked at. Then, the measure compared
changed and nothing of the nations': over three minutes again.

The window (``gui``) and the web page (``web``) both draw by this module:

- ``plan`` says which charts of the new choices are to be drawn. A chart shown
  is kept as it stands where all it is drawn from (``basis``) is the same: the
  measure compared, its base and its own units change the comparison alone, a
  choice of one nation's own that nation's chart alone. What cannot be shown
  equal is drawn: the other nations ticked reach a chart through the exchange
  rates and the master currency, and a new day moves a blank End. A chart also
  stands no longer than the downloads it was made of are kept (an hour), or
  than a failure met as it was drawn is held (ten minutes, ``http._hold``).
  Refresh and the automatic refresh hand no chart over, so they draw every one.
- ``draw_charts``, on the worker's thread, draws them: the front chart with its
  own downloads alone, then the others' downloads side by side, then the others
  in the tabs' order, one brought to the front meanwhile taken next.
- An automatic start needs every nation's data before any chart, as it did
  (``plotting.resolve_start``); the dates once found are kept too
  (``Dates``), since a change of the comparison alone cannot move them.

The command line draws as before: its charts are all wanted at once.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import TypeVar

import pandas as pd

from . import http
from .compare import CHARTS, CompareChart, drawn_from, private_compared
from .config import COMPARE_KEY, DOWNLOAD_MAX_AGE_SECONDS, FAILURE_HELD_SECONDS, PlotConfig, nation_by_key
from .frontend import TAB_TITLES
from .plotting import Country, download_others, end_to_resolve, listed_ahead
from .wait import Figures, Wait

T = TypeVar("T")
Chart = Country | CompareChart

# Choices that draw nothing on any chart, at one value each; End's blank is over once the End is found.
_DRAW_NOTHING: dict[str, object] = {
    "hover": True, "auto_refresh": False, "auto_refresh_minutes": None, "version": None, "remember": None, "gui": True,
    "save": None, "about_file": None, "end_blank": False,
}
# The comparison's own choices: its measure, its base and its units (``basis``).
_COMPARISON_ALONE: dict[str, object] = {
    name: PlotConfig.__dataclass_fields__[name].default
    for name in ("compare", "compare_measures", "base", "base_nations", "base_total", "compare_relative", "compare_per_capita", "compare_constant", "compare_own_revenue")
}
# The nations' boxes: which others are drawn reaches a chart through its currencies alone (``basis``).
_NATIONS_TICKED: dict[str, object] = {
    name: field.default for name, field in PlotConfig.__dataclass_fields__.items() if name.startswith("show_")
}
# Whether the commodities count as currencies (56.1): it too reaches a chart through its currencies alone, and the comparison
# where that is of the exchange rates.
_AS_CURRENCIES: dict[str, object] = {name: PlotConfig.__dataclass_fields__[name].default for name in ("commodities_as_currencies", "companies_as_currencies")}


# What a company's chart draws (14.1): no other chart's concern.
_COMPANY_CURVES: dict[str, object] = {name: PlotConfig.__dataclass_fields__[name].default for name in ("company_value", "company_price", "company_earnings", "company_revenue")}


# The prices each level of government pays (58.2): the United States' chart's concern alone.
_LEVELS_PRICES: dict[str, object] = {"own_prices": PlotConfig.__dataclass_fields__["own_prices"].default}


def basis(config: PlotConfig, key: str) -> tuple:
    """All that chart ``key`` of ``config``, its dates found, is drawn from: two drawings with an equal one draw the same chart from the same data.

    A nation's: its own choices over the shared ones (``PlotConfig.for_nation``),
    without those of the comparison alone, of the other nations and of what
    draws nothing, whatever of these reaches it put in their place: the
    currency its amounts are converted to (``master_for``), its share prices'
    (``shares_currency``) and those its exchange rates are of
    (``fx_reference``), each of which goes by the nations ticked, and the
    master's by the comparison too.
    """
    if key == COMPARE_KEY:
        private = tuple(index.key for index in private_compared(config))
        return *drawn_from(replace(config, settings=config.drawn_settings, private_indexes=private, **_DRAW_NOTHING, **_COMPANY_CURVES, **_LEVELS_PRICES, **({} if config.compares_rates else _AS_CURRENCIES))), private
    own = config.for_nation(key)
    currencies = own.master_for(key), own.shares_currency(key), own.fx_reference(key) if own.fx else None
    return replace(own, nation_settings=(), master_currency=None, settings=own.drawn_settings, private_indexes=(), **_DRAW_NOTHING, **_COMPARISON_ALONE, **_NATIONS_TICKED,
                   **_AS_CURRENCIES, **({} if nation_by_key(key).company else _COMPANY_CURVES), **({} if key == "us" else _LEVELS_PRICES)), *currencies


@dataclass(frozen=True)
class Made:
    """What a chart shown was made from (``basis``), and until when (time.monotonic()) it stands for a drawing of the same."""

    basis: tuple
    until: float


@dataclass(frozen=True)
class Dates:
    """The End and the start found for some choices (``plotting.resolve_start``), and until when they stand."""

    asked: PlotConfig  # those choices, the comparison's own set aside
    start: pd.Timestamp
    end: pd.Timestamp
    until: float

    @classmethod
    def found(cls, config: PlotConfig, dated: PlotConfig, until: float) -> Dates:
        """Those found for ``config``: ``dated``."""
        return cls(_dates_basis(config), dated.start, dated.end, until)

    def of(self, config: PlotConfig) -> PlotConfig | None:
        """``config`` with these dates, if they are still what would be found for it; else None."""
        if time.monotonic() >= self.until or self.asked != _dates_basis(config):
            return None
        return replace(config, start=self.start, end=self.end)


def _dates_basis(config: PlotConfig) -> PlotConfig:
    """What the End and the automatic start are found from: every choice but the comparison's own (its curves count for neither) and what draws nothing."""
    return replace(config, settings=config.drawn_settings, private_indexes=(), **(_DRAW_NOTHING | {"end_blank": config.end_blank}), **_COMPARISON_ALONE)


@dataclass(frozen=True)
class Plan:
    """What a drawing has to do, as far as can be told before it asks for anything."""

    config: PlotConfig  # the choices, a blank date blank
    dated: PlotConfig | None  # with the End and the start, where they need no finding
    charts: tuple[Chart, ...]  # every chart shown, in the tabs' order
    to_draw: tuple[str, ...]  # those to be drawn, by key
    made: Mapping[str, Made] = field(default_factory=dict)  # the charts handed over, to be judged again once the dates are found

    @property
    def keys(self) -> tuple[str, ...]:
        """Every chart shown, by key."""
        return tuple(chart.key for chart in self.charts)

    def wait(self, figures: Figures, front: str | None, began: float | None = None, ahead: Callable[[], float] | None = None) -> Wait:
        """The wait line for this work (``wait.Wait``), the tab ``front`` in front: the charts to be drawn alone, counted to that tab's."""
        config = self.config
        return Wait.of_config(
            figures, config, self.to_draw, listed=listed_ahead(config) if "us" in self.to_draw else {}, ahead=ahead, began=began,
            front=self.front(front), pass_first=self.dated is None and config.start is None,
            finds_end=self.dated is None and end_to_resolve(config),
        )

    def front(self, tab: str | None) -> str | None:
        """The chart to be drawn first where ``tab`` is in front: its own, or the first shown while that tab has none."""
        return tab if tab in self.keys else next(iter(self.keys), None)


def _dates_need_finding(config: PlotConfig) -> bool:
    return config.start is None or config.end_blank


def _changed(charts: Sequence[Chart], dated: PlotConfig, made: Mapping[str, Made]) -> tuple[str, ...]:
    """The charts of ``dated`` not among those ``made``, or made from something else, or too long ago."""
    now = time.monotonic()
    return tuple(
        chart.key for chart in charts
        if chart.key not in made or now >= made[chart.key].until or made[chart.key].basis != basis(dated, chart.key)
    )


def plan(config: PlotConfig, made: Mapping[str, Made], dates: Dates | None) -> Plan:
    """What drawing ``config`` has to do where the charts ``made`` are shown and ``dates`` were found last; every chart where nothing is handed over.

    Pure and quick (it asks for nothing), so the front end's own thread calls
    it: the wait line counts the charts to be drawn alone.
    """
    charts = tuple(chart for chart in CHARTS if getattr(config, chart.show_field))
    if not _dates_need_finding(config):
        dated: PlotConfig | None = config
    else:
        dated = dates.of(config) if dates is not None else None
    to_draw = tuple(chart.key for chart in charts) if dated is None else _changed(charts, dated, made)
    return Plan(config, dated, charts, to_draw, dict(made))


def draw_charts(
    work: Plan,
    wait: Wait,
    downloads: http._Drawing,
    front: Callable[[], str | None],
    *,
    resolve: Callable[..., PlotConfig],
    draw: Callable[[Chart, PlotConfig], T],
    drawn: Callable[[str, T, Made], None],
    not_drawn: Callable[[str, Exception], None],
    front_shown: Callable[[PlotConfig, Dates, tuple[str, ...]], None],
) -> tuple[PlotConfig, Dates]:
    """Draw ``work``'s charts on the calling thread, in a drawing (``downloads``), the tab in front's first; return the choices with their dates, and those dates to be kept.

    ``front``: the tab in front as it is when asked, by key, read before each
    chart; ``resolve``: ``plotting.resolve_start``, whose failure is the whole
    drawing's and is raised; ``draw``: one chart, whatever the front end makes
    of its figure included, so the wait line learns its whole time;
    ``drawn`` and ``not_drawn`` take each chart's result, ``front_shown`` the
    choices with their dates, those dates and the charts still to be drawn,
    once, when the tab in front has its own and there are any. It stops, before
    its next request, chart or slow step, once the front end has left the
    drawing behind (``http.DrawingStopped``).
    """
    wait.began_work(downloads)
    dated = work.dated
    every_download_made = False  # by the automatic start's trial pass
    if dated is None:
        automatic = work.config.start is None
        dated = resolve(work.config, front=work.front(front()))
        every_download_made = automatic
        if automatic:
            wait.start_ended()
    remaining = {chart.key: chart for chart in work.charts if chart.key in _changed(work.charts, dated, work.made)}
    wait.only(remaining)  # some charts may be known as kept only now, their dates found
    kept = [TAB_TITLES[key] for key in work.keys if key not in remaining]
    if kept and remaining:
        print(f"Kept as drawn before, nothing of theirs having changed: {', '.join(kept)}\n", end="")
    told = False
    while remaining:
        key = work.front(front())
        http.stop_if_left_behind()
        if key not in remaining:
            if not told:
                told = True
                print(f"The tab in front, {TAB_TITLES[key]}, is ready; behind it: {', '.join(TAB_TITLES[each] for each in remaining)}\n", end="")
                wait.front_shown()
                front_shown(dated, Dates.found(work.config, dated, _stands_until(None, downloads)), tuple(remaining))
            if not every_download_made:
                every_download_made = True
                nations = [each for each in remaining if each != COMPARE_KEY]
                if len(nations) >= 2:
                    wait.pass_begun()
                    download_others(dated, nations)
                    wait.start_ended()
                    continue  # a tab may have come to the front meanwhile
            key = next(iter(remaining))
        chart = remaining.pop(key)
        wait.chart_begun(key)
        try:
            result = draw(chart, dated)
        except Exception as failure:  # that chart alone: the front end says why, in its log and on its tab
            wait.chart_ended(False)
            not_drawn(key, failure)
            continue
        wait.chart_ended(True)
        drawn(key, result, Made(basis(dated, key), _stands_until(key, downloads)))
    return dated, Dates.found(work.config, dated, _stands_until(None, downloads))


def _stands_until(key: str | None, downloads: http._Drawing) -> float:
    """Until when what this drawing has just made stands (time.monotonic()): as long as a download is kept, or a failure held where one touched chart ``key`` (any chart, None)."""
    not_answering = {*downloads.unavailable, *downloads.held}
    asked = set(downloads.asked.get(key, ())) if key is not None else set(downloads.failed)
    failed = any(each in downloads.failed for each in asked) or bool(not_answering & {http.host_of(each) for each in asked})
    # A host no kept request names, the quotes of the moment's: any chart may be without them.
    failed = failed or bool(not_answering - {http.host_of(each) for keys in downloads.asked.values() for each in tuple(keys)})
    return time.monotonic() + (FAILURE_HELD_SECONDS if failed else DOWNLOAD_MAX_AGE_SECONDS)
