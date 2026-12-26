"""Text of a Chamber PDF as positioned blocks: page -> band -> column -> paragraph.

Chamber documents print French, Dutch and sometimes German side by side, and mix those columns with centred and
full-width lines. Reading order is rebuilt from word positions (pdfplumber), never from fixed page halves:

1. words -> lines (same baseline); top and bottom margins are "running" text (page headers and footers);
2. lines -> bands, cut where the vertical gap is clearly larger than the line pitch;
3. inside a band, a gutter is a vertical strip at least GUTTER_MIN wide that (almost) no line crosses; lines that do
   cross it are full-width lines and split the band;
4. each column of a band is split into paragraphs on its own vertical gaps;
5. the language of a block comes from function words; where one column position of a page is clearly one language,
   every block at that position takes it; a block that still cannot be told stays "und".

Pure: bytes in, records out. Known limits (kept visible, not hidden): words hyphenated at a line end stay
hyphenated; drop capitals on cover pages come out as separate fragments; scanned PDFs have no text and are refused.
"""
from __future__ import annotations

import io
import re
import statistics
from dataclasses import dataclass

EXTRACTOR_VERSION = "pdftext-0.2"  # 0.2: control characters are removed from the words
GUTTER_MIN = 8.0  # points
MAX_PAGES = 600
LANGUAGES = ("fr", "nl", "de")

_STOP = {
    "fr": set("le la les des du de un une et est sont que qui dans pour par sur au aux ce cette ces il elle ne pas se sa son leur leurs avec ou à en d l été être a ont".split()),
    "nl": set("de het een en van is zijn dat die in voor door op aan met te niet wordt worden om tot bij als ook of naar hun dit deze er uit over heeft hebben".split()),
    "de": set("der die das und ist sind den dem des ein eine einer eines mit für von zu nicht auf wird werden durch bei als auch oder nach ihrer ihre im zur zum".split()),
}
_TOKEN = re.compile(r"[^\W\d_]+", re.UNICODE)
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")  # the characters XML 1.0 cannot hold


class PdfTextError(ValueError):
    """The PDF cannot be read as text (damaged, encrypted, scanned, or too long)."""


@dataclass
class BlockRec:
    page: int
    band: int
    column: int
    columns: int  # number of columns in this band
    language: str  # fr | nl | de | und
    role: str  # body | running
    text: str  # lines joined with "\n", as extracted
    x0: float
    top: float
    x1: float
    bottom: float


def detect_language(text: str) -> str:
    tokens = [t.casefold() for t in _TOKEN.findall(text.replace("\u2019", " ").replace("'", " "))]
    scores = {lang: sum(1 for t in tokens if t in words) for lang, words in _STOP.items()}
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    (best, n1), (_, n2) = ranked[0], ranked[1]
    return best if n1 >= 2 and n1 >= 1.5 * n2 and n1 > n2 else "und"


def flow(text: str) -> str:
    """Block text on one line. A line-end hyphen is kept and the next line joined without a space."""
    out = ""
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        out = line if not out else (out + line if out.endswith("-") else out + " " + line)
    return out


def lines_of(text: str, part: str) -> str:
    """The stored lines of a part of a block. `text` is the block as stored, `part` a stretch of it on one line (what
    is left of flow(text) after a formula or a closing line was cut off). The answer keeps the block's line ends
    inside that stretch, so that flow(answer) == part; when the stretch cannot be placed with certainty (it stands
    in the block more than once, or not at all) the answer is `part` itself, on one line."""
    whole = flow(text)
    start = whole.find(part)
    if not part or start < 0 or whole.find(part, start + 1) >= 0:
        return part
    end, position, previous, rows = start + len(part), 0, "", []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        if previous:
            position += 0 if previous.endswith("-") else 1  # flow joins the lines with a space, or with nothing after a hyphen
        first, last = max(start, position), min(end, position + len(line))
        if first < last:
            rows.append(line[first - position:last - position])
        position += len(line)
        previous = line
    lines = "\n".join(rows)
    return lines if flow(lines) == part else part


def _lines(words) -> list[list[dict]]:
    words = sorted(words, key=lambda w: (w["top"], w["x0"]))
    lines: list[list[dict]] = []
    for w in words:
        if lines and abs(w["top"] - lines[-1][0]["top"]) <= 3.5:
            lines[-1].append(w)
        else:
            lines.append([w])
    return [sorted(line, key=lambda w: w["x0"]) for line in lines]


def _gutters(lines, tolerate: float) -> tuple[list[tuple[float, float]], list[int]]:
    """Gutters of a band and the indexes of lines that cross one (full-width lines)."""
    lo = min(w["x0"] for line in lines for w in line)
    hi = max(w["x1"] for line in lines for w in line)
    width = int(hi - lo) + 2
    if width < 4 * GUTTER_MIN:
        return [], []
    cover = [0] * width
    spans = []
    for line in lines:
        seen = set()
        for i, w in enumerate(line):
            a, b = int(w["x0"] - lo), int(w["x1"] - lo)
            # a normal word space belongs to the text run: bridge gaps narrower than the gutter minimum
            if i and w["x0"] - line[i - 1]["x1"] < GUTTER_MIN:
                a = int(line[i - 1]["x1"] - lo)
            seen.update(range(a, min(b, width - 1) + 1))
        spans.append(seen)
        for x in seen:
            cover[x] += 1
    allowed = int(tolerate * len(lines))
    gutters, start = [], None
    for x in range(width):
        free = cover[x] <= allowed
        if free and start is None:
            start = x
        if not free and start is not None:
            if x - start >= GUTTER_MIN:
                gutters.append((lo + start, lo + x))
            start = None
    crossing = [i for i, seen in enumerate(spans) if any(any(int(a - lo) < x < int(b - lo) for x in seen) for a, b in gutters)]
    return gutters, crossing


