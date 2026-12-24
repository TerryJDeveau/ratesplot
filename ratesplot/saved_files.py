"""The files a chart is saved as (batch 55, 10.15), for the command line, the window and the page alike: ``file_bytes``.

A picture (``export.IMAGE_FORMATS``) is made here from the chart as it was drawn, by the settings of the saved files
(``settings.SETTINGS``, "png-compression" and those after it), the watermark's (``watermark``) and what the file says of
itself (``file_properties``). The data (``export.DATA_FORMATS``) are ``export``'s, a workbook given its properties here.

At the defaults a PNG holds the drawn chart's very dots, packed harder (Terry, 2026-12-24, decision 278: compression "on
at the highest setting by default, I think, since it is lossless anyway"), and a JPG the same dots as a JPG. Nothing is
drawn for them, nor for a PDF that holds a picture: only for more dots, for a ground that lets what is under it through, for
a watermark that shows, and for the drawings, a PDF's and an SVG's. ``draws_again`` says which, since Matplotlib's settings
and its fonts are shared by all threads: the page holds its drawing lock for such a file and the window refuses one while a
chart is being drawn.

The picture on the screen, and the regression set's (``frontend.png_bytes``), have none of this.
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from dataclasses import dataclass

import matplotlib as mpl
from matplotlib.figure import Figure
from PIL import Image

from . import export, file_properties, pdf_files, watermark
from .config import CANVAS_DPI, MAX_CANVAS_PX, PlotConfig

# The settings' defaults (``settings.SETTINGS``).
PNG_COMPRESSION = 9
JPEG_QUALITY = 95
PICTURE_SCALE = 1.0
PICTURE_DPI = 100
PDF_PAGE = "chart"
PDF_HOLDS = "drawing"
SVG_TEXT = "shapes"
BACKGROUND = "white"

# A page's short side and its long, in points.
_PAGES = {"letter": (612.0, 792.0), "a4": (595.276, 841.89)}
# Matplotlib's own name, address and time, left out of what it writes.
_NO_PDF_INFO = dict.fromkeys(("Creator", "Producer", "CreationDate"))
_NO_SVG_INFO = dict.fromkeys(("Creator", "Date", "Format", "Type"))


@dataclass(frozen=True)
class SavedChart:
    """A chart to be saved."""

    figure: Figure
    png: bytes  # as drawn
    config: PlotConfig  # the choices it was drawn with, the saved files' settings those in force now (``PlotConfig.saved_with``)
    key: str  # its nation's, or the comparison's
    name: str  # its tab's, a workbook's sheet's


def draws_again(extension: str, config: PlotConfig) -> bool:
    """Whether a file of this kind is drawn, not made from the dots or the figures already there."""
    if extension not in export.IMAGE_FORMATS:
        return False
    drawing = extension == ".svg" or (extension == ".pdf" and config.setting("pdf-holds") == "drawing")
    return drawing or watermark.visible(config) or float(config.setting("picture-scale")) > 1.0 or _transparent(extension, config)


def file_bytes(extension: str, charts: Sequence[SavedChart], most_px: int = MAX_CANVAS_PX) -> bytes:
    """The file of ``charts`` in ``extension``'s format: one chart, or in a workbook any number, a sheet each.

    ``most_px``: the most dots a picture may have each way, fewer on the page.
    """
    if extension in export.IMAGE_FORMATS:
        return _picture(extension, charts[0], most_px)
    sheets = [(chart.name, export.chart_data(chart.figure, chart.config.for_nation(chart.key), chart.key)) for chart in charts]
    data = export.data_bytes(extension, sheets)
    return file_properties.in_workbook(data, _properties(charts, picture=False)) if extension == ".xlsx" else data


def _properties(charts: Sequence[SavedChart], *, picture: bool) -> file_properties.Properties:
    return file_properties.properties_of([(chart.figure, chart.config, chart.key) for chart in charts], picture=picture)


def _transparent(extension: str, config: PlotConfig) -> bool:
    return config.setting("background") == "transparent" and export.IMAGE_FORMATS[extension] != "jpeg"


def _picture(extension: str, chart: SavedChart, most_px: int) -> bytes:
    """``chart`` as a PNG, a JPG, a PDF or an SVG."""
    config, about = chart.config, _properties([chart], picture=True)
    kind = export.IMAGE_FORMATS[extension]
    if kind == "svg":
        return _svg(chart, about)
    if kind == "pdf":
        return _pdf(chart, about, most_px)
    quality = int(config.setting("jpg-quality")) if kind == "jpeg" else None
    dots = _dots(chart, extension, most_px, quality)
    size_on_paper = int(config.setting("picture-dpi"))
    buffer = io.BytesIO()
    if quality is not None:
        said = {"exif": file_properties.exif(about, size_on_paper), "xmp": file_properties.xmp_packet(about)}
        dots.save(buffer, "JPEG", quality=quality, dpi=(size_on_paper, size_on_paper), **{name: data for name, data in said.items() if data})
    else:
        dots.save(buffer, "PNG", compress_level=int(config.setting("png-compression")), dpi=(size_on_paper, size_on_paper), pnginfo=file_properties.png_info(about))
    return buffer.getvalue()


def _dots(chart: SavedChart, extension: str, most_px: int, jpg_quality: int | None = None) -> Image.Image:
    """The dots of a picture of ``chart``: those drawn, or drawn again where the settings ask for others; RGB, or RGBA where the ground is transparent."""
    config, transparent = chart.config, _transparent(extension, chart.config)
    scale = min(float(config.setting("picture-scale")), most_px / max(config.width_px, config.height_px))
    png = chart.png
    if scale > 1.0 or transparent or watermark.visible(config):
        buffer = io.BytesIO()
        with watermark.drawn_under(chart.figure, config):
            chart.figure.savefig(buffer, format="png", dpi=chart.figure.dpi * max(1.0, scale), transparent=transparent, pil_kwargs={"compress_level": 1})
        png = buffer.getvalue()
    with Image.open(io.BytesIO(png)) as drawn:
        drawn.load()
        dots = drawn.convert("RGBA")
    if not transparent:  # on white, as Matplotlib makes a JPG
        on_white = Image.new("RGB", dots.size, "white")
        on_white.paste(dots, mask=dots.getchannel("A"))
        dots = on_white
    hidden = watermark.in_picture(config)
    return watermark.with_faint_words(dots, hidden, jpg_quality) if hidden else dots


def _pdf(chart: SavedChart, about: file_properties.Properties, most_px: int) -> bytes:
    """``chart`` as a PDF: Matplotlib's drawing, or its dots, on the page asked for."""
    config = chart.config
    hidden = ""
    if config.setting("pdf-holds") == "picture":
        width, height = (pixels / CANVAS_DPI * pdf_files.POINTS_PER_INCH for pixels in (config.width_px, config.height_px))
        pdf = pdf_files.of_picture(_dots(chart, ".pdf", most_px), width, height, int(config.setting("png-compression")))
    else:
        pdf = _drawing(chart, "pdf", _NO_PDF_INFO)
        hidden = watermark.in_picture(config)
    return pdf_files.finished(
        pdf, properties=file_properties.pdf_info(about), xmp=file_properties.xmp_packet(about), page=_PAGES.get(str(config.setting("pdf-page"))), words=hidden)


def _svg(chart: SavedChart, about: file_properties.Properties) -> bytes:
    svg = _drawing(chart, "svg", _NO_SVG_INFO).replace(b'id="matplotlib.axis_', b'id="axis_')
    hidden = watermark.in_picture(chart.config)
    if hidden:
        svg = watermark.with_unseen_text(svg, hidden)
    return file_properties.in_svg(svg, about)


def _drawing(chart: SavedChart, kind: str, no_info: dict[str, None]) -> bytes:
    """``chart`` drawn by Matplotlib as lines and letters."""
    config = chart.config
    buffer = io.BytesIO()
    # An SVG's parts are named by a hash of what they are, not a new one each time: the same chart, the same file.
    with mpl.rc_context({"svg.fonttype": "path" if config.setting("svg-text") == "shapes" else "none", "svg.hashsalt": "RatesPlot"}):
        with watermark.drawn_under(chart.figure, config):
            chart.figure.savefig(buffer, format=kind, dpi=chart.figure.dpi, metadata=no_info, transparent=config.setting("background") == "transparent")
    return buffer.getvalue()
