#!/usr/bin/env python3
"""Check the window (``ratesplot/gui.py``): its charts against the command line's, and how it behaves.

Two parts, both run by default:

* ``charts``: for a few regression cases the window is opened on the case as
  the command line opens it (``cli.parse_choices``, ``config_from_choices``,
  ``frontend.starting_choices``, ``RatesPlotApp``), and each chart it draws
  is hashed against the command line's (``tools/verify_charts.run``, into
  ``out/verify_gui/NAME/``): IDENTICAL or DIFFER. The command line the window
  writes must draw what it came from (``options.drawn_config`` per nation).
* ``window``: the window driven as a person drives it, through the calls its
  controls make (a box ticked: its variable set, then ``_flag_changed``; a
  field typed: its variable set, the redraw waiting as after a keystroke; a
  drag on a chart: ``_zoom_to_box``), group by group. Each check prints ``ok``
  or ``FAIL``: the controls' states and grey-outs, the fields a view writes,
  the message log's lines, and the written command line drawing what the
  window shows.

The window runs in this process, with a scratch ``APPDATA`` set before the
program is imported, so the settings a person's own window remembers are
never read or written. Downloads come from the regression tool's disk cache
(``--cache``, default ``out/download_cache``, shared with
``tools/regress_charts.py``) and every case pins its end (``--e:2026-09-01``),
so nothing is fetched live once the cache is warm, but for the ``projections``
group, whose chart must end today for anything to be projected (it draws with
``--no-cur``, so no quote of the moment can make two drawings differ);
``--synthetic`` draws from made-up data instead (``tools/synthetic_sources.py``). Needs Tk and a display:
Windows has both; on Linux, ``xvfb-run``.

The groups grew from the scripts that tested the window in batches 5 to 18
(2026-10-13 to 2026-10-23, kept outside the repository), each brought up to
date with the program. Batch 11 adds its window features' tests here (the
export dialog, the hover read-out, automatic refresh). Run it after any change
to ``gui.py`` or ``frontend.py``, as ``tools/verify_web.py`` after one to
``web.py``; it is not part of every regression run.

Usage (from the project root)::

    python tools/verify_gui.py                          # both parts (a few minutes once the cache is warm)
    python tools/verify_gui.py --only window            # or --only charts
    python tools/verify_gui.py --group limits,levels    # some of the window's groups
    python tools/verify_gui.py --list                   # the chart cases and the groups
    python tools/verify_gui.py --synthetic              # made-up data, no network
    python tools/verify_gui.py --place +988+-3800       # the windows' top left elsewhere (Buddug: an upper monitor's)
    python tools/verify_gui.py --keep                   # a failed check keeps the run's temporary folders

Exit code 1 on any DIFFER or FAIL. The run's temporary folders in Temp (its scratch
APPDATA and its tests') are removed at its end, and those more than a day old at its
start (``tools/temp_folders.py``, batch 41.1).
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import dataclasses
import hashlib
import io
import math
import json
import os
import re
import subprocess
import sys
import threading
import time
import types
from pathlib import Path
from typing import Callable, Mapping

# The window's buttons are labelled "◀ Back" and the like; a console or pipe
# in the Windows code page cannot encode them. Escape what it cannot show
# rather than fail (before ratesplot is imported: its output router writes
# through the stream that is sys.stdout now).
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="backslashreplace")

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import temp_folders  # noqa: E402  (batch 41.1: every folder this run makes removed at its end)

# A scratch APPDATA before anything reads it: the window loads and saves its
# settings there (frontend.state_folder), never in the person's own.
SCRATCH_APPDATA = str(temp_folders.make("verify_gui"))
os.environ["APPDATA"] = SCRATCH_APPDATA

import verify_charts  # noqa: E402  (first: it sets the Agg backend before pyplot is imported)
import tkinter as tk  # noqa: E402
from tkinter import font as tkfont  # noqa: E402
from tkinter import ttk  # noqa: E402

import matplotlib.dates as mdates  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backend_bases import MouseEvent  # noqa: E402
from matplotlib.colors import to_hex  # noqa: E402
from matplotlib.backends.backend_agg import FigureCanvasAgg  # noqa: E402
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.text import Text  # noqa: E402
from PIL import Image  # noqa: E402

import side_by_side  # noqa: E402
import synthetic_sources  # noqa: E402
from regress_charts import CASES, PINNED_END, install_disk_cache  # noqa: E402

import ratesplot  # noqa: E402
from ratesplot import cli, export, frontend, gui, gui_settings, hover, http, monitors, options, tab_rows, wait, window_zoom  # noqa: E402
from ratesplot.axes import format_population, format_yield  # noqa: E402
from ratesplot.config import COMMODITY_KEYS, COMPANIES, COMPANY_KEYS, COMPARE_KEY, EQUITIES, EQUITY_KEYS, FX_COLOURS, NATIONS, TRUE_NATIONS, WEB_PAGE_ADDRESS  # noqa: E402
from ratesplot.console import this_thread_output_to  # noqa: E402
from ratesplot.compare import CHARTS, build_chart  # noqa: E402
from ratesplot.plotting import mark_quote_time, resolve_start  # noqa: E402
from ratesplot.version import version_text  # noqa: E402

# Regression cases drawn both ways: the defaults, a later start, -r with --reg,
# levels under -r, the UK and Germany with their curves, all four nations,
# both policy terms, each nation's own levels, Top and Bottom in a currency.
CHART_CASES = (
    "default", "c2015", "u_reg_r", "c_lv_r", "uk_rates", "de_rates", "all4", "policy_both", "nat_levels", "nat_fx", "inflation",
    "constant_pc", "cpi_sa", "population", "real_four",
    # Batch 26: the comparison chart after the four nations', the policy rates with end labels.
    "cmp_pol_l",
    # Batch 14.1: the price index and the population together, alone, the index mirrored on the left.
    "cpi_pop_alone",
    # Batch 14.2: the exchange rates of the other three nations, each at 100 on the Start, beside the amounts.
    "fx_amounts",
    # Batch 14.3: France alone with its curves, its levels, its own values, all five nations, the mortgage comparison.
    "fr_rates", "fr_lv", "fr_nat", "all5", "cmp_mort_fr",
    # Batch 14.3, decision 175: Portugal, the same, all six nations.
    "pt_rates", "pt_lv", "pt_nat", "all6", "cmp_mort_pt",
    # Batch 14.3, decision 177: Italy, the same, all seven nations.
    "it_rates", "it_lv", "it_nat", "all7", "cmp_mort_it",
    # Batch 14.3, decision 180: Spain, the same with its four levels, all eight nations.
    "es_rates", "es_lv", "es_nat", "all8", "cmp_mort_es",
    # Batch 14.3, decision 182: the Netherlands, the same, all nine nations.
    "nl_rates", "nl_lv", "nl_nat", "all9", "cmp_mort_nl",
    # Batch 14.3, decision 190: Japan, on readers of its own, all ten nations.
    "jp_rates", "jp_lv", "jp_nat", "all10", "cmp_jp",
    # Batch 14.3, decision 195: Australia, on readers of its own, all eleven nations.
    "au_rates", "au_lv", "au_nat", "all11", "cmp_au",
    # Batch 14.3, decision 210: Finland, the same as the euro nations, all twelve nations.
    "fi_rates", "fi_lv", "fi_nat", "all12", "cmp_mort_fi",
    # Batch 14.3, decision 211: Ireland, the same as Finland, all thirteen nations.
    "ie_rates", "ie_lv", "ie_nat", "all13", "cmp_mort_ie",
    # Batch 14.3, decision 212: Denmark, the same, its krone too, all fourteen nations.
    "dk_rates", "dk_lv", "dk_nat", "dk_master", "all14", "cmp_mort_dk",
    # Batch 14.3, decision 215: Norway, the same, its krone too, all fifteen nations.
    "no_rates", "no_lv", "no_nat", "no_master", "all15", "cmp_mort_no",
    # Batch 14.3, decision 260: South Korea, on readers of its own, its won too, all sixteen nations.
    "kr_rates", "kr_lv", "kr_nat", "kr_master", "all16", "cmp_kr",
    # Batch 14.3, decision 264: India, on readers of its own, its rupee too, all seventeen nations.
    "in_rates", "in_lv", "in_nat", "in_master", "all17", "cmp_in",
    # Batch 14.3, decisions 271 and 272: China, on readers of its own, its two debts, its yuan too, all eighteen nations.
    "cn_rates", "cn_imf", "cn_lv", "cn_nat", "cn_master", "all18", "cmp_cn",
    # Batch 14.3: Mexico, on readers of its own, its peso too, all nineteen nations.
    "mx_rates", "mx_lv", "mx_nat", "mx_master", "mx_y1978", "mx_public", "all19", "cmp_mx",
    # Batch 14.3: South Africa, on readers of its own, its rand too, all twenty nations.
    "za_rates", "za_nat", "za_master", "za_y1987", "za_debts1946", "za_lv_none", "all20", "cmp_za",
    # Batch 14.3: Brazil, on readers of its own, its real too, all twenty-one nations.
    "br_rates", "br_lv", "br_nat", "br_master", "br_y2021", "br_debts", "all21", "cmp_br",
    # Batch 14.3: Switzerland, on readers of its own, its franc too, all twenty-two nations.
    "ch_rates", "ch_lv", "ch_nat", "ch_master", "ch_y1987", "ch_mort", "all22", "cmp_ch",
    # Batch 14.3: Sweden, on the euro nations' code, its krona too, all twenty-three nations.
    "se_rates", "se_lv", "se_nat", "se_master", "se_y1990", "se_mort", "all23", "cmp_se",
    # Batch 14.3: New Zealand, on readers of its own, its dollar too, all twenty-four nations.
    "nz_rates", "nz_lv", "nz_nat", "nz_master", "nz_y1985", "nz_policy1999", "all24", "cmp_nz",
    # Batch 14.3: Iceland, on readers of its own, its real 10-year in the 10-year's place, its krónur too, all twenty-five nations.
    "is_rates", "is_lv", "is_nat", "is_master", "is_y1995", "is_policy2008", "is_default", "all25", "cmp_r10_is",
    # Batch 14.3: the European Union, on the euro nations' code, the euro area's policy and overnight rates, its total among its members', all twenty-six nations.
    "eu_rates", "eu_lv", "eu_nat", "eu_default", "all26", "cmp_eu", "cmp_total_members_eu",
    # Batch 14.3: Poland, Czechia, Hungary and Romania, on the euro nations' code with their own offices' yields and rates, Hungary's month ends, Romania's
    # months of its 10-year, their four moneys, all thirty nations.
    "pl_rates", "pl_lv", "pl_nat", "cz_rates", "cz_nat", "hu_rates", "hu_y1997", "hu_nat", "ro_rates", "ro_join", "ro_lv", "four_fx", "four_master_pln", "all30", "cmp_four",
)

NATION_KEYS = tuple(nation.key for nation in TRUE_NATIONS)  # in drawing order, as the window's tabs
# Where the windows open, their top left: --place's. They take the keyboard
# focus and must not be covered (Terry, 2026-10-28: on Buddug, the upper left
# of one of the upper monitors, his 2 or 3; "+988+-3800" is his 2's; ``placed``).
PLACE = (40, 40)
PLACE_PATTERN = re.compile(r"\+(-?\d+)\+(-?\d+)")
# Terry's window on Ambergris (its gui_state.json, 2026-09-29): the size a new control is checked at.
SIZE = "1728x972+40+40"
# A drawing whose downloads are not cached yet takes about 15 s, Germany's longer; every nation's with six checks running
# at once more than 300 s (2026-12-27, thirty nations).
SETTLE_SECONDS = 600
END = PINNED_END  # every window here ends on the regression set's pinned date

Check = Callable[..., None]


# ---------------------------------------------------------------------------
# The window, opened in this process
# ---------------------------------------------------------------------------


# The window's tables of controls, by key: a nation's are in them once its tab has been shown (12.2, ``RatesPlotApp._make_panel``).
CONTROL_TABLES = frozenset({
    "value_labels", "value_entries", "level_editors", "choice_editors", "hints", "unit_labels", "all_boxes", "info_marks", "master_vars", "master_boxes",
    "panel_flows",
})


class _Controls(Mapping):
    """One of those tables as a check reads it, whichever tabs the window has shown: a nation's control not yet made is made
    first, as opening its tab makes it, and every nation's where all are asked for."""

    def __init__(self, app: gui.RatesPlotApp, name: str) -> None:
        self._app, self._table = app, getattr(app, name)

    def __getitem__(self, key: str):
        if key not in self._table:
            make_panels(self._app, key.split(":")[0])
        return self._table[key]

    def __iter__(self):
        make_panels(self._app, *self._app._unmade)
        return iter(self._table)

    def __len__(self) -> int:
        return len(list(iter(self)))


def make_panels(app: gui.RatesPlotApp, *keys: str) -> None:
    """Make the controls of the tabs ``keys`` where they are not made yet; making them must change no choice."""
    for key in [key for key in keys if key in app._unmade]:
        before = app._snapshot()
        app._make_panel(key)
        if app._snapshot() != before:
            raise AssertionError(f"making the controls of the tab {key} changed the choices")


class _App:
    """The window's ``RatesPlotApp`` as a check has it: itself, but for its tables of controls (``_Controls``)."""

    def __init__(self, app: gui.RatesPlotApp) -> None:
        object.__setattr__(self, "itself", app)

    def __getattr__(self, name: str):
        return _Controls(self.itself, name) if name in CONTROL_TABLES else getattr(self.itself, name)

    def __setattr__(self, name: str, value: object) -> None:
        setattr(self.itself, name, value)


class Window:
    """A window opened on a command line, as ``gui.run_gui`` opens it, and the calls its controls make.

    ``blocks_open``: the boxes behind a button (``frontend.SELECT_BLOCKS``, 13.2) shown from the start, as after a press of
    each, for the checks that look at them; False: as a person finds the window.
    """

    blocks_open = True

    @property
    def app(self) -> gui.RatesPlotApp:
        return self._app

    @app.setter
    def app(self, app: gui.RatesPlotApp) -> None:
        self._app = _App(app)
        if self.blocks_open:
            for key in app.select_heads:
                app.show_boxes(key, True)

    def __init__(self, tokens: str, size: str | None = None, settle: bool = True, blocks_open: bool = True) -> None:
        size = size or SIZE  # read when called: --place sets it
        self.blocks_open = blocks_open
        payloads, flags, _parser = cli.parse_choices(tokens.split())
        config = cli.config_from_choices(payloads, flags)
        choices, notes = frontend.starting_choices(config, payloads, flags, {})
        self.root = new_root(size)
        self.app = gui.RatesPlotApp(self.root, choices, notes, {}, normal_geometry=size)
        if settle:
            self.settle()

    def settle(self, timeout: float = SETTLE_SECONDS) -> None:
        """Pump Tk until no drawing runs or waits and no typed text waits to be drawn."""
        app, root = self.app, self.root
        began = time.monotonic()
        while time.monotonic() - began < timeout:
            root.update()
            if not app.rendering and app.pending is None and app._text_after_id is None:
                # A finished drawing can queue another (a Refresh asked for meanwhile): look again.
                for _ in range(5):
                    root.update()
                    time.sleep(0.02)
                if not app.rendering and app.pending is None and app._text_after_id is None:
                    return
            time.sleep(0.05)
        raise TimeoutError(f"the window did not settle in {timeout} s")

    def pump(self, times: int = 10) -> None:
        for _ in range(times):
            self.root.update()

    def until(self, ready: Callable[[], bool], seconds: float = 10) -> None:
        """Pump Tk until ``ready`` says so, or ``seconds`` are over: the check after it says what was found."""
        began = time.monotonic()
        while not ready() and time.monotonic() - began < seconds:
            self.root.update()
            time.sleep(0.05)

    def shown(self) -> None:
        """Wait until Windows has the window on the screen, laid out: until then the handle can't be moved, every width is 1 and a click
        falls on nothing (12.0's full run, 2026-12-29). One minimised is put back; one never shown says why."""
        self.until(lambda: self.app.paned.winfo_ismapped() and self.app.column.winfo_width() > 1 or self.root.state() == "iconic")
        if self.root.state() == "iconic":
            print("    the window was minimised by someone or something else: put back")
            self.root.deiconify()
            self.until(lambda: self.app.paned.winfo_ismapped() and self.app.column.winfo_width() > 1)
        if not self.app.paned.winfo_ismapped():
            print(f"    Windows has not shown the window ({self.root.state()}, {self.root.geometry()}): too many are open at once "
                  "(run_checks.WINDOWS_AT_ONCE); what follows here says nothing of the program")

    def sash(self, width: int) -> None:
        """Move the column's handle to ``width``: placed again until it stays, for on a loaded machine a layout still to come puts it back."""
        for _ in range(20):
            self.app.paned.sash_place(0, width, 0)
            self.pump(20)
            if self.app._current_column_width() == width:
                return
        print(f"    the handle stays at {self.app._current_column_width()} px, not {width}: the window {self.root.state()}, {self.root.geometry()}, "
              f"its panes {self.app.paned.winfo_width()} px, its place {self.root.winfo_rootx()}, {self.root.winfo_rooty()}")

    def tick(self, name: str, on: bool) -> None:
        """Tick or untick a box of the column (a curve, a measure, a nation, an All box) as a click does."""
        self.app.flag_vars[name].set(on)
        self.app._flag_changed(name)

    def typed(self, key: str, text: str) -> None:
        """Type into a field as a person does: its variable written, its trace firing (one write for the whole text)."""
        self.app.payload_vars[key].set(text)
        self.root.update()

    def text(self, key: str) -> str:
        return self.app.payload_vars[key].get()

    def command_tokens(self) -> list[str]:
        """The command line the window writes, without ``python ratesplot.py``."""
        return self.app.command.get().split()[2:]

    def written_draws_the_same(self, keys: tuple[str, ...] | None = None) -> bool:
        """True if the window's written command line draws, byte for byte, the charts it shows (``keys``: all shown)."""
        tokens = self.command_tokens()
        keys = tuple(self.app.pngs) if keys is None else keys
        return bool(keys) and all(self.app.pngs[key] == cli_png(tokens, key) for key in keys)

    def close(self) -> None:
        self.app._close()
        # A tip still open as its window closes (a real pointer over the window, not the harness: 9.12's two runs both
        # broke in batch31) stays ``_Tooltip.shown``; this process's next window would close it in a Tk that is gone
        # ("application has been destroyed"). The program has one Tk to a process, so only the harness meets it.
        gui._Tooltip.shown = None


# The four curves, drawn by default until the factory settings (batch 54.19), for a group on what acts on the amounts.
FOUR = "--gdp --debt --interest --yield"


def placed(dimensions: str, shift: int = 0) -> str:
    """A window's geometry: ``dimensions`` ("WxH") at the windows' place (``PLACE``), ``shift`` pixels right and down."""
    return f"{dimensions}+{PLACE[0] + shift}+{PLACE[1] + shift}"


def new_root(size: str | None = None) -> tk.Tk:
    """A Tk root at the windows' place, of ``size`` ("WxH+X+Y") or its own: a bare ``tk.Tk()`` opens where Windows puts it."""
    root = tk.Tk()
    root.geometry(size or f"+{PLACE[0]}+{PLACE[1]}")
    return root


def cli_png(tokens: list[str], key: str) -> bytes:
    """The chart the command line draws for ``tokens``, through the same ``build_chart``, in this process."""
    config = cli.parse_args(["--no-gui", *tokens])
    with this_thread_output_to(None):
        drawn = resolve_start(config)
        chart = next(chart for chart in CHARTS if chart.key == key)  # the comparison's too
        return frontend.png_bytes(build_chart(chart, drawn))


@contextlib.contextmanager
def window(tokens: str, size: str | None = None, blocks_open: bool = True):
    """A ``Window``, closed afterwards whatever happens."""
    opened = Window(tokens, size, blocks_open=blocks_open)
    try:
        opened.shown()
        yield opened
    finally:
        opened.close()


def enabled(widget) -> bool:
    return not widget.instate(["disabled"])


def all_widgets(widget):
    yield widget
    for child in widget.winfo_children():
        yield from all_widgets(child)


# ---------------------------------------------------------------------------
# Part 1: the window's charts against the command line's
# ---------------------------------------------------------------------------


def sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def check_charts(cases: tuple[str, ...], outdir: Path, verbose: bool = False) -> bool:
    """Draw each case in the window and on the command line; True if every chart is identical and the written line draws the same."""
    all_same = True
    for name in cases:
        tokens = [END, *CASES[name]]
        began = time.monotonic()
        try:
            opened = Window(" ".join(tokens))
        except Exception as exc:  # a case the window cannot open is a failure of this check, not of the run
            print(f"{name:12} FAIL: the window did not draw it: {type(exc).__name__}: {exc}")
            all_same = False
            continue
        try:
            app = opened.app
            seconds = time.monotonic() - began
            if app.shown_config is None:
                print(f"{name:12} FAIL: not drawn: {app.status.get()}")
                all_same = False
                continue
            output = io.StringIO()
            with contextlib.nullcontext() if verbose else contextlib.redirect_stdout(output):
                written = verify_charts.run(outdir / name, tokens)
            keys = [key for key in (*NATION_KEYS, COMPARE_KEY) if key in app.pngs]  # the comparison chart last (batch 26)
            verdicts = []
            if len(keys) != len(written):
                verdicts.append(f"FAIL: the window drew {len(keys)} chart(s), the command line {len(written)}")
                all_same = False
            for key, path in zip(keys, written):
                same = sha256(app.pngs[key]) == sha256(path.read_bytes())
                verdicts.append(f"{key}:{'IDENTICAL' if same else 'DIFFER'}")
                all_same &= same
            # The line the window writes, read back as tools/check_round_trip.py reads it, draws the same charts.
            payloads, flags, unmatched, misspelled = cli.sort_tokens(opened.command_tokens())
            back = options.config_from_choices(payloads, flags)
            round_trip = not unmatched and not misspelled and all(
                options.drawn_config(back, key) == options.drawn_config(app.shown_config, key) for key in keys if key in NATION_KEYS
            )
            verdicts.append("written line: same" if round_trip else f"FAIL: the written line draws otherwise: {' '.join(opened.command_tokens())}")
            all_same &= round_trip
            print(f"{name:12} {' '.join(CASES[name]):28} {' '.join(verdicts)}  (window {seconds:.1f} s)")
            for line in output.getvalue().splitlines():
                if line.strip().startswith("Warning:") and "requested start" not in line:
                    print(f"    {line.strip()}")
        finally:
            opened.close()
    return all_same


# ---------------------------------------------------------------------------
# Part 2: the window's behaviour
# ---------------------------------------------------------------------------


def view_fields(w: Window, key: str = "cdn") -> tuple[str, ...]:
    return tuple(w.text(name) for name in ("start", "end", f"{key}:min", f"{key}:max", f"{key}:top", f"{key}:bottom"))


def zoom_middle(w: Window, key: str = "cdn", vertical: bool = True) -> None:
    """A drag across the middle of a chart's plot area: the dates' middle 40 %, and the values' too if ``vertical``."""
    left, top, right, bottom = w.app.geometry[key].box
    y0, y1 = (top + (bottom - top) * 0.3, top + (bottom - top) * 0.7) if vertical else (top, bottom)
    w.app._zoom_to_box(key, left + (right - left) * 0.3, y0, left + (right - left) * 0.7, y1)
    w.settle()


def check_view(check: Check) -> None:
    """Batch 5 (2026-10-13): a zoom fills the fields; Unzoom and Back; the first view kept however long the history."""
    with window(f"-c {FOUR} -s:2001 {END}") as w:
        app = w.app
        check("at first: Back and Unzoom greyed", not enabled(app.back_button) and not enabled(app.unzoom_button))
        first = view_fields(w)
        zoom_middle(w)
        zoomed, zoomed_png = view_fields(w), app.pngs["cdn"]
        check("a zoom writes every field", all(a != b for a, b in zip(first, zoomed)), zoomed)
        check("zoomed: Back and Unzoom active", enabled(app.back_button) and enabled(app.unzoom_button))
        check("zoomed: the written line draws the chart shown", w.written_draws_the_same(("cdn",)), w.command_tokens())
        app._unzoom()
        w.settle()
        check("Unzoom: the fields as at first", view_fields(w) == first, view_fields(w))
        check("Unzoom: Unzoom greyed, Back active", enabled(app.back_button) and not enabled(app.unzoom_button))
        app._back()
        w.settle()
        check("Back after Unzoom: the zoom again", view_fields(w) == zoomed, view_fields(w))
        check("Back after Unzoom: the zoomed chart, byte for byte", app.pngs["cdn"] == zoomed_png)
        check("Back after Unzoom: Unzoom active again", enabled(app.unzoom_button))
        app._back()
        w.settle()
        check("Back again: the first view, nothing left to go back to",
              view_fields(w) == first and not enabled(app.back_button) and not enabled(app.unzoom_button))
        # The first view is kept however many steps are taken.
        for step in range(gui._HISTORY_LIMIT + 5):
            app._apply_view({"start": f"{1960 + step % 40}-01-01"}, "Zoomed")
            app._loading = False
        w.settle()
        check("the history capped, its first view kept",
              len(app.history) == gui._HISTORY_LIMIT and app.history[0][0][0]["start"] == first[0],
              (len(app.history), app.history[0][0][0]["start"]))
        app._unzoom()
        w.settle()
        check("Unzoom after many steps: the first view", w.text("start") == first[0], w.text("start"))


def check_reset(check: Check) -> None:
    """Batches 5 and 17.5: Reset sets the defaults but leaves the nation boxes, the preview's settings too; Back undoes it."""
    with window(f"--na:ca,us --yield --debt -s:2015 {END} -dim:1600x900") as w:
        app = w.app
        editor = app.size_editors["dimensions"]
        w.tick("germany", True)
        w.settle()
        w.tick("us", False)
        w.settle()
        w.typed("cdn:max", "9")
        w.tick("spreads", True)
        w.settle()
        nations = {name: app.flag_vars[name].get() for name in frontend.nation_boxes()}
        before = app._snapshot()
        app.zoom.set("actual")
        app._refresh_all_views()
        editor.keep_ratio.set(False)
        app._reset()
        w.settle()
        check("Reset: the nation boxes as they were", {name: app.flag_vars[name].get() for name in nations} == nations
              == {name: name in ("cdn", "germany") for name in frontend.nation_boxes()} and len(nations) == len(NATIONS), nations)
        series = [option.name for option in options.series_switches() if app.flag_vars[option.name].get()]
        check("Reset: the rest at the factory settings (54.19): four series, the line labels, Canada's Max and the Start blank, the default size",
              sorted(series) == ["inflation", "mortgages", "policy", "yield"] and app.flag_vars["label"].get() and w.text("cdn:max") == ""
              and w.text("start") == "" and w.text("dimensions") == "2048x1536",
              (series, w.text("cdn:max"), w.text("start"), w.text("dimensions")))
        # reset_choices names every nation's every field; the window has only the controls each nation has (no prime margin for the UK).
        (payloads, flags), (reset_payloads, reset_flags) = app._snapshot(), frontend.reset_choices(nations)
        check("Reset: every control as frontend.reset_choices gives",
              flags == reset_flags and all(reset_payloads.get(key) == value for key, value in payloads.items()),
              {key: (value, reset_payloads.get(key)) for key, value in payloads.items() if reset_payloads.get(key) != value})
        check("Reset: Fit to window, the shape locked", app.zoom.get() == "fit" and editor.keep_ratio.get(),
              (app.zoom.get(), editor.keep_ratio.get()))
        # An unticked nation's last chart is kept off screen, its tab hidden: the tabs say what is shown.
        tabs = {key: app.notebook.tab(app.tabs[key], "state") for key in NATION_KEYS}
        check("Reset: Canada's and Germany's tabs shown, the others hidden",
              tabs == {key: "normal" if key in ("cdn", "de") else "hidden" for key in NATION_KEYS}, tabs)
        app._back()
        w.settle()
        check("Back after Reset: the choices as before", app._snapshot() == before)
        check("Back after Reset: Actual size and the lock unticked again", app.zoom.get() == "actual" and not editor.keep_ratio.get(),
              (app.zoom.get(), editor.keep_ratio.get()))
        # A zoom's step keeps no preview settings: Unzoom and Back leave the preview alone.
        zoom_middle(w, vertical=False)
        app.zoom.set("fit")
        app._refresh_all_views()
        app._unzoom()
        w.settle()
        app._back()
        w.settle()
        check("Unzoom and Back leave the preview's mode as set", app.zoom.get() == "fit", app.zoom.get())


def drawings(w: Window) -> int:
    return w.app.log.get("1.0", "end").count("--- drawing")


def check_refresh(check: Check) -> None:
    """Batch 5: one Refresh (F5) button, which draws the same choices again; one asked for during a drawing is kept."""
    with window(f"-c -s:2001 {END}") as w:
        app = w.app
        texts = [str(widget.cget("text")) for widget in all_widgets(w.root) if widget.winfo_class() == "TButton"]
        check("one Refresh (F5) button, no Redraw or Reload data", "Refresh (F5)" in texts
              and not any(text.startswith(("Redraw", "Reload")) for text in texts), texts)
        before = drawings(w)
        app._refresh()
        w.settle()
        check("Refresh draws the same choices again", drawings(w) == before + 1, drawings(w) - before)
        check("the log says so", "--- refresh:" in app.log.get("1.0", "end"))
        before = drawings(w)
        app._refresh()
        check("drawing", app.rendering)
        app._refresh()  # during that drawing: kept, and drawn after it
        w.settle()
        check("a Refresh during a drawing draws once more after it", drawings(w) == before + 2, drawings(w) - before)


def greyed(w: Window) -> set[str]:
    """Which of the controls a right-axis curve governs are greyed (batch 5's set)."""
    app = w.app
    names = {name for name in ("relative", "per-capita", "regression", "gdp") if not enabled(app.flag_boxes[name])}
    names |= {key for key in ("regression-tolerance", "us:top", "us:bottom") if not enabled(app.value_entries[key])}
    if all(not enabled(widget) for widget in app.level_editors["us:debt-parts"].widgets):
        names.add("levels")
    return names


def check_greyed(check: Check) -> None:
    """Batch 5 (Terry, 2026-10-08): what has no curve to act on is greyed, its tick or text kept, and left off the command line."""
    with window(f"-u --yield --debt --reg:2 --d:fp --us:top:40t -s:2001 {END}") as w:
        app = w.app
        first_png = app.pngs["us"]
        check("debt drawn: nothing greyed", greyed(w) == set(), greyed(w))
        w.typed("regression-tolerance", "x")
        w.settle()
        check("a bad tolerance: not drawn", app.status.get().startswith("Not drawn"), app.status.get())
        w.tick("debt", False)
        w.settle()
        every = {"relative", "per-capita", "regression", "regression-tolerance", "us:top", "us:bottom", "levels"}
        check("no right-axis curve: all greyed but GDP", greyed(w) == every, greyed(w))
        check("drawn despite the bad text in a greyed field", app.status.get().startswith("Drawn"), app.status.get())
        levels = app.level_editors["us:debt-parts"].boxes
        check("ticks and texts kept", app.flag_vars["regression"].get() and levels["f"].get() and levels["p"].get()
              and w.text("us:top") == "40t" and w.text("regression-tolerance") == "x")
        command = " ".join(w.command_tokens())
        check("the command line: --regression kept, no tolerance, levels or Top", "--regression" in command and "--reg:" not in command
              and "debt:" not in command and "top" not in command, command)
        check("drawn as the command line's yields alone", app.pngs["us"] == cli_png(["-u", "--yield", "-s:2001", END], "us"))
        w.tick("gdp", True)
        w.settle()
        check("GDP: -p, --reg, its tolerance, Top and Bottom active; -r and the levels greyed", greyed(w) == {"relative", "levels"}, greyed(w))
        w.typed("regression-tolerance", "2")
        w.tick("gdp", False)
        w.tick("debt", True)
        w.settle()
        check("debt again: the chart as at first, byte for byte", app.pngs["us"] == first_png)

    with window(f"-u -r --debt --gdp -s:2001 {END}") as w:
        app = w.app
        gdp = app.flag_boxes["gdp"]
        check("-r with debt: GDP greyed (the divisor)", not enabled(gdp))
        w.typed("us:top", "150%")
        w.settle()
        check("Top 150% drawn", app.shown_config is not None and app.shown_config.for_nation("us").macro_top == 150.0, app.status.get())
        w.tick("debt", False)
        w.tick("interest", False)
        w.settle()
        check("debt and interest off: GDP active again, -r still ticked", enabled(gdp) and app.flag_vars["relative"].get())
        check("Top in % cleared (GDP is in dollars now)", w.text("us:top") == "", w.text("us:top"))
        check("drawn: GDP in dollars, as -u --gdp", app.pngs["us"] == cli_png(["-u", "--gdp", "-s:2001", END], "us"))
        check("the command line keeps -r, and draws the same", "--relative" in w.command_tokens() and w.written_draws_the_same(("us",)),
              w.command_tokens())
        w.tick("debt", True)
        w.settle()
        check("debt again: GDP greyed, -r in effect", not enabled(gdp) and app.shown_config.relative)


class _Event:
    """What ``_image_point`` reads of a pointer event."""

    def __init__(self, x: float, y: float) -> None:
        self.x, self.y = x, y


def check_fit(check: Check) -> None:
    """Batch 5: the preview fitted to its tab, enlarged or shrunk, centred, its shape kept; the pointer mapped back to the chart."""
    with window(f"-c -s:2001 {END} -dim:1100x825") as w:
        app, key = w.app, "cdn"
        canvas = app.canvases[key]
        w.root.geometry(placed("3400x2000", -20))
        w.pump(5)
        app._refresh_view(key)
        scale, left, top = app.placement[key]
        image = app.images[key]
        width, height = canvas.winfo_width(), canvas.winfo_height()
        check("a 1100x825 chart in a larger tab: enlarged", scale > 1.0, (scale, width, height))
        shown_w, shown_h = round(image.width * scale), round(image.height * scale)
        check("it fills the tab one way and fits the other, centred",
              (abs(shown_w - width) <= 1 or abs(shown_h - height) <= 1) and shown_w <= width + 1 and shown_h <= height + 1
              and abs(left - (width - shown_w) // 2) <= 1 and abs(top - (height - shown_h) // 2) <= 1,
              (shown_w, shown_h, width, height, left, top))
        check("its shape kept", abs(shown_w / shown_h - image.width / image.height) < 0.01)
        # Tk rounds an event's place to a whole screen pixel, so the point is found within 1/scale.
        point = app._image_point(key, _Event(left + 400 * scale, top + 300 * scale))
        check("the pointer maps back to the chart's own pixels", point is not None
              and abs(point[0] - 400) < 1 / scale and abs(point[1] - 300) < 1 / scale, point)
        app.zoom.set("actual")
        app._refresh_all_views()
        check("Actual size: pixel for pixel", app.placement[key][0] == 1.0)
        app.zoom.set("fit")
        app._refresh_all_views()
        w.root.geometry(placed("1100x700", -20))
        w.pump(5)
        app._refresh_view(key)
        check("a small window: shrunk", app.placement[key][0] < 1.0, app.placement[key][0])


def styles(w: Window, key: str) -> tuple[str, str]:
    return str(w.app.value_labels[key].cget("style")), str(w.app.value_entries[key].cget("style"))


PLAIN = ("TLabel", "TEntry")
RED = ("Error.TLabel", "Error.TEntry")


def check_wrong_fields(check: Check) -> None:
    """Batch 6: a field that stops the drawing is red, label and text, the one changed last; a greyed field never."""
    with window(f"{FOUR} -c {END} --cdn:max:3") as w:
        app = w.app
        check("drawn at first", app.shown_config is not None, app.status.get())
        w.typed("cdn:min", "5")
        w.settle()
        check("Min typed above Max: Min's label and text red", styles(w, "cdn:min") == RED, styles(w, "cdn:min"))
        check("Max not red", styles(w, "cdn:max") == PLAIN, styles(w, "cdn:max"))
        check("the status line names Canada's Min and the rule", app.status.get().startswith("Not drawn: Canada, Min")
              and "must be less than max" in app.status.get(), app.status.get())
        w.typed("cdn:max", "5")
        w.settle()
        check("Max then typed equal: Max red (changed last), Min not", styles(w, "cdn:max") == RED and styles(w, "cdn:min") == PLAIN,
              (styles(w, "cdn:min"), styles(w, "cdn:max")))
        w.typed("cdn:max", "6")
        w.settle()
        check("put right: drawn, nothing red", not app.status.get().startswith("Not drawn")
              and styles(w, "cdn:min") == PLAIN and styles(w, "cdn:max") == PLAIN, app.status.get())
        # A zoom writes both limits, in order: it never trips the rule.
        zoom_middle(w)
        check("a zoom: drawn, nothing red", not app.status.get().startswith("Not drawn")
              and all(styles(w, k) == PLAIN for k in ("cdn:min", "cdn:max", "cdn:top", "cdn:bottom")), app.status.get())
        app._back()
        w.settle()
        w.typed("cdn:top", "0")
        w.settle()
        check("a Top of zero: red by itself", styles(w, "cdn:top") == RED, app.status.get())
        w.typed("cdn:top", "")
        w.settle()
        # The size: the lock off, then the width alone too small.
        editor = app.size_editors["dimensions"]
        editor.keep_ratio.set(False)
        editor.lock_changed()
        editor.width.set("600")
        w.settle()
        width_entry, height_entry = app.size_entries["dimensions"]
        check("the width alone too small: its box and the label red, the height's box not",
              str(width_entry.cget("style")) == "Error.TEntry" and str(height_entry.cget("style")) == "TEntry"
              and str(app.value_labels["dimensions"].cget("style")) == "Error.TLabel", app.status.get())
        editor.width.set("1500")
        w.settle()
        check("the width put right: no box red", str(width_entry.cget("style")) == "TEntry" and str(height_entry.cget("style")) == "TEntry",
              app.status.get())
        # A greyed field is never red: every right-axis curve unticked, Top keeps a bad text.
        w.typed("cdn:top", "-1")
        for name in ("debt", "gdp", "interest"):
            w.tick(name, False)
        w.settle()
        check("Top greyed with a bad text: not red, drawn", styles(w, "cdn:top") == PLAIN and not app.status.get().startswith("Not drawn"),
              app.status.get())


def hint(w: Window, key: str) -> tuple[bool, str]:
    """Whether a field's grey value is shown, and its text."""
    label = w.app.hints[key].label
    w.root.update()
    return bool(label.winfo_ismapped()), str(label.cget("text"))


def check_grey_values(check: Check) -> None:
    """Batches 7 and 8: a blank field shows the value drawn in grey, hidden by typing, back when cleared, hidden while greyed."""
    with window(f"-u {FOUR} --reg {END}", size=placed("1600x1000")) as w:
        w.pump()
        check("Start: the factory Start in grey (54.19)", hint(w, "start") == (True, "2026-01-01"), hint(w, "start"))
        check("End typed: no grey value", not hint(w, "end")[0], hint(w, "end"))
        check("the tolerance: auto in grey (54.43; 0.3 from batch 8)", hint(w, "regression-tolerance") == (True, "auto"), hint(w, "regression-tolerance"))
        shown, text = hint(w, "us:max")
        check("the U.S.' Max: the value drawn", shown and float(text) > 0, (shown, text))
        check("Canada not drawn: no grey value", not hint(w, "cdn:max")[0], hint(w, "cdn:max"))
        w.typed("start", "2001")
        check("typing hides it", not hint(w, "start")[0], hint(w, "start"))
        w.settle()
        w.typed("start", "")
        check("clearing brings it back", hint(w, "start")[0], hint(w, "start"))
        w.settle()
        w.tick("regression", False)
        check("greyed (--reg off): hidden", not hint(w, "regression-tolerance")[0], hint(w, "regression-tolerance"))
        w.tick("regression", True)
        check("active again: shown", hint(w, "regression-tolerance")[0], hint(w, "regression-tolerance"))
        w.settle()
        command = " ".join(w.command_tokens())
        check("grey values never on the command line", "--start" not in command and "--reg:" not in command, command)


def check_typing(check: Check) -> None:
    """Batch 15.5: a number typed without its 0 gets it on Return or on leaving the field."""
    cases = {".3": "0.3", "-.25": "-0.25", "+.5": "+0.5", ".5t": "0.5t", "-.5%": "-0.5%", " .3": " 0.3",
             "0.3": "0.3", "3": "3", "1.5": "1.5", "": "", ".": ".", "-.": "-.", "2000-01": "2000-01", "x.5": "x.5", "800x600": "800x600"}
    wrong = {typed: frontend.with_leading_zero(typed) for typed, wanted in cases.items() if frontend.with_leading_zero(typed) != wanted}
    check(f"the rule on {len(cases)} texts", not wrong, wrong)
    with window(f"{FOUR} --reg {END}") as w:
        for key, typed, how, wanted in (
            ("regression-tolerance", ".3", "<Return>", "0.3"),
            ("cdn:min", "-.5", "<FocusOut>", "-0.5"),
            ("us:top", ".5t", "<FocusOut>", "0.5t"),
        ):
            entry = w.app.value_entries[key]
            entry.focus_force()
            w.root.update()
            w.typed(key, typed)
            entry.event_generate(how)
            w.root.update()
            check(f"{key}: {typed!r} then {how} gives {wanted!r}", w.text(key) == wanted, w.text(key))
            w.settle()
        command = w.command_tokens()
        check("the command line writes them with their 0", {"--reg:0.3", "--cdn:min:-0.5", "--us:top:0.5t"} <= set(command), command)


def check_save_log(check: Check) -> None:
    """Batch 15: Save log file writes the log as shown, in UTF-8 with Windows line ends (the dialog answered by the check)."""
    with window(f"-c -s:2015 {END}") as w:
        app = w.app
        app._append_log("Ünïcode → check, and a second line\n")
        target = Path(SCRATCH_APPDATA) / "saved_log.txt"
        asked: dict = {}

        def answer(**kwargs) -> str:
            asked.update(kwargs)
            return str(target)

        dialog = gui.filedialog.asksaveasfilename
        gui.filedialog.asksaveasfilename = answer
        try:
            app._save_log()
        finally:
            gui.filedialog.asksaveasfilename = dialog
        check("the dialog was asked, for a .txt file", bool(asked) and str(asked.get("defaultextension", "")) == ".txt",
              {k: v for k, v in asked.items() if k != "parent"})
        data = target.read_bytes() if target.exists() else b""
        shown = app.log.get("1.0", "end-1c")
        check("the file is the log as shown", data.decode("utf-8").replace("\r\n", "\n") == shown, len(data))
        check("Windows line ends throughout", data.count(b"\n") == data.count(b"\r\n") > 0, (data.count(b"\n"), data.count(b"\r\n")))
        check("the status line says where", str(target.name) in app.status.get(), app.status.get())


def check_save_folders(check: Check) -> None:
    """Batch 11.5: the save dialogs open in the folder last saved to, else in Documents; never in the program's own folder."""
    documents = str(frontend.documents_folder())
    elsewhere = temp_folders.make("verify_gui_saves")
    with window(f"-c -s:2015 {END}") as w:
        app = w.app
        asked: list[dict] = []

        def answer_with(path: str):
            def answer(**kwargs) -> str:
                asked.append(kwargs)
                return path
            return answer

        def save(how: Callable[[], None], path: str) -> str:
            """The folder the dialog opened in, answered with ``path``."""
            dialog = gui.filedialog.asksaveasfilename
            gui.filedialog.asksaveasfilename = answer_with(path)
            try:
                how()
            finally:
                gui.filedialog.asksaveasfilename = dialog
            return str(asked[-1].get("initialdir", ""))

        check("the program is run from its own folder here", Path.cwd().resolve() == ROOT, str(Path.cwd()))
        first = save(app._save_log, str(elsewhere / "log.txt"))
        check("nothing remembered: Save log file opens in Documents", first == documents, first)
        again = save(app._export_chart, str(elsewhere / "chart.png"))
        check("then Export chart opens where the log was saved", again == str(elsewhere), again)
        check("and the chart is written there", (elsewhere / "chart.png").exists(), sorted(p.name for p in elsewhere.iterdir()))
        app._save_folder = str(ROOT)
        check("a folder saved to in the program's own: Documents next", save(app._save_log, str(elsewhere / "log2.txt")) == documents)
        app._save_folder = str(ROOT / "out")
        check("one inside it (out\\): Documents next", save(app._save_log, str(elsewhere / "log3.txt")) == documents)
        check("no dialog ever opened in the program's folder or the working folder",
              all(Path(str(kw.get("initialdir", ""))).resolve() not in (ROOT, Path.cwd().resolve()) for kw in asked),
              [kw.get("initialdir") for kw in asked])
        app._remember()
        state, _note, _path = frontend.load_state()
        check("the folder last saved to remembered with the settings", state.get("save_folder") == str(elsewhere), state.get("save_folder"))
    root = new_root(SIZE)
    try:
        app = gui.RatesPlotApp(root, frontend.starting_choices(cli.parse_args(["--no-gui", "-c", END]), {}, {}, {})[0], [],
                               {"save_folder": str(elsewhere)}, normal_geometry=SIZE)
        check("a window started with it remembered opens there", frontend.save_dialog_folder(app._save_folder) == str(elsewhere))
        app._close()
    except Exception:
        root.destroy()
        raise


def check_version(check: Check) -> None:
    """Batch 11.7: the version, small and grey, first in the control column (its top left)."""
    with window(f"-c -s:2015 {END}") as w:
        label = w.app.version_label
        text = str(label.cget("text"))
        check("the version and the commit, as the page shows them", text == version_text()
              and text.startswith(f"v{ratesplot.__version__}"), text)
        # In a row of its own since batch 35.3, the wait line right of it or under it while a chart is drawn.
        head = label.master
        first = head.master.pack_slaves()[0] if head.master.pack_slaves() else None
        check("first in the column, at its left", first is head and head.grid_slaves(row=0, column=0) == [label] and str(label.grid_info().get("sticky")) == "w", str(first))
        check("small and grey", str(label.cget("foreground")) == gui._VERSION_FOREGROUND, str(label.cget("foreground")))


def check_export(check: Check) -> None:
    """Batch 11.1: Export chart writes the chart as each type chosen, the data as shown, refusing a redrawn image mid-drawing."""
    from openpyxl import load_workbook

    folder = Path(SCRATCH_APPDATA) / "export"
    folder.mkdir(exist_ok=True)
    with window(f"--na:ca,us -s:2015 {END}") as w:
        app = w.app
        button = app.export_button
        check("the pinned bar's button: Export chart… (Ctrl+S)", str(button.cget("text")) == "Export chart… (Ctrl+S)"
              and button in app._bar_buttons, button.cget("text"))
        asked: dict = {}
        answers: list[tuple[str, str]] = []  # (the type to choose, the name to give), one per dialog

        def answer(**kwargs) -> str:
            asked.clear()
            asked.update(kwargs)
            caption, name = answers.pop(0)
            if caption:
                kwargs["typevariable"].set(caption)
            return str(folder / name) if name else ""

        def export(caption: str, name: str, how: str = "button") -> Path:
            answers.append((caption, name))
            dialog = gui.filedialog.asksaveasfilename
            gui.filedialog.asksaveasfilename = answer
            try:
                if how == "Ctrl+S":
                    # A key reaches the window only while it has the focus (as in check_typing).
                    w.root.focus_force()
                    w.root.update()
                    w.root.event_generate("<Control-s>")
                    w.pump()
                else:
                    button.invoke()
            finally:
                gui.filedialog.asksaveasfilename = dialog
                if answers:  # the dialog was not opened: its answer is dropped, so the next export's is its own
                    answers.clear()
                    asked.clear()
            return folder / name

        app.notebook.select(app.tabs["us"])
        w.pump()
        figure, drawn = app.figures["us"]
        written = export("PNG image", "chart_png", how="Ctrl+S")
        check("Ctrl+S opens the dialog: titled Export chart, the eight types, the name without an extension, PNG's",
              asked.get("title") == "Export chart" and len(asked.get("filetypes", ())) == 8
              and asked.get("initialfile") == frontend.saved_png_name("us", drawn).removesuffix(".png")
              and asked.get("defaultextension") == ".png",
              {k: v for k, v in asked.items() if k not in ("parent", "typevariable")})
        check("PNG: the extension added, the dots drawn", same_dots(written.with_suffix(".png").read_bytes(), app.pngs["us"])
              if written.with_suffix(".png").exists() else False, sorted(p.name for p in folder.iterdir()))
        check("the status line says where", "chart_png.png" in app.status.get(), app.status.get())
        starts = {"JPG image": b"\xff\xd8\xff", "PDF document": b"%PDF", "SVG drawing": b"<?xml"}
        for caption, extension, _every in gui.EXPORT_CHOICES[1:4]:
            written = export(caption, f"chart_{extension[1:]}")
            data = written.with_suffix(extension).read_bytes() if written.with_suffix(extension).exists() else b""
            check(f"{caption}: written as {extension}", data.startswith(starts[caption]), data[:8])
        written = export("CSV, comma-separated", "chart_csv")
        check("the dialog opens on the type last chosen, with its extension", app.export_type.get() == "CSV, comma-separated"
              and asked.get("defaultextension") == ".svg", asked.get("defaultextension"))
        rows = list(csv.reader(io.StringIO(written.with_suffix(".csv").read_text(encoding="utf-8-sig"))))
        data = gui.export.chart_data(figure, drawn.for_nation("us"), "us")
        check("CSV: the chart's data, its title first, a row a date", rows[0] == [figure._suptitle.get_text()]
              and rows[2][0] == "Date" and len(rows) == 4 + len(data.dates) and len(data.dates) > 1000,
              (rows[:3], len(rows), len(data.dates)))
        check("CSV: the file is export's bytes", written.with_suffix(".csv").read_bytes() == gui.export.delimited_bytes(data, ","))
        written = export("TSV, tab-separated", "chart_tsv")
        check("TSV: tab-separated", written.with_suffix(".tsv").read_bytes() == gui.export.delimited_bytes(data, "\t"))
        written = export("XLSX workbook, this chart", "chart_one")
        book = load_workbook(written.with_suffix(".xlsx"))
        check("XLSX: one sheet, the tab's name", book.sheetnames == ["United States"], book.sheetnames)
        written = export("XLSX-global workbook, every chart", "chart_all")
        book = load_workbook(written.with_suffix(".xlsx"))
        check("XLSX-global: a sheet for each chart, named as its tab", book.sheetnames == ["Canada", "United States"], book.sheetnames)
        check("XLSX-global: each sheet its chart's title", [book[name]["A1"].value for name in book.sheetnames]
              == [app.figures[key][0]._suptitle.get_text() for key in ("cdn", "us")])
        export("PNG image", "named.csv")
        check("a name's own extension wins over the type chosen", (folder / "named.csv").exists()
              and not (folder / "named.csv.png").exists(), sorted(p.name for p in folder.iterdir()))
        export("XLSX-global workbook, every chart", "named_global.csv")
        check("XLSX-global with a .csv name: this chart's CSV", (folder / "named_global.csv").read_bytes()
              == gui.export.delimited_bytes(data, ","))
        before = sorted(p.name for p in folder.iterdir())
        export("PNG image", "")
        check("the dialog cancelled: nothing written", sorted(p.name for p in folder.iterdir()) == before)
        app.rendering = True  # as while the worker draws
        try:
            export("PDF document", "drawing_pdf")
            check("while drawing: a PDF refused, the status line says why",
                  not (folder / "drawing_pdf.pdf").exists() and "being drawn" in app.status.get(), app.status.get())
            export("PNG image", "drawing_png")
            export("JPG image", "drawing_jpg")
            check("while drawing: a PNG and a JPG written (the dots drawn)", (folder / "drawing_png.png").exists() and (folder / "drawing_jpg.jpg").exists())
            with app_setting(app, "picture-scale=1.5"):
                export("PNG image", "drawing_large")
                check("while drawing: a PNG that has to be drawn again refused", not (folder / "drawing_large.png").exists() and "being drawn" in app.status.get(), app.status.get())
            export("CSV, comma-separated", "drawing_csv")
            check("while drawing: the data written", (folder / "drawing_csv.csv").exists())
        finally:
            app.rendering = False
        # The saved files' settings (batch 55), as they are at the save: the file is the one --save writes with them.
        drawn_before = drawings(w)
        with app_setting(app, "pdf-page=a4,watermark=Draft%2C%20copy%20%3D%2050%20%25,watermark-shows=both,file-author=A.%20B."):
            tokens = w.command_tokens()
            check("the saved files' settings on the line, and nothing drawn for them", any(token.startswith("--settings:pdf-page=a4,watermark=Draft%2C") for token in tokens)
                  and drawings(w) == drawn_before, tokens)
            for caption, extension, every in gui.EXPORT_CHOICES:
                written = export(caption, f"set_{'all' if every else 'one'}{extension}")
                target = folder / f"line{'_one' if extension == '.xlsx' and not every else ''}{extension}"
                with contextlib.redirect_stdout(io.StringIO()):
                    cli.main([*(token if every or not token.startswith("--na") else "--na:us" for token in tokens), f"--save:{target}"])
                saved = target if extension == ".xlsx" else folder / f"line_us{extension}"
                same = written.read_bytes() == saved.read_bytes()
                if extension == ".xlsx" and not every:  # its command line names both nations, --save's the one
                    same = [row for row in load_workbook(written)["United States"].values] == [row for row in load_workbook(saved)["United States"].values]
                check(f"{caption}: the file --save writes, byte for byte", same)
        # Unticking a nation hides its tab: XLSX-global then holds the charts shown.
        w.tick("cdn", False)
        w.settle()
        export("XLSX-global workbook, every chart", "shown_only")
        book = load_workbook(folder / "shown_only.xlsx")
        check("a nation unticked: XLSX-global without it", book.sheetnames == ["United States"], book.sheetnames)


def same_dots(one: bytes, other: bytes) -> bool:
    """Whether two pictures are the same, dot for dot, however they are packed."""
    first, second = (Image.open(io.BytesIO(each)).convert("RGBA") for each in (one, other))
    return first.size == second.size and first.tobytes() == second.tobytes()


@contextlib.contextmanager
def app_setting(app, text: str):
    """The settings of ``text`` in force in the window meanwhile, as its Settings put them."""
    before = app.payload_vars["settings"].get()
    app._put_settings(text)
    try:
        yield
    finally:
        app._put_settings(before)


def check_tabs(check: Check) -> None:
    """Batch 17.4: a nation ticked gets its tab once drawn; unticking the current one makes the first shown current."""
    with window(f"{END} -s:2015 --na:ca,us") as w:
        app = w.app
        check("the first tab current at first", app._current_tab_key() == "cdn", app._current_tab_key())
        w.tick("uk", True)
        check("the UK ticked: its tab not current before its chart is drawn", app._current_tab_key() == "cdn", app._current_tab_key())
        w.settle()
        check("the UK drawn: its tab current", app._current_tab_key() == "uk", app._current_tab_key())
        w.tick("germany", True)
        w.settle()
        check("Germany drawn: its tab current", app._current_tab_key() == "de", app._current_tab_key())
        w.tick("germany", False)
        w.settle()
        check("the current nation unticked: the first tab current, not the nearest", app._current_tab_key() == "cdn", app._current_tab_key())
        app.notebook.select(app.tabs["us"])
        w.root.update()
        w.tick("uk", False)
        w.settle()
        check("another nation unticked: the current tab kept", app._current_tab_key() == "us", app._current_tab_key())
        w.tick("germany", True)
        w.tick("germany", False)
        w.settle()
        check("ticked and unticked before drawn: the current tab kept", app._current_tab_key() == "us", app._current_tab_key())
    # Batch 54.16 (Terry, 2026-12-18): from the tab Compare a nation ticked gets its tab behind it; from another, as above.
    with window(f"{END} -s:2015 --na:ca,us --com") as w:
        app = w.app
        app.notebook.select(app.tabs["compare"])
        w.pump(5)
        w.tick("uk", True)
        w.settle()
        check("54.16: from the tab Compare, the UK ticked and drawn: its tab added, Compare still in front",
              app._current_tab_key() == "compare" and "uk" in app.pngs and str(app.tabs["uk"]) in app.notebook.tabs(),
              (app._current_tab_key(), sorted(app.pngs)))
        app.notebook.select(app.tabs["us"])
        w.root.update()
        w.tick("germany", True)
        w.settle()
        check("54.16: from the U.S.' tab, Germany ticked: its tab in front, as before", app._current_tab_key() == "de", app._current_tab_key())


def check_tab_rows(check: Check) -> None:
    """56.4 (Terry, 2026-12-28): the tabs in rows: a second row only where one is full; the commodities on a row of their own where the nations' last one, with them on it, is over half full; each name whole; a tab's place kept; the mouse and the wheel (the keys: ``tab_keys``)."""
    rule = tab_rows.tab_rows
    nations = {key: 100 for key in ("cdn", "us", "uk", "de", "fr")}
    check("no commodity: one row while there is room, Compare after the last nation", rule(nations | {"compare": 100}, 600) == [[*nations, "compare"]])
    check("... and the next row once it is full", rule(nations | {"compare": 100}, 599) == [[*nations], ["compare"]]
          and rule(nations, 250) == [["cdn", "us"], ["uk", "de"], ["fr"]])
    metals = {"xau": 50, "xag": 50}
    check("the commodities' and Compare on the nations' row at half the room", rule({"cdn": 100, "us": 100} | metals | {"compare": 100}, 800)
          == [["cdn", "us", "xau", "xag", "compare"]])
    check("... under it at more than half", rule({"cdn": 100, "us": 100} | metals | {"compare": 100}, 799) == [["cdn", "us"], ["xau", "xag", "compare"]])
    check("the same of a later row, the one the nations end on", rule(nations | metals, 400) == [["cdn", "us", "uk", "de"], ["fr", "xau", "xag"]]
          and rule(nations | metals, 399) == [["cdn", "us", "uk"], ["de", "fr"], ["xau", "xag"]])
    check("the commodities' rows filled each before the next", rule({"cdn": 100} | metals | {"wti": 50, "compare": 100}, 160)
          == [["cdn"], ["xau", "xag", "wti"], ["compare"]])
    check("no nation: they fill the first row", rule(metals | {"compare": 100}, 200) == [["xau", "xag", "compare"]])
    with window(f"--na:ca,us,uk,xau -s:2015 {END}") as w:
        app = w.app
        rows, labels = app.tab_rows, app.tab_rows.labels

        def whole() -> bool:
            """Each tab as wide as its name asks at least, inside the rows, none over the next, the page right under the last row."""
            places = [[(labels[key].winfo_x(), labels[key].winfo_width(), labels[key].winfo_y(), labels[key].winfo_reqwidth()) for key in row] for row in rows.rows]
            return (all(width >= asked and 0 <= x and x + width <= rows.winfo_width() for row in places for x, width, _y, asked in row)
                    and all(second[0] >= first[0] + first[1] - 2 for row in places for first, second in zip(row, row[1:]))
                    and all(max(y for *_, y, _asked in upper) < min(y for *_, y, _asked in lower) for upper, lower in zip(places, places[1:]))
                    and app.notebook.winfo_y() == rows.winfo_y() + rows.winfo_height()
                    and sorted(key for row in rows.rows for key in row) == sorted(key for key, label in labels.items() if label.winfo_ismapped()))

        def sized(width: int) -> bool:
            if app.root.state() == "iconic":  # minimised by a person at the screen
                app.root.deiconify()
            app.root.geometry(f"{width}x{app.root.winfo_height()}")
            w.until(lambda: app.root.winfo_width() == width)
            w.pump()
            return app.root.winfo_width() == width

        nations = ["cdn", "us", "uk"]
        reached = sized(1500)
        check("1,500 px wide, three nations and gold: one row", reached and rows.rows == [[*nations, "xau"]] and whole(), (rows.rows, rows.winfo_width()))
        w.tick("silver", True)
        w.settle()
        check("silver ticked: over half the room, so the two on a row under the nations'", rows.rows == [nations, ["xau", "xag"]] and whole(), (rows.rows, rows.winfo_width()))
        check("silver's tab in front, drawn so, no other", app._current_tab_key() == rows.front == "xag"
              and [key for key, label in labels.items() if label.instate(["selected"])] == ["xag"], (app._current_tab_key(), rows.front))
        check("a commodity's name in italics, a nation's upright", tkfont.Font(font=labels["xag"].cget("font")).actual("slant") == "italic"
              and str(labels["cdn"].cget("font")) == "" and [str(labels[key].cget("text")) for key in ("cdn", "xag")] == ["Canada", "Silver"])
        reached = sized(1728)
        check("1,728 px wide: one row again", reached and rows.rows == [[*nations, "xau", "xag"]] and whole(), (rows.rows, rows.winfo_width()))
        sized(1500)
        labels["us"].event_generate("<Button-1>", x=4, y=4)
        w.pump()
        check("a click on a tab of the first row: it comes to the front, and no tab changes place", app._current_tab_key() == rows.front == "us"
              and rows.rows == [nations, ["xau", "xag"]] and whole(), (app._current_tab_key(), rows.rows))
        labels["cdn"].event_generate("<MouseWheel>", delta=-120)
        w.pump()
        check("a notch of the wheel over them: the next", rows.front == app._current_tab_key() == "uk", rows.front)
        labels["cdn"].event_generate("<MouseWheel>", delta=-120)
        w.pump()
        check("... and on to the second row's first", rows.front == app._current_tab_key() == "xau", rows.front)
        app.notebook.select(app.tabs["us"])
        w.pump()
        labels["uk"].event_generate("<Enter>")
        under = labels["uk"].instate(["active"])
        labels["uk"].event_generate("<Leave>")
        check("the tab under the pointer marked, and no more once it has left", under and not labels["uk"].instate(["active"]))
        w.tick("us", False)
        w.settle()
        check("a nation unticked: its tab gone, the first in front", rows.rows == [["cdn", "uk", "xau", "xag"]] and rows.front == "cdn" and whole(), rows.rows)


def _said(widget: tk.Misc) -> list:
    """All a widget shows: its class, every option (a variable by its value), its state, its tip and its place; its class alone
    where it is put nowhere (the grey value of a field that is filled or greyed)."""
    if not widget.winfo_manager():
        return [widget.winfo_class()]
    call = lambda *words: widget.tk.splitlist(widget.tk.call(widget._w, *words))  # noqa: E731
    options = {}
    for spec in map(widget.tk.splitlist, call("configure")):
        if len(spec) == 5:  # not a synonym
            name, value = str(spec[0]), str(spec[4])
            if name.endswith("variable") and value:
                value = str(widget.tk.globalgetvar(value))
            elif name.endswith("command"):  # a name of tkinter's own making
                value = bool(value)
            options[name] = value
    manager = widget.winfo_manager()
    place = {"grid": widget.grid_info, "pack": widget.pack_info, "place": widget.place_info}.get(manager, dict)()
    return [widget.winfo_class(), options, sorted(map(str, widget.state())) if isinstance(widget, ttk.Widget) else None, manager,
            {name: str(value) for name, value in place.items()}, gui._Tooltip.tips.get(widget),
            widget.winfo_ismapped(), widget.winfo_x(), widget.winfo_y(), widget.winfo_width(), widget.winfo_height()]


def windows_handles(peak: bool = False) -> int:
    """The window handles this process holds of the 10,000 Windows gives one program, or the most it has held; 0 off Windows."""
    if sys.platform != "win32":
        return 0
    import ctypes

    ctypes.windll.kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    return ctypes.windll.user32.GetGuiResources(ctypes.c_void_p(ctypes.windll.kernel32.GetCurrentProcess()), 4 if peak else 1)


def check_tab_controls(check: Check) -> None:
    """12.2: a nation's controls made when its tab is first shown, and showing then all they would had they been there from the start."""
    line = f"--nations:us,ca,gb,de,jp --yield --spreads --debt --us:spreads:30y-5y,10y-1m --fr:spreads:30y-5y --gb:debt:n --jp:min:0.5 -s:2015 {END}"

    # What is done in the window, and the tab first opened after it.
    def nothing(w: Window) -> None:
        pass

    def all_max(w: Window) -> None:
        w.typed("cdn:max", "7")
        w.app.flag_vars["all-max"].set(True)
        w.app._all_ticked("cdn:max")

    def reset(w: Window) -> None:
        w.app._reset()

    def back(w: Window) -> None:
        w.app._back()

    def wrong(w: Window) -> None:
        w.typed("cdn:max", "7x")

    def master(w: Window) -> None:
        w.typed("cdn:max", "8")
        w.app.master_vars["cdn"].set(True)
        w.app._master_ticked(NATIONS[0])

    # And how: a click on it, the wheel over the tabs, from the first tab's, or its page brought forward by the program. ⚑ France's
    # is opened after Reset, when its text no longer names the spread that has no box of its own; the U.S.' after Back, when it does again.
    steps = ((nothing, "uk", "click"), (all_max, "de", "click"), (wrong, "jp", "program"), (master, "xau", "program"), (reset, "fr", "program"), (back, "us", "wheel"),
             (nothing, "eqca", "program"))

    def told(early: bool) -> tuple[list, list, list[str], int]:
        """The controls of each step's tab as they are once it is opened, the choices after each step, the texts' names, and the handles the window took; ``early``: every tab's controls made at once, as until 12.1."""
        before = windows_handles()
        tabs, choices = [], []
        with window(line) as w:
            app = w.app.itself
            took = windows_handles() - before
            if early:
                make_panels(app, *app._unmade)
            else:
                check("the tab in front alone has its controls", app._current_tab_key() == "cdn"
                      and set(app._unmade) == {nation.key for nation in NATIONS} - {"cdn"} and list(app.panel_flows) == ["cdn"], list(app.panel_flows))
                check("each other tab's texts are there all the same, and written in the command line", {f"{nation.key}:top" for nation in NATIONS} <= set(app.payload_vars)
                      and w.text("us:spread-pairs") == "30y-5y,10y-1m" and any(token.startswith("--us:spreads:") for token in w.command_tokens()), w.command_tokens())
            for step, key, how in steps:
                step(w)
                w.settle()
                choices.append((app._snapshot(), app.command.get(), app.web_address.get(), app.status.get()))
                app.notebook.tab(app.tabs[key], state="normal")  # some are of no chart drawn
                if how == "wheel":  # to the next tab
                    app.notebook.select(app.tabs["cdn"])
                    w.pump()
                app.value_entries["start"].focus_force()
                w.pump()
                if how == "click":
                    app.tab_rows.labels[key].event_generate("<Button-1>")
                elif how == "wheel":
                    app.tab_rows.labels["cdn"].event_generate("<MouseWheel>", delta=-120)
                else:
                    app.notebook.select(app.tabs[key])
                if how != "program" and not early:
                    check(f"the {how}: the tab {key} in front with its controls at once", app._current_tab_key() == key and key not in app._unmade)
                w.pump()
                keyboard = str(app.root.tk.call("focus", "-lastfor", app.root._w))
                choices.append(keyboard)
                if how != "program":
                    check(f"... and the keyboard on the first of them, as ever{', made at the start' if early else ''}", keyboard == str(app.master_boxes[key]), keyboard)
                w.until(lambda: not app._resize_after_ids)  # the chart's place, looked at again a moment after a resize
                if not early:
                    check(f"after {step.__name__.replace('_', ' ')}, the tab {key} opened: its controls on the screen", key not in app._unmade
                          and app.panel_flows[key].frame.winfo_ismapped() and app.panel_flows[key].frame.winfo_height() > 20, sorted(app.panel_flows))
                tabs.append([_said(widget) for widget in all_widgets(app.tabs[key])])
                choices.append((app._snapshot(), app.command.get(), app.web_address.get(), app.status.get()))
            if not early:
                check("a tab never opened has none to the end", len(app._unmade) == len(NATIONS) - 1 - len(steps), len(app._unmade))
            return tabs, choices, list(app.payload_vars), took

    late, late_choices, late_names, late_took = told(early=False)
    early, early_choices, early_names, _took = told(early=True)
    for (step, key, _how), one, other in zip(steps, late, early):
        differ = [(a, b) for a, b in zip(one, other) if a != b]
        check(f"after {step.__name__.replace('_', ' ')}, the tab {key}: each of its {len(other)} widgets as one made at the start",
              len(one) == len(other) and not differ,
              [(a[0], [(p, q) for p, q in zip(a[1:], b[1:]) if p != q] or (len(a), len(b))) for a, b in differ[:2]] or ("" if len(one) == len(other) else len(one)))
    shown = {key: str(tab) for (_step, key, _how), tab in zip(steps, late)}
    check("among them: the wrong value red, the grey values, a greyed control, a spread without a box of its own, France's after Reset too",
          "Error.TEntry" in shown["jp"] and "TkTextFont" in shown["uk"] and "disabled" in shown["uk"] and "30y–5y" in shown["us"] and "30y–5y" in shown["fr"])
    check("the choices, the lines written, what is said and where the keyboard is the same at every step", late_choices == early_choices,
          [index for index, (a, b) in enumerate(zip(late_choices, early_choices)) if a != b])
    check("the texts in the same order, by which a problem is told", late_names == early_names)
    check("the window at its start takes under 1,500 of Windows' handles (5,246 in 12.1)", late_took < 1500, late_took)


def check_tab_keys(check: Check) -> None:
    """56.4: the keys of the tabs in rows, which are the notebook's own: the arrows and Ctrl+Tab, from row to row and round, once a click on the tab in front has given them the keyboard."""
    with window(f"--na:ca,us,uk,xau,xag -s:2015 {END}", f"1500x972+{PLACE[0]}+{PLACE[1]}") as w:
        app = w.app
        rows = app.tab_rows
        app.root.focus_force()  # as a click on the window gives it; without it Windows sends the keys elsewhere
        app.notebook.select(app.tabs["us"])
        w.pump()
        rows.labels["us"].event_generate("<Button-1>", x=4, y=4)
        w.pump()
        check("a click on the tab in front: the keyboard is the tabs'", str(app.root.focus_get()) == str(app.notebook) and len(rows.rows) == 2, (app.root.focus_get(), rows.rows))
        fronts = []
        for keys in ("<Right>", "<Right>", "<Left>", "<Control-Tab>", "<Control-Tab>", "<Control-Tab>"):
            app.notebook.event_generate(keys)
            w.pump()
            fronts.append(rows.front)
        check("the arrows and Ctrl+Tab go through them, from row to row and round", fronts == ["uk", "xau", "uk", "xau", "xag", "cdn"], fronts)


def check_policy_terms(check: Check) -> None:
    """Batch 9.1: each nation's panel has its policy terms, the target ticked, greyed while the policy rate is off."""
    with window(f"{END} -s:2015 --na:ca,us --yield") as w:
        app = w.app

        def editor(nation: str):
            return app.choice_editors[f"{nation}:policy-terms"]

        def ticked(nation: str) -> list[str]:
            return [value for value, variable in editor(nation).boxes.items() if variable.get()]

        def tick(nation: str, value: str, on: bool) -> None:
            editor(nation).boxes[value].set(on)
            editor(nation).box_changed(value)

        def drawn(nation: str) -> tuple[bool, tuple[str, ...]]:
            config = options.drawn_config(cli.parse_args(["--no-gui", *w.command_tokens()]), nation)
            return config.policy_rates, config.policy_terms

        check("each panel: target and market", all(list(editor(n).boxes) == ["target", "market"] for n in NATION_KEYS),
              {n: list(editor(n).boxes) for n in NATION_KEYS})
        # The editor keeps its boxes and their widgets in the same order.
        captions = {n: str(editor(n).widgets[list(editor(n).boxes).index("market")].cget("text")) for n in NATION_KEYS}
        check("each nation's market box named for its rate (batch 24.5)",
              captions == {"cdn": "market (CORRA)", "us": "market (fed funds)", "uk": "market (SONIA)", "de": "market (€STR)",
                           "fr": "market (€STR)", "pt": "market (€STR)", "it": "market (€STR)",
                           "es": "market (€STR)", "nl": "market (€STR)", "jp": "market (call rate)", "au": "market (cash rate)",
                           "fi": "market (€STR)", "ie": "market (€STR)", "dk": "market (DESTR)",
                           "no": "market (none)", "kr": "market (call rate)", "in": "market (call rate)", "cn": "market (none)", "mx": "market (TIIE)", "za": "market (money market)",
                           "br": "market (Selic)", "ch": "market (none)", "se": "market (SWESTR)", "nz": "market (money market)", "is": "market (overnight)", "eu": "market (€STR)",
                           "pl": "market (POLONIA)", "cz": "market (CZEONIA)", "hu": "market (HUFONIA)", "ro": "market (interbank)"},
              captions)
        official = {n: str(editor(n).widgets[list(editor(n).boxes).index("target")].cget("text")) for n in NATION_KEYS}
        check("each nation's other box “target”, but China's “lending rate”, which its rate is (decision 271)",
              official == {n: "lending rate" if n == "cn" else "target" for n in NATION_KEYS}, official)
        check("the target ticked in each", all(ticked(n) == ["target"] for n in NATION_KEYS), {n: ticked(n) for n in NATION_KEYS})
        check("greyed while the policy rate is off", all(not enabled(widget) for n in NATION_KEYS for widget in editor(n).widgets))
        w.tick("policy", True)
        w.settle()
        check("the policy rate on: the boxes active", all(enabled(widget) for n in NATION_KEYS for widget in editor(n).widgets))
        check("the target drawn", drawn("us") == (True, ("target",)), drawn("us"))
        tick("us", "market", True)
        w.settle()
        check("the U.S.' market ticked: both there, the target alone in Canada",
              (drawn("us"), drawn("cdn")) == ((True, ("target", "market")), (True, ("target",))), (drawn("us"), drawn("cdn")))
        check("its charts the written line's", w.written_draws_the_same(), w.command_tokens())
        tick("cdn", "target", False)
        check("Canada's last box stays ticked, with the message", ticked("cdn") == ["target"] and "Policy rate" in app.status.get(),
              (ticked("cdn"), app.status.get()))
        w.settle()
        app._reset()
        w.settle()
        check("Reset: the target alone ticked, the policy rate on, as the factory settings have it",
              all(ticked(n) == ["target"] for n in NATION_KEYS) and app.flag_vars["policy"].get(), {n: ticked(n) for n in NATION_KEYS})


# Named as the legends name them since batch 18.1 (Terry, 2026-10-23: "Rename the level boxes to match the legends (Länder, State & Local)").
LEVEL_CAPTIONS = {
    "cdn": ["Federal", "Provincial", "Municipal", "Non-federal"],
    "us": ["Federal", "State", "Local", "State & Local"],
    "uk": ["Central", "Local"],
    "de": ["Federal", "Länder", "Local", "Länder & Local"],
    "fr": ["Central", "Local"],
    "pt": ["Central", "Local"],
    "it": ["Central", "Local"],
    "es": ["Central", "Regional", "Local", "Regional & Local"],
    "nl": ["Central", "Local"],
    "jp": ["Central", "Local"],
    "au": ["National", "State & local"],
    "fi": ["Central", "Local"],
    "ie": ["Central", "Local"],
    "dk": ["Central", "Local"],
    "no": ["Central", "Local"],
    "kr": ["Central", "Local"],
    "in": ["Central", "State"],
    "cn": ["Central", "Local"],
    "mx": ["Federal", "State & Municipal"],
    "br": ["Federal", "State & Municipal"],
    "ch": ["Federal", "Cantonal", "Municipal", "Cantonal & Municipal"],
    "se": ["Central", "Local"],
    "nz": ["Central", "Local"],
    "is": ["Central", "Local"],
    "pl": ["Central", "Local"],
    "cz": ["Central", "Local"],
    "hu": ["Central", "Local"],
    "ro": ["Central", "Local"],
    "eu": ["Central", "State", "Local", "State & Local"],
}


def check_levels(check: Check) -> None:
    """Batch 10.5: each nation's own levels of government in its panel, named for its governments, written per nation."""
    with window(f"{END} -s:2005 --na:ca,us,gb,de --gdp --debt --interest") as w:
        app = w.app

        def tick(key: str, letter: str, on: bool) -> None:
            editor = app.level_editors[f"{key}:debt-parts"]
            editor.boxes[letter].set(on)
            editor.box_changed()

        def levels_greyed(key: str) -> bool:
            return all(not enabled(widget) for widget in app.level_editors[f"{key}:debt-parts"].widgets)

        tokens = w.command_tokens
        check("no By level in the column", "debt-parts" not in app.level_editors, sorted(app.level_editors))
        for key, wanted in LEVEL_CAPTIONS.items():
            editor = app.level_editors.get(f"{key}:debt-parts")
            captions = [str(widget.cget("text")) for widget in editor.widgets] if editor else None
            check(f"{key}'s levels named for its governments", captions == wanted, captions)
        check("South Africa's panel alone without a list of levels (batch 14.3)", {key for key in NATION_KEYS if f"{key}:debt-parts" not in app.level_editors} == {"za"},
              sorted(app.level_editors))
        check("none ticked at first", not any(var.get() for editor in app.level_editors.values() for var in editor.boxes.values()))
        # Each panel's boxes fit its tab at Terry's two window sizes (Ambergris's, and Buddug's large screen).
        for size in ("1728x972", "3743x1931"):
            w.root.geometry(placed(size, -40))
            w.pump(30)
            for key, tab in app.tabs.items():
                if key not in app.panel_flows:
                    continue  # the comparison chart's tab (batch 26), which has no panel
                app.notebook.select(tab)
                w.pump(5)
                panel = next(child for child in tab.winfo_children() if isinstance(child, ttk.LabelFrame))
                flow = app.panel_flows[key]
                used = flow.width_for(flow.columns) + gui._block_overhead(panel)
                check(f"{size}: {key}'s panel fits its tab", used <= tab.winfo_width(), (used, tab.winfo_width(), f"{flow.columns} across"))
        w.root.geometry(SIZE)
        app.notebook.select(app.tabs["cdn"])
        w.settle()
        tick("cdn", "f", True)
        tick("cdn", "p", True)
        w.settle()
        check("Canada's federal and provincial: --cdn:debt:fp", "--cdn:debt:fp" in tokens(), tokens())
        for key in ("us", "de"):
            tick(key, "f", True)
            tick(key, "p", True)
        w.settle()
        check("the U.S.' and Germany's the same, the UK's none: each nation's own",
              {"--cdn:debt:fp", "--us:debt:fp", "--ger:debt:fp"} <= set(tokens()) and "--uk:debt" not in " ".join(tokens()), tokens())
        check("the UK's aggregate debts active while it has no level",
              all(enabled(widget) for widget in app.choice_editors["uk:aggregate"].widgets))
        tick("uk", "f", True)
        w.settle()
        check("the UK's central level too: --debt:fp once", "--debt:fp" in tokens()
              and not any(token.startswith(("--cdn:debt", "--uk:debt")) for token in tokens()), tokens())
        check("the UK's aggregate debts greyed by its level", all(not enabled(widget) for widget in app.choice_editors["uk:aggregate"].widgets))
        check("each chart the written line's", w.written_draws_the_same(("cdn", "us", "uk", "de")), tokens())
        for name in ("debt", "interest"):
            w.tick(name, False)
        w.settle()
        check("no debt or interest: every panel's levels greyed, ticks kept",
              all(levels_greyed(key) for key in LEVEL_CAPTIONS) and app.level_editors["cdn:debt-parts"].boxes["f"].get())
        check("no debt or interest: the levels left out", not any("debt:" in token or "interest:" in token for token in tokens()), tokens())
        app._reset()
        w.settle()
        check("Reset: no level ticked", not any(var.get() for editor in app.level_editors.values() for var in editor.boxes.values()))

    # A command line's own levels in each panel; the UK's n is its local level.
    with window(f"{END} -s:2005 --na:gb,de --debt:fn --ger:interest:pm") as w:
        app = w.app
        ticked = {key: [letter for letter, var in app.level_editors[f"{key}:debt-parts"].boxes.items() if var.get()] for key in ("uk", "de")}
        check("--debt:fn --ger:interest:pm: the UK's Central and Local, Germany's States and Local",
              ticked == {"uk": ["f", "m"], "de": ["p", "m"]}, ticked)
        check("both charts the command line's", all(app.pngs[key] == cli_png([END, "-s:2005", "--na:gb,de", "--debt:fn", "--ger:interest:pm"], key)
                                                     for key in ("uk", "de")))


def check_limits(check: Check) -> None:
    """Batch 18: each limit's unit beside its box, and its All tick, which copies a limit to every nation (in a currency for Top and Bottom)."""
    with window(f"{FOUR} {END} -s:2015 --na:ca,us") as w:
        app = w.app
        tokens = w.command_tokens

        def ticked(name: str) -> bool:
            return app.flag_vars[f"all-{name}"].get()

        def all_greyed(key: str) -> bool:
            return not enabled(app.all_boxes[key])

        def unit(key: str) -> str:
            return str(app.unit_labels[key].cget("text"))

        def texts(name: str) -> list[str]:
            return [w.text(f"{key}:{name}") for key in NATION_KEYS]

        def tick_all(key: str) -> None:
            app.flag_vars[f"all-{key.split(':')[1]}"].set(True)
            app._all_ticked(key)

        labels = {name: str(app.value_labels[f"us:{name}"].cget("text")) for name in ("max", "min", "top", "bottom")}
        check("the labels: Max, Min, Top, Bottom", labels == {"max": "Max", "min": "Min", "top": "Top", "bottom": "Bottom"}, labels)
        units = {f"{key}:{name}": unit(f"{key}:{name}") for key in NATION_KEYS for name in ("max", "top")}
        check("% right of Max, the currency right of Top",
              units == {"cdn:max": "%", "cdn:top": "C$", "us:max": "%", "us:top": "$", "uk:max": "%", "uk:top": "£", "de:max": "%", "de:top": "€",
                        "fr:max": "%", "fr:top": "€", "pt:max": "%", "pt:top": "€",
                        "it:max": "%", "it:top": "€", "es:max": "%", "es:top": "€",
                        "nl:max": "%", "nl:top": "€", "jp:max": "%", "jp:top": "¥", "au:max": "%", "au:top": "A$",
                        "fi:max": "%", "fi:top": "€", "ie:max": "%", "ie:top": "€",
                        "dk:max": "%", "dk:top": "DKr", "no:max": "%", "no:top": "NKr",
                        "kr:max": "%", "kr:top": "₩", "in:max": "%", "in:top": "₹", "cn:max": "%", "cn:top": "CN¥",
                        "mx:max": "%", "mx:top": "MX$", "za:max": "%", "za:top": "R", "br:max": "%", "br:top": "R$", "ch:max": "%", "ch:top": "CHF", "se:max": "%", "se:top": "SKr", "nz:max": "%", "nz:top": "NZ$", "is:max": "%", "is:top": "IKr",
                        "pl:max": "%", "pl:top": "zł", "cz:max": "%", "cz:top": "Kč", "hu:max": "%", "hu:top": "Ft", "ro:max": "%", "ro:top": "lei", "eu:max": "%", "eu:top": "€"},
              units)
        check("every All box greyed while its box is blank", all(all_greyed(key) for key in app.all_boxes))
        w.typed("us:max", "8")
        check("a value typed: its All box active, the others greyed", not all_greyed("us:max") and all_greyed("cdn:max"))
        tick_all("us:max")
        w.settle()
        check("All ticked: every nation's Max 8", texts("max") == ["8"] * len(NATION_KEYS), texts("max"))
        check("written once, --max:8", "--max:8" in tokens() and not any(t.startswith(("--us:", "--cdn:")) for t in tokens()), tokens())
        check("its charts the written line's", w.written_draws_the_same(("cdn", "us")))
        w.typed("cdn:max", "7")
        check("a value typed in another nation's box goes into every one", texts("max") == ["7"] * len(NATION_KEYS), texts("max"))
        w.settle()
        w.typed("cdn:max", "")
        check("blanked by typing: still ticked, its box active, the others' values kept",
              ticked("max") and not all_greyed("cdn:max") and texts("max")[1:] == ["7"] * (len(NATION_KEYS) - 1))
        app._limit_settled("cdn:max")  # Return, or the box left (decision 47)
        check("the blank settled: unticked, its own All greyed, the others' active and still 7", not ticked("max") and all_greyed("cdn:max")
              and not any(all_greyed(f"{key}:max") for key in NATION_KEYS[1:]) and texts("max")[1:] == ["7"] * (len(NATION_KEYS) - 1))
        w.settle()
        check("written per nation now: --us:max:7, no --max", "--us:max:7" in tokens() and not any(t.startswith("--max") for t in tokens()), tokens())
        # A blank settled by a click elsewhere; a click in the box itself settles nothing.
        tick_all("us:max")
        w.typed("us:max", "")
        event = tk.Event()
        event.widget = app.canvases["us"]
        app._clicked_anywhere(event)
        check("a click on the chart settles the blank", not ticked("max") and all_greyed("us:max"))
        event.widget = app.value_entries["us:max"]
        w.typed("us:max", "6")
        w.typed("us:max", "")
        app._clicked_anywhere(event)
        check("a click in the box itself does not", "us:max" in app._blanked)
        app._limit_settled("us:max")
        # Min, then a zoom with Min's All ticked and Max's not.
        w.typed("us:max", "6")
        w.typed("us:min", "1")
        tick_all("us:min")
        w.settle()
        check("All on Min: every nation's Min 1", texts("min") == ["1"] * len(NATION_KEYS), texts("min"))
        app._apply_view({"max": "5", "min": "0.5"}, "Zoomed", "us")
        w.settle()
        check("a zoom: Min, whose All is ticked, into every nation's box", texts("min") == ["0.5"] * len(NATION_KEYS), texts("min"))
        check("a zoom: Max, whose All is not, the U.S.' alone", texts("max") == ["7", "5"] + ["7"] * (len(NATION_KEYS) - 2), texts("max"))
        check("its charts the written line's", w.written_draws_the_same(("cdn", "us")), tokens())
        # Top and Bottom: an amount goes with its currency (18.3); under -r, percentages as they are.
        w.typed("us:top", "40t")
        check("Top in dollars: its All box active", not all_greyed("us:top"))
        tick_all("us:top")
        w.settle()
        check("All on Top: the U.S.' 40t as USD40t in the other boxes", texts("top") == ["USD40t", "40t"] + ["USD40t"] * (len(NATION_KEYS) - 2),
              texts("top"))
        check("--top:USD40t once", "--top:USD40t" in tokens(), tokens())
        check("its charts the written line's (Canada's Top converted)", w.written_draws_the_same(("cdn", "us")))
        log = app.log.get("1.0", "end")
        check("the log names the conversion", "Top USD40t is C$" in log, [line for line in log.splitlines() if "USD40t" in line][-2:])
        w.typed("cdn:top", "50t")
        check("Canada's 50t typed: CAD50t in the others", texts("top") == ["50t"] + ["CAD50t"] * (len(NATION_KEYS) - 1), texts("top"))
        w.tick("relative", True)
        w.settle()
        check("-r: Top's unit blank, Max's still %", unit("us:top") == "" and unit("us:max") == "%", (unit("us:top"), unit("us:max")))
        check("-r: Top cleared", w.text("us:top") == "")
        w.typed("us:top", "150%")
        tick_all("us:top")
        w.settle()
        check("-r: All on Top copies 150% to every nation", texts("top") == ["150%"] * len(NATION_KEYS), texts("top"))
        check("-r: --top:150% once", "--top:150%" in tokens(), tokens())
        w.tick("relative", False)
        w.settle()
        check("the measure changed: Top cleared, its All unticked; Min's All kept",
              not ticked("top") and w.text("us:top") == "" and ticked("min"), (ticked("top"), w.text("us:top"), ticked("min")))
        # One nation: every All unticked and greyed.
        w.tick("cdn", False)
        w.settle()
        check("one nation: every All unticked and greyed",
              not any(ticked(n) for n in ("max", "min", "top", "bottom")) and all(all_greyed(key) for key in app.all_boxes))
        w.tick("cdn", True)
        w.settle()
        check("two again: the boxes with values active, unticked", not all_greyed("us:min") and not ticked("min"))
        tick_all("us:min")
        app._reset()
        w.settle()
        check("Reset: no All ticked, every box greyed",
              not any(ticked(n) for n in ("max", "min", "top", "bottom")) and all(all_greyed(key) for key in app.all_boxes))
        app._back()
        w.settle()
        check("Back after Reset: Min's All ticked again", ticked("min"))

    # Started from a command line: the limit written once ticks All, where every nation drawn shares it.
    for tokens_text, wanted in (
        (f"{END} -s:2015 --na:ca,us --max:8", True),
        (f"{END} -s:2015 -u --max:8", False),
        (f"{END} -s:2015 --na:ca,us --max:8 --us:max:9", False),
    ):
        with window(tokens_text) as w:
            check(f"started with {tokens_text.split(' ', 2)[2]}: Max's All {'ticked' if wanted else 'not ticked'}",
                  w.app.flag_vars["all-max"].get() == wanted)


def check_projections(check: Check) -> None:
    """Batch 11 (decisions 68 and 72): "Projections to today", on by default, a box and a switch with no connection to the quotes'."""
    # A chart ending today, so the projection applies; --no-cur, so no quote of the moment makes two drawings differ.
    with window(f"-u {FOUR} --no-cur -s:2020") as w:
        app = w.app
        box, quotes = app.flag_boxes["projections"], app.flag_boxes["current"]

        def block(widget):
            """The control column's block a control sits in (each row of a block is a frame of its own)."""
            while widget is not None and widget.winfo_class() != "TLabelframe":
                widget = widget.master
            return widget

        check("the box: Projections to today, in the quotes' block", str(box.cget("text")) == "Projections to today"
              and block(box) is not None and block(box) is block(quotes), (box.cget("text"), str(block(box)), str(block(quotes))))
        check("ticked by default", app.flag_vars["projections"].get())
        log = app.log.get("1.0", "end")
        check("--no-cur: the curves still projected to today", "Projecting to" in log and "(--projections)" in log,
              [line for line in log.splitlines() if "Projecting" in line])
        check("the command line: --no-current alone", "--no-current" in w.command_tokens() and "--no-projections" not in w.command_tokens(),
              w.command_tokens())
        first = app.pngs["us"]
        start = app.log.index("end-1c")
        w.tick("projections", False)
        w.settle()
        check("unticked: --no-projections written", "--no-projections" in w.command_tokens(), w.command_tokens())
        check("unticked: nothing projected, the chart changed", "Projecting to" not in app.log.get(start, "end") and app.pngs["us"] != first)
        check("unticked: the written line draws the same", w.written_draws_the_same(("us",)), w.command_tokens())
        w.tick("projections", True)
        w.settle()
        check("ticked again: the first chart, byte for byte", app.pngs["us"] == first)
        # No right-axis curve: nothing to project, so greyed (batch 5's rule), its tick kept, on the command line as
        # a greyed --regression's is (a greyed field's text is what is left out).
        w.tick("projections", False)
        for name in ("debt", "gdp", "interest"):
            w.tick(name, False)
        w.settle()
        check("no right-axis curve: the box greyed, its tick kept off", not enabled(box) and not app.flag_vars["projections"].get())
        check("greyed: --no-projections kept on the command line, which draws the same",
              "--no-projections" in w.command_tokens() and w.written_draws_the_same(("us",)), w.command_tokens())


def _wait_until(w: Window, condition: Callable[[], bool], seconds: float = SETTLE_SECONDS) -> bool:
    """Pump Tk until ``condition`` holds (a worker's message handled), then until the window settles; False if it never held."""
    began = time.monotonic()
    while not condition():
        if time.monotonic() - began > seconds:
            return False
        w.root.update()
        time.sleep(0.05)
    w.settle()
    return True


def check_auto_refresh(check: Check) -> None:
    """Batch 11.3 (decision 23): "Automatic refresh", off by default; every few minutes what Refresh does; greyed where it brings nothing new."""
    # A chart ending today with the quotes on, so a refresh can bring something new: the yields alone, few downloads.
    with window("-u --yield -s:2026-01-01") as w:
        app = w.app
        box, quotes = app.flag_boxes["auto-refresh"], app.flag_boxes["current"]
        minutes = app.value_entries["auto-refresh-minutes"]

        def block(widget):
            while widget is not None and widget.winfo_class() != "TLabelframe":
                widget = widget.master
            return widget

        check("the box: Automatic refresh, in the quotes' block", str(box.cget("text")) == "Automatic refresh,"
              and block(box) is block(quotes), box.cget("text"))
        check("off by default, not greyed; its minutes greyed while it is off", not app.flag_vars["auto-refresh"].get()
              and enabled(box) and not enabled(minutes))
        check("no timer while off", app._auto_after_id is None and app._auto_minutes is None)
        before = drawings(w)
        w.tick("auto-refresh", True)
        w.settle()
        check("ticked: nothing drawn again", drawings(w) == before, drawings(w) - before)
        check("ticked: its timer runs, every 5 minutes", app._auto_minutes == 5 and app._auto_after_id is not None, app._auto_minutes)
        check("ticked: its minutes active, 5 in grey", enabled(minutes) and hint(w, "auto-refresh-minutes") == (True, "5"),
              hint(w, "auto-refresh-minutes"))
        check("the command line: --auto-refresh", "--auto-refresh" in w.command_tokens(), w.command_tokens())
        w.typed("auto-refresh-minutes", "10")
        w.settle()
        check("10 minutes: the timer at 10, nothing drawn", app._auto_minutes == 10 and drawings(w) == before, app._auto_minutes)
        # The minutes by the first spelling --help shows, as --reg:TOL is written.
        check("the command line: --au:10", "--au:10" in w.command_tokens(), w.command_tokens())
        w.typed("auto-refresh-minutes", "4")
        w.settle()
        check("4 minutes: refused, the field red, no timer", app.status.get().startswith("Not drawn")
              and styles(w, "auto-refresh-minutes")[1] == "Error.TEntry" and app._auto_minutes is None, app.status.get())
        w.typed("auto-refresh-minutes", "10")
        w.settle()

        # A tick: what Refresh does when it is due (within market hours, the Ticker stubbed), else the minutes again.
        app._auto_ticker.due = lambda config, now=None: True
        app._auto_refresh_tick()
        drew = _wait_until(w, lambda: drawings(w) == before + 1)
        log = app.log.get("1.0", "end")
        check("a tick due: drawn again as Refresh draws", drew and "--- automatic refresh, every 10 minutes" in log and "--- refresh:" in log,
              drawings(w) - before)
        check("after it the timer runs again", app._auto_after_id is not None and app._auto_minutes == 10)
        app._auto_ticker.due = lambda config, now=None: False
        if app._auto_after_id is not None:  # as when its minutes are up: the timer has fired
            app.root.after_cancel(app._auto_after_id)
        app._auto_refresh_tick()
        check("a tick not due: nothing drawn, the timer again", _wait_until(w, lambda: app._auto_after_id is not None)
              and drawings(w) == before + 1, drawings(w) - before)

        # Greyed where it can bring nothing new, its tick and minutes kept; the minutes left off the command line.
        def greyed_now() -> bool:
            return not enabled(box) and not enabled(minutes)

        w.tick("current", False)
        w.settle()
        check("quotes off: greyed, no timer, its tick and text kept", greyed_now() and app._auto_minutes is None
              and app.flag_vars["auto-refresh"].get() and w.text("auto-refresh-minutes") == "10")
        command = w.command_tokens()
        check("greyed: --auto-refresh written, its minutes not", "--auto-refresh" in command and "--au:10" not in command, command)
        w.tick("current", True)
        w.settle()
        check("quotes on again: active, every 10 minutes", not greyed_now() and app._auto_minutes == 10)
        w.typed("end", "2026-09-01")
        w.settle()
        check("an End before today: greyed", greyed_now() and app._auto_minutes is None)
        w.typed("auto-refresh-minutes", "x")
        w.settle()
        check("greyed: a bad text in its minutes stops nothing", app.status.get().startswith("Drawn"), app.status.get())
        w.typed("auto-refresh-minutes", "10")
        w.typed("end", "")
        w.settle()
        check("End blank (today) again: active", not greyed_now() and app._auto_minutes == 10)
        w.tick("debt", True)
        w.tick("yield", False)
        w.settle()
        check("no yield shown (debt alone): greyed", greyed_now())
        w.tick("spreads", True)
        w.settle()
        check("a spread shown, which runs on to the quotes: active", not greyed_now() and app._auto_minutes == 10)
        w.tick("spreads", False)
        w.tick("yield", True)
        w.tick("debt", False)
        w.settle()

        # Remembered as it stands, as the hover read-out's box is: its change draws nothing.
        app._remember()
        state, _note, _path = frontend.load_state()
        check("remembered: ticked, every 10 minutes", state.get("flags", {}).get("auto-refresh") is True
              and state.get("payloads", {}).get("auto-refresh-minutes") == "10", (state.get("flags", {}).get("auto-refresh"),
              state.get("payloads", {}).get("auto-refresh-minutes")))
        w.tick("auto-refresh", False)
        w.settle()
        check("unticked: no timer, its minutes greyed", app._auto_after_id is None and app._auto_minutes is None and not enabled(minutes))


def _made_up_chart():
    """A small chart with known lines, marked as plotting marks its own, for the read-out's rules (``hover``).

    Steps: 1 from 2020-01-01 (carried on a row of 2020-02-01), 2 from
    2020-04-01, 1.5 from 2020-07-01, held to 2020-09-01 where a point with no
    value breaks the line. A twin of the first
    step 3 px above it, 2020-01-20 to 2020-03-20. A line through 2020-01-01
    (3), 2020-01-11 (3.4), 2020-03-01 (3), quoted, with the quote on
    2020-03-01. A projection from 2020-10-01 (0.5) to 2020-10-11 (1.5). A line
    over the y axis's top (3.6), shown only up to it. A series filled in
    (Daily values, batch 42.2) from 2020-05-01 (0.3) to 2020-05-31 (0.6), broken,
    then 2020-06-10 (0.6) to 2020-06-20 (0.8). Batch 44: a rate set by
    announcement, 2.5 from the chart's 2020-07-15 (set 2019-09-18, from 2.25)
    and 2.75 from 2020-09-01, held to 2020-10-31; an amount, 0.10 from
    2020-01-01 and 0.12 from 2020-04-01, held to 2020-06-30.
    """
    figure = Figure(figsize=(8, 6), dpi=100)
    FigureCanvasAgg(figure)
    ax = figure.subplots()
    days = pd.to_datetime
    ax.set_xlim(days("2019-12-01"), days("2020-11-01"))
    ax.set_ylim(0, 3.6)
    three_px = 3 / (ax.transData.transform((0, 1.0))[1] - ax.transData.transform((0, 0.0))[1])
    steps, = ax.plot(
        days(["2020-01-01", "2020-02-01", "2020-04-01", "2020-07-01", "2020-09-01"]), [1.0, 1.0, 2.0, 1.5, np.nan], drawstyle="steps-post"
    )
    twin, = ax.plot(days(["2020-01-20", "2020-03-20"]), [1.0 + three_px, 1.0 + three_px])
    line, = ax.plot(days(["2020-01-01", "2020-01-11", "2020-03-01"]), [3.0, 3.4, 3.0])
    projection, = ax.plot(days(["2020-10-01", "2020-10-11"]), [0.5, 1.5])
    high, = ax.plot(days(["2020-05-01", "2020-06-01"]), [3.5, 3.9])  # crosses the axis's top
    filled, = ax.plot(days(["2020-05-01", "2020-05-31", "2020-06-05", "2020-06-10", "2020-06-20"]), [0.3, 0.6, np.nan, 0.6, 0.8])
    rate, = ax.plot(days(["2020-07-15", "2020-09-01", "2020-10-31"]), [2.5, 2.75, 2.75], drawstyle="steps-post")
    amount, = ax.plot(days(["2020-01-01", "2020-04-01", "2020-06-30"]), [0.10, 0.12, 0.12], drawstyle="steps-post")
    history = pd.Series([2.25, 2.25, 2.5, 2.5, 2.75], index=days(["2019-03-01", "2019-06-01", "2019-09-18", "2020-01-02", "2020-09-01"]))
    two = lambda value: f"{value:.2f}"  # noqa: E731
    for drawn, name, how in (
        (steps, "Steps", {}), (twin, "Twin", {}), (line, "Line", {"quoted": True}),
        (projection, "Projection", {"projected": True}), (high, "High", {}), (filled, "Filled", {"daily": True}),
        (rate, "Rate", {"set_rate": True, "history": history}), (amount, "Amount", {"amount": format_population}),
    ):
        export.mark_series(drawn, name, export.YIELD_AXIS)
        hover.mark(drawn, (lambda value: "≈" + two(value)) if how.get("projected") else two, **how)
    mark_quote_time(figure, pd.Timestamp("2020-03-01 14:32", tz="America/Toronto"), "America/Toronto")
    figure.savefig(io.BytesIO(), format="png", dpi=figure.dpi)
    return figure, ax


def _image_point(figure: Figure, ax, when: str, value: float) -> tuple[float, float]:
    """Where a date and value fall on ``figure``'s picture (image pixels, origin top left)."""
    x, y = ax.transData.transform((mdates.date2num(pd.Timestamp(when)), value))
    return float(x), float(figure.bbox.height - y)


def _hover_texts(app) -> list[str]:
    """The texts of the window's read-out, on any tab: [] while it is not shown."""
    return [canvas.itemcget(item, "text") for canvas in app.canvases.values()
            for item in canvas.find_withtag(gui._HOVER_TAG) if canvas.type(item) == "text"]


def _pump_for(w: Window, seconds: float) -> None:
    """Pump Tk for ``seconds``, so its timers fire."""
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        w.root.update()
        time.sleep(0.01)


def check_hover(check: Check) -> None:
    """Batch 11.2 (decisions 21 and 68): the hover read-out: its rules, the window's, its box and switch, the plain windows'."""
    # The rules, on a chart whose lines are known (hover.ChartLines.reading, which the page's script follows).
    figure, ax = _made_up_chart()
    lines = hover.chart_lines(figure)

    def read(when: str, value: float, dx: float = 0.0, dy: float = 0.0, reach: float = 3.0):
        x, y = _image_point(figure, ax, when, value)
        return lines.reading(x + dx, y + dy, reach)

    def says(found) -> tuple[str, str, str] | None:
        """What the nearest line read says (11.6: every line within reach is read, the nearest first)."""
        return None if found is None else (found.each[0].name, found.each[0].value, found.each[0].when)

    def names(found) -> list[str]:
        return [] if found is None else [one.name for one in found.each]

    check("a step's flat stretch: its value, the day under the pointer, the observation's date (not a later row's)",
          says(read("2020-02-15 12:00", 1.0, dy=2)) == ("Steps", "1.00", "2020-02-15 (observed 2020-01-01)"), says(read("2020-02-15 12:00", 1.0, dy=2)))
    check("on the observation's own day: the date alone", says(read("2020-01-01 06:00", 1.0, dy=-1)) == ("Steps", "1.00", "2020-01-01"),
          says(read("2020-01-01 06:00", 1.0, dy=-1)))
    check("a riser, 2 px to its right: the new value, from its own date",
          says(read("2020-04-01", 1.5, dx=2)) == ("Steps", "2.00", "2020-04-01"), says(read("2020-04-01", 1.5, dx=2)))
    check("the last step held to the point with no value, then nothing",
          says(read("2020-08-31 12:00", 1.5)) == ("Steps", "1.50", "2020-08-31 (observed 2020-07-01)") and read("2020-09-10", 1.5) is None,
          (says(read("2020-08-31 12:00", 1.5)), says(read("2020-09-10", 1.5))))
    check("caught within 3 px (2.9 above), not at 3.1", read("2020-01-10 12:00", 1.0, dy=-2.9) is not None and read("2020-01-10 12:00", 1.0, dy=-3.1) is None)
    check("caught 2.9 px to the left of a riser", says(read("2020-04-01", 1.5, dx=-2.9)) == ("Steps", "2.00", "2020-04-01"), says(read("2020-04-01", 1.5, dx=-2.9)))
    # Batch 44 (decision 127): the last observation on or before the day under the pointer, never a later one.
    check("a line: the last observation on or before the day there (30 % and 70 % along: the first; on the second's day: the second)",
          says(read("2020-01-04", 3.12)) == ("Line", "3.00", "2020-01-01") and says(read("2020-01-08", 3.28)) == ("Line", "3.00", "2020-01-01")
          and says(read("2020-01-11", 3.4)) == ("Line", "3.40", "2020-01-11"),
          (says(read("2020-01-04", 3.12)), says(read("2020-01-08", 3.28)), says(read("2020-01-11", 3.4))))
    check("a quoted line on the quote's day: the quote's time",
          says(read("2020-03-01", 3.0)) == ("Line", "3.00", "2020-03-01 14:32 EST (intraday, provisional)"), says(read("2020-03-01", 3.0)))
    check("a projection: the value on the line that day, its end label's ≈, (projected)",
          says(read("2020-10-06 06:00", 1.0)) == ("Projection", "≈1.00", "2020-10-06 (projected)"), says(read("2020-10-06 06:00", 1.0)))
    # The twin runs 3 px above the first step: 1 px above the step both are in reach, the step nearer; 2 px above,
    # both, the twin nearer (11.6, Terry: lines within 3 px "combined into one pop-up pane"); 1 px below, the step alone.
    check("of two lines in reach, both, the nearer first",
          names(read("2020-02-15 12:00", 1.0, dy=-1)) == ["Steps", "Twin"] and names(read("2020-02-15 12:00", 1.0, dy=-2)) == ["Twin", "Steps"],
          (names(read("2020-02-15 12:00", 1.0, dy=-1)), names(read("2020-02-15 12:00", 1.0, dy=-2))))
    check("one line in reach: it alone", names(read("2020-02-15 12:00", 1.0, dy=1)) == ["Steps"], names(read("2020-02-15 12:00", 1.0, dy=1)))
    check("equally near: the first drawn first", names(read("2020-02-15 12:00", 1.0, dy=-1.5)) == ["Steps", "Twin"],
          names(read("2020-02-15 12:00", 1.0, dy=-1.5)))
    check("a projection and the observation it starts from read once there, as the observation",
          names(read("2020-10-01", 1.0)).count("Projection") <= 1 and len(set(names(read("2020-10-01", 1.0)))) == len(names(read("2020-10-01", 1.0))),
          names(read("2020-10-01", 1.0)))
    check("a series filled in (42.2): the value on its line on the day under the pointer, that day's date",
          says(read("2020-05-16", 0.45)) == ("Filled", "0.45", "2020-05-16"), says(read("2020-05-16", 0.45)))
    check("a series filled in: its break stays a break", read("2020-06-05", 0.6) is None, says(read("2020-06-05", 0.6)))
    check("a line past the axis's top: read inside the axes, nothing where it runs above them",
          read("2020-05-04", 3.5 + 0.4 * 3 / 31) is not None and read("2020-05-25", 3.5 + 0.4 * 24 / 31) is None)
    check("outside the axes: nothing", lines.reading(lines.box[0] - 10, (lines.box[1] + lines.box[3]) / 2, 3) is None)
    origin, per_day = lines.days_to_x
    worst = max(float(np.max(np.abs(origin + run.day * per_day - run.x))) for curve in lines.curves for run in curve.runs)
    check("each point's x is its day's (the page works x out from the day)", worst < 0.01, worst)

    # Batch 44 (decisions 127, 129 and 130): each line read gains its change, a third line.
    def change(found, name: str) -> str | None:
        """The change line ``found`` reads for curve ``name``; "none read" where it reads no such curve."""
        mine = None if found is None else next((one for one in found.each if one.name == name), None)
        return "none read" if mine is None else mine.change

    cases = (
        ("a step's first observation on the chart: no change", read("2020-02-15 12:00", 1.0, dy=2), "Steps", None),
        ("a step's riser: from the observation before, with its date", read("2020-04-01", 1.5, dx=2), "Steps", "+1.00 pp from 2020-01-01"),
        ("a step's flat stretch: the change of the value in force", read("2020-08-31 12:00", 1.5), "Steps", "−50 bp from 2020-04-01"),
        ("a line: from the observation before", read("2020-01-11", 3.4), "Line", "+40 bp from 2020-01-01"),
        ("a quoted day: from the observation before", read("2020-03-01", 3.0), "Line", "−40 bp from 2020-01-11"),
        ("a projection: a day's change, its rate over a year", read("2020-10-06 06:00", 1.0), "Projection", "+10 bp a day (≈ +36.525 pp/yr)"),
        ("a series filled in: a day's change, its rate over a year (0.01 × 365.25 = 3.6525, half away from zero)",
         read("2020-05-16", 0.45), "Filled", "+1.0 bp a day (≈ +3.653 pp/yr)"),
        ("a series filled in: the first day after a break, no change", read("2020-06-10", 0.6), "Filled", None),
        ("a set rate on a stretch from the chart's start: its last change, from its whole series", read("2020-08-01", 2.5), "Rate",
         "+25 bp on 2019-09-18"),
        ("a set rate after a change on the chart: that change", read("2020-09-15", 2.75), "Rate", "+25 bp on 2020-09-01"),
        ("an amount: in its own unit, then its percentage change (20.000 written 20.00)", read("2020-05-01", 0.12), "Amount",
         "+0.02, +20.00% from 2020-01-01"),
    )
    for label, found, name, expected in cases:
        check(label, change(found, name) == expected, (change(found, name), expected))
    rate_read = read("2020-09-15 12:00", 2.75)
    check("a set rate's lines: its name, its value and date, its change",
          rate_read is not None and rate_read.each[0].lines == ("Rate", "2.75  2020-09-15 (observed 2020-09-01)", "+25 bp on 2020-09-01"),
          None if rate_read is None else rate_read.each[0].lines)

    # The figures (decision 129): bp below 1 point, to a tenth below 10 and whole from 10; pp or % from 1, three places
    # (two where the third is 0); the unit and places chosen on the rounded figure; a sign, a true minus, none at 0.
    written = [
        (0.25, " pp", "+25 bp"), (-0.03, " pp", "−3.0 bp"), (0.0996, " pp", "+10 bp"), (0.996, " pp", "+0.996 pp"),
        (0.9996, " pp", "+1.00 pp"), (1.375, " pp", "+1.375 pp"), (-1.2, " pp", "−1.20 pp"), (1.2, "%", "+1.20%"),
        (0.0345, "%", "+3.5 bp"), (-0.0004, "%", "0.0 bp"), (123.4565, "%", "+123.457%"),
    ]
    got = [hover._hundredths(value, unit) for value, unit, _text in written]
    check("changes written in bp, pp and % (decision 129)", got == [text for _value, _unit, text in written],
          [(text, mine) for (_value, _unit, text), mine in zip(written, got) if text != mine])
    # Rounding on the decimal digits, half away from zero (decision 130), where Python's own goes by the binary value.
    halves = [hover.rounded(-1.235, 2), hover.rounded(1.235, 2), hover.rounded(0.125, 2), hover.rounded(4.25 - 3.015, 2),
              hover.rounded(2.675, 2), hover.rounded(-0.004, 2)]
    check("rounded half away from zero on the decimal digits: -1.24, 1.24, 0.13, 1.24, 2.68, 0.0",
          halves == [-1.24, 1.24, 0.13, 1.24, 2.68, 0.0] and str(halves[-1]) == "0.0", halves)
    check("a value through its own formatter, half away from zero: 4.1255 is 4.126%, 2.675 to two places 2.68 (Python alone: 4.125%, 2.67)",
          format_yield(hover.for_writing(4.1255)) == "4.126%" and f"{hover.for_writing(2.675):.2f}" == "2.68"
          and format_yield(4.1255) == "4.125%" and f"{2.675:.2f}" == "2.67",
          (format_yield(hover.for_writing(4.1255)), f"{hover.for_writing(2.675):.2f}"))

    # A dense line: four points kept to a pixel's column, its first, last, highest and lowest.
    xs = np.array([10.0, 10.2, 10.4, 10.5, 10.6, 10.9, 11.1, 11.5])
    ys = np.array([5.0, 1.0, 7.0, 3.0, 9.0, 4.0, 2.0, 2.5])
    check("a dense line: per column of pixels its first, last, highest and lowest kept",
          hover._decimated(xs, ys).tolist() == [0, 1, 4, 5, 6, 7], hover._decimated(xs, ys).tolist())

    # The timing, on the controller alone, with a clock of its own.
    clock: list[tuple[float, Callable[[], None]]] = []
    now = [0.0]
    events: list[str] = []
    controller = hover.Controller(
        lambda ms, callback: clock.append((now[0] + ms, callback)) or (len(clock) - 1),
        lambda handle: clock.__setitem__(handle, (float("inf"), lambda: None)),
        lambda found, _x, _y: events.append(f"show {found}"),
        lambda: events.append("hide"),
    )

    def advance(ms: float) -> None:
        now[0] += ms
        for index, (due, callback) in enumerate(list(clock)):
            if due <= now[0]:
                clock[index] = (float("inf"), lambda: None)
                callback()

    controller.moved("a", 0, 0)
    advance(400)
    shown_early = list(events)
    controller.moved("b", 0, 0)  # moving along the line, still on it
    advance(150)
    check("controller: nothing at 0.4 s; at 0.5 s what the pointer is on then", shown_early == [] and events == ["show b"], events)
    controller.moved(None, 0, 0)
    advance(1900)
    controller.moved("c", 0, 0)
    advance(2500)
    check("controller: off the line under 2 s and back: kept, and follows", events == ["show b", "show c"], events)
    controller.moved(None, 0, 0)
    advance(1999)
    still = list(events)
    advance(2)
    check("controller: gone 2 s after leaving every line", still == ["show b", "show c"] and events[-1] == "hide", events)
    controller.moved("d", 0, 0)
    controller.moved(None, 0, 0)
    advance(600)
    check("controller: off the line before 0.5 s: nothing shown", events[-1] == "hide", events)

    # The window: a chart's lines read with each drawing; the read-out shown, followed and hidden.
    with window(f"-u {FOUR} --y:1m,3m,1,3,10,30,r30 --no-label -s:2020 {END}") as w:
        app = w.app
        box, projections = app.flag_boxes["hover"], app.flag_boxes["projections"]

        def block(widget):
            """The control column's block a control sits in (each row of a block is a frame of its own)."""
            while widget is not None and widget.winfo_class() != "TLabelframe":
                widget = widget.master
            return widget

        check("the box: Hover read-out, ticked", str(box.cget("text")) == "Hover read-out" and app.flag_vars["hover"].get(), str(box.cget("text")))
        check("in the block of Projections to today", block(box) is not None and block(box) is block(projections),
              (str(block(box)), str(block(projections))))
        check("on by default: not on the command line", not any("hover" in token for token in w.command_tokens()), w.command_tokens())
        figure_us, drawn = app.figures["us"]
        chart = app.hover_lines["us"]
        data = export.chart_data(figure_us, drawn.for_nation("us"), "us")
        names = list(dict.fromkeys(curve.name for curve in chart.curves))
        check("every curve Export chart writes has its lines read, and no other", names == list(data.names), (names, data.names))
        origin, per_day = chart.days_to_x
        worst = max(float(np.max(np.abs(origin + run.day * per_day - run.x))) for curve in chart.curves for run in curve.runs)
        check("every point on a whole day (the page's x from its day)", worst < 0.01, worst)

        # A point on the 10-year yield with no other line within 12 px, read where its line runs (and checked
        # against the exported value of that day).
        ten = next(curve for curve in chart.curves if curve.name == "10-Year Yield")
        run = max(ten.runs, key=lambda each: len(each.x))
        others = [dataclasses.replace(chart, curves=(curve,)) for curve in chart.curves if curve.name != ten.name]
        found = None
        for k in range(len(run.x) // 2, len(run.x)):
            x, y = float(run.x[k]), float(run.y[k])
            if all(other.reading(x, y, 12) is None for other in others):
                found = chart.reading(x, y, 3)
                break
        day = pd.Timestamp(hover.date_text(int(run.day[k])))
        exported = data.values[data.dates.index(day)][data.names.index("10-Year Yield")]
        check("a yield read: its value as the end label writes it, the exported value that day",
              found is not None and found.each[0].value == format_yield(exported) and found.each[0].when == hover.date_text(int(run.day[k])),
              (found, exported))
        # Its change (batch 44): from the exported value before it, with that one's date.
        column, row = data.names.index("10-Year Yield"), data.dates.index(day)
        earlier = next(i for i in range(row - 1, -1, -1) if data.values[i][column] is not None and not pd.isna(data.values[i][column]))
        before = data.values[earlier][column]
        figures = "no change" if before == exported else hover._hundredths(exported - before, " pp")
        expected_change = f"{figures} from {data.dates[earlier]:%Y-%m-%d}"
        check("a yield read: its change from the exported value before it, with that one's date",
              found is not None and found.each[0].change == expected_change, (found.each[0].change if found else None, expected_change))
        debt = next(curve for curve in chart.curves if curve.name.startswith("Aggregate"))
        run_debt = max(debt.runs, key=lambda each: len(each.x))
        middle = len(run_debt.x) // 2
        flat_x = (float(run_debt.x[middle]) + float(run_debt.x[middle + 1])) / 2
        found_debt = chart.reading(flat_x, float(run_debt.y[middle]), 3)
        observed = hover.date_text(int(run_debt.day[middle]))
        nearest_debt = found_debt.each[0] if found_debt is not None else None
        # With Daily values (on by default, batch 42.2) the debt is filled in: read day by day on its line, a
        # weekend among its days (the frame's rows are the yields' business days), no observation's date.
        weekend = any(pd.Timestamp(hover.date_text(int(day))).dayofweek >= 5 for each in debt.runs for day in each.day)
        check("the debt, filled in: not steps, read on the day under the pointer, weekends among its days",
              nearest_debt is not None and nearest_debt.name == debt.name and not debt.steps and "(observed" not in nearest_debt.when
              and weekend, (found_debt, observed, debt.steps, weekend))

        # The window itself: the pointer on the 10-year yield's point, at the scale the chart is shown.
        scale, left, top = app.placement["us"]

        def pointer(ix: float, iy: float) -> types.SimpleNamespace:
            return types.SimpleNamespace(x=left + ix * scale, y=top + iy * scale)

        on_line = pointer(found.each[0].x, found.each[0].y)
        # What the chart reads where the window puts that pointer (Tk's canvas coordinates are whole pixels, so a
        # hair left of the point, and the line reads the observation on or before the day there, batch 44).
        at_pointer = chart.reading(*app._image_point("us", on_line), hover.reach_in_image(scale))
        app._hovered("us", on_line)
        _pump_for(w, 0.3)
        early = _hover_texts(app)
        _pump_for(w, 0.4)
        check("the window: nothing at 0.3 s, the read-out at 0.7 s, the 10-year's at the pointer",
              early == [] and at_pointer is not None and at_pointer.each[0].name == "10-Year Yield" and _hover_texts(app) == list(at_pointer.lines),
              (early, _hover_texts(app)))
        canvas = app.canvases["us"]
        kinds = sorted(canvas.type(item) for item in canvas.find_withtag(gui._HOVER_TAG))
        check("a box, the line's name, its value and its change (batch 44), a ring on the point read",
              kinds == ["oval", "rectangle", "text", "text", "text"] and found.each[0].change is not None, kinds)
        name_item = next(item for item in canvas.find_withtag(gui._HOVER_TAG) if canvas.type(item) == "text")
        check("the name in the line's colour", canvas.itemcget(name_item, "fill") == found.each[0].color,
              (canvas.itemcget(name_item, "fill"), found.each[0].color))
        # Two lines read (11.6): each name in its colour and its value under it, in order down the box; a ring each;
        # the box bordered in the first's colour.
        two = hover.Readings((found.each[0], found_debt.each[0]))
        app._show_reading(two, on_line.x, on_line.y)
        items = canvas.find_withtag(gui._HOVER_TAG)
        texts = [item for item in items if canvas.type(item) == "text"]
        tops = [canvas.coords(item)[1] for item in texts]
        rectangle = next(item for item in items if canvas.type(item) == "rectangle")
        frame, extents = canvas.coords(rectangle), [canvas.bbox(item) for item in texts]
        # Each text inside the box and wholly above the next.
        laid_out = all(frame[0] <= x0 and x1 <= frame[2] and frame[1] <= y0 and y1 <= frame[3] for x0, y0, x1, y1 in extents) and all(
            upper[3] <= lower[1] for upper, lower in zip(extents, extents[1:]))
        check("two lines read: both in the box, in order down it, each name in its colour, a ring each, the border the first's",
              _hover_texts(app) == list(two.lines) and tops == sorted(tops) and laid_out
              and [canvas.itemcget(item, "fill") for item in texts] == [color for one in two.each for _text, color in one.shown]
              and [color for one in two.each for _text, color in one.shown].count(hover.BOX_TEXT) == len(two.lines) - 2
              and sorted(canvas.itemcget(item, "outline") for item in items if canvas.type(item) == "oval") == sorted(one.color for one in two.each)
              and canvas.itemcget(rectangle, "outline") == two.each[0].color,
              (_hover_texts(app), tops))
        app._hide_reading()
        # 2 screen px off the line: still caught at any scale; then well off every line.
        app._hovered("us", types.SimpleNamespace(x=on_line.x, y=on_line.y + 2))
        w.pump()
        check("2 screen px off the line: still read", _hover_texts(app) != [], _hover_texts(app))
        empty = pointer(chart.box[0] + 3, chart.box[1] + 3)  # the axes' top left corner: no line there
        check("the axes' corner reads no line", chart.reading(chart.box[0] + 3, chart.box[1] + 3, 3 / scale) is None)
        app._hovered("us", empty)
        _pump_for(w, 1.5)
        kept = _hover_texts(app)
        _pump_for(w, 0.8)
        check("off every line: kept at 1.5 s, gone by 2.3 s", kept != [] and _hover_texts(app) == [], (kept, _hover_texts(app)))
        app._hovered("us", on_line)
        _pump_for(w, 0.7)
        shown = _hover_texts(app)
        app._drag_start("us", on_line, "zoom")
        gone = _hover_texts(app)
        app._drag_end("us", on_line)  # a click, not a drag: nothing zoomed
        w.settle()
        check("a press of the button: the read-out goes at once", shown != [] and gone == [], (shown, gone))

        # The box: unticked, the read-out goes and nothing is drawn again; the address and the remembered settings follow.
        count = drawings(w)
        png = app.pngs["us"]
        app._hovered("us", on_line)
        _pump_for(w, 0.7)
        w.tick("hover", False)
        w.settle()
        check("unticked: the read-out gone, no drawing, the chart the same", _hover_texts(app) == [] and drawings(w) == count and app.pngs["us"] == png,
              (_hover_texts(app), drawings(w), count))
        check("unticked: --no-hover written, which draws the same", "--no-hover" in w.command_tokens() and w.written_draws_the_same(("us",)),
              w.command_tokens())
        app._hovered("us", on_line)
        _pump_for(w, 0.7)
        check("unticked: the pointer on a line shows nothing", _hover_texts(app) == [], _hover_texts(app))
        app._remember()
        state, _note, _path = frontend.load_state()
        check("unticked: remembered so", state.get("flags", {}).get("hover") is False, state.get("flags", {}).get("hover"))
        w.tick("hover", True)
        w.settle()
        app._hovered("us", on_line)
        _pump_for(w, 0.7)
        check("ticked again: shown again, still no drawing", _hover_texts(app) != [] and drawings(w) == count, (_hover_texts(app), drawings(w)))

    # The switch: --no-hover, at least "--ho"; "--h" stays argparse's --help.
    spelled = {token: cli.match_token(token) for token in ("--ho", "--hover", "--no-ho", "--no-hover")}
    check("--ho and --hover turn it on, --no-ho and --no-hover off",
          [(option.name, value) for option, value in spelled.values()] == [("hover", True), ("hover", True), ("hover", False), ("hover", False)],
          spelled)
    check("--h is not the read-out", cli.match_token("--h") is None)
    check("--no-hover: PlotConfig.hover off, the same chart", not cli.parse_args(["--no-hover"]).hover
          and cli.parse_args(["--no-hover"]).same_chart(cli.parse_args([])))

    # The plain matplotlib windows (--no-gui): matplotlib's own mouse events and timers, on a Tk canvas here.
    root = new_root()
    try:
        figure, ax = _made_up_chart()
        canvas = FigureCanvasTkAgg(figure, master=root)
        canvas.get_tk_widget().pack()
        hover.attach(figure)
        canvas.draw()
        root.update()
        plain = figure._hover_window
        x, y = _image_point(figure, ax, "2020-02-15 12:00", 1.0)
        height = figure.bbox.height
        canvas.callbacks.process("motion_notify_event", MouseEvent("motion_notify_event", canvas, x, height - y))
        began = time.monotonic()
        while time.monotonic() - began < 0.7:
            root.update()
            time.sleep(0.01)
        shown_texts = [text.get_text() for text in plain.texts if text.get_visible()]
        check("a plain window: the read-out after 0.5 s, the name in the line's colour", plain.box.get_visible()
              and shown_texts == ["Steps", "1.00  2020-02-15 (observed 2020-01-01)"]
              and to_hex(plain.texts[0].get_color()) == to_hex(plain.rings[0].get_markeredgecolor()), shown_texts)
        # Between the step and its twin, nearer the step, both in reach (11.6): both read, the nearer first, down the box.
        # The twin is 3 px above at 100 dpi, 3.75 at this window's 125 (Windows at 125 %, once the window has made the
        # process DPI-aware), and a MouseEvent's coordinates are whole pixels: so the gap is measured here and the
        # pointer put 0.4 of it above the step, as the window's own checks put it, with the event's x, y and button.
        gap = y - _image_point(figure, ax, "2020-02-15 12:00", float(ax.lines[1].get_ydata()[0]))[1]
        plain._moved(types.SimpleNamespace(x=x, y=height - y + 0.4 * gap, button=None))
        root.update()
        shown = [text for text in plain.texts if text.get_visible()]
        renderer = canvas.get_renderer()
        extents = [text.get_window_extent(renderer) for text in shown]
        frame = plain.box.get_window_extent(renderer)
        # Each text inside the box and above the next (display y upwards), none a hidden text's one-pixel measure.
        laid_out = all(extent.height > 5 and frame.x0 <= extent.x0 and extent.x1 <= frame.x1 and frame.y0 <= extent.y0
                       and extent.y1 <= frame.y1 for extent in extents) and all(
            upper.y0 >= lower.y1 - 0.01 for upper, lower in zip(extents, extents[1:]))
        check("a plain window: two lines in reach, both in the box, the nearer first, each name in its line's colour, a ring each",
              [text.get_text() for text in shown[::2]] == ["Steps", "Twin"] and len(shown) == 4 and laid_out
              and [ring.get_visible() for ring in plain.rings] == [True, True]
              and [to_hex(text.get_color()) for text in shown[::2]] == [to_hex(ring.get_markeredgecolor()) for ring in plain.rings],
              [text.get_text() for text in shown])
        plain._moved(types.SimpleNamespace(x=x, y=height - y - 2, button=None))
        root.update()
        check("a plain window: back to one line, the other's texts and ring hidden",
              [text.get_text() for text in plain.texts if text.get_visible()][::2] == ["Steps"]
              and [ring.get_visible() for ring in plain.rings] == [True, False],
              [text.get_text() for text in plain.texts if text.get_visible()])
        canvas.callbacks.process("motion_notify_event", MouseEvent("motion_notify_event", canvas, lines.box[0] + 3, height - lines.box[1] - 3))
        began = time.monotonic()
        while time.monotonic() - began < 2.3:
            root.update()
            time.sleep(0.01)
        check("a plain window: gone 2 s after leaving the lines", not plain.box.get_visible()
              and not any(artist.get_visible() for artist in (*plain.texts, *plain.rings)))
    finally:
        root.destroy()
    # Its text and ring are drawn only over the window's picture: a chart saved from such a window is the same.
    attached, _ax = _made_up_chart()
    hover.attach(attached)
    attached.canvas.draw()
    attached._hover_window._show(lines.reading(*_image_point(attached, _ax, "2020-02-15 12:00", 1.0), 3), 100, 100)
    saved, clean = io.BytesIO(), io.BytesIO()
    attached.savefig(saved, format="png", dpi=attached.dpi)
    _made_up_chart()[0].savefig(clean, format="png", dpi=100)
    check("a plain window's chart saved with the read-out shown: the same bytes", saved.getvalue() == clean.getvalue())


def wheel_over(w: Window, widget: tk.Misc, notches: float, x: float | None = None, y: float | None = None, state: int = 0) -> None:
    """The wheel turned ``notches`` over ``widget`` (at x, y in it, else its middle), as Windows sends it: 120 a notch, positive away.

    ``state``: the keys held, as Tk's mask (``CTRL``, ``SHIFT``).
    """
    w.root.update()
    x = widget.winfo_width() / 2 if x is None else x
    y = widget.winfo_height() / 2 if y is None else y
    widget.event_generate(
        "<MouseWheel>", delta=round(notches * 120), x=round(x), y=round(y), state=state,
        rootx=widget.winfo_rootx() + round(x), rooty=widget.winfo_rooty() + round(y),
    )
    w.root.update()


# Tk's masks of the keys held with the wheel (batch 52.4: Ctrl and the wheel zoom a chart, Shift and the wheel scroll it sideways).
SHIFT, CTRL = 0x0001, 0x0004


def wheel_stopped(w: Window) -> None:
    """Wait out the pause after the last notch, then the drawing the zoom asks for."""
    began = time.monotonic()
    while w.app._wheel is not None and time.monotonic() - began < 5:
        w.root.update()
        time.sleep(0.02)
    w.settle()


def dragged(w: Window, widget: tk.Misc, button: int, x: float, y: float, across: int, down: int, steps: int = 3, let_go: bool = True) -> None:
    """``button`` pressed over ``widget`` at x, y in it, the pointer moved ``across`` and ``down`` on the screen, and let go there."""
    x, y = round(x), round(y)
    from_x, from_y = widget.winfo_rootx() + x, widget.winfo_rooty() + y
    held = {1: 0x0100, 2: 0x0200, 3: 0x0400}[button]
    widget.event_generate(f"<ButtonPress-{button}>", x=x, y=y, rootx=from_x, rooty=from_y)
    for step in range(1, steps + 1):
        dx, dy = round(across * step / steps), round(down * step / steps)
        widget.event_generate("<Motion>", x=x + dx, y=y + dy, rootx=from_x + dx, rooty=from_y + dy, state=held)
        w.root.update()
    if let_go:
        widget.event_generate(f"<ButtonRelease-{button}>", x=x + across, y=y + down, rootx=from_x + across, rooty=from_y + down, state=held)
        w.root.update()


def on_chart(w: Window, key: str, across: float, down: float) -> tuple[float, float]:
    """A place on ``key``'s canvas by shares of its axes: 0.5, 0.5 their middle, a share under 0 or over 1 off them."""
    canvas, (scale, left, top), box = w.app.canvases[key], w.app.placement[key], w.app.geometry[key].box
    return (left + (box[0] + (box[2] - box[0]) * across) * scale - canvas.canvasx(0), top + (box[1] + (box[3] - box[1]) * down) * scale - canvas.canvasy(0))


def turned_off_axes(w: Window, widget: tk.Misc, notches: int, x: float | None = None, y: float | None = None) -> None:
    """Ctrl and the wheel over ``widget``, notch by notch, and the wait until all is laid out again."""
    for _ in range(abs(notches)):
        wheel_over(w, widget, 1 if notches > 0 else -1, x, y, state=CTRL)
    w.until(lambda: w.app.window_zoom._after is None and w.app._zoomed_after is None and not w.app._resize_after_ids)
    w.pump(5)


def looks(w: Window) -> dict[str, object]:
    """Every widget's font as drawn and wrap, the tables of Tk's fonts, and the window's size: what is the same again at the usual size."""
    found: dict[str, object] = {"size": (w.root.winfo_width(), w.root.winfo_height()), "column": w.app._current_column_width()}
    for name in ("TkDefaultFont", "TkTextFont", "TkFixedFont", "TkHeadingFont", w.app._italic_font.name):
        found[name] = tkfont.nametofont(name).actual("size")
    for widget in all_widgets(w.app.column):
        for option in ("font", "wraplength"):
            try:
                written = str(widget.cget(option))
            except tk.TclError:
                continue
            found[f"{widget} {option}"] = tuple(sorted(tkfont.Font(font=written).actual().items())) if option == "font" and written else written
    return found


def check_window_zoom(check: Check) -> None:
    """Batch 59.1: Ctrl and the wheel off a chart's axes make everything in the window larger or smaller, its frame with it, as a browser's zoom does."""
    with window(f"-c --commodities:gold --fx --debt --yield -s:2015 {END}", size=placed("1100x760")) as w:
        app, root = w.app, w.root
        app.notebook.select(app.tabs["cdn"])
        w.pump()
        usual, fields, drawn = looks(w), view_fields(w), dict(app.pngs)
        header = app.version_label
        place = (header.winfo_rootx() + 20, header.winfo_rooty() + 5)
        offset = (place[0] - root.winfo_rootx(), place[1] - root.winfo_rooty())
        logs = tkfont.Font(font=app.log.cget("font")).metrics("linespace")
        tab_px, scrolled = app.tab_rows.labels["cdn"].winfo_height(), app._scroll.get()
        turned_off_axes(w, header, 3, 20, 5)
        factor = app.window_zoom.factor
        size = (root.winfo_width(), root.winfo_height())
        check("three notches over the column: everything 1.1 times as large each", abs(factor - 1.1 ** 3) < 0.001 and app.status.get() == f"Everything in the window at {factor:.0%} of its usual size.",
              (factor, app.status.get()))
        check("the window with it, in both ways alike", all(abs(now / before - factor) < 0.01 for now, before in zip(size, usual["size"])), (size, usual["size"]))
        check("... about the pointer: what was under it is", all(abs(corner + part * factor - at) <= 3 for corner, part, at in zip((root.winfo_rootx(), root.winfo_rooty()), offset, place)),
              ((root.winfo_rootx(), root.winfo_rooty()), offset, place))
        check("the column's handle as far along", abs(app._current_column_width() / usual["column"] - factor) < 0.03, (app._current_column_width(), usual["column"]))
        check("the log's type, written out in the program, too", abs(tkfont.Font(font=app.log.cget("font")).metrics("linespace") / logs - factor) < 0.12)
        check("... the commodities' italics", abs(app._italic_font.metrics("linespace") / tkfont.nametofont("TkDefaultFont").metrics("linespace") - 1.0) < 0.08)
        check("... and the tabs' rows, laid out again", app.tab_rows.labels["cdn"].winfo_height() > tab_px * 1.2, (tab_px, app.tab_rows.labels["cdn"].winfo_height()))
        check("no date, no chart and no scroll changed", view_fields(w) == fields and app.pngs == drawn and not app.rendering and (app._scroll.get()[0] == scrolled[0]))
        canvas, scale = app.canvases["cdn"], app.placement["cdn"][0]
        check("the chart fills its tab still", abs(scale - min(canvas.winfo_width() / app.images["cdn"].width, canvas.winfo_height() / app.images["cdn"].height)) < 0.01)
        check("with everything larger, the tab in front alone holds its picture", set(app.photos) == {"cdn"}, set(app.photos))
        app.notebook.select(app.tabs["xau"])
        w.until(lambda: set(app.photos) == {"xau"})
        check("... another's made as it is shown, the first let go", set(app.photos) == {"xau"} and "xau" in app.placement, set(app.photos))
        app.notebook.select(app.tabs["cdn"])
        w.until(lambda: "cdn" in app.photos)

        # What is opened now: at the size of everything.
        app.info_marks["log"].event_generate("<Button-1>") if "log" in app.info_marks else app.info_marks["gdp"].event_generate("<Button-1>")
        w.pump()
        wraps = [int(str(each.cget("wraplength"))) for each in all_widgets(app.info_panel) if isinstance(each, ttk.Label)]
        check("an ⓘ's panel opened now wraps its text so much wider", wraps and set(wraps) == {round(gui._INFO_WRAP_PX * factor)}, wraps)
        app._close_info()
        app._show_topic("settings")
        w.pump()
        topic, text = app.topic_windows["settings"], app.topic_texts["settings"]
        check("a help window opens so much larger, its headings' type too", abs(topic.winfo_width() / gui._TOPIC_SIZE_PX[0] - factor) < 0.01
              and abs(tkfont.Font(font=text.tag_cget("h1", "font")).metrics("linespace") / tkfont.Font(font=(tkfont.nametofont("TkTextFont").actual("family"), app.window_zoom.fonts["TkTextFont"][0] + 5, "bold")).metrics("linespace") - factor) < 0.1)
        app._open_settings()
        w.pump()
        shown = app.settings_window
        check("Settings too", abs(shown.window.winfo_width() / gui_settings.SIZE_PX[0] - factor) < 0.01)
        shown.canvas.yview_moveto(0.0)
        before = shown.canvas.yview()
        turned_off_axes(w, shown.panel, -1, 40, 40)
        check("Ctrl and the wheel over it: smaller, nothing scrolled", shown.canvas.yview()[0] == before[0] and abs(app.window_zoom.factor - 1.1 ** 2) < 0.001, (before, shown.canvas.yview()))
        box = next(row for row in shown.rows.values() if row._words)
        chosen = box.text.get()
        wheel_over(w, box.entry, -1, state=CTRL)
        turned_off_axes(w, box.entry, 1)
        check("... nor over one of its lists, nothing chosen in it", box.text.get() == chosen and shown.canvas.yview()[0] == before[0])
        shown.close()
        topic.destroy()

        front = app._current_tab_key()
        turned_off_axes(w, app.tab_rows.labels["xau"], 1)
        check("over the tabs: larger, no other tab", app._current_tab_key() == front and app.window_zoom.factor > 1.2, (app._current_tab_key(), app.window_zoom.factor))
        check("Ctrl and 0 bound in every window", "<Control-Key-0>" in root.bind_all())
        app.window_zoom.to(1.0)  # what it does: a made key press goes to the window that has the keyboard
        w.until(lambda: app._zoomed_after is None and not app._resize_after_ids)
        w.pump(5)
        now = looks(w)
        wrong = {name: (value, now.get(name)) for name, value in usual.items() if now.get(name) != value and name not in ("size", "column")}
        check("Ctrl and 0: every font and every width of text as at first", app.window_zoom.factor == 1.0 and not wrong, dict(list(wrong.items())[:4]))
        check("... the window and its column within a few pixels", all(abs(a - b) <= 6 for a, b in zip((*now["size"], now["column"]), (*usual["size"], usual["column"]))), (now["size"], usual["size"], now["column"], usual["column"]))
        check("... and the tabs behind have their pictures again", set(app.photos) == set(app.images), (set(app.photos), set(app.images)))

        # The ends.
        turned_off_axes(w, header, -30, 20, 5)
        small = (root.winfo_width(), root.winfo_height())
        check("thirty notches out: it stops at the smallest window", small[0] >= window_zoom.LEAST_PX[0] - 2 and small[1] >= window_zoom.LEAST_PX[1] - 2
              and (small[0] <= window_zoom.LEAST_PX[0] + 4 or small[1] <= window_zoom.LEAST_PX[1] + 4), small)
        turned_off_axes(w, header, 1, 20, 5)
        check("... and grows again from there", root.winfo_width() > small[0] * 1.05, (small, root.winfo_width()))
    check("the largest: four times, or 16,000 pixels a side", window_zoom.held(3.9, 9.0, (2000, 1000)) == 4.0 and abs(window_zoom.held(3.0, 9.0, (12000, 1000)) - 4.0) < 1e-9
          and abs(window_zoom.held(1.0, 3.0, (8000, 1000)) - 2.0) < 1e-9)


def check_window_drag(check: Check) -> None:
    """Batch 59.1: a right or middle drag off a chart's axes moves the window as its title bar does; over them both gestures stay the chart's, at any size of the chart."""
    with window(f"-c --debt --yield -s:2015 {END}", size=placed("1300x820")) as w:
        app, root, key = w.app, w.root, "cdn"
        canvas = app.canvases[key]

        def corner() -> tuple[int, int]:
            w.pump(5)
            return root.winfo_x(), root.winfo_y()

        fields, began = view_fields(w), corner()
        dragged(w, app.version_label, 3, 10, 5, 60, 40)
        check("a right drag over the column: the window goes with the pointer", corner() == (began[0] + 60, began[1] + 40), (began, corner()))
        dragged(w, canvas, 2, *on_chart(w, key, 0.5, -0.06), -60, -40)
        check("a middle drag over the chart's title: the window again", corner() == began and view_fields(w) == fields, (began, corner()))
        dragged(w, canvas, 3, *on_chart(w, key, 0.5, -0.06), 2, 1)
        check("a press that hardly moves: nothing", corner() == began and view_fields(w) == fields)
        dragged(w, canvas, 3, *on_chart(w, key, 0.5, 0.5), 120, 0)
        w.settle()
        check("a right drag over the axes: the chart's dates, the window where it was", corner() == began and view_fields(w)[0] != fields[0], (fields, view_fields(w)))
        before = view_fields(w)
        wheel_over(w, canvas, 1, *on_chart(w, key, 0.5, 0.5), state=CTRL)
        check("Ctrl and the wheel over the axes: the dates'", app._wheel is not None and app.window_zoom._after is None)
        wheel_stopped(w)
        check("... the window as it was", app.window_zoom.factor == 1.0 and view_fields(w) != before)
        before = view_fields(w)
        turned_off_axes(w, canvas, 1, *on_chart(w, key, -0.05, 0.5))
        check("over the figures beside the axes: everything larger", app._wheel is None and abs(app.window_zoom.factor - 1.1) < 0.001 and view_fields(w) == before, app.window_zoom.factor)

        # A click still settles a limit box blanked by typing, whatever the button (decision 47).
        app.payload_vars["cdn:max"].set("9")
        app._blanked.add("cdn:max")
        dragged(w, app.version_label, 3, 10, 5, 0, 0)
        check("a right click settles a limit box blanked by typing, as a left one does", "cdn:max" not in app._blanked)
        app.payload_vars["cdn:max"].set("")
        w.settle()

        # A middle drag begun on a field moves the window: nothing is pasted into the field as the button is let go.
        line = next(each for each in all_widgets(root) if isinstance(each, ttk.Entry) and str(each.cget("textvariable")) == str(app.command))
        line.selection_range(0, "end")
        before, began = app.value_entries["start"].get(), corner()
        dragged(w, app.value_entries["start"], 2, 10, 5, 30, 20)
        check("a middle drag begun on a field moves the window and pastes nothing", app.value_entries["start"].get() == before and corner() == (began[0] + 30, began[1] + 20), (before, app.value_entries["start"].get(), began, corner()))
        dragged(w, app.version_label, 2, 10, 5, -30, -20)

        # The chart at Actual size: as many times its pixels as everything is larger, and known where it is scrolled to.
        app.zoom.set("actual")
        app._refresh_all_views()
        w.pump()
        width = app.images[key].width
        check("Actual size: so many times its own pixels", abs(app.photos[key].width() / width - app.window_zoom.factor) < 0.001, (app.photos[key].width(), width))
        turned_off_axes(w, app.version_label, -1, 10, 5)
        check("... at the usual size pixel for pixel", app.photos[key].width() == width and app.placement[key] == (1.0, 0, 0), (app.photos[key].width(), app.placement[key]))
        canvas.xview_moveto(0.4)
        canvas.yview_moveto(0.4)
        w.pump()
        box, spot = app.geometry[key].box, (canvas.winfo_width() // 2, canvas.winfo_height() // 2)
        at = app._image_point(key, _Event(*spot))
        check("... scrolled: over the axes where they are now", canvas.canvasy(0) > box[1] and box[0] < at[0] < box[2] and box[1] < at[1] < box[3] and app._over_axes(key, _Event(*spot))
              and not app._over_axes(key, _Event(spot[0], box[1] - canvas.canvasy(0) - 5)), (spot, at, box))
        scrolled = canvas.yview()
        wheel_over(w, canvas, -1, *spot)
        check("... the plain wheel scrolls it, as before", canvas.yview() != scrolled and app.window_zoom.factor == 1.0)
        app.zoom.set("fit")
        app._refresh_all_views()

        # A maximized window dragged comes down to its own size, the pointer as far across it.
        size = (root.winfo_width(), root.winfo_height())
        root.state("zoomed")
        w.until(lambda: root.winfo_width() > size[0] + 50)
        wide = root.winfo_width()
        app.window_zoom.to(1.0)
        w.pump()
        check("Ctrl and 0 at the usual size leaves a maximized window maximized", root.state() == "zoomed" and root.winfo_width() == wide, (root.state(), root.winfo_width(), wide))
        dragged(w, app.version_label, 3, 10, 5, 30, 30)
        w.until(lambda: root.state() == "normal")
        check("a maximized window dragged: its own size again, under the pointer", root.state() == "normal" and wide > size[0] and abs(root.winfo_width() - size[0]) <= 4, (size, wide, root.winfo_width()))


def check_window_awaited(check: Check) -> None:
    """Batch 59.1: while a chart is being drawn, however long, the wheel and the drags over the axes in sight are still the chart's, and add to those before."""
    gate, real_build = threading.Event(), gui.build_figure

    def held(country, dated):
        while not gate.wait(0.05):
            http.stop_if_left_behind()
        return real_build(country, dated)

    gate.set()
    gui.build_figure = held
    try:
        with window("-c -u --debt --yield -s:2010 --e:2020-01-01 --no-cur", size=placed("1300x1300")) as w:
            app, root, key = w.app, w.root, "cdn"
            app.notebook.select(app.tabs[key])
            w.pump()
            canvas, geometry, config = app.canvases[key], app.geometry[key], app._shown_for(key)
            scale = app.placement[key][0]
            place = (root.winfo_x(), root.winfo_y())
            gate.clear()
            dragged(w, canvas, 3, *on_chart(w, key, 0.4, 0.5), 60, 0)
            once = frontend.pan_updates(geometry, config, 60 / scale, 0)
            check("a pan: asked for, the drawing under way", app.rendering and (w.text("start"), w.text("end")) == (once["start"], once["end"]), view_fields(w))
            check("... its picture left where the pan put it", app.moved.get(key) == (60.0, 0.0), app.moved)
            dragged(w, canvas, 3, *on_chart(w, key, 0.4, 0.5), 60, 30)
            twice = frontend.pan_updates(geometry, config, 120 / scale, 30 / scale)
            days = [abs((pd.Timestamp(w.text(name)) - pd.Timestamp(twice[name])).days) for name in ("start", "end")]
            check("a second pan meanwhile adds to the first", max(days) <= 2 and app.moved.get(key) == (120.0, 30.0), (view_fields(w), twice))
            check("... its limits too", w.text("cdn:max") == twice["max"] and w.text("cdn:top") == twice["top"], (w.text("cdn:max"), twice.get("max")))
            dragged(w, canvas, 3, *on_chart(w, key, 0.4, 0.5), 0, 30)
            thrice = frontend.pan_updates(geometry, config, 120 / scale, 60 / scale)
            check("a third, downwards alone: the limits by both, the dates as they were", w.text("cdn:max") == thrice["max"] and max(
                abs((pd.Timestamp(w.text(name)) - pd.Timestamp(twice[name])).days) for name in ("start", "end")) <= 2, (w.text("cdn:max"), thrice["max"], twice["max"]))
            at = on_chart(w, key, 1.0, 0.5)
            check("over the axes where the picture shows them, past their own place", app._over_axes(key, _Event(at[0] + 100, at[1])) and app._over_axes(key, _Event(at[0] - 20, at[1]))
                  and not app._over_axes(key, _Event(at[0] + 140, at[1])))
            span = (pd.Timestamp(w.text("end")) - pd.Timestamp(w.text("start"))).days
            wheel_over(w, canvas, 1, *on_chart(w, key, 0.5, 0.5), state=CTRL)
            while app._wheel is not None:
                root.update()
                time.sleep(0.02)
            closer = (pd.Timestamp(w.text("end")) - pd.Timestamp(w.text("start"))).days
            check("a notch meanwhile: the span asked for so much shorter, not the one in sight", abs(closer / span - frontend.WHEEL_ZOOM_FACTOR) < 0.01 and app.rendering, (span, closer))
            check("the window moved by none of it, nor made larger", (root.winfo_x(), root.winfo_y()) == place and app.window_zoom.factor == 1.0)
            app.notebook.select(app.tabs["us"])
            w.until(lambda: app.placement["us"][0] > 0.01)  # shown for the first time: its picture is laid out for its size gui._RESIZE_DELAY_MS later
            before = view_fields(w)
            dragged(w, app.canvases["us"], 3, *on_chart(w, "us", 0.4, 0.5), 40, 0)
            moved = (pd.Timestamp(before[0]) - pd.Timestamp(w.text("start"))).days
            check("another tab's chart panned meanwhile: from the dates asked for", moved > 0 and abs(
                (pd.Timestamp(w.text("end")) - pd.Timestamp(w.text("start"))).days - closer) <= 2, (before, view_fields(w)))
            app.notebook.select(app.tabs[key])
            w.tick("per-capita", True)
            before = view_fields(w)
            dragged(w, canvas, 3, *on_chart(w, key, 0.4, 0.5), 30, 30)
            check("a chart of other measures asked for: a pan over the old one moves the dates alone", app.rendering and view_fields(w)[2:] == before[2:]
                  and w.text("start") != before[0] and not app._limits_hold(key, app._shown_for(key)), (before, view_fields(w)))
            gate.set()
            w.settle()
            check("drawn: the picture in its place, by the dates asked for", key not in app.moved and app._awaited(key) is app.geometry[key]
                  and app.drawn_config.start == pd.Timestamp(w.text("start")), (app.moved, app.drawn_config.start))

            def lies() -> tuple[float, ...]:
                return tuple(canvas.coords("chart"))

            place, before = lies(), view_fields(w)
            gate.clear()
            dragged(w, canvas, 3, *on_chart(w, key, 0.4, 0.5), 50, 0)
            off = lies()
            app._back()
            gate.set()
            w.settle()
            check("Back before a pan is drawn: the dates and the picture where they were", off[0] == place[0] + 50 and lies() == place and view_fields(w) == before and not app.moved,
                  (place, off, lies(), app.moved))
            gate.clear()
            dragged(w, canvas, 3, *on_chart(w, key, 0.4, 0.5), 50, 0, let_go=False)
            app._refresh_view(key)  # as a chart that comes during the drag does
            canvas.event_generate("<ButtonRelease-3>", x=round(on_chart(w, key, 0.4, 0.5)[0]) + 50, y=round(on_chart(w, key, 0.4, 0.5)[1]), state=0x0400)
            check("a chart that comes during a pan: the picture no farther off than the drag", abs(app.moved.get(key, (0, 0))[0] - 50) <= 1, app.moved)
            gate.set()
            w.settle()
            geometry = app.geometry[key]
            other = dataclasses.replace(geometry, left_ylim=(1.0, 2.0), right_ylim=(3.0, 4.0))
            check("limits awaited: of the axis they pin alone", frontend.pinned_since(geometry, other, ["cdn:top", "cdn:bottom"]) == dataclasses.replace(geometry, right_ylim=(3.0, 4.0))
                  and frontend.pinned_since(geometry, other, ["cdn:max"]) == dataclasses.replace(geometry, left_ylim=(1.0, 2.0)) and frontend.pinned_since(geometry, other, []) == geometry)
    finally:
        gate.set()
        gui.build_figure = real_build


def check_window_factor_kept(check: Check) -> None:
    """Batch 59.1: how large everything was made is kept with the window's size, whatever the "Remember my" boxes say, and put on again at the next start."""
    folder_root = str(temp_folders.make("verify_gui_b59"))
    appdata = os.environ["APPDATA"]
    os.environ["APPDATA"] = folder_root
    try:
        with window(f"-c -s:2015 {END}", size=placed("1400x700")) as w:
            app = w.app
            for box in app.remember:
                box.set(False)
            turned_off_axes(w, app.version_label, 2, 10, 5)
            size, column, line = (w.root.winfo_width(), w.root.winfo_height()), app._current_column_width(), app.log.winfo_reqheight()
            field = app.value_entries["cdn:max"].winfo_reqheight()
            fonts = {name: tkfont.nametofont(name).metrics("linespace") for name in ("TkDefaultFont", "TkTextFont")}
            app._remember()
            state = frontend.load_state()[0]
            narrowest = int(str(app.paned.panecget(app.column, "minsize")))
            w.sash(narrowest)
            for box in app.remember:  # the column's width goes by the box
                box.set(True)
            app._remember()
            narrow = frontend.load_state()[0]
            check("the column at its narrowest there: kept as at the usual size, less than the narrowest there", abs(narrow["column_width"] - narrowest / 1.21) <= 1, (narrow["column_width"], narrowest))
            turned_off_axes(w, app.version_label, -5, 10, 5)
            turned_off_axes(w, app.version_label, 5, 10, 5)
            check("... smaller and larger again: as narrow as it was set", abs(app._current_column_width() - narrowest) <= 2, (app._current_column_width(), narrowest))
        check("kept with the size, both boxes unticked", state.get(window_zoom.STATE_KEY) == 1.21 and state["geometry"].startswith(f"{size[0]}x{size[1]}+"), (state.get(window_zoom.STATE_KEY), state["geometry"]))
        payloads, flags, _parser = cli.parse_choices(f"-c -s:2015 {END}".split())
        choices, notes = frontend.starting_choices(cli.config_from_choices(payloads, flags), payloads, flags, state)
        root = new_root(state["geometry"])
        again = Window.__new__(Window)
        again.root, again.app = root, gui.RatesPlotApp(root, choices, notes, state, normal_geometry=state["geometry"])
        try:
            again.settle()
            again.until(lambda: again.app._zoomed_after is None)
            app = again.app
            check("the next window opens so: its size, its type and its column", app.window_zoom.factor == 1.21 and (root.winfo_width(), root.winfo_height()) == size
                  and {name: tkfont.nametofont(name).metrics("linespace") for name in fonts} == fonts and app.log.winfo_reqheight() == line and abs(app._current_column_width() - column) <= 3,
                  (app.window_zoom.factor, root.geometry(), size, app._current_column_width(), column))
            check("... a tab's controls, made when it is first shown, at that size too", app.value_entries["cdn:max"].winfo_reqheight() == field, (app.value_entries["cdn:max"].winfo_reqheight(), field))
            turned_off_axes(again, app.version_label, -2, 10, 5)
            check("... and goes back to the usual size", app.window_zoom.factor == 1.0 and tkfont.nametofont("TkDefaultFont").cget("size") == app.window_zoom.fonts["TkDefaultFont"][0])
        finally:
            again.close()
        root = new_root(state["geometry"])
        again = Window.__new__(Window)
        again.root, again.app = root, gui.RatesPlotApp(root, choices, notes, narrow, normal_geometry=state["geometry"])
        try:
            again.settle()
            again.until(lambda: again.app._zoomed_after is None)
            check("the narrow column too", abs(again.app._current_column_width() - narrowest) <= 2, (again.app._current_column_width(), narrowest))
        finally:
            again.close()
        kept = {"geometry": "1200x800+10+10", window_zoom.STATE_KEY: 1.5}
        found = [window_zoom.kept_factor(state, geometry) for state, geometry in (
            (kept, "1200x800+10+10"), (kept, "600x400+0+0"), (kept, "1000x667+0+0"), ({**kept, window_zoom.STATE_KEY: 0.6}, "600x400+0+0"),
            ({**kept, window_zoom.STATE_KEY: 9}, "1200x800+10+10"), ({**kept, window_zoom.STATE_KEY: True}, "1200x800+10+10"), ({}, "1200x800+10+10"), (kept, None), ({**kept, "geometry": "0x800+0+0"}, "1200x800+10+10"))]
        check("the factor for a window that had to shrink to fit another monitor: as much smaller, but not under 1", found == [1.5, 1.0, 1.25, 0.6, 1.0, 1.0, 1.0, 1.0, 1.0], found)
    finally:
        os.environ["APPDATA"] = appdata


def check_wheel(check: Check) -> None:
    """Batch 24.7: the wheel over each scrolling area (the column, the log, a chart's scroll bars) scrolls it alone; over a chart, with
    Ctrl, a zoom (batch 52.4); the plain wheel over a chart scrolls it where it is larger than its tab, Shift and the wheel sideways."""
    with window(f"-c -s:2001 {END}", size=placed("1728x640")) as w:
        app, key = w.app, "cdn"
        column = app._scroll
        column_canvas = next(slave for slave in column.master.grid_slaves() if isinstance(slave, tk.Canvas))  # under the top bar since 31.2
        check("a short window: the column's scroll bar shown", column.winfo_ismapped())
        # Another program's window over this one takes the wheel (winfo_containing says None): twice in full runs, 2026-12-27.
        w.root.attributes("-topmost", True)
        w.root.lift()
        w.until(lambda: w.root.winfo_containing(column_canvas.winfo_rootx() + column_canvas.winfo_width() // 2,
                                                column_canvas.winfo_rooty() + column_canvas.winfo_height() // 2) is not None)
        # The middle of the column's visible part: whichever control is there.
        top = column.get()
        wheel_over(w, column_canvas, -1)
        # The column's wheel asks winfo_containing what is under the pointer. This failed through 2026-11-05 02:30 to 03:05 local,
        # main as well, with the column reading (0.0, 0.328) rather than (0.0, 0.424), and has not failed since: the widget and the
        # fraction say what a failure met.
        middle = (column_canvas.winfo_rootx() + column_canvas.winfo_width() // 2, column_canvas.winfo_rooty() + column_canvas.winfo_height() // 2)
        check("over the column's controls, a notch towards you: the column scrolls down", column.get()[0] > top[0],
              (top, column.get(), "at", middle, "under the pointer:", w.root.winfo_containing(*middle)))
        wheel_over(w, column_canvas, 1)
        check("and away: back up", column.get() == top, column.get())

        # The log, at the column's foot, in view, filled past its height and shown at its end.
        column_canvas.yview_moveto(1.0)
        app.log.configure(state="normal")
        app.log.insert("end", "\n".join(f"line {n}" for n in range(200)))
        app.log.configure(state="disabled")
        log_bar = next(child for child in app.log.master.winfo_children() if isinstance(child, ttk.Scrollbar))
        for name, widget in (("the log", app.log), ("the log's scroll bar", log_bar)):
            app.log.yview_moveto(1.0)
            w.root.update()
            column_before, log_before = column.get(), app.log.yview()
            wheel_over(w, widget, 1)  # away from you: up, which the column could do as well
            check(f"over {name}: the log scrolls, the column stays",
                  app.log.yview()[0] < log_before[0] and column.get() == column_before,
                  (log_before, app.log.yview(), column_before, column.get()))
        before = column.get()
        wheel_over(w, column, 1)  # at the column's foot, away from you moves it up
        check("over the column's own scroll bar: the column scrolls", column.get()[0] < before[0], (before, column.get()))

        # Under the chart, the nation's panel: nothing there scrolls, and nothing else moves.
        canvas = app.canvases[key]
        x_bar, y_bar = app.scrollbars[key]
        panel = next(child for child in app.tabs[key].grid_slaves() if child not in (canvas, x_bar, y_bar))
        fields, before = view_fields(w), column.get()
        wheel_over(w, panel, -1)
        check("over the nation's panel: nothing scrolls or zooms",
              column.get() == before and view_fields(w) == fields and app._wheel is None, (before, column.get()))

        # The chart: the notches collected, the zoom applied once the wheel stops, about the pointer.
        geometry = app.geometry[key]
        scale, left, top_px = app.placement[key]
        g_left, g_top, g_right, g_bottom = geometry.box
        event_x = left + (g_left + (g_right - g_left) * 0.25) * scale - canvas.canvasx(0)
        event_y = top_px + (g_top + g_bottom) / 2 * scale - canvas.canvasy(0)
        history = len(app.history)
        wheel_over(w, canvas, 1, event_x, event_y)
        check("over the chart, the plain wheel: no zoom, nothing collected (batch 52.4)",
              view_fields(w) == fields and app._wheel is None, (view_fields(w), app._wheel))
        wheel_over(w, canvas, 1, event_x, event_y, state=CTRL)
        wheel_over(w, canvas, 1, event_x, event_y, state=CTRL)
        check("over the chart, Ctrl and the wheel: two notches collected, nothing applied yet",
              view_fields(w) == fields and app.status.get() == frontend.wheel_zoom_text(2), app.status.get())
        point = app._image_point(key, _Event(event_x, event_y))
        expected = frontend.scale_dates_updates(geometry, frontend.WHEEL_ZOOM_FACTOR ** 2, point[0])
        wheel_stopped(w)
        check("once it stops: one zoom of the dates about the pointer",
              (w.text("start"), w.text("end")) == (expected["start"], expected["end"]) and len(app.history) == history + 1,
              (w.text("start"), w.text("end"), expected, len(app.history) - history))
        wheel_over(w, canvas, -40, event_x, event_y, state=CTRL)
        wheel_stopped(w)
        check("forty notches out at once: the dates from the earliest date (1600 since batch 28.3) to today",
              (w.text("start"), w.text("end")) == ("1600-01-01", ""), (w.text("start"), w.text("end")))

        # At actual size the picture is larger than its tab: its scroll bars scroll it, and nothing is zoomed.
        app.zoom.set("actual")
        app._refresh_all_views()
        w.root.update()
        fields = view_fields(w)
        for name, bar, view in (("vertical", y_bar, canvas.yview), ("horizontal", x_bar, canvas.xview)):
            before = view()
            wheel_over(w, bar, -1)
            check(f"at actual size, over the chart's {name} scroll bar: the chart scrolls, nothing zoomed",
                  view()[0] > before[0] and view_fields(w) == fields and app._wheel is None, (before, view()))
        # Over the chart itself (batch 52.4): the plain wheel scrolls it down, Shift and the wheel sideways, nothing zoomed.
        canvas.yview_moveto(0)
        canvas.xview_moveto(0)
        for name, state, view in (("the plain wheel", 0, canvas.yview), ("Shift and the wheel", SHIFT, canvas.xview)):
            before = view()
            wheel_over(w, canvas, -1, state=state)
            check(f"at actual size, over the chart, {name}: the chart scrolls, nothing zoomed",
                  view()[0] > before[0] and view_fields(w) == fields and app._wheel is None, (before, view()))


def check_not_drawn(check: Check) -> None:
    """Batch 19.4: a chart that cannot be drawn is named on a line of its own, red and bold, and in the status line, in red."""
    real = gui.build_figure

    def failing_for_canada(country, drawn):
        if country.key == "cdn":
            raise RuntimeError("made up by verify_gui")
        return real(country, drawn)

    with window(f"--na:ca,us -s:2015 {END}") as w:
        app = w.app

        def colour() -> str:
            return str(app.status_label.cget("foreground"))

        check("both charts drawn, the status line its usual colour", sorted(app.pngs) == ["cdn", "us"] and colour() == "", repr(colour()))
        start = app.log.index("end-1c")
        gui.build_figure = failing_for_canada
        try:
            app._refresh()
            w.settle()
        finally:
            gui.build_figure = real
        log = app.log.get(start, "end")
        lines = [line for line in log.splitlines() if line.startswith("NOT DRAWN: ")]
        ranges = app.log.tag_ranges(gui._NOT_DRAWN_TAG)
        tagged = [line for i in range(0, len(ranges), 2) for line in app.log.get(ranges[i], ranges[i + 1]).splitlines() if line]
        check("one NOT DRAWN line, naming the chart and why",
              lines == ["NOT DRAWN: the Canada chart: RuntimeError: made up by verify_gui"], lines)
        check("its traceback before it (not a source's failure)", "Traceback" in log)
        check("that line red and bold (its text tagged)", tagged == lines, tagged)
        check("the tag red and bold", app.log.tag_cget(gui._NOT_DRAWN_TAG, "foreground") == gui._ERROR_FOREGROUND
              and "bold" in str(app.log.tag_cget(gui._NOT_DRAWN_TAG, "font")))
        check("Canada's chart taken off its tab, the U.S.' drawn", sorted(app.pngs) == ["us"], sorted(app.pngs))
        check("the status line names it, in red", "Canada not drawn" in app.status.get() and colour() == gui._ERROR_FOREGROUND,
              (app.status.get(), colour()))
        app._refresh()
        w.settle()
        check("drawn again: both charts, the status line its usual colour", sorted(app.pngs) == ["cdn", "us"] and colour() == "",
              (sorted(app.pngs), colour(), app.status.get()))


def check_settings_files(check: Check) -> None:
    """Batch 6: each command window keeps its own settings file; a new one starts from the newest; old ones are tidied."""
    folder_root = str(temp_folders.make("verify_gui_sessions"))
    appdata, console_window = os.environ["APPDATA"], frontend.console_window
    os.environ["APPDATA"] = folder_root
    try:
        folder = Path(folder_root) / "ratesplot"

        def save(handle: int, mark: str) -> str | None:
            frontend.console_window = lambda: handle
            return frontend.save_state({"version": frontend.STATE_VERSION, "mark": mark})

        def load(handle: int) -> tuple[str | None, str | None, str | None]:
            frontend.console_window = lambda: handle
            state, note, path = frontend.load_state()
            return state.get("mark"), note, path.name if path else None

        check("nothing remembered: nothing read", load(0xA) == (None, None, None), load(0xA))
        check("window A saves to its own file", save(0xA, "A") is None and (folder / "gui_state_a.json").exists(),
              sorted(p.name for p in folder.iterdir()))
        check("no temporary file left", not list(folder.glob("*.tmp")), sorted(p.name for p in folder.iterdir()))
        time.sleep(0.05)
        check("a new window B starts from A's (written last)", load(0xB) == ("A", None, "gui_state_a.json"), load(0xB))
        save(0xB, "B")
        time.sleep(0.05)
        check("A again: its own, not B's newer one", load(0xA) == ("A", None, "gui_state_a.json"), load(0xA))
        check("a new window C: B's, written last", load(0xC) == ("B", None, "gui_state_b.json"), load(0xC))
        check("no command window, no shared file: the newest", load(0) == ("B", None, "gui_state_b.json"), load(0))
        save(0, "shared")
        time.sleep(0.05)
        save(0xA, "A2")
        check("no command window: the shared file, its own", load(0) == ("shared", None, "gui_state.json"), load(0))
        # A command window's file not written for over a month is removed, and a stray temporary file; the shared one never.
        old = time.time() - (frontend.STATE_FILE_MAX_AGE_DAYS + 10) * 86400
        for name in ("gui_state_d.json", "gui_state.json", "gui_state_e.1234.tmp"):
            path = folder / name
            if not path.exists():
                path.write_text('{"version": 1, "mark": "D"}', encoding="utf-8")
            os.utime(path, (old, old))
        load(0xA)
        names = sorted(p.name for p in folder.iterdir())
        check("a month-old window's file and a stray temporary file removed, the shared one kept",
              "gui_state_d.json" not in names and "gui_state_e.1234.tmp" not in names and "gui_state.json" in names, names)
        os.utime(folder / "gui_state_b.json", (old, old))
        check("this window's own file kept however old", load(0xB)[2] == "gui_state_b.json" and (folder / "gui_state_b.json").exists(), load(0xB))
    finally:
        os.environ["APPDATA"], frontend.console_window = appdata, console_window


def set_boxes(app, ticked: bool) -> None:
    """Both "Remember my" boxes ticked or unticked, as clicks do: they have no command of their own."""
    for box in app.remember:
        box.set(ticked)


def boxes_of(app) -> tuple[bool, bool]:
    """The two "Remember my" boxes: "settings", "other choices"."""
    return tuple(box.get() for box in app.remember)


def check_remember(check: Check) -> None:
    """Batch 24.6: the "Remember my" boxes under Reset, the two moved together as the one box was; unticked, the settings read at the start are saved (34.2)."""
    folder_root = str(temp_folders.make("verify_gui_remember"))
    appdata = os.environ["APPDATA"]
    os.environ["APPDATA"] = folder_root

    def kept() -> dict:
        state, _note, _path = frontend.load_state()
        return state

    def settings(state: dict) -> dict:
        return {key: state.get(key) for key in gui._SETTINGS_KEYS}

    def brief(state: dict) -> tuple:
        """What a check shows of the settings kept: the start and the preview mode."""
        return state.get("payloads", {}).get("start"), state.get("zoom")

    try:
        with window(f"-c -s:2015 {END}") as w:
            app = w.app
            row = [child.cget("text") for child in app.remember_row.winfo_children()]
            check("the boxes, ticked at the start, in Terry's words, under Reset and Settings", boxes_of(app) == (True, True)
                  and row == ["Remember my:", "settings,", "other choices"] and int(app.remember_row.grid_info()["row"]) == 2, row)
            check("their tips say what each does, and what is kept either way", gui._REMEMBER_TIPS.settings == frontend.REMEMBER_HELPS.settings
                  and gui._REMEMBER_TIPS.choices.startswith(frontend.REMEMBER_HELPS.choices) and "save folder" in gui._REMEMBER_TIPS.choices
                  and all(box.bind("<Enter>") for box in app.remember_boxes))
            first = kept()
            check("ticked, a drawing's settings kept", first.get("payloads", {}).get("start") == "2015" and first.get("zoom") == "fit",
                  brief(first))
            set_boxes(app, False)
            w.typed("start", "2001")
            w.settle()
            app.zoom.set("actual")
            w.root.geometry(placed("1700x950", 10))
            w.pump(20)
            app._save_folder = folder_root
            app._remember()
            now = kept()
            check("34.2: unticked, the settings read at the start saved (none here), not those saved while ticked",
                  first.get("payloads") and all(value is None for value in settings(now).values()) and w.text("start") == "2001", brief(now))
            check("the window's size and place and the save folder kept whatever the box says",
                  now.get("geometry") == app._normal_geometry != first.get("geometry") and now.get("save_folder") == folder_root,
                  (first.get("geometry"), now.get("geometry")))
            check("the other choices' box kept unticked, and the settings' box, one of them, not (55.3)",
                  frontend.boxes_in(now) == (True, False) and "remember" not in now.get("flags", {}), frontend.boxes_in(now))
            set_boxes(app, True)
            app._remember()
            again = kept()
            check("ticked again: the settings shown kept, and no word of the boxes", again["payloads"]["start"] == "2001" and again["zoom"] == "actual"
                  and not any(key in again for key in frontend._BOX_KEYS), brief(again))
            app._reset()
            w.settle()
            check("Reset while ticked: the defaults, kept by its drawing", kept()["payloads"]["start"] == "" and kept()["zoom"] == "fit",
                  brief(kept()))
            w.typed("start", "2005")
            w.settle()
            state = kept()
            check("ticked, a typed start saved", state["payloads"]["start"] == "2005", brief(state))
            # A chart with no curve is never remembered (Terry, 2026-11-03: the page's rule, web.kept_line).
            curves = ("gdp", "debt", "interest", "yield", "policy", "inflation", "mortgages")
            for curve in curves:
                w.tick(curve, False)
            w.typed("start", "2007")
            w.settle()
            empty = kept()
            # Each untick draws, so the last drawing with a curve may be one with
            # some of them off; what must not be kept is the curveless chart's start.
            check("a chart with no curve (\"no series selected\"): drawn, the last drawing with a curve kept",
                  app.status.get().startswith("Drawn") and not app.shown_config.draws_a_curve and empty["payloads"]["start"] == "2005"
                  and any(empty["flags"].get(curve) for curve in curves),
                  (app.status.get(), brief(empty), {curve: empty["flags"].get(curve) for curve in curves}))
            w.tick("debt", True)
            w.settle()
            again = kept()
            check("… and a curve ticked again: its drawing kept", again["payloads"]["start"] == "2007" and again["flags"].get("debt") is True
                  and not again["flags"].get("gdp"), (brief(again), {curve: again["flags"].get(curve) for curve in curves}))
            for curve in curves:
                w.tick(curve, bool(state["flags"].get(curve)))
            w.typed("start", "2005")
            w.settle()
            set_boxes(app, False)
            app._reset()
            w.settle()
            check("Reset while unticked: the settings read at the start saved, not the defaults",
                  all(value is None for value in settings(kept()).values()) and w.text("start") == "", brief(kept()))
        check("closed while unticked: still those read at the start", all(value is None for value in settings(kept()).values()),
              brief(kept()))
        frontend.save_state(state)  # settings remembered from an earlier session: start 2005
        root = new_root(SIZE)
        try:
            choices = frontend.starting_choices(cli.parse_args(["--no-gui", "-c", END]), {}, {}, state)[0]
            started = Window.__new__(Window)  # a window given remembered settings, as run_gui gives them
            started.root, started.app = root, gui.RatesPlotApp(root, choices, [], state, normal_geometry=SIZE)
            started.settle()
            check("the next start: from the settings kept, the box ticked again", started.text("start") == "2005"
                  and boxes_of(started.app) == (True, True))
            started.typed("start", "2010")
            started.settle()
            check("a drawing while ticked saves it", kept()["payloads"]["start"] == "2010", brief(kept()))
            set_boxes(started.app, False)
            started.typed("start", "2012")
            started.settle()
            started.close()
            check("unticked, then closed: the settings read at the start are what stays kept, not the ticked drawing's",
                  settings(kept()) == settings(state), brief(kept()))
        except Exception:
            root.destroy()
            raise
        root = new_root(SIZE)
        try:
            # The command line's curves off, as run_gui passes the options it named.
            line = ["--no-gui", "-c", *(f"--no-{curve}" for curve in curves), END]
            choices = frontend.starting_choices(cli.parse_args(line), {}, {curve: False for curve in curves}, state)[0]
            started = Window.__new__(Window)
            started.root, started.app = root, gui.RatesPlotApp(root, choices, [], state, normal_geometry=SIZE)
            started.settle()
            nothing = started.app.shown_config is not None and not started.app.shown_config.draws_a_curve
            started.close()
            now = kept()
            check("a window whose every drawing had no curve, closed ticked: the chart's choices read at the start kept",
                  nothing and now["payloads"]["start"] == state["payloads"]["start"]
                  and all(now["flags"].get(curve) == state["flags"].get(curve) for curve in curves),
                  (nothing, brief(now), {curve: (state["flags"].get(curve), now["flags"].get(curve)) for curve in curves}))
        except Exception:
            root.destroy()
            raise
    finally:
        os.environ["APPDATA"] = appdata


def check_batch55_3(check: Check) -> None:
    """Batch 55.3: "Remember my: settings, other choices", two boxes, each governing its own part of what the window keeps, and their own states."""
    folder_root = str(temp_folders.make("verify_gui_b553"))
    appdata = os.environ["APPDATA"]
    os.environ["APPDATA"] = folder_root
    Boxes = frontend.Boxes

    def kept() -> dict:
        return frontend.load_state()[0]

    def brief(state: dict) -> tuple:
        """What tells the parts apart: the settings, the size that goes with them, the start, the boxes."""
        payloads = state.get("payloads", {})
        return payloads.get("settings"), payloads.get("dimensions"), payloads.get("start"), tuple(frontend.boxes_in(state))

    def started(line: str) -> "Window":
        """A window started as ``run_gui`` starts one from this command line, from what is in the settings file."""
        payloads, flags, _parser = cli.parse_choices([*line.split(), "--no-gui"])
        flags.pop("gui")
        config = cli.parse_args([*line.split(), "--no-gui"])
        state, _note, remembered_in = frontend.load_state()
        choices, notes = frontend.starting_choices(config, payloads, flags, state, remembered_in)
        root = new_root(SIZE)
        opened = Window.__new__(Window)
        opened.root, opened.app = root, gui.RatesPlotApp(root, choices, notes, state, normal_geometry=SIZE, **gui.line_start(payloads, flags, state))
        opened.settle()
        return opened

    # The rules by themselves: every state of the boxes now, at the start and as kept.
    every = [Boxes(settings, choices) for settings in (True, False) for choices in (True, False)]
    wrong = []
    for now in every:
        for start in every:
            for before in every:
                keeps = frontend.boxes_to_keep(now, start, before)
                choices = before.choices if now.choices == start.choices else now.choices
                settings = now.settings if now.choices and now.settings != start.settings else before.settings
                if keeps != (settings, choices) or frontend.boxes_in(frontend.boxes_said(keeps)) != keeps:
                    wrong.append((now, start, before, keeps))
    check("what is kept of the boxes: each as it was unless changed, the settings' only with the other choices; written and read back", not wrong, wrong[:3])
    check("the file names a box only where it is unticked", frontend.boxes_said(Boxes()) == {} and frontend.boxes_said(Boxes(False, False))
          == {"remember_settings": False, "remember_choices": False})
    starts = [frontend.boxes_at_start(payloads, flags, Boxes(False, True)) for payloads, flags in
              (({}, {}), ({"start": "2015"}, {}), ({}, {"policy": True}), ({}, {"remember": True}), ({}, {"remember": False}), ({}, {"policy": True, "remember": True}))]
    check("they start as kept; both unticked by a series, both as --rem or --no-rem says",
          starts == [(False, True), (False, True), (False, False), (True, True), (False, False), (True, True)], starts)

    try:
        changed = "size=1600x1200,segment-months=100"
        w = started(f"-c -s:2015 {END}")
        app = w.app
        app._put_settings(changed)
        w.settle()
        text = app.payload_vars["settings"].get()
        check("both ticked: both kept, as one box kept them", brief(kept()) == (text, "1600x1200", "2015", (True, True)) and "segment-months=100" in text, brief(kept()))
        w.close()

        # "settings" alone unticked: what is typed in Settings goes, the rest stays.
        w = started("")
        app = w.app
        check("the next start: both parts back, both boxes ticked", app.payload_vars["settings"].get() == text and w.text("start") == "2015" and boxes_of(app) == (True, True))
        app.remember.settings.set(False)
        app._put_settings("size=1000x900")
        w.typed("start", "2016")
        w.settle()
        w.close()
        check("“settings” unticked: the settings kept before stay, their size with them; the other choices kept, that box's state among them",
              brief(kept()) == (text, "1600x1200", "2016", (False, True)), brief(kept()))
        w = started("")
        app = w.app
        check("the next start: that box unticked, the settings kept before in force", boxes_of(app) == (False, True)
              and app.payload_vars["settings"].get() == text and w.text("start") == "2016", (boxes_of(app), app.payload_vars["settings"].get()))

        # "other choices" alone unticked: the reverse.
        app.remember.settings.set(True)
        app.remember.choices.set(False)
        app._put_settings("")
        w.typed("start", "2017")
        w.settle()
        w.close()
        check("“other choices” unticked: the settings kept, back at their defaults here, the size with them; the start kept before stays; "
              "that box's state kept, the other's, one of its choices, not",
              brief(kept()) == ("", "2048x1536", "2016", (False, False)), brief(kept()))
        w = started("")
        app = w.app
        check("the next start: both unticked, as kept", boxes_of(app) == (False, False) and w.text("start") == "2016", boxes_of(app))
        before = kept()
        app._put_settings(changed)
        w.typed("start", "2018")
        w.settle()
        app._reset()
        w.settle()
        check("Reset leaves both boxes as they are", boxes_of(app) == (False, False), boxes_of(app))
        w.close()
        check("both unticked: nothing of either part, nor of the boxes, kept", {key: kept().get(key) for key in (*gui._SETTINGS_KEYS, *frontend._BOX_KEYS)}
              == {key: before.get(key) for key in (*gui._SETTINGS_KEYS, *frontend._BOX_KEYS)}, brief(kept()))
        w = started("")
        w.app.remember.choices.set(True)
        w.app.remember.settings.set(True)
        w.typed("start", "2019")
        w.settle()
        w.close()
        check("both ticked again: kept, and the file says nothing of the boxes", brief(kept())[2:] == ("2019", (True, True))
              and not any(key in kept() for key in frontend._BOX_KEYS), brief(kept()))

        # A one-off view unticks both for itself alone, and one changed by hand there is kept.
        frontend.save_state({**kept(), "remember_settings": False})
        w = started(f"--policy {END}")
        check("a line naming a series: both unticked", boxes_of(w.app) == (False, False))
        w.close()
        check("... closed: the boxes kept as they were", brief(kept())[2:] == ("2019", (False, True)), brief(kept()))
        w = started(f"--rem --policy -s:2012 {END}")
        check("--rem: both ticked", boxes_of(w.app) == (True, True))
        w.close()
        check("... closed: the chart kept, and the boxes as they were", brief(kept())[2:] == ("2012", (False, True)), brief(kept()))

        # Nothing kept yet, and the settings alone wanted: a file of the settings alone, which the next start reads with its size.
        frontend.state_path().unlink()
        w = started(f"-c {END}")
        w.app.remember.choices.set(False)
        w.app._put_settings(changed)
        w.settle()
        w.close()
        check("a first run with “other choices” unticked: the settings kept alone", kept()["payloads"] == {"settings": text} and "flags" not in kept(), kept().get("payloads"))
        w = started("")
        payloads = w.app._snapshot()[0]
        check("... the next start: the settings, their size, every other choice at its default", (payloads["settings"], payloads["dimensions"], payloads["start"])
              == (text, "1600x1200", "") and w.app._snapshot()[1]["us"] and boxes_of(w.app) == (True, False), (payloads["dimensions"], payloads["start"]))
        w.close()

        # A file from before 55.3 has no word of the boxes.
        check("an older file: both ticked", frontend.boxes_in({"version": frontend.STATE_VERSION, "payloads": {}}) == (True, True))
    finally:
        os.environ["APPDATA"] = appdata


def check_batch281(check: Check) -> None:
    """Batch 28.1: greyed where they would do nothing: Min and Max, the yield terms, the quotes, the projections, Blank, All, Reset."""
    with window(f"-c --gdp --debt --interest {END}") as w:
        app = w.app
        terms = app.choice_editors["cdn:yields"].widgets
        check("yields off: Canada's yield terms greyed", terms and not any(enabled(widget) for widget in terms))
        check("nothing on the yield axis: Min and Max greyed, Top active",
              not enabled(app.value_entries["cdn:min"]) and not enabled(app.value_entries["cdn:max"])
              and enabled(app.value_entries["cdn:top"]))
        w.tick("policy", True)
        w.settle()
        check("the policy rate on: Min and Max active, the yield terms still greyed",
              enabled(app.value_entries["cdn:min"]) and enabled(app.value_entries["cdn:max"])
              and not any(enabled(widget) for widget in terms))
        check("drawn as the command line draws it", w.written_draws_the_same(), w.command_tokens())

    with window("-c --e:2025-01-01") as w:
        app = w.app
        check("Canada alone, End too early for quotes: the quotes and the projections greyed",
              not enabled(app.flag_boxes["current"]) and not enabled(app.flag_boxes["projections"]))
        check("greyed, their ticks kept", app.flag_vars["current"].get() and app.flag_vars["projections"].get())
        w.tick("us", True)
        w.settle()
        check("the U.S. ticked: the quotes active (the Treasury's daily values), the projections still greyed",
              enabled(app.flag_boxes["current"]) and not enabled(app.flag_boxes["projections"]))

        def blank_button(text: str):
            variable = tk.StringVar(master=w.root, value=text)
            picker = gui.DatePicker(app.value_entries["start"], variable, "start", lambda _day: None)
            found = next(widget for widget in all_widgets(picker.top)
                         if widget.winfo_class() == "TButton" and str(widget.cget("text")) == "Blank (default)")
            state = enabled(found)
            picker.top.grab_release()
            picker.top.destroy()
            return state

        check("the calendar's Blank: greyed for a blank field, active for a date", not blank_button("") and blank_button("2001"))

    with window(f"--na:ca,us {END}") as w:
        app = w.app
        w.typed("us:max", "abc")
        app._limit_settled("us:max")
        w.settle()
        check("a Max its box refuses: its All greyed", not enabled(app.all_boxes["us:max"]), app.status.get())
        w.typed("us:max", "8")
        app._limit_settled("us:max")
        w.settle()
        check("a Max it takes: its All active", enabled(app.all_boxes["us:max"]), app.status.get())
        check("not at the defaults: Reset active", enabled(app.reset_button))
        app._reset()
        w.settle()
        check("at the defaults after Reset: Reset greyed", not enabled(app.reset_button), app.status.get())
        check("End blank: the quotes and the projections active",
              enabled(app.flag_boxes["current"]) and enabled(app.flag_boxes["projections"]))
        app.zoom.set("actual")
        w.pump()
        check("Actual size: Reset active", enabled(app.reset_button))
        app.zoom.set("fit")
        app.size_editors["dimensions"].keep_ratio.set(False)
        w.pump()
        check("Fit to window, the size lock unticked: Reset active", enabled(app.reset_button))
        app.size_editors["dimensions"].keep_ratio.set(True)
        w.pump()
        check("the lock ticked again: Reset greyed", not enabled(app.reset_button))


def check_batch282(check: Check) -> None:
    """Batch 28.2: Unzoom goes back to the view before the first zoom since the last Reset, and is greyed while there is none."""
    with window(f"-c -s:2001 {END}") as w:
        app = w.app
        w.tick("policy", False)
        w.settle()
        app._reset()
        w.settle()
        check("a Reset with no zoom since: Unzoom greyed, Back possible",
              not enabled(app.unzoom_button) and enabled(app.back_button) and app.flag_vars["policy"].get())
        after_reset = app._snapshot()
        app._apply_view({"start": "2010-01-01"}, "Zoomed")
        w.settle()
        check("a zoom after it: Unzoom possible", enabled(app.unzoom_button))
        app._unzoom()
        w.settle()
        check("Unzoom: the view after the Reset, the policy rate still ticked; Unzoom greyed",
              app._snapshot() == after_reset and app.flag_vars["policy"].get() and not enabled(app.unzoom_button))
        for _ in range(3):  # Unzoom, the zoom, the Reset
            app._back()
            w.settle()
        check("Back undoes them all, the Reset as before: the policy rate unticked, the dates typed",
              not app.flag_vars["policy"].get() and w.text("start") == "2001" and not app.history, (w.text("start"), len(app.history)))
        trimmed = [((("z",), {}), None)] * 3 + [((("r",), {}), ("fit", {}))] + [(((str(n),), {}), None) for n in range(60)]
        frontend.trim_history(trimmed, 50)
        check("past 50 steps: the oldest go, never the last Reset or the step after it",
              len(trimmed) == 50 and frontend.unzoom_target(trimmed) == 1 and trimmed[1][0][0] == ("0",), trimmed[:2])


def check_batch283(check: Check) -> None:
    """Batch 28.3: dates from 1600-01-01, the earliest a chart shows; one before it refused; the calendar's years from 1600."""
    with window(f"-c -s:1600 {END}") as w:
        app = w.app
        check("Start 1600: drawn", app.status.get().startswith("Drawn"), app.status.get())
        check("drawn as the command line draws it", w.written_draws_the_same(), w.command_tokens())
        w.typed("start", "1599-12")
        w.settle()
        check("Start 1599-12: not drawn, the status naming the earliest date",
              app.status.get().startswith("Not drawn") and "before 1600-01-01" in app.status.get(), app.status.get())
        picker = gui.DatePicker(app.value_entries["start"], tk.StringVar(master=w.root, value="1600"), "start", lambda _day: None)
        spin = next(widget for widget in all_widgets(picker.top) if widget.winfo_class() == "TSpinbox")
        check("the calendar's years from 1600", int(float(str(spin.cget("from")))) == 1600, spin.cget("from"))
        picker.top.grab_release()
        picker.top.destroy()


def check_batch291(check: Check) -> None:
    """Batch 29.1: an ⓘ beside each control, never greyed; its panel says why the control is greyed; More opens the topic."""

    def panel_buttons(app) -> dict[str, tk.Widget]:
        return {widget.cget("text"): widget for widget in all_widgets(app.info_panel) if widget.winfo_class() == "TButton"}

    with window(f"-c -u --yield {END}") as w:
        app, root = w.app, w.root
        # The master currency's text (batch 30) has no field: its controls are its box in each nation's panel.
        controls = set(app.flag_boxes) | set(app.payload_vars) - {"master"} | {f"{key}:master" for key in app.master_boxes}
        # But a list whose flag's ⓘ gives its help whole (batch 52.2, the base nation's): none of its own.
        missing = sorted(controls - set(app.info_marks) - frontend.HELP_ON_ITS_FLAG)
        check(f"an ⓘ beside each of the {len(controls)} controls, but the lists whose flag's ⓘ holds their help", not missing, missing)
        check("none beside such a list (batch 52.2)", not (frontend.HELP_ON_ITS_FLAG & set(app.info_marks)),
              sorted(frontend.HELP_ON_ITS_FLAG & set(app.info_marks)))
        check("% of GDP greyed, its ⓘ not (never greyed)",
              app.flag_boxes["relative"].instate(["disabled"]) and not app.info_marks["relative"].instate(["disabled"]))
        app.info_marks["relative"].event_generate("<Button-1>")
        root.update()
        key, tip, reason = app.info_shown
        check("a click opens its panel: the control's tip", key == "relative" and "As % of GDP: debt, interest, the listed companies' value and the balance of payments" in tip, tip)
        check("the panel says why it is greyed", reason == "Greyed because it acts on debt, interest, the listed companies' value and the balance of payments, and none is ticked.", reason)
        check("More in the lower right, Close beside it", set(panel_buttons(app)) == {"More", "Close"}, sorted(panel_buttons(app)))
        panel_buttons(app)["More"].invoke()
        root.update()
        topic = app.topic_windows.get("percent-of-gdp")
        text = next((widget for widget in all_widgets(topic) if widget.winfo_class() == "Text"), None) if topic else None
        check("More: the topic in a window of its own, titled by its heading",
              topic is not None and topic.title() == "As % of GDP (-r)" and "When the ratio is taken" in text.get("1.0", "end"),
              topic.title() if topic else None)
        check("More shut the panel", app.info_panel is None)
        app._show_topic("percent-of-gdp")
        check("a second More: the same window", app.topic_windows["percent-of-gdp"] is topic)
        # Every control names a topic since batch 29.3: the canvas's size has
        # its taken away for the while, so a control with nothing more to say
        # is still seen to have no More.
        with topic_taken_away("dimensions"):
            app.info_marks["dimensions"].event_generate("<Button-1>")
            root.update()
        check("a control not greyed and with no topic: no reason, Close alone",
              app.info_shown[2] == "" and set(panel_buttons(app)) == {"Close"}, (app.info_shown[2], sorted(panel_buttons(app))))
        app.info_marks["cdn:prime-margin"].event_generate("<Button-1>")
        root.update()
        check("a click on another ⓘ: its panel instead", app.info_shown[0] == "cdn:prime-margin")
        check("a nation's field: why it is greyed", app.info_shown[2] == "Greyed because “Mortgage rates” is unticked.", app.info_shown[2])
        # A key goes where the focus is, which a window driven from a script
        # may not have been given: the panel takes it, as at a person's click.
        app.info_panel.focus_force()
        root.update()
        app.info_panel.event_generate("<Escape>")
        root.update()
        check("Escape shuts the panel", app.info_panel is None)
        check("the charts drawn as the command line draws them", w.written_draws_the_same(), w.command_tokens())
    with window(f"-c {END}") as w:
        app, root = w.app, w.root
        w.typed("cdn:max", "8")
        w.settle()
        app.info_marks["cdn:max"].event_generate("<Button-1>")
        root.update()
        check("a limit with one nation: why its “All” is greyed",
              app.info_shown[2] == "“All” beside it is greyed because only one nation is ticked.", app.info_shown[2])
        app._close_info()


def check_batch292(check: Check) -> None:
    """Batch 29.2: the sources' and the nations' pages named by their controls; a topic's link to another opens that topic's window."""
    with window(f"--na:ca,gb {END}") as w:
        app, root = w.app, w.root
        rates = ("yield", "policy", "mortgages", "spreads", "current", "cdn:yields", "cdn:policy-terms", "cdn:mortgage-terms",
                 "cdn:prime-margin", "cdn:spread-pairs", "uk:tracker-margin", "inflation")  # 29.2b; 13.1
        nations = ("cdn", "us", "uk", "germany")  # 29.2c
        for key in ("gdp", "debt", "interest", "per-capita", "constant", "cdn:debt-parts", *rates, *nations):  # 13.2
            app.info_marks[key].event_generate("<Button-1>")
            root.update()
            buttons = {widget.cget("text") for widget in all_widgets(app.info_panel) if widget.winfo_class() == "TButton"}
            check(f"{key}: its panel has More", buttons == {"More", "Close"}, sorted(buttons))
            app._close_info()
        app._show_topic("debt")
        root.update()
        text = next(widget for widget in all_widgets(app.topic_windows["debt"]) if widget.winfo_class() == "Text")
        w.until(lambda: text.winfo_width() > 1)  # with other windows opening beside it, not laid out yet: a click fell on nothing
        links = {text.get(*text.tag_ranges(tag)[:2]): tag for tag in text.tag_names() if tag.startswith("link-")}
        check("the debt page's links: to other topics and to the sources", {"Debt and interest by level", "Per capita", "As % of GDP"} <= set(links)
              and "36-10-0467" in links, sorted(links)[:6])
        # A click on the link: the pointer moved over it first, so that Tk's
        # "current" mark, which a tag's binding follows, is on it.
        start = text.tag_ranges(links["Debt and interest by level"])[0]
        text.see(start)
        root.update()
        x, y, _width, height = text.bbox(start)
        text.event_generate("<Motion>", x=x + 2, y=y + height // 2)
        text.event_generate("<Button-1>", x=x + 2, y=y + height // 2)
        root.update()
        levels = app.topic_windows.get("levels")
        check("a click on “Debt and interest by level”: the levels' topic in its own window",
              levels is not None and levels.title() == "Debt and interest by level of government",
              levels.title() if levels is not None else None)
        app._show_topic("yields")
        root.update()
        text = next(widget for widget in all_widgets(app.topic_windows["yields"]) if widget.winfo_class() == "Text")
        links = {text.get(*text.tag_ranges(tag)[:2]) for tag in text.tag_names() if tag.startswith("link-")}
        check("the yields' page: its title, its links to the spreads' and the latest values' pages and to the sources",
              app.topic_windows["yields"].title() == "Bond yields" and {"Yield spreads", "the latest values", "DGS10"} <= links,
              (app.topic_windows["yields"].title(), sorted(links)[:6]))
        # 29.2c: a nation's page links to the curves' pages and to the other nations'.
        app._show_topic("united-kingdom")
        root.update()
        text = next(widget for widget in all_widgets(app.topic_windows["united-kingdom"]) if widget.winfo_class() == "Text")
        w.until(lambda: text.winfo_width() > 1)
        links = {text.get(*text.tag_ranges(tag)[:2]): tag for tag in text.tag_names() if tag.startswith("link-")}
        check("the UK's page: its title, its links to the curves' pages and to the other nations'",
              app.topic_windows["united-kingdom"].title() == "The United Kingdom"
              and {"Aggregate public debt", "Bond yields", "Mortgage rates", "Canada", "Germany"} <= set(links),
              (app.topic_windows["united-kingdom"].title(), sorted(links)))
        start = text.tag_ranges(links["Germany"])[0]
        text.see(start)
        root.update()
        x, y, _width, height = text.bbox(start)
        text.event_generate("<Motion>", x=x + 2, y=y + height // 2)
        text.event_generate("<Button-1>", x=x + 2, y=y + height // 2)
        root.update()
        germany = app.topic_windows.get("germany")
        check("a click on “Germany”: Germany's page in its own window", germany is not None and germany.title() == "Germany",
              germany.title() if germany is not None else ("no window opened; the UK's stands at", text.winfo_toplevel().winfo_geometry()))


@contextlib.contextmanager
def topic_taken_away(name: str):
    """Option ``name`` with no topic for the while: a control with nothing more to say, now that every control names one (batch 29.3).

    ``Option`` is frozen, so its field is set past the dataclass's guard and
    put back after; the window reads it when an ⓘ is clicked.
    """
    option = options.by_name(name)
    topic = option.topic
    object.__setattr__(option, "topic", "")
    try:
        yield
    finally:
        object.__setattr__(option, "topic", topic)


def check_batch293(check: Check) -> None:
    """Batch 29.3: every ⓘ's panel has More; the other controls' pages, their titles and links."""
    with window(f"--na:ca,gb {END}") as w:
        app, root = w.app, w.root
        without = []
        for key, mark in app.info_marks.items():
            mark.event_generate("<Button-1>")
            root.update()
            buttons = {widget.cget("text") for widget in all_widgets(app.info_panel) if widget.winfo_class() == "TButton"}
            if buttons != {"More", "Close"}:
                without.append(key)
            app._close_info()
        check(f"each of the {len(app.info_marks)} ⓘ: its panel has More", not without, without)
        for key, topic in (("label", "end-labels"), ("regression-tolerance", "regression"), ("dimensions", "layout"), ("start", "dates"),
                           ("uk:top", "limits"), ("auto-refresh-minutes", "auto-refresh"), ("projections", "projections"), ("hover", "hover"),
                           # The two lines under the charts (Terry, 2026-10-29): no option, their own topics.
                           ("command-line", "command-line"), ("web-page", "web-page")):
            app.info_marks[key].event_generate("<Button-1>")
            root.update()
            more = next(widget for widget in all_widgets(app.info_panel) if widget.winfo_class() == "TButton" and widget.cget("text") == "More")
            more.invoke()
            root.update()
            check(f"{key}: More opens the topic {topic}", topic in app.topic_windows and app.info_panel is None, sorted(app.topic_windows))
        for key, label, text in (("command-line", frontend.COMMAND_LINE_LABEL, frontend.COMMAND_LINE_HELP),
                                 ("web-page", frontend.WEB_PAGE_LABEL, frontend.WEB_PAGE_HELP)):
            app.info_marks[key].event_generate("<Button-1>")
            root.update()
            check(f"the line “{label}”: its ⓘ's panel titled by it, its text, no reason; its label and line tipped with it",
                  app.info_panel is not None and app.info_panel.title() == label and app.info_shown == (key, text, "")
                  and sum(1 for tip in gui._Tooltip.tips.values() if tip == text) == 2, app.info_shown)
            app._close_info()
        app._show_topic("limits")
        root.update()
        text = next(widget for widget in all_widgets(app.topic_windows["limits"]) if widget.winfo_class() == "Text")
        links = {text.get(*text.tag_ranges(tag)[:2]) for tag in text.tag_names() if tag.startswith("link-")}
        check("the limits' page: its title, its links to the measures', the nations' and the exchange rates' pages",
              app.topic_windows["limits"].title() == "Axis limits: Min, Max, Top and Bottom"
              and {"Per capita", "As % of GDP", "Canada", "Germany", "Canadian dollars", "research datasets"} <= links,
              (app.topic_windows["limits"].title(), sorted(links)))


# ``check_batch5447``'s window, in a process of its own: help pages open, no message taken for 7 s, then closed. No chart is drawn.
_SILENT_THEN_CLOSED = """
import ctypes, sys, time
sys.path[:0] = [sys.argv[1], sys.argv[1] + "/tools"]
import verify_gui
from ratesplot import gui
verify_gui.PLACE = (int(sys.argv[2]), int(sys.argv[3]))
gui._enable_windows_dpi_awareness()
gui.RatesPlotApp._start_render = lambda *_args, **_kwargs: None
w = verify_gui.Window("-c", verify_gui.placed("1728x972"), settle=False)
for topic in ("debt", "levels", "yields"):
    w.app._show_topic(topic)
w.pump()
time.sleep(7)
if sys.platform == "win32":
    print("silent" if ctypes.windll.user32.IsHungAppWindow(ctypes.c_void_p(gui._frame_of(w.root))) else "answering", flush=True)
w.close()
print("closed", flush=True)
verify_gui.temp_folders.end(failed=False)
"""


def check_batch5447(check: Check) -> None:
    """Batch 54.47: closed with help pages open after 7 s without an answer to Windows, the window closes and Tk doesn't crash."""
    done = subprocess.run([sys.executable, "-X", "faulthandler", "-c", _SILENT_THEN_CLOSED, str(ROOT), *map(str, PLACE)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    if sys.platform == "win32":
        check("the window silent long enough for Windows to call it not responding", "silent" in done.stdout.split(), "" if "silent" in done.stdout.split() else done.stdout[-300:])
    check("closed, the program ending by itself", done.returncode == 0 and "closed" in done.stdout.split(),
          (done.returncode, done.stderr[-600:]) if done.returncode else "")


# The window's buttons and boxes, by Tk's class names, ttk's and Tk's own.
BUTTON_CLASSES = {"TButton", "TCheckbutton", "TRadiobutton", "Button", "Checkbutton", "Radiobutton"}


def check_batch31(check: Check) -> None:
    """Batch 31: the window and the page alike: the column's width kept only while ticked; every button and box with a tip."""
    folder_root = str(temp_folders.make("verify_gui_b31"))
    appdata = os.environ["APPDATA"]
    os.environ["APPDATA"] = folder_root

    def kept() -> dict:
        return frontend.load_state()[0]

    try:
        with window(f"-c {END}") as w:
            app = w.app
            app._remember()
            first = app._current_column_width()
            check("31.1: ticked, the column's width kept with the settings", kept().get("column_width") == first,
                  (first, kept().get("column_width")))
            set_boxes(app, False)
            w.sash(first + 120)
            moved = app._current_column_width()
            app._remember()
            check("unticked, the handle moved: the width read at the start saved (none here, 34.2), the window's place still "
                  "kept as it is",
                  moved == first + 120 and kept().get("column_width") is None and kept().get("geometry") == app._normal_geometry,
                  (first, moved, kept().get("column_width")))
            set_boxes(app, True)
            app._remember()
            check("ticked again: the width shown kept", kept().get("column_width") == moved, kept().get("column_width"))
            set_boxes(app, False)
            w.sash(first)
        check("closed while unticked: the width read at the start saved, not the one saved while ticked",
              kept().get("column_width") is None, kept().get("column_width"))
        state = {**kept(), "column_width": moved}  # a width remembered from an earlier session
        frontend.save_state(state)
        root = new_root(SIZE)
        try:
            choices = frontend.starting_choices(cli.parse_args(["--no-gui", "-c", END]), {}, {}, state)[0]
            started = Window.__new__(Window)
            started.root, started.app = root, gui.RatesPlotApp(root, choices, [], state, normal_geometry=SIZE)
            started.settle()
            check("the next start: the column at the width kept", started.app._current_column_width() == moved,
                  started.app._current_column_width())
            set_boxes(started.app, False)
            started.sash(first)
            narrowed = started.app._current_column_width()
            started.close()
            check("unticked, the handle moved, then closed: the width read at the start stays kept",
                  narrowed == first and kept().get("column_width") == moved, (narrowed, kept().get("column_width")))
        except Exception:
            root.destroy()
            raise
    finally:
        os.environ["APPDATA"] = appdata

    with window(f"-c {END}") as w:
        app, root = w.app, w.root
        w.pump(20)
        top, refresh, reset, box = app._top, app.refresh_button, app.reset_button, app.remember_row
        first_block = app.flows[0][1].frame
        w.until(lambda: reset.winfo_width() > 1)

        def bottom(widget) -> int:
            return widget.winfo_rooty() + widget.winfo_height()

        # As wide as each other to the pixel Tk can share: a column of an odd width gives one of the two uniform
        # columns the pixel left over (9.11's eight nations, 319 and 320).
        check("31.2: under the version, Refresh and Reset side by side, as wide as each other, the box under them",
              refresh.winfo_rooty() == reset.winfo_rooty() >= bottom(app.version_label) and refresh.winfo_rootx() < reset.winfo_rootx()
              and abs(refresh.winfo_width() - reset.winfo_width()) <= 1 and box.winfo_rooty() >= bottom(refresh),
              [(widget.winfo_rootx(), widget.winfo_rooty(), widget.winfo_width()) for widget in (refresh, reset, box)])
        check("above the controls, in a bar of the column that does not scroll", top.master is app.column
              and first_block.winfo_rooty() >= bottom(box), (str(top.master), first_block.winfo_rooty(), bottom(box)))
        check("Export chart and Save log file left in the bar under the controls, Refresh no longer there",
              [str(button.cget("text")) for button in app._bar_buttons] == ["Export chart… (Ctrl+S)", "Save log file…"]
              and refresh not in app._bar_buttons and app._bar.master.master is app.column)
        narrowest = int(app.paned.panecget(app.column, "minsize"))
        w.sash(narrowest)
        w.pump(30)
        right = app.column.winfo_rootx() + app.column.winfo_width()
        # 31.3: under the command line, the same chart on the web page, with its own Copy.
        labels = {str(widget.cget("text")): widget for widget in all_widgets(root) if widget.winfo_class() == "TLabel"}
        line, web = labels.get("Command line:"), labels.get("Web page:")
        # Each label in a frame of the bar with its ⓘ (2026-11-03): the frame holds the row.
        check("31.3: “Web page:” on the row under “Command line:”, each label with its ⓘ beside it", line is not None and web is not None
              and web.master.master is line.master.master and int(web.master.grid_info()["row"]) == int(line.master.grid_info()["row"]) + 1
              and app.info_marks["command-line"].master is line.master and app.info_marks["web-page"].master is web.master)
        check("its address: the page's, with the chart's command line", app.web_address.get()
              == options.chart_link(WEB_PAGE_ADDRESS, w.command_tokens()) == "https://ratesplot.streamlit.app/?chart=--C+--end%3A2026-09-01",
              app.web_address.get())
        w.typed("start", "2010")
        w.settle()
        check("it follows the controls, as the command line does", app.web_address.get()
              == options.chart_link(WEB_PAGE_ADDRESS, w.command_tokens()) and "start%3A2010" in app.web_address.get(), app.web_address.get())
        copied: list[str] = []
        root.clipboard_clear, root.clipboard_append = copied.clear, copied.append  # the person's own clipboard left alone
        copy = next(widget for widget in all_widgets(web.master.master) if widget.winfo_class() == "TButton"
                    and widget.master is web.master.master and int(widget.grid_info()["row"]) == int(web.master.grid_info()["row"]))
        copy.invoke()
        check("its Copy copies the address", copied == [app.web_address.get()] and app.status.get() == "Web page address copied.",
              (copied, app.status.get()))
        # 31.7: the "Hover read-out" box also governs the tips that repeat an ⓘ; the others stay.
        def tip_over(widget) -> bool:
            """True if the pointer coming over ``widget`` opens its tip (closed again after)."""
            widget.event_generate("<Enter>")
            root.update()
            opened = gui._Tooltip.shown is not None and gui._Tooltip.shown.widget is widget
            widget.event_generate("<Leave>")
            root.update()
            return opened

        gdp, start = app.flag_boxes["gdp"], app.value_entries["start"]
        check("31.7: ticked, the tips over controls with an ⓘ shown, and the buttons'",
              tip_over(gdp) and tip_over(start) and tip_over(refresh))
        gdp.event_generate("<Enter>")
        root.update()
        w.tick("hover", False)
        root.update()
        check("unticked: a tip open over a control with an ⓘ closed", gui._Tooltip.shown is None and not gui._Tooltip.info_shown)
        gdp.event_generate("<Leave>")
        check("... and none shown over such controls (a box, a field), while the buttons' and an “All” box's still are",
              not tip_over(gdp) and not tip_over(start) and tip_over(refresh) and tip_over(app.export_button)
              and tip_over(app.all_boxes["cdn:max"]))
        app.info_marks["gdp"].event_generate("<Button-1>")
        root.update()
        check("a click on the ⓘ still shows the same text", app.info_panel is not None and app.info_shown is not None
              and app.info_shown[1] == gui._Tooltip.tips[gdp], app.info_shown)
        app._close_info()
        w.tick("hover", True)
        root.update()
        check("ticked again: the tips back", tip_over(gdp) and tip_over(start))
        buttons = [refresh, reset, *app._bar_buttons]
        check(f"at the narrowest width ({narrowest} px): all four buttons whole and inside the column",
              app._current_column_width() == narrowest
              and all(b.winfo_width() >= b.winfo_reqwidth() and b.winfo_rootx() + b.winfo_width() <= right for b in buttons),
              [(str(b.cget("text"))[:7], b.winfo_reqwidth(), b.winfo_width()) for b in buttons])
        make_panels(app, *app._unmade)
        found = [widget for widget in all_widgets(root) if widget.winfo_class() in BUTTON_CLASSES]
        # A metal's box is inside a frame with its caption's other words, and the frame has the tip (``gui._MixedCheck``).
        missing = [widget.cget("text") or str(widget) for widget in found
                   if (widget.master if isinstance(widget.master, gui._MixedCheck) else widget) not in gui._Tooltip.tips]
        check(f"every button and box in the window has a tip ({len(found)}, every nation's panel among them)",
              len(found) > 1000 and not missing, missing)
        tips = {widget.cget("text"): gui._Tooltip.tips.get(widget) for widget in found if widget.winfo_class() == "TButton"}
        page = {"Refresh (F5)": frontend.REFRESH_HELP, "Reset to defaults": frontend.RESET_HELP, "◀ Back (Alt+←)": frontend.BACK_HELP,
                "Unzoom": frontend.UNZOOM_HELP, f"{frontend.EXPORT_LABEL}… (Ctrl+S)": frontend.EXPORT_HELP}
        check("Refresh, Reset, Back, Unzoom and Export chart: the page's tips, from frontend",
              all(tips.get(label) == text for label, text in page.items()), {label: tips.get(label) for label in page})
        for kind, words in (("start", f"{frontend.blank_date_words()['start']} when blank."), ("end", "Today when blank.")):
            app.payload_vars[kind].set("2015" if kind == "start" else "2019")
            picker = gui.DatePicker(app.value_entries[kind], app.payload_vars[kind], kind, on_pick=lambda: None)
            try:
                blank = next(widget for widget in all_widgets(picker.top) if widget.winfo_class() == "TButton"
                             and widget.cget("text") == "Blank (default)")
                check(f"the calendar's Blank (default) beside {kind.capitalize()}: the page's tip", gui._Tooltip.tips.get(blank) == words,
                      gui._Tooltip.tips.get(blank))
            finally:
                picker.top.destroy()

    with window(f"-c {END}") as w:
        app, root = w.app, w.root
        # 31.8: Go beside the address's Copy; Ctrl+S however the S comes.
        opened: list[str] = []
        browser_open = gui.webbrowser.open
        gui.webbrowser.open = lambda url, *args, **kwargs: opened.append(url) or True
        try:
            app.go_button.invoke()
        finally:
            gui.webbrowser.open = browser_open
        check("31.8: Go, right of the address's Copy, opens the address in the browser, with a tip",
              opened == [app.web_address.get()] and int(app.go_button.grid_info()["row"]) == 1
              and int(app.go_button.grid_info()["column"]) == 3 and app.go_button in gui._Tooltip.tips, opened)
        # Tk matches a key's case, and Windows gives a capital S with Shift or Caps Lock (measured 2026-10-28). Tk
        # drops made-up key events for a window without the keyboard, which a harness's window has not: the
        # bindings themselves are checked.
        small, capital = root.bind("<Control-s>"), root.bind("<Control-S>")
        check("Ctrl+S bound with a small s and with a capital (Shift, Caps Lock)", bool(small) and bool(capital), (small, capital))

        # 31.9: the keyboard given back at the start (real: run_gui; here its rules), and taken by a turn of the wheel.
        check("31.9: nothing given back to no window, or to this one", not gui._hand_keyboard_back(root, 0)
              and not gui._hand_keyboard_back(root, gui._frame_of(root)))
        forced: list[str] = []
        foreground = gui._foreground_window
        root.focus_force = lambda: forced.append("forced")  # the person's keyboard left where it is
        try:
            gui._foreground_window = lambda: 12345  # another program's window has the keyboard
            wheel_over(w, app.canvases["cdn"], -1)
            check("a window the harness built takes nothing from a turn (run_gui alone turns it on)", forced == [], forced)
            app.wheel_takes_keyboard = True
            wheel_over(w, app.log, -1)
            check("turned on, as run_gui does: a turn over the window takes the keyboard", forced == ["forced"], forced)
            gui._foreground_window = lambda: gui._frame_of(root)
            wheel_over(w, app.log, -1)
            check("... and nothing more while it has it", forced == ["forced"], forced)
        finally:
            gui._foreground_window = foreground
            del root.focus_force
            app.wheel_takes_keyboard = False
            wheel_stopped(w)

        # 31.10: More's window over the window, on its monitor.
        areas = [(0, 0, 3840, 2100), (948, -3840, 3108, -60)]  # Buddug's primary and Terry's monitor 2
        root.geometry("1728x972+988+-3800")
        root.update()
        x, y = map(int, re.fullmatch(r"680x600\+(-?\d+)\+(-?\d+)", gui._over_window(root, 680, 600, areas)).groups())
        check("31.10: More's window over the window's middle, on the window's monitor", 948 <= x and x + 700 <= 3108
              and -3840 <= y and y + 650 <= -60 and abs(x - (988 + 1728 // 2 - 350)) < 30, (x, y))
        root.geometry("1728x972+2400+-3800")  # partly off the monitor's right edge: kept inside it
        root.update()
        x, _y = map(int, re.fullmatch(r"680x600\+(-?\d+)\+(-?\d+)", gui._over_window(root, 680, 600, areas)).groups())
        check("kept whole inside that monitor", x + 680 + 2 * 9 <= 3108 + 1, x)
        root.geometry(SIZE)
        root.update()
        app._show_topic("debt")
        root.update()
        topic = app.topic_windows["debt"]
        outer = gui._outer_rect(topic.winfo_width(), topic.winfo_height(), topic.winfo_x(), topic.winfo_y(), gui._window_frame())
        real = monitors.monitor_work_areas()
        mine = monitors.monitor_of(gui._outer_rect(*map(int, gui._GEOMETRY_PATTERN.match(root.geometry()).groups()),
                                                gui._window_frame()), real) if real else None
        check("More's window opened on the window's monitor", mine is None or monitors.monitor_of(outer, real) == mine, (outer, mine))
        topic.destroy()

    with window(f"-c -s:2001 {END}", size=placed("1728x640")) as w:
        canvas = next(slave for slave in w.app._scroll.master.grid_slaves() if isinstance(slave, tk.Canvas))
        panel = canvas.nametowidget(canvas.itemcget(canvas.find_all()[0], "window"))
        w.until(lambda: canvas.winfo_height() > 1 and int(str(canvas.cget("scrollregion")).split()[3]) == panel.winfo_reqheight())
        region = int(str(canvas.cget("scrollregion")).split()[3])
        check("a short window: the column's scroll region reaches its controls' foot (a block grown after the first fit)",
              region == panel.winfo_reqheight() > canvas.winfo_height(), (region, panel.winfo_reqheight(), canvas.winfo_height()))

    with window(f"-c --no-hover {END}") as w:
        box = w.app.flag_boxes["gdp"]
        box.event_generate("<Enter>")
        w.root.update()
        check("31.7: a window started with --no-hover: no tip over a control with an ⓘ from the start",
              not w.app.flag_vars["hover"].get() and gui._Tooltip.shown is None)
        box.event_generate("<Leave>")


def check_batch33(check: Check) -> None:
    """Batch 33: the window's saves by the one rule: a name no file has offered; a name picked replaced; one held numbered."""
    folder = temp_folders.make("verify_gui_b33")
    log_name = gui.saved_log_name
    try:
        with window(f"-c -s:2015 {END}") as w:
            app = w.app
            app._save_folder = str(folder)
            asked: list[dict] = []

            def save(how: Callable[[], None], name: str | None = None) -> dict:
                """``how`` with its dialog answered by ``name`` in the folder (None: the name offered, as typed); what the dialog was given."""
                def answer(**kwargs) -> str:
                    asked.append(kwargs)
                    if name:
                        return str(folder / name)
                    typed, extension = kwargs["initialfile"], kwargs["defaultextension"]
                    return str(folder / (typed if Path(typed).suffix == extension else f"{typed}{extension}"))
                dialog = gui.filedialog.asksaveasfilename
                gui.filedialog.asksaveasfilename = answer
                try:
                    how()
                finally:
                    gui.filedialog.asksaveasfilename = dialog
                return asked[-1]

            app.export_type.set("PNG image")
            figure, drawn = app.figures["cdn"]
            stem = frontend.saved_export_name("cdn", drawn, "")
            chart = folder / f"{stem}.png"
            numbered = folder / f"{stem}_1.png"
            first = save(app._export_chart)
            check("Export chart: the chart's name offered where no file has it, and written",
                  first.get("initialfile") == stem and same_dots(chart.read_bytes(), app.pngs["cdn"]), first.get("initialfile"))
            check("the status line names the file", app.status.get() == f"Exported {chart.as_posix()}"
                  or app.status.get() == f"Exported {chart}", app.status.get())
            second = save(app._export_chart, chart.name)
            check("again: the next name offered (the window's own file there), the same name picked: replaced, no _1",
                  second.get("initialfile") == f"{stem}_1" and not numbered.exists() and same_dots(chart.read_bytes(), app.pngs["cdn"]),
                  (second.get("initialfile"), sorted(path.name for path in folder.iterdir())))
            theirs = folder / "theirs.png"
            theirs.write_bytes(b"another program's")
            save(app._export_chart, theirs.name)
            check("a file already there, picked (Windows asked first): replaced", same_dots(theirs.read_bytes(), app.pngs["cdn"]))
            held = open(chart, "rb")  # Python opens without sharing deletion: Windows refuses to replace it
            try:
                save(app._export_chart, chart.name)
            finally:
                held.close()
            status = app.status.get()
            check("a file held: left as it was, the chart written as _1", numbered.exists() and same_dots(numbered.read_bytes(), app.pngs["cdn"]),
                  sorted(path.name for path in folder.iterdir()))
            check("the status line says so, and names _1", status.startswith("Held by another program:") and numbered.name in status, status)
            check("the message log too", "Held by another program:" in app.log.get("1.0", "end-1c"))
            check("no temporary file left", not list(folder.glob("*.tmp")), sorted(path.name for path in folder.iterdir()))

            gui.saved_log_name = lambda _when: "ratesplot_log_2026-10-28_1507.txt"
            (folder / "ratesplot_log_2026-10-28_1507.txt").write_bytes(b"an earlier window's")
            offered = save(app._save_log)
            written = folder / "ratesplot_log_2026-10-28_1507_1.txt"
            check("Save log file: the log's name there, so _1 offered (its time not counted on)",
                  offered.get("initialfile") == written.name, offered.get("initialfile"))
            data = written.read_bytes() if written.exists() else b""
            check("the log written there, as shown, with Windows line ends",
                  data.decode("utf-8").replace("\r\n", "\n") == app.log.get("1.0", "end-1c")
                  and data.count(b"\n") == data.count(b"\r\n") > 0, len(data))
            check("the earlier file kept", (folder / "ratesplot_log_2026-10-28_1507.txt").read_bytes() == b"an earlier window's")
            check("the status line names the file", written.name in app.status.get(), app.status.get())
    finally:
        gui.saved_log_name = log_name


def check_batch30(check: Check) -> None:
    """Batch 30: the master currency's box in each nation's panel, one ticked at most, greyed by its rules; the charts converted."""
    # An ⓘ's panel kept on the ⓘ's monitor (gui._beside): a primary 1920x1080 and one above it at negative y, as Buddug's.
    frame = gui._window_frame()
    areas = [(0, 0, 1920, 1040), (988, -3840, 3548, -2440)]
    check("an ⓘ's panel above the primary: right of the ⓘ, its top level with it, not on the primary's top edge",
          gui._beside((1500, -3000, 1514, -2986), 300, 120, areas, (1920, 1080)) == "+1520+-3000")
    check("... at its monitor's right and bottom edges, moved in", gui._beside((3500, -2460, 3514, -2446), 300, 120, areas, (1920, 1080))
          == f"+{3548 - 300 - frame[0] - frame[2]}+{-2440 - 120 - frame[1] - frame[3]}")
    check("... with no monitors known, inside the primary screen as before",
          gui._beside((1500, -3000, 1514, -2986), 300, 120, [], (1920, 1080)) == "+1520+0")
    with window(f"{FOUR} --na:ca,us -s:2010 {END}") as w:
        app, root = w.app, w.root

        def ticks() -> dict[str, tuple[bool, bool]]:
            return {key: (app.master_vars[key].get(), not enabled(box)) for key, box in app.master_boxes.items()}

        def tick(key: str, on: bool) -> None:
            app.master_vars[key].set(on)
            app._master_ticked(next(nation for nation in NATIONS if nation.key == key))
            w.settle()

        labels = {key: str(box.cget("text")) for key, box in app.master_boxes.items()}
        check("a box in each nation's panel, its own currency's code", labels == {
            "cdn": "Use CAD as the master currency", "us": "Use USD as the master currency",
            "uk": "Use GBP as the master currency", "de": "Use EUR as the master currency", "fr": "Use EUR as the master currency",
            "pt": "Use EUR as the master currency", "it": "Use EUR as the master currency",
            "es": "Use EUR as the master currency", "nl": "Use EUR as the master currency",
            "jp": "Use JPY as the master currency", "au": "Use AUD as the master currency",
            "fi": "Use EUR as the master currency", "ie": "Use EUR as the master currency",
            "dk": "Use DKK as the master currency", "no": "Use NOK as the master currency",
            "kr": "Use KRW as the master currency", "in": "Use INR as the master currency",
            "cn": "Use CNY as the master currency", "mx": "Use MXN as the master currency", "za": "Use ZAR as the master currency",
            "br": "Use BRL as the master currency", "ch": "Use CHF as the master currency", "se": "Use SEK as the master currency", "nz": "Use NZD as the master currency", "is": "Use ISK as the master currency",
            "pl": "Use PLN as the master currency", "cz": "Use CZK as the master currency", "hu": "Use HUF as the master currency", "ro": "Use RON as the master currency", "eu": "Use EUR as the master currency",
            "xau": "Use Gold as the master currency", "xag": "Use Silver as the master currency",
            "xpt": "Use Platinum as the master currency", "xpd": "Use Palladium as the master currency",
            "wti": "Use WTI crude oil as the master currency", "brt": "Use Brent crude oil as the master currency", "gsl": "Use NYH gasoline as the master currency", "dsl": "Use NYH diesel as the master currency", "hhg": "Use Henry Hub NG as the master currency",
            "wcs": "Use WCS crude oil as the master currency", "aec": "Use AECO NG as the master currency",
            "cpr": "Use Copper as the master currency", "wht": "Use Wheat as the master currency", "ric": "Use Rice as the master currency", "soy": "Use Soybeans as the master currency", "maz": "Use Maize as the master currency", "eug": "Use Europe NG as the master currency", "lng": "Use Japan LNG as the master currency", "alu": "Use Aluminium as the master currency", "nkl": "Use Nickel as the master currency", "znc": "Use Zinc as the master currency", "led": "Use Lead as the master currency", "tin": "Use Tin as the master currency", "iro": "Use Iron ore as the master currency", "coa": "Use Coal as the master currency", "cof": "Use Coffee as the master currency", "coc": "Use Cocoa as the master currency", "sug": "Use Sugar as the master currency", "ctn": "Use Cotton as the master currency", "bee": "Use Beef as the master currency",
            # A share index's tab has the box of the currency it is quoted in (batch 57, call 30).
            **{nation.key: f"Use {nation.currency} as the master currency" for nation in EQUITIES},
            **{company.key: f"Use {company.name} as the master currency" for company in COMPANIES}}, labels)

        def title_row(nation) -> list[str]:
            """The panel's title (its labelwidget): each widget's text, left to right, and whether the box and ⓘ are its own."""
            panel = next(child for child in app.tabs[nation.key].winfo_children() if isinstance(child, ttk.LabelFrame))
            title = root.nametowidget(panel.cget("labelwidget"))
            row = sorted(title.grid_slaves(), key=lambda widget: int(widget.grid_info()["column"]))
            return [str(widget.cget("text")) for widget in row] + [
                row[1:] == [app.master_boxes[nation.key], app.info_marks[f"{nation.key}:master"]]]

        # Batch 54.4 (Terry, 2026-12-15: "Move the ‘Use XXX as the master currency’ tick box to the same line as the
        # ‘<tab-nation> only’ label, and just to the right of it"): the panel's title, the box, its ⓘ.
        rows = {nation.key: title_row(nation) for nation in TRUE_NATIONS}
        check("each box in its panel's title, right of “<nation> only”, its ⓘ after it", all(
            row == [f"{nation.name} only", labels[nation.key], "ⓘ", True] for nation, row in zip(TRUE_NATIONS, rows.values())), rows)
        check("none ticked, none greyed with two nations", all(t == (False, False) for t in ticks().values()), ticks())
        tick("us", True)
        check("the U.S.' ticked: --master:USD, the others unticked", "--master:USD" in w.command_tokens()
              and ticks() == {"cdn": (False, False), "us": (True, False), "uk": (False, False), "de": (False, False), "fr": (False, False),
                              "pt": (False, False), "it": (False, False), "es": (False, False),
                              "nl": (False, False), "jp": (False, False), "au": (False, False), "fi": (False, False),
                              "ie": (False, False), "dk": (False, False), "no": (False, False), "kr": (False, False), "in": (False, False), "cn": (False, False), "mx": (False, False), "za": (False, False), "br": (False, False), "ch": (False, False), "se": (False, False), "nz": (False, False), "is": (False, False), "pl": (False, False), "cz": (False, False), "hu": (False, False), "ro": (False, False), "eu": (False, False),
                              "xau": (False, False), "xag": (False, False), **dict.fromkeys(("xpt", "xpd", "wti", "brt", "gsl", "dsl", "hhg", "cpr", "wht", "ric", "soy", "maz", "eug", "lng", "alu", "nkl", "znc", "led", "tin", "iro", "coa", "cof", "coc", "sug", "ctn", "bee", "wcs", "aec"), (False, False)),
                              # The U.S. index's box shows the one text too, as the euro nations' share EUR (batch 57, call 30).
                              **dict.fromkeys((*EQUITY_KEYS, *COMPANY_KEYS), (False, False)), "equs": (True, False)}, ticks())
        figure = app.figures["cdn"][0]
        check("the Canadian chart drawn in U.S. dollars, the rate on its axis", figure.axes[1].get_ylabel().startswith("Nominal USD (at ")
              and any(label.get_text().startswith("US$") for label in figure.axes[1].get_yticklabels()), figure.axes[1].get_ylabel())
        check("its charts the written line's", w.written_draws_the_same(("cdn", "us")))
        tick("cdn", True)
        check("Canada's ticked: --master:CAD, the U.S.' unticked", "--master:CAD" in w.command_tokens()
              and ticks()["us"] == (False, False) and ticks()["cdn"] == (True, False), ticks())
        w.tick("relative", True)
        w.settle()
        check("under % of GDP: every box greyed, Canada's still ticked, left off the command line",
              all(greyed for _ticked, greyed in ticks().values()) and ticks()["cdn"] == (True, True)
              and not any(t.startswith("--master") for t in w.command_tokens()), (ticks(), w.command_tokens()))
        app.info_marks["cdn:master"].event_generate("<Button-1>")
        root.update()
        key, tip, reason = app.info_shown
        check("its ⓘ: the tip, why it is greyed, and More", key == "cdn:master" and "Master currency:" in tip
              and reason == "Greyed because % of GDP is in effect, and a share of GDP is in no currency.", app.info_shown)
        # Found 2026-10-29 by Terry: on a monitor above the primary the panel came up on the primary's top edge.
        areas = monitors.monitor_work_areas()
        panel = app.info_panel
        w.until(lambda: panel.winfo_width() > 1)
        panel_rect = (panel.winfo_rootx(), panel.winfo_rooty(), panel.winfo_rootx() + panel.winfo_width(), panel.winfo_rooty() + panel.winfo_height())
        root_rect = (root.winfo_rootx(), root.winfo_rooty(), root.winfo_rootx() + root.winfo_width(), root.winfo_rooty() + root.winfo_height())
        check("the ⓘ's panel on the window's own monitor", not areas or monitors.monitor_of(panel_rect, areas) == monitors.monitor_of(root_rect, areas),
              (panel_rect, root_rect))
        more = next(widget for widget in all_widgets(app.info_panel) if widget.winfo_class() == "TButton" and widget.cget("text") == "More")
        more.invoke()
        root.update()
        check("More opens the master currency's page", "master-currency" in app.topic_windows
              and app.topic_windows["master-currency"].title() == "The master currency", sorted(app.topic_windows))
        w.tick("relative", False)
        w.settle()
        check("-r unticked: the master back, --master:CAD", "--master:CAD" in w.command_tokens() and ticks()["cdn"] == (True, False))
        w.tick("cdn", False)
        w.settle()
        check("Canada unticked: one nation, the boxes greyed, Canada's tick kept, nothing written",
              all(greyed for _ticked, greyed in ticks().values()) and ticks()["cdn"][0]
              and not any(t.startswith("--master") for t in w.command_tokens()), (ticks(), w.command_tokens()))
        w.tick("cdn", True)
        w.settle()
        app._reset()
        w.settle()
        check("Reset: no master, none ticked", not any(ticked for ticked, _greyed in ticks().values())
              and not any(t.startswith("--master") for t in w.command_tokens()), ticks())


def check_batch39(check: Check) -> None:
    """Batch 39: a window opened from what is remembered, on the real monitors: as it was while they are the same; moved and shrunk when not."""
    real_areas, real_bounds = monitors.monitor_work_areas(), monitors.monitor_bounds()
    if not real_areas:
        check("no monitors known (not Windows): nothing to check", True)
        return
    frame = gui._window_frame()
    home = monitors.monitor_of((PLACE[0], PLACE[1], PLACE[0] + 100, PLACE[1] + 100), real_areas)

    def opened(state: dict) -> tuple[str, str, tuple[int, int, int, int]]:
        """The geometry a real window is given from ``state``, what it reads back, and its real rectangle by its frame."""
        root = tk.Tk()
        try:
            geometry = gui._initial_geometry(root, state)
            root.geometry(geometry)
            for _ in range(10):
                root.update()
            match = gui._GEOMETRY_PATTERN.match(root.geometry())
            return geometry, root.geometry(), gui._outer_rect(*map(int, match.groups()), frame)
        finally:
            root.destroy()

    # The monitors unchanged: a window across the edge of the monitor stays as it was (the ruling of 2026-10-12).
    wide = f"{home[2] - home[0] + 400}x700+{home[0] + 100}+{home[1] + 100}"
    same = {"geometry": wide, "monitor": list(home), "monitors": [list(rect) for rect in real_bounds]}
    geometry, shown, _outer = opened(same)
    check("the monitors unchanged: a window wider than its monitor opens as it was", geometry == wide and shown == wide, (wide, geometry, shown))
    geometry, shown, _outer = opened({"geometry": wide, "monitor": list(home)})
    check("settings of before batch 39, its monitor there: as it was", geometry == wide and shown == wide, (wide, geometry, shown))

    # The monitors said to be others: moved, then shrunk, on the monitor holding most of it, the real window where it is told.
    changed = {**same, "monitors": [[0, 0, 640, 480]]}
    geometry, shown, outer = opened(changed)
    check("the monitors changed: the window told is the window shown", geometry == shown, (geometry, shown))
    check("... all of it on its monitor", outer[0] >= home[0] and outer[1] >= home[1] and outer[2] <= home[2] and outer[3] <= home[3], (outer, home))
    width, height = map(int, gui._GEOMETRY_PATTERN.match(shown).groups()[:2])
    check("... its shape kept, within a pixel", abs(width / height - (home[2] - home[0] + 400) / 700) < 2 * width / height / height, shown)
    check("... shrunk only as far as that: its width fills the monitor", outer[2] - outer[0] >= home[2] - home[0] - 1, (outer, home))

    # A window that fits, the monitors changed: left as it is.
    fits = f"800x600+{home[0] + 100}+{home[1] + 100}"
    geometry, shown, _outer = opened({"geometry": fits, "monitor": list(home), "monitors": [[0, 0, 640, 480]]})
    check("the monitors changed, a window that fits: as it was", geometry == fits and shown == fits, (fits, geometry, shown))

    # What the window saves, read back: the monitors, and so the same window at the next start.
    with window("-c -s:2020", placed("900x600")) as w:
        set_boxes(w.app, True)
        w.app._remember()
        state, _note, _path = frontend.load_state()
    check("the settings hold every monitor", sorted(tuple(rect) for rect in state.get("monitors", [])) == sorted(real_bounds), state.get("monitors"))
    check("... and the window's own, as before", state.get("monitor") == list(home), state.get("monitor"))
    geometry, shown, _outer = opened(state)
    check("the next start from them: the same size and place", geometry == placed("900x600") and shown == geometry, (geometry, shown))
    # Maximized, the monitors changed: its normal size and place are the ones fitted (run_gui zooms it on that monitor).
    root = tk.Tk()
    try:
        root.geometry(gui._initial_geometry(root, changed))
        root.state("zoomed")
        for _ in range(10):
            root.update()
        check("maximized from the moved window: on that monitor", monitors.monitor_of((root.winfo_rootx(), root.winfo_rooty(), root.winfo_rootx() + 100, root.winfo_rooty() + 100), real_areas) == home,
              root.geometry())
    finally:
        root.destroy()


# The groups in the order they run; --group picks some by these names.
def check_batch132(check: Check) -> None:
    """Batch 13.2: constant prices combine with per capita, -r unticks both; the written line draws what the window shows."""
    with window(f"-c -s:2015 {END}") as w:
        app = w.app
        w.tick("per-capita", True)
        w.tick("constant", True)
        w.settle()
        flags = {name: app.flag_vars[name].get() for name in ("relative", "per-capita", "constant")}
        check("constant prices and per capita ticked together", flags == {"relative": False, "per-capita": True, "constant": True}, flags)
        check("--constant and --per-capita written", {"--constant", "--per-capita"} <= set(w.command_tokens()), w.command_tokens())
        check("its chart the written line's", w.written_draws_the_same(("cdn",)))
        w.tick("relative", True)
        w.settle()
        flags = {name: app.flag_vars[name].get() for name in ("relative", "per-capita", "constant")}
        check("-r unticks both", flags == {"relative": True, "per-capita": False, "constant": False}, flags)
        w.tick("constant", True)
        w.settle()
        flags = {name: app.flag_vars[name].get() for name in ("relative", "per-capita", "constant")}
        check("constant prices untick -r", flags == {"relative": False, "per-capita": False, "constant": True}, flags)


def check_batch23(check: Check) -> None:
    """Batch 23: “Balance of payments” and its pairs, one at a time: ticking one unticks the other; the chart the written line's."""
    with window(f"-u --pay -s:1990 {END}") as w:
        app = w.app
        editor = app.choice_editors["payments-items"]

        def pair(value: str, on: bool) -> None:
            editor.boxes[value].set(on)
            editor.box_changed(value)
            w.settle()

        check("“Balance of payments” ticked, the current account its pair, --pay written", app.flag_vars["payments"].get()
              and [value for value, variable in editor.boxes.items() if variable.get()] == ["current"]
              and any(token.startswith("--pay") for token in w.command_tokens()), w.command_tokens())
        check("the U.S. chart draws the current account's credits and debits", {line.get_label() for axis in app.figures["us"][0].axes
              for line in axis.get_lines()} >= {"TTM Current Account Credits", "TTM Current Account Debits"})
        pair("trade", True)
        check("ticking trade unticks the current account; :trade written", [value for value, variable in editor.boxes.items() if variable.get()] == ["trade"]
              and any(token.endswith(":trade") for token in w.command_tokens()), w.command_tokens())
        check("the chart draws exports and imports, the written line's", {line.get_label() for axis in app.figures["us"][0].axes
              for line in axis.get_lines()} >= {"TTM Exports", "TTM Imports"} and w.written_draws_the_same(("us",)))
        pair("trade", False)
        check("the last pair stays ticked", editor.boxes["trade"].get(), app.status.get())
        w.tick("payments", False)
        w.settle()
        check("“Balance of payments” unticked: its pairs greyed, nothing of it written", not enabled(editor.widgets[0])
              and not any(token.startswith("--pay") for token in w.command_tokens()), w.command_tokens())


def check_batch262(check: Check) -> None:
    """Batch 26.2 (decision 147): “Compare the nations” under Country selection; the comparison's block, headed, on its tab alone; there, no curves or rates, their values kept."""
    with window(f"-c -u -s:2015 {END}") as w:
        app = w.app
        frames = app.block_frames

        def shown() -> list[str]:
            """The blocks packed now, in the column's order."""
            packed = frames["country"].master.pack_slaves()
            return [key for frame in packed for key, own in frames.items() if own is frame]

        # A company's own block (14.1) stands on a company's tab alone (the group "companies").
        every = [key for key in frames if key not in frontend.COMPANIES_ONLY_BLOCKS]
        nations_tab = [key for key in every if key not in frontend.COMPARE_ONLY_BLOCKS]  # the base nation's too since 26.3
        check("on a nation's tab every block but the comparison's, in order", shown() == nations_tab, shown())
        box = app.flag_boxes["compare"]
        check("“Compare the nations” in Country selection's block", str(box).startswith(str(frames["country"]) + "."), str(box))
        w.tick("debt", True)
        w.settle()
        w.tick("compare", True)
        w.settle()
        check("“Compare the nations” ticked: its tab current once drawn", app._current_tab_key() == "compare", app._current_tab_key())
        # Since batch 51.2 the nations' measure of amounts is left out there too, the comparison's own in its place.
        check("on it, the comparison's block; no curves' or rates' block, nor the nations' measure (51.2), the order kept",
              shown() == [key for key in every if key not in ("curves", "rates", "units")], shown())
        editor = app.choice_editors["compare-measure"]
        labels = {widget.cget("text") for widget in editor.widgets}
        check("its boxes named in full", {"Public debt", "TTM GDP", "TTM interest paid on public debt"} <= labels, sorted(labels))
        headings = ["Bond yields", "Real bond yields (inflation-linked)", "Other measures"]
        # Each heading its group's since batch 51.2 (``gui._ChoicesEditor.headings``).
        heading_labels = [head.winfo_children()[0] for head in editor.headings]
        texts = [label.cget("text") for label in heading_labels]
        check("its three headings, in order", [text for text in texts if text in headings] == headings, texts[:8])
        greys = [str(label.cget("foreground")) for label in heading_labels if label.cget("text") in headings]
        check("… in the text's own colour, not grey (batch 50.1)", greys == ["", "", ""], greys)
        app.notebook.select(app.tabs["cdn"])
        w.pump(5)
        check("back on Canada's tab: the curves' block again, debt still ticked; no comparison block",
              shown() == nations_tab and app.flag_vars["debt"].get(), shown())


def check_batch263(check: Check) -> None:
    """Batch 26.3 (decision 147): “Base nation” and its nations' boxes on the tab Compare, the U.S. by default; the chart against it, flat at 0."""
    with window(f"-c -u -s:2015 --com {END}") as w:
        app = w.app
        app.notebook.select(app.tabs["compare"])
        w.pump(5)
        frames = app.block_frames
        check("on the tab Compare, the base nation's block after the comparison's", "base" in frames and frames["base"].winfo_manager()
              and frames["country"].master.pack_slaves().index(frames["base"]) == frames["country"].master.pack_slaves().index(frames["compare"]) + 1)
        editor = app.choice_editors["base-nation"]
        check("its nations' boxes, the U.S. ticked, greyed while “Base nation” is unticked",
              [widget.cget("text") for widget in editor.widgets] == ["Canada", "United States", "United Kingdom", "Germany", "France", "Portugal", "Italy",
                                                                 "Spain", "Netherlands", "Czechia", "Denmark", "Finland", "Hungary", "Iceland", "Ireland", "Norway", "Poland", "Romania", "Sweden", "Switzerland", "European Union", "Japan", "Australia", "South Korea", "India", "China", "Mexico", "South Africa", "Brazil", "New Zealand",
                                                                 "Gold (troy oz)", "Silver (troy oz)", "Platinum (troy oz)", "Palladium (troy oz)", "Copper (tonne)", "Aluminium (tonne)", "Nickel (tonne)", "Zinc (tonne)", "Lead (tonne)", "Tin (tonne)", "Iron ore (tonne)", "WTI crude oil (barrel)", "Brent crude oil (barrel)", "WCS crude oil (barrel)", "NYH gasoline (U.S. gallon)", "NYH diesel (U.S. gallon)", "Henry Hub NG (MMBtu)", "AECO NG (MMBtu)",
                                                                 "Europe NG (MMBtu)", "Japan LNG (MMBtu)", "Coal (tonne)", "Wheat (tonne)", "Rice (tonne)", "Soybeans (tonne)", "Maize (tonne)", "Coffee (kg)", "Cocoa (kg)", "Sugar (kg)", "Cotton (kg)", "Beef (kg)"]
              and [value for value, variable in editor.boxes.items() if variable.get()] == ["us"]
              and not any(enabled(widget) for widget in editor.widgets))
        w.tick("base", True)
        w.settle()
        title = app.figures["compare"][0].axes[0].get_title() or " ".join(text.get_text() for text in app.figures["compare"][0].texts)
        greyed = [widget.cget("text") for widget in editor.widgets if not enabled(widget)]
        check("ticked: --base written, the nations' boxes live, the metals' greyed (54.13: the exchange rates' alone), the title naming the U.S.",
              "--base" in w.command_tokens() and greyed == ["Gold (troy oz)", "Silver (troy oz)", "Platinum (troy oz)", "Palladium (troy oz)", "Copper (tonne)", "Aluminium (tonne)", "Nickel (tonne)", "Zinc (tonne)", "Lead (tonne)", "Tin (tonne)", "Iron ore (tonne)", "WTI crude oil (barrel)", "Brent crude oil (barrel)", "WCS crude oil (barrel)", "NYH gasoline (U.S. gallon)", "NYH diesel (U.S. gallon)", "Henry Hub NG (MMBtu)", "AECO NG (MMBtu)",
                                                                 "Europe NG (MMBtu)", "Japan LNG (MMBtu)", "Coal (tonne)", "Wheat (tonne)", "Rice (tonne)", "Soybeans (tonne)", "Maize (tonne)", "Coffee (kg)", "Cocoa (kg)", "Sugar (kg)", "Cotton (kg)", "Beef (kg)"] and "(base: United States)" in title,
              (w.command_tokens(), greyed, title))
        editor.boxes["gb"].set(True)
        editor.box_changed("gb")
        w.settle()
        check("the UK ticked: the U.S. unticked, --base:gb written", [value for value, variable in editor.boxes.items() if variable.get()] == ["gb"]
              and "--base:gb" in w.command_tokens(), w.command_tokens())
        figure = app.figures["compare"][0]
        flat = list(figure.axes[0].get_lines())
        uk = [line for line in flat if (export.series_of(line) or ("",))[0].startswith("United Kingdom")]
        check("the UK's curve flat at 0, its exported name saying against whom", uk and all(
            np.nanmax(np.abs(np.asarray(line.get_xydata(), dtype=float)[:, 1])) == 0 for line in uk)
              and all("less United Kingdom" in export.series_of(line)[0] or export.series_of(line)[0].endswith(", the base")
                      for line in flat if export.series_of(line)),
              [export.series_of(line) for line in flat][:4])
        w.tick("compare", False)
        w.settle()
        check("“Compare the nations” unticked: “Base nation” greyed", not enabled(app.flag_boxes["base"]))


def check_batch545(check: Check) -> None:
    """Batch 54.5 (a) (decision 216): the yields less target and less later inflation on the tab Compare; t10 for the U.S., the UK and Germany too, Denmark left off; the years to come in finer dots."""

    def drawn(app) -> tuple[str, list[str], list[str]]:
        """The comparison's title (with its dates), its curves' names in the legend, and the dash patterns of its lines with data."""
        figure = app.figures["compare"][0]
        title = figure.axes[0].get_title() or " ".join(text.get_text() for text in figure.texts)
        legends = [ax.get_legend() for ax in figure.axes if ax.get_legend() is not None] + list(figure.legends)
        names = [text.get_text() for legend in legends for text in legend.get_texts()]
        styles = sorted({str(line.get_linestyle()) for line in figure.axes[0].get_lines() if export.series_of(line)})
        return title, names, styles

    with window(f"--na:ca,us,gb,de,dk -s:2015 --com {END}") as w:
        app = w.app
        app.notebook.select(app.tabs["compare"])
        w.pump(5)
        editor = app.choice_editors["compare-measure"]
        heads = [head.winfo_children()[0].cget("text") for head in editor.headings]
        rows = {head: [widget.cget("text") for widget in flow.frame.winfo_children()] for head, flow in zip(heads, editor.flows)}
        check("two groups after the real yields: t5 to t30 and i5 to i30, under their headings",
              rows.get("Bond yields less inflation target") == ["t5", "t7", "t10", "t20", "t30"]
              and rows.get("Bond yields less later inflation") == ["i5", "i7", "i10", "i20", "i30"], rows)
        editor.boxes["t10"].set(True)
        editor.box_changed("t10")
        w.settle()
        title, names, styles = drawn(app)
        check("t10 ticked: --compare:t10 written; the U.S., the UK and Germany drawn, Denmark left off; solid; the title's words",
              "--compare:t10" in w.command_tokens() and title.startswith("Canadian, US, UK & German 10-Year Yields Less Target ")
              and names == ["Canada", "United States", "United Kingdom", "Germany"] and styles == ["-"],
              (w.command_tokens(), title, names, styles))
        editor.boxes["i10"].set(True)
        editor.box_changed("i10")
        w.settle()
        title, names, styles = drawn(app)
        check("i10 ticked: every nation, Denmark too; the years to come in finer dots, the legend's grey entry at the one target",
              "--compare:i10" in w.command_tokens() and title.startswith("Canadian, US, UK, German & Danish 10-Year Yields Less Later Inflation ")
              and names[-1] == "Years to come at the 2% target" and len(styles) == 2, (title, names, styles))


def check_batch545b(check: Check) -> None:
    """Batch 54.5 (b) (decision 216): the spreads on the tab Compare, under their heading; each nation with both terms drawn, no shading, a 0 line; a typed pair a box of a row "other"."""

    def drawn(app) -> tuple[str, list[str], int, int, str]:
        """The comparison's title (with its dates), its legend's names, its shaded areas, its 0 lines and its left axis's label."""
        figure = app.figures["compare"][0]
        ax = figure.axes[0]
        title = ax.get_title() or " ".join(text.get_text() for text in figure.texts)
        legends = [each.get_legend() for each in figure.axes if each.get_legend() is not None] + list(figure.legends)
        names = [text.get_text() for legend in legends for text in legend.get_texts()]
        zeros = [line for line in ax.get_lines() if not export.series_of(line) and [float(y) for y in line.get_ydata()] == [0.0, 0.0]]
        return title, names, len(ax.collections), len(zeros), ax.get_ylabel()

    with window(f"--na:ca,us,es,de -s:2015 --com {END}") as w:
        app = w.app
        app.notebook.select(app.tabs["compare"])
        w.pump(5)
        editor = app.choice_editors["compare-measure"]
        heads = [head.winfo_children()[0].cget("text") for head in editor.headings]
        rows = {head: [widget.cget("text") for widget in flow.frame.winfo_children()] for head, flow in zip(heads, editor.flows)}
        check("a group after the yields less later inflation: the twelve pairs the nations' lists offer, under its heading",
              heads.index("Bond yield spreads") == heads.index("Bond yields less later inflation") + 1
              and rows.get("Bond yield spreads") == ["10y–2y", "10y–3m", "30y–10y", "2y–3m", "5y–2y", "30y–2y", "10y–5y",
                                                    "20y–10y", "20y–5y", "10y–3y", "10y–1y", "5y–3y"], rows)
        editor.boxes["10y-2y"].set(True)
        editor.box_changed("10y-2y")
        w.settle()
        title, names, shaded, zeros, label = drawn(app)
        check("10y-2y ticked: --compare:10y-2y written; Canada, the U.S. and Germany drawn, Spain left off; no shading, a 0 line",
              "--compare:10y-2y" in w.command_tokens() and title.startswith("Canadian, US & German 10Y–2Y Spreads ")
              and names == ["Canada", "United States", "Germany"] and shaded == 0 and zeros == 1 and label == "Yield Spread (%)",
              (w.command_tokens(), title, names, shaded, zeros, label))
    with window(f"--na:ca,us,es,de -s:2015 --com:7y-1m {END}") as w:
        app = w.app
        app.notebook.select(app.tabs["compare"])
        w.pump(5)
        w.settle()
        editor = app.choice_editors["compare-measure"]
        heads = [head.winfo_children()[0].cget("text") for head in editor.headings]
        ticked = [value for value, variable in editor.boxes.items() if variable.get()]
        title, names, _shaded, _zeros, _label = drawn(app)
        check("a pair no box offers (--compare:7y-1m): a box of a row “other”, ticked alone; Canada and the U.S. drawn",
              heads[-1] == "other" and ticked == ["7y-1m"] and title.startswith("Canadian & US 7Y–1M Spreads ")
              and names == ["Canada", "United States"], (heads, ticked, title, names))
    # Decision 227: Spain's panel offers 5y-3y, a box of its own after 10y-3y and 10y-5y; ticked, written for Spain.
    with window(f"--na:es --spreads -s:2015 {END}") as w:
        app = w.app
        editor = app.choice_editors["es:spread-pairs"]
        texts = [widget.cget("text") for widget in editor.widgets]
        editor.boxes["5y-3y"].set(True)
        editor.box_changed("5y-3y")
        w.settle()
        check("Spain's spreads: 10y–3y, 10y–5y and its own 5y–3y; 5y-3y ticked, written for Spain with 10y-3y",
              texts == ["10y–3y", "10y–5y", "5y–3y"] and "--es:spreads:10y-3y,5y-3y" in w.command_tokens(),
              (texts, w.command_tokens()))


def check_batch5415(check: Check) -> None:
    """Batch 54.15 (Terry, 2026-12-18): a box's field in the box's own cell, beside it where both fit, under it otherwise, at five widths."""
    with window(f"-c {END}", f"2100x972+{PLACE[0]}+{PLACE[1]}") as w:
        app = w.app
        w.pump(20)

        def cell_of(widget):
            while widget is not None and not isinstance(widget, gui._BoxAndField):
                widget = widget.master
            return widget

        def placed() -> dict[str, object]:
            """Each pair: in one cell, beside or under, and where the field stands from the box."""
            found: dict[str, object] = {}
            for name, field in (("auto-refresh", "auto-refresh-minutes"), ("regression", "regression-tolerance")):
                box, entry = app.flag_boxes[name], app.value_entries[field]
                cell = cell_of(box)
                one = cell is not None and cell is cell_of(entry)
                beside = None if cell is None else cell.beside
                if beside:  # on the box's line, right of it
                    where = abs(entry.winfo_rooty() - box.winfo_rooty()) <= 6 and entry.winfo_rootx() > box.winfo_rootx() + box.winfo_width()
                else:  # under the box, indented from its left edge
                    where = entry.winfo_rooty() >= box.winfo_rooty() + box.winfo_height() - 2 and entry.winfo_rootx() > box.winfo_rootx()
                found[name] = (one, beside, where)
            return found

        first = app._current_column_width()
        narrowest = int(app.paned.panecget(app.column, "minsize"))
        seen = {}
        # Each more column the refresh's block takes puts the minutes under their box again until there is room beside it: beside from 668 px, under
        # from 770, beside from 927, under from 961; with six columns, all on one row, beside from 1,415 on. "Wide" was the default and
        # 500 px until 2026-12-27, where both stood beside from 1,255 to 1,257 px alone: 757 px and 500 passed, 752 and 760 did not.
        for label, width in (("the narrowest", narrowest), ("the default", first), ("three columns", 800), ("the default and 500 px", first + 500), ("wide", 1450)):
            for _ in range(20):  # on a loaded machine a layout still to come puts the sash back: placed again until it stays
                app.paned.sash_place(0, width, 0)
                w.pump(30)
                if abs(app._current_column_width() - width) <= 4:
                    break
            found = seen[label] = placed()
            check(f"54.15, the column at {label} ({app._current_column_width()} px): the minutes and the tolerance each in "
                  "its box's cell, where it says it is", all(one and where for one, _beside, where in found.values()), found)
        check("54.15: at the default and wide, both beside their boxes", all(beside for width in ("the default", "wide") for _one, beside, _where in seen[width].values()), seen)
        check("... the minutes under theirs where the block has just taken a third column", seen["three columns"]["auto-refresh"] == (True, False, True), seen["three columns"])
        # The column's narrowest is set by wider blocks, so the box and its field still fit side by side there: the
        # block holding the refresh laid out as if too narrow for that, then as it is.
        app.paned.sash_place(0, first, 0)
        w.pump(20)
        pair = cell_of(app.flag_boxes["auto-refresh"])
        flow = next(flow for _key, flow in app.flows if any(cell is pair for cell, _wide in flow.cells))
        # Read as laid out, before Tk's next idle round: the block's own <Configure> would fit it to its width again.
        flow.fit(pair.least_width() + gui._block_overhead(flow.frame))
        box_at, field_at = pair.box.grid_info(), pair.field.grid_info()
        padx = tuple(int(part) for part in re.findall(r"\d+", str(field_at["padx"])))
        under = (pair.beside, int(box_at["row"]), int(field_at["row"]), int(field_at["column"]), padx)
        check("54.15: in a block too narrow for both side by side, the minutes under their box, in its cell, indented 22 px",
              under == (False, 0, 1, 0, (22, 0)) and flow.used_columns() == 1, (under, flow.used_columns()))
        flow.fit(flow.frame.winfo_width())
        w.pump(5)
        check("… laid out as it is again: beside", placed()["auto-refresh"] == (True, True, True), placed())


def check_batch543(check: Check) -> None:
    """Batch 54.3 (decision 216): “Base = total of tab nations” on Base nation's line, each unticking the other; the debt's shares of the nations' total, adding to 100; greyed for a yield and under per capita."""
    from ratesplot.changes import value_at  # the shares read as the chart reads them, a stepped piece's held

    with window(f"--na:ca,us,gb,de -s:2015 --com:debt {END}") as w:
        app = w.app
        app.notebook.select(app.tabs["compare"])
        w.pump(5)
        base, total = app.flag_boxes["base"], app.flag_boxes["base-total"]
        nations = app.choice_editors["base-nation"].widgets[0]
        check("“Base = total of tab nations” on Base nation's line, after it and above its nations' boxes",
              total.cget("text") == "Base = total of tab nations" and abs(total.winfo_rooty() - base.winfo_rooty()) <= 3
              and total.winfo_rootx() > base.winfo_rootx() and nations.winfo_rooty() > total.winfo_rooty() + 5
              and enabled(total) and not app.flag_vars["base-total"].get(),
              (total.cget("text"), base.winfo_rootx(), base.winfo_rooty(), total.winfo_rootx(), total.winfo_rooty(), nations.winfo_rooty()))
        w.tick("base-total", True)
        w.settle()
        figure = app.figures["compare"][0]
        ax = figure.axes[0]
        title = ax.get_title() or " ".join(text.get_text() for text in figure.texts)
        lines = [line for line in ax.get_lines() if export.series_of(line)]
        by_nation: dict[str, list] = {}
        for line in lines:
            by_nation.setdefault(export.series_of(line)[0].split(":")[0], []).append(line)
        last = min(float(np.nanmax(np.asarray(line.get_xydata(), dtype=float)[:, 0])) for line in lines) if lines else 0.0
        summed = sum(float(value_at(group, np.array([last]))[0]) for group in by_nation.values())
        check("ticked: --base-total written; four nations' shares on the left axis, adding to 100 %; the title and the axis say so",
              "--base-total" in w.command_tokens() and "--base" not in w.command_tokens()
              and sorted(by_nation) == ["Canada", "Germany", "United Kingdom", "United States"] and abs(summed - 100.0) < 1e-6
              and all(export.series_of(line)[0].endswith(", share of the nations' total") for line in lines)
              and "Aggregate Public Debt, Shares of Their Total" in title and ax.get_ylabel() == "Share of the nations' total (%)",
              (w.command_tokens(), sorted(by_nation), summed, title, ax.get_ylabel()))
        w.tick("base", True)
        w.settle()
        check("“Base nation” ticked: “Base = total of tab nations” unticked, --base written alone",
              app.flag_vars["base"].get() and not app.flag_vars["base-total"].get()
              and "--base" in w.command_tokens() and "--base-total" not in w.command_tokens(), w.command_tokens())
        w.tick("base-total", True)
        w.settle()
        check("“Base = total of tab nations” ticked again: “Base nation” unticked",
              app.flag_vars["base-total"].get() and not app.flag_vars["base"].get(), w.command_tokens())
        w.tick("compare-per-capita", True)
        w.settle()
        payloads, flags = app._snapshot()
        check("the comparison's Per capita ticked: greyed, its tick kept, the reason given",
              not enabled(total) and app.flag_vars["base-total"].get()
              and frontend.greyed_reason("base-total", payloads, flags) == "amounts per person do not add up across nations",
              frontend.greyed_reason("base-total", payloads, flags))
        w.tick("compare-per-capita", False)
        editor = app.choice_editors["compare-measure"]
        editor.boxes["10y"].set(True)
        editor.box_changed("10y")
        w.settle()
        figure = app.figures["compare"][0]
        title = figure.axes[0].get_title() or " ".join(text.get_text() for text in figure.texts)
        check("the 10-year yields compared: greyed, the yields drawn as they are",
              not enabled(total) and "Shares" not in title and title.startswith("Canadian, US, UK & German 10-Year Yields"), title)


def check_batch581(check: Check) -> None:
    """Batch 58.1: “As % of own revenue”: the measure drawn and written, GDP and the balance of payments greyed under it, its limits in percent, one percentage at a time, greyed without debt or interest; the comparison's shares of a total greyed."""
    with window(f"-u -s:2000 --no-yields --gdp --pay --debt:fn {END}") as w:
        app = w.app

        def title() -> str:
            figure = app.figures["us"][0]
            return figure.axes[0].get_title() or " ".join(text.get_text() for text in figure.texts)

        def ticked() -> dict[str, bool]:
            return {name: app.flag_vars[name].get() for name in options.NATION_UNITS if app.flag_vars[name].get()}

        width = app.column.winfo_reqwidth()
        app.payload_vars["us:top"].set("50t")
        w.settle()
        w.tick("own-revenue", True)
        w.settle()
        labels = [axis.get_ylabel() for axis in app.figures["us"][0].axes]
        check("ticked: written, the title and the right axis say so", "--own-revenue" in w.command_tokens() and "as % of Own TTM Revenue" in title() and "Percent of Own TTM Revenue (Log Scale)" in labels, (title(), labels))
        drawn = [line.get_label() for axis in app.figures["us"][0].axes for line in axis.get_lines() if not line.get_label().startswith("_")]
        check("the two levels' debt over their own revenue, neither GDP nor the balance of payments", drawn and all(label.endswith(" / Own TTM Revenue") for label in drawn), drawn)
        reasons = {name: frontend.greyed_reason(name, *app._snapshot()) for name in ("gdp", "payments")}
        check("GDP and the balance of payments greyed, their ticks kept, saying why", not any(enabled(app.flag_boxes[name]) for name in reasons)
              and app.flag_vars["gdp"].get() and app.flag_vars["payments"].get() and all("no government's" in reason for reason in reasons.values()), reasons)
        pairs = app.choice_editors["payments-items"]
        check("... and the pairs under it", not any(enabled(widget) for widget in pairs.widgets), [str(widget.state()) for widget in pairs.widgets])
        check("an amount in Top cleared as the axis turns to a percentage", w.text("us:top") == "", w.text("us:top"))
        check("its chart the written line's", w.written_draws_the_same(("us",)))
        w.typed("us:top", "900%")
        w.settle()
        check("Top taken in percent", "--us:top:900%" in w.command_tokens() and abs(app.figures["us"][0].axes[labels.index("Percent of Own TTM Revenue (Log Scale)")].get_ylim()[1] - 900) < 1e-6, w.command_tokens())
        for other in ("relative", "per-capita", "constant"):
            w.tick(other, True)
            w.settle()
            check(f"{other} ticked: own revenue unticked", ticked() == {other: True}, ticked())
            w.tick("own-revenue", True)
            w.settle()
            check(f"own revenue ticked: {other} unticked", ticked() == {"own-revenue": True}, ticked())
        w.tick("own-revenue", False)
        w.settle()
        check("unticked: GDP and the balance of payments live and drawn again", all(enabled(app.flag_boxes[name]) for name in ("gdp", "payments")) and all(enabled(widget) for widget in pairs.widgets)
              and any("GDP" in line.get_label() for axis in app.figures["us"][0].axes for line in axis.get_lines()))
        w.tick("own-revenue", True)
        w.tick("debt", False)
        w.settle()
        reason = frontend.greyed_reason("own-revenue", *app._snapshot())
        check("neither debt nor interest ticked: greyed, its tick kept, not in force", not enabled(app.flag_boxes["own-revenue"]) and app.flag_vars["own-revenue"].get() and "neither is ticked" in reason
              and any("GDP" in line.get_label() for axis in app.figures["us"][0].axes for line in axis.get_lines()), reason)
        check("the column no wider for the box", app.column.winfo_reqwidth() == width, (width, app.column.winfo_reqwidth()))
    with window(f"-c -u -s:2000 --com:debt --compare-own-revenue {END}") as w:
        app = w.app
        reason = frontend.greyed_reason("base-total", *app._snapshot())
        check("the debt compared as % of own revenue: “Base = total of tab nations” greyed, saying why", not enabled(app.flag_boxes["base-total"]) and "revenue" in reason, reason)


def check_own_prices_box(check: Check) -> None:
    """58.2: “Each level's own prices (U.S.)”: under “Inflation adjusted”, indented, the column no wider; greyed until that is ticked and where no U.S. debt or interest is drawn; written; the United States' chart alone changed."""
    with window(f"--na:ca,us --debt:fn --gdp --no-yield --constant --com:debt --compare-con -s:1990 {END}") as w:
        app = w.app
        editor = app.choice_editors["constant-own"]
        box, over = editor.widgets[0], app.flag_boxes["constant"]
        check("its one box, live, under “Inflation adjusted” and indented", editor.widgets[0].cget("text") == "Each level's own prices (U.S.)" and enabled(box)
              and 0 < box.winfo_rooty() - over.winfo_rooty() < 60 and box.winfo_rooty() > app.flag_boxes["relative"].winfo_rooty(), (box.winfo_rooty(), over.winfo_rooty(), box.winfo_rootx(), over.winfo_rootx()))
        check("its words whole in the column", box.winfo_rootx() + box.winfo_reqwidth() <= app.column.winfo_rootx() + app.column.winfo_width(), (box.winfo_reqwidth(), app.column.winfo_width()))
        before = {key: app.pngs[key] for key in ("cdn", "us", "compare")}
        editor.boxes["own"].set(True)
        editor.box_changed("own")
        w.settle()
        names = [line.get_label() for axis in app.figures["us"][0].axes for line in axis.get_lines() if not line.get_label().startswith("_")]
        check("ticked: written as one option; the two levels' debt at own prices, GDP not", "--constant:own" in w.command_tokens() and "--constant" not in w.command_tokens()
              and [name for name in names if "Own Prices" in name] == ["Federal US Public Debt at Own Prices", "State & Local US Public Debt at Own Prices"] and "TTM GDP" in names, (w.command_tokens(), names))
        check("Canada's chart and the comparison the same byte for byte, the United States' not", [app.pngs[key] == before[key] for key in before] == [True, False, True])
        check("the written line draws the charts shown", w.written_draws_the_same(("cdn", "us")), w.command_tokens())
        w.tick("us", False)
        w.settle()
        reason = frontend.greyed_reason("constant-own", *app._snapshot())
        check("the United States unticked: greyed, saying why, its tick kept, “Inflation adjusted” written alone", not enabled(box) and "United States' chart alone" in reason and editor.boxes["own"].get()
              and "--constant" in w.command_tokens() and "--constant:own" not in w.command_tokens(), (reason, w.command_tokens()))
        w.tick("us", True)
        w.tick("relative", True)
        w.settle()
        check("“As % of GDP” ticked: greyed with “Inflation adjusted”", not enabled(box) and not app.flag_vars["constant"].get() and "“Inflation adjusted” is unticked" in frontend.greyed_reason("constant-own", *app._snapshot()))


def check_listed_box(check: Check) -> None:
    """25.1: “Listed companies' value”: its box beside the others', drawn and written, measured; greyed under own revenue and for Iceland alone, saying why; a measure of the comparison."""
    with window(f"-u -s:2000 --no-yields --debt {END}") as w:
        app = w.app

        def drawn(key: str = "us") -> list[str]:
            return [line.get_label() for axis in app.figures[key][0].axes for line in axis.get_lines() if not line.get_label().startswith("_")]

        width = app.column.winfo_reqwidth()
        box = app.flag_boxes["listed"]
        check("its box, live and unticked, by its name", box.cget("text") == "Listed companies' value" and enabled(box) and not app.flag_vars["listed"].get(), box.cget("text"))
        w.tick("listed", True)
        w.settle()
        check("ticked: written and drawn beside the debt", "--listed" in w.command_tokens() and "Listed Companies' Value" in drawn() and any("Debt" in name for name in drawn()), drawn())
        check("its chart the written line's", w.written_draws_the_same(("us",)))
        w.tick("debt", False)
        w.tick("relative", True)
        w.settle()
        check("alone, as % of GDP: live, and drawn so", enabled(app.flag_boxes["relative"]) and drawn() == ["Listed Companies' Value / TTM GDP"], drawn())
        w.tick("debt", True)
        w.tick("own-revenue", True)
        w.settle()
        reason = frontend.greyed_reason("listed", *app._snapshot())
        check("under own revenue: greyed, its tick kept, not drawn, saying why", not enabled(box) and app.flag_vars["listed"].get() and "no government's" in reason and not any("Listed" in name for name in drawn()), (reason, drawn()))
        check("the column no wider for the box", app.column.winfo_reqwidth() == width, (width, app.column.winfo_reqwidth()))
    with window(f"--na:is -s:2010 --no-yields --gdp --listed {END}") as w:
        app = w.app
        reason = frontend.greyed_reason("listed", *app._snapshot())
        check("Iceland alone: greyed, saying why", not enabled(app.flag_boxes["listed"]) and "Iceland is the only nation ticked" in reason, reason)
        w.tick("cdn", True)
        w.settle()
        check("... Canada ticked too: live, drawn on its chart alone", enabled(app.flag_boxes["listed"]) and any("Listed" in line.get_label() for axis in app.figures["cdn"][0].axes for line in axis.get_lines())
              and not any("Listed" in line.get_label() for axis in app.figures["is"][0].axes for line in axis.get_lines()))
    with window(f"--na:us,ch,ie -s:2005 --com:listed --compare-r {END}") as w:
        app = w.app
        figure = app.figures["compare"][0]
        names = [text.get_text() for axis in figure.axes if axis.get_legend() for text in axis.get_legend().get_texts()]
        check("compared: each nation's, the two that need a word with it", {"United States", "Switzerland (by place of listing)", "Ireland (with multinationals seated there)"} <= set(names), names)
        editor = app.choice_editors["compare-measure"]
        texts = [widget.cget("text") for flow in editor.flows for widget in flow.frame.winfo_children()]
        check("... among the comparison's boxes, once, after the interest", texts.count("Listed companies' value") == 1 and texts.index("Listed companies' value") == texts.index("TTM interest paid on public debt") + 1, texts[-24:])
        check("... “Base = total of tab nations” greyed as % of GDP alone", not enabled(app.flag_boxes["base-total"]))
        w.tick("compare-relative", False)
        w.settle()
        check("... and live for the amounts", enabled(app.flag_boxes["base-total"]))


def check_stocks(check: Check) -> None:
    """Batch 25: “Share prices” among the nations' curves: its box, drawn and written, a third kind of unit unticked, the master and Inflation adjusted acting on it alone."""
    with window(f"--na:ca,us -s:2000 --no-yields --debt {END}") as w:
        app = w.app

        def drawn(key: str = "cdn") -> list[str]:
            return [line.get_label() for axis in app.figures[key][0].axes for line in axis.get_lines() if not line.get_label().startswith("_")]

        width, boxes = app.column.winfo_reqwidth(), app.flag_boxes
        check("its box, live and unticked, by its name, after the population's", boxes["stocks"].cget("text") == "Share prices" and enabled(boxes["stocks"]) and not app.flag_vars["stocks"].get()
              and (boxes["stocks"].winfo_rooty(), boxes["stocks"].winfo_rootx()) > (boxes["population"].winfo_rooty(), boxes["population"].winfo_rootx()) and boxes["stocks"].winfo_rooty() < boxes["fx"].winfo_rooty(),
              {name: (boxes[name].winfo_rootx(), boxes[name].winfo_rooty()) for name in ("cpi", "population", "stocks", "fx")})
        app.info_marks["stocks"].event_generate("<Button-1>")
        app.root.update()
        next(widget for widget in all_widgets(app.info_panel) if widget.winfo_class() == "TButton" and widget.cget("text") == "More").invoke()
        app.root.update()
        check("More opens the share prices' page", "share-prices" in app.topic_windows, sorted(app.topic_windows))
        w.tick("stocks", True)
        w.settle()
        check("ticked: written, and drawn beside the debt on each nation's chart", "--stocks" in w.command_tokens() and "Canadian shares in CAD" in drawn() and "U.S. shares in USD" in drawn("us") and any("Debt" in name for name in drawn()), drawn())
        check("their charts the written line's", w.written_draws_the_same(("cdn", "us")))
        w.tick("fx", True)
        w.settle()
        check("“Exchange rates” ticked beside the debt: “Share prices” unticked, not written", not app.flag_vars["stocks"].get() and "--stocks" not in w.command_tokens(), w.command_tokens())
        w.tick("stocks", True)
        w.settle()
        check("... ticked again: the rates unticked", app.flag_vars["stocks"].get() and not app.flag_vars["fx"].get(), w.command_tokens())
        w.tick("debt", False)
        w.settle()
        check("alone: “Inflation adjusted” and the segments live, “Per capita” greyed", enabled(boxes["constant"]) and enabled(boxes["regression"]) and not enabled(boxes["per-capita"]))
        check("... and the master's boxes", not any(app.master_boxes[key].instate(["disabled"]) for key in ("cdn", "us")))
        app.master_vars["us"].set(True)
        app._master_ticked(next(nation for nation in NATIONS if nation.key == "us"))
        w.tick("constant", True)
        w.settle()
        check("in U.S. dollars over consumer prices: written, and drawn so", {"--stocks", "--master:USD"} <= set(w.command_tokens()) and "Canadian shares in USD, inf. adj." in drawn(), (w.command_tokens(), drawn()))
        check("their charts the written line's", w.written_draws_the_same(("cdn", "us")))
        check("the column no wider for the box", app.column.winfo_reqwidth() == width, (width, app.column.winfo_reqwidth()))


def check_batch541(check: Check) -> None:
    """Batch 54.1 (decision 216): “Exchange rates” among the comparison's other measures; a curve for each currency against USD, at 100 on the first date; a base nation their reference; their TTM changes."""

    def drawn(app) -> tuple[str, list[str], list[str], list[str]]:
        """The comparison's title (with its dates, the figure's texts joined), its exported curves' names, their colours, and both axes' labels."""
        figure = app.figures["compare"][0]
        title = figure.axes[0].get_title() or " ".join(text.get_text() for text in figure.texts)
        lines = [line for ax in figure.axes for line in ax.get_lines() if export.series_of(line)]
        return (title, [export.series_of(line)[0] for line in lines], [line.get_color() for line in lines],
                [ax.get_ylabel() for ax in figure.axes[:2]])

    with window(f"--na:ca,us,gb,de -s:2015 --com {END}") as w:
        app = w.app
        app.notebook.select(app.tabs["compare"])
        w.pump(5)
        editor = app.choice_editors["compare-measure"]
        texts = [widget.cget("text") for widget in editor.flows[6].frame.winfo_children()]
        check("the exchange rates in a group of their own (54.54), after the other measures", texts == ["As quoted", "Inflation adjusted"]
              and editor.headings[6].winfo_children()[0].cget("text") == "Exchange rates", texts)
        editor.boxes["fx"].set(True)
        editor.box_changed("fx")
        w.settle()
        title, names, colours, labels = drawn(app)
        check("ticked: --compare:fx written; a curve for each currency against USD, the euro once, in its currency's colour",
              "--compare:fx" in w.command_tokens() and title.startswith("CAD, GBP & EUR Exchange Rates against USD ")
              and names == ["CAD per USD", "GBP per USD", "EUR per USD"]  # each per unit of the reference (decision 230)
              and colours == [FX_COLOURS[code] for code in ("CAD", "GBP", "EUR")], (w.command_tokens(), title, names, colours))
        check("… each at 100 on the window's first date, the axis saying so", labels[1] == "Exchange Rates (2015-01-02 = 100, Log Scale)"
              and all(abs(float(line.get_ydata()[0]) - 100.0) < 1e-9 for line in app.figures["compare"][0].axes[1].get_lines()
                      if export.series_of(line)), labels)
        check("the comparison's As % of GDP, Per capita and Inflation adjusted greyed",
              not any(enabled(app.flag_boxes[name]) for name in options.COMPARE_UNITS))
        # 54.50: the comparison's curves alone for the segments to fit; until 10.15 the box was greyed, and the line lost a tolerance.
        live = enabled(app.flag_boxes["regression"])
        w.tick("regression", True)
        w.typed("regression-tolerance", "3")
        w.settle()
        check("“Regression segments” live with the rates compared alone; a tolerance typed written, and the line draws the chart shown", live
              and enabled(app.value_entries["regression-tolerance"]) and "--reg:3" in w.command_tokens() and w.written_draws_the_same(("compare",)),
              (live, w.command_tokens()))
        w.typed("regression-tolerance", "")
        w.tick("regression", False)
        w.settle()
        w.tick("base", True)
        w.settle()
        base = app.choice_editors["base-nation"]
        base.boxes["gb"].set(True)
        base.box_changed("gb")
        w.settle()
        title, names, _colours, _labels = drawn(app)
        check("the UK the base: its pound the reference, none drawn flat or against it", "--base:gb" in w.command_tokens()
              and title.startswith("CAD, USD & EUR Exchange Rates against GBP ") and names == ["CAD per GBP", "USD per GBP", "EUR per GBP"],
              (title, names))
        w.tick("ttm", True)
        w.settle()
        title, names, _colours, labels = drawn(app)
        check("“TTM % change” ticked: each rate's change, on the left axis", title.startswith("CAD, USD & EUR Exchange Rates against GBP, TTM % Change ")
              and labels[0] == "TTM % change" and names and all(name.endswith(", TTM % change") for name in names), (title, names, labels))


def check_real_fx(check: Check) -> None:
    """54.54 (Terry, 2026-12-25): “Inflation adjusted” under “Exchange rates”: greyed while the rates are off, written, what Canada's and gold's charts say; and beside “As quoted” on the tab Compare."""

    def labels(app, key: str) -> list[str]:
        return [ax.get_ylabel() for ax in app.figures[key][0].axes if ax.yaxis.get_visible()]

    with window(f"--na:ca,us,xau -s:2015 --yield --com:fx {END}") as w:
        app = w.app
        app.notebook.select(app.tabs["cdn"])
        w.pump(5)
        editor = app.choice_editors["fx-adjustment"]
        texts = [widget.cget("text") for widget in editor.widgets]
        check("its one box, greyed while “Exchange rates” is unticked", texts == ["Inflation adjusted"] and not enabled(editor.widgets[0]), texts)

        def astray() -> list[str]:
            """The boxes with a list whose list is not right under them, indented: another box between, or beside it at the left."""
            boxes, found = {name: app.flag_boxes[name] for name in ("debt", "gdp", "interest", "payments", "cpi", "population", "fx")}, []
            for name, listed in (("payments", "payments-items"), ("cpi", "cpi-adjustment"), ("fx", "fx-adjustment")):
                own, first = boxes[name], app.choice_editors[listed].widgets[0]
                between = [other for other, box in boxes.items() if other != name and own.winfo_rooty() - 4 <= box.winfo_rooty() < first.winfo_rooty()
                           and box.winfo_rootx() < own.winfo_rootx()]
                if between or not 0 < first.winfo_rooty() - own.winfo_rooty() < 60 or not 0 < first.winfo_rootx() - own.winfo_rootx() < 80:
                    found.append(name)
            return found

        first_width, narrowest = app._current_column_width(), int(app.paned.panecget(app.column, "minsize"))
        for label, width in (("as it opens", first_width), ("at its narrowest", narrowest), ("wide", first_width + 500)):
            app.paned.sash_place(0, width, 0)
            w.pump(30)
            check(f"the column {label}: each list of Curve selection under its own box, “Inflation adjusted” under “Exchange rates”", astray() == [], (width, astray()))
        app.paned.sash_place(0, first_width, 0)
        w.pump(20)
        w.tick("fx", True)
        w.settle()
        before = app.pngs["cdn"], app.pngs["compare"]
        editor.boxes["real"].set(True)
        editor.box_changed("real")
        w.settle()
        month = "at 2026-09 Prices"
        check("ticked: live, --fx:real written, Canada's chart in the prices of the End's month", enabled(editor.widgets[0]) and "--fx:real" in w.command_tokens()
              and any(f"USD per CAD {month}" in label for label in labels(app, "cdn")) and app.pngs["cdn"] != before[0], (w.command_tokens(), labels(app, "cdn")))
        check("gold's chart too", any("per Troy Ounce of" in label and month in label for label in labels(app, "xau")), labels(app, "xau"))
        check("the comparison, a choice of its own, the same byte for byte", app.pngs["compare"] == before[1])
        check("the Measure block's Inflation adjusted apart from it", not app.flag_vars["constant"].get() and "--constant" not in w.command_tokens())
        check("the written line draws the charts shown", w.written_draws_the_same(("cdn", "us")), w.command_tokens())
        w.tick("fx", False)
        w.settle()
        check("“Exchange rates” unticked: greyed, its tick kept, nothing written", not enabled(editor.widgets[0]) and editor.boxes["real"].get()
              and not any(token.startswith("--fx") for token in w.command_tokens()), w.command_tokens())
        app.notebook.select(app.tabs["compare"])
        w.pump(5)
        measure = app.choice_editors["compare-measure"]
        measure.boxes["rfx"].set(True)
        measure.box_changed("rfx")
        w.settle()
        check("on the tab Compare “Inflation adjusted” unticks “As quoted”; --compare:rfx written", not measure.boxes["fx"].get() and "--compare:rfx" in w.command_tokens()
              and any(label.startswith("Inflation Adjusted Exchange Rates (") for label in labels(app, "compare")), (w.command_tokens(), labels(app, "compare")))
        check("the comparison's own Inflation adjusted, the amounts', greyed", not enabled(app.flag_boxes["compare-constant"]))


def check_batch546(check: Check) -> None:
    """Batch 54.6 (decision 216): “Population density” among the comparison's other measures; and 9.55's mend, a master currency live and written where the comparison alone is drawn in it."""

    def comparison(app) -> tuple[str, list[str], list[str]]:
        """The comparison's title (with its dates, the figure's texts joined), its exported curves' names and its axes' labels."""
        figure = app.figures["compare"][0]
        title = figure.axes[0].get_title() or " ".join(text.get_text() for text in figure.texts)
        return title, [export.series_of(line)[0] for ax in figure.axes for line in ax.get_lines() if export.series_of(line)], [
            ax.get_ylabel() for ax in figure.axes[:2]]

    def choose(w, measure: str) -> None:
        editor = w.app.choice_editors["compare-measure"]
        editor.boxes[measure].set(True)
        editor.box_changed(measure)
        w.settle()

    def masters(w) -> tuple[bool, bool]:
        """Canada's master box: (ticked, live)."""
        return w.app.master_vars["cdn"].get(), enabled(w.app.master_boxes["cdn"])

    with window(f"--na:ca,us,gb -s:2015 --com --master:CAD {END}") as w:
        app = w.app
        app.notebook.select(app.tabs["compare"])
        w.pump(5)
        check("the 10-year yields compared, no amount drawn: Canada's master box ticked and greyed, no master written",
              masters(w) == (True, False) and not any(t.startswith("--master") for t in w.command_tokens()), (masters(w), w.command_tokens()))
        choose(w, "density")
        title, names, labels = comparison(app)
        check("“Population density” ticked: --compare:density written, a curve for each nation, the axis in persons per km²",
              "--compare:density" in w.command_tokens() and "Population Density" in title
              and names == [f"{name}: Population Density" for name in ("Canada", "United States", "United Kingdom")]
              and labels[1] == "Population Density (Persons per km² of Land, Log Scale)", (w.command_tokens(), title, names, labels))
        check("the comparison's As % of GDP, Per capita and Inflation adjusted greyed, and the shares of the total and the master",
              not any(enabled(app.flag_boxes[name]) for name in (*options.COMPARE_UNITS, "base-total")) and masters(w) == (True, False))
        choose(w, "fx")
        title, names, _labels = comparison(app)
        check("the exchange rates compared: the master's box live, --master:CAD written, the rates against CAD",
              masters(w) == (True, True) and "--master:CAD" in w.command_tokens() and "Exchange Rates against CAD" in title
              and names == ["USD per CAD", "GBP per CAD"], (masters(w), w.command_tokens(), title, names))
        w.tick("cdn", False)
        w.settle()
        title, names, _labels = comparison(app)
        check("Canada unticked: its master not applied nor written, the rates against USD", "Exchange Rates against USD" in title
              and names == ["GBP per USD"] and not any(t.startswith("--master") for t in w.command_tokens()), (title, names, w.command_tokens()))


def check_batch512(check: Check) -> None:
    """Batch 51.2 (decisions 198, 199): the Compare tab's own measure of amounts and its remembering; its groups of boxes flowing; the tab in front light blue."""
    folder_root = str(temp_folders.make("verify_gui_b512"))
    appdata = os.environ["APPDATA"]
    os.environ["APPDATA"] = folder_root
    units = options.COMPARE_UNITS

    def title(app) -> str:
        figure = app.figures["compare"][0]
        return figure.axes[0].get_title() or " ".join(text.get_text() for text in figure.texts)

    def written(w) -> list[str]:
        return [token for token in w.command_tokens() if token.startswith(("--compare-", "--no-compare-"))]

    def next_start(state: dict) -> dict[str, bool]:
        """The flags a window started with no command line gets from ``state`` (``frontend.starting_choices``)."""
        payloads, flags, _parser = cli.parse_choices([])
        return frontend.starting_choices(cli.config_from_choices(payloads, flags), payloads, flags, state)[0][1]

    try:
        with window(f"-c -u -p -s:2015 {END}") as w:
            app = w.app
            frames = app.block_frames
            own = lambda: tuple(app.flag_vars[name].get() for name in units)  # noqa: E731

            def shown() -> list[str]:
                packed = frames["country"].master.pack_slaves()
                return [key for frame in packed for key, block in frames.items() if block is frame]

            style = ttk.Style(app.root)
            backgrounds = style.map(tab_rows.TAB_STYLE, "background")
            check("51.2: the tab in front on NG_analysis's light blue, a tab under the pointer lighter",
                  str(app.tab_rows.labels["cdn"].cget("style")) == tab_rows.TAB_STYLE and ("selected", frontend.SELECTED_GROUND) in [tuple(map(str, pair)) for pair in backgrounds]
                  and frontend.SELECTED_GROUND == "#cce8ff" and tab_rows.TAB_HOVER == "#e5f3ff", backgrounds)
            check("on a nation's tab, the nations' measure block; the comparison's own not", "units" in shown() and "compare-units" not in shown(), shown())
            w.tick("compare", True)
            w.settle()
            check("“Compare the nations” ticked: on its tab its own measure block, after the base nation's and the base commodities' (56.1), the nations' left out",
                  app._current_tab_key() == "compare" and shown()[shown().index("base"):][:3] == ["base", "base-commodities", "compare-units"] and "units" not in shown(), shown())
            check("… titled as the nations' block, its boxes named as theirs",
                  frames["compare-units"].cget("text") == frames["units"].cget("text")
                  and [app.flag_boxes[name].cget("text") for name in units] == ["As % of GDP", "Per capita", "Inflation adjusted", "As % of own revenue"])
            boxes = sorted(units, key=lambda name: (app.flag_boxes[name].winfo_rooty() // 12, app.flag_boxes[name].winfo_rootx()))
            check("… and in the nations' order, As % of own revenue second (58.1)", boxes == ["compare-relative", "compare-own-revenue", "compare-per-capita", "compare-constant"]
                  and [option.name for option in options.OPTIONS if option.name in options.NATION_UNITS] == ["relative", "own-revenue", "per-capita", "constant"], boxes)
            check("at its opening, the nations' ticks of that moment (Per capita); greyed with the 10-year compared, the default",
                  own() == (False, True, False, False) and not any(enabled(app.flag_boxes[name]) for name in units), own())
            editor = app.choice_editors["compare-measure"]
            editor.boxes["debt"].set(True)
            editor.box_changed("debt")
            w.settle()
            check("debt compared: live, none of its own written, the comparison per person as the nations' are",
                  all(enabled(app.flag_boxes[name]) for name in units) and not written(w) and "per Capita" in title(app), (written(w), title(app)))
            w.tick("compare-per-capita", False)
            w.settle()
            check("its Per capita unticked: --no-compare-per-capita written, the comparison in total, the nations' per person kept",
                  written(w) == ["--no-compare-per-capita"] and "per Capita" not in title(app) and app.flag_vars["per-capita"].get(), (written(w), title(app)))
            check("… the written line gives the window's config", cli.parse_args(w.command_tokens()) == cli.config_from_choices(
                {key: text for key, text in app._snapshot()[0].items() if text.strip()}, app._snapshot()[1]))
            w.tick("compare-constant", True)
            w.tick("compare-relative", True)
            w.settle()
            w.tick("compare-own-revenue", True)
            w.settle()
            check("its % of own revenue ticked: its other three unticked; --compare-own-revenue written (58.1)",
                  own() == (False, False, False, True) and written(w) == ["--compare-own-revenue"] and "Aggregate Public Debt as % of Own TTM Revenue" in title(app), (own(), written(w), title(app)))
            w.tick("compare-relative", True)
            w.settle()
            check("its % of GDP ticked: its other three unticked, as the nations' are; --compare-relative written",
                  own() == (True, False, False, False) and written(w) == ["--compare-relative"] and "% of TTM GDP" in title(app), (own(), written(w), title(app)))
            w.tick("compare", False)
            w.settle()
            check("“Compare the nations” unticked: none of its own written", not written(w), written(w))
            w.tick("compare", True)
            w.settle()
            check("ticked again: the nations' ticks of that moment again", own() == (False, True, False, False), own())
            editor.boxes["policy"].set(True)
            editor.box_changed("policy")
            w.settle()
            reason = frontend.greyed_reason("compare-per-capita", *app._snapshot())
            check("a rate compared: its four greyed, saying why", not any(enabled(app.flag_boxes[name]) for name in units)
                  and "not one" in reason, reason)
            editor.boxes["gdp"].set(True)
            editor.box_changed("gdp")
            w.settle()
            check("GDP compared: its % of GDP and of own revenue greyed", [enabled(app.flag_boxes[name]) for name in units] == [False, True, True, False],
                  (frontend.greyed_reason("compare-relative", *app._snapshot()), frontend.greyed_reason("compare-own-revenue", *app._snapshot())))
            editor.boxes["debt"].set(True)
            editor.box_changed("debt")
            w.tick("compare-per-capita", False)
            w.tick("compare-constant", True)
            w.settle()
            set_boxes(app, True)
            app._remember()
            state, _note, _path = frontend.load_state()
            kept = {name: state.get("flags", {}).get(name) for name in units}
            check("left with the comparison on and Remember ticked: its own kept", kept == dict(zip(units, (False, False, True, False))), kept)
            started = next_start(state)
            check("… and given back at the next opening, the nations' Per capita as it was",
                  tuple(started[name] for name in units) == (False, False, True, False) and started["per-capita"] and started["compare"],
                  {name: started[name] for name in (*units, "per-capita", "compare")})
            w.tick("compare", False)
            w.settle()
            app._remember()
            state, _note, _path = frontend.load_state()
            check("left with it unticked: none of its own kept", not any(name in state.get("flags", {}) for name in units), state.get("flags", {}))
            started = next_start({**state, "flags": {**state["flags"], "compare": True}})
            check("… so its next opening takes the nations' ticks (Per capita)", tuple(started[name] for name in units) == (False, True, False, False),
                  {name: started[name] for name in units})
        with window(f"-c -u -s:2015 --com {END}") as w:
            app = w.app
            app.notebook.select(app.tabs["compare"])
            w.pump(10)
            editor = app.choice_editors["compare-measure"]
            heads = [head.winfo_children()[0].cget("text") for head in editor.headings]
            # Batch 54.5: the yields less target and less later inflation, two groups after the real yields; (b) the
            # spreads after them. The share prices, 57.
            check("its list in eleven groups, each heading over a grid of its own",
                  heads == ["Bond yields", "Real bond yields (inflation-linked)", "Bond yields less inflation target",
                            "Bond yields less later inflation", "Bond yield spreads", "Other measures", "Exchange rates", "Commodity prices", "Share prices", "Companies' market values", "Balance of payments"]
                  and len(editor.flows) == 11 and len({str(flow.frame) for flow in editor.flows}) == 11, heads)
            terms = [widget.cget("text") for widget in editor.flows[0].frame.winfo_children()]
            check("the terms in their order", terms == ["1m", "3m", "6m", "1y", "2y", "3y", "5y", "7y", "10y", "20y", "30y"], terms)
            wide = [flow.columns for flow in editor.flows]
            check("at the column's width, each group as many to a row as fit: the terms and the other measures several",
                  wide[0] > 3 and wide[5] >= 2, wide)
            longest = next(widget for widget in editor.widgets if widget.cget("text") == "TTM interest paid on public debt")
            first_term = editor.flows[0].frame.grid_bbox(0, 0)[2]
            check("no group's long name widens another's columns: the terms' first column narrower than “TTM interest paid…”",
                  first_term < longest.winfo_reqwidth(), (first_term, longest.winfo_reqwidth()))
            editor.fit(longest.winfo_reqwidth() + 20)  # read at once: the block's next <Configure> fits them to it again
            narrow = [flow.columns for flow in editor.flows]
            check("narrower, fewer to a row: the other measures one to a row where “TTM interest paid…” alone fits",
                  narrow[0] < wide[0] and narrow[5] == 1 and all(flow.width_for(flow.columns) <= longest.winfo_reqwidth() + 20 for flow in editor.flows), narrow)
            editor.fit(10_000)
            # The exchange rates a group of their own since 54.54; 54.5 (b), the spreads (twelve with Spain's 5y-3y, decision 227, and Mexico's 10y-1y);
            # the share prices, as quoted and adjusted (57); the listed companies' value, the twelfth of the other measures (25.1);
            # the companies' market values, as traded and adjusted (14.0); the commodities' prices, the same (56.3).
            check("wider, every group's boxes in one row", [flow.columns for flow in editor.flows] == [11, 5, 5, 5, 12, 12, 2, 2, 2, 2, 2],
                  [flow.columns for flow in editor.flows])
            ones = {key: flow.width_for(1) + gui._block_overhead(flow.frame) for key, flow in app.flows}
            check("its block's least width, its groups one to a row, sets no width of the column's: another block needs more",
                  ones["compare"] < max(ones.values()) and ones["compare"] == editor.least_width() + gui._block_overhead(app.block_frames["compare"])
                  or ones["compare"] < max(ones.values()), ones)
    finally:
        os.environ["APPDATA"] = appdata


def check_batch473(check: Check) -> None:
    """Batch 47.3 (decision 159): “TTM % change” on the tab Compare, since 54.12 in a block of its own, General options, on every tab since 54.17; the chart's curves made TTM changes."""
    with window(f"-c -u -s:2015 --com {END}") as w:
        app = w.app
        app.notebook.select(app.tabs["compare"])
        w.pump(5)
        box = app.flag_boxes["ttm"]
        frames = list(app.block_frames)
        general = app.block_frames["general"]
        shown = [key for key, frame in app.block_frames.items() if frame.winfo_manager()]
        check("54.12: “TTM % change” in its own block “General options”, after the comparison's, unticked and live",
              str(box).startswith(str(general)) and general.cget("text") == "General options"
              and shown.index("general") == shown.index("compare-units") + 1
              and not app.flag_vars["ttm"].get() and enabled(box), (str(box), frames, shown))
        app.notebook.select(app.tabs["cdn"])
        w.pump(5)
        shown = [key for key, frame in app.block_frames.items() if frame.winfo_manager()]
        check("54.17: on Canada's tab too, after the Measure block, the same box", "general" in shown
              and shown.index("general") == shown.index("units") + 1 and enabled(box), shown)
        app.notebook.select(app.tabs["compare"])
        w.pump(5)
        w.tick("ttm", True)
        w.settle()
        figure = app.figures["compare"][0]
        title = figure.axes[0].get_title() or " ".join(text.get_text() for text in figure.texts)
        named = [export.series_of(line)[0] for line in figure.axes[0].get_lines() if export.series_of(line)]
        check("ticked: --ttm written, the title ending “, TTM Change”, each curve's exported name saying so", "--ttm" in w.command_tokens()
              and "10-Year Yields, TTM Change" in title and named and all(name.endswith(", TTM change") for name in named),
              (w.command_tokens(), title, named[:3]))
        check("the yield axis labelled “TTM change (percentage points)”", figure.axes[0].get_ylabel() == "TTM change (percentage points)",
              figure.axes[0].get_ylabel())
        w.tick("compare", False)
        w.settle()
        check("54.17: “Compare the nations” unticked: “TTM % change” live, still ticked, Canada's chart its changes", enabled(box)
              and app.flag_vars["ttm"].get() and "TTM Change" in " ".join(text.get_text() for text in app.figures["cdn"][0].findobj(Text)))


def check_batch5417(check: Check) -> None:
    """Batches 54.17 and 54.18: General options on a nation's tab: what the TTM changes grey, a zoom moving the dates alone; the End date's exchange rates, greyed until an amount is converted."""
    aside = ("min", "max", "top", "bottom")

    def fields(w: Window) -> dict[str, bool]:
        """Each limit field of Canada's, the segments' box and its tolerance: whether it is live."""
        return {**{name: enabled(w.app.value_entries[f"cdn:{name}"]) for name in aside},
                "regression": enabled(w.app.flag_boxes["regression"]), "tolerance": enabled(w.app.value_entries["regression-tolerance"])}

    def labels(w: Window, key: str = "cdn") -> list[str]:
        """The labels of the axes shown, the left one first."""
        return [ax.get_ylabel() for ax in w.app.figures[key][0].axes if ax.yaxis.get_visible()]

    with window(f"-c -u {FOUR} --reg:2 --cdn:top:4t --cdn:max:9 -s:2015 {END}") as w:
        app = w.app
        app.notebook.select(app.tabs["cdn"])
        w.pump(5)
        boxes = [str(widget.cget("text")) for widget in all_widgets(app.block_frames["general"]) if widget.winfo_class() == "TCheckbutton"]
        check("General options: its two boxes, the second ticked at first, greyed with no amount converted",
              boxes == ["TTM % change", "Use End date exchange rates"] and not app.flag_vars["ttm"].get() and app.flag_vars["end-rates"].get()
              and enabled(app.flag_boxes["ttm"]) and not enabled(app.flag_boxes["end-rates"]), boxes)
        check("the limits, the segments and their tolerance live", all(fields(w).values()), fields(w))
        before = app.pngs["cdn"]
        w.tick("ttm", True)
        w.settle()
        check("“TTM % change” ticked: all of them greyed, what was typed kept, left out of the line", not any(fields(w).values())
              and (w.text("cdn:top"), w.text("cdn:max"), w.text("regression-tolerance")) == ("4t", "9", "2")
              and {"--ttm", "--regression"} <= set(w.command_tokens()) and not any("top" in token or "max" in token for token in w.command_tokens()),
              (fields(w), w.command_tokens()))
        check("Canada's chart: points on the left, per cent on the right", labels(w) == ["TTM change (percentage points)", "TTM % change"], labels(w))
        check("the written line draws it", w.written_draws_the_same(("cdn",)), w.command_tokens())
        check("each chart's zoom moves the dates alone", all(geometry.dates_only for geometry in app.geometry.values()))
        limits = view_fields(w)[2:]
        start = w.text("start")
        zoom_middle(w)
        check("a zoom on it: the dates written, the four limits as they were", view_fields(w)[2:] == limits and w.text("start") != start, view_fields(w))
        app._unzoom()
        w.settle()
        w.tick("ttm", False)
        w.settle()
        check("unticked: every field live, the chart as at first, byte for byte", all(fields(w).values()) and app.pngs["cdn"] == before, fields(w))
        # 54.18: the U.S.' currency the master, Canada's amounts converted.
        dollar = next(nation for nation in NATIONS if nation.key == "us")
        app.master_vars["us"].set(True)
        app._master_ticked(dollar)
        w.settle()
        rates, us_before = app.flag_boxes["end-rates"], app.pngs["us"]
        check("USD the master: “Use End date exchange rates” live, still ticked", enabled(rates) and app.flag_vars["end-rates"].get())
        w.tick("end-rates", False)
        w.settle()
        check("unticked: --no-end-rates written, Canada's axis says so, the U.S. chart the same", "--no-end-rates" in w.command_tokens()
              and "USD (at each date's rate" in labels(w)[1] and app.pngs["us"] == us_before, (w.command_tokens(), labels(w)))
        check("the written line draws both", w.written_draws_the_same(("cdn", "us")), w.command_tokens())
        w.tick("ttm", True)
        w.settle()
        check("both: the changes are USD's own, the axis says so, the master's box live", enabled(app.master_boxes["us"])
              and labels(w)[1] == "TTM % change (amounts in US$ at each date's rate)", labels(w))
        w.tick("end-rates", True)
        w.settle()
        check("ticked again: a change the same in any currency, the master's box greyed, its tick kept", not enabled(app.master_boxes["us"])
              and app.master_vars["us"].get() and labels(w)[1] == "TTM % change" and "--master:USD" not in w.command_tokens(), (labels(w), w.command_tokens()))
    with window("--na:fr --com:gdp --base:de --gdp --no-debt --no-interest --no-yield --no-label -s:2005 --e:2010") as w:
        rates = w.app.flag_boxes["end-rates"]
        later = enabled(rates)
        w.typed("start", "1990")
        w.app.request_redraw()  # as Return does
        w.settle()
        earlier = enabled(rates)
        w.tick("end-rates", False)
        w.settle()
        check("France against Germany (13.1): greyed from 2005, live once a Start before 1999 is typed, and its line draws the same", not later and earlier
              and "--no-end-rates" in w.command_tokens() and w.written_draws_the_same(("compare",)), (later, earlier, w.command_tokens()))


def check_batch134(check: Check) -> None:
    """Batch 13.4: "Seas. adj." under "Price index (CPI)", greyed while that is unticked and with the UK alone, ticked and unticked freely; its ⓘ."""
    with window(f"-c -s:2015 {END}") as w:
        app, root = w.app, w.root
        editor = app.choice_editors["cpi-adjustment"]
        box = editor.widgets[0]

        def sa(on: bool) -> None:
            editor.boxes["sa"].set(on)
            editor.box_changed("sa")
            w.settle()

        check("“Seas. adj.”, one box, unticked and greyed while “Price index (CPI)” is unticked",
              [str(widget.cget("text")) for widget in editor.widgets] == ["Seas. adj."] and not editor.boxes["sa"].get()
              and not app.flag_vars["cpi"].get() and not enabled(box))
        app.info_marks["cpi-adjustment"].event_generate("<Button-1>")
        root.update()
        key, tip, reason = app.info_shown
        check("its ⓘ, at the end of its row: the tip, why it is greyed", key == "cpi-adjustment" and "Seas. adj.:" in tip
              and reason == "Greyed because “Price index (CPI)” is unticked.", app.info_shown)
        more = next(widget for widget in all_widgets(app.info_panel) if widget.winfo_class() == "TButton" and widget.cget("text") == "More")
        more.invoke()
        root.update()
        check("More opens the price index's page", "price-index" in app.topic_windows
              and app.topic_windows["price-index"].title() == "Price index (CPI)", sorted(app.topic_windows))
        w.tick("cpi", True)
        w.settle()
        check("“Price index (CPI)” ticked: --cpi written, “Seas. adj.” no longer greyed", enabled(box)
              and "--cpi" in w.command_tokens() and not any(t.startswith("--cpi:") for t in w.command_tokens()), w.command_tokens())
        sa(True)
        check("“Seas. adj.” ticked: --cpi:sa written, the Canadian chart's index seasonally adjusted", "--cpi:sa" in w.command_tokens()
              and any(line.get_label() == "Consumer price index, seasonally adjusted" for axis in app.figures["cdn"][0].axes
                      for line in axis.get_lines()), w.command_tokens())
        check("its chart the written line's", w.written_draws_the_same(("cdn",)))
        sa(False)
        check("“Seas. adj.” unticked again, freely, nothing refused: --cpi alone", not editor.boxes["sa"].get()
              and "--cpi" in w.command_tokens() and not any(t.startswith("--cpi:") for t in w.command_tokens())
              and "untick" not in app.status.get(), (w.command_tokens(), app.status.get()))
        sa(True)
        w.tick("cpi", False)
        w.settle()
        check("“Price index (CPI)” unticked: “Seas. adj.” greyed, neither written", not enabled(box)
              and not any(t.startswith("--cpi") for t in w.command_tokens()), w.command_tokens())
    with window(f"--gdp --debt --interest --yield --na:gb --cpi:sa -s:2015 {END}") as w:
        app, root = w.app, w.root
        editor = app.choice_editors["cpi-adjustment"]
        check("the UK alone: “Seas. adj.” greyed, ticked, left off the command line", not enabled(editor.widgets[0])
              and editor.boxes["sa"].get() and "--cpi" in w.command_tokens()
              and not any(t.startswith("--cpi:") for t in w.command_tokens()), w.command_tokens())
        app.info_marks["cpi-adjustment"].event_generate("<Button-1>")
        root.update()
        check("its ⓘ says why", app.info_shown[2] == "Greyed because the ONS publishes no seasonally adjusted price index, "
              "and the UK is the only nation ticked.", app.info_shown)
        w.tick("cdn", True)
        w.settle()
        check("Canada ticked beside it: no longer greyed, --cpi:sa written", enabled(editor.widgets[0])
              and "--cpi:sa" in w.command_tokens(), w.command_tokens())


def check_batch135(check: Check) -> None:
    """Batch 13.5: "Population", one of it and "Price index (CPI)" at a time; the regression segments not greyed with it alone; its ⓘ's More; its chart the written line's."""
    with window(f"-c {FOUR} -s:2015 {END}") as w:
        app, root = w.app, w.root

        def has_curve(label: str) -> bool:
            return any(line.get_label() == label for axis in app.figures["cdn"][0].axes for line in axis.get_lines())

        check("“Population” there, unticked", "population" in app.flag_vars and not app.flag_vars["population"].get())
        app.info_marks["population"].event_generate("<Button-1>")
        root.update()
        more = next(widget for widget in all_widgets(app.info_panel) if widget.winfo_class() == "TButton" and widget.cget("text") == "More")
        more.invoke()
        root.update()
        check("More opens the population's page", "population" in app.topic_windows
              and app.topic_windows["population"].title() == "Population", sorted(app.topic_windows))
        w.tick("population", True)
        w.settle()
        check("ticked: --population written, the Canadian chart's population drawn", "--population" in w.command_tokens()
              and has_curve("Population"), w.command_tokens())
        check("its chart the written line's", w.written_draws_the_same(("cdn",)))
        w.tick("cpi", True)
        w.settle()
        check("“Price index (CPI)” ticked: “Population” unticked, --cpi alone", not app.flag_vars["population"].get()
              and "--cpi" in w.command_tokens() and "--population" not in w.command_tokens()
              and has_curve("Consumer price index") and not has_curve("Population"), w.command_tokens())
        editor = app.choice_editors["cpi-adjustment"]
        editor.boxes["sa"].set(True)
        editor.box_changed("sa")
        w.settle()
        w.tick("population", True)
        w.settle()
        check("“Population” ticked: “Price index (CPI)” unticked, “Seas. adj.” greyed, neither written", not app.flag_vars["cpi"].get()
              and not enabled(editor.widgets[0]) and "--population" in w.command_tokens()
              and not any(t.startswith("--cpi") for t in w.command_tokens()) and has_curve("Population"), w.command_tokens())
    with window(f"-c --pop --no-gdp --no-debt --no-interest --no-yield -s:2015 {END}") as w:
        app = w.app
        check("alone on the right axis: the regression segments not greyed", enabled(app.flag_boxes["regression"]))
        check("its chart the written line's", w.written_draws_the_same(("cdn",)))
        w.tick("population", False)
        w.settle()
        check("unticked: the regression segments greyed", not enabled(app.flag_boxes["regression"]))


def check_batch141(check: Check) -> None:
    """Batch 14.1: two kinds of unit on the right at most: "Price index (CPI)" and "Population" together with no amount, each on an axis of its own; an amount ticked unticks the population."""
    with window(f"-c --cpi --no-gdp --no-debt --no-interest -s:2015 {END}") as w:
        app = w.app

        def axis_of(label: str):
            return next((line.axes for axis in app.figures["cdn"][0].axes for line in axis.get_lines() if line.get_label() == label), None)

        check("the price index alone on the right", app.flag_vars["cpi"].get() and not app.flag_vars["population"].get()
              and axis_of("Consumer price index") is not None, w.command_tokens())
        w.tick("population", True)
        w.settle()
        index_axis, count_axis = axis_of("Consumer price index"), axis_of("Population")
        check("“Population” ticked: “Price index (CPI)” kept, both written and drawn, each on an axis of its own",
              app.flag_vars["cpi"].get() and "--cpi" in w.command_tokens() and "--population" in w.command_tokens()
              and index_axis is not None and count_axis is not None and index_axis is not count_axis, w.command_tokens())
        check("the population's axis outside the index's", count_axis is not None
              and count_axis.spines["right"].get_position()[0] == "outward" and count_axis.spines["right"].get_position()[1] > 0,
              None if count_axis is None else count_axis.spines["right"].get_position())
        check("its chart the written line's", w.written_draws_the_same(("cdn",)))
        w.tick("debt", True)
        w.settle()
        check("“Aggregate public debt” ticked beside both: “Population” unticked, the index kept", app.flag_vars["cpi"].get()
              and not app.flag_vars["population"].get() and "--population" not in w.command_tokens()
              and "--cpi" in w.command_tokens() and axis_of("Population") is None and axis_of("Consumer price index") is not None,
              w.command_tokens())
        check("its chart the written line's", w.written_draws_the_same(("cdn",)))


def check_batch142(check: Check) -> None:
    """Batch 14.2: "Exchange rates": the other nations' currencies on an axis of their own, greyed with one nation ticked; the outermost kind unticked where a third is ticked."""
    with window(f"--na:ca,us,gb --fx --no-gdp --no-debt --no-interest --no-yield -s:2015 {END}") as w:
        app = w.app

        def labels_on(axes) -> set[str]:
            return {line.get_label() for line in axes.get_lines() if not line.get_label().startswith("_")}

        def fx_axis(key: str = "cdn", label: str = "USD per CAD"):
            return next((axis for axis in app.figures[key][0].axes if label in labels_on(axis)), None)

        axis = fx_axis()
        # Each as quoted since batch 54.2 (at 100 on the Start from 14.2); each per unit of the chart's currency (decision 230).
        check("the exchange rates alone: USD per CAD and GBP per CAD on one axis, each as quoted",
              app.flag_vars["fx"].get() and axis is not None and {"USD per CAD", "GBP per CAD"} <= labels_on(axis)
              and axis.get_ylabel() == "Units of Each Currency per CAD (Log Scale)", None if axis is None else (labels_on(axis), axis.get_ylabel()))
        check("its box enabled with three nations", not app.flag_boxes["fx"].instate(["disabled"]))
        check("its chart the written line's", w.written_draws_the_same(("cdn",)))
        # Batch 54.2 (Terry, 2026-12-15: "on the other national tabs, only show one series: the tab-nation / XXX"): the
        # master's boxes live with the rates alone, no amount drawn; USD ticked, Canada's chart draws one line.
        shown = ("cdn", "us", "uk")
        check("the master's boxes live with the exchange rates alone", not any(app.master_boxes[key].instate(["disabled"]) for key in shown))
        app.master_vars["us"].set(True)
        app._master_ticked(next(nation for nation in NATIONS if nation.key == "us"))
        w.settle()
        canada, states = fx_axis("cdn", "CAD per USD"), fx_axis("us", "CAD per USD")
        check("USD the master: Canada's chart CAD per USD alone, the U.S.' CAD and GBP per USD", "--master:USD" in w.command_tokens()
              and canada is not None and labels_on(canada) == {"CAD per USD"} and canada.get_ylabel() == "CAD per USD (Log Scale)"
              and states is not None and labels_on(states) == {"CAD per USD", "GBP per USD"},
              (w.command_tokens(), canada and labels_on(canada), states and labels_on(states)))
        check("their charts the written line's", w.written_draws_the_same(shown))
        app.master_vars["us"].set(False)
        app._master_ticked(next(nation for nation in NATIONS if nation.key == "us"))
        w.settle()
        check("unticked: Canada's chart USD and GBP per CAD again", "--master" not in " ".join(w.command_tokens())
              and fx_axis() is not None and {"USD per CAD", "GBP per CAD"} <= labels_on(fx_axis()), w.command_tokens())
        w.tick("cpi", True)
        w.settle()
        index_axis = next((axis for axis in app.figures["cdn"][0].axes if "Consumer price index" in labels_on(axis)), None)
        check("“Price index (CPI)” ticked: the rates kept, on an axis outside the index's", app.flag_vars["fx"].get()
              and app.flag_vars["cpi"].get() and fx_axis() is not None and index_axis is not None and fx_axis() is not index_axis
              and fx_axis().spines["right"].get_position()[0] == "outward", w.command_tokens())
        w.tick("population", True)
        w.settle()
        check("“Population” ticked beside both: “Exchange rates”, the outermost, unticked", app.flag_vars["cpi"].get()
              and app.flag_vars["population"].get() and not app.flag_vars["fx"].get() and "--fx" not in w.command_tokens(),
              w.command_tokens())
        w.tick("fx", True)
        w.settle()
        check("“Exchange rates” ticked again: “Population” unticked, the index kept", app.flag_vars["cpi"].get()
              and app.flag_vars["fx"].get() and not app.flag_vars["population"].get(), w.command_tokens())
        w.tick("debt", True)
        w.settle()
        check("“Aggregate public debt” ticked beside the index and the rates: the rates unticked", app.flag_vars["cpi"].get()
              and not app.flag_vars["fx"].get() and app.flag_vars["debt"].get(), w.command_tokens())
        w.tick("fx", True)
        w.settle()
        check("“Exchange rates” ticked beside debt and the index: the index unticked", app.flag_vars["fx"].get()
              and not app.flag_vars["cpi"].get() and app.flag_vars["debt"].get(), w.command_tokens())
        check("its chart the written line's", w.written_draws_the_same(("cdn",)))
        w.tick("us", False)
        w.tick("uk", False)
        w.settle()
        check("one nation ticked: “Exchange rates” live, as the metals' boxes wait on it (54.14), its tick kept",
              app.flag_boxes["fx"].instate(["!disabled"]) and app.flag_vars["fx"].get())


def check_front_first(check: Check) -> None:
    """54.39: the tab in front drawn first and shown while the others are drawn behind it; a chart nothing of whose own changed kept; a Refresh draws every one."""
    begun: list[str] = []
    gate = threading.Event()
    real_build = gui.build_figure

    def held(country, dated):
        if begun:  # a drawing's first chart goes through, the others wait for the gate
            gate.wait(60)
        http.stop_if_left_behind()
        begun.append(country.key)
        return real_build(country, dated)

    def until(condition, seconds: float = 40.0) -> bool:
        end = time.monotonic() + seconds
        while not condition() and time.monotonic() < end:
            root.update()
            time.sleep(0.01)
        root.update()
        return bool(condition())

    gui.build_figure = held
    gate.set()
    w = Window(f"--na:ca,us,gb --yields:10y --compare:density -s:2002 {END} --no-cur")
    app, root = w.app, w.root
    try:
        app.notebook.select(app.tabs["compare"])
        root.update()
        begun[:] = []
        gate.clear()
        w.typed("start", "2001")
        shown = until(lambda: begun and app.drawn_config is not None and app.drawn_config.start.year == 2001)
        check("the comparison in front: its chart alone drawn, and shown at once", shown and begun == ["compare"] and app._current_tab_key() == "compare", (begun, app._current_tab_key()))
        check("... the status line says so", app.status.get().startswith("Drawn: Compare at ") and "the other tabs are being drawn" in app.status.get(), app.status.get())
        app._tick_wait()
        check("... the wait line, in grey, speaks of the other tabs, not of waiting", app.wait_text.get().startswith("The other tabs are being drawn")
              and str(app.wait_label.cget("foreground")) == gui.OTHERS_COLOUR, (app.wait_text.get(), str(app.wait_label.cget("foreground"))))
        check("... its dates, its choices kept to be remembered, and a zoom on it by its own settings", app.drawn_config is not None and app.drawn_choices is not None
              and app.kept_choices is not None and app._shown_for("compare").start.year == 2001)
        app.notebook.select(app.tabs["uk"])
        check("another tab gone to: named to the worker", until(lambda: app._front == "uk", 5), app._front)
        gate.set()
        w.settle()
        # At once, or after Canada's where that was begun before the click reached the worker.
        check("... drawn next, then the rest", begun in (["compare", "uk", "cdn", "us"], ["compare", "cdn", "uk", "us"]), begun)
        check("all drawn: the line gone, the status line as before", app._wait is None and app.status.get().startswith("Drawn: Canada, United States, United Kingdom and Compare at"), app.status.get())
        check("... each chart the command line's, byte for byte", w.written_draws_the_same())

        app.notebook.select(app.tabs["compare"])
        root.update()
        before, begun[:] = dict(app.pngs), []
        app.payload_vars["compare-measure"].set("population")
        app._choices_changed()  # as a click on its box does
        w.settle()
        check("the measure compared changed: the comparison drawn alone", begun == ["compare"] and app.pngs["compare"] != before["compare"], begun)
        check("... the nations' charts left as they are, and named in the log", all(app.pngs[key] is before[key] for key in ("cdn", "us", "uk"))
              and "Kept as drawn before, nothing of theirs having changed: Canada, United States, United Kingdom" in app.log.get("1.0", "end"))
        check("... every chart still the command line's, byte for byte", w.written_draws_the_same())

        begun[:] = []
        w.typed("us:max", "9")
        w.settle()
        check("a nation's own limit: its chart alone, whatever tab is in front", begun == ["us"], begun)
        begun[:] = []
        w.tick("uk", False)
        w.settle()
        w.tick("uk", True)
        w.settle()
        check("a nation unticked and ticked again: its chart as it stood, the comparison alone drawn each time", begun == ["compare", "compare"], begun)
        app.notebook.select(app.tabs["cdn"])
        root.update()
        w.tick("uk", False)
        w.settle()
        w.tick("uk", True)
        w.settle()
        check("... from a nation's tab: its own comes forward, though its chart was not drawn again", app._current_tab_key() == "uk", app._current_tab_key())

        app.notebook.select(app.tabs["compare"])
        root.update()
        begun[:] = []
        gate.clear()
        w.typed("start", "2003")
        until(lambda: begun and app.drawn_config.start.year == 2003)
        waiting = app._wait
        check("Start changed: the comparison first, a zoom on it by the new dates, one on a chart not yet drawn by its own",
              begun == ["compare"] and app._shown_for("compare").start.year == 2003 and app._shown_for("cdn").start.year == 2001, begun)
        w.typed("start", "2004")
        until(lambda: app.pending is not None, 5)
        check("changed again meanwhile: the line asks to wait again, its time so far from now", not waiting.counts_others and waiting.began > time.monotonic() - 30
              and app.wait_text.get() is not None, waiting.began)
        gate.set()
        w.settle()
        check("... the last choices drawn, every chart", app.shown_config.start.year == 2004 and begun[-4:] == ["compare", "cdn", "us", "uk"], begun)

        released: list[int] = []
        ask_failed_again = http.ask_failed_again
        http.ask_failed_again = lambda *_host: released.append(1) or []
        try:
            begun[:] = []
            app._refresh(automatic=True)
            w.settle()
            automatic, of_automatic = list(begun), list(released)
            begun[:] = []
            app.refresh_button.invoke()
            w.settle()
        finally:
            http.ask_failed_again = ask_failed_again
        check("the automatic refresh: every chart, a source that failed left alone", automatic == ["compare", "cdn", "us", "uk"] and not of_automatic, (automatic, of_automatic))
        check("the Refresh button: every chart, and that source asked again", begun == ["compare", "cdn", "us", "uk"] and released == [1], (begun, released))
    finally:
        gate.set()
        gui.build_figure = real_build
        w.close()


def check_batch35(check: Check) -> None:
    """Batch 35.3, 35.4: the wait line beside the build line while a chart is drawn, its arc turning, under it when narrow; a queued drawing part of the wait; the figures learned and saved; Earlier, Later and Zoom out."""
    # Each chart held until the checks have looked: a drawing with its downloads kept is over in a second.
    gate = threading.Event()
    real_build = gui.build_figure

    def held(country, drawn):
        gate.wait(60)
        http.stop_if_left_behind()  # as ``http._cached`` does at each request, which the harness stands in for (54.9)
        return real_build(country, drawn)

    gui.build_figure = held
    w = Window(f"-c -s:2015 {END}", settle=False)
    try:
        app, root = w.app, w.root
        began = time.monotonic()
        while not app.rendering and time.monotonic() - began < 30:
            root.update()
            time.sleep(0.01)
        root.update()
        check("the line and its arc in fuchsia (40.2)", str(app.wait_label.cget("foreground")) == "#FF00FF" and app.wait_arc.itemcget(app._wait_arc_item, "outline") == "#FF00FF",
              (str(app.wait_label.cget("foreground")), app.wait_arc.itemcget(app._wait_arc_item, "outline")))
        check("a drawing under way: the line shown", app.rendering and app.wait_row.winfo_manager() == "grid" and app.wait_text.get().startswith("Please wait"), app.wait_text.get())
        check("… in Terry's words, the time still expected and the time so far", re.fullmatch(r"Please wait(, nearly done| about \d+ (s|min) more) \(\d+ s so far\)", app.wait_text.get()), app.wait_text.get())
        check("… right of the build line, the column being wide enough", app.wait_row.grid_info()["row"] == 0 and app.wait_row.grid_info()["column"] == 1, app.wait_row.grid_info())
        check("… and no “Drawing …” in the status line", "Drawing …" not in app.status.get(), app.status.get())
        angle = app._arc_angle
        time.sleep(0.2)
        root.update()
        check("the arc turns", app._arc_angle != angle, (angle, app._arc_angle))
        saved_narrow = app.wait_text.get()
        app.wait_text.set(saved_narrow + " " + "x" * 400)
        root.update_idletasks()  # not update(): the line's tick, overdue on a loaded machine, writes its own words back
        app._arrange_wait()
        root.update_idletasks()
        check("too narrow for the column: under the build line", app.wait_row.grid_info()["row"] == 1 and app.wait_row.grid_info()["column"] == 0, app.wait_row.grid_info())
        app.wait_text.set(saved_narrow)
        root.update()
        app._arrange_wait()
        root.update()
        check("… wide enough again: back beside it", app.wait_row.grid_info()["row"] == 0, app.wait_row.grid_info())
        gate.set()
        w.settle()
        check("drawn: the line gone, its timers stopped", app._wait is None and app._wait_after is None and app._arc_after is None and not app.wait_row.winfo_manager(), app.wait_row.winfo_manager())
        check("the status line as before", app.status.get().startswith("Drawn"), app.status.get())
        check("the figures moved by the drawing", app._wait_figures.chart != wait.STARTING_CHART_SECONDS, app._wait_figures.to_saved())

        # A drawing queued behind the one under way is part of the wait.
        gate.clear()
        w.typed("start", "2016")
        began = time.monotonic()
        while not app.rendering and time.monotonic() - began < 30:
            root.update()
            time.sleep(0.01)
        current = app._wait
        w.typed("start", "2017")
        began = time.monotonic()
        while app.pending is None and time.monotonic() - began < 5:
            root.update()
            time.sleep(0.01)
        check("a drawing queued: part of the wait", app.pending is not None and current.then is not None and current.then() > 0.0
              and abs(current.remaining() - current.own_remaining() - current.then()) < 0.1, (current.remaining(), current.own_remaining()))
        check("… the status line says so", "Will redraw" in app.status.get(), app.status.get())
        check("… the drawing under way left behind (54.9)", app._stop.is_set())
        waited_from = current.began
        seen_after = None
        gate.set()
        began = time.monotonic()
        while (app.rendering or app.pending is not None) and time.monotonic() - began < 60:
            root.update()
            if app._wait is not None and app._wait is not current:
                seen_after = app._wait
            time.sleep(0.01)
        w.settle()
        check("… its wait carries on from when the wait began", seen_after is not None and seen_after.began == waited_from, seen_after)
        log = app.log.get("1.0", "end")
        check("… the one left behind stopped, and said so; no failure of it", log.count("Stopped, the settings having changed") == 1
              and "NOT DRAWN" not in log and app.shown_config.start.year == 2017, (log[-600:], app.shown_config))

        def begin(start: str) -> None:
            """Ask for a drawing from ``start``, and wait until it is under way, held at its chart."""
            gate.clear()
            w.typed("start", start)
            until = time.monotonic() + 30
            while not (app.rendering and app.target_config.start.year == int(start)) and time.monotonic() < until:
                root.update()
                time.sleep(0.01)

        def then(change) -> None:
            """Make ``change`` while the drawing is held, wait for it to be queued, and let both go."""
            change()
            until = time.monotonic() + 5
            while app.pending is None and time.monotonic() < until:
                root.update()
                time.sleep(0.01)
            gate.set()
            w.settle()

        # Back to the chart shown while another is drawn: it is drawn again, as the tabs may hold the other's charts.
        begin("2014")
        then(lambda: w.typed("start", "2017"))
        check("back to the chart shown, another being drawn: shown again", app.shown_config.start.year == 2017 and app.pending is None and app._wait is None
              and app.status.get().startswith("Drawn"), (app.shown_config.start, app.status.get()))
        # Away from the chart being drawn and back to it: stopped once, so queued as any other, and drawn.
        begin("2013")
        w.typed("start", "2012")
        until = time.monotonic() + 5
        while app.pending is None and time.monotonic() < until:
            root.update()
            time.sleep(0.01)
        w.typed("start", "2013")
        until = time.monotonic() + 5
        while (app.pending is None or app.pending[0].start.year != 2013) and time.monotonic() < until:
            root.update()
            time.sleep(0.01)
        queued = app.pending[0].start.year if app.pending is not None else None
        gate.set()
        w.settle()
        check("away from the chart being drawn and back: queued again, and drawn", queued == 2013 and app.shown_config.start.year == 2013, (queued, app.shown_config.start))
        # A Refresh during a drawing: the same choices drawn again.
        begin("2011")
        then(app._refresh)
        check("a Refresh during a drawing: its choices drawn, the settings kept", app.shown_config.start.year == 2011 and not app._pending_forced, app.shown_config.start)
    finally:
        gate.set()
        gui.build_figure = real_build
        w.close()

    # Earlier, Later and Zoom out (35.4).
    with window("-c -s:2001 --e:2010") as w:
        app, root = w.app, w.root
        controls = {key: app.date_widgets[key] for key in ("earlier", "later", "zoom-out")}
        check("the three buttons, as the page labels them", [str(each.cget("text")) for each in controls.values()] == ["◀ Earlier", "Later ▶", "Zoom out"])
        check("none greyed in the middle of the dates", not any(each.instate(["disabled"]) for each in controls.values()))
        check("each has its tip and its ⓘ", all(key in app.info_marks for key in controls) and all(gui._Tooltip.tips.get(each) for each in controls.values()))
        first = (w.app.payload_vars["start"].get(), w.app.payload_vars["end"].get())
        drawn = app.drawn_config
        wanted = frontend.move_dates_updates(drawn.start, drawn.end, shift=-frontend.DATE_STEP_FRACTION)
        controls["earlier"].invoke()
        w.settle()
        check("Earlier: half a window back, as on the page", (app.payload_vars["start"].get(), app.payload_vars["end"].get()) == (wanted["start"], wanted["end"]), wanted)
        check("… its charts the written line's", w.written_draws_the_same(), w.command_tokens())
        app.back_button.invoke()
        w.settle()
        check("… one step Back undoes", (app.payload_vars["start"].get(), app.payload_vars["end"].get()) == first, first)
        check("… and no step left behind", not app.history, app.history)
        controls["zoom-out"].invoke()
        w.settle()
        span = (app.drawn_config.end - app.drawn_config.start).days
        check("Zoom out: twice the span", abs(span - 2 * (drawn.end - drawn.start).days) <= 2, span)
        app.unzoom_button.invoke()
        w.settle()
        check("Unzoom brings it back", (app.payload_vars["start"].get(), app.payload_vars["end"].get()) == first)
        controls["later"].invoke()
        w.settle()
        controls["later"].invoke()
        w.settle()
        check("Later, twice: on by a whole window", app.drawn_config.start > drawn.start + pd.Timedelta(days=(drawn.end - drawn.start).days * 0.9), app.drawn_config.start)
        log = app.log.get("1.0", "end")
        check("the message log says each", "--- earlier: " in log and "--- zoomed out: " in log and "--- later: " in log, log[-300:])
    with window("-c -s:2015") as w:
        app, root = w.app, w.root
        check("a chart ending today: Later greyed, the others not", app.date_widgets["later"].instate(["disabled"]) and not app.date_widgets["earlier"].instate(["disabled"])
              and not app.date_widgets["zoom-out"].instate(["disabled"]))
        app.info_marks["later"].event_generate("<Button-1>")
        root.update()
        check("… its ⓘ says why", app.info_shown[2] == "Greyed because the chart ends today.", app.info_shown)
        app._close_info()
        app.info_marks["earlier"].event_generate("<Button-1>")
        root.update()
        check("… not greyed: no reason, and More", app.info_shown[2] == "", app.info_shown)
        app._close_info()
    first = frontend.EARLIEST_DATE
    today = pd.Timestamp.today().normalize()
    at_both = {each.key: each.greyed for each in frontend.date_buttons(types.SimpleNamespace(start=first, end=today))}
    check("from the earliest date to today: all three greyed, each saying why", all(at_both.values()) and "1600-01-01" in at_both["earlier"] and "ends today" in at_both["later"], at_both)
    check("before a chart is drawn: all three greyed", all(each.greyed for each in frontend.date_buttons(None)))


def check_batch133(check: Check) -> None:
    """Batch 13.3: the real yields as terms of their own: each panel offers its nation's, none ticked; a box ticked is written and drawn, dashed, in its nominal term's colour; a real yield alone."""
    with window(f"--na:ca,us,gb,de -s:2015 --no-gdp --no-debt --no-interest {END}") as w:
        app = w.app
        # A nation offering one yield term has no list in its panel (Italy's and the Netherlands' 10-year, batch 14.3);
        # Portugal's five daily terms have one since 9.13, France's eight since 9.14, Spain's three since 9.25; Italy's and
        # the Netherlands' since batch 51.4 (b), their 10-year beside t10, the 10-year less the target.
        listed = tuple(n for n in NATION_KEYS if f"{n}:yields" in app.choice_editors)
        check("every nation a yields list: Italy's and the Netherlands' since batch 51.4 (b), their 10-year and t10",
              set(listed) == set(NATION_KEYS), listed)

        def editor(nation: str):
            return app.choice_editors[f"{nation}:yields"]

        def nominal(nation: str) -> dict[str, bool]:
            """Its market terms' boxes, ticked or not: the yields less the target (batch 51.4 (b)) are batch514's, less later inflation (51.6) batch516's."""
            return {value: box.get() for value, box in editor(nation).boxes.items() if not value.startswith(("t", "i"))}

        pt_boxes = nominal("pt")
        check("Portugal's panel: its five terms, the 10-year alone ticked at the start (54.19)",
              pt_boxes == {"2y": False, "3y": False, "5y": False, "7y": False, "10y": True}, pt_boxes)
        es_boxes = nominal("es")
        check("Spain's panel: its three terms, the 10-year alone ticked at the start (54.19)",
              es_boxes == {"3y": False, "5y": False, "10y": True}, es_boxes)
        fr_boxes = nominal("fr")
        check("France's panel: its eight terms, the 10-year alone ticked at the start (54.19)",
              fr_boxes == {"1y": False, "2y": False, "3y": False, "5y": False, "7y": False, "10y": True, "20y": False,
                           "30y": False}, fr_boxes)
        real = {n: [value for value in editor(n).boxes if value.startswith("r")] for n in listed}
        check("each panel offers its nation's real terms", real == {
            "cdn": ["r30"], "us": ["r5", "r7", "r10", "r20", "r30"], "uk": ["r5", "r7", "r10", "r20", "r30"], "de": ["r5", "r7", "r10"],
            "fr": [], "pt": [], "it": [], "es": [], "nl": [], "jp": [], "au": [], "fi": [], "ie": [], "dk": [], "no": [], "kr": [], "in": [], "cn": [],
            "mx": ["r10", "r20", "r30"], "za": [], "br": ["r5", "r10", "r20", "r30"], "ch": [], "se": [], "nz": [], "is": ["r10"], "pl": [], "cz": [], "hu": [], "ro": [], "eu": [],
        }, real)
        ticked = {n: [value for value in real[n] if editor(n).boxes[value].get()] for n in listed if real[n]}
        check("none ticked at the start (54.19), but Iceland's, its chart's own (14.3)",
              ticked == {n: ["r10"] if n == "is" else [] for n in ticked}, ticked)
        check("a box's caption is its term", str(editor("us").widgets[list(editor("us").boxes).index("r10")].cget("text")) == "r10")
        captioned = {n: any(widget.winfo_class() == "TLabel" and str(widget.cget("text")) == "real:" for widget in all_widgets(editor(n).frame))
                     for n in listed}
        check("the row captioned “real:” in each panel offering real terms, none in the others' (no real yields)",
              captioned == {n: bool(real[n]) for n in listed}, captioned)
        greys = {str(widget.cget("foreground")) for widget in all_widgets(editor("us").frame) if widget.winfo_class() == "TLabel" and str(widget.cget("text")) == "real:"}
        check("“real:” in the text's own colour, not grey (batch 50.1)", greys == {""}, greys)
        editor("us").boxes["r10"].set(True)
        editor("us").box_changed("r10")
        w.settle()
        config = options.drawn_config(cli.parse_args(["--no-gui", *w.command_tokens()]), "us")
        check("r10 ticked for the U.S.: written, and drawn with its 10-year",
              config.yield_terms == ("10y", "r10"), w.command_tokens())
        check("the others' charts unchanged", "r10" not in options.drawn_config(cli.parse_args(["--no-gui", *w.command_tokens()]), "cdn").yield_terms)
        lines = {line.get_label(): line for axis in app.figures["us"][0].axes for line in axis.get_lines()}
        check("drawn dashed, in the nominal 10-year's colour", "10-Year Real Yield" in lines and lines["10-Year Real Yield"].get_linestyle() != "-"
              and lines["10-Year Real Yield"].get_color() == lines["10-Year Yield"].get_color(), sorted(lines))
        check("its charts the written line's", w.written_draws_the_same(), w.command_tokens())
    with window(f"-u --y:r10 -s:2015 --no-gdp --no-debt --no-interest {END}") as w:
        check("a real yield alone: its box the one ticked", [value for value, variable in w.app.choice_editors["us:yields"].boxes.items() if variable.get()] == ["r10"])
        check("the title says so", "U.S. Treasury Real Yields" in w.app.figures["us"][0].texts[0].get_text() if w.app.figures["us"][0].texts else False,
              [text.get_text() for text in w.app.figures["us"][0].texts])


def _subtitles(app, key: str) -> tuple[str, str]:
    """A chart's subtitle as drawn, and as Export chart writes it."""
    figure, drawn = app.figures[key]
    return getattr(figure, export._SUBTITLE_ATTR).get_text(), export.chart_data(figure, drawn.for_nation(key), key).subtitle


def check_batch37(check: Check) -> None:
    """Batch 37.2: the saved data's subtitle ends with the version; a window started with --no-ver leaves it out, writes it in its lines, keeps it through Reset and Back, and never remembers it."""
    with window(f"-u -s:2015 {END}") as w:
        app = w.app
        drawn, saved = _subtitles(app, "us")
        check("a plain start: the subtitle, then the version, and nothing in its lines", saved == f"{drawn}; {version_text()}"
              and options.NO_VERSION_TOKEN not in w.command_tokens() and options.NO_VERSION_TOKEN not in app.web_address.get(), saved)
        plain_png = app.pngs["us"]
    with window(f"--no-ver -u -s:2015 {END}") as w:
        app = w.app
        drawn, saved = _subtitles(app, "us")
        check("started with --no-ver: the subtitle alone", saved == drawn, saved)
        check("the same chart drawn", app.pngs["us"] == plain_png)
        check("the command line and the web address keep it", options.NO_VERSION_TOKEN in w.command_tokens() and options.NO_VERSION_TOKEN in app.web_address.get(),
              (app.command.get(), app.web_address.get()))
        check("no control for it", "version" not in app.flag_vars)
        app._reset()
        w.settle()
        drawn, saved = _subtitles(app, "us")
        check("Reset keeps it: in the line, and in the data", options.NO_VERSION_TOKEN in w.command_tokens() and saved == drawn, (app.command.get(), saved))
        check("Reset greyed at the defaults, whatever --no-ver says", not enabled(app.reset_button), app.command.get())
        app._back()
        w.settle()
        drawn, saved = _subtitles(app, "us")
        check("Back keeps it", options.NO_VERSION_TOKEN in w.command_tokens() and saved == drawn, (app.command.get(), saved))
        app._remember()
        state, _note, _path = frontend.load_state()
        check("not remembered: the settings file has no word of it", "version" not in state.get("flags", {}) and state.get("flags"), sorted(state.get("flags", {}))[:5])
        choices, _notes = frontend.starting_choices(cli.parse_args([]), {}, {}, state)
        check("so the next plain start has the version in its data, and no word of it in its line", "version" not in choices[1]
              and options.NO_VERSION_TOKEN not in options.command_line_tokens(*choices))


def check_batch38(check: Check) -> None:
    """Batch 38: what a command line starts from: the settings remembered, or Reset's values with the box unticked once it names a series; --rem and --no-rem; --save --rem."""
    folder_root = str(temp_folders.make("verify_gui_b38"))
    appdata = os.environ["APPDATA"]
    os.environ["APPDATA"] = folder_root

    def kept() -> dict:
        state, _note, _path = frontend.load_state()
        return state

    def started(line: str) -> "Window":
        """A window started as ``run_gui`` starts one from this command line, from what is in the settings file."""
        payloads, flags, _parser = cli.parse_choices([*line.split(), "--no-gui"])
        flags.pop("gui")
        config = cli.parse_args([*line.split(), "--no-gui"])
        state, _note, remembered_in = frontend.load_state()
        choices, notes = frontend.starting_choices(config, payloads, flags, state, remembered_in)
        root = new_root(SIZE)
        opened = Window.__new__(Window)
        opened.root, opened.app = root, gui.RatesPlotApp(root, choices, notes, state, normal_geometry=SIZE, **gui.line_start(payloads, flags, state))
        opened.settle()
        return opened

    def nations(app) -> list[str]:
        return [name for name in frontend.nation_boxes() if app.flag_vars[name].get()]

    defaults_payloads, defaults_flags = options.choices_from_config(cli.parse_args([]))
    remembered = {
        "version": frontend.STATE_VERSION,
        "payloads": {**defaults_payloads, "start": "2005", "end": END.split(":")[1]},
        "flags": {**defaults_flags, "spreads": True, "regression": True, "germany": True},
        "zoom": "actual",
        "geometry": SIZE,
        "save_folder": folder_root,
    }
    try:
        frontend.save_state(remembered)
        w = started("-c")
        app = w.app
        check("a line naming no series: from the settings remembered, the box ticked", w.text("start") == "2005" and app.flag_vars["spreads"].get()
              and app.flag_vars["regression"].get() and app.zoom.get() == "actual" and boxes_of(app) == (True, True), app.command.get())
        check("... with what it names laid over them", nations(app) == ["cdn"], nations(app))
        w.close()
        # 54.29: a line naming the comparison opens on its tab, whatever tab is remembered; any other line on that one.
        frontend.save_state(remembered | {"tab": "us"})
        for line, front in (("--na:ca,us --com:10y", frontend.COMPARE_KEY), ("--na:ca,us --compare", frontend.COMPARE_KEY), ("--na:ca,us", "us")):
            w = started(f"--no-rem {line}")
            check(f"{line}: opened on the tab {front}", w.app._current_tab_key() == front, w.app._current_tab_key())
            w.close()

        frontend.save_state(remembered)
        w = started("--no-rem -c")
        app = w.app
        check("--no-rem: the same settings, the box unticked", w.text("start") == "2005" and app.flag_vars["spreads"].get() and boxes_of(app) == (False, False), app.command.get())
        check("... and written in no line", not any("rem" in token for token in w.command_tokens()) and "rem" not in app.web_address.get().split("?")[-1], app.web_address.get())
        w.close()
        check("... closing leaves the settings as they were", kept()["payloads"]["start"] == "2005", kept()["payloads"]["start"])

        frontend.save_state(remembered)
        w = started(f"--gdp -s:2015 {END}")
        app = w.app
        check("a line naming a series: GDP alone, nothing remembered: no spreads, no regression segments, none of the default series", app.flag_vars["gdp"].get()
              and not any(app.flag_vars[name].get() for name in ("debt", "interest", "yield", "policy", "inflation", "mortgages", "spreads", "regression")), app.command.get())
        check("... Canada, the U.S. and the UK, Germany remembered not", nations(app) == ["cdn", "us", "uk"], nations(app))
        check("... the start named, and every other field at Reset's", w.text("start") == "2015", w.text("start"))
        check("... the preview as Reset sets it", app.zoom.get() == "fit", app.zoom.get())
        check("... the box unticked", boxes_of(app) == (False, False))
        check("... and said in the log", "starts from Reset's values" in app.log.get("1.0", "end"), app.log.get("1.0", "end")[-200:])
        check("... the command line says only what it drew", w.command_tokens() == ["--gdp", "--start:2015", "--end:" + END.split(":")[1]], w.command_tokens())
        w.close()
        after = kept()
        check("closed with the box unticked: the settings remembered as they were", after["payloads"]["start"] == "2005" and after["flags"]["spreads"] and after["zoom"] == "actual",
              (after["payloads"]["start"], after["flags"]["spreads"], after["zoom"]))
        check("... the window's place and the save folder kept", after["geometry"] and after["save_folder"] == folder_root, after.get("save_folder"))

        frontend.save_state(remembered)
        w = started(f"--policy -c -s:2015 {END}")
        app = w.app
        check("--policy: the policy rate alone, no yields, no right axis", app.flag_vars["policy"].get()
              and not any(app.flag_vars[name].get() for name in ("gdp", "debt", "interest", "yield", "inflation", "mortgages")) and boxes_of(app) == (False, False), app.command.get())
        set_boxes(app, True)
        app._remember()
        check("the box ticked by hand: this chart kept", kept()["payloads"]["start"] == "2015" and kept()["flags"]["policy"] and not kept()["flags"]["gdp"], kept()["payloads"]["start"])
        w.close()

        frontend.save_state(remembered)
        w = started(f"--rem --gdp --yield -s:2016 {END}")
        app = w.app
        check("--rem with series named: from Reset's values, the box ticked", boxes_of(app) == (True, True) and w.text("start") == "2016"
              and app.flag_vars["gdp"].get() and app.flag_vars["yield"].get() and not app.flag_vars["debt"].get(), app.command.get())
        check("... written in no line", not any("rem" in token for token in w.command_tokens()), w.command_tokens())
        w.close()
        check("... so this chart is kept", kept()["payloads"]["start"] == "2016" and not kept()["flags"]["policy"], kept()["payloads"]["start"])

        # --no-policy names nothing: the remembered spreads stay, and debt, off by default, stays as remembered (54.19).
        frontend.save_state({**remembered, "flags": {**remembered["flags"], "debt": True}})
        w = started("--no-policy")
        app = w.app
        check("--no-policy names nothing: the settings remembered, the policy rate off, the box ticked", w.text("start") == "2005"
              and app.flag_vars["spreads"].get() and app.flag_vars["debt"].get() and app.flag_vars["yield"].get()
              and not app.flag_vars["policy"].get() and boxes_of(app) == (True, True), app.command.get())
        w.close()

        # Settings kept before 9.50 (54.19), when a blank Start was the automatic one: every other field is written out in the file.
        old = {**remembered, "payloads": {**remembered["payloads"], "start": ""}}
        frontend.state_path().write_text(json.dumps(old), encoding="utf-8")
        w = started("")
        check("a file from before the factory settings, its Start blank: the automatic start, auto", w.text("start") == "auto"
              and "--start:auto" in w.command_tokens(), (w.text("start"), w.command_tokens()))
        w.close()
        check("... kept so, the file marked", kept()["payloads"]["start"] == "auto" and kept().get(frontend._FACTORY_KEY) is True, kept()["payloads"]["start"])
        frontend.save_state(old)
        w = started("")
        check("one kept since: a blank Start is the factory Start", w.text("start") == "" and not any("--start" in t for t in w.command_tokens()), w.command_tokens())
        w.close()

        # A run with no window (38.1).
        frontend.save_state(remembered)
        saved = Path(folder_root) / "b38.csv"
        with contextlib.redirect_stdout(io.StringIO()):
            cli.main([f"--save:{saved}", "-c", "-s:2017", END])
        check("--save alone: the settings remembered as they were", kept()["payloads"]["start"] == "2005", kept()["payloads"]["start"])
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            cli.main([f"--save:{saved}", "-c", "-s:2017", END, "--rem"])
        after = kept()
        check("--save --rem: the run's choices written, Canada's, from the defaults", after["payloads"]["start"] == "2017" and after["flags"]["cdn"] and not after["flags"]["us"]
              and not after["flags"]["spreads"], (after["payloads"]["start"], after["flags"]["us"]))
        check("... the window's place and the save folder kept, and it says where", after["geometry"] == SIZE and after["save_folder"] == folder_root
              and str(frontend.state_path()) in printed.getvalue(), printed.getvalue()[-200:])
        check("... no flag of its own among them", "remember" not in after["flags"], sorted(after["flags"])[:4])
        w = started("")
        check("... and the next window starts from them", w.text("start") == "2017" and nations(w.app) == ["cdn"], w.text("start"))
        w.close()
        frontend.save_state(remembered)
        line = ["--no-yield", "--no-policy", "--no-inflation", "--no-mortgages", "--rem"]
        payloads, flags, _parser = cli.parse_choices(line)
        check("--rem with no curve: nothing written, the windows' rule", frontend.remember_from_command_line(cli.parse_args(line), payloads, flags) is None
              and kept()["payloads"]["start"] == "2005", kept()["payloads"]["start"])
    finally:
        os.environ["APPDATA"] = appdata


def check_batch501(check: Check) -> None:
    """Batch 50.1 (decision 189): the levels' label, the limits' heading over Max and Top with its ⓘ, in each nation's panel."""
    with window(f"-c -u {END}") as w:
        app, root = w.app, w.root
        for nation in ("cdn", "us"):
            label = app.value_labels.get(f"{nation}:debt-parts")
            check(f"{nation}: the levels' label in Terry's words", label is not None and str(label.cget("text")) == "Debt and interest by level",
                  label.cget("text") if label is not None else None)
            mark = app.info_marks.get(f"{nation}:limits")
            head = mark.master if mark is not None else None
            texts = [str(child.cget("text")) for child in head.winfo_children()] if head is not None else []
            check(f"{nation}: “Axis limits” and its ⓘ", texts == ["Axis limits", "ⓘ"], texts)
            limits = head.master if head is not None else None
            rows = sorted({int(child.grid_info()["row"]) for child in limits.grid_slaves() if child is not head}) if limits is not None else []
            check(f"{nation}: the heading over the limits, row 0, Max and Top under it, Min and Bottom under them",
                  head is not None and int(head.grid_info()["row"]) == 0 and int(head.grid_info()["columnspan"]) == 2 and rows == [1, 2], rows)
        app.info_marks["us:limits"].event_generate("<Button-1>")
        root.update()
        check("its panel: the limits' help, More to their topic", app.info_shown is not None and app.info_shown[1].startswith(frontend.LIMITS_HELP)
              and app.info_panel is not None and app.info_panel.title() == "Axis limits", app.info_shown)
        app._close_info()


def check_batch503(check: Check) -> None:
    """Batch 50.3 (decision 189): a nation's ⓘ adds its own lines and its command line; More opens the topic at its section."""

    def panel_buttons(app) -> dict[str, tk.Widget]:
        return {widget.cget("text"): widget for widget in all_widgets(app.info_panel) if widget.winfo_class() == "TButton"}

    with window(f"--na:ca,jp -u {END}") as w:
        app, root = w.app, w.root
        for key, topic in (("cdn:yields", "yields"), ("jp:spread-pairs", "spreads"), ("jp:limits", "limits"), ("cdn:mortgage-terms", "mortgages")):
            nation = frontend.key_nation(key)
            section = frontend.help_section(topic, nation)
            app.info_marks[key].event_generate("<Button-1>")
            root.update()
            tip = app.info_shown[1] if app.info_shown else ""
            check(f"{key}: its panel adds {nation.name}'s own lines, plain", section is not None and section.plain in tip and "](" not in tip, tip[-200:])
            if ":limits" not in key:
                check(f"{key}: the command line in {nation.name}'s form", f"Command line: --{nation.prefix}:" in tip, tip[-80:])
            panel_buttons(app)["More"].invoke()
            root.update()
            text = next(widget for widget in all_widgets(app.topic_windows[topic]) if widget.winfo_class() == "Text")
            top = text.get(text.index("@0,0"), text.index("@0,0 lineend"))
            # At the window's top, or, a section near the topic's end, shown with the view at the end.
            at_end = text.yview()[1] >= 0.999 and text.bbox(gui._heading_mark(section.heading)) is not None
            check(f"{key}: More opens {topic} at {nation.name}'s section", top.strip() == section.heading or at_end, (top, text.yview()))
        app.info_marks["cdn:max"].event_generate("<Button-1>")
        root.update()
        check("Canada's Max: the general text, every nation's alike", "C$" not in app.info_shown[1] and "Command line: --cdn:max:" in app.info_shown[1],
              app.info_shown[1])
        panel_buttons(app)["More"].invoke()
        root.update()
        text = next(widget for widget in all_widgets(app.topic_windows["limits"]) if widget.winfo_class() == "Text")
        check("its More: the limits at their top, the window kept", text.index("@0,0").split(".")[0] == "1", text.index("@0,0"))
        for window_ in app.topic_windows.values():
            window_.destroy()


def check_batch514(check: Check) -> None:
    """Batch 51.4 (b): the yields less the inflation target: each panel offers its nation's under a row "less target:", none ticked; t10 ticked is written and drawn, in short dashes in the 10-year's colour; alone, the title says so."""
    with window(f"--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se,nz,is,pl,cz,hu,ro,eu -s:2015 --no-gdp --no-debt --no-interest {END}") as w:
        app = w.app

        def editor(nation: str):
            return app.choice_editors[f"{nation}:yields"]

        listed = tuple(n for n in NATION_KEYS if f"{n}:yields" in app.choice_editors)
        check("every nation has a yields list: Italy and the Netherlands too, their 10-year and t10", set(listed) == set(NATION_KEYS), listed)
        made_up = {n: [value for value in editor(n).boxes if value.startswith("t")] for n in listed}
        every = ["t5", "t7", "t10", "t20", "t30"]
        check("each panel offers its nation's yields less the target", made_up == {
            "cdn": ["t5", "t7", "t10"], "us": [], "uk": [], "de": ["t20", "t30"], "fr": every, "pt": ["t5", "t7", "t10"],
            "it": ["t10"], "es": ["t5", "t10"], "nl": ["t10"], "jp": every, "au": ["t5", "t10"], "fi": ["t10"],
            "ie": ["t10"], "dk": [],  # no target of its own (decision 212)
            "no": ["t10"],  # Norges Bank's (decision 215)
            "kr": ["t10"],  # the Bank of Korea's (decision 260)
            "in": every,  # the Reserve Bank of India's (decision 264)
            "cn": [],  # no target of its central bank's (decision 271)
            "mx": ["t5"],  # Banco de México's; its real yields stand at 10, 20 and 30 years (batch 14.3)
            "za": ["t10"],  # the Treasury's and the Reserve Bank's (batch 14.3)
            "br": [],  # its real yields stand at 5 and 10 years (batch 14.3)
            "ch": [],  # its central bank has no target (batch 14.3)
            "se": ["t5", "t7", "t10"],  # the Riksbank's (batch 14.3)
            "nz": ["t10"],  # the government's and the Reserve Bank's (batch 14.3)
            "is": ["t5"],  # the Central Bank of Iceland's (batch 14.3); its 10-year is a real one
            "pl": ["t10"], "cz": ["t10"], "hu": ["t5", "t10", "t20"], "ro": ["t5", "t10"],  # their central banks' (batch 14.3)
            "eu": ["t10"],  # the ECB's, the euro area's (Terry, 2026-12-27)
        }, made_up)
        check("none ticked at the start", not any(editor(n).boxes[value].get() for n in listed for value in made_up[n]))
        captioned = {n: any(widget.winfo_class() == "TLabel" and str(widget.cget("text")) == "less target:" for widget in all_widgets(editor(n).frame))
                     for n in listed}
        check("the row captioned “less target:” in each panel offering one, none in the U.S.', the UK's, Denmark's or China's",
              captioned == {n: bool(made_up[n]) for n in listed}, captioned)
        editor("cdn").boxes["t10"].set(True)
        editor("cdn").box_changed("t10")
        w.settle()
        config = options.drawn_config(cli.parse_args(["--no-gui", *w.command_tokens()]), "cdn")
        check("t10 ticked for Canada: written, and drawn with its 10-year",
              config.yield_terms == ("10y", "t10"), w.command_tokens())
        editor("cdn").boxes["r30"].set(True)  # a real yield beside it, whose dashes are others
        editor("cdn").box_changed("r30")
        w.settle()
        lines = {line.get_label(): line for axis in app.figures["cdn"][0].axes for line in axis.get_lines()}
        made = lines.get("10-Year Yield Less Target")
        check("drawn in short dashes of its own, in the nominal 10-year's colour",
              made is not None and made.get_linestyle() != "-" and made.get_color() == lines["10-Year Yield"].get_color()
              and made._unscaled_dash_pattern != lines["30-Year Real Yield"]._unscaled_dash_pattern, sorted(lines))
        check("its charts the written line's", w.written_draws_the_same(), w.command_tokens())
        # 14.3 (decision 211): the tabs' captions whole with every nation ticked; in rows, by their names at any width, since 56.4.
        labels = app.tab_rows.labels

        def tabs() -> tuple[list[str], bool, list[int]]:
            """The captions in their order, whether each is whole within the rows, and how many a row holds."""
            shown = [labels[key] for row in app.tab_rows.rows for key in row]
            whole = all(label.winfo_width() >= label.winfo_reqwidth() and label.winfo_x() + label.winfo_width() <= app.tab_rows.winfo_width() for label in shown)
            return [str(label.cget("text")) for label in shown], whole, [len(row) for row in app.tab_rows.rows]

        def sized(width: int) -> bool:
            """Make the window ``width`` px wide; whether it came to be so. One minimised by a person at the screen keeps its old width until restored (2026-12-28)."""
            if app.root.state() == "iconic":
                app.root.deiconify()
            app.root.geometry(f"{width}x{app.root.winfo_height()}")
            w.until(lambda: app.root.winfo_width() == width)
            w.pump()
            return app.root.winfo_width() == width

        names = [frontend.TAB_TITLES[key] for key in NATION_KEYS]
        wide = app.root.geometry()
        shown, whole, wide_rows = tabs()
        check("every nation ticked: each tab's name whole, in rows", whole and shown == names and len(wide_rows) > 1, tabs())
        reached = sized(1500)
        shown, whole, rows = tabs()
        check("a narrower window: more rows, the names whole still", reached and shown == names and whole and len(rows) > len(wide_rows),
              (tabs(), app.root.geometry(), app.root.state()))
        reached = sized(3000)  # thirty names ask 2,171 px, of the 2,224 this leaves them (2026-12-28)
        shown, whole, rows = tabs()
        check("a wide one: a single row", reached and shown == names and whole and len(rows) == 1, (tabs(), app.root.geometry(), app.root.state()))
        app.root.geometry(wide)
        w.pump()
    with window(f"--na:jp --y:t10 -s:2015 --no-gdp --no-debt --no-interest {END}") as w:
        check("a yield less the target alone: its box the one ticked",
              [value for value, variable in w.app.choice_editors["jp:yields"].boxes.items() if variable.get()] == ["t10"])
        check("the title says so", "Yields Less Target" in w.app.figures["jp"][0].texts[0].get_text() if w.app.figures["jp"][0].texts else False,
              [text.get_text() for text in w.app.figures["jp"][0].texts])


def check_batch5441(check: Check) -> None:
    """54.41: large percentages as multiples in the window: GDP against Canada from 1955, both ways in the read-out; a later Start, and they are in even steps again, at once; back, and multiples again."""
    with window(f"--na:ca,gb,de,au --com:gdp --base:ca -s:1955 {END}") as w:
        app = w.app
        app.notebook.select(app.tabs["compare"])

        def axes() -> list[str]:
            return [ax.get_ylabel() for ax in app.figures["compare"][0].axes if ax.yaxis.get_visible()]

        multiples, even = ["Multiple of Canada (Log Scale)"] * 2, ["% above or below Canada"] * 2
        check("from 1955: multiples of Canada on both sides", axes() == multiples, axes())
        said = {curve.name.split(":")[0]: curve.texts for curve in hover.chart_lines(app.figures["compare"][0]).curves}
        check("the read-out gives both, Canada 1x", said["Canada"] == ("1x (0.0%)",) and all("x (" in text and text.endswith("%)") for text in said["Germany"]),
              (said["Canada"], said["Germany"][:3]))
        check("the chart the written line's", w.written_draws_the_same(("compare",)), w.command_tokens())
        w.typed("start", "2012")
        w.settle()
        check("from 2012: in even steps", axes() == even, axes())
        w.typed("start", "1955")
        w.settle()
        check("back to 1955: multiples again", axes() == multiples and w.written_draws_the_same(("compare",)), axes())


def check_batch5437(check: Check) -> None:
    """Batch 54.37 (decision 253): Japan's and Australia's debt at face value, ticked, and at market value, a box beside it in each one's panel; both drawn, the written line's; greyed by a level."""
    with window(f"--na:jp,au --debt -s:2015 {END}") as w:
        app = w.app

        def names(key: str) -> list[str]:
            return [export.series_of(line)[0] for ax in app.figures[key][0].axes for line in ax.get_lines() if export.series_of(line)]

        editors = {key.split(":")[0]: editor for key, editor in app.choice_editors.items() if key.endswith(":aggregate")}
        check("a list for every nation but South Korea, India, New Zealand, Iceland, Romania and the European Union (54.55)",
              sorted(editors) == sorted(nation.key for nation in TRUE_NATIONS if nation.key not in ("kr", "in", "nz", "is", "ro", "eu")), sorted(editors))
        captions = {key: [str(widget.cget("text")) for widget in editors[key].widgets if widget.winfo_class() == "TCheckbutton"] for key in ("jp", "au")}
        check("two boxes, Face value ticked, Market value not", set(map(tuple, captions.values())) == {("Face value", "Market value")}
              and all([editors[key].boxes[item].get() for item in ("gross", "market")] == [True, False] for key in captions), captions)
        check("each drawn at face value", names("jp") == ["Japanese General Government Debt (face value)"]
              and names("au") == ["Australian General Government Debt (face value)"], (names("jp"), names("au")))
        editors["jp"].boxes["market"].set(True)
        editors["jp"].box_changed("market")
        w.settle()
        check("Japan's market value ticked: both drawn, Australia's as before, Japan's own written",
              names("jp") == [f"Japanese General Government Debt ({value} value)" for value in ("face", "market")]
              and names("au") == ["Australian General Government Debt (face value)"]
              and "--jp:aggregate:gross,market" in w.command_tokens(), (names("jp"), w.command_tokens()))
        check("its charts the written line's", w.written_draws_the_same(("jp", "au")), w.command_tokens())
        check("its boxes live while it has no level", all(enabled(widget) for widget in editors["jp"].widgets))
        levels = app.level_editors["jp:debt-parts"]
        levels.boxes["f"].set(True)
        levels.box_changed()
        w.settle()
        check("a level ticked: Japan's boxes greyed, Australia's live, the list left out of the line",
              not any(enabled(widget) for widget in editors["jp"].widgets) and all(enabled(widget) for widget in editors["au"].widgets)
              and not any("aggregate" in token for token in w.command_tokens()), w.command_tokens())


def check_batch5455(check: Check) -> None:
    """Batch 54.55 (decision 294): debt at market value in fifteen nations' panels more, the UK's beside its net debt in a colour of its own, the U.S.' said to be the federal part's; and the two comparisons, at market value and market over face value."""
    with window(f"--na:ca,us,gb,de --debt -s:2015 {END}") as w:
        app = w.app

        def names(key: str) -> list[str]:
            return [export.series_of(line)[0] for ax in app.figures[key][0].axes for line in ax.get_lines() if export.series_of(line)]

        def boxes(key: str) -> list[tuple[str, bool]]:
            editor = app.choice_editors[f"{key}:aggregate"]
            captions = [str(widget.cget("text")) for widget in editor.widgets if widget.winfo_class() == "TCheckbutton"]
            return list(zip(captions, (box.get() for box in editor.boxes.values())))

        check("Canada's, the U.S.' and Germany's panels: Face value ticked, Market value not",
              all(boxes(key) == [("Face value", True), ("Market value", False)] for key in ("cdn", "us", "de")), [boxes(key) for key in ("cdn", "us", "de")])
        check("the UK's three, face value alone ticked", boxes("uk") == [("Face value", True), ("Net (public sector, ex banks)", False), ("Market value", False)], boxes("uk"))
        for key in ("uk", "us"):
            editor = app.choice_editors[f"{key}:aggregate"]
            for item in (("net", "market") if key == "uk" else ("market",)):
                editor.boxes[item].set(True)
                editor.box_changed(item)
        w.settle()
        check("the UK's net and market value ticked: its three debts drawn", names("uk") == [
            "UK General Government Gross Debt", "UK General Government Debt (market value)", "UK Public Sector Net Debt (ex banks)"], names("uk"))
        colours = {export.series_of(line)[0]: line.get_color() for ax in app.figures["uk"][0].axes for line in ax.get_lines() if export.series_of(line)}
        check("each in a colour of its own, the net debt's slate as before", len(set(colours.values())) == 3 and colours["UK Public Sector Net Debt (ex banks)"] == "#708090", colours)
        check("the U.S.' market value ticked: both drawn, its name saying what is at face value",
              names("us") == ["Aggregate US Public Debt", "Aggregate US Public Debt (market value; state & local at face value)"], names("us"))
        check("written, each nation's own; Canada's and Germany's as before", "--uk:aggregate:gross,net,market" in w.command_tokens() and "--us:aggregate:gross,market" in w.command_tokens()
              and names("cdn") == ["Aggregate CDN Public Debt"] and names("de") == ["German General Government Gross Debt"], w.command_tokens())
        check("the charts the written line's", w.written_draws_the_same(("cdn", "us", "uk", "de")), w.command_tokens())
    with window(f"--na:ca,us,gb,kr -s:2015 --com {END}") as w:
        app = w.app
        app.notebook.select(app.tabs["compare"])
        w.pump(5)
        editor = app.choice_editors["compare-measure"]
        others = [str(widget.cget("text")) for widget in editor.flows[5].frame.winfo_children()]
        check("“Debt at market value” and “Market over face value” after “Public debt”", others[others.index("Public debt") + 1:][:2] == ["Debt at market value", "Market over face value"], others)

        def choose(measure: str) -> tuple[list[str], list[str]]:
            """The comparison of ``measure``: its curves' names and its axes' labels."""
            editor.boxes[measure].set(True)
            editor.box_changed(measure)
            w.settle()
            figure = app.figures["compare"][0]
            return [export.series_of(line)[0] for ax in figure.axes for line in ax.get_lines() if export.series_of(line)], [ax.get_ylabel() for ax in figure.axes[:2]]

        drawn, labels = choose("market")
        check("the debt at market value: written, the four nations, South Korea's one line among them", "--compare:market" in w.command_tokens()
              and [name.split(":")[0] for name in drawn] == ["Canada", "United States", "United Kingdom", "South Korea"] and all("market value" in name for name in drawn), (drawn, labels))
        check("the comparison's measure of amounts live, and the shares of the total", all(enabled(app.flag_boxes[name]) for name in (*options.COMPARE_UNITS, "base-total")))
        drawn, labels = choose("gap")
        check("market over face value: written, three nations, South Korea left off, in % on both axes", "--compare:gap" in w.command_tokens()
              and drawn == [f"{name}: Public Debt, Market over Face Value" for name in ("Canada", "United States", "United Kingdom")]
              and labels == ["Market value of the debt above or below its face value (%)"] * 2, (drawn, labels))
        check("the measure of amounts greyed, and the shares of the total", not any(enabled(app.flag_boxes[name]) for name in (*options.COMPARE_UNITS, "base-total")))
        check("the comparison the written line's", w.written_draws_the_same(("compare",)), w.command_tokens())


def check_china(check: Check) -> None:
    """Batch 14.3, decisions 271 and 272: China's panel: the official debt ticked and the IMF's estimate a box beside it, both drawn, the written line's; greyed by a level; the lending rate drawn by its own box."""
    with window(f"--na:cn --debt --policy --yield -s:2015 {END}") as w:
        app = w.app

        def names() -> list[str]:
            return [export.series_of(line)[0] for ax in app.figures["cn"][0].axes for line in ax.get_lines() if export.series_of(line)]

        editor = app.choice_editors["cn:aggregate"]
        captions = [str(widget.cget("text")) for widget in editor.widgets if widget.winfo_class() == "TCheckbutton"]
        check("two boxes, Official ticked, IMF estimate not", captions == ["Official", "IMF estimate"]
              and [editor.boxes[item].get() for item in ("gross", "imf")] == [True, False], captions)
        official, estimate = (f"Chinese General Government Debt ({which})" for which in ("official", "IMF estimate"))
        check("the official debt drawn, not the estimate, and the lending rate", official in names() and estimate not in names()
              and any("Loan Prime Rate" in name for name in names()), names())
        editor.boxes["imf"].set(True)
        editor.box_changed("imf")
        w.settle()
        check("the estimate ticked: both drawn, and written", {official, estimate} <= set(names()) and any("aggregate:gross,imf" in token for token in w.command_tokens()),
              (names(), w.command_tokens()))
        check("its chart the written line's", w.written_draws_the_same(("cn",)), w.command_tokens())
        levels = app.level_editors["cn:debt-parts"]
        levels.boxes["m"].set(True)
        levels.box_changed()
        w.settle()
        check("a level ticked: both greyed, the list left out of the line", not any(enabled(widget) for widget in editor.widgets)
              and not any("aggregate" in token for token in w.command_tokens()), w.command_tokens())


def check_mexico(check: Check) -> None:
    """Batch 14.3, decision 274: Mexico's panel: general government's debt ticked and the public sector's a box beside it, both drawn, the written line's; its yields, real ones among them, its own spread first; no list of one mortgage rate; its levels."""
    with window(f"--na:mx --debt --policy --yield --mortgages -s:2015 {END}") as w:
        app = w.app

        def names() -> list[str]:
            return [export.series_of(line)[0] for ax in app.figures["mx"][0].axes for line in ax.get_lines() if export.series_of(line)]

        def captions(key: str) -> list[str]:
            return [str(widget.cget("text")) for widget in app.choice_editors[key].widgets if widget.winfo_class() == "TCheckbutton"]

        editor = app.choice_editors["mx:aggregate"]
        check("two boxes, General government ticked, Public sector not", captions("mx:aggregate") == ["General government", "Public sector"]
              and [editor.boxes[item].get() for item in ("gross", "public")] == [True, False], captions("mx:aggregate"))
        general, public = "Mexican General Government Debt", "Mexican Public Sector Debt (incl. Pemex, state banks)"
        check("general government's drawn, not the public sector's, with the target rate and the mortgage rate offered", general in names() and public not in names()
              and {"Banco de M\u00e9xico Target Rate", "15-Year Mortgage (rates offered, avg.)"} <= set(names()), names())
        editor.boxes["public"].set(True)
        editor.box_changed("public")
        w.settle()
        check("the public sector's ticked: both drawn, and written", {general, public} <= set(names()) and any("aggregate:gross,public" in token for token in w.command_tokens()),
              (names(), w.command_tokens()))
        check("its chart the written line's", w.written_draws_the_same(("mx",)), w.command_tokens())
        check("its yields: ten nominal, three real, one less the target, four less later inflation", set(app.choice_editors["mx:yields"].boxes) == {"1m", "3m", "6m", "1y", "2y", "3y", "5y", "10y", "20y", "30y", "r10", "r20", "r30", "t5", "i5", "i10", "i20", "i30"},
              list(app.choice_editors["mx:yields"].boxes))
        check("its own spread, 10y\u20131y, the first box", captions("mx:spread-pairs")[:1] == ["10y\u20131y"], captions("mx:spread-pairs"))
        check("one mortgage rate, so no list of them", "mx:mortgage-terms" not in app.choice_editors, sorted(key for key in app.choice_editors if key.startswith("mx:")))
        levels = app.level_editors["mx:debt-parts"]
        levels.boxes["p"].set(True)
        levels.box_changed()
        w.settle()
        check("a level ticked: both debts greyed, the list left out of the line, the states' and municipalities' drawn", not any(enabled(widget) for widget in editor.widgets)
              and not any("aggregate" in token for token in w.command_tokens()) and "State & Municipal Mexican Public Debt" in names(), (w.command_tokens(), names()))


def check_south_africa(check: Check) -> None:
    """Batch 14.3: South Africa's panel: the national government's debt ticked and general government's a box beside it, both drawn, the written line's; no list of levels; its one mortgage term, prime, a list for the margin beside it, kept as given; every chart's levels leaving it as it is."""
    with window(f"--na:ca,za --debt --policy --yield --za:prime:-0.5 -s:2015 {END}") as w:
        app = w.app

        def names() -> list[str]:
            return [export.series_of(line)[0] for ax in app.figures["za"][0].axes for line in ax.get_lines() if export.series_of(line)]

        def captions(key: str) -> list[str]:
            return [str(widget.cget("text")) for widget in app.choice_editors[key].widgets if widget.winfo_class() == "TCheckbutton"]

        editor = app.choice_editors["za:aggregate"]
        check("two boxes, National government ticked, General government not", captions("za:aggregate") == ["National government", "General government"]
              and [editor.boxes[item].get() for item in ("gross", "general")] == [True, False], captions("za:aggregate"))
        national, general = "South African National Government Debt", "South African General Government Debt (every liability)"
        check("the national government's drawn, not general government's, with the repo rate and the prime rate less its margin", national in names() and general not in names()
              and {"Repo Rate", "Prime Lending Rate \u2013 0.50"} <= set(names()), names())
        margin = app.payload_vars["za:prime-margin"].get() if "za:prime-margin" in app.payload_vars else None
        check("the margin in its field beside the one term's box, and written", margin == "-0.5" and captions("za:mortgage-terms") == ["prime"]
              and "--za:prime:-0.5" in w.command_tokens(), (margin, w.command_tokens()))
        editor.boxes["general"].set(True)
        editor.box_changed("general")
        w.settle()
        check("general government's ticked: both drawn, and written", {national, general} <= set(names()) and any("aggregate:gross,general" in token for token in w.command_tokens()),
              (names(), w.command_tokens()))
        check("its chart the written line's", w.written_draws_the_same(("za",)), w.command_tokens())
        check("its yields: 3m and 10y, one less the target, one less later inflation", set(app.choice_editors["za:yields"].boxes) == {"3m", "10y", "t10", "i10"},
              list(app.choice_editors["za:yields"].boxes))
        check("its own lists: yields, policy rates, the prime rate and debts alone", {key.split(":")[1] for key in (*app.choice_editors, *app.level_editors) if key.startswith("za:")}
              == {"yields", "policy-terms", "mortgage-terms", "aggregate"}, sorted(key for key in (*app.choice_editors, *app.level_editors) if key.startswith("za:")))
        levels = app.level_editors["cdn:debt-parts"]
        levels.boxes["f"].set(True)
        levels.box_changed()
        w.settle()
        check("Canada's level ticked: South Africa's debts live and drawn as they were", all(enabled(widget) for widget in editor.widgets)
              and {national, general} <= set(names()), (w.command_tokens(), names()))


def check_brazil(check: Check) -> None:
    """Batch 14.3: Brazil's panel: the BIS's measure of its debt ticked and its central bank's a box beside it, both drawn, the written line's; its yields, real ones among them; its home loans, one term, so no list; its Selic; a limit in reais by their sign; its levels."""
    with window(f"--na:br --debt --policy:target,market --yield --mortgages --br:top:R$20t -s:2015 {END}") as w:
        app = w.app

        def names() -> list[str]:
            return [export.series_of(line)[0] for ax in app.figures["br"][0].axes for line in ax.get_lines() if export.series_of(line)]

        def captions(key: str) -> list[str]:
            return [str(widget.cget("text")) for widget in app.choice_editors[key].widgets if widget.winfo_class() == "TCheckbutton"]

        editor = app.choice_editors["br:aggregate"]
        check("two boxes, BIS's measure ticked, Central bank's measure not", captions("br:aggregate") == ["BIS's measure", "Central bank's measure"]
              and [editor.boxes[item].get() for item in ("gross", "bcb")] == [True, False], captions("br:aggregate"))
        main, bank = "Brazilian General Government Debt", "Brazilian General Government Debt (central bank's measure)"
        check("the BIS's drawn, not the central bank's, with the Selic's target, the Selic and the home loans", main in names() and bank not in names()
              and {"Selic Target", "Overnight Rate (Selic)", "Housing Loans (new loans, avg.)"} <= set(names()), names())
        top = app.figures["br"][0].axes[1].get_ylim()[1]
        check("Top, typed in reais by their sign: the axis's", math.isclose(top, 20e12) and any("br:top:" in token for token in w.command_tokens()), (top, w.command_tokens()))
        editor.boxes["bcb"].set(True)
        editor.box_changed("bcb")
        w.settle()
        check("the central bank's ticked: both drawn, and written", {main, bank} <= set(names()) and any("aggregate:gross,bcb" in token for token in w.command_tokens()),
              (names(), w.command_tokens()))
        check("its chart the written line's", w.written_draws_the_same(("br",)), w.command_tokens())
        check("its yields: four nominal, four real, two less later inflation", set(app.choice_editors["br:yields"].boxes) == {"1y", "2y", "5y", "10y", "r5", "r10", "r20", "r30", "i5", "i10"},
              list(app.choice_editors["br:yields"].boxes))
        check("one mortgage rate, so no list of them", "br:mortgage-terms" not in app.choice_editors, sorted(key for key in app.choice_editors if key.startswith("br:")))
        levels = app.level_editors["br:debt-parts"]
        levels.boxes["p"].set(True)
        levels.box_changed()
        w.settle()
        check("a level ticked: both debts greyed, the list left out of the line, the states' and municipalities' drawn", not any(enabled(widget) for widget in editor.widgets)
              and not any("aggregate" in token for token in w.command_tokens()) and "State & Municipal Brazilian Public Debt" in names(), (w.command_tokens(), names()))


def check_switzerland(check: Check) -> None:
    """Batch 14.3: Switzerland's panel: its five mortgage rates, the 10-year ticked; its eight yields and four less later inflation; one debt, so no list; its overnight rate's box, which draws nothing; a limit in francs by their code; its four levels, two drawn together."""
    with window(f"--na:ch --debt --policy --yield --mortgages --ch:top:CHF1t -s:2005 {END}") as w:
        app = w.app

        def names() -> list[str]:
            return [export.series_of(line)[0] for ax in app.figures["ch"][0].axes for line in ax.get_lines() if export.series_of(line)]

        editor = app.choice_editors["ch:mortgage-terms"]
        captions = [str(widget.cget("text")) for widget in editor.widgets if widget.winfo_class() == "TCheckbutton"]
        check("its mortgage rates' boxes: fixed for 2, 3, 5 and 10 years and variable, the 10-year ticked", captions == ["2y", "3y", "5y", "10y", "variable"]
              and [value for value, variable in editor.boxes.items() if variable.get()] == ["10f"], (captions, list(editor.boxes)))
        check("drawn: the debt, the 10-year, the policy rate and the 10-year mortgage rate, said to be a published one", {"Swiss General Government Debt", "10-Year Yield", "10-Year Mortgage (published rates, avg.)"}
              <= set(names()) and "5-Year Mortgage (published rates, avg.)" not in names() and any(name.endswith("SNB Policy Rate from 2019-06") for name in names()), names())
        top = app.figures["ch"][0].axes[1].get_ylim()[1]
        check("Top, typed in francs by their code: the axis's", math.isclose(top, 1e12) and any("ch:top:" in token for token in w.command_tokens()), (top, w.command_tokens()))
        editor.boxes["var"].set(True)
        editor.box_changed("var")
        w.settle()
        check("the variable rate ticked: drawn, and written", "Variable-Rate Mortgage (published rates, avg.)" in names() and any("mortgages:" in token and "var" in token for token in w.command_tokens()),
              (names(), w.command_tokens()))
        check("its chart the written line's", w.written_draws_the_same(("ch",)), w.command_tokens())
        check("its yields: eight nominal, four less later inflation, none less a target", set(app.choice_editors["ch:yields"].boxes) == {"1y", "2y", "3y", "5y", "7y", "10y", "20y", "30y", "i5", "i7", "i10", "i20"},
              list(app.choice_editors["ch:yields"].boxes))
        check("its debt at two values, face value ticked (54.55)", {item: box.get() for item, box in app.choice_editors["ch:aggregate"].boxes.items()} == {"gross": True, "market": False},
              sorted(key for key in app.choice_editors if key.startswith("ch:")))
        levels = app.level_editors["ch:debt-parts"]
        for letter in "fn":
            levels.boxes[letter].set(True)
        levels.box_changed()
        w.settle()
        check("two levels ticked: the Confederation's debt and the cantons' and municipalities' together", {"Federal Swiss Public Debt", "Cantonal & Municipal Swiss Public Debt"} <= set(names())
              and "Swiss General Government Debt" not in names(), names())


def check_sweden(check: Check) -> None:
    """Batch 14.3: Sweden's panel: its three mortgage rates, the variable one ticked; its bills and bonds, less its target and less later inflation; one debt, so no list; SWESTR; a limit in kronor by their mark; its two levels."""
    with window(f"--na:se --debt --policy:target,market --yield --mortgages --swe:top:SKr8t -s:2005 {END}") as w:
        app = w.app

        def names() -> list[str]:
            return [export.series_of(line)[0] for ax in app.figures["se"][0].axes for line in ax.get_lines() if export.series_of(line)]

        editor = app.choice_editors["se:mortgage-terms"]
        check("its mortgage rates' boxes: over 1 to 5 and over 5 to 10 years and variable, the variable ticked", set(editor.boxes) == {"1-5", "5-10", "var"}
              and [value for value, variable in editor.boxes.items() if variable.get()] == ["var"], list(editor.boxes))
        check("drawn: the debt, the 10-year, the policy rate, SWESTR and the variable mortgage rate", {"Swedish General Government Gross Debt", "10-Year Yield", "Policy Rate", "Overnight Rate (SWESTR)",
              "Variable-Rate Mortgage (new loans, avg.)"} <= set(names()), names())
        top = app.figures["se"][0].axes[1].get_ylim()[1]
        check("Top, typed in kronor by their mark: the axis's, written after --swe:", math.isclose(top, 8e12) and any("swe:top:" in token for token in w.command_tokens()), (top, w.command_tokens()))
        editor.boxes["1-5"].set(True)
        editor.box_changed("1-5")
        w.settle()
        check("the rate fixed over 1 to 5 years ticked: drawn, and written", "1\u20135-Year Mortgage (new loans, avg.)" in names() and any("mortgages:" in token and "1-5" in token for token in w.command_tokens()),
              (names(), w.command_tokens()))
        check("its chart the written line's", w.written_draws_the_same(("se",)), w.command_tokens())
        check("its yields: three bills, four bonds, three less the target, three less later inflation", set(app.choice_editors["se:yields"].boxes) == {"1m", "3m", "6m", "2y", "5y", "7y", "10y", "t5", "t7", "t10", "i5", "i7", "i10"},
              list(app.choice_editors["se:yields"].boxes))
        check("its debt at two values, face value ticked (54.55)", {item: box.get() for item, box in app.choice_editors["se:aggregate"].boxes.items()} == {"gross": True, "market": False},
              sorted(key for key in app.choice_editors if key.startswith("se:")))
        levels = app.level_editors["se:debt-parts"]
        for letter in "fm":
            levels.boxes[letter].set(True)
        levels.box_changed()
        w.settle()
        check("two levels ticked: the central government's debt and the local governments'", {"Central Swedish Public Debt", "Local Swedish Public Debt"} <= set(names())
              and "Swedish General Government Gross Debt" not in names(), names())


def _private_made_up(series_id: str, _since=None) -> pd.DataFrame:
    """A private index's made-up answer (batch 57.1), a figure a business day; no real one is asked for by a check."""
    days = pd.date_range("2014-01-01", END.split(":", 1)[1], freq="B")
    return pd.DataFrame({"DATE": days, series_id: [1000.0 + number for number in range(len(days))]})


def check_private(check: Check) -> None:
    """Batch 57.1 (12.0): Private data in Settings: its password, the block of boxes it opens, their charts on made-up figures, and that nothing written or remembered names one."""
    from unittest import mock

    from ratesplot import private_data, saved_files
    from ratesplot import settings as settings_table

    names = re.compile(r"S&P|sp500|\bdow\b|DJIA|nasdaq|private|never on disk", re.IGNORECASE)
    private_data.shut()
    private_data.password_path().unlink(missing_ok=True)  # the scratch settings folder's
    # The other series come from the harness's cache as always; the API's answer alone, which nothing else asks for here, is made up.
    made_up = mock.patch.object(http, "fetch_fred_unkept", _private_made_up), mock.patch.object(http, "fred_api_key", lambda key=http.fred_api_key(): key or "0" * 32)
    with made_up[0], made_up[1], window(f"--na:ca,us --eq:us --debt -s:2015 {END}") as w:
        app = w.app

        def curves(key: str) -> list[str]:
            return [export.series_of(line)[0] for ax in app.figures[key][0].axes for line in ax.get_lines() if export.series_of(line)]

        def shown() -> list[str]:
            return [key for key in app.tabs if str(app.notebook.tab(app.tabs[key], "state")) == "normal"]

        def tick(key: str, on: bool) -> None:
            app.private_vars[key].set(on)
            app._private_ticked(key)
            w.settle()

        first_line, first_address = app.command.get(), app.web_address.get()
        check("as the window opens: no block of it, no tab, Private data shut", "private" not in app.block_frames and not app.private_vars and not private_data.is_open() and shown() == ["cdn", "us", "equs"], shown())
        app._open_settings()
        w.pump()
        settings = app.settings_window
        group = settings.groups[gui.PRIVATE_LABEL]
        check("in Settings a group of its own, folded, after the settings and before the fixed ones", not group.unfolded and settings.private is None
              and list(settings.groups).index(gui.PRIVATE_LABEL) == len(settings.groups) - len(settings_table.FIXED) - 1, list(settings.groups))
        group.fold(False)
        w.pump()
        panel = settings.private
        texts = lambda: " ".join(str(widget.cget("text")) for widget in all_widgets(panel.frame) if "text" in widget.keys())  # noqa: E731
        check("no password set yet: the first is asked for, masked", "No password is set yet" in texts() and "New password:" in texts() and str(panel.entry.cget("show")) == "•" and str(panel.button.cget("text")) == "Set and open")
        panel.shown.set(True)
        panel._mask()
        check("shown on asking", str(panel.entry.cget("show")) == "")
        log_before = app.log.get("1.0", "end")
        panel.typed.set("made up here")
        panel.submit()
        w.pump()
        check("set: open, the box wiped and masked again, and it asks for a new one in Terry's words", private_data.is_open() and panel.typed.get() == "" and str(panel.entry.cget("show")) == "•"
              and "Change password to new value (optional):" in texts(), texts())
        check("the password in no log", "made up here" not in app.log.get("1.0", "end") and len(app.log.get("1.0", "end")) > len(log_before))
        panel.submit()
        check("left blank, it stays", "stays as it was" in panel.said.get(), panel.said.get())
        panel.typed.set("another made up")
        panel.submit()
        check("filled in, it is changed", panel.said.get() == "The password is changed.", panel.said.get())
        settings.close()
        w.pump()
        order = list(app.block_frames)
        boxes = [widget for widget in all_widgets(app.block_frames["private"]) if widget.winfo_class() == "TCheckbutton"]
        check("its block under the share indexes', four boxes, none ticked, each with its ⓘ", order.index("private") == order.index("equities") + 1 and app.block_frames["private"].winfo_y() > app.block_frames["equities"].winfo_y()
              and [str(box.cget("text")) for box in boxes] == ["S&P 500", "Dow Jones Industrial Average", "Nasdaq Composite", "Nasdaq-100"] and all(f"private-{key}" in app.info_marks for key in app.private_vars), order)
        tick("sp500", True)
        check("ticked: a tab of its own once drawn, in front, in each currency ticked", shown() == ["cdn", "us", "equs", "sp500"] and app._current_tab_key() == "sp500" and curves("sp500") == ["S&P 500 in USD", "S&P 500 in CAD"],
              (shown(), app._current_tab_key(), curves("sp500")))
        check("the owner's notice on it", any("Private data, for personal use only" in text.get_text() for text in app.figures["sp500"][0].texts))
        check("the command line, the web address: as before, naming none", (app.command.get(), app.web_address.get()) == (first_line, first_address) and not names.search(app.command.get() + app.web_address.get()))
        others = {key: app.pngs[key] for key in ("cdn", "us", "equs")}
        tick("nasdaq", True)
        check("another ticked: the others' charts kept", all(app.pngs[key] is png for key, png in others.items()) and shown()[-2:] == ["sp500", "nasdaq"], shown())
        app._remember()
        kept = "".join(path.read_text(encoding="utf-8") for path in frontend._state_dir().glob("*.json") if path.name != private_data.PASSWORD_FILE)
        check("nothing remembered names one", '"shares-us": true' in kept and not names.search(kept), names.findall(kept)[:3])
        geometry = app.geometry["sp500"]
        left, top, right, bottom = geometry.box
        app._zoom_to_box("sp500", left + (right - left) * 0.25, top + 20, left + (right - left) * 0.75, bottom - 20)
        w.settle()
        check("a box dragged on it zooms the dates alone, for every chart", app.payload_vars["start"].get() not in ("", "2015") and not any(app.payload_vars[key].get() for key in app.payload_vars if key.endswith((":top", ":bottom"))), app.payload_vars["start"].get())
        check("the zoomed line names none either", not names.search(app.command.get()), app.command.get())
        app._back()
        w.settle()
        check("Back: the dates as before, the private boxes as they stand", app.command.get() == first_line and shown()[-2:] == ["sp500", "nasdaq"], app.command.get())
        w.tick("compare", True)
        app.payload_vars["compare-measure"].set("shares")
        app.request_redraw()
        w.settle()
        check("share prices compared: the two after the U.S. index", curves("compare") == ["Canadian shares in CAD", "U.S. shares in USD", "S&P 500 in USD", "Nasdaq Composite in USD"], curves("compare"))
        tick("sp500", False)
        check("unticked: its tab gone, its curve too", shown() == ["cdn", "us", "equs", "nasdaq", "compare"] and "S&P 500 in USD" not in curves("compare"), shown())
        app._reset()
        w.settle()
        check("Reset leaves its boxes alone, as the nations'", app.private_vars["nasdaq"].get() and "nasdaq" in shown(), shown())
        saved = saved_files.file_bytes(".csv", [saved_files.SavedChart(app.figures["nasdaq"][0], app.pngs["nasdaq"], app.figures["nasdaq"][1], "nasdaq", "Nasdaq Composite")]).decode("utf-8-sig")
        check("its figures saved say whose they are", "NASDAQ OMX Group" in saved and "Private data" in saved, saved[:300])
    private_data.shut()
    with window(f"--na:us --debt -s:2015 {END}") as w:
        check("the next window: shut again, no block and no tab of them", "private" not in w.app.block_frames and not private_data.is_open() and not w.app.private_vars)
        w.app._open_settings()
        group = w.app.settings_window.groups[gui.PRIVATE_LABEL]
        group.fold(False)
        w.pump()
        panel = w.app.settings_window.private
        panel.typed.set("made up here")
        panel.submit()
        refused = panel.said.get()
        panel.typed.set("another made up")
        panel.submit()
        w.pump()
        check("the old password refused, the new one opens it", refused == "That is not the password." and private_data.is_open() and "private" in w.app.block_frames, refused)
    private_data.shut()


def check_select_blocks(check: Check) -> None:
    """13.2 (Terry, 2026-12-29): the boxes of Country selection, Commodities, Equities and, since 14.0, Companies behind a button on the title's line, "Select" and then "Close"; how many are ticked beside it; no choice changed, nothing drawn, the column no other width."""
    with window(f"--na:ca,us --comm:gold --treat --yield -s:2015 {END}", blocks_open=False) as w:
        app = w.app
        w.pump(20)

        def read(key: str) -> tuple[str, str, int, int]:
            """The button's word, the count, how many boxes are laid out, and the block's height."""
            flow, button, ticked, *_rest = app.select_heads[key]
            return str(button.cget("text")), str(ticked.cget("text")), sum(bool(cell.winfo_manager()) for cell, _wide in flow.cells), app.block_frames[key].winfo_height()

        def press(key: str) -> None:
            app.select_heads[key][1].invoke()
            w.pump(20)

        shown = ("country", "commodities", "equities", "companies")
        first = {key: read(key) for key in shown}
        check("as the window opens: “Select” on each, no box, each a line high", list(app.select_heads) == list(frontend.SELECT_BLOCKS)
              and all(word == "Select" and boxes == 0 and 0 < height < 60 for word, _count, boxes, height in first.values()), first)
        check("how many are ticked: Canada and the U.S., gold and Also treat as currency, none", [count for _word, count, _boxes, _height in first.values()] == ["2 ticked", "2 ticked", "none ticked", "none ticked"], first)
        head = app.block_frames["country"].nametowidget(app.block_frames["country"].cget("labelwidget"))
        title, button = head.winfo_children()[:2]
        check("the button on the title's line, to its right, with a tip", str(title.cget("text")) == "Country selection" and abs((title.winfo_rooty() + title.winfo_height() / 2) - (button.winfo_rooty() + button.winfo_height() / 2)) <= 2
              and button.winfo_rootx() > title.winfo_rootx() + title.winfo_width() and gui._Tooltip.tips.get(button) == frontend.SELECT_TIP)
        width, before, drawn = app.column.winfo_width(), app._snapshot(), {key: id(figure) for key, (figure, *_rest) in app.figures.items()}
        needs = {key: [app.select_heads[key][0].width_for(columns) for columns in (1, 2)] for key in shown}
        button.event_generate("<Enter>")
        w.pump()
        tip = gui._Tooltip.shown
        button.event_generate("<ButtonPress-1>", x=4, y=4)
        button.event_generate("<ButtonRelease-1>", x=4, y=4)
        w.pump(20)
        check("a click takes its tip away, which would lie over the boxes", tip is not None and tip.text == frontend.SELECT_TIP and tip.window is None and gui._Tooltip.shown is None)
        opened = {key: read(key) for key in shown}
        check("a press: that block's boxes, and “Close”; the others as they were", opened["country"][0] == "Close" and opened["country"][2] == len(app.select_heads["country"][0].cells) == len(TRUE_NATIONS) + 1
              and opened["country"][3] > 150 and all(box.winfo_ismapped() for box in (app.flag_boxes["cdn"], app.flag_boxes["compare"])) and all(opened[key] == first[key] for key in shown[1:]), opened)
        check("the column as wide as it was, no choice changed, nothing drawn or asked for", app.column.winfo_width() == width and app._snapshot() == before
              and {key: id(figure) for key, (figure, *_rest) in app.figures.items()} == drawn and not app.rendering and app.pending is None)
        app.flag_boxes["cdn"].focus_force()
        w.pump(5)
        press("country")
        check("“Close”: hidden again, as high as before; the keyboard not left on a hidden box", read("country") == first["country"] and str(app.root.focus_get()) == str(button), (read("country"), app.root.focus_get()))
        for key in shown:
            app.show_boxes(key, True)
        w.pump(20)
        check("a hidden block needs the width it needs shown, so the column's default is the same", {key: [app.select_heads[key][0].width_for(columns) for columns in (1, 2)] for key in shown} == needs
              and all(two > one > 50 for one, two in needs.values()), needs)
        for key in shown:
            app.show_boxes(key, False)
        w.tick("uk", True)
        check("a nation ticked: counted while its box is hidden", read("country")[1] == "3 ticked", read("country"))
        w.settle()
        app._reset()
        w.settle()
        check("... after Reset, which leaves the charts ticked and takes off Also treat as currency", [read(key)[1] for key in shown] == ["3 ticked", "1 ticked", "none ticked", "none ticked"], [read(key)[1] for key in shown])
        app._load_choices(before)
        app.request_redraw()
        w.settle()
        check("... and with earlier choices put back, as Back does", [read(key)[1] for key in shown] == ["2 ticked", "2 ticked", "none ticked", "none ticked"], [read(key)[1] for key in shown])
        w.tick("compare", True)
        w.settle()
        check("on the tab Compare the bases' block has one of its own", app.block_frames["base-commodities"].winfo_ismapped() and read("base-commodities")[:3] == ("Select", "none ticked", 0), read("base-commodities"))
        press("base-commodities")
        check("... and opens", read("base-commodities")[0] == "Close" and read("base-commodities")[2] == len(COMMODITY_KEYS), read("base-commodities"))
        flow, frame = app.select_heads["country"][0], app.block_frames["country"]
        across = []
        for column in (width, width + 200, width + 400):
            w.sash(column)
            press("country")
            boxes = [cell for cell, _wide in flow.cells]
            room = frame.winfo_width() - gui._block_overhead(frame)
            fit = max(columns for columns in range(1, len(boxes) + 1) if flow.width_for(columns) <= room)
            across.append(len({box.winfo_x() for box in boxes}))
            check(f"opened with the column {column} px wide: in as many columns as fit, none past the edge", across[-1] == fit
                  and all(box.winfo_x() + box.winfo_width() <= frame.winfo_width() for box in boxes), (across[-1], fit))
            press("country")
        check("... more of them in a wider one", across[0] < across[-1], across)


def check_clear_all(check: Check) -> None:
    """56.8 (Terry, 2026-12-30): "Clear all" beside "Close"; with nothing left ticked the charts stay as they are until the first new tick, and the ticks come back where the blocks are closed so; the blocks open or closed as they were left."""
    with window(f"--na:ca,us,gb --comm:gold --treat --yield -s:2015 {END}", blocks_open=False) as w:
        app = w.app
        drawings: list[tuple[str, ...]] = []
        start_render = app._start_render

        def counted(config, *args, **kwargs):
            drawings.append(tuple(app._nations_of(config)))
            return start_render(config, *args, **kwargs)

        app._start_render = counted

        def press(key: str, clear: bool = False) -> None:
            head = app.select_heads[key]
            (head.clear if clear else head.button).invoke()
            w.pump(20)
            w.settle()

        def ticked(*names: str) -> list[bool]:
            return [app.flag_vars[name].get() for name in names]

        def shown() -> list[str]:
            return [key for row in app.tab_rows.rows for key in row]

        def pictures() -> dict[str, int]:
            return {key: id(figure) for key, (figure, *_rest) in app.figures.items() if key in shown()}

        heads = app.select_heads
        check("closed: no Clear all on any", not any(head.clear.winfo_manager() for head in heads.values()))
        press("country")
        press("equities")
        places = [each.winfo_rootx() for each in (heads["country"].button, heads["country"].clear, heads["country"].ticked)]
        check("open: Clear all right of Close, before the count, with a tip; active where a box is ticked, greyed where none is", heads["country"].clear.winfo_ismapped() and places == sorted(places)
              and str(heads["country"].clear.cget("text")) == "Clear all" and gui._Tooltip.tips.get(heads["country"].clear) == frontend.clear_tip("country")
              and enabled(heads["country"].clear) and not enabled(heads["equities"].clear) and not heads["commodities"].clear.winfo_manager(), places)

        press("commodities")
        button = heads["commodities"].clear
        button.event_generate("<Enter>")
        w.pump()
        tip = gui._Tooltip.shown
        button.event_generate("<ButtonPress-1>", x=4, y=4)
        button.event_generate("<ButtonRelease-1>", x=4, y=4)
        w.pump(20)
        w.settle()
        check("a click takes its tip away, which would lie over the boxes", tip is not None and tip.text == frontend.clear_tip("commodities") and tip.window is None and gui._Tooltip.shown is None)
        check("Commodities cleared: gold and Also treat as currency unticked, one drawing, gold's tab gone, nothing held back", ticked("gold", "treat-as-currency", "cdn", "us", "uk") == [False, False, True, True, True]
              and drawings == [("cdn", "us", "uk")] and shown() == ["cdn", "us", "uk"] and app._snapshot() == app._as_ticked() and not enabled(heads["commodities"].clear)
              and str(heads["commodities"].ticked.cget("text")) == "none ticked", (drawings, shown()))
        press("commodities")

        line, before, kept = app.command.get(), pictures(), app._snapshot()
        press("country", clear=True)
        check("Country selection cleared, nothing else ticked: every box unticked, the charts as they were, nothing drawn, and why is said", not any(app._as_ticked()[1][name] for name in frontend.nation_boxes())
              and len(drawings) == 1 and pictures() == before and shown() == ["cdn", "us", "uk"] and app.status.get() == frontend.NOTHING_TICKED
              and str(heads["country"].ticked.cget("text")) == "none ticked" and not enabled(heads["country"].clear), (drawings, app.status.get()))
        check("... the command line and what is remembered still those of the charts shown", app.command.get() == line and app._snapshot() == kept and app._no_version is False)
        app._apply_view({"start": "2016-01-01"}, "Zoom")
        w.settle()
        check("... a zoom of them works, the boxes left unticked, and it is said again", drawings[1:] == [("cdn", "us", "uk")] and "--start:2016-01-01" in app.command.get() and not any(ticked("cdn", "us", "uk"))
              and frontend.NOTHING_TICKED in app.status.get(), (drawings, app.status.get()))
        w.tick("compare", True)
        w.settle()
        check("... Compare the nations ticked meanwhile waits for the first nation", len(drawings) == 2 and "compare" not in shown() and ticked("compare") == [True], (drawings, shown()))
        w.tick("compare", False)
        w.tick("germany", True)
        w.settle()
        check("the first new tick: its chart alone, in one drawing", drawings[2:] == [("de",)] and shown() == ["de"] and app._current_tab_key() == "de" and app._snapshot() == app._as_ticked(), (drawings, shown()))
        w.tick("germany", False)
        check("... and the last box can't be unticked by hand, as before", ticked("germany") == [True] and app.status.get() == frontend.NONE_LEFT, app.status.get())

        press("country", clear=True)
        press("country")
        check("Country selection closed with nothing ticked, Equities open: still nothing ticked", ticked("germany") == [False] and not heads["country"].flow.shown and app._nothing_ticked())
        before = pictures()
        press("equities")
        check("the last of them closed: the ticks come back, nothing drawn, and why is said", ticked("germany", "cdn") == [True, False] and pictures() == before and len(drawings) == 3
              and app.status.get() == frontend.TICKS_BACK and str(heads["country"].ticked.cget("text")) == "1 ticked", (drawings, app.status.get()))
        press("country")
        press("country", clear=True)
        app._reset()
        w.settle()
        check("Reset meanwhile brings them back too, with the charts at its values", ticked("germany", "cdn") == [True, False] and shown() == ["de"] and app._snapshot() == app._as_ticked(), shown())
        w.tick("france", True)
        noted = app._ticked_nation
        heads["country"].clear.invoke()
        left = app._ticked_nation
        w.settle()
        check("a nation ticked, and cleared before its chart is drawn: the charts in sight stay, its own doesn't come", (noted, left) == ("fr", None) and shown() == ["de"] and app._current_tab_key() == "de"
              and not any(ticked("france", "germany")) and app._snapshot()[1]["germany"] and not app._snapshot()[1]["france"], (noted, left, shown()))
        w.tick("compare", True)
        noted = app._ticked_nation
        app._reset()
        left = app._ticked_nation
        w.settle()
        w.tick("france", True)
        w.settle()
        check("Compare the nations ticked meanwhile, then Reset: its tab isn't waited for, and the next nation's comes forward", (noted, left) == ("compare", None) and set(shown()) == {"de", "fr"} and app._current_tab_key() == "fr", (noted, left, shown(), app._current_tab_key()))
        w.tick("france", False)
        press("country", clear=True)
        check("... and one unticked, and the rest cleared before the charts are drawn without it, doesn't come back", shown() == ["de"] and app._snapshot()[1]["germany"] and not app._snapshot()[1]["france"], shown())
        w.tick("us", True)
        w.settle()
        check("... and the next tick draws its own chart alone", shown() == ["us"] and app._current_tab_key() == "us", shown())

    with window(f"--na:ca,us --compare:fx --base:xau -s:2015 {END}", blocks_open=False) as w:
        app = w.app
        head = app.select_heads["base-commodities"]
        app.show_boxes("base-commodities", True)
        w.pump(20)
        was = (str(head.ticked.cget("text")), enabled(head.clear))
        head.clear.invoke()
        w.settle()
        check("a commodity as the base cleared: the default base, the United States, since the comparison has one", was == ("1 ticked", True) and app.payload_vars["base-nation"].get() == "us"
              and str(head.ticked.cget("text")) == "none ticked" and not enabled(head.clear) and app.choice_editors["base-nation"].boxes["us"].get() and not app._nothing_ticked(), (was, app.payload_vars["base-nation"].get()))

    # Open or closed as they were left, from window to window.
    appdata = os.environ["APPDATA"]
    os.environ["APPDATA"] = str(temp_folders.make("verify_gui_b568"))

    def started(line: str) -> "Window":
        """A window started as ``run_gui`` starts one from this command line, from what is in the settings file."""
        payloads, flags, _parser = cli.parse_choices([*line.split(), "--no-gui"])
        flags.pop("gui")
        state, _note, remembered_in = frontend.load_state()
        choices, notes = frontend.starting_choices(cli.parse_args([*line.split(), "--no-gui"]), payloads, flags, state, remembered_in)
        opened = Window.__new__(Window)
        opened.blocks_open = False
        opened.root = new_root(SIZE)
        opened.app = gui.RatesPlotApp(opened.root, choices, notes, state, normal_geometry=SIZE, **gui.line_start(payloads, flags, state))
        opened.settle()
        return opened

    def session(line: str, press: tuple[str, ...] = (), remember: bool | None = None, clear: str | None = None) -> tuple[list[str], list[str]]:
        """One window from its opening to its closing: the blocks open as it opened, and those kept as it closed."""
        w = started(line)
        try:
            found = [key for key, head in w.app.select_heads.items() if head.flow.shown]
            if remember is not None:
                w.app.remember.choices.set(remember)
            for key in press:
                w.app.select_heads[key].button.invoke()
            if clear is not None:
                w.app.select_heads[clear].clear.invoke()
            w.pump(10)
        finally:
            w.close()
        return found, frontend.load_state()[0].get("open_blocks")

    try:
        plain = f"-c -s:2015 {END}"
        check("the first window: all closed; left with two open, both kept", session(plain, ("commodities", "country")) == ([], ["country", "commodities"]))
        found = session(plain, ("commodities",))
        check("the next: those two open; one closed, the other kept", found == (["country", "commodities"], ["country"]), found)
        found = session(plain, ("country", "equities"), remember=False)
        check("“other choices” unticked: open as kept, and what was kept left as it was", found == (["country"], ["country"]), found)
        found = session(plain, remember=True)
        check("ticked again: as it was left before", found == (["country"], ["country"]), found)
        found = session(f"-c --yield -s:2015 {END}", ("equities",))
        check("a command line naming a series: all closed, and what was kept stays", found == ([], ["country"]), found)
        found = session(plain, clear="country")
        state = frontend.load_state()[0]
        check("closed with nothing ticked: the charts' own ticks are remembered", found == (["country"], ["country"]) and state["flags"]["cdn"] is True, (found, state["flags"].get("cdn")))
        frontend.save_state({**state, "open_blocks": ["nonsense", ["country"], 3, "equities"]})
        found = session(plain)
        check("names of no block, and what is no name, are passed over", found == (["equities"], ["equities"]), found)
        frontend.save_state({**state, "open_blocks": "country"})
        found = session(plain)
        check("... and what is no list", found == ([], []), found)
    finally:
        os.environ["APPDATA"] = appdata


def check_companies(check: Check) -> None:
    """14.0: the block Companies: its boxes, a tab each after the share indexes'; its chart in the currencies ticked, dashed before the listing; its own limits; its own "Also treat as currency"; a company as the master; the companies compared, with a base and as shares of their total."""
    with window(f"--na:ca,us --compan:nvda,tsla --debt -s:2005 {END}") as w:
        app = w.app

        def lines(key: str) -> dict[str, object]:
            return {export.series_of(line)[0]: line for ax in app.figures[key][0].axes for line in ax.get_lines() if export.series_of(line)}

        def shown() -> list[str]:
            return [key for key in app.tabs if str(app.notebook.tab(app.tabs[key], "state")) == "normal"]

        def title(key: str) -> str:
            return export.as_plain(app.figures[key][0]._suptitle.get_text())

        boxes = {name: app.flag_boxes[name] for name in ("company-nvda", "company-jpm", "company-ant", "company-skhy")}
        check("a box for each company in the block Companies, live and upright, and one more", [str(box.cget("text")) for box in boxes.values()] == ["Nvidia", "JPMorgan Chase", "Anthropic", "SK hynix"]
              and all(enabled(box) and str(box).startswith(str(app.block_frames["companies"])) and str(box.winfo_class()) == "TCheckbutton" for box in boxes.values())
              and sum(name.startswith("company-") for name in app.flag_boxes) == 22 and str(app.flag_boxes["treat-companies-as-currency"]).startswith(str(app.block_frames["companies"])))
        check("the block next after the share indexes'", app.block_frames["companies"].winfo_y() > app.block_frames["equities"].winfo_y() > app.block_frames["commodities"].winfo_y()
              and list(app.block_frames).index("companies") == list(app.block_frames).index("equities") + 1)
        check("their tabs after the nations'", shown() == ["cdn", "us", "nvda", "tsla"] and [str(app.tab_rows.labels[key].cget("text")) for key in ("nvda", "tsla")] == ["Nvidia", "Tesla"], shown())
        dashed = {name for name, line in lines("tsla").items() if line.get_linestyle() == "--"}
        check("its chart: the market value in each currency ticked, no debt; before the listing dashed", list(lines("nvda")) == ["Nvidia market value in USD", "Nvidia market value in CAD"] and title("nvda") == "Nvidia Market Value in USD & CAD"
              and dashed == {"Tesla market value in USD, before listing, estimated", "Tesla market value in CAD, before listing, estimated"} and len(lines("tsla")) == 4 and list(lines("cdn")) == ["Aggregate CDN Public Debt"],
              (list(lines("nvda")), title("nvda"), list(lines("tsla")), dashed))
        app.notebook.select(app.tabs["nvda"])
        w.pump()
        panel = {name: enabled(app.value_entries[f"nvda:{name}"]) for name in ("max", "min", "top", "bottom")}
        check("under it the axis limits: Top and Bottom live, Max and Min greyed; no list of yields, rates or levels", panel == {"max": False, "min": False, "top": True, "bottom": True}
              and not any(key.startswith("nvda:") for key in (*app.choice_editors, *app.level_editors)), panel)
        app.payload_vars["nvda:top"].set("10t")
        app.payload_vars["nvda:bottom"].set("1b")
        app.request_redraw()
        w.settle()
        limits = [round(value / 1e9) for value in app.figures["nvda"][0].axes[1].get_ylim()]
        check("its limits the axis's own numbers, and written after its symbol", limits == [1, 10000] and {"--companies:nvda,tsla", "--nvda:top:10t", "--nvda:bottom:1b"} <= set(w.command_tokens()), (limits, w.command_tokens()))
        check("the charts the written line's", w.written_draws_the_same(("cdn", "nvda", "tsla")), w.command_tokens())
        app.payload_vars["nvda:top"].set("")
        app.payload_vars["nvda:bottom"].set("")
        # 14.1: what a company's chart draws, in a block its tab alone shows, the same for every company.
        block = app.block_frames["company-curves"]
        own = {name: app.flag_boxes[name] for name in ("market-value", "share-price", "earnings-per-share", "revenue-per-share")}
        check("with a company in front, the block of its curves: four boxes, the market value's ticked, live", block.winfo_ismapped() and [str(box.cget("text")) for box in own.values()] == ["Market value", "Share price", "Earnings per share", "Revenue per share"]
              and all(enabled(box) and str(box).startswith(str(block)) for box in own.values()) and [app.flag_vars[name].get() for name in own] == [True, False, False, False])
        for name in ("share-price", "earnings-per-share", "revenue-per-share"):
            w.tick(name, True)
        w.settle()
        check("ticked: a share's three curves in U.S. dollars beside the market value in each currency, on every company's chart", set(lines("nvda")) == {
            "Nvidia market value in USD", "Nvidia market value in CAD", "Nvidia share price in USD", "Nvidia TTM earnings per share in USD", "Nvidia TTM revenue per share in USD"} and "Tesla share price in USD" in lines("tsla")
              and title("nvda") == "Nvidia Market Value in USD & CAD, Share Price, Revenue & Earnings per Share in USD", (list(lines("nvda")), title("nvda")))
        check("... written, and the written line's charts the same", {"--share-price", "--earnings-per-share", "--revenue-per-share"} <= set(w.command_tokens()) and w.written_draws_the_same(("cdn", "nvda", "tsla")), w.command_tokens())
        w.tick("market-value", False)
        w.settle()
        check("the market value unticked: a share's alone", set(lines("nvda")) == {"Nvidia share price in USD", "Nvidia TTM earnings per share in USD", "Nvidia TTM revenue per share in USD"} and "--no-market-value" in w.command_tokens(), (list(lines("nvda")), w.command_tokens()))
        w.tick("market-value", True)
        for name in ("share-price", "earnings-per-share", "revenue-per-share"):
            w.tick(name, False)
        app.notebook.select(app.tabs["cdn"])
        w.settle()
        check("a nation's tab in front: no such block", not block.winfo_ismapped())
        app.notebook.select(app.tabs["nvda"])
        w.settle()
        treat = app.flag_boxes["treat-companies-as-currency"]
        before = enabled(treat), enabled(app.flag_boxes["treat-as-currency"])
        w.tick("treat-companies-as-currency", True)
        w.settle()
        check("“Also treat as currency” of its own, live with two companies ticked, the commodities' not; ticked, each on the other's chart", before == (True, False) and "Tesla market value in Nvidia" in lines("tsla") and "Nvidia market value in Tesla" in lines("nvda"),
              (before, list(lines("tsla"))))
        w.tick("treat-companies-as-currency", False)
        w.settle()
        app.payload_vars["master"].set("NVDA")
        app._update_dependent_controls()
        app.request_redraw()
        w.settle()
        axis = " ".join(ax.get_ylabel() for ax in app.figures["us"][0].axes)
        check("a company the master: the nations' debt in it, the other company too", "Nvidia Market Values" in axis and "Tesla market value in Nvidia" in lines("tsla") and "Tesla market value in USD" not in lines("tsla"), (axis, list(lines("tsla"))))
        app.payload_vars["master"].set("")
        app._update_dependent_controls()
        app.request_redraw()
        w.settle()
        for name in ("cdn", "us", "company-tsla", "company-nvda"):
            w.tick(name, False)
        check("the last company not to be unticked", app.flag_vars["company-nvda"].get() and app.status.get() == frontend.NONE_LEFT, app.status.get())
        w.settle()
        check("alone: its own chart, in U.S. dollars", shown() == ["nvda"] and list(lines("nvda")) == ["Nvidia market value in USD"], (shown(), list(lines("nvda"))))
    with window(f"--na:ca,us --compan:aapl,msft --compare:companies -s:2015 {END}") as w:
        app = w.app

        def compared() -> tuple[str, list[str]]:
            figure = app.figures["compare"][0]
            return export.as_plain(figure._suptitle.get_text()), [export.series_of(line)[0] for ax in figure.axes for line in ax.get_lines() if export.series_of(line)]

        check("the companies compared, in U.S. dollars, the nations ticked having no line", compared() == ("Apple & Microsoft Market Values in USD", ["Apple market value in USD", "Microsoft market value in USD"]), compared())
        w.tick("base", True)
        app.payload_vars["base-nation"].set("ca")
        app.request_redraw()
        w.settle()
        check("a base nation: all in its currency", compared() == ("Apple & Microsoft Market Values in CAD", ["Apple market value in CAD", "Microsoft market value in CAD"]), compared())
        w.tick("base", False)
        w.tick("base-total", True)
        w.settle()
        shares = [line.get_ydata()[-1] for ax in app.figures["compare"][0].axes for line in ax.get_lines() if export.series_of(line)]
        check("as shares of the companies' total, which add up to 100", len(shares) == 2 and abs(sum(shares) - 100) < 1e-6 and "companies' total" in " ".join(ax.get_ylabel() for ax in app.figures["compare"][0].axes), (compared(), shares))
        check("the comparison the written line's", w.written_draws_the_same(("compare",)), w.command_tokens())


def check_equities(check: Check) -> None:
    """Batch 57 (12.0): the block Equities: its boxes, a tab each after the commodities', upright; its chart in the currencies ticked, its own limits, a master; "Also treat as currency" acting on it; the share prices compared, with and without a base."""
    with window(f"--na:ca,us --eq:ca --debt -s:2015 {END}") as w:
        app = w.app

        def curves(key: str) -> list[str]:
            return [export.series_of(line)[0] for ax in app.figures[key][0].axes for line in ax.get_lines() if export.series_of(line)]

        def shown() -> list[str]:
            return [key for key in app.tabs if str(app.notebook.tab(app.tabs[key], "state")) == "normal"]

        def title(key: str) -> str:
            return export.as_plain(app.figures[key][0]._suptitle.get_text())

        boxes = {name: app.flag_boxes[name] for name in ("shares-ca", "shares-us", "shares-ea")}
        check("thirty boxes in the block Equities, named for their nations, live and upright", [str(box.cget("text")) for box in boxes.values()] == ["Canadian shares", "U.S. shares", "Euro area shares"]
              and all(enabled(box) and str(box).startswith(str(app.block_frames["equities"])) and str(box.winfo_class()) == "TCheckbutton" for box in boxes.values())
              and sum(name.startswith("shares-") for name in app.flag_boxes) == 30)
        check("the block next after the commodities'", app.block_frames["equities"].winfo_y() > app.block_frames["commodities"].winfo_y() > app.block_frames["country"].winfo_y())
        check("its tab after the nations'", shown() == ["cdn", "us", "eqca"] and str(app.tab_rows.labels["eqca"].cget("text")) == "Canadian shares"
              and tkfont.Font(font=app.tab_rows.labels["eqca"].cget("font") or "TkDefaultFont").actual("slant") == "roman", shown())
        check("its chart: the index in each currency ticked, no debt; the nations' as they were", curves("eqca") == ["Canadian shares in CAD", "Canadian shares in USD"] and title("eqca") == "Canadian Share Price Index in CAD & USD"
              and curves("cdn") == ["Aggregate CDN Public Debt"], (curves("eqca"), title("eqca"), curves("cdn")))
        app.notebook.select(app.tabs["eqca"])
        w.pump()
        panel = {name: enabled(app.value_entries[f"eqca:{name}"]) for name in ("max", "min", "top", "bottom")}
        check("under it the axis limits: Top and Bottom live, Max and Min greyed; no list of yields, rates or levels", panel == {"max": False, "min": False, "top": True, "bottom": True}
              and not any(key.startswith("eqca:") for key in (*app.choice_editors, *app.level_editors)), panel)
        app.payload_vars["eqca:top"].set("400")
        app.payload_vars["eqca:bottom"].set("50")
        app.request_redraw()
        w.settle()
        limits = [round(value) for value in app.figures["eqca"][0].axes[1].get_ylim()]
        check("its limits the axis's own numbers, and written after its code", limits == [50, 400] and {"--equities:ca", "--eqca:top:400", "--eqca:bottom:50"} <= set(w.command_tokens()), (limits, w.command_tokens()))
        check("the charts the written line's", w.written_draws_the_same(("cdn", "eqca")), w.command_tokens())
        w.tick("shares-us", True)
        w.settle()
        check("the U.S. index ticked: its tab in front once drawn, U.S. dollars first", app._current_tab_key() == "equs" and curves("equs") == ["U.S. shares in USD", "U.S. shares in CAD"], (app._current_tab_key(), curves("equs")))
        treat = app.flag_boxes["treat-as-currency"]
        before = enabled(treat)
        w.tick("gold", True)
        w.settle()
        after = enabled(treat)
        w.tick("treat-as-currency", True)
        w.settle()
        check("“Also treat as currency” live with one commodity ticked, for the indexes' charts; ticked, a line in gold", (before, after) == (False, True) and curves("equs")[-1] == "U.S. shares in oz Gold"
              and curves("xau") == ["CAD per oz Gold", "USD per oz Gold"], (before, after, curves("equs"), curves("xau")))
        w.tick("gold", False)
        w.settle()
        app.payload_vars["master"].set("USD")
        app._update_dependent_controls()
        app.request_redraw()
        w.settle()
        check("under a master, in it alone, in the nation's colour", curves("eqca") == ["Canadian shares in USD"] and curves("equs") == ["U.S. shares in USD"], (curves("eqca"), curves("equs")))
        for name in ("cdn", "us", "shares-us", "shares-ca"):
            w.tick(name, False)
        check("the last index not to be unticked", app.flag_vars["shares-ca"].get() and app.status.get() == frontend.NONE_LEFT, app.status.get())
        w.settle()
        check("alone: its own chart, in its own currency", shown() == ["eqca"] and curves("eqca") == ["Canadian shares in CAD"], (shown(), curves("eqca")))
    with window(f"--na:ca,us --eq:jp --compare:shares -s:2015 {END}") as w:
        app = w.app

        def compared() -> tuple[str, list[str]]:
            figure = app.figures["compare"][0]
            return export.as_plain(figure._suptitle.get_text()), [export.series_of(line)[0] for ax in figure.axes for line in ax.get_lines() if export.series_of(line)]

        check("the share prices compared: the nations' and the index's ticked, each in its own currency", compared() == ("Canadian, US & Japanese Share Prices", ["Canadian shares in CAD", "U.S. shares in USD", "Japanese shares in JPY"]), compared())
        w.tick("base", True)
        w.settle()
        check("a base nation: all in its currency, none flat at 0", compared() == ("Canadian, US & Japanese Share Prices in USD", ["Canadian shares in USD", "U.S. shares in USD", "Japanese shares in USD"]), compared())
        check("the comparison the written line's", w.written_draws_the_same(("compare",)), w.command_tokens())


def check_metals(check: Check) -> None:
    """54.13 and 54.14 (10.0): gold and silver as the nations' boxes, greyed with their ticks kept while the exchange rates are off; a tab each, greyed then too, the tab in front going back to the last nation's; their price's own limits; the master kept while they are greyed; the bases of the exchange rates compared alone; their names in italics."""
    with window(f"--na:ca,us,xau --treat --fx --debt -s:2015 {END}") as w:
        app = w.app

        def state(key: str) -> str:
            return str(app.notebook.tab(app.tabs[key], "state"))

        def front() -> str | None:
            return app._current_tab_key()

        def curves(key: str) -> list[str]:
            return [export.series_of(line)[0] for ax in app.figures[key][0].axes for line in ax.get_lines() if export.series_of(line)]

        boxes = {name: app.flag_boxes[name] for name in ("gold", "silver")}
        check("both boxes in the block Commodities, live", all(enabled(box) and str(box).startswith(str(app.block_frames["commodities"])) for box in boxes.values())
              and [str(box.cget("text")) for box in boxes.values()] == ["Gold", "Silver"])
        check("their words in italics, a nation's upright", all("italic" in str(box.box.cget("style")).lower() for box in boxes.values())
              and str(app.flag_boxes["cdn"].winfo_class()) == "TCheckbutton")
        check("gold's tab shown, silver's not", state("xau") == "normal" and state("xag") == "hidden", (state("xau"), state("xag")))
        check("gold's tab's name in italics", tkfont.Font(font=app.tab_rows.labels["xau"].cget("font")).actual("slant") == "italic")
        check("gold's chart: its price in each currency ticked, no debt", curves("xau") == ["CAD per oz Gold", "USD per oz Gold"], curves("xau"))
        check("the nations' charts as they were, without gold", curves("cdn") == ["Aggregate CDN Public Debt", "USD per CAD"], curves("cdn"))
        app.notebook.select(app.tabs["us"])
        w.pump()
        app.notebook.select(app.tabs["xau"])
        w.pump()
        panel = {name: enabled(app.value_entries[f"xau:{name}"]) for name in ("max", "min", "top", "bottom")}
        check("under it the axis limits: Top and Bottom live, Max and Min greyed", panel == {"max": False, "min": False, "top": True, "bottom": True}, panel)
        check("and the master's box, “Use Gold as the master currency”", str(app.master_boxes["xau"].cget("text")) == "Use Gold as the master currency"
              and enabled(app.master_boxes["xau"]))
        check("no list of yields, rates or levels", not any(key.startswith("xau:") for key in (*app.choice_editors, *app.level_editors)))
        app.payload_vars["xau:top"].set("5000")
        app.payload_vars["xau:bottom"].set("500")
        app.request_redraw()
        w.settle()
        limits = [round(value) for value in app.figures["xau"][0].axes[1].get_ylim()]
        check("its limits the axis's own numbers, and written after its code", limits == [500, 5000]
              and {"--xau:top:5000", "--xau:bottom:500"} <= set(w.command_tokens()), (limits, w.command_tokens()))
        check("the charts the written line's", w.written_draws_the_same(("cdn", "xau")), w.command_tokens())
        # The master, then the exchange rates off: Terry, 2026-12-18.
        gold = next(nation for nation in NATIONS if nation.key == "xau")
        app.master_vars["xau"].set(True)
        app._master_ticked(gold)
        w.settle()
        ounces = app.figures["us"][0].axes[1].get_ylabel()
        check("gold the master: the U.S. debt in troy ounces of it", "Troy Ounces" in ounces and "Gold" in ounces, ounces)
        w.tick("fx", False)
        w.settle()
        check("the exchange rates off (56.1): the boxes live, gold's tab as it was and in front, its price drawn", all(enabled(box) for box in boxes.values())
              and state("xau") == "normal" and front() == "xau" and curves("xau") == ["CAD per oz Gold", "USD per oz Gold"], (state("xau"), front(), curves("xau")))
        check("and none left on the nations' charts", curves("cdn") == ["Aggregate CDN Public Debt"], curves("cdn"))
        check("the master still gold", "Troy Ounces" in app.figures["us"][0].axes[1].get_ylabel() and "--master:XAU" in w.command_tokens(), w.command_tokens())
        w.tick("fx", True)
        w.settle()
        check("on again: gold's limits as before", app.payload_vars["xau:top"].get() == "5000")
        w.tick("silver", True)
        w.settle()
        check("silver ticked: its tab in front once drawn, in gold alone, the master; the ratio on gold's chart too", front() == "xag"
              and "oz Silver per oz Gold" in curves("xau") and curves("xag") == ["oz Gold per oz Silver"], (front(), curves("xau"), curves("xag")))
        app.payload_vars["master"].set("")
        app._update_dependent_controls()
        app.request_redraw()
        w.settle()
        check("no master: each metal in every currency and the other metal", curves("xau") == ["CAD per oz Gold", "USD per oz Gold", "oz Silver per oz Gold"]
              and curves("xag") == ["CAD per oz Silver", "USD per oz Silver", "oz Gold per oz Silver"], (curves("xau"), curves("xag")))
        for name in ("cdn", "us"):
            w.tick(name, False)
        w.settle()
        w.tick("debt", False)
        w.settle()
        check("with no debt drawn either, their limits still live", all(enabled(app.value_entries[f"xau:{name}"]) for name in ("top", "bottom")))
        check("no nation left: the metals drawn alone", app._nations_of(app.shown_config) == ["xau", "xag"], app._nations_of(app.shown_config))
        w.tick("fx", False)
        w.settle()
        check("then the exchange rates can be unticked, the metals still drawn", not app.flag_vars["fx"].get() and app._nations_of(app.shown_config) == ["xau", "xag"])
        w.tick("gold", False)
        w.tick("silver", False)
        check("but the last metal not", app.flag_vars["silver"].get() and app.status.get() == frontend.NONE_LEFT, app.status.get())
        w.settle()
    with window(f"--na:ca,us --compare:debt -s:2015 {END}") as w:
        app = w.app
        editor = app.choice_editors["base-nation"]
        check("as bases “Gold (troy oz)” and “Silver (troy oz)”", [str(editor.checks[value].cget("text")) for value in ("xau", "xag")]
              == ["Gold (troy oz)", "Silver (troy oz)"])
        w.tick("base", True)
        w.settle()
        check("greyed while debt is compared, the nations' live", not enabled(editor.checks["xau"]) and enabled(editor.checks["us"]))
        measure = app.choice_editors["compare-measure"]
        measure.boxes["fx"].set(True)
        measure.box_changed("fx")
        w.settle()
        check("live while the exchange rates are", enabled(editor.checks["xau"]) and enabled(editor.checks["xag"]))
        editor.boxes["xau"].set(True)
        editor.box_changed("xau")
        w.settle()
        title = export.as_plain(app.figures["compare"][0]._suptitle.get_text())
        check("gold the base: every currency per ounce", title == "CAD & USD per Troy Ounce of Gold" and "--base:xau" in w.command_tokens(), (title, w.command_tokens()))
    # 54.38 (Terry, 2026-12-23): on the tab Compare, its exchange rates chosen, the nations' own off.
    with window(f"--na:ca,us,gb --debt --compare:debt -s:2015 {END}") as w:
        app = w.app
        boxes = [app.flag_boxes[name] for name in ("gold", "silver")]
        app.notebook.select(app.tabs["compare"])
        w.settle()
        check("debt compared, the nations' exchange rates off: both boxes live (56.1)", all(enabled(box) for box in boxes) and not app.flag_vars["fx"].get())
        measure = app.choice_editors["compare-measure"]
        measure.boxes["fx"].set(True)
        measure.box_changed("fx")
        w.settle()
        w.tick("gold", True)
        w.tick("silver", True)
        w.tick("treat-as-currency", True)
        w.settle()
        lines = [export.series_of(line)[0] for ax in app.figures["compare"][0].axes for line in ax.get_lines() if export.series_of(line)]
        check("ticked: a curve each beside the currencies'", [name for name in lines if "oz" in name] == ["oz Gold per USD", "oz Silver per USD"] and "CAD per USD" in lines, lines)
        check("the tab Compare still in front, their own tabs after the nations'", app._current_tab_key() == "compare"
              and [str(app.notebook.tab(app.tabs[key], "state")) for key in ("xau", "xag")] == ["normal", "normal"], app._current_tab_key())
        written = cli.parse_args(["--no-gui", *w.command_tokens()])
        check("the written line compares them too, the nations' own exchange rates still off",
              written.compares_rates and [nation.key for nation in written.nations_drawn] == ["cdn", "us", "uk", "xau", "xag"] and not written.fx, w.command_tokens())
        measure.boxes["debt"].set(True)
        measure.box_changed("debt")
        w.settle()
        check("debt compared again: the ticks kept, no curve of theirs", app.flag_vars["gold"].get() and app.flag_vars["silver"].get()
              and not [name for name in shown(app, "compare") if "oz" in name], shown(app, "compare"))
        # 56.3: their own prices compared, whether treated as currencies or not; in the base's currency; in gold, which then has no line.
        measure.boxes["commodities"].set(True)
        measure.box_changed("commodities")
        w.settle()
        words = lambda: export.as_plain(app.figures["compare"][0]._suptitle.get_text())  # noqa: E731
        check("the commodity prices compared: gold's and silver's own, in U.S. dollars", (words(), shown(app, "compare")) == ("Gold & Silver Prices in USD", ["USD per oz Gold", "USD per oz Silver"]) and "--compare:commodities" in w.command_tokens(), (words(), shown(app, "compare")))
        w.tick("base", True)
        w.settle()
        bases = app.choice_editors["base-nation"]
        check("Base nation ticked: the metals' boxes live among the bases", enabled(bases.checks["xau"]) and words() == "Gold & Silver Prices in USD", words())
        bases.boxes["xau"].set(True)
        bases.box_changed("xau")
        w.settle()
        check("gold the base: silver in ounces of it, the written line draws the same", (words(), shown(app, "compare")) == ("Silver Prices in Gold", ["oz Gold per oz Silver"]) and w.written_draws_the_same(("compare",)), (words(), w.command_tokens()))


def shown(app, key: str) -> list[str]:
    """The names of the curves on chart ``key``, as Export chart has them."""
    return [export.series_of(line)[0] for ax in app.figures[key][0].axes for line in ax.get_lines() if export.series_of(line)]


def check_commodities(check: Check) -> None:
    """56.1 (11.0): the two blocks of commodities, each after its nations'; "Also treat as currency" on a row of its own, unticked at first (11.3), what it adds ticked, greyed with nothing to add; the bases' block one choice with Base nation's; the line written."""
    with window(f"--na:ca,us --compare:fx --no-policy --no-inf --no-mo -s:2015 {END}") as w:
        app = w.app
        blocks = [key for key, frame in app.block_frames.items()]
        frames = [app.block_frames[key] for key in ("country", "commodities", "base", "base-commodities")]
        check("each block after its nations'", blocks[:2] == ["country", "commodities"] and blocks[blocks.index("base") + 1] == "base-commodities", blocks)
        check("both titled Commodities", [str(frame.cget("text")) for frame in frames] == ["Country selection", "Commodities", "", "Commodities"], [str(frame.cget("text")) for frame in frames])
        app.notebook.select(app.tabs["compare"])
        w.pump()
        check("both on the tab Compare", all(frame.winfo_manager() for frame in frames))
        app.notebook.select(app.tabs["us"])
        w.pump()
        check("the first alone on a nation's", [bool(frame.winfo_manager()) for frame in frames] == [True, True, False, False])
        box = app.flag_boxes["treat-as-currency"]
        cells = {name: {key: app.flag_boxes[name].master.grid_info()[key] for key in ("row", "column")} for name in (*(option.name for option in options.OPTIONS if option.panel == "commodities" and option.fields[0].removeprefix("show_") in COMMODITY_KEYS), "treat-as-currency")}
        last = max(cell["row"] for name, cell in cells.items() if name != "treat-as-currency")
        check("“Also treat as currency” under the commodities, on a row of its own", str(box.cget("text")) == "Also treat as currency" and cells["gold"]["row"] == cells["silver"]["row"] == 0
              and cells["treat-as-currency"] == {"row": last + 1, "column": 0}, cells)
        check("unticked, and greyed with no metal ticked, saying why", not app.flag_vars["treat-as-currency"].get() and not enabled(box)
              and app._info_reason("treat-as-currency") == "Greyed because no commodity is ticked.", app._info_reason("treat-as-currency"))
        app.notebook.select(app.tabs["compare"])
        w.pump()
        w.tick("gold", True)
        w.settle()
        check("gold ticked: live, no curve among the rates compared, its own chart drawn without the nations' exchange rates", enabled(box) and shown(app, "compare") == ["CAD per USD"]
              and shown(app, "xau") == ["CAD per oz Gold", "USD per oz Gold"], (shown(app, "compare"), shown(app, "xau")))
        before = app.pngs["xau"], app.pngs["cdn"]
        w.tick("treat-as-currency", True)
        w.settle()
        check("ticked: a curve among the rates compared, and nothing else drawn again", "oz Gold per USD" in shown(app, "compare") and (app.pngs["xau"], app.pngs["cdn"]) == before, shown(app, "compare"))
        check("written, and gold by name", {"--commodities:gold", "--treat-as-currency"} <= set(w.command_tokens()) and w.written_draws_the_same(("cdn", "xau")), w.command_tokens())
        w.tick("treat-as-currency", False)
        w.settle()
        w.tick("silver", True)
        w.settle()
        check("silver too: each metal's chart without the other", shown(app, "xau") == ["CAD per oz Gold", "USD per oz Gold"] and shown(app, "xag") == ["CAD per oz Silver", "USD per oz Silver"],
              (shown(app, "xau"), shown(app, "xag")))
        w.tick("treat-as-currency", True)
        w.settle()
        check("ticked again: each with it, and in the line", "oz Silver per oz Gold" in shown(app, "xau") and "oz Gold per oz Silver" in shown(app, "xag")
              and "oz Silver per USD" in shown(app, "compare") and "--treat-as-currency" in w.command_tokens(), (shown(app, "xau"), w.command_tokens()))
        editor = app.choice_editors["base-nation"]
        mark = app.info_marks["base-commodities"]
        check("the bases in their own block, one ⓘ for it", all(str(editor.checks[value]).startswith(str(frames[3])) for value in ("xau", "xag")) and str(mark).startswith(str(frames[3]))
              and not str(editor.widgets[0]).startswith(str(frames[3])))
        check("greyed until Base nation is ticked, its ⓘ saying so", not enabled(editor.checks["xau"]) and app._info_reason("base-commodities") == "Greyed because “Base nation” is unticked.",
              app._info_reason("base-commodities"))
        w.tick("base", True)
        w.settle()
        ticked = lambda: [value for value, variable in editor.boxes.items() if variable.get()]
        check("Base nation ticked: the United States, gold and silver live", ticked() == ["us"] and enabled(editor.checks["xau"]) and enabled(editor.checks["xag"]), ticked())
        editor.checks["xau"].invoke()
        w.settle()
        check("gold ticked: the United States' tick off, one choice still", ticked() == ["xau"] and "--base:xau" in w.command_tokens(), (ticked(), w.command_tokens()))
        check("its title, silver beside the currencies", export.as_plain(app.figures["compare"][0]._suptitle.get_text()) == "CAD, USD & Silver per Troy Ounce of Gold",
              app.figures["compare"][0]._suptitle.get_text())
        editor.boxes["cdn" if "cdn" in editor.boxes else "ca"].set(True)
        editor.box_changed("ca")
        w.settle()
        check("a nation ticked: gold's tick off", ticked() == ["ca"], ticked())
        editor.checks["xag"].invoke()
        w.tick("treat-as-currency", False)
        w.settle()
        check("silver the base with “Also treat as currency” off: the currencies per ounce of it, gold left out", shown(app, "compare") == ["CAD per oz Silver", "USD per oz Silver"], shown(app, "compare"))
        measure = app.choice_editors["compare-measure"]
        measure.boxes["10y"].set(True)
        measure.box_changed("10y")
        w.settle()
        check("a yield compared: both greyed, by the measure", not enabled(editor.checks["xau"]) and "a base of the exchange rates and of the commodities' prices alone" in app._info_reason("base-commodities"), app._info_reason("base-commodities"))
    # A line from before 11.0, and one naming the metals alone.
    with window(f"--na:us,xau,xag --fx -s:2015 {END}") as w:
        check("a line written before 11.0: the same boxes, each metal's price alone since 11.3", w.app.flag_vars["gold"].get() and w.app.flag_vars["silver"].get() and not w.app.flag_vars["treat-as-currency"].get()
              and shown(w.app, "xau") == ["USD per oz Gold"] and {"--U", "--commodities:gold,silver"} <= set(w.command_tokens()), w.command_tokens())
    with window(f"--comm:gold -s:2015 {END}") as w:
        check("a metal alone: its chart alone, in U.S. dollars", w.app._nations_of(w.app.shown_config) == ["xau"] and shown(w.app, "xau") == ["USD per oz Gold"])


def check_new_zealand(check: Check) -> None:
    """Batch 14.3: New Zealand's panel: two yields, one less its target and one less later inflation; no mortgage rate; its money market rate; a limit in its dollars by their mark; one debt, so no list; its two levels, their figures by the fiscal year."""
    with window(f"--na:nz --debt --interest --policy:target,market --yield --nz:top:NZ$500b -s:2005 {END}") as w:
        app = w.app

        def names() -> list[str]:
            return [export.series_of(line)[0] for ax in app.figures["nz"][0].axes for line in ax.get_lines() if export.series_of(line)]

        check("drawn: the debt, the interest, the 10-year, the Official Cash Rate and the money market rate", {"New Zealand General Government Debt", "TTM Interest Payable", "10-Year Yield", "Official Cash Rate",
              "Money Market Rate (monthly)"} <= set(names()), names())
        top = app.figures["nz"][0].axes[1].get_ylim()[1]
        check("Top, typed in its dollars by their mark: the axis's, written after --nz:", math.isclose(top, 5e11) and any("nz:top:" in token for token in w.command_tokens()), (top, w.command_tokens()))
        editor = app.choice_editors["nz:yields"]
        check("its yields: 3m and 10y, one less the target, one less later inflation", set(editor.boxes) == {"3m", "10y", "t10", "i10"}, list(editor.boxes))
        editor.boxes["3m"].set(True)
        editor.box_changed("3m")
        w.settle()
        check("the 3-month ticked: drawn, and written", "3-Month Yield" in names() and any("yields:" in token and "3m" in token for token in w.command_tokens()), (names(), w.command_tokens()))
        check("its chart the written line's", w.written_draws_the_same(("nz",)), w.command_tokens())
        check("no list of mortgage rates or of debts", not [key for key in app.choice_editors if key in ("nz:aggregate", "nz:mortgage-terms")], sorted(key for key in app.choice_editors if key.startswith("nz:")))
        levels = app.level_editors["nz:debt-parts"]
        for letter in "fm":
            levels.boxes[letter].set(True)
        levels.box_changed()
        w.settle()
        check("two levels ticked: the central government's debt and interest and the local governments'", {"Central New Zealand Public Debt", "Local New Zealand Public Debt", "Central TTM Interest Payable", "Local TTM Interest Payable"} <= set(names())
              and "New Zealand General Government Debt" not in names(), names())


def check_european_union(check: Check) -> None:
    """Batch 14.3: the European Union's panel: its one yield, one less the euro area's target and one less later inflation; the euro area's policy rate, ticked, and overnight rate, not, whose ⓘ says whose they are; no mortgage or spread list; its levels, four boxes; a limit in euros; compared with its members, their shares of a total leave it off, and its policy rate is named the euro area's."""
    with window(f"--na:us,eu --debt --interest --policy --yield --eu:top:30t -s:2005 {END}") as w:
        app = w.app

        def names() -> list[str]:
            return [export.series_of(line)[0] for ax in app.figures["eu"][0].axes for line in ax.get_lines() if export.series_of(line)]

        check("drawn: the debt, the interest, the 10-year and the policy rate, named as the euro area's; no overnight rate", {"EU General Government Gross Debt", "TTM Interest Payable", "10-Year Yield", "ECB Main Refinancing Rate (euro area)"} <= set(names()) and not any("Overnight" in name for name in names()), names())
        top = app.figures["eu"][0].axes[1].get_ylim()[1]
        check("Top, typed: the axis's, written after --eu:", math.isclose(top, 30e12) and any("eu:top:" in token for token in w.command_tokens()), (top, w.command_tokens()))
        check("its lists: its yields, 10y, t10 and i10, and its policy rates", sorted(key for key in app.choice_editors if key.startswith("eu:")) == ["eu:policy-terms", "eu:yields"] and list(app.choice_editors["eu:yields"].boxes) == ["10y", "t10", "i10"],
              sorted(key for key in app.choice_editors if key.startswith("eu:")))
        terms = app.choice_editors["eu:policy-terms"]
        check("its policy rates: the target ticked, the market not", {value: box.get() for value, box in terms.boxes.items()} == {"target": True, "market": False}, {value: box.get() for value, box in terms.boxes.items()})
        said = " ".join(frontend.option_help_lines(options.by_name("policy-terms"), "eu:policy-terms"))
        check("their ⓘ: whose they are, and the six members with their own", "Both are the euro area's" in said and "Sweden, Denmark, Poland, Czechia, Hungary and Romania" in said and "--eu:policy:LIST" in said, said)
        terms.boxes["market"].set(True)
        terms.box_changed("market")
        app.choice_editors["eu:yields"].boxes["t10"].set(True)
        app.choice_editors["eu:yields"].box_changed("t10")
        w.settle()
        check("the market and t10 ticked: drawn, each named as the euro area's", {"Overnight Rate (EONIA, €STR from 2019-10) (euro area)", "10-Year Yield Less Euro Area Target"} <= set(names()), names())
        levels = app.level_editors["eu:debt-parts"]
        for letter in "fpm":
            levels.boxes[letter].set(True)
        levels.box_changed()
        w.settle()
        check("three levels ticked: their debts and interests, the whole's not", {f"{level} EU Public Debt" for level in ("Central", "State", "Local")} | {f"{level} TTM Interest Payable" for level in ("Central", "State", "Local")} <= set(names())
              and "EU General Government Gross Debt" not in names(), names())
        check("its chart the written line's", w.written_draws_the_same(("eu",)), w.command_tokens())
    with window(f"--na:us,de,eu --com:gdp --base-total -s:2005 {END}") as w:
        app = w.app

        def compared() -> list[str]:
            return [text.get_text() for ax in app.figures["compare"][0].axes if ax.get_legend() for text in ax.get_legend().get_texts()]

        check("the shares of the total with Germany ticked: the Union left off", "European Union" not in compared() and {"United States", "Germany"} <= set(compared()), compared())
        w.tick("germany", False)
        w.settle()
        check("... Germany unticked: the Union drawn", "European Union" in compared() and "Germany" not in compared(), compared())
    with window(f"--na:us,eu --com:policy -s:2015 {END}") as w:
        legend = [text.get_text() for ax in w.app.figures["compare"][0].axes if ax.get_legend() for text in ax.get_legend().get_texts()]
        check("the policy rates compared: the Union's named as the euro area's", {"United States", "European Union (euro area's rate)"} <= set(legend), legend)


def check_central_europe(check: Check) -> None:
    """Batch 14.3: Poland's, Czechia's, Hungary's and Romania's panels: each one's yields, mortgage rates, the one of 1 to 5 years ticked, and spreads, the first two none; its central bank's overnight rate; its limit by its money's mark; its two levels; compared, one of them the base."""
    ten, less = ["10y"], ["10y", "t10", "i10"]
    bands, few = ["1-5", "5-10", "over10", "var"], ["1-5", "var"]
    with window(f"--na:pl,cz,hu,ro --debt --policy:target,market --yield --mortgages --pl:top:zł5t --cz:top:Kč9t --hu:top:Ft120t --ro:top:lei3t -s:2006 {END}") as w:
        app = w.app

        def names(key: str) -> list[str]:
            return [export.series_of(line)[0] for ax in app.figures[key][0].axes for line in ax.get_lines() if export.series_of(line)]

        def boxes(name: str) -> dict[str, bool] | None:
            editor = app.choice_editors.get(name)
            return None if editor is None else {value: variable.get() for value, variable in editor.boxes.items()}

        for key, adjective, policy, market, yields, mortgages, spread, top in (
            ("pl", "Polish", "Reference Rate", "Overnight Rate (POLONIA)", less, few, None, 5e12),
            ("cz", "Czech", "Czech National Bank Policy Rate", "Overnight Rate (CZEONIA)", less, bands, None, 9e12),
            ("hu", "Hungarian", "Magyar Nemzeti Bank Policy Rate", "Overnight Rate (HUFONIA)", ["3m", "6m", "1y", "3y", "5y", "10y", "20y", "t5", "t10", "t20", "i5", "i10", "i20"], bands, "10y-3m", 120e12),
            ("ro", "Romanian", "National Bank of Romania Policy Rate", "Interbank Rate (the day's deals, avg.)", ["6m", "1y", "3y", "5y", "10y", "t5", "t10", "i5", "i10"], few, "10y-3y", 3e12),
        ):
            found = boxes(f"{key}:yields")
            check(f"{key}: its yields' boxes, the 10-year ticked alone", found == {value: value in ten for value in yields}, found)
            found = boxes(f"{key}:mortgage-terms")
            check(f"{key}: its mortgage rates' boxes, the one of over 1 to 5 years ticked alone", found == {value: value == "1-5" for value in mortgages}, found)
            found = boxes(f"{key}:spread-pairs")
            check(f"{key}: " + ("no list of spreads" if spread is None else f"its spreads, {spread} ticked"), found is None if spread is None else [value for value, on in found.items() if on] == [spread], found)
            found = boxes(f"{key}:aggregate")
            check(f"{key}: " + ("one debt, so no list of them" if key == "ro" else "its debt at two values, face value ticked"), found == (None if key == "ro" else {"gross": True, "market": False}), found)
            drawn = names(key)
            check(f"{key}: drawn, the debt, the 10-year, its two rates and the mortgage rate", {f"{adjective} General Government Gross Debt", "10-Year Yield", policy, market, "1\u20135-Year Mortgage (new loans, avg.)"} <= set(drawn), drawn)
            limit = app.figures[key][0].axes[1].get_ylim()[1]
            check(f"{key}: Top, typed in its money by its mark: the axis's, written after --{key}:", math.isclose(limit, top) and any(f"{key}:top:" in token for token in w.command_tokens()), (limit, w.command_tokens()))
        for name, value in (("hu:yields", "3m"), ("ro:yields", "t5"), ("cz:mortgage-terms", "over10")):
            app.choice_editors[name].boxes[value].set(True)
            app.choice_editors[name].box_changed(value)
        w.settle()
        check("Hungary's 3-month, Romania's 5-year less its target and Czechia's rate over 10 years ticked: drawn", "3-Month Yield" in names("hu") and "5-Year Yield Less Target" in names("ro") and "Over-10-Year Mortgage (new loans, avg.)" in names("cz"),
              (names("hu"), names("ro"), names("cz")))
        check("their charts the written line's", w.written_draws_the_same(("pl", "cz", "hu", "ro")), w.command_tokens())
        for key in ("pl", "ro"):
            levels = app.level_editors[f"{key}:debt-parts"]
            for letter in "fm":
                levels.boxes[letter].set(True)
            levels.box_changed()
        w.settle()
        check("two levels ticked in Poland's and Romania's: their debts, the whole's not", {"Central Polish Public Debt", "Local Polish Public Debt"} <= set(names("pl")) and "Polish General Government Gross Debt" not in names("pl")
              and {"Central Romanian Public Debt", "Local Romanian Public Debt"} <= set(names("ro")), (names("pl"), names("ro")))
    with window(f"--na:de,pl,cz,hu,ro --com:10y --base:pl -s:2005 {END}") as w:
        legend = [text.get_text() for ax in w.app.figures["compare"][0].axes if ax.get_legend() for text in ax.get_legend().get_texts()]
        check("compared, Poland the base: the four and Germany", {"Germany", "Poland", "Czechia", "Hungary", "Romania"} <= set(legend) and "--base:pl" in w.command_tokens(), (legend, w.command_tokens()))


def check_iceland(check: Check) -> None:
    """Batch 14.3: Iceland's panel: its real 10-year ticked at the start, its 5-year, one less its target and one less later inflation; no spread, no mortgage rate; its overnight rate; a limit in krónur by their mark; one debt, so no list; its two levels."""
    with window(f"--na:is --debt --interest --policy:target,market --yield --is:top:IKr6t -s:2005 {END}") as w:
        app = w.app

        def names() -> list[str]:
            return [export.series_of(line)[0] for ax in app.figures["is"][0].axes for line in ax.get_lines() if export.series_of(line)]

        check("drawn: the debt, the interest, the real 10-year, the policy rate and the overnight rate", {"Icelandic General Government Debt", "TTM Interest Payable", "10-Year Real Yield", "Central Bank of Iceland Policy Rate",
              "Overnight Interbank Rate (monthly)"} <= set(names()), names())
        top = app.figures["is"][0].axes[1].get_ylim()[1]
        check("Top, typed in krónur by their mark: the axis's, written after --is:", math.isclose(top, 6e12) and any("is:top:" in token for token in w.command_tokens()), (top, w.command_tokens()))
        editor = app.choice_editors["is:yields"]
        check("its yields: 5y, r10, t5 and i5, r10 alone ticked", {term: box.get() for term, box in editor.boxes.items()} == {"5y": False, "r10": True, "t5": False, "i5": False}, {term: box.get() for term, box in editor.boxes.items()})
        editor.boxes["5y"].set(True)
        editor.box_changed("5y")
        w.settle()
        check("the 5-year ticked: drawn beside it, and written", {"5-Year Yield", "10-Year Real Yield"} <= set(names()) and any("yields:" in token and "5" in token for token in w.command_tokens()), (names(), w.command_tokens()))
        check("its chart the written line's", w.written_draws_the_same(("is",)), w.command_tokens())
        check("no list of mortgage rates or of debts", not [key for key in app.choice_editors if key in ("is:aggregate", "is:mortgage-terms")], sorted(key for key in app.choice_editors if key.startswith("is:")))
        levels = app.level_editors["is:debt-parts"]
        for letter in "fm":
            levels.boxes[letter].set(True)
        levels.box_changed()
        w.settle()
        check("two levels ticked: the central government's debt and interest and the local governments'", {"Central Icelandic Public Debt", "Local Icelandic Public Debt", "Central TTM Interest Payable", "Local TTM Interest Payable"} <= set(names())
              and "Icelandic General Government Debt" not in names(), names())


def check_batch516(check: Check) -> None:
    """Batch 51.6: the yields less later inflation: each panel offers one for each nominal term of 5 to 30 years under a row "less inflation:", none ticked; i10 ticked is written and drawn, a dash and two dots, then finer dots the legend names; alone, the title says so."""
    with window(f"--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se,nz,is,pl,cz,hu,ro,eu -s:2010 --no-gdp --no-debt --no-interest {END}") as w:
        app = w.app

        def editor(nation: str):
            return app.choice_editors[f"{nation}:yields"]

        made_up = {n: [value for value in editor(n).boxes if value.startswith("i")] for n in NATION_KEYS}
        every = ["i5", "i7", "i10", "i20", "i30"]
        check("each panel offers its nation's yields less later inflation", made_up == {
            "cdn": ["i5", "i7", "i10", "i30"], "us": every, "uk": every, "de": every, "fr": every,
            "pt": ["i5", "i7", "i10"], "it": ["i10"], "es": ["i5", "i10"], "nl": ["i10"], "jp": every, "au": ["i5", "i10"],
            "fi": ["i10"], "ie": ["i10"], "dk": ["i10"], "no": ["i10"], "kr": ["i10"], "in": every, "cn": ["i5", "i7", "i10"],
            "mx": ["i5", "i10", "i20", "i30"], "za": ["i10"], "br": ["i5", "i10"], "ch": ["i5", "i7", "i10", "i20"], "se": ["i5", "i7", "i10"], "nz": ["i10"], "is": ["i5"],
            "pl": ["i10"], "cz": ["i10"], "hu": ["i5", "i10", "i20"], "ro": ["i5", "i10"], "eu": ["i10"],
        }, made_up)
        check("none ticked at the start", not any(editor(n).boxes[value].get() for n in made_up for value in made_up[n]))
        captioned = [n for n in NATION_KEYS if any(widget.winfo_class() == "TLabel" and str(widget.cget("text")) == "less inflation:"
                                                   for widget in all_widgets(editor(n).frame))]
        check("the row captioned “less inflation:” in every panel", captioned == list(NATION_KEYS), captioned)
        editor("us").boxes["i10"].set(True)
        editor("us").box_changed("i10")
        w.settle()
        config = options.drawn_config(cli.parse_args(["--no-gui", *w.command_tokens()]), "us")
        check("i10 ticked for the U.S.: written, and drawn with its 10-year",
              config.yield_terms == ("10y", "i10"), w.command_tokens())
        axis = app.figures["us"][0].axes[0]
        lines = {line.get_label(): line for line in axis.get_lines()}
        made = lines.get("10-Year Yield Less Later Inflation")
        legend = [text.get_text() for figure_axis in app.figures["us"][0].axes if figure_axis.get_legend() for text in figure_axis.get_legend().get_texts()]
        check("drawn in a dash and two dots, in the nominal 10-year's colour",
              made is not None and len(made._unscaled_dash_pattern[1] or ()) == 6 and made.get_color() == lines["10-Year Yield"].get_color(), sorted(lines))
        dotted = [line for line in axis.get_lines() if line.get_label() == "_nolegend_" and len(line._unscaled_dash_pattern[1] or ()) == 2]
        check("then in finer dots of the same colour, which the legend names",
              len(dotted) == 1 and dotted[0].get_color() == made.get_color() and "Years to come at the 2% target" in legend, legend)
        check("its charts the written line's", w.written_draws_the_same(), w.command_tokens())
    with window(f"--na:gb --y:i10 -s:2000 --no-gdp --no-debt --no-interest {END}") as w:
        check("a yield less later inflation alone: its box the one ticked",
              [value for value, variable in w.app.choice_editors["uk:yields"].boxes.items() if variable.get()] == ["i10"])
        check("the title says so", "Yields Less Later Inflation" in w.app.figures["uk"][0].texts[0].get_text() if w.app.figures["uk"][0].texts else False,
              [text.get_text() for text in w.app.figures["uk"][0].texts])


def check_file_asked(check: Check, w: Window) -> None:
    """10.15: "What does a file hold?", the button of the Settings window: what a saved file says, and where its faint words are shown."""
    from ratesplot import saved_files, settings

    app = w.app
    folder = Path(SCRATCH_APPDATA) / "asked"
    folder.mkdir(exist_ok=True)
    figure, drawn = app.figures["us"]
    config = drawn.saved_with(settings.parse_settings("watermark=Draft,watermark-shows=both,file-author=A.%20B."))
    (folder / "a.png").write_bytes(saved_files.file_bytes(".png", [saved_files.SavedChart(figure, app.pngs["us"], config, "us", "United States")]))
    (folder / "a.csv").write_text("a,b", encoding="utf-8")
    dialog = gui.filedialog.askopenfilename
    try:
        for name, words in (("a.png", ("Author: A. B.", "hidden in the properties: Draft", f"shown in {folder / 'a_mark.png'}")), ("a.csv", ("it is no PNG",)), ("", ())):
            gui.filedialog.askopenfilename = lambda **_kwargs: str(folder / name) if name else ""  # noqa: B023 - called at once
            app.said_window = None
            app.settings_window.reader.invoke()
            w.pump()
            said = "" if app.said_window is None else next(each for each in all_widgets(app.said_window) if each.winfo_class() == "Text").get("1.0", "end")
            check(f"What does a file hold? {name or '(cancelled)'}: {'said in a window of its own' if words else 'nothing'}",
                  all(each in said for each in words) and bool(said) == bool(words), said)
            if app.said_window is not None:
                app.said_window.destroy()
        check("the faint words' picture is there", (folder / "a_mark.png").exists())
    finally:
        gui.filedialog.askopenfilename = dialog


def check_greyed_tables(check: Check, w: Window) -> None:
    """10.19: every fixed rule read whole in the Settings window, as it opens and narrower: no text past its edge, none in less room than it asks."""
    from ratesplot import settings

    shown = w.app.settings_window
    width, height = (int(each) for each in shown.window.geometry().split("+")[0].split("x"))
    folded = [group for group in shown.groups.values() if not group.unfolded]
    late = shown.groups[max((group for group in settings.FIXED if not shown.groups[group.title].unfolded), key=lambda group: len(group.why)).title]
    for name, pixels in (("as it opens", width), ("narrower, one unfolded there", 640), ("as it opens again", width)):
        shown.window.geometry(f"{pixels}x{height}")
        w.pump(20)
        for group in folded:
            if not group.unfolded and (group is not late or pixels < width):
                group.fold(False)
        w.pump(20)
        edge = shown.canvas.winfo_rootx() + shown.canvas.winfo_width()
        labels = [widget for group in folded for widget in all_widgets(group.body) if widget.winfo_class() == "TLabel"]
        cut = [label.cget("text") for label in labels if label.winfo_rootx() + label.winfo_reqwidth() > edge or label.winfo_width() < label.winfo_reqwidth()]
        check(f"the fixed rules, {name}, {pixels} px wide: each of {len(labels)} texts whole", len(labels) > 500 and not cut, cut[:3])
    for group in folded:
        group.fold(True)
    w.pump()


def check_settings(check: Check) -> None:
    """Batch 55: the program's own rules in a window of their own: each with its default, taken, refused in words, put back; the fixed ones in grey."""
    from ratesplot import settings

    with window(f"-u --debt --gdp --reg -s:2005 {END}") as w:
        app, root = w.app, w.root
        check("the button, with none changed", app.settings_button.cget("text") == "Settings", app.settings_button.cget("text"))
        app.settings_button.invoke()
        w.pump()
        shown = app.settings_window
        check("a click opens its window, a row for each setting", shown is not None and shown.open
              and set(shown.rows) == {setting.name for setting in settings.SETTINGS}, shown and sorted(shown.rows))
        rows = shown.rows
        lists = {name: row for name, row in rows.items() if row.setting.kind == settings.CHOICE}
        check("each box blank, its default in grey, its way back greyed", all(
            row.text.get() == "" and row.hint.text == row.setting.default_caption and row.default.instate(["disabled"]) for name, row in rows.items() if name not in lists))
        check("one of a few words a list of their captions, its default in grey", lists and all(
            list(row.entry.cget("values")) == [caption for _word, caption in row.setting.choices] and row.text.get() == row.setting.default_caption
            and str(row.entry.cget("state")) == "readonly" and str(row.entry.cget("style")) == "Default.TCombobox" and row.default.instate(["disabled"]) for row in lists.values()))
        check("nothing to put back", shown.all_defaults.instate(["disabled"]))
        app.settings_button.invoke()
        check("a second click: the same window", app.settings_window is shown)

        def typed(name: str, text: str) -> None:
            """Type a value in a row and press Enter."""
            rows[name].text.set(text)
            rows[name].settle()
            root.update()

        before = dict(app.pngs)
        typed("segment-width", "20")
        w.settle()
        check("a value taken: the chart drawn with it, as the line written draws it", app.pngs != before
              and "--settings:segment-width=20" in w.command_tokens() and w.written_draws_the_same(), w.command_tokens())
        check("the web page's address has it", "segment-width%3D20" in app.web_address.get(), app.web_address.get())
        check("the button counts it", app.settings_button.cget("text") == "Settings (1 changed)" and rows["segment-width"].default.instate(["!disabled"]))
        drawn = drawings(w)
        typed("title-size", "99")
        w.pump()
        check("one out of bounds refused under its box, in words, and what was in force stays",
              "from 14 to 48" in rows["title-size"].refusal.cget("text") and rows["title-size"].refusal.winfo_manager() == "grid"
              and str(rows["title-size"].entry.cget("style")) == "Error.TEntry" and w.text("settings") == "segment-width=20" and drawings(w) == drawn,
              (rows["title-size"].refusal.cget("text"), w.text("settings")))
        # The saved files' (10.15): a list picked from, a text typed; nothing is drawn for them.
        rows["watermark-shows"].text.set("hidden in both")
        rows["watermark-shows"].entry.event_generate("<<ComboboxSelected>>")
        typed("watermark", "Draft, copy = 50 % + é “x” ¥")
        w.pump()
        check("a word picked and a text typed: in force, written so that a link holds them, nothing drawn", settings.settings_in(w.text("settings"))
              == (("segment-width", 20.0), ("watermark", "Draft, copy = 50 % + é “x” ¥"), ("watermark-shows", "both")) and drawings(w) == drawn
              and rows["watermark-shows"].default.instate(["!disabled"]) and str(rows["watermark-shows"].entry.cget("style")) == "TCombobox"
              and rows["watermark"].text.get() == "Draft, copy = 50 % + é “x” ¥", (w.text("settings"), drawings(w), drawn))
        rows["watermark-shows"].to_default()
        rows["watermark"].to_default()
        root.update()
        check("back at their defaults", w.text("settings") == "segment-width=20" and rows["watermark-shows"].text.get() == "visible"
              and str(rows["watermark-shows"].entry.cget("style")) == "Default.TCombobox" and rows["watermark"].text.get() == "", w.text("settings"))
        check_file_asked(check, w)
        typed("title-size", "24")
        root.update()
        check("the default typed: blank again, the refusal gone", rows["title-size"].text.get() == "" and not rows["title-size"].refusal.winfo_manager())
        typed("size", "1200x900")
        w.settle()
        boxes = tuple(entry.get() for entry in app.size_entries["dimensions"])
        check("the chart's size: its boxes go with it, and the line writes the setting alone", boxes == ("1200", "900")
              and "--settings:size=1200x900,segment-width=20" in w.command_tokens() and not any("--dim" in token for token in w.command_tokens())
              and app.images["us"].size == (1200, 900), (boxes, w.command_tokens()))
        app._reset()
        w.settle()
        check("Reset leaves them, and is greyed then", w.text("settings") == "size=1200x900,segment-width=20" and w.text("dimensions") == "1200x900"
              and app.reset_button.instate(["disabled"]), w.text("settings"))
        rows["segment-width"].to_default()
        w.settle()
        check("one put back alone", w.text("settings") == "size=1200x900" and rows["segment-width"].text.get() == "")
        app._remember()
        check("remembered with the rest", frontend.load_state()[0].get("payloads", {}).get("settings") == "size=1200x900")
        group = next(group for group in settings.FIXED if group.title == "Downloads")
        folded = shown.groups["Downloads"]
        check("the fixed rules are folded", not folded.unfolded and not folded.body.winfo_children())
        folded.heading.event_generate("<Button-1>")
        root.update()
        words = [widget.cget("text") for widget in all_widgets(folded.body) if widget.winfo_class() == "TLabel"]
        check("unfolded: each with its value, its name in the program and why they are fixed, and no box", folded.unfolded and group.why in words
              and all(text in words for rule in group.rules for text in (rule.says, rule.value_text, rule.where))
              and not any(widget.winfo_class() in ("TEntry", "TButton") for widget in all_widgets(folded.body)), words[:6])
        check_greyed_tables(check, w)
        shown.all_defaults.invoke()
        w.settle()
        check("all put back: the chart, the size and the line as at first", w.text("settings") == "" and w.text("dimensions") == "2048x1536"
              and not any("--settings" in token for token in w.command_tokens()) and app.settings_button.cget("text") == "Settings", w.command_tokens())
        shown.window.focus_force()
        root.update()
        shown.window.event_generate("<Escape>")
        root.update()
        check("Escape shuts it", not shown.open)
        w.typed("settings", "tick-size=30")  # as Back or a remembered state writes it: no window to follow it
        w.settle()
        app._open_settings()
        w.pump()
        check("opened again, it shows what is in force", app.settings_window.rows["tick-size"].text.get() == "30")
    with window(f"-u --yield -s:2015 --settings:title-size=40,segment-months=12 {END}") as w:
        check("a command line's: counted, and drawn as the line draws it", w.app.settings_button.cget("text") == "Settings (2 changed)"
              and w.written_draws_the_same(), w.command_tokens())


WINDOW_CHECKS: dict[str, Callable[[Check], None]] = {
    "view": check_view,
    "reset": check_reset,
    "refresh": check_refresh,
    "greyed": check_greyed,
    "fit": check_fit,
    "wrong_fields": check_wrong_fields,
    "grey_values": check_grey_values,
    "typing": check_typing,
    "save_log": check_save_log,
    "save_folders": check_save_folders,
    "version": check_version,
    "export": check_export,
    "tabs": check_tabs,
    "tab_rows": check_tab_rows,
    "tab_controls": check_tab_controls,
    "tab_keys": check_tab_keys,
    "policy_terms": check_policy_terms,
    "levels": check_levels,
    "limits": check_limits,
    "batch503": check_batch503,
    "projections": check_projections,
    "auto_refresh": check_auto_refresh,
    "hover": check_hover,
    "wheel": check_wheel,
    "window_zoom": check_window_zoom,
    "window_drag": check_window_drag,
    "window_awaited": check_window_awaited,
    "window_factor_kept": check_window_factor_kept,
    "not_drawn": check_not_drawn,
    "settings_files": check_settings_files,
    "remember": check_remember,
    "batch55_3": check_batch55_3,
    "batch281": check_batch281,
    "batch282": check_batch282,
    "batch283": check_batch283,
    "batch291": check_batch291,
    "batch292": check_batch292,
    "batch293": check_batch293,
    "batch31": check_batch31,
    "batch33": check_batch33,
    "batch30": check_batch30,
    "batch132": check_batch132,
    "batch134": check_batch134,
    "batch135": check_batch135,
    "batch133": check_batch133,
    "batch35": check_batch35,
    "front_first": check_front_first,
    "batch39": check_batch39,
    "batch37": check_batch37,
    "batch38": check_batch38,
    "batch23": check_batch23,
    "batch262": check_batch262,
    "batch263": check_batch263,
    "batch512": check_batch512,
    "batch581": check_batch581,
    "own_prices": check_own_prices_box,
    "listed": check_listed_box,
    "stocks": check_stocks,
    "batch473": check_batch473,
    "batch141": check_batch141,
    "batch142": check_batch142,
    "batch501": check_batch501,
    "batch514": check_batch514,
    "batch516": check_batch516,
    "batch541": check_batch541,
    "batch545": check_batch545,
    "batch545b": check_batch545b,
    "batch543": check_batch543,
    "batch546": check_batch546,
    "batch5415": check_batch5415,
    "batch5417": check_batch5417,
    "batch5437": check_batch5437,
    "batch5455": check_batch5455,
    "batch5441": check_batch5441,
    "batch5447": check_batch5447,
    "select_blocks": check_select_blocks,
    "clear_all": check_clear_all,
    "equities": check_equities,
    "companies": check_companies,
    "private": check_private,
    "metals": check_metals,
    "commodities": check_commodities,
    "real_fx": check_real_fx,
    "china": check_china,
    "mexico": check_mexico,
    "south_africa": check_south_africa,
    "brazil": check_brazil,
    "switzerland": check_switzerland,
    "sweden": check_sweden,
    "new_zealand": check_new_zealand,
    "iceland": check_iceland,
    "european_union": check_european_union,
    "central_europe": check_central_europe,
    "settings": check_settings,
}


def check_window(groups: list[str]) -> bool:
    """Run the window's groups of checks; True if all passed. A group that raises is a FAIL, and the rest still run."""
    results: list[bool] = []

    def check(label: str, condition: bool, detail: object = "") -> None:
        results.append(bool(condition))
        shown = f"  [{detail}]" if not condition or detail else ""
        print(f"{'ok  ' if condition else 'FAIL'} {label}{shown}", flush=True)

    for name in groups:
        group = WINDOW_CHECKS[name]
        print(f"-- {name}: {group.__doc__.splitlines()[0]}", flush=True)
        began = time.monotonic()
        try:
            group(check)
        except Exception as exc:  # the group stops; its failure is counted and shown
            check(f"{name} ran to its end", False, f"{type(exc).__name__}: {exc}")
        print(f"   ({time.monotonic() - began:.0f} s)")
    print(f"[gui] window: {sum(results)} of {len(results)} checks passed; at most {windows_handles(peak=True):,} of Windows' handles at once")
    return all(results)


# The groups that need the screen to themselves, left out of a --part and run after the parts, alone (tools/run_checks.py):
# a notch of the wheel goes to the window under the pointer, which was another part's (2026-12-22), and the wait line's
# place is read while the window is narrowed; a key goes to the window that has the keyboard (2026-12-28).
ALONE = ("wheel", "batch35", "tab_keys")
# What each slow group took in a full run (2026-12-23, seconds; any other, and a chart case, about the last two), by which
# ``--part`` shares them out: shared by their order, two parts took 40 minutes and the others 21 to 30.
GROUP_SECONDS = {
    "batch514": 1100, "batch516": 1088, "batch545": 344, "levels": 301, "batch31": 286, "limits": 244, "batch38": 204, "batch512": 168,
    "remember": 157, "tabs": 154, "batch293": 138, "batch281": 125, "batch543": 99, "batch134": 95, "auto_refresh": 91, "batch133": 91,
    "batch135": 88, "greyed": 85, "batch37": 80, "reset": 78, "batch30": 78, "batch291": 77, "typing": 74, "batch142": 74,
    "batch545b": 71, "view": 70, "batch262": 68, "batch541": 65, "batch263": 61, "wrong_fields": 60, "batch5437": 60,
}
_OTHER_GROUP_SECONDS, _CHART_CASE_SECONDS = 46, 34


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", choices=("charts", "window"), help="run one part only")
    parser.add_argument("--cases", help=f"comma-separated regression cases for the charts part (default: {','.join(CHART_CASES)})")
    parser.add_argument("--group", help=f"comma-separated groups for the window part (default: all, {','.join(WINDOW_CHECKS)})")
    parser.add_argument("--part", help="I/N: the chart cases and the groups shared by their time, for N runs side by side (54.33); "
                        f"without {' and '.join(ALONE)}, which need the screen to themselves")
    parser.add_argument("--cache", type=Path, help="download cache folder (default out/download_cache, or out/synthetic_cache)")
    parser.add_argument(
        "--synthetic", action="store_true", help="made-up data in each source's format, no network (tools/synthetic_sources.py)"
    )
    parser.add_argument("--verbose", action="store_true", help="show the command line's own output")
    parser.add_argument("--list", action="store_true", help="list the chart cases and the window's groups, and exit")
    parser.add_argument("--place", help="the windows' top left as +X+Y, X and Y may be negative (default +40+40; on Buddug +988+-3800)")
    parser.add_argument("--keep", action="store_true", help="keep this run's temporary folders if a check fails (removed otherwise)")
    args = parser.parse_args(argv)
    temp_folders.begin(args.keep)
    if args.place:
        match = PLACE_PATTERN.fullmatch(args.place)
        if not match:
            parser.error(f"--place {args.place}: give it as +X+Y, e.g. +988+-3800")
        global PLACE, SIZE
        PLACE = (int(match[1]), int(match[2]))
        SIZE = placed(SIZE.split("+", 1)[0])
    cases = tuple(args.cases.split(",")) if args.cases else CHART_CASES
    groups = args.group.split(",") if args.group else list(WINDOW_CHECKS)
    unknown = [name for name in cases if name not in CASES] + [name for name in groups if name not in WINDOW_CHECKS]
    if unknown:
        parser.error(f"unknown case or group: {', '.join(unknown)}")
    if args.part:
        groups = [name for name in groups if name not in ALONE]
    # Both kinds together, since a part runs both: each chart case, then each group.
    every = [("case", name) for name in cases] + [("group", name) for name in groups]
    every = side_by_side.part_by_time(
        every, args.part, lambda one: _CHART_CASE_SECONDS if one[0] == "case" else GROUP_SECONDS.get(one[1], _OTHER_GROUP_SECONDS))
    cases, groups = tuple(name for kind, name in every if kind == "case"), [name for kind, name in every if kind == "group"]
    if args.list:
        for name in cases:
            print(f"{name:14} {' '.join(CASES[name])}")
        for name in groups:
            print(f"{name:14} {WINDOW_CHECKS[name].__doc__.splitlines()[0]}")
        return 0

    if args.synthetic:
        print("[gui] SYNTHETIC data (tools/synthetic_sources.py): proves code paths, not the data")
        synthetic_sources.install_synthetic_cache(http, (args.cache or ROOT / "out" / "synthetic_cache").resolve())
    else:
        install_disk_cache(http, (args.cache or ROOT / "out" / "download_cache").resolve())
    # As run_gui does before its window: Windows then reports the screen in real pixels.
    gui._enable_windows_dpi_awareness()
    passed = True
    try:
        if args.only in (None, "charts"):
            print(f"[gui] charts: the window's drawing against the command line's, {len(cases)} case(s)")
            same = check_charts(cases, ROOT / "out" / "verify_gui", verbose=args.verbose)
            print("[gui] charts: ALL IDENTICAL" if same else "[gui] charts: SOME DIFFER")
            passed &= same
        if args.only in (None, "window"):
            print(f"[gui] window: {len(groups)} group(s)")
            passed &= check_window(groups)
    except BaseException:
        passed = False
        raise
    finally:
        temp_folders.end(failed=not passed)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
