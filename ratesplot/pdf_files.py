"""What a saved PDF needs beyond Matplotlib's (batch 55, 10.15): its properties, a page of a set size, words hidden in it, or a picture alone on it.

Matplotlib writes no XMP, its own name twice and the time in a wrong zone, and its page is the figure's. No library that
edits a PDF is among the program's, and none is needed: a PDF is changed by adding to its end (an incremental update, ISO
32000-1, 7.5.6), which is new copies of the objects that change, a table of where they are, and a trailer that names the
table before it. That works on a file with a plain table, as Matplotlib's and this module's own are; it is no editor of
any PDF.

``read_properties``, ``hidden_words`` and ``pictures_in`` read such a file again, for ``file_reader``; of another program's PDF they
find what is written plainly in it, and may miss what is packed.
"""

from __future__ import annotations

import io
import re
import struct
import zlib
from collections.abc import Iterator, Mapping

from PIL import Image

POINTS_PER_INCH = 72
MARGIN_PT = 36.0  # half an inch, on a page of a set size
# The type of the words hidden in a drawing, and its name on the page.
_HIDDEN_PT = 24.0
_HIDDEN_FONT = "RatesPlotWords"
_HELVETICA_MEAN_WIDTH = 0.6  # of its size, a little over its mean, to keep long words on the page


def text_string(text: str) -> bytes:
    """``text`` as a PDF writes one: in brackets where it is plain ASCII, else its UTF-16 in hexadecimal."""
    if text.isascii():
        return b"(" + re.sub(rb"([\\()])", rb"\\\1", text.encode("ascii")) + b")"
    return b"<" + ("\ufeff" + text).encode("utf-16-be").hex().upper().encode("ascii") + b">"


def _stream(entries: bytes, data: bytes) -> bytes:
    return b"<< " + entries + b" /Length %d >>\nstream\n" % len(data) + data + b"\nendstream"


class _File:
    """A PDF with a plain table of its objects, read for a few of them and added to."""

    def __init__(self, pdf: bytes) -> None:
        self.pdf = pdf
        self.table = int(re.findall(rb"startxref\s+(\d+)", pdf)[-1])
        trailer = pdf[pdf.index(b"trailer", self.table):]
        self.size = int(re.search(rb"/Size (\d+)", trailer)[1])
        self.root = int(re.search(rb"/Root (\d+) 0 R", trailer)[1])
        info = re.search(rb"/Info (\d+) 0 R", trailer)
        self.info = int(info[1]) if info else None
        self.places: dict[int, int] = {}
        for first, count, rows in re.findall(rb"(\d+) (\d+)\s*\n((?:\d{10} \d{5} [nf][ \r]?\r?\n)+)", pdf[self.table:pdf.index(b"trailer", self.table)]):
            for number, row in zip(range(int(first), int(first) + int(count)), rows.splitlines()):
                if row[17:18] == b"n":
                    self.places[number] = int(row[:10])
        self.changed: dict[int, bytes] = {}

    def read(self, number: int) -> bytes:
        """What object ``number``, a dictionary, holds."""
        if number in self.changed:
            return self.changed[number]
        start = self.pdf.index(b"obj", self.places[number]) + 3
        return self.pdf[start:self.pdf.index(b"endobj", start)].strip()

    def add(self, held: bytes) -> int:
        """A new object, by its number."""
        number, self.size = self.size, self.size + 1
        self.changed[number] = held
        return number

    def put_in(self, number: int, entries: bytes) -> None:
        """More entries in dictionary ``number``."""
        held = self.read(number)
        self.changed[number] = held[:held.rindex(b">>")].rstrip() + b" " + entries + b" >>"

    def page(self) -> int:
        """The number of its page, its only one."""
        return next(number for number in self.places if re.search(rb"/Type\s*/Page\b", self.read(number)))

    def written(self) -> bytes:
        """The file with what was changed or added at its end; as it was where nothing was."""
        if not self.changed:
            return self.pdf
        out = bytearray(self.pdf if self.pdf.endswith(b"\n") else self.pdf + b"\n")
        places = {}
        for number, held in sorted(self.changed.items()):
            places[number] = len(out)
            out += b"%d 0 obj\n" % number + held + b"\nendobj\n"
        table = len(out)
        out += b"xref\n"
        for number, place in places.items():
            out += b"%d 1\n%010d 00000 n \n" % (number, place)
        info = b"" if self.info is None else b" /Info %d 0 R" % self.info
        out += b"trailer\n<< /Size %d /Root %d 0 R%s /Prev %d >>\nstartxref\n%d\n%%%%EOF\n" % (self.size, self.root, info, self.table, table)
        return bytes(out)


