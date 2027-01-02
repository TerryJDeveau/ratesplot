"""The program's own judgements, listed, and those a person may change (batch 55; Terry, 2026-12-24, decisions 276 to 281).

Terry: "see and adjusts some of the internal settings, such as certain defaults (esp. if they are a bit arbitrary) and
design decision internal parameters that could legitimately be adjusted", and of the rest, "if you think that they
shouldn’t normally be monkeyed with, have them greyed-out. That way a developer can at least have something concrete to
talk about if design changes are being discussed at a future date."

Three lists hold every module-level constant of the program that is a number (``numeric_constants``), so that none is
forgotten (``tools/check_settings.py``):

- ``SETTINGS``: those that may be changed, each with a least and a most between which any value draws a sound chart, or
  the words it may be, or a text; the last three groups are the saved files' (decisions 278 to 281), which change no chart
  (``Setting.saves``): a file is made with them as they are when it is saved;
- ``FIXED``: those shown greyed, in groups, each group with the reason its rules are fixed;
- ``LEFT_OUT``: those not shown, by the reason: facts, units, dates of data, and what only keeps the program running.

No figure is typed here a second time: a setting's default is the program's own constant (``Setting.default``), and a
fixed rule's value is read from the module's source (``constant_text``), which imports neither front end into the other.

The settings changed travel as one option, ``--settings:NAME=VALUE,...`` (``options.OPTIONS``), so the command line, the
page's address, the settings remembered and Copy carry them as they carry every option. ``parse_settings`` reads its
text and ``format_settings`` writes it, only what differs from its default, a text percent-encoded so that it holds no
comma, "=" or space (``Setting.written``). ``PlotConfig.settings`` holds them, and
``PlotConfig.setting(name)`` is what the drawing code asks for a rule's value in force. Never is a module's constant
changed: drawings run side by side, and the page serves several visitors from one process.

This module imports nothing of the package when it is loaded, since ``config`` imports it.
"""

from __future__ import annotations

import ast
import importlib
import unicodedata
import urllib.parse
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pandas as pd

Changed = tuple[tuple[str, object], ...]  # the settings that differ from their defaults: (name, its value as shown)

# A CHOICE is one of a few words, each with a caption; a TEXT whatever is typed, on one line.
NUMBER, SIZE, DATE, CHOICE, TEXT = "number", "size", "date", "choice", "text"
# What clears every setting on a command line, where settings are remembered (``--settings:none``).
NO_SETTINGS = "none"


@dataclass(frozen=True)
class Setting:
    """A rule of the program that may be changed."""

    name: str  # as --settings:NAME=VALUE spells it; any leading part that no other name has will do
    group: str
    label: str
    where: str  # the constant it changes: "module.CONSTANT"
    does: str
    why: str  # why its default
    unit: str = ""
    least: float = 0.0
    most: float = 0.0  # a TEXT's, the most characters
    whole: bool = False
    # A CHOICE's words, as the command line has them, each with its caption; a TEXT's words that are no text of its own
    # but mean something ("none").
    choices: tuple[tuple[str, str], ...] = ()
    # The value shown is the program's times this: 0.25 is shown, typed and written as 25 (%).
    times: float = 1.0
    kind: str = NUMBER
    decision: str = ""  # the plan's
    # False: it acts only where a field of PlotConfig is blank (the chart's size, its Start), so that a chart drawn with
    # the same fields is the same chart (``PlotConfig.drawn_settings``); or on the files saved alone (``saves``).
    draws: bool = True
    saves: bool = False  # it changes the files saved, not the chart: taken as it is at the save (``PlotConfig.saved_with``)

    @property
    def default(self) -> object:
        """The program's own value, as the program uses it."""
        module, constant = self.where.split(".")
        return getattr(importlib.import_module(f".{module}", __package__), constant)

    @property
    def default_shown(self) -> object:
        """The default as it is shown and typed."""
        return self._shown(self.default)

    def _shown(self, value: object) -> object:
        if self.kind != NUMBER:
            return value
        return int(value) if self.whole else float(f"{value * self.times:.10g}")

    def in_program(self, shown: object) -> object:
        """A value as shown, as the program uses it."""
        return shown if self.kind != NUMBER or self.times == 1.0 else shown / self.times

    def text(self, shown: object) -> str:
        """A value as shown, written as it is typed: "84", "0.18", "1600x1200", "2000-01-01"."""
        if self.kind == SIZE:
            return f"{shown[0]}x{shown[1]}"
        if self.kind in (CHOICE, TEXT):
            return str(shown)
        return f"{shown:%Y-%m-%d}" if self.kind == DATE else f"{shown:.10g}"

    def written(self, shown: object) -> str:
        """A value as shown, as the ``--settings`` option holds it: a text percent-encoded but for letters, digits and "._-", so that no comma, "=", space or "+" of its own is taken for the option's or the address's."""
        return urllib.parse.quote(str(shown), safe="").replace("~", "%7E") if self.kind == TEXT else self.text(shown)

    @property
    def default_text(self) -> str:
        """The default, written as it is typed."""
        return self.text(self.default_shown)

    @property
    def default_caption(self) -> str:
        """The default as a blank box shows it, in grey: a word by its caption."""
        return self.caption(self.default_text)

    def caption(self, word: str) -> str:
        """The caption of one of its ``choices``; any other text as it is."""
        return dict(self.choices).get(word, word)

    @property
    def about(self) -> str:
        """What it does, why its default, what it takes and its name on the command line: the text under it, in the window and on the page."""
        why = f" {self.why}" if self.why else ""
        decided = f"; the plan's decision {self.decision}" if self.decision else ""
        return f"{self.does} Default: {self.default_caption}.{why} It takes {self.range_text}. On the command line: {self.name}{decided}."

    @property
    def range_text(self) -> str:
        """What it takes, in words: "a whole number from 12 to 1200 (months)"."""
        from . import config  # above this module, so asked for only now

        if self.kind == SIZE:
            return f"a width and a height, as 1600x1200, from {config.MIN_CANVAS_PX} to {config.MAX_CANVAS_PX} pixels each way"
        if self.kind == DATE:
            return f"a date from {config.EARLIEST_DATE:%Y-%m-%d} to today"
        words = [word if _letters(word) == _letters(caption).replace(" ", "") else f"{word} ({caption})" for word, caption in self.choices]
        if self.kind == CHOICE:
            return f"{', '.join(words[:-1])} or {words[-1]}"
        if self.kind == TEXT:
            return f"a text of at most {self.most:.0f} characters, or {' or '.join(words)}"
        unit = f" ({self.unit})" if self.unit else ""
        return f"a {'whole ' if self.whole else ''}number from {self.least:.10g} to {self.most:.10g}{unit}"

    def parse(self, text: str) -> object:
        """The value ``text`` names, as shown; ValueError, in words, for one that is none or is out of bounds."""
        refusal = f"{self.name} takes {self.range_text}, not {text.strip()!r}"
        if self.kind in (CHOICE, TEXT):
            return self._parse_words(text.strip(), refusal)
        if self.kind != NUMBER:
            from . import options  # it imports this module

            try:
                value = options.parse_dimensions_spec(text) if self.kind == SIZE else options.parse_date_spec(text, kind=self.name)
            except ValueError:
                raise ValueError(refusal) from None
            if self.kind == DATE and value > pd.Timestamp.today().normalize():
                raise ValueError(refusal)
            return value
        try:
            number = float(text.strip().replace("\N{MINUS SIGN}", "-").removesuffix("%"))
        except ValueError:
            raise ValueError(refusal) from None
        if not self.least <= number <= self.most or (self.whole and number != int(number)):  # not a number (nan) neither
            raise ValueError(refusal)
        return int(number) if self.whole else number

    def _parse_words(self, text: str, refusal: str) -> str:
        """A CHOICE's word, or a leading part of it that no other has; a TEXT's words in either case, or the text itself."""
        words = [word for word, _caption in self.choices]
        letters = _letters(text)
        same = [word for word in words if _letters(word) == letters]
        if self.kind == CHOICE:
            found = same or [word for word in words if letters and _letters(word).startswith(letters)]
            if len(found) != 1:
                raise ValueError(refusal)
            return found[0]
        if same:
            return same[0]
        # No line break, no control character and none that XML can't hold: a file's properties are written in it.
        unfit = any(unicodedata.category(letter) in ("Cc", "Cs", "Zl", "Zp") or letter in "\ufffd\ufffe\uffff" for letter in text)
        if not text or unfit or len(text) > self.most:
            raise ValueError(refusal)
        return text


_CHART = "The chart"
_SEGMENTS = "Regression segments"
_MULTIPLES = "Changes drawn as multiples"
_PROJECTIONS = "Projections to today"
_TEXT = "Text sizes"
_STRENGTH = "Strength of the pale parts"
_PICTURES = "Saved pictures"
_WATERMARK = "Watermark on saved pictures"
_PROPERTIES = "What a saved file says about itself"
# Words that several of the saved files' settings share.
_NONE = (NO_SETTINGS, "none")
_IN_OR_OUT = (("in", "in"), ("out", "left out"))

