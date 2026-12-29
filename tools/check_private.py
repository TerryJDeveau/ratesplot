#!/usr/bin/env python3
"""Check Private data (batch 57.1) without a network: where the private indexes may never be, their password, and their charts, on made-up figures.

First the guards, which matter more than the charts: no option, command line,
address, saved file's line, bake or file of the repository names one; none is
written to the disk; the page draws none. The password is a made-up one, in a
scratch settings folder. The window's part is ``verify_gui``'s group
``private``.

Usage (from the project root)::

    python tools/check_private.py
"""

from __future__ import annotations

import contextlib
import io
import itertools
import json
import os
import random
import re
import sys
import tempfile
from dataclasses import fields, replace
from pathlib import Path
from unittest import mock

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from ratesplot import compare, export, file_properties, http, options, plotting, private_data, redraw, wait  # noqa: E402
from ratesplot.cli import sort_tokens  # noqa: E402
from ratesplot.config import COMPARE_COLOURS, EQUITIES, NATIONS, PRICED, PRIVATE_COLOURS, PRIVATE_INDEXES, PRIVATE_KEYS, PlotConfig, nation_by_code, nation_by_key  # noqa: E402

RESULTS: list[bool] = []
DAY = pd.Timestamp
START, END = DAY("2020-01-01"), DAY("2020-12-31")
CODES = [index.private for index in PRIVATE_INDEXES]
PASSWORD = "made-up for the check, é"
# A dollar's worth of each currency by the day: Canada's rises through the year.
DAYS = pd.date_range("2019-01-01", "2021-12-31", freq="B")
RATES = {"USD": pd.Series(1.0, DAYS), "CAD": pd.Series([1.2 + 0.0001 * place for place in range(len(DAYS))], DAYS)}


def check(label: str, condition: bool, detail: object = "") -> None:
    RESULTS.append(bool(condition))
    print(f"{'ok  ' if condition else 'FAIL'} {label}" + (f"  [{detail}]" if not condition or detail != "" else ""))


def raised(call) -> tuple[str, str]:
    """The class and the message of what ``call`` raises, ("", "") for nothing."""
    try:
        call()
    except Exception as exc:
        return type(exc).__name__, str(exc)
    return "", ""


def silently(call):
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        result = call()
    return result, said.getvalue()


def made_up(series_id: str, _since=None) -> pd.DataFrame:
    """A series' answer as FRED's API gives it, a figure a day, a blank among them."""
    place = CODES.index(series_id) + 1 if series_id in CODES else 9
    values = [1000.0 * place + number for number in range(len(DAYS))]
    values[5] = float("nan")
    return pd.DataFrame({"DATE": DAYS, series_id: values})


@contextlib.contextmanager
def stand_ins():
    """FRED's answers made up, a key pretended, the exchange rates flat or known; Private data open for the while."""
    with (mock.patch.object(http, "_fred_api_download", made_up), mock.patch.object(http, "fred_api_key", lambda: "0" * 32),
          mock.patch.object(private_data, "units_per_usd_history", lambda currency, until=None: RATES[currency].loc[:until]),
          mock.patch.object(plotting, "fred_ahead_for", lambda currencies: None), mock.patch.object(private_data, "_open", True)):
        yield


def drawn(chart_key: str, config: PlotConfig):
    chart = next(chart for chart in compare.CHARTS if chart.key == chart_key)
    return compare.build_chart(chart, config)


def curves(figure) -> list[str]:
    return [export.series_of(line)[0] for ax in figure.axes for line in ax.get_lines() if export.series_of(line)]


# ---------------------------------------------------------------------------


