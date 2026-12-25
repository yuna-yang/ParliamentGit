"""Builds a small real PDF (standard Helvetica, no embedded font) from positioned lines, for tests."""


def _esc(text: str) -> bytes:
    return text.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def pdf(pages, bookmarks=(), keywords="") -> bytes:
    """pages: list of pages; a page is a list of (x, y_from_top, text). A4, 10 pt type.
    bookmarks: (title, page index from 0) for the file's outline; keywords: the Keywords entry of its properties."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", None,
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    kids = []
    for lines in pages:
        stream = b"BT /F1 10 Tf\n" + b"".join(
            b"1 0 0 1 %d %d Tm (%s) Tj\n" % (x, 842 - y, _esc(t)) for x, y, t in lines) + b"ET"
        content_no = len(objects) + 1
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {content_no} 0 R >>")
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