SETTINGS: tuple[Setting, ...] = (
    Setting(
        "size", _CHART, "Chart size", "config.DEFAULT_CANVAS_PX",
        "The width and height a chart is drawn at while none is given in the Size boxes or by --dimensions.",
        "Four by three, large enough for the busiest chart's legend and labels to be read on a full screen.",
        unit="pixels", kind=SIZE, draws=False,
    ),
    Setting(
        "start", _CHART, "Start", "config.FACTORY_START",
        "The date a chart begins on while Start is blank. Left at its default it moves on by itself, to 1 January of last year once "
        "it is more than 24 months back; a date set here stays.",
        "The last year or two, where the latest figures can be told apart.",
        kind=DATE, decision="240", draws=False,
    ),
    Setting(
        "auto-start", _CHART, "Automatic start, earliest", "config.DEFAULT_START_FLOOR",
        "How early the automatic start (“auto” in Start) may begin a chart: the first date every curve chosen has data, "
        "but not before this one.",
        "Most charts wanted by hand began in 2000; one curve that begins late still moves the start on.", kind=DATE,
    ),
    Setting(
        "segment-months", _SEGMENTS, "Fitted monthly beyond", "regression._DAILY_UP_TO_MONTHS",
        "Where Start to End spans more months than this, a curve is fitted to its first figure and the last of each month; "
        "else to every figure it has.",
        "A daily series fitted day by day over decades is cut up by moves of no interest, and takes long.",
        unit="months", least=1, most=240, whole=True, decision="262",
    ),
    Setting(
        "segment-swing", _SEGMENTS, "Loosening for a curve that swings", "config.REGRESSION_SWING_FACTOR",
        "How far a curve that swings, as an exchange rate does, may stray from its pieces while no tolerance is typed: this times "
        "its typical swing in a year, times the root of the years drawn. 0: no more than any other curve.",
        "By eye on four currencies against the yen from 1971: 63 pieces, against 85 at 0.14 and 52 at 0.22, where turns that show are passed over.",
        least=0.0, most=1.0, decision="267",
    ),
    Setting(
        "segment-floor", _SEGMENTS, "Least tolerance", "config.MIN_REGRESSION_TOLERANCE_PCT",
        "However close the pieces are asked to follow a curve, they may stray from it by this share of its value.",
        "Below it, on a window of a year or two, the pieces follow each quarter's noise.",
        unit="% of the value", least=0.1, most=10.0,
    ),
    Setting(
        "segment-loosening", _SEGMENTS, "Most loosening", "regression._MAX_LOOSENING",
        "Three or more short pieces in a row are fitted again more loosely, up to this many times the tolerance. 1: never.",
        "Monthly debt's seasons needed about three times; what needs more is mostly a real change.",
        unit="times", least=1.0, most=10.0,
    ),
    Setting(
        "segment-width", _SEGMENTS, "Width of the bands", "regression._LINE_WIDTH_PT",
        "How wide the pale band under a curve is, one for each piece.",
        "Wide enough to be seen on both sides of the curve.", unit="points", least=2.0, most=20.0,
    ),
    Setting(
        "multiples-over", _MULTIPLES, "A rise over", "changes._MULTIPLES_OVER",
        "A curve in per cent goes far where it rises above this anywhere in the window; where enough of its kind do, they are drawn as "
        "multiples (3x for +200 %) on a logarithmic axis.",
        "Past it one curve on an even scale flattens the others.", unit="%", least=50.0, most=10_000.0, decision="265",
    ),
    Setting(
        "multiples-under", _MULTIPLES, "A fall under", "changes._MULTIPLES_UNDER",
        "A curve in per cent goes far, too, where it falls below this anywhere in the window.",
        "A halving, which an even scale shows as less than a doubling.", unit="%", least=-99.0, most=-10.0, decision="265",
    ),
    Setting(
        "multiples-share", _MULTIPLES, "Share of the curves", "changes._MULTIPLES_SHARE",
        "More than this share of the curves of a kind must go far for the kind to be drawn as multiples. 100: never drawn so.",
        "One curve in many that goes far doesn't change the axis of the rest.", unit="%", least=0.0, most=100.0, times=100.0, decision="265",
    ),
    Setting(
        "projection-days", _PROJECTIONS, "Longest", "latest._PROJECTION_MAX_AGE_DAYS",
        "A monthly or quarterly curve is carried on to today for so many days after its last figure, and no longer.",
        "Longer than any such series' usual delay; an older last figure means a series that ended, or a source that failed.",
        unit="days", least=31, most=1830, whole=True, decision="250",
    ),
    Setting(
        "projection-days-yearly", _PROJECTIONS, "Longest, for a yearly series", "latest._YEARLY_PROJECTION_MAX_AGE_DAYS",
        "The same for a series published once a year.",
        "Two years and a half: Japan's yearly population was up to 812 days old before the next came.",
        unit="days", least=366, most=3660, whole=True, decision="250",
    ),
    Setting(
        "projection-level", _PROJECTIONS, "Held level from", "latest._LEVEL_TYPICAL_MOVE",
        "A debt that moves by more than this in a typical quarter, up or down, is carried on level at its last figure, not at its pace, "
        "unless it grows that fast steadily. 100: none is.",
        "Tried on Norway's quarters since 2000, which jump about: level came closer than any pace. Every other nation's did better at its pace.",
        unit="% a quarter", least=0.0, most=100.0, times=100.0, decision="252",
    ),
    Setting(
        "title-size", _TEXT, "Title", "config.TITLE_FS",
        "The title's type on a chart of the default size; every size of type grows and shrinks with the chart. A title too wide is drawn smaller.",
        "", unit="points", least=14.0, most=48.0,
    ),
    Setting(
        "axis-size", _TEXT, "Axis titles", "config.LABEL_FS", "The type of the axes' titles.", "", unit="points", least=10.0, most=40.0,
    ),
    Setting(
        "tick-size", _TEXT, "Ticks", "config.TICK_FS",
        "The type of the dates and values along the axes. Larger type leaves room for fewer of them.", "", unit="points", least=10.0, most=32.0,
    ),
    Setting(
        "legend-size", _TEXT, "Legend and line labels", "config.LEGEND_FS",
        "The type of the legend and of the latest values at the lines' ends. Each is drawn up to 4 points smaller where it is crowded.",
        "", unit="points", least=10.0, most=32.0,
    ),
    Setting(
        "rate-size", _TEXT, "Growth on the segments", "regression._LABEL_FS",
        "The type of the growth written along each regression segment.", "", unit="points", least=8.0, most=24.0,
    ),
    Setting(
        "projection-strength", _STRENGTH, "Projections", "config.PROJECTION_ALPHA",
        "How strongly a curve's stretch from its last figure to today is drawn: 100 as the rest of the curve, less is paler.",
        "Pale enough to be told from the figures published.", unit="%", least=10.0, most=100.0, times=100.0,
    ),
    Setting(
        "segment-strength", _STRENGTH, "Regression segments", "regression._ALPHA",
        "How strongly the bands under the curves are drawn.", "", unit="%", least=10.0, most=100.0, times=100.0,
    ),
    Setting(
        "payments-strength", _STRENGTH, "Balance of payments", "config.PAYMENTS_SHADING_ALPHA",
        "How strongly the green or pink between what comes in and what goes out is drawn.", "", unit="%", least=5.0, most=100.0, times=100.0,
    ),
    Setting(
        "range-strength", _STRENGTH, "U.S. target range", "config.POLICY_BAND_ALPHA",
        "How strongly the band between the two limits of the Federal Reserve's target is drawn.", "", unit="%", least=5.0, most=100.0, times=100.0,
    ),
    Setting(
        "inversion-strength", _STRENGTH, "Spreads below zero", "config.SPREAD_INVERSION_ALPHA",
        "How strongly the space between a spread below zero and zero is filled.", "", unit="%", least=5.0, most=100.0, times=100.0,
    ),
    Setting(
        "legend-strength", _STRENGTH, "Legend's ground", "legend._LEGEND_FRAME_ALPHA",
        "How strongly the legend's white ground covers what is under it: 0 not at all, 100 wholly.",
        "Chosen by eye from a legend over a curve at 95, 85, 75 and 65.", unit="%", least=0.0, most=100.0, times=100.0, decision="102",
    ),
    Setting(
        "png-compression", _PICTURES, "PNG compression", "saved_files.PNG_COMPRESSION",
        "How hard a PNG is packed, from 0, not at all, to 9. The picture is the same at any; only the file's size and the time to write it differ.",
        "Nothing is lost by it: a chart is about a twentieth of its size unpacked, in under a second.",
        least=0, most=9, whole=True, decision="278", draws=False, saves=True,
    ),
    Setting(
        "jpg-quality", _PICTURES, "JPG quality", "saved_files.JPEG_QUALITY",
        "How closely a JPG keeps the picture. Lower makes a smaller file, with smudges around lines and letters.",
        "High, since thin lines and small letters blur at the usual 75.",
        least=50, most=95, whole=True, decision="281", draws=False, saves=True,
    ),
    Setting(
        "picture-scale", _PICTURES, "Dots, times the chart's", "saved_files.PICTURE_SCALE",
        "Saves a PNG, a JPG or a PDF that holds a picture with so many times the chart's dots each way, for print; the layout is the same. "
        "It goes no further than the largest chart there may be.",
        "The dots of the chart shown.", unit="times", least=1.0, most=3.0, decision="281", draws=False, saves=True,
    ),
    Setting(
        "picture-dpi", _PICTURES, "Dots per inch, as the file says", "saved_files.PICTURE_DPI",
        "What a PNG or a JPG says of its size on paper, which a word processor goes by; its dots are the same. 300 makes a chart of the "
        "default size 6.8 inches wide.",
        "The dots per inch a chart is laid out at.", unit="dots per inch", least=50, most=1200, whole=True, decision="281", draws=False, saves=True,
    ),
    Setting(
        "pdf-page", _PICTURES, "PDF page", "saved_files.PDF_PAGE",
        "The page a PDF has. On Letter or A4 the chart is as large as half-inch margins let it be, in the middle, the page on its side for a wide chart.",
        "Nothing around the chart.", kind=CHOICE,
        choices=(("chart", "the chart's own size"), ("letter", "Letter"), ("a4", "A4")), decision="281", draws=False, saves=True,
    ),
    Setting(
        "pdf-holds", _PICTURES, "PDF holds", "saved_files.PDF_HOLDS",
        "A drawing is sharp at any size and its text can be searched and copied; a picture is the PNG's dots on a page, the same in every reader.",
        "", kind=CHOICE, choices=(("drawing", "a drawing with text"), ("picture", "a picture")), decision="281", draws=False, saves=True,
    ),
    Setting(
        "svg-text", _PICTURES, "SVG text", "saved_files.SVG_TEXT",
        "Shapes look the same everywhere; text can be edited, searched and copied, but a computer without the font DejaVu Sans shows it in another.",
        "", kind=CHOICE, choices=(("shapes", "shapes"), ("text", "text")), decision="281", draws=False, saves=True,
    ),
    Setting(
        "background", _PICTURES, "Background", "saved_files.BACKGROUND",
        "Transparent lets what is under the picture show between the curves; the grounds of the legend and the labels stay. A JPG is always white.",
        "", kind=CHOICE, choices=(("white", "white"), ("transparent", "transparent")), decision="281", draws=False, saves=True,
    ),
    Setting(
        "watermark", _WATERMARK, "Words", "watermark.WATERMARK",
        "A text on every picture saved, or hidden in it: your name, or “Draft”. The chart on the screen doesn't have it, nor does a file of data.",
        "", kind=TEXT, most=200, choices=(_NONE,), decision="279", draws=False, saves=True,
    ),
    Setting(
        "watermark-shows", _WATERMARK, "How it shows", "watermark.WATERMARK_SHOWS",
        "Visible, it lies under the curves, the labels and the legend. In the properties, it is among what the file says about itself. "
        "In faint pixels, the words are written large across a PNG, a JPG or a PDF that holds a picture, two steps of 255 less blue than "
        "the ground, too little for the eye to tell. “What does a file hold?” in the window, or --about-file, shows them again, in a screenshot too, made "
        "smaller or larger, or in a JPG of quality 60 or more made from it. In an SVG, or a PDF that holds a drawing, they are a text drawn "
        "wholly transparent instead, which a search finds.",
        "", kind=CHOICE,
        choices=(("visible", "visible"), ("properties", "hidden in the properties"), ("pixels", "hidden in faint pixels"), ("both", "hidden in both")),
        decision="279", draws=False, saves=True,
    ),
    Setting(
        "watermark-strength", _WATERMARK, "Strength", "watermark.WATERMARK_STRENGTH",
        "How dark a visible watermark is: 100 is black.", "Pale enough to read the chart over it.",
        unit="%", least=1.0, most=100.0, times=100.0, decision="279", draws=False, saves=True,
    ),
    Setting(
        "watermark-font", _WATERMARK, "Font", "watermark.WATERMARK_FONT",
        "The type of a visible watermark, one of those that come with the program, so that it is the same from the window and the web page.",
        "The chart's own.", kind=CHOICE,
        choices=(("sans", "DejaVu Sans"), ("bold", "DejaVu Sans, bold"), ("serif", "DejaVu Serif"), ("mono", "DejaVu Sans Mono")),
        decision="279", draws=False, saves=True,
    ),
    Setting(
        "watermark-size", _WATERMARK, "Size", "watermark.WATERMARK_SIZE",
        "The type of a visible watermark on a chart of the default size; it grows and shrinks with the chart. Words too long for the chart are drawn smaller.",
        "", unit="points", least=8.0, most=400.0, decision="279", draws=False, saves=True,
    ),
    Setting(
        "watermark-place", _WATERMARK, "Place", "watermark.WATERMARK_PLACE",
        "Where a visible watermark is: within the frame of the chart, or, repeated, over the whole picture.", "", kind=CHOICE,
        choices=(("centre", "centre"), ("top-left", "top left"), ("top-right", "top right"), ("bottom-left", "bottom left"),
                 ("bottom-right", "bottom right"), ("repeated", "repeated")),
        decision="279", draws=False, saves=True,
    ),
    Setting(
        "watermark-angle", _WATERMARK, "Angle", "watermark.WATERMARK_ANGLE",
        "How far a visible watermark is turned: 0 is level, more climbs to the right, less than 0 falls.", "",
        unit="degrees", least=-90.0, most=90.0, decision="279", draws=False, saves=True,
    ),
    Setting(
        "file-title", _PROPERTIES, "Title", "file_properties.FILE_TITLE",
        "The title a saved file gives itself, in a PNG, a JPG, a PDF, an SVG and an XLSX. A CSV and a TSV have no properties.",
        "", kind=TEXT, most=200, choices=(("own", "the chart's own title"), _NONE), decision="280", draws=False, saves=True,
    ),
    Setting(
        "file-author", _PROPERTIES, "Author", "file_properties.FILE_AUTHOR",
        "Who a saved file says made it.", "The program never puts a name in by itself.",
        kind=TEXT, most=200, choices=(_NONE,), decision="280", draws=False, saves=True,
    ),
    Setting(
        "file-comment", _PROPERTIES, "Comment", "file_properties.FILE_COMMENT",
        "A remark kept in each saved file.", "", kind=TEXT, most=300, choices=(_NONE,), decision="280", draws=False, saves=True,
    ),
    Setting(
        "file-program", _PROPERTIES, "Program", "file_properties.FILE_PROGRAM",
        "RatesPlot and its version (the name alone with --no-ver).", "Which version drew a chart says how it was drawn.",
        kind=CHOICE, choices=_IN_OR_OUT, decision="280", draws=False, saves=True,
    ),
    Setting(
        "file-sources", _PROPERTIES, "Sources", "file_properties.FILE_SOURCES",
        "The sources that ask to be named, where the chart has figures of theirs: the Reserve Bank of India, China's Ministry of Finance, "
        "Banco de México and others.",
        "Their terms ask for it.", kind=CHOICE, choices=_IN_OR_OUT, decision="280", draws=False, saves=True,
    ),
    Setting(
        "file-line", _PROPERTIES, "Command line", "file_properties.FILE_LINE",
        "The line that draws the chart again, with its dates. It never holds a folder, nor these settings of the saved files.",
        "With it a picture found years later can be drawn again.", kind=CHOICE, choices=_IN_OR_OUT, decision="280", draws=False, saves=True,
    ),
    Setting(
        "file-link", _PROPERTIES, "Web link", "file_properties.FILE_LINK",
        "The web page's address that draws the chart again, with its dates, for whoever hasn't the program. It has what the command line has, no more.",
        "Not everyone has the program; anyone can open the page.", kind=CHOICE, choices=_IN_OR_OUT, decision="285", draws=False, saves=True,
    ),
    Setting(
        "file-time", _PROPERTIES, "Time", "file_properties.FILE_TIME",
        "When the file was made, in UTC.", "Without it the same chart saved twice is the same file.",
        kind=CHOICE, choices=_IN_OR_OUT, decision="280", draws=False, saves=True,
    ),
)


