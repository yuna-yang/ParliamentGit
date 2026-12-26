"""Passages printed under an article heading, and the article a paragraph of a bill stands under.

A commentary on the articles, an opinion of the Council of State and the article-by-article part of a committee
report are printed as a run of passages, each opened by a heading that names one or more articles ("Art. 5",
"Artikel 5", "Artikelen 5 tot 9", "Article 5", "Art. 5 à 9", "Art. 4/1 (nieuw)"). This module reads those headings
and cuts the run at them. Nothing else ties a passage to an article: not its wording, not a number inside a sentence.

The numbers are kept as printed, in one spelling ("1er" and "premier" are "1"; "5/1" and "2bis" stay). A range of
whole numbers ("5 tot 9") is the numbers it spans, because that is what the heading says; a range between numbers
that are not whole ("5/1 tot 5/4") is its two ends only, and the passage says so.

Pure: blocks in, positions out. Deterministic, standard library only.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

PASSAGES_VERSION = "passages-0.1"

_LATIN = r"(?:bis|ter|quater|quinquies|sexies|septies|octies|novies|decies)"
_NUMBER = rf"(?:\d{{1,4}}(?:er|ste|de|e)?(?:/\d{{1,3}})?(?:\s?{_LATIN})?|premier)"
# What an adopted text or a report prints behind a number: that the article is new, or which number it had before.
_NOTE = r"(?:\s*\((?:nieuw|nouveau|nouvelle|(?:vroeger|vroegere|ancien|anciens|ancienne)\s[^()]{1,60})\))?"
_RANGE = r"tot en met|t\.e\.m\.|t/m|tot|à|[-–]"
_LIST = r",|en|et"
_WORD = r"(?:Artikel(?:en)?|ARTIKEL(?:EN)?|Articles?|ARTICLES?|Art\.|ART\.)"
_HEADING = re.compile(rf"^{_WORD}\s*({_NUMBER}{_NOTE}(?:\s*(?:{_RANGE}|{_LIST})\s*{_NUMBER}{_NOTE})*)\s*\.?$")
_ONLY = re.compile(r"^(?:Enig artikel|ENIG ARTIKEL|Article unique|ARTICLE UNIQUE)\.?$")
_PIECE = re.compile(rf"({_NUMBER}){_NOTE}\s*({_RANGE}|{_LIST})?\s*")
# The same heading at the start of a paragraph of a bill, with the article's first sentence behind it ("Art. 5. In ...").
_OPENS = re.compile(rf"^(?:Art(?:ikel|icle|\.)|ARTIKEL|ARTICLE|ART\.)\s*({_NUMBER}){_NOTE}\.?(?=\s|$)")
_OPENS_ONLY = re.compile(r"^(?:Enig artikel|Article unique)\b", re.IGNORECASE)
# The number of a division of a text, alone on its line: it stands between two articles and belongs to neither.
DIVISION = re.compile(r"^(?i:hoofdstuk|chapitre|titel|titre|afdeling|section|onderafdeling|sous-section|boek|livre|deel|partie)\s+(?:\d+|[IVXLC]+|premier|première|eerste|enig|unique)"
                      r"(?i:er|re|ère|ste|de)?(?:/\d+)?(?:\s?(?i:bis|ter|quater))?(?:\s*\((?i:nieuw|nouveau|nouvelle|(?:vroeger|ancien(?:ne)?)\s[^()]{1,40})\))?\.?(?:\s*[–—-]\s*\S.*)?$")
RULE = re.compile(r"^(?:\*\s*){2,}$")  # "* * *": printed between the last article and what is said of the text as a whole
UNIQUE = "unique"  # the key of "Enig artikel" / "Article unique": printed without a number, so kept without one
MAX_RANGE = 500  # a longer range of whole numbers is not a heading of a text


def article_key(number: str) -> str:
    """One spelling of an article number as printed: "1er", "1ste" and "premier" are "1"; "5/1" and "2 bis" keep
    what follows the number ("5/1", "2bis")."""
    text = number.strip().casefold()
    if text == "premier":
        return "1"
    match = re.fullmatch(rf"(\d+)(?:er|ste|de|e)?(/\d+)?\s?({_LATIN})?", text)
    if match is None:
        raise ValueError(f"not an article number: {number!r}")
    return (match.group(1).lstrip("0") or "0") + (match.group(2) or "") + (match.group(3) or "")


@dataclass(frozen=True)
class Heading:
    printed: str  # the line as printed
    articles: tuple  # article keys the heading names, in the order printed; a range of whole numbers is spelled out
    ends_only: bool = False  # the heading prints a range between numbers that are not whole: only its two ends are listed


def read_heading(line: str) -> Heading | None:
    """The articles a line names when the line is an article heading and nothing else; None when it is not."""
    line = " ".join(line.split())
    if _ONLY.match(line):
        return Heading(line, (UNIQUE,))
    match = _HEADING.match(line)
    if match is None:
        return None
    keys: list[str] = []
    ends_only = False
    pending = None  # the number a range starts at
    for piece in _PIECE.finditer(match.group(1)):
        key, joiner = article_key(piece.group(1)), (piece.group(2) or "").strip()
        if pending is not None:
            if pending.isdigit() and key.isdigit() and 0 < int(key) - int(pending) <= MAX_RANGE:
                keys += [str(n) for n in range(int(pending) + 1, int(key) + 1)]
            else:
                keys.append(key)
                ends_only = True
            pending = None
        else:
            keys.append(key)
        if joiner and re.fullmatch(_RANGE, joiner):
            pending = key
    if pending is not None:  # "Art. 5 tot": a range without its end is no heading
        return None
    return Heading(line, tuple(dict.fromkeys(keys)), ends_only)


def opening_article(text: str) -> str | None:
    """The key of the article whose heading opens a paragraph of a text (on one line): "Art. 5. De Koning ..." gives
    "5". None when the paragraph opens with no heading. What follows a heading is the article's first sentence, so it
    never starts in lower case: "Artikel 12 van dezelfde wet wordt opgeheven." is a sentence about another act."""
    text = text.strip()
    if _OPENS_ONLY.match(text):
        return UNIQUE
    match = _OPENS.match(text)
    if match is None or text[match.end():].lstrip()[:1].islower():
        return None
    return article_key(match.group(1))


def articles_of(paragraphs: list[str]) -> list[str | None]:
    """For every paragraph of a version of a text, in order: the key of the article it stands under, by the heading
    that opens it or the last paragraph before it that a heading opens. None before the first article, and for the
    number of a division and what follows it up to the next article (a chapter heading and its title stand between
    two articles)."""
    out: list[str | None] = []
    current: str | None = None
    for text in paragraphs:
        opened = opening_article(text)
        if opened is not None:
            current = opened
        elif DIVISION.match(" ".join(text.split())):
            current = None
        out.append(current)
    return out


@dataclass
class Found:
    """One passage: from the heading line to the line before the next heading of its language."""

    heading: Heading
    language: str  # nl | fr | und (a heading in a block without a determined language)
    start: int  # index of the block that holds the heading, in the blocks given
    start_line: int  # index of the heading line among the stored lines of that block
    end: int = 0  # index of the last block of the passage
    end_line: int | None = None  # lines of the last block that belong to the passage; None: all of them
    members: list = field(default_factory=list)  # indexes of the blocks of the passage (its language and the undetermined ones)


def _lines(block) -> list[str]:
    return [line.strip() for line in block.text.split("\n") if line.strip()]


def heading_lines(block) -> list[tuple[int, Heading]]:
    """The article headings that stand on a line of their own in one block: (line index, heading). The evidence is in
    the stored lines alone, as for the comparison (legislation.diffing): the line after a heading does not run on in
    lower case, and the line before it is not left open by a comma or a hyphen."""
    rows = _lines(block)
    found = []
    for n, row in enumerate(rows):
        heading = read_heading(row)
        if heading is None:
            continue
        if n + 1 < len(rows) and rows[n + 1][:1].islower():
            continue
        if n and rows[n - 1][-1] in ",-\u00ad\u2010\u2011":
            continue
        found.append((n, heading))
    return found


def _language(block, heading: Heading) -> str:
    if block.language in ("nl", "fr"):
        return block.language
    word = heading.printed.split()[0].casefold()
    if word.startswith(("artikel", "enig")):
        return "nl"
    if word.startswith("article"):
        return "fr"
    return "und"


def find_passages(blocks: list, first: int, last: int) -> list[Found]:
    """The passages of blocks[first..last] (a section of a document, in reading order), in the order their headings
    stand. A passage of one language runs to the line before the next article heading of that language (or of a block
    without a determined language), to the number of a division or a line of asterisks in a block of that language, or
    to the end of the section. Its blocks are those of its language and those without a determined language in between; a passage
    whose own heading has no determined language takes every block."""
    out: list[Found] = []
    open_: dict[str, Found] = {}

    def close(language: str, index: int, line: int) -> None:
        for held in [key for key in open_ if language == "und" or key in (language, "und")]:
            passage = open_.pop(held)
            if line == 0:
                passage.end = max((m for m in passage.members if m < index), default=passage.start)
                passage.members = [m for m in passage.members if m <= passage.end]
            else:
                passage.end, passage.end_line = index, line
                passage.members = [m for m in passage.members if m <= index]

    for index in range(first, last + 1):
        block = blocks[index]
        rows = _lines(block)
        headings = heading_lines(block)
        for passage in open_.values():
            if passage.language == "und" or block.language in (passage.language, "und"):
                passage.members.append(index)
        # The number of a division printed before the block's first article heading ends the passage above it: a
        # chapter heading and its title stand between two articles and belong to neither. So does a line of asterisks.
        division = next((n for n, row in enumerate(rows) if DIVISION.match(row) or RULE.match(row)), None)
        if division is not None and (not headings or division < headings[0][0]) and block.language in ("nl", "fr", "und"):
            close(block.language, index, division)
        for line, heading in headings:
            language = _language(block, heading)
            close(language, index, line)
            passage = Found(heading, language, index, line, members=[index])
            open_[language] = passage
            out.append(passage)
    for passage in open_.values():
        passage.end = max(passage.members, default=passage.start)
    return out


def passage_lines(blocks: list, passage: Found) -> list[tuple[int, str]]:
    """(block index, text with its stored line ends) of a passage, the heading line included: of its first block the
    lines from the heading on, of its last block the lines before the next heading."""
    out = []
    for index in passage.members:
        rows = _lines(blocks[index])
        lo = passage.start_line if index == passage.start else 0
        hi = passage.end_line if index == passage.end and passage.end_line is not None else len(rows)
        if index == passage.start and index == passage.end and passage.end_line is not None:
            hi = passage.end_line
        if rows[lo:hi]:
            out.append((index, "\n".join(rows[lo:hi])))
    return out


def numbered_articles(blocks: list, first: int, last: int, language: str) -> tuple[int, tuple]:
    """How many articles the text in blocks[first..last] prints in one language, and how many of them stand under
    each of its divisions: the headings 1, 2, 3 ... met in that order at the start of a line ("Art. 2", "Art. 2. De
    Koning ..."). A number out of turn is an article quoted from another act, and is not counted."""
    want, per = 1, []
    for index in range(first, last + 1):
        block = blocks[index]
        if block.language not in (language, "und"):
            continue
        for row in _lines(block):
            if DIVISION.match(row):
                per.append(0)
            elif opening_article(row) == str(want):
                want += 1
                if per:
                    per[-1] += 1
    return want - 1, tuple(n for n in per if n)
