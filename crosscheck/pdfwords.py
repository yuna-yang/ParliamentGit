"""The text of a PDF read a second time with another reader, and compared with the stored text.

The stored text is made by legislation.pdftext with pdfplumber (which reads the file with pdfminer.six). The second
reader is PDFium, through pypdfium2: another program by other authors, so an error of one in reading the file is
unlikely in the other. Both read the same stored file: this checks the reader, never the source.

What the second reading gives (read_document): the letters PDFium's own data shows to be painted, each once, in
PDFium's order, with PDFium's line ends. Decided per character of PDFium's text page, by its text object.
Spaces, and the spaces and line ends PDFium adds, are kept as they are: a space leaves no ink to judge, and a heading
must keep its spaces. Of the other characters:

* render mode 3 (invisible): left out ("invisible");
* the centre of its box outside the page's crop box: left out ("off-page");
* a doubtful letter: its object is cut by a clipping path (PDFium keeps a clip on an object only where it cuts it), or
  is painted near white or not opaque. On a page with doubtful letters the page is rendered twice, as it is and with
  the doubtful objects made invisible; a doubtful letter whose box shows no difference is left out ("not-painted").
  This covers a clip of any shape, in a form or not, white letters on the white page (and keeps them on a dark shape,
  an image or a shading), and a doubtful letter under a shape painted later. A letter that is not doubtful is not
  rendered: a black letter under a white box drawn after it is kept. A letter in render mode 7 (it only adds to the
  clip, and what is painted next shows through it) is kept: PDFium gives that clip to the shape painted next, so
  hiding the letter changes no pixel and the image cannot judge it;
* a letter of the same character whose box overlaps a letter already kept by at least 80 % of the smaller box: the
  copy drawn later is left out ("repeated"), so a page drawn twice on the same spot is given once. (PDFium itself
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

A known fault of this reading: where a letter is drawn several times at one place, PDFium gives only the first drawing.
If that one is not painted (drawn in the colour of what lies under it, the visible letter drawn over it), the letter is
left out as not painted although a person sees it: a row can then disagree with letters only in the stored text (seen
on slides, 56K1775001 pp. 11-13, 16 and 19, where it explains part of the letters lost; the rest is not explained).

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
from dataclasses import dataclass, field

READER = "pdfium-text-0.3-dev1"
MIN_LINE = 8  # letters and digits; a shorter line (a number, a name) can stand anywhere on a page by chance
LIGHT = 192  # a paint colour whose every channel is at least this is near white: such letters are rendered to decide
# share of the smaller box two letters of one character overlap by to be one letter drawn twice: the copies measured
# overlap by 0.97 to 1, the second text layer of 56K1821001 p. 157 (drawn 1.3 to 2 pt off) by 0.53 to 0.73
SAME_SPOT = 0.8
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
    readable: tuple = ()  # (character, box as stored blocks give boxes) of each counted by readable_in_not_text


def _overlap(a, b) -> float:
    """The share of the smaller of two boxes (x0, y0, x1, y1) that the other covers; 0 for a box without area."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    smaller = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return w * h / smaller if w > 0 and h > 0 and smaller > 0 else 0.0


def _centre_in(box, x, y) -> bool:
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


class _Objects:
    """What PDFium says of the text object behind a character, asked once per object."""

    def __init__(self):
        import pypdfium2.raw as raw

        self.raw, self.seen = raw, {}

    def of(self, obj):
        key = ctypes.cast(obj, ctypes.c_void_p).value
        if key not in self.seen:
            raw = self.raw
            mode = raw.FPDFTextObj_GetTextRenderMode(obj)
            clip = raw.FPDFPageObj_GetClipPath(obj)
            clipped = bool(clip) and raw.FPDFClipPath_CountPaths(clip) > 0
            colours = []
            for get, used in ((raw.FPDFPageObj_GetFillColor, mode in (0, 2, 4, 6)), (raw.FPDFPageObj_GetStrokeColor, mode in (1, 2, 5, 6))):
                if used:
                    r, g, b, a = (ctypes.c_uint() for _ in range(4))
                    if not get(obj, r, g, b, a):
                        raise SecondReadError("PDFium gives no colour for a text object")
                    colours.append((r.value, g.value, b.value, a.value))
            light = any(min(c[:3]) >= LIGHT or c[3] < 255 for c in colours)
            self.seen[key] = (mode, clipped or light, obj)
        return self.seen[key]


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


