"""Word-level comparison of two versions of a text, paragraph by paragraph.

Deterministic and dependency-free (difflib with autojunk off). Two steps:

1. paragraphs are aligned: identical ones pair up; inside a changed stretch, paragraphs are paired in order when
   they are at least SIMILAR alike, the others are whole insertions or deletions;
2. paired paragraphs are compared word by word.

Words are compared by a key that ignores case-preserving noise the PDF extraction introduces: hyphens (a word
split at a line end reads "iden-tique"), the kind of apostrophe or quotation mark, and non-breaking spaces.
The price, stated on the page: a change that consists only of a hyphen or of the style of a quotation mark is
not shown. Moved text appears as a deletion and an insertion.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher

ENGINE_VERSION = "diff-0.2"  # 0.2: a heading "Art. 4 (vroeger art. 3)" or "Art. 3 (nieuw)" is joined to its paragraph
SIMILAR = 0.5
_TOKEN = re.compile(r"\s+|[^\W_]+(?:[-’'][^\W_]+)*-?|[^\w\s]|_", re.UNICODE)
_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "«": '"', "»": '"', "\u00a0": " ", "\u202f": " "})


_LETTER = r"[^\W\d_]"
_SOFT_HYPHEN = re.compile(rf"(?<={_LETTER})-(?={_LETTER})|(?<={_LETTER})-$")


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


def join_article_headings(paragraphs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """One printing sets "Art. 2" on a line of its own, another runs it into the paragraph ("Art. 2. In ...").
    Join a paragraph that is only an article number to the one after it, so both printings segment alike."""
    out: list[tuple[str, str]] = []
    pending: tuple[str, str] | None = None
    for anchor, text in paragraphs:
        if pending is not None:
            out.append((pending[0], f"{pending[1]} {text}"))
            pending = None
        elif _ARTICLE_ONLY.match(text.strip()):
            pending = (anchor, text.strip())
        else:
            out.append((anchor, text))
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


def join_continuations(paragraphs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """A paragraph cut by a page or column break arrives as two blocks. Join a block that ends without closing
    punctuation to a following block that starts with a lower-case letter. Applied to both versions alike."""
    out: list[tuple[str, str]] = []
    for anchor, text in paragraphs:
        text = text.strip()
        if out and text[:1].islower() and _OPEN_END.search(out[-1][1]):
            previous = out[-1][1]
            joiner = "" if previous.endswith("-") else " "
            out[-1] = (out[-1][0], previous + joiner + text)
        else:
            out.append((anchor, text))
    return out


def normalise_paragraphs(paragraphs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    return join_article_headings(join_continuations(paragraphs))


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


def diff_words(a: str, b: str) -> list[Segment]:
    ta, tb = tokens(a), tokens(b)
    ka, kb = [key(t) for t in ta], [key(t) for t in tb]
    out: list[Segment] = []

    def push(op: str, text: str) -> None:
        if not text:
            return
        if out and out[-1].op == op:
            out[-1].text += text
        else:
            out.append(Segment(op, text))

    for op, i1, i2, j1, j2 in SequenceMatcher(None, ka, kb, autojunk=False).get_opcodes():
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


def _similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, _keys(a), _keys(b), autojunk=False).ratio()


def compare(left: list[tuple[str, str]], right: list[tuple[str, str]]) -> Comparison:
    """left/right: paragraphs as (anchor, text), earlier version first."""
    lk = [" ".join(_keys(t)) for _, t in left]
    rk = [" ".join(_keys(t)) for _, t in right]
    rows: list[Row] = []

    def deleted(i):
        rows.append(Row("deleted", [Segment("delete", left[i][1])], left_ref=left[i][0], left_text=left[i][1]))

    def inserted(j):
        rows.append(Row("inserted", [Segment("insert", right[j][1])], right_ref=right[j][0], right_text=right[j][1]))

    for op, i1, i2, j1, j2 in SequenceMatcher(None, lk, rk, autojunk=False).get_opcodes():
        if op == "equal":
            for i, j in zip(range(i1, i2), range(j1, j2)):
                rows.append(Row("equal", [Segment("equal", right[j][1])], left[i][0], right[j][0], left[i][1], right[j][1]))
        elif op == "delete":
            for i in range(i1, i2):
                deleted(i)
        elif op == "insert":
            for j in range(j1, j2):
                inserted(j)
        else:  # a stretch where both sides differ: pair similar paragraphs in order
            j = j1
            for i in range(i1, i2):
                best = next((jj for jj in range(j, j2) if _similarity(left[i][1], right[jj][1]) >= SIMILAR), None)
                if best is None:
                    deleted(i)
                    continue
                for jj in range(j, best):
                    inserted(jj)
                rows.append(Row("changed", diff_words(left[i][1], right[best][1]), left[i][0], right[best][0], left[i][1], right[best][1]))
                j = best + 1
            for jj in range(j, j2):
                inserted(jj)
    counts = {k: sum(1 for r in rows if r.kind == k) for k in ("equal", "changed", "inserted", "deleted")}
    return Comparison(rows, counts)
