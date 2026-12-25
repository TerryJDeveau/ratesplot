"""A watermark on saved pictures (batch 55, 10.15): words under the curves, or words no eye sees; and those found again.

Terry, 2026-12-24 (decision 279): its "text, transparency, font, location and angle" to be set, and where it is hidden,
"Properties versus very faint pixel colour space change for the watermark text could be part of the setting"; "It could be
“present” but totally transparent, detectable only by software". The settings are ``settings.SETTINGS``' "watermark" and
those after it. The chart on the screen never has one: it is put on as a file is made (``saved_files``).

* Visible (``drawn_under``): a text of the figure's own, drawn before the axes, so that every curve, label and letter
  lies over it. The axes' white grounds, which would cover it, are not drawn meanwhile: the figure's, as white, is.
* In faint pixels (``with_faint_words``): the words, as large as the picture lets them be, twice or four times over it,
  ``_FAINT_STEP`` less blue than what they lie on. Large, because a JPG keeps colour by blocks of 16 dots and rounds
  off what fills less than one: strokes wider than a block come through.
* ``faint_words_in`` finds them without the picture they were put on: on the chart's white ground, away from anything
  drawn, a dot is white or it is yellower by the step. A new JPG leaves yellower specks of its own around coloured
  lines, but not the same specks twice, a fixed way apart, and that is what is asked for: so many yellower dots, and in
  a pattern that repeats.

Measured 2026-12-24 (``tools/check_export.py`` holds the main cases). One step and two are lost in a JPG of quality 50,
and last from 52 on where the words are few, from 60 where they are a hundred letters; two last in a WebP of 60, which one
doesn't; three last in a JPG of 50. All are under what an eye can tell from white beside it (1.0 in CIELAB for two, 1.5
for three, about 2.3 being just seen). So two, and three in a JPG saved below 60. They last through a change of size from a
half to twice (a quarter, but for long words in a JPG), a screenshot (made smaller, then a PNG) and, made smaller to half, a
JPG of 75 of that; not one of 60. On 430 charts of the regression set as they are, half as large, made into a JPG or a WebP
of 60, or made smaller to three quarters and then a JPG of 75, none without the words was taken to have them; with them
("© 2026" and a name), two of 800 by 800 dots were missed as a JPG of 60, one of them half as large too.
"""

from __future__ import annotations

import contextlib
import math
import re
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape, unescape

import matplotlib as mpl
import numpy as np
from matplotlib.figure import Figure
from matplotlib.font_manager import FontProperties
from matplotlib.text import Text
from PIL import Image, ImageDraw, ImageFont

from .config import PlotConfig

# The settings' defaults (``settings.SETTINGS``).
WATERMARK = "none"
WATERMARK_SHOWS = "visible"
WATERMARK_STRENGTH = 0.15
WATERMARK_FONT = "sans"
WATERMARK_SIZE = 144.0
WATERMARK_PLACE = "centre"
WATERMARK_ANGLE = 30.0

_NO_WORDS = "none"
_FONTS = {
    "sans": FontProperties(family="DejaVu Sans"),
    "bold": FontProperties(family="DejaVu Sans", weight="bold"),
    "serif": FontProperties(family="DejaVu Serif"),
    "mono": FontProperties(family="DejaVu Sans Mono"),
}
# Visible words: how much of the frame's width and height they may take, how far from it they stand in a corner, and,
# repeated, how far apart, as a share of their length and in their heights, and the most copies.
_MOST_OF_FRAME = 0.94
_CORNER_GAP = 0.02
_REPEAT_ALONG = 1.35
_REPEAT_DOWN = 3.0
_MOST_COPIES = 400


def words(config: PlotConfig) -> str:
    """The watermark's words, "" for none."""
    text = str(config.setting("watermark"))
    return "" if text == _NO_WORDS else text


def visible(config: PlotConfig) -> bool:
    """Whether words are to be drawn on the picture."""
    return bool(words(config)) and config.setting("watermark-shows") == "visible"


def in_properties(config: PlotConfig) -> str:
    """The words to be hidden in the file's properties, "" for none."""
    return words(config) if config.setting("watermark-shows") in ("properties", "both") else ""


def in_picture(config: PlotConfig) -> str:
    """The words to be hidden in the picture itself, "" for none: in faint pixels, or in a drawing as a text wholly transparent."""
    return words(config) if config.setting("watermark-shows") in ("pixels", "both") else ""


# ---------------------------------------------------------------------------
# Seen
# ---------------------------------------------------------------------------


