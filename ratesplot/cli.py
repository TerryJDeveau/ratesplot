"""Command-line parsing and the program entry point.

Canadian and/or U.S. benchmark bond yields vs public debt, TTM nominal GDP and
TTM interest outlays, on a two-axis chart per country.

Every option is declared once, in ``options.OPTIONS``; this module only walks
that table (the matching rules are described in the ``options`` docstring).
``--help`` prints the reference generated from the same table. Turning the
recognised choices into a PlotConfig, including the rules that span several
options, is ``options.config_from_choices``, which the GUI shares.
"""

from __future__ import annotations

import argparse
import sys
import time
from dataclasses import replace
from datetime import datetime
from functools import partial
from typing import Callable

import pandas as pd

from . import export
from .config import COMPANIES, COMPARE_KEY, COMPARE_TAB_TITLE, EQUITIES, NATIONS, Nation, PlotConfig, nation_by_code, nation_by_key
from .console import tolerant_output
from .options import (
    commodity_word,
    equity_word,
    OPTIONS,
    Kind,
    Option,
    config_from_choices,
    help_epilog,
    nation_choice,
    options_in,
    options_of,
    per_nation,
    spells,
    switch_of,
)
from .http import drawing_downloads, enable_download_cache, enable_last_good_copies, not_drawn_line
from .http import not_drawn as why_not_drawn
from .compare import CHARTS, build_chart, run_compare
from .plotting import (
    end_to_resolve, resolve_end, resolve_start, run_au, run_cdn, run_cn, run_de, run_dk, run_es, run_fi, run_fr, run_ie, run_in, run_it, run_xag, run_xau, run_xpd, run_xpt, run_wti, run_brt, run_gsl, run_dsl, run_hhg, run_cpr, run_wht, run_ric, run_soy, run_maz, run_eug, run_lng, run_euro_nation, run_jp, run_kr, run_mx, run_nl, run_no, run_pt,
    run_uk, run_us, run_za, run_br, run_ch, run_cz, run_eu, run_hu, run_is, run_nz, run_pl, run_ro, run_se,
)
from .refresh import Ticker, forget_old_downloads


# ---------------------------------------------------------------------------
# Token matching
# ---------------------------------------------------------------------------

_WITHOUT_VALUE = (Kind.FLAG, Kind.TOGGLE, Kind.SWITCH)
_WITH_OFF_FORM = (Kind.FLAG, Kind.TOGGLE)  # the kinds that take "no-"


def _spelled(
    token: str, word: str, kinds: tuple[Kind, ...], *, removes: bool = False, off_command_line: bool = False
) -> Option | None:
    """Return the option of one of ``kinds`` that ``word`` spells, or None; raise if two do.

    ``removes`` picks the VALUE options spelled after "no-" (``Option.removes``)
    instead of the others; it never matters for the other kinds. Only the
    options on the command line are spelled (``Option.command_line``), or,
    with ``off_command_line``, only those that are not.
    """
    found = [
        option for option in OPTIONS
        if option.kind in kinds and option.removes == removes and option.command_line != off_command_line
        and spells(option, word)
    ]
    if len(found) > 1:
        raise ValueError(f"{token} is ambiguous: it could be " + " or ".join(f"--{option.name}" for option in found))
    return found[0] if found else None


