"""Text of a Chamber PDF as positioned blocks: page -> band -> column -> paragraph.

Chamber documents print French, Dutch and sometimes German side by side, and mix those columns with centred and
full-width lines. Reading order is rebuilt from word positions (pdfplumber), never from fixed page halves:

1. letters -> rows (_rows) by the top or the foot they share, within a share of their type's height, never linked by what
   stands between two rows; rows -> words (_word_runs), cut where the white is wider than that between the letters around
   it, so that neither letter-spaced nor tight type is misread; words -> lines (_lines): a word belongs to the line whose top-to-bottom extent overlaps most of its box, so a
   raised or lowered letter (the 2 of CO2, a footnote call) stays in its line, and one that touches a word is part of
   that word; a word on another baseline at the place of a word already in the line is another line (rows printed over
   each other), and so is a phrase on another baseline that runs into one of the line (_phrases); top and bottom margins are "running" text (page headers and footers);
2. lines -> bands, cut at a blank line: a distance clearly larger than the pitch of the type, with white of half a
   type height or more (_apart);
3. columns are measured against the page's own text (_page_gutters, _band_cells), in em (the median height of its
   words) and in word spaces, never against a fixed width: a gutter of the page is a strip at least FLOOR em wide
   that SUPPORT lines or more leave free, where the text after it starts at one x or the text before it ends at one x
   (to within ALIGN em), or a drawn vertical rule runs through it; a river of wide spaces in justified prose drifts
   and is no gutter. A band takes a gutter of the page only where its own lines show it (_applies): edges that line
   up on three of its lines, spaces that stand out from the spaces beside them (the stretched spaces of a justified
   line are all alike), or a drawn rule beside them (the gutter between the two languages of a page, _halved, also where
   whole lines stand at one height on its two sides, _staggered); all but CROSSING of its lines leave it free on a band of
   SUPPORT lines or more, all on a smaller one. The lines that run through a gutter are full-width lines, cut out and
   read again with the gutters they leave free (an XY cut). A band that takes no gutter of the page looks for its own
   (a strip WIDE word spaces wide; or LONE em, standing out, on a band of one to three lines), and each column is
   searched for sub-columns (footnote numbers beside their notes, the "a. | b." rows of an impact-analysis form). A
   list mark ("1.", "b)", "-") keeps its text in its column. A drawn rule that is seen in print parts the words on its
   two sides, and rows that only rules part are a band of their own (_ruled_rows). A gutter that STRONG lines show holds
   in a short paragraph, and the last lines of a text go on in the columns of the page before (_continued). The columns of one language one of which holds figures,
   or two of which hold nothing else (one row of a table alone between blank lines), are a table, read row by row, its
   cells separated by a tab; the columns of another language stay apart, and so do two tables with the same figures on the
   two sides of the rule between the languages (_translated);
4. each column of a band is split into paragraphs at its blank lines. The pitch of a column (_pitch) is the median of
   the smallest group of alike distances that is frequent between one line of the column and the next of the same type
   size, else that of the page, else the height of the type. Distances are measured from the foot of a line to the foot
   of the next (top to top where one of the two is a tall sign). A distance of a line and a whole empty line or more
   counts only where most of the upper lines are full (running text set double), so the blank lines of a signature page
   are never taken for its pitch; where those double distances outnumber the single ones, the pitch is theirs (a quote
   set single on a double-spaced page). A line that ends at a margin of justified text and is followed closer than two
   type heights by a line of its type size runs on into it, whatever the pitch;
5. the language of a block comes from function words; where one column position of a page is clearly one language,
   every block at that position takes it; a column that does not tell, or that a quotation fills, takes the language that
   the other column and the pages beside it give it (_columns_by_neighbours); a block that still cannot be told stays
   "und".

Before step 1 only the letters a reader of the printed page sees are kept, each once, with the text the file declares
for them (painted_page):

* a letter that is never painted is dropped: text render mode 3 (invisible), outside the clipping area in force
  (the bounding box of each clipping path, and the box of each form XObject, intersected through q/Q and into forms),
  drawn without any opacity, or in the colour of its ground (what was painted last under its centre and near its corners;
  the page is white);
* a letter set in type smaller than TINY is dropped: a mark nobody can read (a digit on 56K0597001 p.37). The size of the type
  counts, never the height of the ink, which is as small for a full stop or a dash;
* a letter under an opaque shape painted after it is dropped (legislation.pdfpaint says what counts as opaque and what
  cannot be judged and so hides nothing, an image among them);
* a letter whose centre lies outside the page's CropBox (with a margin of PAGE_MARGIN) is dropped; the box is turned
  by the page's /Rotate exactly as the letters are;
* a letter drawn again at the same place (a bold effect, a page number printed twice) is kept once: same text,
  font, size and direction within REPEAT_TOLERANCE and half its width of a letter already kept, in both directions
  (_once). Where only one of the drawings has a declared text, the other one is measured against the text the glyph
  had before;
* where the file declares the text of glyphs (/ActualText of a marked-content sequence, its property list inline or
  named in the /Properties of the page or form), that text takes their place (legislation.pdfdeclared, whose rules say
  what is left out and what is refused). A refused declaration leaves the glyphs as they are and is logged once for the
  file, with the page and the reason.

Sideways text (page_text): the letters kept are split by how far each is turned on the page (turn_of: the direction of
its baseline in its matrix, to the nearest quarter turn). The upright ones are read as above. Each set turned 90, 180
or 270 degrees is moved into its own reading frame, where its letters stand upright, read there by the same steps (all
its lines as body: the sheet's header and footer are upright), and its blocks follow the page's upright blocks, marked
with their rotation and boxed where they lie on the page. A landscape table printed sideways no longer reads backwards
("TNASOPMOC" for "COMPOSANT"), and a sideways margin label no longer mixes with the body's lines.

A file that holds its document twice (second_copy, fix item PDF-8: 56K1538001 has all of pages 1 to 164 again from
page 165) is extracted whole here; store_text keeps the first copy.

Pure: bytes in, records out. Known limits (kept visible, not hidden): words hyphenated at a line end stay hyphenated; drop capitals on cover pages come out as separate fragments; scanned PDFs have no text and are refused;
a clipping path counts by its bounding box, so a letter inside the box of a curved clip but outside the curve is kept
(a filled shape counts by its box too, and a stroked line by the box of each segment, widened by half the line width);
a letter covered by a shape painted after it is kept; ragged text set double on a page whose header reaches further
right than its lines is split line by line; where a page sets one type size at two leadings far apart (the answers of
an impact-analysis form beside its labels), the wider one is split line by line; a label that wraps inside a table can
be split from its second line; an OCR layer over a scan (render mode 3) would be dropped (none
is known in legislature 56); a mirrored letter is read with the upright ones (none is known);
a form whose rows are equal, each alone under its question and of four or more cells at even distances, is read without
columns (none is known); the rotation of a block
is not stored (TextBlock has no field for it); a repeated title of a sideways page is stored as body.
"""
from __future__ import annotations

import hashlib
import io
import logging
import math
import re
import statistics
import unicodedata
from bisect import bisect_left, bisect_right, insort
from collections import Counter
from dataclasses import dataclass, replace
from itertools import chain, groupby, islice, takewhile

from . import pdfdeclared, pdfglyphs, pdfpaint

logger = logging.getLogger(__name__)

EXTRACTOR_VERSION = "pdftext-0.10"  # 0.2: control characters are removed from the words; 0.3: only painted letters, once;
# 0.4: sideways text is read in its own direction; 0.5: columns measured against the page's own text, tables by rows;
# 0.6: lines and paragraphs from the height of the letters; 0.7: the text the file declares for its glyphs (ActualText);
# 0.8: a passage whose font gives no letters is a block of role "not-text", never "(cid:N)" (fix item PDF-6);
# 0.9: of a file that holds its document twice, the second copy is not stored (fix item PDF-8);
# 0.10: a false depth of a font moves its letters no more (fix item PDF-9), no letter that cannot be known is stored
# (PDF-10), nor one a reader of the page does not see (PDF-11) or that is too small to read (PDF-12),
# columns and cells joined into one line are read apart (fix item PDF-15), and so are the two languages of a page (PDF-16);
# rows and words are told by their own type (PDF-17);
# a column takes its language from the pages beside it where its own text does not tell it (PDF-18); a note at the foot
# of a column is a block of role "footnote" (PDF-19)
NOT_TEXT = "not-text"
FOOTNOTE = "footnote"  # a note at the foot of a column, under its short rule (_footnotes)
TEXT_ROLES = ("body", FOOTNOTE)  # what is printed between the header and the footer of a page
UNREAD = "\ufffd"  # in a stored line: glyphs stand here whose font gives no letters (their area: a not-text block)
NO_LETTERS = "the font of this passage gives no letters (font %s)"
# Lines and paragraphs (fix item PDF-4). Heights are those of the type: pdfplumber gives a word the height of its size.
OVERLAP = 0.5  # share of a word's box that a line must cover to hold it
LARGER = 2.5  # a line set this many times as tall as a word is not its line (a tall sign beside three small lines)
SMALLER = 0.85  # a word this much shorter than its line is raised, lowered or set small
TOUCHING = 0.15  # of the taller height: a smaller word this near its neighbour is part of the same word
BASELINE = 0.3  # type heights: words of one size whose feet differ by more stand on two baselines
PHRASE = 1.0  # type heights: words of one baseline with less white than this between them are one phrase
RUNS_ON = 0.6  # type heights: two phrases with less white than this between them run into each other
PARA = 1.45  # pitches: a distance from one line to the next larger than this is a blank line
TOLD_LETTERS = 40  # letters whose language is read with confidence, that a column needs to tell its own
TOLD_SHARE = 0.8  # of them, at least this share in one language
QUOTED = 0.5  # share of a text's runs of three words that stand in the other column too, where it is a quotation
NOTE_RULE = 40  # points: the line above footnotes is at least this long (71 in the Chamber's own layout, 122 to 137 in others)
NOTE_SHARE = 0.4  # of the page's width: and at most this long
NOTE_EDGE = 3.0  # points: the line and the notes under it begin at one place, to within this
NOTE_SMALL = 0.9  # the number of a note is set at most this tall, measured by the letter after it (0.6, rarely 0.8)
NOTE_TYPE = 0.95  # notes that open otherwise are set at most this tall, measured by the text above the line
_NOTE_SIGN = re.compile(r"\(?[*†‡]{1,3}\)?|\(\d{1,3}\)")  # no plain number: 46 covers set a date under such a line
NEIGHBOURS = 3  # pages before and after in which a page that tells the languages of its two columns is looked for
ALIKE = 1.25  # distances within this factor of each other are one pitch
FREQUENT = 0.2  # share of a column's distances that the pitch must have, and two at least
EMPTY = 2.0  # line heights: a distance this large holds a whole empty line, and is a pitch only in text set double
TRIPLE = 3.0  # line heights: a distance this large is no leading
FLUSH = 0.5  # points: line ends this near each other are one margin
ROW = 0.3  # type heights: letters whose tops, or feet, are this near those of a row are in it ...
ROW_MOST = 3.0  # points: ... and never farther than this
SPACED = 0.04  # type heights: a printed space parts two letters that stand this much farther apart than those around them
OPEN = 0.15  # type heights: so does white this much wider than that of the letters around them, without a printed space
LOOSE = 0.5  # type heights: letters farther apart than this do not tell how a line is spaced
EVEN = 0.1  # type heights: the spacing of a line is even where the middle half of its whites differ no more than this
PIECE = 1.5  # type heights: beyond white this wide stands another column or cell, with a spacing of its own
AROUND = 5  # pairs of letters looked at on each side
TOUCH = 0.3  # points: how near a space character stands to the word it separates
TINY = 1.0  # points: type set smaller (font size times matrix) is not printed text. A Type 3 font has a scale of its own: there
# the height its glyphs can have counts, and where the font does not tell that, no letter is too small
WHITE = 0.5  # type heights: less white than this between two lines holds no blank line
# Columns (rules a-f of fix item PDF-3). Lengths are in em, the median height of the page's words, or in word spaces.
FLOOR = 0.5  # em: the narrowest gutter
ALIGN = 0.15  # em: edges this near each other are one edge
WIDE = 2.5  # word spaces: a free strip this wide divides columns without an aligned edge
SUPPORT = 4  # lines: a gutter is measured on at least this many
STRONG = 8  # lines: a gutter shown by at least this many holds for the short paragraphs of its page too
CROSSING = 0.25  # share of a band's lines that may run through a gutter: they are its full-width lines
LONE = 2.0  # em: a space this wide on a band of one to three lines that takes no gutter of the page is a gutter
CLEAR = 1.5  # a space this many times as wide as the spaces beside it, at an aligned edge of a gutter, shows it
TALLER = 1.3  # em: a drawn rule at least this long parts the words of a line; a shorter one is a sign within it
HAIR = 0.1  # points: the least width given to a drawn line
RULE_WIDTH = 2.0  # points: a drawn line or rectangle at most this wide, and taller than wide, is a vertical rule
# A list mark: "1.", "12)", "3°", "001:", "a)", "b.", "III.", "(ii)", "(a)", or one sign that is no letter or figure (a dash, a bullet,
# an arrow, the "/" of an unanswered form question). A footnote's bare number is no mark.
DASHES = tuple("-–—.,:;+*/=()%‰§&#@?!")  # a sign that is no list mark when it stands alone in a cell; nor is that of a currency
_MARK = re.compile(r"^(?:\(?\d{1,3}[).°:]|\(?(?:[a-zA-Z]{1,2}|[ivxlcIVXLC]{1,6})[).]|\((?:\d{1,3}|[a-zA-Z]{1,4})\)|[^\w\s\ufffd])$")
# A figure: digits with their signs and separators ("1.208", "-343", "+66.545", "0,00", "12 %"), at least three digits
# or a decimal separator (a two-digit number alone is as likely a mark or a footnote number).
_FIGURE = re.compile(r"^[-+−–(]*\d[\d .,'’/%()+−–-]*$")
# pdfminer puts the box of a letter as far below its baseline as the font's Descent says, one type height tall. Cambria
# declares 2.46 type heights, so that the box holds none of the letter (56K1766001 p.139: 528 letters taken for clipped).
DEEPEST = 0.5  # type heights: no letter of a text font reaches lower under its baseline
DEPTH = 0.25  # type heights: what is taken for a font that declares more, a common value
PAGE_MARGIN = 2.0  # points around the CropBox inside which a letter's centre still counts as on the page
REPEAT_TOLERANCE = 1.0  # points: the same letter drawn again within this distance (and half its width) is the same letter
MAX_PAGES = 600
MAX_REFUSALS_LOGGED = 20  # refused declarations named in the warning for one file
_NO_TEXT = object()  # a marked-content sequence that declares no text
LANGUAGES = ("fr", "nl", "de")

_STOP = {
    "fr": set("le la les des du de un une et est sont que qui dans pour par sur au aux ce cette ces il elle ne pas se sa son leur leurs avec ou à en d l été être a ont".split()),
    "nl": set("de het een en van is zijn dat die in voor door op aan met te niet wordt worden om tot bij als ook of naar hun dit deze er uit over heeft hebben".split()),
    "de": set("der die das und ist sind den dem des ein eine einer eines mit für von zu nicht auf wird werden durch bei als auch oder nach ihrer ihre im zur zum".split()),
}
_TOKEN = re.compile(r"(?<!\w)[^\W\d_]+", re.UNICODE)  # not the "er" of "1er", a Dutch word (56K0743008 p.117)
_IN_MARKS = re.compile("“[^“”]*”|«[^«»]*»")  # words in quotation marks
_GAPS = re.compile("\ufffd(?: ?\ufffd)+")  # glyphs without letters and the spaces between them: one gap in the line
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
    role: str  # body | footnote | running | not-text
    text: str  # lines joined with "\n", as extracted; of a not-text block, the reason why it could not be read
    x0: float  # the block's box on the page (pdfplumber's coordinates: from the top left corner), turned text included
    top: float
    x1: float
    bottom: float
    rotation: int = 0  # degrees counter-clockwise the block's letters are turned on the page: 0, 90, 180 or 270
    margin: bool = False  # not-text only: the area is of lines in the page's top or bottom margin (header, footer)
    glyphs: int = 0  # not-text only: the glyphs without letters in the area; not stored


