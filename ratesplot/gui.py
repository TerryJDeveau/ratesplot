"""The interactive window: every chart option adjustable, charts redrawn on the fly.

Opened by default (``--gui``); ``--no-gui`` gives the plain matplotlib windows.

Controls
    Generated from ``options.OPTIONS``: a check box for every on/off option, a
    text field for every VALUE option (``editor="date"`` adds a calendar
    button; ``editor="size"`` gives width and height boxes with an
    aspect-ratio lock; ``editor="levels"`` gives one check box per level of
    government, the single "Debt and interest by level" control ("By level" before batch 50.1) for ``--debt:`` and
    ``--interest:``, in each nation's panel), in the blocks of
    ``frontend.control_blocks`` (Terry's order of 2026-10-08: the measure
    under the curves, the regression
    segments under the measure, the four rates on the yield axis together,
    the line labels with the latest data; --help keeps its sections), each with the option's
    help text and command-line spelling as a tooltip. A new option in the table
    appears here with no change to this module (``in_gui=False`` opts out). The
    choices become a ``PlotConfig`` through ``options.config_from_choices``, the
    same code the command line uses, so the two cannot disagree. The measure
    boxes: -r excludes -p and --constant, which combine (batch 13.2);
    ticking one unticks those it excludes (``options.excluded_measures``).
    Changing the measure clears Top and Bottom, whose units it changes
    (dollars, percent, dollars per person), and under -r the GDP box is
    greyed out, GDP being only the denominator. What has no curve to act on
    is greyed out too, its tick or text kept (``frontend.idle_controls``):
    % of GDP and the levels without debt or interest; Per capita, Regression
    segments and each chart's Top and Bottom without debt, GDP or interest.
    A greyed field's text is ignored and left off the command line. A blank
    text field shows the value in effect in grey (``frontend.field_hints``):
    the automatic start, the end, the tolerance's default, each chart's axis
    limits as drawn; it is never written in (``_Hint``). Each nation's own choices
    (``frontend.NATION_OPTIONS``: its yield terms, spreads, policy and
    mortgage terms, the UK's aggregate debts and its levels of government as
    tick boxes, and its axis limits) are in a panel under its tab, keyed
    "NATION:OPTION", as many to a row as fit (batch 10), made when the tab is
    first shown (12.2, ``RatesPlotApp._make_panel``). Right of each axis
    limit box its unit ("%", the nation's currency) and an "All" tick that
    copies its value to every nation's box and keeps them alike while
    ticked (batch 18, ``frontend.settled_all_ticks``). The controls scroll when the
    window is too short for them. Above them, under the version, Refresh,
    Reset and the two "Remember my" boxes, where the page has them (batch 31.2);
    under them Export chart and Save log file (the log's button under the
    other when the column is narrow). Neither bar scrolls, so what is in them
    is always in sight. A handle between the
    controls and the charts sets the column's width, remembered while
    "other choices" is ticked (batch 31.1); each block lays its
    controls out in as many columns as fit (``_Flow``): two at the default
    width, one when narrow, each row
    filled before the next, so four boxes go three and one where three fit.

Remembered settings
    The choices of the last successful drawing (the hover read-out's box as it
    stands, since it draws nothing), the preview mode, the selected
    tab, the window's size and place (on any monitor, or across several),
    whether it is maximized, and the column's width are saved after every drawing and on closing,
    and restored at the next start: each command window has its own file,
    so several windows can be open at once (``frontend.state_path``); a
    first run in a new command window starts from the file written last. Options given on the command line override the remembered ones
    they name: a value option individually; the curves, the countries or the
    measure each as a group, because naming one curve on the command line
    means "only this one". Two boxes under Reset, "Remember my: settings,
    other choices" (one from batch 24.6 to 55.3), start as they were left,
    ticked at first, but unticked where the command line names a series or
    says --no-rem (batch 38). "settings" governs what is changed inside
    Settings; "other choices" the choices, the preview mode, the tab and the
    column's width (batch 31.1). Unticked, its part as read at the start is
    saved, so a box unticked as the window closes leaves what was remembered
    as it was, whatever was saved while it was ticked (batch 34.2); the
    window's size and place and the save folder are remembered whatever they say.

Zoom and pan
    The mouse edits the same fields a user would type in, so the fields remain
    the single source of truth (and the command line, the remembered settings
    and "Export chart" all follow). Left-drag a box to zoom to it: its width sets
    Start/End, its height sets the yield Min/Max and the right-axis Top/Bottom of
    whichever axes are drawn. Over the axes a right- or middle-drag pans, and
    Ctrl and the wheel zoom the dates about the pointer; anywhere else in the
    window (batch 59, ``window_zoom``) the drag moves the window, as its title
    bar does, and Ctrl and the wheel make everything in it larger or smaller,
    its frame with it (Ctrl and 0: the usual size). A pan or a turn of the
    wheel made while a chart is being drawn adds to the one before
    (``_awaited``). The plain wheel scrolls. "Back" undoes one zoom, pan, Unzoom or Reset;
    "◀ Earlier" and "Later ▶" move the dates by half the window, "Zoom out"
    doubles their span, as on the page (35.4, ``_move_dates``).
    "Unzoom" returns to the view before the first zoom since the last Reset
    (batch 28.2), as one more step that Back undoes (Terry, 2026-10-08: Back
    after Unzoom did nothing). Each is
    greyed while it would do nothing. The axis limits are each nation's own (the
    panel under its tab), so zooming one chart's axes leaves the other's; the
    dates are shared, as on the command line.

The hover read-out (batch 11.2, ``hover``)
    The pointer resting on a line for 0.5 s, with no button held, shows by it
    the line's name, value and date, from the lines the worker reads with
    each chart (``hover.chart_lines``); it follows the pointer along the
    lines and goes 2 s after the pointer has left them, or at once when a
    button is pressed. Its box ("Hover read-out", ``--no-hover``) draws no
    chart again: it changes nothing drawn (``PlotConfig.same_chart``).

Drawing
    Each chart is drawn exactly as the command line draws it (the same
    ``plotting.draw_country``) on an off-screen Agg figure at the configured
    pixel size, rendered to PNG, and shown scaled to fit the window (or at
    actual size). "Export chart" (Ctrl+S; "Save PNG" until batch 11.1) writes
    those same bytes as a PNG, so a saved chart is the real output, not a
    screenshot of the preview; as a JPG, PDF or SVG, the same figure saved
    again; as XLSX, CSV or TSV, the data it shows (``export``). A blank Start is the
    automatic start, found for the charts drawn together
    (``plotting.resolve_start``) each time they are drawn, so it follows the
    chosen curves (no earlier than ``config.DEFAULT_START_FLOOR``); the log
    names it.

Threading
    Fetching and drawing run on one worker thread at a time so the window stays
    responsive during downloads. The worker never touches Tk; it posts messages
    to a queue that the window polls. Its printed progress and warnings are
    captured into the log pane (``console`` routes them by thread). If the choices change while a chart is being
    drawn, the newest choices are drawn as soon as the worker is free.

    Since 54.39 (Terry, 2026-12-23) the tab in front has its chart first, in
    its final form, and the others are drawn after it, in the background
    (``redraw``); a chart nothing of whose own has changed is kept as it
    stands. ``_front`` names the tab in front for the worker, which must not
    ask Tk: a plain attribute, set on Tk's thread as a tab comes to the front.

Downloads are cached for the session (``http.enable_download_cache``), so only
the first drawing waits for the network. "Refresh" (F5) draws again with the
intraday quotes of the moment (never kept) and fetches again anything
downloaded over an hour ago (``config.DOWNLOAD_MAX_AGE_SECONDS``, the web
page's rule). Terry, 2026-10-08: one button instead of Redraw and Reload data,
a drawing after a change of the controls being automatic anyway.
"""

from __future__ import annotations

import calendar
import dataclasses
import io
import os
import queue
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
import weakref
import webbrowser
from collections.abc import Callable, Mapping, Sequence
from tkinter import filedialog, ttk
from tkinter import font as tkfont
from typing import NamedTuple

import pandas as pd
from PIL import Image, ImageTk

from matplotlib.figure import Figure

from . import export, hover, http, monitors, private_data, redraw, saved_files, window_zoom
from .config import COMPARE_KEY, EARLIEST_DATE, COMMODITY_WORDS, NATIONS, PRIVATE_INDEXES, WEB_PAGE_ADDRESS, Nation, PlotConfig
from .console import this_thread_output_to
from .export import EXPORT_CHOICES, FORMATS
from .file_reader import told
from .gui_private import BOX_TIP, PRIVATE_LABEL, PRIVATE_TOPIC
from .gui_settings import SIZE_PX as SETTINGS_SIZE_PX
from .gui_settings import READER_LABEL, SettingsWindow
from .settings import SETTINGS_HELP, SETTINGS_LABEL, SETTINGS_OPTION, SETTINGS_TOPIC, button_label, settings_in
from .frontend import (
    ALL_TICKS,
    blank_date_words,
    BACK_HELP,
    COMMAND_LINE_HELP,
    COMMAND_LINE_LABEL,
    COMMAND_LINE_TOPIC,
    EXPORT_HELP,
    EXPORT_LABEL,
    GREYABLE_OPTIONS,
    HELP_ON_ITS_FLAG,
    CHART_BLOCKS,
    CLEAR_LABEL,
    NONE_LEFT,
    NOTHING_TICKED,
    TICKS_BACK,
    ON_A_ROW_OF_ITS_OWN,
    LIMIT_COLUMNS,
    LIMITS,
    ON_ITS_LINE,
    LIMITS_HEADING,
    LIMITS_HELP,
    LIMITS_TOPIC,
    MASTER,
    MIN_CHARTS_PX,
    NATION_OPTIONS,
    DATES_TOPIC,
    REFRESH_HELP,
    REMEMBER_HELPS,
    REMEMBER_LABELS,
    REMEMBER_TITLE,
    SELECT_BLOCKS,
    SELECT_TIP,
    RESET_HELP,
    STATE_VERSION,
    TAB_TITLES,
    UNZOOM_HELP,
    Boxes,
    boxes_at_start,
    boxes_in,
    boxes_said,
    boxes_to_keep,
    WEB_PAGE_HELP,
    WEB_PAGE_LABEL,
    WEB_PAGE_TOPIC,
    WHEEL_DELAY_MS,
    WHEEL_ZOOM_FACTOR,
    ChartGeometry,
    Choices,
    HelpBlock,
    all_tick,
    all_tick_offered,
    all_tick_reason,
    block_cleared,
    block_shown,
    bound_keys,
    boxes_ticked,
    bounds_in_other_units,
    clear_tip,
    choice_is_list,
    choice_refusal,
    choice_rows,
    choice_values,
    choices_text,
    control_blocks,
    current_tab,
    drawn_payloads,
    field_hints,
    field_problems,
    dates_alone,
    greyed_line,
    greyed_reason,
    help_blocks,
    help_link_topic,
    help_text,
    idle_choices,
    in_axes,
    idle_nation_keys,
    level_letters,
    level_text,
    limit_copies,
    limits_at,
    limit_unit,
    load_state,
    master_label,
    master_text,
    master_ticked,
    nation_boxes,
    nation_of,
    nations_units,
    option_help_lines,
    topic_help_lines,
    more_section,
    option_of,
    date_buttons,
    move_dates_updates,
    pan_updates,
    pinned_since,
    same_measures,
    panel_lists,
    png_bytes,
    problem_text,
    reset_changes_nothing,
    reset_choices,
    save_state,
    saved_export_name,
    save_dialog_folder,
    saved_log_name,
    scale_dates_updates,
    select_label,
    settled_all_ticks,
    size_boxes_at_fault,
    starting_choices,
    ticks_held,
    ticks_in_force,
    trim_history,
    unzoom_target,
    wheel_zoom_text,
    with_leading_zero,
    zoom_updates,
    awaited,
    none_drawn,
    own_axis,
)
from .monitors import Rect
from .options import (
    chart_link,
    AMOUNT_BOXES,
    COMPARE_UNITS,
    EXTRA_BOXES,
    Kind,
    Option,
    by_name,
    command_line_tokens,
    config_from_choices,
    excluded_bases,
    excluded_curves,
    excluded_measures,
    margin_options,
    nation_choice,
    options_in,
    parse_auto_refresh_minutes,
    parse_date_spec,
    series_named,
    base_items_idle_reasons,
    size_text,
    with_settings,
)
# Every chart, the comparison chart's too (batch 26), drawn by one call; named as the harnesses replace it.
from .compare import CHARTS, CompareChart
from .compare import build_chart as build_figure
from .plotting import Country, resolve_start
from .refresh import Ticker, forget_old_downloads
from .tab_rows import TabRows
from .version import version_text
from .wait import OTHERS_COLOUR, WAIT_COLOUR, Figures, Wait

# The page's title too (web.PAGE_TITLE; batch 52.1, Terry, 2026-12-08, decision 204).
WINDOW_TITLE = "RatesPlot: Interest rates and related time series, by nation"
_SCRIPT_NAME = "ratesplot.py"
# Pause after the last keystroke in a text field before the chart is redrawn,
# so typing "2001" does not try to draw 2, 20 and 200 on the way.
_TEXT_REDRAW_DELAY_MS = 700
# How often the window collects messages from the worker thread.
_POLL_MS = 100
# How long the charts behind the tab in front wait at most for its chart to be on the screen (54.39).
_FRONT_SHOWN_SECONDS = 5.0
# Pause after a window resize before the preview is rescaled.
_RESIZE_DELAY_MS = 150
# How many zoom/pan steps "Back" can undo. The view before the first one is
# always kept, for Unzoom.
_HISTORY_LIMIT = 50
# The preview's mode at first and after Reset: the chart fitted to its tab.
_DEFAULT_PREVIEW = "fit"
# Initial window size as a fraction of the screen (when nothing is remembered).
_SCREEN_FRACTION = 0.9
_ERROR_FOREGROUND = "#b00020"
# The version at the column's top left (batch 11.7): small, grey, out of the way.
_VERSION_FOREGROUND = "#808080"
# The button on the title's line of a block whose boxes stand behind it (13.2).
_SELECT_STYLE = "Select.TButton"
# The message log's tag for a chart not drawn: red and bold (batch 19.4).
_NOT_DRAWN_TAG = "not drawn"
# The canvas items of the hover read-out (batch 11.2): its box, its text and the ring on the point read.
_HOVER_TAG = "hover"
_HOVER_PAD_PX = 5
# A blank field's grey value (``_Hint``), on the field's own background.
_HINT_FOREGROUND = "#8c8c8c"
# The ⓘ beside each control (batch 29.1), a link's blue, never greyed; its
# panel's text wraps at this width, about the window's tips' widest line.
_INFO_FOREGROUND = "#1a5fb4"
_INFO_WRAP_PX = 420
_FIELD_BACKGROUND = "SystemWindow" if sys.platform == "win32" else "white"
_GEOMETRY_PATTERN = re.compile(r"^(\d+)x(\d+)\+(-?\d+)\+(-?\d+)$")
# A remembered window is put back where it was if this much of its title bar
# (the band this tall below its top edge) is on a monitor: enough to grab
# and drag it. Wherever that is: another monitor, across several.
_TITLE_BAR_PX = 30
_MIN_TITLE_ON_SCREEN_PX = 100
# The column's handle (Terry, 2026-10-08: its width adjustable): the handle's
# width, and the least the charts keep beside it (the page's too, batch 54.11).
_SASH_PX = 6
_MIN_CHARTS_PX = MIN_CHARTS_PX
# The controls' frame's padding in the column.
_PANEL_PAD_PX = 8
# The columns of a block's controls this far apart (``_Flow``).
_CELL_GAP_PX = 12
# The blocks in two columns at the column's default width (Terry, 2026-10-08:
# the nations, the yields, spreads, policy and mortgages, Start and End on one
# line, the aspect tick beside the size boxes, the measure), and the
# regression segments' row whole, its tolerance after the check box.
_TWO_COLUMN_BLOCKS = ("country", "commodities", "equities", "companies", "rates", "dates", "canvas", "units", "regression")
# A date field's width in characters: room for YYYY-MM-DD.
_DATE_ENTRY_CHARS = 11
# What the drawings have taught the wait line (batch 35.1), in the settings file.
WAIT_FIGURES_KEY = "wait_figures"
# The wait line (batch 35.3): its icon's size and how often it turns; the line
# is written again each second; the gap between it and the build line.
_WAIT_ARC_PX = 14
_WAIT_ARC_MS = 80
_WAIT_ARC_STEP_DEGREES = 30
_WAIT_TICK_MS = 1000
_WAIT_GAP_PX = 10
# The Preview's note wraps at the column's width, never narrower than this.
_NOTE_WRAP_PX = 150
# Terry's wording, 2026-10-08: "Drag pointer", "right/middle click", bars between.
# Its last part, batch 59: what the same two do anywhere but over a chart's axes.
_ZOOM_HINT = (
    "Drag pointer: zoom to box | right/middle click-drag: pan | Ctrl+wheel: zoom dates | "
    "the last two off the axes: move the window, make everything in it larger or smaller (Ctrl+0: usual size)"
)
# What the two "Remember my" boxes (batches 24.6 and 55.3) govern in the remembered
# state: the settings' text among the payloads is the one's, the rest the other's,
# the chart's choices, the preview's, and the column's width (batch 31.1;
# Terry, 2026-10-28: "The default width of the main option panel ... is
# remembered for next time even with "Remember my settings" turned off.
# Probably should not be"). With a box unticked its part is left as it
# were; the rest (the window's size and place, whether it is maximized and
# on which monitor, the save folder) is kept whatever the box says (Terry,
# decision 74: "Other things that are presently remembered even with the
# option off are ok").
_OPEN_BLOCKS_KEY = "open_blocks"  # the blocks with a Select button that were open (56.8)
_SETTINGS_KEYS = ("payloads", "flags", "zoom", "tab", "keep_ratio", "column_width", _OPEN_BLOCKS_KEY)
_REMEMBER_TIPS = Boxes(REMEMBER_HELPS.settings, f"{REMEMBER_HELPS.choices} The window's size and place and the save folder are kept either way.")
# The tips of the window's buttons that the page has no match for (batch
# 31.6; the others are the page's, from ``frontend``).
_FIT_TIP = "Each chart scaled to fill its tab, keeping its shape."
_ACTUAL_TIP = "Each chart pixel for pixel, as the file it is saved as, with scroll bars."
_COPY_COMMAND_TIP = "Copy the command line, to draw the same chart from a command prompt."
_COPY_ADDRESS_TIP = "Copy the web page's address for this chart, to open it in a browser or send it to someone."
_GO_TIP = "Open this chart on the web page, in your browser."
# More's window: its inside size (batch 29.1), placed over the window (31.10).
_TOPIC_SIZE_PX = (680, 600)
# What a saved file holds, in a window of its own (batch 55).
_SAID_SIZE_PX = (640, 340)
# How long after the window is first laid out the keyboard is given back
# (batch 31.9, ``_hand_keyboard_back``): Windows makes it the active
# window as it is shown, which has happened by then.
_HAND_BACK_MS = 250
_SAVE_LOG_TIP = "Save the whole message log as a text file."


# ---------------------------------------------------------------------------
# Small widgets
# ---------------------------------------------------------------------------


