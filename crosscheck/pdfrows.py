"""Printed rows as PDFium's own boxes show them (fix item PDF-14).

crosscheck.pdfwords looks for each stored line in PDFium's text. That finds words of two columns read as one line, and
two things go wrong with it alone:

* a line read rightly fails where the file draws a piece of it earlier or later. `stands` puts the row together from
  the boxes of PDFium's words, from left to right, and the line stands when the row holds it and no column begins at a
  place where PDFium's order breaks off;
* a line cut into two never fails, since each half stands. `cuts` counts the places where the stored text parts two
  words that PDFium gives side by side on one line, though the space between them is a word space like the others of
  that line and nothing on the page shows a column there.

A column begins at a gap (`Page.column`) where a drawn rule stands in it, or where a strip of it stays free through
ROWS printed rows whose words on its right side begin at one place (figures: end at one place) and are not all the same.
The width of a gap does not show a column: the spaces of justified text in a narrow cell are as wide as the gaps between
columns. But where PDFium's order breaks off, a gap wider than the word spaces of its own line joins nothing.
"""
from __future__ import annotations

import statistics
from array import array
from dataclasses import dataclass, field

ROWS = 4  # printed rows, the row itself among them, through which a strip must stay free to be the gap of a column
ALIGNED = 1.0  # points
STRIP = 1.5  # points: the least width of that strip
REACH = 40.0  # points: how far the next of those rows may lie from the one before
PAIR = 7  # letters of two words that say which place of the stored text they are
SCRAP = 2  # letters: words this short, half of a line or more, are pieces of words
LIKE = 1.35  # a gap up to this many times the median word space of its line is a word space
PLAIN = 0.6  # of the height of the higher word: a gap up to this is a word space on a line that has no other space to compare it with
WORD = 0.3  # of the height of a word: a narrower space may be the setting of two letters
SAME_ROW = 0.5  # of the lower of two words' heights that they must share to stand in one row
MARK = 7  # letters: numbers and signs of one or two letters, together at most this long, keep the label beside them (a line of a
# budget table: "30 21 Partie")
CONTEXT = 12  # letters on each side of a gap by which the stored text is searched


@dataclass
class Page:
    """The words PDFium gives of a page (those with a letter or digit) that read in one direction, in its order. Their boxes
    are (x0, top, x1, bottom) as a reader sees them who turns the page until they are upright (`turned`). Kept small: a
    document can have a thousand pages."""
    keys: list[str] = field(default_factory=list)  # the letters and digits of each word, as compared
    boxes: array = field(default_factory=lambda: array("f"))  # four numbers for each word
    lines: array = field(default_factory=lambda: array("L"))  # the number of PDFium's line of each word
    rules: array = field(default_factory=lambda: array("f"))  # x, top, bottom of each drawn upright line

    def add(self, key: str, box, line: int) -> None:
        self.keys.append(key)
        self.boxes.extend(box)
        self.lines.append(line)

    def box(self, n: int) -> tuple:
        return tuple(self.boxes[4 * n:4 * n + 4])

    def _order(self) -> tuple[list, list]:
        """The words by their top, for `_row`: (their numbers, their tops); made once."""
        if not hasattr(self, "_sorted"):
            numbers = sorted(range(len(self.keys)), key=lambda n: self.boxes[4 * n + 1])
            self._sorted = numbers, [self.boxes[4 * n + 1] for n in numbers]
            self._tallest = max((self.boxes[4 * n + 3] - self.boxes[4 * n + 1] for n in numbers), default=0)
        return self._sorted

    def near(self, top: float, bottom: float) -> list[int]:
        """The words that reach into this height."""
        from bisect import bisect_left, bisect_right

        numbers, tops = self._order()
        return [n for n in numbers[bisect_left(tops, top - self._tallest):bisect_right(tops, bottom)] if self.boxes[4 * n + 3] > top]

    def row(self, n: int) -> list[int]:
        """The words in the printed row of the word n, from left to right."""
        _, top, _, bottom = self.box(n)
        found = []
        for m in self.near(top, bottom):
            _, t, _, b = self.box(m)
            if min(b, bottom) - max(t, top) >= SAME_ROW * min(b - t, bottom - top):
                found.append(m)
        return sorted(found, key=lambda m: self.boxes[4 * m])

    def rows(self, words: list[int] | None) -> list[tuple]:
        """The printed rows of these words, each once: (the words, their letters). None: of all words, made once."""
        if words is None:
            if not hasattr(self, "_rows"):
                self._rows = self.rows(list(range(len(self.keys))))
            return self._rows
        return [(row, "".join(self.keys[m] for m in row)) for row in dict.fromkeys(tuple(self.row(n)) for n in words)]

    def ruled(self, x0: float, x1: float, top: float, bottom: float) -> bool:
        """Whether a drawn rule stands between x0 and x1 beside a word of this height."""
        middle, r = (top + bottom) / 2, self.rules
        return any(x0 - 1 <= r[i] <= x1 + 1 and r[i + 1] <= middle <= r[i + 2] for i in range(0, len(r), 3))

    def column(self, left: int, right: int) -> bool:
        """Whether a column begins between two words of one row."""
        a, b = self.box(left), self.box(right)
        x0, x1 = a[2], b[0]
        if self.ruled(x0, x1, max(a[1], b[1]), min(a[3], b[3])):
            return True
        if x1 - x0 < STRIP:
            return False
        beside = {self.keys[right]}
        rows = 1
        for down in (True, False):
            low, high, edge = x0, x1, b[3] if down else b[1]
            while rows < ROWS:
                step = self._next(edge, down, low, high)
                if step is None:
                    break
                low, high, edge, opens = step
                if high - low < STRIP:
                    break
                if opens is not None and self.keys[opens] not in beside and self._aligned(right, opens):
                    beside.add(self.keys[opens])
                    rows += 1
            if rows >= ROWS:
                return True
        return False

    def _aligned(self, a: int, b: int) -> bool:
        """Whether two words begin at one place, or are figures that end at one place."""
        one, two = self.box(a), self.box(b)
        return abs(one[0] - two[0]) <= ALIGNED or abs(one[2] - two[2]) <= ALIGNED and self.keys[a].isdigit() and self.keys[b].isdigit()

    def _next(self, edge, down, low, high):
        """The next printed row below (or above) `edge`: (the part of the strip it leaves free, its far edge, the word
        (its number) that opens its right side when it has words on both sides); None where there is none near enough."""
        near = self.near(edge, edge + REACH) if down else self.near(edge - REACH, edge)
        # each step ends beyond the edge, or a word no higher than the play of a point would be met again and again
        near = [n for n in near for _, top, _, bottom in [self.box(n)]
                if (top >= edge - 1 and bottom > edge if down else bottom <= edge + 1 and top < edge)]
        if not near:
            return None
        first = min(near, key=lambda n: self.box(n)[1]) if down else max(near, key=lambda n: self.box(n)[3])
        row = self.row(first)
        _, top, _, bottom = self.box(first)
        middle, left, right = (low + high) / 2, None, None
        for n in row:
            x0, _, x1, _ = self.box(n)
            if x0 < middle < x1:
                return low, low, bottom if down else top, None
            if x1 <= middle:
                low, left = max(low, x1), n
            elif right is None:
                high, right = min(high, x0), n
        return low, high, bottom if down else top, right if left is not None and right is not None else None