def _fitted(width: float, height: float, page: tuple[float, float]) -> tuple[float, float, float, float, float]:
    """A drawing of ``width`` by ``height`` points on ``page`` (its short side, its long): the page's width and height, the scale, and where the corner goes."""
    across, up = page if height >= width else page[::-1]
    scale = min((across - 2 * MARGIN_PT) / width, (up - 2 * MARGIN_PT) / height)
    return across, up, scale, (across - width * scale) / 2, (up - height * scale) / 2


def finished(pdf: bytes, *, properties: Mapping[str, str], xmp: bytes, page: tuple[float, float] | None = None, words: str = "") -> bytes:
    """``pdf``, of one page, with what a saved file has beyond it.

    ``properties``: its Info dictionary's entries, written; ``xmp``: its
    packet, b"" for none. ``page``: the short and the long side of the page
    the chart is fitted on, in points, on its side for a wide one; None: the
    page as it is. ``words``: hidden on the page, drawn in PDF's invisible
    text (rendering mode 3), which a search finds.
    """
    file = _File(pdf)
    if properties:
        held = b"<< " + b" ".join(b"/%s %s" % (name.encode("ascii"), text_string(text)) for name, text in properties.items()) + b" >>"
        if file.info is None:
            file.info = file.add(held)
        else:
            file.changed[file.info] = held
    if xmp:
        file.put_in(file.root, b"/Metadata %d 0 R" % file.add(_stream(b"/Type /Metadata /Subtype /XML", xmp)))
    if page is not None or words:
        number = file.page()
        held = file.read(number)
        box = re.search(rb"/MediaBox\s*\[\s*0 0 ([\d.]+) ([\d.]+)\s*\]", held)
        contents = re.search(rb"/Contents (\d+ 0 R)", held)
        width, height = float(box[1]), float(box[2])
        parts = [contents[1]]
        if page is not None:
            width, height, scale, left, bottom = _fitted(width, height, page)
            before = file.add(_stream(b"", b"q %.6f 0 0 %.6f %.4f %.4f cm" % (scale, scale, left, bottom)))
            parts = [b"%d 0 R" % before, *parts, b"%d 0 R" % file.add(_stream(b"", b"Q"))]
            held = held.replace(box[0], b"/MediaBox [ 0 0 %.6g %.6g ]" % (width, height))
        if words:
            font = file.add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
            size = min(_HIDDEN_PT, (width - 2 * MARGIN_PT) / (_HELVETICA_MEAN_WIDTH * len(words)))
            shown = re.sub(rb"([\\()])", rb"\\\1", words.encode("cp1252", "replace"))
            # /ActualText: the words themselves, for a letter Helvetica hasn't.
            parts.append(b"%d 0 R" % file.add(_stream(b"", b"q /Span << /ActualText <%s> >> BDC\nBT /%s %.4g Tf 3 Tr %.4g %.4g Td (%s) Tj ET\nEMC Q" % (
                ("\ufeff" + words).encode("utf-16-be").hex().upper().encode("ascii"), _HIDDEN_FONT.encode("ascii"), size, MARGIN_PT, MARGIN_PT, shown))))
            _add_font(file, held, b"/%s %d 0 R" % (_HIDDEN_FONT.encode("ascii"), font))
        file.changed[number] = held.replace(contents[0], b"/Contents [ " + b" ".join(parts) + b" ]")
    return file.written()


def _add_font(file: _File, page: bytes, entry: bytes) -> None:
    """One more font among those of ``page``'s resources, an object of their own whose fonts are another."""
    resources = int(re.search(rb"/Resources (\d+) 0 R", page)[1])
    file.put_in(int(re.search(rb"/Font (\d+) 0 R", file.read(resources))[1]), entry)


def _chunks(png: bytes) -> Iterator[tuple[bytes, bytes]]:
    """A PNG's chunks: (its type, its data)."""
    place = 8
    while place < len(png):
        length = int.from_bytes(png[place:place + 4], "big")
        yield png[place + 4:place + 8], png[place + 8:place + 8 + length]
        place += 12 + length


def _packed(picture: Image.Image, compression: int) -> bytes:
    """A picture's dots packed as a PNG packs them, which a PDF's own unpacking reads (/Predictor 15): nothing is lost."""
    buffer = io.BytesIO()
    picture.save(buffer, "PNG", compress_level=compression)
    return b"".join(data for kind, data in _chunks(buffer.getvalue()) if kind == b"IDAT")


def _picture_object(picture: Image.Image, compression: int, more: bytes = b"") -> bytes:
    colours, space = (3, b"/DeviceRGB") if picture.mode == "RGB" else (1, b"/DeviceGray")
    return _stream(
        b"/Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace %s /BitsPerComponent 8 /Filter /FlateDecode "
        b"/DecodeParms << /Predictor 15 /Colors %d /BitsPerComponent 8 /Columns %d >>%s" % (picture.width, picture.height, space, colours, picture.width, more),
        _packed(picture, compression),
    )