def match_token(token: str) -> tuple[Option, str | bool] | None:
    """Return the option a token spells, with its raw value, or None to hand it to argparse.

    The raw value is the text after the colon for ``VALUE`` options, and
    True/False (False when prefixed ``no-``) for the others. Raises
    ValueError for a token that spells an option in the wrong form: a value
    for one that takes none (``-r:1``), none for one that needs it
    (``--dimensions``), or a leading part two options share (``--m:5``).
    The rules are in the ``options`` docstring.
    """
    core = token.lstrip("-")
    if not core:
        return None
    lower = core.lower()

    if ":" in lower:
        key = lower.partition(":")[0]
        # "no-" before a value: an option that takes its list out (--no-yields:30).
        if key.startswith("no-"):
            option = _spelled(token, key[3:], (Kind.VALUE,), removes=True)
            if option is not None:
                return option, core.partition(":")[2]
        option = _spelled(token, key, (Kind.VALUE,))
        if option is not None:
            return option, core.partition(":")[2]
        # Never another option with the same first letter: "-r:1" is not "--reg:1".
        takes_none = _spelled(token, key, _WITHOUT_VALUE)
        if takes_none is not None:
            raise ValueError(f"{token}: --{takes_none.name} takes no value")
        _refuse_nation_switch(token, key.removeprefix("no-"))
        return None

    is_negative = lower.startswith("no-")
    name = lower[3:] if is_negative else lower
    option = _spelled(token, name, _WITH_OFF_FORM if is_negative else _WITHOUT_VALUE)
    if option is not None:
        return option, not is_negative
    if not is_negative:
        needs_value = _spelled(token, name, (Kind.VALUE,))
        if needs_value is not None:
            raise ValueError(f"{token} needs a value: {needs_value.usage}")
    _refuse_nation_switch(token, lower.partition(":")[0].removeprefix("no-"))
    return None


def _refuse_nation_switch(token: str, word: str) -> None:
    """Raise, naming --nations, for a token that would name a nation chosen only by --nations:LIST ("--uk", "--ger"), or --commodities for a commodity ("--gold").

    Only after the token has matched nothing else ("--de" is --debt). Its
    nation's codes count too ("--gb"), as does any leading part of its
    switch's names from the fewest letters allowed.
    """
    letters = "".join(ch for ch in word if ch.isalnum())
    for nation in NATIONS:
        switch = next(option for option in options_in("country") if option.fields == (nation.show_field,))
        if switch.command_line:
            continue
        if letters in nation.codes or spells(switch, word):
            if nation.commodity:
                raise ValueError(f"{token}: {nation.name} is chosen with --commodities:{commodity_word(nation)}")
            if nation.shares_of:
                raise ValueError(f"{token}: {nation.name} is chosen with --equities:{equity_word(nation)}")
            if nation.company:
                raise ValueError(f"{token}: {nation.name} is chosen with --companies:{nation.codes[0]}")
            raise ValueError(
                f"{token}: {nation.name} is chosen with --nations:{nation.codes[0]} "
                f"(with others: --nations:ca,us,{nation.codes[0]})"
            )