def detect_language(text: str) -> str:
    tokens = [t.casefold() for t in _TOKEN.findall(text.replace("\u2019", " ").replace("'", " "))]
    scores = {lang: sum(1 for t in tokens if t in words) for lang, words in _STOP.items()}
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    (best, n1), (_, n2) = ranked[0], ranked[1]
    return best if n1 >= 2 and n1 >= 1.5 * n2 and n1 > n2 else "und"


def _weights(blocks) -> dict[str, int]:
    """The letters of these blocks by the language their own words tell; blocks that tell none are left out."""
    weight: dict[str, int] = {}
    for b in blocks:
        language = detect_language(b.text)
        if language != "und":
            weight[language] = weight.get(language, 0) + len(b.text)
    return weight


def _told(weight: dict[str, int]) -> str | None:
    """The language a column's own text tells: at least TOLD_LETTERS confidently read, TOLD_SHARE of them in one
    language. Otherwise None."""
    total = sum(weight.values())
    if total < TOLD_LETTERS:
        return None
    language, most = max(weight.items(), key=lambda kv: kv[1])
    return language if most >= TOLD_SHARE * total else None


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


def _height(word) -> float:
    return word["bottom"] - word["top"]


def _type(word) -> float:
    """The height of a word's largest letter: a footnote call raised behind it makes its box taller, not its type."""
    return word["type"]


def _size(line) -> float:
    """The type height of a line: that of its largest type. Small capitals, subscripts and raised figures are lower."""
    return max(_type(w) for w in line)


def _top(line) -> float:
    """The top of a line's word in the largest type: a raised or lowered one does not move its line."""
    return max(line, key=_type)["top"]


def _foot(line) -> float:
    """The bottom of a line's word in the largest type, a little under its baseline: what the distance from one line to
    the next is measured from, as tops move with the size of the type."""
    return max(line, key=_type)["bottom"]


def _lines(words) -> list[list[dict]]:
    """Words to lines, from top to bottom, each from left to right. The tallest words found the lines; a word belongs
    to the line whose extent covers most of its box, and more than OVERLAP of it: so the lowered 2 of CO2 and a raised
    footnote call stay in their line, and a figure set small stays in its row. Not a line LARGER times as tall as the
    word. And not a line that already holds a word at the same place from left to right, where the word is smaller (two
    small lines beside one tall word stay two) or stands on another baseline than that word (two rows printed over each
    other stay two). Nor a line that holds a phrase of the same type size on another baseline that the word's own phrase
    runs into (_phrases): a text box that begins half a line lower than the one beside it keeps its words
    (56K1144001 p.26), while cells that stand apart may differ in height."""
    phrase = _phrases(words)

    def mixes(o, w, height) -> bool:
        (a0, a1), (b0, b1) = phrase[id(o)], phrase[id(w)]
        return (height >= SMALLER * _height(o) and abs(o["bottom"] - w["bottom"]) > BASELINE * height
                and max(a0, b0) - min(a1, b1) < RUNS_ON * height)

    founded: list[tuple[float, float, list[dict]]] = []  # top and bottom of the founding word, and the words
    tops: list[tuple[float, int]] = []  # (top, index into founded), sorted
    tallest = 0.0
    for w in sorted(words, key=lambda w: (-round(_height(w), 1), w["top"], w["x0"])):
        height, best, most = _height(w), None, OVERLAP * _height(w)
        for _, i in tops[bisect_left(tops, (w["top"] - tallest, 0)):bisect_left(tops, (w["bottom"], 0))]:
            top, bottom, held = founded[i]
            covered = min(bottom, w["bottom"]) - max(top, w["top"])
            if covered <= most or bottom - top > LARGER * height:
                continue
            small = height < SMALLER * (bottom - top)
            if any(2 * (min(o["x1"], w["x1"]) - max(o["x0"], w["x0"])) > w["x1"] - w["x0"]
                   and (small or abs(o["bottom"] - w["bottom"]) > TOUCHING * height) for o in held):
                continue
            if any(mixes(o, w, height) for o in held):
                continue
            best, most = i, covered
        if best is None:
            insort(tops, (w["top"], len(founded)))
            founded.append((w["top"], w["bottom"], [w]))
            tallest = max(tallest, height)
        else:
            founded[best][2].append(w)
    return [_joined(sorted(founded[i][2], key=lambda w: w["x0"])) for _, i in tops]


def _phrases(words) -> dict[int, tuple[float, float]]:
    """id of a word -> the left and the right end of its phrase: words of one size on one baseline, no white of PHRASE
    between them."""
    def place(w):
        return round(w["bottom"], 1), round(_height(w), 1)
    ends: dict[int, tuple[float, float]] = {}
    for _, row in groupby(sorted(words, key=lambda w: (place(w), w["x0"])), key=place):
        parts: list[list[dict]] = []
        for w in row:
            if not parts or w["x0"] - parts[-1][-1]["x1"] >= PHRASE * _height(w):
                parts.append([])
            parts[-1].append(w)
        for part in parts:
            ends.update(dict.fromkeys(map(id, part), (part[0]["x0"], max(w["x1"] for w in part))))
    return ends


def _joined(line) -> list[dict]:
    """A line with each raised or lowered letter joined to the word it touches: "CO2", not "CO 2" (extract_words takes
    a letter on another baseline as a word of its own). The joined word keeps the box of its taller part, and its right
    edge is the farthest of the two."""
    out, edge = [line[0]], _height(line[0])  # edge: the height of the part at the right end of the word being built
    for w in line[1:]:
        last, height = out[-1], _height(w)
        small, large = sorted((edge, height))
        spaced = last["space_after"] or w["space_before"]
        if small < SMALLER * large and w["x0"] - last["x1"] < TOUCHING * large and not spaced:
            box = w if height > _height(last) else last
            out[-1] = {**box, "text": last["text"] + w["text"], "x0": last["x0"], "x1": max(last["x1"], w["x1"]),
                       "unread": last.get("unread", ()) + w.get("unread", ()),
                       "type": max(_type(last), _type(w)), "space_after": w["space_after"]}
        else:
            out.append(w)
        edge = height
    return out


def _gaps(lines, edge: float | None = None) -> list[tuple[float, float]]:
    """(type height, distance) for each line and the next line of its own size that runs under it: two columns set on
    other baselines do not make the distances of each other small. A distance that holds a whole empty line (EMPTY
    heights or more, below TRIPLE) is leading only where the text is set double: most of the lines above such distances
    are full, the first word of the next not fitting behind them under `edge`, the right edge of the page's text (its
    header and footer included). Else it is the space between a dating line and a signature, and does not count; nor
    does it without an edge (a column alone, whose right edge its own lines may not reach)."""
    if not lines:
        return []
    ordered = sorted(lines, key=_foot)
    space = _word_space(ordered) or 0.0
    out, wide, full = [], [], 0
    for i, line in enumerate(ordered):
        size, foot = _size(line), _foot(line)
        for below in ordered[i + 1:]:
            gap = _foot(below) - foot
            if gap >= TRIPLE * size:
                break
            if gap < 0.9 * size or abs(_size(below) - size) > 0.1 * size or not any(
                    a["x0"] < b["x1"] and b["x0"] < a["x1"] for a in line for b in below):
                continue
            if gap < EMPTY * size:
                out.append((size, gap))
            else:
                wide.append((size, gap))
                full += edge is not None and _full(line, below, edge, space)
            break
    return out + wide if 2 * full > len(wide) else out


def _pitch(gaps, size: float) -> float | None:
    """The smallest frequent distance between lines of this type height: the median of the first group of distances (one
    and those up to ALIKE times as large) that makes FREQUENT of them and two at least; or None. Where most distances of
    the height are double ones (EMPTY heights or more, counted by _gaps only in text set double), only those are looked
    at: the single ones are of something else on the page (a quote, a heading) and are not its leading."""
    near = sorted((height, gap) for height, gap in gaps if abs(height - size) <= 0.1 * size)
    double = [gap for height, gap in near if gap >= EMPTY * height]
    near = sorted(double) if 2 * len(double) > len(near) else sorted(gap for _, gap in near)
    for low in near:
        group = [gap for gap in near if low <= gap <= ALIKE * low]
        if len(group) >= max(2, FREQUENT * len(near)):
            return statistics.median(group)
    return None


def _full(above, below, edge: float, space: float) -> bool:
    """The first word of the line below would not fit behind the line above before `edge`."""
    return above[-1]["x1"] + space + below[0]["x1"] - below[0]["x0"] > edge


def _margins(lines) -> tuple[list[float], float]:
    """The right margins of justified text in these lines, where three lines or more end; and half the width the lines
    span, under which a line is a cell or a label and no line of running text."""
    ends = sorted(line[-1]["x1"] for line in lines)
    margins = [x for x, third in zip(ends, ends[2:]) if third - x <= FLUSH]
    return margins, (ends[-1] - min(line[0]["x0"] for line in lines)) / 2


def _runs_on(line, justified) -> bool:
    """A line of justified running text that does not end its paragraph: it fills its margin and is no short cell."""
    margins, half = justified
    return line[-1]["x1"] - line[0]["x0"] >= half and any(abs(line[-1]["x1"] - x) <= FLUSH for x in margins)


def _apart(above, below, justified, *measured) -> bool:
    """A blank line lies between the two lines: they are more than PARA pitches apart, with white of WHITE type heights
    or more between them. The pitch is that of the type of
    the upper line (the distance to the next line is its leading): of the first set of distances (_gaps) that has one
    (the column, then the page), else the height of the type itself. Where one line is more than LARGER times as tall
    as the other, one of them is a tall sign and no line of the text: the pitch is that of the lower type, and the
    distance is from top to top. A line of justified text (_runs_on, `justified`: the margins of the column or page) whose next
    is of its type size (within a tenth) and stands less than EMPTY type heights below runs on into it: no empty line
    fits there, however close the other type of that height on the page is set. A line of another size is a note or a
    heading, not the running on of this one."""
    size, tall = _size(above), max(_size(above), _size(below)) > LARGER * min(_size(above), _size(below))
    if tall:
        size = min(size, _size(below))
    pitch = next((found for gaps in measured if (found := _pitch(gaps, size))), size)
    level = _top if tall else _foot
    distance = level(below) - level(above)
    if not tall and distance < EMPTY * size and abs(_size(below) - size) <= 0.1 * size and _runs_on(above, justified):
        return False
    return distance > PARA * pitch and (tall or _top(below) - _foot(above) >= WHITE * size)


@dataclass(frozen=True)
class _Gutter:
    """A strip between two columns: from where the text on its left ends to where the text on its right starts, and
    where a line is cut (`at`): at the edge the column beside it is aligned on, at a drawn rule, or in the middle."""
    left: float
    right: float
    at: float
    drawn: bool = False  # a drawn vertical rule runs through it
    reach: tuple[float, float] | None = None  # from the top to the bottom of the drawn rule
    ends: float | None = None  # where the text before it ends at one x on SUPPORT lines of the page, if it does
    starts: float | None = None  # where the text after it starts at one x on SUPPORT lines of the page, if it does
    lines: int = 0  # how many lines of the page are evidence for it
    halves: bool = False  # the column beside it on its left is in one language, the one on its right in another (_halved)
    rule: tuple[float, float] | None = None  # of such a gutter: from the top to the bottom of the rule that parts them


def _em(words) -> float:
    """The page's own unit: the median height of its words (pdfplumber gives a word the height of its type)."""
    return statistics.median(w["bottom"] - w["top"] for w in words)


def _word_space(lines) -> float | None:
    """The median space between two words of a line in these lines."""
    gaps = [b["x0"] - a["x1"] for line in lines for a, b in zip(line, line[1:])]
    return statistics.median(gaps) if gaps else None


def _crosses(line, at: float) -> bool:
    """A word of the line runs through the cut: the line is a full-width line there (rule c)."""
    return any(w["x0"] < at < w["x1"] for w in line)


def _gap_at(line, at: float) -> float | None:
    """The space of the line at the cut, when it has words on both sides of it (and none through it)."""
    left = [w["x1"] for w in line if w["x1"] <= at]
    right = [w["x0"] for w in line if w["x0"] >= at]
    if not left or not right or _crosses(line, at):
        return None
    return min(right) - max(left)


def _through(line, at: float, unit: "_Unit") -> bool:
    """The line runs through the cut: a word of it does, or it has words on both sides less than FLOOR em apart (an
    ordinary space of a full-width line is no gutter, unless a drawn rule stands in it)."""
    gap = _gap_at(line, at)
    narrow = gap is not None and gap < FLOOR * unit.em - 0.01
    return _crosses(line, at) or (narrow and not any(_gap_at(line, x) == gap for x in _rule_cuts(line)))


@dataclass(frozen=True)
class _Unit:
    """The measures of a page's own text (of one reading direction)."""
    em: float  # the median height of its words: pdfplumber gives a word the height of its type
    space: float  # the median space between two words of a line


def _stands_out(line, at: float, unit: _Unit, factor: float = WIDE) -> bool:
    """The space of the line at the cut is wide on its own (at least FLOOR em and WIDE word spaces of the page) and WIDE
    times the spaces beside it (or `factor` times): the one between the last two words before it and the one between
    the first two after it; or it is no stretched space (_stretched). The stretched spaces of a justified line are all
    alike, so none of them stands out (56K1469001 p.114 and p.102, 56K1243008 p.50); the space between a label and its
    figure, or between two signatures, does. Only the spaces near it count, as the other column of the line may be set
    with other spaces."""
    gap = _gap_at(line, at)
    if gap is None or gap < max(FLOOR * unit.em, WIDE * unit.space) - 0.01:
        return False
    return all(gap >= factor * space for space in _spaces_beside(line, at)) or not _stretched(line, at)


def _spaces_beside(line, at: float) -> list[float]:
    """The space between the last two words before the cut, and the one between the first two after it."""
    before = [w for w in line if w["x1"] <= at]
    after = [w for w in line if w["x0"] >= at]
    return [max(pair[1]["x0"] - pair[0]["x1"], 0.0) for pair in (before[-2:], after[:2]) if len(pair) == 2]


def _stretched(line, at: float) -> bool:
    """The space at the cut is one of three spaces or more in a row on its line that are all alike (each within 1.25
    times the next): the stretched spaces of a justified line, which may lie next to the other column of the line set
    with other spaces. The cells of a table's heading are set apart by spaces alike too, but their words by ordinary
    spaces, so no three in a row (56K0450003 p.35, 56K0014001 p.85)."""
    spaces = [b["x0"] - a["x1"] for a, b in zip(line, line[1:])]
    k = next((i for i, (a, b) in enumerate(zip(line, line[1:])) if a["x1"] <= at <= b["x0"]), None)
    if k is None:
        return False
    alike = lambda x, y: max(x, y) <= 1.25 * max(min(x, y), 0.01)
    lo = hi = k
    while lo > 0 and alike(spaces[lo - 1], spaces[lo]):
        lo -= 1
    while hi < len(spaces) - 1 and alike(spaces[hi + 1], spaces[hi]):
        hi += 1
    return hi - lo + 1 >= 3


def _justified(line) -> bool:
    """The line's spaces, two or more, are all alike (the widest at most 1.25 times the narrowest): a justified line,
    whose stretched spaces are no gutter, where the line is a column of its own (56K1243008 p.50, 56K1469001 p.100). A
    row of figures is a table's, whatever its spaces."""
    spaces = [b["x0"] - a["x1"] for a, b in zip(line, line[1:])]
    if len(spaces) < 2 or all(_FIGURE.match(w["text"]) for w in line):
        return False
    return max(spaces) <= 1.25 * max(min(spaces), 0.01)


