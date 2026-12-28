"""The text a PDF declares for its glyphs (/ActualText), put in their place (fix item PDF-5).

A marked-content sequence with /ActualText in its property list says what text its glyphs stand for: the trema a font
gives no character for, the case of a small capital. That declared text is what is stored. legislation.pdftext collects
the glyphs of each sequence as pdfminer draws them and hands them to `replace`, which changes them in place:

* as many characters as glyphs: one for one, each glyph keeps its box;
* else the box of the painted glyphs is divided evenly among the characters, along their baseline;
* a space glyph declared as a character that prints nothing (a soft hyphen, a zero-width space) is left out: the
  Chamber's files draw such a space where the next letter stands, and it split words ("https://ilga .org");
* a control character of a declared text is no character to store: it is dropped, and a space glyph declared as one
  (a tab mark of the layout program) stays a space;
* a printed "-" declared as a soft or non-breaking hyphen stays "-": the same printed hyphen, and legislation.pdftext.flow
  and the readers that follow know a word broken at a line end by that character;
* a declared text that cannot be read, or that would take away the text of its glyphs, is refused (Refused, with the
  reason as its message) and the glyphs keep their own text. Nothing is changed before a refusal. Taking text away is:
  nothing visible over a visible glyph; under half of the glyphs' letters and digits; one for one, fewer glyphs that
  show something than before (a printed character declared as a space, a control or an invisible character); and,
  with another number of characters than glyphs, fewer visible characters while a printed punctuation mark or symbol
  is missing (spacing accents aside: "¨" and "e" declared "ë" is a correction).

A glyph that the font maps to no character reads "(cid:N)" in pdfminer. It is printed, but it has no letters of its own
that a declared text could take away.

Limits: /ActualText of structure elements (tagged PDF) is not read; a sequence with no glyph has no place for its text
and stores nothing.
"""
from __future__ import annotations

import copy
import math
import re
import unicodedata
from collections import Counter

SOFT_HYPHEN, NON_BREAKING_HYPHEN = "\u00ad", "\u2011"
_ESCAPE = re.compile("\x1b[A-Za-z]{2,4}\x1b")  # a language code inside a Unicode text string (PDF 32000, 7.9.2.2)
_UNDEFINED = (0x00, 0x7F, 0x9F, 0xAD)  # bytes that PDFDocEncoding gives no character
_OVERRIDES = frozenset("\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")  # they reorder what is shown
_FILLERS = frozenset("\u115f\u1160\u3164\uffa0")  # Hangul fillers: letters by category, and nothing is printed
_CID = re.compile(r"\(cid:\d+\)")  # pdfminer's text for a glyph that the font maps to no character
_UNMAPPED = "\ufffc"  # what stands for such a glyph when text is counted: visible, no letter
MAX_PER_GLYPH, MAX_SPARE = 4, 32  # a longer declared text than this over its glyphs is no name for them
MAX_BYTES = 8  # per character of that limit: a longer string is refused before it is decoded


class Refused(ValueError):
    """A declared text that cannot stand in for its glyphs; the message is the reason, one hyphenated word."""


def decode(value) -> str:
    """The declared text string, composed (NFC). Strict: pdfminer's decode_text drops bytes it cannot read."""
    from pdfminer.utils import PDFDocEncoding

    if not isinstance(value, bytes):
        raise Refused("not-text")
    try:
        if value.startswith(b"\xfe\xff"):
            text = _ESCAPE.sub("", value[2:].decode("utf-16-be"))
        elif value.startswith(b"\xef\xbb\xbf"):
            text = value[3:].decode("utf-8")
        elif value.startswith(b"\xff\xfe") or any(byte in value for byte in _UNDEFINED):  # UTF-16LE is no text string
            raise Refused("undecodable")
        else:
            text = "".join(PDFDocEncoding[byte] for byte in value)
    except UnicodeDecodeError:
        raise Refused("undecodable") from None
    if not text:
        raise Refused("empty")
    if any(ch == "\ufffd" or unicodedata.category(ch) in ("Co", "Cs", "Cn") for ch in text):
        raise Refused("unknown-character")
    if _OVERRIDES.intersection(text):
        raise Refused("direction-override")
    return unicodedata.normalize("NFC", text)