class _Tooltip:
    """Show ``text`` in a small borderless window while the pointer is over ``widget``.

    Every widget given a tip is in ``tips`` with its text (batch 31.6), so a
    check can find a button or box left without one (``tools/verify_gui.py``).
    Weakly, and the text alone: a value referring to its widget would keep it.

    ``info``: the tip of a control whose ⓘ gives the same text on a click.
    Such tips are shown only while ``info_shown``, which the window's "Hover
    read-out" box sets (batch 31.7; Terry, 2026-10-28: "Some people may find
    it annoying to have the hover help constantly popping-up over every
    control, particularly since they can get the same info by clicking the
    "i"", and "It would not turn off hover help over those controls that have
    no "i""). The tips of buttons and of controls with no ⓘ are always shown.
    """

    tips: weakref.WeakKeyDictionary[tk.Widget, str] = weakref.WeakKeyDictionary()
    info_shown = True
    shown: _Tooltip | None = None  # the tip open now, if any

    def __init__(self, widget: tk.Widget, text: str, info: bool = False) -> None:
        self.widget = widget
        self.text = text
        self.info = info
        self.window: tk.Toplevel | None = None
        widget.bind("<Enter>", self._show, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        _Tooltip.tips[widget] = text

    @classmethod
    def show_info(cls, shown: bool) -> None:
        """Show the tips that repeat an ⓘ, or not (closing one open now)."""
        cls.info_shown = shown
        if not shown and cls.shown is not None and cls.shown.info:
            cls.shown._hide(None)

    def _show(self, _event: tk.Event) -> None:
        if self.window is not None or (self.info and not _Tooltip.info_shown):
            return
        _Tooltip.shown = self
        self.window = tk.Toplevel(self.widget)
        self.window.wm_overrideredirect(True)
        x = self.widget.winfo_rootx() + 16
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.window.wm_geometry(f"+{x}+{y}")
        ttk.Label(
            self.window, text=self.text, justify="left", background="#ffffe0", relief="solid", borderwidth=1, padding=4
        ).pack()

    def _hide(self, _event: tk.Event | None) -> None:
        if self.window is not None:
            self.window.destroy()
            self.window = None
        if _Tooltip.shown is self:
            _Tooltip.shown = None


class _Hint:
    """Grey text over a blank text field: the value in effect while it is blank.

    Terry, 2026-10-08 (decision 18): a blank field shows its default or
    automatic value in grey, a typed value in black (``frontend.field_hints``).
    A Tk entry has no placeholder, so the grey text is a label laid over the
    entry, never the entry's text: the field's variable stays empty, so the
    command line, the remembered settings and Back see a blank field, which
    keeps meaning "default" or "automatic". It is shown while the field is
    empty and not greyed, from the place typed text starts, two pixels to the
    right so the cursor stays visible; typing hides it, clearing the field
    brings it back, and a click on it puts the cursor in the field.
    """

    def __init__(self, entry: ttk.Entry, variable: tk.StringVar, tip: str, text: str = "") -> None:
        self.entry = entry
        self.variable = variable
        self.text = text
        self.label = tk.Label(
            entry,
            text=text,
            foreground=_HINT_FOREGROUND,
            background=_FIELD_BACKGROUND,
            font="TkTextFont",
            borderwidth=0,
            padx=0,
            pady=0,
            cursor="xterm",
        )
        self.label.bind("<Button-1>", self._click)
        _Tooltip(self.label, tip, info=True)  # its field's ⓘ gives the same
        variable.trace_add("write", lambda *_args: self.update())
        entry.bind("<Configure>", lambda _event: self.update(), add="+")

    def set(self, text: str) -> None:
        self.text = text
        self.update()

    def update(self) -> None:
        if self.text and not self.variable.get() and not self.entry.instate(["disabled"]):
            self.label.configure(text=self.text)
            try:
                left = self.entry.bbox(0)[0]  # where typed text starts (the insertion point of an empty field)
            except (tk.TclError, IndexError):
                left = 3
            self.label.place(x=left + 2, rely=0.5, anchor="w")
        else:
            self.label.place_forget()

    def _click(self, _event: tk.Event) -> None:
        self.entry.focus_set()
        self.entry.icursor("end")


class DatePicker:
    """A small month calendar under a date field. Picking a day writes ``YYYY-MM-DD`` into it.

    Year and month can be typed or stepped, so distant decades are two clicks
    away. "Blank" empties the field, which means the option's default (today,
    for the end date; for the start, ``config.DEFAULT_START_FLOOR`` or the
    first date on which every chosen curve has data, if later).
    """

    _SELECTED = "#cfe3ff"
    _TODAY = "#fff2b3"

    def __init__(self, anchor: tk.Widget, variable: tk.StringVar, kind: str, on_pick, settings: str = "") -> None:
        self.variable = variable
        self.on_pick = on_pick
        today = pd.Timestamp.today().normalize()
        try:
            self.selected = parse_date_spec(variable.get(), kind=kind) if variable.get().strip() else None
        except ValueError:
            self.selected = None
        shown = self.selected or today
        self.today = today
        self.year = tk.IntVar(value=shown.year)
        self.month = tk.StringVar(value=calendar.month_name[shown.month])

        self.top = tk.Toplevel(anchor)
        self.top.title("Pick a date")
        self.top.resizable(False, False)
        self.top.transient(anchor.winfo_toplevel())
        self.top.geometry(f"+{anchor.winfo_rootx()}+{anchor.winfo_rooty() + anchor.winfo_height() + 2}")
        self.top.bind("<Escape>", lambda _event: self.top.destroy())

        header = ttk.Frame(self.top, padding=4)
        header.pack(fill="x")
        ttk.Button(header, text="◀", width=3, command=lambda: self._step(-1)).pack(side="left")
        months = ttk.Combobox(
            header, textvariable=self.month, values=list(calendar.month_name)[1:], state="readonly", width=10
        )
        months.pack(side="left", padx=4)
        months.bind("<<ComboboxSelected>>", lambda _event: self._draw_days())
        # From the earliest date a chart shows (batch 28.3; 1900 before).
        years = ttk.Spinbox(header, from_=EARLIEST_DATE.year, to=2100, textvariable=self.year, width=6, command=self._draw_days)
        years.pack(side="left")
        years.bind("<Return>", lambda _event: self._draw_days())
        years.bind("<FocusOut>", lambda _event: self._draw_days())
        ttk.Button(header, text="▶", width=3, command=lambda: self._step(1)).pack(side="left", padx=(4, 0))

        self.days = ttk.Frame(self.top, padding=(4, 0))
        self.days.pack()
        footer = ttk.Frame(self.top, padding=4)
        footer.pack(fill="x")
        ttk.Button(footer, text="Today", command=lambda: self._pick(self.today)).pack(side="left")
        # Greyed while the field is blank already, where it would do nothing (batch 28.1).
        blank = ttk.Button(footer, text="Blank (default)", command=self._blank)
        blank.state(["!disabled"] if variable.get().strip() else ["disabled"])
        blank.pack(side="left", padx=4)
        _Tooltip(blank, f"{blank_date_words(settings).get(kind, 'automatic').capitalize()} when blank.")  # the page's tip (batch 31.6)
        ttk.Button(footer, text="Cancel", command=self.top.destroy).pack(side="right")

        self._draw_days()
        self.top.focus_set()
        self.top.grab_set()

    def _month_number(self) -> int:
        return list(calendar.month_name).index(self.month.get())

    def _year_number(self) -> int | None:
        try:
            year = int(self.year.get())
        except (tk.TclError, ValueError):
            return None
        return year if 1000 <= year <= 9999 else None

    def _step(self, months: int) -> None:
        year = self._year_number()
        if year is None:
            return
        index = year * 12 + self._month_number() - 1 + months
        self.year.set(index // 12)
        self.month.set(calendar.month_name[index % 12 + 1])
        self._draw_days()

    def _draw_days(self) -> None:
        year = self._year_number()
        if year is None:
            return
        month = self._month_number()
        for child in self.days.winfo_children():
            child.destroy()
        for column, name in enumerate(("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")):
            ttk.Label(self.days, text=name, width=4, anchor="center").grid(row=0, column=column)
        for row, week in enumerate(calendar.monthcalendar(year, month), start=1):
            for column, day in enumerate(week):
                if day == 0:
                    continue
                date = pd.Timestamp(year=year, month=month, day=day)
                background = (
                    self._SELECTED if date == self.selected else self._TODAY if date == self.today else "white"
                )
                tk.Button(
                    self.days, text=str(day), width=3, relief="flat", background=background,
                    command=lambda picked=date: self._pick(picked),
                ).grid(row=row, column=column, padx=1, pady=1)

    def _pick(self, date: pd.Timestamp) -> None:
        self.variable.set(f"{date:%Y-%m-%d}")
        self.top.destroy()
        self.on_pick()

    def _blank(self) -> None:
        self.variable.set("")
        self.top.destroy()
        self.on_pick()


class _LevelsEditor:
    """Keeps one check box per level of a nation's government and the option's letters (e.g. ``"fp"``) in step.

    See ``RatesPlotApp._add_levels_control``. The letters variable stays the
    single source of truth (for drawing, the command line, Back and the
    remembered settings); the boxes are a view of it: the nation's own
    (``Nation.level_boxes``; batch 10.5), a synonym ticking the box of the
    level it means (the UK's "n", its "m"). ``syncing`` stops the two sides'
    updates from triggering each other.
    """

    def __init__(self, payload: tk.StringVar, on_change, nation: Nation) -> None:
        self.payload = payload
        self.on_change = on_change
        self.nation = nation
        self.boxes = {letter: tk.BooleanVar(value=False) for letter, _caption in nation.level_boxes}
        self.widgets: list[ttk.Checkbutton] = []
        self.syncing = False
        self.payload.trace_add("write", lambda *_args: self.show(self.payload.get()))

    def set_state(self, state: list[str]) -> None:
        for widget in self.widgets:
            widget.state(state)

    def box_changed(self) -> None:
        if self.syncing:
            return
        self.syncing = True
        try:
            self.payload.set(level_text([letter for letter, box in self.boxes.items() if box.get()]))
        finally:
            self.syncing = False
        self.on_change()

    def show(self, text: str) -> None:
        """Show letters set from elsewhere (loading, Back, Reset) in the boxes."""
        if self.syncing:
            return
        letters = level_letters(text, self.nation)
        self.syncing = True
        try:
            for letter, box in self.boxes.items():
                box.set(letter in letters)
        finally:
            self.syncing = False


# The grid columns a heading, or a lone box in the column, spans in a list of
# tick boxes (batch 26.2): more than any row's boxes, and short of column 99,
# where a list's ⓘ ends its first row.
_SPANNED = 8


class _ChoicesEditor:
    """Keeps a list option's tick boxes (``Option.choices``) and its text (``"10y-2y,10y-3m"``) in step.

    See ``RatesPlotApp._add_choices_control``. As for the levels, the text
    stays the single source of truth; the boxes are a view of it. The last
    ticked box cannot be unticked (``refuse`` says why): drawing none is the
    curve's own box. A text "none" (a list for every chart that left this
    nation none of its items) ticks no box. A value set from elsewhere that
    has no box (a spread named on the command line) gets one, in a row "other".
    """

    def __init__(
        self, option: Option, payload: tk.StringVar, frame: ttk.Frame, on_change, refuse, nation: Nation | None = None
    ) -> None:
        self.option = option
        self.nation = nation
        self.payload = payload
        self.frame = frame
        self.on_change = on_change
        self.refuse = refuse
        self.boxes: dict[str, tk.BooleanVar] = {}
        self.widgets: list[ttk.Checkbutton | _MixedCheck] = []
        self.checks: dict[str, ttk.Checkbutton | _MixedCheck] = {}  # an ungrouped list's boxes by value
        self.rows = 0
        self.widest: dict[int, int] = {}  # each column's widest box so far, in an ungrouped list
        self.syncing = False
        # Grouped (batch 51.2; Terry's item 6 of 2026-12-01, decision 198): a list in the column whose rows are under
        # headings (the comparison's), each heading's boxes in a grid of their own that flows (``_Flow``), as many to
        # a row as the column's width gives them (``fit``), so that no group widens another's columns.
        self.grouped = nation is None and any(not boxes for _caption, boxes in option.choices)
        self.flows: list[_Flow] = []
        self.headings: list[ttk.Frame] = []
        self._group: ttk.Frame | None = None
        self.payload.trace_add("write", lambda *_args: self.show(self.payload.get()))

    def _add_grouped_row(self, caption: str, boxes: list[tuple[str, str]]) -> None:
        """A grouped list's row: a heading (a caption) starts a group of its own; its boxes flow in a grid of their own under it."""
        if caption or self._group is None:
            self._group = ttk.Frame(self.frame)
            self._group.grid(row=self.rows, column=0, sticky="w", pady=(4 if self.rows else 0, 0))
            self.rows += 1
            if caption:
                head = ttk.Frame(self._group)  # the heading, and the list's ⓘ beside the first
                head.grid(row=0, column=0, sticky="w")
                ttk.Label(head, text=caption).pack(side="left")
                self.headings.append(head)
        if not boxes:
            return
        cells = ttk.Frame(self._group)
        cells.grid(row=len(self._group.grid_slaves()), column=0, sticky="w")
        flow = _Flow(cells, pady=0)
        for value, text in boxes:
            variable = tk.BooleanVar(value=False)
            self.boxes[value] = variable
            check = ttk.Checkbutton(cells, text=text, variable=variable, command=lambda v=value: self.box_changed(v))
            _Tooltip(check, _tooltip_text(self.option), info=True)  # the list's ⓘ gives the same
            self.widgets.append(check)
            flow.add(check)
        flow.arrange(1)  # the narrowest until the column's width is known (``fit``)
        self.flows.append(flow)

    def least_width(self) -> int:
        """A grouped list's width with each group's boxes one to a row: its share of the column's narrowest (``_Flow.width_for``)."""
        return max([flow.width_for(1) for flow in self.flows] + [head.winfo_reqwidth() for head in self.headings] + [1])

    def fit(self, width: int) -> None:
        """Lay each group's boxes out in the most columns that fit ``width`` pixels (a grouped list's)."""
        for flow in self.flows:
            fitting = [columns for columns in range(1, flow.most_columns() + 1) if flow.width_for(columns) <= width]
            flow.arrange(max(fitting, default=1))

    def add_row(self, caption: str, boxes: list[tuple[str, str]]) -> None:
        """Add one row of boxes, its caption at the left; a caption with no boxes is a heading over the rows after it (batch 26.2).

        A heading, and in the column a row of one box, spans the rows' columns
        (``_SPANNED``): the comparison's "TTM interest paid on public debt"
        (decision 147) would otherwise widen the yield terms' first column, and
        the column with it. Not in a nation's panel, where a margin's field may
        stand beside a lone box. A box that ends its row and is wider than
        those above it in its column spans the columns after it, for the same
        reason: "Silver (troy oz)", under "United States", would widen the
        second column by 7 px (54.13), and "South Korea", under "France", the
        third by 28 (decision 260). Headings and captions in the text's own colour
        (batch 50.1): the grey of before read as a control turned off (Terry,
        2026-11-26, decision 189: "The word “real” appears greyed-out").
        A grouped list (the comparison's, batch 51.2) by ``_add_grouped_row``.
        """
        if self.grouped:
            self._add_grouped_row(caption, boxes)
            return
        if not boxes:
            ttk.Label(self.frame, text=caption).grid(
                row=self.rows, column=0, columnspan=_SPANNED, sticky="w", pady=(4 if self.rows else 0, 0)
            )
            self.rows += 1
            return
        ttk.Label(self.frame, text=f"{caption}:" if caption else "").grid(
            row=self.rows, column=0, sticky="w", padx=(0, 4)
        )
        span = _SPANNED if len(boxes) == 1 and self.nation is None else 1
        for column, (value, text) in enumerate(boxes, start=1):
            variable = tk.BooleanVar(value=False)
            self.boxes[value] = variable
            check = _tick_box(self.frame, text, variable, lambda v=value: self.box_changed(v))
            self.checks[value] = check
            # A mixed caption's width is not known until Tk lays it out, so a commodity's box spans always.
            if self.nation is None and column == len(boxes) and (
                isinstance(check, _MixedCheck) or check.winfo_reqwidth() > self.widest.get(column, check.winfo_reqwidth())
            ):
                span = _SPANNED - column
            elif span == 1 and not isinstance(check, _MixedCheck):
                self.widest[column] = max(self.widest.get(column, 0), check.winfo_reqwidth())
            check.grid(row=self.rows, column=column, columnspan=span, sticky="w", padx=(0, 6))
            _Tooltip(check, _tooltip_text(self.option), info=True)  # the list's ⓘ gives the same
            self.widgets.append(check)
        self.rows += 1

    def add_box(self, cell: ttk.Frame, value: str, text: str) -> None:
        """One more box of the list, at the left of ``cell``, a cell of another block of the column (``Option.choices_apart``, 56.1): the one choice still, its text the same."""
        self.boxes[value] = variable = tk.BooleanVar(value=False)
        check = _tick_box(cell, text, variable, lambda: self.box_changed(value))
        check.grid(row=0, column=0, sticky="w")
        self.checks[value] = check
        self.widgets.append(check)
        _Tooltip(check, _tooltip_text(self.option), info=True)

    def set_state(self, state: list[str]) -> None:
        for widget in self.widgets:
            widget.state(state)

    def box_changed(self, value: str) -> None:
        if self.syncing:
            return
        if self.option.one_at_a_time and self.boxes[value].get():
            # One item at a time (the balance of payments' pairs, batch 23): the others unticked.
            self.syncing = True
            try:
                for item, variable in self.boxes.items():
                    variable.set(item == value)
            finally:
                self.syncing = False
        ticked = [item for item, variable in self.boxes.items() if variable.get()]
        if not ticked and choice_is_list(self.option):
            self.boxes[value].set(True)
            self.refuse(choice_refusal(self.option))
            return
        self.syncing = True
        try:
            self.payload.set(choices_text(self.option, ticked))
        finally:
            self.syncing = False
        self.on_change()

    def show(self, text: str) -> None:
        """Show a text set from elsewhere (loading, Back, Reset) in the boxes."""
        if self.syncing:
            return
        values = choice_values(self.option, text, self.nation)
        new = [(value, value.replace("-", "–")) for value in values if value not in self.boxes]
        if new:
            self.add_row("other", new)
        self.syncing = True
        try:
            for value, variable in self.boxes.items():
                variable.set(value in values)
        finally:
            self.syncing = False


class _SizeEditor:
    """Keeps two boxes (width, height) and one ``WxH`` text variable in step.

    See ``RatesPlotApp._add_size_control``. ``syncing`` stops the three
    variables' write traces from triggering each other.
    """

    def __init__(self, payload: tk.StringVar, keep_ratio: bool) -> None:
        self.payload = payload
        self.width = tk.StringVar()
        self.height = tk.StringVar()
        self.keep_ratio = tk.BooleanVar(value=keep_ratio)
        self.ratio: float | None = None  # width / height, used while the lock is on
        self.syncing = False
        self.width.trace_add("write", lambda *_args: self._box_changed("width"))
        self.height.trace_add("write", lambda *_args: self._box_changed("height"))
        self.payload.trace_add("write", lambda *_args: self._payload_changed())

    @staticmethod
    def _number(text: str) -> int | None:
        text = text.strip()
        return int(text) if text.isdigit() and int(text) > 0 else None

    def _remember_ratio(self) -> None:
        width, height = self._number(self.width.get()), self._number(self.height.get())
        if width and height:
            self.ratio = width / height

    def lock_changed(self) -> None:
        # Ticking the lock freezes the shape the boxes have now.
        if self.keep_ratio.get():
            self._remember_ratio()

    def _box_changed(self, which: str) -> None:
        if self.syncing:
            return
        self.syncing = True
        try:
            if self.keep_ratio.get() and self.ratio:
                changed = self.width if which == "width" else self.height
                other = self.height if which == "width" else self.width
                value = self._number(changed.get())
                if value is not None:
                    other.set(str(max(1, round(value / self.ratio if which == "width" else value * self.ratio))))
                elif not changed.get().strip():
                    other.set("")
            else:
                self._remember_ratio()
            width, height = self.width.get().strip(), self.height.get().strip()
            self.payload.set(f"{width}x{height}" if width and height else width or (f"x{height}" if height else ""))
        finally:
            self.syncing = False

    def _payload_changed(self) -> None:
        """Show a ``WxH`` text set from elsewhere (loading, Back, Reset) in the boxes."""
        if self.syncing:
            return
        text = self.payload.get().strip().lower()
        if "x" in text:
            width, height = (part.strip() for part in text.split("x", 1))
        else:
            width, height = text, ""
        # One dimension alone means 4:3 on the command line; show the height it implies.
        if width.isdigit() and not height:
            height = str(round(int(width) * 3 / 4))
        elif height.isdigit() and not width:
            width = str(round(int(height) * 4 / 3))
        self.syncing = True
        try:
            self.width.set(width)
            self.height.set(height)
        finally:
            self.syncing = False
        self._remember_ratio()


class _Flow:
    """A block's controls in as many columns as fit, laid out again whenever the block's width changes.

    Terry, 2026-10-08: the column's width adjustable, its controls in two
    columns at the default width, in one when it is made narrow, in more
    when it is made wide. Each control is a cell (``add``), placed row by
    row; a cell added ``wide`` (a list of tick boxes, such as the spreads) takes a row
    of its own and starts a new run of cells. Each run fills its rows in
    turn with as many cells as fit, the rest wrapping (Terry, 2026-10-14,
    batch 15.2: "three across, where possible, and if that leaves one down
    to make a total of four, so be it", with many more nations to come).
    Until then four boxes had gone two by two at any width, never three
    and one, so the nations and the rates stayed in two columns while the
    curves took three. Each column is as wide as its widest cell, so the
    cells line up from row to row. ``sticky``: where a cell sits in its
    place, "w" (a check box beside a taller one is centred) or "nw" (the
    panel under each tab, whose lists differ in height and whose labels
    stay on one line; batch 10). ``pady``: the space above and below each
    cell (none in the panel, which kept its height as a grid of columns).
    A cell added with ``starts`` begins a row, whatever room is left on the
    one before: a box whose list takes the row under it, indented from the
    block's edge, where the list would otherwise stand under another box
    (54.54: "Inflation adjusted" under "Population", beside which "Exchange
    rates" stood).
    """

    def __init__(self, frame: ttk.Frame, sticky: str = "w", pady: int = 1) -> None:
        self.frame = frame
        self.sticky = sticky
        self.pady = pady
        self.cells: list[tuple[tk.Widget, bool]] = []
        self.starts: set[tk.Widget] = set()  # the cells that begin a row
        self.columns = 0  # the most columns that fit, as last laid out
        self.shown = True  # False: its cells taken out, their places still worked out (``show``)

    def add(self, cell: tk.Widget, wide: bool = False, *, starts: bool = False) -> None:
        self.cells.append((cell, wide))
        if starts:
            self.starts.add(cell)

    def most_columns(self) -> int:
        """The most columns any run of cells can use: as many as its cells."""
        return max(1, max((len(run) for run in self._runs()), default=1))

    def _runs(self) -> list[list[tk.Widget]]:
        """The runs of cells between the wide ones, a cell that begins a row beginning one."""
        runs: list[list[tk.Widget]] = [[]]
        for cell, wide in self.cells:
            if wide or cell in self.starts:
                runs.append([])
            if not wide:
                runs[-1].append(cell)
        return [run for run in runs if run]

    def _places(self, columns: int) -> list[tuple[tk.Widget, int, int, bool]]:
        """Each cell's row and column with up to ``columns`` columns: (cell, row, column, wide)."""
        places: list[tuple[tk.Widget, int, int, bool]] = []
        row = 0
        run: list[tk.Widget] = []

        def place_run() -> None:
            nonlocal row
            if not run:
                return
            across = min(columns, len(run))  # each row full before the next
            rows = -(-len(run) // across)
            for index, cell in enumerate(run):
                places.append((cell, row + index // across, index % across, False))
            row += rows
            run.clear()

        for cell, wide in self.cells:
            if wide:
                place_run()
                places.append((cell, row, 0, True))
                row += 1
            else:
                if cell in self.starts:
                    place_run()
                run.append(cell)
        place_run()
        return places

    def _column_widths(self, columns: int, beside: bool = False) -> tuple[dict[int, int], int]:
        """The widths of the columns of cells with up to ``columns`` columns, and of the widest cell taking a row; ``beside``: a box and its field counted side by side."""
        widths: dict[int, int] = {}
        wide = 0
        for cell, _row, column, is_wide in self._places(columns):
            # A cell that flows within (the comparison's grouped list, batch 51.2) gives the least it can take; a box
            # and its field (54.15) theirs one under the other, unless counted ``beside``.
            if beside and isinstance(cell, _BoxAndField):
                needed = cell.beside_width()
            else:
                needed = cell.least_width() if hasattr(cell, "least_width") else cell.winfo_reqwidth()
            if is_wide:
                wide = max(wide, needed)
            else:
                widths[column] = max(widths.get(column, 0), needed)
        return widths, wide

    def width_for(self, columns: int, beside: bool = False) -> int:
        """Return the width the cells need with up to ``columns`` columns (the block's padding and border not included); ``beside``: each box with its field beside it (54.15)."""
        widths, wide = self._column_widths(columns, beside)
        return max(wide, sum(widths.values()) + _CELL_GAP_PX * max(0, len(widths) - 1))

    def fit(self, width: int) -> None:
        """Lay the cells out in the most columns that fit in a block ``width`` pixels wide (its frame's width)."""
        inner = width - _block_overhead(self.frame)
        fitting = [columns for columns in range(1, self.most_columns() + 1) if self.width_for(columns) <= inner]
        self.arrange(max(fitting, default=1))
        self._fit_fields(inner)

    def _fit_fields(self, inner: int) -> None:
        """Each box with its field (54.15): the field beside the box where its column can take both, under it otherwise.

        The columns as laid out, each as wide as its widest cell at the least it
        can take; what the block has to spare widens the column of a box whose
        field goes beside it, one after another.
        """
        pairs = [(cell, column) for cell, _row, column, wide in self._places(self.columns) if isinstance(cell, _BoxAndField) and not wide]
        if not pairs:
            return
        widths, _wide = self._column_widths(self.columns)
        spare = inner - (sum(widths.values()) + _CELL_GAP_PX * max(0, len(widths) - 1))
        for cell, column in pairs:
            room = widths.get(column, 0) + max(0, spare)
            beside = cell.beside_width() <= room
            cell.lay_out(beside)
            if beside:
                spare -= max(0, cell.beside_width() - widths.get(column, 0))
                widths[column] = max(widths.get(column, 0), cell.beside_width())

    def arrange(self, columns: int) -> None:
        if columns == self.columns:
            return
        self.columns = columns
        if self.shown:
            self._place()

    def show(self, shown: bool) -> None:
        """Put the cells in their places, or take them out (13.2, a block's boxes behind its button). A flow taken out still says how
        wide it would be (``width_for``), so the column's width is the same either way."""
        if shown == self.shown:
            return
        self.shown = shown
        if shown:
            self._place()
        else:
            for cell, _wide in self.cells:
                cell.grid_forget()

    def _place(self) -> None:
        """Each cell in its row and column, with the most columns that fit."""
        places = self._places(max(1, self.columns))
        used = max((column for _cell, _row, column, wide in places if not wide), default=0) + 1
        for cell, row, column, wide in places:
            if wide:
                cell.grid(row=row, column=0, columnspan=used, sticky="w", pady=1, padx=0)
            else:
                cell.grid(row=row, column=column, columnspan=1, sticky=self.sticky, pady=self.pady, padx=(0, _CELL_GAP_PX if column < used - 1 else 0))

    def used_columns(self) -> int:
        """How many columns the cells are in now."""
        return max((int(cell.grid_info().get("column", 0)) + 1 for cell, wide in self.cells if not wide and cell.grid_info()), default=1)


class _SelectHead(NamedTuple):
    """A block whose boxes stand behind a button (13.2), and what is on its title's line."""

    flow: _Flow
    button: ttk.Button  # "Select", or "Close" while the boxes are shown
    ticked: ttk.Label  # how many are
    thin: ttk.Frame  # what keeps the block a line high while they aren't
    clear: ttk.Button  # "Clear all" (56.8), there while they are shown


class _BoxAndField(ttk.Frame):
    """A flag's box and its text field, one cell of a block's flow (batch 54.15): the field beside the box where the column can take both, else under it.

    Terry, 2026-12-18: "the ‘<box> minutes’ control element that pertains to
    the ‘Automatic refresh’ tick box seems to migrate to different columns
    independently of each other. We should keep them paired as we do ‘Seas.
    adj.’ and ‘Price index (CPI)’." From 2026-10-08 to 9.50 the field was a
    cell of its own after the box's (so that it went under the box in a narrow
    column), and with several columns it could land in another column or row.
    So the automatic refresh's minutes and the regression's tolerance. Under
    the box the field is indented as a list under its flag is (22 px); beside
    it, the flow's gap between them, as when they were two cells.
    """

    INDENT_PX = 22

    def __init__(self, master: tk.Widget) -> None:
        super().__init__(master)
        self.box = ttk.Frame(self)
        self.field = ttk.Frame(self)
        self.beside: bool | None = None
        self.lay_out(True)  # as the two cells stood at the window's default width

    def least_width(self) -> int:
        """The width it needs with the field under the box."""
        return max(self.box.winfo_reqwidth(), self.INDENT_PX + self.field.winfo_reqwidth())

    def beside_width(self) -> int:
        """The width it needs with the field beside the box."""
        return self.box.winfo_reqwidth() + _CELL_GAP_PX + self.field.winfo_reqwidth()

    def lay_out(self, beside: bool) -> None:
        """Put the field beside the box, or under it."""
        if beside == self.beside:
            return
        self.beside = beside
        self.box.grid(row=0, column=0, sticky="w")
        if beside:
            self.field.grid(row=0, column=1, sticky="w", padx=(_CELL_GAP_PX, 0))
        else:
            self.field.grid(row=1, column=0, columnspan=2, sticky="w", padx=(self.INDENT_PX, 0))


_overheads: dict[str, int] = {}


def _block_overhead(frame: ttk.Frame) -> int:
    """Return how much of a block's width its padding and border take, measured once per kind of frame."""
    kind = frame.winfo_class()
    if kind not in _overheads:
        probe = type(frame)(frame.master, padding=frame.cget("padding"))
        inner = tk.Frame(probe, width=100, height=1)
        inner.pack()
        probe.update_idletasks()
        _overheads[kind] = probe.winfo_reqwidth() - 100
        probe.destroy()
    return _overheads[kind]


# Gold's and silver's names in italics in the window (decision 243; Terry, 2026-12-22: "in the app text labels and control
# labels"): the styles of a tick box and of a word beside one (``_italic_styles``). ttk gives a widget one font, so a
# caption of both kinds is several widgets (``_MixedCheck``); a tab's is its own label's (``tab_rows``).
_ITALIC_CHECK_STYLE = "Italic.TCheckbutton"
_ITALIC_LABEL_STYLE = "Italic.TLabel"


def _italic_styles(style: ttk.Style) -> tkfont.Font:
    """Make the italic styles, in the window's own font, and return their font, for the window to keep: Tk forgets a named font no Python object holds."""
    font = tkfont.nametofont("TkDefaultFont").copy()
    font.configure(slant="italic")
    for name in (_ITALIC_CHECK_STYLE, _ITALIC_LABEL_STYLE):
        style.configure(name, font=font)
    return font


class _MixedCheck(ttk.Frame):
    """A tick box whose caption is upright in places and italic in others: the box with its first words, a label for each of the others, every one of which ticks it.

    ``parts``: (words, italic) each. ``state`` greys them together, as a
    ``ttk.Checkbutton``'s does; ``text`` is the whole caption.
    """

    def __init__(self, parent: tk.Misc, parts: Sequence[tuple[str, bool]], variable: tk.BooleanVar, command: Callable[[], None]) -> None:
        super().__init__(parent)
        (first, italic), *others = parts
        self.text = " ".join(words for words, _italic in parts)
        self.box = ttk.Checkbutton(
            self, text=first, variable=variable, command=command, style=_ITALIC_CHECK_STYLE if italic else "TCheckbutton")
        self.box.pack(side="left")
        self.words = [ttk.Label(self, text=words, style=_ITALIC_LABEL_STYLE if italic else "TLabel") for words, italic in others]
        for label in self.words:
            label.pack(side="left")
            label.bind("<Button-1>", lambda _event: self.box.invoke())

    def state(self, statespec: Sequence[str] | None = None):
        if statespec is None:
            return self.box.state()
        for label in self.words:
            label.state(statespec)
        return self.box.state(statespec)

    def instate(self, statespec: Sequence[str], *args, **kwargs):
        return self.box.instate(statespec, *args, **kwargs)

    def invoke(self) -> None:
        self.box.invoke()

    def cget(self, key: str):
        return self.text if key == "text" else super().cget(key)


def _panel_texts(nation: Nation) -> list[tuple[str, bool]]:
    """The keys of the texts under ``nation``'s tab, in its controls' order, each with whether it is typed in a field: its lists, a margin after the list it stands in, its limits."""
    texts: list[tuple[str, bool]] = []
    for option in panel_lists(nation):
        texts.append((nation_choice(nation, option), False))
        if option.fields == ("mortgage_terms",):
            offered = {value for _caption, boxes in choice_rows(option, "", nation) for value, _text in boxes}
            texts += [(nation_choice(nation, margin), True) for term, margin in margin_options().items() if term in offered]
    return texts + [(nation_choice(nation, by_name(name)), True) for names in LIMIT_COLUMNS for name in names]


def _caption_parts(text: str) -> list[tuple[str, bool]]:
    """A caption's parts for ``_MixedCheck``: a commodity's name apart, italic."""
    parts = re.split(rf"\b({COMMODITY_WORDS})\b", text)
    return [(words.strip(), place % 2 == 1) for place, words in enumerate(parts) if words.strip()]


def _tick_box(parent: tk.Misc, text: str, variable: tk.BooleanVar, command: Callable[[], None]) -> ttk.Checkbutton | _MixedCheck:
    """A tick box captioned ``text``, a commodity's name in it in italics."""
    if re.search(rf"\b({COMMODITY_WORDS})\b", text):
        return _MixedCheck(parent, _caption_parts(text), variable, command)
    return ttk.Checkbutton(parent, text=text, variable=variable, command=command)


def _tooltip_text(option: Option, key: str | None = None) -> str:
    """Return an option's group notes, its help text, a nation's own lines where ``key`` is its control (batch 50.3) and its command-line spelling, one per line."""
    return "\n".join(option_help_lines(option, key))


def _heading_mark(heading: str) -> str:
    """The Text mark at a help topic's heading ``heading`` (batch 50.3): letters, digits and underscores alone, as an index's mark must be."""
    return "heading_" + re.sub(r"\W", "_", heading)


def _render_help(text: tk.Text, blocks: list[HelpBlock], open_topic: Callable[[str], None]) -> None:
    """Put a help topic's blocks into ``text`` (batch 29.1): headings larger and bold, items bulleted, links clickable.

    Each link a tag of its own, opened by a click: a link to another topic
    (``?help=TOPIC``, batch 29.2) by ``open_topic``, in that topic's window;
    any other in the browser (``webbrowser``). The program's own topics name
    no file on this machine.
    """
    base = window_zoom.usual_font(text, "TkTextFont")  # the window it is in puts it at the size of everything (``window_zoom.adopt``)
    size = abs(int(base["size"])) or 10
    text.configure(font=(base["family"], size), spacing3=6)
    text.tag_configure("h1", font=(base["family"], size + 5, "bold"), spacing1=4, spacing3=8)
    text.tag_configure("h2", font=(base["family"], size + 2, "bold"), spacing1=8, spacing3=4)
    text.tag_configure("bold", font=(base["family"], size, "bold"))
    text.tag_configure("code", font=("Consolas", size))
    text.tag_configure("item", lmargin1=12, lmargin2=26, spacing3=3)
    text.tag_configure("link", foreground=_INFO_FOREGROUND, underline=True)
    for number, block in enumerate(blocks):
        if block.kind == "heading":
            tags: tuple[str, ...] = ("h1" if block.level == 1 else "h2",)
            # Where More from a nation's panel scrolls to (batch 50.3, ``GUI._scroll_topic``).
            mark = _heading_mark("".join(span.text for span in block.spans))
            text.mark_set(mark, "end-1c")
            text.mark_gravity(mark, "left")
        elif block.kind == "item":
            tags = ("item",)
            text.insert("end", "•  ", tags)
        else:
            tags = ()
        for place, span in enumerate(block.spans):
            if span.style == "link":
                link = f"link-{number}-{place}"
                topic = help_link_topic(span.url)
                if topic is not None:
                    text.tag_bind(link, "<Button-1>", lambda _event, topic=topic: open_topic(topic))
                else:
                    text.tag_bind(link, "<Button-1>", lambda _event, url=span.url: webbrowser.open(url))
                text.tag_bind(link, "<Enter>", lambda _event: text.configure(cursor="hand2"))
                text.tag_bind(link, "<Leave>", lambda _event: text.configure(cursor="arrow"))
                text.insert("end", span.text, (*tags, "link", link))
            else:
                text.insert("end", span.text, (*tags, span.style) if span.style else tags)
        text.insert("end", "\n", tags)


def _enable_windows_dpi_awareness() -> None:
    """Ask Windows to render this process at native resolution.

    Without it, on a scaled display (e.g. 150 %) Windows stretches the whole
    window as a bitmap and the chart preview turns blurry. Purely cosmetic, so
    if the call is unavailable (older Windows) the window simply stays as it
    would otherwise be, and a note is printed.
    """
    if sys.platform != "win32":
        return
    import ctypes

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError) as exc:
        print(f"Note: could not enable high-DPI rendering ({exc}); the preview may look soft.")


def _keep_windows_from_ghosting() -> None:
    """Ask Windows not to put a "ghost" over this process's windows while they are silent, or Tk crashes on closing one.

    A window that takes no message for 5 s is "not responding", and Windows
    covers it with a ghost, a picture of it that can be moved. Tk 9.0.4
    then ends the program with an access violation when one of several open
    windows is destroyed (batch 54.47): destroying a ghosted window doesn't
    tell Tk that it is hidden, so ``TkWmDeadWindow`` still counts it among
    the windows open, Windows lists one fewer, and Tk reads the entry left
    unfilled. Closing this window with help pages open did it on a busy
    computer, since taking the controls down, all in one call, took more than
    5 s. Lost with the ghost: a window that is silent can't be moved until it
    answers again. For the life of the process; nothing to do off Windows.
    """
    if sys.platform != "win32":
        return
    import ctypes

    try:
        ctypes.windll.user32.DisableProcessWindowsGhosting()
    except (AttributeError, OSError) as exc:
        print(f"Note: could not turn off Windows' ghost windows ({exc}); closing the window while the computer is busy may end in a crash.")


# ---------------------------------------------------------------------------
# The window
# ---------------------------------------------------------------------------


class RatesPlotApp:
    """The main window.

    Build with a Tk root, the starting choices (see ``starting_choices``),
    notes to show in the log, and the remembered window state.
    """

    def __init__(
        self,
        root: tk.Tk,
        choices: Choices,
        notes: list[str] | None = None,
        state: dict | None = None,
        normal_geometry: str | None = None,
        remember: Boxes | None = None,
        from_reset: bool = False,
        on_compare: bool = False,
    ) -> None:
        _keep_windows_from_ghosting()
        self.root = root
        self.messages: queue.Queue = queue.Queue()
        state = state or {}
        # The window's size and place when neither maximized nor minimized,
        # remembered with whether it is maximized (``_window_configured``);
        # ``normal_geometry`` is the one it was given, for a window that
        # starts maximized.
        self._normal_geometry = normal_geometry
        self._maximized = root.state() == "zoomed"
        root.bind("<Configure>", self._window_configured, add="+")

        # Controls, keyed by option name.
        self.payload_vars: dict[str, tk.StringVar] = {}
        self.flag_vars: dict[str, tk.BooleanVar] = {}
        self.flag_boxes: dict[str, ttk.Checkbutton] = {}
        self.value_labels: dict[str, ttk.Label] = {}
        self.value_entries: dict[str, ttk.Entry] = {}
        self.size_editors: dict[str, _SizeEditor] = {}
        self.size_entries: dict[str, tuple[ttk.Entry, ttk.Entry]] = {}  # the width and height boxes
        self.level_editors: dict[str, _LevelsEditor] = {}
        self.choice_editors: dict[str, _ChoicesEditor] = {}
        # The grey values of the text fields (keyed as payload_vars), and of the size boxes.
        self.hints: dict[str, _Hint] = {}
        self.size_hints: list[_Hint] = []
        # Right of each nation's axis limit box (batch 18), keyed as its
        # field ("us:max"): its unit, and its "All" box, whose tick is one
        # flag for every nation's box of the limit ("all-max", in flag_vars).
        self.unit_labels: dict[str, ttk.Label] = {}
        self.all_boxes: dict[str, ttk.Checkbutton] = {}
        # Help beside each control (batch 29.1, decision 76): its ⓘ, keyed as
        # its control; the ⓘ's panel open now (one at a time), and the More
        # window open for each topic (one each).
        self.info_marks: dict[str, ttk.Label] = {}
        self.info_panel: tk.Toplevel | None = None
        self.info_shown: tuple[str, str, str] | None = None  # the open panel's key, tip and reason
        self.topic_windows: dict[str, tk.Toplevel] = {}
        self.topic_texts: dict[str, tk.Text] = {}  # each topic window's text, scrolled to a section (batch 50.3)
        for tick in ALL_TICKS:
            self.flag_vars[tick] = tk.BooleanVar(value=False)
        # The private indexes' ticks (batch 57.1), by key, once Private data is open. ⚑ Never among flag_vars: what is written from
        # the choices (the command line, the web address, what is remembered, Back) must not name one.
        self.private_vars: dict[str, tk.BooleanVar] = {}
        # The master currency (batch 30.2): its one text, and its box in each
        # nation's panel, keyed by the nation, ticked where the text names
        # that nation's currency.
        self.payload_vars[MASTER] = tk.StringVar()
        # The program's own rules changed (batch 55): their one text, and the window that shows them, once opened.
        self.payload_vars[SETTINGS_OPTION] = tk.StringVar()
        self.settings_window: SettingsWindow | None = None
        self.said_window: tk.Toplevel | None = None  # what a file holds, the last asked about
        self.master_vars: dict[str, tk.BooleanVar] = {}
        self.master_boxes: dict[str, ttk.Checkbutton] = {}
        # The ticks a Clear all that left nothing to draw took off (56.8): the charts' own until something is ticked (``_snapshot``).
        self._held_ticks: dict[str, bool] | None = None
        # Limit boxes blanked by typing, not yet by Return or by leaving the
        # box: their "All" waits (decision 47).
        self._blanked: set[str] = set()

        # Per-country preview state, keyed by Country.key.
        self.tabs: dict[str, ttk.Frame] = {}
        # The panel under each tab: its cells, as many to a row as fit (batch 10).
        self.panel_flows: dict[str, _Flow] = {}
        # A nation's controls are made when its tab is first shown (12.2, ``_make_panel``): those not yet made, by the
        # tab's key. ⚑ Until then its texts are in payload_vars as every other's, and nothing of it is in the tables of
        # widgets above. What it will show that no text holds: each list's texts so far (one naming an item without a
        # box gives it one, which stays), the fields' grey values, and which fields are marked wrong.
        self._unmade: dict[str, Nation] = {}
        self._listed: dict[str, dict[str, None]] = {}
        self._hint_texts: dict[str, str] = {}
        self._problems: dict[str, str] = {}
        self.canvases: dict[str, tk.Canvas] = {}
        self.scrollbars: dict[str, tuple[ttk.Scrollbar, ttk.Scrollbar]] = {}
        self.pngs: dict[str, bytes] = {}
        # Each chart's figure and the config it was drawn with, for Export chart (batch 11.1).
        self.figures: dict[str, tuple[Figure, PlotConfig]] = {}
        # The type last chosen in Export chart's dialog, by its caption: the next opens on it.
        self.export_type = tk.StringVar(self.root, value=EXPORT_CHOICES[0][0])
        # The folder last saved to by either save dialog, remembered with the settings (batch 11.5).
        remembered = state.get("save_folder")
        self._save_folder: str | None = remembered if isinstance(remembered, str) else None
        # The files this window has saved, from its opening to its closing,
        # and where one went that was not the name picked (batch 33).
        self._saved_files = export.SavedFiles(say=self._note_saved)
        self._saved_note = ""
        # Started with --no-ver (batch 37.2), which no control shows: kept to the
        # window's closing, through Reset and Back, in what it draws and writes.
        self._no_version = choices[1].get("version") is False
        # The two "Remember my" boxes (batches 24.6 and 55.3): as they were
        # kept, or as the command line leaves them at the start (batch 38,
        # ``frontend.boxes_at_start``); and the settings read at the start,
        # of which a box unticked puts its part back (``_remember``, batch 34.2).
        self._boxes_kept = boxes_in(state)
        self._boxes_at_start = self._boxes_kept if remember is None else remember
        self.remember = Boxes(*(tk.BooleanVar(self.root, value=ticked) for ticked in self._boxes_at_start))
        self._settings_at_start = {key: state[key] for key in _SETTINGS_KEYS if key in state}
        self.images: dict[str, Image.Image] = {}
        self.photos: dict[str, ImageTk.PhotoImage] = {}  # Tk shows an image only while a reference exists
        self.geometry: dict[str, ChartGeometry | None] = {}
        # Where each preview image sits on its canvas: (scale, left, top) in canvas coordinates.
        self.placement: dict[str, tuple[float, float, float]] = {}
        # How far pans not yet drawn have left it off that place (batch 59), and the limits they ask for: the texts
        # written, and the geometry with its axes so pinned.
        self.moved: dict[str, tuple[float, float]] = {}
        self._limits_awaited: dict[str, tuple[dict[str, str], ChartGeometry]] = {}
        self._zoomed_after: str | None = None  # what waits for the window to be laid out at another factor (``_window_zoomed``)
        # The charts whose picture is made once their tab is shown (``_holds_its_picture``).
        self._pictures_waiting: set[str] = set()
        # The hover read-out (batch 11.2): each chart's lines as it reads them,
        # the tab the pointer was last over, and its timing.
        self.hover_lines: dict[str, hover.ChartLines | None] = {}
        self._hover_key: str | None = None
        self.hover = hover.Controller(self.root.after, self.root.after_cancel, self._show_reading, self._hide_reading)

        # The wait line (batch 35.1, 35.3): what the drawings have taught it, kept
        # in the settings file; the wait under way; its timers; the icon's angle.
        self._wait_figures = Figures(state.get(WAIT_FIGURES_KEY))
        self._wait: Wait | None = None
        self._wait_after: str | None = None
        self._arc_after: str | None = None
        self._arc_angle = 90

        # Drawing state.
        self.rendering = False
        self.pending: tuple[PlotConfig, Choices] | None = None
        self._pending_forced = False  # a Refresh came during a drawing: draw again after it, even the same choices
        self._stop = threading.Event()  # the drawing under way left behind by a change of the controls (batch 54.9)
        self.shown_config: PlotConfig | None = None
        # The shown charts' config with the automatic start filled in (the
        # dates they were drawn for); shown_config keeps a blank start blank.
        self.drawn_config: PlotConfig | None = None
        self.target_config: PlotConfig | None = None  # what the worker is drawing now
        # What the charts on the tabs were made from (54.39, ``redraw``), by tab: a drawing keeps those that would come
        # out the same. With each, the choices it was drawn for, which a zoom on it reads, and the sources it was drawn
        # from by their last good copies; and the dates found last.
        self._made: dict[str, redraw.Made] = {}
        self._drawn_for: dict[str, PlotConfig] = {}
        self._copies: dict[str, list[str]] = {}
        self._dates: redraw.Dates | None = None
        self._front: str | None = None  # the tab in front, for the worker (``_mark_front``)
        self._front_on_screen = threading.Event()  # its new chart is on the screen: the worker goes on with the others
        # A nation ticked by hand: its tab is made current once its chart is drawn (batch 17.4).
        self._ticked_nation: str | None = None
        self.rendering_choices: Choices | None = None
        self.drawn_choices: Choices | None = None
        # The choices of the last drawing with a curve, which the "Remember
        # my" boxes save: a chart with no curve is not remembered, as on the
        # page (``web.kept_line``; Terry, 2026-11-03).
        self.kept_choices: Choices | None = None
        self._text_after_id: str | None = None
        self._resize_after_ids: dict[str, str] = {}
        # The automatic refresh (batch 11.3): its timer, the minutes it runs
        # at (None: not running), and whether each tick draws again.
        self._auto_after_id: str | None = None
        self._auto_minutes: int | None = None
        self._auto_ticker = Ticker()
        self._loading = False
        # The text fields changed by hand, oldest first: a problem between two
        # (Min not below Max) is put on the one changed last (field_problems).
        self._changed: list[str] = []

        # Mouse state.
        # Each step Back can undo: the choices before it, and for a Reset the
        # preview's settings before it too (``_preview_settings``).
        self.history: list[tuple[Choices, tuple[str, dict[str, bool]] | None]] = []
        self._drag: dict | None = None
        self._wheel: dict | None = None

        # From Reset's values (a series named, batch 38.3), the preview's too, as Reset sets them (``_reset``).
        zoom = None if from_reset else state.get("zoom")
        self.zoom = tk.StringVar(value=zoom if zoom in ("fit", "actual") else _DEFAULT_PREVIEW)
        self.command = tk.StringVar()
        self.web_address = tk.StringVar()  # the same chart on the web page (batch 31.3)
        self.status = tk.StringVar(value="Starting …")

        self._build_layout()
        # Ctrl and the wheel, and a right or middle drag, off a chart's axes: everything in the window larger or smaller, and the
        # window moved (batch 59). Its size when last closed, and how large everything was in it.
        self.window_zoom = window_zoom.WindowZoom(root, self.canvases.values, self._window_zoomed, (self._italic_font.name,))
        factor = window_zoom.kept_factor(state, normal_geometry)
        # A click anywhere settles a limit box blanked by typing (decision 47):
        # a click on a widget that takes no focus leaves the box no FocusOut.
        # ⚑ Tk calls, of what is bound to every widget, the most particular alone: so what the zoom binds for the
        # right and middle buttons, and for Ctrl and the wheel, has this and the wheel's below bound beside it.
        for sequence in ("<ButtonPress>", "<ButtonPress-2>", "<ButtonPress-3>"):
            self.root.bind_all(sequence, self._clicked_anywhere, add="+")
        # A turn of the wheel over a window of this program gives it the
        # keyboard, as a click does (batch 31.9); run_gui turns it on, so a
        # window a test drives with made-up turns takes nothing.
        self.wheel_takes_keyboard = False
        for sequence in ("<MouseWheel>", "<Control-MouseWheel>"):
            self.root.bind_all(sequence, self._wheel_takes_keyboard, add="+")
        self._set_column_width(state.get("column_width"), larger=factor > 1.0)
        if factor != 1.0:
            self.window_zoom.contents(factor)
            self._window_zoomed(factor)
        # The tips that repeat an ⓘ follow the "Hover read-out" box (batch
        # 31.7), however it is set: a click, the command line, Back, Reset.
        hover_box = self.flag_vars["hover"]
        hover_box.trace_add("write", lambda *_args: _Tooltip.show_info(hover_box.get()))
        self._load_choices(choices)
        kept_open = [] if from_reset else state.get(_OPEN_BLOCKS_KEY)
        for key in kept_open if isinstance(kept_open, list) else ():
            if isinstance(key, str) and key in self.select_heads:  # as they were left (56.8), but closed where the command line names a series
                self.show_boxes(key, True)
        _Tooltip.show_info(hover_box.get())
        for name, keep in ({} if from_reset else state.get("keep_ratio", {})).items():
            if name in self.size_editors and isinstance(keep, bool):
                self.size_editors[name].keep_ratio.set(keep)
        # Reset is greyed at the defaults, the preview's two settings among
        # them, which change without a drawing (batch 28.1).
        self.zoom.trace_add("write", lambda *_args: self._update_view_buttons())
        for editor in self.size_editors.values():
            editor.keep_ratio.trace_add("write", lambda *_args: self._update_view_buttons())
        # A command line naming the comparison opens on it (54.29), as the page's address does; else the tab remembered.
        front = COMPARE_KEY if on_compare else state.get("tab")
        if front in self.tabs:
            self.notebook.select(self.tabs[front])
        for note in notes or []:
            self._append_log(note + "\n")
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self._poll_id = self.root.after(_POLL_MS, self._poll)
        self.request_redraw()

    # -- layout -------------------------------------------------------------

    def _build_layout(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        # The control column and the charts side by side, with a handle
        # between them that sets the column's width (Terry, 2026-10-08: "The
        # ability to adjust the horizontal width of the main options pane").
        # The width is remembered while "other choices" is ticked (``_remember``, batch 31.1).
        background = ttk.Style(self.root).lookup("TFrame", "background") or None
        self.paned = tk.PanedWindow(
            self.root,
            orient="horizontal",
            sashwidth=_SASH_PX,
            sashrelief="raised",
            borderwidth=0,
            background=background,
            opaqueresize=True,
        )
        self.paned.grid(row=0, column=0, sticky="nsew")
        self.column, top, panel, pinned = self._build_control_column(self.paned)
        # The version, small and grey at the column's top left (batch 11.7);
        # right of it, or under it where the column is too narrow, the wait line while a chart is drawn (batch 35.3).
        head = ttk.Frame(top)
        head.pack(fill="x", pady=(0, 2))
        self.version_label = ttk.Label(head, text=version_text(), foreground=_VERSION_FOREGROUND, font=("TkDefaultFont", 8))
        self.version_label.grid(row=0, column=0, sticky="w")
        self._build_wait_line(head, background)
        self._build_option_controls(panel)
        self._build_actions(top, panel, pinned)
        self._build_log(panel)
        # The controls' frame is given its height by the column's fit, so a
        # block that grows after it (laid out in columns once its width is
        # known) changes no size of the frame's and leaves the scroll region
        # short: the column's foot out of reach in a short window (found
        # 2026-10-28, after 31.2's bar above the controls took away the
        # resize that used to refresh it). A block's own size changes when
        # it grows or is squeezed, so each block refreshes the fit.
        for block in panel.winfo_children():
            block.bind("<Configure>", lambda _event: self._fit_column(), add="+")

        charts = ttk.Frame(self.paned, padding=(2, 8, 8, 8))
        charts.rowconfigure(1, weight=1)
        charts.columnconfigure(0, weight=1)
        # The notebook holds the charts' pages; its tabs are drawn above it, in as many rows as they need (56.4).
        self.tab_rows = TabRows(charts, self._italic_font)
        self.tab_rows.grid(row=0, column=0, sticky="ew")
        self.notebook = self.tab_rows.notebook
        self.notebook.grid(row=1, column=0, sticky="nsew")
        for country in CHARTS:
            self._build_tab(country)
        # A tab's controls come with it the first time (12.2): before a click, the wheel or a key brings it to the front, and
        # however else it got there. The column's blocks follow the tab in front (batch 26.2), from the first.
        self.tab_rows.before_front(self._make_panel)
        self.notebook.bind("<<NotebookTabChanged>>", lambda _event: self._make_panel(self._current_tab_key()), add="+")
        self.notebook.bind("<<NotebookTabChanged>>", self._show_blocks, add="+")
        self.notebook.bind("<<NotebookTabChanged>>", self._picture_shown, add="+")
        self._show_blocks()
        self.paned.add(self.column, stretch="never")
        self.paned.add(charts, stretch="always", minsize=_MIN_CHARTS_PX)

        bar = ttk.Frame(self.root, padding=(8, 0, 8, 6))
        bar.grid(row=1, column=0, sticky="ew")
        bar.columnconfigure(1, weight=1)
        # The command line, and under it the same chart's address on the web
        # page, each with its own Copy (batch 31.3; Terry, 2026-10-28: "another
        # line under it that shows the equivalent URL to launch the web
        # version, with another "Copy" button"). Each label has its ⓘ, and the
        # label and the line their tip, as a control has (Terry, 2026-10-29).
        for row, (label, variable, copy, tip, help_, topic) in enumerate((
            (COMMAND_LINE_LABEL, self.command, self._copy_command, _COPY_COMMAND_TIP, COMMAND_LINE_HELP, COMMAND_LINE_TOPIC),
            (WEB_PAGE_LABEL, self.web_address, self._copy_web_address, _COPY_ADDRESS_TIP, WEB_PAGE_HELP, WEB_PAGE_TOPIC),
        )):
            head = ttk.Frame(bar)
            head.grid(row=row, column=0, sticky="w")
            name = ttk.Label(head, text=label + ":")
            name.pack(side="left")
            self._info_mark(head, topic, None, help_, title=label, topic=topic).pack(side="left", padx=(3, 0))
            line = ttk.Entry(bar, textvariable=variable, state="readonly")
            line.grid(row=row, column=1, sticky="ew", padx=4, pady=(0 if row == 0 else 2, 0))
            for widget in (name, line):
                _Tooltip(widget, help_, info=True)
            button = ttk.Button(bar, text="Copy", command=copy)
            button.grid(row=row, column=2, pady=(0 if row == 0 else 2, 0))
            _Tooltip(button, tip)
        # Beside the address's Copy, Go: the chart opened on the web page in
        # the browser (batch 31.8; Terry, 2026-10-28).
        self.go_button = ttk.Button(bar, text="Go", width=4, command=self._open_web_address)
        self.go_button.grid(row=1, column=3, padx=(2, 0), pady=(2, 0))
        _Tooltip(self.go_button, _GO_TIP)
        self.status_label = ttk.Label(bar, textvariable=self.status, anchor="w")
        self.status_label.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(4, 0))
        # Red only while it names a chart not drawn (batch 19.4, ``_render_finished``): any new text is the usual colour.
        self.status.trace_add("write", lambda *_args: self.status_label.configure(foreground=""))

        self.root.bind("<F5>", lambda _event: self._refresh())
        # Ctrl+S however the letter comes: Tk matches a key's case, and
        # Windows gives a capital S with Shift or Caps Lock, which <Control-s>
        # alone let through (measured 2026-10-28, batch 31.8).
        for sequence in ("<Control-s>", "<Control-S>"):
            self.root.bind(sequence, lambda _event: self._export_chart())
        self.root.bind("<Alt-Left>", lambda _event: self._back())

    def _build_control_column(self, master: tk.Widget) -> tuple[ttk.Frame, ttk.Frame, ttk.Frame, ttk.Frame]:
        """Return the column, and the frames the controls go in: a part that scrolls when the window is too short, and a bar above and below it.

        On a laptop screen (a 972 px window) the controls filled the column
        exactly, with the log out of sight, and one more row would have hidden
        the Redraw (now Refresh) and Save buttons. So the column is a canvas holding the
        controls' frame: when the window is taller than the controls need, the
        frame is stretched to the window and the log takes the rest, as
        before; when it is shorter, a scroll bar appears, and the mouse wheel
        scrolls the column while the pointer is over it (over the log, the log).
        The bars above and under it do not scroll, so what is in them is
        always in sight however many controls there are (Terry, 2026-10-06;
        batch 1 added a panel, and the buttons fell below the fold at
        1728x972). Above: the version, then Refresh, Reset and the "Remember
        my" boxes, where the page has them, first in its sidebar (batch 31.2;
        Terry, 2026-10-28: "They should be in the same place. I think the web
        version has them in the better place"). Under: Export chart and Save
        log file (batch 15; Refresh was there too until batch 31.2). The
        column's width is the handle's (batch 7): the controls' frame takes
        the canvas's width, and each block lays its controls out to fit it
        (``_Flow``).
        """
        outer = ttk.Frame(master)
        outer.rowconfigure(1, weight=1)
        outer.columnconfigure(0, weight=1)
        top = ttk.Frame(outer, padding=(_PANEL_PAD_PX, _PANEL_PAD_PX, _PANEL_PAD_PX, 2))
        top.grid(row=0, column=0, columnspan=2, sticky="ew")
        pinned = ttk.Frame(outer, padding=(8, 4, 8, 8))
        pinned.grid(row=2, column=0, columnspan=2, sticky="ew")
        background = ttk.Style(self.root).lookup("TFrame", "background") or None
        # width=1: the canvas asks for no width of its own; the handle sets it.
        canvas = tk.Canvas(outer, highlightthickness=0, borderwidth=0, background=background, width=1)
        canvas.grid(row=1, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        panel = ttk.Frame(canvas, padding=_PANEL_PAD_PX)
        window = canvas.create_window(0, 0, window=panel, anchor="nw")

        def fit(_event=None) -> None:
            width, needed = canvas.winfo_width(), panel.winfo_reqheight()
            height = max(needed, canvas.winfo_height())
            canvas.configure(scrollregion=(0, 0, width, height))
            canvas.itemconfigure(window, width=width, height=height)
            if needed > canvas.winfo_height():
                scroll.grid(row=1, column=1, sticky="ns")
            else:
                scroll.grid_remove()
                canvas.yview_moveto(0)

        def wheel(event) -> None:
            # Only with the pointer over the column; the charts zoom with their
            # own binding, and the log scrolls itself, as Tk's scroll bars
            # scroll what they belong to (Tk 9: the log's bar, the column's
            # own, a chart's at actual size). Over the log's bar the column
            # scrolled too (batch 24.7).
            try:
                widget = self.root.winfo_containing(event.x_root, event.y_root)
            except (KeyError, tk.TclError):  # Tk's own pop-ups have no tkinter widget
                return
            if isinstance(widget, (tk.Text, tk.Scrollbar, ttk.Scrollbar)) or not scroll.winfo_ismapped():
                return
            while widget is not None and widget is not outer:
                widget = widget.master
            if widget is outer:
                canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")

        canvas.bind("<Configure>", fit)
        panel.bind("<Configure>", fit)
        self.root.bind_all("<MouseWheel>", wheel, add="+")
        self._scroll = scroll
        self._fit_column = fit
        return outer, top, panel, pinned

    def _build_option_controls(self, panel: ttk.Frame) -> None:
        """One frame per block of the column (``frontend.control_blocks``), one control per GUI option, all from the table.

        A block with no title (the regression segments; the line labels with
        the latest data) is a frame like the others, its border unlabelled.
        Each control is a cell of its block's ``_Flow``, which puts the cells
        in as many columns as the column's width allows.
        """
        style = ttk.Style(self.root)
        style.configure("Error.TLabel", foreground=_ERROR_FOREGROUND)
        style.configure("Error.TEntry", foreground=_ERROR_FOREGROUND)
        style.configure("Info.TLabel", foreground=_INFO_FOREGROUND)
        style.configure(_SELECT_STYLE, padding=(6, 0), width=-6)  # as low as its words let it be, as wide as "Select" either way
        self._italic_font = _italic_styles(style)

        self.flows: list[tuple[str, _Flow]] = []
        # Each block's frame by its key, in order: those shown follow the tab in front (``_show_blocks``, batch 26.2).
        self.block_frames: dict[str, ttk.LabelFrame] = {}
        self.select_heads: dict[str, _SelectHead] = {}  # of each block whose boxes stand behind a button (13.2)
        for key, title, members in control_blocks():
            frame = ttk.LabelFrame(panel, text=title or "", padding=(8, 4))
            frame.pack(fill="x", pady=(0, 6))
            self.block_frames[key] = frame
            flow = _Flow(frame)
            if key in SELECT_BLOCKS:
                self._add_select_button(key, title or "", flow)
            # A value that belongs to a flag (the regression tolerance) goes on
            # the flag's own row, which keeps the column short; tick boxes for
            # a flag's list (mortgage terms, spreads) go on the rows under it,
            # where the flag is in the block (the comparison's is under Country
            # selection since batch 26.2: its measure's boxes stand alone).
            names = {option.name for option in members}
            attached = {
                option.turns_on: option
                for option in members
                if option.kind is Kind.VALUE and option.turns_on in names and option.editor != "choices"
            }
            under = {
                option.turns_on: option
                for option in members
                if option.kind is Kind.VALUE and option.turns_on in names and option.editor == "choices"
            }
            rows: list[Option] = []
            for option in members:
                if option in attached.values() or option in under.values() or option.name in ON_ITS_LINE:
                    continue
                rows.append(option)
                # A box on this one's line, before its list (batch 54.3: "Base = total of tab nations" beside "Base
                # nation"): the next cell of the flow, where the list takes a row of its own.
                rows += [beside for beside in members if ON_ITS_LINE.get(beside.name) == option.name]
                if option.name in under:
                    rows.append(under[option.name])
            for option in rows:
                if option.apart_in == key:
                    self._add_boxes_apart(flow, option, key)
                    continue
                if option.kind is not Kind.VALUE and option.name in attached:
                    # The box and its field one cell, never apart (54.15).
                    pair = _BoxAndField(frame)
                    self._add_flag_control(pair.box, 0, option, attached[option.name], pair.field)
                    flow.add(pair)
                    continue
                cell = ttk.Frame(frame)
                if option.kind is Kind.VALUE and option.editor == "choices":
                    self._add_choices_control(cell, 0, option, indent=option.turns_on in names, block=key)
                    flow.add(cell, wide=True)
                elif option.kind is Kind.VALUE and option.editor == "size":
                    flow.add(cell)
                    flow.add(self._add_size_control(cell, frame, option))
                elif option.kind is Kind.VALUE:
                    self._add_value_control(cell, 0, option, entry_width=_DATE_ENTRY_CHARS if option.editor == "date" else 16)
                    flow.add(cell)
                else:
                    self._add_flag_control(cell, 0, option)
                    flow.add(cell, wide=option.name in ON_A_ROW_OF_ITS_OWN, starts=option.name in under)
            frame.bind("<Configure>", lambda event, flow=flow: flow.fit(event.width), add="+")
            self.flows.append((key, flow))

    def _add_select_button(self, key: str, title: str, flow: _Flow) -> None:
        """The title of block ``key`` with its button and how many of its boxes are ticked on one line, the boxes hidden (``frontend.SELECT_BLOCKS``, 13.2)."""
        head = ttk.Frame(flow.frame)
        ttk.Label(head, text=title).pack(side="left")
        button = ttk.Button(head, text=select_label(False), style=_SELECT_STYLE, command=lambda: self.show_boxes(key, not flow.shown))
        button.pack(side="left", padx=(8, 6))
        tip = _Tooltip(button, SELECT_TIP)
        button.bind("<ButtonPress-1>", tip._hide, add="+")  # the pointer stays on the button, and its tip would lie over the boxes just shown
        clear = ttk.Button(head, text=CLEAR_LABEL, style=_SELECT_STYLE, command=lambda: self.clear_boxes(key))  # beside "Close" alone (``show_boxes``)
        over_boxes = _Tooltip(clear, clear_tip(key))
        clear.bind("<ButtonPress-1>", over_boxes._hide, add="+")  # as the button beside it
        ticked = ttk.Label(head, foreground=_VERSION_FOREGROUND, font=("TkDefaultFont", 8))
        ticked.pack(side="left", padx=(0, 4))
        flow.frame.configure(labelwidget=head)
        # A frame whose last cell is taken out keeps the height it had: with this thin one in it, it is a line high.
        thin = ttk.Frame(flow.frame, width=1, height=1)
        thin.grid(row=0, column=0)
        flow.show(False)
        self.select_heads[key] = _SelectHead(flow, button, ticked, thin, clear)

    def show_boxes(self, key: str, shown: bool) -> None:
        """Show or hide the boxes of block ``key`` (13.2), "Clear all" with them; no choice changes, and nothing is drawn.

        But for the last open block of those that give the charts, closed with
        nothing ticked after a Clear all: the ticks it took off come back
        (56.8), since something has to stay ticked. Not while another of them
        is open, where the first new tick may be made.
        """
        flow, button, _ticked, thin, clear = self.select_heads[key]
        if shown == flow.shown:
            return
        if not shown:
            thin.grid(row=0, column=0)
            focused = self.root.focus_get()
            if focused is not None and str(focused).startswith(f"{flow.frame}."):
                button.focus_set()  # not left on a box no longer to be seen
        flow.show(shown)
        if shown:
            thin.grid_remove()
            clear.pack(side="left", padx=(0, 6), after=button)
        else:
            clear.pack_forget()
        button.configure(text=select_label(shown))
        if not shown and self._nothing_ticked() and not any(self.select_heads[each].flow.shown for each in CHART_BLOCKS):
            self._put_ticks({}, self._held_ticks)
            self.status.set(TICKS_BACK)

    def clear_boxes(self, key: str) -> None:
        """Clear all (56.8): every box of block ``key`` unticked at once, and one drawing for all of them.

        Where that leaves no country, commodity, share index or company, the
        charts stay as they are, by the ticks they were drawn for
        (``_held_ticks``, ``frontend.ticks_in_force``), until one is ticked: a
        chart ticked and not drawn yet is not among them, nor one just unticked.
        """
        payloads, flags = block_cleared(key, self._as_ticked())
        in_force = self._snapshot()
        self._put_ticks(payloads, flags, held=ticks_held((self.drawn_choices or in_force)[1], in_force[1]) if none_drawn(flags) else None)
        if self._nothing_ticked():
            self.status.set(NOTHING_TICKED)

    def _nothing_ticked(self) -> bool:
        """Whether Clear all has left nothing ticked that gives a chart, and nothing has been since."""
        return bool(self._held_ticks) and none_drawn(self._as_ticked()[1])

    def _put_ticks(self, payloads: Mapping[str, str], flags: Mapping[str, bool], held: dict[str, bool] | None = None) -> None:
        """Set many boxes at once, their lists' texts with them, with one drawing for all; ``held``: the ticks the charts keep while nothing is ticked."""
        self._held_ticks = held
        self._loading = True
        try:
            for name, text in payloads.items():
                if self.payload_vars[name].get() != text:
                    self.payload_vars[name].set(text)
            for name, ticked in flags.items():
                if name in self.flag_vars:
                    self.flag_vars[name].set(ticked)
        finally:
            self._loading = False
        self._forget_unticked_front()
        self._update_dependent_controls()
        self.request_redraw()

    def _forget_unticked_front(self) -> None:
        """Leave alone the tab in front where the chart just ticked, whose tab was to come forward once drawn, is ticked no more: many boxes set at once (Clear all, Back, Reset)."""
        box = "compare" if self._ticked_nation == COMPARE_KEY else next((name for name, key in nation_boxes().items() if key == self._ticked_nation), None)
        if box is not None and not self._snapshot()[1][box]:
            self._ticked_nation = None

    def _add_boxes_apart(self, flow: _Flow, option: Option, key: str) -> None:
        """The boxes of list ``option`` that stand in block ``key`` (``Option.choices_apart``, 56.1), each a cell of its flow; the last with the block's ⓘ.

        The list's editor, built with its own block before, keeps them with
        the others, so that ticking one here unticks one there.
        """
        boxes = [box for _caption, row in choice_rows(option, "", block=key) for box in row]
        for value, text in boxes:
            cell = ttk.Frame(flow.frame)
            self.choice_editors[option.name].add_box(cell, value, text)
            flow.add(cell)
        self._info_mark(cell, key, option, _tooltip_text(option)).grid(row=0, column=1, sticky="w", padx=(1, 0))

    def _show_blocks(self, _event=None) -> None:
        """Show the column's blocks for the tab in front (``frontend.block_shown``, batch 26.2), in their order; a block left out keeps its values.

        On the tab Compare its own block, without the curves' boxes and the
        rates on the yield axis, which cannot change its chart; on a nation's,
        without the comparison's block. A block taken out is unpacked and put
        back before the first of the column's other widgets (the actions, the
        log), so the order holds.
        """
        self._mark_front()
        if not getattr(self, "block_frames", None):
            return
        front = self._current_tab_key()
        frames = list(self.block_frames.values())
        wanted = [frame for key, frame in self.block_frames.items() if block_shown(key, front)]
        if [frame for frame in frames if frame.winfo_manager()] == wanted:
            return
        for frame in frames:
            frame.pack_forget()
        panel = frames[0].master
        anchor = next((widget for widget in panel.pack_slaves() if widget not in frames), None)
        for frame in wanted:
            if anchor is None:
                frame.pack(fill="x", pady=(0, 6))
            else:
                frame.pack(fill="x", pady=(0, 6), before=anchor)
        self._fit_column()

    def _text_of(self, key: str, typed: bool = False) -> tk.StringVar:
        """The text of control ``key`` ("max", "us:max"), made if it is not yet: a nation's are before its controls (``_make_panel``). ``typed``: a field's, drawn again once changed by hand."""
        if key not in self.payload_vars:
            self.payload_vars[key] = variable = tk.StringVar()
            if typed:
                variable.trace_add("write", lambda *_args: self._text_changed(key))
        return self.payload_vars[key]

    def _add_flag_control(
        self, cell: ttk.Frame, row: int, option: Option, value: Option | None = None, field: ttk.Frame | None = None
    ) -> None:
        """A check box in ``cell``; with ``value``, that option's text field in ``field``, beside or under it (``_BoxAndField``).

        The regression tolerance reads as one phrase with its box (Terry,
        2026-10-08: the box between the words): "Regression segments,
        tolerance [1] % of axis". Its label, "tolerance, % of axis", stays
        whole in messages and on the page, where a box cannot sit inside a
        caption; here the box goes where its comma was. The field goes under
        the check box when the column is narrow, in the box's own cell (54.15).
        """
        variable = tk.BooleanVar(value=False)
        self.flag_vars[option.name] = variable
        box = _tick_box(
            cell, option.label if value is None else f"{option.label},", variable, lambda name=option.name: self._flag_changed(name))
        box.grid(row=row, column=0, sticky="w")
        self.flag_boxes[option.name] = box
        _Tooltip(box, _tooltip_text(option), info=True)
        self._info_mark(cell, option.name, option, _tooltip_text(option)).grid(row=row, column=1, sticky="w", padx=(1, 0))
        if value is not None and field is not None:
            before, _comma, after = value.label.partition(", ")
            # No padding: the row stays as tall as a check box.
            self._add_value_control(field, 0, value, entry_width=5, pady=0, text=before, after=after)

    def _add_value_control(
        self,
        frame: ttk.Frame,
        row: int,
        option: Option,
        entry_width: int = 16,
        pady: int = 1,
        key: str | None = None,
        text: str | None = None,
        after: str = "",
    ) -> None:
        """A label and a text field; ``key`` names a nation's own field ("us:max"), else the option's name.

        ``text`` replaces the option's label before the field; ``after`` is put after it ("% of axis").
        """
        key = key or option.name
        variable = self._text_of(key, typed=True)
        label = ttk.Label(frame, text=option.label if text is None else text)
        label.grid(row=row, column=0, sticky="w", padx=(0, 6), pady=pady)
        entry = ttk.Entry(frame, textvariable=variable, width=entry_width)
        entry.grid(row=row, column=1, sticky="ew", pady=pady)
        if after:
            ttk.Label(frame, text=after).grid(row=row, column=2, sticky="w", padx=(4, 0), pady=pady)
        # A number typed without its 0 gets it on Enter or on leaving the field (batch 15.5).
        entry.bind("<Return>", lambda _event: (self._add_leading_zero(key), self.request_redraw()))
        entry.bind("<FocusOut>", lambda _event: self._add_leading_zero(key), add="+")
        self.value_labels[key] = label
        self.value_entries[key] = entry
        tip = _tooltip_text(option, key) + "\nBlank = default (shown in grey)."
        for widget in (label, entry):
            _Tooltip(widget, tip, info=True)
        self.hints[key] = _Hint(entry, variable, tip)
        # Last in the row, after the unit, the calendar or a limit's "All" (columns 2 and 3).
        self._info_mark(frame, key, option, tip).grid(row=row, column=9, sticky="w", padx=(3, 0), pady=pady)
        if option.editor == "date":
            button = ttk.Button(
                frame, text="📅", width=3,
                command=lambda: DatePicker(
                    entry, variable, option.name, on_pick=self.request_redraw, settings=self.payload_vars[SETTINGS_OPTION].get()),
            )
            button.grid(row=row, column=2, padx=(2, 0), pady=1)
            _Tooltip(button, "Pick a date from a calendar")

    def _add_levels_control(self, cell: ttk.Frame, option: Option, nation: Nation) -> None:
        """A nation's levels of government in ``cell``, a box for each, writing its letters ("fp" …): its label above, two to a row.

        Batch 10.5 (Terry, 2026-10-13): in each nation's panel, the boxes
        named for its governments (``Nation.level_boxes``), where the column
        had one control for every chart. Ticking none gives the aggregate
        lines. The one control serves debt and interest alike (``--debt:`` and
        ``--interest:`` take the same letters).
        """
        key = nation_choice(nation, option)
        payload = self._text_of(key)
        head = ttk.Frame(cell)  # the label and its ⓘ
        head.grid(row=0, column=0, columnspan=2, sticky="w")
        label = ttk.Label(head, text=option.label)
        label.pack(side="left")
        self.value_labels[key] = label
        # A level ticked greys the UK's aggregate debts (batch 10.4): the dependent controls first.
        editor = _LevelsEditor(payload, on_change=self._choices_changed, nation=nation)
        self.level_editors[key] = editor
        tip = _tooltip_text(option, key) + "\nNone ticked = debt and interest in total."
        for index, (letter, text) in enumerate(nation.level_boxes):
            check = ttk.Checkbutton(cell, text=text, variable=editor.boxes[letter], command=editor.box_changed)
            check.grid(row=1 + index // 2, column=index % 2, sticky="w", padx=(0, 6))
            editor.widgets.append(check)
            _Tooltip(check, tip, info=True)
        _Tooltip(label, tip, info=True)
        self._info_mark(head, key, option, tip).pack(side="left", padx=(3, 0))

    def _add_choices_control(
        self, frame: ttk.LabelFrame, row: int, option: Option, nation: Nation | None = None, indent: bool = True, block: str | None = None
    ) -> None:
        """A list option as tick boxes (``Option.choices``), one row of boxes per row offered.

        A list that belongs to a flag (mortgage terms, spreads) sits indented
        under that flag's check box, with no label of its own, and is greyed
        while the flag is off; ``indent`` False where the flag's box is in
        another block (the comparison's measure, its box under Country
        selection since batch 26.2). One of its own (the yield terms) has its label
        at the left, as the other fields do. A nation's own list (under its
        tab) has its label above, and only the boxes its chart can draw. A
        nation's box of a term drawn plus a margin (``options.margin_options``)
        has the margin's field beside it (batch 9.4): "prime margin [0.5] pts",
        as the tolerance sits on the regression row. ``block``: the block of
        the column it is in, another holding some of its boxes (``_add_boxes_apart``).
        """
        key = nation_choice(nation, option) if nation else option.name
        payload = self._text_of(key)
        box = ttk.Frame(frame)
        tip = _tooltip_text(option, key)
        if nation is not None:
            # A cell of the panel's flow, which puts the gap between cells.
            head = ttk.Frame(frame)  # the label and its ⓘ
            head.grid(row=0, column=row, sticky="w")
            label = ttk.Label(head, text=option.label)
            label.pack(side="left")
            self.value_labels[key] = label
            _Tooltip(label, tip, info=True)
            self._info_mark(head, key, option, tip).pack(side="left", padx=(3, 0))
            box.grid(row=1, column=row, sticky="nw")
        elif option.turns_on:
            box.grid(row=row, column=0, columnspan=3, sticky="w", padx=(22 if indent else 0, 0), pady=(0, 2))
        else:
            head = ttk.Frame(frame)
            head.grid(row=row, column=0, sticky="nw", padx=(0, 6), pady=(3, 1))
            label = ttk.Label(head, text=option.label)
            label.pack(side="left")
            self.value_labels[option.name] = label
            _Tooltip(label, tip, info=True)
            self._info_mark(head, key, option, tip).pack(side="left", padx=(3, 0))
            box.grid(row=row, column=1, columnspan=2, sticky="w", pady=1)
        editor = _ChoicesEditor(option, payload, box, on_change=self._choices_changed, refuse=self.status.set, nation=nation)
        for caption, boxes in choice_rows(option, "", nation, block):
            editor.add_row(caption, boxes)
        self.choice_editors[key] = editor
        if editor.grouped:
            # The comparison's (batch 51.2): its ⓘ beside its first heading; its groups laid out again to the block's
            # width, less its padding and the indent; the column's narrowest measured with them one to a row
            # (``_Flow.width_for``, ``least_width``).
            self._info_mark(editor.headings[0], key, option, tip).pack(side="left", padx=(3, 0))
            block = frame.master
            indent = 22 if indent and option.turns_on else 0
            block.bind("<Configure>", lambda event: editor.fit(event.width - _block_overhead(block) - indent), add="+")
            frame.least_width = lambda: editor.least_width() + indent
        elif nation is None and option.turns_on and option.name not in HELP_ON_ITS_FLAG:
            # A list with no label of its own, under its check box: its ⓘ ends its first row of boxes; none where its
            # flag's ⓘ gives its help whole (the base nation's, batch 52.2).
            self._info_mark(box, key, option, tip).grid(row=0, column=99, sticky="w")
        if nation is None or option.fields != ("mortgage_terms",):
            return
        for term, margin in margin_options().items():
            if term not in editor.boxes:
                continue
            # The editor keeps its boxes and their widgets in the same order.
            term_box = editor.widgets[list(editor.boxes).index(term)].grid_info()
            cell = ttk.Frame(box)
            # Spanning the columns after it, so no box of the row above is widened.
            cell.grid(row=int(term_box["row"]), column=int(term_box["column"]) + 1, columnspan=8, sticky="w")
            self._add_value_control(cell, 0, margin, entry_width=5, pady=0, key=nation_choice(nation, margin), text="margin", after="pts")

    def _choices_changed(self) -> None:
        """A tick box of a list changed: what it greys or ungreys (a margin), then a drawing."""
        self._update_dependent_controls()
        self.request_redraw()

    def _add_size_control(self, cell: ttk.Frame, frame: ttk.Frame, option: Option) -> ttk.Checkbutton:
        """Width and height boxes, "x" between them, in ``cell``; return the "Preserve aspect ratio" lock, made in ``frame``.

        The option's own text variable (``WxH``, the command-line form) stays
        the single source of truth for drawing, the command line, Back/Unzoom
        and the remembered settings; the two boxes are a view of it and write
        it back. With the lock on, changing one box recomputes the other from
        the ratio the pair had when the lock was last set (or the pair was
        loaded); with it off, each box changes alone. A blank box with the
        other filled keeps the command line's meaning: 4:3 from the one given.
        The lock is a cell of its own in the block, so it stands beside the
        boxes when the column is wide enough and under them when it is not
        (Terry, 2026-10-08).
        """
        payload = tk.StringVar()
        self.payload_vars[option.name] = payload
        label = ttk.Label(cell, text=option.label)
        label.grid(row=0, column=0, sticky="w", padx=(0, 6), pady=1)
        self.value_labels[option.name] = label

        box = ttk.Frame(cell)
        box.grid(row=0, column=1, sticky="w", pady=1)
        editor = _SizeEditor(payload, keep_ratio=True)
        self.size_editors[option.name] = editor
        width_entry = ttk.Entry(box, textvariable=editor.width, width=7, justify="right")
        width_entry.grid(row=0, column=0)
        ttk.Label(box, text=" x ").grid(row=0, column=1)
        height_entry = ttk.Entry(box, textvariable=editor.height, width=7, justify="right")
        height_entry.grid(row=0, column=2)
        ttk.Label(box, text=" px").grid(row=0, column=3)
        lock = ttk.Checkbutton(frame, text="Preserve aspect ratio", variable=editor.keep_ratio, command=editor.lock_changed)

        payload.trace_add("write", lambda *_args: self._text_changed(option.name))
        self.size_entries[option.name] = (width_entry, height_entry)
        for entry in (width_entry, height_entry):
            entry.bind("<Return>", lambda _event: self.request_redraw())
        tip = _tooltip_text(option) + "\nWidth x height in pixels. Blank = default (shown in grey)."
        for widget in (label, width_entry, height_entry):
            _Tooltip(widget, tip, info=True)
        self._info_mark(cell, option.name, option, tip).grid(row=0, column=2, sticky="w", padx=(3, 0), pady=1)
        default = PlotConfig()
        for entry, variable, pixels in (
            (width_entry, editor.width, default.width_px),
            (height_entry, editor.height, default.height_px),
        ):
            self.size_hints.append(_Hint(entry, variable, tip, str(pixels)))
        _Tooltip(lock, "When ticked, changing one box changes the other to keep the current shape.")
        return lock

    def _set_column_width(self, remembered: object, larger: bool = False) -> None:
        """Give the column its remembered width, or the default; and the narrowest the handle lets it be.

        The default is wide enough for two columns in the blocks Terry named
        on 2026-10-08 (the nations, the four rates, Start and End, the size
        with its lock, the measure: ``_TWO_COLUMN_BLOCKS``), and never
        narrower than the narrowest. The narrowest is what every block needs
        in one column, the Preview panel, the bar above the controls and the
        pinned bar in two rows; the handle stops there, and the charts keep
        at least ``_MIN_CHARTS_PX``.
        A remembered width outside those bounds (another screen) is not used,
        but for one narrower than that in a window whose every part is larger
        than usual (``window_zoom``): tick boxes keep their size, so as at the
        usual size, as which it is kept, the narrowest there is less.
        """
        narrowest, two, around = self._narrowest_column()
        default = max([narrowest, *(width + around for width in two)])
        widest = self.root.winfo_screenwidth() - _MIN_CHARTS_PX
        width = remembered if isinstance(remembered, int) and narrowest <= remembered <= widest else default
        self._column_width = self._column_laid = width
        narrower = larger and isinstance(remembered, int) and 0 < remembered < narrowest
        self._column_usual = float(remembered if narrower else width)
        self.paned.paneconfigure(self.column, minsize=narrowest, width=width)

    def _usual_column_width(self, factor: float) -> float:
        """The column's width as at the usual size of everything, ``factor`` being the size now: as it was set by hand, whatever its controls have since made of it."""
        now = self._current_column_width()
        if self._zoomed_after is None and abs(now - self._column_laid) > 1:  # the handle moved since
            self._column_usual, self._column_laid = now / factor, now
        return self._column_usual

    def _wrap_note(self, width: int) -> None:
        """The Preview's note wrapped for a panel ``width`` pixels wide."""
        self._zoom_note.configure(wraplength=max(window_zoom.px(self.root, _NOTE_WRAP_PX), width - 24))

    def _narrowest_column(self) -> tuple[int, list[int], int]:
        """The least width the column's controls need as they are now, what the blocks in two columns need, and what stands around a block."""
        # The Preview's note at its narrowest wrap: it widens with the column
        # (``_build_actions``), and its width then is no measure of the least.
        self._zoom_note.configure(wraplength=window_zoom.px(self.root, _NOTE_WRAP_PX))
        self.root.update_idletasks()
        around = 2 * _PANEL_PAD_PX + self._scroll.winfo_reqwidth()  # the panel's padding, and room for its scroll bar
        one = [flow.width_for(1) + _block_overhead(flow.frame) for _key, flow in self.flows]
        # A box and its field side by side there, as when they were two cells (54.15), so the default is as before.
        two = [flow.width_for(2, beside=True) + _block_overhead(flow.frame) for key, flow in self.flows if key in _TWO_COLUMN_BLOCKS]
        bar = self._pinned.winfo_reqwidth() - self._bar.winfo_reqwidth() + self._bar_width(2)  # its padding, and two rows
        narrowest = max(max(one) + around, self._preview.winfo_reqwidth() + around, bar, self._top.winfo_reqwidth())
        self._wrap_note(self._preview.winfo_width())
        return narrowest, two, around

    def _window_zoomed(self, ratio: float) -> None:
        """Everything in the window was made ``ratio`` times as large (``window_zoom``): what is laid out by pixels here goes with it."""
        factor = self.window_zoom.factor
        self._column_width = round(self._usual_column_width(factor / ratio) * factor)  # the handle's place is still the old one: nothing is laid out again yet
        self.paned.paneconfigure(self.column, minsize=1, width=self._column_width)
        self.paned.paneconfigure(self.notebook.master, minsize=round(_MIN_CHARTS_PX * factor))
        far = window_zoom.px(self.root, _WAIT_ARC_PX) - 2
        self.wait_arc.coords(self._wait_arc_item, 2, 2, far, far)
        if self._zoomed_after is None:
            self._zoomed_after = self.root.after_idle(self._laid_out_again)
        self.status.set(window_zoom.said(factor))

    def _laid_out_again(self) -> None:
        """Once Tk has laid the window out at another factor: the handle's least place, the tabs' rows and the pictures."""
        self._zoomed_after = None
        narrowest, _two, _around = self._narrowest_column()
        self.paned.paneconfigure(self.column, minsize=narrowest)
        self.root.update_idletasks()
        self._column_laid = self._current_column_width()
        self.tab_rows.lay_out()
        front = self._current_tab_key()
        for key in self.images:
            if key == front or key in self._pictures_waiting or not self._holds_its_picture(key):
                self._refresh_view(key)

    def _current_column_width(self) -> int:
        """The column's width now (the handle's place), or the one it was given while the window is not shown."""
        if self.paned.winfo_ismapped():
            self._column_width = self.paned.sash_coord(0)[0]
        return self._column_width

    def _build_wait_line(self, head: ttk.Frame, background: str | None) -> None:
        """The wait line, not yet shown: a small arc turning beside the words (Terry, 2026-11-03: "some type of 'in progress' spinning icon").

        Tk has no spinner, so the arc is drawn on a canvas and turned by a timer
        (``_turn_arc``). Tk's labels do not flow either, so where the line goes is
        worked out again as the column's width and the words change (``_arrange_wait``).
        """
        self.wait_row = ttk.Frame(head)
        self.wait_arc = tk.Canvas(
            self.wait_row, width=_WAIT_ARC_PX, height=_WAIT_ARC_PX, highlightthickness=0, borderwidth=0, background=background
        )
        self.wait_arc.pack(side="left")
        self._wait_arc_item = self.wait_arc.create_arc(
            2, 2, _WAIT_ARC_PX - 2, _WAIT_ARC_PX - 2, start=self._arc_angle, extent=270, style="arc", width=2, outline=WAIT_COLOUR
        )
        self.wait_text = tk.StringVar()
        self.wait_label = ttk.Label(self.wait_row, textvariable=self.wait_text, foreground=WAIT_COLOUR, font=("TkDefaultFont", 8))
        self.wait_label.pack(side="left", padx=(3, 0))
        head.bind("<Configure>", lambda _event: self._arrange_wait(), add="+")

    def _build_actions(self, top: ttk.Frame, panel: ttk.Frame, pinned: ttk.Frame) -> None:
        """Refresh, Reset, Settings and the two "Remember my" boxes in the ``top`` bar; the Preview panel in the column; Export chart and Save log file in the ``pinned`` bar."""
        preview = ttk.LabelFrame(panel, text="Preview", padding=(8, 4))
        preview.pack(fill="x", pady=(0, 6))
        self._preview, self._pinned = preview, pinned
        preview.columnconfigure((0, 1), weight=1)
        for column, (value, text, tip) in enumerate((("fit", "Fit to window", _FIT_TIP), ("actual", "Actual size", _ACTUAL_TIP))):
            mode = ttk.Radiobutton(preview, text=text, value=value, variable=self.zoom, command=self._refresh_all_views)
            mode.grid(row=0, column=column, sticky="w")
            _Tooltip(mode, tip)
        self.back_button = ttk.Button(preview, text="◀ Back (Alt+←)", command=self._back)
        self.back_button.grid(row=1, column=0, sticky="ew", padx=1, pady=1)
        _Tooltip(self.back_button, BACK_HELP)
        self.unzoom_button = ttk.Button(preview, text="Unzoom", command=self._unzoom)
        self.unzoom_button.grid(row=1, column=1, sticky="ew", padx=1, pady=1)
        _Tooltip(self.unzoom_button, UNZOOM_HELP)
        # Earlier, Later and Zoom out, as on the page (35.4; Terry, 2026-11-03):
        # each one step that Back undoes, its ⓘ beside it, as wide as each other.
        dates = ttk.Frame(preview)
        dates.grid(row=2, column=0, columnspan=2, sticky="ew")
        self.date_widgets: dict[str, ttk.Button] = {}
        self._date_greyed: dict[str, str] = {}
        for column, each in enumerate(date_buttons(None)):
            dates.columnconfigure(2 * column, weight=1, uniform="dates")
            # A negative width is a smallest one (ttk's): the three may take less than a button's usual, never clipping their words.
            button = ttk.Button(dates, text=each.label, width=-8, command=lambda shift=each.shift, scale=each.scale, verb=each.verb: self._move_dates(shift, scale, verb))
            button.grid(row=0, column=2 * column, sticky="ew", padx=1, pady=1)
            _Tooltip(button, each.tip, info=True)
            self.date_widgets[each.key] = button
            self._info_mark(dates, each.key, None, each.tip, title=each.label, topic=DATES_TOPIC).grid(row=0, column=2 * column + 1, padx=(1, 2))
        hint = ttk.Label(preview, text=_ZOOM_HINT, wraplength=_NOTE_WRAP_PX, foreground="#555555")
        hint.grid(row=3, column=0, columnspan=2, sticky="w", pady=(2, 0))
        # The note wraps to the column's width, whatever the handle makes it.
        preview.bind("<Configure>", lambda event: self._wrap_note(event.width), add="+")
        self._zoom_note = hint

        # Above the controls, under the version, as first in the page's
        # sidebar (batch 31.2): Refresh and Reset side by side, as wide as
        # each other, and the two "Remember my" boxes under them; between, the
        # program's own rules, with its ⓘ (batch 55).
        self._top = top
        buttons = ttk.Frame(top)
        buttons.pack(fill="x")
        buttons.columnconfigure((0, 1), weight=1, uniform="buttons")
        self.refresh_button = ttk.Button(buttons, text="Refresh (F5)", command=self._refresh)
        self.refresh_button.grid(row=0, column=0, sticky="ew", padx=1, pady=1)
        _Tooltip(self.refresh_button, REFRESH_HELP)
        self.reset_button = ttk.Button(buttons, text="Reset to defaults", command=self._reset)
        self.reset_button.grid(row=0, column=1, sticky="ew", padx=1, pady=1)
        _Tooltip(self.reset_button, RESET_HELP)
        self.remember_row = ttk.Frame(buttons)
        self.remember_row.grid(row=2, column=0, columnspan=2, sticky="w", padx=1, pady=(2, 0))
        ttk.Label(self.remember_row, text=REMEMBER_TITLE).pack(side="left", padx=(0, 4))
        self.remember_boxes = Boxes(*(
            ttk.Checkbutton(self.remember_row, text=label, variable=ticked) for label, ticked in zip(REMEMBER_LABELS, self.remember)
        ))
        for box, tip in zip(self.remember_boxes, _REMEMBER_TIPS):
            box.pack(side="left", padx=(0, 4))
            _Tooltip(box, tip)
        option = by_name(SETTINGS_OPTION)
        row = ttk.Frame(buttons)
        row.grid(row=1, column=0, columnspan=2, sticky="ew", padx=1, pady=1)
        row.columnconfigure(0, weight=1)
        self.settings_button = ttk.Button(row, text=SETTINGS_LABEL, command=self._open_settings)
        self.settings_button.grid(row=0, column=0, sticky="ew")
        _Tooltip(self.settings_button, SETTINGS_HELP, info=True)
        self._info_mark(row, option.name, option, SETTINGS_HELP).grid(row=0, column=1, padx=(3, 2))
        self.payload_vars[SETTINGS_OPTION].trace_add("write", lambda *_args: self._settings_changed())

        # The pinned bar under the controls: Export chart (Save PNG until
        # batch 11.1) and Save log file (Terry, 2026-10-14, batch 15.3), with
        # Refresh until batch 31.2. In one row when the column is wide enough,
        # else the log's button under the other (``_arrange_bar``): the bar
        # takes two rows, as the blocks do, rather than making the column's
        # narrowest width larger.
        self._bar = ttk.Frame(pinned)
        self._bar.pack(fill="x")
        self._bar_buttons = []
        for text, command, tip in (
            (f"{EXPORT_LABEL}… (Ctrl+S)", self._export_chart, EXPORT_HELP),
            ("Save log file…", self._save_log, _SAVE_LOG_TIP),
        ):
            self._bar_buttons.append(ttk.Button(self._bar, text=text, command=command))
            _Tooltip(self._bar_buttons[-1], tip)
        self.export_button = self._bar_buttons[0]
        self._bar_rows = 0
        self._arrange_bar(1)
        self._bar.bind("<Configure>", lambda event: self._arrange_bar(1 if event.width >= self._bar_width(1) else 2), add="+")

    def _open_settings(self) -> None:
        """Open the program's own rules (batch 55, ``gui_settings``) in a window of their own, or bring it forward."""
        if self.settings_window is not None and self.settings_window.open:
            self.settings_window.window.deiconify()
            self.settings_window.window.lift()
            self.settings_window.window.focus_set()
            return
        self.settings_window = SettingsWindow(
            self.root, self._over_this(SETTINGS_SIZE_PX), self.payload_vars[SETTINGS_OPTION], self._put_settings, _Hint,
            lambda: self._show_topic(SETTINGS_TOPIC), self._ask_about_file, self._private_opened,
        )

    def _over_this(self, size: tuple[int, int]) -> str:
        """The geometry of a window opened over this one (``_over_window``), ``size`` at the usual size of everything (``window_zoom``)."""
        return _over_window(self.root, *(window_zoom.px(self.root, side) for side in size))

    def _private_opened(self) -> None:
        """Private data opened in Settings (batch 57.1): its block of boxes goes into the column, under the share indexes', for as long as this window is open."""
        if self.private_vars:
            return
        frame = ttk.LabelFrame(self.block_frames["equities"].master, text=PRIVATE_LABEL, padding=(8, 4))
        flow = _Flow(frame)
        for index in PRIVATE_INDEXES:
            variable = tk.BooleanVar(self.root, value=False)
            self.private_vars[index.key] = variable
            cell = ttk.Frame(frame)
            box = ttk.Checkbutton(cell, text=index.name, variable=variable, command=lambda key=index.key: self._private_ticked(key))
            box.grid(row=0, column=0, sticky="w")
            tip = BOX_TIP.format(name=index.name)
            _Tooltip(box, tip, info=True)
            self._info_mark(cell, f"private-{index.key}", None, tip, title=index.name, topic=PRIVATE_TOPIC).grid(row=0, column=1, sticky="w", padx=(1, 0))
            flow.add(cell)
        frame.bind("<Configure>", lambda event: flow.fit(event.width), add="+")
        self.flows.append(("private", flow))
        # In its place among the blocks, whose order is the column's (``_show_blocks``).
        self.block_frames = dict(
            pair for key, block in self.block_frames.items() for pair in ([(key, block), ("private", frame)] if key == "equities" else [(key, block)]))
        self._show_blocks()
        self._append_log(f"--- {PRIVATE_LABEL}: open until this window closes\n")

    def _private_ticked(self, key: str) -> None:
        """A private index's box ticked or unticked: its tab comes to the front once drawn, as a nation's does (``_flag_changed``), but from the comparison's."""
        if self.private_vars[key].get():
            if COMPARE_KEY not in (self._current_tab_key(), self._ticked_nation):
                self._ticked_nation = key
        elif self._ticked_nation == key:
            self._ticked_nation = None
        self.request_redraw()

    def _ask_about_file(self) -> None:
        """Ask for a saved file and show what it says about itself and what is hidden in it (batch 55, ``file_reader``), in a window of its own.

        A picture of its faint words is written beside it by the rule every
        save follows, and named there.
        """
        settings = self.settings_window
        parent = settings.window if settings is not None and settings.open else self.root
        path = filedialog.askopenfilename(
            parent=parent, title=READER_LABEL.rstrip("…"), initialdir=save_dialog_folder(self._save_folder),
            filetypes=[("Pictures, PDFs and workbooks", " ".join(f"*{extension}" for extension in FORMATS if extension not in (".csv", ".tsv"))), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            said = told(os.path.normpath(path), self._saved_files.write)
        except (OSError, ValueError) as unread:  # the picture of its faint words can't be written, or the file not read
            said = str(unread)
        self._show_said(parent, os.path.basename(path), said)

    def _show_said(self, parent: tk.Misc, title: str, said: str) -> None:
        """``said`` in a window over ``parent``, to be read and copied."""
        window = tk.Toplevel(parent)
        window.title(title)
        window.geometry(self._over_this(_SAID_SIZE_PX))
        text = tk.Text(window, wrap="word", padx=14, pady=10, borderwidth=0, font="TkDefaultFont")
        bar = ttk.Scrollbar(window, command=text.yview)
        text.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)
        text.insert("1.0", said)
        text.configure(state="disabled")
        text.bind("<Button-1>", lambda _event: text.focus_set())  # read only, it takes no focus by itself, and Ctrl+C needs it
        window.bind("<Escape>", lambda _event: window.destroy())
        window.focus_set()
        self.said_window = window

    def _put_settings(self, text: str) -> None:
        """Put the settings of ``text`` in force, and the size with them where it stood at theirs (``options.with_settings``); then draw."""
        moved = with_settings({name: self.payload_vars[name].get() for name in (SETTINGS_OPTION, "dimensions")}, text)
        self._append_log(f"--- {SETTINGS_LABEL}: {text or 'each at its default'}\n")
        self._set_texts(moved)
        self.request_redraw()

    def _settings_changed(self) -> None:
        """The settings' text changed, by their window, Back or Reset: the button's count, and the grey size the boxes show while blank."""
        text = self.payload_vars[SETTINGS_OPTION].get()
        self.settings_button.configure(text=button_label(text))
        for hint, pixels in zip(self.size_hints, size_text(text).split("x")):
            hint.set(pixels)

    def _bar_width(self, rows: int) -> int:
        """The width the pinned bar's buttons need in one row, or in two (the log's button under the other)."""
        widths = [button.winfo_reqwidth() + 2 for button in self._bar_buttons]  # each with its padx of 1 a side
        return sum(widths) if rows == 1 else max(widths)

    def _arrange_bar(self, rows: int) -> None:
        """Put the pinned bar's buttons in one row, or the log's button under the other."""
        if rows == self._bar_rows:
            return
        self._bar_rows = rows
        export_button, log = self._bar_buttons
        export_button.grid(row=0, column=0, sticky="ew", padx=1, pady=1)
        if rows == 1:
            log.grid(row=0, column=1, sticky="ew", padx=1, pady=1)
        else:
            log.grid(row=1, column=0, sticky="ew", padx=1, pady=1)
        self._bar.columnconfigure(0, weight=1)
        self._bar.columnconfigure(1, weight=1 if rows == 1 else 0)

    def _build_log(self, panel: ttk.Frame) -> None:
        frame = ttk.LabelFrame(panel, text="Message log", padding=4)
        frame.pack(fill="both", expand=True)
        self.log = tk.Text(frame, width=24, height=8, wrap="word", state="disabled", font=("Consolas", 9))
        # A chart not drawn: its line red and bold, to stand out in a log not usually read closely (batch 19.4).
        self.log.tag_configure(_NOT_DRAWN_TAG, foreground=_ERROR_FOREGROUND, font=("Consolas", 9, "bold"))
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        self.log.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

    def _build_tab(self, country: Country | CompareChart) -> None:
        tab = ttk.Frame(self.notebook)
        tab.rowconfigure(0, weight=1)
        tab.columnconfigure(0, weight=1)
        canvas = tk.Canvas(tab, background="white", highlightthickness=0, cursor="crosshair")
        x_scroll = ttk.Scrollbar(tab, orient="horizontal", command=canvas.xview)
        y_scroll = ttk.Scrollbar(tab, orient="vertical", command=canvas.yview)
        canvas.configure(xscrollcommand=x_scroll.set, yscrollcommand=y_scroll.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        key = country.key
        canvas.bind("<Configure>", lambda _event: self._schedule_view_refresh(key))
        canvas.bind("<ButtonPress-1>", lambda event: self._drag_start(key, event, "zoom"))
        canvas.bind("<B1-Motion>", lambda event: self._drag_motion(key, event))
        canvas.bind("<ButtonRelease-1>", lambda event: self._drag_end(key, event))
        for button in (2, 3):
            canvas.bind(f"<ButtonPress-{button}>", lambda event: self._drag_start(key, event, "pan"))
            canvas.bind(f"<B{button}-Motion>", lambda event: self._drag_motion(key, event))
            canvas.bind(f"<ButtonRelease-{button}>", lambda event: self._drag_end(key, event))
        # Ctrl and the wheel zoom the dates (batch 24.7; Ctrl since batch 52.4, Terry, 2026-12-08); the plain wheel
        # scrolls the chart, as its scroll bars do, and Shift and the wheel sideways, where it is larger than its tab.
        canvas.bind("<Control-MouseWheel>", lambda event: self._wheel_turned(key, event))
        canvas.bind("<MouseWheel>", lambda event: self._wheel_scrolled(event, canvas.yview_scroll))
        canvas.bind("<Shift-MouseWheel>", lambda event: self._wheel_scrolled(event, canvas.xview_scroll))
        # A move with no button held (a drag's moves have the bindings above).
        canvas.bind("<Motion>", lambda event: self._hovered(key, event))
        canvas.bind("<Leave>", lambda _event: self.hover.moved(None, 0.0, 0.0))
        nation = next((nation for nation in NATIONS if nation.key == key), None)
        if nation is not None:  # the comparison chart (batch 26) has no panel: no nation's own choices reach it
            for name, typed in _panel_texts(nation):
                self._text_of(name, typed)
                if not typed:
                    self._listed[name] = {}
            self._unmade[key] = nation
        self.tab_rows.add(key, tab, TAB_TITLES.get(key, key))
        self.tabs[key] = tab
        self.canvases[key] = canvas
        self.scrollbars[key] = (x_scroll, y_scroll)

    def _make_panel(self, key: str | None) -> None:
        """Make the controls under tab ``key`` if they are not yet, showing what they would had they been there from the start.

        Every tab's at the start took some 4,300 of the 10,000 handles Windows
        gives one program (12.1, 81 tabs), and most are never looked at. What
        is drawn, written and remembered is read from the texts
        (``payload_vars``), never from a control, so one not yet made is
        missed by nothing: a command line, a remembered setting, Back and an
        "All" tick write its text all the same.
        """
        nation = self._unmade.pop(key, None)
        if nation is None:
            return
        self._build_nation_panel(self.tabs[nation.key], nation)
        window_zoom.adopt(self.tabs[nation.key])
        for name, _typed in _panel_texts(nation):
            text = self.payload_vars[name].get()
            if name in self._listed:
                editor = self.choice_editors.get(name) or self.level_editors[name]
                for shown in (*self._listed.pop(name), text):
                    editor.show(shown)
            if name in self.hints:
                self.hints[name].set(self._hint_texts.get(name, ""))
        self._show_problems()
        self._update_dependent_controls()

    def _build_nation_panel(self, tab: ttk.Frame, nation: Nation) -> None:
        """The nation's own controls, under its chart (``frontend.NATION_OPTIONS``).

        Its yield terms, spreads, policy terms and mortgage terms as tick
        boxes (only those its chart can draw), the UK's aggregate debts (batch
        10.4), its levels of government (batch 10.5), then its axis limits.
        They set that chart only;
        the curves' own boxes (yields, spreads, mortgages on or off) stay in
        the column, for both charts (Terry, 2026-10-06: a panel under each
        tab, ready for more nations). The master currency's box (batch
        30.2), which is every chart's, in the panel's title, right of "<nation>
        only" (batch 54.4; Terry, 2026-12-15: "Move the ‘Use XXX as the master
        currency’ tick box to the same line as the ‘<tab-nation> only’ label,
        and just to the right of it"); after the limits before.
        """
        frame = ttk.LabelFrame(tab, padding=(8, 2))
        title = ttk.Frame(frame)
        if nation.commodity:  # its name in italics, "only" upright (decision 243)
            words = ttk.Frame(title)
            words.grid(row=0, column=0, sticky="w")
            ttk.Label(words, text=nation.name, style=_ITALIC_LABEL_STYLE).pack(side="left")
            ttk.Label(words, text="only", style="TLabelframe.Label").pack(side="left", padx=(3, 0))
        else:
            ttk.Label(title, text=f"{nation.name} only", style="TLabelframe.Label").grid(row=0, column=0, sticky="w")
        self._add_master_box(title, nation, column=1)
        frame.configure(labelwidget=title)
        frame.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        # Each list a cell, in the order both front ends give them
        # (``frontend.panel_lists``), then the limits: as many to a row as the
        # tab's width allows, the rest wrapping, as in the column's blocks
        # (decision 37). At 1728 px Canada's had 14 px to spare, and batch
        # 10's lists would have pushed the limits past the window's edge.
        flow = _Flow(frame, sticky="nw", pady=0)
        for option in panel_lists(nation):
            cell = ttk.Frame(frame)
            if option.editor == "levels":
                self._add_levels_control(cell, option, nation)
            else:
                self._add_choices_control(cell, 0, option, nation)
            flow.add(cell)
        limits = ttk.Frame(frame)
        flow.add(limits)
        frame.bind("<Configure>", lambda event, flow=flow: flow.fit(event.width), add="+")
        self.panel_flows[nation.key] = flow
        # Their heading over both columns, with its ⓘ (batch 50.1; Terry, 2026-11-26, decision 189: "Put a heading to
        # say “Axis Limits” above the “Max” ... “Top” block").
        head = ttk.Frame(limits)
        head.grid(row=0, column=0, columnspan=len(LIMIT_COLUMNS), sticky="w")
        heading = ttk.Label(head, text=LIMITS_HEADING)
        heading.pack(side="left")
        limits_key = f"{nation.key}:{LIMITS_TOPIC}"
        limits_help = "\n".join(topic_help_lines(LIMITS_HELP, LIMITS_TOPIC, limits_key))  # with the nation's currency (batch 50.3)
        _Tooltip(heading, limits_help, info=True)
        self._info_mark(head, limits_key, None, limits_help, title=LIMITS_HEADING, topic=LIMITS_TOPIC).pack(
            side="left", padx=(3, 0)
        )
        # A column per axis under it, Max above Min, Top above Bottom (LIMIT_COLUMNS).
        for axis, names in enumerate(LIMIT_COLUMNS):
            for place, name in enumerate(names):
                cell = ttk.Frame(limits)
                cell.grid(row=1 + place, column=axis, sticky="e", padx=(0, 10))
                option = by_name(name)
                key = nation_choice(nation, option)
                # Top and Bottom wider: an amount may carry its currency's code ("USD1.25t", batch 18.3).
                self._add_value_control(cell, 0, option, entry_width=9 if axis else 7, pady=1, key=key)
                self._add_limit_extras(cell, key)

    def _add_master_box(self, cell: ttk.Frame, nation: Nation, column: int = 0) -> None:
        """The master currency's box in ``nation``'s panel (batch 30.2): "Use CAD as the master currency", from ``column`` of ``cell``.

        Terry, 2026-10-28: an option in each nation's block "that says “Use
        XXX as the master currency” (greyed-out when only one nation is
        selected). If selected in one nation, it is then automatically
        unselected in the other nations." Every box shows the one text
        (``frontend.master_ticked``, ``master_text``); greyed too while %
        of GDP is in effect and while no chart draws an amount
        (``frontend.idle_controls``), keeping its tick.
        """
        option = by_name(MASTER)
        variable = tk.BooleanVar(value=False)
        self.master_vars[nation.key] = variable
        box = _tick_box(cell, master_label(nation), variable, lambda: self._master_ticked(nation))
        box.grid(row=0, column=column, sticky="w", padx=(12, 0) if column else 0)
        self.master_boxes[nation.key] = box
        tip = _tooltip_text(option)
        _Tooltip(box, tip, info=True)
        self._info_mark(cell, nation_choice(nation, option), option, tip).grid(row=0, column=column + 1, sticky="w", padx=(1, 0))

    def _master_ticked(self, nation: Nation) -> None:
        """``nation``'s master currency box ticked or unticked: its currency the master, or none (``frontend.master_text``); the other boxes follow."""
        self.payload_vars[MASTER].set(master_text(nation, self.master_vars[nation.key].get()))
        self._update_dependent_controls()
        self.request_redraw()

    def _add_limit_extras(self, cell: ttk.Frame, key: str) -> None:
        """Right of a nation's limit box (``key``, "us:max"): its unit symbol, then its "All" box (batch 18).

        Terry, 2026-10-14: the unit "immediately to the right" of the box,
        and right of it "an additional tick-box ... with the label “All”".
        The unit follows the measure (``_update_dependent_controls``); its
        width is the widest symbol's ("C$"), so the "All" boxes of a column
        line up. Return in the box, leaving it, or a click anywhere else
        (``_clicked_anywhere``) settles a blank typed in it: its "All" is
        unticked and greyed only then (decision 47).
        """
        unit = ttk.Label(cell, width=2)
        unit.grid(row=0, column=2, sticky="w", padx=(2, 0))
        self.unit_labels[key] = unit
        name = option_of(key).name
        box = ttk.Checkbutton(cell, text="All", variable=self.flag_vars[all_tick(name)], command=lambda: self._all_ticked(key))
        box.grid(row=0, column=3, sticky="w", padx=(4, 0))
        self.all_boxes[key] = box
        _Tooltip(
            box,
            f"All: this {option_of(key).label} for every nation's chart. Ticked, the value goes into every nation's box,\n"
            "and a value typed into any of them goes into the others; unticked, each keeps its own.\n"
            "Top and Bottom go with their currency (20t from the U.S. box as USD20t), each chart converting\n"
            "them at the rate of its end date. Greyed while the box is blank or only one nation is ticked.",
        )
        entry = self.value_entries[key]
        entry.bind("<Return>", lambda _event: self._limit_settled(key), add="+")
        entry.bind("<FocusOut>", lambda _event: self._limit_settled(key), add="+")

    # -- help beside each control (batch 29.1) --------------------------------

    def _info_mark(
        self, parent: tk.Widget, key: str, option: Option | None, tip: str, title: str = "", topic: str | None = None
    ) -> ttk.Label:
        """An ⓘ in ``parent`` for control ``key`` (an option's name, or a nation's field: "us:max"), placed by the caller.

        Terry, 2026-10-27 (decision 76): "a small clickable “i” in a circle
        ... next to just about every control. It would not be greyed out when
        that control is greyed out." A ttk label whose state is never set, so
        ``_update_dependent_controls`` leaves it as it is; a click opens its
        panel (``_show_info``) with ``tip``, the control's own tooltip text.
        A line under the charts has no option: its ``title`` and ``topic``
        are given instead (``frontend.LINE_TOPICS``), and it is never greyed.
        """
        mark = ttk.Label(parent, text="ⓘ", style="Info.TLabel", cursor="hand2")
        mark.bind("<Button-1>", lambda _event: self._show_info(mark, key, option, tip, title, topic))
        self.info_marks[key] = mark
        return mark

    def _info_reason(self, key: str) -> str:
        """Why control ``key`` is greyed now, as its panel says it ("" while it is not); a limit's "All" box's too."""
        payloads, flags = self._snapshot()
        lines = [greyed_line(greyed_reason(key, payloads, flags))]
        if key in self.all_boxes:
            reason = all_tick_reason(payloads, flags, key, self._blanked)
            if reason:
                lines.append(f"“All” beside it is greyed because {reason}.")
        return "\n".join(line for line in lines if line)

    def _show_info(
        self, mark: ttk.Label, key: str, option: Option | None, tip: str, title: str = "", topic: str | None = None
    ) -> None:
        """The ⓘ's panel, by it: the control's tip, why it is greyed now if it is, and More where it has a topic.

        Terry, 2026-10-27: "When clicked, a short explanation of what the
        control does would be displayed, and where there is more to say
        (sources, etc.) a “More” button would be in the lower right to open a
        separate window". One panel at a time, a small window of its own;
        Escape or Close shuts it. The reason is judged at the click
        (``frontend.greyed_reason``), from the rules that grey the control.
        """
        self._close_info()
        if option is not None:
            title, topic = option.label or option.name, option.topic
        panel = tk.Toplevel(self.root)
        panel.title(title)
        panel.transient(self.root)
        panel.resizable(False, False)
        frame = ttk.Frame(panel, padding=10)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=tip, justify="left", wraplength=_INFO_WRAP_PX).pack(anchor="w")
        reason = self._info_reason(key) if option is not None else greyed_line(self._date_greyed.get(key, ""))
        if reason:
            ttk.Label(frame, text=reason, justify="left", wraplength=_INFO_WRAP_PX).pack(anchor="w", pady=(8, 0))
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(10, 0))
        # Packed from the right: More in the lower right corner, Close left of
        # it. More shuts the panel, whose window would otherwise stay in front.
        if topic:
            # At the nation's section in a nation's panel (batch 50.3), else the topic's top.
            section = more_section(topic, key, option)
            heading = section.heading if section is not None else ""
            ttk.Button(buttons, text="More", command=lambda: (self._close_info(), self._show_topic(topic, heading))).pack(side="right")
        ttk.Button(buttons, text="Close", command=self._close_info).pack(side="right", padx=(0, 6) if topic else 0)
        panel.bind("<Escape>", lambda _event: self._close_info())
        panel.protocol("WM_DELETE_WINDOW", self._close_info)
        window_zoom.adopt(panel)
        # Right of the ⓘ, its top level with it, kept on the ⓘ's monitor (``_beside``).
        panel.update_idletasks()
        spot = (mark.winfo_rootx(), mark.winfo_rooty(), mark.winfo_rootx() + mark.winfo_width(), mark.winfo_rooty() + mark.winfo_height())
        screen = (panel.winfo_screenwidth(), panel.winfo_screenheight())
        panel.geometry(_beside(spot, panel.winfo_reqwidth(), panel.winfo_reqheight(), monitors.monitor_work_areas(), screen))
        panel.focus_set()
        self.info_panel = panel
        self.info_shown = (key, tip, reason)  # what the panel says, for tools/verify_gui.py

    def _close_info(self) -> None:
        """Shut the ⓘ's panel, if one is open."""
        if self.info_panel is not None and self.info_panel.winfo_exists():
            self.info_panel.destroy()
        self.info_panel = None

    def _show_topic(self, topic: str, heading: str = "") -> None:
        """More: topic ``topic``'s text in a window of its own, scrollable, its links clickable; one window per topic.

        The text is ``docs/help/TOPIC.md``, the page's help view shows the
        same file. Tk shows no Markdown, so its headings, paragraphs, items,
        bold, code and links are rendered simply (``frontend.help_blocks``).
        ``heading`` names the section to show at the window's top, a
        nation's from its panel (batch 50.3), whether the window was open or not.
        """
        window = self.topic_windows.get(topic)
        if window is not None and window.winfo_exists():
            window.deiconify()
            window.lift()
            window.focus_set()
            self._scroll_topic(topic, heading)
            return
        blocks = help_blocks(help_text(topic))
        window = tk.Toplevel(self.root)
        title = next((block for block in blocks if block.kind == "heading"), None)
        window.title(" ".join(span.text for span in title.spans) if title else topic)
        window.geometry(self._over_this(_TOPIC_SIZE_PX))  # on the window's own monitor (batch 31.10)
        text = tk.Text(window, wrap="word", padx=14, pady=10, borderwidth=0, cursor="arrow")
        bar = ttk.Scrollbar(window, command=text.yview)
        text.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)
        _render_help(text, blocks, self._show_topic)
        text.configure(state="disabled")
        window_zoom.adopt(window)
        window.bind("<Escape>", lambda _event: window.destroy())
        self.topic_windows[topic] = window
        self.topic_texts[topic] = text
        self._scroll_topic(topic, heading)

    def _scroll_topic(self, topic: str, heading: str) -> None:
        """Bring section ``heading`` of topic ``topic``'s window to its top (``_render_help`` marks each heading); none: the top."""
        text = self.topic_texts[topic]
        text.update_idletasks()
        mark = _heading_mark(heading) if heading else ""
        text.yview(mark if mark and mark in text.mark_names() else "1.0")

    # -- choices ------------------------------------------------------------

    def _load_choices(self, choices: Choices) -> None:
        """Set every control from ``choices`` without triggering a redraw per control."""
        payloads, flags = choices
        for name in self._listed.keys() & payloads.keys():
            self._listed[name][payloads[name]] = None
        self._loading = True
        try:
            for name, text in payloads.items():
                if name in self.payload_vars:
                    self.payload_vars[name].set(text)
            for name, value in flags.items():
                if name in self.flag_vars:
                    self.flag_vars[name].set(value)
        finally:
            self._loading = False
        self._blanked.clear()  # the boxes' texts are the choices' now
        self._forget_unticked_front()
        self._update_dependent_controls()

    def _as_ticked(self) -> Choices:
        """Return every control's current value, blanks included, and --no-ver where the window was started with it (batch 37.2)."""
        flags = {name: var.get() for name, var in self.flag_vars.items()}
        if self._no_version:
            flags["version"] = False
        return {name: var.get() for name, var in self.payload_vars.items()}, flags

    def _snapshot(self) -> Choices:
        """Return the choices the charts go by: the controls' own (``_as_ticked``), but for the ticks Clear all took off while nothing else is ticked (56.8, ``frontend.ticks_in_force``)."""
        payloads, flags = self._as_ticked()
        return payloads, ticks_in_force(flags, self._held_ticks)

    def _flag_changed(self, name: str) -> None:
        if name == "hover" and not self.flag_vars[name].get():
            self.hover.stop()  # unticked: the read-out goes now (batch 11.2); no chart is drawn again
        # The command-line rule "no country means both" would make unticking
        # the last country draw both, which would look like a bug here.
        if name in nation_boxes() and none_drawn(self._as_ticked()[1]):
            self.flag_vars[name].set(True)
            self.status.set(NONE_LEFT)
            return
        # Two kinds of unit on the right at most (batch 14.1): the price index
        # or the population ticked beside an amount unticks the other of the
        # two; an amount ticked beside both unticks the population.
        if self.flag_vars[name].get():
            ticked = {box: self.flag_vars[box].get() for box in AMOUNT_BOXES + EXTRA_BOXES if box in self.flag_vars}
            for other in excluded_curves(name, ticked):
                self.flag_vars[other].set(False)
        if name in nation_boxes():
            # Batch 17.4: a nation ticked by hand gets its tab once its chart is
            # drawn (``_show_chart``); unticked before that, it does not. Not
            # from the tab Compare, in front or about to be (54.16; Terry,
            # 2026-12-18: "This makes it easier to experiment on that tab by
            # turning some nations on and off"): the nation's tab is added
            # behind it.
            key = nation_boxes()[name]
            if self.flag_vars[name].get():
                if COMPARE_KEY not in (self._current_tab_key(), self._ticked_nation):
                    self._ticked_nation = key
            elif self._ticked_nation == key:
                self._ticked_nation = None
        if name == "compare":
            # Likewise "Compare the nations" (batch 26.2): its tab once drawn, which shows the comparison's block.
            if self.flag_vars[name].get():
                self._ticked_nation = COMPARE_KEY
                # Its own measure of amounts (batch 51.2; Terry, 2026-12-01, decision 199): at its opening, the
                # nations' ticks of that moment.
                for own, ticked in nations_units(self._snapshot()[1]).items():
                    self.flag_vars[own].set(ticked)
            elif self._ticked_nation == COMPARE_KEY:
                self._ticked_nation = None
        if name in COMPARE_UNITS and self.flag_vars[name].get():
            # Its own, as the nations' (batch 51.2): % of GDP alone; per capita and constant prices together or alone.
            for other in excluded_measures(name):
                self.flag_vars[other].set(False)
        if self.flag_vars[name].get():
            # The comparison's two bases (batch 54.3, decision 216): "Base = total of tab nations" ticked unticks "Base
            # nation", and is ticked off by it.
            for other in excluded_bases(name):
                self.flag_vars[other].set(False)
        units = [option.name for option in options_in("units") if option.name in self.flag_vars]
        if name in units:
            # % of GDP alone; per capita and constant prices together or
            # alone (batch 13.2): ticking one unticks those it excludes.
            if self.flag_vars[name].get():
                for other in excluded_measures(name):
                    if other in units:
                        self.flag_vars[other].set(False)
            # Top and Bottom are in the measure's units (dollars, or percent
            # under -r), so values typed or zoomed for one measure are wrong
            # for another: clear them without a redraw per field.
            self._loading = True
            try:
                for bound in bound_keys():
                    if bound in self.payload_vars:
                        self.payload_vars[bound].set("")
            finally:
                self._loading = False
        # A curve ticked or unticked can give -r its effect or take it away
        # (it needs debt or interest): Top and Bottom in the other unit go.
        payloads, flags = self._snapshot()
        self._loading = True
        try:
            for bound in bounds_in_other_units(payloads, flags):
                self.payload_vars[bound].set("")
        finally:
            self._loading = False
        self._update_dependent_controls()
        self.request_redraw()

    def _update_dependent_controls(self) -> None:
        """Grey out controls that have no effect (Terry, 2026-10-08), keeping their ticks and texts.

        GDP under -r, where it is the divisor and is not drawn; what has no
        curve to act on (``frontend.idle_controls``): % of GDP and the levels
        without debt or interest, Per capita, the regression segments and
        each chart's Top and Bottom without debt, GDP or interest; and a
        value whose flag is off (the regression tolerance without --reg, the
        mortgage terms without mortgages); and a nation's margin while its
        chart draws not its term, the prime rate, and the UK's aggregate debts
        while none is drawn (``frontend.idle_nation_keys``).
        """
        payloads, flags = self._snapshot()
        idle = idle_choices(payloads, flags)
        idle_keys = idle_nation_keys(payloads, flags)
        for name, box in self.flag_boxes.items():
            if name in GREYABLE_OPTIONS:
                box.state(["disabled"] if name in idle else ["!disabled"])
        for key in self.payload_vars:
            option = option_of(key)
            off = option.turns_on in flags and not flags[option.turns_on]
            if option.turns_on not in flags and option.name not in GREYABLE_OPTIONS:
                continue
            state = ["disabled"] if off or (option.name in idle and not own_axis(key, flags)) or key in idle_keys else ["!disabled"]
            if key in self.value_entries:
                self.value_entries[key].state(state)
            if key in self.value_labels:
                self.value_labels[key].state(state)
            if key in self.unit_labels:
                self.unit_labels[key].state(state)
            if key in self.choice_editors:
                self.choice_editors[key].set_state(state)
                if key == "base-nation" and "!disabled" in state:  # gold and silver, the exchange rates' alone (54.13)
                    for value in base_items_idle_reasons(self._snapshot()[0], flags):
                        self.choice_editors[key].checks[value].state(["disabled"])
            if key in self.level_editors:
                self.level_editors[key].set_state(state)
        self._update_limit_extras()
        for key, head in self.select_heads.items():
            count = boxes_ticked(key, self._as_ticked())
            head.ticked.configure(text=f"{count or 'none'} ticked")
            head.clear.state(["!disabled"] if count else ["disabled"])
        # The master currency's boxes: each ticked where the one text names its
        # nation's currency, all greyed together (batch 30.2).
        payloads = self._snapshot()[0]
        for nation in NATIONS:
            if nation.key in self.master_vars:
                self.master_vars[nation.key].set(master_ticked(payloads, nation))
                self.master_boxes[nation.key].state(["disabled"] if MASTER in idle else ["!disabled"])
        # A greyed field shows no grey value; one no longer greyed shows it again.
        for hint in (*self.hints.values(), *self.size_hints):
            hint.update()

    def _update_limit_extras(self) -> None:
        """Each limit box's unit for the measure, and the "All" ticks and boxes by their rules (batch 18).

        A tick no longer allowed is unticked (``frontend.settled_all_ticks``):
        one nation ticked, a box blanked (once Return is typed in it or it is
        left: ``_blanked`` counts as not blank), Top and Bottom out of % of
        GDP. A box is greyed where its tick cannot be given
        (``frontend.all_tick_offered``).
        """
        payloads, flags = self._snapshot()
        for tick, ticked in settled_all_ticks(payloads, flags, self._blanked).items():
            if self.flag_vars[tick].get() != ticked:
                self.flag_vars[tick].set(ticked)
        flags = self._snapshot()[1]
        for key, box in self.all_boxes.items():
            box.state(["!disabled"] if all_tick_offered(payloads, flags, key, self._blanked) else ["disabled"])
        for key, label in self.unit_labels.items():
            label.configure(text=limit_unit(nation_of(key), option_of(key).name, flags))

    def _set_texts(self, texts: dict[str, str]) -> None:
        """Set fields' texts without a drawing for each (the caller asks for one)."""
        self._loading = True
        try:
            for key, text in texts.items():
                self.payload_vars[key].set(text)
        finally:
            self._loading = False

    def _all_ticked(self, key: str) -> None:
        """The "All" box beside ``key``'s limit box ticked or unticked; its tick is every nation's (batch 18.2).

        Ticked, the box's value goes into every other nation's box of the
        limit (``frontend.limit_copies``); unticked, each box keeps the value
        it has. Terry, 2026-10-14: "ticking/unticking that tick-box would
        also cross-populate that action to all the other pages", and
        "Unticking a tick-box, though, would not be the same as blanking out
        the ... value".
        """
        payloads, flags = self._snapshot()
        copies = limit_copies({key: payloads[key]}, flags)
        self._set_texts(copies)
        if copies:
            self._append_log(f"--- {option_of(key).label} {payloads[key].strip()} for every nation (All)\n")
        self._update_dependent_controls()
        self.request_redraw()

    def _limit_settled(self, key: str) -> None:
        """A limit box settled: Return typed in it, or left (decision 47); a blank in it now unticks its "All"."""
        if key in self._blanked:
            self._blanked.discard(key)
            self._update_limit_extras()

    def _wheel_takes_keyboard(self, event: tk.Event) -> None:
        """A turn of the wheel over one of this program's windows while another program has the keyboard: it takes it.

        Batch 31.9: Windows sends a turn to the window under the pointer
        without making it the active one (when "Scroll inactive windows" is
        on, as by default), so after the window has given the keyboard back
        at its start (``_hand_keyboard_back``) a turn would leave Ctrl+S and
        F5 going elsewhere; a click gives it the keyboard by itself.
        """
        if not self.wheel_takes_keyboard:
            return
        try:
            top = event.widget.winfo_toplevel()
        except (AttributeError, KeyError, tk.TclError):  # Tk's own pop-ups have no tkinter widget
            return
        foreground = _foreground_window()
        if foreground and foreground != _frame_of(top):
            top.focus_force()

    def _clicked_anywhere(self, event: tk.Event) -> None:
        """A click settles every limit box blanked by typing but the one clicked (Terry: "a click anywhere else")."""
        for key in [key for key in self._blanked if self.value_entries.get(key) is not event.widget]:
            self._limit_settled(key)

    def _show_hints(self) -> None:
        """Give each blank field the value in effect, from the charts on screen (``frontend.field_hints``)."""
        drawn = self.drawn_config
        keys = [country.key for country in CHARTS if drawn is not None and getattr(drawn, country.show_field)]
        self._hint_texts = field_hints(drawn, {key: self.geometry.get(key) for key in keys})
        for key, hint in self.hints.items():
            hint.set(self._hint_texts.get(key, ""))

    def _add_leading_zero(self, key: str) -> None:
        """Rewrite a number typed without the 0 before its point with it: ".3" → "0.3" (Terry, 2026-10-13, batch 15.5).

        The command line follows (``--reg:0.3``); the value is the same, so
        nothing is drawn again for it (``frontend.with_leading_zero``).
        """
        variable = self.payload_vars[key]
        text = variable.get()
        fixed = with_leading_zero(text)
        if fixed != text:
            variable.set(fixed)

    def _text_changed(self, key: str) -> None:
        if self._loading:
            return
        if nation_of(key) is not None and option_of(key).name in LIMITS:
            # A limit box: with its "All" ticked, its value goes into every
            # other nation's at once (batch 18.2). A blank waits for Return or
            # for the box to be left (decision 47): it may be a step in typing
            # a new value.
            text = self.payload_vars[key].get()
            if text.strip():
                self._blanked.discard(key)
                self._set_texts(limit_copies({key: text}, self._snapshot()[1]))
            else:
                self._blanked.add(key)
            # A value typed into a blank box can be copied at once; a box
            # blanked counts as not blank yet (``_blanked``).
            self._update_limit_extras()
        if key in self._changed:
            self._changed.remove(key)
        self._changed.append(key)
        if self._text_after_id is not None:
            self.root.after_cancel(self._text_after_id)
        self._text_after_id = self.root.after(_TEXT_REDRAW_DELAY_MS, self.request_redraw)

    def _update_command_line(self) -> None:
        """Write the controls' command line, and the same chart's address on the web page (batch 31.3)."""
        tokens = command_line_tokens(*self._snapshot())
        self.command.set(subprocess.list2cmdline(["python", _SCRIPT_NAME, *tokens]))
        self.web_address.set(chart_link(WEB_PAGE_ADDRESS, tokens))

    def _mark_invalid_fields(self, payloads: dict[str, str], flags: dict[str, bool]) -> list[str]:
        """Colour the label and the text of every field in the wrong (``frontend.field_problems``); return the messages.

        Terry, 2026-10-12: the text red as well as the label, since he was
        not sure at once which of the width and height boxes was wrong; and
        crossed or equal limits marked too, on the box changed last.
        """
        self._problems = problems = field_problems(payloads, flags, self._changed)
        self._show_problems()
        for name, entries in self.size_entries.items():
            faults = size_boxes_at_fault(payloads[name]) if name in problems else (False, False)
            for entry, fault in zip(entries, faults):
                entry.configure(style="Error.TEntry" if fault else "TEntry")
        return [problem_text(key, message) for key, message in problems.items()]

    def _show_problems(self) -> None:
        """The label and the text of each field in the wrong when last looked at in the error's colour, the others in their own."""
        for key, label in self.value_labels.items():
            label.configure(style="Error.TLabel" if key in self._problems else "TLabel")
        for key, entry in self.value_entries.items():
            entry.configure(style="Error.TEntry" if key in self._problems else "TEntry")

    # -- drawing ------------------------------------------------------------

    def request_redraw(self, force: bool = False) -> None:
        """Validate the controls and, if they describe a new chart, draw it."""
        if self._text_after_id is not None:
            self.root.after_cancel(self._text_after_id)
        self._text_after_id = None
        self._update_command_line()
        self._update_view_buttons()
        self._update_auto_refresh()
        snapshot = self._snapshot()
        # A greyed field has no effect: a bad text left there must not stop the drawing.
        payloads = drawn_payloads(*snapshot)
        problems = self._mark_invalid_fields(payloads, snapshot[1])
        try:
            config = config_from_choices(payloads, snapshot[1])
            # The private indexes ticked (batch 57.1), after the choices are read: they are none.
            config = dataclasses.replace(config, private_indexes=tuple(key for key, ticked in self.private_vars.items() if ticked.get()))
        except ValueError as exc:
            # A field's problem first (a problem between fields is on the one
            # changed last); one no field is involved in (-r with -p) alone.
            self.status.set(f"Not drawn: {problems[0] if problems else exc}")
            return

        if force:
            self.shown_config = None
            self._keep_no_chart()
        if self.rendering:
            # Compare with what is being drawn, not what is on screen: going
            # back to the displayed view while a new one is being drawn must
            # still queue a drawing, or the old view would replace it. A
            # Refresh asked for meanwhile is kept: the drawing under way may
            # be using the downloads it dropped.
            # The drawing under way is left behind (batch 54.9): it stops
            # before its next request and between charts, so going back to
            # its own choices afterwards queues them as any others.
            if config.same_chart(self.target_config) and not force and not self._stop.is_set():
                return
            self.pending = (config, snapshot)
            self._pending_forced = self._pending_forced or force
            self._stop.set()
            self.status.set("Will redraw with the new settings: the current drawing is being stopped …")
            if self._wait is not None:  # the drawing queued is part of the wait (batch 35.3)
                self._wait.leave_behind()
                self._wait.then = self._wait_for(redraw.plan(config, self._made, self._dates)).whole
            return
        # The hover read-out's box alone draws nothing (batch 11.2, ``PlotConfig.same_chart``).
        if config.same_chart(self.shown_config):
            return
        self._start_render(config, snapshot)

    @staticmethod
    def _nations_of(config: PlotConfig) -> list[str]:
        """The charts ``config`` shows, by key."""
        return [country.key for country in CHARTS if getattr(config, country.show_field)]

    def _keep_no_chart(self) -> None:
        """Have the next drawing draw every chart again, whatever it was made from (54.39): a Refresh, whose data and quotes may be new."""
        self._made.clear()
        self._dates = None

    def _mark_front(self) -> None:
        """Name the tab in front for the worker (``_front``): a nation just ticked, whose tab comes forward once its chart is drawn, or the one shown."""
        self._front = self._ticked_nation or self._current_tab_key()

    def _wait_for(self, work: redraw.Plan, began: float | None = None) -> Wait:
        """The wait line for ``work``: the charts to be drawn alone, counted to the one of the tab in front (54.39)."""
        self._mark_front()
        return work.wait(self._wait_figures, self._front, began)

    def _start_render(self, config: PlotConfig, choices: Choices, waiting_since: float | None = None) -> None:
        """Begin drawing ``config`` on a worker thread. ``waiting_since``: a drawing queued, whose wait began with the one before it."""
        self.rendering = True
        self.target_config = config
        self.rendering_choices = choices
        countries = [country for country in CHARTS if getattr(config, country.show_field)]
        # Tk makes the nearest tab current when the current one is hidden; the
        # first shown is made current instead (batch 17.4, as on the page).
        current = self._current_tab_key()
        key = current_tab([country.key for country in countries], current)
        if key is not None and key != current:  # before its tab goes, or Tk would bring its neighbour to the front
            self.notebook.tab(self.tabs[key], state="normal")
            self._to_front(key)
        for country in CHARTS:
            self.notebook.tab(self.tabs[country.key], state="normal" if country in countries else "hidden")
        self.tab_rows.lay_out()
        if key is not None and key != self._current_tab_key():
            self._to_front(key)
        work = redraw.plan(config, self._made, self._dates)
        wait = self._wait_for(work, began=waiting_since)
        # What is really downloaded is logged line by line, and what is
        # reused counted at the end (http.drawing_downloads).
        start = "the automatic start" if config.start is None else f"{config.start:%Y-%m-%d}"
        self._append_log(f"--- drawing {config.width_px}x{config.height_px}, {start} to {config.end:%Y-%m-%d}\n")
        if waiting_since is not None and time.monotonic() - waiting_since >= 1.0:  # as the page's log says it
            self._append_log(f"Waited {time.monotonic() - waiting_since:.0f} s for an earlier drawing.\n")
        self._show_wait(wait)
        self._stop = threading.Event()
        threading.Thread(target=self._render_worker, args=(work, wait, self._stop), daemon=True).start()

    # -- the wait line (batch 35.3) -------------------------------------------

    def _show_wait(self, wait: Wait) -> None:
        """Show ``wait``'s line and start its timers (or carry on with them, a queued drawing following the one before)."""
        self._wait = wait
        if self._wait_after is None:
            self._tick_wait()
        if self._arc_after is None:
            self._turn_arc()

    def _tick_wait(self) -> None:
        """Write the line, each second; ``wait.Wait.line`` holds its figure steady."""
        self._wait_after = None
        if self._wait is None:
            return
        self.wait_text.set(self._wait.line())
        colour = OTHERS_COLOUR if self._wait.counts_others else WAIT_COLOUR
        self.wait_label.configure(foreground=colour)
        self.wait_arc.itemconfigure(self._wait_arc_item, outline=colour)
        self._arrange_wait()
        self._wait_after = self.root.after(_WAIT_TICK_MS, self._tick_wait)

    def _turn_arc(self) -> None:
        """Turn the icon one step (a canvas's arc: Tk has no spinner)."""
        self._arc_angle = (self._arc_angle - _WAIT_ARC_STEP_DEGREES) % 360
        self.wait_arc.itemconfigure(self._wait_arc_item, start=self._arc_angle)
        self._arc_after = self.root.after(_WAIT_ARC_MS, self._turn_arc)

    def _end_wait(self) -> None:
        """Take the line away: the drawing has ended and nothing is queued."""
        self._wait = None
        for after_id in (self._wait_after, self._arc_after):
            if after_id is not None:
                self.root.after_cancel(after_id)
        self._wait_after = self._arc_after = None
        self.wait_row.grid_remove()

    def _arrange_wait(self) -> None:
        """Put the line right of the build line, or under it where the column is too narrow (Terry: "wrapping down to the line under if the panel is narrow")."""
        if self._wait is None:
            return
        head = self.wait_row.master
        fits = self.version_label.winfo_reqwidth() + _WAIT_GAP_PX + self.wait_row.winfo_reqwidth() <= head.winfo_width()
        place = {"row": 0, "column": 1, "padx": (_WAIT_GAP_PX, 0)} if fits else {"row": 1, "column": 0, "padx": (0, 0)}
        self.wait_row.grid(sticky="w", **place)

    def _render_worker(self, work: redraw.Plan, wait: Wait, stop: threading.Event) -> None:
        """Worker thread: draw the charts (``_draw_charts``), unless the controls change first (``stop``, batch 54.9)."""
        try:
            self._draw_charts(work, wait, stop)
        except http.DrawingStopped:
            self.messages.put(("stopped",))

    def _draw_charts(self, work: redraw.Plan, wait: Wait, stop: threading.Event) -> None:
        """On the worker's thread: draw ``work``'s charts to PNG bytes and post them, the tab in front's first (``redraw.draw_charts``, 54.39). Never touches Tk.

        A blank Start is found first, once for all the charts (``resolve_start``).
        What this thread prints goes to the message log (``console``), with a
        line for each real download (``http.drawing_downloads``); the main
        thread's output goes to the console as before. A chart that cannot
        be drawn (its source down, 2026-10-21) is named, and the others are
        drawn; a source drawn from its last good copy (batch 20) is named in
        the status line, once the drawing's log has its warning. Once
        ``stop`` is set it ends before its next request, chart or slow step
        (``http.DrawingStopped``, batch 54.9).
        """
        not_drawn: dict[str, str] = {}

        def draw(country: Country | CompareChart, dated: PlotConfig) -> tuple:
            figure = build_figure(country, dated)
            png = png_bytes(figure)
            # Measured after savefig, so the axes positions are the final rendered ones.
            geometry = ChartGeometry.from_figure(figure, dated)
            # Where the lines run, for the hover read-out (batch 11.2). The figure goes too, for Export chart; this thread does not touch it again.
            return png, geometry, (figure, dated), hover.chart_lines(figure)

        def front_shown(dated: PlotConfig, dates: redraw.Dates, _behind: tuple[str, ...]) -> None:
            self._front_on_screen.clear()
            self.messages.put(("front", work.config, dated, dates))
            http.wait_unless_left_behind(self._front_on_screen, _FRONT_SHOWN_SECONDS)

        def refused(key: str, failure: Exception) -> None:
            # One line for a source not answering; the traceback too for anything else (batch 19.4).
            why, trace = http.not_drawn(failure)
            not_drawn[key] = why
            self.messages.put(("not drawn", key, trace, http.not_drawn_line(f"the {TAB_TITLES.get(key, key)} chart", why)))

        with this_thread_output_to(lambda text: self.messages.put(("log", text))), http.drawing_downloads(stopped=stop) as downloads:
            try:
                dated, dates = redraw.draw_charts(
                    work, wait, downloads, lambda: self._front,
                    resolve=resolve_start,
                    draw=draw,
                    # Its sources' last good copies with it: a drawing left behind says nothing of those at its end.
                    drawn=lambda key, result, made: self.messages.put(("chart", key, *result, made, downloads.copies_used())),
                    not_drawn=refused,
                    front_shown=front_shown,
                )
            except Exception as exc:  # reported in the window and log, never swallowed
                why, trace = http.not_drawn(exc)
                self.messages.put(("failed", work.config, why, trace, http.not_drawn_line("the charts", why)))
                return
        wait.finished()
        if wait.recording:  # batch 53.1: asked for by ``wait.RECORD_VARIABLE``
            self.messages.put(("log", wait.record_line()))
        self.messages.put(("done", work.config, dated, not_drawn, downloads.copies_used(), dates))

    def _poll(self) -> None:
        """Handle every message the worker has posted, then check again shortly."""
        try:
            while True:
                message = self.messages.get_nowait()
                kind = message[0]
                if kind == "log":
                    self._append_log(message[1])
                elif kind == "chart":
                    key, png, geometry, self.figures[key], self.hover_lines[key], self._made[key], self._copies[key] = message[1:]
                    self._drawn_for[key] = self.target_config
                    self._show_chart(key, png, geometry)
                elif kind == "front":
                    self._dates = message[3]
                    self._front_shown(message[1], message[2])
                elif kind == "not drawn":
                    if message[2] is not None:
                        self._append_log(message[2])
                    self._append_log(message[3], _NOT_DRAWN_TAG)
                    self._clear_chart(message[1])
                elif kind == "done":
                    self._dates = message[5]
                    self._render_finished(message[1], None, message[2], message[3], message[4])
                elif kind == "failed":
                    if message[3] is not None:
                        self._append_log(message[3])
                    self._append_log(message[4], _NOT_DRAWN_TAG)
                    self._render_finished(message[1], message[2])
                elif kind == "stopped":
                    self._render_stopped()
                elif kind == "auto refresh":
                    self._auto_refresh_checked(message[1])
        except queue.Empty:
            pass
        self._poll_id = self.root.after(_POLL_MS, self._poll)

    def _show_chart(self, key: str, png: bytes, geometry: ChartGeometry | None) -> None:
        self.pngs[key] = png
        self.geometry[key] = geometry
        image = Image.open(io.BytesIO(png))
        image.load()
        self.images[key] = image
        self._refresh_view(key)
        self._bring_ticked_forward(key)

    def _bring_ticked_forward(self, *ready: str) -> None:
        """Make a nation just ticked the current tab (batch 17.4), if its chart is among those ``ready``."""
        if self._ticked_nation in ready:
            key, self._ticked_nation = self._ticked_nation, None
            self._to_front(key)

    def _to_front(self, key: str) -> None:
        """Bring the tab ``key`` to the front, its controls made with it."""
        self._make_panel(key)
        self.notebook.select(self.tabs[key])

    def _front_shown(self, config: PlotConfig, dated: PlotConfig) -> None:
        """The tab in front has its chart in its final form, and the others are being drawn behind it (54.39).

        What a finished drawing leaves is left now for the chart looked at:
        its dates in the blank fields, the date buttons, and the choices
        remembered, since the window may be closed before the last tab is drawn.
        """
        self.drawn_config = dated
        self._note_choices_drawn(config)
        self._bring_ticked_forward(*(key for key in self._made if key in self._nations_of(config)))
        key = self._current_tab_key()
        if key in self._made:
            self.status.set(f"Drawn: {TAB_TITLES.get(key, key)} at {config.width_px} x {config.height_px} px; the other tabs are being drawn.")
        self._show_hints()
        self._remember()
        self._update_view_buttons()
        self.root.after_idle(self._front_on_screen.set)  # once Tk has drawn it

    def _note_choices_drawn(self, config: PlotConfig) -> None:
        """Keep the choices drawn, for ``_remember``: a chart with no curve is not remembered (``kept_choices``)."""
        self.drawn_choices = self.rendering_choices
        if config.draws_a_curve:
            self.kept_choices = self.rendering_choices

    def _clear_chart(self, key: str) -> None:
        """Take a chart that could not be drawn off its tab, so an older drawing is not shown as this one."""
        self.pngs.pop(key, None)
        self.figures.pop(key, None)
        self.images.pop(key, None)
        self.geometry[key] = None
        self.hover_lines[key] = None
        self._made.pop(key, None)
        self._put_reading_away(key)
        self.canvases[key].delete("all")

    def _render_finished(
        self,
        config: PlotConfig,
        error: str | None,
        drawn: PlotConfig | None = None,
        not_drawn: dict[str, str] | None = None,
        copies: list[str] | None = None,
    ) -> None:
        self.rendering = False
        if error is None:
            self.shown_config = config
            self.drawn_config = drawn
            self._note_choices_drawn(config)
            not_drawn = not_drawn or {}
            shown = [key for key in self._nations_of(config) if key not in not_drawn]
            self._drawn_for.update(dict.fromkeys(shown, config))  # those kept (54.39) are these choices' charts too
            self._bring_ticked_forward(*shown)
            copies = list(dict.fromkeys([*(copies or []), *(copy for key in shown for copy in self._copies.get(key, []))]))
            drawn = [TAB_TITLES.get(c.key, c.key) for c in CHARTS if getattr(config, c.show_field) and c.key not in not_drawn]
            if len(drawn) > 1:
                names = f"{', '.join(drawn[:-1])} and {drawn[-1]}"
            else:  # one chart, or none: every chart's source failing (an IndexError here until 2026-10-22)
                names = drawn[0] if drawn else ""
            failures = "; ".join(f"{TAB_TITLES.get(key, key)} not drawn: {why}" for key, why in not_drawn.items())
            # Sources that failed and were drawn from their last good copies (batch 20).
            from_copies = f"From last good copies, their sources failing: {'; '.join(copies)}." if copies else ""
            if failures or from_copies:
                parts = [f"Drawn: {names}." if drawn else "", f"{failures}." if failures else "", from_copies]
                self.status.set(" ".join(part for part in parts if part) + " (details in the message log)")
                if failures:
                    self.status_label.configure(foreground=_ERROR_FOREGROUND)
            else:
                self.status.set(f"Drawn: {names} at {config.width_px} x {config.height_px} px.")
            self._show_hints()
            self._remember()
            # Each drawing starts the automatic refresh's minutes again (batch 11.3).
            self._schedule_auto_refresh(restart=True)
            if self._auto_minutes is not None:
                self.status.set(f"{self.status.get()} Refreshed every {self._auto_minutes} minutes.")
            if self._nothing_ticked():
                self.status.set(f"{self.status.get()} {NOTHING_TICKED}")
        else:
            self.status.set(f"Drawing failed: {error} (details in the message log)")
            self.status_label.configure(foreground=_ERROR_FOREGROUND)
        self._update_view_buttons()  # the date buttons go by the chart drawn (35.4)
        self._draw_queued()

    def _render_stopped(self) -> None:
        """The drawing under way has stopped, left behind by a change of the controls (batch 54.9): the one queued is drawn.

        Some of the charts on the tabs may be the stopped drawing's, so no
        choices are the ones shown: the drawing queued is made even where it
        is the one shown before.
        """
        self.rendering = False
        self._append_log("Stopped, the settings having changed: no more is asked for it; what it downloaded is kept.\n")
        self.shown_config = None
        self._draw_queued()

    def _draw_queued(self) -> None:
        """Begin the drawing queued behind the one that has ended, if the charts shown are not already its; else take the wait line away."""
        pending, self.pending = self.pending, None
        forced, self._pending_forced = self._pending_forced, False
        if forced:
            self._keep_no_chart()  # the drawing left behind may have shown a chart since the Refresh was asked for
        if pending is not None and (not pending[0].same_chart(self.shown_config) or forced):
            self._start_render(*pending, waiting_since=self._wait.began if self._wait is not None else None)
        else:
            self._end_wait()
            self._pictures_in_place()

    # -- preview ------------------------------------------------------------

    def _schedule_view_refresh(self, key: str) -> None:
        previous = self._resize_after_ids.pop(key, None)
        if previous is not None:
            self.root.after_cancel(previous)
        self._resize_after_ids[key] = self.root.after(_RESIZE_DELAY_MS, lambda: self._refresh_view(key))

    def _refresh_all_views(self) -> None:
        for key in self.images:
            self._refresh_view(key)

    def _refresh_view(self, key: str) -> None:
        """Show the chart scaled to fit its tab, or at actual size with scroll bars.

        Fitted, it is shrunk or enlarged to fill the tab, keeping its shape
        (Terry, 2026-10-12: it only ever shrank, leaving a small chart in a
        sea of white). An enlarged preview is the PNG's own pixels scaled up,
        so slightly soft, as in any image viewer; the saved file is the PNG
        itself, and "Actual size" shows it pixel for pixel. Drawing the chart
        again at the tab's size would be sharp, but the ticks, the legend's
        place and the labels are chosen in pixels, so it could differ from
        the file saved.
        """
        # A refresh after a resize may still be waiting (this call came from
        # a new chart, or the preview's mode): cancel it, or once forgotten it
        # could fire after the window is closed ("invalid command name").
        waiting = self._resize_after_ids.pop(key, None)
        if waiting is not None:
            self.root.after_cancel(waiting)
        image = self.images.get(key)
        canvas = self.canvases[key]
        if image is None:
            return
        self._put_reading_away(key)  # the picture is drawn again, maybe at another scale
        self.moved.pop(key, None)  # and in its place
        if self._drag is not None and self._drag["key"] == key:
            self._drag["moved"] = (0.0, 0.0)
        if not self._holds_its_picture(key):
            self._pictures_waiting.add(key)
            canvas.delete("all")
            self.photos.pop(key, None)
            self.placement.pop(key, None)
            return
        self._pictures_waiting.discard(key)
        # Scroll bars only mean something at actual size.
        for scrollbar in self.scrollbars[key]:
            if self.zoom.get() == "fit":
                scrollbar.grid_remove()
            else:
                scrollbar.grid()
        canvas.update_idletasks()
        view_width, view_height = max(canvas.winfo_width(), 1), max(canvas.winfo_height(), 1)
        canvas.delete("all")
        if self.zoom.get() == "fit":
            scale = min(view_width / image.width, view_height / image.height)
            shown = image
            size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
            if size != (image.width, image.height):
                shown = image.resize(size, Image.Resampling.LANCZOS)
                scale = shown.width / image.width
            left, top = (view_width - shown.width) // 2, (view_height - shown.height) // 2
            canvas.configure(scrollregion=(0, 0, view_width, view_height))
        else:
            # With everything in the window larger or smaller, so many times its pixels (batch 59), as an image is in a browser's zoom.
            shown, scale, left, top = image, self.window_zoom.factor, 0, 0
            if scale != 1.0:
                shown = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.Resampling.LANCZOS)
                scale = shown.width / image.width
            canvas.configure(scrollregion=(0, 0, shown.width, shown.height))
        self.photos[key] = ImageTk.PhotoImage(shown)
        canvas.create_image(left, top, image=self.photos[key], anchor="nw", tags="chart")
        self.placement[key] = (scale, left, top)

    def _holds_its_picture(self, key: str) -> bool:
        """Whether ``key``'s picture, at the scale it is shown at, is made now: with everything larger than usual, that of the tab in front alone (batch 59).

        Four times as large, a picture takes sixteen times the memory, half a
        gigabyte in a large window, and there may be some eighty tabs.
        """
        return self.window_zoom.factor <= 1.0 or key == self._current_tab_key()

    def _picture_shown(self, _event: tk.Event | None = None) -> None:
        """Another tab came to the front: its picture made if it waited for that, or if it is of another factor; the others' let go where one alone is held."""
        key = self._current_tab_key()
        for other in [each for each in self.photos if each != key and not self._holds_its_picture(each)]:
            self._refresh_view(other)
        behind = self.zoom.get() != "fit" and key in self.placement and abs(self.placement[key][0] / self.window_zoom.factor - 1.0) > 0.01
        if key in self._pictures_waiting or behind:
            self._refresh_view(key)

    # -- zoom and pan -------------------------------------------------------

    def _image_point(self, key: str, event: tk.Event) -> tuple[float, float] | None:
        """Return the event position in chart-image pixels, or None if no chart is shown."""
        if key not in self.placement or self.geometry.get(key) is None:
            return None
        canvas = self.canvases[key]
        scale, left, top = self.placement[key]
        return (canvas.canvasx(event.x) - left) / scale, (canvas.canvasy(event.y) - top) / scale

    def _pictures_in_place(self) -> None:
        """Nothing is being drawn: each picture that a pan left off its place put back, its chart having been kept (Back came first) or not drawn; but for one being dragged."""
        self._limits_awaited.clear()
        for key in [key for key in self.moved if self._drag is None or self._drag["key"] != key]:
            self._refresh_view(key)

    def _on_picture(self, key: str, point: tuple[float, float]) -> tuple[float, float]:
        """``_image_point``'s place on the picture where pans not yet drawn have left it."""
        scale, (across, down) = self.placement[key][0], self.moved.get(key, (0.0, 0.0))
        return point[0] - across / scale, point[1] - down / scale

    def _over_axes(self, key: str, event: tk.Event) -> bool:
        """Whether the pointer is over the axes of ``key``'s chart: there Ctrl and the wheel, and a right or middle drag, are the chart's; anywhere else the window's (batch 59).

        By the picture in sight, whatever chart is being drawn: a slow drawing
        doesn't give the window what is meant for the chart (Terry,
        2026-12-30, of NG_Analysis's). While a pan waits to be drawn the picture
        lies off its place: the axes are where they show, and where they will
        be again.
        """
        point = self._image_point(key, event)
        if point is None:
            return False
        geometry = self.geometry[key]
        return in_axes(geometry, *point) or in_axes(geometry, *self._on_picture(key, point))

    def _awaited(self, key: str) -> ChartGeometry:
        """Where ``key``'s chart will have its dates and limits once what is asked for is drawn: a pan or a turn of the wheel made meanwhile adds to the one before (batch 59)."""
        geometry = self.geometry[key]
        if not self.rendering:
            return geometry
        coming = self.pending[0] if self.pending is not None else self.target_config
        if coming is None or coming.same_chart(self._drawn_for.get(key)):
            return geometry
        texts, pinned = self._limits_awaited.get(key, ({}, geometry))
        if all(self.payload_vars[name].get() == text for name, text in texts.items()):
            geometry = pinned_since(geometry, pinned, texts)
        return awaited(geometry, coming.start, coming.end)

    def _limits_hold(self, key: str, read: PlotConfig | None) -> bool:
        """Whether limits read off a picture of ``key``'s drawn for ``read`` are ones of the chart being drawn, or, none being, of the one in sight: not where its axes measure something else."""
        coming = self.pending[0] if self.rendering and self.pending is not None else self.target_config if self.rendering else self._drawn_for.get(key)
        return coming is None or read is None or same_measures(read, coming.for_nation(key))

    def _drag_start(self, key: str, event: tk.Event, mode: str) -> None:
        self.hover.stop()
        if mode == "pan" and not self._over_axes(key, event):
            self.window_zoom.press(event)
            return
        point = self._image_point(key, event)
        if point is None:
            return
        canvas = self.canvases[key]
        x, y = canvas.canvasx(event.x), canvas.canvasy(event.y)
        # The picture as it is now, by which the drag is read at its end: another may have come by then.
        self._drag = {
            "key": key, "mode": mode, "image": self._on_picture(key, point), "canvas": (x, y), "last": (x, y), "band": None,
            "scale": self.placement[key][0], "drawn": (self.geometry[key], self._shown_for(key)), "moved": self.moved.get(key, (0.0, 0.0)),
        }
        if mode == "zoom":
            self._drag["band"] = canvas.create_rectangle(x, y, x, y, outline="#1f5fbf", dash=(4, 2), width=2)
        else:
            canvas.configure(cursor="fleur")

    def _drag_motion(self, key: str, event: tk.Event) -> None:
        if self.window_zoom.dragging:
            self.window_zoom.motion(event)
            return
        drag = self._drag
        if drag is None or drag["key"] != key:
            return
        canvas = self.canvases[key]
        x, y = canvas.canvasx(event.x), canvas.canvasy(event.y)
        if drag["mode"] == "zoom":
            x0, y0 = drag["canvas"]
            canvas.coords(drag["band"], x0, y0, x, y)
        else:
            # Move the picture with the pointer for immediate feedback; the real
            # redraw happens on release.
            last_x, last_y = drag["last"]
            canvas.move("chart", x - last_x, y - last_y)
            across, down = self.moved.get(key, (0.0, 0.0))
            self.moved[key] = (across + x - last_x, down + y - last_y)
            drag["last"] = (x, y)

    def _drag_end(self, key: str, event: tk.Event) -> None:
        if self.window_zoom.dragging:
            self.window_zoom.release(event)
            return
        drag, self._drag = self._drag, None
        if drag is None or drag["key"] != key:
            return
        canvas = self.canvases[key]
        canvas.configure(cursor="crosshair")
        if drag["band"] is not None:
            canvas.delete(drag["band"])
        if self.geometry.get(key) is None:
            return
        dx, dy = ((canvas.canvasx(event.x) - drag["canvas"][0]) / drag["scale"], (canvas.canvasy(event.y) - drag["canvas"][1]) / drag["scale"])
        if drag["mode"] == "zoom":
            (x0, y0), (x1, y1) = drag["image"], (drag["image"][0] + dx, drag["image"][1] + dy)
            self._zoom_to_box(key, min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), drag["drawn"])
        else:
            self._pan(key, dx, dy, drag["moved"])

    def _zoom_to_box(self, key: str, x0: float, y0: float, x1: float, y1: float, drawn: tuple[ChartGeometry, PlotConfig | None] | None = None) -> None:
        """Zoom to a box of the picture, the one in sight or, given ``drawn``, the one the box was begun on: what the box holds of that."""
        geometry, config = drawn or (self.geometry.get(key), self._shown_for(key))
        if geometry is None:
            return
        updates = zoom_updates(geometry, config, x0, y0, x1, y1)
        if not self._limits_hold(key, config):
            updates = dates_alone(updates)
        if updates:
            self._apply_view(updates, "Zoomed", key, limits_at(geometry, updates, y0, y1))

    def _pan(self, key: str, dx: float, dy: float, moved: tuple[float, float] | None = None) -> None:
        """Shift the view so the point under the pointer moves by (dx, dy) image pixels. ``moved``: how far off its place the picture lay before the drag."""
        if self.geometry.get(key) is None:
            return
        geometry = self._awaited(key)
        updates = pan_updates(geometry, self._shown_for(key), dx, dy)
        if not self._limits_hold(key, self._shown_for(key)):
            updates = dates_alone(updates)
        if moved is not None and key in self.placement:  # until it is drawn the picture lies as far off as the pans asked for
            scale, left, top = self.placement[key]
            across, down = moved[0] + (dx * scale if "start" in updates else 0.0), moved[1] + (dy * scale if len(updates) > len(dates_alone(updates)) else 0.0)
            self.moved[key] = (across, down)
            self.canvases[key].coords("chart", left + across, top + down)
        if updates:
            _left, top_y, _right, bottom_y = geometry.box
            self._apply_view(updates, "Panned", key, limits_at(geometry, updates, top_y - dy, bottom_y - dy))
        if not self.rendering:
            self._pictures_in_place()  # it changed no date and no limit

    def _wheel_scrolled(self, event: tk.Event, scroll: Callable[[int, str], None]) -> None:
        """The plain wheel over a chart (batch 52.4): a unit a notch, as its scroll bar moves it; nothing where it fits its tab."""
        self.hover.stop()
        # Not "break": the bindings on every widget still see the turn (a turn takes the keyboard, batch 31.9).
        scroll(-1 if event.delta > 0 else 1, "units")

    def _wheel_turned(self, key: str, event: tk.Event) -> None:
        """Collect the notches of Ctrl and the wheel; zoom the dates about the pointer once the wheel stops. Off the axes they are the window's (batch 59)."""
        self.hover.stop()
        if not self._over_axes(key, event):
            self.window_zoom.turned(event)
            return
        point = self._image_point(key, event)  # by the picture's own place, where the next is drawn
        if self._wheel is None or self._wheel["key"] != key:
            self._wheel = {"key": key, "notches": 0.0, "x": point[0], "after": None}
        wheel = self._wheel
        wheel["notches"] += event.delta / 120.0  # Windows: one notch = 120, positive = away = zoom in
        wheel["x"] = point[0]
        if wheel["after"] is not None:
            self.root.after_cancel(wheel["after"])
        wheel["after"] = self.root.after(WHEEL_DELAY_MS, self._apply_wheel)
        self.status.set(wheel_zoom_text(wheel["notches"]))

    def _apply_wheel(self) -> None:
        wheel, self._wheel = self._wheel, None
        if wheel is None or self.geometry.get(wheel["key"]) is None:
            return
        factor = WHEEL_ZOOM_FACTOR ** wheel["notches"]
        self._apply_view(scale_dates_updates(self._awaited(wheel["key"]), factor, wheel["x"]), "Zoomed")

    def _shown_for(self, key: str) -> PlotConfig | None:
        """Return the config the chart in tab ``key`` was drawn with (its nation's own values applied): its own, since the tab in front has a new chart before the others (54.39)."""
        config = self._drawn_for.get(key, self.shown_config)
        return config.for_nation(key) if config is not None else None

    # -- the hover read-out (batch 11.2) ------------------------------------

    def _hovered(self, key: str, event: tk.Event) -> None:
        """The pointer moved over ``key``'s chart with no button held: read the line under it (``hover.ChartLines.reading``).

        The reach is ``hover.REACH_PX`` of the screen's pixels at the scale
        the chart is shown at, so a shrunk preview catches a line as readily
        as the picture at actual size.
        """
        if not self.flag_vars["hover"].get():
            return
        canvas = self.canvases[key]
        lines, point = self.hover_lines.get(key), self._image_point(key, event)
        reading = None
        if lines is not None and point is not None:
            reading = lines.reading(point[0], point[1], hover.reach_in_image(self.placement[key][0]))
        self._hover_key = key
        self.hover.moved(reading, canvas.canvasx(event.x), canvas.canvasy(event.y))

    def _show_reading(self, reading: hover.Readings, x: float, y: float) -> None:
        """Show ``reading`` by the pointer at canvas point (x, y): right of it and below, kept inside the tab's view.

        Every line read, the nearest first (batch 11.6): its name in its own
        colour, its value and date under it, its change under that (batch 44),
        and a ring on its point; the box bordered in the nearest line's colour.
        """
        key = self._hover_key
        if key is None or key not in self.placement:
            return
        canvas = self.canvases[key]
        canvas.delete(_HOVER_TAG)
        scale, left, top = self.placement[key]
        texts: list[int] = []
        for one in reading.each:
            ring_x, ring_y = left + one.x * scale, top + one.y * scale
            canvas.create_oval(ring_x - 5, ring_y - 5, ring_x + 5, ring_y + 5, outline=one.color, width=2, tags=_HOVER_TAG)
            for text, color in one.shown:
                texts.append(canvas.create_text(0, 0, text=text, anchor="nw", font="TkDefaultFont", fill=color, tags=_HOVER_TAG))
        sizes = [canvas.bbox(text) for text in texts]
        width = max(x1 - x0 for x0, _y0, x1, _y1 in sizes) + 2 * _HOVER_PAD_PX
        height = sum(y1 - y0 for _x0, y0, _x1, y1 in sizes) + 2 * _HOVER_PAD_PX
        view_left, view_top = canvas.canvasx(0), canvas.canvasy(0)
        view_right, view_bottom = view_left + canvas.winfo_width(), view_top + canvas.winfo_height()
        offset = hover.OFFSET_PX
        box_x = x + offset if x + offset + width <= view_right else max(x - offset - width, view_left)
        box_y = y + offset if y + offset + height <= view_bottom else max(y - offset - height, view_top)
        line_y = box_y + _HOVER_PAD_PX
        for text, (_x0, y0, _x1, y1) in zip(texts, sizes):
            canvas.coords(text, box_x + _HOVER_PAD_PX, line_y)
            line_y += y1 - y0
        box = canvas.create_rectangle(
            box_x, box_y, box_x + width, box_y + height, fill=hover.BOX_FACE, outline=reading.color, width=1.5, tags=_HOVER_TAG
        )
        # Each text just above the one before it, the first just above the box: stacked in the reading's order.
        above = box
        for text in texts:
            canvas.tag_raise(text, above)
            above = text

    def _hide_reading(self) -> None:
        for canvas in self.canvases.values():
            canvas.delete(_HOVER_TAG)

    def _put_reading_away(self, key: str) -> None:
        """Put the read-out away now if it is on ``key``'s chart (its picture is about to change)."""
        if self._hover_key == key:
            self.hover.stop()

    def _apply_view(self, updates: dict[str, str], verb: str, key: str | None = None, pinned: ChartGeometry | None = None) -> None:
        """Write zoom/pan results into the fields (undoably) and redraw.

        The axis limits go into the fields of the chart's own nation (tab
        ``key``); the dates are the same for every chart. ``pinned``: the
        chart's geometry with those limits, for the next pan if it comes
        before the chart is drawn (``_awaited``).
        """
        nation = next((nation for nation in NATIONS if nation.key == key), None)
        own = {option.name for option in NATION_OPTIONS}
        updates = {
            nation_choice(nation, by_name(name)) if nation and name in own else name: text for name, text in updates.items()
        }
        limits = {name: text for name, text in updates.items() if name not in ("start", "end")}
        if key is not None and pinned is not None and limits:
            self._limits_awaited[key] = (limits, pinned)
        self._remember_step()
        # A limit whose "All" is ticked goes into every nation's box (batch 18.2).
        copies = limit_copies(updates, self._snapshot()[1])
        self._set_texts({**updates, **copies})
        prefix = f"{nation.name}: " if nation and any(":" in name for name in updates) else ""
        changed = prefix + ", ".join(f"{option_of(name).label} {text or '(today)'}" for name, text in updates.items())
        copied = sorted({option_of(key).label for key in copies}, key=[by_name(name).label for name in LIMITS].index)
        if copied:
            changed += f" ({' and '.join(copied)} for every nation: All)"
        self._append_log(f"--- {verb.lower()}: {changed}\n")
        self._update_dependent_controls()
        self.request_redraw()

    def _remember_step(self, preview: bool = False) -> None:
        """Keep the controls' choices for Back and Unzoom, before a zoom, pan, Unzoom or Reset changes them.

        ``preview``: keep the preview's settings too (a Reset changes them).
        At most ``_HISTORY_LIMIT`` steps; the oldest go, but never Unzoom's
        target or the Reset it is counted from (``frontend.trim_history``).
        """
        self.history.append((self._snapshot(), self._preview_settings() if preview else None))
        trim_history(self.history, _HISTORY_LIMIT)

    def _preview_settings(self) -> tuple[str, dict[str, bool]]:
        """The preview's mode ("fit" or "actual") and each size's aspect-ratio lock."""
        return self.zoom.get(), {name: editor.keep_ratio.get() for name, editor in self.size_editors.items()}

    def _set_preview(self, zoom: str, keep_ratio: dict[str, bool]) -> None:
        """Set the preview's mode and the aspect-ratio locks (Reset, and Back after it)."""
        if self.zoom.get() != zoom:
            self.zoom.set(zoom)
            self._refresh_all_views()
        for name, keep in keep_ratio.items():
            editor = self.size_editors[name]
            editor.keep_ratio.set(keep)
            editor.lock_changed()

    def _unzoomed(self) -> bool:
        """True when there is no view before the first zoom or move since the last Reset to go back to, or it is the one shown (``frontend.unzoom_target``)."""
        target = unzoom_target(self.history)
        return target is None or self.history[target][0] == self._snapshot()

    def _update_view_buttons(self) -> None:
        """Grey Back, Unzoom and Reset while they would do nothing (Terry, 2026-10-08; Reset since batch 28.1), as the web page does."""
        self.back_button.state(["!disabled"] if self.history else ["disabled"])
        self.unzoom_button.state(["disabled"] if self._unzoomed() else ["!disabled"])
        for each in date_buttons(self.drawn_config):
            self.date_widgets[each.key].state(["disabled"] if each.greyed else ["!disabled"])
            self._date_greyed[each.key] = each.greyed
        self.reset_button.state(["disabled"] if self._at_reset() else ["!disabled"])

    def _at_reset(self) -> bool:
        """True when Reset would change nothing: the choices at their defaults (``frontend.reset_changes_nothing``), "Fit to window", every size lock ticked."""
        return (
            reset_changes_nothing(self._snapshot())
            and self.zoom.get() == _DEFAULT_PREVIEW
            and all(editor.keep_ratio.get() for editor in self.size_editors.values())
        )

    def _move_dates(self, shift: float, scale: float, verb: str) -> None:
        """Earlier, Later or Zoom out (35.4, ``frontend.move_dates_updates``, as on the page): one step that Back undoes.

        From the dates being drawn if a drawing is under way, so a second click
        moves on from the first, where the chart shown would give the same dates
        again. Nothing is kept for Back when the fields already say it.
        """
        shown = self.drawn_config
        if shown is None:
            return
        being_drawn = (self.pending[0] if self.pending is not None else self.target_config) if self.rendering else shown
        start = being_drawn.start if being_drawn.start is not None else shown.start
        updates = move_dates_updates(start, being_drawn.end, shift=shift, scale=scale)
        payloads = self._snapshot()[0]
        if all(payloads.get(name, "") == text for name, text in updates.items()):
            return
        self._apply_view(updates, verb)

    def _back(self) -> None:
        if not self.history:
            self.status.set("Nothing to go back to.")
            return
        choices, preview = self.history.pop()
        self._load_choices(choices)
        if preview is not None:
            self._set_preview(*preview)
        self.request_redraw()

    def _unzoom(self) -> None:
        """Return to the view before the first zoom or move since the last Reset: one more step, so Back returns to the zoom."""
        if self._unzoomed():
            self.status.set("Not zoomed.")
            return
        first = self.history[unzoom_target(self.history)][0]
        self._remember_step()
        self._load_choices(first)
        self.request_redraw()

    # -- actions ------------------------------------------------------------

    def _append_log(self, text: str, tag: str | None = None) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text, (tag,) if tag else ())
        self.log.see("end")
        self.log.configure(state="disabled")
        last_line = next((line.strip() for line in reversed(text.splitlines()) if line.strip()), "")
        if last_line and self.rendering:
            self.status.set(last_line)

    def _current_tab_key(self) -> str | None:
        selected = self.notebook.select()
        for key, tab in self.tabs.items():
            if str(tab) == selected:
                return key
        return None

    def _export_chart(self) -> None:
        """Export chart (batch 11.1, decision 46): this tab's chart as an image, or the data it shows (``export``).

        The format is the file's extension (``export.format_of``); a name with
        none the program writes gets the extension of the type chosen in the
        dialog. Windows' dialog does that itself, given a default extension:
        it shows the name with the type's extension, changes it when another
        type is chosen, and asks before replacing a file of that name
        (measured 2026-10-27 with Tk 9.0: without one it returned the name as
        typed). "XLSX-global", the second XLSX type, is a workbook with a
        sheet for each chart shown, named as its tab. The file is made
        (``saved_files``) from the chart as drawn, by the saved files' settings
        as they are now (``PlotConfig.saved_with``, batch 55). One that is
        drawn again for it (a PDF, an SVG, a picture with more dots or a
        watermark: ``saved_files.draws_again``) is refused while a drawing
        runs, since saving draws on this thread while the worker draws on its
        own (matplotlib's font cache is shared). The others are written while
        a drawing runs: a PNG's and a JPG's dots are there, and reading a
        figure's lines draws nothing.

        The dialog offers the chart's name with the type's extension where no
        file has it, else the next free name (``SavedFiles.free_path``, batch
        33), and the file is written as ``_write_saved`` writes it.
        """
        key = self._current_tab_key()
        if key is None or key not in self.figures:
            self.status.set("Nothing drawn in this tab yet.")
            return
        figure, drawn = self.figures[key]
        types = {caption: (extension, every) for caption, extension, every in EXPORT_CHOICES}
        if self.export_type.get() not in types:
            self.export_type.set(EXPORT_CHOICES[0][0])
        folder = save_dialog_folder(self._save_folder)
        offered = self._saved_files.free_path(os.path.join(folder, saved_export_name(key, drawn, types[self.export_type.get()][0])))
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Export chart",
            filetypes=[(caption, f"*{extension}") for caption, extension, _every in EXPORT_CHOICES],
            typevariable=self.export_type,
            defaultextension=types[self.export_type.get()][0],
            initialfile=os.path.splitext(os.path.basename(offered))[0],
            initialdir=folder,
        )
        if not path:
            return
        self._save_folder = os.path.dirname(path)
        chosen, every = types.get(self.export_type.get(), (EXPORT_CHOICES[0][1], False))
        extension = export.format_of(path)
        if extension is None:
            path, extension = path + chosen, chosen
        if every and extension == ".xlsx" and self.rendering:  # some of its sheets are still the charts of the choices before (54.39)
            self.status.set("Not exported: charts are being drawn. Export the workbook of every chart once they are.")
            return
        now = settings_in(self.payload_vars[SETTINGS_OPTION].get())
        if self.rendering and saved_files.draws_again(extension, drawn.saved_with(now)):
            others = self._wait is not None and self._wait.counts_others
            being_drawn, drawn_words = ("the other tabs are", "they are") if others else ("a chart is", "it is")
            self.status.set(f"Not exported: {being_drawn} being drawn. Export the {extension[1:].upper()} once {drawn_words} drawn.")
            return
        shown = [key]
        if every and extension == ".xlsx":
            shown = [
                country.key
                for country in CHARTS
                if country.key in self.figures and self.notebook.tab(self.tabs[country.key], "state") != "hidden"
            ]
        try:
            written = self._write_saved(path, saved_files.file_bytes(extension, [
                saved_files.SavedChart(self.figures[each][0], self.pngs[each], self.figures[each][1].saved_with(now), each, TAB_TITLES.get(each, each))
                for each in shown
            ]))
        except ImportError as exc:  # openpyxl, imported only for a workbook
            self.status.set(f"Not exported: a workbook needs the openpyxl package ({exc}).")
            return
        except OSError as exc:
            self.status.set(f"Not exported: {exc}")
            return
        self.status.set(self._saved_note or f"Exported {written}")

    def _save_log(self) -> None:
        """Save the whole message log, as shown, to a text file (Terry, 2026-10-13, batch 15.3).

        Named by the minute of saving (``frontend.saved_log_name``), or the
        next free name where a file has it (batch 33); written as UTF-8, with
        Windows line endings on Windows (as text mode wrote it before), as
        ``_write_saved`` writes it.
        """
        folder = save_dialog_folder(self._save_folder)
        offered = self._saved_files.free_path(os.path.join(folder, saved_log_name(pd.Timestamp.now())))
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Save message log",
            defaultextension=".txt",
            filetypes=[("Text file", "*.txt"), ("All files", "*.*")],
            initialfile=os.path.basename(offered),
            initialdir=folder,
        )
        if not path:
            return
        self._save_folder = os.path.dirname(path)
        try:
            text = self.log.get("1.0", "end-1c")
            if named := tuple(index for index in PRIVATE_INDEXES if index.name in text):  # batch 57.1: whose they are, as in every saved file
                text += "\n" + private_data.notice(named)
            written = self._write_saved(path, text.replace("\n", os.linesep).encode("utf-8"))
        except OSError as exc:
            self.status.set(f"Message log not saved: {exc}")
            return
        self.status.set(self._saved_note or f"Saved the message log to {written}")

    def _write_saved(self, path: str, data: bytes) -> str:
        """Write ``data`` to the file picked in a save dialog, by the rule every save follows (batch 33); return the name written.

        Windows' dialog asked before replacing a file already there
        (measured 2026-10-28 with Tk 9.0.4, with and without a default
        extension), so the name picked is replaced, and counts as written by
        the window. A file another program holds (a workbook open in Excel)
        is left as it is and the data written under the next free name,
        which the message log and the status line say (``_note_saved``).
        """
        self._saved_note = ""
        return self._saved_files.write(path, data, chosen=True)

    def _note_saved(self, text: str) -> None:
        """Where a saved file went instead of the name picked (``export.SavedFiles``): into the message log, and kept for the status line."""
        self._saved_note = text.strip()
        self._append_log(f"{self._saved_note}\n")

    def _refresh(self, automatic: bool = False) -> None:
        """Draw again with the latest data: the quotes of the moment, and anything downloaded over an hour ago; every chart, the tab in front's first (54.39).

        The intraday quotes are fetched for every drawing anyway; the rest
        of the session's downloads are kept, and those older than
        ``DOWNLOAD_MAX_AGE_SECONDS`` are dropped here so the drawing fetches
        them again, as the web page does for every drawing; those of a
        source that publishes monthly or slower only once past its span
        (``refresh.forget_old_downloads``, decision 235). The button asks a
        source that has failed again at once; the ``automatic`` refresh, every
        few minutes, only ten minutes after it failed (54.39 (b)).
        """
        self._append_log(f"--- refresh: {forget_old_downloads(failed_too=not automatic)}\n")
        self.request_redraw(force=True)

    # -- automatic refresh (batch 11.3) ---------------------------------------

    def _auto_refresh_minutes(self) -> int | None:
        """The minutes the automatic refresh runs at for the controls now, or None for none: unticked, greyed, or its minutes wrong."""
        payloads, flags = self._snapshot()
        if not flags.get("auto-refresh") or "auto-refresh" in idle_choices(payloads, flags):
            return None
        text = payloads.get("auto-refresh-minutes", "").strip()
        try:
            return parse_auto_refresh_minutes(text) if text else PlotConfig().refresh_minutes
        except ValueError:
            return None  # marked in red, and nothing drawn (``request_redraw``)

    def _update_auto_refresh(self) -> None:
        """Grey the automatic refresh's box and minutes where it can bring nothing new, and start or stop its timer.

        Called before each drawing is asked for, since the End date's text
        is one of the things it turns on, which ``_update_dependent_controls``
        is not called for. So are the intraday quotes and the projections to
        today (batch 28.1, ``options.latest_idle``), greyed here too, and the
        End date's exchange rates, by a Start before the euro (13.1). A change
        of the box or the minutes draws nothing (``PlotConfig.same_chart``),
        so the timer starts afresh here.
        """
        payloads, flags = self._snapshot()
        greyed = idle_choices(payloads, flags)
        for name in ("current", "projections", "end-rates"):
            self.flag_boxes[name].state(["disabled"] if name in greyed else ["!disabled"])
        idle = "auto-refresh" in greyed
        self.flag_boxes["auto-refresh"].state(["disabled"] if idle else ["!disabled"])
        state = ["disabled"] if idle or not flags.get("auto-refresh") else ["!disabled"]
        for widgets in (self.value_entries, self.value_labels):
            widgets["auto-refresh-minutes"].state(state)
        self.hints["auto-refresh-minutes"].update()
        self._schedule_auto_refresh(restart=False)

    def _schedule_auto_refresh(self, restart: bool) -> None:
        """Run the automatic refresh's timer at the minutes the controls give, or stop it; ``restart``: from now, even at the same minutes."""
        minutes = self._auto_refresh_minutes()
        if minutes == self._auto_minutes and self._auto_after_id is not None and not restart:
            return
        if self._auto_after_id is not None:
            self.root.after_cancel(self._auto_after_id)
            self._auto_after_id = None
        self._auto_minutes = minutes
        if minutes is not None:
            self._auto_after_id = self.root.after(minutes * 60_000, self._auto_refresh_tick)

    def _auto_refresh_tick(self) -> None:
        """The automatic refresh's minutes are up: whether to draw again is found on a thread (the quotes asked for outside market hours)."""
        self._auto_after_id = None
        if self.rendering:
            return  # the drawing under way starts the minutes again when it ends
        payloads, flags = self._snapshot()
        try:
            config = config_from_choices(drawn_payloads(payloads, flags), flags)
        except ValueError:
            return  # nothing can be drawn: the next change of the controls starts the timer again
        if config.refresh_brings_nothing is not None:
            self._update_auto_refresh()  # greyed now: a date given as today is past
            return
        self._append_log(f"--- automatic refresh, every {self._auto_minutes} minutes\n")

        def check() -> None:
            with this_thread_output_to(lambda text: self.messages.put(("log", text))), http.drawing_downloads():
                due = self._auto_ticker.due(config)
            self.messages.put(("auto refresh", due))

        threading.Thread(target=check, daemon=True).start()

    def _auto_refresh_checked(self, due: bool) -> None:
        """A tick's answer: draw again as Refresh does, or wait the minutes again."""
        if due:
            self._refresh(automatic=True)
        else:
            self._schedule_auto_refresh(restart=True)

    def _reset(self) -> None:
        """Back to the default charts for the nations ticked, and the preview's defaults: "Fit to window", aspect ratio preserved.

        Terry, 2026-10-12: Reset left the preview's two settings as they were.
        Terry, 2026-10-20 (batch 17.5): Reset leaves the nation boxes alone
        (``frontend.reset_choices``). Back undoes all of it.
        """
        self._remember_step(preview=True)
        payloads, flags = self._snapshot()
        self._load_choices(reset_choices(flags, payloads[SETTINGS_OPTION]))
        self._set_preview(_DEFAULT_PREVIEW, {name: True for name in self.size_editors})
        self.request_redraw()

    def _copy_command(self) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(self.command.get())
        self.status.set("Command line copied.")

    def _copy_web_address(self) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(self.web_address.get())
        self.status.set("Web page address copied.")

    def _open_web_address(self) -> None:
        """Go: this chart on the web page, in the default browser (batch 31.8)."""
        if webbrowser.open(self.web_address.get()):
            self.status.set("The chart opened on the web page in your browser.")
        else:
            self.status.set("No browser could be opened: copy the web page's address instead.")

    def _window_configured(self, event: tk.Event) -> None:
        """Keep the window's size and place while it is neither maximized nor minimized, and whether it is maximized.

        Windows reports a maximized window's own geometry as the monitor's
        size, its corner just off the screen; remembered as that, it came
        back as a huge plain window. So the size before maximizing is kept,
        and the window is maximized again at the next start.
        """
        if event.widget is not self.root:
            return  # the toplevel's binding also sees every child's events
        state = self.root.state()
        if state == "normal":
            self._normal_geometry = self.root.geometry()
            self._maximized = False
        elif state == "zoomed":
            self._maximized = True

    def _remember(self) -> None:
        """Save the last drawn choices and the window layout for the next session, after each drawing and on closing.

        Of ``_SETTINGS_KEYS``, "settings" governs what is changed inside
        Settings, one text among the payloads, and "other choices" the rest: the
        chart's choices, the preview's settings and the column's width (batches
        24.6, 31.1 and 55.3). Ticked, a box's part is saved as it is now;
        unticked, as it was read at the start, so a box unticked as the window
        closes leaves what was remembered of its part as it was before,
        whatever was saved meanwhile (batch 34.2; Terry, decision 93; each
        command window has its own file). The boxes' own states are saved by
        ``frontend.boxes_to_keep``, and the rest of the layout as it is now.

        Ticked, the chart's choices saved are the last drawing's that drew a
        curve, or those read at the start while none has: a chart with no
        curve is never remembered, the page's rule (``web.kept_line``; Terry,
        2026-11-03, overruling the call to leave the window as it was).
        """
        if self.drawn_choices is None:
            return
        boxes = Boxes(*(box.get() for box in self.remember))
        settings = at_start = self._settings_at_start
        if boxes.choices:
            if self.kept_choices is not None:
                payloads, flags = self.kept_choices
            else:
                payloads, flags = settings.get("payloads", {}), settings.get("flags", {})
            # The hover read-out's box takes effect with no drawing (batch 11.2),
            # and so does the automatic refresh's (11.3), so they are remembered
            # as they stand, as the preview's zoom is.
            flags = {**flags, "hover": self.flag_vars["hover"].get(), "auto-refresh": self.flag_vars["auto-refresh"].get()}
            # --no-ver lasts for this window (batch 37.2): at the next start no control could take it off.
            flags.pop("version", None)
            # The comparison's own measure of amounts (batch 51.2; Terry, 2026-12-01, decision 199): kept only with
            # the comparison on; left with it off, none, so its next opening takes the nations' ticks then
            # (``frontend.starting_choices``), as the page's line leaves them out (``options._compare_unit_tokens``).
            if not flags.get("compare", False):
                flags = {name: value for name, value in flags.items() if name not in COMPARE_UNITS}
            payloads = {**payloads, "auto-refresh-minutes": self.payload_vars["auto-refresh-minutes"].get()}
            settings = {
                "payloads": payloads,
                "flags": flags,
                "zoom": self.zoom.get(),
                "tab": None if self._current_tab_key() in self.private_vars else self._current_tab_key(),  # no private index's (57.1)
                "keep_ratio": {name: editor.keep_ratio.get() for name, editor in self.size_editors.items()},
                "column_width": round(self._usual_column_width(self.window_zoom.factor)),
                _OPEN_BLOCKS_KEY: [key for key, head in self.select_heads.items() if head.flow.shown],
            }
        # What is changed inside Settings, by its own box; a size that stood at the one's default goes to the other's.
        shown = self.kept_choices[0] if boxes.settings and self.kept_choices is not None else at_start.get("payloads", {})
        payloads = settings.get("payloads", {})
        if payloads.get(SETTINGS_OPTION, "") != shown.get(SETTINGS_OPTION, ""):
            settings = {**settings, "payloads": with_settings(payloads, shown.get(SETTINGS_OPTION, ""))}
        geometry = self._normal_geometry or self.root.geometry()
        error = save_state(
            {
                "version": STATE_VERSION,
                **settings,
                **boxes_said(boxes_to_keep(boxes, self._boxes_at_start, self._boxes_kept)),
                # The size and place before maximizing, and whether it is maximized.
                "geometry": geometry,
                "maximized": self._maximized,
                # How large everything in it is made (batch 59), kept with its size whatever the boxes say.
                window_zoom.STATE_KEY: round(self.window_zoom.factor, 4),
                # The work area of the monitor it is on, so that if that monitor
                # is gone at the next start, the window keeps its place relative
                # to another's corner (batch 15.4). None off Windows.
                "monitor": _window_monitor(geometry),
                # Every monitor there is, so that the next start can tell whether they are the same (batch 39). None off Windows.
                "monitors": [list(bounds) for bounds in monitors.monitor_bounds()] or None,
                # Where the save dialogs open next (batch 11.5; frontend.save_dialog_folder).
                "save_folder": self._save_folder,
                # What the drawings have taught the wait line (batch 35.1), kept whatever the box says, as the layout is.
                WAIT_FIGURES_KEY: self._wait_figures.to_saved(),
            }
        )
        if error is not None:
            self._append_log(error + "\n")

    def _close(self) -> None:
        self._remember()
        # Every callback still waiting, or it fires after the window is gone
        # ("invalid command name ..."): the poll, and a view refresh after a
        # resize, a redraw after typing, or a zoom after the wheel stops.
        pending = [self._zoomed_after, self._wait_after, self._arc_after, self._poll_id, self._text_after_id, self._auto_after_id, *self._resize_after_ids.values()]
        if self._wheel is not None:
            pending.append(self._wheel["after"])
        for after_id in pending:
            if after_id is not None:
                self.root.after_cancel(after_id)
        self.window_zoom.cancel()
        self.root.destroy()


