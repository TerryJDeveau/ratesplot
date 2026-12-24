#!/usr/bin/env python3
"""Check the settings (batch 55, ``ratesplot.settings``): their lists, their text, and a chart at each one's least and most.

* The lists: every module-level constant of the program that is a number is in exactly one of the three (``SETTINGS``,
  ``FIXED``, ``LEFT_OUT``), and none of them names a constant that is gone. ⚑ A new constant fails here until it is
  listed: that is what keeps the list whole.
* The values: each default is the program's own and within its setting's bounds; each fixed rule's value can be read, and
  reading them loads neither front end.
* The text: each setting's least and most, each of its words, and texts of commas, spaces and other alphabets make the
  round trip through the command line's tokens, the page's address and the choices the window and the page keep; just
  outside them is refused, in words; a default is never written; the size and the Start stay with their settings
  (``options.with_settings``), through Reset.
* The charts: each setting drawn at its least, its default and its most on a chart it changes. Each is drawn, none is
  blank, and at least one end differs from the default. Drawn with the downloads of the regression set (``--cache``).
  Those of the saved files draw nothing: ``tools/check_export.py`` saves a file at each of theirs.

Usage (from the project root)::

    python tools/check_settings.py [--cache out/download_cache]
    python tools/check_settings.py --part 2/4        # the charts of every fourth setting from the second; the rest in part 1

Exit code 1 on any FAIL.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import math
import sys
import urllib.parse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import regress_charts  # noqa: E402
import side_by_side  # noqa: E402

from ratesplot import http, settings  # noqa: E402
from ratesplot.cli import parse_args, sort_tokens  # noqa: E402
from ratesplot.compare import CHARTS, build_chart  # noqa: E402
from ratesplot.config import DEFAULT_CANVAS_PX, MAX_CANVAS_PX, MIN_CANVAS_PX, PAGE_MAX_CANVAS_PX, PlotConfig  # noqa: E402
from ratesplot.frontend import chart_link, help_text, png_bytes, reset_changes_nothing, reset_choices, starting_choices  # noqa: E402
from ratesplot.options import choices_from_config, command_line_tokens, config_from_choices, with_settings  # noqa: E402
from ratesplot.plotting import end_to_resolve, resolve_start  # noqa: E402

PINNED = regress_charts.PINNED_END
TODAY = "--no-cur"  # to today, without the quotes: what is carried on to today shows only there
AMOUNTS = f"{PINNED} --nations:us --yield --debt --gdp -s:2005"
FITTED = f"{PINNED} --nations:us --debt --gdp --reg -s:1990"
COMPARED = f"{PINNED} --nations:ca,us,gb,de,au,jp --compare:gdp --base:ca -l -s:1950"
# The chart each setting is drawn on, one it changes.
DRAWN_ON = {
    "size": f"{PINNED} --nations:us --policy -s:2005",
    "start": f"{PINNED} --nations:us --yield",
    "auto-start": f"{PINNED} --nations:us --yield --start:auto",
    "segment-months": f"{PINNED} --nations:us,ca --fx --reg -s:2016",
    "segment-swing": f"{PINNED} --nations:us,jp --fx --reg -s:1990",
    "segment-floor": f"{PINNED} --nations:us --debt --gdp --reg -s:2019",
    "segment-loosening": f"{PINNED} --nations:gb --debt --uk:aggregate:net --reg -s:1993 -e:2010",
    "segment-width": FITTED, "segment-strength": FITTED, "rate-size": FITTED,
    "multiples-over": COMPARED, "multiples-share": COMPARED,
    "multiples-under": f"{PINNED} --nations:ca,us,gb,fr --compare:gdp --base:us -l -s:2005",
    "projection-days": f"{TODAY} --nations:us --debt --gdp -s:2020",
    "projection-days-yearly": f"{TODAY} --nations:kr --interest --population -s:2015",
    "projection-level": f"{TODAY} --nations:no --debt -s:2015",
    "projection-strength": f"{TODAY} --nations:us --debt --gdp -s:2020",
    "title-size": AMOUNTS, "axis-size": AMOUNTS, "tick-size": AMOUNTS, "legend-size": AMOUNTS, "legend-strength": AMOUNTS,
    "payments-strength": f"{PINNED} --nations:us --payments -s:2010",
    "range-strength": f"{PINNED} --nations:us --policy -s:2005",
    "inversion-strength": f"{PINNED} --nations:us --spreads:10y-2y -s:2005",
}

results: list[bool] = []
TRICKY = "Draft, copy = 50 % + é “x” ¥"


def check(label: str, condition: bool, detail: object = "") -> None:
    results.append(bool(condition))
    print(f"{'ok  ' if condition else 'FAIL'} {label}{f'  [{detail}]' if detail and not condition else ''}", flush=True)


def ends(setting: settings.Setting) -> tuple[str, str]:
    """A setting's least and most, as they are typed."""
    if setting.kind == settings.SIZE:
        return f"{MIN_CANVAS_PX}x{MIN_CANVAS_PX}", f"{MAX_CANVAS_PX}x{MAX_CANVAS_PX}"
    if setting.kind == settings.DATE:
        return "1600-01-01", "2026-08-01"  # the most, today, is after the pinned End
    return f"{setting.least:.10g}", f"{setting.most:.10g}"