# The settings a chart isn't drawn by (``Setting.draws``), for ``PlotConfig.drawn_settings``.
NOT_DRAWN_BY = frozenset(setting.name for setting in SETTINGS if not setting.draws)
# Those of the saved files (``Setting.saves``), for ``PlotConfig.saved_with``.
SAVED_FILES = frozenset(setting.name for setting in SETTINGS if setting.saves)


@dataclass(frozen=True)
class Rule:
    """A rule shown and not changed: the constant that holds it, in words."""

    where: str  # "module.CONSTANT", the name a discussion can use
    says: str
    unit: str = ""
    between: str = ", "  # the values of a pair


    @property
    def value_text(self) -> str:
        """Its value and unit, read from its module's source (``constant_text``)."""
        return constant_text(self)


@dataclass(frozen=True)
class RuleGroup:
    """Rules fixed for one reason."""

    title: str
    why: str
    rules: tuple[Rule, ...]


FIXED: tuple[RuleGroup, ...] = (
    RuleGroup(
        "Set in the column",
        "Each has a box of its own beside the charts; this is what the box stands at while it is blank.",
        (
            Rule("config.DEFAULT_REGRESSION_TOLERANCE_PCT", "The regression segments' tolerance", "% of the axis's height"),
            Rule("config.DEFAULT_TRACKER_MARGIN", "The UK tracker mortgage's margin over Bank Rate", "points"),
            Rule("config.DEFAULT_AUTO_REFRESH_MINUTES", "The automatic refresh's interval", "minutes"),
            Rule("config.MIN_AUTO_REFRESH_MINUTES", "The shortest it may be", "minutes"),
            Rule("config.MAX_AUTO_REFRESH_MINUTES", "The longest it may be", "minutes"),
            Rule("options.MAX_MARGIN", "The largest margin a mortgage may be given, either way", "points"),
        ),
    ),
    RuleGroup(
        "The regression segments' other rules",
        "They say what a piece's label means, or how the fit is found, so a change would alter the words and not only the picture.",
        (
            Rule("regression._MIN_OBSERVATIONS", "The fewest figures a curve needs in the window to be fitted"),
            Rule("regression._COMPOUND_MIN_DAYS", "A piece this long or longer is labelled with its compound yearly rate, a shorter one with the slope", "days"),
            Rule("regression._OWN_RISE_DAYS", "A piece no longer than this is labelled with its own rise, not a yearly rate", "days"),
            Rule("regression._MIN_PIECE_WINDOW_FRACTION", "On a window under eight years a piece is short below this share of it"),
            Rule("regression._SHORT_RUN", "This many short pieces in a row are fitted again more loosely"),
            Rule("regression._LOOSEN_STEPS", "The halvings by which that looser tolerance is found"),
            Rule("regression._LIGHTEN", "How far a band's colour is moved from the curve's towards white (1: white)"),
        ),
    ),
    RuleGroup(
        "How figures are carried on to today",
        "Each was chosen by a test on the figures themselves (batches 43 and 54.25), or follows from how the series is published.",
        (
            Rule("latest._PROJECTION_RATE_DAYS", "A curve goes on at its change over this long before its last figure", "days"),
            Rule("latest._HALF_YEAR_DAYS", "A sum over twelve months goes on at its change over this long", "days"),
            Rule("latest._YEARLY_GAP_DAYS", "A series whose last figures are this far apart or more is a yearly one", "days"),
            Rule("latest._TYPICAL_MOVE_MIN_QUARTERS", "The fewest quarters that say how a debt typically moves"),
            Rule("latest.SEASONAL_SWING_YEARS", "The years whose average seasonal swing carries on a monthly price index", "years"),
            Rule("later_inflation.SWING_YEARS", "The same for a yield less later inflation", "years"),
            Rule("latest._MARKET_DEBT_MEDIAN_DAYS", "Canada's market debt is read as the median of so many days", "days"),
            Rule("latest._MARKET_DEBT_MAX_GAP_DAYS", "Market debt must be known this close to the dates it is read at", "days"),
            Rule("latest._TRADE_MAX_GAP_DAYS", "Trade must be known this close to the dates the current account's is read at", "days"),
            Rule("config.QUOTE_MAX_AGE_DAYS", "The oldest a quote may be, a Friday's after a long weekend", "days"),
            Rule("latest._NEXT_SESSION_HOUR", "From this hour the quotes are the next day's, and are not used", "h, New York"),
            Rule("config.MARKET_HOURS", "The hours in which each automatic refresh draws again", "h, each market's own", " to "),
        ),
    ),
    RuleGroup(
        "Between one figure and the next",
        "They bridge a holiday or a figure not printed, and no more: a longer gap is shown as a gap, not made up.",
        (
            Rule("config.DAILY_YIELD_GAP", "A longer gap in a daily yield is a break in its line"),
            Rule("plotting._LEVEL_HELD_FOR", "A yield's last month is drawn on to the first of its days where that day comes no later than this after the month begins"),
            Rule("us_data._US_YIELD_FILL_ROWS", "The most business days a U.S. yield is held over", "days"),
            Rule("uk_data._DAILY_FILL_LIMIT", "The same for the UK's", "days"),
            Rule("de_data._DAILY_FILL_LIMIT", "The same for Germany's", "days"),
            Rule("euro_data._DAILY_CARRY_LIMIT", "The longest another euro nation's daily yield is held"),
            Rule("joins.MACRO_CARRY_LIMIT", "The longest an amount is held past its last figure"),
            Rule("rates._TARGET_LOOK_AHEAD", "How far ahead a blank End looks for a policy rate already announced"),
            Rule("fx.VALET_FX_LOOKBACK_DAYS", "How far back the Bank of Canada's exchange rates are asked for the last one", "days"),
            Rule("fx._EURO_PRICE_DAYS", "A currency held to the euro, the Danish krone, is priced by the median of so many days", "days"),
            Rule("metals.UNSETTLED_DAYS", "The last days of a metal's price are still revised, so a drawing asks for them again", "days"),
        ),
    ),
    RuleGroup(
        "Joins between two sources",
        "Measured where the two overlap; another figure would leave a step in the curve that no figure published shows.",
        (
            Rule("config.ARCHIVE_SPLICE_YEARS", "The last years of an archived series, led up to the live one's level", "years"),
            Rule("config.ARCHIVE_CALIBRATION_END_YEAR", "The last year of the overlap that level is measured over"),
            Rule("latest._DEBT_JOIN_TOLERANCE", "How closely the U.S. Treasury's daily debt must agree with FRED's, as a share"),
            Rule("rates.CDN_BANK_RATE_ABOVE_TARGET", "Canada's Bank Rate above the target for the overnight rate", "points"),
            Rule("rates.CDN_PRIME_ABOVE_TARGET", "Canada's prime rate above that target, for a change just announced", "points"),
            Rule("de_data._LINKED_BOND_MIN_YEARS", "A German inflation-linked bond this near its end is left out of the real yield", "years"),
            Rule("de_data._DE_DEBT_RATIO_UNTIL_YEAR", "The last year of the overlap Germany's two series of debt are matched over"),
            Rule("in_data.OLDER_GDP_OVER", "India's older GDP over the newer, where the base year changed", "times"),
            Rule("za_data.PRIME_ABOVE_POLICY", "South Africa's prime lending rate above its policy rate, worked out by the day from 5 September 2001", "points"),
        ),
    ),
    RuleGroup(
        "Checks that refuse a figure",
        "A figure outside them is a misprint or a misreading, never a real one, and is left out with a note in the message log.",
        (
            Rule("latest._PLAUSIBLE_YIELD", "A quoted yield", "%", " to "),
            Rule("announced.RATE_RANGE", "A policy rate read from a bank's announcement", "%", " to "),
            Rule("announced.FED_RANGE_WIDTH", "The width of the Federal Reserve's target range", "points"),
            Rule("announced.FED_MOST_DAYS_TO_EFFECT", "The longest one of its decisions waits to take effect", "days"),
            Rule("latest._PLAUSIBLE_CDN_MARKET_DEBT", "Canada's federal market debt", "Canadian dollars", " to "),
            Rule("metals._PLAUSIBLE_MOVE", "A metal's price of the moment, over or under its last daily one", "times"),
            Rule("metals._MISPRINT_MOVE", "A metal's daily price this far over, or under, both its neighbours' days is a misprint", "times"),
            Rule("mx_data.WRONG_BY", "A Mexican bond's yield off both its neighbours' days by this is a wrong price", "points"),
            Rule("mx_data.OTHERS_STILL", "where another bond moved by less than this", "points"),
            Rule("cn_data.CPI_WRONG_MONTH_ROSE", "China's price index for July 2020, wrong at its source: the published rise on June, drawn in its place", "times"),
            Rule("cn_data.CPI_WRONG_BY", "while the source's stands further from it than this, as a share"),
        ),
    ),
    RuleGroup(
        "Downloads",
        "They protect the servers asked, and keep one that is slow or stopped from holding a chart up.",
        (
            Rule("config.HTTP_TIMEOUT_SECONDS", "The longest a request waits for an answer", "seconds"),
            Rule("config.HTTP_POST_TIMEOUT_SECONDS", "The same for one that sends a form", "seconds"),
            Rule("config.STATCAN_TIMEOUT_SECONDS", "The same for Statistics Canada", "seconds"),
            Rule("config.ECB_TIMEOUT_SECONDS", "The same for the European Central Bank", "seconds"),
            Rule("dk_data._WHOLE_TIMEOUT_SECONDS", "The same for Statistics Denmark's whole table", "seconds"),
            Rule("config.LATEST_QUOTE_TIMEOUT_SECONDS", "The same for the day's quotes", "seconds"),
            Rule("config.PUBLISHED_BAKE_TIMEOUT_SECONDS", "The same for the history the program keeps on GitHub", "seconds"),
            Rule("config.RETRY_WAIT_SECONDS", "The wait before a request that failed part way is made once more", "seconds"),
            Rule("config.FAILURE_HELD_SECONDS", "How long a source that failed is left alone", "seconds"),
            Rule("config.DOWNLOAD_MAX_AGE_SECONDS", "How long a download is used again", "seconds"),
            Rule("http.REUSE_SECONDS", "The same from one run of the program to the next", "seconds"),
            Rule("http._LONGER_REUSE_SECONDS", "The same for figures published monthly or less", "seconds"),
            Rule("config.RECENT_PART_UNREVISED", "How much of a series that is never revised is asked again"),
            Rule("config.RECENT_PART_REVISED", "How much of one that is"),
            Rule("config.CHART_READS_PAST_END", "How far past a chart's End its series are read"),
            Rule("http.FRED_API_SPACING_SECONDS", "The least time between two requests to FRED", "seconds"),
            Rule("http.RIKSBANK_SPACING_SECONDS", "The least time between two requests to the Riksbank, the daily job's alone", "seconds"),
            Rule("http.STATICE_SPACING_SECONDS", "The least time between two requests to Statistics Iceland, the daily job's alone", "seconds"),
            Rule("http.FRED_SERIES_A_REQUEST", "The most series asked of FRED at once"),
            Rule("banxico_data.SIE_MOST_A_REQUEST", "The most asked of the Bank of Mexico at once"),
            Rule("bake_asker.SPACING_SECONDS", "The time the daily job leaves between two pages of the Reserve Bank of India, or of China's Ministry of Finance", "seconds"),
            Rule("bake_asker.REQUESTS_A_RUN", "The most pages of either it asks in a day"),
        ),
    ),
    RuleGroup(
        "The axes",
        "Room for the curves and round values on the ticks; the limits themselves are set under each nation's tab.",
        (
            Rule("config.MIN_WINDOW_DAYS", "The shortest a chart may be from Start to End", "days"),
            Rule("options.RIGHT_AXIS_KINDS", "The most kinds of unit on the right"),
            Rule("config.YIELD_BOTTOM_PAD_FRACTION", "Room under the lowest rate, as a share of the span"),
            Rule("config.YIELD_TOP_PAD_FRACTION", "Room over the highest"),
            Rule("config.YIELD_MIN_BOTTOM_PAD", "The least room under", "points"),
            Rule("config.YIELD_MIN_TOP_PAD", "The least over", "points"),
            Rule("config.MACRO_PAD_FRACTION", "Room over and under the amounts, as a share of the span"),
            Rule("config.MACRO_MIN_PAD_DECADES", "The least of it", "powers of ten"),
            Rule("config.COMPARED_FX_MIN_PAD_DECADES", "The least of it for the exchange rates compared", "powers of ten"),
            Rule("config.DATE_PAD_FRACTION", "Room at each end of the dates, as a share of the span"),
            Rule("config.MIN_DATE_PAD_DAYS", "The least of it", "days"),
            Rule("config.DEFAULT_YIELD_YLIM", "The left axis where nothing is drawn on it", "%", " to "),
            Rule("config.DEFAULT_MACRO_YLIM", "The right axis where nothing is, in dollars, pounds or euros", "", " to "),
            Rule("config.DEFAULT_RELATIVE_YLIM", "The same in % of GDP", "%", " to "),
            Rule("config.DEFAULT_OWN_REVENUE_YLIM", "The same in % of own revenue", "%", " to "),
            Rule("config.DEFAULT_PER_CAPITA_YLIM", "The same for a person", "", " to "),
            Rule("axes._DATE_LABEL_GAP_EM", "The least gap between two dates along the axis", "widths of an m"),
        ),
    ),
    RuleGroup(
        "The canvas",
        "The bounds of a chart's size, and how type follows it.",
        (
            Rule("config.MIN_CANVAS_PX", "The least width or height", "pixels"),
            Rule("config.MAX_CANVAS_PX", "The most: a chart this large takes about half a minute and half a gigabyte to draw", "pixels"),
            Rule("config.PAGE_MAX_CANVAS_PX", "The most the web page draws; a larger chart is drawn there at its shape, smaller", "pixels"),
            Rule("config.PAGE_MAX_TOTAL_MEGAPIXELS", "The most it draws in all of a visit's charts together", "million pixels"),
            Rule("config.CANVAS_DPI", "The dots per inch a chart is laid out at"),
            Rule("config.MIN_FONT_SCALE", "Type is never drawn smaller than this share of its size"),
            Rule("config.PHONE_WIDTH_PX", "Below this width the web page draws for a phone", "pixels"),
            Rule("config.PHONE_CANVAS_PX", "the chart then", "pixels", " by "),
            Rule("config.PHONE_FONT_SCALE", "and the least share of its size type is drawn at"),
        ),
    ),
    RuleGroup(
        "Layout: the title and the legend",
        "Spacing tuned together, by eye, on hundreds of charts: one moved alone puts another over a curve.",
        (
            Rule("legend._EDGE_PADDING_PX", "The least gap between the legend and the frame", "pixels"),
            Rule("legend._FRAME_MARGIN_PX", "The gap where no figure is in the way", "pixels"),
            Rule("legend._TARGET_MARGIN_PX", "The distance from every curve the legend looks for", "pixels"),
            Rule("legend._COLUMN_PREFERENCE", "The legend's columns, in the order tried"),
            Rule("legend._FONT_SIZE_REDUCTIONS_PT", "Its type, so much smaller, in the order tried", "points"),
            Rule("legend._MINOR_COVER_CELLS", "How much of a curve it may cover before room is made", "cells"),
            Rule("legend._ROOM_STEP", "Room is made by this share of the height at a time"),
            Rule("legend._ROOM_CURVES_KEEP", "The least share of the height the curves keep"),
            Rule("legend._ROOM_CLEARANCE_PX", "How far the legend then is from the curves", "pixels"),
            Rule("legend._ROOM_ROUNDS", "How often room is made at most", "times"),
            Rule("legend._TITLE_TOP_Y", "Where the title's top is, as a share of the height"),
            Rule("legend._TITLE_MAX_WIDTH_FRACTION", "The most of the width a title takes"),
            Rule("legend._TITLE_MIN_SHRINK", "A title still too wide is drawn at this share of its size, again and again"),
            Rule("legend._TITLE_ABBREVIATE_BELOW", "A nation's name is shortened (CDN) only where the title would be drawn under this share of its size"),
            Rule("compare.COMPANIES_NAMED", "A comparison's title names up to this many companies, or commodities, one by one, more of them by their number", "names"),
            Rule("legend._SUBTITLE_FS_REDUCTION_PT", "The subtitle's type under the title's", "points"),
            Rule("config.PRIVATE_NOTICE_PT", "The type of the owners' notice under a chart of Private data", "points"),
            Rule("legend._AXES_GAP_BELOW_SUBTITLE_PX", "The gap under the subtitle", "pixels"),
            Rule("legend._AXIS_MARGIN_PT", "The room at the picture's edge beside an axis", "points"),
            Rule("legend._AXIS_TITLE_MAX_SHARE", "An axis title is spelled out where it takes no more of the axis's height than this"),
            Rule("config.AXIS_LABEL_PAD_PT", "The gap between an axis's title and its ticks", "points"),
            Rule("plotting.EXTRA_AXIS_GAP_PT", "The gap between two axes on the right", "points"),
        ),
    ),
    RuleGroup(
        "Layout: the labels at the lines' ends",
        "As the legend's.",
        (
            Rule("endlabels._FONT_SIZE_REDUCTIONS_PT", "A crowded stack's type, so much smaller, in the order tried", "points"),
            Rule("endlabels._MAX_SHIFT_HEIGHTS", "How far a label may stand off its line's end before its stack is crowded", "heights"),
            Rule("endlabels._GAP_PT", "The gap between a line's end and its label", "points"),
            Rule("endlabels._LEADER_GAP_PT", "The same with a thin line between them", "points"),
            Rule("endlabels._FRAME_GAP_PT", "The gap to the frame", "points"),
            Rule("endlabels._LEADER_WIDTH_PT", "That thin line's width", "points"),
            Rule("endlabels._LEADER_SHRINK_PT", "The space it leaves at each end", "points"),
            Rule("endlabels._BOX_PAD", "The white ground around a label, as a share of its type"),
            Rule("endlabels._BOX_ALPHA", "How strongly it covers (1: wholly)"),
            Rule("endlabels._TOUCH_PX", "Labels this close are of one stack", "pixels"),
            Rule("endlabels._INK_CLEARANCE_PX", "How close another curve may come", "pixels"),
            Rule("endlabels._SHIFT_STEP_HEIGHTS", "A label over another curve is moved by so much at a time", "heights"),
            Rule("endlabels._SHIFT_MAX_HEIGHTS", "and at most", "heights"),
            Rule("endlabels._COLUMN_REACH_FRACTION", "It joins the others past the lines' ends only from this near them, as a share of the width"),
        ),
    ),
    RuleGroup(
        "Layout: the growth written along the segments",
        "What a label's place costs is weighed against every other place, so one cost has no meaning without the rest.",
        (
            Rule("regression._LABEL_GAP_PT", "The gap between a band and its label", "points"),
            Rule("regression._HALO_PT", "The white edge around the digits", "points"),
            Rule("regression._FRAME_GAP_PT", "The gap to the frame", "points"),
            Rule("regression._BAND_CELL_COST", "What covering another band costs, against a curve's 1"),
            Rule("regression._LABEL_CELL_COST", "What covering another label costs"),
            Rule("regression._LIFT_STEPS", "How far a label may stand off, in half heights"),
            Rule("regression._LIFT_COST_CELLS", "What each of those steps costs"),
            Rule("regression._BELOW_COST_CELLS", "What standing below its band costs"),
            Rule("regression._CROWDED_BAND_CELLS", "A place is crowded over so much of other bands", "cells"),
            Rule("regression._CROWDED_LINE_CELLS", "or over so much of curves", "cells"),
            Rule("regression._SMALLER_SIZES", "The smaller sizes then tried, as shares"),
            Rule("regression._SMALLER_COST_CELLS", "What each costs"),
            Rule("regression._LEADER_LIFT_STEPS", "How far off a label goes with a thin line to its band, in half heights"),
            Rule("regression._LEADER_COST_CELLS", "What that costs"),
            Rule("regression._LEADER_WIDTH_PT", "That line's width", "points"),
        ),
    ),
    RuleGroup(
        "Layout: where a chart has ink",
        "How the program sees which places are free, for the legend and the labels.",
        (
            Rule("occupancy.CELL_PX", "The side of a cell of the chart", "pixels"),
            Rule("occupancy._SAMPLE_SPACING_PX", "How closely a line is followed", "pixels"),
            Rule("endlabels._INK_SPACING_PX", "How closely for the labels at the ends", "pixels"),
            Rule("occupancy.VISIBLE_CHANGE_PX", "A change of value counts once it adds up to this", "pixels"),
            Rule("occupancy.VISIBLE_TURN_PX", "A turn back counts once it is this large", "pixels"),
        ),
    ),
    RuleGroup(
        "The saved files' pages and watermarks",
        "The pages' are a printer's usual ones. The faint words' were measured together, on hundreds of charts made smaller and saved as JPGs: "
        "another figure would show them to the eye, lose them, or find some where there are none.",
        (
            Rule("pdf_files.MARGIN_PT", "The margin around a chart on Letter or A4", "points"),
            Rule("pdf_files._HIDDEN_PT", "The type of the words hidden in a PDF that holds a drawing", "points"),
            Rule("pdf_files._HELVETICA_MEAN_WIDTH", "How wide its letters are taken to be, to keep long words on the page, as a share of the type"),
            Rule("watermark._MOST_OF_FRAME", "The most of the frame's width or height a visible watermark takes, as a share"),
            Rule("watermark._CORNER_GAP", "Its gap to the frame in a corner, as a share of the picture's shorter side"),
            Rule("watermark._REPEAT_ALONG", "Repeated, one begins this far from the last, in lengths of the words"),
            Rule("watermark._REPEAT_DOWN", "and a row from the next", "heights"),
            Rule("watermark._MOST_COPIES", "About the most copies there are"),
            Rule("watermark._FAINT_STEP", "How much less blue faint words are than what is under them", "of 255"),
            Rule("watermark._FAINT_STEP_IN_LOW_JPG", "The same in a JPG of low quality", "of 255"),
            Rule("watermark._LOW_JPG_BELOW", "which is one saved below this quality"),
            Rule("watermark._FAINT_LEAST_PX", "They are written twice across the picture where their type can be this large so, else once", "pixels"),
            Rule("watermark._FAINT_WIDTH_SHARE", "The most of their part of the picture's width they take"),
            Rule("watermark._FAINT_HEIGHT_SHARE", "and of its height"),
            Rule("watermark._LINE_HEIGHT", "From one line of them to the next, in sizes of the type"),
            Rule("watermark._CELLS_ACROSS", "To find them a picture is looked at in cells, so many along its longer side"),
            Rule("watermark._LEAST_CELL_PX", "The smallest a cell is", "pixels"),

            Rule("watermark._GROUND_ABOVE", "Ground is what has more red, green and blue than this", "of 255"),
            Rule("watermark._YELLOWER_BY", "A cell of the ground may be the words' where it is this much yellower than most", "of 255"),
            Rule("watermark._STROKE_CELLS", "and it and those around it, nine, hold so many such"),
            Rule("watermark._LEAST_CLEAR", "The least ground a picture must show, as a share of it"),
            Rule("watermark._LEAST_SHARE", "Words are found where they are this share of the ground, or, in cells smaller than the next, more"),
            Rule("watermark._SHARE_CELL_PX", "the side of those cells", "pixels"),
            Rule("watermark._LEAST_LIKENESS", "and their pattern is this like itself, moved (1: the same)"),
            Rule("watermark._NEAR_SHARE", "Moved by more than one part of the picture in"),
            Rule("watermark._LEAST_OVERLAP", "with this share of it seen both times"),
        ),
    ),
    RuleGroup(
        "The pointer, the wheel and the buttons",
        "How the charts answer to the hand, the same in the window and on the page; the read-out's are shared with NG_Analysis.",
        (
            Rule("hover.SHOW_DELAY_MS", "How long the pointer rests on a line before its value shows", "ms"),
            Rule("hover.HIDE_DELAY_MS", "How long it stays after the pointer has left", "ms"),
            Rule("hover.REACH_PX", "How near a line the pointer is on it", "pixels"),
            Rule("hover.OFFSET_PX", "How far from the pointer the read-out stands", "pixels"),
            Rule("frontend.WHEEL_DELAY_MS", "How long the wheel must be still before the chart is drawn again", "ms"),
            Rule("frontend.WHEEL_ZOOM_FACTOR", "Each notch of the wheel draws this share of the dates"),
            Rule("frontend.DATE_STEP_FRACTION", "Earlier and Later move by this share of the dates"),
            Rule("frontend.ZOOM_OUT_FACTOR", "Zoom out draws this many times the dates", "times"),
            Rule("frontend._MIN_DRAG_PX", "A shorter drag on an axis leaves it as it is", "pixels"),
            Rule("window_zoom.NOTCH", "Off a chart's axes, each notch of the wheel with Ctrl makes everything in the window so many times as large", "times"),
            Rule("window_zoom.PAUSE_MS", "How long the wheel must be still before that is done", "ms"),
            Rule("window_zoom.ZOOMS", "The smallest and the largest it may be made", "times", " and "),
            Rule("window_zoom.LEAST_PX", "The smallest window that leaves", "pixels", " by "),
            Rule("window_zoom.GREATEST_PX", "Its longest side at the most", "pixels"),
            Rule("window_zoom.MOVED_PX", "A right or middle drag there shorter than this doesn't move the window", "pixels"),
            Rule("gui._HISTORY_LIMIT", "The steps Back can undo in the window"),
            Rule("web._HISTORY_LIMIT", "and on the page"),
            Rule("web._PAN_MAX_FRACTION", "The farthest one drag may move a chart on the page, in charts"),
            Rule("web._WHEEL_MAX_NOTCHES", "The most notches one turn of the wheel counts there"),
        ),
    ),
    RuleGroup(
        "The window",
        "Measures of its controls, fitted to Windows' own type.",
        (
            Rule("gui._TEXT_REDRAW_DELAY_MS", "The pause after typing before the charts are drawn", "ms"),
            Rule("gui._RESIZE_DELAY_MS", "The pause after the window's size changes", "ms"),
            Rule("gui._SCREEN_FRACTION", "The share of the screen it first takes"),
            Rule("frontend.MIN_CHARTS_PX", "The least width the charts keep beside the controls, on the page too", "pixels"),
            Rule("gui._SASH_PX", "The handle between them", "pixels"),
            Rule("gui._PANEL_PAD_PX", "The margin around the controls", "pixels"),
            Rule("gui._CELL_GAP_PX", "The gap between their columns", "pixels"),
            Rule("gui._DATE_ENTRY_CHARS", "A date's box", "characters"),
            Rule("gui._NOTE_WRAP_PX", "The least width of the note under Preview", "pixels"),
            Rule("gui._INFO_WRAP_PX", "The width of an ⓘ's text", "pixels"),
            Rule("gui._TOPIC_SIZE_PX", "The size of a help window", "pixels", " by "),
            Rule("gui._SAID_SIZE_PX", "The size of the window that says what a file holds", "pixels", " by "),
            Rule("gui_settings.SIZE_PX", "The size of the Settings window at first", "pixels", " by "),
            Rule("gui_settings._BOX_CHARS", "A setting's box there", "characters"),
            Rule("gui_settings._WIDE_BOX_CHARS", "One that holds words", "characters"),
            Rule("gui_settings._WRAP_MARGIN_PX", "What its text leaves free at the right", "pixels"),
            Rule("gui_settings._VALUE_PX", "The width a fixed rule's value wraps at there", "pixels"),
            Rule("gui_settings._LEAST_TEXT_PX", "What its description keeps where the window is narrow", "pixels"),
            Rule("gui_settings._COLUMN_GAP_PX", "The gap between the two and its name in the program", "pixels"),
            Rule("gui._HOVER_PAD_PX", "The margin inside the read-out", "pixels"),
            Rule("tab_rows._TAB_PADDING_PX", "The room beside a tab's name", "pixels"),
            Rule("frontend.SHARED_ROW_SHARE", "The commodities' tabs begin a row of their own, on the page too, where the nations' last row would be fuller than this share"),
            Rule("gui._MIN_TITLE_ON_SCREEN_PX", "How much of its title bar must be on a screen for it to open where it was", "pixels"),
            Rule("frontend.STATE_FILE_MAX_AGE_DAYS", "How long the settings of a command window long closed are kept", "days"),
        ),
    ),
    RuleGroup(
        "The web page",
        "Measures of its controls, fitted to Streamlit's, and its patience.",
        (
            Rule("web._REMEMBER_DAYS", "How long a browser keeps the settings remembered", "days"),
            Rule("web_window.OPENS_AT_PX", "A right drag off a chart's axes this long opens the chart in a window of its own", "pixels"),
            Rule("web_window.SHARE", "That window's size, as a share of the browser's"),
            Rule("web_window.MIN_DRAG_PX", "There, a right drag this long moves it", "pixels"),
            Rule("web_window.LEAST_PX", "The smallest the browser's zoom makes it", "pixels", " by "),
            Rule("web_window.ZOOM_WAIT_MS", "A change of scale this soon after Ctrl and the wheel is the browser's zoom, not another monitor", "ms"),
            Rule("web_window.SLACK_PX", "Two sizes of it this near each other are the same", "pixels"),
            Rule("web_window.NOTE_MS", "How long a note about it stays", "ms"),
            Rule("web_window.ASK_MS", "and one with a button", "ms"),
            Rule("web_settings._BOX_PX", "A setting's box here", "pixels"),
            Rule("web_settings._WIDE_BOX_PX", "One that holds words", "pixels"),
            Rule("web._MARGIN_FIELD_PX", "A mortgage margin's box", "pixels"),
            Rule("web._LIMIT_FIELD_PX", "An axis limit's box", "pixels"),
            Rule("web._DATE_ROW_PX", "A date's box and its calendar", "pixels"),
            Rule("web._FLAG_FIELD_PX", "A box under its tick", "pixels"),
            Rule("web._INDENT_REM", "How far a list stands in under its tick", "rem"),
            Rule("web.MAIN_TOP_REM", "The margin over the title", "rem"),
            Rule("web.TIP_SHADE_PERCENT", "How dark a tip's ground is", "%"),
            Rule("web.TIP_BRIDGE_PX", "The strip that joins a tip to its ⓘ", "pixels"),
            Rule("web.BOX_EDGE_ALPHA", "How dark an unticked box's edge is (1: as the text)"),
            Rule("web._FEED_WAIT_MS", "How long a visitor's browser is given to read a bank's announcements", "ms"),
            Rule("web._LAY_OUT_SECONDS", "How long the charts behind wait for the one in front to be shown", "seconds"),
        ),
    ),
    RuleGroup(
        "The wait line",
        "What the first estimates start from; each drawing then teaches it this computer's own times.",
        (
            Rule("wait.STARTING_CHART_SECONDS", "A chart", "seconds"),
            Rule("wait.STARTING_COMPARED_SECONDS", "A nation's curve on the comparison", "seconds"),
            Rule("wait.STARTING_START_SECONDS", "The automatic start, for each nation", "seconds"),
            Rule("wait.STARTING_LATE_SECONDS", "What comes after the downloads", "seconds"),
            Rule("wait._CHART_SECONDS_PER_MEGAPIXEL", "Each million pixels of a chart", "seconds"),
            Rule("wait._UNKNOWN_HOST_SECONDS", "A request to a source not met before", "seconds"),
            Rule("wait._NEWEST_WEIGHT", "What the newest time counts for against those before"),
            Rule("wait._SECONDS_UP_TO", "Seconds are said below this, minutes from it", "seconds"),
            Rule("wait._EXACT_SECONDS_UP_TO", "and seconds one by one up to this, by fives above", "seconds"),
            Rule("wait._JUMP_SECONDS", "The time said rises only by more than this", "seconds"),
            Rule("wait._JUMP_SHARE", "or by more than this share of it"),
            Rule("wait._NEARLY_DONE_SECONDS", "Below this it says “nearly done”", "seconds"),
        ),
    ),
)

