"""What a saved file says about itself (batch 55, 10.15): its title, who made it, with what, from which sources, and how to draw it again.

Terry, 2026-12-24 (decision 280): "There is also some metadata that can be saved by default in most of these formats.
There should be the ability to include it, exclude it, or if appropriate, alter the text", and of the kinds of it, XMP.

One list, ``Properties``, made from the settings (``settings.SETTINGS``, "file-title" and those after it) by
``properties_of``, is written into every format: as an XMP packet (``xmp_packet``), the same in a PNG, a JPG, a PDF and an
SVG, and beside it as the older plain fields of each, which more programs read: a PNG's text chunks, a JPG's EXIF, a PDF's
Info dictionary, a workbook's own properties, which has no XMP. An SVG has the packet alone, in its ``<metadata>``. With
every item out nothing is written, Matplotlib's and openpyxl's own names and times neither.

⚑ Never a folder, a computer's name or a person's but the one typed for "file-author": the command line is made from the
choices drawn (``command_line``), never taken from the one the program was started with, and so is the link (``web_link``).
"""

from __future__ import annotations

import dataclasses
import io
import re
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from matplotlib.figure import Figure
from PIL import ExifTags, Image
from PIL.PngImagePlugin import PngInfo

from . import export, watermark
from .config import WEB_PAGE_ADDRESS, PlotConfig
from .options import chart_link, choices_from_config, command_line_tokens
from .version import version_text

# The settings' defaults (``settings.SETTINGS``).
FILE_TITLE = "own"
FILE_AUTHOR = "none"
FILE_COMMENT = "none"
FILE_PROGRAM = "in"
FILE_SOURCES = "in"
FILE_LINE = "in"
FILE_LINK = "in"
FILE_TIME = "out"

_PROGRAM = "RatesPlot"
# The names of RatesPlot's own in an XMP packet: an address that names them, with nothing at it.
XMP_NAMES = "https://ratesplot.streamlit.app/names/1.0/"
_NAMESPACES = {
    "dc": "http://purl.org/dc/elements/1.1/",
    "xmp": "http://ns.adobe.com/xap/1.0/",
    "ratesplot": XMP_NAMES,
}


@dataclass(frozen=True)
class Properties:
    """What a file says about itself, each "" where it says nothing of it."""

    title: str = ""
    author: str = ""
    comment: str = ""
    program: str = ""
    sources: str = ""
    line: str = ""  # the command line that draws the chart again
    link: str = ""  # the web page's address that does, for whoever hasn't the program (decision 285)
    time: str = ""  # when it was made, in UTC: 2026-12-24T19:05:00Z
    mark: str = ""  # a watermark hidden here

    def __bool__(self) -> bool:
        return any(dataclasses.astuple(self))

    @property
    def when(self) -> datetime | None:
        """``time`` as a time."""
        return datetime.strptime(self.time, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) if self.time else None


# What each is called where a person reads it, and in a workbook's own properties.
LABELS = {
    "title": "Title", "author": "Author", "comment": "Comment", "program": "Program", "sources": "Sources", "line": "Command line", "link": "Web link",
    "time": "Made", "mark": "Watermark",
}
# A PNG's text chunk of it: the format's own words where it has one (its "Source" is a camera or a scanner).
PNG_NAMES = LABELS | {"program": "Software", "time": "Creation Time"}
# The name each has in a PDF's Info dictionary, whose own are the first five.
PDF_NAMES = {
    "title": "Title", "author": "Author", "comment": "Subject", "program": "Creator", "time": "CreationDate", "sources": "Sources", "line": "CommandLine",
    "link": "WebLink", "mark": "Watermark",
}