def _window_frame() -> Rect:
    """Return how far a window's frame reaches beyond its inside: (left, top, right, bottom), in Tk's pixels.

    Tk's geometry ``WxH+X+Y`` gives the inside's size and the frame's
    outer corner (measured on Buddug at 125 %: the frame 9 px a side, its
    title bar 38, of which 8 a side are Windows' invisible resizing
    borders). Windows says how wide the frame is for the process's DPI
    (``AdjustWindowRectEx``, the window's standard style), so it is known
    before the window is shown. Nothing off Windows.
    """
    if sys.platform != "win32":
        return (0, 0, 0, 0)
    import ctypes
    from ctypes import wintypes

    ws_overlappedwindow = 0x00CF0000
    rect = wintypes.RECT(0, 0, 0, 0)
    try:
        if not ctypes.windll.user32.AdjustWindowRectEx(ctypes.byref(rect), ws_overlappedwindow, False, 0):
            return (0, 0, 0, 0)
    except (AttributeError, OSError):
        return (0, 0, 0, 0)
    return (-rect.left, -rect.top, rect.right, rect.bottom)


def _outer_rect(width: int, height: int, x: int, y: int, frame: Rect) -> Rect:
    """The window's whole rectangle, its frame included, from Tk's geometry (``_window_frame``)."""
    return (x, y, x + width + frame[0] + frame[2], y + height + frame[1] + frame[3])