# The constants not shown, by reason: "module: CONSTANT CONSTANT". A new constant goes in one of the three lists.
LEFT_OUT: Mapping[str, tuple[str, ...]] = {
    "Units and conversions, which are what they are": (
        "au_data: _BILLION", "br_data: _BILLION _MILLION", "ch_data: _BILLION _MILLION", "changes: SAME_QUARTER_DAYS", "axes: NOTHING_LEFT _SHORTEST_MONTH_DAYS", "cn_data: _BILLION", "commodities: MMBTU_PER_MCF GJ_PER_MMBTU ORE_IRON_PERCENT", "equities: SHARES_BASE_YEAR", "config: THOUSAND MILLION BILLION DEM_PER_EUR",
        "de_data: _DAYS_IN_A_YEAR _QUARTER_MIDDLE_DAYS", "euro_data: _QUARTER_MIDDLE_MONTHS _QUARTER_MIDDLE_DAYS",
        "fx: CAD_PER_GBP_AT_PAR RAND_PER_POUND", "hover: DAYS_A_YEAR", "in_data: _BILLION _MILLION", "jp_data: _HUNDRED_MILLION _BILLION _MIDYEAR",
        "kr_data: _BILLION _MILLION", "metals: GRAMS_PER_OUNCE _GRAINS_PER_OUNCE POUNDS_PER_OUNCE DOLLARS_PER_POUND_AT_PAR",
        "mofcn_data: YI", "mx_data: _BILLION _MILLION _COUPON_DAYS _YEAR_DAYS YIELD_DECIMALS", "is_data: _MILLION", "nz_data: _BILLION", "options: _DEFAULT_DOLLAR_MULTIPLIER",
        "payments: _MONTHS_IN_A_YEAR _MONTHS_IN_A_QUARTER", "pdf_files: POINTS_PER_INCH", "rbi_data: CRORE", "real_fx: _LONGEST_MONTH", "plotting: _STOOD", "regression: _DAYS_PER_YEAR",
        "tesouro_data: _DAYS_A_YEAR", "uk_data: _QUARTER_MIDDLE_DAYS _BILL_DAYS _YEAR_DAYS", "uk_curves: _COUPONS_A_YEAR",
        "us_data: _MIDYEAR", "za_data: _BILLION _FISCAL_YEAR_ENDS_AFTER",
    ),
    "Facts about a nation, with their sources beside them": (
        "config: FIRST_CLOSE_BY",
        "land: _NEWFOUNDLAND_AND_LABRADOR _NORTHERN_IRELAND _IRELAND _UNITED_KINGDOM _CANADA _UNITED_STATES",
    ),
    "How the daily job and the history's making read each source: its pages, its years, when it publishes": (
        "bake: _HSC_CAD_PER_USD_YEARS _HIST_FIN_LAST_YEAR _CENSUS_FISCAL_YEAR_END _CENSUS_SUM_TOLERANCE _DESTATIS_CRAWL_DELAY_SECONDS "
        "_DE_LONG_SERIES_POPULATION_PAGE _DE_LONG_SERIES_POPULATION_YEARS _DE_LONG_SERIES_FIRST_UNIFIED_YEAR _DE_WEST_POPULATION_LAST_YEAR "
        "_DE_WEST_POPULATION_AT_UNIFICATION_YEARS _DE_DEBT_LEVELS_ADD_UP_WITHIN _DE_WEST_INTEREST_YEARS _DE_WEST_INTEREST_LAST_KEPT "
        "_DE_INTEREST_FIRST_YEAR _DE_EARLY_INTEREST_WHOLE_FROM _DE_EARLY_INTEREST_YEARS _DE_EARLY_INTEREST_MEETS_WITHIN _REVISIONS_LISTED "
        "FRANKFURTER_SPACING_SECONDS", "listed_sources: _DOUBTED_MOVE",
        "companies_sources: AGREED MIDDLE_PRICE LARGEST_MOVE LARGEST_COUNT_MOVE MOVED_ALIKE COUNT_BEFORE_DAYS COUNT_AFTER_DAYS REPORTED_AFTER_DAYS OVERDUE_AFTER_DAYS "
        "RESULTS_AFTER_DAYS RESULTS_OVERDUE_DAYS QUARTER_DAYS SPANS_DAYS SAME_DATE_DAYS SETTLED_AFTER_DAYS FIRST_RESULTS_OVERDUE_DAYS SHARES_COUNTED_WITHIN_DAYS _REPORTS_READ_DAYS",
        "companies_abroad: FUNDS_AFTER_DAYS FUNDS_OVERDUE_DAYS TYPED_OVERDUE_DAYS LARGEST_TYPED_MOVE LARGEST_DILUTION LARGEST_MARGIN LARGEST_REVENUE_MOVE INCOME_WITHIN _HEAD_BYTES",
        "companies_releases: _FILED_FROM_DAYS _FILED_BY_DAYS _FILINGS_TRIED _NEAR_THE_CALENDARS_DAYS _SENTENCE_AND_TABLE_AGREE TSMC_SHARES_IN_ONE", "http: _SEC_EVERY_SECONDS",
        "config: ECB_MORTGAGE_RATES_DAYS ECB_BAKE_TIMEOUT_SECONDS ECB_BAKE_PAUSE_SECONDS ECB_BAKE_PASS_SECONDS ECB_BAKE_SECOND_PASS_SECONDS",
        "dk_data: _SPARE_DAYS", "ecb_stand_ins: _COMPARED", "jp_data: MOF_RECENT_PART",
        "mofcn_data: CURVE_SPAN_DAYS CURVE_OVERLAP_DAYS HISTORY_REQUESTS CURVE_PUBLISHED_HOUR RELEASE_DUE_AFTER_DAYS ACCOUNTS_DUE_MONTH",
        "mx_data: _DAILY_AFTER _PRICES_AFTER _MONTHLY_AFTER", "no_data: _SPARE_MONTHS", "qpsd_data: QPSD_DUE_AFTER_DAYS",
        "uk_curves: _CURVE_RECENT ARCHIVE_AWAITED", "level_prices: _NEXT_AFTER", "bcb_data: SGS_LONGEST_SPAN",
        "tesouro_data: NO_RATE_TO _RATE_DECIMALS FIRST_BYTES _BYTES_A_DAY TESOURO_RECENT", "snb_data: FEED_NEXT_AFTER",
        "se_data: ASKED_AGAIN NEXT_AFTER", "is_data: NEXT_AFTER",
        "ce_data: INTERBANK_TABLE FIXING_TABLE ASKED_AGAIN NEXT_AFTER CZEONIA_FROM_YEAR _CNB_YEAR_BEGINS_WITHIN POLONIA_MOST AKK_LONGEST_GAP",
        "nz_data: JUNE_YEARS_FROM",
        "alberta_data: HISTORY_REQUESTS REQUESTS_A_RUN SPACING_SECONDS LATE", "commodities: WORKED_OUT_WITHIN",
    ),
    "What keeps the program running, and changes nothing seen: how often it looks, how much it keeps, how it rounds": (
        "announced: BROWSER_FEED_MOST_CHARACTERS", "axes: _SPACED_CHOICES_KEPT", "changes: _REACH_NOISE",
        "export: _NOT_COUNTED _MOST_HELD _HELD_PAUSES", "file_properties: _FIRST_ZIP_TIME", "frontend: STATE_VERSION _REPLACE_RETRY_SECONDS _DOCUMENTS_GUID",
        "gui: _POLL_MS _FRONT_SHOWN_SECONDS _TITLE_BAR_PX _WAIT_ARC_PX _WAIT_ARC_MS _WAIT_ARC_STEP_DEGREES "
        "_WAIT_TICK_MS _WAIT_GAP_PX _HAND_BACK_MS _SPANNED",
        "hover: _BOX_SLACK_PX _NUDGE _ONE_DAY_SLACK _BOX_PAD_PX _LINE_GAP_PX", "http: _STRAY_COPY_SECONDS REFUSALS _ANSWERED_POLL_SECONDS",
        "private_data: SCRYPT_COST SCRYPT_BLOCK SCRYPT_PARALLEL _SALT_BYTES _HASH_BYTES WRONG_TRIES WAIT_SECONDS", "gui_private: _BOX_CHARS", "options: _EUROPEANS_A_ROW _MORE_EUROPEANS_A_ROW _OTHERS_A_ROW _HELP_COLUMN _HELP_MIN_GAP", "rates: _PERIOD_END_MARGIN", "refresh: _POLL_MS",
        "regression: _AREA_POINTS_AT_ONCE _FITS_KEPT _ZORDER", "tab_rows: _FRONT_LARGER_PX _ROWS_MARGIN_PX", "wait: _CHART_CONSTANT_SECONDS _STOP_SECONDS _SUMMARY_EVERY_SECONDS",
        "web: _TURN_POLL_SECONDS _LINE_POLL_SECONDS _STEP_ASIDE_SECONDS _OTHERS_TICK_SECONDS STREAMLIT_SIDEBAR_WIDEST_PX "
        "STREAMLIT_SIDEBAR_WIDEST_SHARE",
    ),
}


