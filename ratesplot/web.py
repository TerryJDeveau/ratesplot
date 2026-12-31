"""The web page: the charts in a browser, for anyone with the link (Streamlit).

Run it with ``streamlit run streamlit_app.py`` from the project root; on
Streamlit Community Cloud the same file is the entry point.

What it is
    A third front end beside the command line and the window, over the same
    option table and the same drawing. Every chart is
    ``plotting.build_figure`` rendered to PNG (``frontend.png_bytes``): on the
    same machine, byte for byte what the window shows and saves. The controls
    are generated from ``options.OPTIONS`` as the window's are (options with
    ``in_gui=False`` are left out), in the window's blocks and order
    (``frontend.control_blocks``), and follow the
    window's rules: at least one country stays ticked; one measure at a time,
    and changing it clears Top and Bottom; GDP greyed out under -r, and what
    has no curve to act on (``frontend.idle_controls``: % of GDP, By level,
    Per capita, the regression segments, Top and Bottom), ticks and texts
    kept, greyed texts ignored and left out of the address; each
    nation's own choices (``frontend.NATION_OPTIONS``: its yield terms,
    spreads and mortgage terms, only those its chart can draw, and its axis
    limits) in a sidebar section of its own, each limit with its unit and an
    "All" tick that copies it to every nation (batch 18); a value
    that belongs to a flag (the regression tolerance) greyed while the flag
    is off, and ignored then; a blank text field showing the value in effect
    in grey, as its placeholder (``frontend.field_hints``: the start found,
    the end, the tolerance's default, each chart's axis limits as drawn). A
    new option in the table appears here with no change to this module.

The chart's address
    The page's address carries the chart's command line: ``?chart=-c+-r+--reg``
    holds the same tokens ``python ratesplot.py -c -r --reg`` takes
    (``options.command_line_tokens``). Opening such a link draws that chart;
    after each drawing the address is updated, so a chart can be bookmarked
    or sent to someone. An address the program cannot read is reported, and
    the settings remembered, or the defaults, are drawn instead. Under the
    command line the chart's link is shown with a copy button, labelled
    "Web page:" as in the window, which shows it on the page's own address
    (batch 31.3, ``options.chart_link``); beside it Go opens it in a new
    tab, a copy of the charts that goes on by itself (batch 34.1).

Remembered settings
    As the window remembers its settings, the page keeps the last chart's
    command line, as the address holds it, in a cookie in the visitor's
    browser (batch 24.6, ``_remember_settings``), behind two boxes, "Remember
    my: settings, other choices" (batch 55.3, one box before), each governing its
    own words of the line. They start as they were left, ticked at first, but
    unticked where the address names a series (batch 38, ``_boxes_at_start``),
    with one line saying what is
    kept. A visit opens on the address's chart if it has one, else on the
    settings remembered, else on the defaults; so a shared link draws what
    it says. The page's own script writes the cookie, and reads it back at
    the start of a visit, before anything is
    drawn (``_read_remembered``): Streamlit Community Cloud gives the app no
    cookies. The script writes the cookie as the visit ends, by the boxes as
    they stand then, the last tab closed with one ticked winning; and when the
    page is hidden, since a phone's tab closed from the switcher gives no
    other sign, putting back what was there if the box is unticked by the
    time the tab is left (batch 34.2, ``_MEMORY_JS``). A chart with no curve
    on it is not kept: the line before it stays (``kept_line``). Reset gives
    the defaults, whose line removes the cookie then. The sidebar's width, which
    Streamlit keeps in the browser once it is dragged, is kept only while
    the box is ticked, as the window's column's is (batch 31.1,
    ``_keep_sidebar``), and so is which blocks with a Select button are open
    (56.8, ``_OPEN_BLOCKS_JS``).

Visitors
    Streamlit runs each visitor's page in its own thread, all in one process.
    - Downloads are shared by every visitor and kept for
      ``DOWNLOAD_MAX_AGE_SECONDS`` (``http.enable_download_cache``); the
      intraday quotes are fetched for every drawing, as in the window.
    - The last good copy of each download is kept on the server's disk and
      drawn when its source fails, with a notice above the charts (batch 20,
      ``http.enable_last_good_copies``). The disk lasts only while the app
      runs: a Reboot or a sleep starts it empty.
    - Charts are drawn one at a time, in the order asked (``_DRAWING_LOCK``,
      ``_take_turn``). Matplotlib does not promise that drawing in several
      threads at once is safe, and a free server has two processors; a visitor
      who asks during another's drawing waits for it, and the wait line
      counts it in: for the chart of the tab in front there, after which the
      charts behind it give way (``_step_aside``, 54.39).

The tab in front first (54.39)
    Its chart is drawn first and shown, the page laid out from the drawing as
    it stands (``_Job.so_far``), its other tabs saying theirs are being drawn;
    a fragment (``_others_tick``) says how far they are and runs the page
    again once they are done, so everything on the page works meanwhile. A
    chart nothing of whose own has changed is kept from the drawing before,
    with its log. What is drawn, and in what order: ``redraw``.

The tabs in rows (56.4)
    As many as their names need, by the window's rule (``tab_rows.tab_rows``):
    the browser fills them (the style, ``_INFO_ICON_STYLE``), and the page's
    script begins a row for the commodities' where the rule has one
    (``_TAB_ROWS_JS``). On a screen under ``PHONE_WIDTH_PX`` they stay on
    Streamlit's one row, which scrolls.

The wait (batch 35.2)
    A drawing runs on a worker thread of its own (``_start_job``), the page's
    script thread rewriting one line above the charts each second with a
    spinning icon of its own: "Please wait about 12 s more (5 s so far)"
    (``_await_drawing``; the sum and the words in ``wait``). Before it, the
    script thread drew, so nothing on the page could change until the drawing
    ended, and a spinner's text cannot be changed once shown. Each rewrite is a
    point where Streamlit can stop a run, so a click now takes effect at once:
    a new run with the same chart goes back to waiting for the same drawing, and
    one with another chart stops it before its next request or chart (``main``), as a visitor
    gone does (``_visit_ended``), so the next drawing starts sooner.
    - What a drawing prints (progress, warnings, the start found) goes to
      that visitor's log only (``console``).
    - "Today", the default end, is the markets' date (Toronto) on a server,
      whatever the server's own time zone (``_use_market_time_zone``).

Zoom and dates
    As in the window, the mouse and the buttons write the fields a visitor
    would type in, so the fields stay the single source of truth (the
    address, the command line and the downloads all follow). Drag a box on
    a chart to zoom to it: its width sets Start and End, its height the
    yield Min and Max and the right axis's Top and Bottom (the window's
    rules, ``frontend.zoom_updates``). The chart is a small in-page component
    (``_chart_component``) because ``st.image`` reports no mouse events.
    Ctrl and the wheel over a chart zoom the dates about the pointer, as in
    the window (batch 24.7, ``_wheel_turned``, ``frontend.scale_dates_updates``;
    Ctrl since batch 52.4): the notches are collected and applied once the
    wheel has been still for 350 ms, one drawing for each turn. The plain
    wheel scrolls the page, over a chart too. Off a chart's axes Ctrl and the
    wheel are the browser's own zoom, with which the chart grows and shrinks
    as all the rest does, and a right drag opens the chart in a window of its
    own and moves it (batch 59.2, ``web_window``). A pan or a turn made while
    a chart is being drawn adds to the one before (``_awaited``).
    "◀ Earlier" and "Later ▶" move the dates by half the window, "Zoom out"
    doubles their span (``frontend.move_dates_updates``: between 1600 and
    today, keeping the span). "Back" undoes one zoom, move, Unzoom or Reset;
    "Unzoom" returns to the charts before the first zoom or move since the
    last Reset (batch 28.2), as one more step that Back undoes; each is
    greyed while it would do nothing (as in the window). A right- or
    middle-drag on a chart pans it, as in the window (35.4, ``_panned``,
    ``frontend.pan_updates``), with the mouse only: a finger drag scrolls the
    page. The axis limits are each nation's own, so zooming one chart's axes
    leaves the other's; the dates are shared, as on the command line.

Dates
    Beside each date field a 📅 button opens Streamlit's calendar (between
    1600 and 2100) and a "Blank (default)" button, as the window's does:
    picking a day writes ``YYYY-MM-DD`` in the field, and typing ``YYYY`` or
    ``YYYY-MM`` still works (``_date_control``).

Size
    Width and height boxes and a "Preserve aspect ratio" lock, as in the
    window: with the lock on, changing one box sets the other, so a chart
    whose shape suits can be drawn larger or smaller by typing one number
    (``_size_control``). The ``WxH`` text behind them stays the source of truth.

Downloads
    Under each chart a menu of formats and an "Export chart" button, named as
    the window's ("Download" until batch 31.4; batch 11.1, ``export``): the
    chart as a PNG (the bytes shown), JPG, PDF or SVG, or the data it shows
    as XLSX, CSV or TSV, or a workbook of every chart. The file is made on
    the click (``_export_bytes``).

Announcements the server is refused
    The Bank of Canada's site may answer this page's server 403 Forbidden for
    its press releases, from which a change of policy rate is read before the
    Bank's own series has it (batch 32). Its feed lets any page's script read
    it, so the visitor's browser then does (``_ask_for_feeds``), once for each
    drawing that needed it, and the charts are drawn again only if it names a
    change they lack. What a browser sends is checked
    (``announced.browser_feed``) and used for that visitor's drawings alone,
    for as long as a download is kept. Announcements no one could read are
    said above the charts, not only in the log (2026-12-09).

The hover read-out
    As in the window (batch 11.2, ``hover``): the pointer resting on a line
    shows its name, date, value and change (batch 44) by the pointer, worked out in the
    visitor's browser from data sent with the chart (``_chart_bytes``), so
    following a line asks nothing of the server. Its box ("Hover read-out")
    changes no chart: unticking it sends the charts without the data, and
    draws nothing again.
"""

from __future__ import annotations

import contextlib
import datetime
import functools
import json
import math
import os
import re
import struct
import threading
import time
import urllib.parse
import zlib
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field, replace

import matplotlib

matplotlib.use("Agg")  # before pyplot is imported (by plotting): a server has no display

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from streamlit import runtime  # noqa: E402
from streamlit.delta_generator import DeltaGenerator  # noqa: E402
from streamlit.runtime.scriptrunner import get_script_run_ctx  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

from . import hover, http, private_data, redraw, saved_files, web_window  # noqa: E402
from .announced import BROWSER_FEED_MOST_CHARACTERS, OPEN_TO_BROWSERS, browser_feed  # noqa: E402
from .cli import sort_tokens  # noqa: E402
from .config import (  # noqa: E402
    AUTO_REGRESSION_TOLERANCE,
    PRICED_KEYS,
    COMPARE_KEY,
    DEFAULT_AUTO_REFRESH_MINUTES,

    DOWNLOAD_MAX_AGE_SECONDS,
    EARLIEST_DATE,
    FRED_NOTICE,
    FRED_TERMS_URL,
    MARKET_TIMEZONE,
    NATIONS,
    PAGE_MAX_CANVAS_PX,
    PHONE_CANVAS_PX,
    PHONE_FONT_SCALE,
    PHONE_WIDTH_PX,
    Nation,
    PlotConfig,
    COMMODITY_WORDS,
)
from .console import this_thread_output_to  # noqa: E402
from .export import EXPORT_CHOICES, MIME_TYPES  # noqa: E402
from .frontend import (  # noqa: E402
    blank_date_words,
    BACK_HELP,
    COMMAND_LINE_HELP,
    COMMAND_LINE_LABEL,
    COMMAND_LINE_TOPIC,
    EXPORT_HELP,
    EXPORT_LABEL,
    APART,
    HELP_ON_ITS_FLAG,
    CHART_BLOCKS,
    CLEAR_LABEL,
    NONE_LEFT,
    NOTHING_TICKED,
    TICKS_BACK,
    ON_A_ROW_OF_ITS_OWN,
    LIMIT_COLUMNS,
    LIMITS,
    LIMITS_HEADING,
    LIMITS_HELP,
    LIMITS_TOPIC,
    MASTER,
    MIN_CHARTS_PX,
    NATION_OPTIONS,
    ON_ITS_LINE,
    REFRESH_HELP,
    REMEMBER_HELPS,
    REMEMBER_LABELS,
    REMEMBER_TITLE,
    RESET_HELP,
    CLOSE_LABEL,
    SELECT_BLOCKS,
    SELECT_LABEL,
    SELECT_TIP,
    SELECTED_GROUND,
    SHARED_ROW_SHARE,
    UNZOOM_HELP,
    HELP_KEY,
    TAB_TITLES,
    WHEEL_DELAY_MS,
    Boxes,
    WHEEL_ZOOM_FACTOR,
    WHEEL_ZOOM_WORDS,
    WEB_PAGE_HELP,
    WEB_PAGE_LABEL,
    WEB_PAGE_TOPIC,
    ChartGeometry,
    Choices,
    all_tick,
    all_tick_reason,
    awaited,
    block_cleared,
    block_shown,
    bound_keys,
    boxes_ticked,
    bounds_in_other_units,
    choices_from_config,
    clear_tip,
    choice_is_list,
    choice_refusal,
    choice_rows,
    choice_values,
    choices_text,
    control_blocks,
    current_tab,
    dates_alone,
    drawn_payloads,
    field_hints,
    field_problems,
    greyed_line,
    greyed_reasons,
    help_address,
    help_text,
    idle_choices,
    idle_nation_keys,
    level_letters,
    level_text,
    limit_copies,
    limit_unit,
    limits_at,
    date_buttons,
    move_dates_updates,
    pan_updates,
    pinned_since,
    master_label,
    master_text,
    master_ticked,
    nation_boxes,
    nations_units,
    option_help_lines,
    topic_help_lines,
    more_section,
    option_of,
    panel_lists,
    png_bytes,
    problem_text,
    reset_changes_nothing,
    boxes_at_start,
    reset_choices,
    same_measures,
    saved_export_name,
    saved_log_name,
    scale_dates_updates,
    settled_all_ticks,
    size_boxes_at_fault,
    starting_choices,
    ticks_held,
    ticks_in_force,
    trim_history,
    unzoom_target,
    with_leading_zero,
    zoom_updates,
    none_drawn,
    own_axis,
)
from .options import (  # noqa: E402
    ADDRESS_KEY,
    chart_link,
    AMOUNT_BOXES,
    COMPARE_UNITS,
    EXTRA_BOXES,
    NO_VERSION_TOKEN,
    OPTIONS,
    Kind,
    Option,
    by_name,
    command_line_tokens,
    curves_under_former_rule,
    under_former_defaults,
    config_from_choices,
    excluded_bases,
    excluded_curves,
    excluded_measures,
    field_default,
    help_epilog,
    margin_options,
    nation_choice,
    options_in,
    parse_date_spec,
    series_named,
    base_items_idle_reasons,
    size_text,
    with_settings,
)
from . import web_settings  # noqa: E402
# Every chart, the comparison chart's too (batch 26), drawn by one call; named as the harnesses replace it.
from .compare import CHARTS, CompareChart  # noqa: E402
from .compare import build_chart as build_figure  # noqa: E402
from .plotting import Country, resolve_start  # noqa: E402
from .rates import announcements_called, announces_a_change, announcing_bank  # noqa: E402
from .refresh import Ticker  # noqa: E402
from .settings import SETTINGS_HELP, SETTINGS_OPTION, SETTINGS_TOPIC, Changed, button_label, settings_in, with_setting  # noqa: E402
from .version import version_text  # noqa: E402
from .wait import OTHERS_COLOUR, RECORD_ADDRESS_KEY, WAIT_COLOUR, Figures, Wait  # noqa: E402

# The page's title and its tab's, and the window's (gui.WINDOW_TITLE): Terry, 2026-12-08 (batch 52.1, decision 204):
# "change it to “RatesPlot: Interest rates and related time series, by nation”? This can also be the name of the browser tab".
PAGE_TITLE = "RatesPlot: Interest rates and related time series, by nation"
# Under the title: what the charts draw, for every nation, so it holds as nations are added (it named four until 9.27).
PAGE_SUMMARY = (
    "Government bond yields, policy rates and mortgage rates beside public debt, GDP, interest paid, the balance of "
    "payments and prices, for each nation ticked, from its statistical agency, its central bank and its treasury "
    "(the ⓘ beside each control names them). Choose the charts in the panel on the left (the » button on a phone); "
    "each change redraws them."
)
_SCRIPT_NAME = "ratesplot.py"
# FRED's notice (batch 54.20, decision 232; its terms of use ask an application for others to show it), at the page's
# foot: the page draws FRED's series from the daily bake, which the daily job reads through FRED's API.
FRED_PAGE_NOTE = (
    "FRED's series are drawn from RatesPlot's copy of them, brought up to date each day. "
    f"{FRED_NOTICE} [FRED® API Terms of Use]({FRED_TERMS_URL})."
)
# Go's tip (batch 34.1): the window's Go opens the page in the browser
# (``gui._GO_TIP``); the page's opens a second tab of itself.
_GO_HELP = "Open this chart in a new tab, a copy that goes on by itself; this tab is left as it is."
# The settings remembered between visits (batch 24.6): the chart's command
# line, as the address holds it, in a cookie of this name, kept a year. The
# page's own script writes it (``_MEMORY_JS``) and reads it back
# (``_READER_JS``): Streamlit sets no cookie, and on Community Cloud the app
# is given none (its proxy filters them from the visit's first request, so
# ``st.context.cookies`` was empty there; 6.10, 2026-10-27). The longest
# command line measured, four nations with every value set, was 963
# characters encoded (2026-10-27), a quarter of a cookie's 4 KB.
REMEMBER_COOKIE = "ratesplot_settings"
# Beside it, which tab wrote it last (batch 34.2): a mark the page's script
# makes up for each visit, so a tab unticked as it is left puts back the
# settings from before its own write only (``_MEMORY_JS``).
REMEMBER_BY_COOKIE = "ratesplot_settings_by"
# In front of a line kept since the factory settings (batch 54.19), whose defaults are today's (``remembered_line``);
# a line kept from batch 38 until then has the former mark, its series rule today's and its defaults the former.
_KEPT_LINE_MARK = "r5419 "
_FORMER_KEPT_LINE_MARK = "r38 "
# The line's words that are not of the other choices (batch 55.3): what is changed inside Settings, one option as in the
# address, and each "Remember my" box while it is unticked, which no address says. ``_MEMORY_JS`` tells them apart by these.
_SETTINGS_WORD = f"--{SETTINGS_OPTION}:"
_BOX_WORDS = Boxes("settings-box:off", "choices-box:off")
_REMEMBER_DAYS = 365
# The one line under the boxes, saying what is kept (Terry, decision 60).
_REMEMBER_LINE = (
    "Kept in this browser as you leave the page, each if it is ticked then, as in the address, in a cookie for a year, with a "
    "second marking the tab that wrote it; and, with the other choices, the sidebar's width once it is dragged and which Select blocks are open."
)
# What a blank field means, shown in it until a drawing gives the value in
# effect (``frontend.field_hints``: Terry, 2026-10-08, a blank field shows its
# default or automatic value in grey). The other blank fields mean
# "automatic" (the axis limits) or are filled with their default.
_PLACEHOLDERS = {
    "regression-tolerance": AUTO_REGRESSION_TOLERANCE,
    "auto-refresh-minutes": f"{DEFAULT_AUTO_REFRESH_MINUTES}",  # batch 11.3
    # The margins at their defaults: the prime margin's 0 (batch 9.4).
    **{margin.name: f"{field_default(margin.fields[0]):g}" for margin in margin_options().values()},
}
_DEFAULT_PLACEHOLDER = "automatic"


def _placeholder(name: str) -> str:
    """What a blank field of option `name` means, shown in it in grey: the dates' read when shown (the Start's moves, batch 54.19)."""
    return {**blank_date_words(_settings_text()), **_PLACEHOLDERS}.get(name, _DEFAULT_PLACEHOLDER)


def _settings_text() -> str:
    """This visit's settings changed (batch 55), as their option writes them; "" for none."""
    return str(st.session_state.get(_VALUE + SETTINGS_OPTION, ""))
# A margin's field beside its term's box in a nation's panel (batch 9.4, the
# prime rate's): narrow, a number of points, so it stays on the box's row in
# the sidebar.
_MARGIN_FIELD_PX = 110
# A nation's axis limit field, with its unit and its "All" box on its right
# (batch 18): narrow enough for the three to share a row in half the sidebar.
_LIMIT_FIELD_PX = 80
_DRAWING_LOCK = threading.Lock()
# What the drawings so far have taught the wait line (batch 35.1, ``wait``): in
# the server's memory, for every visitor; a Reboot or a sleep starts it again.
_FIGURES = Figures()
# How often a waiting drawing looks for its turn, and the script thread for the
# drawing's end; the line is rewritten when its words change (each second).
_TURN_POLL_SECONDS = 0.1
_LINE_POLL_SECONDS = 0.25
_STEP_ASIDE_SECONDS = 0.05  # how long the lock is let go between two charts behind the tab in front (54.39)
_LAY_OUT_SECONDS = 15.0  # how long the charts behind wait at most for the page to show the one in front
_OTHERS_TICK_SECONDS = 1.0  # how often the page looks how far those charts are (``_others_tick``)
# The drawings asked for and not yet ended, the one drawing first (``_take_turn``).
_DRAWINGS: list[_Job] = []
_DRAWINGS_LOCK = threading.Lock()
# How many zoom and pan steps "Back" can undo (as in the window); the view
# before the first one is always kept, for Unzoom.
_HISTORY_LIMIT = 50
# The window's words and bars (Terry, 2026-10-08); the pan as in the window since 35.4.
_ZOOM_HINT = (
    "Drag pointer: zoom to box (its width sets the dates, its height the axes' limits) | "
    "right/middle click-drag: pan | Ctrl+wheel: zoom dates | off the axes: Ctrl+wheel is the browser's own zoom, "
    "right-drag (on Windows) opens the chart in a window of its own and moves it | buttons: move the dates | Back: undo a zoom"
)
# How far a pan may say the pointer moved, in pictures: a drag is held to the
# screen, so a check on what reaches the server (a phone-sized picture on a wide screen stays within this).
_PAN_MAX_FRACTION = 20.0
# The notches a wheel's turn may send, either way: the page's script counts
# what the browser reports, so a check on what reaches the server. More
# would ask for a span past all the data, which the zoom cuts anyway.
_WHEEL_MAX_NOTCHES = 60

# Session-state keys: one per control, and the page's own records.
_FLAG = "flag:"      # + option name: a check box
_VALUE = "value:"    # + option name, or a nation's choice key ("us:max"): a text field
_LEVEL = "level:"    # + nation key + ":" + letter: one of a nation's "By level" boxes (batch 10.5)
_CHOICE = "choice:"  # + choice key + ":" + value: one tick box of a list option (Option.choices)
_CHOICE_OTHERS = "choice_others:"  # + choice key: the values given that no offered box has
_ALL = "all:"        # + a nation's limit key ("us:max"): its "All" box, one tick for every nation's (batch 18.2)
_MASTER = "master:"  # + a nation's key + ":": its master currency box, ticked where the one text names its currency (batch 30.2)
_READY = "ready"     # the controls have been set from the address, the settings remembered or the defaults
_ADDRESS_PROBLEMS = "address_problems"
_REMEMBERED_PROBLEMS = "remembered_problems"  # the settings remembered could not be read (batch 24.6)
_STARTED_FROM = "started_from"  # "address", "remembered" or "defaults": what the visit opened on
_REMEMBER = Boxes("remember:settings", "remember:choices")  # the two "Remember my" boxes (batches 24.6 and 55.3)
_BOXES_AT_START = "boxes_at_start"  # as the visit began, so that only a box changed since is kept (``frontend.boxes_to_keep``)
_NO_VERSION = "no_version"  # this visit started with --no-ver, which no control shows (batch 37.2)
_READER = "reader"       # the component that reads the cookie back (batch 24.6)
_HEARD = "heard"         # the cookie's value as its script sent it; absent until it has answered
_WIDTH = "width"         # the component that says whether the screen is narrow (batch 28.4)
_NARROW = "narrow"       # True below PHONE_WIDTH_PX; absent until the page's script has said
_HELD = "held_ticks"  # the ticks a Clear all that left nothing to draw took off (56.8), the charts' own until something is ticked (``_snapshot``)
_AS_LEFT = "as_left"  # whether this visit's Select blocks come back open as they were left (56.8, ``_opens_as_left``)
_NOTICE = "notice"   # a message from a control's callback, shown once
_DRAWING = "drawing"  # the last Drawing
_SINCE_DRAWN = "since_drawn"  # what has been written into the fields since the drawing in sight (``_SinceDrawn``)
_JOB = "job"          # the drawing under way, a _Job, until its Drawing is taken (batch 35.2)
_FORCE = "force_redraw"
_HINTS = "hints"    # the grey values the fields were laid out with (frontend.field_hints), by key
_HISTORY = "history"  # the choices before each zoom, pan or Reset, for Back and Unzoom
_CHART = "chart:"     # + country key + drawing number: a chart (its dragged box)
_CALENDAR = "calendar:"  # + option name: a date field's calendar
_SIZE = "size:"          # + "width", "height", "lock", "ratio": the Size boxes, their lock and kept shape
_CHANGED = "changed"     # the text fields changed by hand, oldest first (frontend.field_problems)
_WRONG = "wrong"         # the fields in the wrong now, by key: their labels are red
_TAB = "tab"             # the charts' tabs: the title of the one shown
_TAB_LIST = f'.st-key-{_TAB} [role="tablist"]'  # where the browser finds them: Streamlit's class for that key
_TICKED = "ticked"       # a nation ticked by hand, whose tab is shown once its chart is drawn (batch 17.4)
_EXPORT = "export"       # the format last chosen under any chart, by its caption (batch 11.1)
_EXPORT_MENU = "export:"  # + country key: the format menu under that nation's chart
_EXPORT_NOW = "export_now"  # the format each of those menus holds, by country key: one dict, read by the clicks (``_export_bytes``)
_IDLE = "idle"           # the options greyed out, judged once as the controls are laid out (frontend.idle_choices)
_REASONS = "reasons"     # why each greyed control is greyed, by key, judged with _IDLE (frontend.greyed_reasons, batch 29.1)
_FEEDS = "feeds"         # the announcements this visitor's browser read, by address: a _HeardFeed each
_AUTO_TICKER = "auto_ticker"  # the automatic refresh's Ticker for this visitor (batch 11.3)
_AUTO_LAID_OUT = "auto_laid_out"  # True while its fragment runs as part of the whole page's run
_SETTINGS_OPEN = "settings_open"  # the program's own rules shown in place of the charts (batch 55, ``web_settings``)
_SETTINGS_WRONG = "settings_wrong"  # what was typed there and refused: why, by the setting's name
# The calendar's first day: the earliest date a chart shows (config.EARLIEST_DATE, batch 28.3).
_CALENDAR_FIRST = EARLIEST_DATE.date()
# Its last day: as far as the window's calendar reaches (its years to 2100).
# Today until 2026-10-28, when Terry found it would not pick the End he
# could type: a chart whose End is later than today shows a change of policy
# rate already announced for a day in it (batch 32, decision 83).
_CALENDAR_LAST = datetime.date(2100, 12, 31)
# A date field with its calendar button: room for a whole YYYY-MM-DD.
_DATE_ROW_PX = 230
# A field under its flag's box, in the flag's cell of a block's flow (batch
# 47.1: the regression tolerance, the refresh interval): room for its label,
# "tolerance, % of axis", and a number.
_FLAG_FIELD_PX = 170
# A list under its flag (batch 47.1): its container's key starts with this,
# which Streamlit gives the container as a class ("st-key-…"), and the page's
# style indents it (_INFO_ICON_STYLE) by _INDENT_REM, the window's 22 px at
# the page's 16 px to the rem: its boxes start under the flag's text.
_INDENT_KEY = "ratesplot-indent-"
_INDENT_REM = 1.4
# A heading with a control on its line: a nation's and its master currency box (batch 54.4), a block's and its "Select"
# (13.2). The row's container's key starts with this,
# and the page's style rules the row's foot as a heading's grey divider is (Streamlit's, measured in Chrome: 2 px,
# #a3a8b8, 8 px under the text), so the rule spans the sidebar whether the box sits beside the heading or wraps under it.
_RULED_HEAD_KEY = "ratesplot-ruled-head-"
# A block whose boxes stand behind a button (13.2, ``_behind_button``): its container's key, its boxes' within it, and the
# button, which opens and closes by itself: the style shows the boxes while it is open, and one of its two words.
_BEHIND_KEY = "ratesplot-behind-"
_BOXES_KEY = "ratesplot-boxes-"
# Its "Clear all" (56.8), which the style shows while it is open, to the right of "Close" in the sidebar's default width too:
# beside "Country selection", the longest title, it takes 14 of the 30 px the sidebar leaves free at its edge (a negative margin,
# which the count after it makes up for where both are on one line).
_CLEAR_KEY = "ratesplot-clear-"
# Its third word, the block's title, is for a screen reader alone, whose list of the page's buttons would hold four called "Select".
_SELECT_HTML = (f'<details class="ratesplot-select" data-block="{{key}}"><summary title="{SELECT_TIP}"><span class="closed">{SELECT_LABEL}</span><span class="open">{CLOSE_LABEL}</span>'
                '<span class="whose"> {title}</span></summary></details>')
