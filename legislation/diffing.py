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

# 0.2: a heading "Art. 4 (vroeger art. 3)" or "Art. 3 (nieuw)" is joined to its paragraph
# 0.3: read with the stored line ends: a word broken there, and a heading on a line of its own inside a block
# 0.4: one alignment of the whole text (_chain); before, identical paragraphs that repeat could tie the wrong places together
ENGINE_VERSION = "diff-0.4"
SIMILAR = 0.5
_TOKEN = re.compile(r"\s+|[^\W_]+(?:[-’'][^\W_]+)*-?|[^\w\s]|_", re.UNICODE)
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
    return _SOFT_HYPHEN.sub("", token.translate(_QUOTES))


def _keys(text: str) -> list[str]:
    return [k for k in (key(t) for t in tokens(text)) if k != " " and k != ""]


# An adopted text prints the number an article had before ("Art. 4 (vroeger art. 3)", "(ancien art. 3)", also
# "... partim") or that it is new ("(nieuw)", "(nouveau)"). That note belongs to the heading, not to the wording.
_NOTE = r"(?:\s*\((?:(?:vroeger|ancien)\s+art(?:ikel|icle|\.)?\s*\d+[\w/.]*(?:\s+partim)?|nieuw|nouveau)\))?"
_NUMBER = r"\s*\d+(?:er|[a-z]+)?(?:/\d+)?"
_ARTICLE_ONLY = re.compile(rf"^Art(?:icle|ikel|ikel\.|\.)?{_NUMBER}{_NOTE}\.?$", re.IGNORECASE)
_ARTICLE_HEAD = re.compile(rf"^Art(?:icle|ikel|\.){_NUMBER}{_NOTE}\.?\s+", re.IGNORECASE)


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
        elif _ARTICLE_ONLY.match(text.strip()):
            pending = (anchor, text.strip(), *paragraph[2:])
        else:
            out.append((anchor, text, *paragraph[2:]))
    if pending is not None:
        out.append(pending)
    return out


def heading_length(text: str) -> int:
    """How many characters of a paragraph are the article heading that opens it, with the space after it; 0 when it
    opens with none. What follows a heading is the article's first sentence, so it never starts with a lower-case
    letter: "Artikel 12 van dezelfde wet wordt opgeheven." opens with a reference to an article of another act, and
    there the number is wording."""
    match = _ARTICLE_HEAD.match(text)
    return 0 if match is None or text[match.end():match.end() + 1].islower() else match.end()


def opens_with_article(text: str) -> bool:
    """The paragraph is an article heading alone, or opens with one."""
    text = text.strip()
    return bool(_ARTICLE_ONLY.match(text)) or heading_length(text) > 0


def renumbered_only(left: str, right: str) -> bool:
    """Two paired paragraphs differ only in the article number that opens them (and its "vroeger art." note): the
    article was renumbered because others were added or removed before it, its wording did not change. A number
    inside the text is wording and counts as a change, also when the paragraph opens with it ("Artikel 12 van ...")."""
    left, right = left.strip(), right.strip()
    return _keys(left[heading_length(left):]) == _keys(right[heading_length(right):])


_OPEN_END = re.compile(r"[^\s.;:!?”\"»)…]$")


def join_continuations(paragraphs: list[tuple]) -> list[tuple]:
    """A paragraph cut by a page or column break arrives as two blocks. Join a block that ends without closing
    punctuation to a following block that starts with a lower-case letter. Applied to both versions alike."""
    out: list[tuple] = []
    for paragraph in paragraphs:
        anchor, text = paragraph[0], paragraph[1].strip()
        if out and text[:1].islower() and _OPEN_END.search(out[-1][1]):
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
    if line[0] == "A" and _ARTICLE_ONLY.match(line):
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
        starts = {0}
        for n in range(len(rows)):
            kind = _heading_line(rows, n)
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


def normalise_counted(paragraphs: list[tuple]) -> tuple[list[tuple], int]:
    """Paragraphs as the comparison aligns them: (anchor, text), or (anchor, text, lines) when they came with lines;
    and how many pieces were set apart at a heading on the way (headings_cut, from the one pass)."""
    cut = cut_headings(paragraphs)
    return join_article_headings(join_continuations(cut)), len(cut) - len(paragraphs)


def normalise_paragraphs(paragraphs: list[tuple]) -> list[tuple]:
    """Paragraphs as the comparison aligns them (see normalise_counted)."""
    return normalise_counted(paragraphs)[0]


@dataclass
class Segment:
    op: str  # equal | insert | delete
    text: str


