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

Before step 1 only the letters a reader of the printed page sees are kept, each once (painted_page):

* a letter that is never painted is dropped: text render mode 3 (invisible), outside the clipping area in force
  (the bounding box of each clipping path, and the box of each form XObject, intersected through q/Q and into forms),
  or filled in white with no stroke where nothing but the white page lies under it (no filled shape of another
  colour, no line stroked in another colour, no image, no shading painted there before);
* a letter whose centre lies outside the page's CropBox (with a margin of PAGE_MARGIN) is dropped; the box is turned
  by the page's /Rotate exactly as the letters are;
* a letter drawn again at the same place (a bold effect, a page number printed twice) is kept once: same text,
  font, size and direction within REPEAT_TOLERANCE and half its width of a letter already kept, in both directions
  (_once).

Sideways text (page_text): the letters kept are split by how far each is turned on the page (turn_of: the direction of
its baseline in its matrix, to the nearest quarter turn). The upright ones are read as above. Each set turned 90, 180
or 270 degrees is moved into its own reading frame, where its letters stand upright, read there by the same steps (all
its lines as body: the sheet's header and footer are upright), and its blocks follow the page's upright blocks, marked
with their rotation and boxed where they lie on the page. A landscape table printed sideways no longer reads backwards
("LAROTCELE TEH" for "HET ELECTORAL"), and a sideways margin label no longer mixes with the body's lines.

Pure: bytes in, records out. Known limits (kept visible, not hidden): words hyphenated at a line end stay
hyphenated; drop capitals on cover pages come out as separate fragments; scanned PDFs have no text and are refused;
a clipping path counts by its bounding box, so a letter inside the box of a curved clip but outside the curve is kept
(a filled shape counts by its box too, and a stroked line by the box of each segment, widened by half the line width);
a letter covered by a shape painted after it is kept; an OCR layer over a scan (render mode 3) would be dropped (none
is known in legislature 56); a mirrored letter is read with the upright ones (none is known); the rotation of a block
is not stored (TextBlock has no field for it); a repeated title of a sideways page is stored as body.
"""
from __future__ import annotations

import io
import math
import re
import statistics
from collections import Counter
from dataclasses import dataclass

EXTRACTOR_VERSION = "pdftext-0.4"  # 0.2: control characters are removed from the words; 0.3: only painted letters, once;
# 0.4: sideways text is read in its own direction
GUTTER_MIN = 8.0  # points
PAGE_MARGIN = 2.0  # points around the CropBox inside which a letter's centre still counts as on the page
REPEAT_TOLERANCE = 1.0  # points: the same letter drawn again within this distance (and half its width) is the same letter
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
    x0: float  # the block's box on the page (pdfplumber's coordinates: from the top left corner), turned text included
    top: float
    x1: float
    bottom: float
    rotation: int = 0  # degrees counter-clockwise the block's letters are turned on the page: 0, 90, 180 or 270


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


def _block(page_no, band, column, columns, role, para, turn=0, page_box=None) -> BlockRec:
    text = "\n".join(" ".join(w["text"] for w in line) for line in para)
    words = [w for line in para for w in line]
    box = min(w["x0"] for w in words), min(w["top"] for w in words), max(w["x1"] for w in words), max(w["bottom"] for w in words)
    if turn:
        box = _unturned(box, turn, page_box)
    return BlockRec(page_no, band, column, columns, "und", role, text, *(round(v, 1) for v in box), rotation=turn)


def _page_blocks(page_no, words, height, band=0, turn=0, page_box=None) -> list[BlockRec]:
    """The blocks of one set of a page's words, all read in the same direction. `height` is the height of the page:
    lines in its top and bottom margins are running text; None: the set has no header or footer, every line is body.
    `band` is the last band number already given on the page. For turned words (`turn` degrees counter-clockwise, read
    in their own frame) the boxes are turned back onto the page, `page_box`."""
    blocks: list[BlockRec] = []
    lines = _lines(words)
    margin = (lambda ln: False) if height is None else (lambda ln: ln[0]["top"] < 0.075 * height or ln[0]["top"] > 0.92 * height)
    running = [ln for ln in lines if margin(ln)]
    body = [ln for ln in lines if not margin(ln)]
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
                            blocks.append(_block(page_no, band, c, columns, "body", para, turn, page_box))
    for line in running:
        band += 1
        blocks.append(_block(page_no, band, 0, 1, "running", [line], turn, page_box))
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


_INVISIBLE = (3,)  # the text render mode that paints nothing. Mode 7 is kept: by the PDF standard its letters become the
# clipping path, and what is painted next shows through them. No mode-7 letter was found in the regression texts; the
# gradient headings of 56K1225001 are drawn twice and clipped, not in mode 7, and the clip and repeat rules take them
_FILL_ONLY = (0, 4)  # text render modes that fill the letters and do not stroke them
_WHITE = {"DeviceGray": 1, "CalGray": 1, "DeviceRGB": 3, "CalRGB": 3, "DeviceCMYK": 4, "ICCBased": None}


def _white(color, space) -> bool:
    """Whether a fill colour is white (paints like the empty page). Only device, calibrated and ICC colour spaces are
    judged: in any other (a separation, an index, a pattern) the colour is taken as ink."""
    values = color if isinstance(color, (tuple, list)) else (color,)
    name = getattr(space, "name", None)
    if name not in _WHITE or not values or not all(isinstance(v, (int, float)) for v in values):
        return False
    if _WHITE[name] not in (None, len(values)):
        return False
    if len(values) == 4:
        return all(v <= 0.001 for v in values)  # CMYK: no ink
    return len(values) in (1, 3) and all(v >= 0.999 for v in values)


def _box(points, m) -> tuple[float, float, float, float]:
    """Bounding box in device space of points in user space under the matrix m."""
    a, b, c, d, e, f = m
    xs = [a * x + c * y + e for x, y in points]
    ys = [b * x + d * y + f for x, y in points]
    return min(xs), min(ys), max(xs), max(ys)


def _meet(clip, box):
    """The clip that is in force once box clips too (None is the whole page; an empty result lets nothing through)."""
    if clip is None:
        return box
    return max(clip[0], box[0]), max(clip[1], box[1]), min(clip[2], box[2]), min(clip[3], box[3])


def _inside(box, x, y) -> bool:
    return box is None or (box[0] <= x <= box[2] and box[1] <= y <= box[3])


def _path_points(path):
    """The points of a pdfminer path (("m", x, y), ("l", x, y), ("c", x1, y1, x2, y2, x3, y3), ("h",), ...), control
    points included: their box contains the curve."""
    return [(seg[i], seg[i + 1]) for seg in path for i in range(1, len(seg) - 1, 2)]


def _segments(path):
    """The segments of a pdfminer path, each as its points (where it starts, its control points and where it ends);
    "h" closes back to the start of the subpath."""
    out, here, start = [], None, None
    for seg in path:
        points = [(seg[i], seg[i + 1]) for i in range(1, len(seg) - 1, 2)]
        if seg[0] == "m":
            here = start = points[-1]
        elif seg[0] == "h":
            if here is not None and start is not None:
                out.append([here, start])
            here = start
        elif points:
            if here is not None:
                out.append([here, *points])
            here = points[-1]
    return out


_PAINTING = None


def _painting():
    """The pdfminer interpreter and device that keep only painted letters (built once, on first use, so that the rest
    of the application does not load pdfminer)."""
    global _PAINTING
    if _PAINTING is not None:
        return _PAINTING
    from pdfminer.layout import LTChar
    from pdfminer.pdfinterp import LITERAL_FORM, PDFPageInterpreter
    from pdfminer.pdftypes import list_value, stream_value
    from pdfminer.psparser import literal_name
    from pdfminer.utils import MATRIX_IDENTITY, mult_matrix
    from pdfplumber.page import PDFPageAggregatorWithMarkedContent

    everywhere = (float("-inf"), float("-inf"), float("inf"), float("inf"))

    class Interpreter(PDFPageInterpreter):
        """pdfminer ignores clipping paths (its W and W* do nothing). This one keeps the clip in force as a box in device
        space: saved and restored with q and Q, narrowed by W, W* and the box of a form, and passed into forms."""

        def __init__(self, rsrcmgr, device, clip=None):
            super().__init__(rsrcmgr, device)
            self.inherited_clip = clip

        def dup(self):
            return self.__class__(self.rsrcmgr, self.device, self.clip)

        def init_state(self, ctm):
            super().init_state(ctm)
            self.clip = self.inherited_clip

        def get_current_state(self):
            return (*super().get_current_state(), self.clip)

        def set_current_state(self, state):
            super().set_current_state(state[:3])
            self.clip = state[3]

        def do_W(self):
            points = _path_points(self.curpath)
            if points:
                self.clip = _meet(self.clip, _box(points, self.ctm))

        def do_W_a(self):
            self.do_W()

        def do_Do(self, xobjid_arg):
            saved = self.clip
            spec = self.xobjmap.get(literal_name(xobjid_arg))
            if spec is not None:
                xobj = stream_value(spec)
                if xobj.get("Subtype") is LITERAL_FORM and "BBox" in xobj:
                    x0, y0, x1, y1 = (float(v) for v in list_value(xobj["BBox"]))
                    matrix = mult_matrix(list_value(xobj.get("Matrix", MATRIX_IDENTITY)), self.ctm)
                    self.clip = _meet(self.clip, _box([(x0, y0), (x1, y0), (x0, y1), (x1, y1)], matrix))
            try:
                super().do_Do(xobjid_arg)
            finally:
                self.clip = saved

        def do_sh(self, name):
            self.device.ground.append(self.clip or everywhere)  # a shading paints the whole clipping area

        def do_TJ(self, seq):
            self.device.clip = self.clip  # Tj, ' and " come here too
            super().do_TJ(seq)

    class Device(PDFPageAggregatorWithMarkedContent):
        """Drops each letter that is not painted as it is drawn; its advance is kept, so the letters after it stay in place."""

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.clip = None
            self.visible = None  # set by begin_page
            self.ground: list[tuple] = []  # boxes painted with something other than white, in drawing order
            self.dropped: Counter = Counter()

        def begin_page(self, page, ctm):
            super().begin_page(page, ctm)
            # The visible part of the page in the device space the letters are placed in: the CropBox within the
            # MediaBox, turned by the same matrix (pdfminer applies /Rotate there), with a margin of PAGE_MARGIN.
            (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1) = page.mediabox, page.cropbox
            x0, y0 = max(min(ax0, ax1), min(bx0, bx1)), max(min(ay0, ay1), min(by0, by1))
            x1, y1 = min(max(ax0, ax1), max(bx0, bx1)), min(max(ay0, ay1), max(by0, by1))
            if x0 > x1 or y0 > y1:  # the two boxes do not overlap: nothing of the page is shown
                self.visible = (0.0, 0.0, -1.0, -1.0)
                return
            vx0, vy0, vx1, vy1 = _box([(x0, y0), (x1, y0), (x0, y1), (x1, y1)], ctm)
            self.visible = (vx0 - PAGE_MARGIN, vy0 - PAGE_MARGIN, vx1 + PAGE_MARGIN, vy1 + PAGE_MARGIN)

        def paint_path(self, gstate, stroke, fill, evenodd, path):
            super().paint_path(gstate, stroke, fill, evenodd, path)
            points = _path_points(path)
            if fill and points and not _white(gstate.ncolor, gstate.ncs):
                self.ground.append(_box(points, self.ctm))
            if stroke and not _white(gstate.scolor, gstate.scs):
                # A stroke paints its lines, not what they enclose: one box per segment, widened by half the line width
                a, b, c, d, _, _ = self.ctm
                half = gstate.linewidth * max(math.hypot(a, b), math.hypot(c, d)) / 2
                for x0, y0, x1, y1 in (_box(seg, self.ctm) for seg in _segments(path)):
                    self.ground.append((x0 - half, y0 - half, x1 + half, y1 + half))

        def render_image(self, name, stream):
            super().render_image(name, stream)
            self.ground.append(self.cur_item.bbox)  # the figure the image fills; what it shows there is not known

        def render_string(self, textstate, seq, ncs, graphicstate):
            objs = self.cur_item._objs
            start = len(objs)
            super().render_string(textstate, seq, ncs, graphicstate)
            mode = textstate.render
            white = mode in _FILL_ONLY and _white(graphicstate.ncolor, graphicstate.ncs)
            kept = []
            for obj in objs[start:]:
                if isinstance(obj, LTChar):
                    x, y = (obj.x0 + obj.x1) / 2, (obj.y0 + obj.y1) / 2
                    reason = ("not-painted" if mode in _INVISIBLE else "clipped" if not _inside(self.clip, x, y)
                              else "same-as-background" if white and not any(_inside(g, x, y) for g in self.ground)
                              else "off-page" if not _inside(self.visible, x, y) else "")
                    if reason:
                        self.dropped[reason] += 1
                        continue
                kept.append(obj)
            objs[start:] = kept

    _PAINTING = Interpreter, Device
    return _PAINTING


def painted_page(pdf, page):
    """The page as a reader of the print sees it: (a pdfplumber page holding only the letters painted on the page,
    each once; the count of the letters left out, by reason: not-painted, clipped, same-as-background, off-page,
    repeated)."""
    interpreter_class, device_class = _painting()
    device = device_class(pdf.rsrcmgr, pageno=page.page_number, laparams=pdf.laparams)
    interpreter_class(pdf.rsrcmgr, device).process_page(page.page_obj)
    # pdfplumber reads the chars of a page from its cached layout (Page.layout keeps it in `_layout`; pdfplumber
    # 0.11.11 is pinned in uv.lock and the tests of PDF-1 fail if that changes).
    page._layout = device.get_result()
    dropped = device.dropped
    dropped.setdefault("off-page", 0)  # always reported, as "repeated" is
    once = _once(page.chars)
    dropped["repeated"] = len(page.chars) - len(once)
    keep = {id(c) for c in once}
    return page.filter(lambda obj: obj["object_type"] != "char" or id(obj) in keep), dropped


def _once(chars: list[dict]) -> list[dict]:
    """The chars without the ones drawn again: same text, font, size and direction, within REPEAT_TOLERANCE (and half
    the letter's width) of a char already kept in both x0 and top. Each char is measured against the chars kept, never through a chain of others:
    pdfplumber's dedupe_chars clusters top and x0 transitively, so in a rotated table, where every letter of a line
    has the same x0, it merged letters several points apart (56K1243001 p.171: 11 letters PDFium gives)."""
    step = REPEAT_TOLERANCE
    kept: list[dict] = []
    grid: dict[tuple, list[dict]] = {}
    for c in chars:
        key = (c["text"], c["fontname"], round(c["size"], 3), c["upright"])
        gx, gy = int(c["x0"] // step), int(c["top"] // step)
        # In type of about 4 pt two narrow letters ("ll") stand less than 1 pt apart: never nearer than half a letter.
        near = min(step, (c["x1"] - c["x0"]) / 2 if c["upright"] else (c["bottom"] - c["top"]) / 2)
        if any(abs(o["x0"] - c["x0"]) <= near and abs(o["top"] - c["top"]) <= near
               for dx in (-1, 0, 1) for dy in (-1, 0, 1) for o in grid.get((key, gx + dx, gy + dy), ())):
            continue
        grid.setdefault((key, gx, gy), []).append(c)
        kept.append(c)
    return kept


def turn_of(char: dict) -> int:
    """How far a letter is turned on the page, in degrees counter-clockwise: the direction of its baseline in its matrix
    (the text matrix times the current transformation matrix, so a turn made either way counts, and a page's /Rotate
    too, as the letter is seen), to the nearest quarter turn. 90 reads from the bottom of the page to the top. An italic
    font slants its letters through the matrix and stays at 0. A mirrored letter (a matrix with a negative
    determinant) is no turn of upright text: it is given 0 and read with the upright letters, as before pdftext-0.4."""
    a, b, c, d, _, _ = char["matrix"]
    if a * d - b * c < 0:
        return 0
    return round(math.degrees(math.atan2(b, a)) / 90) % 4 * 90


def _turned(box, turn, page_box):
    """A box (x0, top, x1, bottom) on the page, in the reading frame of letters turned `turn` degrees counter-clockwise:
    the page turned back by `turn`, so that those letters stand upright and read from left to right, line under line.
    The frame's own corner is (0, 0)."""
    px0, pt0, px1, pt1 = page_box
    x0, top, x1, bottom = box
    if turn == 90:  # the frame's top is the page's left edge, its left the page's bottom
        return pt1 - bottom, x0 - px0, pt1 - top, x1 - px0
    if turn == 180:
        return px1 - x1, pt1 - bottom, px1 - x0, pt1 - top
    if turn == 270:  # the frame's top is the page's right edge, its left the page's top
        return top - pt0, px1 - x1, bottom - pt0, px1 - x0
    raise ValueError(f"not a quarter turn: {turn}")


def _unturned(box, turn, page_box):
    """The inverse of _turned: a box in the reading frame, back on the page."""
    px0, pt0, px1, pt1 = page_box
    x0, top, x1, bottom = box
    if turn == 90:
        return px0 + top, pt1 - x1, px0 + bottom, pt1 - x0
    if turn == 180:
        return px1 - x1, pt1 - bottom, px1 - x0, pt1 - top
    if turn == 270:
        return px1 - bottom, pt0 + x0, px1 - top, pt0 + x1
    raise ValueError(f"not a quarter turn: {turn}")


def _words(chars) -> list[dict]:
    from pdfplumber.utils import extract_words

    words = []
    for w in extract_words(chars, x_tolerance=2, y_tolerance=3):
        w["text"] = _CONTROL.sub("", w["text"])  # a font may map a glyph to NUL, which PostgreSQL text refuses
        if w["text"].strip():
            words.append(w)
    return words


def page_text(page_no, chars, page_box) -> list[BlockRec]:
    """The blocks of one page from its painted chars. The chars are split by how far they are turned (turn_of). The
    upright ones are read as they always were. Each turned set is read in its own frame (_turned), where its letters
    stand upright, through the same line, band, column and paragraph steps, all as body (header and footer are the
    upright ones); its blocks are marked with their rotation, keep their box on the page, and follow the page's upright
    blocks (header and footer included), the bands numbered on.
    So a turned margin label or table no longer mixes with the upright lines, and its words no longer read backwards."""
    sets: dict[int, list[dict]] = {}
    for c in chars:
        sets.setdefault(turn_of(c), []).append(c)
    px0, pt0, px1, pt1 = page_box
    blocks = _page_blocks(page_no, _words(sets.pop(0, [])), pt1 - pt0)
    for turn in sorted(sets):
        frame = [{**c, "x0": x0, "top": top, "x1": x1, "bottom": bottom, "doctop": top, "upright": True}
                 for c in sets[turn] for x0, top, x1, bottom in [_turned((c["x0"], c["top"], c["x1"], c["bottom"]), turn, page_box)]]
        # No header or footer: those of the printed sheet are upright. The frame's margins are the sheet's sides, where
        # a landscape table runs to within 30 pt of the edge (56K0530004: 36 table rows there were taken as running).
        blocks += _page_blocks(page_no, _words(frame), None, max((b.band for b in blocks), default=0), turn, page_box)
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
                seen, _ = painted_page(pdf, page)
                blocks.extend(page_text(i, seen.chars, tuple(float(v) for v in page.bbox)))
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