# How much of the theme's text colour a tip's background takes, set apart
# from the sidebar's (batch 46.1, _INFO_ICON_STYLE).
TIP_SHADE_PERCENT = 8
# The transparent strip along a tip's edges, bridging the gap to its ⓘ
# (batch 46.2, _INFO_ICON_STYLE): the gap measured 9.5 to 10.5 px.
TIP_BRIDGE_PX = 11


@dataclass(frozen=True)
class Drawing:
    """One drawing of the charts, kept in the visitor's session."""

    config: PlotConfig  # as the controls described it (an automatic start is None)
    drawn: PlotConfig | None  # with the start found; None if the drawing failed
    pngs: dict[str, bytes]  # Country.key -> PNG bytes
    figures: dict[str, Figure]  # Country.key -> the figure drawn, for the downloads in other formats (batch 11.1)
    geometry: dict[str, ChartGeometry | None]  # Country.key -> where its axes are, for zooming
    tokens: tuple[str, ...]  # the chart's command line (after the script name)
    log: str
    error: str | None  # the whole drawing failed (no start found)
    # Country.key -> why its chart alone was not drawn (a source down,
    # 2026-10-21): the other charts are drawn and shown.
    failed: dict[str, str]
    # The sources drawn from their last good copies, their own having failed,
    # each with its copy's date (batch 20, ``http._Drawing.copies_used``).
    copies: tuple[str, ...]
    seconds: float
    finished: pd.Timestamp
    # Country.key -> where its lines run and what they say, for the hover
    # read-out (batch 11.2, ``hover.payload``), deflated: sent after the PNG
    # while the read-out is on (``_chart_bytes``). Made with the drawing, so
    # ticking the box again sends it without drawing anything.
    readouts: dict[str, bytes]
    # The banks' announcements (their address) the server could not read ->
    # the last day the bank's own series holds (``http.note_unread``).
    unread: dict[str, pd.Timestamp] = field(default_factory=dict)
    # Since 54.39 the tab in front has its chart first and a chart nothing of
    # whose own has changed is kept from the drawing before (``redraw``). The
    # charts still being drawn behind the one in front, by Country.key: none
    # once the drawing has ended.
    pending: tuple[str, ...] = ()
    made: dict[str, redraw.Made] = field(default_factory=dict)  # Country.key -> what its chart was made from
    dates: redraw.Dates | None = None  # the End and the start found, for the next drawing
    # Country.key -> when its chart was drawn, the log of the drawing that drew it, and the copies that drawing used.
    drawn_at: dict[str, pd.Timestamp] = field(default_factory=dict)
    logs: dict[str, str] = field(default_factory=dict)
    chart_copies: dict[str, tuple[str, ...]] = field(default_factory=dict)

    def chart_key(self, key: str) -> str:
        """The session key of ``key``'s chart (a new chart, a new key: no stale box; one kept, its own)."""
        return f"{_CHART}{key}:{self.drawn_at.get(key, self.finished).value}"


# ---------------------------------------------------------------------------
# The chart on the page: a picture that reports a box dragged over it
# ---------------------------------------------------------------------------

# Streamlit's own st.image reports no mouse events, so each chart is shown by
# this small component (Streamlit's components v2: it runs in the page
# itself, not in a frame, so the picture resizes with the page as st.image
# does). It shows the PNG bytes and, while the mouse button is held down,
# a dashed box as the window does. On release it sends the box back once,
# as fractions of the picture (0 to 1 from the left and from the top),
# whatever size the browser shows it at; _box_dragged turns that into the
# fields' texts. A click, or a drag shorter than 8 screen pixels both ways,
# sends nothing. Touch is left to scrolling the page: a finger drag on a
# chart that fills a phone's screen would otherwise trap it there. On a
# phone the buttons above the charts move the dates.
#
# The wheel over the picture (batch 24.7) zooms the dates as the window's
# does: the notches are added up (a notch is 100 of the browser's pixels,
# or 3 lines, or a page; away from the person zooms in), the zoom they make
# shown beside the pointer in the window's words, and once the wheel has
# been still for frontend.WHEEL_DELAY_MS the notches and the pointer's place
# (a fraction of the width) are sent once; _wheel_turned zooms by them. The
# page does not zoom itself while Ctrl and the wheel turn over the picture.
# Since batch 52.4 (Terry, 2026-12-08: "only perform the current function of
# zooming in-and-out on the time axis when ctrl-wheel-zoom is activated, and
# keep the more standard vertical scroll of the whole page behaviour for
# wheel-zoom without ctrl") only Ctrl and the wheel zoom, and a trackpad's
# pinch, which Chrome sends as Ctrl and the wheel; the plain wheel and a
# sideways scroll are left to the browser, which scrolls the page. (Until
# then the plain wheel zoomed, and a turn begun off the picture had to be
# told apart, so that scrolling down the page did not end in a zoom.) The
# browser's own zoom stays at Ctrl and the wheel anywhere off a chart, and
# at Ctrl + and Ctrl -. A turn not yet sent when the page runs again is dropped.
#
# Since batch 59.2 (Terry, 2026-12-28) Ctrl and the wheel, and a right or
# middle drag, are the chart's over its axes alone: where these are follows the
# PNG (``_chart_bytes``). Off them the script leaves the events as they are, and
# the page's own (``web_window``) takes them. Over them it says ``preventDefault``.
# A pan leaves the picture off its place until the page has drawn it again, many
# seconds on a busy server: the axes are then where they show, and where they
# will be again, so the frame round the picture hears the events, not the
# picture; and a second pan goes on from where the first left it.
#
# Streamlit builds the component's element afresh on every run of the page
# (measured with Streamlit 1.64: a new parent element each run, and the
# function returned below called just before), so nothing is kept between
# runs: the picture's object URL is released by that function, and the
# picture is given its size from the PNG's header, so that the browser keeps
# its place while decoding it and the page does not jump.
# Except where a message newly above the charts moves the chart down with no
# new drawing: the script then runs again in the element that holds its
# picture already, and the page showed the chart twice, one under the other
# (found 2026-12-09 in Chrome; "At least one country must stay selected."
# did it too). So the script takes away any picture there before its own.
#
# The hover read-out (batch 11.2): while it is on, the PNG's bytes are
# followed by where the chart's lines run and what they say
# (``hover.payload``), deflated (``_chart_bytes``); the script finds where
# the PNG ends (its IEND chunk) and inflates the rest with the browser's own
# DecompressionStream. ``reading``, ``nearestLine``, ``nearestSteps`` and the
# Controller follow ``hover.ChartLines.reading``, ``hover._nearest_line``,
# ``hover._nearest_steps`` and ``hover.Controller`` line for line: the read-out
# says on the page what it says in the window. Its reach is 3 of the
# screen's pixels, whatever size the picture is shown at; a touch shows nothing.
_AXES_FORMAT = "<4f"  # the axes' place, after the PNG's bytes (``_chart_bytes``)
_CHART_JS = """
const MIN_DRAG = 8;
const AXES_BYTES = __AXES_BYTES__;
const SHOW_DELAY_MS = __SHOW_DELAY_MS__;
const HIDE_DELAY_MS = __HIDE_DELAY_MS__;
const REACH_PX = __REACH_PX__;
const OFFSET_PX = __OFFSET_PX__;
const BOX_SLACK_PX = 0.5;
const WHEEL_DELAY_MS = __WHEEL_DELAY_MS__;
const WHEEL_ZOOM_FACTOR = __WHEEL_ZOOM_FACTOR__;
const WHEEL_WORDS = __WHEEL_WORDS__;

// What is shown while the wheel turns (frontend.wheel_zoom_text).
function wheelText(notches) {
  const zoom = Math.pow(WHEEL_ZOOM_FACTOR, -notches);
  return WHEEL_WORDS[0] + (zoom >= 0.01 ? zoom.toFixed(2) : "<0.01") + WHEEL_WORDS[1];
}

// Right of the pointer and below it, turned back where that would leave the picture.
function besidePointer(element, x, y, rect) {
  const width = element.offsetWidth, height = element.offsetHeight;
  element.style.left = (x + OFFSET_PX + width <= rect.width ? x + OFFSET_PX : Math.max(x - OFFSET_PX - width, 0)) + "px";
  element.style.top = (y + OFFSET_PX + height <= rect.height ? y + OFFSET_PX : Math.max(y - OFFSET_PX - height, 0)) + "px";
}

// Where the PNG ends: after its IEND chunk. Anything after it is the read-out's data.
function pngLength(bytes) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let at = 8;
  while (at + 8 <= bytes.byteLength) {
    const length = view.getUint32(at);
    const type = String.fromCharCode(bytes[at + 4], bytes[at + 5], bytes[at + 6], bytes[at + 7]);
    at += 12 + length;
    if (type === "IEND") return at;
  }
  return bytes.byteLength;
}

// hover.payload, inflated and unpacked: each run's days and y (tenths) were sent as changes; x is the day's.
async function readLines(bytes) {
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate"));
  const lines = JSON.parse(await new Response(stream).text());
  const [origin, perDay] = lines.days_to_x;
  for (const curve of lines.curves) {
    for (const run of curve.runs) {
      const count = run.d.length;
      run.day = new Array(count);
      run.x = new Float64Array(count);
      run.yy = new Float64Array(count);
      let day = 0, tenths = 0;
      for (let i = 0; i < count; i++) {
        day += run.d[i];
        tenths += run.y[i];
        run.day[i] = day;
        run.x[i] = origin + day * perDay;
        run.yy[i] = tenths / 10;
      }
      run.end = run.until === null ? null : [origin + run.until * perDay, run.until];
    }
  }
  return lines;
}

function lowerBound(xs, value) {  // the first index whose x is at least value
  let low = 0, high = xs.length;
  while (low < high) { const mid = (low + high) >> 1; if (xs[mid] < value) low = mid + 1; else high = mid; }
  return low;
}

function upperBound(xs, value) {  // the first index whose x is more than value
  let low = 0, high = xs.length;
  while (low < high) { const mid = (low + high) >> 1; if (xs[mid] <= value) low = mid + 1; else high = mid; }
  return low;
}

function inside(x, y, box) {
  const [left, top, right, bottom] = box;
  return x >= left - BOX_SLACK_PX && x <= right + BOX_SLACK_PX && y >= top - BOX_SLACK_PX && y <= bottom + BOX_SLACK_PX;
}

function nearestLine(run, px, py, reach, box) {
  const count = run.x.length;
  if (count < 2) return null;
  const low = Math.max(lowerBound(run.x, px - reach) - 1, 0);
  const high = Math.min(upperBound(run.x, px + reach), count - 1);
  let best = null;
  for (let i = low; i < high; i++) {
    const x0 = run.x[i], y0 = run.yy[i], dx = run.x[i + 1] - x0, dy = run.yy[i + 1] - y0;
    const length2 = dx * dx + dy * dy;
    const along = Math.min(Math.max(length2 > 0 ? ((px - x0) * dx + (py - y0) * dy) / length2 : 0, 0), 1);
    const cx = x0 + along * dx, cy = y0 + along * dy;
    if (!inside(cx, cy, box)) continue;
    const distance = Math.hypot(px - cx, py - cy);
    if (best === null || distance < best.distance) best = { distance, i, along };
  }
  if (best === null || !(best.distance <= reach)) return null;
  // The last observation on or before the day there (batch 44): the segment's second point only at that point.
  const index = best.i + (best.along >= 1 ? 1 : 0);
  return { distance: best.distance, x: run.x[index], y: run.yy[index], index, day: run.day[index] };
}

function nearestSteps(run, px, py, reach, box) {
  const count = run.x.length;
  const flats = run.end === null ? count - 1 : count;
  const endX = (i) => (i + 1 < count ? run.x[i + 1] : run.end[0]);
  const endDay = (i) => (i + 1 < count ? run.day[i + 1] : run.end[1]);
  const first = lowerBound(run.x, px - reach), last = upperBound(run.x, px + reach);
  const candidates = [];
  let flat = null;
  for (let i = Math.max(first - 1, 0); i < Math.min(last, flats); i++) {
    const cx = Math.min(Math.max(px, run.x[i]), endX(i)), cy = run.yy[i];
    if (!inside(cx, cy, box)) continue;
    const distance = Math.hypot(px - cx, py - cy);
    if (flat === null || distance < flat.distance) flat = { distance, i, cx, cy };
  }
  if (flat !== null) {
    const i = flat.i, span = endX(i) - run.x[i];
    const share = span > 0 ? (flat.cx - run.x[i]) / span : 0;
    const day = Math.floor(run.day[i] + share * (endDay(i) - run.day[i]));
    candidates.push({ distance: flat.distance, order: 2 * i, x: flat.cx, y: flat.cy, index: i, day });
  }
  let riser = null;
  for (let i = Math.max(first, 1); i < Math.min(last, count); i++) {
    const low = Math.min(run.yy[i - 1], run.yy[i]), high = Math.max(run.yy[i - 1], run.yy[i]);
    const cx = run.x[i], cy = Math.min(Math.max(py, low), high);
    if (!inside(cx, cy, box)) continue;
    const distance = Math.hypot(px - cx, py - cy);
    if (riser === null || distance < riser.distance) riser = { distance, i, cx, cy };
  }
  if (riser !== null) {
    candidates.push({ distance: riser.distance, order: 2 * riser.i - 1, x: riser.cx, y: riser.cy, index: riser.i, day: run.day[riser.i] });
  }
  let best = null;
  for (const found of candidates) {
    if (best === null || found.distance < best.distance || (found.distance === best.distance && found.order < best.order)) best = found;
  }
  if (best === null || !(best.distance <= reach)) return null;
  return best;
}

function dateText(day) {
  return new Date(day * 86400000).toISOString().slice(0, 10);
}

function whenText(lines, curve, run, found) {
  const day = dateText(found.day);
  if (curve.projected) return day + " (projected)";
  const observed = run.day[found.index];
  if (curve.steps && found.day !== observed) return day + " (observed " + dateText(observed) + ")";
  if (curve.quoted && lines.quote !== null && observed === lines.quote[0]) return day + lines.quote[1];
  return day;
}

// A point's change (batch 44, hover.Curve.change_text): its figures, then the date they are from or on, if any.
function changeText(curve, run, index) {
  if (run.c[index] < 0) return null;
  const figures = curve.changes[run.c[index]];
  return curve.dated === null ? figures : figures + " " + curve.dated + " " + dateText(run.day[index] - run.b[index]);
}

// Every line within reach, the nearest first, each curve (by its name) once (hover.ChartLines.reading, batch 11.6).
function reading(lines, x, y, reach) {
  const [left, top, right, bottom] = lines.box;
  if (!(left - reach <= x && x <= right + reach && top - reach <= y && y <= bottom + reach)) return null;
  const best = new Map();
  lines.curves.forEach((curve, order) => {
    for (const run of curve.runs) {
      const found = curve.steps ? nearestSteps(run, x, y, reach, lines.box) : nearestLine(run, x, y, reach, lines.box);
      const kept = best.get(curve.name);
      if (found !== null && (kept === undefined || found.distance < kept.found.distance)) {
        best.set(curve.name, { found, order: kept === undefined ? order : kept.order, curve, run });
      }
    }
  });
  if (best.size === 0) return null;
  const ranked = [...best.values()].sort((a, b) => a.found.distance - b.found.distance || a.order - b.order);
  return ranked.map(({ found, curve, run }) => ({
    name: curve.name, color: curve.color, value: curve.texts[run.t[found.index]],
    when: whenText(lines, curve, run, found), x: found.x, y: found.y,
    change: changeText(curve, run, found.index),
  }));
}

// When the read-out shows, follows the pointer and goes (hover.Controller).
class Controller {
  constructor(show, hide) {
    this.show = show; this.hide = hide; this.shown = false;
    this.waiting = null; this.showTimer = null; this.hideTimer = null;
  }
  moved(found, x, y) {
    if (found === null) {
      this.waiting = null;
      this.stopTimer("showTimer");
      if (this.shown && this.hideTimer === null) {
        this.hideTimer = setTimeout(() => { this.hideTimer = null; this.shown = false; this.hide(); }, HIDE_DELAY_MS);
      }
      return;
    }
    this.stopTimer("hideTimer");
    if (this.shown) { this.show(found, x, y); return; }
    this.waiting = [found, x, y];
    if (this.showTimer === null) {
      this.showTimer = setTimeout(() => {
        this.showTimer = null;
        if (this.waiting !== null) { this.shown = true; this.show(...this.waiting); this.waiting = null; }
      }, SHOW_DELAY_MS);
    }
  }
  stop() {
    this.waiting = null;
    this.stopTimer("showTimer");
    this.stopTimer("hideTimer");
    if (this.shown) { this.shown = false; this.hide(); }
  }
  stopTimer(name) {
    if (this[name] !== null) { clearTimeout(this[name]); this[name] = null; }
  }
}

export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  const frame = document.createElement("div");
  frame.className = "chart";
  frame.innerHTML = '<img alt="Chart" draggable="false"><div class="band"></div>'
    + '<div class="readout"></div><div class="wheel"></div>';
  // Never two (see above). Its children, not ":scope > .chart": the parent is a shadow root, where :scope matches nothing.
  for (const earlier of [...parentElement.children]) if (earlier.className === "chart") earlier.remove();
  parentElement.appendChild(frame);
  const img = frame.querySelector("img");
  const band = frame.querySelector(".band");
  const readout = frame.querySelector(".readout");
  const wheelBox = frame.querySelector(".wheel");
  const rings = [];  // one for each line read, made as needed

  const pngEnd = pngLength(data);
  const header = new DataView(data.buffer, data.byteOffset, 24);  // PNG: IHDR width, height at 16, 20
  // The picture's own width: img.width, once it is shown, is the width it is shown at.
  const imageWidth = header.getUint32(16);
  img.width = imageWidth;
  img.height = header.getUint32(20);
  const url = URL.createObjectURL(new Blob([data.subarray(0, pngEnd)], { type: "image/png" }));
  img.src = url;
  // Where the axes are in the picture's pixels: left, top, right, bottom; all nought on a chart without any.
  const axesAt = [0, 4, 8, 12].map((at) => new DataView(data.buffer, data.byteOffset + pngEnd, AXES_BYTES).getFloat32(at, true));
  const linesFrom = pngEnd + AXES_BYTES;

  let lines = null;
  if (linesFrom < data.byteLength) {
    readLines(data.subarray(linesFrom)).then((read) => { lines = read; }).catch(() => {});
  }
  // Each line read: its name in its colour, its value and date under it, its change under that (batch 44); a ring on
  // its point. Bordered in the nearest's colour.
  const show = (readings, x, y) => {
    const rect = img.getBoundingClientRect();
    const scale = rect.width / imageWidth;  // screen pixels per image pixel
    while (rings.length < readings.length) {
      const ring = document.createElement("div");
      ring.className = "ring";
      frame.insertBefore(ring, readout);
      rings.push(ring);
    }
    rings.forEach((ring, index) => {
      const one = readings[index];
      ring.style.display = one === undefined ? "none" : "block";
      if (one === undefined) return;
      ring.style.left = one.x * scale + "px";
      ring.style.top = one.y * scale + "px";
      ring.style.borderColor = one.color;
    });
    readout.replaceChildren(...readings.flatMap((one) => {
      const name = document.createElement("div"), value = document.createElement("div");
      name.textContent = one.name;
      name.style.color = one.color;
      value.textContent = one.value + "  " + one.when;
      if (one.change === null) return [name, value];
      const change = document.createElement("div");
      change.textContent = one.change;
      return [name, value, change];
    }));
    readout.style.borderColor = readings[0].color;
    readout.style.display = "block";
    besidePointer(readout, x, y, rect);
  };
  const hide = () => {
    for (const ring of rings) ring.style.display = "none";
    readout.style.display = "none";
  };
  const controller = new Controller(show, hide);

  // Whether the pointer is over the axes: where the picture shows them, or, a pan not yet drawn having moved it, where they will be again (batch 59.2).
  const moved = { x: 0, y: 0 };
  const overAxes = (event) => {
    const rect = img.getBoundingClientRect(), [left, top, right, bottom] = axesAt.map((each) => each * rect.width / imageWidth);
    const within = (x, y) => right > left && x >= left && x <= right && y >= top && y <= bottom;
    const x = event.clientX - rect.left, y = event.clientY - rect.top;
    return within(x, y) || within(x + moved.x, y + moved.y);
  };
  // The pan (35.4), as the window's: a right- or middle-drag with the mouse begun over the axes, the
  // picture following the pointer until the page draws it again. A finger drag
  // scrolls the page, as it did. A right click with no drag keeps the browser's
  // own menu: it comes after the button is let go on Windows, but as it is
  // pressed elsewhere, where it would stop the drag, so there it is held back.
  let panFrom = null, panned = false;
  frame.oncontextmenu = (event) => {
    if (panFrom !== null || panned) event.preventDefault();
    panned = false;
  };
  const placeAt = (x, y) => { img.style.transform = x || y ? "translate(" + x + "px, " + y + "px)" : ""; };
  const panTo = (event) => {
    const dx = event.clientX - panFrom.x, dy = event.clientY - panFrom.y;
    placeAt(moved.x + dx, moved.y + dy);
    return { dx, dy };
  };
  const panEnded = () => {
    panFrom = null;
    frame.style.overflow = "";
    img.style.cursor = "";
  };

  let start = null;
  const point = (event) => {
    const rect = img.getBoundingClientRect();
    return {
      x: Math.min(Math.max(event.clientX - rect.left, 0), rect.width),
      y: Math.min(Math.max(event.clientY - rect.top, 0), rect.height),
      width: rect.width,
      height: rect.height,
    };
  };
  const showBand = (a, b) => {
    band.style.left = Math.min(a.x, b.x) + "px";
    band.style.top = Math.min(a.y, b.y) + "px";
    band.style.width = Math.abs(b.x - a.x) + "px";
    band.style.height = Math.abs(b.y - a.y) + "px";
    band.style.display = "block";
  };
  frame.onpointerdown = (event) => {
    if (event.target !== img && !overAxes(event)) return;  // beside a picture that a pan has moved: the page's
    controller.stop();
    if (event.pointerType === "touch") return;
    if (event.button === 1 || event.button === 2) {
      if (!overAxes(event)) return;  // off the axes the drag is the window's (web_window.py)
      event.preventDefault();  // a middle button would start the browser's own scrolling
      img.setPointerCapture(event.pointerId);
      panFrom = { x: event.clientX, y: event.clientY };
      panned = false;
      frame.style.overflow = "hidden";
      img.style.cursor = "grabbing";
      return;
    }
    if (event.button !== 0 || event.target !== img) return;  // a box is what it holds of the picture
    event.preventDefault();
    img.setPointerCapture(event.pointerId);
    start = point(event);
    showBand(start, start);
  };
  frame.onpointermove = (event) => {
    if (panFrom !== null) {
      panTo(event);
      return;
    }
    if (start) {
      showBand(start, point(event));
      return;
    }
    if (lines === null || event.target !== img || event.pointerType === "touch" || event.buttons !== 0) return;
    const at = point(event);
    const perScreen = imageWidth / at.width;  // image pixels per screen pixel
    controller.moved(reading(lines, at.x * perScreen, at.y * perScreen, REACH_PX * perScreen), at.x, at.y);
  };
  img.onpointerleave = () => controller.moved(null, 0, 0);
  frame.onpointerup = (event) => {
    if (panFrom !== null) {
      const { dx, dy } = panTo(event);
      const rect = img.getBoundingClientRect();
      panEnded();
      if (Math.abs(dx) < MIN_DRAG && Math.abs(dy) < MIN_DRAG) {
        placeAt(moved.x, moved.y);
        return;
      }
      moved.x += dx;  // this pan's own way is sent, and added to those not yet drawn (``_awaited``)
      moved.y += dy;
      panned = true;
      setTriggerValue("pan", { dx: dx / rect.width, dy: dy / rect.height });
      return;
    }
    if (!start) return;
    const a = start;
    const b = point(event);
    start = null;
    band.style.display = "none";
    if (Math.abs(b.x - a.x) < MIN_DRAG && Math.abs(b.y - a.y) < MIN_DRAG) return;
    setTriggerValue("box", {
      x0: Math.min(a.x, b.x) / b.width,
      x1: Math.max(a.x, b.x) / b.width,
      y0: Math.min(a.y, b.y) / b.height,
      y1: Math.max(a.y, b.y) / b.height,
    });
  };
  frame.onpointercancel = () => {
    start = null;
    band.style.display = "none";
    if (panFrom !== null) {
      panEnded();
      placeAt(moved.x, moved.y);
    }
  };

  // Ctrl and the wheel (or a trackpad's pinch) zoom the dates; the plain wheel is the page's scroll (batch 52.4).
  let notches = 0, wheelX = 0, wheelTimer = null;
  frame.addEventListener("wheel", (event) => {
    if (!event.ctrlKey || event.deltaY === 0) return;
    if (!overAxes(event)) return;  // off the axes, the browser's own zoom (web_window.py)
    event.preventDefault();
    if (start || panFrom !== null) return;  // a box is being dragged, or the chart panned
    controller.stop();
    notches -= event.deltaY / (event.deltaMode === 1 ? 3 : event.deltaMode === 2 ? 1 : 100);
    const at = point(event);
    const across = event.clientX - img.getBoundingClientRect().left + moved.x;  // in the picture's own place, where the next is drawn
    wheelX = Math.min(Math.max(across / at.width, 0), 1);
    wheelBox.textContent = wheelText(notches);
    wheelBox.style.display = "block";
    besidePointer(wheelBox, at.x, at.y, img.getBoundingClientRect());
    clearTimeout(wheelTimer);
    wheelTimer = setTimeout(() => {
      wheelTimer = null;
      if (Math.abs(notches) < 0.005) {  // turned back to where it began: nothing to ask the server
        wheelBox.style.display = "none";
      } else {
        setTriggerValue("wheel", { notches: notches, x: wheelX });
      }
      notches = 0;
    }, WHEEL_DELAY_MS);
  }, { passive: false });
  return () => {
    controller.stop();
    clearTimeout(wheelTimer);
    URL.revokeObjectURL(url);
  };
}
""".replace("__SHOW_DELAY_MS__", str(hover.SHOW_DELAY_MS)).replace("__HIDE_DELAY_MS__", str(hover.HIDE_DELAY_MS)).replace(
    "__REACH_PX__", str(hover.REACH_PX)
).replace("__OFFSET_PX__", str(hover.OFFSET_PX)).replace("__WHEEL_DELAY_MS__", str(WHEEL_DELAY_MS)).replace(
    "__WHEEL_ZOOM_FACTOR__", str(WHEEL_ZOOM_FACTOR)
).replace("__WHEEL_WORDS__", json.dumps(WHEEL_ZOOM_WORDS)).replace("__AXES_BYTES__", str(struct.calcsize(_AXES_FORMAT)))
# The picture is as wide as its column; the variable is what the browser's own zoom took from that (batch 59.2, ``web_window``).
_CHART_CSS = f"""
.chart {{ position: relative; line-height: 0; width: calc(100% + var(--ratesplot-more-width, 0px)); }}
.chart img {{ width: 100%; height: auto; cursor: crosshair; user-select: none; -webkit-user-select: none; }}
.band {{
  position: absolute; display: none; box-sizing: border-box; pointer-events: none;
  border: 2px dashed #1f5fbf; background: rgba(31, 95, 191, 0.08);
}}
.ring {{
  position: absolute; display: none; box-sizing: border-box; pointer-events: none;
  width: 10px; height: 10px; margin: -5px 0 0 -5px; border: 2px solid; border-radius: 50%;
}}
.readout, .wheel {{
  position: absolute; display: none; pointer-events: none; z-index: 1; white-space: pre; line-height: 1.35;
  padding: 3px 7px; border: 1.5px solid; border-radius: 4px; font-size: 13px;
  background: {hover.BOX_FACE}; color: {hover.BOX_TEXT}; box-shadow: 0 1px 4px rgba(0, 0, 0, 0.25);
}}
.wheel {{ border-color: #888888; }}
"""
def _chart_component():
    """Register the chart component with the running Streamlit and return the command that shows a chart.

    Registration belongs to Streamlit's runtime, not to this module, so it is
    done on every run rather than once at import: a process may start a
    second runtime (Streamlit's AppTest does, one per test), which would not
    know the component. Registering the same definition again is silent.
    """
    return st.components.v2.component("ratesplot_chart", js=_CHART_JS, css=_CHART_CSS)