def check_lists() -> None:
    print("-- in no list that the page, the command line or the bake walks")
    others = {nation.key for nation in (*NATIONS, *EQUITIES, *PRICED)}
    check("no nation, commodity or share index of the program's lists", not others & set(PRIVATE_KEYS) and not {country.key for country in plotting.COUNTRIES} & set(PRIVATE_KEYS))
    check("found by key alone, never by a code", all(nation_by_key(index.key) is index for index in PRIVATE_INDEXES)
          and not any(nation_by_code(code) for index in PRIVATE_INDEXES for code in index.codes))
    check("no option sets them or names them", not any("private" in field or field in {index.show_field for index in PRIVATE_INDEXES} for option in options.OPTIONS for field in option.fields)
          and not any(word in option.names for option in options.OPTIONS for index in PRIVATE_INDEXES for word in index.codes))
    check("the config's field empty by default, their show_ names no fields", PlotConfig().private_indexes == () and not {index.show_field for index in PRIVATE_INDEXES} & {field.name for field in fields(PlotConfig)})
    check("no colour of a nation's, whose line may be beside", not set(PRIVATE_COLOURS.values()) & set(COMPARE_COLOURS.values()))
    check("a colour, a name and an owner each", set(PRIVATE_COLOURS) == set(PRIVATE_KEYS) and len(set(PRIVATE_COLOURS.values())) == 4 and all(index.owner and index.private for index in PRIVATE_INDEXES))


def check_choices() -> None:
    print("-- no choices give one, and nothing written from the choices names one")
    draw = random.Random(57)
    switches = [option.name for option in options.OPTIONS if option.kind is not options.Kind.VALUE]
    found, tried = [], 0
    for _ in range(300):
        flags = {name: draw.random() < 0.5 for name in draw.sample(switches, 12)}
        with contextlib.suppress(ValueError):
            found.append(options.config_from_choices({}, flags).private_indexes)
            tried += 1
    check("300 random choices: none of them private", tried > 50 and set(found) == {()}, tried)
    config = replace(options.config_from_choices({}, {"us": True}), start=START, end=END, private_indexes=PRIVATE_KEYS)
    line, link = file_properties.command_line(config), file_properties.web_link(config)
    words = re.compile("|".join(map(re.escape, (*CODES, *PRIVATE_KEYS, "private", "nasdaq"))), re.IGNORECASE)
    check("a saved file's command line and web link name none", not words.search(line) and not words.search(link) and "--U" in line, line)
    for word in ("sp500", "DOW", "nasdaq", "ndx", "ca,sp500"):
        _payloads, flags, _unmatched, misspelled = sort_tokens([f"--equities:{word}"])
        check(f"--equities:{word} refused in words", not flags and len(misspelled) == 1 and "is private data, drawn in the window alone" in misspelled[0], misspelled)
    refused = [sort_tokens([token])[2:] for token in ("--sp500", "--dow:top:200", "--nasdaq")]
    check("nor does an option or a prefix take one", all(any(each) for each in refused), refused)


def check_repository() -> None:
    print("-- nothing of theirs in the repository, its bake or its job")
    pattern = re.compile(r"\b(" + "|".join(CODES) + r")\b")
    data = [path for path in (ROOT / "ratesplot" / "data").rglob("*") if path.is_file()]
    check("no baked file of theirs", len(data) > 300 and not [path.name for path in data if pattern.search(path.stem.upper())], len(data))
    allowed = {"config.py", "check_private.py", "verify_gui.py", "private-data.md"}  # the window's check looks for them where they mustn't be
    sources = [path for folder in ("ratesplot", "tools", "docs", ".github") for path in (ROOT / folder).rglob("*") if path.suffix in (".py", ".md", ".yml", ".json", ".txt")]
    named = {path.name for path in sources if pattern.search(path.read_text(encoding="utf-8", errors="replace"))}
    check("their codes stand in the list, its help and the two checks alone, so in no bake", len(sources) > 100 and named <= allowed and "config.py" in named, sorted(named))