def of_picture(picture: Image.Image, width: float, height: float, compression: int) -> bytes:
    """A PDF whose one page, ``width`` by ``height`` points, is ``picture`` (RGB, or RGBA with a ground that lets the page through)."""
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [ 3 0 R ] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 %.6g %.6g ] /Contents 4 0 R /Resources << /XObject << /Chart 5 0 R >> >> >>" % (width, height),
        _stream(b"", b"q %.6g 0 0 %.6g 0 0 cm /Chart Do Q" % (width, height)),
    ]
    if picture.mode == "RGBA":
        objects.append(_picture_object(picture.convert("RGB"), compression, b" /SMask 6 0 R"))
        objects.append(_picture_object(picture.getchannel("A"), compression))
    else:
        objects.append(_picture_object(picture, compression))
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    places = []
    for number, held in enumerate(objects, 1):
        places.append(len(out))
        out += b"%d 0 obj\n" % number + held + b"\nendobj\n"
    table = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1) + b"".join(b"%010d 00000 n \n" % place for place in places)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, table)
    return bytes(out)


# ---------------------------------------------------------------------------
# Reading one
# ---------------------------------------------------------------------------

_STRING = rb"\((?:\\.|[^\\()])*\)|<[0-9A-Fa-f\s]*>"
_ESCAPES = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}


def _text_of(string: bytes) -> str:
    """What a PDF's string says."""
    if string.startswith(b"<"):
        data = bytes.fromhex(re.sub(rb"\s", b"", string[1:-1]).decode("ascii"))
    else:
        data = re.sub(rb"\\(\d{1,3}|.)", lambda found: bytes([int(found[1], 8) & 255]) if found[1].isdigit() else _ESCAPES.get(found[1], found[1]),
                      string[1:-1], flags=re.S)
    return data[2:].decode("utf-16-be", "replace") if data.startswith(b"\xfe\xff") else data.decode("cp1252", "replace")


def read_properties(pdf: bytes) -> dict[str, str]:
    """The entries of a PDF's Info dictionary, by name, the newest where it was added to; none where it is packed away."""
    named = re.findall(rb"/Info (\d+) \d+ R", pdf)
    held = re.findall(rb"(?:^|[\r\n])%s \d+ obj\s*<<(.*?)endobj" % named[-1], pdf, re.S) if named else []
    if not held:
        return {}
    return {name.decode("latin-1"): _text_of(string) for name, string in re.findall(rb"/(\w+)\s*(%s)" % _STRING, held[-1], re.S)}


def hidden_words(pdf: bytes) -> str:
    """The words ``finished`` hid on the page, "" for none."""
    found = re.search(rb"/Span << /ActualText <([0-9A-F]+)> >> BDC\nBT /%s " % _HIDDEN_FONT.encode("ascii"), pdf)
    return _text_of(b"<" + found[1] + b">") if found else ""


def pictures_in(pdf: bytes) -> Iterator[Image.Image]:
    """The coloured pictures a PDF holds, those packed as this module packs one, or as a JPG."""
    for found in re.finditer(rb"<<((?:(?!endobj).)*?/Subtype\s*/Image\b(?:(?!endobj).)*?)>>\s*stream\r?\n", pdf, re.S):
        entries = found[1]
        length = re.search(rb"/Length (\d+)(?! \d+ R)", entries)
        data = pdf[found.end():found.end() + int(length[1]) if length else pdf.find(b"endstream", found.end())]
        try:
            if b"/DCTDecode" in entries:
                yield Image.open(io.BytesIO(data)).convert("RGB")
            elif b"/Predictor 15 /Colors 3" in entries:
                width, height = (int(re.search(rb"/%s (\d+)" % side, entries)[1]) for side in (b"Width", b"Height"))
                picture = Image.open(io.BytesIO(_as_png(width, height, data, 2))).convert("RGB")
                mask = re.search(rb"/SMask (\d+) 0 R", entries)
                held = re.search(rb"\n%s 0 obj\n<<.*?/Length (\d+) >>\nstream\n" % mask[1], pdf, re.S) if mask else None
                if held is not None:
                    picture.putalpha(Image.open(io.BytesIO(_as_png(width, height, pdf[held.end():held.end() + int(held[1])], 0))))
                yield picture
        except (OSError, SyntaxError, TypeError, ValueError):  # a picture of some other making
            continue


def _as_png(width: int, height: int, packed: bytes, colours: int) -> bytes:
    """The PNG whose packed dots these are, eight bits each: of red, green and blue (``colours`` 2, as a PNG numbers them), or of grey alone (0)."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, colours, 0, 0, 0)) + chunk(b"IDAT", packed) + chunk(b"IEND", b"")