def _tokens(config: PlotConfig) -> list[str]:
    """The command line, after the script's name, that draws a chart of ``config`` again, as the window and the page write one, with its dates.

    A blank Start or End is written as the date it came to, since a file is
    looked at long after. Without the saved files' settings: they draw
    nothing, a name typed for one person's files shouldn't go into another's,
    and a hidden watermark's words are hidden. What governs only the run
    (--save, --auto-refresh, the read-out) is no part of the chart either.
    """
    drawn = replace(config.saved_with(()), save=None, about_file=None, remember=None, version=None, hover=True, auto_refresh=False, auto_refresh_minutes=None)
    payloads, flags = choices_from_config(drawn)
    for name, date in (("start", drawn.start), ("end", drawn.end)):
        if date is not None:
            payloads[name] = f"{date:%Y-%m-%d}"
    return command_line_tokens(payloads, flags)


def command_line(config: PlotConfig) -> str:
    """The command line that draws a chart of ``config`` again (``_tokens``): "python ratesplot.py --us --start:2005-01-01 …"."""
    return " ".join(["python ratesplot.py", *_tokens(config)])


def web_link(config: PlotConfig) -> str:
    """The web page's address that draws it again, the same line in it (Terry, 2026-12-25, decision 285: "Not every user will have access to the python source").

    The public page's always, whatever address this one is visited at: a
    page run on one's own computer has an address nobody else can open.
    """
    return chart_link(WEB_PAGE_ADDRESS, _tokens(config))


def properties_of(charts: Sequence[tuple[Figure, PlotConfig, str]], *, picture: bool, now: datetime | None = None) -> Properties:
    """What a file of ``charts`` says about itself, as their settings have it.

    Each chart is its figure, the choices it was drawn with and its key; the
    choices' saved files' settings are those in force now
    (``PlotConfig.saved_with``). ``picture``: the file may hold a watermark.
    ``now``: the time it is made, for the checks.
    """
    config = charts[0][1]

    def typed(name: str) -> str:
        text = str(config.setting(name))
        return "" if text == "none" else text

    def has(name: str) -> bool:
        return config.setting(name) == "in"

    title = typed("file-title")
    if title == FILE_TITLE:
        title = "; ".join(filter(None, dict.fromkeys(export.title_of(figure) for figure, _config, _key in charts)))
    sources = "; ".join(filter(None, dict.fromkeys(export.sources_of(figure, each, key) for figure, each, key in charts)))
    return Properties(
        title=title,
        author=typed("file-author"),
        comment=typed("file-comment"),
        program="" if not has("file-program") else _PROGRAM if config.version is False else f"{_PROGRAM} {version_text()}",
        sources=f"{sources[:1].upper()}{sources[1:]}" if has("file-sources") else "",
        line=command_line(config) if has("file-line") else "",
        link=web_link(config) if has("file-link") else "",
        time=f"{now or datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}" if has("file-time") else "",
        mark=watermark.in_properties(config) if picture else "",
    )


def xmp_packet(about: Properties) -> bytes:
    """The XMP packet that says ``about``, b"" where there is nothing to say (ISO 16684-1)."""
    if not about:
        return b""

    def words(name: str, text: str) -> str:
        return f"<{name}>{escape(text)}</{name}>"

    def list_of(name: str, kind: str, text: str) -> str:
        language = ' xml:lang="x-default"' if kind == "Alt" else ""
        return f"<{name}><rdf:{kind}><rdf:li{language}>{escape(text)}</rdf:li></rdf:{kind}></{name}>"

    entries = [
        list_of("dc:title", "Alt", about.title) if about.title else "",
        list_of("dc:creator", "Seq", about.author) if about.author else "",
        list_of("dc:description", "Alt", about.comment) if about.comment else "",
        words("dc:source", about.sources) if about.sources else "",
        words("xmp:CreatorTool", about.program) if about.program else "",
        words("xmp:CreateDate", about.time) if about.time else "",
        words("ratesplot:CommandLine", about.line) if about.line else "",
        words("ratesplot:WebLink", about.link) if about.link else "",
        words("ratesplot:Watermark", about.mark) if about.mark else "",
    ]
    held = "\n".join(f"   {entry}" for entry in entries if entry)
    names = " ".join(f'xmlns:{prefix}="{address}"' for prefix, address in _NAMESPACES.items() if f"<{prefix}:" in held)
    return (
        '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>\n<x:xmpmeta xmlns:x="adobe:ns:meta/">\n'
        ' <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n'
        f'  <rdf:Description rdf:about="" {names}>\n{held}\n  </rdf:Description>\n </rdf:RDF>\n</x:xmpmeta>\n<?xpacket end="r"?>'
    ).encode("utf-8")