def _one_x(xs, t: float, least: int) -> set[int]:
    """The indexes of the largest group of values within t of each other, when it holds at least `least`; or none."""
    best: set[int] = set()
    for x in xs:
        group = {i for i, y in enumerate(xs) if x <= y <= x + t}
        if len(group) > len(best):
            best = group
    return best if len(best) >= least else set()


def _beside_rule(g: _Gutter, lines) -> bool:
    """A drawn rule of the gutter runs beside every one of these lines."""
    return g.drawn and g.reach is not None and all(_top(line) < g.reach[1] and max(w["bottom"] for w in line) > g.reach[0] for line in lines)


def _applies(g: _Gutter, lines, unit: _Unit) -> int:
    """How many lines of the band show the gutter (words on both sides, none through it), or 0 when the band does not
    take it. The band's own lines must show it as a division: a gutter of the page, measured on a table, is no column
    of the prose beside it, whose stretched spaces happen to lie there (56K1469001 p.114).

    A band in which at least SUPPORT lines leave the cut free, and no more than CROSSING of its lines run through it
    (those are its full-width lines), takes it when three quarters of the lines that show it, and two at least (or the
    one line that shows it: "a. ... b." over the answer under "a.", 56K1550001 p.85), are evidence: the text after
    the cut starts at one x, or the text before it ends at one x (to within ALIGN em, on three lines, or on all when
    fewer show it; not one word alone on each line that also ends, or starts, at one x), or the space stands out from
    the spaces beside it (_stands_out), or the line fills its columns to both aligned edges of the gutter (_fits). A smaller band takes it only when no line runs
    through it and every line that shows it is evidence: its space stands out, or it lies beside an edge of the gutter
    and is WIDE word spaces wide, or it fills its columns to both edges of a gutter both of whose edges the page aligns
    (two justified columns; the space at least FLOOR em); and the band shows it by a space that stands out on one line,
    by a space CLEAR times as wide as those beside it at an edge the page aligns
    (a bullet whose justified line ends at the gutter, above a line set apart from the other language, 56K1469001
    p.124), by two lines beside the same edge, or by a line that fills its columns. So a full-width line is not cut at one
    stretched space of a justified line, nor a short heading at an ordinary space ("PME .10."), nor a heading whose
    first line touches one edge and its second the other (56K1469001 p.127), nor two lines of prose that end by chance
    where a table's column ends (56K1469001 p.100). A drawn rule beside every line that shows the gutter, but those
    whose space stands out, is evidence enough."""
    crossing = sum(1 for line in lines if _through(line, g.at, unit))
    shown = [(line, gap) for line in lines if not _through(line, g.at, unit) and (gap := _gap_at(line, g.at)) is not None]
    if not shown:
        return 0
    t, floor = ALIGN * unit.em, FLOOR * unit.em - 0.01
    out = {i for i, (line, gap) in enumerate(shown) if _stands_out(line, g.at, unit)}
    # a drawn rule beside every line that shows the gutter and does not stand out: the heading of each column of a
    # coordination of articles above the rule, which starts under it (56K0289001 p.53)
    near = [line for i, (line, _) in enumerate(shown) if i not in out]
    ruled = bool(near) and _beside_rule(g, near)
    if len(lines) - crossing >= SUPPORT:
        if crossing > CROSSING * len(lines):
            return 0
        starts = [min(w["x0"] for w in line if w["x0"] >= g.at) for line, _ in shown]
        ends = [max(w["x1"] for w in line if w["x1"] <= g.at) for line, _ in shown]
        least = min(3, len(shown))  # two edges of stretched spaces meet by chance on a short paragraph; three do not
        after = [[w for w in line if w["x0"] >= g.at] for line, _ in shown]
        before = [[w for w in line if w["x1"] <= g.at] for line, _ in shown]
        # one word alone after the cut on each aligned line, ending at one x too, is pinned by the end of the lines: a
        # justified column whose lines end in "de" (56K1469001 p.102); one word alone before it, starting at one x too,
        # by their start
        aligned = [group for group, words, other in ((_one_x(starts, t, least), after, "x1"), (_one_x(ends, t, least), before, "x0"))
                   if not (all(len(words[i]) == 1 for i in group) and len(_one_x([words[i][0][other] for i in group], t, len(group))) == len(group))]
        evidence = out.union(*aligned) | {i for i, (line, _) in enumerate(shown) if _fits(g, line, unit)}
        return len(shown) if ruled or (len(evidence) >= min(2, len(shown)) and 4 * len(evidence) >= 3 * len(shown)) else 0
    if crossing:
        return 0
    wide = max(FLOOR * unit.em, WIDE * unit.space) - 0.01
    at_right = g.right if g.starts is None else g.starts
    at_left = g.left if g.ends is None else g.ends
    right = {i for i, (line, gap) in enumerate(shown) if gap >= wide and any(abs(w["x0"] - at_right) <= t for w in line)}
    left = {i for i, (line, gap) in enumerate(shown) if gap >= wide and any(abs(w["x1"] - at_left) <= t for w in line)}
    # beside an edge that the page aligns, with a space clearly wider than those beside it: the colophon of a bill,
    # each line a band of its own in small type (56K1734001 p.2)
    edge = {i for i in (right if g.starts is not None else set()) | (left if g.ends is not None else set())
            if _stands_out(shown[i][0], g.at, unit, CLEAR)}
    # a line that fills its columns to both aligned edges of a gutter of two justified columns is evidence on its own:
    # a line of two justified columns set apart as a band of its own because a dense table makes the page's pitch
    # small (56K1468001 p.25), where the gutter is narrower than the word spaces
    fits = {i for i, (line, _) in enumerate(shown) if _fits(g, line, unit)}
    if ruled:
        return len(shown)
    # a gutter that many lines of the page show holds for a paragraph of a line or two, one side of which is indented
    # (56K1822001 p.42), where the space is clearly wider than those beside it: a word of a justified line starts at the
    # edge of a table's column by chance (56K1469001 p.108)
    if g.lines >= STRONG and all(gap >= floor for _, gap in shown):
        clear = [gap >= CLEAR * max(_spaces_beside(line, g.at), default=0.0) for line, gap in shown]
        at_start = [g.starts is not None and any(abs(w["x0"] - g.starts) <= t for w in line) for line, _ in shown]
        at_end = [g.ends is not None and any(abs(w["x1"] - g.ends) <= t for w in line) for line, _ in shown]
        both = sum(s and e for s, e in zip(at_start, at_end))
        # two lines that fill both columns tell it too, where the first is stretched (56K1822001 p.44)
        if any(clear) and all(s and e or c and (s or e) for c, s, e in zip(clear, at_start, at_end)) or (
                both >= 2 and all(s or e for s, e in zip(at_start, at_end))):
            return len(shown)
    if len(out | right | left | fits) < len(shown):
        return 0
    return len(shown) if out or edge or len(right) >= 2 or len(left) >= 2 or fits else 0


def _runs(g: _Gutter, lines, unit: _Unit) -> list[tuple[int, int, int]]:
    """The parts of a band that does not take the gutter as a whole, but whose consecutive lines leave it free and take
    it: (first line, end, lines that show it). A part of fewer than SUPPORT lines needs two lines that show it, or one
    whose space there is LONE em wide and CLEAR times as wide as the spaces beside it ("a. ... doit  b. ..." under a
    question of a form, 56K1958001 p.79). This is the horizontal cut of an XY cut: a full-width question above "a. | b."
    rows of a form (56K1550001 p.85), each row of answers alone between two questions (56K1036001 p.24)."""
    out, start = [], None
    for i, line in enumerate([*lines, None]):
        if line is not None and not _through(line, g.at, unit):
            start = i if start is None else start
            continue
        if start is not None and (start, i) != (0, len(lines)):
            n = _applies(g, lines[start:i], unit)
            lone = n == 1 and any((_gap_at(line, g.at) or 0) >= LONE * unit.em and _stands_out(line, g.at, unit, CLEAR)
                                  for line in lines[start:i])
            if n >= 2 or lone or (n and i - start >= SUPPORT):
                out.append((start, i, n))
        start = None
    return out


def _fits(g: _Gutter, line, unit: _Unit) -> bool:
    """The line fills its columns to both aligned edges of a gutter of two justified columns (both its edges aligned on
    the page), with a space of FLOOR em at least."""
    t, gap = ALIGN * unit.em, _gap_at(line, g.at)
    return (g.ends is not None and g.starts is not None and gap is not None and gap >= FLOOR * unit.em - 0.01
            and any(abs(w["x0"] - g.starts) <= t for w in line) and any(abs(w["x1"] - g.ends) <= t for w in line))


def _support(g: _Gutter, band, unit: _Unit) -> tuple[int, int, bool]:
    """The lines of the band that are evidence for the gutter: (count, lines that fit it, whether a part of SUPPORT
    free lines or more takes it). All the lines that show it count in the band, or in a part of it, that takes it with
    SUPPORT lines or more that leave it free (the "a. | b." rows of a form and the paragraphs under them, 56K1550001
    p.85); in a smaller band or part that takes it, only the lines whose space there is at least WIDE word spaces of
    the page and lies beside an edge of the gutter. The lines of a smaller part that fill its columns to both aligned
    edges (_fits) are counted apart: they support a gutter that a larger part takes (two justified columns 6 pt apart
    whose left one has only a few lines on the page, 56K1379001 p.163). Edges that line up by chance on a few lines of
    justified prose, at its stretched spaces, are no gutter; nor is a strip that only happens to lie inside the wide
    space of centred titles, or the edges of four identical vote sentences, one under each article heading
    (56K1243008 p.50)."""
    wide, t = max(FLOOR * unit.em, WIDE * unit.space), ALIGN * unit.em

    def evidence(lines) -> tuple[int, int, bool]:
        if sum(1 for line in lines if not _through(line, g.at, unit)) >= SUPPORT:
            return sum(1 for line in lines if not _through(line, g.at, unit) and _gap_at(line, g.at) is not None), 0, True
        free = [line for line in lines if not _through(line, g.at, unit)]
        return (sum(1 for line in free if (gap := _gap_at(line, g.at)) is not None and gap >= wide and (
                    any(abs(w["x0"] - g.right) <= t for w in line) or any(abs(w["x1"] - g.left) <= t for w in line))),
                sum(1 for line in free if _fits(g, line, unit)), False)
    parts = [band] if _applies(g, band, unit) else [band[s:e] for s, e, _ in _runs(g, band, unit)]
    found = [evidence(part) for part in parts]
    return sum(f[0] for f in found), sum(f[1] for f in found), any(f[2] for f in found)


def _chains(items, key, step: float):
    """Items sorted by key, grouped where each key lies within `step` of the one before (and the group spans at most
    two steps)."""
    group: list = []
    for item in sorted(items, key=key):
        if group and (key(item) - key(group[-1]) > step or key(item) - key(group[0]) > 2 * step):
            yield group
            group = []
        group.append(item)
    if group:
        yield group


def _strip(group, side: int, floor: float) -> tuple[float, float]:
    """The strip that the spaces of a group share. In a group of STRONG lines the far edge of up to CROSSING of them may
    lie within it where the strip is narrower than the floor without that: one label as long as its column is wide
    (56K0484001 p.15). In four loosely set lines of prose three spaces meet at one place by chance."""
    lefts, rights = sorted((g[1] for g in group), reverse=True), sorted(g[2] for g in group)
    for skip in range(int(CROSSING * len(group)) + 1 if len(group) >= STRONG else 1):
        left, right = lefts[skip if side == 2 else 0], rights[skip if side == 1 else 0]
        if right - left >= floor:
            return left, right
    return lefts[0], rights[0]


def _page_gutters(bands, unit: _Unit, rules=()) -> list[_Gutter]:
    """The gutters of a page (of one reading direction), measured against its own text (rules a, b, d).

    A gutter is a strip at least FLOOR em wide, on float coordinates, that the lines it divides leave free, on at least
    SUPPORT lines of the page counted over the bands that take it, and with evidence that it divides columns: the
    words after it start at one x (a column aligned on its left edge), or the words before it end at one x (a justified
    column, figures aligned on their right), to within ALIGN em; or a drawn vertical rule runs through it. A strip as
    narrow as 6 pt between justified columns whose word spaces are wider is found this way (56K1620001 p.481), and a
    river of wide spaces in justified prose is not, as its edges drift. Every gutter of the page is tried on every band
    and on every part of a band left after its full-width lines are cut out, so a column's own sub-columns are found too
    (the "a. | b." rows of an impact-analysis form)."""
    lines = [line for band in bands for line in band]
    em = unit.em
    gaps = [(i, a["x1"], b["x0"]) for i, line in enumerate(lines) for a, b in zip(line, line[1:]) if b["x0"] - a["x1"] >= FLOOR * em]
    t = ALIGN * em

    def told_by(i: int, left: float, right: float):
        """A line, or its text where the space is a stretched one: a justified sentence printed four times under four
        headings has its spaces at the same places and is one piece of evidence (56K1378029 p.31). So are equal
        rows of four or more cells set at even distances (the amounts "1 1 1 0 0 0", 56K1281001 p.16)."""
        return " ".join(w["text"] for w in lines[i]) if _stretched(lines[i], (left + right) / 2) else i
    groups = [(side, group) for side in (1, 2)  # 1: the text before ends at one x; 2: the text after starts at one x
              for group in _chains(gaps, lambda g: g[side], t) if len({told_by(*g) for g in group}) >= SUPPORT]
    candidates = []  # (lines that show it, gutter)
    for side, group in sorted(groups, key=lambda sg: -len(sg[1])):
        left, right = _strip(group, side, FLOOR * em)
        if right - left >= FLOOR * em:
            candidates.append((len(group), _Gutter(left, right, (left + right) / 2, ends=left if side == 1 else None,
                                                   starts=right if side == 2 else None)))
    for x, top, bottom in rules:
        if bottom - top < 2 * em:  # a rule beside one line is a sign within the line
            continue
        beside = [i for i, line in enumerate(lines) if _top(line) < bottom and max(w["bottom"] for w in line) > top]
        group = [g for g in gaps if g[1] < x < g[2] and g[0] in beside]
        if group and sum(1 for i in beside if _crosses(lines[i], x)) <= CROSSING * len(beside):
            candidates.append((len(group), _Gutter(max(g[1] for g in group), min(g[2] for g in group), x, True, (top, bottom))))
    merged: list[_Gutter] = []
    for _, g in sorted(candidates, key=lambda c: -c[0]):
        k = next((k for k, m in enumerate(merged) if g.left < m.right and m.left < g.right), None)
        if k is None:
            merged.append(g)
            continue
        m = merged[k]
        left, right = max(g.left, m.left), min(g.right, m.right)
        if right - left >= FLOOR * em:  # both edges aligned, or an edge and a rule: the strip they share
            at = g.at if g.drawn else m.at if m.drawn else (g.at + m.at) / 2
            reaches = [r for r in (g.reach, m.reach) if r]
            reach = (min(r[0] for r in reaches), max(r[1] for r in reaches)) if reaches else None
            # an aligned edge stays only where it is an edge of the strip the two share
            ends = next((e for e in (m.ends, g.ends) if e is not None and abs(e - left) <= t), None)
            starts = next((e for e in (m.starts, g.starts) if e is not None and abs(e - right) <= t), None)
            merged[k] = _Gutter(left, right, min(max(at, left), right), g.drawn or m.drawn, reach, ends, starts)
    def support(g) -> int:
        found = [_support(g, band, unit) for band in bands]
        return sum(f[0] for f in found) + (sum(f[1] for f in found) if any(f[2] for f in found) else 0)
    placed = [g if g.drawn else _placed(g, lines, t) for g in merged]
    found = sorted((replace(g, lines=n) for g in placed if (n := support(g)) >= SUPPORT or g.drawn), key=lambda g: g.at)
    return _halved(found, lines, unit, rules)


