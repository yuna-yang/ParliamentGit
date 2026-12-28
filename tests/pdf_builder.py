"""Builds a small real PDF (standard Helvetica, no embedded font) from positioned lines, for tests."""


def _esc(text: str) -> bytes:
    return text.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def show(x, y, text) -> bytes:
    """Operators that show one line at (x, y from the top), in its own text object."""
    return b"BT /F1 10 Tf 1 0 0 1 %s %s Tm (%s) Tj ET\n" % (_num(x), _num(842 - y), _esc(text))


def sized(x, y, text, size) -> bytes:
    """Operators that show one line at (x, y from the top) in its own text object, in `size` pt type."""
    return b"BT /F1 %s Tf 1 0 0 1 %s %s Tm (%s) Tj ET\n" % (_num(size), _num(x), _num(842 - y), _esc(text))


_TURNS = {90: (0, 1, -1, 0), 180: (-1, 0, 0, -1), 270: (0, -1, 1, 0)}  # text matrices turned counter-clockwise


def turned(turn, fx, fy, text, via="Tm") -> bytes:
    """Operators that show one line turned `turn` degrees counter-clockwise (90: it reads from the bottom of the page
    to the top), placed in its reading frame: the page turned so that the line is upright, with fx along the line from
    the frame's left edge and fy its baseline from the frame's top edge (A4). via "Tm" turns the text matrix, "cm" the
    current transformation matrix (as landscape tables are usually drawn)."""
    a, b, c, d = _TURNS[turn]
    x, y = {90: (fy, fx), 180: (595 - fx, fy), 270: (595 - fy, 842 - fx)}[turn]
    if via == "Tm":
        return b"BT /F1 10 Tf %d %d %d %d %s %s Tm (%s) Tj ET\n" % (a, b, c, d, _num(x), _num(y), _esc(text))
    return b"q %d %d %d %d %s %s cm BT /F1 10 Tf 1 0 0 1 0 0 Tm (%s) Tj ET Q\n" % (a, b, c, d, _num(x), _num(y), _esc(text))


def declared(value, *items, tag="Span") -> bytes:
    """A marked-content sequence around the items (each as pdf() takes them) that declares their text. value: the text
    (written as UTF-16BE with its mark), bytes (the PDF token of the value as given), or a name "/MC0" of a property
    list the resources hold (pdf(properties=...))."""
    if isinstance(value, str) and value.startswith("/"):
        props = value.encode()
    else:
        props = b"<</ActualText %s>>" % (value if isinstance(value, bytes) else text_string(value))
    inner = b"".join(item if isinstance(item, bytes) else show(*item) for item in items)
    return b"/%s %s BDC\n" % (tag.encode(), props) + inner + b"EMC\n"


def text_string(text: str) -> bytes:
    """A PDF text string: UTF-16BE with its byte order mark, written in hexadecimal."""
    return b"<FEFF%s>" % text.encode("utf-16-be").hex().upper().encode()


def _num(value) -> bytes:
    return (b"%d" % value) if float(value).is_integer() else (b"%.3f" % value)


def pdf(pages, bookmarks=(), keywords="", cropbox=None, forms=None, rotate=None, properties=None) -> bytes:
    """pages: list of pages; a page is a list of items, each (x, y_from_top, text) or raw content-stream operators as
    bytes, drawn in that order. A4, 10 pt type. The text state (render mode, colour) set by raw operators carries on.
    bookmarks: (title, page index from 0) for the file's outline; keywords: the Keywords entry of its properties;
    cropbox: (x0, y0, x1, y1) in PDF units for every page; forms: {name: (bbox, operators)}: form XObjects a page can
    draw with b"/name Do"; rotate: the /Rotate of every page (degrees clockwise, a multiple of 90); properties:
    {name: property list dictionary as bytes} in the /Properties of every page's and form's resources."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", None,
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    xobjects = []
    named = " ".join(f"/{name} {value.decode('latin-1')}" for name, value in (properties or {}).items())
    named = f" /Properties << {named} >>" if named else ""
    for name, (bbox, ops) in (forms or {}).items():
        head = b"<< /Type /XObject /Subtype /Form /BBox [%s] /Resources << /Font << /F1 3 0 R >>%s >> /Length %d >>\nstream\n" % (
            " ".join(str(v) for v in bbox).encode(), named.encode("latin-1"), len(ops))
        objects.append(head + ops + b"\nendstream")
        xobjects.append(f"/{name} {len(objects)} 0 R")
    resources = "<< /Font << /F1 3 0 R >>" + (f" /XObject << {' '.join(xobjects)} >>" if xobjects else "") + named + " >>"
    crop = f" /CropBox [{' '.join(str(v) for v in cropbox)}]" if cropbox else ""
    crop += f" /Rotate {rotate}" if rotate is not None else ""
    kids = []
    for items in pages:
        stream = b"".join(item if isinstance(item, bytes) else show(*item) for item in items)
        content_no = len(objects) + 1
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842]{crop} /Resources {resources} /Contents {content_no} 0 R >>")
        kids.append(f"{len(objects)} 0 R")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    if bookmarks:
        root = len(objects) + 1
        for n, (title, index) in enumerate(bookmarks):
            item = f"<< /Title ({title}) /Parent {root} 0 R /Dest [{kids[index]} /Fit]"
            item += f" /Prev {root + n} 0 R" if n else ""
            item += f" /Next {root + n + 2} 0 R" if n < len(bookmarks) - 1 else ""
            objects.append(item + " >>")
        objects.insert(root - 1, f"<< /Type /Outlines /First {root + 1} 0 R /Last {root + len(bookmarks)} 0 R /Count {len(bookmarks)} >>")
        objects[0] = f"<< /Type /Catalog /Pages 2 0 R /Outlines {root} 0 R >>"
    info = ""
    if keywords:
        objects.append(f"<< /Keywords ({keywords}) >>")
        info = f" /Info {len(objects)} 0 R"
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + (obj if isinstance(obj, bytes) else obj.encode("latin-1")) + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R%s >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, info.encode(), xref)
    return bytes(out)


def width(text, size=10) -> float:
    """The printed width of a text in the builder's font (Helvetica, pdfminer's own metrics), in points."""
    from pdfminer.fontmetrics import FONT_METRICS

    widths = FONT_METRICS["Helvetica"][1]
    return sum(widths.get(ch, 556) for ch in text) * size / 1000


def words_at(x, y, words, space=None):
    """Items for the words of one line, each shown on its own: the first at x, then one space (or `space` points)
    between them."""
    items = []
    for word in words:
        items.append((x, y, word))
        x += width(word) + (width(" ") if space is None else space)
    return items


def justified(x0, x1, y, text):
    """Items for one justified line: its words spread so that the first starts at x0 and the last ends at x1."""
    words = text.split()
    if len(words) == 1:
        return [(x0, y, words[0])]
    space = (x1 - x0 - sum(width(w) for w in words)) / (len(words) - 1)
    return words_at(x0, y, words, space)


def two_columns(left, right, top=120, pitch=13, gap_after=()):
    """Lines for a French (left) / Dutch (right) page; gap_after = indexes after which a paragraph gap follows."""
    lines, y = [], top
    for i in range(max(len(left), len(right))):
        if i < len(left) and left[i]:
            lines.append((50, y, left[i]))
        if i < len(right) and right[i]:
            lines.append((308, y, right[i]))
        y += pitch * (3 if i in gap_after else 1)
    return lines
