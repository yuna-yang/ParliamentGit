"""Word-level comparison of two versions of a text, paragraph by paragraph.

Deterministic and dependency-free (difflib with autojunk off). Two steps:

1. paragraphs are aligned, in one step over the whole text and in order: of all ways to pair them without crossing, the
   one with the most identical pairs, then the most pairs that are at least SIMILAR alike, then the highest similarity
   in all (each rounded to a thousandth); the others are whole insertions or deletions;
2. paired paragraphs are compared word by word.

Words are compared by a key that ignores case-preserving noise the PDF extraction introduces: hyphens (a word
split at a line end reads "iden-tique"), the kind of apostrophe or quotation mark, and non-breaking spaces.
The price, stated on the page: a change that consists only of a hyphen or of the style of a quotation mark is
not shown. Moved text appears as a deletion and an insertion.

A paragraph may come with its stored lines: (anchor, text on one line, text with its printed line ends). Only from
those lines two things are read, for the comparison alone and never for what is displayed:

- a word broken at a line end ("discrimi" + soft hyphen / "nerende", "netwerk-" / "en") is read as the other
  version prints it, when the other version prints it one of the two ways such a line end can be read;
- a heading that stands on a line of its own inside a block ("HOOFDSTUK 1", "Artikel 1") is set apart from the
  lines before it, as the printings that give it a block of its own do.

Both are counted (Row.line_ends, headings_cut). Without stored lines (a release, which holds each paragraph on one
line) neither applies. What is read from a line end does not depend on which version is named first (see _align).
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import NamedTuple

from .notecalls import CALL, without_calls

# 0.2: a heading "Art. 4 (vroeger art. 3)" or "Art. 3 (nieuw)" is joined to its paragraph
# 0.3: read with the stored line ends: a word broken there, and a heading on a line of its own inside a block
# 0.4: one alignment of the whole text (_chain); before, identical paragraphs that repeat could tie the wrong places together
# 0.5: only spaces or capitals differ: no change; similarity is the longest common word sequence; a division number is joined to
# its title; the note "(vroeger art. 3)" names the partner of its article; what is left and at least MOVED alike has moved
# 0.6: a number that calls a note is passed over (notecalls); a paragraph cut by a page is one, also where it goes on with a
# capital, a figure or a bracket
ENGINE_VERSION = "diff-0.6"
SIMILAR = 0.5
MOVED = 0.8  # how alike two paragraphs left over must be to be one paragraph that stands elsewhere
_TOKEN = re.compile(CALL.pattern + r"|\s+|[^\W_]+(?:[-’'][^\W_]+)*-?|[^\w\s]|_", re.UNICODE)
_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "«": '"', "»": '"', "\u00a0": " ", "\u202f": " "})


_LETTER = r"[^\W\d_]"
_SOFT_HYPHEN = re.compile(rf"(?<={_LETTER})-(?={_LETTER})|(?<={_LETTER})-$")
_HYPHENS = "-\u00ad\u2010\u2011"  # what a PDF holds where a hyphen is printed: also the soft and the non-breaking hyphen
_BROKEN = re.compile(rf"{_LETTER}[{_HYPHENS}]$")  # a line that ends inside a word


def tokens(text: str) -> list[str]:
    # Same characters, one encoding: composed accents, no invisible soft hyphens, one kind of hyphen.
    text = unicodedata.normalize("NFC", text).replace("\u00ad", "").replace("\u2011", "-").replace("\u2010", "-")
    return _TOKEN.findall(text)


def key(token: str) -> str:
    """Comparison key. A hyphen is ignored only between two letters or after a letter at the end of a token
    (a word split at a line end); between digits ("10-12") and on its own ("-5") it is kept, so numbers never merge."""
    if token.isspace():
        return " "
    if CALL.fullmatch(token):
        return ""
    return _SOFT_HYPHEN.sub("", token.translate(_QUOTES)).casefold()


_ANY_HYPHEN = re.compile(rf"(?<={_LETTER})[-\u2010\u2011](?={_LETTER}|\s|$)")
_WORD = re.compile(r"[^\W_]+")


def form(text: str) -> str:
    """What makes two paragraphs the same paragraph: letters with their accents, digits and punctuation, in order. Spaces,
    capitals, the style of quotation marks, and a hyphen between two letters or after the last letter of a word are left out."""
    text = unicodedata.normalize("NFC", without_calls(text)).replace("\u00ad", "").translate(_QUOTES)
    return "".join(_ANY_HYPHEN.sub("", text).split()).casefold()


def words(text: str) -> tuple[str, ...]:
    """The words that similarity is measured on: runs of letters and digits, without the hyphens form() leaves out."""
    return tuple(_WORD.findall(_ANY_HYPHEN.sub("", unicodedata.normalize("NFKC", without_calls(text)).replace("\u00ad", "")).casefold()))


def _keys(text: str) -> list[str]:
    return [k for k in (key(t) for t in tokens(text)) if k != " " and k != ""]


# An adopted text prints the number an article had before ("Art. 4 (vroeger art. 3)", "(ancien art. 3)", also
# "... partim") or that it is new ("(nieuw)", "(nouveau)"). That note belongs to the heading, not to the wording.
_NOTE = r"(?:\s*\((?:(?:vroeger|ancien)\s+art(?:ikel|icle|\.)?\s*\d+[\w/.]*(?:\s+partim)?|nieuw|nouveau)\))?"
_NUMBER = r"\s*\d+(?:er|[a-z]+)?(?:/\d+)?"
_ARTICLE_ONLY = re.compile(rf"^Art(?:icle|ikel|ikel\.|\.)?{_NUMBER}{_NOTE}\.?$", re.IGNORECASE)


def _lines(paragraph: tuple) -> str:
    """The stored lines of a paragraph; its text on one line when it comes without them."""
    return paragraph[2] if len(paragraph) > 2 else paragraph[1]


def _joined(first: tuple, second: tuple, text: str) -> tuple:
    """Two paragraphs as one, cited by the first; with the lines of both when either came with stored lines."""
    return (first[0], text, f"{_lines(first)}\n{_lines(second)}") if len(first) > 2 or len(second) > 2 else (first[0], text)


def join_article_headings(paragraphs: list[tuple]) -> list[tuple]:
    """One printing sets "Art. 2" on a line of its own, another runs it into the paragraph ("Art. 2. In ...").
    Join a paragraph that is only an article number to the one after it, so both printings segment alike."""
    out: list[tuple] = []
    pending: tuple | None = None
    for paragraph in paragraphs:
        anchor, text = paragraph[0], paragraph[1]
        if pending is not None:
            out.append(_joined(pending, paragraph, f"{pending[1]} {text}"))
            pending = None
        elif article_alone(text):
            pending = (anchor, text.strip(), *paragraph[2:])
        else:
            out.append((anchor, text, *paragraph[2:]))
    if pending is not None:
        out.append(pending)
    return out


def article_alone(text: str) -> bool:
    """The paragraph is the number of an article, with its note, and nothing else; also printed twice, in both languages
    ("Art. 30 (vroeger art. 21) Art. 30 (ancien art. 21)")."""
    text = without_calls(text)
    head = opening(text)
    return bool(_ARTICLE_ONLY.match(text.strip()) or head and head.is_article and (head.bare or article_alone(head.rest)))


def opens_with_article(text: str) -> bool:
    """The paragraph is an article heading alone, or opens with one."""
    head = opening(text)
    return article_alone(text) or bool(head and head.is_article)


def renumbered_only(left: str, right: str) -> bool:
    """Two paired paragraphs differ only in the article number that opens them (and its "vroeger art." note): the
    article was renumbered because others were added or removed before it, its wording did not change. A number
    inside the text is wording and counts as a change, also when the paragraph opens with it ("Artikel 12 van ...")."""
    left, right = ((head.rest if (head := opening(text)) and head.is_article else text).strip(" .\n") for text in (left, right))
    return form(left) == form(right)


_OPEN_END = re.compile(r"[^\s.;:!?”\"»)…]$")
_QUOTED_END = re.compile(r"[^\s.;:!?…]\s*[”\"»)]$")  # "de woorden “x”" / "vervangen door": open when lower case follows


# A paragraph that a page cuts before a capital, a figure or a bracket. What opens a paragraph of its own: the mark of a
# list, a point or a paragraph ("2°", "3.", "b)", "(ii)", "17bis.", "§ 1er.", "F.", a dash), not "5°, pour autant que" or "1.000 euro".
_S = r"(?:bis|ter|quater|quinquies|sexies|septies|octies|novies|decies)?"
_MARK = re.compile(rf"(?:\d{{1,3}}(?:\.\d{{1,3}})*{_S}(?:°{_S}(?:/\d+{_S})?[.)]?|(?:/\d+{_S})?[.)])|\d{{1,3}}(?:\.\d{{1,2}})+|[A-Za-z]{{1,2}}(?:[.)]|°)|[IVXLC]+[.)]"
                   rf"|\(?(?:[ivx]+|\d{{1,3}})\)|\([A-Za-z]\)|\([IVXLC]+\)|§\s*\d+\w*(?:/\d+{_S})?(?:\.|(?=\s+[“\"]?[A-ZÀ-Þ]))|[–—∙*-]|[•●▪])(?=\s|$)|[•●▪∙]")
_REFERS = re.compile(rf"\d{{1,3}}°(?:/\d+{_S})?\s+(?:van|du|tot|en|et|à)\b")  # "eerste lid," / "6° van de wet"
_LISTS = re.compile(r"\b(?:en|of|et|ou)$", re.IGNORECASE)  # "... duurzame vorm; of" / "2° ..."
_PART = re.compile(r"(?:deel|partie|ondertitel|sous-titre)\s+(?:\d|[IVXLC]+\b)", re.IGNORECASE)
# A word with which a sentence begins when it has a capital; inside a sentence such a word has none.
_BEGINS = frozenset("""le la les l un une des du de d ce cet cette ces il elle ils elles on si lorsque lorsqu pour dans en au aux à par sur sans sauf sous tout toute
    tous toutes chaque aucun aucune quand après avant est sont ne
    het een op bij voor van met als indien wanneer tenzij deze dit die dat elke elk iedere ieder onder onverminderd na tot te ten ter door zodra er om aan uit
    over alle geen ingeval behoudens""".split())
# A word that leaves the sentence open whatever follows it: "... worden de woorden" / "“In de meergemeentezones wordt”".
_LEAVES_OPEN = frozenset("""le la les l un une des du de d au aux à par sur sans dans pour entre mot mots phrase et ou
    het een van in op bij voor met tot te door aan tussen woord woorden zin en of""".split())
_CAPTION = re.compile(r"(?:tab(?:el|leau)|bijlagen?|annexes?|figu(?:ur|re))\b", re.IGNORECASE)
_LAST_WORD = re.compile(r"[^\W_]*(?=[\W_]*$)")
_FULL = 0.7  # how long the last line over a page cut is at least, of the longest line of its page: an ended paragraph leaves it short
_PAGE = re.compile(r"p(\d+)-")


def _page(anchor: str) -> int | None:
    found = _PAGE.match(anchor or "")
    return int(found[1]) if found else None


def _runs_over(before: str | None, first: str, second: str) -> bool:
    """Whether the last paragraph of a page goes on in the first of the next one. The first half has no closing punctuation (a
    quotation mark or bracket closes nothing when lower case follows) and is running text: no number, caption, row of a table or heading, nor the title under the number of a division
    (`before`, the paragraph above it). The second opens with no mark and no heading, and not as a sentence does. Whether
    the last line is full, as in a paragraph that goes on, is asked by join_continuations."""
    first, second = without_calls(first).strip(), second.strip()
    if not (_OPEN_END.search(first) or second[:1].islower() and _QUOTED_END.search(first)) or not re.search(r"[^\W\d_]", second):
        return False
    if "\t" in first or not any(char.islower() for char in first) or _CAPTION.match(first.lstrip("“”«»\"' ")):
        return False
    above, head = opening(before) if before else None, opening(first)
    if above and above.bare and not above.is_article or head and (head.bare or not head.is_article):
        return False
    own = second.lstrip("“”«»\"' ")
    mark = _MARK.match(own) and (not _REFERS.match(own) or _LISTS.search(first))
    if mark or opening(own) or _SOLE.match(own) or _CAPTION.match(own) or own[:1].isupper() and _PART.match(own):
        return False
    word = _WORD.match(own)
    begins = word is not None and word[0].casefold() in _BEGINS and word[0] == word[0].capitalize()  # not the "CE" of "663/2009/CE"
    return not begins or _LAST_WORD.search(first)[0].casefold() in _LEAVES_OPEN


def join_continuations(paragraphs: list[tuple]) -> list[tuple]:
    """A paragraph cut by a page or column break arrives as two blocks. Join a block that ends without closing
    punctuation to a following block that starts with a lower-case letter, or that stands on the next page and goes on
    with the sentence (_runs_over) under a full line. Applied to both versions alike."""
    longest: dict = {}  # page -> the length of its longest stored line
    for paragraph in paragraphs:
        if len(paragraph) > 2:
            page = _page(paragraph[0])
            longest[page] = max(longest.get(page, 0), *(len(without_calls(row).strip()) for row in paragraph[2].split("\n")))

    def full(paragraph: tuple, page: int) -> bool:
        return len(paragraph) < 3 or len(without_calls(paragraph[2].rstrip().rpartition("\n")[2]).strip()) >= _FULL * longest[page]
    out: list[tuple] = []
    last = None  # the page the paragraph before ends on
    for paragraph in paragraphs:
        anchor, text = paragraph[0], paragraph[1].strip()
        page, above = _page(anchor), last
        last = page
        if out and (text[:1].islower() and _OPEN_END.search(without_calls(out[-1][1]))
                    or None not in (page, above) and page == above + 1 and full(out[-1], above) and _runs_over(out[-2][1] if len(out) > 1 else None, out[-1][1], text)):
            previous = out[-1][1]
            joiner = "" if previous.endswith("-") else " "
            out[-1] = _joined(out[-1], paragraph, previous + joiner + text)
        else:
            out.append((anchor, text, *paragraph[2:]))
    return out


# A division heading as the Chamber prints its number: the word, the number, and in an adopted text the note that the
# division is new or which number it had ("HOOFDSTUK 9 (VROEGER HOOFDSTUK 5)"). Roman numerals in capitals only.
_DIVISION_LINE = re.compile(r"^(?i:hoofdstuk|chapitre|titel|titre|afdeling|section|onderafdeling|sous-section|boek|livre)\s+(?:\d+|[IVXLC]+)"
                            r"(?i:er|re|ère|bis|ter|quater|quinquies|sexies)?(?:/\d+)?"
                            r"(?:\s*\((?i:nieuw|nouveau|nouvelle|(?:vroeger|ancien(?:ne)?)\s[^()]{1,40})\))?\.?$")


def _heading_line(rows: list[str], n: int) -> str:
    """ "article" or "division" when line n of a block is the number of an article or of a division and nothing else,
    "" when it is not or cannot be told. The evidence is in the stored lines alone: the line opens with a capital
    ("bedoeld in / artikel 8." is a reference), the line after it does not run on in lower case, and the line before
    it is not left open by a comma or a hyphen."""
    line = rows[n]
    if not line[:1].isupper() or (n + 1 < len(rows) and rows[n + 1][:1].islower()) or (n and rows[n - 1][-1] in "," + _HYPHENS):
        return ""
    if article_alone(line):
        return "article"
    return "division" if _DIVISION_LINE.match(line) else ""


def cut_headings(paragraphs: list[tuple]) -> list[tuple]:
    """One printing gives "HOOFDSTUK 1", its title and "Artikel 1" a block each; another stores them in one block with
    the lines around them. Cut a block before a line that is only an article number, and before and after a line that
    is only a division number, so both printings segment alike. Every piece keeps the anchor of its block and every
    line is kept, in order: a cut can show a difference that is none, it cannot hide one. A paragraph without stored
    lines is left as it is."""
    from .pdftext import flow

    out: list[tuple] = []
    for paragraph in paragraphs:
        rows = [row for row in (line.strip() for line in _lines(paragraph).split("\n")) if row]
        plain = [without_calls(row) for row in rows]
        starts = {0}
        for n in range(len(rows)):
            kind = _heading_line(plain, n)
            if kind:
                starts.add(n)
            if kind == "division":
                starts.add(n + 1)
        cuts = sorted(s for s in starts if s < len(rows))
        if len(cuts) < 2:
            out.append(paragraph)
            continue
        for start, end in zip(cuts, cuts[1:] + [len(rows)]):
            piece = "\n".join(rows[start:end])
            out.append((paragraph[0], flow(piece), piece))
    return out


# The heading a paragraph opens with: the kind (Dutch name), the number, and the note an adopted text prints behind it.
_KINDS = {"chapitre": "hoofdstuk", "titre": "titel", "sous-section": "onderafdeling", "section": "afdeling", "livre": "boek", "artikel": "art", "article": "art", "artikelen": "art", "articles": "art"}
_KIND = r"(hoofdstuk|chapitre|titel|titre|onderafdeling|sous-section|afdeling|section|boek|livre|art(?:ikel|icle)?)"
_KIND_NAMED = _KIND.replace("art(?:ikel|icle)?", "art(?:ikel(?:en)?|icles?)?")  # "(anciens articles 7 et 8)": the first one named
_SUFFIX = r"(?:er|re|ère|bis|ter|quater|quinquies|sexies|septies|octies|novies|decies)"
_COUNTED = rf"\.?\s*(\d+|[ivxlc]+)((?:\s*{_SUFFIX}|(?<=\d)[a-z])(?!\w))?((?:[./:]\d+(?:{_SUFFIX}(?!\w))?)*)"
_OPENING = re.compile(rf"{_KIND}{_COUNTED}(?!\w)", re.IGNORECASE)
_FORMER = re.compile(rf"\.?\s*\(\s*(?:(nieuw|nouveau|nouvelle)|(?:vroegere?|ancien(?:ne)?s?)\s+{_KIND_NAMED}{_COUNTED}[^)]*)\s*\)", re.IGNORECASE)
_SOLE = re.compile(r"(?:Enig artikel|Article unique)(?![^\W\d_])", re.IGNORECASE)  # a heading without a number
_NEW = ("", "new")
_ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}


class Opening(NamedTuple):
    name: tuple[str, str]  # (kind, number): ("art", "4/1"), ("hoofdstuk", "3")
    former: tuple[str, str] | None  # the name in the note behind it, _NEW for "(nieuw)", None without a note that can be read
    rest: str  # what follows the number and the note

    @property
    def is_article(self) -> bool:
        return self.name[0] == "art"

    @property
    def bare(self) -> bool:
        return not self.rest.strip(" .")


def _name(kind: str, number: str, suffix: str | None, further: str) -> tuple[str, str]:
    number, suffix, kind = number.lower(), (suffix or "").strip().lower(), kind.lower()
    if not number.isdigit():
        values = [_ROMAN[letter] for letter in number]
        number = str(sum(-value if value < after else value for value, after in zip(values, values[1:] + [0])))
    return _KINDS.get(kind, kind), number + ("" if suffix in ("er", "re", "ère") else suffix) + further.lower()


def opening(text: str) -> Opening | None:
    """The heading of an article or a division that a paragraph opens with; None for a
    reference ("Artikel 12 van dezelfde wet ...", "Hoofdstuk 4, afdeling 2, en ...")."""
    text = without_calls(text).strip()
    match = _OPENING.match(text)
    if match is None or not text[:1].isupper():
        return None
    rest, former = text[match.end():], None
    note = _FORMER.match(rest)
    if note:
        former = _NEW if note[1] else _name(*note.group(2, 3, 4, 5))
        rest = rest[note.end():]
    found = Opening(_name(*match.group(1, 2, 3, 4)), former, rest)
    goes_on = rest.strip(" .")[:1].islower() if found.is_article else rest.strip(" .–—-\n")[:1].islower() or rest.strip()[:1] in (",", ";")
    return None if goes_on else found


def division_number(text: str) -> str:
    """The number that join_division_titles put before a title ("HOOFDSTUK 2"); "" for a paragraph stored as one."""
    return text.partition("\n")[0] if "\n" in text else ""


def join_division_titles(paragraphs: list[tuple]) -> list[tuple]:
    """The number of a division ("HOOFDSTUK 2") and the title printed under it as one paragraph, so that the title tells
    which division it is and not the number, which changes when another division is added before it.
    A line end stands between the two, the only one in the text of a paragraph: it tells that they were printed apart."""
    out: list[tuple] = []
    heads = [opening(paragraph[1]) for paragraph in paragraphs]
    n = 0
    while n < len(paragraphs):
        head = heads[n]
        if head and not head.is_article and head.bare and n + 1 < len(paragraphs) and heads[n + 1] is None and not _SOLE.match(paragraphs[n + 1][1]):
            out.append(_joined(paragraphs[n], paragraphs[n + 1], f"{paragraphs[n][1].strip()}\n{paragraphs[n + 1][1]}"))
            n += 2
        else:
            out.append(paragraphs[n])
            n += 1
    return out


def normalise_counted(paragraphs: list[tuple]) -> tuple[list[tuple], int]:
    """Paragraphs as the comparison aligns them: (anchor, text), or (anchor, text, lines) when they came with lines;
    and how many pieces were set apart at a heading on the way (headings_cut, from the one pass)."""
    cut = cut_headings(paragraphs)
    return join_division_titles(join_article_headings(join_continuations(cut))), len(cut) - len(paragraphs)


def normalise_paragraphs(paragraphs: list[tuple]) -> list[tuple]:
    """Paragraphs as the comparison aligns them (see normalise_counted)."""
    return normalise_counted(paragraphs)[0]


@dataclass
class Segment:
    op: str  # equal | insert | delete
    text: str


@dataclass
class Row:
    kind: str  # equal | changed | moved | inserted | deleted
    segments: list[Segment] = field(default_factory=list)
    left_ref: str = ""  # anchor of the paragraph in the earlier version
    right_ref: str = ""
    left_text: str = ""  # the whole paragraph in the earlier version ("" when it has none)
    right_text: str = ""
    line_ends: int = 0  # words broken at a stored line end that were read as the other version prints them
    renumbered: bool = False  # a changed paragraph that differs only in the article number that opens it
    left_index: int = -1  # place of the paragraph in the earlier version, from 0; -1 when it has none. Rows stand in the
    right_index: int = -1  # order of the later version, in which a moved paragraph or one paired by its note can cross others

    @property
    def parts(self) -> list[dict]:
        """Segments grouped for display: runs of unchanged text, and changes. One change is a maximal run of
        removed and added segments, so a replacement ("dertig" -> "zestig") is one thing a reader can select."""
        out: list[dict] = []
        for seg in self.segments:
            if seg.op == "equal":
                out.append({"change": None, "text": seg.text})
            elif out and out[-1]["change"] is not None:
                out[-1]["segments"].append(seg)
            else:
                out.append({"change": sum(1 for p in out if p["change"] is not None), "segments": [seg]})
        for part in out:
            if part["change"] is not None:
                part["removed"] = "".join(s.text for s in part["segments"] if s.op == "delete").strip()
                part["added"] = "".join(s.text for s in part["segments"] if s.op == "insert").strip()
        return out

    def change(self, index: int) -> dict | None:
        return next((p for p in self.parts if p["change"] == index), None)


@dataclass
class Comparison:
    rows: list[Row]
    counts: dict  # kind -> number of paragraphs

    @property
    def identical(self) -> bool:
        return all(r.kind == "equal" for r in self.rows)

    @property
    def earlier(self) -> list[Row]:
        """The rows that hold a paragraph of the earlier version, in the order of that version."""
        return sorted((r for r in self.rows if r.left_index >= 0), key=lambda r: r.left_index)

    @property
    def line_ends(self) -> int:
        """Differences set aside in all paragraphs because a word is broken at a stored line end."""
        return sum(r.line_ends for r in self.rows)


def _breaks(text: str, lines: str) -> list[tuple[int, int, int]]:
    """Where the tokens of a paragraph stand across a stored line end that breaks a word: [(index, count, split)].
    A line breaks a word when it ends in a letter and a hyphen and the next line starts in lower case. count 1: the
    line ended in "-", which flow joins, so token `index` holds both halves and `split` characters of it stood before
    the line end. count 3: the line ended in a soft or non-breaking hyphen, after which flow leaves a space, so the
    halves are the tokens index and index + 2. Empty when the lines do not give exactly the text."""
    from .pdftext import flow

    rows = [row for row in (line.strip() for line in lines.split("\n")) if row]
    groups: list[list[str]] = [[]]
    for n, row in enumerate(rows):
        if n and _BROKEN.search(rows[n - 1]) and row[:1].islower():
            groups.append([])
        groups[-1].append(row)
    if len(groups) < 2:
        return []
    found, toks, joined = [], [], False
    for group in groups:
        part = tokens(flow("\n".join(group)))
        if toks and joined:
            found.append((len(toks) - 1, 1, len(toks[-1])))
            toks[-1] += part[0]
            part = part[1:]
        elif toks:
            found.append((len(toks) - 1, 3, 0))
            toks.append(" ")
        toks += part
        joined = group[-1].endswith("-")
    return found if toks == tokens(flow(text)) else []


def _read(toks: list[str], breaks: list[tuple[int, int, int]], other: frozenset[int]) -> tuple[list[str], list[str], dict[int, tuple[int, ...]]]:
    """The words of a paragraph and their keys, with the breaks numbered in `other` read the other way: a joined
    word as a hanging hyphen, a space and the next word ("netwerk-" " " "en"; the space is compared and not shown,
    its text is empty), two halves as one word. Also where those went."""
    start = {breaks[n][0]: n for n in other}
    texts, keys, at, i = [], [], {}, 0
    while i < len(toks):
        if i in start:
            _, count, split = breaks[start[i]]
            parts = [toks[i][:split], "", toks[i][split:]] if count == 1 else ["".join(toks[i:i + 3])]
            at[start[i]] = tuple(range(len(texts), len(texts) + len(parts)))
            texts += parts
            keys += [key(parts[0]), " ", key(parts[2])] if count == 1 else [key(toks[i]) + key(toks[i + 2])]
            i += count
        else:
            texts.append(toks[i])
            keys.append(key(toks[i]))
            i += 1
    return texts, keys, at


def _candidates(toks: list[str], breaks: list, changed: set[int], other_toks: list[str], other_breaks: list) -> frozenset[int]:
    """The breaks worth reading the other way: those the plain comparison reports as a difference, when the other
    paragraph holds the word the other reading gives (as it prints it, or across a line end of its own)."""
    words = {key(t) for t in other_toks} | {key(other_toks[i]) + key(other_toks[i + 2]) for i, count, _ in other_breaks if count == 3}
    hanging = {key(t) for t in other_toks if t.endswith("-")}
    chosen, free = set(), 0
    for n, (i, count, split) in enumerate(breaks):
        if i < free or changed.isdisjoint(range(i, i + count)):
            continue  # shares a token with the break before it, or already compares as equal
        if (key(toks[i][:split]) in hanging) if count == 1 else (key(toks[i]) + key(toks[i + 2]) in words):
            chosen.add(n)
            free = i + count
    return frozenset(chosen)


def _settle(ta: list[str], tb: list[str], breaks_a: list, breaks_b: list) -> tuple[list[str], list[str], list[str], list[str], list, int]:
    """Both paragraphs as words and keys, the opcodes that align a with b, and how many broken words were read the
    other way. A break is read the other way only where that makes the place equal: one word against the word the
    other version prints, or a hanging hyphen against a word of the other version that ends in a hyphen too. So
    without breaks, and wherever no such place exists, the result is the plain comparison."""
    other_a = other_b = None
    while True:
        xa, ka, at_a = _read(ta, breaks_a, other_a or frozenset())
        xb, kb, at_b = _read(tb, breaks_b, other_b or frozenset())
        opcodes = SequenceMatcher(None, ka, kb, autojunk=False).get_opcodes()
        if not (breaks_a or breaks_b):
            break
        a_to_b = {i: j for op, i1, i2, j1, _ in opcodes if op == "equal" for i, j in zip(range(i1, i2), range(j1, j1 + i2 - i1))}
        b_to_a = {j: i for i, j in a_to_b.items()}
        if other_a is None:  # the plain comparison was made: pick the breaks that stand in what it reports
            other_a = _candidates(ta, breaks_a, set(range(len(ta))) - set(a_to_b), tb, breaks_b)
            other_b = _candidates(tb, breaks_b, set(range(len(tb))) - set(b_to_a), ta, breaks_a)
            if not (other_a or other_b):
                break
            continue

        def holds(units: tuple[int, ...], pairs: dict[int, int], opposite: list[str]) -> bool:
            return all(u in pairs for u in units) and (len(units) == 1 or opposite[pairs[units[0]]].endswith("-"))

        keep_a = frozenset(n for n in other_a if holds(at_a[n], a_to_b, xb))
        keep_b = frozenset(n for n in other_b if holds(at_b[n], b_to_a, xa))
        if (keep_a, keep_b) == (other_a, other_b):
            break
        other_a, other_b = keep_a, keep_b
    return xa, ka, xb, kb, opcodes, len(other_a or ()) + len(other_b or ())


_MIRROR = {"equal": "equal", "replace": "replace", "insert": "delete", "delete": "insert"}


def _apart(ka: list[str], kb: list[str], opcodes: list) -> int:
    """How many words of the two paragraphs an alignment leaves outside its equal stretches."""
    return sum(sum(1 for k in ka[i1:i2] + kb[j1:j2] if k not in (" ", "")) for op, i1, i2, j1, j2 in opcodes if op != "equal")


def _align(a: str, b: str, a_lines: str = "", b_lines: str = "") -> tuple[list[str], list[str], list[str], list[str], list, int]:
    """Both paragraphs as words and keys, the opcodes that align them, and how many broken words were read the other
    way (see _settle). Without stored lines, or without a broken word in them, this is the plain comparison of a with b.

    With a broken word the result does not depend on which version is named first. The alignment of two word
    sequences can differ with their order (where words stand several times, another of their places may be matched),
    and with it the breaks that make a place equal: a paragraph was unchanged in one direction and reworded in the
    other. So the two are aligned in both orders and the alignment that leaves fewer words apart is taken, read from
    the side it was asked from; when both leave as many, the one that starts from the paragraph that sorts first."""
    ta, tb = tokens(a), tokens(b)
    breaks_a = _breaks(a, a_lines) if "\n" in a_lines else []
    breaks_b = _breaks(b, b_lines) if "\n" in b_lines else []
    there = _settle(ta, tb, breaks_a, breaks_b)
    if not (breaks_a or breaks_b):
        return there
    xb, kb, xa, ka, opcodes, line_ends = _settle(tb, ta, breaks_b, breaks_a)
    if (_apart(kb, ka, opcodes), (b, b_lines)) < (_apart(there[1], there[3], there[4]), (a, a_lines)):
        return xa, ka, xb, kb, [(_MIRROR[op], j1, j2, i1, i2) for op, i1, i2, j1, j2 in opcodes], line_ends
    return there


def diff_words(a: str, b: str, a_lines: str = "", b_lines: str = "") -> list[Segment]:
    """The words of b marked against a. a_lines, b_lines: the same texts with their stored line ends, when known."""
    ta, _, tb, _, opcodes, _ = _align(a, b, a_lines, b_lines)
    return _segments(ta, tb, opcodes)


def _segments(ta: list[str], tb: list[str], opcodes: list) -> list[Segment]:
    out: list[Segment] = []

    def push(op: str, text: str) -> None:
        if not text:
            return
        if out and out[-1].op == op:
            out[-1].text += text
        else:
            out.append(Segment(op, text))

    for op, i1, i2, j1, j2 in opcodes:
        if op == "equal" or op == "replace" and form("".join(ta[i1:i2])) == form("".join(tb[j1:j2])):  # "etla" / "et la"
            push("equal", "".join(tb[j1:j2]))
        elif op != "replace" and not without_calls("".join(ta[i1:i2] + tb[j1:j2])):  # only the number that calls a note
            push("equal", "".join(tb[j1:j2]))
        else:
            if op in ("delete", "replace"):
                push("delete", "".join(ta[i1:i2]))
            if op in ("insert", "replace"):
                push("insert", "".join(tb[j1:j2]))
    # A change must not begin or end inside whitespace-only noise: fold whitespace-only changes into equality.
    for seg in out:
        if seg.op != "equal" and seg.text.strip() == "":
            seg.op = "equal" if seg.op == "insert" else "drop"
    merged: list[Segment] = []
    for seg in out:
        if seg.op == "drop":
            continue
        if merged and merged[-1].op == seg.op:
            merged[-1].text += seg.text
        else:
            merged.append(seg)
    # One convention for where the space goes: a changed word carries the space after it ("bevoegde "), not before.
    for n in range(1, len(merged) - 1):
        seg, prev, nxt = merged[n], merged[n - 1], merged[n + 1]
        if seg.op != "equal" and prev.op == "equal" and nxt.op == "equal" and seg.text[:1] == " " and nxt.text[:1] == " " and not seg.text.endswith(" "):
            prev.text += " "
            seg.text = seg.text[1:] + " "
            nxt.text = nxt.text[1:]
    return [seg for seg in merged if seg.text]


_IDENTICAL, _PAIR = 10**18, 10**9  # what an identical pair and any pair weigh beside the similarity, in thousandths: more than all pairs of a text together


def common_words(masks: dict[str, int], size: int, other: tuple[str, ...]) -> int:
    """The length of the longest sequence of words that two paragraphs share in order. masks: for each word of the one
    (of `size` words) its places as bits; one addition per word of the other counts for all places at once (Hyyrö 2004)."""
    row = full = (1 << size) - 1
    for word in other:
        hit = row & masks.get(word, 0)
        row = ((row + hit) | (row - hit)) & full
    return size - row.bit_count()


def _masks(own: tuple[str, ...]) -> dict[str, int]:
    masks: dict[str, int] = defaultdict(int)
    for n, word in enumerate(own):
        masks[word] |= 1 << n
    return masks


class _Side:
    """One version as it is paired: of each paragraph its form, its words and the heading it opens with."""

    def __init__(self, paragraphs: list[tuple]):
        texts = [p[1] for p in paragraphs]
        self.forms = [form(text) for text in texts]
        self.heads = [opening(text) for text in texts]
        # A division is judged by its title: its number and note are a label.
        self.words = [(words(head.rest) if head and not head.is_article else ()) or words(text) for text, head in zip(texts, self.heads)]


def _similar(left: _Side, right: _Side, lefts: list[int], rights: list[int]) -> dict[int, list[tuple[int, int]]]:
    """For each paragraph of the earlier version the paragraphs of the later one that are at least SIMILAR to it, with the
    similarity in thousandths: twice the common words by the words of both. The words two paragraphs share, whatever their
    order, bound it from above: only pairs that reach SIMILAR by that are measured."""
    by_form: dict[str, list[int]] = defaultdict(list)
    by_words: dict[tuple, list[int]] = defaultdict(list)
    for j in rights:
        by_form[right.forms[j]].append(j)
        by_words[right.words[j]].append(j)
    texts = list(by_words)
    holders: dict[tuple[str, int], list[int]] = defaultdict(list)  # (word, its nth occurrence) -> the texts that hold it
    for t, own in enumerate(texts):
        for word, count in Counter(own).items():
            for n in range(count):
                holders[word, n].append(t)
    measured: dict[tuple, list[tuple[int, int]]] = {}
    found: dict[int, list[tuple[int, int]]] = {}
    for i in lefts:
        own = left.words[i]
        if own not in measured:
            shared: Counter = Counter()
            for word, count in Counter(own).items():
                for n in range(count):
                    shared.update(holders.get((word, n), ()))
            masks, measured[own] = _masks(own), []
            for t, most in shared.items():
                size = len(own) + len(texts[t])
                if 2 * most >= SIMILAR * size and 2 * (common := common_words(masks, len(own), texts[t])) >= SIMILAR * size:
                    measured[own].append((t, round(2000 * common / size)))
        same = by_form.get(left.forms[i], [])
        pairs = [(j, 1000) for j in same] + [(j, alike) for t, alike in measured[own] for j in by_words[texts[t]] if right.forms[j] != left.forms[i]]
        if pairs:
            found[i] = pairs
    return found


def _noted(left: _Side, right: _Side) -> tuple[dict[int, int], set[int]]:
    """The pairs that the later version prints itself, {earlier: later}, and its paragraphs marked as new. "Art. 4 (vroeger
    art. 3)" is article 3 of the bill: of the earlier version its article 3, or, when that version prints such notes
    itself, the article with the same note or the un-noted article 3. "(nieuw)" says that the bill has no such article, so
    it tells nothing when the earlier version prints notes itself. A note that names no paragraph, or several, is left aside."""
    noted_before = any(head and head.former for head in left.heads)
    places: dict[tuple[str, str], list[int]] = defaultdict(list)
    for i, head in enumerate(left.heads):
        if head and head.former != _NEW:
            places[head.former or head.name].append(i)
    fixed, new = {}, set()
    for j, head in enumerate(right.heads):
        if head and head.former == _NEW:
            if not noted_before:
                new.add(j)
        elif head and head.former:
            named = places.get(head.former, [])
            if len(named) == 1 and named[0] not in fixed:
                fixed[named[0]] = j
    return fixed, new


def _most_pairs(candidates: dict[int, list[int]]) -> dict[int, int]:
    """The largest set of pairs in which no paragraph stands twice (augmenting paths, breadth first). Whoever has the most alike
    candidate chooses first: one that is paired stays paired, so a paragraph printed elsewhere word for word is never left over
    for one that is only much like it."""
    left_of: dict[int, int] = {}
    pairs: dict[int, int] = {}
    for start in candidates:
        reached: dict[int, int] = {}  # paragraph of the later version -> the one of the earlier it was reached from
        queue, end = [start], None
        for i in queue:
            for j in candidates[i]:
                if j not in reached:
                    reached[j] = i
                    if j not in left_of:
                        end = j
                        break
                    queue.append(left_of[j])
            if end is not None:
                break
        while end is not None:
            i = reached[end]
            left_of[end], pairs[i], end = i, end, pairs.get(i)
    return pairs


def _chain(weights: dict[int, list[tuple[int, int]]], size: int) -> list[tuple[int, int]]:
    """The heaviest set of pairs in which both numbers rise (size: paragraphs of the later version). The best chain that ends
    before each place of the later version is kept in a tree of prefix maxima, so the work grows with the number of
    pairs that can be made."""
    best: list[tuple[int, tuple | None]] = [(0, None)] * (size + 1)
    for i in sorted(weights):
        ending = []
        for j, weight in weights[i]:
            before, at = (0, None), j
            while at > 0:
                before = max(before, best[at], key=lambda entry: entry[0])
                at -= at & -at
            ending.append((j, (before[0] + weight, (i, j, before[1]))))
        for j, entry in ending:  # after all of paragraph i were weighed: it is paired once
            at = j + 1
            while at <= size:
                if entry[0] > best[at][0]:
                    best[at] = entry
                at += at & -at
    last, at = (0, None), size
    while at > 0:
        last = max(last, best[at], key=lambda entry: entry[0])
        at -= at & -at
    pairs, link = [], last[1]
    while link is not None:
        pairs.append(link[:2])
        link = link[2]
    return pairs[::-1]


def _paired(left: tuple, right: tuple) -> Row:
    """Two paragraphs that are one paragraph of the text, compared word by word. When every difference between them is one
    that is left aside (see form) or a word broken at a stored line end, they are the same."""
    ta, _, tb, _, opcodes, line_ends = _align(left[1], right[1], _lines(left), _lines(right))
    segments = _segments(ta, tb, opcodes)
    if form(left[1]) == form(right[1]) or all(seg.op == "equal" for seg in segments):
        return Row("equal", [Segment("equal", right[1])], left[0], right[0], left[1], right[1], line_ends=line_ends)
    renumbered = renumbered_only(left[1], right[1])
    return Row("changed", segments, left[0], right[0], left[1], right[1], line_ends=line_ends, renumbered=renumbered)


KINDS = ("equal", "changed", "moved", "inserted", "deleted")


def compare(left: list[tuple], right: list[tuple]) -> Comparison:
    """left/right: paragraphs as (anchor, text) or (anchor, text, text with its stored line ends), earlier version first.
    The rows stand in the order of the later version, a removed paragraph after the one it followed in the
    earlier version."""
    a, b = _Side(left), _Side(right)
    fixed, new = _noted(a, b)
    taken = set(fixed.values())
    similar = _similar(a, b, [i for i in range(len(left)) if i not in fixed], [j for j in range(len(right)) if j not in taken and j not in new])
    in_order = _chain({i: [(j, _PAIR + alike + (_IDENTICAL if a.forms[i] == b.forms[j] else 0)) for j, alike in pairs] for i, pairs in similar.items()}, len(right))
    paired_left, paired_right = {i for i, _ in in_order}, {j for _, j in in_order}
    left_over = {i: rest for i, pairs in similar.items() if i not in paired_left and
                 (rest := sorted((-alike, j) for j, alike in pairs if alike >= 1000 * MOVED and j not in paired_right))}
    moved = _most_pairs({i: [j for _, j in left_over[i]] for i in sorted(left_over, key=lambda i: (left_over[i][0][0], i))})
    partner = {j: i for i, j in [*in_order, *fixed.items(), *moved.items()]}
    held = {i for i in partner.values() if i not in moved}
    rows: list[Row] = []

    def removed(after: int) -> None:
        """The removed paragraphs that stood between the paired paragraph `after` and the next one."""
        for n in range(after + 1, len(left)):
            if n in held:
                break
            if n not in moved:
                rows.append(Row("deleted", [Segment("delete", left[n][1])], left_ref=left[n][0], left_text=left[n][1], left_index=n))

    removed(-1)
    for j, paragraph in enumerate(right):
        i = partner.get(j, -1)
        if i < 0:
            rows.append(Row("inserted", [Segment("insert", paragraph[1])], right_ref=paragraph[0], right_text=paragraph[1], right_index=j))
            continue
        row = _paired(left[i], paragraph)
        row.left_index, row.right_index = i, j
        rows.append(row)
        if i in moved:
            row.kind = "moved"
        else:
            removed(i)
    return Comparison(rows, {kind: sum(1 for r in rows if r.kind == kind) for kind in KINDS})