def _halved(gutters, lines, unit: _Unit, rules) -> list[_Gutter]:
    """The gutters of a page, the one between its two languages marked, if there is one: text in one language before it and
    in another after it, on SUPPORT lines or more where it has a rule, on STRONG without, that show no other gutter. The
    label, the figures and the translated label of a table's row show two, and its figures belong to the labels. Its rule
    is the longest one drawn in it."""
    alone: list[list] = [[] for _ in gutters]
    for line in lines:
        shown = [k for k, g in enumerate(gutters) if not _through(line, g.at, unit) and _gap_at(line, g.at) is not None]
        if len(shown) == 1:
            alone[shown[0]].append(line)
    if not gutters:
        return []
    k = max(range(len(gutters)), key=lambda k: len(alone[k]))
    g = gutters[k]
    if len(alone[k]) < (SUPPORT if g.drawn else STRONG):
        return gutters
    before, after = (detect_language(" ".join(w["text"] for line in alone[k] for w in line if (w["x0"] < g.at) == left)) for left in (True, False))
    if "und" in (before, after) or before == after:
        return gutters
    rule = max(((top, bottom) for x, top, bottom in rules if g.left <= x <= g.right), key=lambda r: r[1] - r[0], default=None)
    return [*gutters[:k], replace(g, halves=True, rule=rule), *gutters[k + 1:]]


def _beside(rule, lines) -> bool:
    """The rule (top, bottom), if there is one, runs from above these lines to below them."""
    return rule is not None and rule[0] < _top(lines[0]) and _foot(lines[-1]) < rule[1]


def _translated(g: _Gutter, lines) -> bool:
    """The rule between the two languages of a page parts two tables: it runs from above these lines to below them, and
    most lines with figures have the same ones on both sides, with text before them on both sides or on neither
    (56K1405009 p.6). A table across the page has others, also where the rule runs through it (56K0855001 p.14), or the
    same amount for every year and its labels at its two ends."""
    if not _beside(g.rule, lines):
        return False

    def cells(words):  # the figures, and whether text stands before them
        figures = [w["text"] for w in words if _FIGURE.match(w["text"])]
        return figures, bool(figures) and words[0]["text"] != figures[0]
    sides = [[cells([w for w in line if (w["x0"] < g.at) == left]) for left in (True, False)] for line in lines]
    told = [left == right for left, right in sides if left[0] or right[0]]
    return 2 * sum(told) > len(told)


def _staggered(g: _Gutter, lines, unit: _Unit) -> bool:
    """The gutter between the two languages of a page (_halved) parts a band none of whose lines has words on both
    sides of it, where the whole lines on each side stand beside those on the other: two headings set a few points apart
    (56K0674004 p.3), or the drawn rule between the languages beside all of them (56K1379005 p.17). Other text that only
    follows lower down on the other side is no column. Lines that alternate between the sides are two columns (56K0671002
    p.4, French and Dutch in turn), and so, wrongly, would be a signature block set that way; none is known."""
    if not g.halves:
        return False
    for through, run in groupby(lines, key=lambda line: _through(line, g.at, unit)):
        run = [] if through else [line for line in run if any(c.isalnum() for w in line for c in w["text"])]  # no asterisks
        left, right = [line for line in run if line[0]["x0"] < g.at], [line for line in run if line[0]["x0"] >= g.at]
        if left and right and (_beside(g.rule, run) or _top(left[0]) < _foot(right[-1]) and _top(right[0]) < _foot(left[-1])):
            return True
    return False


def _placed(g: _Gutter, lines, t: float) -> _Gutter:
    """The gutter with its cut where the fewest lines run through it: in the middle of the strip, or just beside an edge
    that the page aligns. A label longer than the others reaches past the middle, and the answers beside it still start
    at one x (56K0484001 p.15)."""
    places = [g.at] + ([g.starts - t] if g.starts is not None else []) + ([g.ends + t] if g.ends is not None else [])
    return min((replace(g, at=at) for at in places if g.left < at < g.right or at == g.at),
               key=lambda moved: sum(1 for line in lines if _crosses(line, moved.at)))


def _continued(g: _Gutter, lines, unit: _Unit) -> bool:
    """Whether a band goes on in the two columns of the page before: the last lines of a text in two languages, alone on
    the next page, are too few to show a gutter themselves (56K1620001 p.518). g: a gutter of that page both of whose
    edges it aligns. No line runs through it, every line with words on both sides touches one of its edges or stands out there, and one line
    fills both columns with a space clearly wider than those beside it, and stands out or has a second line with it that
    touches an edge: one line of prose fits the edges by chance, two do not."""
    if any(_through(line, g.at, unit) for line in lines):
        return False
    t, shown = ALIGN * unit.em, [line for line in lines if _gap_at(line, g.at) is not None]
    fits = [line for line in shown if _fits(g, line, unit)]
    touch = [line for line in lines if any(abs(w["x0"] - g.starts) <= t or abs(w["x1"] - g.ends) <= t for w in line)]
    return (any(_gap_at(line, g.at) >= CLEAR * max(_spaces_beside(line, g.at), default=0.0) for line in fits)
            and all(any(line is other for other in touch) or _stands_out(line, g.at, unit, CLEAR) for line in shown)
            and (len(touch) >= 2 or _stands_out(fits[0], g.at, unit, CLEAR)))


def _after_text(g: _Gutter, lines) -> bool:
    """Text stands before the gutter, three words or more on SUPPORT lines: no list marks or numbers of footnotes."""
    return sum(1 for line in lines if _gap_at(line, g.at) is not None and sum(1 for w in line if w["x1"] <= g.at) >= 3) >= SUPPORT


def _free_strips(lines, allowed: int) -> list[tuple[float, float]]:
    """The strips inside a band that at most `allowed` of its lines touch, on float coordinates."""
    events = []
    for line in lines:
        spans: list[list[float]] = []
        for w in line:  # the words of a line as runs of ink, so that a line counts once where it touches
            if spans and w["x0"] <= spans[-1][1]:
                spans[-1][1] = max(spans[-1][1], w["x1"])
            else:
                spans.append([w["x0"], w["x1"]])
        for a, b in spans:
            events += [(a, 1), (b, -1)]
    events.sort()
    strips, depth, start = [], 0, None
    lo, hi = events[0][0], events[-1][0]
    for x, step in events:
        depth += step
        if depth <= allowed and start is None:
            start = x
        elif depth > allowed and start is not None:
            if lo < start and x > start:
                strips.append((start, x))
            start = None
    return [(a, b) for a, b in strips if b < hi]


def _own_gutters(lines, unit: _Unit, alone: bool = False) -> list[_Gutter]:
    """Gutters a band, or a column of a band, finds by itself, besides the page's. A strip is free on every line, or,
    on a band of SUPPORT lines or more, on all but CROSSING of them, and at least WIDE word spaces wide (and FLOOR em);
    the word space is that of these lines or of the page, the smaller (the notes at the foot of a page are set
    smaller). With SUPPORT lines or more, two lines with words on both sides of the strip and SUPPORT lines that leave
    its middle free make it a gutter, with no aligned edge needed: footnote numbers beside their notes, a table's
    labels beside right-aligned figures. With fewer lines (rule b), no line that shows it is justified, its spaces all
    alike (_justified; the cells of a table's heading are set apart by spaces alike too, but its words by ordinary
    spaces, 56K0014001 p.85), and at least two of its lines have words on both sides, and the words after it
    start at one x, or those before end at one x: two lines of a signature beside its translation; or, on a band of one
    to three lines (`alone`), the strip is LONE em wide: the heading of a slide, its source on the left and its number
    on the right. Two lines of justified prose whose words end at one x by chance, beside a space no wider than the
    others, are not cut (56K1469001 p.100). A heading wrapped over two lines, with a 9 pt space on one of them, is no longer cut into three
    columns (56K0191004 p.4), nor a justified line whose stretched spaces are all two em wide (56K1243008 p.50)."""
    space = _word_space(lines)
    if space is None:
        return []
    wide, t = max(FLOOR * unit.em, WIDE * min(space, unit.space or space)), ALIGN * unit.em
    out = []
    long = len(lines) >= SUPPORT
    strips = set(_free_strips(lines, 0))  # free on every line; on a long band also on all but CROSSING of its lines
    if long:
        strips |= set(_free_strips(lines, int(CROSSING * len(lines))))
    for left, right in sorted(strips):
        at = (left + right) / 2
        shown = [line for line in lines if _gap_at(line, at) is not None]
        ends = [max((w["x1"] for w in line if w["x1"] <= at), default=0.0) for line in shown]
        starts = [min((w["x0"] for w in line if w["x0"] >= at), default=0.0) for line in shown]
        if (not long and len(shown) >= 2 and right - left >= FLOOR * unit.em and max(starts) - min(starts) <= t and max(ends) - min(ends) <= t
                and any(_gap_at(line, at) >= 2 * max(_spaces_beside(line, at), default=right) for line in shown)):
            # two lines that fill two columns, the first of them stretched (56K1532001 p.153)
            out.append(_Gutter(left, right, at, ends=left, starts=right))
            continue
        if right - left < wide:
            continue
        if long:
            free = sum(1 for line in lines if not _crosses(line, at))
            if len(shown) >= 2 and free >= SUPPORT:
                out.append(_Gutter(left, right, at))
            elif (len(shown) == 1 and free == len(lines) and _stands_out(shown[0], at, unit) and not _stretched(shown[0], at)
                  and len(_one_x([max(w["x1"] for w in line if w["x1"] <= at) for line in lines if line[0]["x1"] <= at], t, SUPPORT)) >= SUPPORT):
                # one short cell beside a justified column, whose lines end at one x: "Opgeheven" in the table of
                # articles changed (56K1182001 p.169)
                out.append(_Gutter(left, right, at))
            continue
        if any(_justified(line) for line in shown):
            continue  # the stretched spaces of a justified line, which two lines may put at one x by chance
        if alone and shown and right - left >= max(LONE * unit.em, wide):
            out.append(_Gutter(left, right, at))
            continue
        if len(shown) < 2:
            continue
        if max(starts) - min(starts) <= t:
            out.append(_Gutter(left, right, min(starts) - t))
        elif max(ends) - min(ends) <= t:
            out.append(_Gutter(left, right, max(ends) + t))
    return out


def _marks_with_text(leaves, unit: _Unit) -> list:
    """The columns of a band, with a list mark alone in its cell, or LONE em behind the text in it, moved to the text in
    the next one ("b." between the answers of two columns whose other lines show no gutter before it, 56K1571001 p.94). A
    dash, a point or a percent sign alone is a cell of a table or the end of another cell's line, and stays, and so does
    a mark that a drawn rule parts from the next cell, or a letter or number in a column that holds texts too."""
    held = [any(leaf) for leaf in leaves]
    leaves = [list(leaf) for leaf in leaves]
    for left, right in zip(leaves, leaves[1:]):
        alone = all(_is_mark(cell) for cell in left if cell)
        for i, (cell, after) in enumerate(zip(left, right)):
            if len(cell) > 1 and cell[-1]["x0"] - cell[-2]["x1"] >= LONE * unit.em:
                text, cell = cell[:-1], cell[-1:]
            else:
                text = []
            if not (after and _is_list_mark(cell)):
                continue
            sign = len(cell[0]["text"]) == 1 and not cell[0]["text"].isalnum()  # a bullet or an arrow opens a text wherever it is
            ruled = any(cell[-1]["x1"] - RULE_WIDTH <= x <= after[0]["x0"] + RULE_WIDTH for x in _rule_cuts(cell))
            if (text or alone or sign) and not ruled and not _is_mark(after) \
                    and not _MARK.match(after[0]["text"]) and not _FIGURE.match(after[0]["text"]):
                left[i], right[i] = text, cell + after
    return [leaf for leaf, had in zip(leaves, held) if any(leaf) or not had]


def _cells(line, gutters):
    """The words of a line in the columns the gutters make: a word goes right of a cut when it starts at or after it."""
    cells = [[] for _ in range(len(gutters) + 1)]
    for w in line:
        cells[sum(1 for g in gutters if w["x0"] >= g.at)].append(w)
    return cells


def _is_mark(cell) -> bool:
    """A list mark alone in its cell, its sign possibly set apart ("002 :" in the list of documents of a cover,
    56K1619009 p.1)."""
    return 1 <= len(cell) <= 2 and bool(_MARK.match("".join(w["text"] for w in cell)))


def _is_list_mark(cell) -> bool:
    """A mark that can only open a text: no dash, point or other sign, and no abbreviation ("(NCIA)")."""
    text = "".join(w["text"] for w in cell)
    return _is_mark(cell) and text not in DASHES and unicodedata.category(text[0]) != "Sc" and not re.fullmatch(r"\([A-Z]{2,}\)", text)


def _is_figure(cell) -> bool:
    """One figure in a cell of at most three words ("1 208", "- 343", "12 %"); a line listing codes is no figure."""
    if len(cell) > 3:
        return False
    text = " ".join(w["text"] for w in cell)
    return bool(_FIGURE.match(text)) and (sum(ch.isdigit() for ch in text) >= 3 or bool(re.search(r"\d[.,]\d", text)))


def _without_marks(gutters, lines, unit: _Unit) -> list[_Gutter]:
    """The gutters, less those whose column on their left holds nothing but list marks ("1.", "a)", "-") on the lines
    that do not run through it: a mark and its text are one paragraph."""
    gutters = sorted(gutters, key=lambda g: g.at)
    out = []
    for k, g in enumerate(gutters):
        start = gutters[k - 1].at if k else float("-inf")
        cells = [[w for w in line if start <= w["x0"] < g.at] for line in lines if not _through(line, g.at, unit)]
        if not all(_is_mark(cell) for cell in cells if cell):
            out.append(g)
    return out


def _distinct(gutters, lines, unit: _Unit) -> list[_Gutter]:
    """The gutters of a band less those that no line shows apart from a stronger one: where every space at the cut also
    holds the cut of a gutter shown on more lines, the cut divides nothing (the indent of a numbered list, promoted
    to the page, met in the wide space between two centred titles, 56K0949009 p.1)."""
    def gap(line, at):
        left = [w["x1"] for w in line if w["x1"] <= at]
        right = [w["x0"] for w in line if w["x0"] >= at]
        return (max(left), min(right)) if left and right and not _through(line, at, unit) else None
    kept: list[_Gutter] = []
    for g in sorted(gutters, key=lambda g: -_applies(g, lines, unit)):
        spaces = [sp for line in lines if (sp := gap(line, g.at))]
        if any(not any(a < k.at < b for k in kept) for a, b in spaces):
            kept.append(g)
    return sorted(kept, key=lambda g: g.at)


def _rule_cuts(line) -> list[float]:
    """Where drawn vertical rules stand beside a line, or in it (_page_blocks marks them)."""
    return line[0].get("rules", ()) if line else ()


def _all_near(xs, others) -> bool:
    """Whether each of these places is within RULE_WIDTH of one of the others (sorted)."""
    return all((k := bisect_left(others, x - RULE_WIDTH)) < len(others) and others[k] <= x + RULE_WIDTH for x in xs)


def _ruled(lines) -> list[tuple[int, int, list[_Gutter]]]:
    """The lines of a column in runs (first, end, gutters): those that the same drawn rules stand beside, none of which
    runs through a line of the run, with a gutter at each rule that parts two words of a line; and the lines between."""
    out: list[tuple[int, int, list[_Gutter]]] = []
    start, cuts = 0, []
    for i, line in enumerate(lines):
        xs = sorted(x for x in _rule_cuts(line) if not _crosses(line, x))
        same = i > start and _all_near(cuts, xs) and _all_near(xs, cuts)
        if i > start and not same:
            out.append((start, i, cuts))
            start = i
        cuts = cuts if same else xs
    out.append((start, len(lines), cuts))
    made = [(s, e, [_Gutter(x, x, x, True) for x in xs if any(_gap_at(line, x) is not None for line in lines[s:e])]) for s, e, xs in out]
    joined = made[:1]
    for s, e, gutters in made[1:]:  # what no rule parts stays together
        if not gutters and not joined[-1][2]:
            joined[-1] = joined[-1][0], e, []
        else:
            joined.append((s, e, gutters))
    return joined