def _rendered(page, hide) -> tuple[bytes, int, tuple[int, int]]:
    """The page rendered at 72 dpi in colour (3 bytes a pixel), with the text objects in `hide` made invisible: its
    pixels, the bytes per row and its size."""
    import pypdfium2.raw as raw

    for obj in hide:
        if not raw.FPDFTextObj_SetTextRenderMode(obj, 3):
            raise SecondReadError("PDFium cannot hide a text object to render the page without it")
    bitmap = page.render(scale=1, rev_byteorder=False, prefer_bgrx=False)
    try:
        return bytes(bitmap.buffer), bitmap.stride, (bitmap.width, bitmap.height)
    finally:
        bitmap.close()


def _pixels(page, box, size) -> list[tuple[int, int, int, int]]:
    """The device rectangle (x0, y0, x1, y1), in pixels at 72 dpi, of a box in page space (x0, y0, x1, y1)."""
    import pypdfium2.raw as raw

    width, height = size
    xs, ys = [], []
    for x, y in ((box[0], box[1]), (box[2], box[3]), (box[0], box[3]), (box[2], box[1])):
        dx, dy = ctypes.c_int(), ctypes.c_int()
        raw.FPDF_PageToDevice(page, 0, 0, width, height, 0, x, y, dx, dy)
        xs.append(dx.value)
        ys.append(dy.value)
    return max(min(xs), 0), max(min(ys), 0), min(max(xs) + 1, width), min(max(ys) + 1, height)


