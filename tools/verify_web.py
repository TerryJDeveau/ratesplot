#!/usr/bin/env python3
"""Check the web page (``ratesplot/web.py``): its charts against the command line's, and how it behaves.

Two parts, both run by default:

* ``charts``: for a few regression cases, the page's own drawing is hashed
  against the command line's. The page reads the case as it reads its
  address (``cli.sort_tokens``, then ``frontend.starting_choices``) and turns
  its controls' choices into a config (``web._config_for``), which must draw
  what the command line's does (``options.drawn_config`` for each nation); then it draws with ``web._draw``. The command line
  renders the same case through ``tools/verify_charts.run`` into
  ``out/verify_web/NAME/``. Each chart is IDENTICAL or DIFFER: on the same
  machine the page must draw, byte for byte, what the command line and the
  window draw.
* ``page``: Streamlit's ``AppTest`` runs ``streamlit_app.py`` headless in this
  process and drives it as a visitor would: a chart in the address, the rules
  between controls, a bad field, Reset, a bad address, the date buttons with
  Back and Unzoom, the calendars, the size boxes and their aspect lock. Each
  check prints ``ok`` or ``FAIL``.

A drag on a chart is not tested here: AppTest runs no JavaScript, so the chart
component never sends a box. The rule a box goes through,
``frontend.zoom_updates``, is the window's own; test a drag in a browser. So
is the hover read-out (batch 11.2): here, the data the chart component gets
after its PNG, unpacked as the page's script unpacks them, against the lines
the window reads (``hover.chart_lines``); its rules are the window's
(``tools/verify_gui.py``, group ``hover``); look at it in a browser. The
tabs' rows are read in one: the group ``tab_rows`` shows Streamlit's tabs
alone, with the page's style and script, in the Chrome installed, which
Playwright drives (``pip install playwright``; no other group needs either).

Downloads come from the regression tool's disk cache (``--cache``, default
``out/download_cache``, shared with ``tools/regress_charts.py``), and the
charts part pins ``--e:2026-09-01`` as that tool does. Several page checks
draw the default charts, which end today: their intraday quotes are fetched
live, so the page part needs the network.

Usage (from the project root)::

    python tools/verify_web.py                 # both parts (a few minutes once the cache is warm)
    python tools/verify_web.py --only charts   # or --only page
    python tools/verify_web.py --list          # the chart cases
    python tools/verify_web.py --synthetic     # made-up data, no network (tools/synthetic_sources.py)

Exit code 1 on any DIFFER or FAIL.
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import datetime
import hashlib
import io
import json
import logging
import math
import re
import socket
import struct
import subprocess
import sys
import tempfile
import time
import types
import threading
import urllib.parse
import zlib
from dataclasses import replace
from pathlib import Path
from typing import Callable

# The page's buttons are labelled "◀ Back" and "Later ▶"; a console or pipe
# in the Windows code page cannot encode them. Escape what it cannot show
# rather than fail. (Before ratesplot is imported: its output router writes
# through the stream that is sys.stdout now.)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="backslashreplace")

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import verify_charts  # noqa: E402  (first: it sets the Agg backend before pyplot is imported)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit.testing.v1.app_test as app_test_module  # noqa: E402
from matplotlib.legend import Legend  # noqa: E402
from PIL import Image  # noqa: E402
import side_by_side  # noqa: E402
import synthetic_sources  # noqa: E402
from regress_charts import CASES, PINNED_END, install_disk_cache  # noqa: E402
from streamlit.runtime.media_file_manager import MediaFileManager  # noqa: E402
from streamlit.runtime.memory_media_file_storage import MemoryMediaFileStorage  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

import ratesplot  # noqa: E402
from ratesplot import announced, banxico_data, cli, export, frontend, hover, http, options, plotting, rates, web  # noqa: E402
from ratesplot.cli import sort_tokens  # noqa: E402
from ratesplot.compare import CHARTS  # noqa: E402
from ratesplot.config import COMMODITY_KEYS, COMPARE_KEY, NATIONS, PRICED_KEYS, TRUE_NATIONS, WEB_PAGE_ADDRESS, PlotConfig  # noqa: E402
from ratesplot.frontend import move_dates_updates, starting_choices  # noqa: E402
from ratesplot.version import version_text  # noqa: E402
from ratesplot.options import command_line_tokens, config_from_choices, drawn_config  # noqa: E402

# AppTest touches Streamlit's state before each page's first run, outside any
# script run, and Streamlit logs "missing ScriptRunContext! This warning can be
# ignored when running in bare mode" each time, which it is here. A filter,
# not a level: Streamlit resets its loggers' levels when a page runs.
logging.getLogger("streamlit.runtime.scriptrunner_utils.script_run_context").addFilter(
    lambda record: "missing ScriptRunContext" not in record.getMessage()
)

APP = str(ROOT / "streamlit_app.py")
TIMEOUT_SECONDS = 3600  # per AppTest run: a drawing whose downloads are not cached yet takes about 15 s; every nation's at
# once, twelve other jobs running, passed 180 s with twenty-six (11.1's run, 2026-12-27), 420 s with thirty (11.3's) and
# 1,200 s with another project's checks beside them (12.0's, 2026-12-29): the limit is for a drawing that never ends


class _KeptMediaStorage(MemoryMediaFileStorage):
    """AppTest's store of a run's files (the download buttons' data), kept for reading after the run.

    AppTest makes a new store for each run and drops the runtime that holds
    it when the run ends, so a download button's file could not be read
    afterwards (Streamlit 1.64): each new store is remembered here instead.
    """

    last: MemoryMediaFileStorage | None = None

    def __init__(self, media_endpoint: str) -> None:
        super().__init__(media_endpoint)
        _KeptMediaStorage.last = self


app_test_module.MemoryMediaFileStorage = _KeptMediaStorage


class _KeptMediaFileManager(MediaFileManager):
    """AppTest's manager of a run's files, kept as its store is: it holds the downloads made only on a click (batch 11.1)."""

    last: MediaFileManager | None = None

    def __init__(self, storage) -> None:
        super().__init__(storage)
        _KeptMediaFileManager.last = self


app_test_module.MediaFileManager = _KeptMediaFileManager

# Regression cases drawn both ways: the defaults, each measure, levels, -l,
# --reg with and without a tolerance, the history to 1867, a small canvas.
CHART_CASES = (
    "default", "c2015", "u_reg_r", "c_lv_r", "c_l_lv", "u_reg_tol3", "c_reg1867", "c_p", "c1100",
    # Batch 1 (2026-10-06): --no-yields read from the address, and the yield axis's other curves.
    "u_noy", "all_rates",
    # Batch 2: values for one nation's chart.
    "nat_limits", "nat_terms",
    # Batch 3: the UK, alone with its curves, with its own values, and all three nations.
    "uk_rates", "uk_nat", "all3",
    # Batch 4: Germany, alone with its curves, with its own values, and all four nations.
    "de_rates", "de_nat", "all4",
    # Batch 9.1: both policy terms on every nation's chart, the U.S. target range a band.
    "policy_both",
    # Batch 10.4: the UK's net debt alone. Batch 10.5: each nation's own levels.
    "uk_net_only", "nat_levels",
    # Batch 18.3: Top and Bottom in U.S. dollars on all four charts.
    "nat_fx",
    # Batch 30: the master currency, on all four charts, and with levels and end labels.
    "master_usd", "master_gbp_lv",
    # Batch 13.1: the inflation curve on all four charts, with its end labels.
    "inflation",
    # Batch 13.2: the amounts at constant prices, per person, on all four.
    "constant_pc",
    # Batch 13.4: the price index seasonally adjusted on all four, on its own axis, with --reg.
    "cpi_sa",
    # Batch 13.5: the population on the same axis on all four, with -l and --reg.
    "population",
    # Batch 13.3: the real yields beside a nominal one on all four, with end labels.
    "real_four",
    # Batch 23: the balance of payments, trade fitted by --reg; on all four beside GDP.
    "u_pay_trade_reg", "pay_all4",
    # Batch 23's second stage: Canada's and the UK's beside debt and GDP, with end labels.
    "c_uk_pay_mix",
    # Batch 23's third stage: Germany's monthly sums per person across unification.
    "de_pay_pc",
    # Batch 26: the comparison chart after the four nations', the policy rates with end labels.
    "cmp_pol_l",
    # Batch 14.1: the price index and the population together, each on an axis of its own, on all four, with -l and --reg.
    "cpi_pop_reg",
    # Batch 14.2: the exchange rates, two nations, each rate as quoted.
    "fx_two",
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

NATION_KEYS = tuple(nation.key for nation in TRUE_NATIONS)  # in drawing order, as the page's tabs
VIEW_BUTTONS = ("◀ Back", "Unzoom", "◀ Earlier", "Later ▶", "Zoom out")

Check = Callable[..., None]
# The four curves, drawn by default until the factory settings (batch 54.19), for a group on what acts on the amounts.
FOUR = "--gdp --debt --interest --yield"


# ---------------------------------------------------------------------------
# Part 1: the page's charts against the command line's
# ---------------------------------------------------------------------------


def sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def check_charts(cases: tuple[str, ...], outdir: Path, verbose: bool = False) -> bool:
    """Draw each case as the page does and as the command line does; True if every chart is identical."""
    all_same = True
    for name in cases:
        tokens = [PINNED_END, *CASES[name]]
        payloads, flags, unmatched, misspelled = sort_tokens(tokens)
        if unmatched or misspelled:
            print(f"{name:12} FAIL: the case does not parse ({unmatched + misspelled})")
            all_same = False
            continue
        # As the page does: the address laid over the defaults, then the controls' choices to a config.
        config = config_from_choices(payloads, flags)
        choices, _notes = starting_choices(config, payloads, flags, {})
        page_config, problems = web._config_for(choices)
        # Every nation drawn by default (as before batch 3), and any other the case draws: a
        # nation drawn only when asked for, and not asked for, keeps fields the page does not write.
        compared = [n.key for n in NATIONS if n.shown_by_default or getattr(config, n.show_field)]
        if page_config is None or any(drawn_config(page_config, k) != drawn_config(config, k) for k in compared):
            print(f"{name:12} FAIL: the page's config differs from the command line's ({problems})")
            all_same = False
            continue
        drawing = web._draw(page_config, tuple(command_line_tokens(*choices)))
        if drawing.error is not None or drawing.failed:
            print(f"{name:12} FAIL: the page's drawing failed: {drawing.error or drawing.failed}")
            all_same = False
            continue
        output = io.StringIO()
        with contextlib.nullcontext() if verbose else contextlib.redirect_stdout(output):
            written = verify_charts.run(outdir / name, tokens)
        keys = [key for key in (*NATION_KEYS, COMPARE_KEY) if key in drawing.pngs]  # the comparison chart last (batch 26)
        verdicts = []
        if len(keys) != len(written):
            verdicts.append(f"FAIL: the page drew {len(keys)} chart(s), the command line {len(written)}")
            all_same = False
        for key, path in zip(keys, written):
            same = sha256(drawing.pngs[key]) == sha256(path.read_bytes())
            verdicts.append(f"{key}:{'IDENTICAL' if same else 'DIFFER'}")
            all_same &= same
        print(f"{name:12} {' '.join(CASES[name]):28} {' '.join(verdicts)}  (page {drawing.seconds:.1f} s)")
        # The command line's warnings (data coverage, fallbacks), as tools/regress_charts.py echoes them.
        for line in output.getvalue().splitlines():
            if line.strip().startswith("Warning:") and "requested start" not in line:
                print(f"    {line.strip()}")
    return all_same


# ---------------------------------------------------------------------------
# Part 2: the page's behaviour, through Streamlit's AppTest
# ---------------------------------------------------------------------------


@contextlib.contextmanager
def topic_taken_away(name: str):
    """Option ``name`` with no topic for the while: a control with nothing more to say, now that every control names one (batch 29.3).

    ``Option`` is frozen, so its field is set past the dataclass's guard and
    put back after. The page's script reads the same ``options`` module, so
    a page run inside the block lays the control out with no More.
    """
    option = options.by_name(name)
    topic = option.topic
    object.__setattr__(option, "topic", "")
    try:
        yield
    finally:
        object.__setattr__(option, "topic", topic)


# Since 54.39 a page is laid out as soon as the tab in front has its chart, and
# its fragment, which a browser runs each second, runs the page again once the
# others are drawn (``web._others_tick``). AppTest has no browser, so each of
# its runs is followed here by those a browser would have asked for, until the
# drawing has ended. ``FOLLOWED`` False: the page as it is first laid out.
FOLLOWED = True
_run_once = AppTest._run


def _run_followed(self: AppTest, *args, **kwargs) -> AppTest:
    ran = _run_once(self, *args, **kwargs)
    while FOLLOWED and not ran.exception and web._JOB in ran.session_state:
        if not ran.session_state[web._JOB].done.wait(TIMEOUT_SECONDS):
            raise RuntimeError(f"a drawing not ended after {TIMEOUT_SECONDS} s")
        ran = _run_once(self, self._tree.get_widget_states(), timeout=kwargs.get("timeout"))
    return ran


AppTest._run = _run_followed


@contextlib.contextmanager
def not_followed():
    """The page as each run lays it out, its other charts still being drawn."""
    global FOLLOWED
    FOLLOWED = False
    try:
        yield
    finally:
        FOLLOWED = True


def new_page(chart: str | None = None, heard: str | None = "") -> AppTest:
    """A fresh visitor's page, with ``chart`` in its address (None: no address), run once.

    ``heard``: the cookie's value as the page's script would send it (batch
    24.6, ``web._READER_JS``), encoded; "" for nothing remembered. AppTest runs
    no script, so it is given here; None gives none, and a page with no
    chart to draw waits for it.
    """
    at = AppTest.from_file(APP, default_timeout=TIMEOUT_SECONDS)
    if chart is not None:
        at.query_params["chart"] = chart
    if heard is not None:
        at.session_state["heard"] = heard
    at.run()
    return at


def flags(at: AppTest) -> dict[str, bool]:
    return {box.key.split(":", 1)[1]: box.value for box in at.checkbox if box.key and box.key.startswith("flag:")}


def chart_elements(at: AppTest) -> list:
    """The page's chart components (a ``bidi_component`` to AppTest, as the settings' cookie writer is, batch 24.6)."""
    return [element for element in at.get("bidi_component") if "-chart:" in element.proto.id]


def charts_shown(at: AppTest) -> int:
    """The charts shown: each is the page's chart component."""
    return len(chart_elements(at))


def memory(at: AppTest) -> dict | None:
    """What the page's cookie writer was given in its last run (batch 24.6): its cookie's name, line and seconds; None if not laid out."""
    found = [element for element in at.get("bidi_component") if element.proto.id.endswith("-memory")]
    return json.loads(found[0].proto.json) if found else None


def line_given(at: AppTest) -> str | None:
    """The line the cookie writer was given in the page's last run, its parts together (batch 55.3); None if it was given none, or not laid out."""
    parts = (memory(at) or {}).get("parts")
    if parts is None or parts["choices"]["text"] is None:
        return None
    return " ".join(parts[part]["text"] for part in ("choices", "settings") if parts[part]["text"])


def keeps(at: AppTest) -> tuple[bool, ...]:
    """Which parts the cookie writer was told to keep as the visit ends: the settings, the other choices, the settings' box, the other's (batch 55.3)."""
    parts = memory(at)["parts"]
    return tuple(parts[part]["keep"] for part in ("settings", "choices", "settingsBox", "choicesBox"))


def set_boxes(at: AppTest, ticked: bool) -> None:
    """Both "Remember my" boxes ticked or unticked, and the page run."""
    for key in web._REMEMBER:
        box = at.checkbox(key=key)
        box.check() if ticked else box.uncheck()
    at.run()


def boxes_of(at: AppTest) -> tuple[bool, bool]:
    """The two "Remember my" boxes: "settings", "other choices"."""
    return tuple(at.checkbox(key=key).value for key in web._REMEMBER)


def reader_asked(at: AppTest) -> bool:
    """True if the page's last run laid out its cookie reader (batch 24.6), waiting for the browser's answer."""
    return any(element.proto.id.endswith("-reader") for element in at.get("bidi_component"))


def sidebar_keeper(at: AppTest) -> dict | None:
    """What the sidebar width's keeper was given in the page's last run (batch 31.1); None if not laid out."""
    found = [element for element in at.get("bidi_component") if element.proto.id.endswith("-sidebar_width")]
    return json.loads(found[0].proto.json) if found else None


def button(at: AppTest, label: str):
    return next(b for b in at.button if b.label == label)


def downloaded(at: AppTest, label: str) -> tuple[str, str, bytes]:
    """The file a download button gives, from the page's last run: (file name, type, bytes)."""
    found = next(b for b in at.get("download_button") if b.proto.label == label)
    file = _KeptMediaStorage.last.get_file(found.proto.url.rsplit("/", 1)[1])
    return file.filename, file.mimetype, file.content


def clicked_download(at: AppTest, key: str) -> tuple[str, str, bytes]:
    """The file a download button made on the click gives (``key``: its widget key), from the page's last run.

    AppTest cannot click a download button; this does what Streamlit does
    on the click (``MediaFileManager.execute_deferred``: the page's callable
    run, its bytes stored under the button's file name and type).
    """
    found = next(b for b in at.get("download_button") if b.proto.id.endswith(f"-{key}"))
    url = _KeptMediaFileManager.last.execute_deferred(found.proto.deferred_file_id)
    file = _KeptMediaStorage.last.get_file(url.rsplit("/", 1)[1])
    return file.filename, file.mimetype, file.content


def as_saved(tokens: list[str], extension: str, code: str = "us") -> bytes:
    """The file --save writes for a command line in ``extension``'s format: the chart of the nation ``code``, or the workbook."""
    with tempfile.TemporaryDirectory(prefix="ratesplot_verify_web_") as name, contextlib.redirect_stdout(io.StringIO()):
        folder = Path(name)
        cli.main([*tokens, f"--save:{folder / f'a{extension}'}"])
        return (folder / (f"a{extension}" if extension == ".xlsx" else f"a_{code}{extension}")).read_bytes()


def enabled(at: AppTest) -> dict[str, bool]:
    return {b.label: not b.disabled for b in at.button if b.label in VIEW_BUTTONS}


def address(at: AppTest) -> str:
    """The chart's command line in the page's address (AppTest may hold a query value as a list)."""
    value = at.query_params.get("chart", "")
    return value[0] if isinstance(value, list) else value


def png_size_bytes(width: int, height: int) -> bytes:
    """A PNG header's width and height (bytes 16-24), for comparing with a drawn chart."""
    return width.to_bytes(4, "big") + height.to_bytes(4, "big")


def _is_date(placeholder: str) -> bool:
    """``YYYY-MM-DD``, any date (the automatic start's year follows config.DEFAULT_START_FLOOR)."""
    try:
        datetime.date.fromisoformat(placeholder)
    except ValueError:
        return False
    return True


def _is_number(placeholder: str, suffixes: str = "") -> bool:
    """A number as the zoom writes it, with one of ``suffixes`` allowed at its end ("2.85t", "176%")."""
    try:
        float(placeholder.rstrip(suffixes) if suffixes else placeholder)
    except ValueError:
        return False
    return True


def check_address_and_rules(check: Check) -> None:
    """A chart in the address; the rules between controls; a bad field; levels and tolerance; Reset."""
    at = new_page(f"-c {FOUR} -r --reg --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    f = flags(at)
    check("address: Canada only, -r, --reg", f["cdn"] and not f["us"] and f["relative"] and f["regression"], f)
    check("GDP box disabled under -r", at.checkbox(key="flag:gdp").disabled)
    check("tolerance field enabled with --reg", not at.text_input(key="value:regression-tolerance").disabled)
    check("one chart drawn", charts_shown(at) == 1, charts_shown(at))
    check("address kept", address(at) == f"--C {FOUR} --relative --regression --end:2026-09-01", address(at))
    code = [c.value for c in at.code]
    check("command line shown", any(v.startswith(f"python ratesplot.py --C {FOUR} --relative") for v in code), code[:1])
    # Blank fields show the value in effect in grey (Terry, 2026-10-08, decision 18).
    placeholder = at.text_input(key="value:start").placeholder
    check("start placeholder: the date found", _is_date(placeholder), placeholder)
    placeholder = at.text_input(key="value:end").placeholder
    check("end placeholder: the date drawn to", placeholder == "2026-09-01", placeholder)
    placeholder = at.text_input(key="value:regression-tolerance").placeholder
    check("tolerance placeholder: the default (54.43)", placeholder == "auto", placeholder)
    limits = {name: at.text_input(key=f"value:cdn:{name}").placeholder for name in ("min", "max", "top", "bottom")}
    check(
        "Canada's limits as drawn (yields in percent, -r in % of GDP)",
        all(_is_number(limits[name]) for name in ("min", "max"))
        and all(limits[name].endswith("%") and _is_number(limits[name], "%") for name in ("top", "bottom"))
        and float(limits["min"]) < float(limits["max"])
        and float(limits["bottom"].rstrip("%")) < float(limits["top"].rstrip("%")),
        limits,
    )
    # An unticked nation's section is not laid out (batch 28.1); before, its
    # fields showed "automatic", having no chart of their own.
    shown = {widget.key for widget in at.text_input}
    check("an unticked nation's section not shown", "value:us:max" not in shown and "value:cdn:max" in shown)

    # One measure at a time; changing it clears Top and Bottom.
    at.text_input(key="value:cdn:top").input("200%")
    at.run()
    at.checkbox(key="flag:per-capita").check()
    at.run()
    f = flags(at)
    check("ticking -p unticks -r", f["per-capita"] and not f["relative"], f)
    top = at.text_input(key="value:cdn:top").value
    check("Top cleared by the measure change", top == "", top)
    check("address follows", address(at) == f"--C {FOUR} --per-capita --regression --end:2026-09-01", address(at))
    # Batch 13.2: constant prices combine with -p, and -r unticks both.
    at.checkbox(key="flag:constant").check()
    at.run()
    f = flags(at)
    check("ticking constant prices keeps -p", f["constant"] and f["per-capita"] and not f["relative"], f)
    check("address has --constant", "--constant" in address(at).split(), address(at))
    at.checkbox(key="flag:relative").check()
    at.run()
    f = flags(at)
    check("ticking -r unticks -p and constant prices", f["relative"] and not f["per-capita"] and not f["constant"], f)
    at.checkbox(key="flag:per-capita").check()
    at.run()
    f = flags(at)
    check("ticking -p unticks -r, constant prices left off", f["per-capita"] and not f["relative"] and not f["constant"], f)

    # The last country cannot be unticked.
    at.checkbox(key="flag:cdn").uncheck()
    at.run()
    check("Canada ticked again", flags(at)["cdn"])
    check("notice shown", any("At least one country" in i.value for i in at.info), [i.value for i in at.info])

    # A bad field: not drawn, the previous chart stays, the address is not changed.
    at.text_input(key="value:start").input("20x5")
    at.run()
    check("error for a bad start", any("Not drawn" in e.value for e in at.error), [e.value for e in at.error])
    check("previous chart still shown", charts_shown(at) == 1)
    check("address unchanged", address(at) == f"--C {FOUR} --per-capita --regression --end:2026-09-01", address(at))
    at.text_input(key="value:start").input("2001")
    at.run()
    check(
        "drawn again from 2001",
        not at.error and address(at) == f"--C {FOUR} --per-capita --regression --start:2001 --end:2026-09-01",
        (address(at), [e.value for e in at.error]),
    )

    # The level boxes (Canada's own since batch 10.5) and the tolerance.
    at.checkbox(key="level:cdn:f").check()
    at.checkbox(key="level:cdn:p").check()
    at.text_input(key="value:regression-tolerance").input("3")
    at.run()
    check("levels and tolerance in the address", "--cdn:debt:fp" in address(at) and "--reg:3" in address(at), address(at))
    at.checkbox(key="flag:regression").uncheck()
    at.run()
    check(
        "tolerance greyed and left out when --reg is off",
        at.text_input(key="value:regression-tolerance").disabled and "reg" not in address(at),
        address(at),
    )

    # Refresh (Terry, 2026-10-08: one button, not Redraw and Reload data) draws the same choices again.
    labels = [b.label for b in at.button]
    check("a Refresh button, no Redraw", "Refresh" in labels and "Redraw" not in labels, labels)
    finished = at.session_state["drawing"].finished
    button(at, "Refresh").click()
    at.run()
    check("Refresh draws again", at.session_state["drawing"].finished != finished)

    # Reset: the defaults, but the nation boxes as they were (batch 17.5).
    button(at, "Reset").click()
    at.run()
    f = flags(at)
    check("reset: Canada still alone, no measure", f["cdn"] and not f["us"] and not f["relative"] and not f["per-capita"], f)
    ticked = [name for name in ("gdp", "debt", "interest", "yield", "policy", "inflation", "mortgages", "spreads", "payments", "label") if f[name]]
    check("reset: the factory settings' series, the line labels (batch 54.19)", ticked == ["yield", "policy", "inflation", "mortgages", "label"]
          and address(at) == "--C", (ticked, address(at)))
    check("reset: one chart", charts_shown(at) == 1, charts_shown(at))


def check_bad_addresses(check: Check) -> None:
    """An address the program cannot read: reported, and the defaults drawn."""
    bad = new_page("pizza -r:1 --e:2026-09-01")
    warnings = [w.value for w in bad.warning]
    check("bad address reported", any("pizza: not an option" in w and "takes no value" in w for w in warnings), warnings)
    check("defaults drawn: Canada, the U.S. and the UK (54.19)", charts_shown(bad) == 3, charts_shown(bad))
    # Contradictory options (-r with -p): reported by config_from_choices.
    both = new_page("-r -p --e:2026-09-01")
    check("-r -p reported", bool(both.warning), [w.value for w in both.warning])


def check_page_work(check: Check) -> None:
    """12.1: a click lays the page out without working out every nation's lists again and again: in 12.0 some 13,500 times, and with each nation more."""
    at = new_page("--na:ca,us -s:2015 --e:2026-09-01")
    real, asked = web.choice_rows, []

    def counted(option, *args, **named):
        asked.append(option.name)
        return real(option, *args, **named)

    web.choice_rows = counted
    try:
        at.run()
    finally:
        web.choice_rows = real
    check("laid out again: the lists on the page worked out, not every nation's at every control", not at.exception and 0 < len(asked) < 200, len(asked))
    keys = {key for key, option, _nation in web._value_keys() if option.editor == "choices"}
    check("what is kept is what the tables say, list by list", all(
        list(web._values_offered(key)) == [value for _caption, boxes in real(option, "", nation) for value, _box in boxes]
        for key, option, nation in web._value_keys() if key in keys) and len(keys) > 300, len(keys))


def check_view_buttons(check: Check) -> None:
    """Back, Unzoom and the date buttons, on a pinned window; Reset undone by Back; Later off at today."""
    view = new_page("-c -s:2001 --e:2019")
    expected = {"◀ Back": False, "Unzoom": False, "◀ Earlier": True, "Later ▶": True, "Zoom out": True}
    check("view: nothing to undo; the dates can move", enabled(view) == expected, enabled(view))
    png = chart_elements(view)[0].proto.bytes
    check(
        "the chart component gets the PNG, 2048x1536",
        png[:8] == b"\x89PNG\r\n\x1a\n" and png[16:24] == png_size_bytes(2048, 1536),
        len(png),
    )

    def expect(start: str, end: str, **move: float) -> tuple[str, str, str]:
        """The address a date move should give (by ``frontend.move_dates_updates``), and the new start and end."""
        u = move_dates_updates(pd.Timestamp(start), pd.Timestamp(end), **move)
        return f"--C --start:{u['start']}" + (f" --end:{u['end']}" if u["end"] else ""), u["start"], u["end"]

    e1, s1, n1 = expect("2001-01-01", "2019-01-01", shift=-0.5)
    button(view, "◀ Earlier").click()
    view.run()
    check("Earlier: half a window back", address(view) == e1, (address(view), e1))
    check("Back and Unzoom now possible", enabled(view)["◀ Back"] and enabled(view)["Unzoom"], enabled(view))
    e2, _s2, _n2 = expect(s1, n1, scale=2.0)
    button(view, "Zoom out").click()
    view.run()
    check("Zoom out: twice the span", address(view) == e2, (address(view), e2))
    button(view, "◀ Back").click()
    view.run()
    check("Back: one step", address(view) == e1, address(view))
    e3, s3, n3 = expect(s1, n1, shift=0.5)
    button(view, "Later ▶").click()
    view.run()
    check("Later: half a window on", address(view) == e3, (address(view), e3))
    button(view, "Unzoom").click()
    view.run()
    # Earlier then Later came back to the same dates, so the fields as first
    # typed are the same chart: nothing is redrawn and the address keeps e3.
    fields = (view.text_input(key="value:start").value, view.text_input(key="value:end").value)
    check(
        "Unzoom: the fields as first typed; Unzoom greyed, Back possible",
        fields == ("2001", "2019") and not enabled(view)["Unzoom"] and enabled(view)["◀ Back"],
        (fields, enabled(view)),
    )
    # Unzoom is one more step (Terry, 2026-10-08: Back after Unzoom did nothing).
    button(view, "◀ Back").click()
    view.run()
    fields = (view.text_input(key="value:start").value, view.text_input(key="value:end").value)
    check("Back after Unzoom: the view before it", fields == (s3, n3) and enabled(view)["Unzoom"], (fields, enabled(view)))
    button(view, "Reset").click()
    view.run()
    # The defaults for the nations ticked: Canada alone stays (batch 17.5).
    check("Reset draws the defaults, Canada's alone", address(view) == "--C" and charts_shown(view) == 1, address(view))
    button(view, "◀ Back").click()
    view.run()
    check("Back undoes Reset", address(view) == e3, (address(view), e3))
    today = new_page()
    check("at today, Later is off", not enabled(today)["Later ▶"] and enabled(today)["◀ Earlier"], enabled(today))


def check_calendars(check: Check) -> None:
    """The calendar beside a date field: it opens at the field's date and writes a picked day into it."""
    cal = new_page("-c -s:2001-03 --e:2026-09-01")
    opened = cal.date_input(key="calendar:start").value
    check("calendar opens at the field's date", opened == datetime.date(2001, 3, 1), opened)
    cal.date_input(key="calendar:start").set_value(datetime.date(2005, 6, 15))
    cal.run()
    check(
        "a picked day is written in the field",
        cal.text_input(key="value:start").value == "2005-06-15" and "--start:2005-06-15" in address(cal),
        address(cal),
    )
    cal.button(key="blank:start").click()
    cal.run()
    check("Blank empties the field", cal.text_input(key="value:start").value == "" and "--start" not in address(cal), address(cal))
    # Before the calendar's first day (config.EARLIEST_DATE, 1600 since batch 28.3; 1680 before).
    cal.text_input(key="value:start").input("1599")
    cal.run()
    check(
        "a date before the calendar's first day leaves it empty, no error",
        cal.date_input(key="calendar:start").value is None and not cal.exception,
        cal.date_input(key="calendar:start").value,
    )
    # After today (2026-10-28, batch 32): an End later than today shows a change already announced for a day in it.
    later = datetime.date.today() + datetime.timedelta(days=3)
    cal = new_page("-c --e:2026-09-01")  # a fresh page: the Start 1599 above, refused, holds back every change
    cal.text_input(key="value:end").input(f"{later:%Y-%m-%d}")
    cal.run()
    check("an End after today: the calendar opens at it, and reaches 2100-12-31",
          cal.date_input(key="calendar:end").value == later and web._CALENDAR_LAST == datetime.date(2100, 12, 31),
          (cal.date_input(key="calendar:end").value, web._CALENDAR_LAST))
    cal.date_input(key="calendar:end").set_value(later + datetime.timedelta(days=1))
    cal.run()
    check("a day after today picked in the calendar: written in the field",
          f"--end:{later + datetime.timedelta(days=1):%Y-%m-%d}" in address(cal) and not cal.exception, address(cal))


def check_size_boxes(check: Check) -> None:
    """Width and Height with the aspect-ratio lock: the WxH text stays the source of truth."""

    def boxes(at: AppTest) -> tuple[str, str]:
        return at.text_input(key="size:width").value, at.text_input(key="size:height").value

    size = new_page("-c -s:2015 --e:2026-09-01 -dim:1600x900")
    check(
        "boxes show the address's size; the lock is on",
        boxes(size) == ("1600", "900") and size.checkbox(key="size:lock").value,
        boxes(size),
    )
    size.text_input(key="size:width").input("2400")
    size.run()
    check(
        "locked: width 2400 gives height 1350, drawn",
        boxes(size) == ("2400", "1350")
        and "--dimensions:2400x1350" in address(size)
        and chart_elements(size)[0].proto.bytes[16:24] == png_size_bytes(2400, 1350),
        (boxes(size), address(size)),
    )
    size.text_input(key="size:height").input("1000")
    size.run()
    check("locked: height 1000 gives width 1778 (the loaded 16:9, no drift)", boxes(size) == ("1778", "1000"), boxes(size))
    size.checkbox(key="size:lock").uncheck()
    size.run()
    size.text_input(key="size:width").input("2000")
    size.run()
    check(
        "unlocked: the height stays",
        boxes(size) == ("2000", "1000") and "--dimensions:2000x1000" in address(size),
        (boxes(size), address(size)),
    )
    size.checkbox(key="size:lock").check()
    size.run()
    size.text_input(key="size:height").input("900")
    size.run()
    check("locked again: the shape of when it was ticked (2:1)", boxes(size) == ("1800", "900"), boxes(size))
    size.checkbox(key="size:lock").uncheck()
    size.run()
    button(size, "Reset").click()
    size.run()
    check(
        "Reset: the default size in the boxes, the lock ticked again (Terry, 2026-10-12)",
        boxes(size) == ("2048", "1536") and "dimensions" not in address(size) and size.checkbox(key="size:lock").value,
        (boxes(size), address(size)),
    )
    button(size, "◀ Back").click()
    size.run()
    check(
        "Back: the boxes follow, and the lock as it was",
        boxes(size) == ("1800", "900")
        and "--dimensions:1800x900" in address(size)
        and not size.checkbox(key="size:lock").value,
        (boxes(size), address(size)),
    )
    one = new_page("-c -s:2015 --e:2026-09-01 -dim:1100")
    check(
        "one dimension: the implied 4:3 shown, the address as given",
        boxes(one) == ("1100", "825") and "--dimensions:1100" in address(one) and "1100x" not in address(one),
        (boxes(one), address(one)),
    )
    one.text_input(key="size:width").input("12a")
    one.run()
    check("a bad box: reported, not drawn", any("Size" in e.value for e in one.error), [e.value for e in one.error])


def check_choice_boxes(check: Check) -> None:
    """The tick boxes of the list options (yield terms, mortgage terms, spreads): the text stays the source of truth."""

    def ticked(at: AppTest, name: str) -> list[str]:
        prefix = f"choice:{name}:"
        return [box.key[len(prefix):] for box in at.checkbox if box.key and box.key.startswith(prefix) and box.value]

    page = new_page("--gdp --debt --interest --yield -u --e:2026-09-01 --y:1m,3m,1,3,10,30,r30 --no-y:30 --mo:15 --sp:10-2,7-1m")
    check(
        "the address's lists ticked; a pair not offered gets its own box",
        ticked(page, "us:yields") == ["1m", "3m", "1y", "3y", "10y", "r30"]
        and ticked(page, "us:mortgage-terms") == ["15"]
        and ticked(page, "us:spread-pairs") == ["10y-2y", "7y-1m"],
        (ticked(page, "us:yields"), ticked(page, "us:mortgage-terms"), ticked(page, "us:spread-pairs")),
    )
    page.checkbox(key="choice:us:yields:7y").check()
    page.run()
    # Written for the U.S. alone since batch 9.3: Canada has a 7-year now, so
    # one list for both would add it to Canada's chart too.
    check("ticking 7y adds it to the address", "--us:yields:1m,3m,1y,3y,7y,10y,r30" in address(page), address(page))
    page.checkbox(key="choice:us:mortgage-terms:15").uncheck()
    page.run()
    check(
        "the last mortgage box cannot be unticked",
        ticked(page, "us:mortgage-terms") == ["15"] and any("untick “Mortgage rates”" in str(item.value) for item in list(page.info) + list(page.warning)),
        ticked(page, "us:mortgage-terms"),
    )
    # Batch 23: the balance of payments' pairs, one at a time: ticking one unticks the other.
    pay = new_page("-u --pay --e:2026-09-01")
    check("--pay: the current account ticked", ticked(pay, "payments-items") == ["current"], ticked(pay, "payments-items"))
    pay.checkbox(key="choice:payments-items:trade").check()
    pay.run()
    check("ticking trade unticks the current account, and the address says trade",
          not pay.exception and ticked(pay, "payments-items") == ["trade"] and ":trade" in address(pay),
          (ticked(pay, "payments-items"), address(pay)))
    pay.checkbox(key="choice:payments-items:trade").uncheck()
    pay.run()
    check("the last pair cannot be unticked", ticked(pay, "payments-items") == ["trade"], ticked(pay, "payments-items"))
    page.checkbox(key="flag:spreads").uncheck()
    page.run()
    check(
        "spread boxes greyed while --spreads is off, and left out of the address",
        page.checkbox(key="choice:us:spread-pairs:10y-2y").disabled and "--spreads" not in address(page),
        address(page),
    )


def check_nation_sections(check: Check) -> None:
    """Batch 2: each nation's own section: only its terms, its own limits, and the address they write."""
    page = new_page("--na:ca,us --gdp --debt --interest --e:2026-09-01 --us:max:9 --cdn:y:2,10 --mo")
    check("no exception", not page.exception, page.exception)
    keys = {box.key for box in page.checkbox if box.key}
    check(
        "Canada offers its terms (all but 20y since batch 9.3) and its mortgage terms only",
        "choice:cdn:yields:30y" in keys and "choice:cdn:yields:7y" in keys and "choice:cdn:yields:20y" not in keys
        and "choice:cdn:mortgage-terms:5" in keys and "choice:cdn:mortgage-terms:30" not in keys,
        sorted(key for key in keys if key.startswith("choice:cdn:")),
    )
    check(
        "the address's values in each nation's fields",
        page.text_input(key="value:us:max").value == "9" and page.text_input(key="value:cdn:max").value == ""
        and page.checkbox(key="choice:cdn:yields:2y").value and not page.checkbox(key="choice:cdn:yields:30y").value
        and page.checkbox(key="choice:us:yields:10y").value,
        (page.text_input(key="value:us:max").value, page.text_input(key="value:cdn:max").value),
    )
    check("address kept", address(page) == "--C --U --gdp --debt --interest --mortgages --cdn:yields:2y,10y --end:2026-09-01 --us:max:9", address(page))
    page.text_input(key="value:cdn:max").input("9")
    page.run()
    check("the same value for both is written once", "--max:9" in address(page) and "--us:max" not in address(page), address(page))
    page.text_input(key="value:cdn:min").input("x")
    page.run()
    # The label "Min" since batch 18.1, its "%" right of the field.
    check("a bad nation field: reported with its nation", any("Canada, Min:" in e.value for e in page.error), [e.value for e in page.error])


def check_uk(check: Check) -> None:
    """Batch 3: the UK's chart from the address; its section with its own terms and defaults; a second nation ticked."""
    page = new_page("--nations:gb --e:2026-09-01 --uk:max:9")
    check("no exception", not page.exception, page.exception)
    f = flags(page)
    uk_terms = ("1m", "3m", "1y", "2y", "3y", "5y", "7y", "10y", "20y", "30y")  # 50.4
    check("address: the UK only", f["uk"] and not f["cdn"] and not f["us"], f)
    check("one chart drawn", charts_shown(page) == 1, charts_shown(page))
    keys = {box.key for box in page.checkbox if box.key}
    check(
        "the UK offers its ten terms, no 6-month, and its mortgage terms only",
        {*(f"choice:uk:yields:{term}" for term in uk_terms), "choice:uk:mortgage-terms:2f", "choice:uk:mortgage-terms:svr"} <= keys
        and "choice:uk:yields:6m" not in keys and "choice:uk:mortgage-terms:5" not in keys,
        sorted(key for key in keys if key.startswith("choice:uk:")),
    )
    check(
        "its defaults ticked: the 10-year of its ten terms, the 2-year fixed of its five mortgage terms (54.19)",
        [term for term in uk_terms if page.checkbox(key=f"choice:uk:yields:{term}").value] == ["10y"]
        and [term for term in ("2f", "3f", "5f", "svr", "tracker") if page.checkbox(key=f"choice:uk:mortgage-terms:{term}").value] == ["2f"],
    )
    check("its value in its own field", page.text_input(key="value:uk:max").value == "9", page.text_input(key="value:uk:max").value)
    check("address kept", address(page) == "--nations:gb --end:2026-09-01 --uk:max:9", address(page))
    page.checkbox(key="flag:cdn").check()
    page.run()
    check("Canada ticked too: two charts", charts_shown(page) == 2, charts_shown(page))
    check("address names both by --nations", address(page) == "--nations:ca,gb --end:2026-09-01 --uk:max:9", address(page))


def check_de(check: Check) -> None:
    """Batch 4: Germany's chart from the address (by --nations:de); its section; its values written with --ger:, never --de:."""
    page = new_page("--gdp --debt --interest --yield --na:de --e:2026-09-01 --ger:max:6 --mo")
    check("no exception", not page.exception, page.exception)
    f = flags(page)
    check("address: Germany only", f["germany"] and not f["cdn"] and not f["us"] and not f["uk"], f)
    check("one chart drawn", charts_shown(page) == 1, charts_shown(page))
    keys = {box.key for box in page.checkbox if box.key}
    check(
        "Germany offers its eight terms (the 3-year since batch 50.2) and its mortgage bands only",
        {f"choice:de:yields:{term}" for term in ("1y", "2y", "3y", "5y", "7y", "10y", "20y", "30y")}
        | {"choice:de:mortgage-terms:1-5", "choice:de:mortgage-terms:over10"} <= keys
        and "choice:de:yields:3m" not in keys and "choice:de:mortgage-terms:5" not in keys,
        sorted(key for key in keys if key.startswith("choice:de:")),
    )
    check(
        "its defaults ticked: the 10-year, the band over 5 to 10 years (54.19)",
        [term for term in ("1y", "2y", "3y", "5y", "7y", "10y", "20y", "30y") if page.checkbox(key=f"choice:de:yields:{term}").value] == ["10y"]
        and [term for term in ("1-5", "5-10", "over10") if page.checkbox(key=f"choice:de:mortgage-terms:{term}").value] == ["5-10"],
    )
    check("its value in its own field", page.text_input(key="value:de:max").value == "6", page.text_input(key="value:de:max").value)
    check("address written with --ger:, not --de: (which is --debt:)",
          address(page) == "--nations:de --gdp --debt --interest --yield --mortgages --end:2026-09-01 --ger:max:6", address(page))
    page.checkbox(key="choice:de:mortgage-terms:1-5").check()
    page.checkbox(key="choice:de:mortgage-terms:over10").check()
    page.run()
    page.checkbox(key="choice:de:mortgage-terms:1-5").uncheck()
    page.run()
    tokens = address(page).split()
    drawn = drawn_config(config_from_choices(*sort_tokens(tokens)[:2]), "de").mortgage_terms
    check("all three bands ticked, one unticked: the address draws Germany's other two", drawn == ("5-10", "over10"), (address(page), drawn))
    page.checkbox(key="flag:uk").check()
    page.run()
    check("the UK ticked too: two charts", charts_shown(page) == 2, charts_shown(page))


def check_fr(check: Check) -> None:
    """9.14: France's section offers its eight daily terms (Webstat's), the 10-year alone ticked; a term ticked is written and drawn."""
    page = new_page("--gdp --debt --interest --yield --na:fr --e:2026-09-01")
    check("no exception", not page.exception, page.exception)
    check("one chart drawn", charts_shown(page) == 1, charts_shown(page))
    terms = ("1y", "2y", "3y", "5y", "7y", "10y", "20y", "30y")
    keys = {box.key for box in page.checkbox if box.key}
    offered = sorted(key for key in keys if key.startswith("choice:fr:yields:"))
    # Its yields less the target (batch 51.4 (b)) and less later inflation (51.6).
    made_up = ("t5", "t7", "t10", "t20", "t30", "i5", "i7", "i10", "i20", "i30")
    check("France offers its eight terms, t5 to t30 (51.4 (b)) and i5 to i30 (51.6)", offered == sorted(f"choice:fr:yields:{term}" for term in terms + made_up), offered)
    ticked = [term for term in terms if page.checkbox(key=f"choice:fr:yields:{term}").value]
    check("the 10-year alone ticked at the start (54.19)", ticked == ["10y"], ticked)
    page.checkbox(key="choice:fr:yields:2y").check()
    page.run()
    tokens = address(page).split()
    drawn = drawn_config(config_from_choices(*sort_tokens(tokens)[:2]), "fr").yield_terms
    check("the 2-year ticked: written in the address, drawn with the default",
          "yields:2y,10y" in address(page) and drawn == ("2y", "10y") and charts_shown(page) == 1,
          (address(page), drawn))


def check_es(check: Check) -> None:
    """51.3: Spain's section draws: its three daily terms, its own default spread 10y-3y once, its policy boxes; a spread ticked is drawn."""
    page = new_page("--yield --spreads --na:es --e:2026-09-01")
    check("no exception (the spread 10y-3y once: a key twice stopped the page)", not page.exception, page.exception)
    check("one chart drawn", charts_shown(page) == 1, charts_shown(page))
    keys = [box.key for box in page.checkbox if box.key]
    offered = sorted(key for key in keys if key.startswith("choice:es:yields:"))
    check("Spain offers its three terms, t5 and t10 (51.4 (b)), and i5 and i10 (51.6)",
          offered == sorted(f"choice:es:yields:{term}" for term in ("3y", "5y", "10y", "t5", "t10", "i5", "i10")), offered)
    ticked = [term for term in ("3y", "5y", "10y") if page.checkbox(key=f"choice:es:yields:{term}").value]
    check("the 10-year alone ticked at the start (54.19)", ticked == ["10y"], ticked)
    spreads = [key for key in keys if key.startswith("choice:es:spread-pairs:")]
    # Decision 227: 5y-3y a box of its own after them.
    check("its spreads 10y-3y, its own default, ticked, then 10y-5y and its own 5y-3y, each once",
          spreads == ["choice:es:spread-pairs:10y-3y", "choice:es:spread-pairs:10y-5y", "choice:es:spread-pairs:5y-3y"]
          and page.checkbox(key="choice:es:spread-pairs:10y-3y").value and not page.checkbox(key="choice:es:spread-pairs:10y-5y").value
          and not page.checkbox(key="choice:es:spread-pairs:5y-3y").value,
          spreads)
    check("its policy boxes drawn after them", "choice:es:policy-terms:market" in keys, sorted(key for key in keys if key.startswith("choice:es:policy")))
    page.checkbox(key="choice:es:spread-pairs:10y-5y").check()
    page.run()
    tokens = address(page).split()
    drawn = drawn_config(config_from_choices(*sort_tokens(tokens)[:2]), "es").spread_pairs
    check("10y-5y ticked: drawn with 10y-3y", not page.exception and set(drawn) == {("10y", "3y"), ("10y", "5y")} and charts_shown(page) == 1,
          (address(page), drawn))
    page.checkbox(key="choice:es:spread-pairs:5y-3y").check()
    page.run()
    tokens = address(page).split()
    drawn = drawn_config(config_from_choices(*sort_tokens(tokens)[:2]), "es").spread_pairs
    check("5y-3y ticked too (decision 227): the three drawn, in the boxes' order", not page.exception
          and drawn == (("10y", "3y"), ("10y", "5y"), ("5y", "3y")) and charts_shown(page) == 1, (address(page), drawn))


def check_none_lists(check: Check) -> None:
    """2026-10-07: a list that leaves a nation none of its terms: its boxes all unticked, the address kept, a warning logged."""

    def ticked(at: AppTest, name: str) -> list[str]:
        prefix = f"choice:{name}:"
        return [box.key[len(prefix):] for box in at.checkbox if box.key and box.key.startswith(prefix) and box.value]

    # Canada lacks only the 20-year since batch 9.3 (until then, -c --y:7,20).
    page = new_page("--gdp --debt --interest -c --y:20 --e:2026-09-01")
    check("no exception", not page.exception, page.exception)
    check("Canada's yield boxes all unticked (it has no 20y)", ticked(page, "cdn:yields") == [], ticked(page, "cdn:yields"))
    check("no box 'none'", "choice:cdn:yields:none" not in {box.key for box in page.checkbox}, "")
    check("address kept", address(page) == "--C --gdp --debt --interest --yields:20y --end:2026-09-01", address(page))
    check("one chart drawn", charts_shown(page) == 1, charts_shown(page))
    warned = [line.strip() for c in page.code for line in c.value.splitlines() if "Warning: no yield" in line]
    check("the warning in the log", any("on the Canadian chart" in line for line in warned), warned)
    page.checkbox(key="choice:cdn:yields:10y").check()
    page.run()
    drawn = drawn_config(config_from_choices(*sort_tokens(address(page).split())[:2]), "cdn").yield_terms
    check("10y ticked: the address draws Canada's 10-year", drawn == ("10y",), (address(page), drawn))
    own = new_page("--cdn:y:none --e:2026-09-01")
    check(
        "a nation's own none: its boxes unticked, the other's at its default, the address kept",
        ticked(own, "cdn:yields") == [] and ticked(own, "us:yields") == ["10y"]
        and address(own) == "--cdn:yields:none --end:2026-09-01",
        (ticked(own, "cdn:yields"), address(own)),
    )
    bad = new_page("--yields:none --e:2026-09-01")
    warnings = [w.value for w in bad.warning]
    check("a list of none for every chart reported, naming --no-yield", any("--no-yield" in w for w in warnings), warnings)


def check_greyed(check: Check) -> None:
    """Batch 5 (Terry, 2026-10-08): what has no curve to act on is greyed, its tick or text kept, and left out of the address."""

    def disabled(at: AppTest) -> set[str]:
        widgets = [*at.checkbox, *at.text_input]
        keys = {"flag:relative", "flag:per-capita", "flag:regression", "flag:gdp", "level:us:f", "value:regression-tolerance", "value:us:top"}
        return {w.key for w in widgets if w.key in keys and w.disabled}

    page = new_page("-u --yield --debt --reg:2 --d:fp --us:top:40t -s:2001 --e:2026-09-01")
    check("no exception", not page.exception, page.exception)
    check("debt drawn: nothing greyed", disabled(page) == set(), disabled(page))
    first = address(page)
    page.text_input(key="value:regression-tolerance").input("x")
    page.run()
    check("a bad tolerance stops the drawing", any("Not drawn" in e.value for e in page.error), [e.value for e in page.error])
    page.checkbox(key="flag:debt").uncheck()
    page.run()
    every = {"flag:relative", "flag:per-capita", "flag:regression", "level:us:f", "value:regression-tolerance", "value:us:top"}
    check("no right-axis curve: all greyed but GDP", disabled(page) == every, disabled(page))
    check("a bad text in a greyed field stops nothing", not page.error and charts_shown(page) == 1, [e.value for e in page.error])
    check("ticks and texts kept", flags(page)["regression"] and page.checkbox(key="level:us:f").value
          and page.text_input(key="value:us:top").value == "40t" and page.text_input(key="value:regression-tolerance").value == "x")
    check("left out of the address, --regression kept", address(page) == "--U --yield --regression --start:2001 --end:2026-09-01", address(page))
    page.checkbox(key="flag:gdp").check()
    page.run()
    check("GDP: -p, --reg, its tolerance and Top active; -r and the levels greyed",
          disabled(page) == {"flag:relative", "level:us:f"}, disabled(page))
    page.text_input(key="value:regression-tolerance").input("2")
    page.checkbox(key="flag:gdp").uncheck()
    page.checkbox(key="flag:debt").check()
    page.run()
    check("debt again: the chart as at first", address(page) == first, (address(page), first))
    rel = new_page("-u -r --gdp -s:2001 --e:2026-09-01")
    check(
        "-r with GDP only: -r greyed and ticked, GDP active (the tolerance greyed: --reg is off)",
        flags(rel)["relative"] and disabled(rel) == {"flag:relative", "level:us:f", "value:regression-tolerance"},
        (flags(rel)["relative"], disabled(rel)),
    )


def check_wrong_fields(check: Check) -> None:
    """Batch 6: a wrong field's label red; of crossed limits, the box changed last; the "Not drawn" line naming it."""

    def red(at: AppTest, key: str) -> bool:
        return at.text_input(key=key).label.startswith(":red[")

    def errors(at: AppTest) -> list[str]:
        return [e.value for e in at.error]

    page = new_page(f"{FOUR} --e:2026-09-01 -c --cdn:max:3")
    check("no exception", not page.exception, page.exception)
    page.text_input(key="value:cdn:min").input("5")
    page.run()
    check(
        "Min typed above Max: not drawn, the line names Canada's Min",
        any("Canada, Min: yield min (5.0) must be less than max (3.0)" in e for e in errors(page)), errors(page),
    )
    check("Min's label red, Max's not", red(page, "value:cdn:min") and not red(page, "value:cdn:max"),
          (page.text_input(key="value:cdn:min").label, page.text_input(key="value:cdn:max").label))
    check("Min keeps its text while red", page.text_input(key="value:cdn:min").value == "5", page.text_input(key="value:cdn:min").value)
    page.text_input(key="value:cdn:max").input("5")
    page.run()
    check("Max then typed equal: Max is the one red (changed last)", red(page, "value:cdn:max") and not red(page, "value:cdn:min"), errors(page))
    page.text_input(key="value:cdn:max").input("6")
    page.run()
    check(
        "Max fixed: drawn, no label red",
        not page.error and charts_shown(page) == 1 and not any(box.label.startswith(":red[") for box in page.text_input),
        errors(page),
    )
    page.text_input(key="value:start").input("2026-09-20")
    page.run()
    check("Start typed after End: Start red, End not", red(page, "value:start") and not red(page, "value:end"), errors(page))
    page.text_input(key="value:start").input("")
    # Canada's: the U.S. chart is not shown, and since batch 28.1 nor is its section.
    page.text_input(key="value:cdn:top").input("-5")
    page.run()
    check("a Top at or below zero: red by itself", red(page, "value:cdn:top") and any("Canada, Top" in e for e in errors(page)), errors(page))
    page.text_input(key="value:cdn:top").input("")
    page.checkbox(key="size:lock").uncheck()
    page.run()
    page.text_input(key="size:width").input("600")
    page.run()
    check(
        "the width alone too small (lock off): only Width red",
        red(page, "size:width") and not red(page, "size:height") and any("Size" in e for e in errors(page)),
        (page.text_input(key="size:width").label, page.text_input(key="size:height").label, errors(page)),
    )


def check_layout(check: Check) -> None:
    """Batch 7 (Terry, 2026-10-08 and 2026-10-12): the sidebar's blocks in the window's order; Max above Min."""
    at = new_page("--e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    titles = [header.value for header in at.subheader]
    # The comparison's block on its tab alone since batch 26.2 (``check_batch262``).
    wanted = [
        "Country selection", "Commodities", "Equities", "Companies", "Curve selection",  # the commodities' own since 56.1, the share indexes' since batch 57, the companies' since 14.0
        "Measure of debt, GDP, interest paid, and BOP", "General options",  # its own since 54.17
        "Rates on the yield axis", "Date window", "Final canvas size in pixels",
    ]
    check("the titled blocks in order", titles[: len(wanted)] == wanted, titles)
    order = [box.key.split(":", 1)[1] for box in at.checkbox if box.key and box.key.startswith("flag:")]
    wanted = [
        "relative", "per-capita", "constant", "regression", "yield", "spreads", "policy", "inflation", "mortgages", "label",
        "current", "auto-refresh",
        "projections", "hover",
    ]
    keys = [box.key for box in at.checkbox if box.key]
    # By level left the column for each nation's section in batch 10.5.
    check(
        "the measure under the curves, then the regression segments, the five rates, the line labels and the latest data",
        keys.index("flag:interest") < keys.index("flag:relative") and [name for name in order if name in wanted] == wanted
        and not any(key.startswith("level:") and key.count(":") == 1 for key in keys),
        order,
    )
    # The limits only: the prime margin's field sits with the mortgage boxes, above them (batch 9.4).
    fields = [
        field.key for field in at.text_input
        if field.key and field.key.startswith("value:cdn:") and not field.key.endswith(":prime-margin")
    ]
    check(
        "Canada's limits row by row: Max beside Top, then Min beside Bottom",
        fields == ["value:cdn:max", "value:cdn:top", "value:cdn:min", "value:cdn:bottom"],
        fields,
    )
    # 2026-10-13: at the sidebar's narrow default width each list box's own
    # "?" left no room for its text (Canada's terms showed only the "?").
    # "Seas. adj." (batch 13.4), a list with no label under its flag, has it
    # on its one box instead, as the window's ⓘ ends its row; so has the
    # balance of payments' pair (batch 23), on its row's last box, "trade";
    # so has the comparison chart's measure (batch 26), on its tab alone since
    # 26.2, on its first row of boxes' last, "30y" (``check_batch262``).
    helped = [box.key for box in at.checkbox if box.key and box.key.startswith("choice:") and box.help]
    check("a list's tick boxes carry no help of their own (it is on the list's label), but those under their flag with none: "
          "“trade” of the balance of payments' pair, “Seas. adj.”, the exchange rates' “Inflation adjusted” and “Each level's own prices (U.S.)”",
          helped == ["choice:payments-items:trade", "choice:cpi-adjustment:sa", "choice:fx-adjustment:real", "choice:constant-own:own"], helped[:5])


def check_batch262(check: Check) -> None:
    """Batch 26.2 (Terry, 2026-11-12, decision 147): the comparison's box under Country selection; its block, headed, on its tab alone; there, no curves or rates, their values kept."""
    at = new_page("--e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    keys = [box.key for box in at.checkbox if box.key]
    last_nation = [option.name for option in options.OPTIONS if option.group == "country" and option.fields[:1] and option.fields[0].startswith("show_")
                   and not option.panel][-1]  # the commodities stand in a block of their own, after it (56.1)
    check("“Compare the nations” with the nations, after the last of them", keys.index("flag:compare") == keys.index(f"flag:{last_nation}") + 1,
          (last_nation, keys[:8]))
    titles = [header.value for header in at.subheader]
    check("on a nation's tab, no comparison block", "Comparison chart" not in titles and "Curve selection" in titles, titles)
    at.checkbox(key="flag:debt").check()  # a curve's box, its value to be kept through the tab Compare
    at.run()
    at.checkbox(key="flag:compare").check()
    at.run()
    check("ticked: no exception, the tab Compare current once drawn", not at.exception and at.session_state["tab"] == "Compare",
          (at.exception, at.session_state["tab"]))
    titles = [header.value for header in at.subheader]
    check("on it, the comparison's block; the curves and the rates on the yield axis left out",
          "Comparison chart" in titles and "Curve selection" not in titles and "Rates on the yield axis" not in titles, titles)
    captions = [block.value for block in at.markdown]
    headings = ["Bond yields", "Real bond yields (inflation-linked)", "Other measures"]
    check("its three headings, in order", [caption for caption in captions if caption in headings] == headings, captions[:12])
    check("… in the text's own colour, none a grey caption (batch 50.1)", not any(block.value in headings for block in at.caption))
    labels = {box.key.rsplit(":", 1)[1]: box.label for box in at.checkbox if box.key and box.key.startswith("choice:compare-measure:")}
    check("the amounts named in full", (labels.get("debt"), labels.get("gdp"), labels.get("interest")) == (
        "Public debt", "TTM GDP", "TTM interest paid on public debt"), labels)
    helped = [box.key for box in at.checkbox if box.key and box.key.startswith("choice:compare-measure:") and box.help]
    check("its help on its first row of boxes' last, “30y”", helped == ["choice:compare-measure:30y"], helped)
    at.checkbox(key="choice:compare-measure:interest").check()
    at.run()
    check("interest chosen: no exception, written in the address", not at.exception and ":interest" in address(at)
          and "--com" in address(at), address(at))
    at.session_state["tab"] = "Canada"  # as a click on its tab leaves it
    at.run()
    titles = [header.value for header in at.subheader]
    check("back on Canada's tab: the curves' block again, debt still ticked; no comparison block",
          "Curve selection" in titles and "Comparison chart" not in titles and at.checkbox(key="flag:debt").value, titles)


def check_batch263(check: Check) -> None:
    """Batch 26.3 (decision 147): “Base nation” and its nations' boxes on the tab Compare, the U.S. by default, greyed until it is ticked; written."""
    at = new_page("--com --e:2026-09-01")
    at.session_state["tab"] = "Compare"  # as a click on its tab leaves it
    at.run()
    keys = [box.key for box in at.checkbox if box.key]
    nations = [key for key in keys if key.startswith("choice:base-nation:")]
    check("on the tab Compare, “Base nation” after the measure, its nations under it",
          "flag:base" in keys and keys.index("flag:base") > keys.index("choice:compare-measure:population")
          and nations == [f"choice:base-nation:{code}" for code in (
              "ca", "us", "gb", "de", "fr", "pt", "it", "es", "nl", "cz", "dk", "fi", "hu", "is", "ie", "no", "pl", "ro", "se", "ch", "eu", "jp", "au", "kr", "in", "cn", "mx", "za", "br", "nz", "xau", "xag", "xpt", "xpd", "cpr", "alu", "nkl", "znc", "led", "tin", "iro", "wti", "brt", "wcs", "gsl", "dsl", "hhg", "aec", "eug", "lng", "coa", "wht", "ric", "soy", "maz", "cof", "coc", "sug", "ctn", "bee")], nations)
    check("the U.S. ticked by default, the boxes greyed while “Base nation” is unticked",
          at.checkbox(key="choice:base-nation:us").value and all(at.checkbox(key=key).disabled for key in nations))
    at.checkbox(key="flag:base").check()
    at.run()
    check("ticked: no exception, --base in the address, the nations' boxes live, the metals' greyed (54.13: the exchange rates' alone)",
          not at.exception and "--base" in address(at).split()
          and [key for key in nations if at.checkbox(key=key).disabled] == [f"choice:base-nation:{key}" for key in COMMODITY_KEYS],
          (at.exception, address(at)))
    at.checkbox(key="choice:base-nation:gb").check()
    at.run()
    check("the UK ticked: the U.S. unticked, --base:gb in the address",
          not at.checkbox(key="choice:base-nation:us").value and "--base:gb" in address(at).split(), address(at))
    at.session_state["tab"] = "Canada"
    at.run()
    keys = [box.key for box in at.checkbox if box.key]
    check("on Canada's tab, no base nation's block; its choice kept", "flag:base" not in keys and "--base:gb" in address(at).split(), address(at))


def check_batch512(check: Check) -> None:
    """Batch 51.2 (decisions 198, 199): the Compare tab's own measure of amounts, kept by the cookie only with the comparison on; its groups a row each; the tab in front light blue."""
    units = options.COMPARE_UNITS

    def own(at: AppTest) -> list[bool]:
        return [at.checkbox(key=f"flag:{name}").value for name in units]

    def written(line: str) -> list[str]:
        return [token for token in line.split() if token.startswith(("--compare-", "--no-compare-"))]

    at = new_page("-c -u -p --e:2026-09-01")
    keys = [box.key for box in at.checkbox if box.key]
    check("on a nation's tab, the nations' measure boxes; the comparison's own not",
          "flag:per-capita" in keys and not any(f"flag:{name}" in keys for name in units), keys[-10:])
    at.checkbox(key="flag:compare").check()
    at.run()
    keys = [box.key for box in at.checkbox if box.key]
    check("“Compare the nations” ticked: on its tab its own four after the base nation's boxes, the nations' left out",
          not at.exception and at.session_state["tab"] == "Compare" and all(f"flag:{name}" in keys for name in units)
          and keys.index(f"flag:{units[0]}") > keys.index("choice:base-nation:au")
          and not any(f"flag:{name}" in keys for name in options.NATION_UNITS), keys[-8:])
    check("at its opening, the nations' ticks of that moment (Per capita), greyed with the 10-year compared",
          own(at) == [False, True, False, False] and all(at.checkbox(key=f"flag:{name}").disabled for name in units), own(at))
    at.checkbox(key="choice:compare-measure:debt").check()
    at.run()
    check("debt compared: live, none of its own in the address", not any(at.checkbox(key=f"flag:{name}").disabled for name in units)
          and not written(address(at)), address(at))
    at.checkbox(key="flag:compare-per-capita").uncheck()
    at.run()
    check("its Per capita unticked: --no-compare-per-capita in the address, the nations' --per-capita kept",
          written(address(at)) == ["--no-compare-per-capita"] and "--per-capita" in address(at).split(), address(at))
    check("… and in the line the cookie keeps", written(line_given(at) or "") == ["--no-compare-per-capita"], memory(at))
    at.checkbox(key="flag:compare-constant").check()
    at.run()
    at.checkbox(key="flag:compare-own-revenue").check()
    at.run()
    check("its % of own revenue ticked: its other three unticked, --compare-own-revenue (58.1)", own(at) == [False, False, False, True]
          and written(address(at)) == ["--compare-own-revenue"], (own(at), address(at)))
    at.checkbox(key="flag:compare-relative").check()
    at.run()
    check("its % of GDP ticked: its other three unticked, --compare-relative", own(at) == [True, False, False, False]
          and written(address(at)) == ["--compare-relative"], (own(at), address(at)))
    at.checkbox(key="flag:compare").uncheck()
    at.run()
    check("“Compare the nations” unticked: none of its own in the address or the cookie's line",
          not written(address(at)) and line_given(at) and not written(line_given(at)), address(at))
    at.checkbox(key="flag:compare").check()
    at.run()
    check("ticked again: the nations' ticks of that moment again", own(at) == [False, True, False, False], own(at))
    kept = urllib.parse.quote("-c -u -p --com:debt --no-compare-p --e:2026-09-01")
    back = new_page(heard=kept)
    check("a line kept with the comparison on gives its own back at the next visit, the nations' Per capita as it was",
          not back.exception and back.checkbox(key="flag:per-capita").value and "--no-compare-per-capita" in address(back).split(), address(back))
    rows = [len(boxes) for _caption, boxes in frontend.choice_rows(options.by_name("compare-measure"), "")]
    # The exchange rates, the tenth of the other measures from 54.1 (54.6), a group of two of their own since 54.54.
    # Batch 54.5: the yields less target and less later inflation, two groups after the real yields; (b) the spreads, twelve with Spain's 5y-3y (decision 227) and Mexico's 10y-1y;
    # the share prices, as quoted and adjusted, after the exchange rates (57); the listed companies' value, the twelfth of the other measures (25.1);
    # the companies' market values, as traded and adjusted (14.0); the commodities' prices, as quoted and adjusted (56.3).
    check("its list: each heading's boxes in one row, which wraps on its own", rows == [0, 11, 0, 5, 0, 5, 0, 5, 0, 12, 0, 12, 0, 2, 0, 2, 0, 2, 0, 2, 0, 2], rows)
    check("the tab in front on NG_analysis's light blue", f'[data-testid="stTab"][aria-selected="true"] {{ background-color: {frontend.SELECTED_GROUND};'
          in web._INFO_ICON_STYLE and frontend.SELECTED_GROUND == "#cce8ff")


def check_batch52(check: Check) -> None:
    """Batch 52 (decision 204): the title and its tab, the space above it, the base nation's boxes without an ⓘ, a live box's outline."""
    title = "RatesPlot: Interest rates and related time series, by nation"
    at = new_page("--na:ca,us --com --base --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    check("52.1: the title, the page's and its tab's, as the window's", web.PAGE_TITLE == title == gui_title()
          and any(header.value == title for header in at.header), [header.value for header in at.header])
    check("52.1: the space above the title cut to 1rem",
          '[data-testid="stMainBlockContainer"] { padding-top: 1rem; }' in web._INFO_ICON_STYLE)
    at.session_state["tab"] = "Compare"
    at.run()
    boxes = [box for box in at.checkbox if box.key and box.key.startswith("choice:base-nation:")]
    helped = [box.key for box in boxes if box.help]
    check("52.2: no box of the base nation's list with a help of its own, but the last of the commodities' block (56.1)",
          # A share index is never a base (57, call 10), nor a company (14.0): no box of its own here.
          len(boxes) == sum(not nation.shares_of and not nation.company for nation in options.NATIONS) == 60 and helped == [f"choice:base-nation:{COMMODITY_KEYS[-1]}"]
          and frontend.HELP_ON_ITS_FLAG == {"base-nation"}, (len(boxes), helped))
    check("52.6: a live unticked box's outline darker than a greyed one's (0.65 of the text's colour; Streamlit's 0.2)",
          '[data-testid="stCheckbox"] label:has(input:enabled:not(:checked)) > div:not([data-testid]) {' in web._INFO_ICON_STYLE
          and "border-color: rgb(from currentColor r g b / 0.65);" in web._INFO_ICON_STYLE)


def gui_title() -> str:
    """The window's title, read from its module without starting Tk."""
    import ratesplot.gui as gui  # noqa: PLC0415 (tkinter is loaded only here)

    return gui.WINDOW_TITLE


def check_batch581(check: Check) -> None:
    """Batch 58.1: “As % of own revenue” on the page: second in the measure's row, one percentage at a time, GDP and the balance of payments greyed under it, greyed without debt or interest, in the address."""
    at = new_page("-u --debt:fn --gdp --e:2026-09-01")
    keys = [box.key for box in at.checkbox if box.key and box.key.removeprefix("flag:") in options.NATION_UNITS]
    check("the measure's boxes in order", keys == ["flag:relative", "flag:own-revenue", "flag:per-capita", "flag:constant"], keys)
    at.checkbox(key="flag:own-revenue").check()
    at.run()
    check("ticked: in the address, GDP and the balance of payments greyed", not at.exception and "--own-revenue" in address(at).split() and at.checkbox(key="flag:gdp").disabled
          and at.checkbox(key="flag:gdp").value and at.checkbox(key="flag:payments").disabled, address(at))
    pay = new_page("-u --debt --pay --own --e:2026-09-01")
    check("... and its two pairs, its tick kept and written", not pay.exception and pay.checkbox(key="flag:payments").value and "--payments" in address(pay).split()
          and all(pay.checkbox(key=f"choice:payments-items:{pair}").disabled for pair in ("current", "trade")), address(pay))
    for other in ("relative", "per-capita", "constant"):
        at.checkbox(key=f"flag:{other}").check()
        at.run()
        first = [name for name in options.NATION_UNITS if at.checkbox(key=f"flag:{name}").value]
        at.checkbox(key="flag:own-revenue").check()
        at.run()
        then = [name for name in options.NATION_UNITS if at.checkbox(key=f"flag:{name}").value]
        check(f"{other} and own revenue: each unticks the other", first == [other] and then == ["own-revenue"], (first, then))
    at.checkbox(key="flag:debt").uncheck()
    at.run()
    check("neither debt nor interest ticked: greyed, its tick kept; GDP live again", at.checkbox(key="flag:own-revenue").disabled and at.checkbox(key="flag:own-revenue").value
          and not at.checkbox(key="flag:gdp").disabled)
    back = new_page("-c -u --com:debt --compare-o --e:2026-09-01")
    check("the comparison's own from an address: ticked, the shares of a total greyed", not back.exception and back.checkbox(key="flag:compare-own-revenue").value
          and back.checkbox(key="flag:base-total").disabled, address(back))


def check_own_prices_box(check: Check) -> None:
    """58.2: “Each level's own prices (U.S.)” under “Inflation adjusted” on the page: greyed until that is ticked and where no U.S. debt or interest is drawn, in the address, and what each chart says."""

    def names(page: AppTest, key: str) -> list[str]:
        return [line.get_label() for ax in page.session_state[web._DRAWING].figures[key].axes for line in ax.get_lines() if not line.get_label().startswith("_")]

    at = new_page("--na:ca,us --debt:fn --gdp --no-yield -s:1990 --e:2026-09-01")
    keys, box = [each.key for each in at.checkbox if each.key], "choice:constant-own:own"
    first = at.checkbox(key=box)
    check("right after “Inflation adjusted”, greyed while it is unticked, its help saying so", not at.exception and keys.index(box) == keys.index("flag:constant") + 1
          and (first.label, first.value, first.disabled) == ("Each level's own prices (U.S.)", False, True) and "“Inflation adjusted” is unticked" in (first.help or ""), first.help)
    at.checkbox(key="flag:constant").check()
    at.run()
    at.checkbox(key=box).check()
    at.run()
    check("ticked: --constant:own in the address; U.S. debt at own prices, its GDP and Canada's amounts not", not at.exception and [token for token in address(at).split() if "con" in token] == ["--constant:own"]
          and [name for name in names(at, "us") if "Own Prices" in name] == ["Federal US Public Debt at Own Prices", "State & Local US Public Debt at Own Prices"] and "TTM GDP" in names(at, "us") and not any("Own" in name for name in names(at, "cdn")), (address(at), names(at, "us"), names(at, "cdn")))
    back = new_page(address(at))
    check("the address opens the same", not back.exception and back.checkbox(key=box).value and back.checkbox(key="flag:constant").value and address(back) == address(at), address(back))
    at.checkbox(key="flag:debt").uncheck()
    at.run()
    check("debt unticked too: greyed, its tick kept, “Inflation adjusted” written alone", not at.exception and at.checkbox(key=box).disabled and at.checkbox(key=box).value
          and "neither is ticked" in (at.checkbox(key=box).help or "") and [token for token in address(at).split() if "con" in token] == ["--constant"], (address(at), at.checkbox(key=box).help))


def check_listed_box(check: Check) -> None:
    """25.1: “Listed companies' value” on the page: ticked, in the address and drawn; greyed under own revenue and for Iceland alone; compared, from an address."""
    at = new_page("-u --debt --e:2026-09-01")
    box = at.checkbox(key="flag:listed")
    check("its box, live and unticked", not at.exception and box.label.startswith("Listed companies' value") and not box.value and not box.disabled, box.label)
    box.check()
    at.run()
    check("ticked: in the address", not at.exception and "--listed" in address(at).split(), address(at))
    at.checkbox(key="flag:own-revenue").check()
    at.run()
    check("under own revenue: greyed, its tick kept", at.checkbox(key="flag:listed").disabled and at.checkbox(key="flag:listed").value)
    alone = new_page("--na:is --gdp --listed --e:2026-09-01")
    check("Iceland alone: greyed, saying why", alone.checkbox(key="flag:listed").disabled and "Iceland is the only nation ticked" in alone.checkbox(key="flag:listed").help, alone.checkbox(key="flag:listed").help[-300:])
    compared = new_page("--na:us,ch --com:listed --compare-r --e:2026-09-01")
    check("compared, from an address", not compared.exception and compared.checkbox(key="choice:compare-measure:listed").value and "--compare:listed" in address(compared).split(), address(compared))


def check_stocks_box(check: Check) -> None:
    """Batch 25: “Share prices” on the page: ticked, in the address; a third kind of unit unticked; alone, the master and Inflation adjusted live; three kinds in an address reported."""
    at = new_page("--na:ca,us --debt --e:2026-09-01")
    box = at.checkbox(key="flag:stocks")
    check("its box, live and unticked", not at.exception and box.label.startswith("Share prices") and not box.value and not box.disabled, box.label)
    box.check()
    at.run()
    check("ticked: in the address", not at.exception and "--stocks" in address(at).split(), address(at))
    at.checkbox(key="flag:cpi").check().run()
    check("“Price index (CPI)” ticked beside the debt: “Share prices” unticked", not at.exception and not at.checkbox(key="flag:stocks").value and "--stocks" not in address(at).split(), address(at))
    at = new_page("--na:ca,us --stocks --e:2026-09-01")
    check("alone: “Inflation adjusted” and the master's boxes live, “Per capita” greyed", not at.exception and not at.checkbox(key="flag:constant").disabled and not at.checkbox(key="master:us:").disabled
          and at.checkbox(key="flag:per-capita").disabled)
    at.checkbox(key="master:us:").check().run()
    check("... USD the master: in the address", not at.exception and {"--stocks", "--master:USD"} <= set(address(at).split()), address(at))
    at = new_page("--na:ca,us --stocks --cpi --debt --e:2019")
    check("three kinds in an address: reported, and the defaults drawn", not at.exception and any("--cpi and --stocks cannot both be drawn" in block.value for block in at.warning), [block.value for block in at.warning])


def check_batch473(check: Check) -> None:
    """Batch 47.3 (decision 159): “TTM % change” on the tab Compare; written. Since 54.12 in a block of its own, General options, on every tab since 54.17, as in the window."""
    at = new_page("--com --e:2026-09-01")
    at.session_state["tab"] = "Compare"  # as a click on its tab leaves it
    at.run()
    keys = [box.key for box in at.checkbox if box.key]
    measures = [index for index, key in enumerate(keys) if key.startswith("choice:compare-measure:")]
    units = [index for index, key in enumerate(keys) if key.startswith("flag:compare-")]
    heads = [head.value for head in at.sidebar.subheader]
    check("54.12: on the tab Compare, “TTM % change” under its own heading “General options”, after the comparison's "
          "measure, base nation and Measure, unticked and live",
          "flag:ttm" in keys and measures and units and max(measures) < keys.index("flag:base") < max(units) < keys.index("flag:ttm")
          and "General options" in heads and heads.index("General options") == heads.index("Comparison chart") + 3  # the bases' Commodities between (56.1)
          and not at.checkbox(key="flag:ttm").value and not at.checkbox(key="flag:ttm").disabled, (keys[:12], heads))
    at.checkbox(key="flag:ttm").check()
    at.run()
    check("ticked: no exception, --ttm in the address", not at.exception and "--ttm" in address(at).split(), (at.exception, address(at)))
    at.session_state["tab"] = "Canada"
    at.run()
    keys = [box.key for box in at.checkbox if box.key]
    heads = [head.value for head in at.sidebar.subheader]
    check("54.17: on Canada's tab too, General options after the Measure block; its choice kept", "flag:ttm" in keys and at.checkbox(key="flag:ttm").value
          and "General options" in heads and heads[heads.index("General options") - 1].startswith("Measure of ") and "--ttm" in address(at).split(),
          (heads, address(at)))


def check_batch5417(check: Check) -> None:
    """Batches 54.17 and 54.18: General options on a nation's tab: what the TTM changes grey; the End date's exchange rates, greyed until an amount is converted."""
    aside = [f"value:cdn:{name}" for name in ("min", "max", "top", "bottom")] + ["value:regression-tolerance", "flag:regression"]

    def live(at: AppTest) -> set[str]:
        return {widget.key for widget in [*at.checkbox, *at.text_input] if widget.key in (*aside, "flag:ttm", "flag:end-rates") and not widget.disabled}

    def labels(at: AppTest) -> list[str]:
        """Canada's chart's axes' labels, the left one first."""
        return [ax.get_ylabel() for ax in at.session_state[web._DRAWING].figures["cdn"].axes if ax.yaxis.get_visible()]

    line = f"-c -u {FOUR} --reg:2 --cdn:top:4t --cdn:max:9 -s:2015 --e:2026-09-01"
    at = new_page(line)
    first = address(at)
    check("the limits, the segments and “TTM % change” live; “Use End date exchange rates” ticked, greyed with no amount converted", not at.exception
          and live(at) == {*aside, "flag:ttm"} and at.checkbox(key="flag:end-rates").value and at.checkbox(key="flag:end-rates").label
          == "Use End date exchange rates", live(at))
    at.checkbox(key="flag:ttm").check().run()
    tokens = address(at).split()
    check("ticked: all of them greyed, what was typed kept, left out of the address", not at.exception and live(at) == {"flag:ttm"}
          and at.text_input(key="value:cdn:top").value == "4t" and "--ttm" in tokens and "--regression" in tokens
          and not any("top" in token or "max" in token for token in tokens), (live(at), tokens))
    check("Canada's chart: points on the left, per cent on the right", labels(at) == ["TTM change (percentage points)", "TTM % change"], labels(at))
    at.checkbox(key="flag:ttm").uncheck().run()
    check("unticked: the address as at first", address(at) == first, address(at))
    at.checkbox(key="master:us:").check().run()
    check("USD the master: “Use End date exchange rates” live", "flag:end-rates" in live(at), live(at))
    at.checkbox(key="flag:end-rates").uncheck().run()
    check("unticked: --no-end-rates in the address, the axis says each date's rate", not at.exception and "--no-end-rates" in address(at).split()
          and "USD (at each date's rate" in labels(at)[1], (address(at), labels(at)))
    back = new_page(address(at))
    check("the address opens the same", not back.exception and address(back) == address(at) and not back.checkbox(key="flag:end-rates").value
          and labels(back) == labels(at), address(back))


def check_batch541(check: Check) -> None:
    """Batch 54.1 (decision 216): the exchange rates on the tab Compare, after “Population density” (54.6), under a heading of their own since 54.54; written; the comparison's measure of amounts greyed with it; a base nation beside it."""
    at = new_page("--na:ca,us,gb --com -s:2015 --e:2026-09-01")
    at.session_state["tab"] = "Compare"  # as a click on its tab leaves it
    at.run()
    keys = [box.key for box in at.checkbox if box.key]
    box = "choice:compare-measure:fx"
    check("on the tab Compare, the exchange rates' “As quoted” after “Population density”, unticked and live",
          box in keys and keys.index(box) == keys.index("choice:compare-measure:density") + 1
          and at.checkbox(key=box).label == "As quoted" and "Exchange rates" in [block.value for block in at.markdown] and not at.checkbox(key=box).value and not at.checkbox(key=box).disabled,
          keys[-20:])
    at.checkbox(key=box).check()
    at.run()
    check("ticked: no exception, --compare:fx in the address", not at.exception and "--compare:fx" in address(at).split(),
          (at.exception, address(at)))
    check("the comparison's As % of GDP, Per capita and Inflation adjusted greyed",
          all(at.checkbox(key=f"flag:{name}").disabled for name in options.COMPARE_UNITS))
    at.checkbox(key="flag:base").check()
    at.run()
    at.checkbox(key="choice:base-nation:gb").check()
    at.run()
    check("a base nation with it: no exception, --base:gb in the address", not at.exception and "--base:gb" in address(at).split(),
          (at.exception, address(at)))
    # 54.50: the segments' tolerance with the comparison's curves alone to fit; until 10.15 its box was greyed and the address lost it.
    segments, tolerance = at.checkbox(key="flag:regression"), at.text_input(key="value:regression-tolerance")
    check("“Regression segments” live with the exchange rates compared alone, its tolerance greyed until it is ticked",
          not segments.disabled and tolerance.disabled, (segments.disabled, tolerance.disabled))
    segments.check()
    at.run()
    at.text_input(key="value:regression-tolerance").input("3")
    at.run()
    check("a tolerance typed: live, in the address, and what the comparison is drawn by",
          not at.exception and not at.text_input(key="value:regression-tolerance").disabled and "--reg:3" in address(at).split()
          and at.session_state[web._DRAWING].config.regression_tolerance == 3, (at.exception, address(at)))


def check_real_fx(check: Check) -> None:
    """54.54 (Terry, 2026-12-25): “Inflation adjusted” under “Exchange rates” on a nation's tab, and beside “As quoted” on the tab Compare; greyed while the rates are off; written; what each chart says."""

    def axes(page: AppTest, key: str) -> list[str]:
        return [ax.get_ylabel() for ax in page.session_state[web._DRAWING].figures[key].axes]

    at = new_page("--na:ca,us --fx -s:2015 --e:2026-09-01")
    keys, box = [each.key for each in at.checkbox if each.key], "choice:fx-adjustment:real"
    first = at.checkbox(key=box)
    check("“Inflation adjusted” right after “Exchange rates”, unticked and live, its help on it", not at.exception and keys.index(box) == keys.index("flag:fx") + 1
          and (first.label, first.value, first.disabled) == ("Inflation adjusted", False, False) and "consumer prices" in (first.help or ""), (keys[:40], first.help))
    first.check()
    at.run()
    check("ticked: --fx:real in the address; Canada's chart says so, and at which month's prices", not at.exception and "--fx:real" in address(at).split()
          and any("USD per CAD at 2026-09 Prices" in label for label in axes(at, "cdn")), (address(at), axes(at, "cdn")))
    check("the Measure block's own Inflation adjusted is left as it was", not at.checkbox(key="flag:constant").value and "--constant" not in address(at))
    back = new_page(address(at))
    check("the address opens the same", not back.exception and back.checkbox(key=box).value and address(back) == address(at), address(back))
    at.checkbox(key="flag:fx").uncheck()
    at.run()
    check("“Exchange rates” unticked: greyed, its tick kept, out of the address", not at.exception and at.checkbox(key=box).disabled and at.checkbox(key=box).value
          and "--fx" not in address(at), address(at))
    at = new_page("--na:ca,us,gb --com:fx -s:2015 --e:2026-09-01")
    at.session_state["tab"] = "Compare"  # as a click on its tab leaves it
    at.run()
    quoted, real = "choice:compare-measure:fx", "choice:compare-measure:rfx"
    labels = [at.checkbox(key=key).label for key in (quoted, real)]
    check("on the tab Compare “As quoted” and “Inflation adjusted”", labels == ["As quoted", "Inflation adjusted"], labels)
    at.checkbox(key=real).check()
    at.run()
    check("one at a time: ticked, the other unticks; --compare:rfx in the address", not at.exception and at.checkbox(key=real).value and not at.checkbox(key=quoted).value
          and "--compare:rfx" in address(at).split(), address(at))
    check("the chart says so", any(label.startswith("Inflation Adjusted Exchange Rates (") for label in axes(at, "compare")), axes(at, "compare"))
    check("the comparison's own Inflation adjusted, the amounts', greyed", at.checkbox(key="flag:compare-constant").disabled)


def check_batch546(check: Check) -> None:
    """Batch 54.6 (decision 216): “Population density” on the tab Compare, after “Population”; written; and 9.55's mend, a master currency live and kept in the address where the comparison alone is drawn in it."""

    def drawn(page: AppTest) -> tuple[str, list[str]]:
        """The comparison's title (with its dates) and its exported curves' names."""
        figure = page.session_state[web._DRAWING].figures["compare"]
        title = figure.axes[0].get_title() or " ".join(text.get_text() for text in figure.texts)
        return title, [export.series_of(line)[0] for ax in figure.axes for line in ax.get_lines() if export.series_of(line)]

    at = new_page("--na:ca,us,gb --com -s:2015 --e:2026-09-01")
    at.session_state["tab"] = "Compare"  # as a click on its tab leaves it
    at.run()
    keys = [box.key for box in at.checkbox if box.key]
    box = "choice:compare-measure:density"
    check("on the tab Compare, “Population density” after “Population”, unticked and live",
          box in keys and keys.index(box) == keys.index("choice:compare-measure:population") + 1
          and at.checkbox(key=box).label == "Population density" and not at.checkbox(key=box).value and not at.checkbox(key=box).disabled, keys[-20:])
    at.checkbox(key=box).check()
    at.run()
    check("ticked: no exception, --compare:density in the address, each nation's density drawn", not at.exception
          and "--compare:density" in address(at).split() and drawn(at)[1] == [
              f"{name}: Population Density" for name in ("Canada", "United States", "United Kingdom")], (at.exception, address(at), drawn(at)))
    check("the comparison's As % of GDP, Per capita and Inflation adjusted greyed, and the shares of the total",
          all(at.checkbox(key=f"flag:{name}").disabled for name in (*options.COMPARE_UNITS, "base-total")))
    # Seen live on 9.54: this address drew against USD, the master left out of it and its box greyed.
    at = new_page("--na:ca,us,gb --com:fx --master:CAD -s:2015 --e:2026-09-01")
    check("--com:fx --master:CAD with no amount drawn: the master kept in the address, the rates against CAD", not at.exception
          and "--master:CAD" in address(at).split() and "Exchange Rates against CAD" in drawn(at)[0]
          and drawn(at)[1] == ["USD per CAD", "GBP per CAD"], (at.exception, address(at), drawn(at)))
    at.session_state["tab"] = "Canada"
    at.run()
    master = at.checkbox(key="master:cdn:")
    check("… Canada's master box ticked and live", (master.value, master.disabled) == (True, False), (master.value, master.disabled))
    master.uncheck().run()
    check("unticked: against USD", not at.exception and "--master" not in address(at) and "Exchange Rates against USD" in drawn(at)[0], (address(at), drawn(at)))


def check_batch545(check: Check) -> None:
    """Batch 54.5 (a) (decision 216): the yields less target and less later inflation on the tab Compare, under their headings; written."""
    at = new_page("--na:ca,us,gb,de,dk --com -s:2015 --e:2026-09-01")
    at.session_state["tab"] = "Compare"  # as a click on its tab leaves it
    at.run()
    captions = [block.value for block in at.markdown]
    heads = ["Real bond yields (inflation-linked)", "Bond yields less inflation target", "Bond yields less later inflation", "Other measures"]
    check("on the tab Compare, the two headings after the real yields'", [caption for caption in captions if caption in heads] == heads,
          captions[:16])
    keys = [box.key for box in at.checkbox if box.key and box.key.startswith("choice:compare-measure:")]
    made_up = [key.rsplit(":", 1)[1] for key in keys if key.rsplit(":", 1)[1][:1] in "ti" and key.rsplit(":", 1)[1][1:].isdigit()]
    # Before the policy rate until 54.5 (b), before the spreads since.
    check("their boxes t5 to t30 and i5 to i30, after r30 and before the spreads", made_up == [
        "t5", "t7", "t10", "t20", "t30", "i5", "i7", "i10", "i20", "i30"] and keys.index("choice:compare-measure:t5")
          == keys.index("choice:compare-measure:r30") + 1 and keys.index("choice:compare-measure:10y-2y")
          == keys.index("choice:compare-measure:i30") + 1, keys)
    for term in ("t10", "i30"):
        at.checkbox(key=f"choice:compare-measure:{term}").check()
        at.run()
        check(f"{term} ticked: no exception, --compare:{term} in the address", not at.exception and f"--compare:{term}" in address(at).split(),
              (at.exception, address(at)))


def check_batch545b(check: Check) -> None:
    """Batch 54.5 (b) (decision 216): the spreads on the tab Compare, under their heading; written; a typed pair a box of a row "other"."""
    at = new_page("--na:ca,us,gb,de --com -s:2015 --e:2026-09-01")
    at.session_state["tab"] = "Compare"  # as a click on its tab leaves it
    at.run()
    captions = [block.value for block in at.markdown]
    heads = ["Bond yields less later inflation", "Bond yield spreads", "Other measures"]
    check("on the tab Compare, the spreads' heading after the yields less later inflation", [caption for caption in captions if caption in heads] == heads,
          captions[:20])
    keys = [box.key.rsplit(":", 1)[1] for box in at.checkbox if box.key and box.key.startswith("choice:compare-measure:")]
    pairs = ["10y-2y", "10y-3m", "30y-10y", "2y-3m", "5y-2y", "30y-2y", "10y-5y", "20y-10y", "20y-5y", "10y-3y", "10y-1y", "5y-3y"]
    check("their twelve boxes after i30 and before the policy rate", keys[keys.index("i30") + 1 : keys.index("policy")] == pairs, keys)
    at.checkbox(key="choice:compare-measure:10y-2y").check()
    at.run()
    check("10y-2y ticked: no exception, --compare:10y-2y in the address", not at.exception and "--compare:10y-2y" in address(at).split(),
          (at.exception, address(at)))
    typed = new_page("--na:ca,us,gb,de --com:7y-1m -s:2015 --e:2026-09-01")
    typed.session_state["tab"] = "Compare"
    typed.run()
    others = [box for box in typed.checkbox if box.key == "choice:compare-measure:7y-1m"]
    check("a pair no box offers (--compare:7y-1m): a box of a row “other”, ticked; written back as it was",
          not typed.exception and "other" in [block.value for block in typed.markdown] and len(others) == 1 and others[0].value
          and "--compare:7y-1m" in address(typed).split(), (typed.exception, [box.key for box in others], address(typed)))


def check_batch543(check: Check) -> None:
    """Batch 54.3 (decision 216): “Base = total of tab nations” after “Base nation”, each unticking the other; written; greyed for a yield."""
    at = new_page("--na:ca,us,gb,de --com:debt -s:2015 --e:2026-09-01")
    at.session_state["tab"] = "Compare"  # as a click on its tab leaves it
    at.run()
    keys = [box.key for box in at.checkbox if box.key]
    nations = [key for key in keys if key.startswith("choice:base-nation:")]
    check("on the tab Compare, “Base = total of tab nations” right after “Base nation”, its nations after both "
          "(9.51, as in the window), live, unticked",
          "flag:base-total" in keys and keys.index("flag:base-total") == keys.index("flag:base") + 1 and nations
          and keys.index(nations[0]) == keys.index("flag:base-total") + 1
          and at.checkbox(key="flag:base-total").label == "Base = total of tab nations"
          and not at.checkbox(key="flag:base-total").disabled and not at.checkbox(key="flag:base-total").value, keys[-20:])

    def lines(node) -> list[list]:
        """The keys of each horizontal block's own elements, through the tree."""
        found = []
        for child in getattr(node, "children", {}).values():
            flex = getattr(getattr(child, "proto", None), "flex_container", None)
            if flex is not None and flex.direction == flex.HORIZONTAL:
                found.append([getattr(element, "key", None) for element in child.children.values()])
            found += lines(child)
        return found

    check("… the two boxes alone in one line of their own (54.3's page layout)",
          ["flag:base", "flag:base-total"] in lines(at.sidebar), [line for line in lines(at.sidebar) if "flag:base" in line])
    at.checkbox(key="flag:base-total").check()
    at.run()
    check("ticked: no exception, --base-total in the address", not at.exception and "--base-total" in address(at).split(),
          (at.exception, address(at)))
    at.checkbox(key="flag:base").check()
    at.run()
    check("“Base nation” ticked: “Base = total of tab nations” unticked, --base in the address alone",
          not at.exception and not at.checkbox(key="flag:base-total").value
          and "--base" in address(at).split() and "--base-total" not in address(at).split(), address(at))
    at.checkbox(key="flag:base-total").check()
    at.run()
    check("ticked again: “Base nation” unticked", not at.checkbox(key="flag:base").value and "--base-total" in address(at).split(),
          address(at))
    at.checkbox(key="choice:compare-measure:10y").check()
    at.run()
    check("the 10-year yields compared: greyed, its tick kept", not at.exception and at.checkbox(key="flag:base-total").disabled
          and at.checkbox(key="flag:base-total").value, (at.exception, address(at)))


def check_batch46(check: Check) -> None:
    """Batch 46 (decision 150): the tips' shade and the strips bridging the gap to their ⓘ (46.1, 46.2); a tip's links kept live (46.2).

    AppTest runs no script and draws no tip: what the browser does with these
    was measured in headless Chrome (each ⓘ hovered, More reached and clicked).
    """
    at = new_page("-c --e:2026-09-01")
    rules = [element.proto.body for element in at.get("html") if "stTooltipContent" in element.proto.body]
    shade = f"rgb(from currentColor r g b / {web.TIP_SHADE_PERCENT}%)"
    check("46.1: a tip takes its text colour over its background at 8 %, with a hairline", len(rules) == 1
          and f"background-image: linear-gradient({shade}, {shade});" in rules[0]
          and "border: 1px solid rgb(from currentColor r g b / 0.2);" in rules[0], [rule[:400] for rule in rules])
    wrapper = 'div[role="tooltip"]:has(> div[data-testid="stTooltipContent"])'
    check("46.2: the strips along the tip's wrapper's edges, 11 px, taking the pointer", len(rules) == 1
          and f"{wrapper}::before {{ bottom: 100%; }}" in rules[0] and f"{wrapper}::after {{ top: 100%; }}" in rules[0]
          and f"height: {web.TIP_BRIDGE_PX}px; pointer-events: auto;" in rules[0] and web.TIP_BRIDGE_PX == 11, [rule[:900] for rule in rules])
    script = web._SIDEBAR_JS
    body = script[script.index("export default function"):]
    check("46.2: the sidebar keeper's script keeps a tip's links live first, listening on window in the capture phase",
          script.startswith(web._TIP_LINKS_JS) and body.split("\n")[1].strip().startswith("keepTipLinksLive();")
          and 'window.addEventListener("click"' in web._TIP_LINKS_JS and "}, true);" in web._TIP_LINKS_JS
          and """closest('[data-testid="stTooltipContent"] a[href]')""" in web._TIP_LINKS_JS
          and "event.stopPropagation();" in web._TIP_LINKS_JS and "preventDefault" not in web._TIP_LINKS_JS, body.split("\n")[:2])
    press = web._INFO_PRESS_JS
    check("54.51: … and keeps a press on a box's ⓘ from the box, stopped on window before Streamlit hears it",
          press in script and body.split("\n")[2].strip() == "keepInfoFromTicking();" and "}, true);" in press
          and '["pointerdown", "mousedown"]' in press and "event.stopPropagation();" in press and "preventDefault" not in press
          and """closest('[data-testid="stCheckbox"] [data-testid="stTooltipIcon"]')""" in press, body.split("\n")[:3])
    check("… the keeper laid out", sidebar_keeper(at) is not None, sidebar_keeper(at))


def check_batch15(check: Check) -> None:
    """Batch 15 (Terry, 2026-10-13 and 2026-10-14): the two ticks' wording; Save log file."""
    at = new_page("--e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    labels = {box.key: box.label for box in at.checkbox if box.key in ("flag:label", "flag:current")}
    check(
        "-l reads 'Show latest value for each line', --cur 'Intraday quotes on end date'",
        labels == {"flag:label": "Show latest value for each line", "flag:current": "Intraday quotes on end date"},
        labels,
    )
    name, kind, data = downloaded(at, "Save log file")
    log = next((c.value for c in at.code if c.value.startswith("--- drawing")), None)
    finished = at.session_state["drawing"].finished
    check(
        "Save log file: ratesplot_log_DATE_HHMMZ.txt, the drawing's end in UTC (54.27), plain text",
        name == f"ratesplot_log_{finished.tz_convert('UTC'):%Y-%m-%d_%H%M}Z.txt" and kind == "text/plain",
        (name, kind, str(finished)),
    )
    logs = [block for block in at.expander if block.label == "Message log"]
    check("Save log file beside the closed log, not in it (54.31)", len(logs) == 1 and not logs[0].proto.expanded and logs[0].code
          and not logs[0].get("download_button"), [block.label for block in at.expander])
    check("Save log file: the log as shown", log is not None and data.decode("utf-8") == log + "\n", (len(data), log and len(log)))
    # 15.5: a number typed without its 0 gets it, and the address follows.
    at = new_page(f"{FOUR} --reg --e:2026-09-01")
    at.text_input(key="value:regression-tolerance").input(".3")
    at.run()
    at.text_input(key="value:cdn:min").input("-.5")
    at.run()
    shown = (at.text_input(key="value:regression-tolerance").value, at.text_input(key="value:cdn:min").value)
    check("'.3' and '-.5' typed: '0.3' and '-0.5' in their boxes", shown == ("0.3", "-0.5"), shown)
    check("... and in the address", "0.3" in address(at) and "-0.5" in address(at) and ":.3" not in address(at), address(at))


def check_batch9(check: Check) -> None:
    """Batch 9.3: Canada's section offers its ten terms (all but the 20-year), the U.S.' all eleven (the 3-year since 13.6)."""
    at = new_page("--e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    keys = {box.key for box in at.checkbox if box.key}
    canada = {key for key in keys if key.startswith("choice:cdn:yields:")}
    united = {key for key in keys if key.startswith("choice:us:yields:")}
    wanted = {f"choice:cdn:yields:{term}" for term in ("1m", "3m", "6m", "1y", "2y", "3y", "5y", "7y", "10y", "30y", "r30", "t5", "t7", "t10", "i5", "i7", "i10", "i30")}
    check("Canada offers 1m 3m 6m 1y 2y 3y 5y 7y 10y 30y, r30 (13.3), t5 t7 t10 (51.4 (b)) and i5 i7 i10 i30 (51.6), not 20y",
          canada == wanted, sorted(canada))
    check("13.6: the U.S. offers all eleven nominal, 3y too, five real (13.3) and five less later inflation (51.6)",
          "choice:us:yields:3y" in united and len(united) == 21, sorted(united))
    ticked = [key for key in sorted(canada | united) if at.checkbox(key=key).value]
    check("the 10-year alone ticked in each (54.19)", ticked == ["choice:cdn:yields:10y", "choice:us:yields:10y"], ticked)
    at.checkbox(key="choice:cdn:yields:7y").check()
    at.run()
    tokens = address(at).split()
    drawn = drawn_config(config_from_choices(*sort_tokens(tokens)[:2]), "cdn").yield_terms
    check("7y ticked: the address draws Canada's 7-year with the default", drawn == ("7y", "10y"),
          (address(at), drawn))


def check_batch94(check: Check) -> None:
    """Batch 9.4: a prime margin field beside Canada's and the U.S.' prime box, greyed while that nation draws no prime rate."""
    at = new_page("--na:ca,us --yield --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    fields = {field.key for field in at.text_input if field.key and field.key.endswith(":prime-margin")}
    check("a margin field for Canada and the U.S. only", fields == {"value:cdn:prime-margin", "value:us:prime-margin"}, sorted(fields))
    boxes = {box.key for box in at.checkbox if box.key and box.key.endswith(":prime")}
    check("a prime box for each of them", boxes == {"choice:cdn:mortgage-terms:prime", "choice:us:mortgage-terms:prime"}, sorted(boxes))

    def greyed(page: AppTest) -> set[str]:
        return {key.split(":")[1] for key in fields if page.text_input(key=key).disabled}

    check("mortgages off: both greyed", greyed(at) == {"cdn", "us"}, greyed(at))
    at.checkbox(key="flag:mortgages").check()
    at.run()
    check("mortgages on, prime unticked: both greyed", greyed(at) == {"cdn", "us"}, greyed(at))
    at.checkbox(key="choice:cdn:mortgage-terms:prime").check()
    at.run()
    check("Canada's prime ticked: its field alone active", greyed(at) == {"us"}, greyed(at))
    at.text_input(key="value:cdn:prime-margin").input("-.25")
    at.run()
    drawn = drawn_config(config_from_choices(*sort_tokens(address(at).split())[:2]), "cdn")
    check("the address draws Canada's prime less 0.25",
          drawn.mortgage_terms == ("5", "prime") and drawn.prime_margin == -0.25, (address(at), drawn.mortgage_terms, drawn.prime_margin))
    check("no exception, one drawing per chart", not at.exception and charts_shown(at) == 2, at.exception)
    at.checkbox(key="choice:cdn:mortgage-terms:prime").uncheck()
    at.run()
    check("prime unticked: the margin greyed, kept, out of the address",
          greyed(at) == {"cdn", "us"} and at.text_input(key="value:cdn:prime-margin").value == "-0.25" and "prime" not in address(at),
          (greyed(at), address(at)))
    page = new_page("--gdp --debt --interest --yield --prime:0.5 --e:2026-09-01")
    ticked = {key for key in boxes if page.checkbox(key=key).value}
    texts = {key: page.text_input(key=key).value for key in sorted(fields)}
    check("--prime:0.5: both prime boxes ticked, both fields 0.5",
          ticked == boxes and set(texts.values()) == {"0.5"} and flags(page)["mortgages"], (sorted(ticked), texts))


def check_batch95(check: Check) -> None:
    """Batch 9.5: the UK tracker's box, not ticked by default since 54.19, with its margin field beside it, greyed while the UK draws no tracker."""
    at = new_page("--nations:gb --yield --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    fields = {field.key for field in at.text_input if field.key and field.key.endswith(":tracker-margin")}
    check("a tracker margin field for the UK only", fields == {"value:uk:tracker-margin"}, sorted(fields))
    box, field = "choice:uk:mortgage-terms:tracker", "value:uk:tracker-margin"
    check("the tracker not ticked by default (the 2-year fixed is)", not at.checkbox(key=box).value and at.checkbox(key="choice:uk:mortgage-terms:2f").value)
    check("its grey value is the default margin, 1.75", at.text_input(key=field).placeholder == "1.75", at.text_input(key=field).placeholder)
    check("mortgages off: greyed", at.text_input(key=field).disabled)
    at.checkbox(key="flag:mortgages").check()
    at.run()
    check("mortgages on, the tracker unticked: greyed", at.text_input(key=field).disabled)
    at.checkbox(key=box).check()
    at.run()
    check("the tracker ticked: active", not at.text_input(key=field).disabled)
    at.text_input(key=field).input("2")
    at.run()
    drawn = drawn_config(config_from_choices(*sort_tokens(address(at).split())[:2]), "uk")
    check("the address draws the UK's tracker at Bank Rate + 2",
          "tracker" in drawn.mortgage_terms and drawn.tracker_margin == 2.0, (address(at), drawn.mortgage_terms, drawn.tracker_margin))
    check("no exception, one drawing", not at.exception and charts_shown(at) == 1, at.exception)
    at.checkbox(key=box).uncheck()
    at.run()
    check("the tracker unticked: the margin greyed, kept, out of the address",
          at.text_input(key=field).disabled and at.text_input(key=field).value == "2" and "tracker" not in address(at), address(at))


def check_batch91(check: Check) -> None:
    """Batch 9.1: each nation's policy terms, target and market, as boxes; the target ticked; greyed while the policy rate is off."""
    # Every nation ticked, so every nation's section is laid out (batch 28.1).
    at = new_page("--yield --na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se,nz,is,pl,cz,hu,ro,eu --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    boxes = {box.key for box in at.checkbox if box.key and ":policy-terms:" in box.key}
    wanted = {f"choice:{key}:policy-terms:{term}" for key in NATION_KEYS for term in ("target", "market")}
    check("every nation's section has target and market", boxes == wanted, sorted(boxes))
    labels = {key: at.checkbox(key=f"choice:{key}:policy-terms:market").label for key in NATION_KEYS}
    check("each nation's market box named for its rate (batch 24.5)",
          labels == {"cdn": "market (CORRA)", "us": "market (fed funds)", "uk": "market (SONIA)", "de": "market (€STR)", "fr": "market (€STR)",
                    "pt": "market (€STR)", "it": "market (€STR)", "es": "market (€STR)",
                    "nl": "market (€STR)", "jp": "market (call rate)", "au": "market (cash rate)", "fi": "market (€STR)",
                    "ie": "market (€STR)", "dk": "market (DESTR)", "no": "market (none)", "kr": "market (call rate)", "in": "market (call rate)", "cn": "market (none)",
                    "mx": "market (TIIE)", "za": "market (money market)", "br": "market (Selic)", "ch": "market (none)", "se": "market (SWESTR)", "nz": "market (money market)", "is": "market (overnight)", "eu": "market (€STR)",
                    "pl": "market (POLONIA)", "cz": "market (CZEONIA)", "hu": "market (HUFONIA)", "ro": "market (interbank)"},
          labels)
    official = {key: at.checkbox(key=f"choice:{key}:policy-terms:target").label for key in NATION_KEYS}
    check("each nation's other box “target”, but China's “lending rate”, which its rate is (decision 271)",
          official == {key: "lending rate" if key == "cn" else "target" for key in NATION_KEYS}, official)
    targets = {f"choice:{key}:policy-terms:target" for key in NATION_KEYS}
    check("the target ticked in each, the market not", {key for key in boxes if at.checkbox(key=key).value} == targets)
    check("greyed while the policy rate is off", all(at.checkbox(key=key).disabled for key in boxes))
    at.checkbox(key="flag:policy").check()
    at.run()

    def drawn(page: AppTest, key: str):
        return drawn_config(config_from_choices(*sort_tokens(address(page).split())[:2]), key)

    check("policy on: the boxes active, the address draws the target",
          not any(at.checkbox(key=key).disabled for key in boxes) and drawn(at, "us").policy_rates
          and drawn(at, "us").policy_terms == ("target",), address(at))
    at.checkbox(key="choice:us:policy-terms:market").check()
    at.run()
    terms = {key: drawn(at, key).policy_terms for key in ("cdn", "us")}
    check("the U.S.' market ticked: the address draws both there, the target alone in Canada",
          terms == {"cdn": ("target",), "us": ("target", "market")}, (address(at), terms))
    at.checkbox(key="choice:cdn:policy-terms:target").uncheck()
    at.run()
    check("Canada's last policy box cannot be unticked",
          at.checkbox(key="choice:cdn:policy-terms:target").value
          and any("untick “Policy rate”" in str(item.value) for item in list(at.info) + list(at.warning)), address(at))
    check("no exception, one drawing per chart", not at.exception and charts_shown(at) == len(NATION_KEYS), at.exception)
    page = new_page("--gdp --debt --interest --yield --po:market --na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se,nz,is,pl,cz,hu,ro,eu --e:2026-09-01")
    markets = {f"choice:{key}:policy-terms:market" for key in NATION_KEYS}
    check("--po:market: the market ticked in every section, the target not",
          {key for key in wanted if page.checkbox(key=key).value} == markets and flags(page)["policy"],
          sorted(key for key in wanted if page.checkbox(key=key).value))


def check_batch104(check: Check) -> None:
    """Batch 10.4: the UK's gross and net debt as two boxes, gross ticked (and its market value a third since 54.55, beside Canada's two); greyed without debt or with a level."""
    at = new_page(f"{FOUR} --nations:ca,gb --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    gross, net = "choice:uk:aggregate:gross", "choice:uk:aggregate:net"
    boxes = {box.key for box in at.checkbox if box.key and ":aggregate:" in box.key}
    check("the UK's section has three, Canada's two", boxes == {gross, net, "choice:uk:aggregate:market", "choice:cdn:aggregate:gross", "choice:cdn:aggregate:market"}, sorted(boxes))
    check("gross ticked, net not (decision 33)", at.checkbox(key=gross).value and not at.checkbox(key=net).value)
    check("active while debt is drawn", not at.checkbox(key=gross).disabled and not at.checkbox(key=net).disabled)

    def drawn(page: AppTest) -> tuple[str, ...]:
        return drawn_config(config_from_choices(*sort_tokens(address(page).split())[:2]), "uk").debt_aggregates

    at.checkbox(key=net).check()
    at.run()
    check("net ticked: the address draws both on the UK's chart",
          drawn(at) == ("gross", "net") and "--aggregate:gross,net" in address(at), (address(at), drawn(at)))
    at.checkbox(key=gross).uncheck()
    at.run()
    check("gross unticked: net alone", drawn(at) == ("net",), (address(at), drawn(at)))
    at.checkbox(key=net).uncheck()
    at.run()
    check("the last box cannot be unticked, and the debt curve's box is named",
          at.checkbox(key=net).value
          and any("untick “Aggregate public debt”" in str(item.value) for item in list(at.info) + list(at.warning)), address(at))
    at.checkbox(key="flag:debt").uncheck()
    at.run()
    check("debt off: both greyed, ticks kept, the list out of the address",
          at.checkbox(key=gross).disabled and at.checkbox(key=net).disabled and at.checkbox(key=net).value
          and "--agg" not in address(at), address(at))
    at.checkbox(key="flag:debt").check()
    at.checkbox(key="level:uk:f").check()
    at.run()
    check("a level ticked: greyed (the levels replace the aggregate lines), the list out of the address",
          at.checkbox(key=net).disabled and "--agg" not in address(at), address(at))
    at.checkbox(key="level:uk:f").uncheck()
    at.run()
    check("the level unticked: active again, net alone again",
          not at.checkbox(key=net).disabled and drawn(at) == ("net",), (address(at), drawn(at)))
    check("no exception, two charts", not at.exception and charts_shown(at) == 2, (at.exception, charts_shown(at)))
    page = new_page("--gdp --interest --yield --nations:gb --agg:gross,net --e:2026-09-01")
    check("--agg:gross,net from the address: both ticked",
          page.checkbox(key=gross).value and page.checkbox(key=net).value, address(page))


def check_companies(check: Check) -> None:
    """14.0: the block Companies on the page, as the window's: its boxes, tabs and sections, its limits, its own "Also treat as currency", the address; the companies compared."""
    at = new_page("--na:ca,us --compan:nvda,tsla -s:2005 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)

    def titles() -> list[str]:
        return [tab.label for tab in at.tabs]

    def curves(key: str) -> list[str]:
        figure = at.session_state[web._DRAWING].figures[key]
        return [export.series_of(line)[0] for axes in figure.axes for line in axes.get_lines() if export.series_of(line)]

    heads = [head.value for head in at.subheader if head.value.endswith("only")]
    blocks = [head.value for head in at.sidebar.subheader]
    boxes = [box for box in at.sidebar.checkbox if (box.key or "").startswith("flag:company-")]
    check("the block Companies after Equities, a box for each company, upright", blocks[:4] == ["Country selection", "Commodities", "Equities", "Companies"] and len(boxes) == 22 and (boxes[0].label, boxes[-1].label) == ("Nvidia", "Tencent"), (blocks[:5], len(boxes)))
    check("their tabs after the nations', and their sections", titles() == ["Canada", "United States", "Nvidia", "Tesla"] and heads == ["Canada only", "United States only", "Nvidia only", "Tesla only"], (titles(), heads))
    check("the market value in each currency ticked, before the listing apart", curves("nvda") == ["Nvidia market value in USD", "Nvidia market value in CAD"] and len(curves("tsla")) == 4 and sum(name.endswith("before listing, estimated") for name in curves("tsla")) == 2,
          (curves("nvda"), curves("tsla")))
    greyed = {name: at.text_input(key=f"value:nvda:{name}").disabled for name in ("max", "min", "top", "bottom")}
    check("its limits: Top and Bottom live, Max and Min greyed", greyed == {"max": True, "min": True, "top": False, "bottom": False}, greyed)
    # 14.1: what a company's chart draws, in a block its tab alone shows.
    of_a_share = ("share-price", "earnings-per-share", "revenue-per-share")
    shown = lambda: [box.label for box in at.sidebar.checkbox if (box.key or "") in {f"flag:{name}" for name in ("market-value", *of_a_share)}]
    check("a nation in front: no block of a company's curves", shown() == [] and "Companies' curves" not in [head.value for head in at.sidebar.subheader], shown())
    at.session_state["tab"] = "Nvidia"
    at.run()
    check("a company in front: its four boxes, the market value's ticked", shown() == ["Market value", "Share price", "Earnings per share", "Revenue per share"] and at.checkbox(key="flag:market-value").value and not any(at.checkbox(key=f"flag:{name}").value for name in of_a_share), shown())
    for name in of_a_share:
        at.checkbox(key=f"flag:{name}").check()
    at.run()
    check("ticked: a share's three curves in U.S. dollars, in the address", set(curves("nvda")) == {"Nvidia market value in USD", "Nvidia market value in CAD", "Nvidia share price in USD", "Nvidia TTM revenue per share in USD", "Nvidia TTM earnings per share in USD"}
          and {"--share-price", "--earnings-per-share", "--revenue-per-share"} <= set(address(at).split()), (curves("nvda"), address(at)))
    at.checkbox(key="flag:market-value").uncheck()
    at.run()
    check("the market value unticked: a share's alone", len(curves("nvda")) == 3 and "--no-market-value" in address(at).split(), (curves("nvda"), address(at)))
    at.checkbox(key="flag:market-value").check()
    for name in of_a_share:
        at.checkbox(key=f"flag:{name}").uncheck()
    at.run()
    at.text_input(key="value:nvda:top").set_value("10t")
    at.checkbox(key="flag:treat-companies-as-currency").check()
    at.run()
    check("its Top and its block's box in the address; each company on the other's chart", {"--companies:nvda,tsla", "--nvda:top:10t"} <= set(address(at).split()) and any(each.startswith("--treat-comp") for each in address(at).split())
          and "Tesla market value in Nvidia" in curves("tsla"), (address(at), curves("tsla")))
    at.checkbox(key="flag:company-ant").check()
    at.run()
    check("Anthropic ticked: its tab in front, its estimates to the End", titles()[-1] == "Anthropic" and at.session_state["tab"] == "Anthropic" and curves("ant")[0] == "Anthropic market value in USD, before listing, estimated", (titles(), curves("ant")))
    for name in ("cdn", "us", "company-tsla", "company-ant", "company-nvda"):
        at.checkbox(key=f"flag:{name}").uncheck()
        at.run()
    check("the last company cannot be unticked", at.checkbox(key="flag:company-nvda").value and titles() == ["Nvidia"] and any(each.value == frontend.NONE_LEFT for each in at.info), titles())
    at = new_page("--compan:aapl,msft --com:companies -s:2015 --e:2026-09-01")
    title = lambda: export.as_plain(at.session_state[web._DRAWING].figures["compare"]._suptitle.get_text())
    check("the companies compared, from the address", not at.exception and title() == "Apple & Microsoft Market Values in USD" and at.checkbox(key="choice:compare-measure:companies").value, title())
    at.checkbox(key="choice:compare-measure:rcompanies").check()
    at.run()
    check("adjusted for inflation: one measure at a time, in the address", not at.checkbox(key="choice:compare-measure:companies").value and "--compare:rcompanies" in address(at).split() and "Inflation Adjusted" in title(), (title(), address(at)))


def check_equities(check: Check) -> None:
    """Batch 57 (12.0): the block Equities on the page, as the window's: its boxes, tabs and sections, its limits, a master, the address; the share prices compared."""
    at = new_page("--na:ca,us --eq:ca -s:2015 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)

    def titles() -> list[str]:
        return [tab.label for tab in at.tabs]

    def curves(key: str) -> list[str]:
        figure = at.session_state[web._DRAWING].figures[key]
        return [export.series_of(line)[0] for axes in figure.axes for line in axes.get_lines() if export.series_of(line)]

    heads = [head.value for head in at.subheader if head.value.endswith("only")]
    blocks = [head.value for head in at.sidebar.subheader]
    boxes = [box for box in at.sidebar.checkbox if (box.key or "").startswith("flag:shares-")]
    check("the block Equities after Commodities, thirty boxes, upright", blocks[:3] == ["Country selection", "Commodities", "Equities"] and len(boxes) == 30 and (boxes[0].label, boxes[-1].label) == ("Canadian shares", "Euro area shares"),
          (blocks[:4], len(boxes)))
    check("its tab after the nations', and its section", titles() == ["Canada", "United States", "Canadian shares"] and heads == ["Canada only", "United States only", "Canadian shares only"], (titles(), heads))
    check("the index in each currency ticked", curves("eqca") == ["Canadian shares in CAD", "Canadian shares in USD"], curves("eqca"))
    greyed = {name: at.text_input(key=f"value:eqca:{name}").disabled for name in ("max", "min", "top", "bottom")}
    check("its limits: Top and Bottom live, Max and Min greyed", greyed == {"max": True, "min": True, "top": False, "bottom": False}, greyed)
    at.text_input(key="value:eqca:top").set_value("400")
    at.checkbox(key="master:us:").check()
    at.run()
    check("its Top in the address, and under a master in it alone", {"--equities:ca", "--eqca:top:400", "--master:USD"} <= set(address(at).split()) and curves("eqca") == ["Canadian shares in USD"], (address(at), curves("eqca")))
    at.checkbox(key="flag:shares-ea").check()
    at.run()
    check("the euro area's ticked: its tab in front, both in the address", titles()[-1] == "Euro area shares" and at.session_state["tab"] == "Euro area shares" and "--equities:ca,ea" in address(at).split(), (titles(), at.session_state["tab"], address(at)))
    for name in ("cdn", "us", "shares-ca", "shares-ea"):
        at.checkbox(key=f"flag:{name}").uncheck()
        at.run()
    check("the last index cannot be unticked", at.checkbox(key="flag:shares-ea").value and titles() == ["Euro area shares"] and any(each.value == frontend.NONE_LEFT for each in at.info), titles())
    at = new_page("--na:ca,us --eq:jp --com:shares -s:2015 --e:2026-09-01")
    title = lambda: export.as_plain(at.session_state[web._DRAWING].figures["compare"]._suptitle.get_text())
    check("the share prices compared, from the address", not at.exception and title() == "Canadian, US & Japanese Share Prices" and at.checkbox(key="choice:compare-measure:shares").value, title())
    at.checkbox(key="choice:compare-measure:rshares").check()
    at.run()
    check("adjusted for inflation: one measure at a time, in the address", not at.checkbox(key="choice:compare-measure:shares").value and "--compare:rshares" in address(at).split() and title() == "Canadian, US & Japanese Inflation Adjusted Share Prices", (title(), address(at)))
    # 56.3: the commodities' prices, under a heading of their own before the share prices'.
    at = new_page("--na:ca,us --comm:gold,wti --com:commodities --base:ca -s:2015 --e:2026-09-01")
    at.session_state["tab"] = "Compare"  # as a click on its tab leaves it
    at.run()
    heads = [block.value for block in at.markdown if block.value in ("Exchange rates", "Commodity prices", "Share prices", "Companies' market values")]
    check("the commodity prices compared, from the address, in the base's currency; their heading after the exchange rates'", not at.exception and title() == "Gold & WTI Crude Oil Prices in CAD" and heads == ["Exchange rates", "Commodity prices", "Share prices", "Companies' market values"]
          and at.checkbox(key="choice:compare-measure:commodities").value and not at.checkbox(key="choice:base-nation:xau").disabled, (title(), heads))
    at.checkbox(key="choice:compare-measure:rcommodities").check()
    at.run()
    check("... adjusted for inflation, and written", title() == "Inflation Adjusted Gold & WTI Crude Oil Prices in CAD" and "--compare:rcommodities" in address(at).split(), (title(), address(at)))


def check_metals(check: Check) -> None:
    """54.13 and 54.14 (10.0): gold's and silver's boxes, tabs and sections, as the window's: greyed, ticks kept, while the exchange rates are off, the last other tab then in front; the master kept; the bases of the exchange rates compared alone; their names in italics."""
    at = new_page("--na:ca,us,xau --fx --debt -s:2015 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)

    def titles() -> list[str]:
        return [tab.label for tab in at.tabs]

    def curves(key: str) -> list[str]:
        figure = at.session_state[web._DRAWING].figures[key]
        return [export.series_of(line)[0] for axes in figure.axes for line in axes.get_lines() if export.series_of(line)]

    def heads() -> list[str]:
        return [head.value for head in at.subheader if head.value.endswith("only")]

    check("their boxes live, in italics", [(at.checkbox(key=f"flag:{name}").label, at.checkbox(key=f"flag:{name}").disabled) for name in ("gold", "silver")]
          == [("*Gold*", False), ("*Silver*", False)])
    check("gold's tab after the nations', in italics, and its section", titles() == ["Canada", "United States", "*Gold*"] and heads() == ["Canada only", "United States only", "*Gold* only"],
          (titles(), heads()))
    check("its price in each currency, no debt; the nations' charts without it", curves("xau") == ["CAD per oz Gold", "USD per oz Gold"] and "USD per CAD" in curves("cdn")
          and not any("Gold" in name for name in curves("cdn")), (curves("xau"), curves("cdn")))
    greyed = {name: at.text_input(key=f"value:xau:{name}").disabled for name in ("max", "min", "top", "bottom")}
    check("its limits: Top and Bottom live, Max and Min greyed", greyed == {"max": True, "min": True, "top": False, "bottom": False}, greyed)
    at.text_input(key="value:xau:top").set_value("5000")
    at.checkbox(key="master:xau:").check()
    at.run()
    check("its Top in the address, and gold the master", "--xau:top:5000" in address(at) and "--master:XAU" in address(at), address(at))
    at.session_state["tab"] = "United States"
    at.run()
    at.session_state["tab"] = "*Gold*"
    at.run()
    at.checkbox(key="flag:fx").uncheck()
    at.run()
    check("the exchange rates off (56.1): its box live, its tab as it was and in front, its section and its Top with it", not at.exception and not at.checkbox(key="flag:gold").disabled
          and titles() == ["Canada", "United States", "*Gold*"] and at.session_state["tab"] == "*Gold*" and heads()[-1] == "*Gold* only" and at.text_input(key="value:xau:top").value == "5000",
          (at.exception, titles(), at.session_state["tab"]))
    ounces = at.session_state[web._DRAWING].figures["us"].axes[1].get_ylabel()
    check("the master still gold", "Troy Ounces" in ounces and "--master:XAU" in address(at), ounces)
    for name in ("cdn", "us"):
        at.checkbox(key=f"flag:{name}").uncheck()
        at.run()
    at.checkbox(key="flag:gold").uncheck()
    at.run()
    check("gold alone cannot be unticked", at.checkbox(key="flag:gold").value and titles() == ["*Gold*"] and any(each.value == frontend.NONE_LEFT for each in at.info), (titles(), [each.value for each in at.info]))
    at = new_page("--na:ca,us --com:debt --base -s:2015 --e:2026-09-01")
    bases = [at.checkbox(key=f"choice:base-nation:{code}") for code in ("xau", "xag", "us")]
    check("as bases, greyed while debt is compared", [(box.label, box.disabled) for box in bases]
          == [("*Gold* (troy oz)", True), ("*Silver* (troy oz)", True), ("United States", False)], [(box.label, box.disabled) for box in bases])
    at = new_page("--na:ca,us --com:fx --base:gold -s:2015 --e:2026-09-01")
    title = export.as_plain(at.session_state[web._DRAWING].figures["compare"]._suptitle.get_text())
    check("gold the base from the address", title == "CAD & USD per Troy Ounce of Gold" and not at.checkbox(key="choice:base-nation:xag").disabled, title)
    # 54.38 (Terry, 2026-12-23): the exchange rates compared, the nations' own off.
    at = new_page("--na:ca,us --debt --com:fx --treat -s:2015 --e:2026-09-01")
    at.checkbox(key="flag:gold").check()
    at.run()
    check("gold ticked: a curve among those compared, and its own tab", not at.exception and curves("compare") == ["CAD per USD", "oz Gold per USD"]
          and "*Gold*" in titles() and "--fx" not in address(at), (curves("compare"), titles(), address(at)))


def check_commodities(check: Check) -> None:
    """56.1 (11.0): the two blocks of commodities as the window's: titled, after the nations'; "Also treat as currency", unticked at first (11.3), greyed with nothing to add; the bases' one choice with Base nation's; the address."""
    at = new_page("--na:ca,us --com:fx -s:2015 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)

    def curves(key: str) -> list[str]:
        figure = at.session_state[web._DRAWING].figures[key]
        return [export.series_of(line)[0] for axes in figure.axes for line in axes.get_lines() if export.series_of(line)]

    def blocks() -> list[str]:
        return [head.value for head in at.sidebar.subheader]

    commodity_codes = [nation.codes[0] for nation in NATIONS if nation.commodity]
    treat = lambda: at.checkbox(key="flag:treat-as-currency")
    at.session_state["tab"] = "Canada"
    at.run()
    check("on a nation's tab, one block Commodities, after Country selection", blocks()[:2] == ["Country selection", "Commodities"] and blocks().count("Commodities") == 1, blocks())
    check("its tick box, unticked, greyed with no metal ticked, saying why", (treat().label, treat().value, treat().disabled) == ("Also treat as currency", False, True)
          and "Greyed because no commodity is ticked." in treat().help, treat().help)
    at.session_state["tab"] = "Compare"
    at.run()
    check("on the tab Compare, another for the bases", blocks()[:6] == ["Country selection", "Commodities", "Equities", "Companies", "Comparison chart", "Commodities"], blocks())
    order = [box.key for box in at.sidebar.checkbox]
    check("its boxes after the nations' of Base nation", order.index("choice:base-nation:xau") > max(index for index, key in enumerate(order) if key.startswith("choice:base-nation:") and key[-3:] not in commodity_codes))
    last = at.checkbox(key=f"choice:base-nation:{commodity_codes[-1]}")
    check("greyed until Base nation is ticked, the last one's tip saying so", last.disabled and "Greyed because “Base nation” is unticked." in last.help, last.help)
    at.checkbox(key="flag:gold").check()
    at.run()
    check("gold ticked: live, no curve among the rates compared, its own chart without the exchange rates", not treat().disabled and curves("compare") == ["CAD per USD"]
          and curves("xau") == ["CAD per oz Gold", "USD per oz Gold"], (curves("compare"), curves("xau")))
    treat().check()
    at.run()
    check("ticked: a curve among the rates compared; in the address, gold by name", curves("compare") == ["CAD per USD", "oz Gold per USD"] and "--treat-as-currency" in address(at)
          and "--commodities:gold" in address(at), (curves("compare"), address(at)))
    at.checkbox(key="flag:base").check()
    at.run()
    at.checkbox(key="choice:base-nation:xau").check()
    at.run()
    ticked = [key for key in order if key.startswith("choice:base-nation:") and at.checkbox(key=key).value]
    check("gold the base: the United States' tick off, one choice", ticked == ["choice:base-nation:xau"] and curves("compare") == ["CAD per oz Gold", "USD per oz Gold"], (ticked, curves("compare")))
    at = new_page("--na:ca,xau,xag -s:2015 --e:2026-09-01")
    check("a link from before 11.0: its boxes, each metal's price alone since 11.3", curves("xau") == ["CAD per oz Gold"] and not treat().disabled and not treat().value, curves("xau"))
    at = new_page("--na:ca --comm:gold,wti --treat -s:2015 --e:2026-09-01")
    check("--treat in the address: the box ticked, oil on gold's chart", treat().value and curves("xau") == ["CAD per oz Gold", "bbl WTI per oz Gold"], curves("xau"))


def check_batch5441(check: Check) -> None:
    """54.41: large percentages as multiples on the page: South Korea's rates of 1997 and 1998 beside its debt in per cent, the read-out's data both ways; a later window from the address's Start, and every change in even steps."""
    at = new_page("--na:us,kr --debt --fx --ttm -s:1993 --e:2005-01-01")
    check("no exception", not at.exception, at.exception)

    def axes(key: str) -> list[str]:
        return [ax.get_ylabel() for ax in at.session_state[web._DRAWING].figures[key].axes if ax.yaxis.get_visible()]

    check("South Korea's chart: debt in per cent on the left, the rate as multiples on the right", axes("kr") == ["TTM % change", "Multiple of a Year Earlier (Log Scale)"], axes("kr"))
    data = chart_bytes(at, "kr")
    sent = json.loads(zlib.decompress(web.readout_part(data)))
    texts = {curve["name"]: curve["texts"] for curve in sent["curves"]}
    rate, debt = (next(values for name, values in texts.items() if words in name) for words in ("USD per KRW", "Debt"))
    check("the browser's data: the rate both ways, debt in per cent alone", all("x (" in text for text in rate) and not any("x (" in text for text in debt), (rate[:3], debt[:3]))
    at.text_input(key="value:start").input("2001")
    at.run()
    check("from 2001: in even steps, both sides alike", not at.exception and axes("kr") == ["TTM % change"] * 2, (at.exception, axes("kr")))


def check_batch5437(check: Check) -> None:
    """Batch 54.37 (decision 253): Japan's and Australia's debt at face value, ticked, and at market value, a box beside it in each one's section; greyed by a level, whose note says market value."""
    at = new_page("--na:ca,jp,au --debt -s:2015 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    boxes = {box.key: (box.label, box.value) for box in at.checkbox if box.key and ":aggregate:" in box.key}
    wanted = {f"choice:{key}:aggregate:{item}": (label, item == "gross") for key in ("cdn", "jp", "au") for item, label in (("gross", "Face value"), ("market", "Market value"))}
    check("Japan's and Australia's sections have them, face value ticked, and Canada's (54.55)", boxes == wanted, boxes)

    def curves(page: AppTest, key: str) -> list[str]:
        figure = page.session_state[web._DRAWING].figures[key]
        return [export.series_of(line)[0] for axes in figure.axes for line in axes.get_lines() if export.series_of(line)]

    check("each drawn at face value", curves(at, "jp") == ["Japanese General Government Debt (face value)"]
          and curves(at, "au") == ["Australian General Government Debt (face value)"], (curves(at, "jp"), curves(at, "au")))
    at.checkbox(key="choice:jp:aggregate:market").check()
    at.run()
    check("Japan's market value ticked: both drawn, Australia's as before, Japan's own in the address", not at.exception
          and curves(at, "jp") == [f"Japanese General Government Debt ({value} value)" for value in ("face", "market")]
          and curves(at, "au") == ["Australian General Government Debt (face value)"]
          and "--jp:aggregate:gross,market" in address(at), (curves(at, "jp"), address(at)))
    at.checkbox(key="choice:jp:aggregate:gross").uncheck()
    at.run()
    check("face value unticked: market value alone", curves(at, "jp") == ["Japanese General Government Debt (market value)"]
          and "--jp:aggregate:market" in address(at), (curves(at, "jp"), address(at)))
    at.checkbox(key="level:jp:f").check()
    at.run()
    check("a level ticked: Japan's boxes greyed, Australia's live, the list out of the address",
          at.checkbox(key="choice:jp:aggregate:market").disabled and not at.checkbox(key="choice:au:aggregate:market").disabled
          and "aggregate" not in address(at), address(at))
    page = new_page("--na:ca,jp --debt --agg:market -s:2015 --e:2026-09-01")
    check("--agg:market from the address: Japan's at market value, and Canada's (54.55)", not page.exception
          and curves(page, "jp") == ["Japanese General Government Debt (market value)"] and curves(page, "cdn") == ["Aggregate CDN Public Debt (market value)"],
          (curves(page, "jp"), curves(page, "cdn")))


def check_batch5455(check: Check) -> None:
    """Batch 54.55 (decision 294): the UK's three debts and the U.S.' two, each drawn and in the address; and the two comparisons, at market value and market over face value, South Korea in the first alone."""

    def curves(page: AppTest, key: str) -> list[str]:
        figure = page.session_state[web._DRAWING].figures[key]
        return [export.series_of(line)[0] for axes in figure.axes for line in axes.get_lines() if export.series_of(line)]

    at = new_page("--na:us,gb --debt -s:2015 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    boxes = {box.key.removeprefix("choice:"): (box.label, box.value) for box in at.checkbox if box.key and ":aggregate:" in box.key}
    check("the UK's three and the U.S.' two, face value ticked", boxes == {
        "us:aggregate:gross": ("Face value", True), "us:aggregate:market": ("Market value", False), "uk:aggregate:gross": ("Face value", True),
        "uk:aggregate:net": ("Net (public sector, ex banks)", False), "uk:aggregate:market": ("Market value", False)}, boxes)
    for box in ("uk:aggregate:net", "uk:aggregate:market", "us:aggregate:market"):
        at.checkbox(key=f"choice:{box}").check()
    at.run()
    check("all ticked: no exception, the UK's three debts and the U.S.' two drawn, one list for both in the address (the U.S. has no net debt)", not at.exception
          and curves(at, "uk") == ["UK General Government Gross Debt", "UK General Government Debt (market value)", "UK Public Sector Net Debt (ex banks)"]
          and curves(at, "us") == ["Aggregate US Public Debt", "Aggregate US Public Debt (market value; state & local at face value)"]
          and "--aggregate:gross,net,market" in address(at).split(), (curves(at, "uk"), curves(at, "us"), address(at)))
    at = new_page("--na:us,gb,kr --com:debt -s:2015 --e:2026-09-01")
    at.session_state["tab"] = "Compare"  # as a click on its tab leaves it
    at.run()
    keys = [box.key for box in at.checkbox if box.key]
    market, gap = "choice:compare-measure:market", "choice:compare-measure:gap"
    check("on the tab Compare, “Debt at market value” and “Market over face value” after “Public debt”",
          keys[keys.index("choice:compare-measure:debt") + 1:][:2] == [market, gap]
          and [at.checkbox(key=key).label for key in (market, gap)] == ["Debt at market value", "Market over face value"], keys[-20:])
    at.checkbox(key=market).check()
    at.run()
    check("the first ticked: --compare:market in the address, the three nations drawn at market value", not at.exception and "--compare:market" in address(at).split()
          and [name.split(":")[0] for name in curves(at, "compare")] == ["United States", "United Kingdom", "South Korea"]
          and all("market value" in name for name in curves(at, "compare")), (address(at), curves(at, "compare")))
    at.checkbox(key=gap).check()
    at.run()
    check("the second: --compare:gap, South Korea left off, the measure of amounts greyed", not at.exception and "--compare:gap" in address(at).split()
          and curves(at, "compare") == [f"{name}: Public Debt, Market over Face Value" for name in ("United States", "United Kingdom")]
          and all(at.checkbox(key=f"flag:{name}").disabled for name in (*options.COMPARE_UNITS, "base-total")), (address(at), curves(at, "compare")))


def check_batch105(check: Check) -> None:
    """Batch 10.5: the levels in each nation's section, named for its governments; a nation's own written after its code."""
    at = new_page(f"{FOUR} --na:ca,us,gb,de --e:2026-09-01 -s:2005")
    check("no exception", not at.exception, at.exception)
    wanted = {
        "cdn": ["Federal", "Provincial", "Municipal", "Non-federal"],
        "us": ["Federal", "State", "Local", "State & Local"],
        "uk": ["Central", "Local"],
        "de": ["Federal", "Länder", "Local", "Länder & Local"],
        "fr": [],  # unticked: its section off the page (batch 28.1)
        "pt": [],
        "it": [],
        "es": [],
        "nl": [],
        "jp": [],
        "au": [],
        "fi": [],
        "ie": [],
        "dk": [],
        "no": [],
        "kr": [],
        "in": [],
        "cn": [],
        "mx": [],
        "za": [],
        "br": [],
        "ch": [],
        "se": [],
        "nz": [],
        "is": [],
        "pl": [],
        "cz": [],
        "hu": [],
        "ro": [],
        "eu": [],
    }
    captions = {
        key: [box.label for box in at.checkbox if box.key and box.key.startswith(f"level:{key}:")] for key in NATION_KEYS
    }
    check("each nation's levels named for its governments", captions == wanted, captions)
    check("none in the column", not any(box.key and box.key.count(":") == 1 and box.key.startswith("level:") for box in at.checkbox))

    def drawn(page: AppTest, key: str) -> str:
        return drawn_config(config_from_choices(*sort_tokens(address(page).split())[:2]), key).components

    at.checkbox(key="level:cdn:f").check()
    at.checkbox(key="level:cdn:p").check()
    at.run()
    check("Canada's federal and provincial: written after its code, every curve written",
          "--cdn:debt:fp" in address(at) and drawn(at, "cdn") == "fp" and drawn(at, "us") == "", address(at))
    for key in ("us", "uk", "de"):
        at.checkbox(key=f"level:{key}:f").check()
        if key != "uk":
            at.checkbox(key=f"level:{key}:p").check()
    at.run()
    check("the same levels on every chart (the UK has no provincial level): written once",
          "--debt:fp" in address(at) and "--cdn:debt" not in address(at) and "--uk:debt" not in address(at)
          and drawn(at, "uk") == "f", address(at))
    check("the UK's aggregate debts greyed by its level",
          at.checkbox(key="choice:uk:aggregate:gross").disabled and at.checkbox(key="choice:uk:aggregate:net").disabled)
    at.checkbox(key="flag:debt").uncheck()
    at.checkbox(key="flag:interest").uncheck()
    at.run()
    check("no debt or interest: every nation's levels greyed, ticks kept, out of the address",
          all(box.disabled for box in at.checkbox if box.key and box.key.startswith("level:"))
          and at.checkbox(key="level:cdn:f").value and ":debt:" not in address(at) and "--debt:" not in address(at), address(at))
    check("no exception, four charts", not at.exception and charts_shown(at) == 4, (at.exception, charts_shown(at)))
    page = new_page("--na:gb,de --debt:fn --ger:interest:pm --e:2026-09-01 -s:2005")
    ticked = {key: [box.key.rsplit(":", 1)[1] for box in page.checkbox if box.key and box.key.startswith(f"level:{key}:") and box.value]
              for key in ("uk", "de")}
    check("from the address: the UK's n ticks its Local box; Germany's own levels", ticked == {"uk": ["f", "m"], "de": ["p", "m"]}, ticked)
    check("its charts the address's", drawn(page, "uk") == "fm" and drawn(page, "de") == "pm", address(page))


def check_batch17(check: Check) -> None:
    """Batch 17.4 and 17.5: a nation ticked by hand gets its tab once drawn; Reset leaves the nation boxes alone."""
    at = new_page("--na:ca,us --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    check("the first tab current at first", at.session_state["tab"] == "Canada", at.session_state["tab"])
    at.checkbox(key="flag:uk").check()
    at.run()
    check("UK ticked: three charts, its tab current", charts_shown(at) == 3 and at.session_state["tab"] == "United Kingdom",
          (charts_shown(at), at.session_state["tab"]))
    at.checkbox(key="flag:germany").check()
    at.run()
    check("Germany ticked: its tab current", at.session_state["tab"] == "Germany", at.session_state["tab"])
    at.checkbox(key="flag:germany").uncheck()
    at.run()
    check("the current nation unticked: the first tab current", at.session_state["tab"] == "Canada", at.session_state["tab"])
    at.session_state["tab"] = "United States"  # as a click on its tab leaves it
    at.run()
    at.checkbox(key="flag:uk").uncheck()
    at.run()
    check("another nation unticked: the current tab kept", at.session_state["tab"] == "United States", at.session_state["tab"])
    at.checkbox(key="flag:germany").check()
    at.text_input(key="value:cdn:max").input("9")
    at.run()
    at.checkbox(key="flag:us").uncheck()
    at.run()
    button(at, "Reset").click()
    at.run()
    f = flags(at)
    check("Reset: the nation boxes as they were (Canada, Germany)",
          (f["cdn"], f["us"], f["uk"], f["germany"]) == (True, False, False, True), {key: f[key] for key in ("cdn", "us", "uk", "germany")})
    check("Reset: each nation's own fields reset", at.text_input(key="value:cdn:max").value == "", at.text_input(key="value:cdn:max").value)
    check("no exception, two charts", not at.exception and charts_shown(at) == 2, (at.exception, charts_shown(at)))
    # Batch 54.16 (Terry, 2026-12-18): from the tab Compare a nation ticked gets its tab behind it; from another, as above.
    at = new_page("--na:ca,us --com --e:2026-09-01")
    at.session_state["tab"] = "Compare"  # as a click on its tab leaves it
    at.run()
    at.checkbox(key="flag:uk").check()
    at.run()
    check("54.16: from the tab Compare, the UK ticked: four charts, Compare still current", not at.exception
          and charts_shown(at) == 4 and at.session_state["tab"] == "Compare", (charts_shown(at), at.session_state["tab"]))
    at.session_state["tab"] = "United States"
    at.run()
    at.checkbox(key="flag:germany").check()
    at.run()
    check("54.16: from the U.S.' tab, Germany ticked: its tab current, as before", at.session_state["tab"] == "Germany",
          at.session_state["tab"])


def check_batch18(check: Check) -> None:
    """Batch 18.1 to 18.3: each limit's unit on its right, and the "All" tick that copies it to every nation, an amount with its currency."""
    at = new_page(f"{FOUR} --na:ca,us --e:2026-09-01 -s:2015")
    check("no exception", not at.exception, at.exception)
    labels = {name: at.text_input(key=f"value:us:{name}").label for name in ("max", "min", "top", "bottom")}
    check("the labels without %", labels == {"max": "Max", "min": "Min", "top": "Top", "bottom": "Bottom"}, labels)

    def units(page: AppTest) -> list[str]:
        """The unit symbols right of the limit fields, in order (each in its HTML block, ``web._limit_control``)."""
        found = (re.fullmatch(r'<div style="padding-bottom: [^"]*">(.*)</div>', m.value) for m in page.markdown)
        return [match.group(1) for match in found if match]

    # Only the ticked nations' sections are laid out (batch 28.1): Canada's and the U.S.'.
    shown = units(at)
    check("the units: % beside Max and Min, each nation's currency beside Top and Bottom",
          shown == ["%", "C$", "%", "C$", "%", "$", "%", "$"], shown)
    alls = [box.key for box in at.checkbox if box.key and box.key.startswith("all:")]
    check("an All box beside each of the 8 limits shown", len(alls) == 8, alls)
    check("every All box greyed while its field is blank", all(at.checkbox(key=key).disabled for key in alls))

    def values(name: str) -> list[str]:
        # The UK's and Germany's fields are not laid out, but keep their values (``web._keep_section``).
        return [at.session_state[f"value:{key}:{name}"] for key in NATION_KEYS]

    def ticked(name: str) -> list[bool]:
        return [bool(at.session_state[f"all:{key}:{name}"]) for key in NATION_KEYS]

    at.text_input(key="value:us:max").input("8")
    at.run()
    check("a value entered: its All active, the others greyed",
          not at.checkbox(key="all:us:max").disabled and at.checkbox(key="all:cdn:max").disabled)
    at.checkbox(key="all:us:max").check()
    at.run()
    check("All ticked: every nation's Max 8, every Max's All ticked",
          values("max") == ["8"] * len(NATION_KEYS) and all(ticked("max")), values("max"))
    check("All ticked: written once, --max:8", "--max:8" in address(at) and "--us:max" not in address(at), address(at))
    at.text_input(key="value:cdn:max").input("7")
    at.run()
    check("a value entered in another nation's field goes into every one", values("max") == ["7"] * len(NATION_KEYS), values("max"))
    at.text_input(key="value:cdn:max").input("")
    at.run()
    check("a field blanked: its All unticked in every section, the others' values kept",
          not any(ticked("max")) and values("max") == [""] + ["7"] * (len(NATION_KEYS) - 1),
          values("max"))
    check("a field blanked: its own All greyed, the others' active",
          at.checkbox(key="all:cdn:max").disabled and not at.checkbox(key="all:us:max").disabled)
    at.text_input(key="value:us:top").input("40t")
    at.run()
    # Batch 18.3: an amount goes with its currency, which each chart converts.
    check("Top in dollars: its All active", not at.checkbox(key="all:us:top").disabled)
    at.checkbox(key="all:us:top").check()
    at.run()
    check("All on Top: the U.S.' 40t as USD40t in the other nations' fields", values("top") == ["USD40t", "40t"] + ["USD40t"] * (len(NATION_KEYS) - 2),
          values("top"))
    check("All on Top: written once, --top:USD40t", "--top:USD40t" in address(at) and "--us:top" not in address(at), address(at))
    check("no exception", not at.exception, at.exception)
    at.checkbox(key="flag:relative").check()
    at.run()
    at.text_input(key="value:us:top").input("150%")
    at.run()
    check("-r: Top's and Bottom's unit blank, Max's and Min's %", units(at) == ["%", "&nbsp;"] * 4, units(at))
    at.checkbox(key="all:us:top").check()
    at.run()
    check("-r: All on Top copies 150% to every nation", values("top") == ["150%"] * len(NATION_KEYS) and "--top:150%" in address(at), values("top"))
    at.checkbox(key="flag:relative").uncheck()
    at.run()
    check("the measure changed: Top cleared, its All unticked", values("top") == [""] * len(NATION_KEYS) and not at.checkbox(key="all:us:top").value,
          values("top"))
    at.checkbox(key="flag:cdn").uncheck()
    at.run()
    # Canada's section gone with its box (batch 28.1): the U.S.' All boxes alone are left.
    check("one nation: every All greyed",
          all(at.checkbox(key=key).disabled for key in alls if key.startswith("all:us:"))
          and not any(box.key.startswith("all:cdn:") for box in at.checkbox if box.key))
    check("no exception", not at.exception, at.exception)
    page = new_page("--na:ca,us --max:8 --e:2026-09-01 -s:2015")
    check("from an address with --max:8: Max's All ticked", page.checkbox(key="all:cdn:max").value, address(page))
    page = new_page("-u --max:8 --e:2026-09-01 -s:2015")
    check("one nation: not ticked", not page.checkbox(key="all:us:max").value, address(page))


def check_batch11(check: Check) -> None:
    """Batch 11.1: under each chart a menu of formats and Export chart, the file made on the click, the format shared by the tabs."""
    from openpyxl import load_workbook

    at = new_page("--na:ca,us -s:2015 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    captions = [caption for caption, _extension, _every in web.EXPORT_CHOICES]
    menus = {box.key: box for box in at.selectbox if box.key and box.key.startswith("export:")}
    check("a format menu under each chart, the eight formats in order, PNG first",
          sorted(menus) == ["export:cdn", "export:us"] and all(list(box.options) == captions and box.value == "PNG image"
                                                                for box in menus.values()),
          {key: (box.value, len(box.options)) for key, box in menus.items()})
    buttons = sorted(b.proto.id.rsplit("-", 1)[1] for b in at.get("download_button") if b.proto.label == web.EXPORT_LABEL)
    check("an Export chart button under each chart (Download until batch 31.4), its file made on the click",
          buttons == ["download:cdn", "download:us"] and all(b.proto.deferred_file_id for b in at.get("download_button")
                                                             if b.proto.label == web.EXPORT_LABEL), buttons)
    drawing = at.session_state["drawing"]
    finished, chart = drawing.finished, address(at)
    name, kind, data = clicked_download(at, "download:us")
    check("PNG: us_rates_START_END.png, the dots drawn", (name, kind) == ("us_rates_2015-01-01_2026-09-01.png", "image/png")
          and same_dots(data, drawing.pngs["us"]), (name, kind))
    us_data = export.chart_data(drawing.figures["us"], drawing.drawn.for_nation("us"), "us")
    starts = {".jpg": b"\xff\xd8\xff", ".pdf": b"%PDF", ".svg": b"<?xml"}
    mimes = {".png": "image/png", ".jpg": "image/jpeg", ".pdf": "application/pdf", ".svg": "image/svg+xml", ".csv": "text/csv",
             ".tsv": "text/tab-separated-values", ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
    for caption, extension, every in web.EXPORT_CHOICES[1:]:
        laid_out = next(b for b in at.get("download_button") if b.proto.id.endswith("-download:us")).proto.deferred_file_id
        at.selectbox(key="export:us").select(caption)
        # 54.30: a click on the button of the format before, the menu's choice already heard (as Streamlit hears it, before the run).
        now = at.session_state["export_now"]
        held, now["us"] = now["us"], caption
        try:
            _KeptMediaFileManager.last.execute_deferred(laid_out)
            refused = "a file"
        except Exception as failure:  # noqa: BLE001 - what the page writes under the button
            refused = str(failure)
        now["us"] = held
        check(f"{caption} just chosen, the button still the earlier format's: refused, not that format's file",
              f"changed to {caption}; click Export chart again" in refused, refused)
        at.run()
        name, kind, data = clicked_download(at, "download:us")
        wanted = f"{'' if every else 'us_'}rates_2015-01-01_2026-09-01{extension}"
        if extension in starts:
            right = data.startswith(starts[extension])
        elif extension == ".xlsx":
            book = load_workbook(io.BytesIO(data))
            right = book.sheetnames == (["Canada", "United States"] if every else ["United States"])
        else:
            right = data == export.delimited_bytes(us_data, "," if extension == ".csv" else "\t")
        check(f"{caption}: {wanted}, {mimes[extension]}", (name, kind) == (wanted, mimes[extension]) and right, (name, kind, data[:8]))
    check("the other tab's menu shows the format last chosen", at.selectbox(key="export:cdn").value == captions[-1],
          at.selectbox(key="export:cdn").value)
    name, _kind, data = clicked_download(at, "download:cdn")
    check("... and its Export chart gives its own chart's", name == "cdn_rates_2015-01-01_2026-09-01.tsv" and data
          == export.delimited_bytes(export.chart_data(drawing.figures["cdn"], drawing.drawn.for_nation("cdn"), "cdn"), "\t"),
          name)
    check("choosing formats drew nothing, the address unchanged",
          at.session_state["drawing"].finished == finished and address(at) == chart, (address(at), chart))


def check_batch54_tab(check: Check) -> None:
    """54.29: an address naming the comparison opens on its tab, as the window does; any other on the first."""
    shown = "-s:2026-06-01 --e:2026-09-01 --na:ca,us --yield --yields:10y"
    for named, tab in ((f"{shown} --com:10y", "Compare"), (f"{shown} --compare", "Compare"), (shown, "Canada")):
        at = new_page(named)
        check(f"{named.removeprefix(shown).strip() or 'no comparison'} in the address: opened on {tab}", not at.exception
              and at.session_state["tab"] == tab, (at.exception, at.session_state["tab"]))
    at.checkbox(key="flag:compare").check()
    at.run()
    check("... then the comparison ticked by hand: its tab, as before", at.session_state["tab"] == "Compare", at.session_state["tab"])


def chart_bytes(at: AppTest, key: str) -> bytes:
    """What a nation's chart component got in the page's last run (its key holds "chart:KEY:")."""
    return next(c for c in at.get("bidi_component") if f"chart:{key}:" in c.proto.id).proto.bytes


def check_batch112(check: Check) -> None:
    """Batch 11.2: the hover read-out's box; its data after each chart's PNG while it is on; unticked, nothing drawn again."""
    at = new_page("--na:ca,us -s:2015 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    box = at.checkbox(key="flag:hover")
    check("a box Hover read-out, ticked", box.label == "Hover read-out" and box.value, (box.label, box.value))
    drawing = at.session_state["drawing"]
    finished, chart = drawing.finished, address(at)
    sizes = {}
    for key in ("cdn", "us"):
        data = chart_bytes(at, key)
        png = web.png_part(data)
        sizes[key] = (len(png), len(data) - len(png))
        check(f"{key}: the PNG drawn, then the read-out's data", png == drawing.pngs[key] and len(data) > len(png), sizes[key])
        # The data as the page's script unpacks it, against the lines as the window reads them.
        box = at.session_state["drawing"].geometry[key].box
        check(f"{key}: where its axes are, between the picture and the read-out's data (batch 59.2)", all(abs(sent - its) < 0.01 for sent, its in zip(web.axes_part(data), box, strict=True)),
              (web.axes_part(data), box))
        sent = json.loads(zlib.decompress(web.readout_part(data)))
        lines = hover.chart_lines(drawing.figures[key])
        origin, per_day = sent["days_to_x"]
        same = sent["box"] == [round(value, 2) for value in lines.box] and [c["name"] for c in sent["curves"]] == [c.name for c in lines.curves]
        changes_said = 0
        for sent_curve, curve in zip(sent["curves"], lines.curves):
            same &= (sent_curve["texts"], sent_curve["steps"], sent_curve["projected"], sent_curve["quoted"]) == (
                list(curve.texts), curve.steps, curve.projected, curve.quoted)
            # Batch 44: each point's change, its figures and the date it names, as the page's script puts them together
            # (``changeText``) against the window's (``hover.Curve.change_text``).
            same &= (sent_curve["changes"], sent_curve["dated"]) == (list(curve.changes), curve.dated)
            for sent_run, run in zip(sent_curve["runs"], curve.runs):
                days, tenths = np.cumsum(sent_run["d"]), np.cumsum(sent_run["y"])
                same &= (days.tolist() == run.day.tolist() and sent_run["t"] == run.text.tolist()
                         and bool(np.all(np.abs(tenths / 10 - run.y) <= 0.05)) and bool(np.all(np.abs(origin + days * per_day - run.x) < 0.01))
                         and sent_run["until"] == (run.until[1] if run.until is not None else None))
                for index, (change, back) in enumerate(zip(sent_run["c"], sent_run["b"])):
                    said = None if change < 0 else sent_curve["changes"][change] + (
                        "" if sent_curve["dated"] is None else f" {sent_curve['dated']} {hover.date_text(int(days[index]) - back)}")
                    same &= said == curve.change_text(run, index)
                    changes_said += said is not None
        check(f"{key}: the data unpacked are the lines the window reads (days, x from the day, y, texts, changes)", same and changes_said > 0,
              changes_said)
    # Batch 44 added a line to every point read (a change and the date it names): the data grew from about 37 KB a chart
    # to about 60 to 90 KB here, measured 2026-11-11, so the bound moved from a tenth of the PNG to a fifth.
    check("the data a fifth of the PNG or less", all(extra * 5 <= png for png, extra in sizes.values()), sizes)
    at.checkbox(key="flag:hover").uncheck().run()
    check("unticked: nothing drawn again, each chart its PNG and its axes' place, no lines", at.session_state["drawing"].finished == finished
          and all(web.png_part(chart_bytes(at, key)) == drawing.pngs[key] and web.readout_part(chart_bytes(at, key)) == b"" for key in ("cdn", "us")))
    check("unticked: --no-hover in the address and the command line shown", "--no-hover" in address(at)
          and any("--no-hover" in code.value for code in at.code), address(at))
    at.checkbox(key="flag:hover").check().run()
    check("ticked again: the data again, nothing drawn, the address as before", at.session_state["drawing"].finished == finished
          and len(web.readout_part(chart_bytes(at, "us"))) > 1000 and address(at) == chart, address(at))
    page = new_page("--no-hover -s:2015 --e:2026-09-01")
    check("from an address with --no-hover: unticked, no chart's lines sent", not page.checkbox(key="flag:hover").value
          and all(web.png_part(chart_bytes(page, key)) == page.session_state["drawing"].pngs[key] and web.readout_part(chart_bytes(page, key)) == b"" for key in ("cdn", "us")))


class _Rerun(Exception):
    """``st.rerun`` stood in for: the fragment's run ends there, as Streamlit ends it."""


class _StandIn:
    """What ``web._auto_refresh_tick`` uses of Streamlit, stood in for: AppTest runs no fragment's timer."""

    def __init__(self, state: dict) -> None:
        self.session_state = state
        self.captions: list[str] = []
        self.reruns: list[str] = []

    def caption(self, text: str) -> None:
        self.captions.append(text)

    def rerun(self, scope: str = "app") -> None:
        self.reruns.append(scope)
        raise _Rerun


def check_batch113(check: Check) -> None:
    """Batch 11.3 (decision 23): the "Automatic refresh" box and its minutes; greyed where it brings nothing new; the fragment's ticks."""
    # A chart ending today with the quotes on, so a refresh can bring something new: the U.S. yields alone.
    at = new_page("-u --yield -s:2026-06-01")
    check("no exception", not at.exception, at.exception)
    box, minutes = at.checkbox(key="flag:auto-refresh"), at.text_input(key="value:auto-refresh-minutes")
    check("a box Automatic refresh, unticked, not greyed", box.label == "Automatic refresh" and not box.value and not box.disabled,
          (box.label, box.value, box.disabled))
    check("its minutes, greyed while unticked, 5 in grey", minutes.label == "interval, minutes" and minutes.disabled
          and minutes.placeholder == "5", (minutes.label, minutes.disabled, minutes.placeholder))

    def note() -> list[str]:
        return [caption.value for caption in at.caption if caption.value.startswith("Refreshed automatically")]

    check("unticked: no refresh under the charts", not note())
    finished = at.session_state["drawing"].finished
    at.checkbox(key="flag:auto-refresh").check().run()
    check("ticked: nothing drawn again", at.session_state["drawing"].finished == finished)
    check("ticked: --auto-refresh in the address", "--auto-refresh" in address(at), address(at))
    check("ticked: every 5 minutes, said under the charts", note() and "every 5 minutes" in note()[0], note())
    check("ticked: its minutes active", not at.text_input(key="value:auto-refresh-minutes").disabled)
    at.text_input(key="value:auto-refresh-minutes").input("10").run()
    check("10: --au:10 in the address, every 10 minutes, nothing drawn", "--au:10" in address(at)
          and note() and "every 10 minutes" in note()[0] and at.session_state["drawing"].finished == finished, address(at))
    at.text_input(key="value:auto-refresh-minutes").input("4").run()
    check("4: refused, its label red", any("Not drawn" in error.value for error in at.error)
          and at.text_input(key="value:auto-refresh-minutes").label.startswith(":red["), [error.value for error in at.error])
    at.text_input(key="value:auto-refresh-minutes").input("10").run()

    at.checkbox(key="flag:current").uncheck().run()
    box, minutes = at.checkbox(key="flag:auto-refresh"), at.text_input(key="value:auto-refresh-minutes")
    check("the quotes off: both greyed, the tick and text kept", box.disabled and minutes.disabled and box.value and minutes.value == "10")
    check("greyed: --auto-refresh in the address, its minutes not, no refresh", "--auto-refresh" in address(at)
          and "--au:10" not in address(at) and not note(), address(at))
    at.checkbox(key="flag:current").check().run()
    check("the quotes on again: active", not at.checkbox(key="flag:auto-refresh").disabled and note())
    page = new_page("-u --yield -s:2026-01-01 --e:2026-09-01 --au:10")
    check("from an address with an End before today: ticked, greyed", page.checkbox(key="flag:auto-refresh").value
          and page.checkbox(key="flag:auto-refresh").disabled and page.text_input(key="value:auto-refresh-minutes").value == "10")

    # The fragment's own runs, with Streamlit stood in for: AppTest runs no timer.
    original, original_ticker = web.st, web.Ticker
    state = {"auto_laid_out": True}
    stand_in = web.st = _StandIn(state)
    try:
        today = cli.parse_args(["--no-gui", "-u", "--au:10"])

        class Ticker:
            answer = True

            def due(self, _config, now=None):
                return Ticker.answer

        state["auto_ticker"] = Ticker()
        web._auto_refresh_tick(today)
        check("laid out with the page: says how often, nothing else", stand_in.captions and "every 10 minutes" in stand_in.captions[0]
              and not stand_in.reruns and "force_redraw" not in state, stand_in.captions)
        state["auto_laid_out"] = False
        try:
            web._auto_refresh_tick(today)
        except _Rerun:
            pass
        check("its own run, due: a drawing forced, the whole page run again", state.get("force_redraw") is True
              and stand_in.reruns == ["app"], (state.get("force_redraw"), stand_in.reruns))
        state.pop("force_redraw")
        Ticker.answer = False
        web._auto_refresh_tick(today)
        check("its own run, not due: nothing drawn, said", stand_in.reruns == ["app"] and "force_redraw" not in state
              and "no quote has changed" in stand_in.captions[-1], stand_in.captions[-1])
        try:
            web._auto_refresh_tick(replace(today, end=pd.Timestamp("2020-01-02")))
        except _Rerun:
            pass
        check("the day changed (a blank End): the whole page run again, nothing forced", stand_in.reruns == ["app", "app"]
              and "force_redraw" not in state, stand_in.reruns)
    finally:
        web.st, web.Ticker = original, original_ticker


def check_batch117(check: Check) -> None:
    """Batch 11.7: the version, small, first in the sidebar (its top left), as the window shows it."""
    at = new_page("-c -s:2015 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    captions = [caption.value for caption in at.sidebar.caption]
    check("the sidebar's first caption: the version and the commit", bool(captions) and captions[0] == version_text()
          and captions[0].startswith(f"v{ratesplot.__version__}"), captions[:1])


def check_batch247(check: Check) -> None:
    """Batch 24.7: the wheel over a chart; its script's numbers and words, and what a turn sent from the browser does."""
    at = new_page("-c -s:2001 --e:2019")
    check("no exception", not at.exception, at.exception)
    check("the hint names Ctrl and the wheel, in the window's words (batch 52.4)",
          any("Ctrl+wheel: zoom dates" in caption.value for caption in at.caption),
          [caption.value for caption in at.caption][:3])
    script = web._CHART_JS
    check("the chart's script takes Ctrl and the wheel alone (batch 52.4), its pause, factor and words the window's",
          'addEventListener("wheel"' in script and "if (!event.ctrlKey || event.deltaY === 0) return;" in script
          and "pageWheel" not in script and "__" not in script
          and f"const WHEEL_DELAY_MS = {frontend.WHEEL_DELAY_MS};" in script
          and f"const WHEEL_ZOOM_FACTOR = {frontend.WHEEL_ZOOM_FACTOR};" in script
          and f"const WHEEL_WORDS = {json.dumps(frontend.WHEEL_ZOOM_WORDS)};" in script)
    drawing = at.session_state["drawing"]
    width = struct.unpack(">II", drawing.pngs["cdn"][16:24])[0]
    geometry = drawing.geometry["cdn"]
    turn = web._wheel_zoom(drawing, "cdn", {"notches": 2, "x": 0.3})
    check("two notches away, 30 % across: the window's zoom about that place",
          turn == frontend.scale_dates_updates(geometry, frontend.WHEEL_ZOOM_FACTOR ** 2, 0.3 * width), turn)
    check("a place past the picture's edge: kept to it",
          web._wheel_zoom(drawing, "cdn", {"notches": 1, "x": 7}) == web._wheel_zoom(drawing, "cdn", {"notches": 1, "x": 1.0}))
    flung = web._wheel_zoom(drawing, "cdn", {"notches": -1e9, "x": 0.5})
    check("a fling of a billion notches out: the earliest date (1600 since batch 28.3) to today", flung == {"start": "1600-01-01", "end": ""}, flung)
    nothing = [None, {}, {"notches": 2}, {"notches": "two", "x": 0.3}, {"notches": [2], "x": 0.3},
               {"notches": float("nan"), "x": 0.3}, {"notches": float("inf"), "x": 0.3}, {"notches": 0, "x": 0.5}, "2"]
    results = [web._wheel_zoom(drawing, "cdn", wheel) for wheel in nothing]
    check("a turn that is not two numbers, or none: nothing", results == [None] * len(nothing), results)


def check_batch246(check: Check) -> None:
    """Batch 24.6: the settings remembered in a cookie, behind the "Remember my" boxes; an address with a chart first (written as the visit ends since 34.2)."""
    year = 365 * 86400

    def told(line: str, remember: bool) -> dict:
        """What the cookie's keeper is given on every run (batch 34.2) of a visit begun with both boxes ticked: the last good line, marked as today's rule's (batch 38), by its parts, and the boxes; it writes as the visit ends."""
        return {
            "name": web.REMEMBER_COOKIE, "by": web.REMEMBER_BY_COOKIE, "mark": "r5419", "seconds": year,
            "words": {"settings": "--settings:", "settingsBox": "settings-box:off", "choicesBox": "choices-box:off"},
            "parts": {
                "choices": {"text": web._KEPT_LINE_MARK + line if line else line, "keep": remember},
                "settings": {"text": "", "keep": remember},
                "settingsBox": {"text": "" if remember else "settings-box:off", "keep": False},
                "choicesBox": {"text": "" if remember else "choices-box:off", "keep": not remember},
            },
        }

    asked = new_page("-c -s:2015 --e:2026-09-01", heard=None)
    check("an address with a chart: the cookie asked for first, for how the boxes were left (55.3), nothing drawn", not asked.exception and reader_asked(asked) and charts_shown(asked) == 0)
    at = new_page("-c -s:2015 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    boxes = [at.checkbox(key=key) for key in web._REMEMBER]
    check("the boxes, ticked at a visit's start, in the window's words", boxes_of(at) == (True, True) and tuple(box.label for box in boxes) == frontend.REMEMBER_LABELS
          and tuple(box.help for box in boxes) == frontend.REMEMBER_HELPS and ":small[Remember my:]" in [text.value for text in at.sidebar.markdown], [box.label for box in boxes])
    check("one line under them saying what is kept", web._REMEMBER_LINE in [caption.value for caption in at.sidebar.caption])
    check("an address with a chart: drawn once the cookie is known", charts_shown(at) == 1 and not reader_asked(at))
    kept = memory(at)
    check("the chart drawn given to the keeper, ticked: the address's line, for a year",
          kept == told(address(at), True) and address(at) == "--C --start:2015 --end:2026-09-01", kept)
    set_boxes(at, False)
    check("unticked: the keeper told so, nothing drawn again", memory(at) == told(address(at), False) and charts_shown(at) == 1
          and not at.exception, memory(at))
    at.checkbox(key="flag:spreads").check().run()
    check("a chart drawn while unticked: given with the box unticked; the address follows it",
          memory(at) == told(address(at), False) and "--spreads" in address(at), memory(at))
    set_boxes(at, True)
    check("ticked again: the chart shown given, ticked", memory(at) == told(address(at), True), memory(at))
    script = web._MEMORY_JS
    check("the writer encodes the line, writes only a change, and removes the cookie for the defaults' empty line",
          "encodeURIComponent(line)" in script and "if (now.value !== value) write(name, value)" in script and "max-age=0" in script
          and "line === mark ? null" in script)
    reader = web._READER_JS
    check("the reader sends the cookie's value once, \"\" for none or where cookies are refused",
          'setTriggerValue("line", value)' in reader and "catch (error)" in reader and reader.count("setTriggerValue(") == 1)
    check("a value sent decoded as the writer encoded it (spaces, colons, commas, %)",
          web.remembered_line(urllib.parse.quote(web._KEPT_LINE_MARK) + "--C%20--top%3A150%25%20--cdn%3Ayields%3A3m%2C10y") == "--C --top:150% --cdn:yields:3m,10y")
    check("anything but text sent: nothing remembered", [web.remembered_line(sent) for sent in (None, 7, {"line": "-u"}, ["-u"])] == [""] * 4)
    waiting = new_page(heard=None)
    check("no address, the reader not yet answered: it alone is laid out, nothing drawn",
          not waiting.exception and reader_asked(waiting) and charts_shown(waiting) == 0 and memory(waiting) is None
          and any("Looking for the settings remembered" in caption.value for caption in waiting.caption)
          and ("ready" not in waiting.session_state or not waiting.session_state["ready"]),
          [caption.value for caption in waiting.caption])
    check("the boxes' own words no part of the line, and read apart", [(web.remembered_line(urllib.parse.quote(line)), tuple(web.remembered_boxes(urllib.parse.quote(line)))) for line in
          ("r5419 --C settings-box:off", "r5419 choices-box:off", "r5419 --settings:size=1600x1200 settings-box:off choices-box:off", "r5419 --C", "")]
          == [("--C", (False, True)), ("", (True, False)), ("--settings:size=1600x1200", (False, False)), ("--C", (True, True)), ("", (True, True))])
    waiting.session_state["heard"] = urllib.parse.quote(web._KEPT_LINE_MARK + "-u -s:2010 --e:2026-09-01")
    waiting.run()
    check("its answer: the visit starts from it", address(waiting) == "--U --start:2010 --end:2026-09-01" and charts_shown(waiting) == 1,
          address(waiting))
    alone = new_page("pizza")
    warnings = [w.value for w in alone.warning]
    check("nothing remembered, an address that cannot be read: the defaults, and the warning says so",
          address(alone) == "" and any("The default charts are shown instead." in w for w in warnings), warnings)
    kept_line = urllib.parse.quote(web._KEPT_LINE_MARK + "-u -s:2010 --e:2026-09-01")
    bare = new_page(heard=kept_line)
    check("no address: the settings remembered drawn, and the address rewritten to them",
          address(bare) == "--U --start:2010 --end:2026-09-01" and charts_shown(bare) == 1 and not bare.warning,
          (address(bare), [w.value for w in bare.warning]))
    shared = new_page("-c -s:2015 --e:2026-09-01", heard=kept_line)
    check("an address with a chart wins over them, so a shared link draws what it says",
          address(shared) == "--C --start:2015 --end:2026-09-01" and line_given(shared) == web._KEPT_LINE_MARK + address(shared), address(shared))
    bad = new_page("pizza", heard=kept_line)
    warnings = [w.value for w in bad.warning]
    check("an address that cannot be read: reported, and the settings remembered drawn",
          address(bad) == "--U --start:2010 --end:2026-09-01"
          and any("pizza: not an option" in w and "settings remembered from your last visit are shown" in w for w in warnings), warnings)
    both = urllib.parse.quote(web._KEPT_LINE_MARK + "-s:2010 --e:2026-09-01")  # the defaults' nations
    reset = new_page(heard=both)
    button(reset, "Reset").click().run()
    check("Reset while ticked: the defaults given, their empty line removing the cookie as the visit ends",
          address(reset) == "" and memory(reset) == told("", True), memory(reset))
    unticked = new_page(heard=both)
    set_boxes(unticked, False)
    button(unticked, "Reset").click().run()
    check("Reset while unticked: given with the box unticked, so the settings remembered survive it",
          address(unticked) == "" and memory(unticked) == told("", False), memory(unticked))
    spoilt = new_page(heard=urllib.parse.quote("--pizza -c"))
    warnings = [w.value for w in spoilt.warning]
    check("settings remembered that cannot be read: reported, and the defaults drawn (whose drawing removes the cookie)",
          any("--pizza: not an option" in w and "remembered from your last visit could not be used" in w for w in warnings)
          and charts_shown(spoilt) == 3 and line_given(spoilt) == "", warnings)


def check_batch55_3(check: Check) -> None:
    """Batch 55.3: "Remember my: settings, other choices": what the cookie's keeper is told of each part, and how the boxes start (AppTest runs no script: the keeper's own work was checked in Chrome)."""
    settings = "--settings:segment-months=100"

    def quoted(line: str) -> str:
        return urllib.parse.quote(line)

    at = new_page(f"-c -s:2015 --e:2026-09-01 {settings}")
    parts = memory(at)["parts"]
    check("the line in its two parts, the settings apart", not at.exception and parts["settings"]["text"] == settings
          and parts["choices"]["text"] == "r5419 --C --start:2015 --end:2026-09-01" and keeps(at) == (True, True, False, False), parts)
    alone = web._keeper_data(f"r5419 {settings}", frontend.Boxes(), frontend.Boxes())["parts"]
    check("the settings alone changed: the other choices given as nothing, not as their mark", (alone["choices"]["text"], alone["settings"]["text"]) == ("", settings), alone)
    at.checkbox(key=web._REMEMBER.settings).uncheck().run()
    check("“settings” unticked: the other choices still kept, and that box's state with them", keeps(at) == (False, True, True, False)
          and memory(at)["parts"]["settingsBox"]["text"] == "settings-box:off" and sidebar_keeper(at)["remember"] is True, memory(at)["parts"])
    at.checkbox(key=web._REMEMBER.choices).uncheck().run()
    check("both unticked: neither kept, nor the settings' box's state, one of the other choices; that the other is unticked is", keeps(at) == (False, False, False, True)
          and memory(at)["parts"]["choicesBox"]["text"] == "choices-box:off" and sidebar_keeper(at)["remember"] is False, memory(at)["parts"])
    at.checkbox(key=web._REMEMBER.settings).check().run()
    check("“other choices” alone unticked: the settings kept", keeps(at) == (True, False, False, True), keeps(at))
    at.checkbox(key=web._REMEMBER.choices).check().run()
    check("both ticked again, as the visit began: no word of the boxes to keep, what a hidden tab wrote of them put back", keeps(at) == (True, True, False, False), keeps(at))

    # How they start: as this browser kept them, but for a link that names a series.
    line = "--C --start:2015 --end:2026-09-01"
    for name, address_line, heard, expected in (
        ("the bare address, the settings' box kept unticked", None, f"r5419 {line} settings-box:off", (False, True)),
        ("the bare address, the other's", None, f"r5419 {line} choices-box:off", (True, False)),
        ("nothing kept but both unticked: the defaults", None, "r5419 settings-box:off choices-box:off", (False, False)),
        ("an address naming no series", line, "r5419 --U settings-box:off", (False, True)),
        ("?chart=, the defaults' link", "", "r5419 --U choices-box:off", (True, False)),
        ("a link naming a series, another chart kept", f"--policy {line}", "r5419 --U", (False, False)),
        ("a reload of one's own chart", f"--policy {line} {settings}", f"r5419 --policy {line} {settings}", (True, True)),
        ("... its settings not being kept", f"--policy {line} {settings}", f"r5419 --policy {line} settings-box:off", (False, True)),
        ("... its other choices not being kept", f"--policy {line} {settings}", f"r5419 --U {settings} choices-box:off", (True, False)),
        ("a link to one's own chart with other settings", f"--policy {line} {settings}", f"r5419 --policy {line}", (False, True)),
        ("--rem, over what is kept", f"--rem {line}", "r5419 --U settings-box:off choices-box:off", (True, True)),
        ("--no-rem", f"--no-rem {line}", "r5419 --U", (False, False)),
    ):
        page = new_page(address_line, heard=quoted(heard))
        check(f"{name}: {expected}", not page.exception and boxes_of(page) == expected and keeps(page) == (*expected, False, False), (boxes_of(page), keeps(page)))
    page = new_page(None, heard=quoted(f"r5419 {line} {settings} settings-box:off"))
    check("the bare address: both parts drawn from what is kept, whatever the boxes say", f"{settings}" in address(page) and "--C" in address(page), address(page))
    button(page, "Reset").click().run()
    check("Reset leaves the boxes as they are", boxes_of(page) == (False, True), boxes_of(page))
    page = new_page(None, heard=quoted("r5419 settings-box:off"))
    check("a line of a box's word alone: the defaults drawn, nothing said to be wrong", address(page) == "" and not page.warning and boxes_of(page) == (False, True), address(page))


def check_batch281(check: Check) -> None:
    """Batch 28.1: greyed where they would do nothing (Min and Max, the yield terms, the quotes, the projections, Blank, All, Reset); an unticked nation's section gone, its values kept."""

    def disabled(page: AppTest, key: str) -> bool:
        return next(box for box in [*page.checkbox, *page.text_input, *page.button] if box.key == key).disabled

    at = new_page("--na:ca,us --gdp --debt --interest --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    terms = [box.key for box in at.checkbox if box.key and box.key.startswith("choice:cdn:yields:")]
    check("yields off: the yield terms greyed", terms and all(disabled(at, key) for key in terms), terms)
    check("nothing on the yield axis: Min and Max greyed, Top active",
          disabled(at, "value:cdn:min") and disabled(at, "value:cdn:max") and not disabled(at, "value:cdn:top"))
    at.checkbox(key="flag:policy").check()
    at.run()
    check("the policy rate on: Min and Max active, the yield terms still greyed",
          not disabled(at, "value:cdn:min") and not disabled(at, "value:cdn:max") and all(disabled(at, key) for key in terms))
    check("the policy rate drawn", not at.exception and charts_shown(at) == 2, at.exception)

    at = new_page("--C --e:2025-01-01")
    check("Canada alone, End too early for quotes: the quotes and the projections greyed",
          disabled(at, "flag:current") and disabled(at, "flag:projections"), flags(at))
    check("greyed, their ticks kept, and written as they are", flags(at)["current"] and flags(at)["projections"], address(at))
    at.checkbox(key="flag:us").check()
    at.run()
    check("the U.S. ticked: the quotes active (the Treasury's daily values), the projections still greyed",
          not disabled(at, "flag:current") and disabled(at, "flag:projections"))

    at = new_page("--na:ca,us --e:2026-09-01")
    check("the calendar's Blank: greyed for the blank Start, active for the End",
          disabled(at, "blank:start") and not disabled(at, "blank:end"))
    at.text_input(key="value:us:max").input("abc")
    at.run()
    check("a Max its field refuses: its All greyed", disabled(at, "all:us:max") and at.error, [e.value for e in at.error])
    at.text_input(key="value:us:max").input("8")
    at.run()
    check("a Max it takes: its All active", not disabled(at, "all:us:max") and not at.error, [e.value for e in at.error])
    at.checkbox(key="flag:us").uncheck()
    at.run()
    shown = {widget.key for widget in at.text_input}
    check("the U.S. unticked: its section gone, its Max kept",
          "value:us:max" not in shown and at.session_state["value:us:max"] == "8", sorted(key for key in shown if key.startswith("value:")))
    at.checkbox(key="flag:us").check()
    at.run()
    check("ticked again: its section back with its Max", at.text_input(key="value:us:max").value == "8", address(at))
    check("drawn with it", not at.exception and "--us:max:8" in address(at) and charts_shown(at) == 2, address(at))

    check("not at the defaults: Reset active", not button(at, "Reset").disabled)
    button(at, "Reset").click()
    at.run()
    check("at the defaults after Reset: Reset greyed", button(at, "Reset").disabled and not at.exception, address(at))
    check("End blank: the quotes and the projections active",
          not disabled(at, "flag:current") and not disabled(at, "flag:projections"))
    at.checkbox(key="size:lock").uncheck()
    at.run()
    check("the size lock unticked: Reset active", not button(at, "Reset").disabled)


def check_batch28s2(check: Check) -> None:
    """Batch 28.2 and 28.5: Unzoom goes back no further than the last Reset; the chart's link in a box, ?chart= for the defaults."""
    at = new_page("-c -s:2001 --e:2019")
    at.checkbox(key="flag:policy").uncheck()
    at.run()
    button(at, "Reset").click()
    at.run()
    check("a Reset with no zoom or move since: Unzoom greyed, Back possible",
          not enabled(at)["Unzoom"] and enabled(at)["◀ Back"] and flags(at)["policy"], enabled(at))
    button(at, "◀ Earlier").click()
    at.run()
    moved = address(at)
    check("a move after it: Unzoom possible", enabled(at)["Unzoom"] and "--start:" in moved, moved)
    button(at, "Unzoom").click()
    at.run()
    check("Unzoom: the charts after the Reset, the policy rate still ticked, Unzoom greyed",
          address(at) == "--C" and flags(at)["policy"] and not enabled(at)["Unzoom"], (address(at), enabled(at)))
    button(at, "◀ Back").click()
    at.run()
    check("Back after Unzoom: the move again", address(at) == moved, address(at))
    for _ in range(2):  # the move, then the Reset
        button(at, "◀ Back").click()
        at.run()
    check("Back undoes the Reset as before: the policy rate unticked, the dates typed; nothing left to undo",
          not flags(at)["policy"] and "--start:2001" in address(at) and not enabled(at)["◀ Back"] and not enabled(at)["Unzoom"],
          (address(at), enabled(at)))

    page = new_page("-c -s:2001 --e:2019")
    link = "?" + urllib.parse.urlencode({"chart": address(page)})
    codes = [code.value for code in page.code]
    command = next((index for index, value in enumerate(codes) if value.startswith("python ratesplot.py ")), None)
    labels = [block.value for block in page.markdown]
    check("the chart's link in a box with a copy button, under the command line since 31.3, both labelled as in the window"
          " (AppTest gives no address: its query alone)",
          link in codes and command is not None and codes.index(link) == command + 1
          and "**Command line:**" in labels and "**Web page:**" in labels
          and not any("link, to share it" in caption.value for caption in page.caption), (link, codes))
    defaults = new_page("", heard=urllib.parse.quote(web._KEPT_LINE_MARK + "-u -s:2010 --e:2026-09-01"))
    check("?chart= with nothing after it: the defaults, not the settings remembered, and its link ?chart=",
          not defaults.exception and address(defaults) == "" and charts_shown(defaults) == 3 and "?chart=" in [c.value for c in defaults.code],
          (address(defaults), charts_shown(defaults)))
    check("chart_link: the cloud frame's /~/+/ cut; a slash after a bare host; the window's address the page's own",
          web.chart_link("https://ratesplot.streamlit.app/~/+/", ("--C", "--end:2025-01-01"))
          == "https://ratesplot.streamlit.app/?chart=--C+--end%3A2025-01-01"
          and web.chart_link("http://localhost:8501", ()) == "http://localhost:8501/?chart="
          and web.chart_link(WEB_PAGE_ADDRESS, ("--C",)) == "https://ratesplot.streamlit.app/?chart=--C")


def check_batch283(check: Check) -> None:
    """Batch 28.3: dates from 1600-01-01, the earliest a chart shows; one before it refused in its field."""
    at = new_page("-c -s:1600 --e:2019")
    check("Start 1600: drawn, from 1600", not at.exception and charts_shown(at) == 1 and not at.error
          and "--start:1600" in address(at), address(at))
    check("at 1600, Earlier greyed", not enabled(at)["◀ Earlier"], enabled(at))
    check("the calendar's first day 1600-01-01", web._CALENDAR_FIRST == datetime.date(1600, 1, 1), web._CALENDAR_FIRST)
    at.text_input(key="value:start").input("1599-12")
    at.run()
    errors = [e.value for e in at.error]
    check("Start 1599-12: not drawn, its field red, the line naming the earliest date",
          any("Start: start date '1599-12' is before 1600-01-01, the earliest a chart shows" in e for e in errors)
          and at.text_input(key="value:start").label.startswith(":red["), errors)
    at = new_page("-c -s:1700 --e:2019")
    button(at, "Zoom out").click()
    at.run()
    # Twice 319 years is more than the 426 from 1600 to today: the whole of it, and nothing further out.
    check("Zoom out from 1700: from 1600 to today, Earlier and Zoom out greyed", not at.exception
          and address(at) == "--C --start:1600-01-01" and not enabled(at)["◀ Earlier"] and not enabled(at)["Zoom out"],
          (address(at), enabled(at)))


def check_batch284(check: Check) -> None:
    """Batch 28.4: on a narrow screen the page draws 800x800 with larger text; the link and the command line unchanged."""

    def png_size(page: AppTest) -> tuple[int, int]:
        png = chart_elements(page)[0].proto.bytes
        return int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")

    at = new_page("-c --e:2026-09-01")
    check("no word from the page's script: the full-size chart", png_size(at) == (2048, 1536), png_size(at))
    at.session_state[web._NARROW] = True  # what the width's script says on a phone (AppTest runs no script)
    at.run()
    drawn = at.session_state[web._DRAWING].drawn
    captions = [caption.value for caption in at.caption if caption.value.startswith("Drawn")]
    check("narrow: 800x800, the font floor 0.8, the line under the chart saying so",
          png_size(at) == (800, 800) and drawn.font_floor == 0.8 and drawn.font_scale == 0.8
          and any("for a narrow screen: 800 x 800 px and larger text" in c for c in captions), (png_size(at), captions))
    check("narrow: the address, the link and the command line as before", address(at) == "--C --end:2026-09-01"
          and "?chart=--C+--end%3A2026-09-01" in [code.value for code in at.code]
          and "python ratesplot.py --C --end:2026-09-01" in [code.value for code in at.code], address(at))
    at.text_input(key="size:width").input("1200")
    at.run()
    drawn = at.session_state[web._DRAWING].drawn
    check("narrow, a size given: that size, the floor kept",
          (drawn.width_px, drawn.height_px, drawn.font_floor) == (1200, 900, 0.8) and "1200x900" in address(at),
          (drawn.width_px, drawn.height_px, address(at)))
    at.session_state[web._NARROW] = False
    at.run()
    check("wide again: the size given, the floor 0.5", at.session_state[web._DRAWING].drawn.font_floor == 0.5, address(at))
    config = PlotConfig()
    check("for_screen: unchanged when wide; the phone's canvas only at the default size",
          web.for_screen(config, False) == config
          and (web.for_screen(config, True).width_px, web.for_screen(config, True).height_px) == (800, 800)
          and web.for_screen(replace(config, width_px=1600, height_px=1200), True).width_px == 1600)
    # The script itself (AppTest runs none; measured in Chrome 2026-11-03: a
    # window slid 400 px on one side of the limit asked for no run, where it
    # had asked for about 50; across it, one).
    script = web._WIDTH_JS
    check("its script: one listener for the visit, on the page's latest answer, never one per call",
          script.count('addEventListener("resize"') == 1 and "if (!width.listening)" in script
          and "width.page = data.narrow;" in script and "removeEventListener" not in script)


def check_batch291(check: Check) -> None:
    """Batch 29.1: each "?" tip says why its control is greyed and ends with More to its topic; the help view at ?help=TOPIC."""
    at = new_page("-c --yield --e:2026-09-01")
    box = at.checkbox(key="flag:relative")
    check("% of GDP greyed, its tip saying why, then More to its topic", not at.exception and box.disabled
          and "Greyed because it acts on debt, interest, the listed companies' value and the balance of payments, and none is ticked." in box.help
          and box.help.endswith("[More](?help=percent-of-gdp)"), box.help)
    # Every control names a topic since batch 29.3: Regression segments' is
    # taken away for the while, so a control with nothing more to say is
    # still seen to have no More.
    with topic_taken_away("regression"):
        segments = new_page("-c --yield --e:2026-09-01").checkbox(key="flag:regression")
    check("Regression segments greyed, with no topic: why, and no More",
          "Greyed because" in segments.help and "[More]" not in segments.help, segments.help)
    check("a box not greyed: no reason", "Greyed because" not in at.checkbox(key="flag:cdn").help)
    margin = at.text_input(key="value:cdn:prime-margin")
    check("a nation's field greyed: why", margin.disabled and "Greyed because “Mortgage rates” is unticked." in margin.help, margin.help)
    at = new_page("-c --max:8 --e:2026-09-01")
    tick = at.checkbox(key="all:cdn:max")
    check("an “All” with one nation ticked: why it is greyed", tick.disabled and "Greyed because only one nation is ticked." in tick.help,
          tick.help)
    check("the style rule that makes each “?” an ⓘ, scoped to the help buttons",
          'button:is([aria-label^="Help for"], [aria-label="Help"])' in web._INFO_ICON_STYLE and "ⓘ" in web._INFO_ICON_STYLE)
    view = AppTest.from_file(APP, default_timeout=TIMEOUT_SECONDS)
    view.query_params["help"] = "percent-of-gdp"
    view.run()
    check("?help=percent-of-gdp: the topic alone, no control, no chart", not view.exception
          and any("## When the ratio is taken" in block.value for block in view.markdown)
          and not view.checkbox and not view.text_input and not chart_elements(view), [block.value[:40] for block in view.markdown])
    view = AppTest.from_file(APP, default_timeout=TIMEOUT_SECONDS)
    view.query_params["help"] = "../README"
    view.run()
    check("?help= a name no option gives: refused, nothing else read", not view.exception
          and [error.value for error in view.error] == ["There is no help page named “../README”."], [e.value for e in view.error])


def check_batch292(check: Check) -> None:
    """Batch 29.2: the curves', per capita's, the rates' and the nations' tips end with More to their topics; a topic's link to another is the page's own address."""
    at = new_page("-c --e:2026-09-01")
    flags = {"gdp": "gdp", "debt": "debt", "interest": "interest", "per-capita": "per-capita",
             # 29.2b, the rates' pages.
             "yield": "yields", "policy": "policy-rates", "mortgages": "mortgages", "spreads": "spreads", "current": "latest-values",
             # 13.1, inflation; 13.2, constant prices.
             "inflation": "inflation", "constant": "constant-prices",
             # 29.2c, the nations' pages.
             "cdn": "canada", "us": "united-states", "uk": "united-kingdom", "germany": "germany"}
    for name, topic in flags.items():
        box = at.checkbox(key=f"flag:{name}")
        check(f"{name}: its tip ends with More to its topic", not at.exception and box.help.endswith(f"[More](?help={topic})"), box.help[-50:])
    # A list's help is on its label alone (``web._choices_control``).
    labels = {block.value: block.proto.help for block in at.markdown}
    # In Canada's section since batch 50.3: More at Canada's section of the topic.
    for label, topic in (("Yield terms", "yields"), ("Policy rates", "policy-rates"), ("Mortgage terms", "mortgages"), ("Spreads", "spreads")):
        tip = labels.get(f"**{label}**", "")
        check(f"{label}: its label's tip ends with More to its topic, at Canada's section", tip.endswith(f"[More](?help={topic}#canada)"), tip[-50:])
    margin = at.text_input(key="value:cdn:prime-margin")
    check("the prime margin, greyed: its reason, then More to the mortgages' topic, at Canada's section",
          "Greyed because" in margin.help and margin.help.endswith("[More](?help=mortgages#canada)"), margin.help[-80:])
    tracker = new_page("--na:gb --e:2026-09-01").text_input(key="value:uk:tracker-margin")
    check("the UK's tracker margin: More to the mortgages' topic, at the UK's section",
          tracker.help.endswith("[More](?help=mortgages#the-united-kingdom)"), tracker.help[-50:])
    for topic, link in (("yields", "[Yield spreads](?help=spreads)"), ("policy-rates", None), ("mortgages", "[Policy rates](?help=policy-rates)"),
                        ("spreads", "[Bond yields](?help=yields)")):
        view = AppTest.from_file(APP, default_timeout=TIMEOUT_SECONDS)
        view.query_params["help"] = topic
        view.run()
        shown = "\n".join(block.value for block in view.markdown)
        check(f"?help={topic}: a section per nation" + (", its link to another topic" if link else ""), not view.exception
              and all(f"## {nation}" in shown for nation in ("Canada", "The United States", "The United Kingdom", "Germany"))
              and (link is None or link in shown), shown[:60])
    view = AppTest.from_file(APP, default_timeout=TIMEOUT_SECONDS)
    view.query_params["help"] = "latest-values"
    view.run()
    shown = "\n".join(block.value for block in view.markdown)
    check("?help=latest-values: the Treasury's figures and the quotes", not view.exception and "# Latest values" in shown
          and "## The day's quotes, every nation" in shown, shown[:60])
    view = AppTest.from_file(APP, default_timeout=TIMEOUT_SECONDS)
    view.query_params["help"] = "debt"
    view.run()
    shown = "\n".join(block.value for block in view.markdown)
    check("?help=debt: the topic alone, a section per nation", not view.exception and not view.checkbox
          and all(f"## {nation}" in shown for nation in ("Canada", "The United States", "The United Kingdom", "Germany")), shown[:60])
    check("its links to other topics written as the page's own address, followed in the help view",
          "[Debt and interest by level](?help=levels)" in shown and "[As % of GDP](?help=percent-of-gdp)" in shown)
    # 29.2c: each nation's page links to the curves' pages and to the other nations'.
    for topic, title in (("canada", "Canada"), ("united-states", "The United States"), ("united-kingdom", "The United Kingdom"),
                         ("germany", "Germany")):
        view = AppTest.from_file(APP, default_timeout=TIMEOUT_SECONDS)
        view.query_params["help"] = topic
        view.run()
        shown = "\n".join(block.value for block in view.markdown)
        others = [other for other in ("canada", "united-states", "united-kingdom", "germany") if other != topic]
        check(f"?help={topic}: its title, its links to the curves' pages and to the other nations'", not view.exception
              and f"# {title}" in shown.splitlines() and all(f"(?help={curve})" in shown for curve in ("gdp", "debt", "yields", "mortgages"))
              and all(f"(?help={other})" in shown for other in others), shown[:60])


def check_batch293(check: Check) -> None:
    """Batch 29.3: the other controls' tips end with More to their topics; the eight pages, their titles and links."""
    at = new_page("-c --e:2026-09-01")
    tips = {
        "flag:label": "end-labels", "flag:regression": "regression", "value:regression-tolerance": "regression",
        "size:width": "layout", "size:height": "layout", "value:start": "dates", "value:end": "dates",
        # Canada's Top and Bottom at its section of the limits since batch 50.3; Min and Max, every nation's alike, at the top.
        "value:cdn:min": "limits", "value:cdn:max": "limits", "value:cdn:top": "limits#canada", "value:cdn:bottom": "limits#canada",
        "flag:auto-refresh": "auto-refresh", "value:auto-refresh-minutes": "auto-refresh", "flag:projections": "projections",
        "flag:hover": "hover",
    }
    for key, topic in tips.items():
        widget = at.checkbox(key=key) if key.startswith("flag:") else at.text_input(key=key)
        check(f"{key}: its tip ends with More to its topic", not at.exception and widget.help.endswith(f"[More](?help={topic})"),
              widget.help[-50:])
    pages = (
        ("dates", "Start and End (-s, -e)", ("policy-rates", "projections", "latest-values", "limits")),
        ("limits", "Axis limits: Min, Max, Top and Bottom", ("per-capita", "percent-of-gdp", "canada", "germany")),
        ("regression", "Regression segments (--reg)", ("projections", "percent-of-gdp", "limits")),
        ("projections", "Projections to today", ("end-labels", "hover", "per-capita", "latest-values")),
        ("auto-refresh", "Automatic refresh (--au)", ("latest-values",)),
        ("hover", "Hover read-out", ("projections", "latest-values", "end-labels")),
        ("end-labels", "Latest value for each line (-l)", ("projections", "limits", "layout")),
        ("layout", "Size and layout of the chart", ("dates", "limits", "end-labels", "regression")),
        # The earlier pages, linking to the new ones.
        ("latest-values", "Latest values", ("projections", "auto-refresh")),
        ("percent-of-gdp", "As % of GDP (-r)", ("regression", "limits")),
    )
    for topic, title, links in pages:
        view = AppTest.from_file(APP, default_timeout=TIMEOUT_SECONDS)
        view.query_params["help"] = topic
        view.run()
        shown = "\n".join(block.value for block in view.markdown)
        check(f"?help={topic}: its title and its links to {', '.join(links)}", not view.exception
              and f"# {title}" in shown.splitlines() and all(f"(?help={link})" in shown for link in links), shown[:60])
    # Two dollar signs in one Markdown block were a formula to Streamlit
    # (found 2026-10-29): escaped outside code spans, in the tips and the pages.
    check("a dollar sign escaped outside a code span, left inside one",
          web.dollars_shown("(C$ for Canada, $ for the U.S.) `US$`") == "(C\\$ for Canada, \\$ for the U.S.) `US$`")
    top = at.text_input(key="value:cdn:top").help
    check("Top's tip: its “US$ C$” escaped", "US\\$ C\\$" in top and "US$ C$" not in top, top[:120])
    for topic, written in (("levels", "about \\$480 million"), ("limits", "(C\\$ for Canada, \\$ for the U.S.")):
        view = AppTest.from_file(APP, default_timeout=TIMEOUT_SECONDS)
        view.query_params["help"] = topic
        view.run()
        shown = "\n".join(block.value for block in view.markdown)
        check(f"?help={topic}: its dollar signs escaped", written in shown, shown[:60])


def check_batch31(check: Check) -> None:
    """Batch 31: the window and the page alike: the buttons' tips from frontend, as the window's; Export chart, not Download."""
    at = new_page("-c -s:2001 --e:2019")
    tips = {b.label: b.help for b in at.button}
    page = {"Refresh": web.REFRESH_HELP, "Reset": web.RESET_HELP, "◀ Back": web.BACK_HELP, "Unzoom": web.UNZOOM_HELP}
    check("Refresh, Reset, Back and Unzoom: the tips the window's buttons have", not at.exception
          and all(tips.get(label) == text for label, text in page.items()), {label: tips.get(label) for label in page})
    exports = [b for b in at.get("download_button") if b.proto.id.endswith("download:cdn")]
    check("the chart's download button reads Export chart, with the window's tip", len(exports) == 1
          and exports[0].proto.label == "Export chart" and exports[0].proto.help == web.EXPORT_HELP,
          [(b.proto.label, b.proto.help) for b in exports])
    # 31.1: the sidebar width's keeper, whose script puts back the width kept while the box is unticked (AppTest runs no script).
    # 2026-11-11 (Terry): the keeper also widens the sidebar past Streamlit's 600 px, to 800; since 54.11 to the browser
    # window less the charts' 300 px, never under Streamlit's own widest.
    wider = {"widerKey": "ratesplotSidebarWidth", "streamlitWidest": 600, "streamlitShare": 0.9, "minCharts": 300,
             # 56.8: the blocks with a Select button; a link's visit, so closed at its start.
             "blocks": {"openKey": "ratesplotOpenBlocks", "asLeft": False, "chartBlocks": ["country", "commodities", "equities", "companies"], "nothingTicked": False}}
    check("31.1: the sidebar width's keeper laid out, told the box is ticked",
          sidebar_keeper(at) == {"remember": True, "key": "sidebarWidth", **wider}, sidebar_keeper(at))
    set_boxes(at, False)
    check("the box unticked: the keeper told so, nothing drawn", not at.exception
          and sidebar_keeper(at) == {"remember": False, "key": "sidebarWidth", **wider}, sidebar_keeper(at))
    set_boxes(at, True)
    check("ticked again: told so", sidebar_keeper(at) == {"remember": True, "key": "sidebarWidth", **wider}, sidebar_keeper(at))
    check("the line under the box names the width", any("sidebar's width" in caption.value for caption in at.sidebar.caption))
    rules = [element.proto.body for element in at.get("html") if "stSidebar" in element.proto.body]
    check("54.11: the open sidebar's widest the window less the charts' 300 px, never under Streamlit's own", len(rules) == 1
          and ('section[data-testid="stSidebar"][aria-expanded="true"] { max-width: max(min(600px, 90vw), 100vw - 300px) '
               '!important; }') in rules[0], [rule[-160:] for rule in rules])
    # The rule worked out (the script's ``widest`` is the same expression): Streamlit's own in a narrow window.
    widths = {window: web.sidebar_widest(window) for window in (500, 800, 900, 1280, 1920, 2560)}
    check("54.11: the widest in windows 500 to 2560 px: 450, 600, 600, 980, 1620, 2260",
          widths == {500: 450, 800: 600, 900: 600, 1280: 980, 1920: 1620, 2560: 2260}, widths)
    script = web._SIDEBAR_JS
    check("54.11: the script widens to its rule, read at each drag",
          "Math.max(Math.min(streamlitWidest, Math.floor(window.innerWidth * streamlitShare)),\n"
          "                                window.innerWidth - minCharts)" in script
          and "Math.min(width, widest())" in script and "Math.min(width, widest," not in script, script[script.index("const widest"):][:200])
    bad = new_page("-c --start:nonsense")
    check("laid out with no chart drawn too", sidebar_keeper(bad) is not None, sidebar_keeper(bad))


def check_batch324(check: Check) -> None:
    """Batch 32.4: a blank End reaches the last day a policy target drawn holds; the field shows it in grey, the address writes none."""
    later = pd.Timestamp.today().normalize() + pd.Timedelta(days=2)
    real = plotting.policy_target_last
    try:
        plotting.policy_target_last = lambda _key: later  # a change announced to take effect in two days
        at = new_page("--gdp --debt --interest --yield -c --policy -s:2026-06-01")
        drawn = at.session_state[web._DRAWING].drawn
        end = at.text_input(key="value:end")
        check("a blank End, Canada's target drawn: the chart ends on the target's last day, two days ahead",
              not at.exception and drawn.end == later, drawn.end)
        check("… the End field blank, its grey value that day; the address without an End",
              end.value == "" and end.proto.placeholder == f"{later:%Y-%m-%d}" and "--end" not in address(at),
              (end.proto.placeholder, address(at)))
        at = new_page("-c --yield -s:2026-06-01")
        check("no policy rate drawn: the blank End is today",
              at.session_state[web._DRAWING].drawn.end == pd.Timestamp.today().normalize(), at.session_state[web._DRAWING].drawn.end)
    finally:
        plotting.policy_target_last = real


def check_batch34(check: Check) -> None:
    """Batch 34: Go beside the chart's link, opening it in a new tab (34.1); the settings remembered as the visit ends (34.2)."""

    def goes(page: AppTest) -> list[tuple[str, str, str]]:
        return [(go.proto.label, go.proto.url, go.proto.help) for go in page.get("link_button")]

    at = new_page("-c -s:2001 --e:2019")
    link = "?" + urllib.parse.urlencode({"chart": address(at)})
    check("34.1: one Go, opening the link in the box beside it (AppTest gives no address: its query alone), with its tip",
          not at.exception and goes(at) == [("Go", link, web._GO_HELP)] and link in [code.value for code in at.code], goes(at))
    at.checkbox(key="flag:spreads").check().run()
    check("a new drawing: Go opens its link", goes(at) == [("Go", "?" + urllib.parse.urlencode({"chart": address(at)}), web._GO_HELP)]
          and "--spreads" in address(at), goes(at))
    defaults = new_page("")
    check("the defaults: Go opens ?chart=, not the bare address that draws what the browser remembers",
          [url for _, url, _ in goes(defaults)] == ["?chart="], goes(defaults))

    # 34.2: the settings remembered written as the visit ends (AppTest runs no
    # script: what the keeper is given, and the script's parts; its behaviour
    # was checked in Chrome, tab by tab).
    at = new_page("-c -s:2001 --e:2019")
    good = address(at)
    at.text_input(key="value:start").input("nonsense").run()
    kept = memory(at)
    check("34.2: a field that stops the drawing: the keeper still given the last good chart's line",
          not at.exception and at.error and kept is not None and line_given(at) == web._KEPT_LINE_MARK + good and keeps(at)[:2] == (True, True), kept)
    real = web._draw
    try:
        web._draw = lambda config, tokens, job=None: replace(real(config, tokens, job), error="a drawing made to fail")
        failed = new_page("-u -s:2001 --e:2019")
    finally:
        web._draw = real
    check("… and a visit whose only drawing failed: laid out, given none, so nothing is written",
          memory(failed) is not None and line_given(failed) is None and failed.session_state[web._DRAWING].error is not None, memory(failed))
    at = new_page("-c -s:2001 --e:2019")
    for curve in ("yield", "policy", "inflation", "mortgages"):
        at.checkbox(key="flag:" + curve).uncheck().run()
    empty = at.session_state[web._DRAWING]
    check("a chart with no curve (\"no series selected\"): drawn, the keeper given none, so the line before stays",
          not at.exception and empty.error is None and "--no-yield" in address(at) and memory(at) is not None and line_given(at) is None
          and web.kept_line(empty) is None, (address(at), memory(at)))
    at.checkbox(key="flag:debt").check().run()
    check("… and a curve ticked again: its line given", line_given(at) == web._KEPT_LINE_MARK + address(at) and "--debt" in address(at),
          memory(at))
    script = web._MEMORY_JS
    check("the script acts when the page is hidden or left, never on a run", 'addEventListener("pagehide", memory.leave)' in script
          and 'document.visibilityState === "hidden"' in script and script.count("memory.leave()") == 1
          and "if (memory.leave !== undefined) return;" in script, good)
    check("it puts back what was there of a part only while its own mark and write are there; the mark a cookie of its own",
          "last && own.written !== undefined && held[part] === own.written" in script and "const last = now.by === memory.mark;" in script
          and "const marked = writes ? memory.mark : memory.before;" in script
          and web.REMEMBER_BY_COOKIE != web.REMEMBER_COOKIE and web.REMEMBER_BY_COOKIE.startswith(web.REMEMBER_COOKIE))
    check("the boxes' ⓘ and the line under them say the box as you leave decides",
          all("as you leave" in tip for tip in frontend.REMEMBER_HELPS) and "as you leave the page" in web._REMEMBER_LINE)


def check_start_stopped(check: Check) -> None:
    """A visit's start stopped for a rerun after its settings are loaded (2026-11-03): the controls still get their values."""
    from streamlit.proto.WidgetStates_pb2 import WidgetStates
    from streamlit.runtime.scriptrunner_utils.exceptions import RerunException
    from streamlit.runtime.scriptrunner_utils.script_requests import RerunData

    real = web._config_for
    calls: list[int] = []

    def stopped(choices):
        """The first run stopped between the load and the controls, as a request from the browser stops it.

        With the browser's widget states (none yet, as at a visit's start):
        such a rerun clears what the run set from code, where ``st.rerun()``,
        carrying none, does not (``ScriptRunner``: ``on_script_will_rerun``
        only for a rerun with widget states). Until 2026-11-03 this sent the
        boxes to the browser without their values.
        """
        calls.append(1)
        if len(calls) == 1:
            raise RerunException(RerunData(query_string=urllib.parse.urlencode({"chart": chart}), widget_states=WidgetStates()))
        return real(choices)

    chart = f"-c {FOUR} --reg -s:2001 --e:2019"
    web._config_for = stopped
    try:
        at = new_page(chart)
    finally:
        web._config_for = real
    sent = {key: at.checkbox(key=key).proto.set_value for key in ("flag:cdn", "flag:regression", "flag:gdp", *web._REMEMBER)}
    check("stopped after the load: the next run loads them again, each box sent to the browser with its value, ticked",
          not at.exception and len(calls) >= 2 and all(sent.values()) and at.checkbox(key="flag:cdn").value
          and at.checkbox(key="flag:regression").value and at.session_state["ready"] and "--regression" in address(at), (sent, address(at)))
    again = new_page(chart)
    again.checkbox(key="flag:per-capita").check().run()
    check("… and once ready, a later run sends no value of its own (the browser's stands)",
          not again.exception and not again.checkbox(key="flag:cdn").proto.set_value and again.checkbox(key="flag:cdn").value,
          again.checkbox(key="flag:cdn").proto.set_value)
    # A box drawn late, after a run that sends no values (on Community Cloud the boxes' code loads after the first
    # drawing's layout pass), mounts from that run's default: each control's default is its value now (web._now).
    wrong = [box.key for box in again.checkbox if box.key and box.proto.default != box.value]
    wrong += [field.key for field in again.text_input if field.key and field.proto.default != (field.value or "")]
    check(f"every box and field's default its value now ({len(again.checkbox)} boxes, {len(again.text_input)} fields)",
          not again.exception and not wrong and again.text_input(key="value:start").proto.default == "2001", wrong[:8])


# The charts' tabs alone, on Streamlit's own list, with the page's style and script (56.4): nothing drawn, nothing asked.
_TABS_ALONE = """
import sys
sys.path.insert(0, {root!r})
import streamlit as st
from ratesplot import web
st.set_page_config(layout="wide")
keys = st.query_params["keys"].split(",")
st.sidebar.write("the controls")
st.html(web._INFO_ICON_STYLE)
web._lay_tabs_in_rows()
st.header("The tabs")
for tab, key in zip(st.tabs([web._PAGE_TITLES[key] for key in keys], key=web._TAB, on_change="rerun"), keys):
    tab.write(key)
"""
# What the browser shows of them: each tab's width with the gap after it, the room with one more, the rows by their tabs'
# tops, the rows' height, whether the scroll buttons are out, the tab in front and its underline's place under it.
_TABS_READ = """() => {
  const list = document.querySelector('[role="tablist"]'), tabs = [...list.querySelectorAll('[role="tab"]')];
  const gap = parseFloat(getComputedStyle(list).columnGap), rows = {};
  tabs.forEach((tab, i) => (rows[tab.offsetTop] ??= []).push(i));
  const front = tabs.find((tab) => tab.getAttribute("aria-selected") === "true").getBoundingClientRect();
  const line = list.querySelector('[aria-selected="true"] .react-aria-SelectionIndicator').getBoundingClientRect();
  return { widths: tabs.map((tab) => tab.getBoundingClientRect().width + gap), room: list.getBoundingClientRect().width + gap,
           rows: Object.values(rows), height: list.getBoundingClientRect().height, scrolls: list.scrollWidth > list.clientWidth + 1,
           underlined: Math.abs(line.bottom - front.bottom) < 1 && Math.abs(line.left - front.left) < 1 };
}"""

# Its tabs there, the page's style that wraps them and the script that has seen them: each comes by itself, some hundredths of a second
# apart, and a reading in between finds one row (the full run of 13.0, 2026-12-29).
_TABS_LAID = """(tabs) => {
  const list = document.querySelector('[role="tablist"]');
  return list && getComputedStyle(list).flexWrap === "wrap" && list.querySelectorAll('[role="tab"]').length === tabs
         && window.ratesplotTabRows?.tabs.length === tabs;
}"""


def tabs_read(page, width: int | None = None) -> dict:
    """The tabs as the browser shows them (``_TABS_READ``), at ``width`` if given: read until two readings, two frames apart, agree."""
    if width is not None:
        page.set_viewport_size({"width": width, "height": 700})
        page.wait_for_function(f"window.innerWidth === {width}")
    before = None
    for _reading in range(100):
        now = page.evaluate(_TABS_READ)
        if now == before:
            break
        before = now
        page.evaluate("() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => done())))")
    return now


@contextlib.contextmanager
def served_alone(text: str):
    """A Streamlit server showing the script ``text`` alone, a part of the page with nothing drawn, and Chrome: a function that opens a page for each query, all at once (a page takes some 7 s)."""
    from playwright.sync_api import sync_playwright  # noqa: PLC0415 (these groups' alone; it drives the Chrome installed)

    with tempfile.TemporaryDirectory(prefix="ratesplot_") as folder, socket.socket() as held:
        script = Path(folder) / "part_alone.py"
        script.write_text(text, encoding="utf-8")
        held.bind(("127.0.0.1", 0))
        port = held.getsockname()[1]
        held.close()
        server = subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", str(script), "--server.port", str(port), "--server.address", "127.0.0.1",
             "--server.headless", "true", "--browser.gatherUsageStats", "false"],
            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            with sync_playwright() as driver:
                chrome = driver.chromium.launch(channel="chrome")

                def opened(*queries):
                    pages = [chrome.new_page(viewport={"width": 1500, "height": 700}) for _query in queries]
                    for page, query in zip(pages, queries):
                        for _attempt in range(120):  # the server starting
                            try:
                                page.goto(f"http://127.0.0.1:{port}/?{query}", wait_until="commit")
                                break
                            except Exception:  # noqa: BLE001 (refused until it listens)
                                time.sleep(0.25)
                    return pages

                yield opened
                chrome.close()
        finally:
            server.terminate()
            server.wait(20)


@contextlib.contextmanager
def tabs_alone():
    """The charts' tabs alone (``_TABS_ALONE``) in Chrome: a function that opens a page for each list of keys."""
    with served_alone(_TABS_ALONE.format(root=str(ROOT))) as served:

        def opened(*lists):
            pages = served(*(f"keys={','.join(keys)}" for keys in lists))
            for page, keys in zip(pages, lists):
                page.wait_for_function(_TABS_LAID, arg=len(keys), timeout=180_000)
            return pages

        yield opened


# The page's sidebar alone, with the choices of the line in its address, the tab Compare in front: nothing is drawn.
_SIDEBAR_ALONE = """
import sys
sys.path.insert(0, {root!r})
import streamlit as st
from ratesplot import web
st.set_page_config(layout="wide")
if web._READY not in st.session_state:
    st.session_state[web._READY] = True
    web._load_choices(web._choices_from_line(st.query_params["line"])[0])
    st.session_state[web._TICKED] = web.COMPARE_KEY
st.html(web._INFO_ICON_STYLE)
web._controls()
st.header("The sidebar")
"""
# Each block behind a button as the browser shows it: its key, the button's word, how many of its boxes can be seen, its height, the count beside the button.
_BLOCKS_READ = """() => [...document.querySelectorAll('[class*="st-key-BEHIND"]')].map((block) => [
  block.className.match(/st-key-BEHIND([a-z-]+)/)[1], [...block.querySelectorAll("summary .closed, summary .open")].filter((word) => word.offsetParent).map((word) => word.innerText).join("+"),
  [...block.querySelectorAll('[data-testid="stCheckbox"]')].filter((box) => box.offsetParent).length,
  Math.round(block.getBoundingClientRect().height), block.querySelector('[data-testid="stCaptionContainer"]')?.innerText.trim() ?? ""])""".replace("BEHIND", web._BEHIND_KEY)


def check_select_blocks(check: Check) -> None:
    """13.2 (Terry, 2026-12-29): the boxes of Country selection, Commodities and Equities behind a button, "Select" and then "Close", worked by the browser alone; how many are ticked beside it."""
    line = "--na:ca,us --comm:gold --treat --yield --compare --base:us -s:2015 --e:2026-09-01"
    at = new_page(line)
    heads = [element.proto.body for element in at.get("html") if "ratesplot-select" in element.proto.body and "<details" in element.proto.body]
    check("a button in each block's line, the bases' on the tab Compare too, each with both words and a tip", not at.exception and heads == [web._SELECT_HTML.format(title=title, key=key) for key, title in zip(frontend.SELECT_BLOCKS, ("Country selection", "Commodities", "Equities", "Companies", "Commodities"))]
          and all(word in web._SELECT_HTML for word in (">Select<", ">Close<", frontend.SELECT_TIP)), heads)
    counts = [each.value for each in at.sidebar.caption if each.value.startswith("✓")]
    check("how many are ticked: two nations and Compare the nations, gold and Also treat as currency; nothing where none is", counts == ["✓ 3", "✓ 2"], counts)
    button(at, "Reset").click().run()
    counts = [each.value for each in at.sidebar.caption if each.value.startswith("✓")]
    check("... after Reset, which leaves the charts ticked and takes off Compare the nations and Also treat as currency", counts == ["✓ 2", "✓ 1"], counts)
    check("every box laid out all the same, so its tick is kept", {"cdn", "us", "shares-ca", "copper"} <= set(flags(at)), sorted(flags(at))[:5])
    with served_alone(_SIDEBAR_ALONE.format(root=str(ROOT))) as served:
        page, = served("line=" + urllib.parse.quote_plus(line))
        page.wait_for_selector(f".st-key-{web._BEHIND_KEY}base-commodities summary", timeout=180_000)
        page.wait_for_selector("h2:has-text('The sidebar')", timeout=60_000)

        def read() -> dict[str, list]:
            return {key: rest for key, *rest in page.evaluate(_BLOCKS_READ)}

        def press(key: str) -> None:
            page.locator(f".st-key-{web._BEHIND_KEY}{key} summary").click()

        first = read()
        check("as the page opens: “Select” on each, no box to be seen, each a line high", list(first) == list(frontend.SELECT_BLOCKS[:4]) + ["base-commodities"] and "companies" in first
              and all(word == "Select" and boxes == 0 and height < 60 for word, boxes, height, _count in first.values()), first)
        press("country")
        opened = read()
        check("a press: that block's boxes, and “Close”; the others as they were", opened["country"][:2] == ["Close", len(TRUE_NATIONS) + 1]
              and opened["country"][2] > 300 and all(opened[key] == first[key] for key in first if key != "country"), opened)
        page.locator(".st-key-flag-uk label").first.click()
        page.wait_for_function(f"document.querySelector('.st-key-{web._BEHIND_KEY}country [data-testid=\"stCaptionContainer\"]').innerText.includes('4')", timeout=60_000)
        ticked = read()
        check("a box ticked: the page runs, the block stays open, one more is counted", ticked["country"][:2] == opened["country"][:2] and ticked["country"][3] == "✓ 4", ticked["country"])
        press("country")
        press("base-commodities")
        after = read()
        check("“Close”: hidden again, the count as it was; and the bases' own", after["country"] == ["Select", 0, first["country"][2], "✓ 4"] and after["base-commodities"][:2] == ["Close", len(COMMODITY_KEYS)], after)
        page.locator(f".st-key-{web._BEHIND_KEY}equities summary").focus()
        page.keyboard.press("Enter")
        check("by the keyboard too", read()["equities"][:2] == ["Close", len(TRUE_NATIONS)], read()["equities"])
        spoken = [each.inner_text().split() for each in page.locator(".ratesplot-select summary").all()]
        check("each named with its block's title for a screen reader, which the eye isn't shown", [words[0] for words in spoken] == ["Select", "Select", "Close", "Select", "Close"]
              and [" ".join(words[1:]) for words in spoken] == ["Country selection", "Commodities", "Equities", "Companies", "Commodities"]
              and page.locator(".ratesplot-select .whose").first.bounding_box()["width"] <= 1, spoken)


# The page's sidebar with its keeper and what the page says over the charts: nothing is drawn. A visit from a link where the
# query says "link", else one of the visitor's own; "other choices" as its box has it.
_SIDEBAR_KEPT = """
import sys
sys.path.insert(0, {root!r})
import streamlit as st
from ratesplot import web
st.set_page_config(layout="wide")
if web._READY not in st.session_state:
    st.session_state[web._READY] = True
    web._load_choices(web._choices_from_line(st.query_params["line"])[0])
    st.session_state[web._AS_LEFT] = "link" not in st.query_params
    st.session_state[web._TICKED] = web.COMPARE_KEY
st.html(web._INFO_ICON_STYLE)
web._controls()
web._keep_sidebar(web._boxes_now().choices)
if st.session_state.get(web._NOTICE):
    st.info(st.session_state.pop(web._NOTICE))
st.header("Run " + str(st.session_state.setdefault("runs", 0) + 1) + (" nothing ticked" if web._nothing_ticked() else ""))
st.session_state["runs"] += 1
"""


def check_clear_all(check: Check) -> None:
    """56.8 (Terry, 2026-12-30): "Clear all": one drawing for all of a block's boxes; with nothing left ticked the charts stay as they are until the first new tick; on which visits the blocks open as they were left."""
    at = new_page("--na:ca,us --comm:gold --treat --yield --compare -s:2015 --e:2026-09-01")

    def clear(key: str):
        return at.button(key=web._CLEAR_KEY + key)

    def ticks() -> set[str]:
        return {name for name, ticked in web_ticks(at).items() if ticked}

    def told() -> list[str]:
        return [each.value for each in at.info]

    check("a Clear all in every block with a Select button, with its tip: active where a box is ticked, greyed where none is", not at.exception
          and [clear(key).disabled for key in frontend.SELECT_BLOCKS[:4]] == [False, False, True, True] and clear("country").label == "Clear all" and clear("country").help == frontend.clear_tip("country"))
    first = at.session_state[web._DRAWING]
    clear("commodities").click().run()
    second = at.session_state[web._DRAWING]
    check("Commodities cleared: gold and Also treat as currency unticked, the others' charts there, gold's gone", not at.exception and ticks() == {"cdn", "us", "compare"}
          and set(first.pngs) - set(second.pngs) == {"xau"} and clear("commodities").disabled and not told(), (ticks(), sorted(second.pngs), told()))
    line = address(at)
    clear("country").click().run()
    third = at.session_state[web._DRAWING]
    check("Country selection cleared, nothing else ticked: the charts and the address as they were, nothing drawn, and why is said", not at.exception and not ticks() and third.finished == second.finished
          and third.pngs == second.pngs and address(at) == line and told() == [frontend.NOTHING_TICKED] and clear("country").disabled, (ticks(), address(at), told()))
    check("... their nations' sections, the comparison's tab and what is remembered too", {"value:cdn:max", "value:us:max"} <= {field.key for field in at.text_input}
          and any(tab.label == "Compare" for tab in at.tabs) and line.replace(" ", "") in memory(at)["parts"]["choices"]["text"].replace(" ", "") and sidebar_keeper(at)["blocks"]["nothingTicked"], memory(at)["parts"])
    at.text_input(key="value:start").input("2016-01-01").run()
    fourth = at.session_state[web._DRAWING]
    check("... a change of theirs is drawn, the boxes left unticked, and it is said again", not at.exception and fourth.finished != third.finished and set(fourth.pngs) == {"cdn", "us", "compare"}
          and not ticks() and "--start:2016-01-01" in address(at) and told() == [frontend.NOTHING_TICKED], (sorted(fourth.pngs), address(at), told()))
    at.checkbox(key="flag:germany").check().run()
    fifth = at.session_state[web._DRAWING]
    check("the first new tick: its chart alone, its tab in front", not at.exception and ticks() == {"germany"} and set(fifth.pngs) == {"de"} and at.session_state[web._TAB] == "Germany" and not told()
          and not sidebar_keeper(at)["blocks"]["nothingTicked"], (ticks(), sorted(fifth.pngs), told()))
    at.checkbox(key="flag:germany").uncheck().run()
    check("... and the last box can't be unticked by hand, as before", ticks() == {"germany"} and told() == [frontend.NONE_LEFT], (ticks(), told()))
    clear("country").click().run()
    button(at, "Reset").click().run()
    check("Reset meanwhile brings the ticks back, with the charts at its values", not at.exception and ticks() == {"germany"} and not told() and "--start:2016" not in address(at), (ticks(), told(), address(at)))

    at.session_state["flag:france"], at.session_state[web._TICKED] = True, "fr"  # as its tick leaves them, its drawing stopped by the next press
    clear("country").click().run()
    last = at.session_state[web._DRAWING]
    check("a nation ticked, and cleared before its chart is drawn: the charts in sight stay, its own doesn't come", not at.exception and not ticks() and set(last.pngs) == {"de"} and web._TICKED not in at.session_state
          and at.session_state[web._TAB] == "Germany" and told() == [frontend.NOTHING_TICKED], (ticks(), sorted(last.pngs), told()))
    held = frontend.ticks_held({"cdn": True, "gold": True, "compare": True}, {"cdn": True, "germany": True, "compare": False})
    check("... nor is one unticked before the charts are drawn without it among those kept; with none left of both, the charts in sight all", {name for name, on in held.items() if on} == {"cdn"}
          and {name for name, on in frontend.ticks_held({"cdn": True}, {"germany": True}).items() if on} == {"cdn"}, held)
    at.text_input(key="value:start").input("2016-01-01")  # at the defaults Reset is greyed
    at.checkbox(key="flag:compare").check().run()
    noted = at.session_state[web._TICKED] if web._TICKED in at.session_state else None
    button(at, "Reset").click().run()
    check("Compare the nations ticked meanwhile, then Reset: its tab isn't waited for", not at.exception and noted == "compare" and web._TICKED not in at.session_state and ticks() == {"germany"}, (noted, ticks()))

    based = new_page("--na:ca,us --compare:fx --base:xau -s:2015 --e:2026-09-01")
    based.session_state[web._TICKED] = web.COMPARE_KEY
    based.run()
    was = based.button(key=web._CLEAR_KEY + "base-commodities").disabled
    based.button(key=web._CLEAR_KEY + "base-commodities").click().run()
    check("a commodity as the base cleared: the default base, the United States", not based.exception and not was and based.checkbox(key="choice:base-nation:us").value
          and not based.checkbox(key="choice:base-nation:xau").value and based.button(key=web._CLEAR_KEY + "base-commodities").disabled, was)

    # What a visit opens on: from a link closed, from the visitor's own address, as a reload gives it, as they were left.
    kept = urllib.parse.quote(web._KEPT_LINE_MARK + "--nations:ca --start:2015-01-01 --end:2019-01-01")
    own = [as_left(new_page(chart, heard=heard)) for chart, heard in ((None, kept), ("--nations:ca --start:2015-01-01 --end:2019-01-01", kept), ("--nations:us --start:2015-01-01 --end:2019-01-01", kept), ("--nations:ca --start:2015-01-01 --end:2019-01-01", ""))]
    check("as they were left on a bare address and on a reload's, closed from someone else's link", own == [True, True, False, False], own)


def check_open_blocks(check: Check) -> None:
    """56.8 in Chrome: "Clear all" beside "Close" and only there; the blocks open or closed as they were left; the ticks back once the last block is closed with none."""
    line = "line=" + urllib.parse.quote_plus("--na:ca,us --yield --compare --base:us -s:2015 --e:2026-09-01")
    with served_alone(_SIDEBAR_KEPT.format(root=str(ROOT))) as served:
        page, = served(line)

        def ready() -> None:
            page.wait_for_selector(f".st-key-{web._BEHIND_KEY}base-commodities summary", timeout=180_000)
            page.wait_for_function("window.ratesplotBlocks?.told !== undefined", timeout=60_000)
            page.wait_for_selector("h2:has-text('Run')", timeout=60_000)

        def clear(key: str):
            """Block ``key``'s Clear all as it is seen: Streamlit lays a button with a tip out twice, one of the two for a touch screen."""
            return page.locator(f".st-key-{web._CLEAR_KEY}{key} button:visible")

        def shown() -> dict[str, tuple[str, bool]]:
            """Each block's button's word, and whether its Clear all is seen."""
            return {key: (rest[0], clear(key).count() == 1) for key, *rest in page.evaluate(_BLOCKS_READ)}

        def press(key: str) -> None:
            page.locator(f".st-key-{web._BEHIND_KEY}{key} summary").click()

        def again(query: str) -> dict[str, tuple[str, bool]]:
            page.goto(page.url.split("?")[0] + "?" + query)
            ready()
            return shown()

        closed, opened = ("Select", False), ("Close", True)
        ready()
        first = shown()
        check("in Chrome, a first visit: all closed, no Clear all to be seen", list(first) == [*frontend.SELECT_BLOCKS] and set(first.values()) == {closed}, first)
        press("country")
        press("base-commodities")
        after = shown()
        check("a press: Close and Clear all in that block alone", after == {**first, "country": opened, "base-commodities": opened}, after)
        boxes = [each.bounding_box() for each in (page.locator(f".st-key-{web._BEHIND_KEY}country summary"), clear("country"))]
        check("in the sidebar's default width, beside the longest title: on one line, as high as each other, Clear all to the right, inside the sidebar", boxes[1]["x"] > boxes[0]["x"] + boxes[0]["width"] and abs(boxes[0]["y"] - boxes[1]["y"]) <= 2 and abs(boxes[0]["height"] - boxes[1]["height"]) <= 2
              and boxes[1]["x"] + boxes[1]["width"] < page.locator('[data-testid="stSidebar"]').bounding_box()["width"] - 10, boxes)
        found = again(line)
        check("the next visit: those two open as they were left", found == after, found)
        quick = page.context.browser.new_page()  # a storage of its own, so a first visit; its Country selection opened as soon as it is there, before the page's script
        quick.add_init_script("""new MutationObserver((_changes, watch) => {
          const block = document.querySelector('details.ratesplot-select[data-block="country"]');
          if (block) { block.open = true; window.openedEarly = window.ratesplotBlocks === undefined; watch.disconnect(); }
        }).observe(document, { childList: true, subtree: true })""")
        quick.goto(page.url)
        quick.wait_for_function("window.ratesplotBlocks?.told !== undefined", timeout=60_000)
        quick.locator(f".st-key-{web._CLEAR_KEY}country button:visible").click()
        quick.wait_for_selector("h2:has-text('nothing ticked')", timeout=60_000)
        quick.wait_for_timeout(2500)
        check("a block opened before the page's script is there, then cleared: still open and empty", quick.evaluate("window.openedEarly") and quick.evaluate("window.ratesplotBlocks.open.has('country')")
              and "nothing ticked" in quick.locator("h2").last.inner_text(), quick.locator("h2").last.inner_text())
        quick.close()
        found = again(line + "&link")
        check("one from a link: all closed", found == first, found)
        found = again(line)
        check("... left with the box ticked, so that is what is kept", found == first, found)
        press("equities")
        press("commodities")
        found = again(line)
        press("equities")
        page.locator(f".st-key-{web._REMEMBER.choices.replace(':', '-')} label").first.click()
        page.wait_for_function("window.ratesplotBlocks.told.remember === false", timeout=60_000)
        left = again(line)
        check("“other choices” unticked as the visit ends: what was kept before stays", found == left == {**first, "equities": opened, "commodities": opened}, (found, left))
        press("equities")
        press("country")
        clear("country").click()
        page.wait_for_selector("h2:has-text('nothing ticked')", timeout=60_000)
        check("Clear all in Chrome: the block stays open, none counted", shown()["country"] == opened and page.evaluate(_BLOCKS_READ)[0][4] == "", page.evaluate(_BLOCKS_READ)[0])
        press("country")
        page.wait_for_timeout(1500)
        check("closed with nothing ticked, Commodities open: nothing comes back", "nothing ticked" in page.locator("h2").last.inner_text(), page.locator("h2").last.inner_text())
        press("commodities")
        page.wait_for_function("""(key) => document.querySelector(`.st-key-${key}country [data-testid="stCaptionContainer"]`)?.innerText.includes("3")""", arg=web._BEHIND_KEY, timeout=60_000)
        page.wait_for_selector('[data-testid="stAlert"]', timeout=60_000)
        back = page.locator('[data-testid="stAlert"]').all_inner_texts()
        press("country")
        clear("country").click()
        press("country")  # before the page has run and could say that nothing is ticked
        page.wait_for_selector("h2:has-text('Run 5')", timeout=60_000)
        page.wait_for_function("""(key) => document.querySelector(`.st-key-${key}country [data-testid="stCaptionContainer"]`)?.innerText.includes("3")""", arg=web._BEHIND_KEY, timeout=60_000)
        check("... and so with Close pressed at once after Clear all", frontend.TICKS_BACK in page.locator('[data-testid="stAlert"]').inner_text() and page.evaluate("window.ratesplotBlocks.told.blocks.nothingTicked") is False, page.locator("h2").last.inner_text())
        check("the last of them closed: the ticks come back, and why is said", any(frontend.TICKS_BACK in each for each in back), back)


def web_ticks(at: AppTest) -> dict[str, bool]:
    """The boxes of the blocks that give the charts, as the page shows them, by option."""
    return {name: at.checkbox(key="flag:" + name).value for name in frontend.chart_ticks({})}


def as_left(at: AppTest) -> bool:
    """Whether the visit's Select blocks open as they were left, as their keeper is told."""
    return sidebar_keeper(at)["blocks"]["asLeft"]


def check_tab_rows(check: Check) -> None:
    """56.4: the page's tabs in rows by the window's rule, in Chrome on Streamlit's own tabs; one row that scrolls on a phone."""
    from ratesplot.tab_rows import tab_rows  # noqa: PLC0415 (tkinter is loaded only here: the window's rule, to compare with)

    at = new_page("-c --yield --e:2026-09-01")
    told = [json.loads(element.proto.json) for element in at.get("bidi_component") if element.proto.id.endswith("-tab_rows")]
    check("the page lays out the tabs' script, told the commodities' names, the window's share and the phone's width",
          told == [web._tab_rows_data()] and told[0]["share"] == frontend.SHARED_ROW_SHARE and told[0]["narrow"] == web.PHONE_WIDTH_PX
          and told[0]["commodities"] == [frontend.TAB_TITLES[key] for key in PRICED_KEYS], told)
    nations = [nation.key for nation in TRUE_NATIONS]
    goods = list(COMMODITY_KEYS)

    def as_window(keys, seen) -> bool:
        """The rows the browser shows are those the window's rule makes of the same widths in the same room."""
        rows = tab_rows(dict(zip(keys, seen["widths"])), seen["room"])
        return [[keys[i] for i in row] for row in seen["rows"]] == rows

    every = [*nations, *goods, COMPARE_KEY]
    cases = (("two nations and Gold: at most half the room, on one row", [*nations[:2], goods[0], COMPARE_KEY], [4]),
             ("eight nations and Gold: over half, Gold and Compare on a row of their own", [*nations[:8], goods[0], COMPARE_KEY], [8, 2]),
             ("eight nations and no commodity: Compare after the last", [*nations[:8], COMPARE_KEY], [9]),
             ("commodities alone: the first row filled first", [*goods, COMPARE_KEY], None))
    with tabs_alone() as opened:
        page, *others = opened(every, *(keys for _name, keys, _shape in cases))
        seen = {}
        for width in (1500, 2400, 900):
            seen[width] = tabs_read(page, width)
            shape = [len(row) for row in seen[width]["rows"]]
            check(f"every tab, a browser {width} px wide: the window's rows, no scrolling",
                  as_window(every, seen[width]) and not seen[width]["scrolls"] and len(shape) > 1, shape)
        widths = range(720, 3400, 120)
        apart = []
        for width in widths:
            now = tabs_read(page, width)
            if not as_window(every, now):
                apart.append((width, [len(row) for row in now["rows"]]))
        check(f"... and at {len(widths)} widths from 720 to 3,360 px", not apart, apart)
        tabs_read(page, 1500)
        gold = page.locator('[role="tab"]', has_text=frontend.TAB_TITLES[goods[0]]).first
        gold.click()
        page.wait_for_timeout(600)  # the underline slides there
        now = tabs_read(page)
        check("a commodity's tab brought to the front keeps its place, the underline under it",
              now["rows"] == seen[1500]["rows"] and now["underlined"] and gold.get_attribute("aria-selected") == "true")
        phone = tabs_read(page, web.PHONE_WIDTH_PX - 1)
        check("a pixel under the phone's width: one row, which scrolls", len(phone["rows"]) == 1 and phone["scrolls"], len(phone["rows"]))
        check("... at it, rows", as_window(every, tabs_read(page, web.PHONE_WIDTH_PX)))
        for (name, keys, shape), other in zip(cases, others):
            now = tabs_read(other)
            found = [len(row) for row in now["rows"]]
            check(name, as_window(keys, now) and (found == shape if shape else True), found)
        # Eight nations and Gold: the row of their own given up in a wider browser, and taken again.
        other, keys = others[1], cases[1][1]
        other.evaluate("() => { window.faultsSeen = []; window.addEventListener('error', (event) => window.faultsSeen.push(event.message)); }")
        shapes = []
        for width in (2800, 1500, 2800):
            now = tabs_read(other, width)
            shapes.append([len(row) for row in now["rows"]] if as_window(keys, now) else "not the window's rows")
        faults = other.evaluate("window.faultsSeen")
        check("... in a browser 2,800 px wide on the nations' row, and back, with no error of the page's script or its size observer",
              shapes == [[10], [8, 2], [10]] and not faults, (shapes, faults))


def check_line_help(check: Check) -> None:
    """The two lines under the charts (Terry, 2026-10-29): each label's ⓘ, its text and More to its topic; the topics shown."""
    at = new_page("-c -s:2001 --e:2019")
    labels = {block.value: block.proto.help for block in at.markdown}
    for label, text, topic in ((frontend.COMMAND_LINE_LABEL, frontend.COMMAND_LINE_HELP, frontend.COMMAND_LINE_TOPIC),
                               (frontend.WEB_PAGE_LABEL, frontend.WEB_PAGE_HELP, frontend.WEB_PAGE_TOPIC)):
        tip = labels.get(f"**{label}:**", "")
        check(f"“{label}:” has its ⓘ: its text, then More to its topic", not at.exception and tip.startswith(text)
              and tip.endswith(f"[More](?help={topic})"), tip)
        shown = AppTest.from_file(APP, default_timeout=TIMEOUT_SECONDS)
        shown.query_params["help"] = topic
        shown.run()
        check(f"… and ?help={topic} shows its page", not shown.exception and shown.markdown
              and shown.markdown[0].value.startswith(f"# {label}"), [block.value[:40] for block in shown.markdown][:1])


def check_batch30(check: Check) -> None:
    """Batch 30: the master currency's box in each nation's section, one ticked at most, greyed by its rules; the charts converted."""

    def ticks(page: AppTest) -> dict[str, tuple[bool, bool]]:
        """Each master box shown, by nation key: (ticked, greyed)."""
        return {box.key.split(":")[1]: (box.value, box.disabled) for box in page.checkbox if box.key and box.key.startswith("master:")}

    def master_of(page: AppTest) -> str | None:
        return config_from_choices(*sort_tokens(address(page).split())[:2]).master_currency

    at = new_page(f"{FOUR} --na:ca,us -s:2001 --e:2019")
    labels = sorted(box.label for box in at.checkbox if box.key and box.key.startswith("master:"))
    check("a box in each nation's section shown, its own currency's code, none ticked, none greyed", not at.exception
          and labels == ["Use CAD as the master currency", "Use USD as the master currency"]
          and ticks(at) == {"cdn": (False, False), "us": (False, False)}, (labels, ticks(at)))

    def heading_rows(node) -> dict[str, list]:
        """Each nation's heading row (batch 54.4, ``web._RULED_HEAD_KEY``): wrapping, horizontal; its elements, in order."""
        rows = {}
        for child in getattr(node, "children", {}).values():
            proto = getattr(child, "proto", None)
            if proto is not None and str(getattr(proto, "id", "")).count(web._RULED_HEAD_KEY) and proto.id.rsplit(web._RULED_HEAD_KEY, 1)[1] not in frontend.SELECT_BLOCKS:
                flex = proto.flex_container
                rows[proto.id.rsplit(web._RULED_HEAD_KEY, 1)[1]] = [flex.direction == flex.HORIZONTAL, flex.wrap] + [
                    getattr(element, "key", None) or element.value for element in child.children.values()]
            rows |= heading_rows(child)
        return rows

    # Batch 54.4 (Terry, 2026-12-15): the box beside "<nation> only", in a row that wraps on a narrow sidebar.
    check("each nation's box beside its heading, in one row that wraps", heading_rows(at.sidebar) == {
        "cdn": [True, True, "Canada only", "master:cdn:"], "us": [True, True, "United States only", "master:us:"]}, heading_rows(at.sidebar))
    at.checkbox(key="master:us:").check().run()
    check("the U.S.' ticked: --master:USD, Canada's left unticked", not at.exception and master_of(at) == "USD"
          and "--master:USD" in address(at) and ticks(at) == {"cdn": (False, False), "us": (True, False)}, (address(at), ticks(at)))
    drawing = at.session_state["drawing"]
    data = export.chart_data(drawing.figures["cdn"], drawing.drawn.for_nation("cdn"), "cdn")
    us_data = export.chart_data(drawing.figures["us"], drawing.drawn.for_nation("us"), "us")
    check("the Canadian chart in US$: its axis, its exported data's unit; the U.S. chart's as before",
          drawing.figures["cdn"].axes[1].get_ylabel().startswith("Nominal USD (at ") and "US$" in data.units and "C$" not in data.units
          and drawing.figures["us"].axes[1].get_ylabel() == "Nominal USD (Log Scale)" and "US$" in us_data.units,
          (drawing.figures["cdn"].axes[1].get_ylabel(), data.units))
    geometry = drawing.geometry["cdn"]
    _left, top, _right, bottom = geometry.box
    zoomed = frontend.zoom_updates(geometry, drawing.drawn.for_nation("cdn"), geometry.box[0], top + 50, geometry.box[2], bottom - 50)
    check("a zoom on it gives Top and Bottom in U.S. dollars, with the code", geometry.right_currency == "USD"
          and zoomed["top"].startswith("USD") and zoomed["bottom"].startswith("USD"), zoomed)
    at.checkbox(key="master:cdn:").check().run()
    check("Canada's ticked: --master:CAD, the U.S.' unticked", master_of(at) == "CAD"
          and ticks(at) == {"cdn": (True, False), "us": (False, False)}, (address(at), ticks(at)))
    at.checkbox(key="master:cdn:").uncheck().run()
    check("unticked: no master, none ticked", master_of(at) is None and "--master" not in address(at)
          and ticks(at) == {"cdn": (False, False), "us": (False, False)}, (address(at), ticks(at)))

    at = new_page(f"{FOUR} --na:ca,us --master:usd -r -s:2001 --e:2019")
    box = at.checkbox(key="master:us:")
    check("under % of GDP: greyed, keeping its tick, left off the address, its reason in its tip", not at.exception
          and (box.value, box.disabled) == (True, True) and "--master" not in address(at)
          and "Greyed because % of GDP is in effect, and a share of GDP is in no currency." in box.help, (address(at), box.help[-160:]))
    check("its tip ends with More to its topic", box.help.endswith("[More](?help=master-currency)"), box.help[-50:])
    at.checkbox(key="flag:relative").uncheck().run()
    check("-r unticked: no longer greyed, the master back in the address", master_of(at) == "USD"
          and ticks(at)["us"] == (True, False), (address(at), ticks(at)))
    at = new_page(f"{FOUR} -c --master:usd -s:2001 --e:2019")
    check("one nation: Canada's box greyed, the master (the U.S.', unticked) kept for when it is drawn",
          ticks(at) == {"cdn": (False, True)} and "--master" not in address(at)
          and at.session_state["value:master"].upper() == "USD", (address(at), ticks(at)))
    at.checkbox(key="flag:us").check().run()
    check("the U.S. ticked again: its box ticked, the master in effect", master_of(at) == "USD"
          and ticks(at) == {"cdn": (False, False), "us": (True, False)}, (address(at), ticks(at)))
    button(at, "Reset").click().run()
    check("Reset: no master", not at.exception and master_of(at) is None and not any(t for t, _g in ticks(at).values()), ticks(at))

    view = AppTest.from_file(APP, default_timeout=TIMEOUT_SECONDS)
    view.query_params["help"] = "master-currency"
    view.run()
    shown = "\n".join(block.value for block in view.markdown)
    check("?help=master-currency: its title and its links", not view.exception and "# The master currency" in shown.splitlines()
          and all(f"(?help={link})" in shown for link in ("percent-of-gdp", "limits", "end-labels", "hover", "regression")), shown[:60])


def check_batch134(check: Check) -> None:
    """Batch 13.4: "Seas. adj." under "Price index (CPI)", greyed while that is unticked and with the UK alone, ticked and unticked freely; its ⓘ."""
    sa = "choice:cpi-adjustment:sa"

    def state(page: AppTest) -> tuple[bool, bool, bool]:
        """(“Price index (CPI)” ticked, “Seas. adj.” ticked, “Seas. adj.” greyed)."""
        return page.checkbox(key="flag:cpi").value, page.checkbox(key=sa).value, page.checkbox(key=sa).disabled

    def drawn(page: AppTest) -> tuple[bool, bool]:
        """What the address draws: (the price index, seasonally adjusted)."""
        config = config_from_choices(*sort_tokens(address(page).split())[:2])
        return config.price_index, config.price_index_adjusted

    at = new_page("-c -s:2015 --e:2019")
    box = at.checkbox(key=sa)
    check("“Seas. adj.” shown, unticked, greyed while “Price index (CPI)” is unticked, why in its tip", not at.exception
          and box.label == "Seas. adj." and state(at) == (False, False, True)
          and "Greyed because “Price index (CPI)” is unticked." in box.help, (state(at), box.help[-160:]))
    check("both tips end with More to the price index's topic", at.checkbox(key="flag:cpi").help.endswith("[More](?help=price-index)")
          and box.help.endswith("[More](?help=price-index)"), (at.checkbox(key="flag:cpi").help[-50:], box.help[-50:]))
    at.checkbox(key="flag:cpi").check().run()
    check("“Price index (CPI)” ticked: --cpi, “Seas. adj.” no longer greyed, no reason in its tip", not at.exception
          and state(at) == (True, False, False) and drawn(at) == (True, False) and "--cpi" in address(at).split()
          and "Greyed because" not in at.checkbox(key=sa).help, (address(at), state(at)))
    at.checkbox(key=sa).check().run()
    check("“Seas. adj.” ticked: --cpi:sa, the index seasonally adjusted", not at.exception and state(at) == (True, True, False)
          and drawn(at) == (True, True) and "--cpi:sa" in address(at).split(), (address(at), state(at)))
    at.checkbox(key=sa).uncheck().run()
    check("“Seas. adj.” unticked again, freely, writing nothing: --cpi alone", not at.exception and state(at) == (True, False, False)
          and drawn(at) == (True, False) and "--cpi:sa" not in address(at) and not at.info, (address(at), [i.value for i in at.info]))
    at.checkbox(key=sa).check().run()
    at.checkbox(key="flag:cpi").uncheck().run()
    check("“Price index (CPI)” unticked: “Seas. adj.” greyed, the index not drawn, neither in the address", not at.exception
          and state(at)[0] is False and state(at)[2] and drawn(at) == (False, False) and "--cpi" not in address(at), (address(at), state(at)))

    at = new_page("--gdp --debt --interest --yield --na:gb --cpi:sa -s:2015 --e:2019")
    box = at.checkbox(key=sa)
    check("the UK alone: “Seas. adj.” greyed, left off the address, why in its tip", not at.exception and state(at)[0] and state(at)[2]
          and "--cpi:sa" not in address(at) and "the ONS publishes no seasonally adjusted price index" in box.help,
          (address(at), state(at), box.help[-200:]))
    at.checkbox(key="flag:cdn").check().run()
    check("Canada ticked beside it: no longer greyed, --cpi:sa back in the address", not at.exception
          and state(at) == (True, True, False) and drawn(at) == (True, True), (address(at), state(at)))

    view = AppTest.from_file(APP, default_timeout=TIMEOUT_SECONDS)
    view.query_params["help"] = "price-index"
    view.run()
    shown = "\n".join(block.value for block in view.markdown)
    check("?help=price-index: its title, and “Seas. adj.” in it", not view.exception and "# Price index (CPI)" in shown.splitlines()
          and "Seas. adj." in shown, shown[:60])


def check_batch135(check: Check) -> None:
    """Batch 13.5: "Population", one of it and "Price index (CPI)" at a time; the regression segments not greyed with it alone; its ⓘ and page; the two beside an amount refused in an address."""

    def ticked(page: AppTest) -> tuple[bool, bool]:
        """(“Price index (CPI)” ticked, “Population” ticked)."""
        return page.checkbox(key="flag:cpi").value, page.checkbox(key="flag:population").value

    def drawn(page: AppTest) -> tuple[bool, bool]:
        """What the address draws: (the price index, the population)."""
        config = config_from_choices(*sort_tokens(address(page).split())[:2])
        return config.price_index, config.population

    at = new_page(f"{FOUR} -c -s:2015 --e:2019")
    box = at.checkbox(key="flag:population")
    check("“Population” shown, unticked, not greyed, its tip ending with More to its page", not at.exception
          and box.label == "Population" and not box.value and not box.disabled and box.help.endswith("[More](?help=population)"),
          (box.label, box.value, box.disabled, box.help[-60:]))
    box.check().run()
    check("ticked: --population in the address, the population drawn", not at.exception and drawn(at) == (False, True)
          and "--population" in address(at).split(), address(at))
    at.checkbox(key="flag:cpi").check().run()
    check("“Price index (CPI)” ticked: “Population” unticked, --cpi alone", not at.exception and ticked(at) == (True, False)
          and drawn(at) == (True, False) and "--population" not in address(at), (address(at), ticked(at)))
    at.checkbox(key="choice:cpi-adjustment:sa").check().run()
    at.checkbox(key="flag:population").check().run()
    check("“Population” ticked: “Price index (CPI)” unticked, “Seas. adj.” greyed, neither in the address", not at.exception
          and ticked(at) == (False, True) and drawn(at) == (False, True) and "--cpi" not in address(at)
          and at.checkbox(key="choice:cpi-adjustment:sa").disabled, (address(at), ticked(at)))

    at = new_page("--yield -c --pop --no-gdp --no-debt --no-interest -s:2015 --e:2019")
    check("alone on the right axis: the regression segments not greyed; per capita, Top and Bottom are", not at.exception
          and not at.checkbox(key="flag:regression").disabled and at.checkbox(key="flag:per-capita").disabled
          and at.text_input(key="value:cdn:top").disabled, at.checkbox(key="flag:regression").disabled)
    at.checkbox(key="flag:population").uncheck().run()
    check("unticked again: the regression segments greyed", not at.exception and at.checkbox(key="flag:regression").disabled)

    # Since batch 14.1 the two together are refused only beside an amount (check_batch141).
    at = new_page("-c --cpi --pop --debt -s:2015 --e:2019")
    check("--cpi --pop --debt in an address: reported, as -r -p is, and the defaults drawn",
          not at.exception and any("--cpi and --population cannot both be drawn" in block.value for block in at.warning)
          and not at.checkbox(key="flag:cpi").value and not at.checkbox(key="flag:population").value,
          [block.value for block in at.warning])


def check_batch142(check: Check) -> None:
    """Batch 14.2: "Exchange rates": in the address and drawn; the outermost kind unticked where a third is ticked; greyed with one nation; three kinds in an address reported; its help view."""

    def ticked(page: AppTest) -> tuple[bool, bool, bool, bool]:
        """(“Aggregate public debt”, “Price index (CPI)”, “Population”, “Exchange rates”) ticked."""
        return tuple(page.checkbox(key=f"flag:{name}").value for name in ("debt", "cpi", "population", "fx"))

    at = new_page("--na:ca,us --fx -s:2015 --e:2019")
    check("the exchange rates alone: ticked, in the address, drawn", not at.exception and ticked(at) == (False, False, False, True)
          and "--fx" in address(at).split() and config_from_choices(*sort_tokens(address(at).split())[:2]).fx,
          (address(at), ticked(at)))
    check("its box enabled with two nations", not at.checkbox(key="flag:fx").disabled)
    # Batch 54.2: the master's boxes live with the rates alone (no amount drawn); USD ticked, Canada's chart one line.
    check("the master's boxes live with the rates alone", not at.checkbox(key="master:cdn:").disabled
          and not at.checkbox(key="master:us:").disabled)
    at.checkbox(key="master:us:").check().run()
    check("USD the master with the rates alone: in the address", not at.exception and "--master:USD" in address(at).split(), address(at))
    at.checkbox(key="master:us:").uncheck().run()
    at.checkbox(key="flag:cpi").check().run()
    check("“Price index (CPI)” ticked: the rates kept", not at.exception and ticked(at) == (False, True, False, True), ticked(at))
    at.checkbox(key="flag:population").check().run()
    check("“Population” ticked beside both: “Exchange rates”, the outermost, unticked", not at.exception
          and ticked(at) == (False, True, True, False) and "--fx" not in address(at).split(), (address(at), ticked(at)))
    at.checkbox(key="flag:fx").check().run()
    at.checkbox(key="flag:debt").check().run()
    check("“Exchange rates” ticked, then debt: the population, then the rates unticked", not at.exception
          and ticked(at) == (True, True, False, False), ticked(at))
    at.checkbox(key="flag:us").uncheck().run()
    check("one nation ticked: “Exchange rates” live, as the metals' boxes wait on it (54.14)",
          not at.exception and not at.checkbox(key="flag:fx").disabled)

    at = new_page("-c --fx --cpi --pop -s:2015 --e:2019")
    check("--fx --cpi --pop in an address: reported, as -r -p is, and the defaults drawn",
          not at.exception and any("--cpi, --population and --fx cannot all be drawn" in block.value for block in at.warning),
          [block.value for block in at.warning])

    view = AppTest.from_file(APP, default_timeout=TIMEOUT_SECONDS)
    view.query_params["help"] = "exchange-rates"
    view.run()
    shown = "\n".join(block.value for block in view.markdown)
    check("?help=exchange-rates: its title and its sources", not view.exception and "# Exchange rates" in shown.splitlines()
          and "DEXCAUS" in shown, shown[:200])


def check_batch141(check: Check) -> None:
    """Batch 14.1: two kinds of unit on the right at most: "Price index (CPI)" and "Population" together with no amount; an amount ticked unticks the population; the two in an address drawn."""

    def ticked(page: AppTest) -> tuple[bool, bool, bool]:
        """(“Aggregate public debt” ticked, “Price index (CPI)” ticked, “Population” ticked)."""
        return tuple(page.checkbox(key=f"flag:{name}").value for name in ("debt", "cpi", "population"))

    def drawn(page: AppTest) -> tuple[bool, bool, bool]:
        """What the address draws: (debt, the price index, the population)."""
        config = config_from_choices(*sort_tokens(address(page).split())[:2])
        return config.include_debt, config.price_index, config.population

    at = new_page("-c --cpi -s:2015 --e:2019")
    check("the price index alone on the right", not at.exception and ticked(at) == (False, True, False), (address(at), ticked(at)))
    at.checkbox(key="flag:population").check().run()
    check("“Population” ticked: “Price index (CPI)” kept, both in the address and drawn", not at.exception
          and ticked(at) == (False, True, True) and drawn(at) == (False, True, True)
          and {"--cpi", "--population"} <= set(address(at).split()), (address(at), ticked(at)))
    at.checkbox(key="flag:debt").check().run()
    check("“Aggregate public debt” ticked beside both: “Population” unticked, the index kept", not at.exception
          and ticked(at) == (True, True, False) and drawn(at) == (True, True, False) and "--population" not in address(at),
          (address(at), ticked(at)))

    at = new_page("-c --cpi --pop -s:2015 --e:2019")
    check("--cpi --pop in an address: both ticked and drawn, nothing reported", not at.exception and not at.warning
          and ticked(at) == (False, True, True) and drawn(at) == (False, True, True), [block.value for block in at.warning])

    view = AppTest.from_file(APP, default_timeout=TIMEOUT_SECONDS)
    view.query_params["help"] = "population"
    view.run()
    shown = "\n".join(block.value for block in view.markdown)
    check("?help=population: its title and its links", not view.exception and "# Population" in shown.splitlines()
          and all(f"(?help={link})" in shown for link in ("per-capita", "regression", "price-index")), shown[:60])


def check_batch133(check: Check) -> None:
    """Batch 13.3: the real yields as terms of their own: each nation offers its own, none ticked at the start; a box ticked is in the address and drawn; the spread of nominal less real; the help."""
    at = new_page("--na:ca,us,gb,de --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    keys = {box.key for box in at.checkbox if box.key}
    offered = {
        nation: {key.rsplit(":", 1)[1] for key in keys if key.startswith(f"choice:{nation}:yields:r")}
        for nation in NATION_KEYS
    }
    check("each nation offers its own real terms", offered == {
        "cdn": {"r30"}, "us": {"r5", "r7", "r10", "r20", "r30"}, "uk": {"r5", "r7", "r10", "r20", "r30"}, "de": {"r5", "r7", "r10"},
        "fr": set(),  # unticked, and with no real yields
        "pt": set(),
        "it": set(),
        "es": set(),
        "nl": set(),
        "jp": set(),
        "au": set(),
        "fi": set(),
        "ie": set(),
        "dk": set(),
        "no": set(),
        "kr": set(),
        "in": set(),
        "cn": set(),
        "mx": set(),  # unticked
        "za": set(),
        "br": set(),  # unticked
        "ch": set(),
        "se": set(),
        "nz": set(),
        "is": set(),
        "pl": set(),
        "cz": set(),
        "hu": set(),
        "ro": set(),
        "eu": set(),
    }, offered)
    check("none ticked at the start (54.19; r30 where a nation had it since batch 50.2)",
          not any(at.checkbox(key=f"choice:{nation}:yields:{term}").value for nation, terms in offered.items() for term in terms))
    check("a box's caption is its term", at.checkbox(key="choice:us:yields:r10").label == "r10", at.checkbox(key="choice:us:yields:r10").label)
    check("the row captioned “real”, in each of the four sections", sum(block.value == "real" for block in at.markdown) == 4, [block.value for block in at.markdown][:12])
    check("… in the text's own colour, not a grey caption (batch 50.1)", not any(block.value == "real" for block in at.caption))
    sections = [header.value for header in at.subheader if header.value.endswith(" only")]
    heads = [block for block in at.markdown if block.value == "**Axis limits**"]
    check("“Axis limits” over each section's limits, with its help and More (batch 50.1)", sections and len(heads) == len(sections) and all(
        frontend.LIMITS_HELP in block.proto.help and "?help=limits" in block.proto.help for block in heads), (len(heads), sections))
    labels = [block.value for block in at.markdown if "by level" in block.value]
    check("the levels' label in Terry's words, in each section", labels.count("**Debt and interest by level**") == len(sections), labels[:4])
    at.checkbox(key="choice:us:yields:r10").check().run()
    tokens = address(at).split()
    config = config_from_choices(*sort_tokens(tokens)[:2])
    check("r10 ticked for the U.S.: in the address, drawn with its 10-year, the others' charts unchanged",
          not at.exception and drawn_config(config, "us").yield_terms == ("10y", "r10")
          and "r10" not in drawn_config(config, "cdn").yield_terms, address(at))
    at = new_page("--gdp --debt --interest -u --y:r10 --e:2026-09-01")
    check("an address of a real yield alone: its box ticked, the others not, and it draws",
          not at.exception and at.checkbox(key="choice:us:yields:r10").value and not at.checkbox(key="choice:us:yields:10y").value)
    at = new_page("--gdp --debt --interest -u --y:10,r10 --sp:10y-r10 --e:2026-09-01")
    spread = [box for box in at.checkbox if box.key and box.key.startswith("choice:us:spread-pairs:") and "r10" in box.key]
    check("a spread of nominal less real: a box of its own, ticked", not at.exception and len(spread) == 1 and spread[0].value, [box.key for box in spread])
    view = new_page("--e:2026-09-01")
    view.query_params["help"] = "yields"
    view.run()
    shown = "\n".join(block.value for block in view.markdown)
    check("?help=yields: its section on the real yields, each nation's source",
          not view.exception and "## Real yields" in shown and all(word in shown for word in ("DFII10", "Real Return Bonds", "real spot curve", "inflation-linked")), shown[:60])


def check_wait_colour(check: Check) -> None:
    """The wait line and its icon in fuchsia (batch 40.2; a drawing's line is seen only in a browser, so its colour live too)."""
    check("the wait line's colour is fuchsia", web.WAIT_COLOUR == "#FF00FF", web.WAIT_COLOUR)
    check("the wait icon is drawn in it", "color: #FF00FF" in web._WAIT_ICON, web._WAIT_ICON)


def check_front_first(check: Check) -> None:
    """54.39: the tab in front drawn first and shown while the others are drawn; a chart nothing of whose own changed kept; Refresh draws all."""
    line = "--na:ca,us,gb --yields:10y --compare:density -s:2001 --e:2019 --no-cur"
    began: list[str] = []
    gate = threading.Event()
    gate.set()
    original = web.build_figure

    def build(chart, dated):
        if began:  # the first chart of a drawing goes through; the others wait for the gate
            gate.wait(TIMEOUT_SECONDS)
        http.stop_if_left_behind()
        began.append(chart.key)
        return original(chart, dated)

    def ids(at) -> dict[str, str]:
        return {re.search(r"-chart:(\w+):", element.proto.id)[1]: element.proto.id for element in chart_elements(at)}

    def said(at) -> list[str]:
        return [block.value for block in [*at.markdown, *at.caption]]

    web.build_figure = build
    try:
        gate.clear()
        with not_followed():
            at = new_page(line)
            job = at.session_state[web._JOB]
            check("an address naming the comparison: its chart alone drawn, and shown at once", not at.exception and began == ["compare"] and list(ids(at)) == ["compare"],
                  (at.exception, began, list(ids(at))))
            check("... its tab in front, a tab for each of the others", at.session_state[web._TAB] == web._PAGE_TITLES["compare"]
                  and at.session_state[web._DRAWING].pending == ("cdn", "us", "uk"), (at.session_state[web._TAB], at.session_state[web._DRAWING].pending))
            check("... they say their charts are being drawn, and the line above says so in grey, not that one waits",
                  said(at).count(web._BEING_DRAWN) == 3 and any("The other tabs are being drawn" in text and web.OTHERS_COLOUR in text for text in said(at))
                  and not any("Please wait" in text for text in said(at)), said(at))
            check("... its Export chart ready", len([b for b in at.get("download_button") if b.proto.label == web.EXPORT_LABEL]) == 1)
            check("... the address and the controls as drawn", "density" in address(at) and at.session_state["value:start"] == "2001", address(at))
            front = ids(at)["compare"]
            at.session_state[web._TAB] = web._PAGE_TITLES["uk"]  # a click on a tab, Canada's chart begun meanwhile
            at.run()
            check("another tab gone to: named to the worker", job.front == "uk" and at.session_state[web._JOB] is job, job.front)
            gate.set()
            # At once, or after Canada's where that was begun before the click reached the worker.
            check("... which draws it next, then the rest", job.done.wait(TIMEOUT_SECONDS)
                  and began in (["compare", "uk", "cdn", "us"], ["compare", "cdn", "uk", "us"]), began)
            at.session_state[web._TAB] = web._PAGE_TITLES["compare"]
            at.run()
        drawing = at.session_state[web._DRAWING]
        check("all drawn: every chart shown, the line gone, the first chart left as it was in the browser", not at.exception
              and set(ids(at)) == {"cdn", "us", "uk", "compare"} and ids(at)["compare"] == front and not drawing.pending and web._JOB not in at.session_state
              and not any("being drawn" in text for text in said(at)), (ids(at), said(at)[:6]))

        before, began[:] = ids(at), []
        at.checkbox(key="choice:compare-measure:population").check().run()
        after = at.session_state[web._DRAWING]
        check("the measure compared changed: the comparison drawn alone, the nations' charts left as they are", began == ["compare"]
              and ids(at)["cdn"] == before["cdn"] and ids(at)["us"] == before["us"] and ids(at)["compare"] != before["compare"]
              and after.pngs["cdn"] is drawing.pngs["cdn"] and after.figures["us"] is drawing.figures["us"], (began, address(at)))
        check("... the log says which were kept, and holds what was said as they were drawn", "Kept as drawn before" in after.log
              and "--- kept from the drawing at" in after.log and after.log.count("--- drawing") == 2, after.log)
        kept_png = after.pngs["us"]
        with contextlib.redirect_stdout(io.StringIO()), http.drawing_downloads():
            afresh = web.png_bytes(original(next(each for each in CHARTS if each.key == "us"), after.drawn))
        check("... a chart kept, byte for byte as drawn afresh with the new choices", afresh == kept_png)

        # A change while the others are being drawn: what was drawn is kept, the rest left behind.
        began[:] = []
        gate.clear()
        with not_followed():
            at.text_input(key="value:start").input("2003").run()
            left = at.session_state[web._JOB]
            check("Start changed: the comparison, in front, drawn and shown, the others behind it", began == ["compare"] and at.session_state[web._DRAWING].pending == ("cdn", "us", "uk"), began)
            # The chart begun behind it is let go once the next run has left the drawing behind.
            threading.Thread(target=lambda: left.stopped.wait(TIMEOUT_SECONDS) and gate.set(), daemon=True).start()
            at.checkbox(key="flag:label").uncheck().run()
        at.run()
        check("the choices changed meanwhile: the drawing left behind, every chart drawn once more by the last",
              left.stopped.is_set() and left.done.wait(10) and began == ["compare", "compare", "cdn", "us", "uk"], began)

        # A drawing left behind that has ended before the page looks at it: what it had not drawn is not taken for kept.
        began[:] = []
        gate.clear()
        with not_followed():
            at.text_input(key="value:start").input("2005").run()
            left = at.session_state[web._JOB]
            left.leave_behind()
            gate.set()
            ended = left.done.wait(TIMEOUT_SECONDS)
            as_left = left.so_far()
        check("a drawing left behind, ended: the charts it had not drawn still to be drawn, none of them kept from before",
              ended and as_left.pending == ("cdn", "us", "uk") and list(as_left.pngs) == ["compare"] and list(as_left.made) == ["compare"], (as_left.pending, list(as_left.pngs)))
        began[:] = []
        at.run()
        check("... the page run again: those drawn, the one it had drawn kept", began == ["cdn", "us", "uk"]
              and set(ids(at)) == {"cdn", "us", "uk", "compare"} and not at.session_state[web._DRAWING].pending, began)

        began[:] = []
        released: list[int] = []
        ask_failed_again = http.ask_failed_again
        http.ask_failed_again = lambda *_host: released.append(1) or []
        try:
            button(at, "Refresh").click().run()
        finally:
            http.ask_failed_again = ask_failed_again
        check("Refresh: every chart drawn again, and what failed asked again", began == ["compare", "cdn", "us", "uk"] and released == [1], (began, released))
    finally:
        gate.set()
        web.build_figure = original


def check_batch35(check: Check) -> None:
    """Batch 35: the drawing on a worker, the wait line gone once it is drawn; a run going back to it, or stopping it; the date buttons' reasons; the right-drag."""
    at = new_page("-c -s:2001 --e:2019")
    drawing = at.session_state[web._DRAWING]
    check("drawn on a worker: no exception, its charts kept, its job gone", not at.exception and drawing.pngs and web._JOB not in at.session_state, at.exception)
    check("the wait line is off the page once drawn", not any("Please wait" in block.value for block in at.markdown), [block.value for block in at.markdown][:5])
    check("no spinner of Streamlit's, and no word of another visitor", not at.get("spinner") and not any("visitor" in block.value for block in [*at.markdown, *at.caption]))
    check("the hint names the pan, in the window's words", any("right/middle click-drag: pan" in block.value for block in at.caption))
    # A run finding a job: the same chart goes back to it; another stops it.
    config, tokens = drawing.config, drawing.tokens
    job = web._new_job(config, tokens)
    job.drawing = replace(drawing, log="the job's own\n")
    job.done.set()
    at.session_state[web._JOB] = job
    at.run()
    check("a new run with the same chart takes the job's drawing, and draws nothing more",
          not at.exception and at.session_state[web._DRAWING].log == "the job's own\n" and web._JOB not in at.session_state, at.exception)
    job = web._new_job(config, tokens)
    job.drawing = replace(drawing, log="never shown\n")
    job.done.set()
    at.session_state[web._JOB] = job
    at.text_input(key="value:start").input("2003").run()
    check("… another chart stops it, and draws its own", job.stopped.is_set() and web._JOB not in at.session_state and at.session_state[web._DRAWING].log != "never shown\n", address(at))
    # Batch 50.1 (decision 189): the drawing that replaces one still waiting counts its time so far on from the first's.
    started: list = []
    original = web._start_job

    def recording(config, tokens, began=None, *more):
        started.append(original(config, tokens, began, *more))
        return started[-1]

    web._start_job = recording
    try:
        import time  # the page's clock, time.monotonic(), as the wait's

        long_ago = time.monotonic() - 1000.0
        waiting = web._new_job(config, tokens, began=long_ago)
        at.session_state[web._JOB] = waiting
        at.text_input(key="value:start").input("2004").run()
        carried = list(started)
        at.text_input(key="value:start").input("2005").run()
    finally:
        web._start_job = original
    check("… the drawing replacing it keeps its wait line's time so far (batch 50.1)",
          waiting.stopped.is_set() and len(carried) == 1 and carried[0].wait.began == long_ago, [job.wait.began for job in carried])
    check("… and one after the line was taken away starts again", len(started) == 2 and started[1].wait.began > long_ago + 500.0,
          [job.wait.began for job in started])
    stale = web._new_job(config, tokens)
    stale.drawing = replace(drawing, log="never shown\n")
    stale.done.set()
    at.session_state[web._JOB] = stale
    at.session_state[web._FORCE] = True
    at.run()
    check("… so does a Refresh, whose downloads it may be using", stale.stopped.is_set() and at.session_state[web._DRAWING].log != "never shown\n")
    at = new_page("-c -s:2001 --e:2019")
    at.checkbox(key="flag:hover").uncheck().run()
    check("a box that draws nothing leaves the charts", not at.exception and at.session_state[web._DRAWING].pngs)
    # The date buttons: why each is greyed, under its tip.
    today = new_page("-c -s:2001")
    helps = {each.label: each.help for each in today.button}
    check("Later at today: why it is greyed", "Move the dates on by half the window" in helps["Later ▶"] and "Greyed because the chart ends today." in helps["Later ▶"], helps["Later ▶"])
    check("Earlier not greyed: its tip alone", helps["◀ Earlier"] == frontend.EARLIER_HELP, helps["◀ Earlier"])
    # The right-drag, by the window's rule; what the browser sends is checked.
    at = new_page("-c -s:2001 --e:2019")
    drawing = at.session_state[web._DRAWING]
    width, height = web._png_size(drawing.pngs["cdn"])
    wanted = frontend.pan_updates(drawing.geometry["cdn"], drawing.drawn.for_nation("cdn"), -0.1 * width, 0.05 * height)
    check("a pan: the window's rule at the picture's size", web._pan_view(drawing, "cdn", {"dx": -0.1, "dy": 0.05}) == wanted and {"start", "end", "max", "min"} <= set(wanted), wanted)
    for sent in (None, {}, {"dx": 0.1}, {"dx": "x", "dy": 0.0}, {"dx": float("nan"), "dy": 0.0}, {"dx": 100.0, "dy": 0.0}):
        check(f"a pan that is no pan is ignored: {sent}", web._pan_view(drawing, "cdn", sent) is None)
    script = web._CHART_JS
    check("the picture's script pans with the right or middle button, sends a share of its size, never for a finger",
          'event.button === 1 || event.button === 2' in script and 'setTriggerValue("pan"' in script and 'event.pointerType === "touch") return;' in script
          and "oncontextmenu" in script and "__" not in script)
    # AppTest runs no script: the pan itself, and Back after it, are checked in Chrome (batch35's record in the skill).
    # The help says so.
    view = new_page("--e:2026-09-01")
    view.query_params["help"] = "dates"
    view.run()
    shown = "\n".join(block.value for block in view.markdown)
    check("?help=dates: the right or middle button, and the buttons in the window and the page alike",
          "**Dragging with the right or middle button**" in shown and '**"◀ Earlier" and "Later ▶"**' in shown and "**On the page**, " not in shown and "**In the window**, " not in shown, shown[-600:])


def same_dots(one: bytes, other: bytes) -> bool:
    """Whether two pictures are the same, dot for dot, however they are packed."""
    first, second = (Image.open(io.BytesIO(each)).convert("RGBA") for each in (one, other))
    return first.size == second.size and first.tobytes() == second.tobytes()


def saved_subtitles(at: AppTest) -> dict[str, list[str]]:
    """The second row of each data file the U.S. chart's Export chart gives, by the format's caption: a list, a workbook's one to a sheet."""
    from openpyxl import load_workbook

    rows: dict[str, list[str]] = {}
    for caption, extension, _every in web.EXPORT_CHOICES:
        if extension in export.IMAGE_FORMATS:
            continue
        at.selectbox(key="export:us").select(caption).run()
        _name, _kind, data = clicked_download(at, "download:us")
        if extension == ".xlsx":
            rows[caption] = [sheet["A2"].value for sheet in load_workbook(io.BytesIO(data))]
        else:
            delimiter = "," if extension == ".csv" else "\t"
            rows[caption] = list(csv.reader(io.StringIO(data.decode("utf-8-sig")), delimiter=delimiter))[1]
    return rows


def check_batch38(check: Check) -> None:
    """Batch 38: an address names its series alone; the box at a visit's start; a reload told from a link; a cookie kept under the former rule, or the former defaults (54.19)."""
    chart = "-c -s:2015 --e:2026-09-01"

    def box(at: AppTest) -> bool:
        """The two boxes, which stand alike here (``check_batch55_3`` has them apart)."""
        settings, choices = boxes_of(at)
        assert settings == choices
        return choices

    factory = ["yield", "policy", "inflation", "mortgages"]  # the series drawn by default (54.19)

    def curves(at: AppTest) -> list[str]:
        return [name for name in ("gdp", "debt", "interest", *factory) if at.checkbox(key=f"flag:{name}").value]

    at = new_page(chart)
    check("an address naming no series: the boxes ticked, the factory settings' series", not at.exception and box(at) and curves(at) == factory
          and not reader_asked(at), (curves(at), address(at)))
    at = new_page(f"--no-rem {chart}")
    check("--no-rem: the box unticked, the same chart, no word of it in the address", not at.exception and not box(at) and curves(at) == factory
          and "rem" not in address(at) and keeps(at)[:2] == (False, False), address(at))

    named = f"--policy {chart}"
    at = new_page(named)
    check("an address naming a series, nothing remembered here: the policy rate alone, the box unticked", not at.exception and curves(at) == ["policy"] and not box(at)
          and charts_shown(at) == 1 and keeps(at)[:2] == (False, False), (curves(at), box(at)))
    written = address(at)
    check("... the address writes it short", written == "--C --policy --start:2015 --end:2026-09-01", written)
    at = new_page(named, heard=None)
    check("... which waits to hear the settings remembered, and draws nothing yet", not at.exception and reader_asked(at) and charts_shown(at) == 0)
    at = new_page(f"--rem {named}", heard=None)
    check("--rem: the box ticked, asking for nothing", not at.exception and box(at) and charts_shown(at) == 1 and not reader_asked(at) and "rem" not in address(at), address(at))
    at = new_page(f"--no-rem {named}", heard=None)
    check("--no-rem: the box unticked, asking for nothing", not at.exception and not box(at) and charts_shown(at) == 1 and not reader_asked(at), address(at))
    other = urllib.parse.quote(web._KEPT_LINE_MARK + "--U --start:2001")
    at = new_page(named, heard=other)
    check("a link, this browser remembering something else: unticked", not at.exception and not box(at) and curves(at) == ["policy"] and address(at) == written, address(at))
    own = urllib.parse.quote(web._KEPT_LINE_MARK + written)
    at = new_page(written, heard=own)
    check("a reload, the address the line this browser just kept: the box stays ticked", not at.exception and box(at) and curves(at) == ["policy"]
          and keeps(at)[:2] == (True, True), (box(at), address(at)))
    at = new_page(f"{web.NO_VERSION_TOKEN} {written}", heard=own)
    check("... and with --no-ver in the address, which the cookie never keeps", not at.exception and box(at) and web.NO_VERSION_TOKEN in address(at), address(at))

    # A series named by a value: the same; one switched off names nothing.
    at = new_page(f"--yields:2,10 {chart}")
    check("--yields:2,10: the yield curve alone, the box unticked", not at.exception and curves(at) == ["yield"] and not box(at), curves(at))
    at = new_page(f"--no-policy {chart}")
    check("--no-policy names nothing: the other three, the box ticked", not at.exception and curves(at) == ["yield", "inflation", "mortgages"] and box(at), curves(at))

    # Writing the defaults with another series: ticking one on the page, reading the address back.
    at = new_page(chart)
    at.checkbox(key="flag:gdp").check().run()
    written = address(at)
    check("GDP ticked on the page beside the factory settings' four: the address names all five", not at.exception
          and written == "--C --gdp --yield --policy --inflation --mortgages --start:2015 --end:2026-09-01", written)
    check("... and the keeper keeps it, marked", line_given(at) == web._KEPT_LINE_MARK + written, memory(at))
    again = new_page(written)
    check("... which draws the same five", not again.exception and curves(again) == ["gdp", *factory], curves(again))

    # The cookie: a line kept by 7.9 or before goes on drawing what it drew.
    for kept, drawn_then in (
        ("--C --policy --start:2015 --end:2026-09-01", ["gdp", "debt", "interest", "yield", "policy"]),
        ("--C --no-gdp --policy --start:2015 --end:2026-09-01", ["debt", "interest", "yield", "policy"]),
        ("--C --gdp --policy --start:2015 --end:2026-09-01", ["gdp", "policy"]),
        ("--C --yields:2y,10y --start:2015 --end:2026-09-01", ["gdp", "debt", "interest", "yield"]),
        ("--C --gdp --yields:2y,10y --start:2015 --end:2026-09-01", ["gdp"]),
        ("--C --gdp --debt --interest --yield --debt:fp --start:2015 --end:2026-09-01", ["gdp", "debt", "interest", "yield"]),
        ("--C --debt:fp --start:2015 --end:2026-09-01", ["debt"]),
        ("--C --no-interest --no-yield --debt:fp --start:2015 --end:2026-09-01", ["debt"]),
    ):
        at = new_page(None, heard=urllib.parse.quote(kept))
        check(f"a cookie from before batch 38, {kept[:40]}: draws what it drew, the box ticked", not at.exception and curves(at) == drawn_then and box(at) and charts_shown(at) == 1,
              (curves(at), [warning.value for warning in at.warning]))
        check("... and the next line kept has the mark", line_given(at).startswith(web._KEPT_LINE_MARK), line_given(at))
    # A line kept from batch 38 to 9.49, its mark the former: it draws what it drew under the former defaults (54.19).
    four, former_terms = ["gdp", "debt", "interest", "yield"], ["1m", "3m", "1y", "3y", "10y", "30y", "r30"]
    dates = "--start:2015 --end:2026-09-01"
    for kept, drawn_then, terms, charts, start in (
        (f"--C {dates}", four, former_terms, 1, "2015"), (dates, four, former_terms, 2, "2015"), (f"--C --policy {dates}", ["policy"], None, 1, "2015"),
        (f"--C --no-debt {dates}", ["gdp", "interest", "yield"], former_terms, 1, "2015"), (f"--C --yield --yields:2y,10y {dates}", ["yield"], ["2y", "10y"], 1, "2015"),
        ("--C --mortgages --yield --end:2026-09-01", ["yield", "mortgages"], former_terms, 1, "auto"),
    ):
        at = new_page(None, heard=urllib.parse.quote(web._FORMER_KEPT_LINE_MARK + kept))
        ticked = [term for term in ("1m", "3m", "1y", "2y", "3y", "5y", "10y", "30y", "r30") if at.checkbox(key=f"choice:cdn:yields:{term}").value]
        check(f"a cookie from batch 38 to 9.49, {kept[:40]}: the series, the yield terms, the nations, no line labels, the start as then",
              not at.exception and curves(at) == drawn_then and terms in (None, ticked) and charts_shown(at) == charts and box(at)
              and not at.checkbox(key="flag:label").value and at.text_input(key="value:start").value == start,
              (curves(at), ticked, charts_shown(at), at.text_input(key="value:start").value))
        check("... and the next line kept has today's mark", line_given(at).startswith(web._KEPT_LINE_MARK), line_given(at))
    at = new_page(None, heard=urllib.parse.quote(web._KEPT_LINE_MARK + "--C --policy --start:2015 --end:2026-09-01"))
    check("a cookie since: as it says, the policy rate alone, the box ticked", not at.exception and curves(at) == ["policy"] and box(at), curves(at))
    check("remembered_line: nothing is nothing; what is not text is nothing", web.remembered_line("") == "" and web.remembered_line(None) == "")


def check_batch37(check: Check) -> None:
    """Batch 37.2: the saved data's subtitle ends with the version; an address with --no-ver leaves it out, writes it back, keeps it through Reset and Back, and never remembers it."""
    chart = "-u -s:2015 --e:2026-09-01"
    at = new_page(chart)
    drawing = at.session_state[web._DRAWING]
    drawn = getattr(drawing.figures["us"], export._SUBTITLE_ATTR).get_text()
    rows = saved_subtitles(at)
    check("a plain address: each data file's second row, the subtitle then the version", len(rows) == 4 and all(
        row == [f"{drawn}; {version_text()}"] for row in rows.values()), rows)
    check("... and no word of it in the address", web.NO_VERSION_TOKEN not in address(at), address(at))
    plain_png = drawing.pngs["us"]
    at = new_page(f"--no-ver {chart}")
    check("--no-ver in the address: no exception", not at.exception, at.exception)
    drawing = at.session_state[web._DRAWING]
    rows = saved_subtitles(at)
    check("each data file's second row, the subtitle alone", len(rows) == 4 and all(row == [drawn] for row in rows.values()), rows)
    check("the same chart drawn", drawing.pngs["us"] == plain_png)
    check("the address and the command line keep it", web.NO_VERSION_TOKEN in address(at).split() and web.NO_VERSION_TOKEN in drawing.tokens, address(at))
    check("no control for it", not any(box.key == "flag:version" for box in at.checkbox))
    check("the settings kept have no word of it", web.kept_line(drawing) == web._KEPT_LINE_MARK + " ".join(token for token in drawing.tokens if token != web.NO_VERSION_TOKEN)
          and web.NO_VERSION_TOKEN not in web.kept_line(drawing), web.kept_line(drawing))
    button(at, "Reset").click().run()
    check("Reset keeps it: in the address, and in the data", web.NO_VERSION_TOKEN in address(at).split()
          and web.NO_VERSION_TOKEN in at.session_state[web._DRAWING].tokens, address(at))
    check("Reset greyed at the defaults, whatever --no-ver says", button(at, "Reset").disabled, address(at))
    check("... its data's second row the subtitle alone", all(version_text() not in row[0] for row in saved_subtitles(at).values()))
    button(at, "◀ Back").click().run()
    check("Back keeps it", web.NO_VERSION_TOKEN in address(at).split(), address(at))
    at = new_page(f"--ver {chart}")
    check("--ver in the address changes nothing: not written back, the version in the data", web.NO_VERSION_TOKEN not in address(at) and "--ver" not in address(at)
          and all(row == [f"{drawn}; {version_text()}"] for row in saved_subtitles(at).values()), address(at))


def check_batch503(check: Check) -> None:
    """Batch 50.3 (decision 189): a nation's tips add its own paragraph and its command line, More at its section; the sections shown."""
    at = new_page("--na:ca,jp,fr,au --e:2026-09-01")
    labels: dict[str, list[str]] = {}
    for block in at.markdown:
        labels.setdefault(block.value, []).append(block.proto.help)
    for nation, topic, label, words in (
        ("cdn", "yields", "Yield terms", "Every term but the 20-year"),
        ("jp", "yields", "Yield terms", "The Ministry of Finance's yields"),
        ("fr", "policy-rates", "Policy rates", "the ECB's main refinancing rate"),
        ("jp", "levels", "Debt and interest by level", "debt alone: no interest is drawn for Japan"),
        ("au", "yields", "Yield terms", "The Reserve Bank of Australia's yields"),
        ("au", "levels", "Debt and interest by level", "National and State & local"),
    ):
        nation_ = next(each for each in NATIONS if each.key == nation)
        section = frontend.help_section(topic, nation_)
        tips = [tip for tip in labels.get(f"**{label}**", []) if f"--{nation_.prefix}:" in tip]
        tip = tips[0] if tips else ""
        check(f"{nation_.name}, {label}: its own paragraph, the command line in its form, More at its section", not at.exception
              and words in tip and f"Command line: --{nation_.prefix}:" in tip and tip.endswith(f"[More](?help={topic}#{section.anchor})"), tip[-160:])
    limits = [tip for tip in labels.get(f"**{frontend.LIMITS_HEADING}**", []) if "in yen" in tip]
    check("Japan's limits' heading: its currency's paragraph, More at Japan's section",
          len(limits) == 1 and limits[0].endswith("[More](?help=limits#japan)"), labels.get(f"**{frontend.LIMITS_HEADING}**", []))
    top = at.text_input(key="value:jp:top")
    check("Japan's Top: its command line in its form, More at Japan's section of the limits",
          "Command line: --jp:top:VAL" in top.help and top.help.endswith("[More](?help=limits#japan)"), top.help[-120:])
    maximum = at.text_input(key="value:jp:max")
    check("Japan's Max: the general text, More at the limits' top", "in yen" not in maximum.help
          and maximum.help.endswith("[More](?help=limits)"), maximum.help[-80:])
    # Spain's yields a section of their own since 51.3 (9.25), Italy and the Netherlands sharing one.
    for topic, headings in (("yields", ("## Spain", "## Italy and the Netherlands", "## Japan", "## Australia", "## Finland",
                                        "## Ireland", "## Denmark", "## Norway", "## South Korea", "## India", "## China", "## Mexico", "## South Africa", "## Brazil", "## Switzerland", "## Sweden", "## New Zealand", "## Iceland", "## Poland", "## Czechia", "## Hungary", "## Romania", "## The European Union")),
                            ("spreads", ("## Italy, the Netherlands, Finland, Ireland, Denmark and Norway", "## Japan", "## Australia", "## South Korea", "## India", "## China", "## Mexico", "## South Africa", "## Brazil", "## Switzerland", "## Sweden", "## New Zealand", "## Iceland", "## Poland and Czechia", "## Hungary", "## Romania", "## The European Union")),
                            ("policy-rates", ("## France, Portugal, Italy, Spain, the Netherlands, Finland and Ireland", "## Denmark", "## Norway", "## South Korea", "## India", "## China", "## Mexico", "## South Africa", "## Brazil", "## Switzerland", "## Sweden", "## New Zealand", "## Iceland", "## Poland", "## Czechia", "## Hungary", "## Romania", "## The European Union")),
                            ("mortgages", ("## Denmark", "## Norway", "## South Korea", "## India", "## China", "## Mexico", "## South Africa", "## Brazil", "## Switzerland", "## Sweden", "## New Zealand", "## Iceland", "## Poland", "## Czechia", "## Hungary", "## Romania", "## The European Union")),
                            ("inflation", ("## Denmark", "## Norway", "## South Korea", "## India", "## China", "## Mexico", "## South Africa", "## Brazil", "## Switzerland", "## Sweden", "## New Zealand", "## Iceland", "## Poland", "## Czechia", "## Hungary", "## Romania", "## The European Union")),
                            ("debt", ("## Japan", "## Australia", "## South Korea", "## India", "## China", "## Mexico", "## South Africa", "## Brazil", "## Switzerland", "## Sweden", "## New Zealand", "## Iceland", "## Poland", "## Czechia", "## Hungary", "## Romania", "## The European Union")),
                            ("interest", ("## Germany", "## South Korea", "## India", "## China", "## Mexico", "## South Africa", "## Brazil", "## Switzerland", "## Sweden", "## New Zealand", "## Iceland", "## Poland", "## Czechia", "## Hungary", "## Romania", "## The European Union")),
                            ("levels", ("## France", "## Portugal", "## Italy", "## Spain", "## The Netherlands", "## Japan",
                                        "## Australia", "## Finland", "## Ireland", "## Denmark", "## Norway", "## South Korea", "## India", "## China", "## Mexico", "## South Africa", "## Brazil", "## Switzerland", "## Sweden", "## New Zealand", "## Iceland", "## Poland", "## Czechia", "## Hungary", "## Romania", "## The European Union")),
                            ("limits", ("### Canada", "### Japan", "### Australia", "### Finland", "### Ireland", "### Denmark", "### Norway", "### South Korea", "### India", "### China", "### Mexico", "### South Africa", "### Brazil", "### Switzerland", "### Sweden", "### New Zealand", "### Iceland", "### Poland", "### Czechia", "### Hungary", "### Romania", "### The European Union"))):
        view = AppTest.from_file(APP, default_timeout=TIMEOUT_SECONDS)
        view.query_params["help"] = topic
        view.run()
        shown = "\n".join(block.value for block in view.markdown)
        check(f"?help={topic}: the sections added in 50.3", not view.exception and all(heading in shown.splitlines() for heading in headings),
              shown[:60])


def check_batch514(check: Check) -> None:
    """Batch 51.4 (b): the yields less the inflation target: each nation offers its own under a row "less target", none ticked; a box ticked is in the address and drawn; never a spread; the help."""
    at = new_page("--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se,nz,is,pl,cz,hu,ro,eu --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    keys = {box.key for box in at.checkbox if box.key}
    offered = {
        nation: {key.rsplit(":", 1)[1] for key in keys if key.startswith(f"choice:{nation}:yields:t")}
        for nation in NATION_KEYS
    }
    every = {"t5", "t7", "t10", "t20", "t30"}
    check("each nation offers its own yields less the target", offered == {
        "cdn": {"t5", "t7", "t10"}, "us": set(), "uk": set(), "de": {"t20", "t30"}, "fr": every, "pt": {"t5", "t7", "t10"},
        "it": {"t10"}, "es": {"t5", "t10"}, "nl": {"t10"}, "jp": every, "au": {"t5", "t10"}, "fi": {"t10"},
        "ie": {"t10"}, "dk": set(),  # no target of its own (decision 212)
        "no": {"t10"},  # Norges Bank's (decision 215)
        "kr": {"t10"},  # the Bank of Korea's (decision 260)
        "in": every,  # the Reserve Bank of India's (decision 264)
        "cn": set(),  # no target of its central bank's (decision 271)
        "mx": {"t5"},  # Banco de México's; its real yields stand at 10, 20 and 30 years (batch 14.3)
        "za": {"t10"},  # the Treasury's and the Reserve Bank's (batch 14.3)
        "br": set(),  # its real yields stand at 5 and 10 years (batch 14.3)
        "ch": set(),  # its central bank has no target (batch 14.3)
        "se": {"t5", "t7", "t10"},  # the Riksbank's (batch 14.3)
        "nz": {"t10"},  # the government's and the Reserve Bank's (batch 14.3)
        "is": {"t5"},  # the Central Bank of Iceland's (batch 14.3)
        "pl": {"t10"}, "cz": {"t10"}, "hu": {"t5", "t10", "t20"}, "ro": {"t5", "t10"},  # their central banks' (batch 14.3)
        "eu": {"t10"},  # the ECB's, the euro area's (Terry, 2026-12-27)
    }, offered)
    check("none ticked at the start",
          not any(at.checkbox(key=f"choice:{nation}:yields:{term}").value for nation, terms in offered.items() for term in terms))
    check("Italy's, the Netherlands', Finland's and Ireland's 10-year now a box beside t10, unticked",
          all(at.checkbox(key=f"choice:{nation}:yields:10y").value for nation in ("it", "nl", "fi", "ie")))
    shown = sum(bool(terms) for terms in offered.values())
    check("the row captioned “less target” in each section offering one, not grey",
          sum(block.value == "less target" for block in at.markdown) == shown and not any(block.value == "less target" for block in at.caption),
          [block.value for block in at.markdown if "target" in block.value])
    at.checkbox(key="choice:cdn:yields:t10").check().run()
    tokens = address(at).split()
    config = config_from_choices(*sort_tokens(tokens)[:2])
    check("t10 ticked for Canada: in the address, drawn with its 10-year, the U.S.' chart unchanged",
          not at.exception and drawn_config(config, "cdn").yield_terms == ("10y", "t10")
          and "t10" not in drawn_config(config, "us").yield_terms, address(at))
    at = new_page("--na:jp --y:t10 --e:2026-09-01")
    check("an address of a yield less the target alone: its box ticked, the 10-year's not, and it draws",
          not at.exception and at.checkbox(key="choice:jp:yields:t10").value and not at.checkbox(key="choice:jp:yields:10y").value)
    spreads = [box.key for box in at.checkbox if box.key and box.key.startswith("choice:") and ":spread-pairs:" in box.key and "t" in box.key.rsplit(":", 1)[1]]
    check("no spread box of one", spreads == [], spreads)
    view = new_page("--e:2026-09-01")
    view.query_params["help"] = "yields"
    view.run()
    text = "\n".join(block.value for block in view.markdown)
    check("?help=yields: its section on the yields less the target, each bank's target and source",
          not view.exception and "## Yields less the inflation target" in text
          and all(word in text for word in ("bocreview-mar1991", "pr981013_1", "boj.or.jp", "sp-gov-310393", "0.61")), text[:60])


def check_batch516(check: Check) -> None:
    """Batch 51.6: the yields less later inflation: each nation offers one for each nominal term of 5 to 30 years, under a row "less inflation", none ticked; a box ticked is in the address and drawn; never a spread; the help."""
    at = new_page("--na:ca,us,gb,de,fr,pt,it,es,nl,jp,au,fi,ie,dk,no,kr,in,cn,mx,za,br,ch,se,nz,is,pl,cz,hu,ro,eu --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    keys = {box.key for box in at.checkbox if box.key}
    offered = {
        nation: {key.rsplit(":", 1)[1] for key in keys if key.startswith(f"choice:{nation}:yields:i")}
        for nation in NATION_KEYS
    }
    every = {"i5", "i7", "i10", "i20", "i30"}
    check("each nation offers its own yields less later inflation", offered == {
        "cdn": {"i5", "i7", "i10", "i30"}, "us": every, "uk": every, "de": every, "fr": every,
        "pt": {"i5", "i7", "i10"}, "it": {"i10"}, "es": {"i5", "i10"}, "nl": {"i10"}, "jp": every, "au": {"i5", "i10"},
        "fi": {"i10"}, "ie": {"i10"}, "dk": {"i10"}, "no": {"i10"}, "kr": {"i10"}, "in": every, "cn": {"i5", "i7", "i10"},
        "mx": {"i5", "i10", "i20", "i30"}, "za": {"i10"}, "br": {"i5", "i10"}, "ch": {"i5", "i7", "i10", "i20"}, "se": {"i5", "i7", "i10"}, "nz": {"i10"}, "is": {"i5"},
        "pl": {"i10"}, "cz": {"i10"}, "hu": {"i5", "i10", "i20"}, "ro": {"i5", "i10"}, "eu": {"i10"},
    }, offered)
    check("none ticked at the start",
          not any(at.checkbox(key=f"choice:{nation}:yields:{term}").value for nation, terms in offered.items() for term in terms))
    check("the row captioned “less inflation” in each section, not grey",
          sum(block.value == "less inflation" for block in at.markdown) == len(NATION_KEYS)
          and not any(block.value == "less inflation" for block in at.caption),
          [block.value for block in at.markdown if "inflation" in block.value][:20])
    at.checkbox(key="choice:us:yields:i10").check().run()
    tokens = address(at).split()
    config = config_from_choices(*sort_tokens(tokens)[:2])
    check("i10 ticked for the U.S.: in the address, drawn with its 10-year, Canada's chart unchanged",
          not at.exception and drawn_config(config, "us").yield_terms == ("10y", "i10")
          and "i10" not in drawn_config(config, "cdn").yield_terms, address(at))
    at = new_page("--na:gb --y:i10 --e:2026-09-01")
    check("an address of a yield less later inflation alone: its box ticked, the 10-year's not, and it draws",
          not at.exception and at.checkbox(key="choice:uk:yields:i10").value and not at.checkbox(key="choice:uk:yields:10y").value)
    spreads = [box.key for box in at.checkbox if box.key and box.key.startswith("choice:") and ":spread-pairs:" in box.key and "i" in box.key.rsplit(":", 1)[1]]
    check("no spread box of one", spreads == [], spreads)
    view = new_page("--e:2026-09-01")
    view.query_params["help"] = "yields"
    view.run()
    text = "\n".join(block.value for block in view.markdown)
    check("?help=yields: its section on the yields less later inflation, the two banks' targets and their sources",
          not view.exception and "## Yields less later inflation" in text
          and all(word in text for word in ("FOMC_LongerRunGoals", "bankofengland.co.uk/monetary-policy/inflation", "12.87", "0.58")), text[:60])


def feeds_asked(at: AppTest) -> list[dict]:
    """What the page's last run asked the visitor's browser to read (``web._ask_for_feeds``): each asker's data."""
    return [json.loads(element.proto.json) for element in at.get("bidi_component") if "-feeds:" in element.proto.id]


def check_china(check: Check) -> None:
    """Batch 14.3, decisions 271 and 272: China's section: the official debt ticked and the IMF's estimate a box beside it; its two levels; both greyed by a level; the lending rate drawn by its own box and left off the policy rates compared."""
    at = new_page("--na:us,cn --debt --policy --yield -s:2015 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    boxes = {box.key: (box.label, box.value) for box in at.checkbox if box.key and box.key.startswith("choice:cn:aggregate:")}
    check("China's section has a list of aggregate debts: Official, ticked, and IMF estimate",
          boxes == {"choice:cn:aggregate:gross": ("Official", True), "choice:cn:aggregate:imf": ("IMF estimate", False)}, boxes)
    levels = [box.label for box in at.checkbox if box.key and box.key.startswith("level:cn:")]
    check("its levels, Central and Local", levels == ["Central", "Local"], levels)

    def curves(page: AppTest, key: str) -> list[str]:
        figure = page.session_state[web._DRAWING].figures[key]
        return [export.series_of(line)[0] for axes in figure.axes for line in axes.get_lines() if export.series_of(line)]

    official, estimate = (f"Chinese General Government Debt ({which})" for which in ("official", "IMF estimate"))
    drawn = curves(at, "cn")
    check("the official debt drawn, not the estimate, and the lending rate", official in drawn and estimate not in drawn and any("Loan Prime Rate" in name for name in drawn), drawn)
    at.checkbox(key="choice:cn:aggregate:imf").check()
    at.run()
    check("the estimate ticked: both drawn, in the address", not at.exception and {official, estimate} <= set(curves(at, "cn"))
          and "aggregate:gross,imf" in address(at), (curves(at, "cn"), address(at)))
    at.checkbox(key="level:cn:m").check()
    at.run()
    check("a level ticked: both greyed, the list out of the address", at.checkbox(key="choice:cn:aggregate:imf").disabled and "aggregate" not in address(at), address(at))
    page = new_page("--na:us,cn --com:policy -s:2015 --e:2026-09-01")
    check("the policy rates compared: the U.S.' alone, China's left off", not page.exception
          and all(name.startswith("United States") for name in curves(page, "compare")), curves(page, "compare"))


def check_mexico(check: Check) -> None:
    """Batch 14.3, decision 274: Mexico's section: general government's debt ticked and the public sector's a box beside it; its two levels; its own spread; its interest compared named federal; without a token, as the live page is, Banco de M\u00e9xico asked nothing and nothing said of it."""
    at = new_page("--na:us,mx --debt --policy --yield -s:2015 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    boxes = {box.key: (box.label, box.value) for box in at.checkbox if box.key and box.key.startswith("choice:mx:aggregate:")}
    check("Mexico's section has a list of aggregate debts: General government, ticked, and Public sector",
          boxes == {"choice:mx:aggregate:gross": ("General government", True), "choice:mx:aggregate:public": ("Public sector", False)}, boxes)
    levels = [box.label for box in at.checkbox if box.key and box.key.startswith("level:mx:")]
    check("its levels, Federal and State & Municipal", levels == ["Federal", "State & Municipal"], levels)
    spreads = [box.label for box in at.checkbox if box.key and box.key.startswith("choice:mx:spread-pairs:")]
    check("its own spread the first box", spreads[:1] == ["10y\u20131y"], spreads)

    def curves(page: AppTest, key: str) -> list[str]:
        figure = page.session_state[web._DRAWING].figures[key]
        return [export.series_of(line)[0] for axes in figure.axes for line in axes.get_lines() if export.series_of(line)]

    general, public = "Mexican General Government Debt", "Mexican Public Sector Debt (incl. Pemex, state banks)"
    drawn = curves(at, "mx")
    check("general government's debt drawn, not the public sector's, and the target rate", general in drawn and public not in drawn and "Banco de M\u00e9xico Target Rate" in drawn, drawn)
    at.checkbox(key="choice:mx:aggregate:public").check()
    at.run()
    check("the public sector's ticked: both drawn, in the address", not at.exception and {general, public} <= set(curves(at, "mx"))
          and "aggregate:gross,public" in address(at), (curves(at, "mx"), address(at)))
    at.checkbox(key="level:mx:p").check()
    at.run()
    check("a level ticked: both greyed, the list out of the address", at.checkbox(key="choice:mx:aggregate:public").disabled and "aggregate" not in address(at), address(at))
    page = new_page("--na:us,mx --com:interest -s:2015 --e:2026-09-01")
    names = [text.get_text() for axes in page.session_state[web._DRAWING].figures["compare"].axes if axes.get_legend() for text in axes.get_legend().get_texts()]
    check("the interest compared: Mexico's named federal in the legend", not page.exception and "Mexico (federal)" in names and "United States" in names, names)
    asked: list[str] = []
    real, cached = banxico_data.banxico_token, http._cached
    try:
        banxico_data.banxico_token = lambda: None
        http._cached = lambda key, download: (asked.append(str(key)), cached(key, download))[1]
        page = new_page("--na:mx --yield --policy --mortgages --inflation --interest -s:2015 --e:2026-09-01")
        said = " ".join(str(item.value) for item in [*page.warning, *page.info, *page.error])
        check("without a token: drawn, Banco de M\u00e9xico asked nothing, nothing said of it", not page.exception and "10-Year Yield" in curves(page, "mx")
              and not any("banxico.org.mx" in key for key in asked) and "Banco" not in said and "token" not in said, (asked[:4], said))
    finally:
        banxico_data.banxico_token, http._cached = real, cached


def check_south_africa(check: Check) -> None:
    """Batch 14.3: South Africa's section: the national government's debt ticked and general government's a box beside it; no levels; its margin on the prime rate kept in the address; its debt compared named national, its prime rate in no comparison of mortgage rates."""
    at = new_page("--na:us,za --debt --policy --yield --za:prime:-0.5 -s:2015 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    boxes = {box.key: (box.label, box.value) for box in at.checkbox if box.key and box.key.startswith("choice:za:aggregate:")}
    check("its section has a list of aggregate debts: National government, ticked, and General government",
          boxes == {"choice:za:aggregate:gross": ("National government", True), "choice:za:aggregate:general": ("General government", False)}, boxes)
    lists = {box.key.split(":")[2] for box in at.checkbox if box.key and box.key.startswith("choice:za:")}
    check("its lists: yields, policy rates, the prime rate and debts; no levels", lists == {"yields", "policy-terms", "mortgage-terms", "aggregate"}
          and not any(box.key and box.key.startswith("level:za:") for box in at.checkbox), sorted(lists))

    def curves(page: AppTest, key: str) -> list[str]:
        figure = page.session_state[web._DRAWING].figures[key]
        return [export.series_of(line)[0] for axes in figure.axes for line in axes.get_lines() if export.series_of(line)]

    national, general = "South African National Government Debt", "South African General Government Debt (every liability)"
    drawn = curves(at, "za")
    check("the national government's debt drawn, not general government's, the repo rate, the prime rate less its margin", national in drawn and general not in drawn
          and {"Repo Rate", "Prime Lending Rate \u2013 0.50"} <= set(drawn), drawn)
    check("the margin in its field beside the one term's box, and in the address", at.text_input(key="value:za:prime-margin").value == "-0.5"
          and "za:prime:-0.5" in address(at), address(at))
    at.checkbox(key="choice:za:aggregate:general").check()
    at.run()
    check("general government's ticked: both drawn, in the address", not at.exception and {national, general} <= set(curves(at, "za"))
          and "aggregate:gross,general" in address(at), (curves(at, "za"), address(at)))

    def legend(page: AppTest) -> list[str]:
        return [text.get_text() for axes in page.session_state[web._DRAWING].figures["compare"].axes if axes.get_legend() for text in axes.get_legend().get_texts()]

    page = new_page("--na:us,za --com:debt -s:2015 --e:2026-09-01")
    names = legend(page)
    check("the debt compared: South Africa's named national in the legend", not page.exception and "South Africa (national)" in names and "United States" in names, names)
    page = new_page("--na:us,za --com:mortgage -s:2015 --e:2026-09-01")
    names = legend(page)
    check("the mortgage rates compared: South Africa left out", not page.exception and not any("South Africa" in name for name in names)
          and any(name.startswith("United States") for name in names), names)


def check_brazil(check: Check) -> None:
    """Batch 14.3: Brazil's section: the BIS's measure of its debt ticked and its central bank's a box beside it; its two levels; a limit in reais by their sign, its $ encoded in the address; its two sources and their licence named in the message log, once each."""
    at = new_page("--na:us,br --debt --policy --yield --mortgages --br:top:R$20t -s:2015 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    boxes = {box.key: (box.label, box.value) for box in at.checkbox if box.key and box.key.startswith("choice:br:aggregate:")}
    check("Brazil's section has a list of aggregate debts: BIS's measure, ticked, and Central bank's measure",
          boxes == {"choice:br:aggregate:gross": ("BIS's measure", True), "choice:br:aggregate:bcb": ("Central bank's measure", False)}, boxes)
    levels = [box.label for box in at.checkbox if box.key and box.key.startswith("level:br:")]
    check("its levels, Federal and State & Municipal", levels == ["Federal", "State & Municipal"], levels)

    def curves(page: AppTest, key: str) -> list[str]:
        figure = page.session_state[web._DRAWING].figures[key]
        return [export.series_of(line)[0] for axes in figure.axes for line in axes.get_lines() if export.series_of(line)]

    main, bank = "Brazilian General Government Debt", "Brazilian General Government Debt (central bank's measure)"
    drawn = curves(at, "br")
    check("the BIS's debt drawn, not the central bank's, the Selic's target and the home loans", main in drawn and bank not in drawn
          and {"Selic Target", "Housing Loans (new loans, avg.)"} <= set(drawn), drawn)
    top = at.session_state[web._DRAWING].figures["br"].axes[1].get_ylim()[1]
    check("Top, twenty trillion reais", math.isclose(top, 20e12) and "br:top:" in address(at), (top, address(at)))
    log = "\n".join(code.value for block in at.expander if block.label == "Message log" for code in block.code)
    check("its sources and their licence in the message log, each once", log.count("Tesouro Nacional (Tesouro Transparente), Open Database License") == 1
          and log.count("Banco Central do Brasil, Open Database License") == 1, [line for line in log.splitlines() if "Brazil" in line])
    at.checkbox(key="choice:br:aggregate:bcb").check()
    at.run()
    check("the central bank's ticked: both drawn, in the address", not at.exception and {main, bank} <= set(curves(at, "br"))
          and "aggregate:gross,bcb" in address(at), (curves(at, "br"), address(at)))
    at.checkbox(key="level:br:p").check()
    at.run()
    check("a level ticked: both greyed, the list out of the address", at.checkbox(key="choice:br:aggregate:bcb").disabled and "aggregate" not in address(at), address(at))


def check_switzerland(check: Check) -> None:
    """Batch 14.3: Switzerland's section: its five mortgage rates, the 10-year ticked; no list of debts; its four levels; a limit in francs by their code; its bank named in the message log, once; its overnight rate, none, said."""
    at = new_page("--na:us,ch --debt --policy --yield --mortgages --pay --ch:top:CHF1t -s:2005 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    boxes = {box.key.rsplit(":", 1)[1]: (box.label, box.value) for box in at.checkbox if box.key and box.key.startswith("choice:ch:mortgage-terms:")}
    check("its mortgage rates: 2, 3, 5 and 10 years and variable, the 10-year ticked", boxes == {
        "2f": ("2y", False), "3f": ("3y", False), "5f": ("5y", False), "10f": ("10y", True), "var": ("variable", False)}, boxes)
    check("its debt at two values, face value ticked (54.55)", {box.key: box.value for box in at.checkbox if box.key and box.key.startswith("choice:ch:aggregate:")}
          == {"choice:ch:aggregate:gross": True, "choice:ch:aggregate:market": False})
    levels = [box.label for box in at.checkbox if box.key and box.key.startswith("level:ch:")]
    check("its levels, Federal, Cantonal, Municipal and the last two together", levels == ["Federal", "Cantonal", "Municipal", "Cantonal & Municipal"], levels)

    def curves(page: AppTest) -> list[str]:
        figure = page.session_state[web._DRAWING].figures["ch"]
        return [export.series_of(line)[0] for axes in figure.axes for line in axes.get_lines() if export.series_of(line)]

    drawn = curves(at)
    check("its debt, 10-year, mortgage rate and current account drawn", {"Swiss General Government Debt", "10-Year Yield", "10-Year Mortgage (published rates, avg.)",
          "TTM Current Account Credits"} <= set(drawn), drawn)
    top = at.session_state[web._DRAWING].figures["ch"].axes[1].get_ylim()[1]
    check("Top, a trillion francs", math.isclose(top, 1e12) and "ch:top:" in address(at), (top, address(at)))

    def log(page: AppTest) -> str:
        return "\n".join(code.value for block in page.expander if block.label == "Message log" for code in block.code)

    check("its bank in the message log, once", log(at).count("are from the Swiss National Bank") == 1, [line for line in log(at).splitlines() if "Swiss" in line])
    at.checkbox(key="choice:ch:policy-terms:market").check()
    at.run()
    check("its overnight rate ticked: none drawn, and why said", not at.exception and not any("Overnight" in name for name in curves(at)) and "SARON belongs to SIX" in log(at), curves(at))
    at.checkbox(key="level:ch:p").check()
    at.checkbox(key="level:ch:m").check()
    at.run()
    check("two levels ticked: drawn, in the address", not at.exception and {"Cantonal Swiss Public Debt", "Municipal Swiss Public Debt"} <= set(curves(at)) and "debt:pm" in address(at), (curves(at), address(at)))


def check_sweden(check: Check) -> None:
    """Batch 14.3: Sweden's section: its three mortgage rates, the variable one ticked; no list of debts; its two levels; a limit in kronor by their mark, its address under --swe:; the Riksbank named in the message log, once; SWESTR drawn when ticked."""
    at = new_page("--na:us,se --debt --policy --yield --mortgages --pay --swe:top:SKr8t -s:2005 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    boxes = {box.key.rsplit(":", 1)[1]: box.value for box in at.checkbox if box.key and box.key.startswith("choice:se:mortgage-terms:")}
    check("its mortgage rates: over 1 to 5 and over 5 to 10 years and variable, the variable ticked", boxes == {"1-5": False, "5-10": False, "var": True}, boxes)
    check("its debt at two values, face value ticked (54.55)", {box.key: box.value for box in at.checkbox if box.key and box.key.startswith("choice:se:aggregate:")}
          == {"choice:se:aggregate:gross": True, "choice:se:aggregate:market": False})
    levels = [box.label for box in at.checkbox if box.key and box.key.startswith("level:se:")]
    check("its levels, Central and Local", levels == ["Central", "Local"], levels)

    def curves(page: AppTest) -> list[str]:
        figure = page.session_state[web._DRAWING].figures["se"]
        return [export.series_of(line)[0] for axes in figure.axes for line in axes.get_lines() if export.series_of(line)]

    drawn = curves(at)
    check("its debt, 10-year, policy rate, mortgage rate and current account drawn", {"Swedish General Government Gross Debt", "10-Year Yield", "Policy Rate", "Variable-Rate Mortgage (new loans, avg.)",
          "TTM Current Account Credits"} <= set(drawn), drawn)
    top = at.session_state[web._DRAWING].figures["se"].axes[1].get_ylim()[1]
    check("Top, eight trillion kronor", math.isclose(top, 8e12) and "swe:top:" in address(at), (top, address(at)))

    def log(page: AppTest) -> str:
        return "\n".join(code.value for block in page.expander if block.label == "Message log" for code in block.code)

    check("its bank in the message log, once", log(at).count("are from Sveriges Riksbank") == 1, [line for line in log(at).splitlines() if "Riksbank" in line])
    at.checkbox(key="choice:se:policy-terms:market").check()
    at.run()
    check("its overnight rate ticked: SWESTR drawn", not at.exception and "Overnight Rate (SWESTR)" in curves(at), curves(at))
    at.checkbox(key="level:se:f").check()
    at.checkbox(key="level:se:m").check()
    at.run()
    check("both levels ticked: drawn, in the address", not at.exception and {"Central Swedish Public Debt", "Local Swedish Public Debt"} <= set(curves(at)) and "debt:fm" in address(at), (curves(at), address(at)))


def check_refused_feed(check: Check) -> None:
    """2026-12-09: the Bank of Canada's announcements, refused to the page's server, read by the visitor's browser; said above the charts if no one can."""
    feed, real = announced.BOC_PRESS_RELEASES_FEED, announced.canadian_get
    asked: list[str] = []

    def refused(url: str, *args: object, **kwargs: object) -> object:
        if url != feed:
            return real(url, *args, **kwargs)
        asked.append(url)
        raise ConnectionError("403 Client Error: Forbidden")

    def warned(at: AppTest) -> list[str]:
        return [box.value for box in at.warning if "announcements could not be read" in box.value]

    def release(day: pd.Timestamp, verb: str, rate: float) -> str:
        return ('<?xml version="1.0"?><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns="http://purl.org/rss/1.0/" '
                'xmlns:cb="http://www.cbwiki.net/wiki/index.php/Specification_1.2/"><item><title>Bank of Canada policy rate</title>'
                f"<description>The Bank of Canada today {verb} {rate:g}%, with the Bank Rate at {rate + 0.25:g}%.</description>"
                f"<cb:news><cb:occurrenceDate>{day:%Y-%m-%d}</cb:occurrenceDate></cb:news></item></rdf:RDF>")

    class Session(dict):
        """The session's state as ``web._feed_answered`` reads and writes it, outside a run of the page."""

    def answer(at: AppTest, sent: object) -> Session:
        state = Session({web._DRAWING: at.session_state[web._DRAWING]})
        if web._FEEDS in at.session_state:
            state[web._FEEDS] = at.session_state[web._FEEDS]
        page, web.st = web.st, types.SimpleNamespace(session_state=state)
        try:
            web._feed_answered(feed, sent)
        finally:
            web.st = page
        return state

    def told(at: AppTest, state: Session) -> None:
        for key, value in state.items():
            at.session_state[key] = value
        at.run()

    end = pd.Timestamp.today().normalize() + pd.Timedelta(days=20)
    chart = f"-c --policy -s:2026-01-01 --e:{end:%Y-%m-%d}"
    announced.canadian_get = refused
    try:
        at = new_page(chart)
        drawing = at.session_state[web._DRAWING]
        last = drawing.unread.get(feed)
        check("refused: the drawing notes the feed and the series' last day", not at.exception and last is not None and drawing.error is None,
              drawing.unread)
        data = feeds_asked(at)
        check("… the browser asked for it, once for this drawing; nothing said above the chart until it answers",
              [(d["url"], d["ask"]) for d in data] == [(feed, f"{feed} {drawing.finished.value}")] and not warned(at), data)
        check("… the chart drawn meanwhile without a change announced", "Target for the Overnight Rate" in legend_text(drawing)
              and "Announced" not in legend_text(drawing), legend_text(drawing))

        for why, sent in (("nothing", ""), ("a web page", "<html><body>Sorry"), ("no text", None)):
            state = answer(at, sent)
            check(f"the browser sends {why}: kept as not read, nothing drawn again, the log says so",
                  state[web._FEEDS][feed].body is None and web._FORCE not in state
                  and state[web._DRAWING].log.endswith("-> Bank of Canada press releases, asked by this browser: not read either\n"),
                  state[web._DRAWING].log[-120:])
        count = len(asked)
        told(at, answer(at, ""))
        check("… the chart stays, the notice above it names the bank and the day, the browser not asked again",
              not at.exception and len(asked) == count and charts_shown(at) == 1 and not feeds_asked(at)
              and warned(at) == [f"The Bank of Canada's announcements could not be read, so a change of its policy rate announced after "
                                 f"{last:%Y-%m-%d} is not on the chart (details in the message log below)."], warned(at))

        at = new_page(chart)
        before = at.session_state[web._DRAWING]
        series = float(rates._ANNOUNCING["cdn"].published().iloc[-1])
        day = last + pd.Timedelta(days=1)
        state = answer(at, release(day, "held its target for the overnight rate at", series))
        check("the browser reads the feed, the rate held: nothing drawn again, no notice, the log says so",
              web._FORCE not in state and state[web._FEEDS][feed].body is not None
              and state[web._DRAWING].log.endswith(f"asked by this browser: no change since {last:%Y-%m-%d}\n"), state[web._DRAWING].log[-120:])
        rate = series + 0.25
        state = answer(at, release(day, "increased its target for the overnight rate by 25 basis points to", rate))
        check("a rise: the charts drawn again", state.get(web._FORCE) is True and state[web._DRAWING] is before)
        count = len(asked)
        told(at, state)
        after = at.session_state[web._DRAWING]
        from_day = f"Announced from {day + pd.Timedelta(days=1):%Y-%m-%d}"
        check("… with it, read from what the browser handed over, the server not asked again, nothing said above the chart",
              not at.exception and after.finished != before.finished and len(asked) == count and not after.unread and not warned(at)
              and not feeds_asked(at) and from_day in legend_text(after) and "press releases, read by this browser" in after.log
              and f"{rate:.2f}% from {day + pd.Timedelta(days=1):%Y-%m-%d}" in after.log, (legend_text(after), after.log[-400:]))
        at.checkbox(key="flag:label").uncheck().run()
        check("another chart within the hour: the same answer used, neither asked again",
              not at.exception and len(asked) == count and not feeds_asked(at) and from_day in legend_text(at.session_state[web._DRAWING]))
        heard = at.session_state[web._FEEDS][feed]
        at.session_state[web._FEEDS] = {feed: replace(heard, read=time.time() - web.DOWNLOAD_MAX_AGE_SECONDS - 60)}
        button(at, "Refresh").click().run()
        check("an answer older than a download is kept: the server asked again, then the browser",
              not at.exception and len(asked) > count and len(feeds_asked(at)) == 1, (len(asked) - count, feeds_asked(at)))
        other = new_page(chart)
        check("another visitor has none of it: asked for themselves", from_day not in legend_text(other.session_state[web._DRAWING])
              and len(feeds_asked(other)) == 1)
        plain = new_page("-c --policy -s:2020 --e:2021")
        check("a chart ending before the series does asks no one", not plain.session_state[web._DRAWING].unread and not feeds_asked(plain)
              and not warned(plain))
    finally:
        announced.canadian_get = real
    at = new_page(chart)
    check("the server answered: the browser not asked", not at.session_state[web._DRAWING].unread and not feeds_asked(at) and not warned(at))


def legend_text(drawing: web.Drawing) -> str:
    """The words of Canada's chart's legends in ``drawing``."""
    figure = drawing.figures["cdn"]
    return " | ".join(text.get_text() for artist in figure.findobj(Legend) for text in artist.get_texts())


def check_new_zealand(check: Check) -> None:
    """Batch 14.3: New Zealand's section: its yields, its two policy rates, no mortgage rates and no list of debts; its two levels; a limit in its dollars by their mark, in the address; compared, its debt drawn and its mortgage rate left out."""
    at = new_page("--na:us,nz --debt --policy --yield --pay --nz:top:NZ$500b -s:2005 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    lists = {box.key.split(":")[2] for box in at.checkbox if box.key and box.key.startswith("choice:nz:")}
    check("its lists: yields and policy rates; no mortgage rates, no debts", lists == {"yields", "policy-terms"}, sorted(lists))
    levels = [box.label for box in at.checkbox if box.key and box.key.startswith("level:nz:")]
    check("its levels, Central and Local", levels == ["Central", "Local"], levels)

    def curves(page: AppTest) -> list[str]:
        figure = page.session_state[web._DRAWING].figures["nz"]
        return [export.series_of(line)[0] for axes in figure.axes for line in axes.get_lines() if export.series_of(line)]

    drawn = curves(at)
    check("its debt, 10-year, Official Cash Rate and current account drawn", {"New Zealand General Government Debt", "10-Year Yield", "Official Cash Rate", "TTM Current Account Credits"} <= set(drawn), drawn)
    top = at.session_state[web._DRAWING].figures["nz"].axes[1].get_ylim()[1]
    check("Top, five hundred billion of its dollars", math.isclose(top, 5e11) and "nz:top:" in address(at), (top, address(at)))
    at.checkbox(key="choice:nz:policy-terms:market").check()
    at.run()
    check("its money market rate ticked: drawn", not at.exception and "Money Market Rate (monthly)" in curves(at), curves(at))
    at.checkbox(key="level:nz:f").check()
    at.checkbox(key="level:nz:m").check()
    at.run()
    check("both levels ticked: drawn, in the address", not at.exception and {"Central New Zealand Public Debt", "Local New Zealand Public Debt"} <= set(curves(at)) and "debt:fm" in address(at), (curves(at), address(at)))
    page = new_page("--na:us,nz --com:mortgage -s:2015 --e:2026-09-01")
    names = [text.get_text() for axes in page.session_state[web._DRAWING].figures["compare"].axes if axes.get_legend() for text in axes.get_legend().get_texts()]
    check("the mortgage rates compared: New Zealand left out", not page.exception and not any("New Zealand" in name for name in names) and any(name.startswith("United States") for name in names), names)


def check_iceland(check: Check) -> None:
    """Batch 14.3: Iceland's section: its yields, the real 10-year ticked; its two policy rates, no mortgage rates and no list of debts; its two levels; a limit in krónur by their mark, in the address; Statistics Iceland named in the message log; compared, its real 10-year drawn and its 10-year left out."""
    at = new_page("--na:us,is --debt --policy --yield --pay --is:top:IKr6t -s:2005 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    ticked = {box.key.split(":")[3]: box.value for box in at.checkbox if box.key and box.key.startswith("choice:is:yields:")}
    check("its yields, the real 10-year alone ticked", ticked == {"5y": False, "r10": True, "t5": False, "i5": False}, ticked)
    lists = {box.key.split(":")[2] for box in at.checkbox if box.key and box.key.startswith("choice:is:")}
    check("its lists: yields and policy rates; no mortgage rates, no debts", lists == {"yields", "policy-terms"}, sorted(lists))
    levels = [box.label for box in at.checkbox if box.key and box.key.startswith("level:is:")]
    check("its levels, Central and Local", levels == ["Central", "Local"], levels)

    def curves(page: AppTest) -> list[str]:
        figure = page.session_state[web._DRAWING].figures["is"]
        return [export.series_of(line)[0] for axes in figure.axes for line in axes.get_lines() if export.series_of(line)]

    def log(page: AppTest) -> str:
        return "\n".join(code.value for block in page.expander if block.label == "Message log" for code in block.code)

    drawn = curves(at)
    check("its debt, real 10-year, policy rate and current account drawn", {"Icelandic General Government Debt", "10-Year Real Yield", "Central Bank of Iceland Policy Rate", "TTM Current Account Credits"} <= set(drawn), drawn)
    check("Statistics Iceland in the message log, once", log(at).count("worked out from Statistics Iceland's figures") == 1, [line for line in log(at).splitlines() if "Statistics Iceland" in line])
    top = at.session_state[web._DRAWING].figures["is"].axes[1].get_ylim()[1]
    check("Top, six trillion krónur", math.isclose(top, 6e12) and "is:top:" in address(at), (top, address(at)))
    at.checkbox(key="choice:is:policy-terms:market").check()
    at.run()
    check("its overnight rate ticked: drawn", not at.exception and "Overnight Interbank Rate (monthly)" in curves(at), curves(at))
    at.checkbox(key="level:is:f").check()
    at.checkbox(key="level:is:m").check()
    at.run()
    check("both levels ticked: drawn, in the address", not at.exception and {"Central Icelandic Public Debt", "Local Icelandic Public Debt"} <= set(curves(at)) and "debt:fm" in address(at), (curves(at), address(at)))
    for measure, left_out in (("10y", True), ("r10", False), ("mortgage", True)):
        page = new_page(f"--na:us,is --com:{measure} -s:2015 --e:2026-09-01")
        names = [text.get_text() for axes in page.session_state[web._DRAWING].figures["compare"].axes if axes.get_legend() for text in axes.get_legend().get_texts()]
        check(f"compared, {measure}: Iceland {'left out' if left_out else 'drawn'}", not page.exception and any("Iceland" in name for name in names) != left_out and any(name.startswith("United States") for name in names), names)


def check_central_europe(check: Check) -> None:
    """Batch 14.3: Poland's, Czechia's, Hungary's and Romania's sections: each one's mortgage rates and spreads; its overnight rate; its limit by its money's mark, in the address; its offices named in the message log, once each; its levels; compared; their help pages."""
    at = new_page("--na:pl,cz,hu,ro --debt --policy:target,market --yield --mortgages --pay --pl:top:zł5t --cz:top:Kč9t --hu:top:Ft120t --ro:top:lei3t -s:2006 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)

    def curves(page: AppTest, key: str) -> list[str]:
        figure = page.session_state[web._DRAWING].figures[key]
        return [export.series_of(line)[0] for axes in figure.axes for line in axes.get_lines() if export.series_of(line)]

    for key, adjective, policy, market, mortgages, spread, top in (
        ("pl", "Polish", "Reference Rate", "Overnight Rate (POLONIA)", {"1-5", "var"}, None, 5e12),
        ("cz", "Czech", "Czech National Bank Policy Rate", "Overnight Rate (CZEONIA)", {"1-5", "5-10", "over10", "var"}, None, 9e12),
        ("hu", "Hungarian", "Magyar Nemzeti Bank Policy Rate", "Overnight Rate (HUFONIA)", {"1-5", "5-10", "over10", "var"}, "10y-3m", 120e12),
        ("ro", "Romanian", "National Bank of Romania Policy Rate", "Interbank Rate (the day's deals, avg.)", {"1-5", "var"}, "10y-3y", 3e12),
    ):
        boxes = {box.key.split(":", 2)[2]: box.value for box in at.checkbox if box.key and box.key.startswith(f"choice:{key}:")}
        found = {name.split(":", 1)[1]: value for name, value in boxes.items() if name.startswith("mortgage-terms:")}
        check(f"{key}: its mortgage rates, the one of over 1 to 5 years ticked", found == {term: term == "1-5" for term in mortgages}, found)
        found = [name.split(":", 1)[1] for name, value in boxes.items() if name.startswith("spread-pairs:") and value]
        check(f"{key}: " + ("no spreads" if spread is None else f"its spreads, {spread} ticked"), found == ([] if spread is None else [spread]) and (spread is not None or not any(name.startswith("spread-pairs:") for name in boxes)), sorted(boxes))
        found = {name.split(":", 1)[1]: value for name, value in boxes.items() if name.startswith("aggregate:")}
        check(f"{key}: " + ("one debt, no list of them" if key == "ro" else "its debt at two values, face value ticked"), found == ({} if key == "ro" else {"gross": True, "market": False}), found)
        levels = [box.label for box in at.checkbox if box.key and box.key.startswith(f"level:{key}:")]
        check(f"{key}: its levels, Central and Local", levels == ["Central", "Local"], levels)
        drawn = curves(at, key)
        check(f"{key}: its debt, 10-year, two rates, mortgage rate and current account drawn", {f"{adjective} General Government Gross Debt", "10-Year Yield", policy, market, "1\u20135-Year Mortgage (new loans, avg.)", "TTM Current Account Credits"} <= set(drawn), drawn)
        limit = at.session_state[web._DRAWING].figures[key].axes[1].get_ylim()[1]
        check(f"{key}: Top in its money, in the address", math.isclose(limit, top) and f"{key}:top:" in address(at), (limit, address(at)))
    log = "\n".join(code.value for block in at.expander if block.label == "Message log" for code in block.code)
    said = ("Poland's overnight rate is from Narodowy Bank Polski (nbp.pl), data updated as at", "Czechia's overnight rate is from the Czech National Bank", "Hungary's bond yields are from the Government Debt Management Agency (ÁKK)",
            "Hungary's overnight rate is from the Magyar Nemzeti Bank", "Romania's bond yields are worked out as the midpoints of the bid and the ask of the fixing of the National Bank of Romania and LSEG",
            "Romania's rate of deals between banks is from the National Bank of Romania")
    check("their offices in the message log, once each", all(log.count(words) == 1 for words in said), {words: log.count(words) for words in said})
    at.checkbox(key="level:ro:f").check()
    at.checkbox(key="level:ro:m").check()
    at.run()
    check("Romania's two levels ticked: drawn, in the address", not at.exception and {"Central Romanian Public Debt", "Local Romanian Public Debt"} <= set(curves(at, "ro")) and "debt:fm" in address(at), (curves(at, "ro"), address(at)))
    for measure in ("10y", "mortgage", "fx"):
        page = new_page(f"--na:us,pl,cz,hu,ro --com:{measure} -s:2015 --e:2026-09-01")
        names = [text.get_text() for axes in page.session_state[web._DRAWING].figures["compare"].axes if axes.get_legend() for text in axes.get_legend().get_texts()]
        wanted = ("PLN", "CZK", "HUF", "RON") if measure == "fx" else ("Poland", "Czechia", "Hungary", "Romania")
        check(f"compared, {measure}: the four drawn", not page.exception and all(any(word in name for name in names) for word in wanted), names)
    for topic, words in (("poland", "Narodowy Bank Polski"), ("czechia", "Czech National Bank"), ("hungary", "Government Debt Management Agency"), ("romania", "LSEG")):
        view = new_page("--e:2026-09-01")
        view.query_params["help"] = topic
        view.run()
        text = "\n".join(block.value for block in view.markdown)
        check(f"?help={topic}: its page, its source named", not view.exception and words in text, text[:60])


def check_european_union(check: Check) -> None:
    """Batch 14.3: the European Union's section: its yields and the euro area's policy rate and overnight rate, whose ⓘ says whose they are; no mortgage or debt list; its four boxes of levels; a limit in euros in the address; compared, its policy rate named the euro area's, and off the shares of a total its members are in."""
    at = new_page("--na:us,eu --debt --policy --yield --pay --eu:top:30t -s:2005 --e:2026-09-01")
    check("no exception", not at.exception, at.exception)
    lists = {box.key.split(":")[2] for box in at.checkbox if box.key and box.key.startswith("choice:eu:")}
    check("its lists: yields and policy rates", lists == {"yields", "policy-terms"}, sorted(lists))
    ticked = {box.key.rsplit(":", 1)[1]: box.value for box in at.checkbox if box.key and box.key.startswith("choice:eu:")}
    check("ticked: the 10-year and the target, not t10, i10 or the market", ticked == {"10y": True, "t10": False, "i10": False, "target": True, "market": False}, ticked)
    levels = [box.label for box in at.checkbox if box.key and box.key.startswith("level:eu:")]
    check("its levels, Central, State, Local, State & Local", levels == ["Central", "State", "Local", "State & Local"], levels)

    def curves(page: AppTest) -> list[str]:
        figure = page.session_state[web._DRAWING].figures["eu"]
        return [export.series_of(line)[0] for axes in figure.axes for line in axes.get_lines() if export.series_of(line)]

    drawn = curves(at)
    check("its debt, 10-year, current account and policy rate drawn, the rate named as the euro area's, no overnight rate", {"EU General Government Gross Debt", "10-Year Yield", "TTM Current Account Credits", "ECB Main Refinancing Rate (euro area)"} <= set(drawn) and not any("Overnight" in name for name in drawn), drawn)
    top = at.session_state[web._DRAWING].figures["eu"].axes[1].get_ylim()[1]
    check("Top, thirty trillion euros", math.isclose(top, 30e12) and "eu:top:" in address(at), (top, address(at)))
    at.checkbox(key="level:eu:p").check()
    at.run()
    check("the state level ticked: drawn, in the address", not at.exception and "State EU Public Debt" in curves(at) and "debt:p" in address(at), (curves(at), address(at)))
    at.checkbox(key="choice:eu:policy-terms:market").check()
    at.checkbox(key="choice:eu:yields:t10").check()
    at.run()
    check("the market and t10 ticked: drawn, each named as the euro area's", not at.exception and {"Overnight Rate (EONIA, €STR from 2019-10) (euro area)", "10-Year Yield Less Euro Area Target"} <= set(curves(at)), (curves(at), address(at)))
    view = new_page("--e:2026-09-01")
    view.query_params["help"] = "policy-rates"
    view.run()
    text = "\n".join(block.value for block in view.markdown)
    check("?help=policy-rates: the Union's rates the euro area's, and the ECB's list of its countries", not view.exception and "Both are the euro area's" in text and "https://www.ecb.europa.eu/euro/intro/html/index.en.html" in text, text[:60])
    for line, left_out in (("--na:us,eu --com:policy", False), ("--na:us,eu --com:t10", False), ("--na:us,de,eu --com:gdp --base-total", True), ("--na:us,eu --com:gdp --base-total", False), ("--na:us,de,eu --com:gdp", False)):
        page = new_page(f"{line} -s:2015 --e:2026-09-01")
        names = [text.get_text() for axes in page.session_state[web._DRAWING].figures["compare"].axes if axes.get_legend() for text in axes.get_legend().get_texts()]
        check(f"compared, {line}: the European Union {'left out' if left_out else 'drawn'}", not page.exception and any("European Union" in name for name in names) != left_out and any(name.startswith("United States") for name in names), names)


def check_settings(check: Check) -> None:
    """Batch 55: the program's own rules shown in place of the charts: each with its default, taken, refused in words, put back; a chart larger than the page draws."""
    from ratesplot import settings, web_settings
    from ratesplot.cli import parse_args
    from ratesplot.compare import CHARTS, build_chart

    def by_the_line(tokens: tuple[str, ...]) -> bytes:
        """The U.S. chart the command line draws."""
        with contextlib.redirect_stdout(io.StringIO()):
            return web.png_bytes(build_chart(next(chart for chart in CHARTS if chart.key == "us"), parse_args([*tokens, "--no-gui"])))

    at = new_page("-u --debt --gdp --reg -s:2005 --e:2026-09-01")
    first = at.session_state[web._DRAWING]
    check("no exception", not at.exception, at.exception)
    check("the button, with none changed", any(each.label == "Settings" for each in at.sidebar.button))
    at.button(key="settings").click().run()
    boxes = {each.key.removeprefix(web_settings.BOX): each for each in (*at.text_input, *at.selectbox) if each.key and each.key.startswith(web_settings.BOX)}
    check("a click: the settings in place of the charts, a box for each", not at.exception and charts_shown(at) == 0
          and set(boxes) == {setting.name for setting in settings.SETTINGS}, sorted(boxes))
    check("each blank, its default in grey, its way back greyed", all(
        boxes[setting.name].value in ("", None) and boxes[setting.name].proto.placeholder == setting.default_caption
        and at.button(key=f"default:{setting.name}").disabled for setting in settings.SETTINGS))
    check("one of a few words is a list of their captions", all(
        list(boxes[setting.name].options) == [caption for _word, caption in setting.choices] for setting in settings.SETTINGS if setting.kind == settings.CHOICE))
    page = " ".join(each.value for each in at.markdown)
    check("each fixed rule, its value and its name", all(rule.where in page and rule.says in page and rule.value_text in page
                                                         for group in settings.FIXED for rule in group.rules))
    check("the settings' keeper is still there", memory(at) is not None)
    check("an option named in a text keeps its two dashes", any("`--dimensions`" in each.value for each in at.caption)
          and not any(re.search(r"(?<!`)--[a-z]", each.value) for each in at.caption if "Default: " in each.value))
    at.text_input(key="setting:segment-width").input("20").run()
    at.text_input(key="setting:title-size").input("99").run()
    check("a value taken, one out of bounds refused in words, no chart drawn yet", at.session_state["value:settings"] == "segment-width=20"
          and any("from 14 to 48" in each.value for each in at.error) and at.text_input(key="setting:title-size").value == "99"
          and at.session_state[web._DRAWING] is first, [each.value for each in at.error])
    at.button(key="default:title-size").click().run()
    check("put back: the refusal gone", not at.error and at.text_input(key="setting:title-size").value == "")
    at.text_input(key="setting:size").input("1200x900").run()
    check("the chart's size: its boxes go with it", at.session_state["value:dimensions"] == "1200x900"
          and at.text_input(key="size:width").value == "1200", at.session_state["value:dimensions"])
    at.button(key="settings:back").click().run()
    drawing = at.session_state[web._DRAWING]
    check("back to the charts, drawn once with them, as the line written draws it", not at.exception and charts_shown(at) == 1
          and "--settings:size=1200x900,segment-width=20" in drawing.tokens and drawing.pngs["us"] == by_the_line(drawing.tokens), drawing.tokens)
    check("the address has them, and the button counts them", "--settings:size=1200x900,segment-width=20" in at.query_params["chart"][0]
          and at.button(key="settings").label == "Settings (2 changed)", at.query_params["chart"])
    button(at, "Reset").click().run()
    check("Reset leaves them", at.session_state["value:settings"] == "size=1200x900,segment-width=20" and at.session_state["value:dimensions"] == "1200x900"
          and button(at, "Reset").disabled, at.session_state["value:settings"])
    at.button(key="settings").click().run()
    at.button(key="settings:reset").click().run()
    check("all put back", at.session_state["value:settings"] == "" and at.session_state["value:dimensions"] == "2048x1536"
          and at.button(key="settings:reset").disabled)

    # The saved files' settings (10.15): taken by the next file, nothing drawn for them; the file is the command line's. With an
    # End, for a chart that ends at a bond's live quote differs from the file saved a moment later while the market is open.
    at.button(key="settings:back").click().run()
    at.text_input(key="value:end").input("2026-09-01").run()
    drawing = at.session_state[web._DRAWING]
    at.button(key="settings").click().run()
    at.text_input(key="setting:watermark").input("Draft, copy = 50 % + é “x” ¥").run()
    at.selectbox(key="setting:watermark-shows").select("both").run()
    at.selectbox(key="setting:pdf-page").select("letter").run()
    at.selectbox(key="setting:file-line").select("out").run()
    at.selectbox(key="setting:file-line").select("in").run()
    check("words chosen and typed: in force, a default chosen again blank", settings.settings_in(at.session_state["value:settings"])
          == (("pdf-page", "letter"), ("watermark", "Draft, copy = 50 % + é “x” ¥"), ("watermark-shows", "both"))
          and at.selectbox(key="setting:file-line").value is None and at.button(key="default:file-line").disabled, at.session_state["value:settings"])
    at.button(key="settings:back").click().run()
    after = at.session_state[web._DRAWING]
    check("back to the charts: nothing drawn, the address with them", not at.exception and after.pngs["us"] is drawing.pngs["us"] and after.finished == drawing.finished
          and any(token.startswith("--settings:pdf-page=letter,watermark=Draft%2C%20copy") for token in after.tokens) and "watermark" in address(at), after.tokens)
    for caption, extension, every in web.EXPORT_CHOICES:
        if every:
            continue
        at.selectbox(key="export:us").select(caption).run()
        _name, _kind, data = clicked_download(at, "download:us")
        check(f"{caption}: the file --save writes, byte for byte", data == as_saved(list(after.tokens), extension))

    linked = new_page("-u --debt --gdp --reg -s:2005 --e:2026-09-01 --set:segment-width=20")
    check("an address with a setting draws the command line's chart", linked.session_state[web._DRAWING].pngs["us"]
          == by_the_line(("-u", "--debt", "--gdp", "--reg", "-s:2005", "--e:2026-09-01", "--settings:segment-width=20")))
    refused = new_page("-u --yield -s:2005 --e:2026-09-01 --settings:title-size=99")
    check("one with a value out of bounds is refused in words, the default charts drawn", any("from 14 to 48" in each.value for each in refused.warning),
          [each.value for each in refused.warning])
    large = new_page("-u --policy -s:2005 --e:2026-09-01 --dim:8000x6000")
    drawing = large.session_state[web._DRAWING]
    check("a chart larger than the page draws: at its shape, smaller, and said so; the line keeps its size",
          web._png_size(drawing.pngs["us"]) == (4096, 3072) and "--dimensions:8000x6000" in drawing.tokens
          and any("the web page draws no larger" in each.value and "8000 x 6000" in each.value for each in large.caption),
          [each.value for each in large.caption if "Drawn" in each.value])
    enormous = new_page("-u --policy -s:2005 --e:2026-09-01 --dim:60000x45000")
    check("one past every bound is refused", any("maximum" in each.value for each in enormous.warning), [each.value for each in enormous.warning])


PAGE_CHECKS = (
    check_address_and_rules, check_page_work, check_bad_addresses, check_view_buttons, check_calendars, check_size_boxes, check_choice_boxes,
    check_nation_sections, check_uk, check_de, check_fr, check_es, check_none_lists, check_greyed, check_wrong_fields, check_layout,
    check_batch15, check_batch9, check_batch94, check_batch17, check_batch91, check_batch95, check_batch104, check_batch105,
    check_batch18, check_batch11, check_batch54_tab, check_batch112, check_batch113, check_batch117, check_batch247, check_batch246, check_batch55_3,
    check_batch281, check_batch28s2, check_batch283, check_batch284, check_batch291, check_batch292, check_batch293,
    check_batch31, check_batch324, check_batch34, check_batch30, check_line_help, check_start_stopped, check_batch134,
    check_batch135, check_batch133, check_batch35, check_front_first, check_wait_colour, check_batch37, check_batch38, check_batch262,
    check_batch263, check_batch512, check_batch581, check_own_prices_box, check_listed_box, check_stocks_box, check_batch473, check_batch46, check_batch141, check_batch142, check_batch503,
    check_batch52, check_tab_rows, check_select_blocks, check_clear_all, check_open_blocks, check_batch514, check_batch516, check_refused_feed, check_batch541, check_batch545, check_batch545b,
    check_batch543, check_batch546, check_batch5417, check_batch5437, check_batch5455, check_batch5441, check_equities, check_companies, check_metals, check_commodities, check_real_fx, check_china, check_mexico, check_south_africa, check_brazil, check_switzerland, check_sweden, check_new_zealand, check_iceland, check_central_europe, check_european_union, check_settings,
)


def check_page(groups=PAGE_CHECKS) -> bool:
    """Run the page's checks, every group of them or those given; True if all passed."""
    results: list[bool] = []

    def check(label: str, condition: bool, detail: object = "") -> None:
        results.append(bool(condition))
        shown = f"  [{detail}]" if not condition or detail else ""
        print(f"{'ok  ' if condition else 'FAIL'} {label}{shown}", flush=True)

    for group in groups:
        print(f"-- {group.__name__}: {group.__doc__.splitlines()[0]}", flush=True)
        began = time.monotonic()
        group(check)
        print(f"   ({time.monotonic() - began:.0f} s)", flush=True)
    print(f"[web] page: {sum(results)} of {len(results)} checks passed")
    return all(results)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", choices=("charts", "page"), help="run one part only")
    parser.add_argument("--group", help="comma-separated groups of the page's checks alone (front_first, batch35)")
    parser.add_argument("--part", help="I/N: every Nth case, and every Nth group of the page's checks, from the Ith, for N runs side by side")
    parser.add_argument("--cases", help=f"comma-separated regression cases for the charts part (default: {','.join(CHART_CASES)})")
    parser.add_argument("--cache", type=Path, help="download cache folder (default out/download_cache, or out/synthetic_cache)")
    parser.add_argument(
        "--synthetic", action="store_true", help="made-up data in each source's format, no network (tools/synthetic_sources.py)"
    )
    parser.add_argument("--verbose", action="store_true", help="show the command line's own output")
    parser.add_argument("--list", action="store_true", help="list the chart cases and exit")
    args = parser.parse_args(argv)
    cases = tuple(side_by_side.part_of(args.cases.split(",") if args.cases else CHART_CASES, args.part))
    if args.list:
        for name in cases:
            print(f"{name:12} {' '.join(CASES[name])}")
        return 0

    if args.synthetic:
        print("[web] SYNTHETIC data (tools/synthetic_sources.py): proves code paths, not the data")
        synthetic_sources.install_synthetic_cache(http, (args.cache or ROOT / "out" / "synthetic_cache").resolve())
    else:
        install_disk_cache(http, (args.cache or ROOT / "out" / "download_cache").resolve())
    passed = True
    if args.only in (None, "charts"):
        print(f"[web] charts: the page's drawing against the command line's, {len(cases)} case(s)")
        same = check_charts(cases, ROOT / "out" / "verify_web", verbose=args.verbose)
        print("[web] charts: ALL IDENTICAL" if same else "[web] charts: SOME DIFFER")
        passed &= same
    if args.only in (None, "page"):
        print("[web] page: Streamlit's AppTest")
        named = {f"check_{name}" for name in args.group.split(",")} if args.group else None
        groups = [group for group in PAGE_CHECKS if named is None or group.__name__ in named]
        passed &= bool(groups) and check_page(side_by_side.part_of(groups, args.part))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