def _middle(rect: Rect) -> Rect:
    """A rectangle's middle, as a rectangle of no size."""
    across, down = (rect[0] + rect[2]) // 2, (rect[1] + rect[3]) // 2
    return (across, down, across, down)


def _over_window(root: tk.Misc, width: int, height: int, areas: list[Rect] | None = None) -> str:
    """A geometry for a new window of this inside size over the middle of ``root``, on the monitor ``root`` is on.

    Batch 31.10 (Terry, 2026-10-28: More's window should "pop up on the
    same monitor where the GUI window is located"). Given a size and no
    place, Windows put it on the primary monitor, wherever the window was.
    Kept whole inside that monitor's work area (``areas``: every monitor's,
    ``monitors.monitor_work_areas`` by default); with none known, simply centred.
    """
    match = _GEOMETRY_PATTERN.match(root.geometry())
    if not match:
        return f"{width}x{height}"
    frame = _window_frame()
    outer = _outer_rect(*map(int, match.groups()), frame)
    x = (outer[0] + outer[2]) // 2 - (width + frame[0] + frame[2]) // 2
    y = (outer[1] + outer[3]) // 2 - (height + frame[1] + frame[3]) // 2
    areas = monitors.monitor_work_areas() if areas is None else areas
    if areas:
        left, top, right, bottom = monitors.monitor_of(outer, areas)
        x = max(left, min(x, right - (width + frame[0] + frame[2])))
        y = max(top, min(y, bottom - (height + frame[1] + frame[3])))
    return f"{width}x{height}+{x}+{y}"