def turned(box, turn: int) -> tuple:
    """A box of the page (x0, top, x1, bottom) after the page is turned so that text turned by `turn` quarters (1: it
    reads upwards) is upright. Turned boxes compare with each other only."""
    x0, top, x1, bottom = box
    return [(x0, top, x1, bottom), (-bottom, x0, -top, x1), (-x1, -bottom, -x0, -top), (top, -x1, bottom, -x0)][turn]


def stands(pages: dict[int, Page], key: str, box) -> bool:
    """Whether a printed row at the place of a stored line (its share of its block's height) holds its letters side by
    side, with no column between them where PDFium's order breaks off. For text set sideways a share of the height is no
    line, so its row is looked for on the whole page."""
    return any(_stands(page, key, box if turn == 0 else None) for turn, page in pages.items())


def _stands(page: Page, key: str, box) -> bool:
    here = [n for n in page.near(box[1], box[3]) if page.box(n)[2] >= box[0] - 1 and page.box(n)[0] <= box[2] + 1] if box else None
    for row, text in page.rows(here):
        at = text.find(key)
        while at >= 0:
            if _joined(page, row, at, at + len(key)):
                return True
            at = text.find(key, at + 1)
    return False


def _joined(page, row, start, end) -> bool:
    """Whether the words that hold letters start to end of a row belong together."""
    at, inside = 0, []
    for m in row:
        if at < end and at + len(page.keys[m]) > start:
            inside.append(m)
        at += len(page.keys[m])
    own = [page.box(b)[0] - page.box(a)[2] for a, b in zip(inside, inside[1:]) if b == a + 1 and page.lines[a] == page.lines[b]]
    before, code = 0, True
    for a, b in zip(inside, inside[1:]):
        before += len(page.keys[a])
        code = code and (page.keys[a].isdigit() or len(page.keys[a]) <= 2)
        mark = code and before <= MARK and not page.ruled(page.box(a)[2], page.box(b)[0], page.box(a)[1], page.box(a)[3])
        if (b != a + 1 or page.lines[a] != page.lines[b]) and not mark and (not _word_space(page, a, b, own) or page.column(a, b)):
            return False
    return True


def _word_space(page, a, b, own) -> bool:
    """Whether the gap between two words of a row is like its word spaces (own), or an ordinary one where it has none."""
    one, two = page.box(a), page.box(b)
    return two[0] - one[2] <= (LIKE * statistics.median(own) if own else PLAIN * max(one[3] - one[1], two[3] - two[1]))