@contextlib.contextmanager
def drawn_under(figure: Figure, config: PlotConfig) -> Iterator[None]:
    """The visible words on ``figure``, under all that is drawn on it, while a picture is saved; the figure then as it was."""
    if not visible(config):
        yield
        return
    grounds = [axes.patch for axes in figure.axes if axes.patch.get_visible()]
    copies: list[Text] = []
    try:
        for ground in grounds:
            ground.set_visible(False)
        copies += _placed(figure, config)
        yield
    finally:
        for copy in copies:
            copy.remove()
        for ground in grounds:
            ground.set_visible(True)


def _placed(figure: Figure, config: PlotConfig) -> list[Text]:
    """The words where the settings have them: one text in the frame, or many over the whole picture."""
    angle, place = float(config.setting("watermark-angle")), str(config.setting("watermark-place"))

    def text(x: float, y: float, across: str = "center", up: str = "center") -> Text:
        return figure.text(
            x, y, words(config), fontproperties=_FONTS[str(config.setting("watermark-font"))], fontsize=float(config.setting("watermark-size")) * config.font_scale,
            color="black", alpha=float(config.setting("watermark-strength")), rotation=angle, ha=across, va=up, zorder=-1, parse_math=False,
        )

    renderer = figure.canvas.get_renderer()
    frame = figure.axes[0].get_position() if figure.axes else figure.subplotpars  # as the last drawing left it
    size = figure.bbox.size
    if place != "repeated":
        up, _dash, across = place.partition("-")
        gap = _CORNER_GAP * min(size)
        gap_x, gap_y = gap / size[0], gap / size[1]
        x = {"left": frame.x0 + gap_x, "right": frame.x1 - gap_x}.get(across, (frame.x0 + frame.x1) / 2)
        y = {"bottom": frame.y0 + gap_y, "top": frame.y1 - gap_y}.get(up, (frame.y0 + frame.y1) / 2)
        placed = text(x, y, across or "center", up if across else "center")
        extent = placed.get_window_extent(renderer)
        room = min(frame.width * size[0] / extent.width, frame.height * size[1] / extent.height) * _MOST_OF_FRAME
        placed.set_fontsize(placed.get_fontsize() * min(1.0, room))
        return [placed]
    # Rows of them, turned with them, every other row half a step along.
    level = text(0.5, 0.5)
    level.set_rotation(0.0)
    extent = level.get_window_extent(renderer)
    along, down = extent.width * _REPEAT_ALONG, extent.height * _REPEAT_DOWN
    level.remove()
    reach = math.hypot(*size) / 2
    crowd = math.sqrt(max(1.0, 4 * reach * reach / (along * down * _MOST_COPIES)))
    along, down = along * crowd, down * crowd
    turn = math.radians(angle)
    copies = []
    for row in range(-math.ceil(reach / down), math.ceil(reach / down) + 1):
        for column in range(-math.ceil(reach / along) - 1, math.ceil(reach / along) + 1):
            right, over = (column + row % 2 / 2) * along, row * down
            x = size[0] / 2 + right * math.cos(turn) - over * math.sin(turn)
            y = size[1] / 2 + right * math.sin(turn) + over * math.cos(turn)
            half_x = (extent.width * abs(math.cos(turn)) + extent.height * abs(math.sin(turn))) / 2
            half_y = (extent.width * abs(math.sin(turn)) + extent.height * abs(math.cos(turn))) / 2
            if -half_x < x < size[0] + half_x and -half_y < y < size[1] + half_y:
                copies.append(text(x / size[0], y / size[1]))
    return copies


# ---------------------------------------------------------------------------
# Hidden in the picture
# ---------------------------------------------------------------------------

# How much less blue, of 255, the words are than what they lie on; in a JPG below a quality, whose rounding takes that away.
_FAINT_STEP = 2
_FAINT_STEP_IN_LOW_JPG = 3
_LOW_JPG_BELOW = 60
# The words are repeated twice across and twice down where they can be this large so, in dots; else twice down alone.
_FAINT_LEAST_PX = 120
_FAINT_WIDTH_SHARE = 0.86  # of their part of the picture
_FAINT_HEIGHT_SHARE = 0.8
_LINE_HEIGHT = 1.2  # of the type's size


@lru_cache(maxsize=1)
def _faint_font() -> str:
    """The font of the faint words, a file: bold, for its wide strokes."""
    return str(Path(mpl.get_data_path()) / "fonts" / "ttf" / "DejaVuSans-Bold.ttf")