def _beside(mark: Rect, width: int, height: int, areas: list[Rect], screen: tuple[int, int]) -> str:
    """A place (``+X+Y``) for an ⓘ's panel of this inside size: right of the ⓘ (``mark``, its rectangle), its top level with it, kept whole on the ⓘ's monitor.

    Found 2026-10-29 by Terry, with the window's harness on his monitor 2,
    above the primary: the panel was kept inside the primary screen
    (``winfo_screenwidth``, and ``max(y, 0)``), so above it, at a negative
    y, it came up on the primary's top edge. Now inside the work area of
    the monitor holding the ⓘ (``areas``, ``monitors.monitor_work_areas``), as
    More's window is (``_over_window``, batch 31.10); with no monitors
    known (not Windows), inside the primary ``screen`` as before.
    """
    x, y = mark[2] + 6, mark[1]
    if areas:
        frame = _window_frame()
        left, top, right, bottom = monitors.monitor_of(mark, areas)
        x = max(left, min(x, right - (width + frame[0] + frame[2])))
        y = max(top, min(y, bottom - (height + frame[1] + frame[3])))
        return f"+{x}+{y}"
    x = min(x, screen[0] - width - 8)
    y = min(y, screen[1] - height - 48)
    return f"+{max(x, 0)}+{max(y, 0)}"