# The settings remembered (batch 24.6), written as the visit ends (34.2;
# Terry, decision 93: the box as the tab is closed or left decides, and the
# last closed with it ticked wins). A component with nothing to show, laid
# out on every run, is given the last good drawing's command line (null
# before one) and the box; its script keeps them in the page's own note
# (``window``, so a new visit starts with none) and acts when the page is
# hidden (a switch of tab or app, a phone locked) or left ("pagehide": the
# tab closed, the page left or reloaded). On a phone "pagehide" does not come
# when a tab is closed from the switcher (Chrome's and MDN's pages on the
# page lifecycle; measured on the desktop, Chrome 156: it comes on a tab
# closed, a reload and a page left, in a frame as on Community Cloud), so
# being hidden counts too (Terry, 2026-10-28). Ticked: the line written,
# encoded (spaces, commas and "%" are not allowed in a cookie as they are),
# or the cookie removed for the defaults, whose line is empty, and the tab
# named in a second cookie (``REMEMBER_BY_COOKIE``, a mark made up for the
# visit); the two cookies as they were before are noted, unless this tab
# wrote them last. Unticked: if this tab wrote them last, both are put back
# as they were before; another tab's written since are left as they are. So
# unticking before closing leaves the cookie as it was, and a crash or a
# discarded tab keeps what was written when the tab was last hidden. The
# mark is needed because two tabs often hold the same line (Go makes the
# second, 34.1): without it, a tab unticked would undo the other's write of
# the same line as if it were its own.
#
# Two boxes since batch 55.3, the cookie's line the same: its words are sorted
# into parts, what is changed inside Settings, the other choices, and a word for
# each box unticked (``_line_parts``), and each part is written, left or put back
# by itself, by its own box (``keep``). A box's own word has the rule of
# ``frontend.boxes_to_keep``.
_MEMORY_JS = """
export default function (component) {
  const { name, by, mark, words, parts, seconds } = component.data;
  const memory = (window.ratesplotMemory ??= { mark: Math.random().toString(36).slice(2, 12), before: null, parts: {} });
  for (const [part, { text, keep }] of Object.entries(parts)) {
    const own = (memory.parts[part] ??= { text: null, written: undefined, before: "" });
    if (text !== null) own.text = text;  // null: no good drawing in this run, the last one's stays
    own.keep = keep;
  }
  if (memory.leave !== undefined) return;
  const read = (cookie) => {
    const kept = document.cookie.split("; ").find((pair) => pair.startsWith(cookie + "="));
    return kept === undefined ? null : kept.slice(cookie.length + 1);
  };
  const write = (cookie, value) => {
    document.cookie = value === null
      ? cookie + "=; max-age=0; path=/; SameSite=Lax"
      : cookie + "=" + value + "; max-age=" + seconds + "; path=/; SameSite=Lax"
        + (location.protocol === "https:" ? "; Secure" : "");
  };
  // The line's words by part: those that begin as ``words`` says, the rest the other choices, their mark in front.
  const sorted = (value) => {
    const held = { choices: [], settings: [], settingsBox: [], choicesBox: [] };
    let line = "";
    try {
      line = value === null ? "" : decodeURIComponent(value);
    } catch (error) {}  // not a line of this page's: nothing kept
    for (const word of line.split(" ").filter(Boolean)) {
      held[Object.keys(words).find((part) => word.startsWith(words[part])) ?? "choices"].push(word);
    }
    // The mark alone stands before the others' words where the other choices are the defaults (``joined``).
    return Object.fromEntries(Object.entries(held).map(([part, found]) => [part, found.join(" ")]).map(([part, text]) => [part, text === mark ? "" : text]));
  };
  const joined = (held) => {
    const line = [held.choices || mark, held.settings, held.settingsBox, held.choicesBox].filter(Boolean).join(" ");
    return line === mark ? null : encodeURIComponent(line);  // the defaults: no cookie
  };
  memory.leave = () => {
    try {
      const now = { value: read(name), by: read(by) };
      const last = now.by === memory.mark;
      const held = sorted(now.value);
      let writes = false;
      for (const [part, own] of Object.entries(memory.parts)) {
        const mine = last && own.written !== undefined && held[part] === own.written;
        if (own.keep && own.text !== null) {
          if (!mine) own.before = held[part];
          held[part] = own.written = own.text;
          writes = true;
        } else {
          if (mine) held[part] = own.before;
          own.written = undefined;
        }
      }
      if (!writes && !last) return;
      if (!last) memory.before = now.by;
      const value = joined(held);
      const marked = writes ? memory.mark : memory.before;
      if (now.value !== value) write(name, value);
      if (now.by !== marked) write(by, marked);
    } catch (error) {}  // the browser keeps no cookies for this page: nothing to write
  };
  addEventListener("pagehide", memory.leave);
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") memory.leave();
  });
}
"""


# The settings remembered, read back (batch 24.6): at the start of a visit,
# for its chart where its address names none it can draw, and for how the
# "Remember my" boxes start (``_boxes_at_start``; no need of it where the address
# says --rem or --no-rem), the page lays out this component
# alone, and its script sends the cookie's value as it is ("" for none, or
# where the browser refuses cookies to scripts) once; the page then starts
# from it. One round trip, and nothing drawn before the answer. Its script
# runs wherever the page's charts can be shown, so the page waits for it.
_READER_JS = """
export default function (component) {
  const { data, setTriggerValue } = component;
  let value = "";
  try {
    const kept = document.cookie.split("; ").find((pair) => pair.startsWith(data.name + "="));
    if (kept !== undefined) value = kept.slice(data.name.length + 1);
  } catch (error) {
    value = "";
  }
  setTriggerValue("line", value);
}
"""


# The sidebar's width, kept only while "other choices" is ticked
# (batch 31.1, as the window's column). Streamlit keeps it itself: a drag of
# the sidebar's edge writes it into the browser's localStorage under
# SIDEBAR_WIDTH_KEY, whatever the box says, and the sidebar is built at it
# at the next visit (measured 2026-10-28 in Chrome, Streamlit 1.64; nothing
# is kept before a drag). The page cannot stop that write, so this
# component, with nothing to show, laid out on every run, notes the width
# kept when the box is unticked and puts it back as the visit ends
# ("pagehide": the tab closed, the page left or reloaded), or takes it away
# if none was kept. Streamlit reads it only when it builds the sidebar, so
# the visit keeps the width dragged to. Ticked again, nothing is put back:
# the width shown stays kept, as the window keeps its column's. The note is
# the page's own (``window``), so a new visit starts with none.
#
# The sidebar wider than Streamlit allows (Terry, 2026-11-11: "allow it to be
# enlarged an additional 33% more than at present", to squeeze the charts
# for a while): Streamlit 1.64 stops the sidebar at 600 px twice, in its
# style (max-width: the lesser of 600 px and 90 % of the window) and when a
# drag ends (its width snapped back to 600 and 600 kept), read in its
# frontend's script. The page raises the first (``_INFO_ICON_STYLE``) and
# the same script undoes the second: the width a
# drag ends at, read before Streamlit's own handler (``pointerup`` comes
# before ``mouseup``), is put back once Streamlit has snapped it, and kept
# under SIDEBAR_WIDER_KEY while it is past Streamlit's widest; a visit then
# starts at it while Streamlit's own record is at its widest (a width set
# since by its means wins, as does a double click on the edge, which puts
# its default back). Kept or put back as the visit ends with Streamlit's own,
# by the box. Measured in headless Chrome against a scratch page: a drag to
# 1100 px stops at 800, one to 760 keeps 758, both through a reload; one
# back to 448 is Streamlit's alone again.
#
# How wide (batch 54.11; Terry, 2026-12-17: "I would like to be able to widen
# the left panel even more, as I can in the desktop window, to force the right
# side (the chart) to shrink even more"): from 2026-11-11 to 9.50 at most
# 800 px (Streamlit's 600 and a third more); now as wide as the window's
# column may be, the browser window's width less the MIN_CHARTS_PX the charts
# keep (``frontend.MIN_CHARTS_PX``, the window's too), and never narrower than
# Streamlit's own widest, the lesser of 600 px and 90 % of the window, which
# so still holds in a window under 900 px. Read from the window's width at
# each drag and each visit, in the style and the script alike
# (``sidebar_widest``).
#
# The same script keeps a tip's links live (batch 46.2; Terry, 2026-11-12:
# "in many cases clicking 'more' did nothing ... If the link isn't really
# live, at least grey it out"). Measured 2026-11-18 in headless Chrome,
# Streamlit 1.64: More opened its topic from the tips of the fields, the
# lists and the Markdown labels (16 of 16), never from a checkbox's (0 of
# 29). Streamlit draws a tip outside its control in the page (a layer of
# its own under <body>), but React hands a click inside it on to the
# control it belongs to, and the checkbox's own click handler cancels the
# click (``preventDefault``, so that a click on its "?" does not tick it),
# which cancels the link's opening too; the box is left as it was. Stopped
# before React hears it (a listener on ``window`` in the capture phase,
# once a visit), the click on a tip's link does what a link's click does:
# its topic opens in a new tab (``target="_blank"``). Nothing else in a tip
# takes a click. In this script, laid out on every run, rather than a
# component of its own: each component, though nothing shows, takes the
# column's gap (16 px, measured), which would move the heading down.
_TIP_LINKS_JS = """
function keepTipLinksLive() {
  if (window.ratesplotTipLinks) return;
  window.ratesplotTipLinks = true;
  window.addEventListener("click", (event) => {
    if (event.target instanceof Element && event.target.closest('[data-testid="stTooltipContent"] a[href]')) {
      event.stopPropagation();  // React never hears it: no handler cancels the link's opening
    }
  }, true);
}
"""
# A press on a box's ⓘ left to the ⓘ (54.51; Terry, 2026-12-25: "fix the "i"
# untick issue"). Streamlit 1.64 draws a checkbox's ⓘ inside the box's label
# and takes a press anywhere on that label as one on the box
# (React Aria's ``usePress``), so a click on the ⓘ ticked or unticked it and the
# charts were drawn again; the label's own ``preventDefault`` stops only
# what the browser would do. Measured in headless Chrome on 10.17: 7 of the
# sidebar's first 8 boxes changed. The press begins with ``pointerdown``: stopped
# before React hears it, as above, there is none. ``mousedown`` too, which
# the label cancels, so that the ⓘ takes the focus and its tip stands after a
# tap, as beside a field. The tip needs neither: it opens on the pointer's
# coming and on the focus. The box itself and its words are left alone.
_INFO_PRESS_JS = """
function keepInfoFromTicking() {
  if (window.ratesplotInfoPress) return;
  window.ratesplotInfoPress = true;
  for (const kind of ["pointerdown", "mousedown"]) {
    window.addEventListener(kind, (event) => {
      if (event.target instanceof Element && event.target.closest('[data-testid="stCheckbox"] [data-testid="stTooltipIcon"]')) {
        event.stopPropagation();  // React never hears it: no press on the box's label
      }
    }, true);
  }
}
"""
SIDEBAR_WIDTH_KEY = "sidebarWidth"
SIDEBAR_WIDER_KEY = "ratesplotSidebarWidth"
STREAMLIT_SIDEBAR_WIDEST_PX = 600
STREAMLIT_SIDEBAR_WIDEST_SHARE = 0.9  # of the browser window, Streamlit's own cap beside its 600 px


def sidebar_widest(window_px: float) -> int:
    """The open sidebar's widest in a browser window ``window_px`` wide (batch 54.11): the window less the charts' ``MIN_CHARTS_PX``, never under Streamlit's own widest there.

    The style (``_INFO_ICON_STYLE``) and the script (``_SIDEBAR_JS``) work it
    out the same way in the browser; this is the rule in one place, for the
    checks.
    """
    own = min(STREAMLIT_SIDEBAR_WIDEST_PX, int(window_px * STREAMLIT_SIDEBAR_WIDEST_SHARE))
    return max(own, int(window_px) - MIN_CHARTS_PX)


# The blocks with a Select button open or closed as they were left (56.8;
# Terry, 2026-12-30), while "other choices" is ticked: which are open is the
# browser's alone to know (``_SELECT_HTML``), so its script keeps their names
# in localStorage under OPEN_BLOCKS_KEY as the visit ends ("pagehide", or the
# page hidden, as a phone's tab closed from its switcher is), by the box as it
# stands then: unticked, what an earlier hiding of this visit wrote is put back
# to what was there. At the visit's start it opens those named there, each as
# the page lays it out, before it is painted (a MutationObserver); not in a
# visit from a link (``_opens_as_left``). A block that leaves the page with its
# tab, the bases', comes back as it was too.
# With nothing ticked after a Clear all, the last open block of those that give
# the charts closed is told to the page, which puts the ticks back (``_ticks_back``).
OPEN_BLOCKS_KEY = "ratesplotOpenBlocks"
_OPEN_BLOCKS_JS = """
function keepBlocksAsLeft({ data, setTriggerValue }) {
  const { openKey, asLeft, chartBlocks } = data.blocks;
  const kept = (window.ratesplotBlocks ??= {});
  kept.told = data;
  // Asked as a block is closed and with each run, which may be the first to say that nothing is ticked: Close can come before it.
  kept.ask = () => {
    if (kept.told.blocks.nothingTicked && !chartBlocks.some((name) => kept.open.has(name))) setTriggerValue("closed", true);
  };
  if (kept.open) {
    kept.ask();
    return;
  }
  kept.open = new Set();
  const all = () => [...document.querySelectorAll("details.ratesplot-select")];
  if (asLeft) {
    try {
      const names = JSON.parse(localStorage.getItem(openKey) ?? "[]");
      if (Array.isArray(names)) names.forEach((name) => kept.open.add(name));
    } catch (error) {}  // nothing kept, or nothing of this page's: all closed
  }
  const met = new WeakSet();
  const meet = () => {
    for (const block of all()) {
      if (met.has(block)) continue;
      met.add(block);
      if (block.open) kept.open.add(block.dataset.block);  // opened by hand before this script came
      else if (kept.open.has(block.dataset.block)) block.open = true;
    }
  };
  new MutationObserver(meet).observe(document.body, { childList: true, subtree: true });
  meet();
  document.addEventListener("toggle", (event) => {
    const block = event.target;
    if (!(block instanceof Element) || !block.matches("details.ratesplot-select")) return;
    if (block.open) {
      kept.open.add(block.dataset.block);
      return;
    }
    kept.open.delete(block.dataset.block);
    kept.ask();
  }, true);  // it doesn't bubble
  const leave = () => {
    try {
      const now = localStorage.getItem(openKey);
      const mine = kept.written !== undefined && kept.written === now;  // no other tab has written since
      let text = kept.before;
      if (kept.told.remember) {
        if (!mine) kept.before = now;
        kept.written = text = kept.open.size ? JSON.stringify([...kept.open].sort()) : null;
      } else {
        kept.written = undefined;
        if (!mine) return;  // nothing of this visit's there: what is kept stays
      }
      if (text === now) return;
      if (text === null) localStorage.removeItem(openKey);
      else localStorage.setItem(openKey, text);
    } catch (error) {}  // the browser keeps nothing for this page
  };
  window.addEventListener("pagehide", leave);
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") leave(); });
}
"""
_SIDEBAR_JS = _TIP_LINKS_JS + _INFO_PRESS_JS + web_window.JS + _OPEN_BLOCKS_JS + """
export default function (component) {
  keepTipLinksLive();  // first: the lines below may return early
  keepInfoFromTicking();
  letWindowMove();  // web_window.py
  keepBlocksAsLeft(component);
  const { remember, key, widerKey, streamlitWidest, streamlitShare, minCharts } = component.data;
  // As sidebar_widest: the window less the charts' least, never under Streamlit's own widest (batch 54.11).
  const widest = () => Math.max(Math.min(streamlitWidest, Math.floor(window.innerWidth * streamlitShare)),
                                window.innerWidth - minCharts);
  const names = [key, widerKey];
  if (remember) {
    window.ratesplotSidebarKept = undefined;
  } else if (window.ratesplotSidebarKept === undefined) {
    let kept = null;
    try {
      kept = names.map((name) => localStorage.getItem(name));
    } catch (error) {
      return;  // the browser keeps nothing for this page: nothing to put back, nothing kept to widen it to
    }
    window.ratesplotSidebarKept = kept;
  }
  if (window.ratesplotSidebarPutBack === undefined) {
    window.ratesplotSidebarPutBack = () => {
      const kept = window.ratesplotSidebarKept;
      if (kept === undefined) return;
      names.forEach((name, index) => {
        try {
          if (kept[index] === null) localStorage.removeItem(name);
          else localStorage.setItem(name, kept[index]);
        } catch (error) {}
      });
    };
    window.addEventListener("pagehide", window.ratesplotSidebarPutBack);
  }
  // Wider than Streamlit's widest: once a visit.
  const wider = (window.ratesplotSidebarWider ??= {});
  const sidebar = () => document.querySelector('section[data-testid="stSidebar"]');
  const onEdge = (event) => event.target instanceof Element && event.target.closest('[data-testid="stSidebarResizeHandle"]');
  const keep = (width) => {
    try {
      if (width > streamlitWidest) localStorage.setItem(widerKey, String(width));
      else localStorage.removeItem(widerKey);
    } catch (error) {}
  };
  const widen = (width) => {
    const section = sidebar();
    if (section && width > streamlitWidest) {
      section.style.setProperty("width", `${Math.min(width, widest())}px`, "important");
    }
  };
  if (!wider.listening) {
    wider.listening = true;
    document.addEventListener("pointerdown", (event) => { wider.dragging = Boolean(onEdge(event)); }, true);
    window.addEventListener("pointerup", () => {
      if (!wider.dragging) return;
      wider.dragging = false;
      const section = sidebar();
      if (!section) return;
      const width = Math.round(section.getBoundingClientRect().width);
      keep(width);
      setTimeout(() => widen(width), 50);  // after Streamlit has snapped it back
    }, true);
    document.addEventListener("dblclick", (event) => { if (onEdge(event)) keep(0); }, true);
  }
  if (!wider.started) {
    wider.started = true;
    let width = 0;
    try {
      if (localStorage.getItem(key) === String(streamlitWidest)) width = Number(localStorage.getItem(widerKey)) || 0;
    } catch (error) {}
    if (width) {
      let tries = 40;  // the sidebar may not be built yet: every 0.1 s for 4 s
      const attempt = () => (sidebar() ? widen(width) : tries-- > 0 && setTimeout(attempt, 100));
      attempt();
    }
  }
}
"""


def _sidebar_keeper_data(remember: bool) -> dict[str, object]:
    """What the keeper of the sidebar's width and of its open blocks is told (``_SIDEBAR_JS``)."""
    return {
        "blocks": {"openKey": OPEN_BLOCKS_KEY, "asLeft": bool(st.session_state.get(_AS_LEFT)), "chartBlocks": CHART_BLOCKS, "nothingTicked": _nothing_ticked()},
        "remember": remember, "key": SIDEBAR_WIDTH_KEY, "widerKey": SIDEBAR_WIDER_KEY,
        "streamlitWidest": STREAMLIT_SIDEBAR_WIDEST_PX, "streamlitShare": STREAMLIT_SIDEBAR_WIDEST_SHARE,
        "minCharts": MIN_CHARTS_PX,
    }


def _keep_sidebar(remember: bool) -> None:
    """Lay out the keeper of the sidebar's width and of its open blocks (``_SIDEBAR_JS``): with the box unticked, what was kept is put back as the visit ends; a width past Streamlit's widest kept."""
    keeper = st.components.v2.component("ratesplot_sidebar", js=_SIDEBAR_JS)
    keeper(key="sidebar_width", data=_sidebar_keeper_data(remember), on_closed_change=_ticks_back)


# The screen's width (batch 28.4): a component with nothing to show, whose
# script says whether the browser's window is narrower than the limit, at the
# visit's start and when it crosses it (a phone turned). It speaks only when
# its answer differs from the page's, which the page hands it, or from what it
# last said while the page has not yet heard it, so its answer does not run
# the page again and again. Its script is called again with each run's data,
# so it keeps one note and one listener for the visit (``window``): until
# 6.28 each call added a listener and the first, holding the visit's first
# data (no answer yet), was never removed, so every resize event ran the
# whole page again (measured 2026-11-03: about 50 runs as a window was
# narrowed by 400 px, as Community Cloud's "Manage app" panel slides in).
_WIDTH_JS = """
export default function (component) {
  const { data, setTriggerValue } = component;
  const width = (window.ratesplotWidth ??= { told: undefined });
  width.page = data.narrow;
  width.limit = data.limit;
  width.trigger = setTriggerValue;
  if (width.told === width.page) width.told = undefined;  // the page has heard it
  width.tell ??= () => {
    // As wide as at no zoom, by the browser window's own width, which its zoom leaves alone as it does another monitor's scale: a zoom makes no
    // phone of a window (batch 59.2). On Streamlit Community Cloud the window's is the page's round this one, of which this may be a part.
    let round = window;
    try {
      if (window.top.innerWidth) round = window.top;
    } catch (error) {}  // another site's
    const narrow = window.innerWidth * (round.outerWidth ? round.outerWidth / round.innerWidth : 1) < width.limit;
    const known = width.told === undefined ? width.page : width.told;
    if (narrow !== known) {
      width.told = narrow;
      width.trigger("narrow", narrow);
    }
  };
  if (!width.listening) {
    window.addEventListener("resize", () => width.tell());
    width.listening = true;
  }
  width.tell();
}
"""


