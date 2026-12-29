"""Passages printed under an article heading, and the article a paragraph of a bill stands under.

A commentary on the articles, an opinion of the Council of State and the article-by-article part of a committee
report are printed as a run of passages, each opened by a heading that names one or more articles ("Art. 5",
"Artikel 5", "Artikelen 5 tot 9", "Article 5", "Art. 5 à 9", "Art. 4/1 (nieuw)", "Art. 4 (nieuw) tot art. 6 (nieuw)"). This module reads those headings
and cuts the run at them, and at the line that heads what is said of the title of the text ("Opschrift",
"Intitulé"); in an opinion also at the Council's own sub-headings and at the signatures. Nothing else ties a passage
to an article: not its wording, not a number inside a sentence.

The numbers are kept as printed, in one spelling ("1er" and "premier" are "1"; "5/1" and "2bis" stay). A range of
whole numbers ("5 tot 9") is the numbers it spans, because that is what the heading says; a range between numbers
that are not whole ("5/1 tot 5/4") is its two ends only, and the passage says so.

Pure: blocks in, positions out. Deterministic, standard library only.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

# 0.5: in an opinion a passage also ends at a sub-heading of the Council of State, a signature title and a lone asterisk.
PASSAGES_VERSION = "passages-0.5"

_LATIN = r"(?:bis|ter|quater|quinquies|sexies|septies|octies|novies|decies)"
_NUMBER = rf"(?:\d{{1,4}}(?:er|ste|de|e)?(?:/\d{{1,3}}(?:er(?![a-z]))?){{0,2}}(?:\s?{_LATIN})?|premier)"
# What an adopted text or a report prints behind a number: that the article is new, or which number it had before.
_NOTE = r"(?:\s*\((?:nieuw|nouveaux?|nouvelle|(?:vroeger|vroegere|ancien|anciens|ancienne)\s[^()]{1,60})\))?"
_RANGE = r"tot en met|t\.e\.m\.|t/m|tot|à|[-–]"
_LIST = r",|en|et"
_WORD = r"(?:Artikel(?:en)?|ARTIKEL(?:EN)?|Articles?|ARTICLES?|Art\.|ART\.)"
# The word a list or a range may print again behind its joiner ("Art. 4 (nieuw) tot art. 6"). The first word of a heading is
# capitalised (_WORD), so a sentence that wraps onto "artikel 93 en artikel 107." is none.
_AGAIN = r"(?:(?:[Aa]rt\.|[Aa]rtikel|[Aa]rticle|ART\.|ARTIKEL|ARTICLE)\s*)?"
_HEADING = re.compile(rf"^{_WORD}\s*({_NUMBER}{_NOTE}(?:\s*(?:{_RANGE}|{_LIST})\s*{_AGAIN}{_NUMBER}{_NOTE})*)\s*\.?$")
_BROKEN_NOTE = re.compile(r"\((?:vroeger|vroegere|ancien|anciens|ancienne)\b[^()]*$")  # a note its line leaves open
_ONLY = re.compile(r"^(?:Enig artikel|ENIG ARTIKEL|Article unique|ARTICLE UNIQUE)\.?$")
_PIECE = re.compile(rf"({_NUMBER}){_NOTE}\s*({_RANGE}|{_LIST})?\s*{_AGAIN}")
# A bill that writes or amends a code numbers its articles with dots ("Art. 2.11", "Art. 7.1.1", "Art. XIV.1"), and a
# report on it may print the title of the article behind the number. Read in committee reports only (dotted=True): the
# readers of main documents keep to the numbers above.
_DOTTED = rf"(?:(?:\d{{1,4}}|[IVXL]{{1,6}})(?:\.\d{{1,3}})+(?:/\d{{1,3}})?(?:\s?{_LATIN})?)"
_TITLED = re.compile(rf"^(?:Art\.|Artikel|Article)\s*({_DOTTED})\.\s+[A-ZÀ-Ý][^.:;,]{{0,60}}$")
_HEADING_DOTTED = re.compile(rf"^{_WORD}\s*({_DOTTED}{_NOTE}(?:\s*(?:{_RANGE}|{_LIST})\s*{_AGAIN}{_DOTTED}{_NOTE})*)\s*\.?$")
_PIECE_DOTTED = re.compile(rf"({_DOTTED}){_NOTE}\s*({_RANGE}|{_LIST})?\s*{_AGAIN}")
# Two dotted articles named with their titles in one heading: "Art. 9.1.20. (Omvang) en art. 9.1.21. (Pluraliteit)".
_PAIRED = re.compile(rf"^(?:Art\.|Artikel|Article)\s*({_DOTTED})\.\s*\([^()]+\)\s*({_RANGE}|{_LIST})\s*(?:(?:[Aa]rt\.|[Aa]rtikel|[Aa]rticle)\s*)?"
                     rf"({_DOTTED})\.\s*\([^()]+\)\.?$")
# A dotted heading whose title runs over lines, or prints a colon or a comma: the whole block is the heading. The title
# ends in no punctuation and every further line starts in lower case; a title that ends on an article or a preposition, or
# a line that ends on a comma, is a sentence that was cut, such as the first lines of a quoted article.
_WRAPPED = re.compile(rf"^(?:Art\.|Artikel|Article)\s*({_DOTTED})\.\s+[A-ZÀ-Ý][^.;!?“”\"]*[^.;:,!?“”\"\-\s]$")
_WRAPPED_LINES, _WRAPPED_MAX = 3, 160
_CUT_AFTER = frozenset("de het een van en of op in die dat te voor bij met aan der den la le les des du à et ou un une que qui pour par sur au aux dans".split())
# Any article number this module knows, for a reader that looks for the numbers a sentence names.
ARTICLE_NUMBER = rf"(?:{_DOTTED}|{_NUMBER})"
# The same heading at the start of a paragraph of a bill, with the article's first sentence behind it ("Art. 5. In ...").
_OPENS = re.compile(rf"^(?:Art(?:ikel|icle|\.)|ARTIKEL|ARTICLE|ART\.)\s*({_NUMBER}){_NOTE}\.?(?=\s|$)")
_OPENS_ONLY = re.compile(r"^(?:Enig artikel|Article unique)\b", re.IGNORECASE)
# The number of a division of a text, alone on its line: it stands between two articles and belongs to neither.
DIVISION = re.compile(r"^(?i:hoofdstuk|chapitre|titel|titre|afdeling|section|onderafdeling|sous-section|boek|livre|deel|partie)\s+(?:\d+|[IVXLC]+|premier|première|eerste|enig|unique)"
                      r"(?i:er|re|ère|ste|de)?(?:/\d+)?(?:\s?(?i:bis|ter|quater))?(?:\s*\((?i:nieuw|nouveau|nouvelle|(?:vroeger|ancien(?:ne)?)\s[^()]{1,40})\))?\.?(?:\s*[–—-]\s*\S.*)?$")
RULE = re.compile(r"^(?:\*\s*){2,}$")  # "* * *": printed between the last article and what is said of the text as a whole
# The line that heads what is said of the title of the text, after or between the articles: it stands under no article. The
# word alone, with a capital: a line that starts "opschrift" is mostly the middle of a wrapped sentence.
_TITLE_LINE = re.compile(r"^(?:Opschrift|OPSCHRIFT|Intitulé|INTITULÉ)(?:\s?\((?:nieuw|nouveau)\))?\s?\.?$")
# Ways a heading line is printed that the patterns above do not match. They are taken out of a copy of the line that
# read_heading matches, never out of _NUMBER or _NOTE, which also read the sentences of a text.
_NO_DOT = re.compile(r"^(Art|ART)(?= \d)")  # "Art 4"
_SPACED_SLASH = re.compile(r"(?<=\d) (?=/\d)")  # "Art. 2 /1"
# A note on the article of another act that this article writes, or on its later number: "(artikel 197 van het
# koninklijk besluit)", "(dat artikel 3 wordt)", "(devenant 3)".
_ABOUT = re.compile(r"(?<=\d)\s*\((?:(?:artikel|article)\s\d{1,4}[^()]{0,50}|dat artikel \d{1,4} wordt|devenant \d{1,4})\)")
# The points of an article that a commentary takes by turns are no articles: "Art. 2, 1° en 2°", "Art. 4, a)", "Art. 3.1°".
# A "§" is left unread: such headings number the articles of an agreement or of another act.
_POINT = r"(?:\d{1,2}\s?°(?:\s?bis\b)?|[a-z]\))"
_POINTS = re.compile(rf"\s*,\s*{_POINT}(?:\s*(?:,\s*(?:en|et)\b|,|en\b|et\b|tot\b|à)\s*{_POINT})*")
_DOT_POINT = re.compile(r"^((?:Art\.|Artikel|Article)\s*\d{1,4})\.\d{1,2}\s?°")
_RANGE_TO_BARE = re.compile(r"°\s*(?:tot|à)\s+\d{1,2}\b(?!\s*°)")  # "1° tot 6": a range of points, its end written bare
_COMMA_AND = re.compile(r",(?=\s*(?:en|et)\s+\d)")  # "Art. 32, en 33"
# What an opinion of the Council of State prints between and after its remarks on the articles. Read in an opinion only,
# against a line in lower case. The Chamber sets most sub-headings in small capitals, which the stored text holds with
# capitals inside its words ("VoorontwerP Van wet"): _SMALL_CAPITALS.
_AGREEMENT = r"(?:samenwerkingsakkoord|akkoord|overeenkomst|verdrag|protocol)"
_ACCORD = r"(?:accord de coopération|accord|convention|traité|protocole)"
_DIVIDED = r"(?:\d+(?:er)?|x|[ivxl]+)(?:/\d+)?"
_DIVISIONS = r"(?:hoofd?stuk|afdeling|onderafdeling|titel|chapitre|section|sous-section|titre)"  # "Hoofstuk" is printed once
_SUBHEADINGS = {
    "nl": re.compile(
        r"(?:onderzoek van (?:de|het) .+|strekking van .+|voorontwerp(?:en)? van (?:bijzondere )?(?:wet|decreet|ordonnantie|instemming|programmawet|koninklijk besluit).*"
        rf"|tekst van (?:de|het) .*{_AGREEMENT}.*|{_AGREEMENT}|(?:wetgevingstechnische )?slotopmerking(?:en)?|taalopmerking(?:en)?|(?:algemene|bijzondere) opmerking(?:en)?"
        r"|bijlagen?(?: [0-9ivx]+)?|algemeen|dispositief|aanhef|opschrift(?: (?:en|hoofdstuk) .+)?|inwerkingtreding"
        rf"|(?:hoofd?stuk|afdeling|onderafdeling|titel) {_DIVIDED}(?:\s*[.–—-].*| van .+))"),
    "fr": re.compile(
        r"(?:examen (?:de|des|du) .+|(?:la )?portée (?:de|des|du) .+|avant-projets? (?:de |d')(?:loi|décret|ordonnance|arrêté|actes).*"
        rf"|texte (?:de|du) .*{_ACCORD}.*|{_ACCORD}|observations? (?:finales?(?: de légistique)?|linguistiques?|générales?|particulières?)"
        r"|annexes?(?: [0-9ivx]+)?|général(?:ités)?|dispositif|préambule|intitulé(?: (?:et|du) .+)?|entrée en vigueur"
        rf"|(?:chapitre|section|sous-section|titre) {_DIVIDED}(?:\s*[.–—-].*| (?:du |de la |de l'|des ).+))"),
}
_SIGNATURE = re.compile(r"(?:(?:de|le|la) (?:(?:eerste|premier|première) )?(?:griffier|greffier|greffière|voorzitter|président|présidente),? ?)+")
_NUMBERED = re.compile(rf"{_DIVISIONS} {_DIVIDED}\s*[.–—-].*")  # a division with its number and title
_OUTLINE = re.compile(r"^(?:[ivx]+|[a-h])\s?[.)]\s*(?:[–—-]\s*)?")  # "B. samenwerkingsakkoord", "II. — Onderzoek van ..."
_SMALL_CAPITALS = re.compile(r"[a-zà-ÿ][A-ZÀ-Ý]|\s(?:Van|De|Des|Du)\s")
_SUBHEADING_MAX, _SUBHEADING_LINES = 80, 3
_SENTENCE_END = ('.', ':', '”', '"', ')', '*')
# The lowest block that holds a closing asterisk, in points: a footnote mark at the foot of a page is a block of its own
# too, set smaller (8 points or less, the closing asterisk 9 or more).
_ASTERISK_HEIGHT = 8.5
UNIQUE = "unique"  # the key of "Enig artikel" / "Article unique": printed without a number, so kept without one
MAX_RANGE = 500  # a longer range of whole numbers is not a heading of a text


def article_key(number: str) -> str:
    """One spelling of an article number as printed: "1er", "1ste" and "premier" are "1"; "5/1" and "2 bis" keep
    what follows the number ("5/1", "2bis"), and "92/1er" is "92/1"."""
    text = number.strip().casefold()
    if text == "premier":
        return "1"
    match = re.fullmatch(rf"(\d+|[ivxl]+(?=\.))((?:\.\d+)*)(?:er|ste|de|e)?((?:/\d+(?:er)?)*)\s?({_LATIN})?", text)
    if match is None:
        raise ValueError(f"not an article number: {number!r}")
    head = match.group(1).lstrip("0") or "0"
    return (head if head.isdigit() else head.upper()) + match.group(2) + match.group(3).replace("er", "") + (match.group(4) or "")


def is_dotted(key: str) -> bool:
    return "." in key


def in_comparison(keys) -> bool:
    """One of the article keys is a whole number. The comparison of versions reads whole numbers only, so a passage
    under numbers with dots alone stands beside nothing."""
    return any(not is_dotted(key) for key in keys)


def number_order(key: str) -> tuple:
    """The numbers of an article key in the order a text prints them: 7 < 7.1 < 7.1.1 < 8; "XIV.1" by its book."""
    numbers = [int(n) for n in re.findall(r"\d+", key.split("/")[0])]
    book = re.match(r"[IVXL]+(?=\.)", key)
    if book:
        values = [{"I": 1, "V": 5, "X": 10, "L": 50}[c] for c in book.group()]
        numbers.insert(0, sum(-v if v < max(values[n:]) else v for n, v in enumerate(values)))
    return tuple(numbers) or (10**9,)


@dataclass(frozen=True)
class Heading:
    printed: str  # the line as printed
    articles: tuple  # article keys the heading names, in the order printed; a range of whole numbers is spelled out
    ends_only: bool = False  # the heading prints a range between numbers that are not whole: only its two ends are listed
    lines: int = 1  # 2 for a heading broken over two lines (heading_lines): the readers cut both lines; 1 for every other


def read_heading(line: str, dotted: bool = False) -> Heading | None:
    """The articles a line names when the line is an article heading and nothing else; None when it is not. dotted:
    numbers with dots count too; a range between them is its two ends only."""
    line = " ".join(line.split())
    if _ONLY.match(line):
        return Heading(line, (UNIQUE,))
    plain = _SPACED_SLASH.sub("", _NO_DOT.sub(r"\1.", line))
    plain = _DOT_POINT.sub(r"\1", _ABOUT.sub("", plain))
    pointless = _POINTS.sub("", plain)
    took_points, plain = pointless != plain, _COMMA_AND.sub("", pointless)
    match, pieces = _HEADING.match(plain), _PIECE
    if match is None and dotted and (paired := _PAIRED.match(line)):
        joiner = paired.group(2)
        return Heading(line, (article_key(paired.group(1)), article_key(paired.group(3))), joiner not in (",", "en", "et"))
    if match is None and dotted and (titled := _TITLED.match(line)):
        return Heading(line, (article_key(titled.group(1)),))
    if match is None and dotted:
        match, pieces = _HEADING_DOTTED.match(plain), _PIECE_DOTTED
    if match is None:
        return None
    keys: list[str] = []
    ends_only = False
    pending = None  # the number a range starts at
    for piece in pieces.finditer(match.group(1)):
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
    # Beside points, a number that does not climb is a point that lost its sign ("Art. 5, 1° en 2"): leave the line.
    if took_points and (_RANGE_TO_BARE.search(line) or keys != sorted(keys, key=number_order)):
        return None
    return Heading(line, tuple(dict.fromkeys(keys)), ends_only)


def _block_heading(rows: list[str]) -> Heading | None:
    """The dotted article heading that is a whole block of up to three lines: a wrapped title, or two titled articles."""
    if not rows or len(rows) > _WRAPPED_LINES:
        return None
    joined = rows[0]
    for row in rows[1:]:
        joined += row if joined.endswith("-") else " " + row
    joined = " ".join(joined.split())
    if len(joined) > _WRAPPED_MAX:
        return None
    if _PAIRED.match(joined):
        return read_heading(joined, dotted=True)
    match = _WRAPPED.match(joined)
    if match is None or any(not row[:1].islower() for row in rows[1:]) or any(row.endswith(",") for row in rows) or joined.split()[-1].casefold() in _CUT_AFTER:
        return None
    return Heading(joined, (article_key(match.group(1)),))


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


MAX_STEP = 4  # the most a number may run ahead of the article before it when headings were missed: a longer jump is a quotation
_DROP, _GAP = 2, 3  # what taking a run as the text's own costs: per heading it leaves out, and per place where it skips numbers
_ORDER = re.compile(rf"(\d+)((?:/\d+)*)({_LATIN})?")
_LATIN_RANK = {word: n for n, word in enumerate(("bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "novies", "decies"), start=2)}


_ALONE = ()  # the rank of the only article ("Enig artikel"): it stands alone


def _rank(key: str) -> tuple:
    """(number, sub-numbers, Latin ordinal) of an article key: "5" -> (5, (), 0), "5/2" -> (5, (2,), 0), "5bis" -> (5, (), 2)."""
    if key == UNIQUE:
        return _ALONE
    match = _ORDER.fullmatch(key)
    if match is None:
        raise ValueError(f"not an article key: {key!r}")
    return int(match.group(1)), tuple(int(n) for n in match.group(2).split("/")[1:]), _LATIN_RANK.get(match.group(3) or "", 0)


def _step(before: tuple | None, after: tuple) -> int | None:
    """What following `before` with `after` costs in the order of a text's own articles: 0 in turn (the next whole
    number, or a sub-number of the same article: 5 -> 6, 5 -> 5/1 -> 5bis), _GAP when numbers in between were not
    seen as headings (5 -> 7, 5 -> 6/1, at most MAX_STEP ahead), None when `after` cannot follow `before` (a lower
    number, the same one again, or a jump further ahead: an article quoted from another act). `before` None: the
    start, in turn at article 1 and at any other number as if numbers were skipped (a version that starts later)."""
    if after == _ALONE or before == _ALONE:
        return 0 if before is None else None
    if before is None:
        return 0 if after == (1, (), 0) else _GAP
    if after[0] == before[0] + 1 and after[1:] == ((), 0) or after[0] == before[0] and after[1:] not in (((), 0), before[1:]):
        return 0  # the sub-numbers of one article are taken in any order: "5/1" and "5bis" have no order between them
    return _GAP if before[0] < after[0] <= before[0] + MAX_STEP else None


def own_openings(keys: list[str | None]) -> tuple[set, set]:
    """Of the article headings that open paragraphs (keys, None for a paragraph without one): the positions of those
    that are the text's own articles, and the positions of the own articles before which numbers were skipped.

    A heading that opens a paragraph is not always the text's own: an article that the text inserts into another act
    is printed with its heading, often with the quotation mark on the paragraph before ("..., luidende:" / "“Afdeling
    3" / "Art. 14/3. ..."). And a heading of the text can be missed ("Art 19" without its full stop, a letter lost in the
    printed copy). The text's own articles are taken as the longest run of headings in the order a text numbers its
    articles: what leaves out the fewest headings and skips the fewest numbers, the earlier heading when two runs cost
    the same. Deterministic; it reads the numbers only."""
    found = [(i, _rank(k)) for i, k in enumerate(keys) if k is not None]
    best: list[tuple[int, int | None]] = []  # per heading: (cost of the best run that ends with it, the heading before it in that run)
    for n, (_, rank) in enumerate(found):
        start = _step(None, rank)
        choice = (n * _DROP + start, None) if start is not None else (None, None)
        for m in range(n):
            if best[m][0] is None or (cost := _step(found[m][1], rank)) is None:
                continue
            total = best[m][0] + cost + (n - m - 1) * _DROP
            if choice[0] is None or total < choice[0]:
                choice = (total, m)
        best.append(choice)
    ends = [(cost + (len(found) - n - 1) * _DROP, n) for n, (cost, _) in enumerate(best) if cost is not None]
    if not ends:
        return set(), set()
    n = min(ends)[1]
    own, skipped = set(), set()
    while n is not None:
        before = best[n][1]
        own.add(found[n][0])
        if _step(found[before][1] if before is not None else None, found[n][1]):
            skipped.add(found[n][0])
        n = before
    return own, skipped


def articles_of(paragraphs: list[str]) -> list[str | None]:
    """For every paragraph of a version of a text, in order: the key of the article it stands under, by the heading
    of the text's own (own_openings) that opens it or the last paragraph before it that one opens. A heading quoted
    from another act opens no article: what follows it stays under the article that quotes it. None before the first
    article; for the number of a division and what follows it up to the next article (a chapter heading and its title
    stand between two articles); and for the paragraphs after the opening of an article up to an article whose number
    does not follow it, because the heading of the article in between was not seen and they may stand under either;
    and from the first to the second of two headings that print the same number (an article quoted from another act
    with the number of the text's next article, or a number printed twice), because the numbers do not tell which of
    the two is the text's own: what follows the second stands under that number."""
    keys = [opening_article(text) for text in paragraphs]
    own, skipped = own_openings(keys)
    twice: list[tuple[int, int]] = []
    held = {keys[i]: i for i in own}
    for index, key in enumerate(keys):
        if key is not None and index not in own and key in held:
            first, second = sorted((held[key], index))
            if second != held[key]:  # the article opens at the second of the two
                own.discard(held[key])
                own.add(second)
                if held[key] in skipped:
                    skipped.discard(held[key])
                    skipped.add(second)
                held[key] = second
            twice.append((first, second))
    out: list[str | None] = []
    current: str | None = None
    for index, (text, key) in enumerate(zip(paragraphs, keys)):
        if index in own:
            current = key
            if index in skipped:  # back to the paragraph after the opening of the article before, which may not be its own
                back = len(out)
                while back > 0 and back - 1 not in own:
                    back -= 1
                out[back:] = [None] * (len(out) - back)
        elif key is None and DIVISION.match(" ".join(text.split())):
            current = None
        out.append(current)
    for first, second in twice:
        out[first:second] = [None] * (second - first)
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


def heading_lines(block, dotted: bool = False) -> list[tuple[int, Heading]]:
    """The article headings that stand on a line of their own in one block: (line index, heading). The evidence is in
    the stored lines alone, as for the comparison (legislation.diffing): the line after a heading does not run on in
    lower case, and the line before it is not left open by a comma or a hyphen. A list of numbers that breaks off on a
    comma is read with the next line ("Art. 3, 4, 5," / "6 en 7"). dotted (committee reports): so is a line that breaks
    off inside a note on the earlier number ("... en art. 127 (vroeger" / "art. 101)")."""
    # shortcut: two lines only; read more when a stored heading runs over three
    rows = _lines(block)
    if dotted and (whole := _block_heading(rows)) is not None:
        return [(0, whole)]
    found = []
    for n, row in enumerate(rows):
        heading = read_heading(row, dotted)
        broken = n + 1 < len(rows) and (dotted and _BROKEN_NOTE.search(row) or row.endswith(",") and rows[n + 1][:1].isdigit())
        if heading is None and broken:
            if (joined := read_heading(f"{row} {rows[n + 1]}", dotted)) is not None:
                heading = replace(joined, lines=2)
        if heading is not None and _stands_alone(rows, n, n + heading.lines - 1):
            found.append((n, heading))
    return found


def _stands_alone(rows: list[str], n: int, last: int | None = None) -> bool:
    """The line after line n (or `last`, when what stands there ends further on) does not run on in lower case, and the
    line before line n is not left open."""
    after = (n if last is None else last) + 1
    if after < len(rows) and rows[after][:1].islower():
        return False
    return not (n and rows[n - 1][-1] in ",-\u00ad\u2010\u2011")


def title_lines(block) -> list[int]:
    """The line indexes of the title lines of one block."""
    rows = _lines(block)
    return [n for n, row in enumerate(rows) if _TITLE_LINE.match(" ".join(row.split())) and _stands_alone(rows, n)]


def cut_lines(block, dotted: bool = False) -> list[int]:
    """The lines of one block that no sentence runs across: its article headings and title lines, in order."""
    return sorted({n + k for n, heading in heading_lines(block, dotted) for k in range(heading.lines)} | set(title_lines(block)))


def _plain(line: str) -> str:
    """A line as the patterns of an opinion's sub-headings read it."""
    return _OUTLINE.sub("", " ".join(line.split()).casefold().replace("\u2019", "'").replace("\u2011", "-").replace("\u2010", "-"))


def _subheading_language(line: str) -> str:
    return next((language for language, pattern in _SUBHEADINGS.items() if pattern.fullmatch(_plain(line))), "")


def _signature(row: str) -> bool:
    return row[:1].isupper() and bool(_SIGNATURE.fullmatch(_plain(row)))


def opinion_lines(block) -> list[tuple[int, str]]:
    """The lines of one block of an opinion at which a passage ends beside an article heading: (line index, the language
    of a sub-heading's words; "" for an asterisk or a signature). A sub-heading of the Council of State is a short line
    of its words that does not end in ".:;?!" and is one of three: the first line of a block of at most three short lines
    that ends no sentence; set in small capitals; or a numbered division with its title. The last two count only at the
    start of a block or behind a line that ends a sentence or is a sub-heading. It is not run on in lower case, unless it
    is such a division, the line below is a sub-heading in small capitals, or it starts a short block in small capitals
    (a title that wraps). A signature title ends on a comma or is its whole block. A closing asterisk is its whole block,
    set no smaller than the text, or stands right above a signature title."""
    rows = _lines(block)
    if rows == ["*"]:
        return [(0, "")] if block.bottom - block.top >= _ASTERISK_HEIGHT else []
    short = len(rows) <= _SUBHEADING_LINES and all(len(row) <= _SUBHEADING_MAX for row in rows) and rows and rows[-1][-1] not in ".;:,?!\u201d\""
    out = []
    for n, row in enumerate(rows):
        if row == "*" and n + 1 < len(rows) and _signature(rows[n + 1]) or _signature(row) and (row.endswith(",") or len(rows) == 1):
            out.append((n, ""))
            continue
        language = _subheading_language(row)
        if not language or len(row) > _SUBHEADING_MAX or row[-1] in ".:;?!":
            continue
        behind = n == 0 or rows[n - 1].endswith(_SENTENCE_END) or _subheading_language(rows[n - 1])
        divided = behind and _NUMBERED.fullmatch(_plain(row))
        below = rows[n + 1] if n + 1 < len(rows) else ""
        if below[:1].islower() and not divided and not (_SMALL_CAPITALS.search(below) and _subheading_language(below)):
            if not (n == 0 and short and _SMALL_CAPITALS.search(row)):
                continue
        if divided or behind and _SMALL_CAPITALS.search(row) or n == 0 and short:
            out.append((n, language))
    return out


# Which text a sub-heading says the remarks under it examine.
_EXAMINES = re.compile(r"(?:onderzoek van|examen (?:de|des|du)) ")
_DRAFT_TITLE = re.compile(r"(?:voorontwerp|avant-projet)")
_AGREEMENT_TEXT = re.compile(rf"(?:tekst van (?:de|het) .*{_AGREEMENT}|texte (?:de|du) .*{_ACCORD}.*|{_AGREEMENT}|{_ACCORD})")
_AGREEMENT_WORD = re.compile(r"overeenkomst|verdrag|akkoord|protocol|accord|convention|traité|protocole")
_DRAFT_WORD = re.compile(r"voorontwerp|avant-projet|instemmingswet|loi d'assentiment")
# A clause that names the agreement a bill is about, not the text examined: "loi d'assentiment à l'accord".
_BESIDE = re.compile(r"(?:instemming met|instemmingswet (?:bij|met)|assentiment (?:à|au|aux)|tot uitvoering van|portant exécution d(?:e|u|es)) .*")


def _examined(heading: str) -> str:
    """"agreement", "draft" or "" (says neither) for one sub-heading of an opinion."""
    if _DRAFT_TITLE.match(heading):
        return "draft"
    # "loi d'assentiment à l'accord" is the draft; "le texte de l'accord" beside the draft leaves the numbers unsettled.
    words = _BESIDE.sub("", heading).strip()
    if _AGREEMENT_TEXT.fullmatch(words) or _EXAMINES.match(words) and _AGREEMENT_WORD.search(words):
        return "agreement"
    return "draft" if _DRAFT_WORD.search(heading) and (_EXAMINES.match(heading) or words != heading) else ""


def under_agreement(blocks: list, first: int, last: int, passages: list) -> int:
    """How many passages of an opinion (blocks[first..last]) stand under a sub-heading of the examination of an
    agreement, each language by its own sub-headings: their article headings number the agreement's articles."""
    marks = []  # (block, line, language, what is examined)
    for index in range(first, last + 1):
        rows = _lines(blocks[index])
        for line, language in opinion_lines(blocks[index]):
            if not language:
                continue
            whole = line == 0 and len(rows) <= _SUBHEADING_LINES
            # A heading that wraps is read as one line; a block of two headings, line by line.
            text = whole and _examined(_plain(" ".join(rows))) or _examined(_plain(rows[line]))
            if text:
                marks.append((index, line, blocks[index].language if blocks[index].language in ("nl", "fr") else language, text))
    count = 0
    for passage in passages:
        above = [text for index, line, language, text in marks
                 if (index, line) < (passage.start, passage.start_line) and passage.language in (language, "und")]
        count += bool(above) and above[-1] == "agreement"
    return count


def _language(block, heading: Heading) -> str:
    if block.language in ("nl", "fr"):
        return block.language
    word = heading.printed.split()[0].casefold()
    if word.startswith(("artikel", "enig")):
        return "nl"
    if word.startswith("article"):
        return "fr"
    return "und"


def find_passages(blocks: list, first: int, last: int, dotted: bool = False, opinion: bool = False) -> list[Found]:
    """The passages of blocks[first..last] (a section of a document, in reading order), in the order their headings
    stand. A passage of one language runs to the line before the next article heading of that language (or of a block
    without a determined language), to the number of a division, a line of asterisks or a title line in a block of that
    language or of an undetermined one, or to the end of the section. Its blocks are those of its language and those
    without a determined language in between; a passage whose own heading has no determined language takes every
    block. opinion: a passage also ends at the lines opinion_lines gives."""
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
        headings = heading_lines(block, dotted)
        for passage in open_.values():
            if passage.language == "und" or block.language in (passage.language, "und"):
                passage.members.append(index)
        # The number of a division printed before the block's first article heading ends the passage above it: a
        # chapter heading and its title stand between two articles and belong to neither. So does a line of asterisks.
        division = next((n for n, row in enumerate(rows) if DIVISION.match(row) or RULE.match(row)), None)
        ends = []
        if block.language in ("nl", "fr", "und"):
            ends = title_lines(block)
            if division is not None and (not headings or division < headings[0][0]):
                ends.append(division)
        cuts = headings + [(n, None) for n in ends]
        if opinion:
            cuts += [(n, None) for n, _ in opinion_lines(block)]
        for line, heading in sorted(cuts, key=lambda cut: cut[0]):  # the first of them ends a passage
            if heading is None:
                close(block.language, index, line)  # a block without a determined language ends every open passage
                continue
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