def check_disk() -> None:
    print("-- never on the disk")
    with tempfile.TemporaryDirectory(prefix="ratesplot_private_") as folder, stand_ins():
        with mock.patch.object(http, "_copies_folder", Path(folder)), mock.patch.object(http, "_download_cache", {}):
            silently(lambda: http.fetch_fred_csv("DGS10"))
            after_public = len(list(Path(folder).iterdir()))
            for index in PRIVATE_INDEXES:
                silently(lambda index=index: private_data.index_values(index))
            after_private = len(list(Path(folder).iterdir()))
            held = [key for key in http._download_cache if key[-1] == http.NEVER_ON_DISK]
            check("another series' last good copy is kept, none of theirs", (after_public, after_private) == (1, 1), (after_public, after_private))
            check("each asked once in a window: held in its memory", len(held) == 4)
        source_down = mock.patch.object(http, "_fred_api_download", mock.Mock(side_effect=ConnectionError("down")))
        with mock.patch.object(http, "_copies_folder", Path(folder)), mock.patch.object(http, "_download_cache", None), source_down:
            check("FRED down: no copy stands in", raised(lambda: silently(lambda: private_data.index_values(PRIVATE_INDEXES[0])))[0] == "ConnectionError")


def check_password() -> None:
    print("-- the password")
    with tempfile.TemporaryDirectory(prefix="ratesplot_private_") as folder, mock.patch.dict(os.environ, {"APPDATA": folder}), mock.patch.object(private_data, "SCRYPT_COST", 2**10):
        private_data.shut()
        path = private_data.password_path()
        check("its file in the user's own folder, none at first", path == Path(folder) / "ratesplot" / "private_data.json" and not private_data.password_is_set())
        check("a blank one is none", private_data.give("") is not None and not private_data.is_open() and not path.exists())
        check("the figures shut with it", raised(lambda: private_data.index_values(PRIVATE_INDEXES[0]))[0] == "PrivateDataShut")
        (first, said) = silently(lambda: private_data.give(PASSWORD))
        kept = path.read_text(encoding="utf-8")
        check("where none is set, the first one typed is set, and opens it; nothing printed", first is None and private_data.is_open() and path.exists() and said == "")
        check("its hash alone is kept", PASSWORD not in kept and "made-up" not in kept and set(json.loads(kept)) == {"about", "salt", "cost", "block", "parallel", "hash"})
        check("no temporary file is left", [each.name for each in path.parent.iterdir()] == ["private_data.json"])
        private_data.shut()
        check("shut again: a wrong one refused, the right one opens", private_data.give("another") == "That is not the password." and not private_data.is_open() and private_data.give(PASSWORD) is None and private_data.is_open())
        private_data.shut()
        check("é typed as two characters is the same letter", private_data.give("made-up for the check, e\u0301") is None)
        check("a blank box leaves it as it is", private_data.change("") is None and path.read_text(encoding="utf-8") == kept)
        check("the same one kept again has another salt", private_data.change(PASSWORD) is None and json.loads(path.read_text(encoding="utf-8"))["hash"] != json.loads(kept)["hash"])
        check("changed: the new one opens it, the old one no more", private_data.change("the second") is None and (private_data.shut(), private_data.give(PASSWORD))[1] is not None and private_data.give("the second") is None)
        private_data.shut()
        check("not to be changed while shut", private_data.change("a third") is not None and private_data.give("the second") is None)
        private_data.shut()
        clock = itertools.count(1000.0, 0.01)
        with mock.patch.object(private_data.time, "monotonic", lambda: next(clock)):
            said_of = [private_data.give("wrong") for _ in range(5)]
            waiting = private_data.give("the second")
            check("five wrong in a row: a minute's wait, the right one waiting too", "wait 60 s" in said_of[4] and all("wait" not in each for each in said_of[:4]) and "wait 60 s" in waiting and not private_data.is_open(), (said_of[4], waiting))
            clock = itertools.count(1061.0, 0.01)
            check("after it, the right one opens", private_data.give("the second") is None)
        private_data.shut()
        path.write_text("{", encoding="utf-8")
        path.write_text(json.dumps({"salt": "00", "hash": "00", "cost": 1 << 40, "block": 8, "parallel": 1}), encoding="utf-8")
        check("a cost no computer can meet is a damaged file too", "can't be read" in (private_data.give("the second") or ""))
        path.write_text("{", encoding="utf-8")
        check("a damaged file says so, with its place, and is not overwritten", "can't be read" in (private_data.give("the second") or "") and str(path) in (private_data.give("x") or "") and path.read_text(encoding="utf-8") == "{")
        path.unlink()
        check("forgotten, the file deleted: a new one is set", private_data.give("a new one") is None and private_data.password_is_set())
        private_data.shut()
    check("the hash's cost as measured: 64 MB", 128 * private_data.SCRYPT_COST * private_data.SCRYPT_BLOCK == 64 * 1024 * 1024)