def _ruled_rows(lines, gutters, unit: _Unit) -> list[tuple[int, int, list[_Gutter]]]:
    """The lines of a band in runs, when drawn rules part words of some of them that no gutter of the band parts: the
    rows of a table between the two columns of text above and under it (56K0855001 p.12). Each run of such rows with its
    rules and the gutters of the band that part other words of it; the other runs with none. Empty when the gutters of
    the band part all that the rules do."""
    def new(x, run) -> bool:
        """A line of the run has a space at the rule that holds no gutter of the band."""
        for line in run:
            if _gap_at(line, x) is not None:
                left, right = max(w["x1"] for w in line if w["x1"] <= x), min(w["x0"] for w in line if w["x0"] >= x)
                if not any(left <= g.at <= right for g in gutters):
                    return True
        return False
    out: list[tuple[int, int, list[_Gutter]]] = []
    for s, e, cuts in _ruled(lines):
        run = lines[s:e]
        if any(new(c.at, run) for c in cuts):
            rest = [g for g in gutters if not any(_crosses(line, g.at) for line in run)]
            out.append((s, e, _without_marks(_distinct([*cuts, *rest], run, unit), run, unit)))
        elif out and not out[-1][2]:
            out[-1] = out[-1][0], e, []
        else:
            out.append((s, e, []))
    return out if any(cuts for _, _, cuts in out) else []


def _sub_columns(cells, unit: _Unit, short: bool = False) -> list[list[list[dict]]]:
    """A column (its words on each line of the band, possibly none) and the sub-columns it holds, searched for its own
    gutters (rule d): the "a. | b." rows of an impact-analysis form beside a question. Each sub-column is searched
    again. A gutter of a column is taken only where no line of the column runs through it. In a band of one to three
    lines (`short`) a space of LONE em divides a column too: "De griffier,  De voorzitter," over the signatures of each
    language (56K1089001 p.18); no more than 0.4 did, which divided such a band at any space of 8 pt."""
    lines = [cell for cell in cells if cell]
    if not lines:
        return [cells]
    gutters = _without_marks([g for g in _own_gutters(lines, unit, alone=short) if _applies(g, lines, unit)
                              and not any(_through(line, g.at, unit) for line in lines)], lines, unit)
    if not gutters:
        runs = _ruled(lines)
        if len(runs) > 1 or not runs[0][2]:
            return [cells]
        gutters = runs[0][2]
    split = [_cells(cell, gutters) for cell in cells]
    return [leaf for c in range(len(gutters) + 1) for leaf in _sub_columns([parts[c] for parts in split], unit, short)]


def _band_cells(lines, page: list[_Gutter], unit: _Unit, given: list[_Gutter] | None = None):
    """Yield (columns, [lines per column], [whether each column is a table]) for a band: the page's gutters the band
    takes (or, when it takes none, its own), its full-width lines cut out (each read again with the gutters it does
    not run through) and the parts between them read again; or, when the band takes no gutter as a whole, the part of
    it that takes one cut out: an XY cut. Then each column is searched for its own sub-columns. The columns of one
    language (_language_groups) one of which holds figures are a table (rule e, a definition): they are read row by
    row as one column, the cells of a row separated by a tab; the columns of another language stay apart. `given`: the
    gutters of the band a full-width line was cut out of, that the line leaves a space at: it takes them with no
    evidence of its own (the heading of a table, its cells set apart by spaces alike, 56K0014001 p.85)."""
    gutters = given or _without_marks(_distinct([g for g in page if _applies(g, lines, unit)], lines, unit), lines, unit)
    if not gutters:
        gutters = [g for g in page if _staggered(g, lines, unit)]
    if not gutters:
        gutters = _without_marks([g for g in _own_gutters(lines, unit, alone=True) if _applies(g, lines, unit)], lines, unit)
    if given is None and (runs := _ruled_rows(lines, gutters, unit)):
        for s, e, cuts in runs:
            yield from _band_cells(lines[s:e], page, unit, cuts or gutters)
        return
    if not gutters:
        # the band takes no gutter: a run of its lines may (a question above "a. | b." answers), at a gutter of the page
        # or at a strip of the band LONE em wide that all but CROSSING of its lines, at least one, leave free (a label
        # beside its answer under the full-width heading of a form, 56K0569001 p.74)
        lone = [_Gutter(left, right, (left + right) / 2)
                for left, right in _free_strips(lines, max(1, int(CROSSING * len(lines)))) if right - left >= LONE * unit.em]
        # the run that most lines show is cut out first: the rows of a form at its gutter before a list number beside
        # its text on one line (56K1156001 p.15); of runs shown alike, the first gutter's, from the left (the cells of a
        # form's row of boxes under the line above it, 56K1550001 p.80)
        runs = [(n, -k, s, e) for k, (s, e, n) in enumerate((s, e, n) for g in [*page, *lone] for s, e, n in _runs(g, lines, unit)
                                                           if _without_marks([g], lines[s:e], unit))]
        if runs:
            *_, s, e = max(runs)
            for part in (lines[:s], lines[s:e], lines[e:]):
                if part:
                    yield from _band_cells(part, page, unit)
            return
        ruled = _ruled(lines)
        if len(ruled) > 1:
            for s, e, _ in ruled:
                yield from _band_cells(lines[s:e], [], unit)
            return
        gutters = ruled[0][2]
        if not gutters:
            yield 1, [lines], [False]
            return
    crossing = [i for i, line in enumerate(lines) if any(_through(line, g.at, unit) for g in gutters)]
    if crossing:
        start = 0
        for i in crossing + [len(lines)]:
            if lines[start:i]:
                yield from _band_cells(lines[start:i], page, unit)
            if i < len(lines):
                free = [g for g in page if not _through(lines[i], g.at, unit)]
                yield from _band_cells([lines[i]], free, unit, [g for g in gutters if g in free and _gap_at(lines[i], g.at) is not None])
            start = i + 1
        return
    split = [_cells(line, gutters) for line in lines]
    parts_of = [_sub_columns([parts[c] for parts in split], unit, len(lines) < SUPPORT) for c in range(len(gutters) + 1)]
    half = [sum(_translated(g, lines) for g in gutters[:c]) for c, found in enumerate(parts_of) for _ in found]  # of each column
    leaves = _marks_with_text([leaf for found in parts_of for leaf in found], unit)
    columns, tables = [], []
    groups = []
    for _, side in groupby(range(len(leaves)), key=half.__getitem__):  # two tables, one for each language
        side = list(side)
        groups += [[side[k] for k in group] for group in _language_groups([[cell for cell in leaves[i] if cell] for i in side])]
    for group in groups:
        cols = [[cell for cell in leaves[k] if cell] for k in group]
        # a column of figures, or (a row of a table alone between blank lines) two columns that hold nothing else
        if len(cols) > 1 and (
                any(len(figures := [cell for cell in col if _is_figure(cell)]) >= 2 and 2 * len(figures) >= len(col) for col in cols)
                or sum(1 for col in cols if col and all(_is_figure(cell) for cell in col)) >= 2):
            rows = [[{"text": " ".join(w["text"] for w in cell), "x0": cell[0]["x0"], "x1": cell[-1]["x1"],
                      "top": min(w["top"] for w in cell), "bottom": max(w["bottom"] for w in cell),
                      "type": max(_type(w) for w in cell), "space_before": True, "space_after": True,
                      "unread": tuple(g for w in cell for g in w.get("unread", ()))}
                     for cell in (leaves[k][i] for k in group) if cell] for i in range(len(lines))]
            columns.append([row for row in rows if row])
            tables.append(True)
        else:
            columns += cols
            tables += [False] * len(cols)
    yield len(columns), columns, tables


def _language_groups(columns) -> list[list[int]]:
    """The columns of a band in groups of one language each, for rule e: a table is read row by row within a group,
    never across two languages (56K1468001 p.4: the contents in Dutch and in French side by side, each entry with its
    page number). The language of a column is told by detect_language on all its words. A column that cannot be told
    (figures, codes, footnote numbers) goes with a language column on the side the band starts with: with the one on
    its left when the band begins with a language column (an entry and its page number), with the one on its right when
    it begins with a column that cannot be told (a footnote number and its note); at the end of the band, with the last
    group. With fewer than two languages the band is one group."""
    languages = [detect_language(" ".join(w["text"] for line in col for w in line)) for col in columns]
    if len({lang for lang in languages if lang != "und"}) < 2:
        return [list(range(len(columns)))]
    if languages[0] == "und":  # read from the right: each column that cannot be told goes with the language after it
        return [[len(columns) - 1 - k for k in reversed(group)] for group in reversed(_left_groups(languages[::-1]))]
    return _left_groups(languages)


def _left_groups(languages) -> list[list[int]]:
    """Groups of column indexes: a told language opens a new group when the group so far holds another one; a column
    that cannot be told joins the group on its left."""
    groups: list[list[int]] = [[]]
    current = None
    for k, lang in enumerate(languages):
        if lang != "und" and current not in (None, lang):
            groups.append([])
        if lang != "und":
            current = lang
        groups[-1].append(k)
    return groups


def _paragraphs(col_lines, page_gaps, edge: float):
    """The lines of a column in paragraphs. `edge`: the right edge of the page's text, under which the column's own double
    distances are counted (_gaps)."""
    own, justified = _gaps(col_lines, edge), _margins(col_lines)
    para: list = []
    for line in col_lines:
        if para and _apart(para[-1], line, justified, own, page_gaps):
            yield para
            para = []
        para.append(line)
    yield para


def _block(page_no, band, column, columns, role, para, turn=0, page_box=None, sep=" ") -> BlockRec:
    """A block from its lines; `sep` joins the items of a line: words, or the cells of a table row (a tab)."""
    text = "\n".join(sep.join(w["text"] for w in line) for line in para)
    text = _GAPS.sub(UNREAD, text)
    words = [w for line in para for w in line]
    box = min(w["x0"] for w in words), min(w["top"] for w in words), max(w["x1"] for w in words), max(w["bottom"] for w in words)
    if turn:
        box = _unturned(box, turn, page_box)
    return BlockRec(page_no, band, column, columns, "und", role, text, *(round(v, 1) for v in box), rotation=turn)


def _shows(text: str) -> bool:
    """A letter, a figure or a sign that means something is in the text: punctuation beside glyphs without letters is
    part of what cannot be read."""
    return any(ch != UNREAD and unicodedata.category(ch)[0] in "LNS" for ch in text)


def _unreadable(line) -> bool:
    return any(w.get("unread") for w in line) and not any(_shows(w["text"]) for w in line)


@dataclass
class _Area:
    """An area of glyphs without letters, in the frame its lines were read in."""
    band: int
    column: int
    columns: int
    box: tuple[float, float, float, float]
    fonts: set[str]
    margin: bool  # of lines in the page's top or bottom margin, where headers and footers are printed
    places: set[tuple[int, int]]  # (columns, column) of every part of it
    glyphs: int = 1


def _holds(box, readable) -> bool:
    """A readable letter or figure has its centre in the box. readable: (y, x) of those centres, sorted."""
    x0, top, x1, bottom = box
    return any(x0 <= x <= x1 for _, x in readable[bisect_left(readable, (top, x0)):bisect_right(readable, (bottom, x1))])


def _mark(out: list, readable, band, column, columns, lines, margin=False) -> None:
    """Add the areas of these lines' glyphs without letters to `out` (blocks and areas in reading order). Glyphs join
    one area, and an area joins the area before it, as long as it holds no readable letter or figure: so an area covers
    only what cannot be read. Areas of the page's margins (margin) stay apart from those of its body, and line by line."""
    for *box, font in (g for line in lines for w in line for g in w.get("unread", ())):
        last = out[-1] if out and isinstance(out[-1], _Area) else None
        # the same column of the same band, or else one above the other: two columns side by side stay two areas
        if last is not None and last.margin == margin and ((last.band, last.column) == (band, column)
                                                           or not margin and last.box[0] < box[2] and box[0] < last.box[2]):
            union = (min(last.box[0], box[0]), min(last.box[1], box[1]), max(last.box[2], box[2]), max(last.box[3], box[3]))
            if not _holds(union, readable):
                last.box, last.fonts, last.glyphs = union, last.fonts | {font}, last.glyphs + 1
                last.places.add((columns, column))
                continue
        out.append(_Area(band, column, columns, tuple(box), {font}, margin, {(columns, column)}))


def _not_text(page_no, area: _Area, column_languages, turn=0, page_box=None) -> BlockRec:
    """The block of an area. Its language is that of the column position it stands in (column_languages), when every
    part of it lies in a column of that one language; otherwise it is not determined."""
    box = _unturned(area.box, turn, page_box) if turn else area.box
    sides = {column_languages.get(place, "und") for place in area.places}
    return BlockRec(page_no, area.band, area.column, area.columns, sides.pop() if len(sides) == 1 else "und", NOT_TEXT,
                    NO_LETTERS % ", ".join(sorted(area.fonts)), *(round(v, 1) for v in box), rotation=turn, margin=area.margin,
                    glyphs=area.glyphs)


def _page_blocks(page_no, words, height, band=0, turn=0, page_box=None, rules=(), readable=(), known=None) -> list[BlockRec]:
    """The blocks of one set of a page's words, all read in the same direction. `height` is the height of the page:
    lines in its top and bottom margins are running text; None: the set has no header or footer, every line is body.
    `band` is the last band number already given on the page. For turned words (`turn` degrees counter-clockwise, read
    in their own frame) the boxes are turned back onto the page, `page_box`. `rules`: the vertical rules drawn in the
    same frame, (x, top, bottom). readable: (y, x) of the centres of the set's readable letters and figures, sorted:
    lines of glyphs without letters become areas of role "not-text" that hold none of them. known: the gutters that the
    page before showed in this direction, by `turn`; those of this page take their place."""
    out: list[BlockRec | _Area] = []
    lines = _lines(words)
    margin = (lambda ln: False) if height is None else (lambda ln: _top(ln) < 0.075 * height or _top(ln) > 0.92 * height)
    running = [ln for ln in lines if margin(ln)]
    body = [ln for ln in lines if not margin(ln)]
    if body:
        edge = max(w["x1"] for w in words)
        page_gaps = _gaps(body, edge)
        justified = _margins(body)
        unit = _Unit(_em([w for line in body for w in line]), _word_space(body) or 0.0)
        bands = [[body[0]]]
        for above, line in zip(body, body[1:]):
            if _apart(above, line, justified, page_gaps):
                bands.append([])
            bands[-1].append(line)
        gutters = _page_gutters(bands, unit, rules)
        before = [g for g in (known or {}).get(turn, ()) if not any(own.left < g.right and g.left < own.right for own in gutters)]
        for line in body:
            middle = (_top(line) + max(w["bottom"] for w in line)) / 2
            beside = [x for x, top, bottom in rules if top <= middle <= bottom and bottom - top >= TALLER * unit.em]
            if beside and any(w["text"] != "*" for w in line):  # a row of asterisks closes a text across its columns
                for w in line:
                    w["rules"] = beside
        for band_lines in bands:
            for columns, cols, tables in _band_cells(band_lines, gutters + [g for g in before if _continued(g, band_lines, unit)], unit):
                band += 1
                for c, (col_lines, table) in enumerate(zip(cols, tables)):
                    if col_lines:
                        for para in _paragraphs(col_lines, page_gaps, edge):
                            for unread, lines_ in groupby(para, key=_unreadable):
                                lines_ = list(lines_)
                                if not unread:
                                    out.append(_block(page_no, band, c, columns, "body", lines_, turn, page_box, "\t" if table else " "))
                                _mark(out, readable, band, c, columns, lines_)
    if known is not None:
        known[turn] = [replace(g, drawn=False, reach=None, lines=0) for g in (gutters if body else ())
                       if g.ends is not None and g.starts is not None and _after_text(g, body)]
    for line in running:
        band += 1
        if not _unreadable(line):
            out.append(_block(page_no, band, 0, 1, "running", [line], turn, page_box))
        _mark(out, readable, band, 0, 1, [line], margin=True)
    # Language. A single short block is easy to misread ("N° 1 de M. Van Quickenborne" scores as Dutch), so the
    # column decides: when the confidently read text of one column position is one language (_told), every block at that
    # position takes it. Otherwise each block keeps its own reading, or "und", until the pages around it are read
    # (_columns_by_neighbours).
    body_blocks = [b for b in out if isinstance(b, BlockRec) and b.role == "body"]
    column_languages: dict[tuple[int, int], str] = {}
    for b in body_blocks:
        b.language = detect_language(b.text)
    groups: dict[tuple[int, int], list[BlockRec]] = {}
    for b in body_blocks:
        if b.columns > 1:
            groups.setdefault((b.columns, b.column), []).append(b)
    for place, members in groups.items():
        language = _told(_weights(members))
        if language:
            column_languages[place] = language
            for b in members:
                b.language = language
    return [_not_text(page_no, item, column_languages, turn, page_box) if isinstance(item, _Area) else item for item in out]


