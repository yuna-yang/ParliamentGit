"""The text of a PDF read a second time with another reader, and compared with the stored text.

The stored text is made by legislation.pdftext with pdfplumber (which reads the file with pdfminer.six). The second
reader is PDFium, through pypdfium2: another program by other authors, so an error of one in reading the file is
unlikely in the other. Both read the same stored file: this checks the reader, never the source.

What the second reading gives (read_document): the letters PDFium's own data shows to be painted, each once, in
PDFium's order, with PDFium's line ends. Decided per character of PDFium's text page, by its text object.
Spaces, and the spaces and line ends PDFium adds, are kept as they are: a space leaves no ink to judge, and a heading
must keep its spaces. Of the other characters:

* render mode 3 (invisible): left out ("invisible");
* type set smaller than TINY (the font size times every matrix in force), with a box as small: left out ("tiny");
* the centre of its box outside the page's crop box: left out ("off-page");
* a letter that is not seen on the page: its text object is hidden, together with every other text object in the same
  box, and the page is drawn again; the letter is seen when the page changes over at least SEEN of the height and of
  the width of its box, otherwise it is left out ("not-painted"). This one test holds for a clip of any shape, white
  or blue letters on the same ground, letters without opacity and a letter under a shape painted later. An image hides
  no letter, since what it shows is not known: a letter without a change under a later image is asked without it.
  Asked only of a doubtful text object: clipped, near white, not opaque, or with a shape in its box that is painted
  after it, is an image, a shading or a form, or has nearly its colour. PDFium names one text object for a letter that
  is drawn more than once at one place, perhaps the one that is not seen: a letter without a change is asked again
  together with the text objects on the same line in the same size that reach over it and of which PDFium gives no
  letter there. A letter in render mode 7 (it only adds to the clip, and what is painted next shows through it) is
  kept: PDFium gives that clip to the shape painted next, so hiding the letter changes no pixel;
* a letter drawn again: the same character as a letter already kept, as large, whose box overlaps it by at least 80 %
  of the smaller box or whose centre lies within NEAR of its type size, and with it a letter beside it in its text
  object (unless it stands alone there): the copy drawn later is left out ("repeated"), so a page drawn twice on the
  same spot is given once, and a letter that two crossing texts have in common twice (56K1606001 p.17). (PDFium itself
  already gives a letter once that is drawn again at once for a bold effect.) The letters PDFium gives for one glyph
  (a ligature: "ﬀ" as "f" and "f", with one box) are never copies of each other;
* a glyph PDFium marks as having no Unicode value (a font with no table of characters): not a letter, counted as
  coded. PDFium would give its glyph number as a letter ("Z/ĨŽƌŵ" for "RIA-form");
* a glyph number that falls on a right-to-left letter (bidirectional class R or AL), in a font for which PDFium gives
  no Unicode value for some other glyph of the file: coded too. PDFium's right-to-left handling loses its mark for such
  a character (56K1328001: a bullet, glyph 1658, given as U+067A) and for the neutral ones of the same run. The file is
  scanned for the fonts without values only when a page holds such a letter, which text in the three languages of the
  Chamber does not. A right-to-left character of a font that is
  not embedded is given by PDFium only when a font of the machine has a shape for it, so there the reading depends on
  the machine. Limits: a real right-to-left letter of a font that lacks other values is left out (the row then
  disagrees where the stored text holds it); a glyph number whose font shows no other one in the whole file is still
  taken for a letter; and so is a neutral glyph number of the same run that PDFium writes as a letter, a modifier letter
  or figures ("R" for glyph 174, "1/2" for glyph 189; 46 of the glyph numbers 1 to 2999 beside glyph 1658): nothing
  tells it from a real letter of such a font. It can only count a letter too many, towards a disagreement; none was
  found in a document;
* a letter of an embedded font whose table of characters is false: more of the kinds of space it prints in the file have
  a box with a width and a height, so they draw something, than have none (a space that draws nothing has a box without
  height). Such a table was made for other glyphs (56K1626001 pp. 96-102), and every character of the font counts as coded. A
  private-use character is no letter or digit and counts in neither text;
* a character in an area the stored text marks as not text (a block of kind "not-text": the first way's passage whose
  font gives no letters), in the body or in a page margin, in any language, is left out, and counted.

PDFium writes U+0002 for a hyphen at a line end and no line end after it ("supplémen\x02Nr. 7 van ..."): it is written
as a line end. Where PDFium's boxes show letters of different characters on one spot (two texts drawn over each other:
their boxes overlap by at least LAYER of the smaller box) the spot is given, so that the lines there can be counted
apart; a letter and the two glyphs just before it in PDFium's order are no spot (an italic "ij" or "lij" set tight),
nor are the letters of one ligature. Letters that do not read across the page as the stored blocks give it (text set
sideways: the stored lines of its block lie side by side) give no spot, only a count (sideways_spots), so the lines there
count apart. None of this is a rule of the first way: no layout rule of legislation.pdftext is
used or copied.

Two things are compared (compare_page), page by page, on letters and digits alone (case, spaces, hyphens and
punctuation are left out: the readers differ in where they put a space and in whether they join a word hyphenated at a
line end):

* which characters each reader gives: a character only one of them gives is text one of them lost or made up;
* whether every stored line of the body stands as one run in the second reader's text of the page. A line that does
  not is a line the first reader put together otherwise than the file holds it: two columns read as one line, the
  cells of a table row, or text read backwards (a stored line whose mirror image is in the second text is counted as
  such). A stored table row that holds its cells apart by a tab is looked up cell by cell, each cell its own run, as
  PDFium gives the cells in the file's order. A line that does not stand as one run and whose box lies over a spot of
  overlapping letters is counted apart, as
  layered: there neither reader can give the text a person sees. Header and footer are compared on their characters
  only.

Not compared: the order of the lines and blocks of a page. Each stored line is looked for anywhere in the second
reader's text of its page, so a page whose lines or columns are stored in another order than they are read in still
agrees. The two readers order a page differently by design (the first rebuilds the order from the positions of the
words, band by band and column by column; the second follows the order of the file), so their orders cannot be set
side by side without a rule of their own.

A stored line marks letters missing where a font gives none with U+FFFD; texts stored before pdftext-0.8 hold the font
codes "(cid:12)" instead. Neither is a letter: both are left out of the stored letters, and a stored line that holds one
is counted as coded.

Pure apart from read_document: strings in, counts out.
"""
from __future__ import annotations

import ctypes
import hashlib
import math
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from dataclasses import dataclass, field, replace

from .pdfrows import Page, cuts, spaces, stands, turned