def check_charts() -> None:
    print("-- their charts, on made-up figures")
    config = replace(options.config_from_choices({}, {"us": True}), start=START, end=END, private_indexes=("sp500",))
    with stand_ins(), mock.patch.object(http, "fred_api_key", lambda: None):
        refused = raised(lambda: private_data.index_values(PRIVATE_INDEXES[0]))
        check("no key of the user's: not asked, and said why", refused[0] == "NoKeyForPrivateData" and "FRED_API_KEY" in refused[1], refused)
        check("nor by the download itself", raised(lambda: http.fetch_fred_unkept("DGS10"))[0] == "FredNotAsked")
    with stand_ins():
        values = private_data.index_values(PRIVATE_INDEXES[0], END)
        check("by the day, no blank, nothing after the End", values.index[-1] == END and not values.isna().any() and len(values) == len(DAYS[DAYS <= END]) - 1)
        in_cad = private_data.in_currency(PRIVATE_INDEXES[0], "CAD", END)
        check("in another currency: each day's times its day's rate", abs(in_cad.loc["2020-06-01"] - values.loc["2020-06-01"] * RATES["CAD"].loc["2020-06-01"]) < 1e-9)
        figure, _said = silently(lambda: drawn("sp500", config))
        check("one line, at 100 on the window's first day, in its own colour", curves(figure) == ["S&P 500 in USD"])
        words = [text.get_text() for text in figure.texts]
        check("the owner's notice on the chart", any("© S&P Dow Jones Indices LLC. Private data, for personal use only" in each for each in words), words)
        check("a zoom moves its dates alone", export.marked_dates_only(figure))
        check("a saved file names its owner among the sources", "S&P Dow Jones Indices LLC. Private data" in export.sources_of(figure, config, "sp500"), export.sources_of(figure, config, "sp500"))
        both, _said = silently(lambda: drawn("sp500", replace(config, show_cdn=True)))
        check("with Canada ticked, a line in Canadian dollars too", curves(both) == ["S&P 500 in USD", "S&P 500 in CAD"], curves(both))
        shares = replace(options.config_from_choices({"compare-measure": "shares"}, {"us": True, "compare": True}), start=START, end=END, private_indexes=("sp500", "nasdaq"))
        compared, _said = silently(lambda: drawn("compare", shares))
        check("compared: after the nations' own, with both owners' notices", curves(compared) == ["U.S. shares in USD", "S&P 500 in USD", "Nasdaq Composite in USD"]
              and any("NASDAQ OMX Group" in text.get_text() and "S&P Dow Jones" in text.get_text() for text in compared.texts), curves(compared))
        plain, _said = silently(lambda: drawn("compare", replace(shares, private_indexes=())))
        check("without them the comparison holds no notice", curves(plain) == ["U.S. shares in USD"] and not any("Private data" in text.get_text() for text in plain.texts))
        with mock.patch.object(http, "_fred_api_download", mock.Mock(side_effect=ConnectionError("down"))):
            partial, said = silently(lambda: drawn("compare", shares))
            check("FRED down: the comparison without them, and why; its own chart not drawn", curves(partial) == ["U.S. shares in USD"] and said.count("left off the comparison") == 2
                  and raised(lambda: silently(lambda: drawn("sp500", config)))[0] == "ConnectionError", said)