_INVISIBLE = (3,)  # the text render mode that paints nothing. Mode 7 is kept: by the PDF standard its letters become the
# clipping path, and what is painted next shows through them. No mode-7 letter was found in the regression texts; the
# gradient headings of 56K1225001 are drawn twice and clipped, not in mode 7, and the clip and repeat rules take them
LARGE_LETTER = 24.0  # points: a letter this high may be the ground of smaller ones
_FILL_ONLY = (0, 4)  # text render modes that fill the letters and do not stroke them
_STROKE_ONLY = (1, 5)


def _first_colour(space):
    """The colour a colour space starts with when it is set: every ink full for a separation, else black."""
    if space.name in ("Separation", "DeviceN"):
        return (1.0,) * space.ncomponents
    return (0.0, 0.0, 0.0, 1.0) if space.ncomponents == 4 else (0.0,) * space.ncomponents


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


def _no_ink(spec) -> bool:
    """pdfpaint.no_ink for a /Separation or /DeviceN colour space: [name, inks, alternate space, function]."""
    from pdfminer.pdftypes import PDFStream, resolve1

    if len(spec) < 4:
        return False
    alternate, function = resolve1(spec[2]), resolve1(spec[3])
    alternate = resolve1(alternate[0]) if isinstance(alternate, list) and alternate else alternate
    data = function.get_data() if isinstance(function, PDFStream) else b""
    function = function.attrs if isinstance(function, PDFStream) else function
    if not isinstance(function, dict):
        return False
    values = {key: resolve1(function[key]) for key in ("FunctionType", "C0", "BitsPerSample", "Encode", "Decode", "Range") if key in function}
    return pdfpaint.no_ink(str(getattr(alternate, "name", alternate)), {k: [resolve1(v) for v in x] if isinstance(x, list) else x for k, x in values.items()}, data)


_PAINTING = None


def _painting():
    """The pdfminer interpreter and device that keep only painted letters (built once, on first use, so that the rest
    of the application does not load pdfminer)."""
    global _PAINTING
    if _PAINTING is not None:
        return _PAINTING
    from pdfminer.layout import LTChar
    from pdfminer.pdfcolor import PDFColorSpace
    from pdfminer.pdffont import PDFType3Font
    from pdfminer.pdfinterp import LITERAL_FORM, PDFPageInterpreter
    from pdfminer.pdftypes import dict_value, list_value, resolve1, stream_value
    from pdfminer.psparser import PSLiteral, literal_name
    from pdfminer.utils import MATRIX_IDENTITY, mult_matrix
    from pdfplumber.page import PDFPageAggregatorWithMarkedContent

    class Interpreter(PDFPageInterpreter):
        """pdfminer ignores clipping paths (its W and W* do nothing). This one keeps the clip in force as a box in device
        space: saved and restored with q and Q, narrowed by W, W* and the box of a form, and passed into forms."""

        def __init__(self, rsrcmgr, device, clip=None, look=pdfpaint.Look(), graphicstate=None):
            super().__init__(rsrcmgr, device)
            self.inherited_clip, self.inherited_look, self.inherited_state = clip, look, graphicstate

        def dup(self):
            return self.__class__(self.rsrcmgr, self.device, self.clip, self.seen_through, self.graphicstate.copy())

        def init_resources(self, resources):
            """Keeps with each font the dictionary it was built from, for legislation.pdfglyphs."""
            super().init_resources(resources)
            for name, spec in dict_value(dict_value(resources or {}).get("Font", {})).items():
                if name in self.fontmap:
                    self.fontmap[name].spec = dict_value(spec)
            # pdfminer gives every separation one shared colour space: each gets its own here, with its inks
            for name, spec in dict_value(dict_value(resources or {}).get("ColorSpace", {})).items():
                spec, space = resolve1(spec), self.csmap.get(name)
                if space is not None and space.name in ("Separation", "DeviceN") and isinstance(spec, list) and len(spec) > 1:
                    self.csmap[name] = PDFColorSpace(space.name, space.ncomponents)
                    self.csmap[name].inks = str(resolve1(spec[1]))
                    self.csmap[name].bare = _no_ink(spec)

        def init_state(self, ctm):
            super().init_state(ctm)
            self.clip, self.seen_through = self.inherited_clip, self.inherited_look
            if self.inherited_state is not None:  # a form begins in the colours and line width of what draws it; pdfminer: in black
                self.graphicstate = self.inherited_state.copy()

        def get_current_state(self):
            return (*super().get_current_state(), self.clip, self.seen_through)

        def set_current_state(self, state):
            super().set_current_state(state[:3])
            self.clip, self.seen_through = state[3:]

        def do_gs(self, name):
            """pdfminer passes over the graphics state dictionaries: what they say of opacity and blending is kept."""
            super().do_gs(name)
            spec = dict_value(dict_value((self.resources or {}).get("ExtGState", {})).get(literal_name(name), {}))
            self.seen_through = self.seen_through.with_state({k: resolve1(spec[k]) for k in ("ca", "CA", "BM", "SMask", "op", "OP") if k in spec})

        def do_w(self, linewidth):
            """pdfminer turns the width by the matrix of the moment it is set, along x only: kept here as it is given."""
            super().do_w(linewidth)
            if isinstance(linewidth, (int, float)):
                self.graphicstate.linewidth = linewidth

        # pdfminer keeps the last colour when a colour space is set: the standard starts anew from the space's first colour
        def do_cs(self, name):
            super().do_cs(name)
            self.graphicstate.ncolor = _first_colour(self.graphicstate.ncs)

        def do_CS(self, name):
            super().do_CS(name)
            self.graphicstate.scolor = _first_colour(self.graphicstate.scs)

        def do_W(self):
            points = _path_points(self.curpath)
            if points:
                self.narrow(_box(points, self.ctm), pdfpaint.polygons(self.curpath, self.ctm))

        def narrow(self, box, outlines):
            """The clip is kept as a box: where it is another shape, what is painted within that box is not known."""
            self.clip = _meet(self.clip, box)
            if not pdfpaint.upright(outlines):
                self.seen_through = replace(self.seen_through, vague=True)

        def do_W_a(self):
            self.do_W()

        # BMC and BDC take their operands themselves: pdfminer does not call an operator whose operands are missing,
        # but calls its EMC, which would then end the sequence around it.
        def do_BMC(self):
            operands = self.pop(1)
            if operands and isinstance(operands[0], PSLiteral):
                super().do_BMC(operands[0])
            else:
                self.device.open(None)  # its EMC must not end the sequence around it

        def do_BDC(self):
            """pdfminer hands a property list given by name to the device as the name: it is looked up here, in the
            /Properties of the page or form."""
            operands = self.pop(2)
            if len(operands) < 2:
                if any(isinstance(o, dict) and "ActualText" in o for o in operands):
                    self.device.refused["no-tag"] += 1
                self.device.open(None)
                return
            tag, props = operands
            if isinstance(props, PSLiteral):
                named = dict_value((self.resources or {}).get("Properties", {}))
                # the list of optional content (/OC) names a layer, never a text
                if literal_name(props) not in named and literal_name(tag) != "OC":
                    self.device.refused["properties-not-found"] += 1
                props = resolve1(named.get(literal_name(props)))
            if isinstance(props, dict) and "ActualText" in props:
                props = {**props, "ActualText": resolve1(props["ActualText"])}
            if isinstance(tag, PSLiteral):
                super().do_BDC(tag, props)
            else:
                self.device.open(props)

        def do_Do(self, xobjid_arg):
            # A marked-content sequence lies within one content stream: a form ends none that was opened outside it, and
            # what it leaves open ends with it, unapplied.
            outside, self.device.floor = self.device.floor, len(self.device.spans)
            saved, look = self.clip, self.seen_through
            spec = self.xobjmap.get(literal_name(xobjid_arg))
            if spec is not None:
                xobj = stream_value(spec)
                if xobj.get("Subtype") is LITERAL_FORM and "BBox" in xobj:
                    x0, y0, x1, y1 = (float(v) for v in list_value(xobj["BBox"]))
                    matrix = mult_matrix(list_value(xobj.get("Matrix", MATRIX_IDENTITY)), self.ctm)
                    corners = [("m", x0, y0), ("l", x1, y0), ("l", x1, y1), ("l", x0, y1)]
                    self.narrow(_box(_path_points(corners), matrix), pdfpaint.polygons(corners, matrix))
                    if "Group" in xobj:  # painted as one: what is set inside starts anew under what holds for the whole
                        self.seen_through = self.seen_through.of_group()
                if "OC" in xobj:
                    self.seen_through = replace(self.seen_through, vague=True)  # a layer: it may be switched off
            self.device.clip, self.device.look = self.clip, self.seen_through
            try:
                super().do_Do(xobjid_arg)
            finally:
                self.clip, self.seen_through = saved, look
                self.device.set_ctm(self.ctm)  # pdfminer leaves the matrix of the form in force
                self.device.drop_open(self.device.floor)
                self.device.floor = outside

        def do_sh(self, name):
            # a shading paints the whole clipping area, in colours that are not known here
            self.device.painted.add(pdfpaint.Shape(self.clip or self.device.visible, pdfpaint.UNKNOWN, False))

        def do_TJ(self, seq):
            self.device.clip, self.device.look = self.clip, self.seen_through  # Tj, ' and " come here too
            super().do_TJ(seq)
            if self.textstate.render >= 4:  # the letters clip what is painted after them
                self.seen_through = replace(self.seen_through, vague=True)

        def do_EI(self, obj):
            self.device.clip, self.device.look = self.clip, self.seen_through
            super().do_EI(obj)

        def paint(self, operator, *args):
            """Every operator that paints a path reaches the device through these."""
            self.device.clip, self.device.look = self.clip, self.seen_through
            getattr(super(), operator)(*args)

        def do_S(self):
            self.paint("do_S")

        def do_f(self):
            self.paint("do_f")

        def do_F(self):  # the older name of f; pdfminer passes over it
            self.paint("do_f")

        def do_f_a(self):
            self.paint("do_f_a")

        def do_B(self):
            self.paint("do_B")

        def do_B_a(self):
            self.paint("do_B_a")

    class Device(PDFPageAggregatorWithMarkedContent):
        """Drops each letter that is not painted as it is drawn; its advance is kept, so the letters after it stay in place.
        Keeps the open marked-content sequences and, when one that declares the text of its glyphs ends, puts that text
        in their place."""

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.clip = None
            self.visible = None  # set by begin_page
            self.painted = pdfpaint.Painted()  # what is painted beside the letters, in drawing order
            self.look = pdfpaint.Look()
            self.in_path = False
            self.dropped: Counter = Counter()
            self.spans: list[tuple] = []  # open marked content: (the declared text or _NO_TEXT, len(drawn) at its start, whether it is a layer)
            self.drawn: list[tuple] = []  # every letter of the page: (the list that holds it, the letter, painted)
            self.replaced: list[dict] = []  # letters as they were before a declared text changed them (drop_redrawn)
            self.floor = 0  # sequences below this were opened outside the form being read
            self.refused: Counter = Counter()  # declared texts that were not applied, by reason

        def open(self, props, layer=False):
            value = props["ActualText"] if isinstance(props, dict) and "ActualText" in props else _NO_TEXT
            self.spans.append((value, len(self.drawn), layer))

        def begin_tag(self, tag, props=None):
            super().begin_tag(tag, props)
            self.open(props, literal_name(tag) == "OC")

        def end_tag(self):
            super().end_tag()
            if len(self.spans) <= self.floor:
                return  # an EMC with no sequence of this content stream to end
            value, start, _ = self.spans.pop()
            if value is not _NO_TEXT:
                inside = self.drawn[start:]
                before = [_glyph(char) for _, char, seen in inside if seen]
                try:
                    after = pdfdeclared.replace(value, inside)
                except pdfdeclared.Refused as exc:
                    self.refused[str(exc)] += 1
                    return
                self.drawn[start:] = after
                if [g["text"] for g in before] != [char.get_text() for _, char, seen in after if seen]:
                    self.replaced += [g for g in before if not g["text"].isspace()]
                for _, char, _ in after:
                    char.declared = True

        def drop_redrawn(self) -> int:
            """A letter drawn again (a bold effect) outside the sequence that changed it still has its old text, and
            _once, which compares texts, would keep both. Drop it; returns how many were dropped."""
            if not self.replaced:
                return 0
            plain = [(holder, char) for holder, char, seen in self.drawn if seen and not getattr(char, "declared", False)]
            glyphs = [_glyph(char) for _, char in plain]
            kept = {id(g) for g in _once(self.replaced + glyphs)}
            again = [entry for entry, g in zip(plain, glyphs) if id(g) not in kept]
            pdfdeclared.remove(again)
            return len(again)

        def drop_covered(self) -> None:
            """A letter under opaque shapes painted after it is not seen. Before drop_redrawn: a letter that is
            covered may be drawn again on top."""
            def under(glyph) -> bool:
                return not glyph["text"].isspace() and self.painted.covers((glyph["x0"], glyph["top"], glyph["x1"], glyph["bottom"]), glyph["since"])

            hidden = [entry for entry in self.drawn if entry[2] and under(_glyph(entry[1]))]
            if hidden:
                gone = {id(char) for _, char, _ in hidden}
                self.drawn = [entry for entry in self.drawn if id(entry[1]) not in gone]
                self.dropped["covered"] += len(hidden)
                pdfdeclared.remove([(holder, char) for holder, char, _ in hidden])
            self.replaced = [glyph for glyph in self.replaced if not under(glyph)]

        def drop_open(self, floor):
            """Forget the sequences still open from `floor` on: their content has ended without them."""
            self.refused["unclosed"] += sum(value is not _NO_TEXT for value, *_ in self.spans[floor:])
            del self.spans[floor:]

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
            if self.in_path:  # pdfminer calls this again for every part of a path: the path counts once, whole
                super().paint_path(gstate, stroke, fill, evenodd, path)
                return
            self.in_path = True
            try:
                super().paint_path(gstate, stroke, fill, evenodd, path)
            finally:
                self.in_path = False
            known = not any(layer for *_, layer in self.spans)  # a layer may be switched off
            if fill:
                outlines = pdfpaint.polygons(path, self.ctm)
                points = [p for outline in outlines for p in outline]
                ink = pdfpaint.colour(gstate.ncolor, gstate.ncs)
                if points:
                    self.painted.add(pdfpaint.Shape(_box(points, (1, 0, 0, 1, 0, 0)), ink,
                                                    known and self.look.fill(ink) and gstate.ncs.name != "Pattern", outlines, evenodd), self.clip)
            if stroke:
                # A stroke paints its lines, not what they enclose: one box per segment, widened by half the line width
                # on its two sides, not beyond its ends. The box of a slanted line holds more than the line, and that of a
                # dashed one its gaps: it hides nothing, and what it shows is not known.
                a, b, c, d, _, _ = self.ctm
                # a line of width 0 is the thinnest that can be drawn
                wide, high = (max(gstate.linewidth * math.hypot(*side), HAIR) / 2 for side in ((a, c), (b, d)))
                whole = max(abs(b), abs(c)) < 1e-6 or max(abs(a), abs(d)) < 1e-6
                whole = whole and not (gstate.dash and gstate.dash[0])
                ink = pdfpaint.colour(gstate.scolor, gstate.scs)
                for segment in _segments(path):
                    x0, y0, x1, y1 = _box(segment, self.ctm)
                    upward, level = x1 - x0 < 0.01, y1 - y0 < 0.01
                    straight = whole and len(segment) == 2 and (upward or level)
                    if not straight or upward:
                        x0, x1 = x0 - wide, x1 + wide
                    if not straight or level:
                        y0, y1 = y0 - high, y1 + high
                    self.painted.add(pdfpaint.Shape((x0, y0, x1, y1), ink if straight else pdfpaint.UNKNOWN,
                                                    straight and known and self.look.stroke(ink) and gstate.scs.name != "Pattern"), self.clip)

        def render_char(self, matrix, font, fontsize, scaling, rise, cid, ncs, graphicstate):
            if font.get_descent() < -DEEPEST:
                font.descent = -DEPTH / font.vscale
            advance = super().render_char(matrix, font, fontsize, scaling, rise, cid, ncs, graphicstate)
            char = self.cur_item._objs[-1]
            char._text = pdfglyphs.character(char._text, char.fontname, font, getattr(font, "spec", None), cid)
            return advance

        def render_image(self, name, stream):
            super().render_image(name, stream)
            # What an image shows is not known, so it hides nothing: programs that remove transparency from a page draw
            # pieces of it, words included, again as images over the letters (56K1231001 p.7: "Rechtvaardige").
            self.painted.add(pdfpaint.Shape(self.cur_item.bbox, pdfpaint.UNKNOWN, False), self.clip)

        def render_string(self, textstate, seq, ncs, graphicstate):
            objs = self.cur_item._objs
            start = len(objs)
            super().render_string(textstate, seq, ncs, graphicstate)
            mode = textstate.render
            ink = pdfpaint.colour(graphicstate.ncolor, graphicstate.ncs) if mode in _FILL_ONLY and not isinstance(textstate.font, PDFType3Font) else pdfpaint.UNKNOWN
            unseen = self.look.nothing(mode in _FILL_ONLY, mode in _STROKE_ONLY)
            type_height = abs(textstate.fontsize)
            if isinstance(textstate.font, PDFType3Font):
                type_height = abs(textstate.fontsize * textstate.font.vscale * (textstate.font.bbox[3] - textstate.font.bbox[1])) or math.inf
            kept = []
            for obj in objs[start:]:
                if isinstance(obj, LTChar):
                    x, y = (obj.x0 + obj.x1) / 2, (obj.y0 + obj.y1) / 2
                    obj.shapes_before = len(self.painted.shapes)
                    tiny = type_height * math.hypot(*obj.matrix[2:4]) < TINY and obj.x1 - obj.x0 < 2 * TINY
                    reason = ("not-painted" if mode in _INVISIBLE or unseen else "tiny" if tiny else "clipped" if not _inside(self.clip, x, y)
                              else "same-as-background" if self.painted.is_ground(ink, (obj.x0, obj.y0, obj.x1, obj.y1))
                              else "off-page" if not _inside(self.visible, x, y) else "")
                    self.drawn.append((objs, obj, not reason))
                    if reason:
                        self.dropped[reason] += 1
                        continue
                    if obj.y1 - obj.y0 >= LARGE_LETTER:  # what stands on a large letter stands on ink in part
                        self.painted.add(pdfpaint.Shape((obj.x0, obj.y0, obj.x1, obj.y1), pdfpaint.UNKNOWN, False), self.clip)
                kept.append(obj)
            objs[start:] = kept

    _PAINTING = Interpreter, Device
    return _PAINTING