def _units(text: str) -> list[str]:
    """The characters of a text, each with the combining marks that follow it."""
    units: list[str] = []
    for ch in text:
        if units and unicodedata.combining(ch):
            units[-1] += ch
        else:
            units.append(ch)
    return units


def _counted(glyph: str) -> str:
    """The text of one glyph as the refusal rules count it."""
    return _UNMAPPED if _CID.fullmatch(glyph) else glyph


def _control(unit: str) -> bool:
    return unicodedata.category(unit[0]) == "Cc" and not unit.isspace()


def _blank(ch: str) -> bool:
    return ch in _FILLERS or unicodedata.category(ch) == "Cf"  # soft hyphen, zero-width space and joiners


def _prints_nothing(unit: str) -> bool:
    return all(map(_blank, unit))


def _visible(text: str) -> bool:
    return any(not ch.isspace() and not _blank(ch) and unicodedata.category(ch) != "Cc" for ch in text)


def _letters(text: str) -> int:
    return sum(ch.isalnum() and ch not in _FILLERS for ch in unicodedata.normalize("NFC", text))


def _signs_lost(glyphs: str, shown: str) -> bool:
    """Fewer visible characters than the glyphs show, and a printed punctuation mark or symbol no longer among them.
    Compared in NFKC, so that two dots declared as an ellipsis lose nothing; spacing accents (category Sk) are not
    counted as signs."""
    before, after = (unicodedata.normalize("NFKC", text) for text in (glyphs, shown))
    signs = lambda text: Counter(ch for ch in text if unicodedata.category(ch)[0] in "PS"
                                 and unicodedata.category(ch) != "Sk" and ch != _UNMAPPED)
    fewer = sum(map(_visible, after)) < sum(map(_visible, before))
    return fewer and bool(signs(unicodedata.normalize("NFC", glyphs)) - signs(after))


def _check(glyphs: str, shown: str) -> None:
    """A declared text may correct its glyphs, not take them away: something must show where something showed, and at
    least half as many letters and digits."""
    if (_visible(glyphs) and not _visible(shown)) or 2 * _letters(shown) < _letters(glyphs):
        raise Refused("erases-text")


def _one_line(chars) -> bool:
    """The glyphs stand on one baseline: their origins lie within half a glyph of one line along it."""
    a, b = chars[0].matrix[:2]
    length = math.hypot(a, b) or 1.0
    offsets = [(a * c.matrix[5] - b * c.matrix[4]) / length for c in chars]
    height = max(c.height if abs(a) >= abs(b) else c.width for c in chars)
    return max(offsets) - min(offsets) <= height / 2


def _spread(units: list[str], chars: list) -> list:
    """One glyph per unit, sharing the box of `chars` evenly along their baseline; across it, the box of the largest, so
    that the line they stand in is found as before."""
    base = max(chars, key=lambda c: c.size)
    a, b = base.matrix[:2]
    along_x = abs(a) >= abs(b)
    forward = (a if along_x else b) >= 0
    low = min(c.x0 if along_x else c.y0 for c in chars)
    step = (max(c.x1 if along_x else c.y1 for c in chars) - low) / len(units)
    pieces = []
    for i, unit in enumerate(units):
        start = low + step * (i if forward else len(units) - 1 - i)
        piece = copy.copy(base)
        piece.set_bbox((start, base.y0, start + step, base.y1) if along_x else (base.x0, start, base.x1, start + step))
        piece.matrix = (*base.matrix[:4], start, base.matrix[5]) if along_x else (*base.matrix[:4], base.matrix[4], start)
        piece.adv = step
        piece._text = unit
        pieces.append(piece)
    return pieces