def left_out() -> dict[str, str]:
    """Each constant of ``LEFT_OUT``, "module.CONSTANT", with the reason it is not shown."""
    return {
        f"{module}.{constant}": reason
        for reason, entries in LEFT_OUT.items()
        for module, _colon, constants in (entry.partition(": ") for entry in entries)
        for constant in constants.split()
    }


# ---------------------------------------------------------------------------
# The settings' text
# ---------------------------------------------------------------------------


def by_name(name: str) -> Setting:
    """The setting called ``name``, exactly."""
    for setting in SETTINGS:
        if setting.name == name:
            return setting
    raise KeyError(name)


def groups() -> dict[str, list[Setting]]:
    """The settings that may be changed, by group, in the table's order."""
    found: dict[str, list[Setting]] = {}
    for setting in SETTINGS:
        found.setdefault(setting.group, []).append(setting)
    return found


def _letters(text: str) -> str:
    return text.strip().lower().replace("-", "").replace("_", "")


def _spelled(word: str) -> Setting:
    """The setting ``word`` names: its name, or a leading part of it that no other has; ValueError for none or several."""
    letters = _letters(word)
    found = [setting for setting in SETTINGS if _letters(setting.name) == letters] or [
        setting for setting in SETTINGS if letters and _letters(setting.name).startswith(letters)
    ]
    if len(found) == 1:
        return found[0]
    if found:
        raise ValueError(f"setting {word.strip()!r} is ambiguous: it could be {' or '.join(setting.name for setting in found)}")
    raise ValueError(f"no setting is called {word.strip()!r} (they are {', '.join(setting.name for setting in SETTINGS)})")