def tried(setting: settings.Setting) -> tuple[str, ...]:
    """The values of a setting that its text is tried with, as they are typed."""
    if setting.kind == settings.CHOICE:
        return tuple(word for word, _caption in setting.choices)
    if setting.kind == settings.TEXT:
        return "x", TRICKY, "%41 100%", "~a.b_c-d", "Ж" * int(setting.most), *(word for word, _caption in setting.choices)
    return ends(setting)


def refused_text(setting: settings.Setting) -> tuple[str, ...]:
    """Values just outside, and no values at all."""
    if setting.kind == settings.CHOICE:
        return "loud", "2", "-"
    if setting.kind == settings.TEXT:
        return "x" * (int(setting.most) + 1), "a%0Ab", "%00", "%FF", "%20"
    if setting.kind == settings.SIZE:
        return f"{MIN_CANVAS_PX - 1}x{MIN_CANVAS_PX}", f"{MAX_CANVAS_PX}x{MAX_CANVAS_PX + 1}", "60000x45000", "large"
    if setting.kind == settings.DATE:
        return "1599-12-31", "2999-01-01", "soon"
    step = 1 if setting.whole else 0.001
    return f"{setting.least - step:.10g}", f"{setting.most + step:.10g}", "nan", "inf", "-inf", "much", *(("12.5",) if setting.whole else ())


def refusal(token: str) -> str:
    """Why the command line refuses a token; "" where it doesn't."""
    payloads, flags, _unmatched, misspelled = sort_tokens([token])
    try:
        config_from_choices(payloads, flags)
    except ValueError as error:
        return str(error)
    return "; ".join(misspelled)


def check_lists() -> None:
    print("-- the lists")
    constants = list(settings.numeric_constants())
    fixed = [rule.where for group in settings.FIXED for rule in group.rules]
    listed = [setting.where for setting in settings.SETTINGS] + fixed + list(settings.left_out())
    other_kinds = {setting.where for setting in settings.SETTINGS if setting.kind in (settings.DATE, settings.CHOICE, settings.TEXT)}  # no numbers
    check(f"each of the {len(constants)} constants is listed", set(constants) <= set(listed), sorted(set(constants) - set(listed)))
    check("nothing listed is gone", set(listed) <= set(constants) | other_kinds, sorted(set(listed) - set(constants) - other_kinds))
    check("nothing is listed twice", len(listed) == len(set(listed)), sorted({each for each in listed if listed.count(each) > 1}))
    check("each setting's name is its own", len({setting.name for setting in settings.SETTINGS}) == len(settings.SETTINGS))
    unread = []
    for group in settings.FIXED:
        for rule in group.rules:
            try:
                if not rule.value_text.strip():
                    unread.append(rule.where)
            except Exception as error:  # noqa: BLE001 (named below)
                unread.append(f"{rule.where}: {error}")
    check(f"each of the {len(fixed)} fixed rules' values can be read", not unread, unread)
    check("reading them loads neither front end", not {"tkinter", "streamlit", "ratesplot.gui", "ratesplot.web"} & set(sys.modules))
    page = help_text(settings.SETTINGS_TOPIC)
    check("the help page has each setting and each group", all(f"`{setting.name}`" in page for setting in settings.SETTINGS)
          and all(group.title in page for group in settings.FIXED))
    drawn_by = {setting.name for setting in settings.SETTINGS if not setting.saves}
    check("a chart is named here for each setting but the saved files'", set(DRAWN_ON) == drawn_by, set(DRAWN_ON) ^ drawn_by)
    check("each group is the saved files' or none of it is", all(len({setting.saves for setting in members}) == 1 for members in settings.groups().values()))


def same(value: object, other: object) -> bool:
    return value == other or (isinstance(value, float) and math.isclose(value, other, rel_tol=1e-12))