# The charts' tabs in rows (56.4; Terry, 2026-12-28), by the window's rule
# (``tab_rows.tab_rows``). The browser fills the rows by itself (the list
# wraps, ``_INFO_ICON_STYLE``); what it cannot do is begin a row for the
# commodities' tabs, which goes by the names' widths. So a component with
# nothing to show adds up the row the nations end on, and where it would be
# fuller than the share with every tab after it, writes one rule of style:
# the list's own ``::before`` as a break, put in order after the last nation's
# tab. Nothing is added among the tabs, which are React's, and their own
# order, the arrow keys', stays as it is. A name's width counts the gap after
# it and the room one gap more, as the browser wraps. Laid out before the
# tabs are, so that its script is there when they come: it lays them again as
# tabs come and go (before they are painted: a MutationObserver) and as a
# width changes (the window's, the sidebar's, a name's as its font arrives).
_TAB_ROWS_JS = """
export default function (component) {
  const rows = (window.ratesplotTabRows ??= { tabs: [], names: [] });
  rows.data = component.data;
  if (!rows.style) {
    rows.style = document.head.appendChild(document.createElement("style"));
    rows.lay = () => {
      const { tabs: at, commodities, share, narrow } = rows.data;
      const first = rows.names.findIndex((name) => commodities.includes(name));
      let apart = false;
      if (first > 0) {
        const gap = parseFloat(getComputedStyle(rows.list).columnGap) || 0;
        const room = rows.list.getBoundingClientRect().width + gap;
        const widths = rows.tabs.map((tab) => tab.getBoundingClientRect().width + gap);
        const last = widths.slice(0, first).reduce((row, width) => (row + width > room ? width : row + width), 0);
        apart = widths.slice(first).reduce((row, width) => row + width, last) > room * share;
      }
      const rule = !apart ? "" : `@media (min-width: ${narrow}px) {
        ${at}::before { content: ""; order: 1; flex: 0 0 100%; }
        ${at} [role="tab"]:nth-child(n + ${first + 1}) { order: 2; }
      }`;
      if (rows.style.textContent !== rule) rows.style.textContent = rule;
    };
    rows.sizes = new ResizeObserver(() => requestAnimationFrame(rows.lay));  // laid within it, the list's new height is an error to it
    rows.look = () => {  // at every change of the page, so nothing is measured unless the tabs are others
      const list = document.querySelector(rows.data.tabs);
      const tabs = list ? [...list.querySelectorAll('[role="tab"]')] : [];
      const names = tabs.map((tab) => tab.textContent.trim());
      if (list === rows.list && tabs.length === rows.tabs.length
          && tabs.every((tab, i) => tab === rows.tabs[i] && names[i] === rows.names[i])) return;
      Object.assign(rows, { list, tabs, names });
      rows.sizes.disconnect();
      if (list) [list, ...tabs].forEach((element) => rows.sizes.observe(element));
      rows.lay();
    };
    new MutationObserver(() => rows.look()).observe(document.body, { childList: true, subtree: true });
  }
  rows.look();
}
"""


# A bank's announcements read by the visitor's browser (2026-12-09), where the
# server is refused them and the feed lets any page's script read it. A
# component with nothing to show, laid out only while a drawing's question is
# open. Its script asks once for each drawing (``ask``), however many times
# the page runs meanwhile and lays it out again (the answer's promise kept in
# ``window``), without cookies, and sends the text, or "" for a refusal, a
# failure, no answer in time or one too long to be the feed.
_FEED_WAIT_MS = 15_000
_FEED_JS = """
export default function (component) {
  const { url, ask, most, wait } = component.data;
  const answers = (window.ratesplotFeeds ??= {});
  answers[ask] ??= fetch(url, { credentials: "omit", signal: AbortSignal.timeout(wait) })
    .then((answer) => (answer.ok ? answer.text() : ""))
    .then((text) => (text.length <= most ? text : ""))
    .catch(() => "");
  answers[ask].then((text) => component.setTriggerValue("feed", text));
}
"""


@dataclass(frozen=True)
class _HeardFeed:
    """What this visitor's browser answered for a bank's announcements (``_ask_for_feeds``)."""

    drawing: int  # the drawing it was asked for (its ``finished.value``)
    body: bytes | None  # None: it could not read them either
    read: float  # when (time.time())


def _feeds_handed() -> dict[str, http.HandedOver]:
    """The announcements this visitor's browser read, for its next drawing: as long as a download is kept (``DOWNLOAD_MAX_AGE_SECONDS``)."""
    oldest = time.time() - DOWNLOAD_MAX_AGE_SECONDS
    return {
        feed: http.HandedOver(heard.body, heard.read)
        for feed, heard in (st.session_state.get(_FEEDS) or {}).items()
        if heard.body is not None and heard.read >= oldest
    }


def _answer_for(drawing: Drawing, feed: str) -> _HeardFeed | None:
    """The browser's answer for ``feed`` asked for ``drawing``; None until it has come."""
    heard = (st.session_state.get(_FEEDS) or {}).get(feed)
    return heard if heard is not None and heard.drawing == drawing.finished.value else None


def _feed_unheard(drawing: Drawing, feed: str) -> bool:
    """Whether no one could read ``feed`` for ``drawing``: the server could not, and the browser may not or could not."""
    if feed not in OPEN_TO_BROWSERS:
        return True
    heard = _answer_for(drawing, feed)
    return heard is not None and heard.body is None


def _feed_answered(feed: str, sent: object) -> None:
    """Keep the browser's answer ``sent`` for ``feed``, asked for the drawing shown; that drawing made again if it names a change the drawing lacks."""
    state = st.session_state
    drawing: Drawing | None = state.get(_DRAWING)
    if drawing is None or feed not in drawing.unread or _answer_for(drawing, feed) is not None:
        return  # a later drawing had it, or a second answer to the same question
    last = drawing.unread[feed]
    body = browser_feed(sent)
    changed = False
    if body is not None:
        try:
            changed = announces_a_change(feed, body, last)
        except Exception:  # not the feed: as if it had not answered
            body = None
    heard = _HeardFeed(drawing.finished.value, body, time.time())
    state[_FEEDS] = {**(state.get(_FEEDS) or {}), feed: heard}
    if changed:
        state[_FORCE] = True
        return
    said = f"no change since {last:%Y-%m-%d}" if body is not None else "not read either"
    when = pd.Timestamp(heard.read, unit="s")
    line = f"{when:%Y-%m-%d %H:%M:%S} -> {announcements_called(feed)}, asked by this browser: {said}\n"
    state[_DRAWING] = replace(drawing, log=drawing.log + line)


def _feed_told(key: str, feed: str) -> None:
    """The page's script has sent its answer for ``feed`` (``_FEED_JS``)."""
    _feed_answered(feed, (st.session_state.get(key) or {}).get("feed"))


def _ask_for_feeds(drawing: Drawing) -> None:
    """Ask the visitor's browser for the announcements the server could not read for ``drawing``; its answer runs the page again (``_feed_told``)."""
    for feed in drawing.unread:
        if feed not in OPEN_TO_BROWSERS or _answer_for(drawing, feed) is not None:
            continue
        asker = st.components.v2.component("ratesplot_feed", js=_FEED_JS)
        key = f"{_FEEDS}:{feed}"
        data = {"url": feed, "ask": f"{feed} {drawing.finished.value}", "most": BROWSER_FEED_MOST_CHARACTERS, "wait": _FEED_WAIT_MS}
        asker(key=key, data=data, on_feed_change=functools.partial(_feed_told, key, feed))


def _width_told() -> None:
    """The page's script has said whether the screen is narrow (``_WIDTH_JS``)."""
    st.session_state[_NARROW] = bool((st.session_state.get(_WIDTH) or {}).get("narrow"))


def _read_width() -> None:
    """Lay out the width's component; its answer, when it differs, runs the page again (``_width_told``)."""
    width = st.components.v2.component("ratesplot_width", js=_WIDTH_JS)
    width(key=_WIDTH, data={"narrow": st.session_state.get(_NARROW), "limit": PHONE_WIDTH_PX}, on_narrow_change=_width_told)


def _tab_rows_data() -> dict[str, object]:
    """What the tabs' script is told (``_TAB_ROWS_JS``): where Streamlit's list of them is, the commodities' names, the rule's share, and the width under which the tabs keep one row."""
    return {"tabs": _TAB_LIST, "commodities": [TAB_TITLES[key] for key in PRICED_KEYS], "share": SHARED_ROW_SHARE, "narrow": PHONE_WIDTH_PX}


def _lay_tabs_in_rows() -> None:
    """Lay out the tabs' script (``_TAB_ROWS_JS``), before the tabs."""
    rows = st.components.v2.component("ratesplot_tab_rows", js=_TAB_ROWS_JS)
    rows(key="tab_rows", data=_tab_rows_data())


def for_screen(config: PlotConfig, narrow: bool) -> PlotConfig:
    """Return ``config`` as the page draws it on a narrow screen (batch 28.4), else as it is.

    Terry, 2026-10-28: a higher floor for the font scale, for the page alone.
    Below ``PHONE_WIDTH_PX`` the text is never smaller than
    ``PHONE_FONT_SCALE`` of its default size, and the canvas is
    ``PHONE_CANVAS_PX`` unless a size other than the default is given (the
    size field holds the default, 2048x1536 or the setting's, until one is). The chart's command line,
    its link and the address are the controls' as before, so they draw the
    full-size chart; the line under the chart says so.
    """
    if not narrow:
        return config
    default = (config.width_px, config.height_px) == config.setting("size")
    size = {"width_px": PHONE_CANVAS_PX[0], "height_px": PHONE_CANVAS_PX[1]} if default else {}
    return replace(config, font_floor=PHONE_FONT_SCALE, **size)


def remembered_line(value: object) -> str:
    """The command line in the cookie's value as the page's script sent it (batch 24.6), decoded as ``_MEMORY_JS`` encoded it.

    "" for anything but text. A line kept before batch 38 has no mark
    (``_KEPT_LINE_MARK``) and drew what the series rule then said: --policy, its
    rate added to the four curves, which it no longer means. So its curves are
    written out, and the settings a visitor had kept go on drawing the same
    chart; the next line kept has the mark. A line kept before the factory
    settings (batch 54.19; its mark ``_FORMER_KEPT_LINE_MARK``, or none) leaned
    on the former defaults: each is written out (``options.under_former_defaults``).
    The boxes' own words (batch 55.3) are no part of it (``remembered_boxes``).
    """
    tokens = [word for word in _cookie_words(value) if word not in _BOX_WORDS]
    marks = (_KEPT_LINE_MARK.strip(), _FORMER_KEPT_LINE_MARK.strip())
    mark = tokens.pop(0) if tokens and tokens[0] in marks else ""
    if not tokens or mark == marks[0]:
        return " ".join(tokens)
    if not mark:
        payloads, flags, _unmatched, _misspelled = sort_tokens(tokens)
        tokens += curves_under_former_rule(payloads, flags)
    # Kept before the factory settings (batch 54.19): each former default it leaned on written out.
    payloads, flags, _unmatched, _misspelled = sort_tokens(tokens)
    return " ".join([*tokens, *under_former_defaults(payloads, flags)])


def _cookie_words(value: object) -> list[str]:
    """The words of the cookie's value as the page's script sent it, decoded as ``_MEMORY_JS`` encoded it; none for anything but text."""
    return urllib.parse.unquote(value).split() if isinstance(value, str) else []


def remembered_boxes(value: object) -> Boxes:
    """The two "Remember my" boxes as the cookie has them (batch 55.3): ticked unless it says otherwise."""
    words = _cookie_words(value)
    return Boxes(*(word not in words for word in _BOX_WORDS))


def _line_parts(line: str) -> Boxes:
    """What each "Remember my" box governs of a line (batch 55.3): what is changed inside Settings, and the other choices, the line's mark among them; "" for nothing."""
    words = line.split()
    return Boxes(settings=" ".join(word for word in words if word.startswith(_SETTINGS_WORD)),
                 choices=" ".join(word for word in words if not word.startswith(_SETTINGS_WORD)))


def _remembered_line() -> str | None:
    """The command line remembered in this browser (``_READER_JS``); None until the page's script has answered."""
    heard = st.session_state.get(_HEARD)
    return None if heard is None else remembered_line(heard)


def _cookie_read() -> None:
    """The page's script has sent the cookie's value: kept for the visit's start ("" for none)."""
    sent = (st.session_state.get(_READER) or {}).get("line")
    st.session_state[_HEARD] = sent if isinstance(sent, str) else ""


def _read_remembered() -> None:
    """Ask the page's script for the cookie's value; its answer runs the page again (``_cookie_read``)."""
    reader = st.components.v2.component("ratesplot_reader", js=_READER_JS)
    reader(key=_READER, data={"name": REMEMBER_COOKIE}, on_line_change=_cookie_read)
    st.caption("Looking for the settings remembered in this browser …")


def kept_line(drawing: Drawing | None) -> str | None:
    """The line the settings' keeper is given for ``drawing`` (``_remember_settings``): its command line, or None to keep the one it was last given.

    None for no drawing, a drawing that failed, and a chart that draws no
    curve ("no series selected"): no one gains by opening on that, and it is
    what the page's controls gave twice on 2026-10-29 when they came back
    unticked with no one touching them; Terry's next visit then opened on it.
    The cause, found on 2026-11-03, is a visit's start stopped between the
    load and the controls (``main``, where ``_READY`` is set); this stays as a
    second guard.
    """
    if drawing is None or drawing.error is not None:
        return None
    if not drawing.config.draws_a_curve:
        return None
    # --no-ver lasts for this visit (batch 37.2): at the next no control could take it off.
    line = _without_no_version(drawing.tokens)
    return _KEPT_LINE_MARK + line if line else line


def _without_no_version(tokens: Iterable[str]) -> str:
    """A line as the cookie would keep it, --no-ver left out (``kept_line``)."""
    return " ".join(token for token in tokens if token != NO_VERSION_TOKEN)


def _boxes_now() -> Boxes:
    """The two "Remember my" boxes as they stand."""
    return Boxes(*(bool(st.session_state.get(key)) for key in _REMEMBER))


def _keeper_data(line: str | None, boxes: Boxes, at_start: Boxes) -> dict:
    """What the settings' keeper is told (``_remember_settings``): each part of the line, and whether it is to be kept as the visit ends.

    A box's own word is kept once the box differs from how the visit began, the
    settings' only while the other choices are kept (``frontend.boxes_to_keep``).
    """
    parts = Boxes(None, None) if line is None else _line_parts(line)
    if parts.choices == _KEPT_LINE_MARK.strip():
        parts = parts._replace(choices="")  # the other choices at their defaults: nothing to mark
    words = Boxes(*("" if ticked else word for ticked, word in zip(boxes, _BOX_WORDS)))
    return {
        "name": REMEMBER_COOKIE,
        "by": REMEMBER_BY_COOKIE,
        "mark": _KEPT_LINE_MARK.strip(),
        "words": {"settings": _SETTINGS_WORD, "settingsBox": _BOX_WORDS.settings, "choicesBox": _BOX_WORDS.choices},
        "parts": {
            "choices": {"text": parts.choices, "keep": boxes.choices},
            "settings": {"text": parts.settings, "keep": boxes.settings},
            "settingsBox": {"text": words.settings, "keep": boxes.choices and boxes.settings != at_start.settings},
            "choicesBox": {"text": words.choices, "keep": boxes.choices != at_start.choices},
        },
        "seconds": _REMEMBER_DAYS * 86400,
    }


def _remember_settings(line: str | None) -> None:
    """Lay out the settings' keeper (``_MEMORY_JS``, batches 24.6, 34.2 and 55.3): ``line``, the last good drawing's command line, each part of it kept in this browser's cookie if its box is ticked as the visit ends.

    "" (the defaults) with both ticked removes the cookie then; None (no good
    drawing in this run) leaves the script the line it was last given.
    """
    keeper = st.components.v2.component("ratesplot_memory", js=_MEMORY_JS)
    keeper(key="memory", data=_keeper_data(line, _boxes_now(), st.session_state.get(_BOXES_AT_START, Boxes())))


def _png_size(png: bytes) -> tuple[int, int]:
    """Return a PNG's width and height in pixels, read from its header (the IHDR chunk)."""
    width, height = struct.unpack(">II", png[16:24])
    return width, height


def _chart_bytes(drawing: Drawing, key: str) -> bytes:
    """What the chart component gets: the PNG; where its axes are, four numbers in its pixels, nought where it has none (batch 59.2); then, while the hover read-out is on, its data (batch 11.2).

    One payload, since the component takes one: the script finds the PNG's
    end by its IEND chunk (``_CHART_JS``), and the browser shows the PNG
    alone, the bytes drawn.
    """
    geometry = drawing.geometry.get(key)
    axes = struct.pack(_AXES_FORMAT, *(geometry.box if geometry is not None else (0.0,) * 4))
    return drawing.pngs[key] + axes + (drawing.readouts.get(key, b"") if drawing.config.hover else b"")


def png_part(data: bytes) -> bytes:
    """The PNG at the head of a chart component's bytes (``_chart_bytes``): its chunks up to and with IEND."""
    at = 8
    while at + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[at:at + 8])
        at += 12 + length
        if kind == b"IEND":
            return data[:at]
    return data


def axes_part(data: bytes) -> tuple[float, ...]:
    """Where a chart component's bytes say its axes are: left, top, right and bottom in the picture's pixels."""
    return struct.unpack_from(_AXES_FORMAT, data, len(png_part(data)))


def readout_part(data: bytes) -> bytes:
    """The hover read-out's data at the end of a chart component's bytes, as deflated; empty with the read-out off."""
    return data[len(png_part(data)) + struct.calcsize(_AXES_FORMAT):]


# ---------------------------------------------------------------------------
# Process-wide setup (once per server process: imported modules are cached)
# ---------------------------------------------------------------------------


def _use_market_time_zone() -> None:
    """Make the process's local time Toronto's, so "today" is the markets' date.

    A cloud server usually runs on UTC, where "today" turns over at 20:00 in
    Toronto: the default end would then be tomorrow's date for four hours each
    evening. ``time.tzset`` exists only on Unix, so on Windows (running the
    page on Terry's own machine) the machine's own zone is kept, as the
    command line and the window keep it.
    """
    if hasattr(time, "tzset"):
        os.environ["TZ"] = MARKET_TIMEZONE
        time.tzset()


_use_market_time_zone()
http.enable_download_cache(max_age_seconds=DOWNLOAD_MAX_AGE_SECONDS)
# FRED asked nothing (batch 54.20, decision 232): its series drawn from the daily bake, the newest read from GitHub (9.48).
http.ask_fred_live(False)
# Nor is anything private drawn here, whatever a password: FRED's terms allow those figures on no site (batch 57.1).
private_data.never_here()
# Their folder's pass (batch 41.2) says nothing unless it meets an error: then a line in the server's log.
_COPIES_NOTE = http.enable_last_good_copies()
if _COPIES_NOTE:
    print(f"  Note: {_COPIES_NOTE}")


# ---------------------------------------------------------------------------
# Choices <-> controls
# ---------------------------------------------------------------------------


def _gui_options(kind_is_value: bool) -> list[Option]:
    """The options that have a control here, VALUE ones or the others."""
    return [option for option in OPTIONS if option.in_gui and (option.kind is Kind.VALUE) == kind_is_value]


@functools.cache
def _value_keys() -> tuple[tuple[str, Option, Nation | None], ...]:
    """Every value control: ``(choice key, option, nation)``; a nation's own (``NATION_OPTIONS``) once for each nation.

    Worked out once: it is the same for every visitor, and was made afresh some 13,500 times for each click until 12.1.
    """
    shared = [(option.name, option, None) for option in _gui_options(True) if option not in NATION_OPTIONS]
    own = [(nation_choice(nation, option), option, nation) for nation in NATIONS for option in NATION_OPTIONS]
    return tuple(shared + own)


@functools.cache
def _values_offered(key: str) -> tuple[str, ...]:
    """The values the list control ``key`` offers every visitor: a nation's own, those its chart can draw. Worked out once, as ``_value_keys``."""
    _key, option, nation = next(entry for entry in _value_keys() if entry[0] == key)
    return tuple(value for _caption, boxes in choice_rows(option, "", nation) for value, _box in boxes)


def _choices_from_line(text: str) -> tuple[Choices | None, list[str]]:
    """Return the choices a command line gives, laid over the defaults; or None and its problems.

    Read as the command line is (``cli.sort_tokens``, then
    ``options.config_from_choices``), and laid over the defaults as the
    window lays a command line over them (``frontend.starting_choices``,
    with nothing remembered).
    """
    payloads, flags, unmatched, misspelled = sort_tokens(text.split())
    problems = [f"{token}: not an option" for token in unmatched] + misspelled
    if not problems:
        try:
            config = config_from_choices(payloads, flags)
        except ValueError as exc:
            problems.append(str(exc))
    if problems:
        return None, problems
    return starting_choices(config, payloads, flags, {})[0], []


def _boxes_at_start(address: str) -> Boxes | None:
    """Return how the two "Remember my" boxes start for a visit starting from this address; None while what this browser remembers is needed and unknown.

    As the window's (batch 38, ``frontend.boxes_at_start``): a link naming a
    series is a one-off view, which leaves what this browser remembers as it was.
    But the page writes each chart into its own address (``_set_address``), so a
    reload gives such an address too, and the boxes would untick themselves under a
    visitor who had left them ticked, whose later choices would then be lost. Their
    reload's line is the one just kept as the tab was left (``_MEMORY_JS``): an
    address with the choices this browser remembers is theirs, and leaves the
    boxes as they were kept. What it says of Settings is judged apart (batch
    55.3), since either part may have been left unkept: the settings' box is as
    it was kept where they are those remembered, on such an address or while the
    other choices aren't being kept.
    """
    payloads, flags, _unmatched, _misspelled = sort_tokens(address.split())
    if "remember" in flags:
        return boxes_at_start(payloads, flags)
    remembered = _remembered_line()
    if remembered is None:
        return None
    kept = remembered_boxes(st.session_state.get(_HEARD))
    if not series_named(payloads, flags):
        return kept
    address_parts = _line_parts(_without_no_version(address.split()))
    same = Boxes(*(here == there for here, there in zip(address_parts, _line_parts(remembered))))
    return Boxes(settings=kept.settings and same.settings and (same.choices or not kept.choices), choices=kept.choices and same.choices)


def _opens_as_left(started_from: str) -> bool:
    """Whether this visit's Select blocks come back open as they were left (56.8): not from a link, whose blocks are closed; a reload's address is the visitor's own (``_boxes_at_start``)."""
    if started_from != "address":
        return True
    address, remembered = st.query_params.get(ADDRESS_KEY, "").split(), _remembered_line()
    return bool(address) and remembered is not None and _line_parts(_without_no_version(address)).choices == _line_parts(remembered).choices


def _starting_choices() -> tuple[Choices, str, list[str], list[str], Boxes] | None:
    """Return a visit's starting choices, what they came from, any problems with the address and with the settings remembered, and how the "Remember my" boxes start.

    The address's chart, so a shared link draws what it says; else, or if
    it cannot be read, the settings remembered in this browser (batch 24.6);
    else the defaults. What came from is "address", "remembered" or "defaults".
    None while the settings remembered are needed and the page's script has
    not yet sent them (``_read_remembered``).
    """
    address_problems: list[str] = []
    address = st.query_params.get(ADDRESS_KEY)
    if address is not None and address.strip():
        choices, address_problems = _choices_from_line(address)
        if choices is not None:
            boxes = _boxes_at_start(address)
            return None if boxes is None else (choices, "address", [], [], boxes)
    remembered = _remembered_line()
    if remembered is None:
        return None
    boxes = remembered_boxes(st.session_state.get(_HEARD))
    if address is not None and not address_problems:
        # "?chart=" with nothing after it: a link to the defaults (batch 28.5).
        defaults, _notes = starting_choices(PlotConfig(), {}, {}, {})
        return defaults, "address", [], [], boxes
    remembered_problems: list[str] = []
    if remembered.strip():
        choices, remembered_problems = _choices_from_line(remembered)
        if choices is not None:
            return choices, "remembered", address_problems, [], boxes
    defaults, _notes = starting_choices(PlotConfig(), {}, {}, {})
    return defaults, "defaults", address_problems, remembered_problems, boxes


def _load_choices(choices: Choices) -> None:
    """Set every control from ``choices``."""
    payloads, flags = choices
    since = _since_drawn()
    for key, option, nation in _value_keys():
        if option.editor == "levels":
            letters = level_letters(payloads.get(key, ""), nation)
            for letter, _caption in nation.level_boxes:
                st.session_state[_LEVEL + nation.key + ":" + letter] = letter in letters
        elif option.editor == "choices":
            text = payloads.get(key, "")
            rows = choice_rows(option, text, nation)
            # A list may offer a nation nothing (France's spreads, batch 14.3): no rows at all.
            st.session_state[_CHOICE_OTHERS + key] = [value for value, _box in rows[-1][1]] if rows and rows[-1][0] == "other" else []
            ticked = choice_values(option, text, nation)
            for _caption, boxes in rows:
                for value, _box in boxes:
                    st.session_state[_CHOICE + key + ":" + value] = value in ticked
        else:
            before, text = st.session_state.get(_VALUE + key, ""), payloads.get(key, "")
            if before != text or key in since.written:  # as Back and Reset leave it, not as a gesture before them did
                since.note(key, before, text)
            st.session_state[_VALUE + key] = text
            if option.editor == "size":
                _size_boxes_from_text(key)
    for option in _gui_options(kind_is_value=False):
        st.session_state[_FLAG + option.name] = bool(flags.get(option.name, False))
    _set_all_ticks({name: bool(flags.get(all_tick(name), False)) for name in LIMITS})
    _settle_master_boxes()
    _forget_unticked_front()


def _limit_keys(name: str) -> list[str]:
    """Every nation's field of limit ``name`` ("cdn:max", "us:max", ...)."""
    return [nation_choice(nation, by_name(name)) for nation in NATIONS]


def _set_all_ticks(ticks: dict[str, bool]) -> None:
    """Tick or untick each limit's "All" (name -> ticked) in every nation's section: one tick, shown in each (batch 18.2)."""
    for name, ticked in ticks.items():
        for key in _limit_keys(name):
            st.session_state[_ALL + key] = ticked


def _snapshot() -> Choices:
    """Return the choices the charts go by, as the window's ``_snapshot`` does: the controls' own (``_as_ticked``), but for the ticks Clear all took off while nothing else is ticked (56.8, ``frontend.ticks_in_force``)."""
    payloads, flags = _as_ticked()
    return payloads, ticks_in_force(flags, st.session_state.get(_HELD))