def painted_page(pdf, page, refused: Counter | None = None):
    """The page as a reader of the print sees it: (a pdfplumber page holding only the letters painted on the page,
    each once, with the text the file declares for them; the count of the letters left out, by reason: not-painted,
    clipped, same-as-background, covered, off-page, repeated, tiny). `refused` gathers the declared texts not applied, by reason."""
    interpreter_class, device_class = _painting()
    device = device_class(pdf.rsrcmgr, pageno=page.page_number, laparams=pdf.laparams)
    interpreter_class(pdf.rsrcmgr, device).process_page(page.page_obj)
    device.drop_open(0)
    device.drop_covered()
    redrawn = device.drop_redrawn()
    if refused is not None:
        refused.update(+device.refused)
    # pdfplumber reads the chars of a page from its cached layout (Page.layout keeps it in `_layout`; pdfplumber
    # 0.11.11 is pinned in uv.lock and the tests of PDF-1 fail if that changes).
    page._layout = device.get_result()
    dropped = device.dropped
    dropped.setdefault("off-page", 0)  # always reported, as "repeated" is
    once = _once(page.chars)
    dropped["repeated"] = redrawn + len(page.chars) - len(once)
    keep = {id(c) for c in once}
    seen = page.filter(lambda obj: obj["object_type"] != "char" or id(obj) in keep)
    seen.drawn_lines = []
    for x0, y0, x1, y1 in device.painted.seen_lines():
        (left, bottom), (right, top) = page.point2coord((x0, y0)), page.point2coord((x1, y1))
        seen.drawn_lines.append((left, top, right, bottom))
    return seen, dropped


def _glyph(char) -> dict:
    """A pdfminer LTChar as _once reads a char; its y in the page's device space, which measures the same distances."""
    return {"text": char.get_text(), "fontname": char.fontname, "size": char.size, "upright": char.upright,
            "x0": char.x0, "x1": char.x1, "top": char.y0, "bottom": char.y1, "since": char.shapes_before}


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


def _rows(chars) -> list[list[dict]]:
    """The letters by the height they stand at. The height that most letters have makes the first row, and so on; a letter
    belongs to a row whose top or foot is near its own: a raised sign shares the top, a capital before small capitals the
    foot. Where two rows are, one of them often in the column beside, letters that stand together at one height go
    together, to the row with the letter nearest to them (the apostrophe among the small capitals of "l'avant-projet",
    56K1094001 p.24). Rows are not linked by what stands between them: letters in steps of less than 3 points would make
    one row of rows a whole line apart, and mix their letters (56K0714003 p.101)."""
    def place(c):  # top and foot, rounded: what makes the rows also finds them again, so that no letter is lost
        return round(c["top"], 1), round(c["bottom"], 1)
    places = Counter(place(c) for c in chars if not c["text"].isspace())
    rows: list[tuple[float, list[dict]]] = []  # (how far a letter's top or foot may lie from the row's, its letters)
    edges: list[list[tuple[float, int]]] = [[], []]  # the tops and the feet: (place, index into rows), sorted
    own: dict[tuple[float, float], int] = {}  # the place that made a row -> its index

    def near(spot) -> set[int]:
        return {k for side, v in zip(edges, spot)
                for at, k in side[bisect_left(side, (v - ROW_MOST, 0)):bisect_right(side, (v + ROW_MOST, len(rows)))]
                if abs(at - v) <= rows[k][0]}

    for spot, _ in sorted(places.items(), key=lambda item: (-item[1], item[0])):
        if not near(spot):
            own[spot] = len(rows)
            for side, v in zip(edges, spot):
                insort(side, (v, len(rows)))
            rows.append((ROW * (spot[1] - spot[0]), []))
    others: list[list[dict]] = []  # letters side by side at one height that made no row
    for c in sorted(chars, key=lambda c: (place(c), c["x0"])):
        if (k := own.get(place(c))) is None:
            last = others[-1][-1] if others else None
            if last is None or place(c) != place(last) or c["x0"] - last["x1"] > LOOSE * (c["bottom"] - c["top"]):
                others.append([])
            others[-1].append(c)
        else:
            rows[k][1].append(c)
    stand = [sorted((c["x0"], c["x1"]) for c in held if not c["text"].isspace()) for _, held in rows]

    def white(c, k):
        """From this letter to the nearest one that made the row."""
        i = bisect_left(stand[k], (c["x0"], 0))
        return min(max(x0 - c["x1"], c["x0"] - x1, 0.0) for x0, x1 in stand[k][max(0, i - 1):i + 1])

    for run in others:
        fits = near(place(run[0]))
        if fits:  # a space that stands at no row's height parts no words
            rows[min(fits, key=lambda k: (min(white(c, k) for c in run), k))][1].extend(run)
    return [rows[k][1] for _, k in edges[0]]