# ---------------------------------------------------------------------------
# In each format
# ---------------------------------------------------------------------------


def png_info(about: Properties) -> PngInfo:
    """A PNG's text chunks: the packet, and each property under its name there."""
    info = PngInfo()
    packet = xmp_packet(about)
    if packet:
        info.add_itxt("XML:com.adobe.xmp", packet.decode("utf-8"))
    for name, keyword in PNG_NAMES.items():
        if text := getattr(about, name):
            info.add_text(keyword, text)  # beyond Latin-1, Pillow writes it as UTF-8 by itself
    return info


def exif(about: Properties, dots_per_inch: int) -> bytes:
    """A JPG's EXIF, b"" where there is nothing to say: its own fields in UTF-8, and those that Windows shows in its properties, in UTF-16."""
    if not about:
        return b""
    held = Image.Exif()
    base, more = ExifTags.Base, held.get_ifd(ExifTags.IFD.Exif)
    for tag, text in ((base.ImageDescription, about.title), (base.Artist, about.author), (base.Software, about.program)):
        if text:
            held[tag] = text.encode("utf-8")
    for tag, text in ((base.XPTitle, about.title), (base.XPAuthor, about.author), (base.XPComment, about.comment)):
        if text:
            held[tag] = f"{text}\0".encode("utf-16-le")
    if about.comment:
        more[base.UserComment] = b"UNICODE\0" + about.comment.encode("utf-16-be")
    if about.when is not None:
        held[base.DateTime] = more[base.DateTimeOriginal] = f"{about.when:%Y:%m:%d %H:%M:%S}"
        more[base.OffsetTime] = more[base.OffsetTimeOriginal] = "+00:00"
    if len(held) or more:
        # A reader that finds EXIF goes by its size on paper, not the JPG's own.
        held[base.XResolution] = held[base.YResolution] = float(dots_per_inch)
        held[base.ResolutionUnit] = 2  # inches
        return held.tobytes()
    return b""


def pdf_info(about: Properties) -> dict[str, str]:
    """The entries of a PDF's Info dictionary."""
    entries = {PDF_NAMES[name]: getattr(about, name) for name in PDF_NAMES}
    if about.when is not None:
        entries["CreationDate"] = f"{about.when:D:%Y%m%d%H%M%SZ}"
    return {name: text for name, text in entries.items() if text}


def in_svg(svg: bytes, about: Properties) -> bytes:
    """``svg`` with the packet in its ``<metadata>``, first in it, as the format has it."""
    packet = xmp_packet(about)
    if not packet:
        return svg
    start = svg.index(b">", svg.index(b"<svg")) + 1
    return svg[:start] + b"\n <metadata>\n" + packet + b"\n </metadata>" + svg[start:]


# A workbook's parts that say what it is: openpyxl's own name, that of Excel, which didn't write it, and the time.
_CORE, _APP, _CUSTOM = "docProps/core.xml", "docProps/app.xml", "docProps/custom.xml"
_FIRST_ZIP_TIME = (1980, 1, 1, 0, 0, 0)