def _as_ticked() -> Choices:
    """Return every control's value, blanks included."""
    payloads: dict[str, str] = {}
    for key, option, nation in _value_keys():
        if option.editor == "levels":
            ticked = [letter for letter, _caption in nation.level_boxes if st.session_state.get(_LEVEL + nation.key + ":" + letter, False)]
            payloads[key] = level_text(ticked)
        elif option.editor == "choices":
            ticked = [
                value for value in _choice_values_offered(key) if st.session_state.get(_CHOICE + key + ":" + value, False)
            ]
            payloads[key] = choices_text(option, ticked)
        else:
            payloads[key] = st.session_state.get(_VALUE + key, "")
    flags = {option.name: bool(st.session_state.get(_FLAG + option.name, False)) for option in _gui_options(False)}
    # The "All" ticks, as the window keeps them (batch 18.2): every nation's box shows the one tick.
    for name in LIMITS:
        flags[all_tick(name)] = any(st.session_state.get(_ALL + key, False) for key in _limit_keys(name))
    # A visit started with --no-ver keeps it, through Reset and Back, in what it draws and writes (batch 37.2).
    if st.session_state.get(_NO_VERSION):
        flags["version"] = False
    return payloads, flags


def _config_for(choices: Choices) -> tuple[PlotConfig | None, list[str]]:
    """Return the PlotConfig the controls describe, or None and the problems, each naming its field.

    The fields in the wrong are those of the window (``frontend.field_problems``):
    a problem between two (Min not below Max) is on the one changed last.
    They are kept for the labels (``_WRONG``); a problem no field is
    involved in (-r with -p) is reported alone.
    """
    flags = choices[1]
    # A greyed field has no effect: a bad text left there must not stop the drawing (as in the window).
    payloads = drawn_payloads(*choices)
    wrong = field_problems(payloads, flags, st.session_state.get(_CHANGED, []))
    st.session_state[_WRONG] = wrong
    problems = [problem_text(key, message) for key, message in wrong.items()]
    try:
        return config_from_choices(payloads, flags), problems
    except ValueError as exc:
        return None, problems or [str(exc)]


# ---------------------------------------------------------------------------
# Control callbacks (they run before the page is drawn again)
# ---------------------------------------------------------------------------


# Gold's and silver's names in a control's label, in italics (decision 243; Terry, 2026-12-22: "in the app text labels
# and control labels"): Streamlit's labels take Markdown.
_COMMODITY_NAMED = re.compile(rf"\b({COMMODITY_WORDS})\b")


def _italicised(label: str) -> str:
    """``label`` as the page shows it, a commodity's name in italics."""
    return _COMMODITY_NAMED.sub(r"*\1*", label)


# The charts' tabs' titles as the page shows them, by key: Streamlit keeps the front one's in the session (``_TAB``).
_PAGE_TITLES = {key: _italicised(title) for key, title in TAB_TITLES.items()}


def _tab_kept() -> str | None:
    """The chart whose tab the session keeps, by key; None before any is shown."""
    title = st.session_state.get(_TAB)
    return next((key for key, own in _PAGE_TITLES.items() if title == own), None)


def _country_changed(name: str) -> None:
    """Keep at least one country or commodity ticked (the command line's "none means both" would look like a bug); note one ticked.

    A nation ticked by hand gets its tab once its chart is drawn (batch
    17.4, ``_show``); unticked before that, it does not. Not from the tab
    Compare, in front or about to be (54.16; Terry, 2026-12-18: "This makes it
    easier to experiment on that tab by turning some nations on and off"):
    the nation's tab is added behind it.
    """
    if none_drawn(_as_ticked()[1]):
        st.session_state[_FLAG + name] = True
        st.session_state[_NOTICE] = NONE_LEFT
        return
    key = nation_boxes()[name]
    if st.session_state[_FLAG + name]:
        if _tab_in_front() != COMPARE_KEY:
            st.session_state[_TICKED] = key
    elif st.session_state.get(_TICKED) == key:
        del st.session_state[_TICKED]


def _clear_all(key: str) -> None:
    """Clear all (56.8): every box of block ``key`` unticked at once, and one drawing for all of them.

    Where that leaves no country, commodity, share index or company, the
    charts stay as they are, by the ticks they were drawn for (``_HELD``,
    ``frontend.ticks_in_force``), until one is ticked, or the last open block
    of theirs is closed (``_ticks_back``). A chart ticked and not drawn yet is
    not among them, nor one just unticked.
    """
    state = st.session_state
    payloads, flags = block_cleared(key, _as_ticked())
    in_sight: Drawing | None = state.get(_DRAWING)
    in_force = _snapshot()[1]
    drawn = in_force if in_sight is None else choices_from_config(in_sight.config)[1]
    state[_HELD] = ticks_held(drawn, in_force) if none_drawn(flags) else None
    for option in next(members for block, _title, members in control_blocks() if block == key):
        if option.kind is not Kind.VALUE:
            state[_FLAG + option.name] = flags[option.name]
        elif option.editor == "choices":
            ticked = choice_values(option, payloads[option.name])
            for value in _choice_values_offered(option.name):
                state[_CHOICE + option.name + ":" + value] = value in ticked
    _forget_unticked_front()


def _forget_unticked_front() -> None:
    """Leave alone the tab in front where the chart just ticked, whose tab was to come forward once drawn, is ticked no more: many boxes set at once (Clear all, Back, Reset)."""
    front = st.session_state.get(_TICKED)
    box = "compare" if front == COMPARE_KEY else next((name for name, nation in nation_boxes().items() if nation == front), None)
    if box is not None and not _snapshot()[1][box]:
        del st.session_state[_TICKED]


def _nothing_ticked() -> bool:
    """Whether Clear all has left nothing ticked that gives a chart, and nothing has been since."""
    return bool(st.session_state.get(_HELD)) and none_drawn(_as_ticked()[1])


def _ticks_back() -> None:
    """The last open block of those that give the charts has been closed (``_SIDEBAR_JS``) with nothing ticked: the ticks Clear all took off come back (56.8), as in the window."""
    if _nothing_ticked():
        for name, ticked in st.session_state[_HELD].items():
            st.session_state[_FLAG + name] = ticked
        st.session_state[_HELD] = None
        st.session_state[_NOTICE] = TICKS_BACK
        _forget_unticked_front()


def _compare_changed(name: str) -> None:
    """"Compare the nations" ticked by hand: its tab is shown once its chart is drawn, as a nation's is (batch 17.4), and with it the comparison's block (batch 26.2).

    The help group's other box, "Base nation" (batch 26.3), changes no tab. Its own measure of amounts (batch 51.2;
    Terry, 2026-12-01, decision 199): at its opening, the nations' ticks of that moment (``frontend.nations_units``);
    each of its three ticked unticks those it excludes, as the nations' do (``excluded_measures``). The two bases (batch
    54.3): "Base = total of tab nations" ticked unticks "Base nation", and is ticked off by it (``excluded_bases``).
    """
    if st.session_state[_FLAG + name]:
        for other in excluded_bases(name):
            st.session_state[_FLAG + other] = False
    if name in COMPARE_UNITS:
        if st.session_state[_FLAG + name]:
            for other in excluded_measures(name):
                st.session_state[_FLAG + other] = False
        return
    if name != "compare":
        return
    if st.session_state[_FLAG + name]:
        st.session_state[_TICKED] = COMPARE_KEY
        for own, ticked in nations_units(_snapshot()[1]).items():
            st.session_state[_FLAG + own] = ticked
    elif st.session_state.get(_TICKED) == COMPARE_KEY:
        del st.session_state[_TICKED]


def _measure_changed(name: str) -> None:
    """% of GDP alone, per capita and constant prices together or alone (``excluded_measures``); Top and Bottom are in the measure's units, so they are cleared."""
    units = [option.name for option in options_in("units") if option.in_gui and option.kind is not Kind.VALUE]
    if st.session_state[_FLAG + name]:
        for other in excluded_measures(name):
            if other in units:
                st.session_state[_FLAG + other] = False
    for bound in bound_keys():
        st.session_state[_VALUE + bound] = ""


def _right_side_kept(name: str) -> None:
    """Two kinds of unit on the right at most (``excluded_curves``, batch 14.1): the price index or the population ticked beside an amount unticks the other of the two; an amount ticked beside both unticks the population."""
    if st.session_state[_FLAG + name]:
        ticked = {box: bool(st.session_state.get(_FLAG + box, False)) for box in AMOUNT_BOXES + EXTRA_BOXES}
        for other in excluded_curves(name, ticked):
            st.session_state[_FLAG + other] = False


def _curve_changed(name: str) -> None:
    """A curve ticked or unticked can give -r its effect or take it away: clear Top and Bottom in the other unit. An amount ticked keeps the right side to two kinds of unit (``_right_side_kept``)."""
    _right_side_kept(name)
    for bound in bounds_in_other_units(*_snapshot()):
        st.session_state[_VALUE + bound] = ""


def _remember_view(lock: bool = False) -> None:
    """Keep the controls' choices for Back and Unzoom (at most ``_HISTORY_LIMIT``, the first always kept).

    ``lock``: keep the aspect-ratio lock too (a Reset changes it); each step
    is ``(choices, lock or None)``.
    """
    history = st.session_state.setdefault(_HISTORY, [])
    history.append((_snapshot(), st.session_state.get(_SIZE + "lock", True) if lock else None))
    trim_history(history, _HISTORY_LIMIT)


def _unzoomed() -> bool:
    """True when there is no view before the first zoom or move since the last Reset to go back to, or it is the one shown (``frontend.unzoom_target``), as in the window."""
    history = st.session_state.get(_HISTORY) or []
    target = unzoom_target(history)
    return target is None or history[target][0] == _snapshot()


def _set_lock(lock: bool) -> None:
    """Tick or untick the aspect-ratio lock; ticked, it keeps the boxes' shape now."""
    st.session_state[_SIZE + "lock"] = lock
    if lock:
        _remember_ratio()


def _choice_values_offered(key: str) -> list[str]:
    """Every value a list control has a box for now: those offered (``_values_offered``), then any others given (``_CHOICE_OTHERS``)."""
    return [*_values_offered(key), *st.session_state.get(_CHOICE_OTHERS + key, [])]


def _choice_changed(key: str, value: str) -> None:
    """Keep at least one box of a list ticked: drawing none is the curve's own box (``choice_refusal``)."""
    if not choice_is_list(option_of(key)):
        return  # a single box of a value that is no list ("Seas. adj.", batch 13.4) may be unticked
    if option_of(key).one_at_a_time and st.session_state.get(_CHOICE + key + ":" + value, False):
        # One item at a time (the balance of payments' pairs, batch 23): the others unticked.
        for item in _choice_values_offered(key):
            if item != value:
                st.session_state[_CHOICE + key + ":" + item] = False
    if not any(st.session_state.get(_CHOICE + key + ":" + item, False) for item in _choice_values_offered(key)):
        st.session_state[_CHOICE + key + ":" + value] = True
        st.session_state[_NOTICE] = choice_refusal(option_of(key))


def _reset() -> None:
    """The default charts for the nations ticked, and the aspect-ratio lock ticked, as in the window (Back undoes both).

    Terry, 2026-10-20 (batch 17.5): Reset leaves the nation boxes alone
    (``frontend.reset_choices``).
    """
    _remember_view(lock=True)
    _load_choices(reset_choices(_snapshot()[1], _settings_text()))
    _set_lock(True)
    st.query_params.clear()


def _put_settings(text: str) -> None:
    """Put the settings of ``text`` in force, and the size with them where it stood at theirs (``options.with_settings``)."""
    moved = with_settings({name: str(st.session_state.get(_VALUE + name, "")) for name in (SETTINGS_OPTION, "dimensions")}, text)
    for name, value in moved.items():
        st.session_state[_VALUE + name] = value
    _size_boxes_from_text("dimensions")


def _setting_typed(name: str) -> None:
    """A value typed in setting ``name``'s box: in force, or refused under it in words, what was in force staying."""
    wrong = st.session_state.setdefault(_SETTINGS_WRONG, {})
    try:
        text = with_setting(_settings_text(), name, str(web_settings.box_setting(name)))
    except ValueError as refused:
        wrong[name] = str(refused)
        return
    wrong.pop(name, None)
    _put_settings(text)


def _setting_to_default(name: str) -> None:
    """Setting ``name`` back at its default."""
    st.session_state.setdefault(_SETTINGS_WRONG, {}).pop(name, None)
    _put_settings(with_setting(_settings_text(), name, ""))


def _settings_reset() -> None:
    """Every setting back at its default."""
    st.session_state[_SETTINGS_WRONG] = {}
    _put_settings("")


def _show_settings(shown: bool) -> None:
    """The settings in place of the charts, or the charts again."""
    st.session_state[_SETTINGS_OPEN] = shown
    st.session_state[_SETTINGS_WRONG] = {}


def _force_redraw() -> None:
    """Refresh: every chart drawn again, a source that failed in the last ten minutes asked again too (54.39 (b))."""
    http.ask_failed_again()
    st.session_state[_FORCE] = True


def _apply_view(updates: dict[str, str], key: str | None = None) -> None:
    """Write a zoom's or a date move's texts into the fields, undoably (Back), as the window does.

    Nothing is kept for Back when the fields already say it (e.g. Zoom out
    from 1600 to today). The axis limits go into the fields of the chart's
    own nation (``key``); the dates are the same for every chart.
    """
    nation = next((nation for nation in NATIONS if nation.key == key), None)
    own = {option.name for option in NATION_OPTIONS}
    updates = {nation_choice(nation, option_of(name)) if nation and name in own else name: text for name, text in updates.items()}
    payloads, flags = _snapshot()
    if all(payloads.get(name, "") == text for name, text in updates.items()):
        return
    _remember_view()
    since = _since_drawn()
    # A limit whose "All" is ticked goes into every nation's field (batch 18.2).
    for name, text in {**updates, **limit_copies(updates, flags)}.items():
        since.note(name, payloads.get(name, ""), text)
        st.session_state[_VALUE + name] = text


@dataclass
class _SinceDrawn:
    """What a visitor has asked for since the drawing in sight was asked for (batch 59.2); a new one begins another.

    ``written``: by field, the values it has had since, and the last one put in
    it, by a gesture, by Back, Unzoom or Reset, or by hand. ``limits``: by
    chart, the limits a pan or a box asked for, by field, and its axes so pinned.
    """

    config: PlotConfig | None  # the drawing's own; the same in every run while its charts come in, tab by tab, though not one object
    written: dict[str, tuple[frozenset[str], str]] = field(default_factory=dict)
    limits: dict[str, tuple[dict[str, str], ChartGeometry]] = field(default_factory=dict)
    changed: set[str] = field(default_factory=set)  # the fields Streamlit says were changed by hand in this run (``_field_changed``)

    def note(self, name: str, before: str, text: str) -> None:
        """Record ``text``, put in field ``name``, which held ``before`` as the browser has it. What was put there last counts as one it
        had, too: after a pan and Back the browser may say the pan's, which Back was sent without."""
        earlier, last = self.written.get(name, (frozenset(), before))
        self.written[name] = (earlier | {before, last}, text)


def _since_drawn() -> _SinceDrawn:
    """The record of the drawing in sight, begun now if there is none."""
    drawing: Drawing | None = st.session_state.get(_DRAWING)
    config = drawing.config if drawing is not None else None
    since: _SinceDrawn | None = st.session_state.get(_SINCE_DRAWN)
    if since is None or since.config != config:
        since = st.session_state[_SINCE_DRAWN] = _SinceDrawn(config)
    return since


def _keep_what_was_typed() -> None:
    """Take what a visitor has typed over what a gesture wrote for the last word, though the field had that value before: at a run's start, no gesture having come with it."""
    since = _since_drawn()
    for name in since.changed & since.written.keys():
        text = st.session_state.get(_VALUE + name, "")
        since.note(name, text, text)
    since.changed.clear()


def _fields_as_asked() -> None:
    """Put back what was last written in a field, where the browser hadn't yet heard of it as it sent this gesture (batch 59.2).

    With each gesture the browser sends every field as it has it. On a busy
    server that is still as it was before the last gesture, seconds after it,
    and would undo it: a second pan then began from the first one's place. So
    a field holding a value it had since the drawing in sight, but for the last
    one put in it, is given that one. Forgotten with the next drawing, whose run
    has told the browser.
    """
    since = _since_drawn()
    since.changed.clear()  # Streamlit takes such a value for one typed
    for name, (earlier, last) in since.written.items():
        if st.session_state.get(_VALUE + name, "") in earlier - {last}:
            st.session_state[_VALUE + name] = last


def _as_shown_here(config: PlotConfig) -> PlotConfig:
    """``config`` at the size this page draws it: for a narrow screen, and no larger than its server gives so many charts."""
    config = for_screen(config, bool(st.session_state.get(_NARROW)))
    return config.for_page(sum(bool(getattr(config, chart.show_field)) for chart in CHARTS))


def _asked_since(drawing: Drawing) -> PlotConfig | None:
    """The choices as the controls have them now, where the charts in sight aren't of them: what is being drawn. None where they are, or can't be read."""
    payloads, flags = _snapshot()
    try:
        asked = _as_shown_here(config_from_choices(drawn_payloads(payloads, flags), flags))
    except ValueError:
        return None
    return None if asked.same_chart(drawing.config) else asked


def _awaited(drawing: Drawing, key: str, asked: PlotConfig | None) -> ChartGeometry:
    """Where ``key``'s chart will have its dates and limits once what is ``asked`` for is drawn: a pan or a turn made meanwhile adds to the one before, as in the window (batch 59.2)."""
    geometry = drawing.geometry[key]
    if asked is None:
        return geometry
    texts, pinned = _since_drawn().limits.get(key, ({}, geometry))
    if all(st.session_state.get(_VALUE + name, "") == text for name, text in texts.items()):
        geometry = pinned_since(geometry, pinned, texts)
    return awaited(geometry, asked.start, asked.end)


def _gesture_applied(drawing: Drawing, key: str, asked: PlotConfig | None, updates: dict[str, str], pinned: Callable[[dict[str, str]], ChartGeometry]) -> None:
    """Write a box's or a pan's texts: the dates alone where the chart being drawn measures something else than the one in sight; its limits kept for the next (``_awaited``)."""
    if asked is not None and not same_measures(drawing.config.for_nation(key), asked.for_nation(key)):
        updates = dates_alone(updates)
    if not updates:
        return
    nation = next((nation for nation in NATIONS if nation.key == key), None)
    limits = {nation_choice(nation, option_of(name)): text for name, text in updates.items() if name not in dates_alone(updates)} if nation else {}
    if limits:
        _since_drawn().limits[key] = (limits, pinned(updates))
    _apply_view(updates, key)


def _box_dragged(key: str) -> None:
    """A box was dragged on ``key``'s chart: zoom to it, by the window's rules (``frontend.zoom_updates``)."""
    drawing: Drawing | None = st.session_state.get(_DRAWING)
    if drawing is None or drawing.geometry.get(key) is None:
        return
    box = (st.session_state.get(drawing.chart_key(key)) or {}).get("box")
    if not box:
        return
    _fields_as_asked()
    width, height = _png_size(drawing.pngs[key])
    geometry, top, bottom = drawing.geometry[key], box["y0"] * height, box["y1"] * height
    updates = zoom_updates(geometry, drawing.drawn.for_nation(key) if drawing.drawn is not None else None, box["x0"] * width, top, box["x1"] * width, bottom)
    _gesture_applied(drawing, key, _asked_since(drawing), updates, lambda kept: limits_at(geometry, kept, top, bottom))


def _wheel_zoom(drawing: Drawing, key: str, wheel: object) -> dict[str, str] | None:
    """Return the Start and End texts for a turn of the wheel over ``key``'s chart, or None for a turn that is no turn.

    The page's script sends the notches (positive away from the person) and
    the pointer's place as a fraction of the picture's width. They come from
    the browser, so a turn that is not two numbers, or none, is ignored, the
    place is kept to the picture and the notches to ``_WHEEL_MAX_NOTCHES``
    either way; then the window's rule (``frontend.scale_dates_updates``).
    """
    try:
        notches, x = float(wheel["notches"]), float(wheel["x"])
    except (TypeError, KeyError, ValueError):
        return None
    if not (math.isfinite(notches) and math.isfinite(x)) or notches == 0:
        return None
    notches = min(max(notches, -_WHEEL_MAX_NOTCHES), _WHEEL_MAX_NOTCHES)
    width, _height = _png_size(drawing.pngs[key])
    return scale_dates_updates(drawing.geometry[key], WHEEL_ZOOM_FACTOR ** notches, min(max(x, 0.0), 1.0) * width)


def _wheel_turned(key: str) -> None:
    """The wheel was turned over ``key``'s chart and is still: zoom the dates about the pointer, as the window does (batch 24.7)."""
    drawing: Drawing | None = st.session_state.get(_DRAWING)
    if drawing is None or drawing.geometry.get(key) is None:
        return
    _fields_as_asked()
    drawing = replace(drawing, geometry={**drawing.geometry, key: _awaited(drawing, key, _asked_since(drawing))})
    updates = _wheel_zoom(drawing, key, (st.session_state.get(drawing.chart_key(key)) or {}).get("wheel"))
    if updates:
        _apply_view(updates)


def _pan_view(drawing: Drawing, key: str, pan: object) -> dict[str, str] | None:
    """Return the fields' texts for a pan of ``key``'s chart, or None for one that is no pan (35.4, by the window's rule, ``frontend.pan_updates``).

    The page's script sends how far the pointer moved, as fractions of the
    picture's width and height. They come from the browser, so anything but
    two finite numbers within about the picture is ignored, as a wheel's turn is.
    """
    try:
        dx, dy = float(pan["dx"]), float(pan["dy"])
    except (TypeError, KeyError, ValueError):
        return None
    if not (math.isfinite(dx) and math.isfinite(dy)) or abs(dx) > _PAN_MAX_FRACTION or abs(dy) > _PAN_MAX_FRACTION:
        return None
    width, height = _png_size(drawing.pngs[key])
    return pan_updates(drawing.geometry[key], drawing.drawn.for_nation(key) if drawing.drawn is not None else None, dx * width, dy * height)


def _panned(key: str) -> None:
    """``key``'s chart was dragged with the right or middle button: pan it, as the window does (35.4)."""
    drawing: Drawing | None = st.session_state.get(_DRAWING)
    if drawing is None or drawing.geometry.get(key) is None:
        return
    _fields_as_asked()
    asked = _asked_since(drawing)
    geometry, pan = _awaited(drawing, key, asked), (st.session_state.get(drawing.chart_key(key)) or {}).get("pan")
    updates = _pan_view(replace(drawing, geometry={**drawing.geometry, key: geometry}), key, pan)
    if updates:
        down = float(pan["dy"]) * _png_size(drawing.pngs[key])[1]
        _gesture_applied(drawing, key, asked, updates, lambda kept: limits_at(geometry, kept, geometry.box[1] - down, geometry.box[3] - down))


def _move_dates(shift: float, scale: float) -> None:
    """Move or rescale the dates drawn (``frontend.move_dates_updates``): the buttons over the charts."""
    drawing: Drawing | None = st.session_state.get(_DRAWING)
    if drawing is not None and drawing.drawn is not None:
        _apply_view(move_dates_updates(drawing.drawn.start, drawing.drawn.end, shift=shift, scale=scale))


def _back() -> None:
    history = st.session_state.get(_HISTORY)
    if history:
        choices, lock = history.pop()
        _load_choices(choices)
        if lock is not None:
            _set_lock(lock)


def _unzoom() -> None:
    """Return to the charts before the first zoom or move since the last Reset: one more step, so Back returns to the zoom."""
    if not _unzoomed():
        history = st.session_state[_HISTORY]
        first = history[unzoom_target(history)][0]
        _remember_view()
        _load_choices(first)


# ---------------------------------------------------------------------------
# The controls
# ---------------------------------------------------------------------------


# A code span in Markdown: its text is shown as it is, a dollar sign too.
_CODE_SPAN = re.compile(r"(`[^`]*`)")


def dollars_shown(markdown: str) -> str:
    """Return ``markdown`` with each dollar sign outside a code span escaped, so Streamlit shows it as one.

    Streamlit's Markdown takes the text between two dollar signs for a
    formula (LaTeX): "C$ for Canada, $ for the U.S." showed "for Canada,"
    in italics, and the levels' page "$480 million ... about $" likewise,
    the dollar signs gone (found 2026-10-29, batch 29.3). A help text is
    written once for the window, which renders it with its own subset
    (``frontend.help_blocks``) and takes "$" as it is, and for the page,
    so the page escapes it here. Inside a code span a backslash would show,
    and no formula is read there, so those are left alone.
    """
    return "".join(part if _CODE_SPAN.fullmatch(part) else part.replace("$", "\\$") for part in _CODE_SPAN.split(markdown))


def _help(option: Option, extra: str = "", key: str | None = None) -> str:
    """The option's help, as the window's ⓘ panel: one paragraph per line (Markdown), then why it is greyed and More.

    Batch 29.1 (decision 76): the "?" stays live while its control is
    greyed (measured 2026-10-27), so its tip says why the control is greyed
    now (``frontend.greyed_reasons``, judged as the controls are laid out),
    and ends with a link to the option's topic where it has one, opened
    alone in a new tab (``_show_help``). ``key`` names a nation's own control
    ("us:max"), else the option's: a nation's adds its own lines and More
    opens the topic at its section (batch 50.3, ``frontend.option_help_lines``).
    Its dollar signs are shown as such (``dollars_shown``): Top's help names "US$ C$".
    """
    reason = st.session_state.get(_REASONS, {}).get(key or option.name, "")
    more = f"[More]({help_address(option.topic, more_section(option.topic, key, option))})" if option.topic else ""
    lines = option_help_lines(option, key, markdown=True)
    return dollars_shown("\n\n".join(line for line in (*lines, extra, greyed_line(reason), more) if line))


def _line_help(text: str, topic: str, key: str | None = None) -> str:
    """The help of a line under the charts (``frontend.COMMAND_LINE_HELP``, ``WEB_PAGE_HELP``), as a control's: its text, then More.

    The limits' heading in a nation's section too (``key`` "us:limits"), with the nation's own lines and More at its
    section (batch 50.3).
    """
    lines = topic_help_lines(text, topic, key, markdown=True)
    return dollars_shown("\n\n".join((*lines, f"[More]({help_address(topic, more_section(topic, key))})")))


def _now(key: str, blank: object = False) -> object:
    """A control's value now, given to it as its default (``value=``), so a box drawn late shows it (2026-11-03).

    Streamlit sends a value set from code only in the run that set it; a
    control drawn after a later run's arrives (on Community Cloud the boxes'
    code loads after the first drawing's layout pass, measured live) mounts
    from that run's description, its default and no value: unticked, a
    field blank, while the server holds the visit's settings, and the
    browser's next request then sent those defaults back. With its value as
    its default it shows the server's. A widget's identity here is its key
    alone (``key_as_main_identity``), so the default changing changes no
    widget; Streamlit takes session state's value over it, and only logs a
    line, turned off in ``.streamlit/config.toml``, where code set the key
    in the same run.
    """
    return st.session_state.get(key, blank)