def _lines(text: str, font: ImageFont.FreeTypeFont, width: float) -> list[str]:
    """``text`` in lines no wider than ``width``, but for a word that is."""
    lines = [""]
    for word in text.split():
        longer = f"{lines[-1]} {word}".strip()
        if lines[-1] and font.getlength(longer) > width:
            lines.append(word)
        else:
            lines[-1] = longer
    return lines


def _largest(text: str, width: float, height: float) -> tuple[ImageFont.FreeTypeFont, list[str]]:
    """The largest type in which ``text``, broken into lines, fits in ``width`` by ``height`` dots, and those lines."""
    def fitted(size: int) -> tuple[bool, ImageFont.FreeTypeFont, list[str]]:
        font = ImageFont.truetype(_faint_font(), size)
        lines = _lines(text, font, width)
        return max(map(font.getlength, lines)) <= width and len(lines) * size * _LINE_HEIGHT <= height, font, lines

    fits, over = 1, max(2, int(height) + 1)
    while over - fits > 1:
        middle = (fits + over) // 2
        fits, over = (middle, over) if fitted(middle)[0] else (fits, middle)
    return fitted(fits)[1:]


def _faint_shape(size: tuple[int, int], text: str) -> np.ndarray:
    """Which dots of a picture of ``size`` are the words': twice down it, and twice across where they stay large."""
    width, height = size
    for across in (2, 1):
        font, lines = _largest(text, width / across * _FAINT_WIDTH_SHARE, height / 2 * _FAINT_HEIGHT_SHARE)
        if font.size >= _FAINT_LEAST_PX:
            break
    shape = Image.new("1", size)
    draw = ImageDraw.Draw(shape)
    step = font.size * _LINE_HEIGHT
    for column in range(across):
        for row in range(2):
            top = (row + 0.5) * height / 2 - len(lines) * step / 2
            for place, line in enumerate(lines):
                draw.text(((column + 0.5) * width / across - font.getlength(line) / 2, top + place * step), line, font=font, fill=1)
    return np.asarray(shape)


def with_faint_words(picture: Image.Image, text: str, jpg_quality: int | None = None) -> Image.Image:
    """``picture`` (RGB, or RGBA where its ground is transparent) with the words written across it in dots a step less blue.

    ``jpg_quality``: the quality of the JPG it is saved as, None for another
    format. A transparent dot has no blue to lose: it becomes yellow, and as
    faint as the step, so that on white it is what the others are.
    """
    step = _FAINT_STEP_IN_LOW_JPG if jpg_quality is not None and jpg_quality < _LOW_JPG_BELOW else _FAINT_STEP
    dots = np.array(picture)
    shape = _faint_shape(picture.size, text)
    solid = shape if dots.shape[2] == 3 else shape & (dots[..., 3] > 0)
    blue = dots[..., 2]
    blue[solid] = np.maximum(blue[solid], step) - step
    if dots.shape[2] == 4:
        dots[shape & ~solid] = (255, 255, 0, step)
    return Image.fromarray(dots)


_UNSEEN_TEXT = re.compile(rb'<text id="watermark"[^>]*>([^<]*)</text>')