READER = "pdfium-text-0.3-dev3"
MIN_LINE = 8  # letters and digits; a shorter line (a number, a name) can stand anywhere on a page by chance
LIGHT = 192  # a paint colour whose every channel is at least this is near white: such letters are rendered to decide
# share of the smaller box two letters of one character overlap by to be one letter drawn twice: the copies measured
# overlap by 0.97 to 1, the second text layer of 56K1821001 p. 157 (drawn 1.3 to 2 pt off) by 0.53 to 0.73
SAME_SPOT = 0.8
TINY = 1.0  # points: the type size under which nothing is printed text; the box counts too (PDFium gives the glyph's own), for a Type 3 font has a scale of its own
SIGN = "\ufffc"  # stands in the text for a sign whose glyph has no shape and for which the file declares no text
SIGN_LINE = 200  # characters on each side of such a sign that are looked at for them
SIGN_CONTEXT = 8  # letters on each side of such a sign, on its line, that say where the stored text holds it
PAPER = 250  # of 255: a line at least this light in every channel is not seen on paper
RULE = 4.0  # points: the least length of a drawn line that can part two cells
MOST_SEGMENTS = 5000  # of a path; one with more is a drawing
AHEAD, BESIDE = 2.0, 0.75  # of the type size: how far such a sign may lie from the text drawn before it, along its line and across it
NEAR = 0.1  # of the type size: a letter drawn again lies no further from the first (a narrow "i" overlaps it by less than SAME_SPOT)
COPY = 1.0  # points: text objects whose boxes differ by at most this on every side are one text drawn more than once
LIGHT_STEP = 64  # of 255: a letter on a shape whose colour is nearer than this in every channel is rendered to decide
APART = 2.0  # points between text objects that are hidden together
SEEN = 0.5  # share of a letter's height and of its width over which the page changes without it
FINE = 4  # dots per point of the second drawing: a hairline leaves nothing at one dot per point
MOST_PIXELS = 24_000_000  # of a drawing of a page: a page that is larger at one dot per point is not drawn, and all its letters count as seen
MOST_DRAWINGS = 200  # of one page: letters that would need more of them count as seen
BOUNDLESS = (-1e6, -1e6, 1e6, 1e6)
# share of the smaller box two letters of different characters, at least three glyphs apart in PDFium's order, overlap
# by to be drawn over each other: no such pair overlaps at all on every page of 44 documents of agree and tolerance rows;
# the page number drawn half over the footer of 56K0659001 p. 32 overlaps by 0.13 to 0.19, the two layers of 56K1821001
# p. 169 by up to 1
LAYER = 0.1
# a baseline that the page's /Rotate turns to within this many degrees of the page's width reads across the page as the
# stored blocks give it: their lines lie one under the other, so a line's share of its block's height is its place.
# Upright, upside-down and turned pages measure 0; text set sideways 90
ACROSS = 1.0
FLAT = 0.05  # points: a box as high or as wide as this at most is that of a glyph that draws nothing
CODED = "(cid:"  # what pdfminer writes for a glyph whose font has no table of characters (texts stored before pdftext-0.8)
UNREAD = "\ufffd"  # in a stored line: letters are missing here, the font gives none
_CODE = re.compile(r"\(cid:\d+\)")
_LINE_ENDS = re.compile(r"[\r\n\x02]+")
_HYPHEN_MARK = 0x02  # PDFium's character for a hyphen at a line end

Box = tuple  # (x0, top, x1, bottom): points, as stored blocks give boxes (x from the left, top from the top of the page as turned)


class SecondReadError(ValueError):
    """The second reader cannot open the file, or cannot read one of its pages."""


def letters(text: str) -> str:
    """The letters and digits of a text, compatibility forms folded ("ﬁ" is "fi"), without case."""
    return "".join(ch for ch in unicodedata.normalize("NFKC", text).casefold() if ch.isalnum())


def stored_letters(line: str) -> str:
    """The letters and digits of a stored line, the first way's font codes "(cid:N)" left out."""
    return letters(_CODE.sub("", line))


def lines(text: str) -> list[str]:
    """The lines of a text of the second reader: a line ends at CR, LF and PDFium's hyphen mark U+0002."""
    return [line for line in _LINE_ENDS.split(text) if line]


@dataclass(frozen=True)
class PageReading:
    text: str  # the painted letters PDFium gives, in its order and with its line ends; coded glyphs and not-text areas left out
    left_out: dict = field(default_factory=dict)  # characters left out as not painted or drawn twice, by reason
    coded: int = 0  # glyphs PDFium marks as having no Unicode value
    in_not_text: int = 0  # painted characters in an area the stored text marks as not text
    readable_in_not_text: int = 0  # ... of them letters or digits with a Unicode value
    characters: int = 0  # painted characters given (not generated by PDFium), coded and not-text left out
    spots: tuple = ()  # boxes (as stored blocks) where letters of different characters are drawn on one spot
    sideways_spots: int = 0  # ... such pairs of letters that do not read across the page as stored: no spot is given for them
    with_areas: str = ""  # the text with the readable letters of the not-text areas in their places
    rows: dict = field(default_factory=dict)  # by quarter turn (crosscheck.pdfrows): the words with their boxes, those letters included, and the drawn upright lines
    readable: tuple = ()  # (character, box as stored blocks give boxes) of each counted by readable_in_not_text