def _differs(images, stride, rect) -> bool:
    (a, b), (x0, y0, x1, y1) = images, rect
    if x1 <= x0 or y1 <= y0:
        return False
    return any(a[y * stride + 3 * x0:y * stride + 3 * x1] != b[y * stride + 3 * x0:y * stride + 3 * x1] for y in range(y0, y1))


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
            objects, chars, fonts = _Objects(), [], _Fonts()
            left_out: Counter = Counter()
            corners = [ctypes.c_double() for _ in range(4)]
            glyphs, previous, matrix = 0, None, raw.FS_MATRIX()
            for i in range(raw.FPDFText_CountChars(textpage)):
                code = raw.FPDFText_GetUnicode(textpage, i)
                obj = raw.FPDFText_GetTextObject(textpage, i)
                if spaces is not None and obj and chr(code).isspace() and not raw.FPDFText_IsGenerated(textpage, i):
                    if raw.FPDFText_GetCharBox(textpage, i, *corners):
                        spaces.add(fonts.of(obj), code, (corners[0].value, corners[2].value, corners[1].value, corners[3].value))
                if not obj or chr(code).isspace():  # a space or a line end PDFium adds, or a space: no ink to judge, kept as it is
                    chars.append([code, None, None, False, None, False])
                    continue
                mode, doubtful, handle = objects.of(obj)
                raw.FPDFText_GetCharBox(textpage, i, *corners)
                box = (corners[0].value, corners[2].value, corners[1].value, corners[3].value)  # left, bottom, right, top
                x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                if mode == 3:
                    left_out["invisible"] += 1
                elif not _centre_in(crop, x, y):
                    left_out["off-page"] += 1
                else:
                    # One glyph PDFium gives as several letters (a ligature: "ﬀ" as "f" and "f") has their letters next to each
                    # other with exactly the same box: they share a glyph number, and are never copies or a spot of each other.
                    glyph = glyphs if previous == (i - 1, box) else glyphs + 1
                    glyphs, previous = glyph, (i, box)
                    unmapped = raw.FPDFText_HasUnicodeMapError(textpage, i) == 1 or (_right_to_left(code) and _font_name(obj) in unmapped_fonts)
                    unmapped = unmapped or bool(false_fonts) and fonts.of(obj) in false_fonts
                    chars.append([code, box, handle if doubtful else None, unmapped, glyph,
                                  chr(code).isalnum() and _across(textpage, i, matrix, frame[1])])
            doubtful = {ctypes.cast(c[2], ctypes.c_void_p).value: c[2] for c in chars if c[2] is not None}
            if doubtful:
                shown, stride, size = _rendered(page, ())
                hidden, _, _ = _rendered(page, doubtful.values())
                for c in chars:
                    if c[2] is not None and not _differs((shown, hidden), stride, _pixels(page, c[1], size)):
                        c[0] = None
                        left_out["not-painted"] += 1
            kept, grid, out, spots, coded, in_area, readable, characters, sideways = [], {}, [], [], 0, 0, [], 0, 0
            for code, box, _, unmapped, glyph, across in chars:
                if code is None:
                    continue
                if box is None:
                    out.append(chr(code))
                    continue
                cx, cy = int(box[0] // 8), int(box[1] // 8)
                near = [kept[k] for dx in (-1, 0, 1) for dy in (-1, 0, 1) for k in grid.get((cx + dx, cy + dy), ())]
                if any(other[0] == code and other[3] != glyph and _overlap(other[1], box) >= SAME_SPOT for other in near):
                    left_out["repeated"] += 1
                    continue
                grid.setdefault((cx, cy), []).append(len(kept))
                kept.append((code, box, unmapped, glyph, across))
                x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                if areas and any(_centre_in(area, x, y) for area in areas):
                    in_area += 1
                    if not unmapped and chr(code).isalnum():
                        readable.append((chr(code), _to_stored(box, frame)))
                    continue
                if unmapped:
                    coded += 1
                    continue
                characters += 1
                ch = chr(code)
                out.append("\n" if code == _HYPHEN_MARK else ch)
                if ch.isalnum():
                    found = _spot(ch, box, glyph, across, near, frame)
                    spots.extend(spot for spot in found if spot is not None)
                    sideways += sum(1 for spot in found if spot is None)
            # PDFium gives a letter beyond U+FFFF as two halves (UTF-16): joined again here
            text = "".join(out).encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")
            return PageReading(text, dict(left_out), coded, in_area, len(readable), characters, tuple(_merge(spots)), sideways, tuple(readable))
        finally:
            textpage.close()
    finally:
        page.close()


def _across(textpage, index, matrix, rotation) -> bool:
    """Whether the baseline of a character reads across the page as stored blocks give it (see ACROSS): PDFium's
    matrix of the character (text matrix and every transformation in force, forms too), turned by the page's /Rotate."""
    import pypdfium2.raw as raw

    if not raw.FPDFText_GetMatrix(textpage, index, matrix):
        raise SecondReadError("PDFium gives no matrix for a character")
    angle = math.degrees(math.atan2(matrix.b, matrix.a)) - rotation
    return abs((angle + 90) % 180 - 90) < ACROSS


def _spot(ch, box, glyph, across, near, frame) -> list:
    """The spots where the letter or digit `ch` (its box and glyph number) is drawn on a letter or digit of
    another character kept before it near by: their boxes overlap by at least LAYER of the smaller. The two glyphs just
    before it are passed over: a pair set tight (an italic "ij") reaches over its neighbour, and in "lij" over the l
    across the narrow i, while two texts drawn over each other are not neighbours in PDFium's order. Each spot is the union of the two boxes, given as stored blocks give boxes; None for a pair of which a
    letter does not read across the page as stored (see ACROSS): there a share of a block's height is no line."""
    spots = []
    for code, other, unmapped, other_glyph, other_across in near:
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
    in_areas = ()
    if isinstance(second_text, PageReading):
        spots, in_areas, second_text = second_text.spots, second_text.readable, second_text.text
    second = letters(second_text)
    # A table row holds its cells apart by a tab (pdf:T1): each cell is looked up as its own run, as PDFium gives the
    # cells in the file's order. A line without a tab is one cell.
    cells = [(n, stored_letters(cell)) for n, line in enumerate(stored_lines) for cell in line.split("\t")]
    have = Counter("".join(key for _, key in cells) + "".join(stored_letters(line) for line in characters_only))
    other = Counter(second)
    lines = apart = backwards = layered = 0
    for n, key in cells:
        if len(key) < MIN_LINE:
            continue
        lines += 1
        if key not in second:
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
    return PageCount(len(second), sum(surplus.values()), sum((other - have).values()), lines, apart, backwards, coded, layered, unstored)