def _flag_control(where, option: Option) -> None:
    callbacks = {
        "country": _country_changed, "units": _measure_changed, "curves": _curve_changed, "extra": _right_side_kept,
        "compare": _compare_changed,
    }
    callback = callbacks.get(option.group)
    where.checkbox(
        _italicised(option.label),
        value=bool(_now(_FLAG + option.name)),
        key=_FLAG + option.name,
        help=_help(option),
        on_change=callback,
        args=(option.name,) if callback else None,
        # What has no effect is greyed, its tick kept (frontend.idle_choices):
        # GDP under -r, where it is the divisor; % of GDP, Per capita and the
        # regression segments with no curve to act on; the automatic refresh
        # where it can bring nothing new.
        disabled=option.name in _idle(),
    )


def _idle() -> frozenset[str]:
    """The options greyed out for the controls' state now (``frontend.idle_choices``), as in the window.

    Judged once as the sidebar is laid out (``_controls``): the automatic
    refresh's rule builds the choices' config (batch 11.3).
    """
    idle = st.session_state.get(_IDLE)
    return idle_choices(*_snapshot()) if idle is None else idle


def _field_changed(key: str) -> None:
    """Record a field changed by hand, last (``_CHANGED``)."""
    changed = [other for other in st.session_state.get(_CHANGED, []) if other != key]
    st.session_state[_CHANGED] = [*changed, key]
    _since_drawn().changed.add(key)


def _field_typed(key: str) -> None:
    """A text field changed by hand (Enter, or the box left): a number typed without its 0 gets it, then it is recorded.

    ".3" becomes "0.3" in the box, and so in the address and the command
    line (Terry, 2026-10-13, batch 15.5; ``frontend.with_leading_zero``).
    """
    st.session_state[_VALUE + key] = with_leading_zero(st.session_state.get(_VALUE + key, ""))
    _field_changed(key)
    # A limit whose "All" is ticked goes into every nation's box (batch 18.2);
    # a blank unticks it instead, when the page settles (``_settle_all_ticks``).
    # A text box reports only on Enter or when left, as decision 47 asks.
    payloads, flags = _snapshot()
    for other, text in limit_copies({key: payloads[key]}, flags).items():
        st.session_state[_VALUE + other] = text


def _all_changed(key: str) -> None:
    """The "All" box beside ``key``'s limit field ticked or unticked: the same in every nation's section (batch 18.2).

    Ticked, the field's value goes into every other nation's field of the
    limit (``frontend.limit_copies``); unticked, each keeps its value, as in
    the window (``gui._all_ticked``).
    """
    ticked = bool(st.session_state.get(_ALL + key, False))
    _set_all_ticks({option_of(key).name: ticked})
    payloads, flags = _snapshot()
    for other, text in limit_copies({key: payloads[key]}, flags).items():
        st.session_state[_VALUE + other] = text


def _settle_all_ticks() -> None:
    """Untick the "All" ticks whose rule no longer holds (``frontend.settled_all_ticks``), before the controls are laid out.

    One nation ticked, a field blanked (the page has only what a field
    reported on Enter or when left), Top and Bottom out of % of GDP.
    """
    payloads, flags = _snapshot()
    _set_all_ticks({name: settled_all_ticks(payloads, flags)[all_tick(name)] for name in LIMITS})


def _red_if_wrong(label: str, wrong: bool) -> str:
    """A field's label, red while the field is in the wrong (Streamlit cannot colour the text in a box)."""
    return f":red[{label}]" if wrong else label


def _value_control(where, option: Option, key: str | None = None, label: str | None = None, width: int | str = "stretch") -> None:
    """A text field; ``key`` names a nation's own field ("us:max"), else the option's name.

    Blank, it shows the value in effect in grey (the placeholder): the
    last drawing's (``_HINTS``), or before any drawing what blank means.
    ``label`` replaces the option's label (a margin's "margin (pts)" beside
    its term's box). Greyed while its flag is off, while it has no curve to
    act on, and a nation's margin while its chart draws not its term, the
    prime rate (``frontend.idle_nation_keys``), as in the window.
    """
    key = key or option.name
    flag_off = option.turns_on is not None and not st.session_state.get(_FLAG + option.turns_on, False)
    where.text_input(
        _red_if_wrong(option.label if label is None else label, key in st.session_state.get(_WRONG, {})),
        value=str(_now(_VALUE + key, "")),
        key=_VALUE + key,
        on_change=_field_typed,
        args=(key,),
        help=_help(option, "Blank = default (shown in grey).", key),
        placeholder=st.session_state.get(_HINTS, {}).get(key) or _placeholder(option.name),
        disabled=flag_off or (option.name in _idle() and not own_axis(key, _snapshot()[1])) or key in idle_nation_keys(*_snapshot()),
        width=width,
    )


def _field_date(option: Option) -> datetime.date | None:
    """The date a date field names now, for its calendar; None if blank, unreadable or outside the calendar's range."""
    text = st.session_state.get(_VALUE + option.name, "").strip()
    try:
        date = parse_date_spec(text, kind=option.name).date() if text else None
    except ValueError:
        return None
    return date if date is not None and _CALENDAR_FIRST <= date <= _CALENDAR_LAST else None


def _date_picked(name: str) -> None:
    """A day was picked in a field's calendar: write it in the field (a cleared calendar changes nothing)."""
    picked = st.session_state.get(_CALENDAR + name)
    if picked is not None:
        st.session_state[_VALUE + name] = f"{picked:%Y-%m-%d}"
        _field_changed(name)


def _date_blanked(name: str) -> None:
    st.session_state[_VALUE + name] = ""
    _field_changed(name)


def _date_control(where, option: Option) -> None:
    """A date field with a calendar button beside it, as in the window.

    Picking a day writes ``YYYY-MM-DD`` in the field, which stays the single
    source of truth (typing ``YYYY`` or ``YYYY-MM`` still works); "Blank"
    empties it, meaning the option's default (today for the end; for the
    start, ``config.DEFAULT_START_FLOOR`` or the first date on which every
    chosen curve has data, if later). The
    calendar opens at the field's date: it is set from the field on every
    run, before it is drawn.
    """
    # One row that never wraps (st.columns would put the button under the
    # field on a phone); the field takes the room the button leaves. Its
    # width is a date's and the button's, so two such rows share a line
    # only when both fit (``_controls``).
    row = where.container(horizontal=True, wrap=False, vertical_alignment="bottom", width=_DATE_ROW_PX)
    _value_control(row, option)
    with row.popover("📅", help="Pick a date from a calendar"):
        st.session_state[_CALENDAR + option.name] = _field_date(option)
        st.date_input(
            option.label,
            key=_CALENDAR + option.name,
            min_value=_CALENDAR_FIRST,
            max_value=_CALENDAR_LAST,
            format="YYYY-MM-DD",
            on_change=_date_picked,
            args=(option.name,),
        )
        st.button(
            "Blank (default)",
            key=f"blank:{option.name}",
            on_click=_date_blanked,
            args=(option.name,),
            help=_placeholder(option.name).capitalize() + " when blank.",
            # Greyed while the field is blank already, where it would do nothing (batch 28.1).
            disabled=not st.session_state.get(_VALUE + option.name, "").strip(),
        )


def _pixels(text: str) -> int | None:
    text = text.strip()
    return int(text) if text.isdigit() and int(text) > 0 else None


def _remember_ratio() -> None:
    """Take the boxes' shape as the one the lock keeps (width / height), if both are numbers."""
    width = _pixels(st.session_state.get(_SIZE + "width", ""))
    height = _pixels(st.session_state.get(_SIZE + "height", ""))
    if width and height:
        st.session_state[_SIZE + "ratio"] = width / height


def _size_boxes_from_text(name: str) -> None:
    """Show a ``WxH`` text set from elsewhere (the address, Back, Reset) in the boxes, and take its shape.

    As in the window: one dimension alone means 4:3 on the command line, so
    the other box shows the size that implies.
    """
    text = st.session_state.get(_VALUE + name, "").strip().lower()
    width, height = (part.strip() for part in text.split("x", 1)) if "x" in text else (text, "")
    if width.isdigit() and not height:
        height = str(round(int(width) * 3 / 4))
    elif height.isdigit() and not width:
        width = str(round(int(height) * 4 / 3))
    st.session_state[_SIZE + "width"] = width
    st.session_state[_SIZE + "height"] = height
    _remember_ratio()


def _size_box_changed(name: str, which: str) -> None:
    """A Size box changed: with the lock on, set the other from the kept shape; then write the ``WxH`` text."""
    state = st.session_state
    ratio = state.get(_SIZE + "ratio")
    if state.get(_SIZE + "lock", True) and ratio:
        other = "height" if which == "width" else "width"
        value = _pixels(state[_SIZE + which])
        if value is not None:
            state[_SIZE + other] = str(max(1, round(value / ratio if which == "width" else value * ratio)))
        elif not state[_SIZE + which].strip():
            state[_SIZE + other] = ""
    else:
        _remember_ratio()
    width, height = state[_SIZE + "width"].strip(), state[_SIZE + "height"].strip()
    state[_VALUE + name] = f"{width}x{height}" if width and height else width or (f"x{height}" if height else "")
    _field_changed(name)


def _size_lock_changed() -> None:
    # Ticking the lock keeps the shape the boxes have now.
    if st.session_state[_SIZE + "lock"]:
        _remember_ratio()


def _size_control(where, option: Option) -> None:
    """Width and height boxes and a "Preserve aspect ratio" lock, as in the window (``gui._SizeEditor``).

    Terry, 2026-09-30: "if you have a chart shape you like, and have saved to
    PNG, but you need an upscaled or downscaled version of it, you can just
    change one number and the other automatically adjusts." The option's own
    ``WxH`` text (``_VALUE`` + name, the command-line form) stays the single
    source of truth for drawing, the address, Back and Reset; the boxes are a
    view of it and write it back. With the lock on (the default), changing
    one box sets the other from the shape the pair had when the lock was
    ticked or the size was loaded, so repeated edits do not drift; with it
    off, each box changes alone. A blank box with the other filled keeps the
    command line's meaning: 4:3 from the one given.
    """
    st.session_state.setdefault(_SIZE + "lock", True)
    tip = _help(option, "Width and height in pixels. Blank = default.")
    row = where.container(horizontal=True, wrap=False)
    wrong = st.session_state.get(_WRONG, {})
    # Which box is wrong, red alone (Terry, 2026-10-12: he was not sure at once which was).
    faults = size_boxes_at_fault(st.session_state.get(_VALUE + option.name, "")) if option.name in wrong else (False, False)
    for which, placeholder, fault in zip(("width", "height"), size_text(_settings_text()).split("x"), faults):
        row.text_input(
            _red_if_wrong(f"{which.capitalize()} (px)", fault),
            value=str(_now(_SIZE + which, "")),
            key=_SIZE + which,
            help=tip,
            placeholder=placeholder,
            on_change=_size_box_changed,
            args=(option.name, which),
        )
    where.checkbox(
        "Preserve aspect ratio",
        value=bool(_now(_SIZE + "lock", True)),
        key=_SIZE + "lock",
        on_change=_size_lock_changed,
        help="When ticked, changing one box changes the other to keep the current shape.",
    )


def _levels_control(where, option: Option, nation: Nation) -> None:
    """A nation's "Debt and interest by level" ("By level" before batch 50.1) over its boxes, named for its governments, as many to a row as fit.

    Batch 10.5 (Terry, 2026-10-13): in each nation's section, its own boxes
    (``Nation.level_boxes``), where the column had one control for every
    chart. A row that wraps, as the nations' and the rates' (``_controls``;
    the window's rule, Terry, 2026-10-14, batch 15.2).
    """
    where.markdown(f"**{option.label}**", help=_help(option, "None ticked = debt and interest in total.", nation_choice(nation, option)))
    idle = option.name in _idle()  # greyed without debt or interest, as in the window
    row = where.container(horizontal=True, wrap=True)
    for letter, caption in nation.level_boxes:
        level = _LEVEL + nation.key + ":" + letter
        row.checkbox(caption, value=bool(_now(level)), key=level, disabled=idle)


def _choices_control(where, option: Option, nation: Nation | None = None, block: str | None = None) -> None:
    """A list option as tick boxes (``Option.choices``): a row of boxes per row offered, with its caption.

    One that belongs to a flag (mortgage terms, spreads) is greyed while
    the flag is off, as its field was, the yield terms while the yields are
    off (``frontend.idle_controls``, batch 28.1), and the UK's aggregate
    debts while none is drawn (``frontend.idle_nation_keys``). A nation's own list has its label
    always, and only the boxes its chart can draw (``frontend.choice_rows``).
    The boxes of a row flow, wrapping when the sidebar is narrow, and the
    help is on the list's label alone: a column per box, each with its "?",
    left no room for the text at the sidebar's narrow default width
    (2026-10-13: Canada's yield terms showed only their "?", the spreads
    "10…"). One with no label, under its flag ("Seas. adj.", batch 13.4),
    has it on the last box of its first row, as the window's ⓘ ends that
    row: else it had none, and no reason while greyed. ``block``: the block of
    the column it is in, where some of its boxes stand in one of their own
    (``Option.choices_apart``, 56.1): those alone there, the others alone here.
    """
    key = nation_choice(nation, option) if nation else option.name
    disabled = option.turns_on is not None and not _flag_in_force(option.turns_on)
    disabled = disabled or option.name in _idle() or key in idle_nation_keys(*_snapshot())
    labelled = option.turns_on is None or nation is not None
    if labelled:
        where.markdown(f"**{option.label}**", help=_help(option, key=key))
    others = st.session_state.get(_CHOICE_OTHERS + key, [])
    rows = [row for row in choice_rows(option, "", nation, block)]
    apart = block is not None and block == option.apart_in
    if others and not apart:
        rows.append(("other", [(value, value.replace("-", "–")) for value in others]))
    # Gold's and silver's under Base nation, the exchange rates' alone (54.13).
    items_idle = base_items_idle_reasons(*_snapshot()) if option.name == "base-nation" else {}
    # The first row with boxes, whose last box carries the help of a list with no label: a heading has none (batch 26.2).
    first = next((number for number, (_caption, boxes) in enumerate(rows) if boxes), 0)
    for number, (caption, boxes) in enumerate(rows):
        if caption:
            # In the text's own colour, as a list's label is (batch 50.1): Streamlit's caption is grey, and "real"
            # read as a control turned off (Terry, 2026-11-26, decision 189).
            where.markdown(caption)
        if not boxes:  # a heading over the rows after it (batch 26.2, ``options._COMPARE_CHOICES``)
            continue
        # A nation's box of a term drawn plus a margin has the margin's field
        # beside it (batch 9.4, the prime rate's), as in the window.
        margins = margin_options() if nation is not None and option.fields == ("mortgage_terms",) else {}
        margin = next((margins[value] for value, _text in boxes if value in margins), None)
        row = where.container(horizontal=True, wrap=True, vertical_alignment="bottom" if margin else "top")
        for position, (value, text) in enumerate(boxes):
            row.checkbox(
                _italicised(text),
                value=bool(_now(_CHOICE + key + ":" + value)),
                key=_CHOICE + key + ":" + value,
                disabled=disabled or value in items_idle,
                on_change=_choice_changed,
                args=(key, value),
                help=_help(option, key=block if apart else key)
                if not labelled and number == first and position == len(boxes) - 1 and (apart or option.name not in HELP_ON_ITS_FLAG)
                else None,
            )
        if margin:
            _value_control(row, margin, key=nation_choice(nation, margin), label="margin (pts)", width=_MARGIN_FIELD_PX)


def _field_hints() -> dict[str, str]:
    """The grey values from the last drawing that succeeded (``frontend.field_hints``), as the window shows them."""
    drawing: Drawing | None = st.session_state.get(_DRAWING)
    if drawing is None or drawing.drawn is None:
        return field_hints(None, {})
    return field_hints(drawing.drawn, drawing.geometry)


def _controls() -> None:
    """The sidebar: two buttons, then the column's blocks (``frontend.control_blocks``), all from the table.

    In the window's order (Terry, 2026-10-08, batch 7). A block with no
    title (the regression segments; the line labels with the latest data)
    is set off by a line alone.
    """
    bar = st.sidebar
    bar.caption(version_text())  # the version, small and grey at the top left (batch 11.7)
    buttons = bar.columns(2)
    # One button, as in the window (Terry, 2026-10-08: "Refresh", meaning
    # reload data): a drawing after a change of the controls is automatic.
    buttons[0].button("Refresh", on_click=_force_redraw, help=REFRESH_HELP, width="stretch")
    # Greyed at the defaults, the size lock ticked among them, where it would do nothing (batch 28.1).
    at_reset = reset_changes_nothing(_snapshot()) and st.session_state.get(_SIZE + "lock", True)
    buttons[1].button("Reset", on_click=_reset, help=RESET_HELP, width="stretch", disabled=at_reset)
    # The program's own rules (batch 55), a view of this visit in place of the charts, and the way back.
    if st.session_state.get(_SETTINGS_OPEN):
        bar.button(web_settings.BACK_LABEL, key="settings:back in the sidebar", on_click=_show_settings, args=(False,), width="stretch")
    else:
        bar.button(button_label(_settings_text()), key="settings", on_click=_show_settings, args=(True,), help=_line_help(SETTINGS_HELP, SETTINGS_TOPIC),
                   width="stretch")
    # Changing them draws nothing: they govern only the cookie (batches 24.6 and 55.3).
    row = bar.container(horizontal=True, wrap=True, vertical_alignment="center", gap="small")
    row.markdown(f":small[{REMEMBER_TITLE}]", width="content")  # the size of the boxes' own words
    for key, label, tip in zip(_REMEMBER, REMEMBER_LABELS, REMEMBER_HELPS):
        row.checkbox(label, value=bool(_now(key, True)), key=key, help=tip, width="content")
    bar.caption(_REMEMBER_LINE)
    st.session_state[_HINTS] = _field_hints()
    _settle_all_ticks()  # before the "All" boxes are laid out, which fixes their state for this run
    _settle_master_boxes()  # likewise the master currency's (batch 30.2)
    st.session_state[_IDLE] = idle_choices(*_snapshot())
    every = _snapshot()
    st.session_state[_REASONS] = greyed_reasons([*every[0], *every[1], *APART], *every)
    front = _tab_in_front()
    for key, title, members in control_blocks():
        if not block_shown(key, front):
            # Left out for the tab in front (batch 26.2), its values kept.
            _keep_block(members)
            continue
        where = bar
        if key in SELECT_BLOCKS:
            where = _behind_button(bar, key, title or "")
        elif title:
            bar.subheader(title, divider="gray")
        else:
            bar.divider()
        # A value that belongs to a flag goes right under it (the tolerance
        # under "Regression segments"), as on the window's row; where the flag
        # is in another block (the comparison's measure, its box under Country
        # selection since batch 26.2), its boxes stand alone.
        names = {option.name for option in members}
        attached = {
            option.turns_on: option for option in members if option.kind is Kind.VALUE and option.turns_on in names
        }
        values = [option for option in members if option.kind is Kind.VALUE and option not in attached.values()]
        flags = [option for option in members if option.kind is not Kind.VALUE]
        # A box on another's line (54.3's page layout: "Base = total of tab nations" beside "Base nation", above the
        # base's list, as in the window): laid out with that box, where it is in the block.
        hosts = {option.name for option in flags}
        beside = {name: [option for option in flags if ON_ITS_LINE.get(option.name) == name] for name in hosts}
        flags = [option for option in flags if ON_ITS_LINE.get(option.name) not in hosts]
        # Every block's boxes as many to a row as fit, as in the window
        # (Terry, 2026-10-08): two at the sidebar's default width, more when
        # it is dragged wider, one on a phone; each row filled before the
        # next, so four may go three and one (Terry, 2026-10-14, batch 15.2).
        # A row that wraps, each box as wide as its text: fixed columns cut
        # "United States" to "United Sta…" there. Until batch 47.1 only the
        # nations, the measure and the rates flowed, and only with no list or
        # field under a flag (Terry, 2026-11-17: "the “Curve selection” block
        # of tick boxes always seems to be a single column, unlike the window
        # which spreads them over multiple columns if the sidebar width
        # allows"). A flag with a list or a field of its own (the balance of
        # payments' pair, "Seas. adj.", the base nation's boxes; the
        # regression tolerance, the refresh interval) is one cell of the flow,
        # the flag on top and its own control under it, indented as the
        # window indents a list ("so they are portrayed as sub-choices"): the
        # window's list takes a row of its own under the block's first column
        # (gui._Flow), which on the page left it under another box.
        row = where.container(horizontal=True, wrap=True) if flags else None
        for option in flags:
            if option.name in ON_A_ROW_OF_ITS_OWN:
                _flag_control(where, option)
                continue
            value = attached.get(option.name)
            if value is None and not beside[option.name]:
                _flag_control(row, option)
                continue
            cell = row.container(width="content", gap=None)
            line = cell.container(horizontal=True, wrap=True) if beside[option.name] else cell
            _flag_control(line, option)
            for other in beside[option.name]:
                _flag_control(line, other)
            if value is None:
                continue
            under = cell.container(key=_INDENT_KEY + value.name, gap=None)
            if value.editor == "choices":
                _choices_control(under, value, block=key)
            else:
                _value_control(under, value, width=_FLAG_FIELD_PX)
        # Start and End side by side when the sidebar is wide enough for
        # both to show a whole date, else one under the other (two columns
        # of the default sidebar left "2000-01-01" showing "200"); other text
        # fields two to a row (Max and Min, Top and Bottom).
        dates = [option for option in values if option.editor == "date"]
        row = where.container(horizontal=True, wrap=True) if dates else None
        for option in dates:
            _date_control(row, option)
        paired = [option for option in values if option.editor not in ("date", "levels", "size", "choices")]
        for index in range(0, len(paired), 2):
            for column, option in zip(where.columns(2), paired[index:index + 2]):
                _value_control(column, option)
        for option in values:
            if option.editor == "choices":
                _choices_control(where, option, block=key)
            elif option.editor == "size":
                _size_control(where, option)
    # Only a ticked nation's section, as the window shows a tab only for a
    # ticked nation (batch 28.1). Terry, 2026-10-26: "remove the national
    # sub-panel from the interface completely, if the box isn't ticked, as
    # eventually there will be many national tick-boxes, and it is annoying
    # to have to scroll through them all looking for the one you want". An
    # unticked nation keeps its values for when it is ticked again.
    flags = _snapshot()[1]
    boxes = {key: name for name, key in nation_boxes().items()}
    for nation in NATIONS:
        if flags.get(boxes[nation.key], False):
            _nation_controls(bar, nation)
        else:
            _keep_section(nation)


def _flag_in_force(name: str) -> bool:
    """Whether box ``name`` is ticked as the charts go by it (``_snapshot``)."""
    if st.session_state.get(_HELD):
        return bool(_snapshot()[1].get(name, False))
    return bool(st.session_state.get(_FLAG + name, False))


def _tab_in_front() -> str | None:
    """The chart whose tab is in front, by key, as the sidebar is laid out (batch 26.2); None before any is shown.

    The tab the page keeps (``_TAB``, its title), unless a chart ticked by
    hand is to take the front once drawn (``_TICKED``, batch 17.4), as
    "Compare the nations" does; the comparison's tab is not in front once
    its box is unticked.
    """
    for front in (st.session_state.get(_TICKED), _tab_kept()):
        if front is not None and (front != COMPARE_KEY or _flag_in_force("compare")):
            return front
    return None


def _behind_button(bar, key: str, title: str):
    """The title of block ``key`` with its button and how many of its boxes are ticked on one line; return where the boxes go, hidden until it is pressed (``frontend.SELECT_BLOCKS``, 13.2).

    The button is the browser's own (``_SELECT_HTML``) and the page's style hides the boxes while it isn't pressed: a
    button of Streamlit's runs the whole page again, 1.5 to 2.5 s a press on an idle page. So the boxes are laid out in every run,
    as they were, and Streamlit keeps their ticks; and which blocks are open is known to the browser alone, whose script
    opens those that were left open (56.8, ``_SIDEBAR_JS``).
    """
    block = bar.container(key=_BEHIND_KEY + key)
    head = block.container(key=_RULED_HEAD_KEY + key, horizontal=True, vertical_alignment="center", gap="xsmall")
    head.subheader(title, width="content")
    head.html(_SELECT_HTML.format(title=title, key=key), width="content")
    ticked = boxes_ticked(key, _as_ticked())
    head.button(CLEAR_LABEL, key=_CLEAR_KEY + key, on_click=_clear_all, args=(key,), help=clear_tip(key), disabled=not ticked, width="content")
    # A tick and a number, where the window says "3 ticked": the words would take a second line at the sidebar's default width.
    if ticked:
        head.caption(f"✓ {ticked}", width="content")
    return block.container(key=_BOXES_KEY + key)


def _keep_block(members: list[Option]) -> None:
    """Keep the values of a block's controls through a run that does not lay it out (batch 26.2), as ``_keep_section`` keeps a nation's."""
    names = [option.name for option in members]
    exact = {prefix + name for name in names for prefix in (_FLAG, _VALUE, _CHOICE_OTHERS)}
    prefixes = tuple(_CHOICE + name + ":" for name in names)
    for key in [key for key in st.session_state if key in exact or key.startswith(prefixes)]:
        st.session_state[key] = st.session_state[key]


def _keep_section(nation: Nation) -> None:
    """Keep the values of ``nation``'s section through a run that does not lay it out (batch 28.1).

    Streamlit forgets a widget's value at the end of a run that does not lay
    the widget out; a value assigned to its own key first is kept (its
    documented way). Its terms' boxes, its levels, its limits, their "All"
    boxes and its margins: every key of the section, by its prefix.
    """
    prefixes = tuple(prefix + nation.key + ":" for prefix in (_VALUE, _CHOICE, _LEVEL, _ALL, _MASTER))
    for key in [key for key in st.session_state if key.startswith(prefixes)]:
        st.session_state[key] = st.session_state[key]