def check_redrawn() -> None:
    print("-- what a tick of one draws again")
    before = replace(options.config_from_choices({"compare-measure": "shares"}, {"us": True, "cdn": True, "shares-ca": True, "compare": True}), start=START, end=END)
    after = replace(before, private_indexes=("dow",))
    check("no nation's chart, nor an index's", all(redraw.basis(before, key) == redraw.basis(after, key) for key in ("us", "cdn", "eqca")))
    check("the comparison of share prices", redraw.basis(before, "compare") != redraw.basis(after, "compare"))
    yields = [replace(each, compare_measures=("10y",)) for each in (before, after)]
    check("another comparison not", redraw.basis(yields[0], "compare") == redraw.basis(yields[1], "compare"))
    check("the drawing is another, the dates' finding the same", not before.same_chart(after) and redraw._dates_basis(before) == redraw._dates_basis(after))
    check("the charts of the config: its own among them, before the comparison's", [chart.key for chart in redraw.plan(after, {}, None).charts] == ["cdn", "us", "eqca", "dow", "compare"])


def check_wait() -> None:
    print("-- what the wait line has learnt, which is remembered")
    figures = wait.Figures(None)
    figures.asked |= {"sp500": {"fred.stlouisfed.org": 2}, "us": {"fred.stlouisfed.org": 1}}
    figures._always.add(("fred", "SP500", http.NEVER_ON_DISK))
    for nation in ("sp500", "us"):
        key = ("fred", "SP500" if nation == "sp500" else "DGS10", http.NEVER_ON_DISK if nation == "sp500" else "2026-01-01")
        figures._keys[(nation, True)] = {frozenset(): {key}}
        figures._newest[(nation, True)] = frozenset()
        figures._asked_options[nation] = frozenset({"x"})
    # The comparison asks for them too, beside the nations' (found by a review, 2026-12-29: its requests named them).
    figures._keys[("compare", True)] = {frozenset(): {("fred", "SP500", http.NEVER_ON_DISK), ("fred", "DGS10", "2026-01-01")}}
    figures._newest[("compare", True)] = frozenset()
    saved = json.dumps(figures.to_saved())
    check("the comparison's requests are kept without them", '"compare": [["fred", "DGS10", "2026-01-01"]]' in saved, saved)
    check("another chart's figures are kept, a private index's none", "DGS10" in saved and '"us"' in saved and not re.search("SP500|never on disk", saved, re.IGNORECASE), saved)


def check_page() -> None:
    print("-- the page (last: it shuts Private data in this process for good)")
    from ratesplot import web

    config = replace(options.config_from_choices({}, {"us": True}), start=START, end=END, private_indexes=("sp500",))
    check("the page refuses a drawing with one, before anything is asked or kept", raised(lambda: web._draw(config, ()))[0] == "PrivateDataShut")
    with tempfile.TemporaryDirectory(prefix="ratesplot_private_") as folder, mock.patch.dict(os.environ, {"APPDATA": folder}):
        check("no password opens it there, and none is set", private_data.give(PASSWORD) == "Private data is not on the web page." and not private_data.is_open() and not private_data.password_is_set())
    with mock.patch.object(private_data, "_open", True):
        check("nor is FRED asked there, whatever is open", raised(lambda: private_data.index_values(PRIVATE_INDEXES[0]))[0] in ("NoKeyForPrivateData", "FredNotAsked"))
    source = (ROOT / "ratesplot" / "web.py").read_text(encoding="utf-8")
    check("the page's code names no private index nor its password's box", "PRIVATE_INDEXES" not in source and "gui_private" not in source)


def main() -> int:
    for part in (check_lists, check_choices, check_repository, check_disk, check_password, check_charts, check_redrawn, check_wait, check_page):
        part()
    print(f"[private] {sum(RESULTS)} of {len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