def parse_settings(spec: str) -> Changed:
    """Read ``NAME=VALUE,NAME=VALUE``: the settings that differ from their defaults, in the table's order; the last of a name given twice.

    ``none`` is none of them. A text's "%2C" is a comma, "%20" a space and so
    on (``Setting.written``); a "%" with no such pair of digits after it is
    itself. ValueError, in words, for a name there is none of or a value out
    of bounds.
    """
    if spec.strip().lower() == NO_SETTINGS:
        return ()
    given: dict[str, object] = {}
    for item in spec.split(","):
        name, equals, text = item.partition("=")
        if not equals or not name.strip() or not text.strip():
            comma = "; a comma in a text is written %2C" if given and by_name(next(reversed(given))).kind == TEXT else ""
            raise ValueError(f"settings are written NAME=VALUE, with commas between them, not {item.strip()!r}{comma}")
        setting = _spelled(name)
        given[setting.name] = setting.parse(urllib.parse.unquote(text, errors="replace") if setting.kind == TEXT else text)
    return tuple((setting.name, given[setting.name]) for setting in SETTINGS if setting.name in given and given[setting.name] != setting.default_shown)


def format_settings(changed: Changed) -> str:
    """The settings changed as ``parse_settings`` reads them; "" for none."""
    return ",".join(f"{name}={by_name(name).written(value)}" for name, value in changed)