def _nation_controls(bar, nation: Nation) -> None:
    """A nation's own section (``frontend.NATION_OPTIONS``), as the panel under its tab in the window.

    Its yield terms, spreads, policy terms and mortgage terms (only those its
    chart can draw), the UK's aggregate debts (batch 10.4), its levels of
    government (batch 10.5), in the window's
    order (``frontend.panel_lists``), then its axis limits as in the window: the yield axis's Max above
    its Min, beside the right axis's Top above its Bottom (Terry, 2026-10-12;
    ``LIMIT_COLUMNS``), each field with its unit and its "All" box on its
    right (batch 18, ``_limit_control``). The master currency's box beside the heading, as in the window (batch 54.4),
    wrapping under it where the sidebar is too narrow; after the limits before.
    """
    head = bar.container(key=_RULED_HEAD_KEY + nation.key, horizontal=True, vertical_alignment="center")
    head.subheader(_italicised(f"{nation.name} only"), width="content")
    _master_control(head, nation)
    for option in panel_lists(nation):
        if option.editor == "levels":
            _levels_control(bar, option, nation)
        else:
            _choices_control(bar, option, nation)
    # Their heading, with its ⓘ, as in the window (batch 50.1; Terry, 2026-11-26, decision 189).
    bar.markdown(f"**{LIMITS_HEADING}**", help=_line_help(LIMITS_HELP, LIMITS_TOPIC, f"{nation.key}:{LIMITS_TOPIC}"))
    for row in zip(*LIMIT_COLUMNS):  # (max, top), then (min, bottom)
        for column, name in zip(bar.columns(2), row):
            _limit_control(column, nation, by_name(name))


def _master_box(nation: Nation) -> str:
    """The session key of ``nation``'s master currency box."""
    return _MASTER + nation.key + ":"


def _settle_master_boxes() -> None:
    """Tick each nation's master currency box where the one text names its currency (``frontend.master_ticked``), before the boxes are laid out."""
    payloads = _snapshot()[0]
    for nation in NATIONS:
        st.session_state[_master_box(nation)] = master_ticked(payloads, nation)


def _master_changed(nation: Nation) -> None:
    """``nation``'s master currency box ticked or unticked: its currency the master, or none; the other boxes follow at the next run (``_settle_master_boxes``)."""
    st.session_state[_VALUE + MASTER] = master_text(nation, bool(st.session_state.get(_master_box(nation), False)))


def _master_control(where, nation: Nation) -> None:
    """The master currency's box in ``nation``'s section, as in the window (batch 30.2): "Use CAD as the master currency".

    Every box shows the one text, so ticking one unticks the others
    (``frontend.master_text``); greyed while fewer than two nations are
    ticked, while % of GDP is in effect and while no chart draws an amount
    (``frontend.idle_controls``), keeping its tick.
    """
    where.checkbox(
        _italicised(master_label(nation)),
        value=bool(_now(_master_box(nation))),
        key=_master_box(nation),
        on_change=_master_changed,
        args=(nation,),
        help=_help(by_name(MASTER)),
        disabled=MASTER in _idle(),
    )


def _limit_control(where, nation: Nation, option: Option) -> None:
    """A nation's axis limit field, then right of it its unit and its "All" box, as in the window (batch 18).

    Terry, 2026-10-14: the unit symbol "immediately to the right" of the box
    (``frontend.limit_unit``: "%", the nation's currency, blank for % of
    GDP), then an "All" tick that copies the value to every nation's field
    and keeps them alike while ticked (``_all_changed``), greyed where it
    cannot be given (``frontend.all_tick_offered``). The three in a row
    aligned at the bottom, so the unit and the box sit level with the field.
    """
    key = nation_choice(nation, option)
    payloads, flags = _snapshot()
    unoffered = all_tick_reason(payloads, flags, key)  # "" while its "All" can be ticked (frontend.all_tick_offered)
    row = where.container(horizontal=True, vertical_alignment="bottom", gap="small")
    _value_control(row, option, key=key, width=_LIMIT_FIELD_PX)
    # Kept as wide as the widest symbol ("C$"), so the "All" boxes line up,
    # and raised from the row's bottom to the middle of the field: the
    # field's own element runs on below it (measured 2026-10-23, Streamlit
    # 1.64: the symbol's middle 15 px below the field's at 0.5rem). In an
    # HTML block, where Markdown takes no "$" for the start of a formula and
    # an escape would show.
    symbol = limit_unit(nation, option.name, flags) or "&nbsp;"
    row.markdown(f'<div style="padding-bottom: 1.4rem">{symbol}</div>', unsafe_allow_html=True, width=20)
    row.checkbox(
        "All",
        value=bool(_now(_ALL + key)),
        key=_ALL + key,
        on_change=_all_changed,
        args=(key,),
        disabled=bool(unoffered),
        help="\n\n".join(line for line in (
            f"This {option.label} for every nation's chart. Ticked, the value goes into every nation's field, and a value "
            "entered in any of them goes into the others; unticked, each keeps its own. Top and Bottom go with their "
            "currency (20t from the U.S. field as USD20t), each chart converting them at the rate of its end date. "
            "Greyed while the field is blank or only one nation is ticked.",
            greyed_line(unoffered),  # why it is greyed now (batch 29.1)
        ) if line),
    )


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------


@dataclass(eq=False)
class _Job:
    """One drawing asked for (batch 35.2): its wait, and, once its worker has ended, its Drawing.

    It stays in the visitor's session state until the Drawing is taken, so a
    new run of the page with the same chart goes back to waiting for it.
    """

    config: PlotConfig
    tokens: tuple[str, ...]
    wait: Wait
    stopped: threading.Event = field(default_factory=threading.Event)  # left behind (``leave_behind``): nothing kept
    done: threading.Event = field(default_factory=threading.Event)
    handed: dict[str, http.HandedOver] = field(default_factory=dict)  # the announcements this visitor's browser read
    drawing: Drawing | None = None
    failure: Exception | None = None  # what ``_draw`` did not expect, raised on the page as it was before batch 35.2
    # Since 54.39 (``redraw``):
    work: redraw.Plan | None = None  # the charts to be drawn, and those kept from ``previous``
    previous: Drawing | None = None
    front: str | None = None  # the tab in front, set by each run of the page, read by the worker before each chart
    front_ready: threading.Event = field(default_factory=threading.Event)  # that tab has its chart, others being drawn behind it
    so_far: Callable[[], Drawing] | None = None  # the drawing as it stands, once ``front_ready`` is set (``_draw``)
    laid_out: threading.Event | None = None  # set by the page once that chart is on it; None: no page to lay it out (the checks)
    moved_on: bool = False  # not the visit's first drawing
    session: str | None = None  # the visitor's, for the worker to see that the visit has ended
    holds_lock: bool = False  # ``_DRAWING_LOCK`` is this drawing's (``_turn``, ``_step_aside``)

    def leave_behind(self) -> None:
        """Stop the drawing: its choices have changed, or its visitor has gone. It ends before its next request or chart (batch 54.9; between charts alone until then)."""
        self.stopped.set()
        self.wait.leave_behind()


def _new_job(
    config: PlotConfig, tokens: tuple[str, ...], began: float | None = None, previous: Drawing | None = None, front: str | None = None
) -> _Job:
    """A drawing asked for, not yet in the line: its wait counts what is left of those ahead of it when it joins them.

    ``began``: when the wait line went up, for a drawing that replaces one still waiting (batch 50.1), its time so far
    counted from there; None, from now. ``previous``: the drawing shown,
    whose unchanged charts are kept (54.39), None to draw every one; ``front``:
    the tab in front, drawn first, None the first.
    """
    job: _Job
    work = redraw.plan(config, previous.made if previous is not None else {}, previous.dates if previous is not None else None)

    def ahead() -> float:
        with _DRAWINGS_LOCK:
            before = _DRAWINGS[: _DRAWINGS.index(job)] if job in _DRAWINGS else list(_DRAWINGS)
        return sum(other.wait.before_next() for other in before)

    job = _Job(config, tokens, work.wait(_FIGURES, front, began, ahead), work=work, previous=previous, front=front)
    return job


def _take_turn(job: _Job) -> bool:
    """Wait until every drawing asked for before ``job`` has ended, and hold ``_DRAWING_LOCK``; False if it is stopped first.

    In the order asked: a plain lock lets any waiter in, and the wait line
    counts those ahead. Export chart's images hold the lock too (``_export_bytes``).
    """
    while not job.stopped.is_set():
        with _DRAWINGS_LOCK:
            first = _DRAWINGS[0] is job
        if not first:
            time.sleep(_TURN_POLL_SECONDS)
        elif _DRAWING_LOCK.acquire(timeout=_TURN_POLL_SECONDS):
            return True
    return False


@contextlib.contextmanager
def _turn(job: _Job) -> Iterator[bool]:
    """``job``'s turn to draw (``_take_turn``), True unless it is stopped first; the message log names a wait of a second or more."""
    with _DRAWINGS_LOCK:
        if job not in _DRAWINGS:
            _DRAWINGS.append(job)
    began = time.monotonic()
    try:
        job.holds_lock = _take_turn(job)
        waited = time.monotonic() - began
        if job.holds_lock and waited >= 1.0:
            print(f"Waited {waited:.0f} s for an earlier drawing.")
        yield job.holds_lock
    finally:
        if job.holds_lock:
            job.holds_lock = False
            _DRAWING_LOCK.release()
        with _DRAWINGS_LOCK:
            _DRAWINGS.remove(job)


def _step_aside(job: _Job) -> None:
    """Between two charts behind the tab in front (54.39): let every visitor still waiting for the chart they look at, and an export, go first.

    The charts behind are nobody's wait, so they give way to another page's
    front chart, a second tab of the same visitor's among them. The lock is
    let go in any case, for an Export chart that waits for it.
    """
    with _DRAWINGS_LOCK:
        if any(other is not job and not other.front_ready.is_set() and not other.stopped.is_set() for other in _DRAWINGS):
            _DRAWINGS.remove(job)
            _DRAWINGS.append(job)
    job.holds_lock = False
    _DRAWING_LOCK.release()
    time.sleep(_STEP_ASIDE_SECONDS)
    job.holds_lock = _take_turn(job)
    if not job.holds_lock:
        raise http.DrawingStopped("the choices drawn have changed")


def _draw(config: PlotConfig, tokens: tuple[str, ...], job: _Job | None = None) -> Drawing:
    """Draw every chosen country's chart for ``config``; never raises (a failure is in the Drawing).

    A chart that cannot be drawn (its source down: FRED's maintenance page,
    2026-10-21, took every chart with it) is named in ``Drawing.failed`` and
    the others are drawn. A source that fails but has a last good copy is
    drawn from it, and named in ``Drawing.copies`` (batch 20).

    ``job``: the drawing as the page asked for it, on its worker (``_start_job``):
    its wait told of each step (``wait.Wait``), and once stopped it ends before its
    next request or chart (``http.DrawingStopped``, batch 54.9), its Drawing then
    being nobody's. None: drawn here and now (the checks).
    """
    if config.private_indexes:  # no choice gives one; this holds should one ever come (batch 57.1)
        raise private_data.PrivateDataShut("private data is never drawn on the page, whose drawings every visitor shares")
    if job is None:
        job = _new_job(config, tokens)
    work, previous = job.work, job.previous
    assert work is not None
    lines: list[str] = []
    began = time.perf_counter()
    source = "the automatic start" if config.start is None else f"{config.start:%Y-%m-%d}"
    lines.append(f"--- drawing {config.width_px}x{config.height_px}, {source} to {config.end:%Y-%m-%d}\n")
    dated: PlotConfig | None = None
    dates: redraw.Dates | None = None
    results: dict[str, tuple] = {}  # Country.key -> (PNG, figure, geometry, read-out), as ``draw`` makes them
    made: dict[str, redraw.Made] = {}
    drawn_at: dict[str, pd.Timestamp] = {}
    behind: tuple[str, ...] = ()  # the charts to be drawn after the front one
    error: str | None = None
    failed: dict[str, str] = {}

    def front() -> str | None:
        if job.session is not None and _visit_ended(job.session):
            job.leave_behind()
        elif job.front_ready.is_set() and job.holds_lock:
            _step_aside(job)
        return job.front

    def draw(country: Country | CompareChart, dated: PlotConfig) -> tuple:
        figure = build_figure(country, dated)
        png = png_bytes(figure)
        # Measured after savefig, so the axes positions are the final rendered ones (as in the window).
        geometry = ChartGeometry.from_figure(figure, dated)
        drawn_lines = hover.chart_lines(figure)
        readout = None if drawn_lines is None else zlib.compress(json.dumps(hover.payload(drawn_lines), separators=(",", ":")).encode())
        return png, figure, geometry, readout

    def drawn(key: str, result: tuple, made_from: redraw.Made) -> None:
        made[key], drawn_at[key] = made_from, pd.Timestamp.now(tz=MARKET_TIMEZONE)
        results[key] = result  # last: ``so_far`` goes by it, on the page's thread

    def not_drawn(key: str, failure: Exception) -> None:
        # One line, "NOT DRAWN: ...", for a source not answering; the traceback too for anything else (batch 19.4).
        why, trace = http.not_drawn(failure)
        lines.extend([trace or "", http.not_drawn_line(f"the {TAB_TITLES[key]} chart", why)])
        failed[key] = why

    def front_shown(with_dates: PlotConfig, found: redraw.Dates, still: tuple[str, ...]) -> None:
        nonlocal dated, dates, behind
        dated, dates, behind = with_dates, found, still
        job.so_far = so_far
        job.front_ready.set()
        if job.laid_out is not None:
            http.wait_unless_left_behind(job.laid_out, _LAY_OUT_SECONDS)

    def so_far() -> Drawing:
        """The drawing as it stands: what is drawn, what is kept of the one before, and what is still to be drawn."""
        done, not_done = dict(results), dict(failed)
        # Not drawn yet, or, the drawing left behind, not to be drawn by it: never taken for one kept.
        pending = tuple(key for key in behind if key not in done and key not in not_done) if error is None else ()
        kept = [key for key in work.keys if key not in (*done, *not_done, *pending) and key in previous.made] if previous is not None and dated is not None else []
        log, copies = "".join(lines), tuple(downloads.copies_used())
        logs = {key: log for key in done} | {key: previous.logs[key] for key in kept if key in previous.logs}
        chart_copies = {key: copies for key in done} | {key: previous.chart_copies.get(key, ()) for key in kept}
        for text in dict.fromkeys(logs[key] for key in kept if key in logs):  # what the drawings that made them said of them
            of = [key for key in kept if logs.get(key) == text]
            log += f"--- kept from the drawing at {previous.drawn_at[of[0]]:%Y-%m-%d %H:%M %Z}: {', '.join(TAB_TITLES[key] for key in of)}\n{text}"

        def each(place: int, before: str) -> dict:
            """One part of every chart, in the tabs' order: this drawing's, or the one before's for a chart kept."""
            parts = {key: result[place] for key, result in done.items()} | {
                key: getattr(previous, before)[key] for key in kept if key in getattr(previous, before)}
            return {key: parts[key] for key in work.keys if parts.get(key) is not None or (key in parts and before == "geometry")}

        return Drawing(
            config=config,
            drawn=dated,
            pngs=each(0, "pngs"),
            figures=each(1, "figures"),
            geometry=each(2, "geometry"),
            tokens=tokens,
            log=log,
            error=error,
            failed=not_done,
            copies=tuple(dict.fromkeys(copy for used in (copies, *chart_copies.values()) for copy in used)),
            seconds=time.perf_counter() - began,
            finished=pd.Timestamp.now(tz=MARKET_TIMEZONE),
            readouts=each(3, "readouts"),
            unread=(dict(previous.unread) if kept else {}) | dict(downloads.unread),
            pending=pending,
            made={key: made[key] for key in done} | {key: previous.made[key] for key in kept},
            dates=dates,
            drawn_at={key: drawn_at[key] for key in done} | {key: previous.drawn_at[key] for key in kept if key in previous.drawn_at},
            logs=logs,
            chart_copies=chart_copies,
        )

    # Each real download logged, and those reused counted, once the turn has come (http.drawing_downloads).
    # Left behind (batch 54.9), it ends quietly: no failure of its own, and the turn is the next drawing's.
    with (contextlib.suppress(http.DrawingStopped), this_thread_output_to(lines.append), _turn(job) as taken,
          http.drawing_downloads(job.handed, job.stopped) as downloads):
        if taken:
            try:
                dated, dates = redraw.draw_charts(
                    work, job.wait, downloads, front, resolve=resolve_start, draw=draw, drawn=drawn, not_drawn=not_drawn, front_shown=front_shown)
            except Exception as exc:  # shown on the page and in the log, never swallowed
                error, trace = http.not_drawn(exc)
                lines.extend([trace or "", http.not_drawn_line("the charts", error)])
    if dated is not None and error is None and not job.stopped.is_set():
        job.wait.finished()
        if job.wait.recording:  # batch 53.1: asked for by the address or ``wait.RECORD_VARIABLE``
            lines.append(job.wait.record_line())
    return so_far()


def _run_job(job: _Job) -> None:
    """The worker's whole work: the job's drawing, its end marked whatever happens."""
    try:
        job.drawing = _draw(job.config, job.tokens, job)
    except Exception as failure:  # raised on the page by the run waiting for it (``_await_drawing``)
        job.failure = failure
    finally:
        job.done.set()


def _start_job(
    config: PlotConfig, tokens: tuple[str, ...], began: float | None = None, previous: Drawing | None = None, front: str | None = None
) -> _Job:
    """Begin drawing ``config`` on a worker thread, keeping the job in session state first.

    Each assignment to session state can stop the run (see ``main``), so the
    job is kept before its thread starts: none runs that no run can stop, and
    none waits in the line that has no thread. ``previous`` and ``front``: as
    ``_new_job`` takes them.
    """
    job = _new_job(config, tokens, began, previous, front)
    job.handed = _feeds_handed()
    context = get_script_run_ctx()
    job.session = context.session_id if context is not None and runtime.exists() else None
    job.laid_out = threading.Event()
    if st.query_params.get(RECORD_ADDRESS_KEY) is not None:  # batch 53.1: the record's summary in the message log
        job.wait.recording = True
    st.session_state[_JOB] = job
    with _DRAWINGS_LOCK:
        _DRAWINGS.append(job)
    threading.Thread(target=_run_job, args=(job,), name="ratesplot drawing", daemon=True).start()
    return job


def _visit_ended(session: str | None = None) -> bool:
    """Whether the visitor has gone: the tab closed or reloaded (Streamlit then keeps the session a while, and this run with it). ``session``: theirs, asked by a worker."""
    context = get_script_run_ctx() if session is None else None
    session = context.session_id if context is not None else session
    return session is not None and runtime.exists() and not runtime.get_instance().is_active_session(session)


def _await_drawing(job: _Job, slot: DeltaGenerator) -> None:
    """Wait for ``job``'s chart of the tab in front (54.39), or its end, showing the wait line in ``slot``, above the charts (batch 35.2; Terry, decision 101).

    ``slot`` is laid out in every run of the page, so the line never takes the
    place of the charts' buttons: Streamlit keeps a block's children from the
    run before until this one ends, so the line beside the old buttons (seen in
    Chrome, 2026-11-04). Rewritten when its words change, each second. Each rewrite is a point where
    Streamlit can stop this run for a newer one (``main`` then goes back to
    waiting, or stops the job). The icon is an element of its own, written once,
    so its turning does not begin again at each rewrite (``_INFO_ICON_STYLE``).
    A drawing over within the first look shows nothing. A failure the drawing
    did not expect is raised here, as it was when the script thread drew.
    """
    line = None
    shown = ""
    while not (job.done.is_set() or job.front_ready.wait(_LINE_POLL_SECONDS)):
        if _visit_ended():
            job.leave_behind()
            st.stop()
        if line is None:
            row = slot.container(horizontal=True, vertical_alignment="center", gap="small")
            row.html(_WAIT_ICON, width="content")
            line = row.empty()
        text = job.wait.line()
        if text != shown:
            # The words are the program's own (``wait.wait_text``), so nothing a visitor typed reaches the HTML.
            line.markdown(f'<span style="color: {WAIT_COLOUR}">{text}</span>', width="content", unsafe_allow_html=True)
            shown = text
    if line is not None:
        slot.empty()
    if job.failure is not None:
        raise job.failure


def _others_tick(job: _Job, waited_for: tuple[str, ...]) -> None:
    """While the other tabs are drawn behind the one in front (54.39): the line saying so, each second; the page run again once they are.

    A fragment, so the page's own run has ended and everything on it works
    meanwhile: Export chart, a zoom, another tab. The page runs again too when
    the chart of a tab the visitor has gone to, not drawn as the page was laid
    out (``waited_for``), is ready.
    """
    if st.session_state.get(_JOB) is not job:
        return
    ready = job.done.is_set() or (job.front in waited_for and job.so_far is not None and job.front not in job.so_far().pending)
    if ready:
        st.rerun(scope="app")
    row = st.container(horizontal=True, vertical_alignment="center", gap="small")
    row.html(_OTHERS_ICON, width="content")
    row.markdown(f'<span style="color: {OTHERS_COLOUR}">{job.wait.line()}</span>', width="content", unsafe_allow_html=True)


def _set_address(tokens: tuple[str, ...]) -> None:
    """Write the chart's command line into the page's address (nothing at all for the defaults)."""
    text = " ".join(tokens)
    if st.query_params.get(ADDRESS_KEY, "") == text:
        return
    if text:
        st.query_params[ADDRESS_KEY] = text
    else:
        st.query_params.pop(ADDRESS_KEY, None)


def _view_buttons(drawing: Drawing) -> None:
    """Back, Unzoom and the date buttons, in one row over the charts, and how to zoom."""
    history = st.session_state.get(_HISTORY, [])
    buttons = (
        ("◀ Back", _back, (), not history, BACK_HELP),
        ("Unzoom", _unzoom, (), _unzoomed(), UNZOOM_HELP),
        *(
            # Why it is greyed under its tip (batch 29.1's rule; 35.4).
            (each.label, _move_dates, (each.shift, each.scale), bool(each.greyed), "\n\n".join(filter(None, (each.tip, greyed_line(each.greyed)))))
            for each in date_buttons(drawing.drawn)
        ),
    )
    # A row that wraps (not st.columns, which a phone stacks one per line,
    # pushing the charts below the screen).
    row = st.container(horizontal=True, wrap=True)
    for label, callback, args, disabled, tip in buttons:
        row.button(label, on_click=callback, args=args, disabled=disabled, help=tip)
    st.caption(_ZOOM_HINT)


def _export_bytes(drawing: Drawing, key: str, extension: str, every: bool, caption: str, now: dict[str, str], changed: Changed = ()) -> bytes:
    """The file a chart's download gives (batch 11.1, ``export``), made only when the button is clicked.

    ``caption``: the format the button was laid out for, which fixed its
    file's name and type; ``now``: the format each menu holds
    (``_EXPORT_NOW``). A click that reaches a button laid out before the
    menu's last choice is refused with a line under it, since its file would
    be the earlier format's (54.30: a PNG where the menu read "SVG drawing").

    Streamlit runs this on a thread of its own, beside the page's next run.
    The file is made (``saved_files``) from the chart as drawn, by the saved
    files' settings as they are now (``changed``, the settings; batch 55). For
    one drawn again (a PDF, an SVG, a picture with more dots or a watermark)
    ``_DRAWING_LOCK`` is held, since matplotlib's font cache is shared by every
    thread (a visitor's drawing waits, or this waits for it); a PNG's and a
    JPG's dots are there, and reading a figure's lines draws nothing. A
    workbook of every chart (``every``) has a sheet for each drawn, named as
    its tab.
    """
    if now[key] != caption:
        raise RuntimeError(f"the format has just been changed to {now[key]}; click {EXPORT_LABEL} again")
    if every and drawing.pending:  # a workbook of every chart, some not drawn yet (54.39)
        raise RuntimeError(f"the other tabs are still being drawn; click {EXPORT_LABEL} again once they are")
    assert drawing.drawn is not None  # a chart was drawn
    keys = [each for each in TAB_TITLES if each in drawing.figures] if every and extension == ".xlsx" else [key]
    config = drawing.drawn.saved_with(changed)
    charts = [saved_files.SavedChart(drawing.figures[each], drawing.pngs[each], config, each, TAB_TITLES[each]) for each in keys]
    with _DRAWING_LOCK if saved_files.draws_again(extension, config) else contextlib.nullcontext():
        return saved_files.file_bytes(extension, charts, PAGE_MAX_CANVAS_PX)


def _export_chosen(key: str) -> None:
    """A format chosen under chart ``key``: every chart's menu shows it from now on (each when the page next lays it out)."""
    st.session_state[_EXPORT] = st.session_state[_EXPORT_NOW][key] = st.session_state[_EXPORT_MENU + key]


def _export_row(drawing: Drawing, key: str) -> None:
    """Under a chart: a menu of the formats (``export.EXPORT_CHOICES``) and the download button, "Export chart" as in the window.

    The file is named as the window's Save PNG named it, with the format's
    extension (``frontend.saved_export_name``), and made only on the click
    (``_export_bytes``), so a page that is only looked at draws nothing more.

    A fragment (``_show``), so a format chosen runs this row again, not the
    page (54.30, decision 234). The page's run sends every chart again, and
    until it reached this row the menu read "SVG drawing" beside a button
    still laid out for the PNG: 2 s with four charts, between 3 and 7 s with
    seven (measured on the live page, 2026-12-22, with --auto-refresh and
    without), so Terry's clicks, with sixteen, saved PNGs.
    """
    types = {caption: (extension, every) for caption, extension, every in EXPORT_CHOICES}
    if st.session_state.get(_EXPORT) not in types:
        st.session_state[_EXPORT] = EXPORT_CHOICES[0][0]
    chosen = st.session_state[_EXPORT]
    menu = f"{_EXPORT_MENU}{key}"
    st.session_state[menu] = chosen  # set before the menu is laid out, so each tab's shows the format last chosen
    now = st.session_state.setdefault(_EXPORT_NOW, {})
    now[key] = chosen
    extension, every = types[chosen]
    row = st.container(horizontal=True, vertical_alignment="center", wrap=True)  # the button under the menu on a phone
    row.selectbox(
        "Format",
        list(types),
        key=menu,
        on_change=_export_chosen,
        args=(key,),
        label_visibility="collapsed",
        width=300,
    )
    row.download_button(
        EXPORT_LABEL,
        data=functools.partial(_export_bytes, drawing, key, extension, every, chosen, now, settings_in(_settings_text())),
        file_name=saved_export_name(key, drawing.drawn, extension, every),
        mime=MIME_TYPES[extension],
        on_click="ignore",
        key=f"download:{key}",
        help=EXPORT_HELP,
    )


# In a tab whose chart is still being drawn behind the one in front (54.39).
_BEING_DRAWN = "This chart is being drawn, and will be shown here as soon as it is ready."
_NOT_YET_DRAWN = "This chart was not drawn before the settings changed; it will be once they can be drawn."