def cuts(pages: dict[int, Page], cells: list[str], others: list[str] = ()) -> list[tuple[str, str]]:
    """The places where the stored text cuts a printed line at a word space: (the word before, the word after).
    cells: the letters of each stored line, a table row cell by cell; others: of the header and footer, whose cuts do not
    count."""
    whole, found = "\n".join([*cells, *others]), []
    for page in pages.values():
        found += _cuts(page, whole, cells)
    return found


def _cuts(page, whole, cells) -> list[tuple[str, str]]:
    first, found = 0, []
    while first < len(page.keys):
        last = first
        while last + 1 < len(page.keys) and page.lines[last + 1] == page.lines[first]:
            last += 1
        if last > first:
            found += [(page.keys[a], page.keys[a + 1]) for a in _cut_at(page, first, last, whole, cells)]
        first = last + 1
    return found


def _cut_at(page, first, last, whole, cells) -> list[int]:
    keys = page.keys[first:last + 1]
    if "".join(keys) in whole:
        return []
    sides = [("".join(keys[:i]), "".join(keys[i:])) for i in range(1, len(keys))]
    kept = [left[-CONTEXT:] + right[:CONTEXT] in whole or _together(keys, i, whole) for i, (left, right) in enumerate(sides)]
    # the spaces that the stored text keeps within a line: those between the cells of a table are as wide as each other
    # (two figures of a digit or three beside each other stand together somewhere by chance)
    others = [gap for i, keeps in enumerate(kept) if keeps and len(keys[i] + keys[i + 1]) >= PAIR and (gap := _gap(page, first + i)) is not None and gap > 0]
    out = []
    for i, (left, right) in enumerate(sides):
        if kept[i]:
            continue
        if not any(_ends(cell, left) for cell in cells) or not any(_ends(cell[::-1], right[::-1]) for cell in cells):
            continue
        a = first + i
        gap = _gap(page, a)
        if gap is None or not _word_space(page, a, a + 1, others) or page.column(a, a + 1):
            continue
        out.append(a)
    return out


def _together(keys, i, whole) -> bool:
    """Whether the stored text holds the word i and the next together, with as many words before or after them as it takes
    to tell the place ("de wet" stands everywhere)."""
    first, last = i, i + 2
    while first and len("".join(keys[first:last])) < PAIR:
        first -= 1
    before = "".join(keys[first:last])
    while last < len(keys) and len("".join(keys[i:last])) < PAIR:
        last += 1
    return any(len(text) >= PAIR and text in whole for text in (before, "".join(keys[i:last])))


def _ends(cell: str, left: str) -> bool:
    """Whether a stored cell ends where these letters end."""
    return bool(cell) and (cell.endswith(left[-CONTEXT:]) or left.endswith(cell))


def _gap(page, a) -> float | None:
    """The space between a word and the next of its line; None when they do not stand side by side."""
    one, two = page.box(a), page.box(a + 1)
    if min(one[3], two[3]) - max(one[1], two[1]) < SAME_ROW * min(one[3] - one[1], two[3] - two[1]) or two[0] <= one[0]:
        return None
    return two[0] - one[2]


def spaces(pages: dict[int, Page], stored: list[list[str]], least: int) -> list[tuple[str, str, bool]]:
    """The places where a stored line parts its words otherwise than the page: (the letters before, the letters after, whether
    the stored line runs two printed words together; else it cuts one). stored: the letters of each word of each stored
    line that has at least `least` letters. A line is looked at where PDFium gives its letters once on the page. Where PDFium itself parts a line into
    scraps of a letter or two (text set wide apart), its spaces do not tell where a word ends."""
    found = []
    joined = [(page, "".join(page.keys), _starts(page)) for page in pages.values()]
    for words in stored:
        key = "".join(words)
        if len(key) < least:
            continue
        for page, text, starts in joined:
            at = text.find(key)
            if at < 0 or text.find(key, at + 1) >= 0:
                continue
            own, place = set(), at
            for word in words[:-1]:
                place += len(word)
                own.add(place)
            printed = [len(page.keys[starts[place]]) for place in range(at, at + len(key)) if place in starts]
            scraps = bool(printed) and statistics.median(printed) <= SCRAP
            for place in range(at + 1, at + len(key)):
                word = starts.get(place)
                if (word is None) == (place not in own):
                    continue
                if word is not None and (scraps or not _wide(page, word - 1)):
                    continue
                found.append((text[max(at, place - CONTEXT):place], text[place:place + CONTEXT], word is not None))
    return found


def _starts(page) -> dict[int, int]:
    """Where each word begins in the letters of the page: its number."""
    at, starts = 0, {}
    for n, key in enumerate(page.keys):
        starts[at] = n
        at += len(key)
    return starts


def _wide(page, a) -> bool:
    """Whether the space between a word and the next is one a reader sees: WORD of the height of its letters."""
    gap = _gap(page, a)
    if gap is None:  # a raised or lowered sign, or another line
        return False
    _, top, _, bottom = page.box(a)
    return gap >= WORD * (bottom - top)