def _moved_onto_a_monitor(width: int, height: int, x: int, y: int, areas: list[Rect], own: Rect | None, frame: Rect) -> str:
    """Return a geometry that shows all of a window on one monitor: moved first, and shrunk, keeping its shape, only if it cannot fit there.

    Terry, 2026-10-13 (batch 15.4): a window remembered on a monitor no
    longer there came back at the default size and place; it should keep
    its size and place on another monitor, shifted or shrunk only where
    needed so that all of it shows. With its own monitor remembered
    (``own``, a work area), it goes to the remaining one nearest to that,
    at the same place relative to that one's top left corner; without it,
    to the monitor holding most of it, else the nearest.

    Then as NG_analysis's windows do (``monitors.fitted``; Terry, 2026-11-03
    and 2026-11-04, batch 39): to the corner nearest its middle if it passes an
    edge, and by one factor if it still cannot fit, so its shape is kept
    (each side was cut on its own before), with the frame, which does not
    shrink, on that monitor's work area too. Run on Buddug's three upper
    monitors unplugged, Terry's 3456x1944 window across two of them comes
    back 3456x1944 at the main screen's left, where 15.4 kept it 167 px in.
    The chart is scaled to its tab (``_refresh_view``), so nothing is drawn
    again for it, and one geometry set before the window is shown leaves
    no resize to undo the move, the trap NG_analysis's windows have.
    """
    if own is not None:
        # The nearest; of those touching it, the one whose middle is nearest its middle.
        target = min(areas, key=lambda area: (monitors.gap(area, own), monitors.gap(_middle(area), _middle(own))))
        x, y = target[0] + x - own[0], target[1] + y - own[1]
    else:
        target = monitors.monitor_of(_outer_rect(width, height, x, y, frame), areas)
    scale, (x, y) = monitors.fitted((width, height), (frame[0] + frame[2], frame[1] + frame[3]), (x, y), target)
    return f"{int(width * scale)}x{int(height * scale)}+{x}+{y}"