def check_text() -> None:
    print("-- the text")
    plain = PlotConfig()
    for setting in settings.SETTINGS:
        name = setting.name
        check(f"{name}: its default, {setting.default_text}, is the program's own and within its bounds",
              same(plain.setting(name), setting.default) and setting.parse(setting.default_text) == setting.default_shown)
        check(f"{name}: at its default nothing is written", refusal(f"--settings:{name}={setting.default_text}") == ""
              and parse_args([f"--settings:{name}={setting.default_text}"]).settings == ())
        for text in tried(setting):
            given = f"--settings:{name}={setting.written(setting.parse(text))}"
            config = parse_args([given])
            tokens = command_line_tokens(*choices_from_config(config))
            address = urllib.parse.parse_qs(urllib.parse.urlsplit(chart_link("https://example.org/", tokens)).query, keep_blank_values=True)["chart"][0]
            from_address = config_from_choices(*sort_tokens(address.split())[:2])
            payloads, flags, _unmatched, _misspelled = sort_tokens([given])
            kept, _notes = starting_choices(config, payloads, flags, {})
            window = config_from_choices({key: value for key, value in kept[0].items() if value.strip()}, kept[1])
            check(f"{name}={text[:40]}: the line, the address and the choices kept say the same",
                  tokens == ([] if text == setting.default_text else [given]) and from_address == config and window.settings == config.settings
                  and config.settings == (() if text == setting.default_text else ((name, setting.parse(text)),))
                  and (window.width_px, window.height_px) == (config.width_px, config.height_px), (tokens, address))
        refusals = {text: refusal(f"--settings:{name}={text}") for text in refused_text(setting)}
        check(f"{name}: refused outside, in words", all(name in why and setting.range_text in why for why in refusals.values()), refusals)
    several = parse_args(["--set:SEGMENT_MONTHS=120,segmentm=60,title-size=30"])
    check("either case, a leading part, the last of two", several.settings == (("segment-months", 60), ("title-size", 30.0)), several.settings)
    check("a part several share is refused", "ambiguous" in refusal("--settings:segment=1"), refusal("--settings:segment=1"))
    check("a name there is none of is refused", "no setting is called" in refusal("--settings:colour=1"))
    check("no value is refused", all("NAME=VALUE" in refusal(f"--settings:{text}") for text in ("", "size", "size=", "=5", "size=1600x1200,")))
    check("none is no setting", parse_args(["--settings:none"]) == parse_args([]))

    print("-- words and texts")
    mark = settings.by_name("watermark")
    check("a text holds no comma, space, plus or equals sign as it is written, and is read back", (written := mark.written(TRICKY)) == urllib.parse.quote(TRICKY)
          and not set(written) & set(", +=") and settings.parse_settings(f"watermark={written},title-size=30") == (("title-size", 30.0), ("watermark", TRICKY)), written)
    check("typed as it is on a line, where it has no comma", parse_args(["--settings:watermark=Draft copy + 50 %"]).setting("watermark") == "Draft copy + 50 %")
    check("in the window and on the page a text is typed as it is", settings.with_setting("", "watermark", TRICKY) == f"watermark={mark.written(TRICKY)}"
          and settings.with_setting("title-size=30", "watermark", " None ") == "title-size=30" and settings.with_setting("", "file-title", "NONE") == "file-title=none")
    check("a word in either case, or a leading part no other has", parse_args(["--set:watermark-pl=TOP_LEFT,pdf-page=let"]).settings
          == (("pdf-page", "letter"), ("watermark-place", "top-left")), parse_args(["--set:watermark-pl=TOP_LEFT,pdf-page=let"]).settings)
    check("a part two words share is refused", "watermark-place takes" in refusal("--settings:watermark-place=top"), refusal("--settings:watermark-place=top"))
    drawn_with, now = parse_args(["--settings:title-size=30,file-author=A"]), settings.parse_settings("title-size=20,watermark=Draft")
    check("the saved files' settings change no chart, and are taken as they are at the save", drawn_with.same_chart(parse_args(["--settings:title-size=30,watermark=B"]))
          and drawn_with.saved_with(now).settings == (("title-size", 30.0), ("watermark", "Draft")), drawn_with.saved_with(now).settings)


