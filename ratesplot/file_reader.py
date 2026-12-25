"""What a file holds beyond what it shows (batch 55, 10.15): its properties, and a watermark hidden in them or in its dots.

``--about-file:FILE`` prints it, and the window's Settings show it ("What does a file hold?"). Any PNG, JPG, PDF, SVG or
XLSX can be asked about, not only RatesPlot's: what is read is what ``file_properties`` writes, by the same names, and in
another program's file what is there under them. The page has none of it: it would have to be sent the file.

Where faint words are found (``watermark.faint_words_in``) a picture that shows them is written beside the file, since it
is a person who reads them: ``rates_us.png``'s is ``rates_us_mark.png``, or the next name no file has.
"""

from __future__ import annotations

import io
import os
import re
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from xml.sax.saxutils import unescape

from PIL import ExifTags, Image

from . import pdf_files, watermark
from .file_properties import LABELS, PDF_NAMES, PNG_NAMES, Properties, read_packet

# What else is said of a file in the plain fields: a name -> what it says.
Others = dict[str, str]


@dataclass
class Held:
    """What a file holds."""

    kind: str  # "PNG picture, 2048 by 1536 dots, 100 dots per inch"
    about: Properties = Properties()
    others: Others = field(default_factory=dict)  # what its plain fields say that ``about`` doesn't
    unseen: str = ""  # words drawn wholly transparent
    pictures: list[Image.Image] = field(default_factory=list)  # whose dots may hold faint words


def _told_apart(packet: Properties, plain: Others, names: dict[str, str]) -> tuple[Properties, Others]:
    """The packet's properties, the plain fields' where it has none, and the plain fields that say something else. ``names``: a property -> its plain field."""
    held = {name: getattr(packet, name) or plain.get(names.get(name, ""), "") for name in LABELS}
    known = set(names.values())
    return Properties(**held), {label: text for label, text in plain.items() if label not in known or text not in held.values()}


def _picture(data: bytes) -> Held:
    """A PNG's or a JPG's."""
    picture = Image.open(io.BytesIO(data))
    dots_per_inch = picture.info.get("dpi")
    kind = f"{'JPG' if picture.format == 'JPEG' else picture.format} picture, {picture.width:,} by {picture.height:,} dots"
    if dots_per_inch:
        kind += f", {float(dots_per_inch[0]):.0f} dots per inch"
    packet = picture.info.get("XML:com.adobe.xmp") or picture.info.get("xmp") or b""
    packet = read_packet(packet.encode("utf-8") if isinstance(packet, str) else packet)
    if picture.format == "PNG":
        plain = {label: str(text) for label, text in getattr(picture, "text", {}).items() if label != "XML:com.adobe.xmp"}
        about, others = _told_apart(packet, plain, PNG_NAMES)
    else:
        about, others = _told_apart(packet, _exif(picture), _EXIF_NAMES)
    return Held(kind, about, others, pictures=[picture])


# The plain fields read from a JPG, in the names the program shows them by.
_EXIF_NAMES = {"title": "Title", "author": "Author", "comment": "Comment", "program": "Software", "time": "Time"}


def _time(text: str, offset: str = "") -> str:
    """An EXIF's time ("2026:12:24 19:05:00", its zone apart) or a PDF's ("D:20261224150500-04'00'") as an XMP packet's: 2026-12-24T19:05:00Z."""
    found = re.fullmatch(r"(?:D:)?(\d{4}):?(\d\d):?(\d\d) ?(\d\d):?(\d\d):?(\d\d)(.*)", text)
    if found is None:
        return text
    zone = (found[7] or offset).replace("'", ":").rstrip(":")
    return "{}-{}-{}T{}:{}:{}".format(*found.groups()[:6]) + ("Z" if zone in ("+00:00", "-00:00") else zone)


def _exif(picture: Image.Image) -> Others:
    """What a picture's EXIF says of the same things: Windows' own fields first, then the format's."""
    held = picture.getexif()
    base, more = ExifTags.Base, held.get_ifd(ExifTags.IFD.Exif)

    def text(value: object, encoding: str = "utf-8") -> str:
        words = bytes(value) if isinstance(value, (bytes, tuple)) else str(value or "").encode("latin-1", "replace") if encoding == "utf-8" else b""
        try:
            return words.decode(encoding).rstrip("\0 ")
        except UnicodeDecodeError:
            return words.decode("latin-1").rstrip("\0 ")

    comment = more.get(base.UserComment) or b""
    found = {
        "Title": text(held.get(base.XPTitle), "utf-16-le") or text(held.get(base.ImageDescription)),
        "Author": text(held.get(base.XPAuthor), "utf-16-le") or text(held.get(base.Artist)),
        "Comment": text(held.get(base.XPComment), "utf-16-le") or (text(comment[8:], "utf-16-be") if bytes(comment[:8]) == b"UNICODE\0" else text(comment[8:])),
        "Software": text(held.get(base.Software)),
        "Copyright": text(held.get(base.Copyright)),
        "Time": _time(str(held.get(base.DateTime) or more.get(base.DateTimeOriginal) or ""), str(more.get(base.OffsetTime) or "")),
    }
    return {name: words for name, words in found.items() if words}