def _window_monitor(geometry: str) -> list[int] | None:
    """The work area of the monitor holding most of a window with this geometry, for the remembered settings."""
    match = _GEOMETRY_PATTERN.match(geometry)
    areas = monitors.monitor_work_areas()
    if not match or not areas:
        return None
    return list(monitors.monitor_of(_outer_rect(*map(int, match.groups()), _window_frame()), areas))


def _as_rect(value: object) -> Rect | None:
    """A rectangle read from the remembered settings, or None if it is not one."""
    if isinstance(value, list) and len(value) == 4 and all(isinstance(number, int) for number in value):
        return tuple(value)
    return None


def _remembered_monitor(state: dict) -> Rect | None:
    """The work area of the monitor the window was on when its settings were saved, if they say (since batch 15)."""
    return _as_rect(state.get("monitor"))


def _monitors_changed(state: dict, areas: list[Rect], bounds: list[Rect]) -> bool:
    """True when the monitors now are not those the settings were saved with (batch 39).

    Told by their whole rectangles (``bounds``, ``monitors.monitor_bounds``), in
    any order: a taskbar moved or hidden changes a work area, not the monitors.
    Settings saved before batch 39 hold one work area, the window's monitor's: gone
    from ``areas``, they have changed; otherwise they are taken to be the same, so a
    window stretched across several is not shrunk at the first start after the upgrade.
    """
    saved = state.get("monitors")
    rects = [_as_rect(value) for value in saved] if isinstance(saved, list) else []
    if rects and None not in rects:
        return sorted(rects) != sorted(bounds)
    own = _remembered_monitor(state)
    return own is not None and own not in areas