def check_choices() -> None:
    print("-- the size and the Start, with their settings")
    payloads, flags = choices_from_config(PlotConfig())
    moved = with_settings(payloads, "size=1600x1200")
    check("a size at the default goes with its setting", moved["dimensions"] == "1600x1200" and with_settings(moved, "")["dimensions"] == "2048x1536")
    typed = with_settings({**payloads, "dimensions": "1000x900"}, "size=1600x1200")
    check("a size typed stays", typed["dimensions"] == "1000x900" and config_from_choices({k: v for k, v in typed.items() if v}, flags).width_px == 1000)
    check("the line writes the setting alone", command_line_tokens(moved, flags) == ["--settings:size=1600x1200"], command_line_tokens(moved, flags))
    back = {**moved, "dimensions": "2048x1536"}
    check("the program's own size is then one typed", command_line_tokens(back, flags) == ["--dimensions:2048x1536", "--settings:size=1600x1200"],
          command_line_tokens(back, flags))
    reset = reset_choices(flags, "size=1600x1200,title-size=30")
    check("Reset keeps the settings, and their size", reset[0]["settings"] == "size=1600x1200,title-size=30" and reset[0]["dimensions"] == "1600x1200")
    check("Reset is greyed there", reset_changes_nothing(reset) and not reset_changes_nothing((back, flags)))
    state = {"payloads": {**payloads, "settings": "title-size=30", "dimensions": "2048x1536"}, "flags": flags, "factory_settings": True}

    def opened(*tokens: str) -> dict[str, str]:
        given, switches, _unmatched, _misspelled = sort_tokens(list(tokens))
        return starting_choices(config_from_choices(given, switches), given, switches, state)[0][0]

    check("the settings remembered are kept", opened()["settings"] == "title-size=30")
    check("a line's settings replace them, and take the size along", (lambda new: (new["settings"], new["dimensions"]))(opened("--set:size=1600x1200"))
          == ("size=1600x1200", "1600x1200"))
    check("none clears them", opened("--set:none")["settings"] == "")
    check("a line naming a series starts from the program's own", opened("--gdp")["settings"] == "")
    old = parse_args(["--settings:start=1990"])
    check("a Start set stays, an End given or not", f"{old.start:%Y}" == "1990" and f"{parse_args(['--settings:start=1990', '-e:2000']).start:%Y}" == "1990")
    check("but not within a week of the End", parse_args(["--settings:start=1990", "-e:1990-01-03"]).start < old.start)
    check("a chart with the same size and Start is the same chart",
          parse_args(["--settings:size=1600x1200", "--dim:1100", "-s:2000"]).same_chart(parse_args(["--dim:1100", "-s:2000"]))
          and not parse_args(["--settings:title-size=30"]).same_chart(parse_args([])))

    print("-- the sizes")
    check("the most each way is taken", parse_args([f"--dim:{MAX_CANVAS_PX}x{MAX_CANVAS_PX}"]).width_px == MAX_CANVAS_PX)
    check("over it is refused, typed too", all("maximum" in refusal(f"--dim:{text}") for text in ("60000x45000", str(MAX_CANVAS_PX + 1))))
    large = parse_args(["--dim:8000x6000"])
    page = large.for_page(1)
    check("the page draws it at its shape, no wider than its own most", page.width_px == PAGE_MAX_CANVAS_PX and page.width_px * 3 == page.height_px * 4,
          (page.width_px, page.height_px))
    many = large.for_page(30)
    check("and with many charts no smaller than the default", many.width_px * many.height_px <= DEFAULT_CANVAS_PX[0] * DEFAULT_CANVAS_PX[1]
          and many.width_px >= DEFAULT_CANVAS_PX[0] - 1, (many.width_px, many.height_px))
    check("the default is drawn as it is, however many", all(plain == plain.for_page(count) for plain in (PlotConfig(),) for count in (1, 20, 22)))


def drawn(line: str) -> dict[str, bytes]:
    """The charts of a command line, by key, as PNG bytes."""
    with contextlib.redirect_stdout(io.StringIO()):
        config = parse_args([*line.split(), "--no-gui"])
        if config.start is None or end_to_resolve(config):
            config = resolve_start(config)
        # The comparison alone where there is one: the nations' charts beside it are not what the setting changes.
        shown = [chart for chart in CHARTS if getattr(config, chart.show_field) and (chart.key == "compare" or not config.compare)]
        return {chart.key: png_bytes(build_chart(chart, config)) for chart in shown}


def blank(png: bytes) -> bool:
    """Whether a picture has nothing in it."""
    Image.MAX_IMAGE_PIXELS = None
    pixels = np.asarray(Image.open(io.BytesIO(png)).convert("L").reduce(4))
    return float(pixels.std()) < 1.0


def check_drawn(names: list[str]) -> None:
    print("-- each at its least and its most")
    at_defaults: dict[str, dict[str, bytes]] = {}
    for name in names:
        line = DRAWN_ON[name]
        if line not in at_defaults:
            at_defaults[line] = drawn(line)
        least, most = (drawn(f"{line} --settings:{name}={text}") for text in ends(settings.by_name(name)))
        every = [*at_defaults[line].values(), *least.values(), *most.values()]
        check(f"{name}: a chart at {' and '.join(ends(settings.by_name(name)))}, and one of them differs from the default's",
              every and not any(blank(png) for png in every) and (least != at_defaults[line] or most != at_defaults[line]))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cache", type=Path, help="download cache folder (default out/download_cache)")
    parser.add_argument("--part", help="I/N: the charts of every Nth setting from the Ith (tools/side_by_side.py)")
    args = parser.parse_args()
    if args.part is None or args.part.startswith("1/"):
        check_lists()
        check_text()
        check_choices()
    regress_charts.install_disk_cache(http, args.cache or ROOT / "out" / "download_cache")
    check_drawn(side_by_side.part_of(list(DRAWN_ON), args.part))
    print(f"{sum(results)} of {len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