def settings_in(text: str) -> Changed:
    """The settings changed that a control's or an option's ``text`` names; none for a blank one, or one that can't be read (its option's parser says why)."""
    if not text.strip():
        return ()
    try:
        return parse_settings(text)
    except ValueError:
        return ()


def with_setting(text: str, name: str, value: str) -> str:
    """The settings' ``text`` with ``name`` set to ``value`` as typed, a blank its default; ValueError, in words, for a value it doesn't take."""
    changed = dict(settings_in(text))
    changed.pop(name, None)
    if value.strip():
        changed[name] = by_name(name).parse(value)
    return format_settings(tuple((s.name, changed[s.name]) for s in SETTINGS if s.name in changed and changed[s.name] != s.default_shown))


def value_in(changed: Changed, name: str) -> object:
    """The value in force of setting ``name``, as the program uses it: ``changed``'s, else the program's own."""
    for each, value in changed:
        if each == name:
            return by_name(name).in_program(value)
    return by_name(name).default


SETTINGS_LABEL = "Settings"
SETTINGS_TOPIC = "settings"
SETTINGS_OPTION = "settings"  # the option's name
SETTINGS_HELP = (
    "The program's own rules: the size and the start a chart has by default, how the regression segments are fitted, when changes are "
    "drawn as multiples, how far figures are carried on, the size of the type, what a saved file is and says, a watermark, and more. Each "
    "has a default and bounds, and those that are fixed are shown too, in grey."
)
SETTINGS_INTRO = (
    "Each rule stands at its default until you change it: a blank box is the default, shown in grey. A change is written into the command "
    "line and the web page's address, so a link draws the same chart for anyone; “Remember my: settings” keeps it, and Reset leaves it."
)
FIXED_HEADING = "Rules shown and not changed"
FIXED_INTRO = "For anyone discussing how the program is made: each rule's value, read from the program as it runs, and the name it has there."
ALL_DEFAULTS_LABEL = "All to their defaults"