def _title_bar_on_screen(width: int, x: int, y: int, areas: list[tuple[int, int, int, int]]) -> bool:
    """True when enough of a window's title bar (``_MIN_TITLE_ON_SCREEN_PX`` of it, half its height) is on one monitor."""
    for left, top, right, bottom in areas:
        across = min(x + width, right) - max(x, left)
        down = min(y + _TITLE_BAR_PX, bottom) - max(y, top)
        if across >= min(_MIN_TITLE_ON_SCREEN_PX, width) and down >= _TITLE_BAR_PX // 2:
            return True
    return False


def _remembered_geometry(width: int, height: int, x: int, y: int, state: dict, areas: list[Rect], bounds: list[Rect], frame: Rect) -> str:
    """Return the geometry a window remembered at this size and place opens with, the monitors being known.

    Terry, 2026-10-12: a window made larger than the default, moved to another
    monitor or stretched across several came back at the default size on the
    main screen; his remembered window, 3456x1944 at (1115, -2149), sat across
    two of the three monitors above it. So any size and place is kept while the
    monitors are those it was saved with and enough of the title bar is on one
    of them to drag the window by (``_title_bar_on_screen``), even with part of
    the window off the screens.

    Terry, 2026-11-04 (batch 39), of a size "remembered from a previous run that
    may have used a larger monitor than the present run": where the monitors
    have changed, a window on one of them that fits stays as it is, and one
    that does not is moved, then shrunk only as far as shows all of it on the
    monitor holding most of it. A window with no title bar to drag (its monitor
    since unplugged) goes to the monitor nearest the one it was on, as in batch
    15.4 (``_moved_onto_a_monitor`` for both).
    """
    reachable = _title_bar_on_screen(width, x, y, areas)
    if reachable and not _monitors_changed(state, areas, bounds):
        return f"{width}x{height}+{x}+{y}"
    return _moved_onto_a_monitor(width, height, x, y, areas, None if reachable else _remembered_monitor(state), frame)


def _initial_geometry(root: tk.Tk, state: dict) -> str:
    """Return the remembered window geometry (``_remembered_geometry``) if the settings hold one, else 90 % of the main screen.

    Without the monitors' list (not Windows), the main screen's old test.
    """
    screen_width, screen_height = root.winfo_screenwidth(), root.winfo_screenheight()
    match = _GEOMETRY_PATTERN.match(str(state.get("geometry", "")))
    if match:
        width, height, x, y = map(int, match.groups())
        areas = monitors.monitor_work_areas()
        if areas:
            return _remembered_geometry(width, height, x, y, state, areas, monitors.monitor_bounds(), _window_frame())
        elif width <= screen_width and height <= screen_height and 0 <= x < screen_width - 100 and 0 <= y < screen_height - 100:
            return f"{width}x{height}+{x}+{y}"
    return f"{round(screen_width * _SCREEN_FRACTION)}x{round(screen_height * _SCREEN_FRACTION)}+20+20"


def line_start(cli_payloads: dict[str, str], cli_flags: dict[str, bool], state: dict) -> dict[str, bool | Boxes]:
    """What a command line says of the window's start beyond its choices: the "Remember my" boxes, else as ``state`` kept them; whether the preview starts at Reset's settings (batch 38); and whether it names the comparison, whose tab is then in front (54.29)."""
    return {
        "remember": boxes_at_start(cli_payloads, cli_flags, boxes_in(state)),
        "from_reset": bool(series_named(cli_payloads, cli_flags)),
        "on_compare": cli_flags.get("compare", "compare-measure" in cli_payloads),
    }


def run_gui(
    config: PlotConfig, cli_payloads: dict[str, str] | None = None, cli_flags: dict[str, bool] | None = None
) -> None:
    """Open the window and run until it is closed.

    ``config`` is what the command line described; ``cli_payloads`` and
    ``cli_flags`` are the options it named, which override the remembered
    settings (see ``starting_choices``).
    """
    _enable_windows_dpi_awareness()
    http.enable_download_cache()
    # Batch 20: drawn from when a source fails. Their folder's pass (41.2) says nothing unless it meets an
    # error, which goes in the message log: a print here would reach no one the window shows.
    copies_note = http.enable_last_good_copies()
    cli_payloads, cli_flags = cli_payloads or {}, cli_flags or {}
    state, note, remembered_in = load_state()
    choices, notes = starting_choices(config, cli_payloads, cli_flags, state, remembered_in)
    if note:
        notes.insert(0, note)
    if copies_note:
        notes.append(copies_note)
    previous = _foreground_window()  # the window with the keyboard before this one opens: usually the command window
    root = tk.Tk()
    root.title(WINDOW_TITLE)
    geometry = _initial_geometry(root, state)
    root.geometry(geometry)
    if state.get("maximized") is True:
        # Maximized on the monitor its remembered size and place are on.
        root.state("zoomed")
    app = RatesPlotApp(root, choices, notes, state, normal_geometry=geometry, **line_start(cli_payloads, cli_flags, state))
    app.wheel_takes_keyboard = True
    # Once it is shown (the first idle maps it), the keyboard goes back (batch 31.9).
    root.after_idle(lambda: root.after(_HAND_BACK_MS, lambda: _hand_keyboard_back(root, previous)))
    root.mainloop()


def _foreground_window() -> int:
    """The window that has the keyboard now (Windows' foreground window); 0 off Windows or if none."""
    if sys.platform != "win32":
        return 0
    import ctypes

    return int(ctypes.windll.user32.GetForegroundWindow() or 0)


def _frame_of(window: tk.Misc) -> int:
    """The Windows handle of a toplevel's frame, the window ``GetForegroundWindow`` names."""
    return int(window.wm_frame(), 16)


def _hand_keyboard_back(root: tk.Misc, previous: int) -> bool:
    """Give the keyboard back to ``previous``, the window that had it before this one opened; True if it was given.

    Batch 31.9 (Terry, 2026-10-28: "when the window first opens, that it
    not have keyboard focus at all, until a pointer click of any type, or a
    wheel action, occurs with the pointer inside the window"). Started from
    a command window, Windows makes the new window the one with the
    keyboard, so what is typed next lands in it. Tk cannot show a window
    without its taking the keyboard, so it is given back once shown: done
    only while this window has it, for a ``previous`` that still exists and
    is not this one, and allowed then by Windows, since the process with
    the keyboard may hand it on. A click inside takes it again, as any
    click on a window without it does; a turn of the wheel, which Windows
    sends to the window under the pointer without the keyboard, takes it
    too (``RatesPlotApp._wheel_takes_keyboard``). Ctrl+S and F5 work from
    then on.
    """
    if sys.platform != "win32" or not previous:
        return False
    import ctypes

    user32 = ctypes.windll.user32
    ours = _frame_of(root)
    if previous == ours or not user32.IsWindow(previous) or user32.GetForegroundWindow() != ours:
        return False
    return bool(user32.SetForegroundWindow(previous))