def _split_columns(line, gutters):
    cells = [[] for _ in range(len(gutters) + 1)]
    for w in line:
        mid = (w["x0"] + w["x1"]) / 2
        cells[sum(1 for a, b in gutters if mid >= b or mid > (a + b) / 2)].append(w)
    return cells


def _band_cells(lines):
    """Yield (columns, [lines per column]) for a band, splitting out full-width lines recursively."""
    gutters, crossing = _gutters(lines, tolerate=0.0)
    if not gutters and len(lines) >= 4:
        gutters, crossing = _gutters(lines, tolerate=0.25)
        if gutters and crossing:
            start = 0
            for i in crossing + [len(lines)]:
                if lines[start:i]:
                    yield from _band_cells(lines[start:i])
                if i < len(lines):
                    yield 1, [[lines[i]]]
                start = i + 1
            return
        if crossing:
            gutters = []
    if not gutters:
        yield 1, [lines]
        return
    columns = [[] for _ in range(len(gutters) + 1)]
    for line in lines:
        for c, cell in enumerate(_split_columns(line, gutters)):
            if cell:
                columns[c].append(cell)
    yield len(columns), columns


def _paragraphs(col_lines, pitch):
    para = [col_lines[0]]
    for prev, line in zip(col_lines, col_lines[1:]):
        if line[0]["top"] - prev[0]["top"] > 1.45 * pitch:
            yield para
            para = []
        para.append(line)
    yield para


def _block(page_no, band, column, columns, role, para) -> BlockRec:
    text = "\n".join(" ".join(w["text"] for w in line) for line in para)
    words = [w for line in para for w in line]
    return BlockRec(page_no, band, column, columns, "und", role, text,
                    round(min(w["x0"] for w in words), 1), round(min(w["top"] for w in words), 1),
                    round(max(w["x1"] for w in words), 1), round(max(w["bottom"] for w in words), 1))


def _page_blocks(page_no, words, height) -> list[BlockRec]:
    blocks: list[BlockRec] = []
    lines = _lines(words)
    running = [ln for ln in lines if ln[0]["top"] < 0.075 * height or ln[0]["top"] > 0.92 * height]
    body = [ln for ln in lines if not (ln[0]["top"] < 0.075 * height or ln[0]["top"] > 0.92 * height)]
    band = 0
    if body:
        gaps = [b[0]["top"] - a[0]["top"] for a, b in zip(body, body[1:])]
        small = [g for g in gaps if 4 < g < 30]
        pitch = statistics.median(small) if small else 13.0
        bands, cur = [], [body[0]]
        for gap, line in zip(gaps, body[1:]):
            if gap > 1.45 * pitch:
                bands.append(cur)
                cur = []
            cur.append(line)
        bands.append(cur)
        for band_lines in bands:
            for columns, cols in _band_cells(band_lines):
                band += 1
                for c, col_lines in enumerate(cols):
                    if col_lines:
                        for para in _paragraphs(col_lines, pitch):
                            blocks.append(_block(page_no, band, c, columns, "body", para))
    for line in running:
        band += 1
        blocks.append(_block(page_no, band, 0, 1, "running", [line]))
    # Language. A single short block is easy to misread ("N° 1 de M. Van Quickenborne" scores as Dutch), so the
    # column decides: when the confidently read text of one column position is at least 80 % one language, every
    # block at that position takes it. Otherwise each block keeps its own reading, or "und".
    body_blocks = [b for b in blocks if b.role == "body"]
    for b in body_blocks:
        b.language = detect_language(b.text)
    groups: dict[tuple[int, int], list[BlockRec]] = {}
    for b in body_blocks:
        if b.columns > 1:
            groups.setdefault((b.columns, b.column), []).append(b)
    for members in groups.values():
        weight: dict[str, int] = {}
        for b in members:
            if b.language != "und":
                weight[b.language] = weight.get(b.language, 0) + len(b.text)
        total = sum(weight.values())
        if total >= 40:
            lang, top = max(weight.items(), key=lambda kv: kv[1])
            if top >= 0.8 * total:
                for b in members:
                    b.language = lang
    return blocks


def extract_blocks(raw: bytes) -> tuple[int, list[BlockRec]]:
    """Return (page count, blocks). Raises PdfTextError when the PDF has no usable text."""
    import pdfplumber  # imported here so the rest of the application does not load it

    try:
        with pdfplumber.open(io.BytesIO(raw)) as pdf:
            pages = pdf.pages
            if len(pages) > MAX_PAGES:
                raise PdfTextError(f"PDF has {len(pages)} pages; the limit is {MAX_PAGES}")
            blocks: list[BlockRec] = []
            for i, page in enumerate(pages, start=1):
                words = []
                for w in page.extract_words(x_tolerance=2, y_tolerance=3):
                    w["text"] = _CONTROL.sub("", w["text"])  # a font may map a glyph to NUL, which PostgreSQL text refuses
                    if w["text"].strip():
                        words.append(w)
                blocks.extend(_page_blocks(i, words, float(page.height)))
                page.flush_cache()
            count = len(pages)
    except PdfTextError:
        raise
    except Exception as exc:  # pdfminer raises many unrelated types on damaged files
        raise PdfTextError(f"cannot read PDF: {type(exc).__name__}: {exc}") from exc
    if count == 0:
        raise PdfTextError("PDF has no pages")
    if sum(len(b.text) for b in blocks if b.role == "body") < 20:
        raise PdfTextError("PDF has no text layer (scanned document?); OCR is not supported")
    return count, blocks