def _size_asked(drawing: Drawing) -> tuple[int, int] | None:
    """The size ``drawing``'s command line asks for where the page drew it smaller (``PlotConfig.for_page``), else None."""
    if drawing.drawn is None:
        return None
    payloads, flags, _unmatched, _misspelled = sort_tokens(list(drawing.tokens))
    asked = config_from_choices(payloads, flags)
    larger = asked.width_px * asked.height_px > drawing.drawn.width_px * drawing.drawn.height_px
    return (asked.width_px, asked.height_px) if larger else None


def _show(drawing: Drawing, config: PlotConfig | None = None, under_way: bool = False) -> None:
    """The charts, one tab per country, each with its format menu and download button; then the command line and log.

    ``config``: the controls' now, None where they draw nothing; under the
    charts, its automatic refresh (``_auto_refresh``, batch 11.3).
    ``under_way``: the charts it still lacks (``Drawing.pending``, 54.39) are
    being drawn; else a field that is wrong keeps them from it.
    """
    if drawing.error is not None:
        st.error(f"Drawing failed: {drawing.error} (details in the message log below)")
    for key, why in drawing.failed.items():
        st.error(f"{TAB_TITLES[key]}: chart not drawn. {why} (details in the message log below)")
    if drawing.copies:
        st.warning(
            "Some sources did not answer, so their last good copies were drawn: "
            + "; ".join(drawing.copies)
            + " (details in the message log below)."
        )
    for feed, last in drawing.unread.items():
        if drawing.pngs and _feed_unheard(drawing, feed):
            st.warning(
                f"The {announcing_bank(feed).removeprefix('the ')}'s announcements could not be read, so a change of its policy rate announced"
                f" after {last:%Y-%m-%d} is not on the chart (details in the message log below)."
            )
    if drawing.pngs or drawing.pending:
        _view_buttons(drawing)
        show_chart = _chart_component()
        keys = [key for key in TAB_TITLES if key in drawing.pngs or key in drawing.pending]
        # The tab made current (batch 17.4, ``frontend.current_tab``): a nation
        # ticked by hand once its chart is drawn, else the one shown, else the
        # first. The tabs keep their place in the session (a click on one
        # reruns the page, which draws nothing new), so it can be set here.
        ticked = st.session_state.get(_TICKED)
        if ticked in drawing.pngs:
            del st.session_state[_TICKED]
        elif ticked in drawing.pending:  # its tab comes forward with its chart
            ticked = None
        current = current_tab(keys, _tab_kept(), ticked)
        st.session_state[_TAB] = _PAGE_TITLES[current]
        for tab, key in zip(st.tabs([_PAGE_TITLES[key] for key in keys], key=_TAB, on_change="rerun"), keys):
            if key in drawing.pending:
                tab.caption(_BEING_DRAWN if under_way else _NOT_YET_DRAWN)
                continue
            with tab:
                show_chart(
                    key=drawing.chart_key(key),
                    data=_chart_bytes(drawing, key),
                    on_box_change=functools.partial(_box_dragged, key),
                    on_wheel_change=functools.partial(_wheel_turned, key),
                    on_pan_change=functools.partial(_panned, key),
                )
                st.fragment(_export_row)(drawing, key)
        narrow = drawing.drawn is not None and drawing.drawn.font_floor > PlotConfig().font_floor
        # A size asked for past what the page draws (batch 55): the size typed, against the size drawn.
        asked = _size_asked(drawing)
        st.caption(
            f"Drawn at {drawing.finished:%Y-%m-%d %H:%M %Z} in {drawing.seconds:.1f} s"
            + (
                f", for a narrow screen: {drawing.drawn.width_px} x {drawing.drawn.height_px} px and larger text, as"
                " Export chart gives it; the command line and the web page's link below draw the full-size chart"
                if narrow else
                f", at {drawing.drawn.width_px} x {drawing.drawn.height_px} px, as Export chart gives it: the web page draws no larger"
                f" with {len(drawing.pngs) + len(drawing.pending)} chart{'s' if len(drawing.pngs) + len(drawing.pending) != 1 else ''};"
                f" the command line below draws {asked[0]} x {asked[1]} px on your own computer"
                if asked is not None else ""
            )
            + ("; the other tabs are being drawn" if drawing.pending and under_way else "")
            + "."
        )
        if not drawing.pending:  # its minutes run from the drawing's end
            _auto_refresh(config)
    # The command line, and under it the chart's link, each in a box with
    # Streamlit's copy button, labelled as the window labels its two lines
    # (batch 31.3; the link under the Drawn line since batch 28.5: the
    # address bar is out of reach on a phone, and bare after a Reset). Each
    # label has its ⓘ, as a control has (Terry, 2026-10-29).
    st.markdown(f"**{COMMAND_LINE_LABEL}:**", help=_line_help(COMMAND_LINE_HELP, COMMAND_LINE_TOPIC))
    st.code(" ".join(["python", _SCRIPT_NAME, *drawing.tokens]), language=None, wrap_lines=True)
    st.markdown(f"**{WEB_PAGE_LABEL}:**", help=_line_help(WEB_PAGE_HELP, WEB_PAGE_TOPIC))
    link = chart_link(st.context.url, drawing.tokens)
    # Go beside the link (batch 34.1), as the window's beside its Copy (31.8):
    # the link opened in a new tab, which draws the same charts and goes on by
    # itself, this tab left as it is (Terry: like Chrome's "Duplicate", a live
    # copy to come back to). Beside the box on a phone too: the box wraps.
    row = st.container(horizontal=True, wrap=False, vertical_alignment="center")
    row.code(link, language=None, wrap_lines=True)
    row.link_button("Go", link, help=_GO_HELP, key="go")
    # The log, and beside its heading the button that saves it, as the window's
    # third button (Terry, 2026-10-13, batch 15.3): the log as shown, named by
    # the drawing's time. Outside the log, as the window's is outside its own
    # (54.31, decision 234; Terry, 2026-12-20: "without having to first open
    # the log and scroll all the way to the bottom"), at the row's top, so it
    # stays beside the heading with the log open.
    log = drawing.log.rstrip() or "(nothing printed)"
    row = st.container(horizontal=True, wrap=False, vertical_alignment="top")
    with row.expander("Message log"):
        st.code(log, language=None, wrap_lines=True)
    row.download_button(
        "Save log file",
        data=log + "\n",
        file_name=saved_log_name(drawing.finished),
        mime="text/plain",
        on_click="ignore",
        key="download:log",
        help="Save this drawing's message log as a text file.",
    )


def _auto_refresh(config: PlotConfig | None) -> None:
    """The automatic refresh (--auto-refresh, batch 11.3): a fragment Streamlit runs again every few minutes, under the charts.

    Laid out with the page, it says how often; each run of its own after
    that asks this visitor's ``refresh.Ticker`` and, when it is due, does
    what Refresh does: the page's downloads are an hour old at most anyway
    (``DOWNLOAD_MAX_AGE_SECONDS``), so a drawing forced. Every whole run of
    the page lays it out again, which starts its minutes again, so they run
    from the last drawing or change of a control. None where it is off or
    can bring nothing new (its box greyed).
    """
    if config is None or not config.auto_refresh or config.refresh_brings_nothing is not None:
        return
    every = datetime.timedelta(minutes=config.refresh_minutes)
    st.session_state[_AUTO_LAID_OUT] = True
    try:
        st.fragment(_auto_refresh_tick, run_every=every)(config)
    finally:
        st.session_state[_AUTO_LAID_OUT] = False


def _auto_refresh_tick(config: PlotConfig) -> None:
    """The automatic refresh's fragment (``_auto_refresh``): what it says, and at each run of its own whether to draw again."""
    state = st.session_state
    note = f"Refreshed automatically every {config.refresh_minutes} minutes; outside market hours only when a quote has changed."
    if state.get(_AUTO_LAID_OUT):
        st.caption(note)
        return
    if config.refresh_brings_nothing is not None:
        st.rerun(scope="app")  # the day has changed: the whole page judges the controls again (a blank End is today)
    with this_thread_output_to(None), http.drawing_downloads():
        due = state.setdefault(_AUTO_TICKER, Ticker()).due(config)
    if due:
        state[_FORCE] = True
        st.rerun(scope="app")
    st.caption(f"{note} Asked at {pd.Timestamp.now(tz=MARKET_TIMEZONE):%H:%M %Z}: no quote has changed since the last refresh.")


# Streamlit's "?" beside a label made an ⓘ, as the window's (batch 29.1;
# Terry, 2026-10-27: "If there isn't a simple way for streamlit to change the
# label of its control from "?" to "ⓘ", then it's ok to leave it as "?"").
# One style rule: Streamlit 1.64 draws the "?" as an SVG in a button labelled
# "Help for …" (measured 2026-10-28), hidden here, the ⓘ shown in its place;
# the tip of a button (Refresh) wraps the button itself and is left alone.
# A Markdown block's (the lists' labels, the two lines' under the charts) is
# labelled "Help" alone, and showed the "?" until 2026-11-03 (measured).
# Never greyed (Terry: "It would not be greyed out when that control is
# greyed out"): a greyed control's label colour, the text colour at 40 %,
# reaches the ⓘ, which takes it back at full strength, in either theme.
# The wait line's icon (batch 35.2): a ring turning in the text's colour, in either theme.
# The open sidebar's widest raised from Streamlit's 600 px (``sidebar_widest``, ``_SIDEBAR_JS``; batch 54.11: the
# window less the charts' least, never under Streamlit's own widest); a folded one keeps Streamlit's style, which hides it.
SIDEBAR_WIDEST_CSS = (f"max(min({STREAMLIT_SIDEBAR_WIDEST_PX}px, {round(STREAMLIT_SIDEBAR_WIDEST_SHARE * 100)}vw), "
                      f"100vw - {MIN_CHARTS_PX}px)")
# A list under its flag indented (batch 47.1, ``_INDENT_KEY``).
# The tab in front on NG_analysis's light blue (batch 51.2; Terry's item 5 of 2026-12-01, decision 198), its rules
# copied from NG_analysis's page (``ng_analysis.web``'s style): ``frontend.SELECTED_GROUND``, its text dark in either
# theme, each tab given room beside its title so the ground shows.
# A tip set apart from the sidebar (batch 46.1; Terry, 2026-11-12: "the
# background colour for the "i" help box is the same as the sidebar
# background. It should be somewhat different (but still in theme)"):
# Streamlit 1.64 draws a tip on the background of where its control stands:
# a sidebar control's on the sidebar's own #f0f2f6, a main-area control's
# (the buttons, the lines under the charts) on white, white on white
# (measured 2026-11-18). The tip keeps that background and lays its own
# text colour over it at TIP_SHADE_PERCENT %, a shade darker in a light
# theme and lighter in a dark one: #e1e3e8 over the sidebar, #efeff0 over
# the main area (read from the screen), with a hairline in the text colour
# at a fifth, Streamlit's border colour (rgba(49, 51, 63, 0.2)). From the
# tip's own colours, not Streamlit's theme variables (``--st-…``): those are
# set on the app's container, and a tip is drawn outside it, where they are
# empty (tried: the tip came out transparent).
# The way from the ⓘ to its tip (batch 46.2): a tip stands about 10 px from
# its ⓘ (9.5 to 10.5, measured), and a pointer crossing that strip over
# another ⓘ (an indented box's, under its flag's) opened that one's tip in
# place of the first. A transparent strip TIP_BRIDGE_PX tall along both of
# the tip's long edges covers the gap on whichever side its ⓘ is, so the
# pointer stays on the tip all the way. The strips hang from the tip's
# wrapper (fixed, ``pointer-events: none``, its own taken back by the
# strips), not from the tip itself, which scrolls (``overflow: auto``,
# 300 px at most) and so would clip them.
# The charts' tabs in as many rows as their names need (56.4; ``_TAB_ROWS_JS`` begins the commodities'), but on a phone, whose
# screen all of them would fill. Streamlit's gap between the names stays; between the rows, which are 40 px high, none.
# The space above the page's title (batch 52.1; Terry, 2026-12-08: "remove that white space"): Streamlit's main column
# starts 6rem down, under a white header 60 px tall; the title's text now starts just under it (measured in Chrome).
MAIN_TOP_REM = 1
# A live tick box's outline (batch 52.6; Terry, 2026-12-08: "on the window, the active ones are distinctly darker. I'd
# like to change the page to be like that too"): Streamlit draws every unticked box's edge in the text's colour at 0.2,
# live or greyed (measured in Chrome); a live one's now at this, a greyed one's left at 0.2. A ticked box is filled.
BOX_EDGE_ALPHA = 0.65
_INFO_ICON_STYLE = """<style>
div.stTooltipContent[data-testid="stTooltipContent"] {
  background-image: linear-gradient(rgb(from currentColor r g b / TIP_SHADE_PERCENT%), rgb(from currentColor r g b / TIP_SHADE_PERCENT%));
  border: 1px solid rgb(from currentColor r g b / 0.2);
}
div[role="tooltip"]:has(> div[data-testid="stTooltipContent"])::before,
div[role="tooltip"]:has(> div[data-testid="stTooltipContent"])::after {
  content: ""; position: absolute; left: 0; right: 0; height: TIP_BRIDGE_PXpx; pointer-events: auto;
}
div[role="tooltip"]:has(> div[data-testid="stTooltipContent"])::before { bottom: 100%; }
div[role="tooltip"]:has(> div[data-testid="stTooltipContent"])::after { top: 100%; }
[data-testid="stTooltipIcon"] button:is([aria-label^="Help for"], [aria-label="Help"]) svg { display: none; }
[data-testid="stTooltipIcon"] button:is([aria-label^="Help for"], [aria-label="Help"])::after {
  content: "ⓘ"; font-size: 1rem; line-height: 1; color: rgb(from currentColor r g b / 1);
}
.ratesplot-wait-icon {
  width: 1rem; height: 1rem; box-sizing: border-box; border-radius: 50%;
  border: 2px solid rgb(from currentColor r g b / 0.25); border-top-color: currentColor;
  animation: ratesplot-wait-turn 1s linear infinite;
}
@keyframes ratesplot-wait-turn { to { transform: rotate(360deg); } }
section[data-testid="stSidebar"][aria-expanded="true"] { max-width: SIDEBAR_WIDEST_CSS !important; }
[class*="st-key-INDENT_KEY"] { padding-left: INDENT_REMrem; box-sizing: border-box; }
[class*="st-key-RULED_HEAD_KEY"] { border-bottom: 2px solid #a3a8b8; padding-bottom: 8px; }
.ratesplot-select summary {
  display: block; min-width: 3.1rem; box-sizing: border-box; text-align: center; padding: 0.2rem 0.25rem; border: 1px solid #a3a8b8; border-radius: 0.5rem;
  border-color: rgb(from currentColor r g b / 0.2);
  background-color: rgb(from currentColor r g b / 0.03); font-size: 0.875rem; line-height: 1.4; cursor: pointer; user-select: none;
}
.ratesplot-select summary:hover { border-color: currentColor; }
.ratesplot-select summary::-webkit-details-marker { display: none; }
.ratesplot-select:not([open]) .open, .ratesplot-select[open] .closed { display: none; }
.ratesplot-select .whose { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
[class*="st-key-BEHIND_KEY"]:not(:has(.ratesplot-select[open])) :is([data-testid="stLayoutWrapper"]:has(> [class*="st-key-BOXES_KEY"]), [class*="st-key-BOXES_KEY"]) { display: none; }
[class*="st-key-BEHIND_KEY"]:not(:has(.ratesplot-select[open])) :is([data-testid="stLayoutWrapper"]:has(> [class*="st-key-CLEAR_KEY"]), [class*="st-key-CLEAR_KEY"]) { display: none; }
[class*="st-key-CLEAR_KEY"] button { min-height: 0; padding: 0.2rem 0.25rem; font-size: 0.875rem; line-height: 1.4; }
[class*="st-key-RULED_HEAD_KEY"]:has(.ratesplot-select) { gap: 0.375rem; }
[class*="st-key-CLEAR_KEY"] { margin-right: -1rem; }
[class*="st-key-RULED_HEAD_KEY"]:has(.ratesplot-select[open]) > [class*="st-key-CLEAR_KEY"] + * { padding-left: 1rem; }
[class*="st-key-CLEAR_KEY"] button p { font-size: inherit; line-height: inherit; }
[data-testid="stTab"] { padding: 0 0.6rem; }
@media (min-width: PHONE_WIDTH_PXpx) { TAB_LIST { flex-wrap: wrap; row-gap: 0; } }
[data-testid="stMainBlockContainer"] { padding-top: MAIN_TOP_REMrem; }
[data-testid="stCheckbox"] label:has(input:enabled:not(:checked)) > div:not([data-testid]) {
  border-color: rgb(from currentColor r g b / BOX_EDGE_ALPHA);
}
[data-testid="stTab"][aria-selected="true"] { background-color: SELECTED_GROUND; color: #262730; border-radius: 0.3rem 0.3rem 0 0; }
</style>""".replace("SIDEBAR_WIDEST_CSS", SIDEBAR_WIDEST_CSS).replace("PHONE_WIDTH_PX", str(PHONE_WIDTH_PX)).replace("TAB_LIST", _TAB_LIST).replace("RULED_HEAD_KEY", _RULED_HEAD_KEY).replace("BEHIND_KEY", _BEHIND_KEY).replace("BOXES_KEY", _BOXES_KEY).replace("CLEAR_KEY", _CLEAR_KEY).replace("INDENT_KEY", _INDENT_KEY).replace("INDENT_REM", str(_INDENT_REM)).replace(
    "TIP_SHADE_PERCENT", str(TIP_SHADE_PERCENT)).replace("TIP_BRIDGE_PX", str(TIP_BRIDGE_PX)).replace("SELECTED_GROUND", SELECTED_GROUND).replace(
    "MAIN_TOP_REM", str(MAIN_TOP_REM)).replace("BOX_EDGE_ALPHA", str(BOX_EDGE_ALPHA))
_WAIT_ICON = f'<div class="ratesplot-wait-icon" style="color: {WAIT_COLOUR}"></div>'
_OTHERS_ICON = f'<div class="ratesplot-wait-icon" style="color: {OTHERS_COLOUR}"></div>'


def _show_help(topic: str) -> None:
    """The help view (batch 29.1): topic ``topic``'s text alone, in the tab a More link opened.

    Its address holds only ``?help=TOPIC`` (``frontend.help_address``), as
    does a topic's link to another (batch 29.2), followed as it is: no chart is
    drawn, no control laid out, and the remembered settings are neither read
    nor written, so the visit the link came from is left as it was. The
    topic's Markdown is shown as it is, its dollar signs as such
    (``dollars_shown``); a name no option gives is refused
    (``frontend.help_text``), so the address cannot reach another file.
    """
    try:
        text = help_text(topic)
    except KeyError:
        st.error(f"There is no help page named “{topic}”.")
        return
    st.markdown(dollars_shown(text))


def main() -> None:
    """Draw the page (Streamlit runs this from the top on every change of a control)."""
    st.set_page_config(page_title=PAGE_TITLE, page_icon="📈", layout="wide")
    topic = st.query_params.get(HELP_KEY)
    if topic is not None:
        _show_help(topic)
        return
    state = st.session_state
    loading = not state.get(_READY)
    if not loading:
        _keep_what_was_typed()
    if loading:
        started = _starting_choices()
        if started is None:
            _read_remembered()  # its answer runs the page again
            return
        choices, state[_STARTED_FROM], state[_ADDRESS_PROBLEMS], state[_REMEMBERED_PROBLEMS], boxes = started
        _load_choices(choices)
        if state[_STARTED_FROM] == "address" and choices[1].get("compare"):
            state[_TICKED] = COMPARE_KEY  # an address naming the comparison opens on it, as the window does (54.29, decision 234)
        state[_NO_VERSION] = choices[1].get("version") is False
        state[_AS_LEFT] = _opens_as_left(state[_STARTED_FROM])
        state[_BOXES_AT_START] = boxes  # as they were kept, or as the address leaves them (batches 38 and 55.3)
        for key, ticked in zip(_REMEMBER, boxes):
            state[key] = ticked

    # Judged before the controls are laid out, so a wrong field's label is red (_WRONG).
    choices = _snapshot()
    config, problems = _config_for(choices)
    if config is not None:
        # Drawn for the screen it is looked at on, and no larger than the page's server can hold (batch 55).
        config = _as_shown_here(config)
    st.html(_INFO_ICON_STYLE)
    _controls()
    if loading:
        # Ready only once the controls are laid out in the run that loaded
        # them. Streamlit sends a widget's value to the browser only in the
        # run whose code set it (``SessionState.register_widget``'s
        # ``value_changed``), and a rerun the browser asks for clears that mark
        # (``st.rerun()``'s does not). Such a request stopping the run after
        # the load but before the controls (each assignment to session state
        # can stop it) left the next run to lay them out without their values, so the
        # browser showed every box at its default, unticked, while the server
        # held the visit's settings, and its next request reported every box
        # unticked (seen live 2026-11-03 in Chrome, while the first drawing
        # waited on another's; 2026-10-29 twice, and the settings then kept).
        # Not ready, the next run loads them again, with their values.
        state[_READY] = True
    _read_width()
    # The sidebar's width and its open blocks, kept only while "other choices" is ticked (batches 31.1 and 56.8): on every run, so its script knows the box;
    # before the drawing, so a width past Streamlit's widest is put back at a visit's start without waiting for it.
    _keep_sidebar(_boxes_now().choices)
    _lay_tabs_in_rows()
    st.header(PAGE_TITLE)
    st.caption(PAGE_SUMMARY)
    if state.get(_ADDRESS_PROBLEMS):
        instead = "The settings remembered from your last visit" if state.get(_STARTED_FROM) == "remembered" else "The default charts"
        st.warning(
            "The chart named in this page's address could not be drawn ("
            + "; ".join(state[_ADDRESS_PROBLEMS])
            + f"). {instead} are shown instead."
        )
    if state.get(_REMEMBERED_PROBLEMS):
        st.warning(
            "The settings remembered from your last visit could not be used ("
            + "; ".join(state[_REMEMBERED_PROBLEMS])
            + "). The default charts are shown instead."
        )
    if state.get(_NOTICE):
        st.info(state.pop(_NOTICE))
    if _nothing_ticked():
        st.info(NOTHING_TICKED)
    if state.get(_SETTINGS_OPEN):
        # In place of the charts, which are drawn on the way back, once, whatever is changed here. The settings' keeper
        # stays on the page, with the last chart's line, as below.
        web_settings.show(
            _settings_text(), state.get(_SETTINGS_WRONG, {}), help_address(SETTINGS_TOPIC),
            settle=_setting_typed, to_default=_setting_to_default, reset=_settings_reset, close=functools.partial(_show_settings, False),
        )
        _remember_settings(kept_line(state.get(_DRAWING)))
        return

    wait_slot = st.empty()  # the wait line's (``_await_drawing``)
    previous: Drawing | None = state.get(_DRAWING)
    forced = state.pop(_FORCE, False)
    job: _Job | None = state.get(_JOB)
    waiting_since: float | None = None
    if job is not None and (job.stopped.is_set() or forced or config is None or not config.same_chart(job.config)):
        # Left behind by a changed control or a Refresh (whose downloads it may
        # be using): stopped before its next request or chart, so the next drawing starts sooner (batches 35.2, 54.9).
        # Its drawing never shown, its wait line is still up: the next one's
        # time so far counts on from it, starting again only once the line is
        # taken away (batch 50.1; Terry, 2026-11-26, decision 189: "The “so
        # far” amount only resets when the message is finally removed").
        job.leave_behind()
        waiting_since = job.wait.began if not job.front_ready.is_set() else None  # the tab in front drawn, nobody was waiting (54.39)
        if job.so_far is not None:  # the charts it had drawn are shown, or kept by the next drawing
            state[_DRAWING] = previous = job.so_far()
        del state[_JOB]
        job = None
    if config is not None and previous is not None and not forced and previous.config != config and config.same_chart(previous.config):
        # Only the hover read-out's box changed (batch 11.2), or the automatic
        # refresh's (11.3): they draw nothing, so the charts stay; the address
        # and the command line follow them.
        tokens = tuple(command_line_tokens(*choices))
        state[_DRAWING] = previous = replace(previous, config=config, tokens=tokens)
        if previous.error is None:
            _set_address(tokens)
    if config is None:
        st.error("Not drawn: " + "; ".join(problems))
    elif job is not None or previous is None or previous.config != config or forced or previous.pending:
        tokens = tuple(command_line_tokens(*choices))
        if job is None:
            job = _start_job(config, tokens, waiting_since, None if forced else previous, _tab_in_front())
            job.moved_on = previous is not None
        job.front = _tab_in_front()  # a tab gone to meanwhile is drawn next (54.39)
        _await_drawing(job, wait_slot)
        ended = job.done.is_set()
        # The hover read-out's box or the refresh's may have changed meanwhile: they draw nothing.
        drawing = replace(job.drawing if ended else job.so_far(), config=config, tokens=tokens)
        state[_DRAWING] = drawing
        if ended:
            del state[_JOB]
        if job.moved_on:
            # The visitor has moved on from the chart the visit opened on.
            state[_ADDRESS_PROBLEMS] = state[_REMEMBERED_PROBLEMS] = []
        if drawing.error is None:
            _set_address(tokens)
        if _field_hints() != state.get(_HINTS):
            # The controls were laid out before this drawing: lay them out
            # again (no new drawing) so the blank fields show its values.
            st.rerun()
    drawing = state.get(_DRAWING)
    if drawing is not None:
        _show(drawing, config, under_way=job is not None)
        if drawing.pending and job is not None:
            with wait_slot.container():
                st.fragment(_others_tick, run_every=_OTHERS_TICK_SECONDS)(job, drawing.pending)
        elif not drawing.pending:
            _ask_for_feeds(drawing)

    with st.expander("Every option, as the command line spells it"):
        st.code(help_epilog(), language=None)
    st.caption(FRED_PAGE_NOTE)
    # The last good chart drawn with a curve on it, each part kept if its box is
    # ticked as the visit ends (batches 24.6, 34.2 and 55.3, ``kept_line``): its line
    # is the address's. On every run, so its script knows the boxes. At the page's
    # foot, not the sidebar's: a folded sidebar (a phone's, at first) runs no
    # script of its own (measured 2026-10-27, Streamlit 1.64: no cookie written).
    _remember_settings(kept_line(drawing))
    if job is not None and job.laid_out is not None:
        job.laid_out.set()  # the chart in front is on the page: those behind it may go on (54.39)