def _word_runs(row) -> list[list[dict]]:
    """The letters of a row (_rows), cut where a word ends. The white between two letters is measured against the white
    between the letters around them: in letter-spaced type ("B e l a s t i n g", 56K1751001 p.76) each pair stands 2
    points apart and no word ends there; in tight type the boxes of two words overlap, and only the line's own measure
    tells the printed space between them from one printed on top of a letter (56K1821001 p.162). Figures set apart are
    cells, and do not make a line letter-spaced."""
    pairs, spaced, letters = [], False, []  # (white, whether a space is printed there, type height, whether both are figures)
    for c in sorted(row, key=lambda c: c["x0"]):
        if c["text"].isspace():
            spaced = True
            continue
        if letters:
            last = letters[-1]
            pairs.append((c["x0"] - last["x1"], spaced, max(c["bottom"] - c["top"], last["bottom"] - last["top"]),
                          c["text"].isdigit() and last["text"].isdigit()))
        letters.append(c)
        spaced = False

    def usual(i):
        """The median white of this pair and those around it that no printed space parts; 0 where there are too few, or where
        they differ: two lines printed over each other have their letters mixed here, and no spacing of their own. Where
        the spacing changes at this pair, the tighter side tells it (56K1379001 p.186)."""
        sides = []
        for side in (range(i, -1, -1), range(i + 1, len(pairs))):
            piece = takewhile(lambda pair: pair[0] <= PIECE * pair[2], (pairs[k] for k in side[:4 * AROUND]))
            near = (white for white, apart, height, figures in piece
                    if not apart and white <= LOOSE * height and not (figures and white > 0))
            sides.append(list(islice(near, AROUND)))

        def even(found, least) -> bool:
            found = sorted(found)
            return len(found) >= least and found[-1 - len(found) // 4] - found[len(found) // 4] <= EVEN * pairs[i][2]

        if even(sides[0] + sides[1], 2):
            return statistics.median(sides[0] + sides[1])
        return min([0.0, *(statistics.median(side) for side in sides if even(side, 3))])

    runs = [letters[:1]]
    for i, (c, (white, apart, height, _)) in enumerate(zip(letters[1:], pairs)):
        limit = (SPACED if apart else OPEN) * height
        if (apart or white > limit) and white - usual(i) > limit:
            runs.append([])
        runs[-1].append(c)
    return [run for run in runs if run]


def _words(chars) -> list[dict]:
    """The words of these letters, each with the height of its type and whether a printed space stands before or after
    it."""
    from pdfplumber.utils import extract_words

    words = []
    chars = [{**c, "text": UNREAD, "unread": True} if pdfglyphs.CID.fullmatch(c["text"]) else c for c in chars]
    spaces = sorted((c["x0"], c["x1"], c["top"], c["bottom"]) for c in chars if c["text"].isspace())
    starts = [s[0] for s in spaces]
    widest = max((x1 - x0 for x0, x1, _, _ in spaces), default=0.0)

    def space_at(x, top, bottom) -> bool:
        """A space character covers the point just at x, on a line that overlaps top to bottom."""
        for x0, x1, t, b in spaces[bisect_left(starts, x - widest - TOUCH):bisect_right(starts, x + TOUCH)]:
            if x0 - TOUCH <= x <= x1 + TOUCH and t < bottom and b > top:
                return True
        return False

    # a sign raised or lowered by more than ROW_MOST is a word of its own, until _joined sees what it touches
    found = [w for row in _rows([c for c in chars if c["upright"]])
             for part in _chains(row, lambda c: c["top"], ROW_MOST) for run in _word_runs(part)
             for w in extract_words(run, x_tolerance=float("inf"), y_tolerance=ROW_MOST, return_chars=True)]
    # a letter that is not upright here is a mirrored one, whose rows may run up the page: left to extract_words
    found += extract_words([c for c in chars if not c["upright"]], x_tolerance=2, y_tolerance=ROW_MOST, return_chars=True)
    for w in found:
        letters = w.pop("chars")
        # a mirrored letter (not upright) lies on its side: its box is all there is to measure
        w["type"] = max(c["bottom"] - c["top"] for c in letters) if w["upright"] else w["bottom"] - w["top"]
        if w["upright"]:  # a word stands where its large letters stand: the lowered 2 of CO2 does not reach for the next line
            large = [c for c in letters if c["bottom"] - c["top"] >= SMALLER * w["type"]]
            w["top"], w["bottom"] = min(c["top"] for c in large), max(c["bottom"] for c in large)
        w["unread"] = tuple((c["x0"], c["top"], c["x1"], c["bottom"], pdfglyphs.font_name(c["fontname"]))
                            for c in letters if c.get("unread"))
        w["text"] = _CONTROL.sub("", w["text"])  # a font may map a glyph to NUL, which PostgreSQL text refuses
        w["space_before"] = space_at(w["x0"] - TOUCH, w["top"], w["bottom"])
        w["space_after"] = space_at(w["x1"] + TOUCH, w["top"], w["bottom"])
        if w["text"].strip():
            words.append(w)
    return words


def _readable(chars) -> list[tuple[float, float]]:
    """(y, x) of the centre of every letter, figure or sign among these letters, sorted."""
    return sorted(((c["top"] + c["bottom"]) / 2, (c["x0"] + c["x1"]) / 2) for c in chars
                  if _shows(c["text"]) and not pdfglyphs.CID.fullmatch(c["text"]))


def _rules(boxes) -> list[tuple[float, float, float]]:
    """The vertical rules among drawn boxes (x0, top, x1, bottom): at most RULE_WIDTH wide and taller than wide, as
    (x, top, bottom). The border of a table is often drawn cell by cell: pieces that stand under each other at one place,
    no more than RULE_WIDTH apart, are one rule."""
    out: list[tuple[float, float, float]] = []
    pieces = sorted(((x0 + x1) / 2, top, bottom) for x0, top, x1, bottom in boxes if x1 - x0 <= RULE_WIDTH and bottom - top > x1 - x0)
    for group in _chains(pieces, lambda piece: piece[0], RULE_WIDTH / 2):
        for x, top, bottom in sorted(group, key=lambda piece: piece[1]):
            if out and abs(out[-1][0] - x) <= RULE_WIDTH and top - out[-1][2] <= RULE_WIDTH and top >= out[-1][1]:
                out[-1] = out[-1][0], out[-1][1], max(out[-1][2], bottom)
            else:
                out.append((x, top, bottom))
    return out


def drawn_boxes(page) -> list[tuple[float, float, float, float]]:
    """The boxes of the drawn lines that a reader sees on a page of painted_page: strokes, the sides of drawn boxes and thin
    filled shapes. A line under a sheet painted over it is none (the middle line of the Chamber's own page under an added
    page, 56K1574001 p.16)."""
    return page.drawn_lines


def _raised_number(line) -> bool:
    """Whether these letters and figures, in reading order, open with a number of up to three figures set smaller than what
    follows, also where it touches the word ("3Artikel") or stands in brackets ("[1]")."""
    size = lambda c: c["bottom"] - c["top"]  # noqa: E731
    figures = 0
    while figures < len(line) and line[figures]["text"].isdecimal() and size(line[figures]) <= size(line[0]) / NOTE_TYPE:
        figures += 1
    return 0 < figures <= 3 and figures < len(line) and size(line[0]) < NOTE_SMALL * size(line[figures])


def _footnotes(blocks: list[BlockRec], words, chars, drawn, page_box, before: list) -> None:
    """Gives the notes at the foot of a page's columns the role "footnote". Notes stand under a separator: a drawn
    horizontal line of NOTE_RULE points, at most NOTE_SHARE of the page's width, that no other line touches (a table's
    or a chart's do), above text that begins at the line's left edge. What tells them from other text under such a line
    (the "Zie:" of a cover, an underlined passage) is what the first line opens with: a number set smaller than the
    word after it, or a sign or a number in brackets ("*", "(4)") where the text under the line is set smaller than the text above it. Notes that run
    on from the page before open with neither: there the line is the one that stood over notes on that page, in its place
    and length, and the text under it has the type of those notes and is smaller than the text above it. Every block
    that begins under the line, down to the page's footer, is then a note, also where the numbers stand in a column of
    their own and several notes are one block. Only the role is set: text, place and language stay.
    before: the separators of the page before, as (left edge, length, type height of the notes); left as this page's own."""
    left, top, right, bottom = page_box
    height = lambda w: w["bottom"] - w["top"]  # noqa: E731
    found = []
    for x0, y0, x1, y1 in sorted(drawn, key=lambda box: -box[1]):  # from below: notes belong to the line next above them
        if not NOTE_RULE <= x1 - x0 <= NOTE_SHARE * (right - left):
            continue
        if any(box != (x0, y0, x1, y1) and box[0] <= x1 + RULE_WIDTH and box[2] >= x0 - RULE_WIDTH
               and box[1] <= y1 + RULE_WIDTH and box[3] >= y0 - RULE_WIDTH for box in drawn):
            continue
        under = [b for b in blocks if b.role == "body" and b.top >= y0 - RULE_WIDTH and x0 - NOTE_EDGE <= b.x0 <= x1]
        if not under or abs(min(b.x0 for b in under) - x0) > NOTE_EDGE:
            continue
        notes = [w for w in words if any(b.x0 - 1 <= w["x0"] and w["x1"] <= b.x1 + 1 and b.top - 1 <= w["top"]
                                         and w["bottom"] <= b.bottom + 1 for b in under)]
        if not notes:
            continue
        opening = [sorted(line, key=lambda w: w["x0"]) for line in _lines(notes)[:2]]
        if len(opening) > 1 and opening[1][0]["top"] - opening[0][0]["bottom"] > height(opening[1][0]):
            del opening[1]  # only a note right under its number is opened by it, not the figures of a slide (56K0659001 p.11)
        letters = [c for w in chain(*opening) for c in sorted(chars, key=lambda c: c["x0"]) if _shows(c["text"])
                   and w["x0"] - 1 <= (c["x0"] + c["x1"]) / 2 <= w["x1"] + 1 and w["top"] - 1 <= (c["top"] + c["bottom"]) / 2 <= w["bottom"] + 1]
        size = statistics.median(map(height, notes))
        if not _raised_number(letters):
            above = [height(w) for w in words if w["bottom"] <= y0 + RULE_WIDTH and w["top"] > top + 0.075 * (bottom - top)
                     and x0 - NOTE_EDGE <= w["x0"] <= max(b.x1 for b in under)]
            runs_on = any(abs(x0 - x) <= NOTE_EDGE and abs(x1 - x0 - length) <= 1 and NOTE_TYPE * type_ <= size <= type_ / NOTE_TYPE
                          for x, length, type_ in before)
            if not ((runs_on or _NOTE_SIGN.fullmatch(opening[0][0]["text"])) and above and size < NOTE_TYPE * statistics.median(above)):
                continue
        found.append((x0, x1 - x0, size))
        for b in under:
            b.role = FOOTNOTE
    before[:] = found


def page_text(page_no, chars, page_box, drawn=(), known=None, separators=None) -> list[BlockRec]:
    """The blocks of one page from its painted chars. The chars are split by how far they are turned (turn_of). The
    upright ones are read as they always were. Each turned set is read in its own frame (_turned), where its letters
    stand upright, through the same line, band, column and paragraph steps, all as body (header and footer are the
    upright ones); its blocks are marked with their rotation, keep their box on the page, and follow the page's upright
    blocks (header and footer included), the bands numbered on.
    So a turned margin label or table no longer mixes with the upright lines, and its words no longer read backwards.
    drawn: the boxes of the page's drawn lines and rectangles (drawn_boxes); its vertical rules are evidence of a
    gutter, turned with each set into its frame.
    known: a dictionary kept from page to page, in which each page leaves the gutters it shows for the next (_continued).
    separators: a list kept from page to page, in which each page leaves the lines above its notes for the next (_footnotes)."""
    sets: dict[int, list[dict]] = {}
    for c in chars:
        sets.setdefault(turn_of(c), []).append(c)
    px0, pt0, px1, pt1 = page_box
    upright = sets.pop(0, [])
    for turn in [turn for turn in known or () if turn and turn not in sets]:
        del known[turn]  # a page without text in this direction stands between
    words = _words(upright)
    blocks = _page_blocks(page_no, words, pt1 - pt0, rules=_rules(drawn), readable=_readable(upright), known=known)
    _footnotes(blocks, words, upright, drawn, page_box, separators if separators is not None else [])
    for turn in sorted(sets):
        frame = [{**c, "x0": x0, "top": top, "x1": x1, "bottom": bottom, "doctop": top, "upright": True}
                 for c in sets[turn] for x0, top, x1, bottom in [_turned((c["x0"], c["top"], c["x1"], c["bottom"]), turn, page_box)]]
        # No header or footer: those of the printed sheet are upright. The frame's margins are the sheet's sides, where
        # a landscape table runs to within 30 pt of the edge (56K0530004: 36 table rows there were taken as running).
        blocks += _page_blocks(page_no, _words(frame), None, max((b.band for b in blocks), default=0), turn, page_box,
                               _rules([_turned(box, turn, page_box) for box in drawn]), _readable(frame), known)
    return blocks


def _word_triples(text: str) -> set[tuple[str, ...]]:
    """The runs of three words of a text; of a shorter one, all its words. A word broken at a line end is one word."""
    words = re.findall(r"\w+", flow(text).replace("-", "").casefold())
    return {tuple(words[n:n + 3]) for n in range(max(1, len(words) - 2))} if words else set()


def _columns_by_neighbours(blocks: list[BlockRec]) -> None:
    """Gives a column of a two-column page its language where its own text does not tell it: a column of article numbers
    or figures, or one that quotes the other language at length. The nearest page before and after, at most NEIGHBOURS
    pages away, whose two columns are both told by their own text say which languages the two columns hold; where the
    two pages differ, nothing is decided. The page itself must bear the answer out:
    - its other column is told and agrees, and where only one page beside it speaks, the column holds words of the
      language;
    - where neither is told, pages on both sides speak, and more of its words fit the answer than not (the abbreviations
      on page 2 of a document stand the other way round), TOLD_SHARE of them with quotations left out, or it has no words that tell and the pages
      beside it hold one language in both columns;
    - pages with one language in both columns say nothing of a column with words of another: one quotation may fill both
      (56K1846001 p.84).
    So a text with one language in both columns keeps it, and no side is taken to be of one language. Every answer rests
    on text that was read, never on another answer of this step.

    Text that tells the other language takes the column's only where it is a quotation: where it also stands in the
    other column, on this page or the next to it, or where only a name or words in quotation marks tell it (_foreign).
    Other such text keeps its own reading, and what tells nothing beside it in its band stays undetermined: a table in
    one language may cross both columns (56K1864001 p.9).

    A column told in the language of a long quotation is corrected where it also holds TOLD_LETTERS of the language that
    the pages on both sides give it (56K0913001 p.68)."""
    places: dict[tuple[int, int], tuple[list[BlockRec], list[BlockRec]]] = {}
    for b in blocks:
        if b.columns == 2 and b.role in (*TEXT_ROLES, NOT_TEXT):
            places.setdefault((b.rotation, b.page), ([], []))[b.column].append(b)
    weights = {place: [_weights([b for b in column if b.role in TEXT_ROLES]) for column in columns]
               for place, columns in places.items()}
    told = {place: tuple(map(_told, weight)) for place, weight in weights.items()}
    for (turn, page), columns in places.items():
        own = told[turn, page]
        beside = [next((told[turn, p] for p in pages if None not in told.get((turn, p), (None,))), None)
                  for pages in (range(page - 1, page - 1 - NEIGHBOURS, -1), range(page + 1, page + 1 + NEIGHBOURS))]
        answers = {answer for answer in beside if answer}
        if len(answers) != 1 or own in answers:
            continue
        sides, answer = len(beside) - beside.count(None), answers.pop()
        alike = answer[0] == answer[1]
        fits = [weights[turn, page][c].get(answer[c], 0) for c in (0, 1)]
        foreign = [[b for b in columns[c] if b.role in TEXT_ROLES and detect_language(b.text) not in ("und", answer[c])]
                   for c in (0, 1)]
        others = [[b for b in foreign[c] if not _quoted(b.text, [x.text for p in (page - 1, page, page + 1)
                                                                 for x in places.get((turn, p), ((), ()))[1 - c]])]
                  for c in (0, 1)]
        foreigners, against = (sum(len(b.text) for column in kind for b in column) for kind in (foreign, others))
        for c in (0, 1):
            agrees = own[1 - c] == answer[1 - c]
            if alike and foreign[c]:
                given = False
            elif own[c] is not None:
                given = own[c] != answer[c] and agrees and sides == 2 and fits[c] >= TOLD_LETTERS
            elif own[1 - c] is None:
                fit = sum(fits) > foreigners and sum(fits) >= TOLD_SHARE * (sum(fits) + against)
                given = sides == 2 and (fit or alike and not any(fits + foreign))
            else:
                given = agrees and (sides == 2 or fits[c] > 0)
            if given:
                own_reading = [b for b in others[c] if _foreign(b.text, answer[c])]
                kept, bands = {id(b) for b in own_reading}, {b.band for b in own_reading}
                for b in columns[c]:
                    if id(b) not in kept and not (b.band in bands and detect_language(b.text) == "und"):
                        b.language = answer[c]


def _foreign(text: str, language: str) -> bool:
    """Whether a text tells another language than this one by its running words, not by a name, a quotation or letters
    set apart: outside quotation marks it holds more words of that language than of this one, as they stand in the lists,
    in lower case, and of two letters or more ("N° 6 de M. Van Quickenborne" is French, 56K0369003 p.6)."""
    own = detect_language(text)
    if own in ("und", language):
        return False
    words = [w for w in _TOKEN.findall(_IN_MARKS.sub(" ", text).replace("\u2019", " ").replace("'", " ")) if len(w) > 1]
    return sum(w in _STOP[own] for w in words) > sum(w in _STOP[language] for w in words)


def _quoted(text: str, others: list[str]) -> bool:
    """Whether a text also stands among the others, however their lines and paragraphs break."""
    triples = _word_triples(text)
    return bool(triples) and len(triples & set().union(*map(_word_triples, others))) >= QUOTED * len(triples)


# A file that holds its document twice (fix item PDF-8): shares of words, page against page.
TWICE_SHARE = 0.95  # of the words of the longer half, at least this share stands on the same page of the other half
TWICE_PAGE = 0.5  # and every page holds at least this share of the words of its counterpart
TWICE_WORDS = 100  # words a half needs: two short pages of one form say nothing


def _numbers(words: list[str]) -> Counter:
    return Counter(w for w in words if any(c.isdigit() for c in w))


def second_copy(page_count: int, blocks: list[BlockRec]) -> int | None:
    """The page on which a second copy of the whole document starts, or None. The copy is page for page, so it can only
    start halfway. The words of the text are compared (body and running lines, without case), not their lines: the two
    copies of 56K1538001 break some lines and pages otherwise. The shares alone would take two amendments with one long
    justification for copies, so the halves must also be the same text: the same letters and figures and the same
    numbers, however the lines and pages broke, and a page that holds the letters of its counterpart holds them in the
    same order. A moved page break takes numbers from a page or gives it some; a page that has numbers its counterpart
    lacks and also lacks some of its numbers holds other ones. The file's bookmarks do not decide: 56K1471004 names itself again over another meeting's report."""
    half, odd = divmod(page_count, 2)
    if odd or not half:
        return None
    words: dict[int, list[str]] = {}
    for b in blocks:
        if b.role != NOT_TEXT:
            words.setdefault(b.page, []).extend(re.findall(r"[^\W_]+", b.text.casefold()))
    shared = first = second = 0
    for page in range(1, half + 1):
        one, two = words.get(page, []), words.get(page + half, [])
        a, b = Counter(one), Counter(two)
        same, longer = sum((a & b).values()), max(a.total(), b.total())
        if longer and same < TWICE_PAGE * longer:
            return None
        x, y = "".join(one), "".join(two)
        if x != y and Counter(x) == Counter(y):
            return None
        m, n = _numbers(one), _numbers(two)
        if m - n and n - m:
            return None
        shared, first, second = shared + same, first + a.total(), second + b.total()
    if min(first, second) < TWICE_WORDS or shared < TWICE_SHARE * max(first, second):
        return None
    halves = [[w for page in range(start, start + half) for w in words.get(page, [])] for start in (1, half + 1)]
    letters = [Counter("".join(h)) for h in halves]
    if letters[0] != letters[1] or _numbers(halves[0]) != _numbers(halves[1]):
        return None
    return half + 1


def extract_blocks(raw: bytes) -> tuple[int, list[BlockRec]]:
    """Return (page count, blocks). Raises PdfTextError when the PDF has no usable text."""
    import pdfplumber  # imported here so the rest of the application does not load it

    try:
        with pdfplumber.open(io.BytesIO(raw)) as pdf:
            pages = pdf.pages
            if len(pages) > MAX_PAGES:
                raise PdfTextError(f"PDF has {len(pages)} pages; the limit is {MAX_PAGES}")
            blocks: list[BlockRec] = []
            refusals: list[str] = []
            known: dict[int, list[_Gutter]] = {}
            separators: list[tuple[float, float, float]] = []
            for i, page in enumerate(pages, start=1):
                refused: Counter = Counter()
                seen, _ = painted_page(pdf, page, refused)
                refusals += [f"p.{i} {reason}" + (f" x{n}" if n > 1 else "") for reason, n in sorted(refused.items())]
                blocks.extend(page_text(i, seen.chars, tuple(float(v) for v in page.bbox), drawn_boxes(seen), known, separators))
                page.flush_cache()
            count = len(pages)
            _columns_by_neighbours(blocks)
    except PdfTextError:
        raise
    except Exception as exc:  # pdfminer raises many unrelated types on damaged files
        raise PdfTextError(f"cannot read PDF: {type(exc).__name__}: {exc}") from exc
    if refusals:
        more = len(refusals) - MAX_REFUSALS_LOGGED
        logger.warning("PDF %s: declared text (ActualText) refused or property list not found, the glyphs' own text "
                       "is stored: %s%s",
                       hashlib.sha256(raw).hexdigest()[:12], ", ".join(refusals[:MAX_REFUSALS_LOGGED]),
                       f", and {more} more" if more > 0 else "")
    if count == 0:
        raise PdfTextError("PDF has no pages")
    # A text layer: 20 characters of text, or as many glyphs without letters outside the margins. A stray glyph or a
    # coded header on a scanned page is no text of the document.
    if sum(len(b.text) for b in blocks if b.role in TEXT_ROLES) + sum(b.glyphs for b in blocks if not b.margin) < 20:
        raise PdfTextError("PDF has no text layer (scanned document?); OCR is not supported")
    return count, blocks