def match_prefixed(token: str) -> tuple[Nation, Option, str] | None:
    """Return ``(nation, option, raw value)`` for a value given for one nation (``--us:top:20t``), or None.

    The part before the first colon must be a nation's code exactly; the rest
    is matched as a token of its own (``match_token``), and must be a value
    option that can differ by nation (``options.per_nation``). None when the
    token has no nation's code in front (a country written otherwise,
    ``--u:top:20t``, is an error), or when the rest spells nothing and
    has no value (``--cdn:x``, which ``match_token`` then reports as before:
    --cdn takes no value). Raises ValueError for anything else after a code.
    """
    code, colon, rest = token.lstrip("-").partition(":")
    nation = nation_by_code(code, prefix=True) if colon else None
    named = _spelled(token, code.lower(), (Kind.SWITCH,)) or _spelled(token, code.lower(), (Kind.SWITCH,), off_command_line=True)
    if nation is None and ":" in rest and named in options_in("country"):
        codes = ", ".join(code for nation in NATIONS for code in nation.codes if code not in nation.list_only_codes)
        raise ValueError(f"{token}: a nation's code is written in full ({codes})")
    if nation is None or not rest:
        return None
    try:
        matched = match_token(f"--{rest}")
    except ValueError as exc:
        raise ValueError(f"{token}: {exc}") from None
    if matched is None:
        if ":" not in rest:
            return None
        raise ValueError(f"{token}: {rest.partition(':')[0]} is not an option")
    option, value = matched
    if not per_nation(option):
        allowed = ", ".join(other.usage.split(" / ")[0] for other in OPTIONS if per_nation(other))
        raise ValueError(f"{token}: --{option.name} is the same for every chart; a nation's code goes only on {allowed}")
    return nation, option, str(value)


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    """Return the argparse parser, with the generated reference as epilog.

    The ``SWITCH`` options are declared to it for its usage line and
    ``--help`` only: ``match_token`` recognises them, so argparse never
    receives one (nor gets to apply its own abbreviation rules to them).
    """
    parser = argparse.ArgumentParser(
        description="Plot Canadian and/or U.S. benchmark yields vs public debt, TTM GDP, and interest.",
        epilog=help_epilog(),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    for option in options_of(Kind.SWITCH):
        if not option.command_line:
            continue
        parser.add_argument(option.flag, dest=option.fields[0], action="store_true", default=False, help=option.flag_help)
    return parser


def sort_tokens(raw_tokens: list[str]) -> tuple[dict[str, str], dict[str, bool], list[str], list[str]]:
    """Sort command-line tokens into ``(payloads, flags, unmatched, misspelled)``; never exits.

    Table-matched tokens are recorded (the last occurrence wins; a value for
    one nation under "NATION:OPTION", ``match_prefixed``); ``unmatched``
    are the tokens the table does not know (``--help``, or unrecognised), for
    argparse; ``misspelled`` holds a message for each token that spells an
    option in the wrong form (``match_token``), or a bad ``--nations:LIST``
    or ``--commodities:LIST`` (56.1) or ``--equities:LIST`` (batch 57) or ``--companies:LIST`` (14.0), each of which is recorded as the switches
    of those it names. The web page reads a chart's
    command line from its address with this, where exiting is not an option.
    """
    payloads: dict[str, str] = {}
    flags: dict[str, bool] = {}
    unmatched: list[str] = []
    misspelled: list[str] = []
    for token in raw_tokens:
        try:
            prefixed = match_prefixed(token)
            matched = None if prefixed else match_token(token)
        except ValueError as exc:
            misspelled.append(str(exc))
            continue
        if prefixed:
            nation, option, value = prefixed
            payloads[nation_choice(nation, option)] = value
        elif matched is not None and matched[0].name in ("nations", "commodities", "equities", "companies"):
            # As if each nation's switch were given (--nations:ca,us is -c -u).
            try:
                flags.update({switch_of(nation_by_key(key)): True for key in matched[0].parse(str(matched[1]))})
            except ValueError as exc:
                misspelled.append(str(exc))
        elif matched is None:
            unmatched.append(token)
        elif matched[0].kind is Kind.VALUE:
            payloads[matched[0].name] = str(matched[1])
        else:
            flags[matched[0].name] = bool(matched[1])
    return payloads, flags, unmatched, misspelled


def parse_choices(argv: list[str] | None = None) -> tuple[dict[str, str], dict[str, bool], argparse.ArgumentParser]:
    """Return what the command line explicitly chose, as ``(payloads, flags, parser)``.

    Only options actually given appear (see ``options`` for the shapes). The
    GUI needs this, not just the resulting PlotConfig, to lay the command line
    over the remembered settings. Unrecognised and misspelled tokens exit
    via argparse.
    """
    parser = build_parser()
    raw_tokens = list(argv) if argv is not None else sys.argv[1:]
    payloads, flags, argparse_tokens, misspelled = sort_tokens(raw_tokens)

    # argparse sees only what the table did not match: it prints --help, or
    # reports unrecognised tokens, before misspelled ones and bad values.
    parser.parse_args(argparse_tokens)
    if misspelled:
        parser.error(misspelled[0])
    return payloads, flags, parser


def parse_args(argv: list[str] | None = None) -> PlotConfig:
    """Parse the command line into an immutable :class:`PlotConfig`."""
    payloads, flags, parser = parse_choices(argv)
    try:
        return config_from_choices(payloads, flags)
    except ValueError as exc:
        parser.error(str(exc))


def save_charts(config: PlotConfig, files: export.SavedFiles | None = None) -> list[str]:
    """Draw the charts and write them to ``config.save`` (batch 11.1, decision 46); return the charts not drawn.

    Each chart is drawn as the window draws it (``plotting.build_figure``,
    byte for byte the command line's chart) and written in the format of the
    file's extension (``saved_files``). An image, a CSV or a TSV holds one chart, so
    each chart has a file of its own, named with its nation's first code
    (``rates.png`` -> ``rates_ca.png``, ``rates_us.png``), even when one
    chart is drawn, so a name says whose chart it is; an XLSX is one workbook,
    a sheet for each chart, named as the window's tabs. A chart that cannot be
    drawn is named as the windows' path names it, and the others written.
    Each file is written through a temporary file swapped in (``files``, one
    for a run with all its refreshes; batch 11.3): a name this run wrote is
    replaced, one already there or held by another program gives way to the
    next free name, "_1" on (batch 33).
    """
    from . import saved_files  # only for a file: neither the window nor a plain chart needs it yet
    from .frontend import png_bytes  # the window's PNG bytes: the regression set's, metadata and all

    path = config.save
    assert path is not None
    files = export.SavedFiles() if files is None else files
    extension = export.format_of(path)
    not_drawn: list[str] = []
    sheets: list[saved_files.SavedChart] = []
    for country in CHARTS:
        if not getattr(config, country.show_field):
            continue
        # A nation's chart, or the comparison chart (batch 26): "Compare", its file "rates_compare.png".
        nation = nation_by_key(country.key)
        name, code = (nation.name, nation.codes[0]) if nation is not None else (COMPARE_TAB_TITLE, COMPARE_KEY)
        try:
            figure = build_chart(country, config)
        except Exception as exc:  # named here and at the end, never swallowed
            why, trace = why_not_drawn(exc)
            if trace is not None:
                sys.stderr.write(trace)
            print(not_drawn_line(f"the {name} chart", why))
            not_drawn.append(name)
            continue
        # Drawn as a picture first in any case, as the window's and the page's charts are when they are exported.
        chart = saved_files.SavedChart(figure, png_bytes(figure) if extension in export.IMAGE_FORMATS else b"", config, country.key, name)
        if extension == ".xlsx":
            sheets.append(chart)
            continue
        written = files.write(export.per_nation_path(path, code), saved_files.file_bytes(extension, [chart]))
        print(f"Saved {written}")
    if sheets:
        written = files.write(path, saved_files.file_bytes(extension, sheets))
        print(f"Saved {written} ({len(sheets)} sheet{'s' if len(sheets) > 1 else ''})")
    return not_drawn


def _read_again(payloads: dict[str, str], flags: dict[str, bool], start: pd.Timestamp | None) -> PlotConfig:
    """The command line's choices read again for an automatic refresh (batch 11.3): a blank End is today's date, or later (batch 32.4).

    The start found at the first drawing is kept: the automatic start's
    trial pass would ask every source again, for the same date. A blank End
    is found again (``plotting.resolve_end``), so a change announced since
    the last refresh carries the charts to its day.
    """
    return resolve_end(replace(config_from_choices(payloads, flags), start=start))


def keep_saving(again: Callable[[], PlotConfig], files: export.SavedFiles, not_drawn: list[str]) -> list[str]:
    """Write the --save files again every few minutes until Ctrl-C (--auto-refresh, batch 11.3); return the charts not drawn the last time.

    Each refresh does what the window's Refresh does: the downloads kept over
    an hour dropped, then the charts drawn and written again, with the quotes
    of the moment; outside market hours only when a quote has changed
    (``refresh.Ticker``). ``again`` gives the choices afresh, so a blank End
    is today's date; when nothing new can come any more (an End given as
    today, now past), it ends by itself. Between refreshes no file is held open.
    """
    config = again()
    minutes = config.refresh_minutes
    print(f"Automatic refresh every {minutes} minutes: press Ctrl-C to end it.")
    ticker = Ticker()
    try:
        while True:
            time.sleep(minutes * 60)
            config = again()
            reason = config.refresh_brings_nothing
            if reason is not None:
                print(f"Automatic refresh ended: {reason}.")
                break
            with drawing_downloads():
                print(f"--- automatic refresh, {datetime.now():%Y-%m-%d %H:%M:%S}")
                if not ticker.due(config):
                    continue
                said = forget_old_downloads()
                print(f"{said[0].upper()}{said[1:]}.")
                not_drawn = save_charts(config, files)
    except KeyboardInterrupt:
        print("Automatic refresh ended (Ctrl-C).")
    return not_drawn


def main(argv: list[str] | None = None) -> None:
    """Parse the command line, then write the charts to a file, or open the GUI, or draw them in matplotlib windows."""
    tolerant_output()
    payloads, flags, parser = parse_choices(argv)
    try:
        config = config_from_choices(payloads, flags)
    except ValueError as exc:
        parser.error(str(exc))

    if config.about_file is not None:
        from .file_reader import told

        try:
            print(told(config.about_file, export.SavedFiles().write))
        except ValueError as unread:  # no such file, or none this reads
            print(unread)
            sys.exit(1)
        return
    if config.version or config.save is not None:
        from .version import version_line  # the window's and the page's text (batch 11.7)

        # --save shows no window, so its first line says which build wrote
        # the files (Terry, 2026-10-28): "ratesplot v6.21, build: 1a2b3c4"; RatesPlot in camel case since 9.27
        # (batch 52.1; Terry, 2026-12-08: "use the camel case convention for the word “RatesPlot” wherever possible").
        # --ver with --save goes on and saves (batch 37.2; until then it printed and stopped).
        # --ver alone, on a command line, is answered in ratesplot.py, without this module.
        print(version_line())
        if config.version and config.save is None:
            return
    if config.gui and config.save is None:
        # Imported here so --no-gui runs (and the harnesses) never load tkinter.
        from .gui import run_gui

        run_gui(config, payloads, flags)
        return
    # --rem on a run with no window (batch 38.1): before the drawing, which a
    # plain window or --auto-refresh holds until it is closed or stopped.
    if config.remember:
        from .frontend import remember_from_command_line, state_path

        error = remember_from_command_line(config, payloads, flags)
        print(error or f"Settings remembered in {state_path()}.")

    # Each download's last good copy kept, and drawn when its source fails,
    # with a warning at the end of the run (batch 20). The harnesses replace
    # the cache the copies are kept in, so they never write or read one. Their
    # folder's pass (batch 41.2) says nothing unless it meets an error.
    copies_note = enable_last_good_copies()
    if copies_note:
        print(f"  Note: {copies_note}")
    # The automatic refresh (batch 11.3): none where nothing new can come, said once.
    refreshing = config.auto_refresh and config.refresh_brings_nothing is None
    if config.auto_refresh and not refreshing:
        print(f"Automatic refresh: nothing new can come, since {config.refresh_brings_nothing}; the charts are drawn once.")
    # The master currency (batch 30) said once where it changes no chart.
    if config.master_currency is not None and config.master_brings_nothing is not None:
        print(f"--master:{config.master_currency} changes nothing, since {config.master_brings_nothing}.")
    if refreshing:
        # Each download kept, so that a refresh asks again only for the
        # quotes and what is over an hour old, as the window's Refresh does.
        enable_download_cache()
    files = export.SavedFiles()
    again: Callable[[], PlotConfig] | None = None
    # One drawing for the message log: a line for each real download, the
    # trial pass's included (http.drawing_downloads).
    with drawing_downloads():
        if config.show_compare:
            # The comparison chart (batch 26) reads what the nations' charts have
            # downloaded: keep each download for this run, so none is asked for twice.
            enable_download_cache()
        if config.start is None or end_to_resolve(config):
            # The start, or a blank End (batch 32.4), is found from the data
            # (plotting.resolve_start), which are then prepared again from it:
            # keep each download for this run, so no source is fetched twice.
            enable_download_cache()
            config = resolve_start(config)
        if refreshing:
            again = partial(_read_again, payloads, flags, config.start)
        # Each chart on its own: one whose source is down (FRED's maintenance
        # page, 2026-10-21) is named in one line, "NOT DRAWN: ..." (batch 19.4;
        # the traceback too for an unexpected error), and the rest drawn.
        not_drawn = save_charts(config, files) if config.save is not None else []
        if refreshing and config.save is None:
            print(f"Automatic refresh every {config.refresh_minutes} minutes, while each window is open.")
        for shown, run, name in (
            (config.show_cdn, run_cdn, "Canada"),
            (config.show_us, run_us, "United States"),
            (config.show_uk, run_uk, "United Kingdom"),
            (config.show_de, run_de, "Germany"),
            (config.show_fr, run_fr, "France"),
            (config.show_pt, run_pt, "Portugal"),
            (config.show_it, run_it, "Italy"),
            (config.show_es, run_es, "Spain"),
            (config.show_nl, run_nl, "Netherlands"),
            (config.show_jp, run_jp, "Japan"),
            (config.show_au, run_au, "Australia"),
            (config.show_fi, run_fi, "Finland"),
            (config.show_ie, run_ie, "Ireland"),
            (config.show_dk, run_dk, "Denmark"),
            (config.show_no, run_no, "Norway"),
            (config.show_kr, run_kr, "South Korea"),
            (config.show_in, run_in, "India"),
            (config.show_cn, run_cn, "China"),
            (config.show_mx, run_mx, "Mexico"),
            (config.show_za, run_za, "South Africa"),
            (config.show_br, run_br, "Brazil"),
            (config.show_ch, run_ch, "Switzerland"),
            (config.show_se, run_se, "Sweden"),
            (config.show_nz, run_nz, "New Zealand"),
            (config.show_is, run_is, "Iceland"),
            (config.show_pl, run_pl, "Poland"),
            (config.show_cz, run_cz, "Czechia"),
            (config.show_hu, run_hu, "Hungary"),
            (config.show_ro, run_ro, "Romania"),
            (config.show_eu, run_eu, "European Union"),
            (config.show_xau, run_xau, "Gold"),
            (config.show_xag, run_xag, "Silver"),
            (config.show_xpt, run_xpt, "Platinum"),
            (config.show_xpd, run_xpd, "Palladium"),
            (config.show_cpr, run_cpr, "Copper"),
            (config.show_wti, run_wti, "WTI crude oil"),
            (config.show_brt, run_brt, "Brent crude oil"),
            (config.show_gsl, run_gsl, "NYH gasoline"),
            (config.show_dsl, run_dsl, "NYH diesel"),
            (config.show_hhg, run_hhg, "Henry Hub NG"),
            (config.show_eug, run_eug, "Europe NG"),
            (config.show_lng, run_lng, "Japan LNG"),
            (config.show_wht, run_wht, "Wheat"),
            (config.show_ric, run_ric, "Rice"),
            (config.show_soy, run_soy, "Soybeans"),
            (config.show_maz, run_maz, "Maize"),
            *((getattr(config, index.show_field), partial(run_euro_nation, index.key), index.name) for index in EQUITIES),  # batch 57
            *((getattr(config, company.show_field), partial(run_euro_nation, company.key), company.name) for company in COMPANIES),  # 14.0
            # The comparison chart (batch 26), after the nations', drawn once (no automatic refresh in the prototype).
            (config.show_compare, lambda config, _again: run_compare(config), COMPARE_TAB_TITLE),
        ):
            if not shown or config.save is not None:
                continue
            try:
                run(config, again)
            except Exception as exc:  # named here and at the end, never swallowed
                why, trace = why_not_drawn(exc)
                if trace is not None:
                    sys.stderr.write(trace)
                print(not_drawn_line(f"the {name} chart", why))
                not_drawn.append(name)
    if again is not None and config.save is not None:
        not_drawn = keep_saving(again, files, not_drawn)
    if not_drawn:
        print(f"Charts not drawn: {', '.join(not_drawn)}.")
        sys.exit(1)
    print("All requested charts finished.")