@dataclass
class Row:
    kind: str  # equal | changed | inserted | deleted
    segments: list[Segment] = field(default_factory=list)
    left_ref: str = ""  # anchor of the paragraph in the earlier version
    right_ref: str = ""
    left_text: str = ""  # the whole paragraph in the earlier version ("" when it has none)
    right_text: str = ""
    line_ends: int = 0  # words broken at a stored line end that were read as the other version prints them
    renumbered: bool = False  # a changed paragraph that differs only in the article number that opens it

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
    return found if toks == tokens(text) else []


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


def _body(texts: list[str], keys: list[str]) -> list[str]:
    """The keys of the words that follow the article heading a paragraph opens with."""
    skip, i = heading_length("".join(texts)), 0
    while skip > 0 and i < len(texts):
        skip -= len(texts[i])
        i += 1
    return [k for k in keys[i:] if k not in (" ", "")]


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
        if op == "equal":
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


def _weights(left: list[str], right: list[str]) -> dict[int, list[tuple[int, int]]]:
    """For each paragraph of the earlier version (its keys, one space between two) the paragraphs of the later one it can be
    paired with and the weight of that pair. The words two paragraphs share, whatever their order, bound their similarity
    from above: only pairs that reach SIMILAR by it are compared."""
    texts = list(dict.fromkeys(right))
    places: dict[str, list[int]] = defaultdict(list)
    for j, text in enumerate(right):
        places[text].append(j)
    words = [text.split(" ") if text else [] for text in texts]
    holders: dict[tuple[str, int], list[int]] = defaultdict(list)  # (word, its nth occurrence) -> the texts that hold it
    for t, own in enumerate(words):
        for word, count in Counter(own).items():
            for n in range(count):
                holders[word, n].append(t)
    pairs: dict[str, list[tuple[int, int]]] = {}
    for text in dict.fromkeys(left):
        own = text.split(" ") if text else []
        shared: Counter = Counter()
        for word, count in Counter(own).items():
            for n in range(count):
                shared.update(holders.get((word, n), ()))
        found = [(j, _IDENTICAL + _PAIR + 1000) for j in places.get(text, ())]
        for t, common in shared.items():
            if texts[t] != text and 2 * common >= SIMILAR * (len(own) + len(words[t])):
                similarity = SequenceMatcher(None, own, words[t], autojunk=False).ratio()
                if similarity >= SIMILAR:
                    found += [(j, _PAIR + round(1000 * similarity)) for j in places[texts[t]]]
        pairs[text] = found
    return {i: pairs[text] for i, text in enumerate(left) if pairs[text]}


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
    """Two paragraphs that are at least half alike, compared word by word. When every difference between them is a
    word broken at a stored line end, they are the same paragraph."""
    ta, ka, tb, kb, opcodes, line_ends = _align(left[1], right[1], _lines(left), _lines(right))
    segments = _segments(ta, tb, opcodes)
    if all(seg.op == "equal" for seg in segments):
        return Row("equal", [Segment("equal", right[1])], left[0], right[0], left[1], right[1], line_ends=line_ends)
    renumbered = renumbered_only(left[1], right[1]) or (line_ends > 0 and _body(ta, ka) == _body(tb, kb))
    return Row("changed", segments, left[0], right[0], left[1], right[1], line_ends=line_ends, renumbered=renumbered)


def compare(left: list[tuple], right: list[tuple]) -> Comparison:
    """left/right: paragraphs as (anchor, text) or (anchor, text, text with its stored line ends), earlier version first."""
    lk = [" ".join(_keys(p[1])) for p in left]
    rk = [" ".join(_keys(p[1])) for p in right]
    rows: list[Row] = []

    def deleted(i):
        rows.append(Row("deleted", [Segment("delete", left[i][1])], left_ref=left[i][0], left_text=left[i][1]))

    def inserted(j):
        rows.append(Row("inserted", [Segment("insert", right[j][1])], right_ref=right[j][0], right_text=right[j][1]))

    i = j = 0
    for x, y in [*_chain(_weights(lk, rk), len(right)), (len(left), len(right))]:
        for n in range(i, x):
            deleted(n)
        for n in range(j, y):
            inserted(n)
        if x < len(left) and y < len(right):
            rows.append(Row("equal", [Segment("equal", right[y][1])], left[x][0], right[y][0], left[x][1], right[y][1]) if lk[x] == rk[y] else _paired(left[x], right[y]))
        i, j = x + 1, y + 1
    counts = {k: sum(1 for r in rows if r.kind == k) for k in ("equal", "changed", "inserted", "deleted")}
    return Comparison(rows, counts)