def with_unseen_text(svg: bytes, text: str) -> bytes:
    """An SVG, whose dots are drawn only when it is shown, with the words as a text wholly transparent, in its middle: a search finds it."""
    width, height = (float(side) for side in re.search(rb'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg).groups())
    words = f'<text id="watermark" x="{width / 2:g}" y="{height / 2:g}" text-anchor="middle" font-size="24" fill-opacity="0" pointer-events="none">{escape(text)}</text>'
    end = svg.rindex(b"</svg>")
    return svg[:end] + words.encode("utf-8") + b"\n" + svg[end:]


def unseen_text_in(svg: bytes) -> str:
    """The words ``with_unseen_text`` put in an SVG, "" for none."""
    found = _UNSEEN_TEXT.search(svg)
    return unescape(found[1].decode("utf-8", "replace")) if found else ""


# ---------------------------------------------------------------------------
# Found again
# ---------------------------------------------------------------------------

_CELLS_ACROSS = 256  # the picture is looked at in cells, so many along its longer side
_LEAST_CELL_PX = 4
_GROUND_ABOVE = (250, 250, 244)  # a dot of the ground, white or the words': its red, green and blue over these
_YELLOWER_BY = 0.5  # a cell is the words' where it is this much yellower than most
_STROKE_CELLS = 5  # of a cell and the eight around it, that are the words' where it is
_LEAST_CLEAR = 0.1  # of the cells must be clear ground: a chart has a quarter or more, a photograph little that is white
# Of the clear ground, the share that is the words', in cells of this size; in smaller ones, of a small picture, more is
# asked for, since a JPG's speck, half a block, is several of them and looks like a stroke.
_LEAST_SHARE = 0.0075
_SHARE_CELL_PX = 8
_LEAST_LIKENESS = 0.5  # of the pattern to itself, moved (1: the same)
_NEAR_SHARE = 6  # moved less than one part in so many of the picture, it is like itself in any case
_LEAST_OVERLAP = 0.03  # of the picture, for a likeness to count


@dataclass(frozen=True)
class FaintWords:
    """Faint words found in a picture."""

    share: float  # of the clear ground
    likeness: float  # of their pattern to itself, moved from one copy to the next
    shown: Image.Image  # the picture pale, and they in black


def _yellower(dots: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Which dots are ground, and how much less blue than red and green each of them is."""
    wide = dots.astype(np.int16)
    ground = (wide > np.array(_GROUND_ABOVE)).all(axis=2)
    return ground, np.where(ground, (wide[..., 0] + wide[..., 1]) / 2 - wide[..., 2], 0.0)


def _in_strokes(marked: np.ndarray) -> np.ndarray:
    """Those of the marked cells that most of the cells around them are with: a letter's stroke, not a speck."""
    around = np.pad(marked, 1).astype(np.int8)
    beside = sum(np.roll(around, (down, across), (0, 1)) for down in (-1, 0, 1) for across in (-1, 0, 1))[1:-1, 1:-1]
    return marked & (beside >= _STROKE_CELLS)


def _likeness(clear: np.ndarray, marked: np.ndarray) -> float:
    """How alike the marked cells are to themselves moved, at the best of all moves but the small ones: 1 for a pattern that repeats."""
    size = (2 * clear.shape[0], 2 * clear.shape[1])
    share = marked[clear].mean()
    pattern = np.fft.rfft2(np.where(clear, marked - share, 0.0), size)
    seen = np.fft.rfft2(clear.astype(float), size)
    both = np.fft.irfft2(np.abs(seen) ** 2, size)
    like = np.fft.irfft2(np.abs(pattern) ** 2, size) / np.maximum(both, 1.0) / (share * (1 - share))
    like[both < clear.size * _LEAST_OVERLAP] = 0.0
    like = np.fft.fftshift(like)
    middle = [length // 2 for length in like.shape]
    near = [max(6, length // _NEAR_SHARE) for length in clear.shape]
    like[middle[0] - near[0]:middle[0] + near[0] + 1, middle[1] - near[1]:middle[1] + near[1] + 1] = 0.0
    return float(like.max())


def faint_words_in(picture: Image.Image) -> FaintWords | None:
    """The faint words in ``picture``, whatever they say, or None (see the module's docstring)."""
    if picture.mode != "RGB":  # as it looks on white
        whole = picture.convert("RGBA")
        picture = Image.new("RGB", picture.size, "white")
        picture.paste(whole, mask=whole.getchannel("A"))
    dots = np.asarray(picture)
    cell = max(_LEAST_CELL_PX, round(max(picture.size) / _CELLS_ACROSS))
    rows, columns = dots.shape[0] // cell, dots.shape[1] // cell
    if min(rows, columns) < 3:
        return None
    ground, yellower = _yellower(dots)

    def by_cell(values: np.ndarray) -> np.ndarray:
        return values[:rows * cell, :columns * cell].reshape(rows, cell, columns, cell)

    clear = by_cell(ground).all(axis=(1, 3))
    # Nothing drawn in the cells beside it either: a JPG smudges the colour of what is.
    around = np.pad(clear, 1)
    clear = clear & around[:-2, 1:-1] & around[2:, 1:-1] & around[1:-1, :-2] & around[1:-1, 2:]
    if clear.mean() < _LEAST_CLEAR:
        return None
    mean = by_cell(yellower).mean(axis=(1, 3))
    usual = float(np.median(mean[clear]))
    marked = clear & _in_strokes(mean > usual + _YELLOWER_BY)
    share = float(marked[clear].mean())
    if not _LEAST_SHARE * max(1.0, _SHARE_CELL_PX / cell) ** 2 <= share < 1.0:
        return None
    likeness = _likeness(clear, marked.astype(float))
    if likeness < _LEAST_LIKENESS:
        return None
    pale = 255 - (255 - np.asarray(picture.convert("L")).astype(np.int16)) // 4
    pale[ground & (yellower > usual + _YELLOWER_BY)] = 0
    return FaintWords(share, likeness, Image.fromarray(pale.astype(np.uint8)))