def in_workbook(xlsx: bytes, about: Properties) -> bytes:
    """``xlsx``, as openpyxl wrote it, with ``about`` for its properties: Excel's own for the title, the author, the comment and the time, custom ones for the rest."""
    def element(name: str, text: str) -> str:
        return f"<{name}>{escape(text)}</{name}>" if text else ""

    times = "".join(f'<dcterms:{name} xsi:type="dcterms:W3CDTF">{about.time}</dcterms:{name}>' for name in ("created", "modified")) if about.time else ""
    core = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f'{element("dc:title", about.title)}{element("dc:creator", about.author)}{element("dc:description", about.comment)}{times}</cp:coreProperties>'
    )
    app = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
        f'{element("Application", about.program)}</Properties>'
    )
    own = [(LABELS[name], getattr(about, name)) for name in ("sources", "line", "link") if getattr(about, name)]
    custom = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties" '
        'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
        + "".join(f'<property fmtid="{{D5CDD505-2E9C-101B-9397-08002B2CF9AE}}" pid="{number}" name="{name}"><vt:lpwstr>{escape(text)}</vt:lpwstr></property>'
                  for number, (name, text) in enumerate(own, 2))
        + "</Properties>"
    )
    parts = {_CORE: core, _APP: app}
    out = io.BytesIO()
    when = about.when.timetuple()[:6] if about.when is not None else _FIRST_ZIP_TIME  # each part's own time, else this computer's
    with zipfile.ZipFile(io.BytesIO(xlsx)) as book, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as written:
        for name in book.namelist():
            data = book.read(name)
            if name in parts:
                data = parts[name].encode("utf-8")
            elif own and name == "[Content_Types].xml":
                data = data.replace(b"</Types>", b'<Override PartName="/%s" ContentType="application/vnd.openxmlformats-officedocument.custom-properties+xml"/></Types>'
                                    % _CUSTOM.encode("ascii"))
            elif own and name == "_rels/.rels":
                data = data.replace(b"</Relationships>", b'<Relationship Id="rIdOwn" Target="%s" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                                    b'relationships/custom-properties"/></Relationships>' % _CUSTOM.encode("ascii"))
            written.writestr(_part(name, when), data)
        if own:
            written.writestr(_part(_CUSTOM, when), custom.encode("utf-8"))
    return out.getvalue()


def _part(name: str, when: tuple[int, ...]) -> zipfile.ZipInfo:
    part = zipfile.ZipInfo(name, when)
    part.compress_type = zipfile.ZIP_DEFLATED
    part.external_attr = 0
    part.create_system = 0  # as a file from Windows, wherever it was made: the same bytes from the window and the page
    return part


# ---------------------------------------------------------------------------
# Read again
# ---------------------------------------------------------------------------

_RDF_ITEM = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}li"
_XMP_NAMED = {
    "title": "dc:title", "author": "dc:creator", "comment": "dc:description", "sources": "dc:source", "program": "xmp:CreatorTool",
    "time": "xmp:CreateDate", "line": "ratesplot:CommandLine", "link": "ratesplot:WebLink", "mark": "ratesplot:Watermark",
}


def read_packet(packet: bytes) -> Properties:
    """What an XMP packet, this program's or another's, says of the same things; nothing where it can't be read."""
    from xml.etree import ElementTree

    found = re.search(rb"<x:xmpmeta\b.*?</x:xmpmeta>|<rdf:RDF\b.*?</rdf:RDF>", packet, re.S)
    if found is None:
        return Properties()
    try:
        root = ElementTree.fromstring(found[0])
    except ElementTree.ParseError:
        return Properties()
    held: dict[str, str] = {}
    maker = f"{{{_NAMESPACES['dc']}}}creator"
    of_the_maker = {part for element in root.iter(maker) for part in element.iter() if part is not element}  # its own title, in Matplotlib's SVG
    for name, called in _XMP_NAMED.items():
        prefix, _colon, local = called.partition(":")
        tag = f"{{{_NAMESPACES[prefix]}}}{local}"
        for element in root.iter():
            if element in of_the_maker:
                continue
            if element.tag == tag:
                items = [item.text or "" for item in element.iter(_RDF_ITEM)]
                held[name] = "; ".join(items) if items else "".join(element.itertext()).strip()
            elif tag in element.attrib:  # as many programs write a simple one
                held[name] = element.attrib[tag]
    return Properties(**held)