def remove(entries: list[tuple]) -> None:
    """Delete glyphs, given as (the list that holds it, glyph), from their lists: one pass per list, from its end only
    as far as the first of them (the glyphs of a sequence were drawn last)."""
    holders: dict[int, tuple] = {}
    for holder, char in entries:
        holders.setdefault(id(holder), (holder, set()))[1].add(id(char))
    for holder, gone in holders.values():
        left, at = set(gone), len(holder)
        while left:
            if not at:
                raise ValueError("a glyph of a marked-content sequence is not where it was drawn")
            at -= 1
            left.discard(id(holder[at]))
        holder[at:] = [char for char in holder[at:] if id(char) not in gone]


def _index(holder: list, char) -> int:
    for i in range(len(holder) - 1, -1, -1):  # the glyphs of a sequence were drawn last
        if holder[i] is char:
            return i
    raise ValueError("a glyph of a marked-content sequence is not where it was drawn")


def replace(value, entries: list[tuple]) -> list[tuple]:
    """Put the declared text `value` in the place of the glyphs of its sequence. `entries`: (the list that holds the
    glyph, the glyph, whether it is painted), in drawing order; a glyph that is not painted is not in its list. Returns
    the entries of the sequence as they are now; raises Refused and changes nothing."""
    painted = [(holder, char) for holder, char, seen in entries if seen]
    if not painted:  # no glyph, or none that a reader sees: there is nothing the declared text stands for
        return entries
    limit = MAX_PER_GLYPH * len(entries) + MAX_SPARE
    if isinstance(value, bytes) and len(value) > MAX_BYTES * limit:
        raise Refused("too-long")
    units = _units(decode(value))
    if len(units) > limit:
        raise Refused("too-long")
    glyphs = "".join(_counted(char.get_text()) for _, char in painted)
    if len(units) == len(entries):
        return _one_for_one(units, entries, glyphs)

    text = [u for u in units if not _control(u)]
    if "-" in glyphs:
        text = ["-" if u in (SOFT_HYPHEN, NON_BREAKING_HYPHEN) else u for u in text]
    if not text and not _visible(glyphs):
        return entries  # control characters over space glyphs: the spaces stay
    if not _visible(glyphs) and all(_prints_nothing(u) for u in text):
        text = []
    _check(glyphs, "".join(text))
    if _signs_lost(glyphs, "".join(text)):
        raise Refused("erases-text")
    chars = [char for _, char in painted]
    if any(not seen and _visible(char.get_text()) for _, char, seen in entries):
        raise Refused("partly-painted")
    if not _one_line(chars):
        raise Refused("crosses-lines")
    holder, first = painted[0]
    pieces = _spread(text, chars) if text else []
    remove(painted[1:])
    at = _index(holder, first)
    holder[at:at + 1] = pieces
    return [(holder, piece, True) for piece in pieces]


def _one_for_one(units: list[str], entries: list[tuple], glyphs: str) -> list[tuple]:
    """As many characters as glyphs: each glyph takes its character and keeps its box."""
    new: list[str | None] = []  # per entry: its text from now on, None when the glyph is left out
    for unit, (_, char, seen) in zip(units, entries):
        old = char.get_text()
        if not seen or (old == "-" and unit in (SOFT_HYPHEN, NON_BREAKING_HYPHEN)):
            new.append(old)
        elif _control(unit):
            new.append(old if old.isspace() else "")
        elif old.isspace() and _prints_nothing(unit):
            new.append(None)
        else:
            new.append(unit)
    shown = [text or "" for text, (_, _, seen) in zip(new, entries) if seen]
    if sum(map(_visible, shown)) < sum(_visible(char.get_text()) for _, char, seen in entries if seen):
        raise Refused("erases-text")
    _check(glyphs, "".join(shown))
    after, left_out = [], []
    for text, (holder, char, seen) in zip(new, entries):
        if text is None:
            left_out.append((holder, char))
            continue
        if seen:
            char._text = text
        after.append((holder, char, seen))
    remove(left_out)
    return after