def _pdf(data: bytes) -> Held:
    packets = re.findall(rb"<x:xmpmeta\b.*?</x:xmpmeta>", data, re.S)
    plain = {name: _time(text) if name.endswith("Date") else text for name, text in pdf_files.read_properties(data).items()}
    about, others = _told_apart(read_packet(packets[-1]) if packets else Properties(), plain, PDF_NAMES)
    box = re.findall(rb"/MediaBox\s*\[\s*0 0 ([\d.]+) ([\d.]+)\s*\]", data)
    size = f", its page {float(box[-1][0]) / 72:.4g} by {float(box[-1][1]) / 72:.4g} inches" if box else ""
    return Held(f"PDF document{size}", about, others, pdf_files.hidden_words(data), list(pdf_files.pictures_in(data)))


def _svg(data: bytes) -> Held:
    return Held("SVG drawing", read_packet(data), unseen=watermark.unseen_text_in(data))


def _workbook(data: bytes) -> Held:
    plain: Others = {}
    with zipfile.ZipFile(io.BytesIO(data)) as book:
        names = set(book.namelist())

        def part(name: str) -> str:
            return book.read(name).decode("utf-8", "replace") if name in names else ""

        for name, tag in (("title", "dc:title"), ("author", "dc:creator"), ("comment", "dc:description"), ("time", "dcterms:created")):
            if found := re.search(rf"<{tag}\b[^>]*>([^<]+)</{tag}>", part("docProps/core.xml")):
                plain[LABELS[name]] = unescape(found[1])
        if found := re.search(r"<Application>([^<]+)</Application>", part("docProps/app.xml")):
            plain[LABELS["program"]] = unescape(found[1])
        for name, text in re.findall(r'<property\b[^>]*\bname="([^"]+)"[^>]*>\s*<vt:lpw?str>([^<]*)</vt:lpw?str>', part("docProps/custom.xml")):
            plain[unescape(name)] = unescape(text)
    about, others = _told_apart(Properties(), plain, LABELS)
    return Held("XLSX workbook", about, others)


_KINDS: tuple[tuple[Callable[[bytes], bool], Callable[[bytes], Held]], ...] = (
    (lambda data: data.startswith(b"\x89PNG\r\n\x1a\n") or data.startswith(b"\xff\xd8\xff"), _picture),
    (lambda data: b"%PDF-" in data[:1024], _pdf),
    (lambda data: data.startswith(b"PK\x03\x04"), _workbook),
    (lambda data: b"<svg" in data[:4096], _svg),
)


def held_in(data: bytes) -> Held:
    """What a file of these bytes holds, its kind told by them, not by its name; ValueError for a kind not read, or one that is broken."""
    for is_kind, read in _KINDS:
        if is_kind(data):
            try:
                return read(data)
            except (OSError, SyntaxError, KeyError, zipfile.BadZipFile, Image.DecompressionBombError) as broken:
                raise ValueError(f"it can't be read ({broken})") from None
    raise ValueError("it is no PNG, JPG, PDF, SVG or XLSX; a CSV or a TSV holds its rows and nothing else")


def told(path: str, write: Callable[[str, bytes], str]) -> str:
    """What the file at ``path`` holds, in lines of text; ValueError, in words, for one that can't be read.

    The picture of its faint words, where it has any, is written by ``write``
    (``export.SavedFiles.write``: a name and the bytes, giving the name written).
    """
    name = os.path.basename(path)
    try:
        with open(path, "rb") as file:
            data = file.read()
    except OSError as missing:
        raise ValueError(f"{path}: {missing.strerror or missing}") from None
    try:
        held = held_in(data)
    except ValueError as unread:
        raise ValueError(f"{path}: {unread}") from None
    lines = [f"{name}: {'an' if held.kind[0] in 'SX' else 'a'} {held.kind}, {len(data):,} bytes"]
    said = [(label if name != "mark" else "Watermark, hidden in the properties", getattr(held.about, name)) for name, label in LABELS.items()]
    said += [(f"{label} (as the file has it)", text) for label, text in held.others.items()]
    properties = [f"  {label}: {text}" for label, text in said if text]
    lines += ["What it says about itself:", *properties] if properties else ["It says nothing about itself."]
    if held.unseen:
        lines.append(f"Watermark, drawn wholly transparent: {held.unseen}")
    for picture in held.pictures:
        faint = watermark.faint_words_in(picture)
        if faint is None:
            continue
        buffer = io.BytesIO()
        faint.shown.save(buffer, "PNG", compress_level=9)
        written = write(f"{os.path.splitext(path)[0]}_mark.png", buffer.getvalue())
        lines.append(f"Faint words in its dots: found. They are shown in {written}")
        break
    else:
        if held.pictures:
            lines.append("Faint words in its dots: none found.")
    return "\n".join(lines)