def button_label(text: str) -> str:
    """What the button that opens the settings says: "Settings", or "Settings (2 changed)"."""
    count = len(settings_in(text))
    return f"{SETTINGS_LABEL} ({count} changed)" if count else SETTINGS_LABEL


# ---------------------------------------------------------------------------
# The constants themselves, read from the modules' source
# ---------------------------------------------------------------------------

# Baked or transcribed data, thousands of figures each: no rule of the program's is in them.
_DATA_MODULES = frozenset({"cdn_archive_data", "cdn_hist_yields", "us_archive_data", "uk_archive_data", "de_archive_data"})
_SPANS = ("DateOffset", "Timedelta", "timedelta")


def _called(node: ast.AST) -> str:
    return node.func.attr if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) else ""


def _numeric(node: ast.AST) -> bool:
    """Whether a constant's value is a number, a sum of numbers, a pair or more of them, or a span of time."""
    if isinstance(node, ast.Constant):
        return isinstance(node.value, (int, float)) and not isinstance(node.value, bool)
    if isinstance(node, ast.UnaryOp):
        return _numeric(node.operand)
    if isinstance(node, ast.BinOp):
        return _numeric(node.left) and _numeric(node.right)
    if isinstance(node, ast.Tuple):
        return bool(node.elts) and all(_numeric(each) for each in node.elts)
    return _called(node) in _SPANS


def _number_text(value: float) -> str:
    text = f"{value:,.10g}" if abs(value) >= 10_000 else f"{value:.6g}" if isinstance(value, float) else str(value)
    return text.replace("-", "\N{MINUS SIGN}", 1) if text.startswith("-") else text


def _value_text(node: ast.AST, between: str) -> str:
    """A constant's value in words: "0.25", "8 to 17", "2 months"."""
    if isinstance(node, ast.Tuple):
        return between.join(_value_text(each, between) for each in node.elts)
    if _called(node) in _SPANS:
        parts = [(keyword.arg, ast.literal_eval(keyword.value)) for keyword in node.keywords]
        return ", ".join(f"{count} {unit.removesuffix('s') if count == 1 else unit}" for unit, count in parts)
    return _number_text(eval(compile(ast.Expression(node), "constant", "eval"), {"__builtins__": {}}))  # numbers and + - * / alone (``_numeric``)


@lru_cache(maxsize=None)
def _constants_of(module: str) -> dict[str, ast.AST]:
    tree = ast.parse((Path(__file__).parent / f"{module}.py").read_text(encoding="utf-8"))
    found: dict[str, ast.AST] = {}
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) and node.value else []
        for target in targets:
            if isinstance(target, ast.Name) and target.id.isupper() and _numeric(node.value):
                found[target.id] = node.value
    return found


def constant_text(rule: Rule) -> str:
    """A fixed rule's value and unit, read from its module's source: "90 seconds", "8 to 17 h, each market's own"."""
    module, constant = rule.where.split(".")
    value = _value_text(_constants_of(module)[constant], rule.between)
    unit = rule.unit.removesuffix("s") if value == "1" else rule.unit
    return f"{value} {unit}".rstrip()


def numeric_constants() -> Iterator[str]:
    """Every module-level constant of the package that is a number, "module.CONSTANT"; the data modules left out."""
    for path in sorted(Path(__file__).parent.glob("*.py")):
        if path.stem not in _DATA_MODULES:
            yield from (f"{path.stem}.{constant}" for constant in _constants_of(path.stem))


# ---------------------------------------------------------------------------
# The help page's list
# ---------------------------------------------------------------------------


def help_list() -> str:
    """The settings in Markdown, for their help page (``frontend.help_text``): made from the table, so that it can't fall behind."""
    lines: list[str] = []
    for title, members in groups().items():
        lines += [f"## {title}", ""]
        for setting in members:
            unit = f" {setting.unit}" if setting.unit else ""
            why = f" {setting.why}" if setting.why else ""
            lines.append(f"- **{setting.label}** (`{setting.name}`; {setting.default_text}{unit}). {setting.does}{why} It takes {setting.range_text}.")
        lines.append("")
    lines += [f"## {FIXED_HEADING}", ""]
    lines += [f"- **{group.title}** ({len(group.rules)}). {group.why}" for group in FIXED]
    return "\n".join(lines)