def _overlap(a, b) -> float:
    """The share of the smaller of two boxes (x0, y0, x1, y1) that the other covers; 0 for a box without area."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    smaller = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return w * h / smaller if w > 0 and h > 0 and smaller > 0 else 0.0


def _centre_in(box, x, y) -> bool:
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def _address(obj) -> int:
    return ctypes.cast(obj, ctypes.c_void_p).value


def _times(m, n):
    """The matrix that applies m first and n after it, each as (a, b, c, d, e, f)."""
    a, b, c, d, e, f = m
    p, q, r, s, t, u = n
    return a * p + b * r, a * q + b * s, c * p + d * r, c * q + d * s, e * p + f * r + t, e * q + f * s + u


def _moved(box, m):
    a, b, c, d, e, f = m
    xs = [a * x + c * y + e for x in (box[0], box[2]) for y in (box[1], box[3])]
    ys = [b * x + d * y + f for x in (box[0], box[2]) for y in (box[1], box[3])]
    return min(xs), min(ys), max(xs), max(ys)


def _meet(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


@dataclass
class _Text:
    """A text object as PDFium gives it."""
    obj: object
    box: Box  # in PDF page space
    mode: int
    doubtful: bool  # whether something may keep it from being seen
    under: tuple  # the images drawn over its box after it
    text: str
    line: tuple  # its type size and direction (as a matrix, in page space) and how far its baseline lies from the origin
    copies: list = field(default_factory=list)  # other text objects with the same text in the same box


class _Objects:
    """Everything drawn on a page, forms opened, in drawing order: which text objects may not be seen."""

    def __init__(self, page, textpage):
        import pypdfium2.raw as raw

        self.raw, self.textpage, self.texts = raw, textpage, {}
        self.silent: list[tuple] = []  # (the text object before it, its box, the text declared for it) of each sign without a shape
        self.rules: list[Box] = []  # each upright or level line and edge that is drawn, as a box without width or height
        shapes: list[tuple] = []  # (order, box, colour or None) of what is not text
        texts: list[tuple] = []  # (order, colours, _Text)
        order = 0
        stack = [(raw.FPDFPage_GetObject(page, i), (1, 0, 0, 1, 0, 0), False) for i in reversed(range(raw.FPDFPage_CountObjects(page)))]
        numbers = [ctypes.c_float() for _ in range(4)]
        while stack:
            obj, matrix, clipped = stack.pop()
            kind, order = raw.FPDFPageObj_GetType(obj), order + 1
            if kind == raw.FPDF_PAGEOBJ_FORM:
                own = raw.FS_MATRIX()
                if not raw.FPDFPageObj_GetMatrix(obj, own):
                    raise SecondReadError("PDFium gives no matrix for a form")
                inner = _times((own.a, own.b, own.c, own.d, own.e, own.f), matrix)
                # what holds for the form as a whole (its opacity, a blend) is not told of the objects in it
                within = clipped or self._clipped(obj) or bool(raw.FPDFPageObj_HasTransparency(obj))
                stack += [(raw.FPDFFormObj_GetObject(obj, i), inner, within) for i in reversed(range(raw.FPDFFormObj_CountObjects(obj)))]
                continue
            if not raw.FPDFPageObj_GetBounds(obj, *numbers):
                continue  # nothing drawn
            box = _moved(tuple(n.value for n in numbers), matrix)
            if not all(map(math.isfinite, box)):  # numbers beyond what a page can hold: it may lie anywhere
                box = BOUNDLESS
            if kind == raw.FPDF_PAGEOBJ_TEXT:
                mode = raw.FPDFTextObj_GetTextRenderMode(obj)
                colours = [self._colour(obj, stroke) for stroke, modes in ((False, (0, 2, 4, 6)), (True, (1, 2, 5, 6))) if mode in modes]
                doubtful = clipped or self._clipped(obj) or any(min(c[:3]) >= LIGHT or c[3] < 255 for c in colours)
                texts.append((order, colours, _Text(obj, box, mode, doubtful, (), self._string(obj), self._line(obj, matrix))))
            else:
                filled = None
                if kind == raw.FPDF_PAGEOBJ_PATH:
                    fill, stroke = ctypes.c_int(), ctypes.c_int()
                    raw.FPDFPath_GetDrawMode(obj, fill, stroke)
                    if not fill.value and not stroke.value:
                        continue
                    filled = self._colour(obj, not fill.value)
                    edges = self._colour(obj, True) if stroke.value else filled  # a white cell with a black outline
                    if any(c[3] and min(c[:3]) < PAPER for c in (filled, edges)):
                        self.rules += self._ruled(obj, matrix)
                shapes.append((order, box, filled, obj if kind == raw.FPDF_PAGEOBJ_IMAGE else None))
        self._judge(shapes, texts)

    def _ruled(self, obj, matrix) -> list[Box]:
        """The upright and level lines and edges of a path."""
        count, own = self.raw.FPDFPath_CountSegments(obj), self.raw.FS_MATRIX()
        if count > MOST_SEGMENTS or not self.raw.FPDFPageObj_GetMatrix(obj, own):
            return []  # a drawing, no table
        m = _times((own.a, own.b, own.c, own.d, own.e, own.f), matrix)
        x, y, found, start, before = ctypes.c_float(), ctypes.c_float(), [], None, None
        for i in range(count):
            segment = self.raw.FPDFPath_GetPathSegment(obj, i)
            if not self.raw.FPDFPathSegment_GetPoint(segment, x, y):
                raise SecondReadError("PDFium gives no point for a piece of a path")
            point = m[0] * x.value + m[2] * y.value + m[4], m[1] * x.value + m[3] * y.value + m[5]
            kind, ends = self.raw.FPDFPathSegment_GetType(segment), []
            if kind == self.raw.FPDF_SEGMENT_MOVETO:
                start = point
            elif kind == self.raw.FPDF_SEGMENT_LINETO:
                ends.append((before, point))
            if self.raw.FPDFPathSegment_GetClose(segment):
                ends.append((point, start))
            for a, b in ends:
                wide, high = (abs(a[k] - b[k]) for k in (0, 1)) if a and b else (0, 0)
                if min(wide, high) <= 1 and max(wide, high) >= RULE:
                    found.append((min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))
            before = point
        return found

    def _spans(self, obj) -> dict[int, str]:
        """The text the file declares for the spans of marked content (/ActualText) a text object lies in, by span."""
        size, data, found = ctypes.c_ulong(), (ctypes.c_ubyte * 64)(), {}
        for n in range(self.raw.FPDFPageObj_CountMarks(obj)):
            mark = self.raw.FPDFPageObj_GetMark(obj, n)
            if self.raw.FPDFPageObjMark_GetParamBlobValue(mark, b"ActualText", data, len(data), size) and size.value <= len(data):
                value = bytes(data)[:size.value]
                code = "utf-16-be" if value.startswith(b"\xfe\xff") else "utf-8" if value.startswith(b"\xef\xbb\xbf") else "latin-1"
                found[ctypes.cast(mark, ctypes.c_void_p).value] = value.decode(code, "replace").lstrip("\ufeff\xfe\xff")
        return found

    def _signs(self, texts) -> None:
        """The signs without a shape, each beside the text object drawn before it. A declared text is taken for one sign
        alone: not where its span also holds letters that are drawn, nor a second time."""
        before, signs = None, []
        for _, _, text in texts:
            if text.text:
                before = text
            elif before is not None and text.mode != 3 and (text.box[0] == text.box[2] or text.box[1] == text.box[3]):
                size, (a, b) = math.hypot(*before.line[2:4]), before.line[:2]
                along, across = (AHEAD * size, BESIDE * size) if abs(a) >= abs(b) else (BESIDE * size, AHEAD * size)
                x, y = (text.box[0] + text.box[2]) / 2, (text.box[1] + text.box[3]) / 2
                if before.box[0] - along <= x <= before.box[2] + along and before.box[1] - across <= y <= before.box[3] + across:
                    signs.append((before, text))
        used = {span for _, _, text in texts if text.text for span in self._spans(text.obj)} if signs else set()
        for before, text in signs:
            spans = self._spans(text.obj)
            declared = next((value for span, value in spans.items() if span not in used), SIGN if not spans else "")
            used.update(spans)
            self.silent.append((before, text.box, declared))

    def _line(self, obj, matrix) -> tuple:
        own, size = self.raw.FS_MATRIX(), ctypes.c_float()
        if not self.raw.FPDFPageObj_GetMatrix(obj, own) or not self.raw.FPDFTextObj_GetFontSize(obj, size):
            raise SecondReadError("PDFium gives no matrix or no type size for a text object")
        a, b, c, d, e, f = _times((own.a, own.b, own.c, own.d, own.e, own.f), matrix)
        return a * size.value, b * size.value, c * size.value, d * size.value, (a * f - b * e) / (math.hypot(a, b) or 1)

    def _string(self, obj) -> str:
        size = self.raw.FPDFTextObj_GetText(obj, self.textpage, None, 0)  # bytes, UTF-16LE with a closing NUL
        data = (ctypes.c_ushort * (size // 2 + 1))()
        self.raw.FPDFTextObj_GetText(obj, self.textpage, data, size)
        return bytes(data)[:max(size - 2, 0)].decode("utf-16-le", "replace")

    def _colour(self, obj, stroke) -> tuple:
        r, g, b, a = (ctypes.c_uint() for _ in range(4))
        if not (self.raw.FPDFPageObj_GetStrokeColor if stroke else self.raw.FPDFPageObj_GetFillColor)(obj, r, g, b, a):
            raise SecondReadError("PDFium gives no colour for an object")
        return r.value, g.value, b.value, a.value

    def _clipped(self, obj) -> bool:
        """Whether an object is clipped (PDFium keeps a clip on an object only where it cuts it)."""
        clip = self.raw.FPDFPageObj_GetClipPath(obj)
        return bool(clip) and self.raw.FPDFClipPath_CountPaths(clip) > 0

    def _judge(self, shapes, texts) -> None:
        cells: dict[tuple, list] = {}
        large = []
        for shape in shapes:
            x0, y0, x1, y1 = (int(v // 64) for v in shape[1])
            if (x1 - x0 + 1) * (y1 - y0 + 1) > 64:
                large.append(shape)
                continue
            for cx in range(x0, x1 + 1):
                for cy in range(y0, y1 + 1):
                    cells.setdefault((cx, cy), []).append(shape)
        same: dict[tuple, list] = {}
        self._signs(texts)
        for order, colours, text in texts:
            self.texts[_address(text.obj)] = text
            if text.mode == 3:
                continue
            x0, y0, x1, y1 = text.box
            key = round(x0), round(y0)
            near = [other for dx in (-1, 0, 1) for dy in (-1, 0, 1) for other in same.get((key[0] + dx, key[1] + dy), ())
                    if _same_text(other.text, text.text) and all(abs(a - b) <= COPY for a, b in zip(other.box, text.box))]
            for other in near:
                other.copies.append(text)
                text.copies.append(other)
            same.setdefault(key, []).append(text)
            around = {s[0]: s for cx in range(int(x0 // 64), int(x1 // 64) + 1) for cy in range(int(y0 // 64), int(y1 // 64) + 1) for s in cells.get((cx, cy), ())}
            around = [shape for shape in [*around.values(), *large] if _meet(shape[1], text.box)]
            text.under = tuple(image for at, _, _, image in around if image is not None and at > order)
            text.doubtful = text.doubtful or any(at > order or colour is None or any(max(abs(p - q) for p, q in zip(colour[:3], ink[:3])) < LIGHT_STEP for ink in colours)
                                                 for at, _, colour, _ in around)

    def of(self, obj) -> _Text:
        text = self.texts.get(_address(obj))
        if text is None:
            raise SecondReadError("PDFium names a text object that is not on the page")
        return text


def _same_text(a: str, b: str) -> bool:
    """Whether two text objects in one box may be one text drawn twice. PDFium leaves the letters of a text object
    that repeats one just before it out of its text page: such an object has no letters of its own."""
    a, b = a.strip(), b.strip()
    return not a or not b or a == b


def _font_name(obj) -> bytes:
    """The name of the font of a text object, the tag of a subset included."""
    import pypdfium2.raw as raw

    font = raw.FPDFTextObj_GetFont(obj)
    size = raw.FPDFFont_GetBaseFontName(font, None, 0) if font else 0
    if not size:
        raise SecondReadError("PDFium gives no font name for a text object")
    name = ctypes.create_string_buffer(size)
    raw.FPDFFont_GetBaseFontName(font, name, size)
    return name.value


class _SpacesThatDraw:
    """The embedded fonts whose spaces leave ink, gathered page after page (see the module's text)."""

    def __init__(self):
        self.seen: dict[tuple, tuple[set, set]] = {}  # font -> (the space characters that draw nothing, those that draw)

    def add(self, font, code, box) -> None:
        if font is not None and unicodedata.category(chr(code)) == "Zs":
            self.seen.setdefault(font, (set(), set()))[box[2] - box[0] > FLAT and box[3] - box[1] > FLAT].add(code)

    def fonts(self) -> frozenset:
        return frozenset(font for font, (empty, drawn) in self.seen.items() if len(drawn) > len(empty))


class _Fonts:
    """What tells the fonts of a file apart: the name and the font program (two fonts can have one name). None for a font
    that is not embedded, whose shapes are not the file's. Made for one page, whose objects keep their addresses."""

    def __init__(self):
        self.known: dict[int, tuple | None] = {}

    def of(self, obj):
        import pypdfium2.raw as raw

        font = raw.FPDFTextObj_GetFont(obj)
        address = ctypes.cast(font, ctypes.c_void_p).value
        if address not in self.known:
            size, key = ctypes.c_size_t(), None
            if raw.FPDFFont_GetIsEmbedded(font) == 1 and raw.FPDFFont_GetFontData(font, None, 0, size) and size.value:
                data = (ctypes.c_uint8 * size.value)()
                if not raw.FPDFFont_GetFontData(font, data, size.value, size):
                    raise SecondReadError("PDFium gives no data for an embedded font")
                key = _font_name(obj), hashlib.sha256(bytes(data)).digest()
            self.known[address] = key
        return self.known[address]


def _right_to_left(code: int) -> bool:
    """Whether the character reads right to left, so that PDFium takes it into its right-to-left handling."""
    return unicodedata.bidirectional(chr(code)) in ("R", "AL")


class _UnmappedFonts:
    """The names of the fonts for which PDFium gives no Unicode value for some character of the file. Asked only about a
    right-to-left character (see the module's text): the file is read for it once at most, and for ordinary text never."""

    def __init__(self, pdf):
        self.pdf, self.names = pdf, None

    def __contains__(self, name: bytes) -> bool:
        if self.names is None:
            self.names = set()
            for index in range(len(self.pdf)):
                self._add(index)
        return name in self.names

    def _add(self, index: int) -> None:
        import pypdfium2.raw as raw

        page = self.pdf[index]
        try:
            textpage = page.get_textpage()
            try:
                for i in range(raw.FPDFText_CountChars(textpage)):
                    if raw.FPDFText_HasUnicodeMapError(textpage, i) == 1:
                        obj = raw.FPDFText_GetTextObject(textpage, i)
                        if obj:
                            self.names.add(_font_name(obj))
            finally:
                textpage.close()
        finally:
            page.close()


class _Given:
    """The room that the letters and spaces PDFium gives of each text object take on the page: each as wide as it moves
    the pen and as high as the font, and with the gap before it where PDFium adds a space of its own there."""

    def __init__(self):
        self.boxes: dict[int, list[Box]] = {}
        self.end: dict[int, int] = {}  # the place of its last character in PDFium's text page
        self.last: tuple | None = None  # (address of the text object, its last letter's index and room)

    def add(self, obj, textpage, index) -> None:
        import pypdfium2.raw as raw

        rect, address = raw.FS_RECTF(), _address(obj)
        if not raw.FPDFText_GetLooseCharBox(textpage, index, rect):
            raise SecondReadError("PDFium gives no box for a character")
        box = room = rect.left, rect.bottom, rect.right, rect.top
        if self.last is not None and self.last[0] == address and self.last[1] < index - 1:
            before = self.last[2]
            room = min(box[0], before[0]), min(box[1], before[1]), max(box[2], before[2]), max(box[3], before[3])
        self.boxes.setdefault(address, []).append(room)
        self.last = address, index, box
        self.end[address] = index


class _Seen:
    """Whether letters are seen: their text object, together with its copies, is hidden and the page drawn again; a
    letter is seen when the page changes over at least SEEN of the height and of the width of its box (what a
    neighbour or a descender under the edge of a cover leaves there is less). Objects that lie apart are hidden
    together, objects near each other one after the other. Drawn first at a dot per point; the letters not seen there
    again at FINE dots, and then together with the text objects that PDFium gives no letter of at that place: it
    names one text object for a letter that is drawn more than once, and that may be the one that is not seen."""

    def __init__(self, page, objects, given):
        self.page, self.objects, self.given, self.drawings = page, objects, given, 0

    def _draw(self, scale) -> tuple[bytes, int, tuple[int, int]]:
        bitmap = self.page.render(scale=scale, rev_byteorder=False, prefer_bgrx=False)
        try:
            return bytes(bitmap.buffer), bitmap.stride, (bitmap.width, bitmap.height)
        finally:
            bitmap.close()

    def _pixels(self, box, size) -> tuple[int, int, int, int]:
        """The device rectangle of a box in page space."""
        import pypdfium2.raw as raw

        xs, ys, dx, dy = [], [], ctypes.c_int(), ctypes.c_int()
        for x, y in ((box[0], box[1]), (box[2], box[3])):
            raw.FPDF_PageToDevice(self.page, 0, 0, *size, 0, x, y, dx, dy)
            xs.append(dx.value)
            ys.append(dy.value)
        return max(min(xs), 0), max(min(ys), 0), min(max(xs) + 1, size[0]), min(max(ys) + 1, size[1])

    def _hide(self, texts, hidden) -> None:
        import pypdfium2.raw as raw

        for text in texts:
            for one in (text, *text.copies):
                if not raw.FPDFTextObj_SetTextRenderMode(one.obj, 3 if hidden else max(one.mode, 0)):
                    raise SecondReadError("PDFium cannot hide a text object to render the page without it")

    def _repeats(self, box, text) -> list:
        """The text objects on the same line in the same size that reach over the middle of a letter and of which PDFium
        gives neither a letter nor a space there."""
        x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        return [other for address, other in self.objects.texts.items()
                if other.obj is not text.obj and other.mode != 3 and _centre_in(other.box, x, y)
                and all(abs(a - b) <= COPY for a, b in zip(other.line, text.line))
                and not any(_centre_in(letter, x, y) for letter in self.given.boxes.get(address, ()))]

    def unseen(self, letters: list[tuple]) -> set[int]:
        """letters: (number, box, _Text). The numbers of those that are not seen."""
        for scale in (1, FINE):
            if not letters:
                break
            if scale == FINE:
                together: dict[frozenset, _Text] = {}
                again = []
                for number, box, text in letters:
                    also = text.copies + [other for other in self._repeats(box, text) if other not in text.copies]
                    key = frozenset(_address(one.obj) for one in (text, *also))
                    if key not in together:
                        around = [one.box for one in (text, *also)]
                        together[key] = replace(text, copies=also, box=(min(b[0] for b in around), min(b[1] for b in around),
                                                                        max(b[2] for b in around), max(b[3] for b in around)))
                    again.append((number, box, together[key]))
                letters = again
            letters = self._unchanged(letters, scale)
        # An image may show the letters it covers (a program that removed transparency drew them again as an image), and
        # what it shows is not known: it hides no letter. Asked again without the images over the text object.
        under: dict[tuple, list] = {}
        for entry in letters:
            under.setdefault(tuple(map(_address, entry[2].under)), []).append(entry)
        letters = under.pop((), [])
        for covered in under.values():
            images = covered[0][2].under
            self._switch(images, False)
            letters += self._unchanged(covered, FINE)
            self._switch(images, True)
        return {number for number, _, _ in letters}

    def _switch(self, images, on) -> None:
        import pypdfium2.raw as raw

        for image in images:
            if not raw.FPDFPageObj_SetIsActive(image, on):
                raise SecondReadError("PDFium cannot leave an image out to render the page without it")

    def _unchanged(self, letters, scale) -> list[tuple]:
        """Those of the letters whose box does not change when their text objects are hidden."""
        size = self.page.get_size()
        most = math.sqrt(MOST_PIXELS / max(size[0] * size[1], 1))
        if most < 1:
            return []
        scale = min(scale, most)
        before, stride, pixels = self._draw(scale)
        left = []
        for group in _apart({id(t): t for _, _, t in letters}.values()):
            if self.drawings >= MOST_DRAWINGS:
                break
            self.drawings += 1
            self._hide(group.values(), True)
            after, _, _ = self._draw(scale)
            self._hide(group.values(), False)
            left += [entry for entry in letters if id(entry[2]) in group
                     and not _changed((before, after), stride, self._pixels(entry[1], pixels))]
        return left


def _apart(texts) -> list[dict]:
    """Text objects in groups whose boxes lie at least APART points from each other."""
    groups: list[tuple[dict, dict]] = []
    for text in texts:
        x0, y0, x1, y1 = text.box[0] - APART, text.box[1] - APART, text.box[2] + APART, text.box[3] + APART
        cells = [(cx, cy) for cx in range(int(x0 // 64), int(x1 // 64) + 1) for cy in range(int(y0 // 64), int(y1 // 64) + 1)]
        for members, taken in groups:
            if not any(_meet((x0, y0, x1, y1), other) for cell in cells for other in taken.get(cell, ())):
                break
        else:
            members, taken = {}, {}
            groups.append((members, taken))
        members[id(text)] = text
        for cell in cells:
            taken.setdefault(cell, []).append(text.box)
    return [members for members, _ in groups]


def _changed(images, stride, rect) -> bool:
    """Whether two drawings of a page differ over at least SEEN of the height and of the width of a rectangle."""
    (a, b), (x0, y0, x1, y1) = images, rect
    if x1 <= x0 or y1 <= y0:
        return False
    rows, left, right = [], x1, x0
    for y in range(y0, y1):
        at = y * stride
        one, two = a[at + 3 * x0:at + 3 * x1], b[at + 3 * x0:at + 3 * x1]
        if one != two:
            rows.append(y)
            across = [x for x in range(x1 - x0) if one[3 * x:3 * x + 3] != two[3 * x:3 * x + 3]]
            left, right = min(left, x0 + across[0]), max(right, x0 + across[-1] + 1)
    return bool(rows) and rows[-1] + 1 - rows[0] >= SEEN * (y1 - y0) and right - left >= SEEN * (x1 - x0)


def _turned(x, y, frame):
    """A point of PDF page space where stored blocks place it: x from the left, top from the top of the page as the
    first way turns it by /Rotate. Measured on pdfplumber's output (tests: four turns, three MediaBoxes); with a MediaBox
    that does not start at 0 0 pdfplumber shifts by its origin as written here."""
    (x0, y0, x1, y1), rotation = frame
    width, height = x1 - x0, y1 - y0
    return {0: (x, height - y), 90: (y, x - 2 * x0), 180: (width + 2 * x0 - x, y - 2 * y0), 270: (height + 2 * y0 - y, width - x)}[rotation]


def _unturned(sx, top, frame):
    """The inverse of _turned: a point as stored blocks place it, in PDF page space."""
    (x0, y0, x1, y1), rotation = frame
    width, height = x1 - x0, y1 - y0
    return {0: (sx, height - top), 90: (top + 2 * x0, sx), 180: (width + 2 * x0 - sx, top + 2 * y0), 270: (width - top, height + 2 * y0 - sx)}[rotation]


def _to_page(box, frame):
    """A box as stored blocks give it (x0, top, x1, bottom) in PDF page space (x0, y0, x1, y1)."""
    (ax, ay), (bx, by) = _unturned(box[0], box[1], frame), _unturned(box[2], box[3], frame)
    return min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)


def _to_stored(box, frame):
    """A box of PDF page space (x0, y0, x1, y1) as stored blocks give boxes (x0, top, x1, bottom)."""
    (ax, ay), (bx, by) = _turned(box[0], box[1], frame), _turned(box[2], box[3], frame)
    return round(min(ax, bx), 1), round(min(ay, by), 1), round(max(ax, bx), 1), round(max(ay, by), 1)


def _read_page(pdf, index, areas, unmapped_fonts, spaces=None, false_fonts=frozenset()) -> PageReading:
    """spaces: a _SpacesThatDraw to which the spaces of this page are added; false_fonts: the fonts found by it."""
    import pypdfium2.raw as raw

    page = pdf[index]
    try:
        frame = (page.get_mediabox(), page.get_rotation())  # what places a box of PDFium where stored blocks place it
        crop = page.get_cropbox()
        areas = [_to_page(area, frame) for area in areas or ()]
        textpage = page.get_textpage()
        try:
            objects, chars, given, fonts = _Objects(page, textpage), [], _Given(), _Fonts()
            places: dict[int, int] = {}  # how many characters stand in chars after each one of the text page
            left_out: Counter = Counter()
            corners = [ctypes.c_double() for _ in range(4)]
            glyphs, previous, matrix = 0, None, raw.FS_MATRIX()
            for i in range(raw.FPDFText_CountChars(textpage)):
                places[i - 1] = len(chars)
                code = raw.FPDFText_GetUnicode(textpage, i)
                obj = raw.FPDFText_GetTextObject(textpage, i)
                if spaces is not None and obj and chr(code).isspace() and not raw.FPDFText_IsGenerated(textpage, i):
                    if raw.FPDFText_GetCharBox(textpage, i, *corners):
                        spaces.add(fonts.of(obj), code, (corners[0].value, corners[2].value, corners[1].value, corners[3].value))
                if obj:
                    given.add(obj, textpage, i)
                if not obj or chr(code).isspace():  # a space or a line end PDFium adds, or a space: no ink to judge, kept as it is
                    chars.append([code, None, None, False, None, False, None])
                    continue
                shown = objects.of(obj)
                raw.FPDFText_GetCharBox(textpage, i, *corners)
                box = (corners[0].value, corners[2].value, corners[1].value, corners[3].value)  # left, bottom, right, top
                x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                if shown.mode == 3:
                    left_out["invisible"] += 1
                elif math.hypot(*shown.line[2:4]) < TINY and max(box[2] - box[0], box[3] - box[1]) < 2 * TINY:
                    left_out["tiny"] += 1
                elif not _centre_in(crop, x, y):
                    left_out["off-page"] += 1
                else:
                    # One glyph PDFium gives as several letters (a ligature: "ﬀ" as "f" and "f") has their letters next to each
                    # other with exactly the same box: they share a glyph number, and are never copies or a spot of each other.
                    glyph = glyphs if previous == (i - 1, box) else glyphs + 1
                    glyphs, previous = glyph, (i, box)
                    unmapped = raw.FPDFText_HasUnicodeMapError(textpage, i) == 1 or (_right_to_left(code) and _font_name(obj) in unmapped_fonts)
                    unmapped = unmapped or bool(false_fonts) and fonts.of(obj) in false_fonts
                    chars.append([code, box, shown if shown.doubtful and shown.mode != 7 else None, unmapped, glyph,
                                  _angle(textpage, i, matrix, frame[1]) if chr(code).isalnum() else None, shown])
            signs: dict[int, str] = {}  # what stands before a character of chars: the text of signs without a shape
            for before, box, declared in objects.silent:
                at = given.end.get(_address(before.obj))
                x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                if at is not None and _centre_in(crop, x, y) and not any(_centre_in(area, x, y) for area in areas):
                    n = places.get(at, len(chars))
                    signs[n] = signs.get(n, "") + declared
            unseen = _Seen(page, objects, given).unseen([(n, c[1], c[2]) for n, c in enumerate(chars) if c[2] is not None])
            for n in unseen:
                chars[n][0] = None
            if unseen:
                left_out["not-painted"] += len(unseen)
            kept, grid, out, spots, coded, in_area, readable, characters, sideways = [], {}, [], [], 0, 0, [], 0, 0
            repeated: set[int] = set()
            aside: set[int] = set()  # the places in out of readable letters in not-text areas
            words = _Words(frame, objects.rules)

            def drawn_before(n) -> bool:
                """Whether the letter n is a letter kept before it, drawn again: the same, as large, at the same place."""
                code, box, _, _, glyph, _, shown = chars[n]
                near = NEAR * math.hypot(*shown.line[2:4])
                x, y = box[0] + box[2], box[1] + box[3]
                return any(k[0] == code and k[3] != glyph and all(abs(a - b) <= near for a, b in zip(k[5][:4], shown.line[:4]))
                           and (_overlap(k[1], box) >= SAME_SPOT or max(abs(k[1][0] + k[1][2] - x), abs(k[1][1] + k[1][3] - y)) <= 2 * near)
                           for k in _around(kept, grid, box))

            for n, (code, box, _, unmapped, glyph, angle, shown) in enumerate(chars):
                across = angle is not None and box is not None and abs((angle + 90) % 180 - 90) < ACROSS
                turn = None if angle is None or box is None else round(angle / 90) % 4
                sign = signs.get(n, "")
                out.append(sign)
                words.add(sign, None)
                if code is None:
                    continue
                if box is None:
                    out.append(chr(code))
                    words.add(chr(code), None)
                    continue
                near = _around(kept, grid, box)
                if drawn_before(n):
                    # Two texts that cross can have one letter in common; a text drawn again has the letters beside it too.
                    beside = [m for m in (n - 1, n + 1) if 0 <= m < len(chars) and chars[m][0] is not None and chars[m][6] is shown]
                    if not beside or any(m in repeated if m < n else drawn_before(m) for m in beside):
                        repeated.add(n)
                        left_out["repeated"] += 1
                        continue
                grid.setdefault((int(box[0] // 8), int(box[1] // 8)), []).append(len(kept))
                kept.append((code, box, unmapped, glyph, across, shown.line))
                x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                if areas and any(_centre_in(area, x, y) for area in areas):
                    in_area += 1
                    if not unmapped and chr(code).isalnum():
                        readable.append((chr(code), _to_stored(box, frame)))
                        aside.add(len(out))
                        out.append(chr(code))
                        words.add(chr(code), box, turn)
                    continue
                if unmapped:
                    coded += 1
                    continue
                characters += 1
                ch = chr(code)
                out.append("\n" if code == _HYPHEN_MARK else ch)
                words.add(out[-1], box, turn)
                if ch.isalnum():
                    found = _spot(ch, box, glyph, across, near, frame)
                    spots.extend(spot for spot in found if spot is not None)
                    sideways += sum(1 for spot in found if spot is None)
            out.append(signs.get(len(chars), ""))
            text = _joined("" if n in aside else piece for n, piece in enumerate(out))
            return PageReading(text, dict(left_out), coded, in_area, len(readable), characters, tuple(_merge(spots)), sideways,
                               _joined(out) if aside else text, words.pages(), tuple(readable))
        finally:
            textpage.close()
    finally:
        page.close()


def _joined(pieces) -> str:
    """PDFium gives a letter beyond U+FFFF as two halves (UTF-16): joined again here."""
    return "".join(pieces).encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")


class _Words:
    """The words of a page with their boxes, as they come letter by letter (crosscheck.pdfrows)."""

    def __init__(self, frame, rules):
        self.frame, self.rules, self.made = frame, [_to_stored(rule, frame) for rule in rules], {}
        self.line, self.text, self.box, self.turn = 0, "", None, 0

    def add(self, text, box, turn=None) -> None:
        """box: None for a space, a line end or a sign without a shape; turn: None for a character that is no letter."""
        for ch in text:
            if ch.isspace() or ch == SIGN:  # an unknown sign may be a space
                self._close()
                self.line += ch in "\r\n"
            elif box is None:
                self.text += ch
            else:
                if turn is not None and turn != self.turn:
                    self._close()
                    self.turn = turn
                stored = turned(_to_stored(box, self.frame), self.turn)
                if self.box is not None:
                    a, b = self.box, stored
                    if b[0] - a[2] > max(b[3] - b[1], a[3] - a[1]) or a[0] - b[2] > 0 or ch.isalnum() and min(a[3], b[3]) < max(a[1], b[1]):  # no letter beside the last one
                        self._close()
                    else:
                        stored = min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])
                self.text, self.box = self.text + ch, stored

    def _close(self) -> None:
        key = letters(self.text)
        if key and self.box is not None:
            if self.turn not in self.made:
                page = self.made[self.turn] = Page()
                for x0, top, x1, bottom in (turned(rule, self.turn) for rule in self.rules):
                    if x1 - x0 <= 1:
                        page.rules.extend(((x0 + x1) / 2, top, bottom))
            self.made[self.turn].add(key, self.box, self.line)
        self.text, self.box = "", None

    def pages(self) -> dict[int, Page]:
        self._close()
        return self.made


def _around(kept, grid, box) -> list:
    cx, cy = int(box[0] // 8), int(box[1] // 8)
    return [kept[k] for dx in (-1, 0, 1) for dy in (-1, 0, 1) for k in grid.get((cx + dx, cy + dy), ())]


def _angle(textpage, index, matrix, rotation) -> float:
    """The angle in degrees at which a character reads on the page as stored blocks give it (0: across, 90: upwards): PDFium's
    matrix of the character (text matrix and every transformation in force, forms too), turned by the page's /Rotate."""
    import pypdfium2.raw as raw

    if not raw.FPDFText_GetMatrix(textpage, index, matrix):
        raise SecondReadError("PDFium gives no matrix for a character")
    return math.degrees(math.atan2(matrix.b, matrix.a)) - rotation


def _spot(ch, box, glyph, across, near, frame) -> list:
    """The spots where the letter or digit `ch` (its box and glyph number) is drawn on a letter or digit of
    another character kept before it near by: their boxes overlap by at least LAYER of the smaller. The two glyphs just
    before it are passed over: a pair set tight (an italic "ij") reaches over its neighbour, and in "lij" over the l
    across the narrow i, while two texts drawn over each other are not neighbours in PDFium's order. Each spot is the union of the two boxes, given as stored blocks give boxes; None for a pair of which a
    letter does not read across the page as stored (see ACROSS): there a share of a block's height is no line."""
    spots = []
    for code, other, unmapped, other_glyph, other_across, _ in near:
        other_ch = chr(code)
        if glyph - other_glyph > 2 and not unmapped and other_ch.isalnum() and other_ch.casefold() != ch.casefold() and _overlap(other, box) >= LAYER:
            spots.append(_to_stored((min(box[0], other[0]), min(box[1], other[1]), max(box[2], other[2]), max(box[3], other[3])), frame)
                         if across and other_across else None)
    return spots


def _merge(boxes) -> list:
    """Boxes that meet, joined into one."""
    merged = []
    for box in sorted(boxes):
        for n, other in enumerate(merged):
            if box[0] <= other[2] + 2 and other[0] <= box[2] + 2 and box[1] <= other[3] + 2 and other[1] <= box[3] + 2:
                merged[n] = (min(box[0], other[0]), min(box[1], other[1]), max(box[2], other[2]), max(box[3], other[3]))
                break
        else:
            merged.append(box)
    return merged


def read_document(raw: bytes, not_text: dict | None = None) -> list[PageReading]:
    """What PDFium gives of each page (see the module's text). not_text: {page number from 1: [box, ...]}, the areas
    the stored text marks as not text, as stored blocks give boxes."""
    import pypdfium2

    try:
        pdf = pypdfium2.PdfDocument(raw)
    except pypdfium2.PdfiumError as exc:
        raise SecondReadError(f"PDFium cannot open the file: {exc}") from exc
    try:
        count, unmapped_fonts, spaces = len(pdf), _UnmappedFonts(pdf), _SpacesThatDraw()

        def read(index, *judged) -> PageReading:
            # A file PDFium opens can hold a page it cannot load (an entry in the list of pages that is no page): the
            # first reader passes over such an entry, so a text can be stored for a file the second reader refuses.
            try:
                return _read_page(pdf, index, (not_text or {}).get(index + 1), unmapped_fonts, *judged)
            except pypdfium2.PdfiumError as exc:
                raise SecondReadError(f"PDFium cannot read page {index + 1} of {count}: {exc}") from exc

        pages = [read(index, spaces) for index in range(count)]
        false_fonts = spaces.fonts()
        if false_fonts:  # known only when every page is read: read again without the letters of these fonts
            pages = [read(index, None, false_fonts) for index in range(count)]
        return pages
    finally:
        pdf.close()


def read_pages(raw: bytes) -> list[str]:
    """The text of each page as the second reading gives it (read_document)."""
    return [page.text for page in read_document(raw)]


@dataclass(frozen=True)
class PageCount:
    characters: int  # letters and digits the second reader gives
    only_stored: int  # ... that only the stored text holds
    only_second: int  # ... that only the second reader gives
    lines: int  # stored lines long enough to look for
    apart: int  # ... that do not stand as one run in the second reader's text, and lie over no spot of overlapping letters
    backwards: int  # ... of those, lines whose mirror image does
    coded: int  # stored lines with letters missing (U+FFFD, or "(cid:12)" of earlier readers): the font gives none
    layered: int = 0  # stored lines that do not stand as one run and lie over a spot of overlapping letters
    readable_unstored: int = 0  # readable letters and digits in not-text areas that the stored text does not hold at their place
    signs: int = 0  # stored letters where the second reader sees only that a sign without a shape stands
    cut: int = 0  # places where the stored text cuts a printed line at a word space (crosscheck.pdfrows)
    spaces: int = 0  # places in lines that stand where the stored text runs two printed words together, or cuts one


def _raised(ch: str) -> bool:
    """Whether a character is a raised or lowered letter or digit ("²", "₂")."""
    return unicodedata.decomposition(ch).startswith(("<super>", "<sub>"))


def _with_signs(text: str, stored: list[str]) -> tuple[str, int]:
    """The second text with the letters of the signs it cannot name (SIGN), and how many. PDFium does not say which letter such
    a sign is, only that something without a shape is drawn there, and that can be a space. So it answers only for raised
    and lowered letters ("CO₂", "145²⁶"), never for a letter on the line, and only where a stored line has the same letters
    on both sides (at least MIN_LINE of them) and at most as many more as there are signs. A stored place answers for one
    sign: of "145²⁶ van" and "145²⁷ van", the one that the second text already gives is taken. And only letters answer that
    the stored text holds more of than the second gives: PDFium can give the letter elsewhere, in the order it is drawn.
    stored: the stored lines as they are."""
    if SIGN not in text:
        return text, 0
    lines = []  # (its letters as compared, for each of them whether it is raised)
    for line in stored:
        kept = [(key, _raised(ch)) for ch in unicodedata.normalize("NFC", _CODE.sub("", line)) if (key := letters(ch))]
        lines.append(("".join(key for key, _ in kept), [flag for key, flag in kept for _ in key]))
    found, given, taken = 0, letters(text), Counter()
    missing = Counter("".join(key for key, _ in lines)) - Counter(given)
    lines = [(key, flags) for key, flags in lines if any(flags)] if missing else []

    @lru_cache(maxsize=None)
    def held_between(before, after, signs) -> tuple:
        """The raised letters, at most so many, that stored lines hold between these, how often, and how often the second text does."""
        between = re.compile(re.escape(before) + "(.{1,%d})" % signs + re.escape(after))
        held = Counter(m.group(1) for line, flags in lines for m in between.finditer(line) if all(flags[m.start(1):m.end(1)]))
        return tuple((letter, times - given.count(before + letter + after)) for letter, times in held.items())

    def named(match) -> str:
        nonlocal found
        before = letters(_LINE_ENDS.split(text[max(match.start() - SIGN_LINE, 0):match.start()])[-1])[-SIGN_CONTEXT:]
        after = letters(_LINE_ENDS.split(text[match.end():match.end() + SIGN_LINE])[0])[:SIGN_CONTEXT]
        if not lines or len(before) + len(after) < MIN_LINE:
            return ""
        for letter, times in held_between(before, after, len(match.group())):
            place = before + letter + after
            if times > taken[place] and not Counter(letter) - missing:
                missing.subtract(letter)
                taken[place] += 1
                found += len(letter)
                return letter
        return ""

    return re.sub(SIGN + "+", named, text), found


def _meets(box, spot) -> bool:
    return box[0] <= spot[2] and spot[0] <= box[2] and box[1] <= spot[3] and spot[1] <= box[3]


def compare_page(stored_lines: list[str], second_text, *, characters_only: list[str] = (), boxes: list = (), spots: tuple = (),
                 blocks: list = ()) -> PageCount:
    """stored_lines: the printed lines of the stored blocks of one page that are looked for as runs (each cell of a table
    row on its own, the cells held apart by a tab); boxes: the box of
    each of them as stored blocks give boxes (its share of its block: rules.text.line_boxes; needed with spots); second_text: the second reader's text of the page, or its
    PageReading (whose spots are then used). characters_only: stored lines of the page that are compared on their
    characters alone (header and footer). blocks: (text, box) of each stored block of the page that is not marked as not
    text: a letter the second reader reads inside a not-text area is matched with a stored one only at its place."""
    in_areas, reading, whole = (), None, ""
    if isinstance(second_text, PageReading):
        reading, whole = second_text, letters(second_text.with_areas)
        spots, in_areas, second_text = reading.spots, reading.readable, reading.text
    # A table row holds its cells apart by a tab (pdf:T1): each cell is looked up as its own run, as PDFium gives the
    # cells in the file's order. A line without a tab is one cell.
    cells = [(n, stored_letters(cell)) for n, line in enumerate(stored_lines) for cell in line.split("\t")]
    words = [[key for word in cell.split() if (key := stored_letters(word))] for line in stored_lines for cell in line.split("\t")]
    edges = [stored_letters(line) for line in characters_only]
    second_text, signs = _with_signs(second_text, [cell for line in [*stored_lines, *characters_only] for cell in line.split("\t")])
    second = letters(second_text)
    have = Counter("".join(key for _, key in cells) + "".join(edges))
    other = Counter(second)
    lines = apart = backwards = layered = 0
    for n, key in cells:
        if len(key) < MIN_LINE:
            continue
        lines += 1
        if key not in second and key not in whole and not (reading and n < len(boxes) and stands(reading.rows, key, boxes[n])):
            if spots and n < len(boxes) and any(_meets(boxes[n], spot) for spot in spots):
                layered += 1
                continue
            apart += 1
            backwards += key[::-1] in second
    coded = sum(1 for line in [*stored_lines, *characters_only] if CODED in line or UNREAD in line)
    # A readable letter in a not-text area can be a stored letter, read by both: it then stands over the box of a glyph
    # without letters (56K1368001 p. 139: the "3" of "3e"). It is one where the stored text holds more of that letter than
    # is read outside the areas, and a stored block whose box meets the letter's box holds it: without the place, a stored
    # letter PDFium does not give and a dropped letter of an area elsewhere would hide each other.
    surplus, unstored = have - other, 0
    at_place = [(box, set(stored_letters(text))) for text, box in blocks]
    for character, box in in_areas:
        for key in letters(character):
            if surplus[key] > 0 and any(key in held and _meets(box, at) for at, held in at_place):
                surplus[key] -= 1
            else:
                unstored += 1
    return PageCount(len(second), sum(surplus.values()), sum((other - have).values()), lines, apart, backwards, coded, layered, unstored, signs,
                     len(cuts(reading.rows, [key for _, key in cells if key], edges)) if reading else 0,
                     len(spaces(reading.rows, words, MIN_LINE)) if reading else 0)
