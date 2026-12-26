"""Read a committee report: its numbered parts, the passages of its article-by-article discussion, and the sentences
in which it prints a vote of the committee.

A report (VERSLAG / RAPPORT) is prose in two columns. What this reader takes from it is what the report itself marks:

* the reading it reports on, from the words of its first page ("Verslag van de eerste lezing", "Rapport de la
  deuxième lecture"); a report that prints neither says nothing about a reading;
* its parts, from the headings in capitals that a Roman numeral opens ("III. — ARTIKELSGEWIJZE BESPREKING EN
  STEMMINGEN", "III. — DISCUSSION DES ARTICLES ET VOTES", "III. — STEMMINGEN") or that are the heading of the
  article-by-article discussion without a numeral;
* inside the article-by-article discussion and the part named votes: the passages an article heading opens
  (legislation.passages), each tied to the article numbers its heading prints and to nothing else;
* in those same parts: the sentences that state a vote on an article, an amendment or the whole text ("Artikel 5
  wordt eenparig aangenomen.", "Amendement nr. 3 wordt verworpen met 10 tegen 4 stemmen.", "L'article 5 est adopté
  à l'unanimité."). A sentence is kept as printed, with the block it stands in. No outcome is derived from it: the
  record is the sentence, never a status of an article or an amendment.

The discussion ends where the report is signed ("De rapporteur, ...", "Le rapporteur, ...") or where an annex or a
note of the legal service starts; article headings printed there are counted and not read. Vote sentences printed in another
part of the report proper (a report on a resolution votes under "BESPREKING VAN EN STEMMING OVER DE CONSIDERANSEN")
are counted in a note and not read.

Pure: blocks in, positions out. Deterministic, standard library only, no language model.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .passages import DIVISION, Found, find_passages, heading_lines, read_heading

REPORTS_VERSION = "reports-0.2"

ARTICLES, VOTES, OTHER = "article-discussion", "votes", "other"
SECTION_KINDS = [(ARTICLES, "article-by-article discussion"), (VOTES, "votes"), (OTHER, "other part of the report")]
HEADING_MAX = 160
HEADING_LINES = 4  # a heading of a part stands on at most this many lines
SAME_HEADING_WITHIN = 3  # blocks between the Dutch and the French heading of one part
COVER_PAGES = 1

_SPACES = str.maketrans({"\u00a0": " ", "\u202f": " ", "\u2009": " ", "\u00ad": "", "’": "'", "‘": "'"})
_NUMERAL = re.compile(r"^([IVX]{1,6})\s*\.?\s*[—–-]+\s*(\S.*)$")
_ARTICLES_TITLE = re.compile(r"(?:artikelsgewijze bespreking|bespreking van de artikelen|artikelsgewijze toelichting en bespreking|discussion des articles|"
                             r"examen des articles)(?: en stemming(?:en)?| et votes?)?", re.IGNORECASE)
_VOTES_TITLE = re.compile(r"(?:stemming(?:en)?|votes?)", re.IGNORECASE)
_READING = (("first", re.compile(r"\b(?:eerste lezing|première lecture)\b", re.IGNORECASE)),
            ("second", re.compile(r"\b(?:tweede lezing|deuxième lecture)\b", re.IGNORECASE)))
_REPORT_WORD = re.compile(r"^(?:aanvullend\s+)?verslag\b|^rapport\b", re.IGNORECASE)
# Where the report proper ends: its signature, or the heading of what is printed behind it.
_SIGNED = re.compile(r"^(?:De|Het|Le|La|Les)\s+(?:rapporteurs?|rapportrices?|rapporteuses?|verslaggevers?|verslaggeefsters?)\s*,", re.IGNORECASE)
_BEHIND = re.compile(r"^(?:BIJLAGEN?|ANNEXES?)\b|^NOTA TER ATTENTIE\b|^NOTE (?:À|A) L'ATTENTION\b|^WETGEVINGSTECHNISCHE NOTA\b|^NOTE DE LÉGISTIQUE\b")

# ---------------------------------------------------------------- sentences that print a vote

# The end of a sentence: a closing mark, a space, and a capital or an opening quotation mark. Not after an
# abbreviation the Chamber prints before a number or a name ("nr. 3", "art. 5", "blz. 12", "M. Dupont").
_ABBREVIATION = re.compile(r"(?:\b(?:nrs?|nos?|n°|art|blz|pp?|cf|vgl|bv|enz|etc|dhr|mevr|mr|mw|M|MM|Mme|Mmes|Dr|Prof|DOC|doc|al|par|lid|resp|vs|c\.s|e\.a|o\.a|d\.w\.z|m\.b\.t|i\.v\.m)"
                           r"|\b[A-Z])\.$")
_BREAK = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀ-ÝŒ“\"«(])")
_RULE = re.compile(r"\s*(?:\*\s*){2,}")  # "* * *": the report prints it between two things; no sentence crosses it
_BROKEN = "\x01"  # stands, inside this module only, where a line end broke a word after its hyphen
_ADJECTIVES_NL = r"(?:(?:aldus|gehele?|volledige|(?:gea|geä)mendeerde|gewijzigde|verbeterde|wetgevingstechnisch|taalkundig|legistiek|en|,)\s*)*"
_NOUN_NL = r"(?:artikel(?:en)?|amendement(?:en)?|subamendement(?:en)?|wetsontwerp|wetsvoorstel|voorstel|ontwerp|geheel|opschrift|hoofdstuk|titel|bijlagen?)"
_VOTE_NL = re.compile(rf"^(?:(?:Het|De|Dit|Deze|Elk|Alle)\s+)?{_ADJECTIVES_NL}{_NOUN_NL}\b.*\b(?:wordt|worden)\b.*\b(?:aangenomen|verworpen|ingetrokken|goedgekeurd)\b", re.IGNORECASE)
_NOUN_FR = r"(?:articles?|amendements?|sous-amendements?|projet|proposition|ensemble|intitulé|chapitre|titre|annexes?)"
_VOTE_FR = re.compile(rf"^(?:(?:L'|Le |La |Les |Cet |Cette |Ces )\s*)?{_NOUN_FR}\b.*\b(?:est|sont)\b.*"
                      r"\b(?:adopt[ée]e?s?|rejet[ée]e?s?|retir[ée]e?s?|approuv[ée]e?s?)\b", re.IGNORECASE)
# The same statement about what the sentence before it names: "Het wordt eenparig aangenomen.", "Il est adopté par ...".
_VOTE_PRONOUN = {"nl": re.compile(r"^(?:Het|Hij|Zij|Ze|Dit|Deze|Die)\s+(?:wordt|worden)\s.*\b(?:aangenomen|verworpen|ingetrokken|goedgekeurd)\b"),
                 "fr": re.compile(r"^(?:Il|Elle|Ils|Elles|Celui-ci|Celle-ci|Ceux-ci|Celles-ci)\s+(?:est|sont)\s.*\b(?:adopt[ée]e?s?|rejet[ée]e?s?|retir[ée]e?s?|approuv[ée]e?s?)\b")}
_VERB = re.compile(r"\b(?:wordt|worden|est|sont)\b", re.IGNORECASE)
_NAMES = (("amendment", re.compile(r"\b(?:sub|sous-)?amendement", re.IGNORECASE)), ("article", re.compile(r"\b(?:artikel|article)", re.IGNORECASE)))
ARTICLE, AMENDMENT, TEXT, UNNAMED = "article", "amendment", "text", "unnamed"
VOTE_KINDS = [(ARTICLE, "names an article first"), (AMENDMENT, "names an amendment first"), (TEXT, "names the text as a whole or another part of it"),
              (UNNAMED, "names nothing itself: it speaks of what the sentence before it names")]
SENTENCE_MAX = 600  # characters; a longer stretch is a paragraph the splitter did not cut, not one printed vote line


def one_line(rows: list[str]) -> str:
    """Stored lines on one line, as legislation.pdftext.flow joins them (a hyphen at a line end is kept and the next
    line joined without a space), with a mark where a line end broke a word."""
    out = ""
    for row in rows:
        row = row.strip().translate(_SPACES)
        if not row:
            continue
        if not out:
            out = row
        elif out.endswith("-"):
            out += (_BROKEN if len(out) > 1 and out[-2].isalpha() and row[:1].islower() else "") + row
        else:
            out += " " + row
    return " ".join(out.split())


def sentences(text: str) -> list[str]:
    """A paragraph on one line, cut into its sentences. An abbreviation before a number or a name ends no sentence."""
    out = []
    for stretch in _RULE.split(text):
        start = 0
        for match in _BREAK.finditer(stretch):
            if _ABBREVIATION.search(stretch[start:match.start()]):
                continue
            out.append(stretch[start:match.start()].strip())
            start = match.end()
        out.append(stretch[start:].strip())
    return [s for s in out if s]


@dataclass(frozen=True)
class Vote:
    block: int  # index of the block the sentence stands in
    language: str  # nl | fr
    sentence: str  # as printed, on one line
    kind: str  # article | amendment | text | unnamed: what the sentence names first; nothing about the result
    line: int = 0  # the stored line of the block where the stretch that holds the sentence starts (stretches end at article headings)


def read_vote(sentence: str, language: str) -> str | None:
    """What the sentence names first (see VOTE_KINDS) when it prints a vote of the committee; None when it prints
    none. Nothing about the result is read: the record of a vote is the sentence."""
    if len(sentence) > SENTENCE_MAX or language not in _VOTE_PRONOUN:
        return None
    if _VOTE_PRONOUN[language].match(sentence):
        return UNNAMED
    if not (_VOTE_NL if language == "nl" else _VOTE_FR).match(sentence):
        return None
    subject = sentence[:_VERB.search(sentence).start()]
    first = min(((found.start(), name) for name, pattern in _NAMES if (found := pattern.search(subject))), default=None)
    return first[1] if first else TEXT


def block_votes(index: int, block, heading_rows: int = 0) -> list[Vote]:
    """The vote sentences of one block, read stretch by stretch: the lines before its first article heading, and the
    lines after each one up to the next. No sentence runs across a heading, and a heading is no part of a sentence:
    neither an article heading nor the heading of a part of the report (on the block's first heading_rows lines)."""
    if block.language not in ("nl", "fr"):
        return []
    rows = [line.strip() for line in block.text.split("\n") if line.strip()]
    cuts = [n for n, _ in heading_lines(block)]
    out = []
    for start, end in zip([0] + [n + 1 for n in cuts], cuts + [len(rows)]):
        start = max(start, heading_rows)
        for sentence in sentences(one_line(rows[start:end])) if start < end else []:
            kind = read_vote(sentence.replace("-" + _BROKEN, ""), block.language)  # read with the broken words made whole
            if kind is not None:
                out.append(Vote(index, block.language, sentence.replace(_BROKEN, ""), kind, start))
    return out


def _holds(passage: Found, index: int, line: int) -> bool:
    """The passage holds the stored line `line` of block `index`: from its heading line to the line before the next heading."""
    if index not in passage.members or (index == passage.start and line < passage.start_line):
        return False
    return not (index == passage.end and passage.end_line is not None and line >= passage.end_line)


# ---------------------------------------------------------------- the parts of a report


@dataclass
class Part:
    kind: str
    title: str  # as printed, the Dutch and the French heading joined by " / "
    start: int
    end: int = 0
    headings: list = field(default_factory=list)
    numeral: str = ""


@dataclass
class Reading:
    reading: str = ""  # first | second | "" when the first page prints neither
    reading_printed: str = ""  # the words of the first page it was read from
    parts: list = field(default_factory=list)
    passages: list = field(default_factory=list)  # [(index of the part, legislation.passages.Found)]
    votes: list = field(default_factory=list)  # [(index of the part, index of the passage in `passages` or None, Vote)]
    notes: list = field(default_factory=list)  # [(key, message, block index or None)]
    refused: str = ""  # why article headings the report prints could not be read as its discussion of the articles


def _printed(block) -> str:
    return one_line(block.text.split("\n")).replace(_BROKEN, "")


def part_heading(block) -> tuple[str, str, str, int] | None:
    """(kind, numeral, title as printed, lines it stands on) when the block opens with the heading of a part of the report: its first
    lines, in capitals, up to the first line that is not (the text of the part often runs on in the same block), the
    number of a division or an article heading."""
    rows = []
    for row in (line.strip() for line in block.text.split("\n") if line.strip()):
        if len(rows) == HEADING_LINES or row != row.upper() or not re.search(r"[A-ZÀ-Ý]", row) or DIVISION.match(row) or read_heading(row):
            break
        rows.append(row)
    printed = one_line(rows).replace(_BROKEN, "")
    if not printed or len(printed) > HEADING_MAX:
        return None
    numbered = _NUMERAL.match(printed)
    title = numbered.group(2) if numbered else printed
    if not re.search(r"[A-ZÀ-Ý]{4}", title):
        return None
    bare = title.rstrip(" .:")
    if _ARTICLES_TITLE.fullmatch(bare):
        return ARTICLES, numbered.group(1) if numbered else "", printed, len(rows)
    if numbered and _VOTES_TITLE.fullmatch(bare):
        return VOTES, numbered.group(1), printed, len(rows)
    return (OTHER, numbered.group(1), printed, len(rows)) if numbered else None


def _votes_outside(out: Reading, blocks: list, indexes: list[int], heading_rows: dict) -> None:
    """Count the vote sentences printed in the blocks of the report proper that this reader does not read (a report on
    a resolution votes under "BESPREKING VAN EN STEMMING OVER DE CONSIDERANSEN"): a note, so that they are not left
    out without a word."""
    held = [(i, len(block_votes(i, blocks[i], heading_rows.get(i, 0)))) for i in indexes]
    held = [(i, n) for i, n in held if n]
    if not held:
        return
    titles = list(dict.fromkeys(next((p.title for p in out.parts if p.start <= i <= p.end), "before the first heading of a part") for i, _ in held))
    out.notes.append(("votes-outside", f"{sum(n for _, n in held)} sentence(s) that print a vote of the committee stand outside the article-by-article discussion and "
                                       f"the votes ({'; '.join(f'under “{t}”' if t != 'before the first heading of a part' else t for t in titles)}); they were not read",
                      held[0][0]))


def read_report(blocks: list) -> Reading:
    """blocks: the body blocks of a report in reading order (objects with page, language, text)."""
    out = Reading()
    cover = [_printed(b) for b in blocks if b.page <= COVER_PAGES]
    for line in cover:
        if _REPORT_WORD.match(line) and len(line) <= 300:
            found = [name for name, pattern in _READING if pattern.search(line)]
            if len(found) == 1 and out.reading in ("", found[0]):
                out.reading, out.reading_printed = found[0], out.reading_printed or line
            elif found and (len(found) > 1 or out.reading != found[0]):
                out.notes.append(("reading", "the first page names more than one reading; none is taken", None))
                out.reading = out.reading_printed = ""
                break
    body = [i for i, b in enumerate(blocks) if b.page > COVER_PAGES]
    if not body:
        out.notes.append(("no-text", "the report has no text after its first page (a report that refers to another report is one page)", None))
        return out
    stop = next((i for i in body if _SIGNED.match(_printed(blocks[i])) or _BEHIND.match(_printed(blocks[i]))), len(blocks))
    heading_rows: dict[int, int] = {}
    for index in body:
        if index >= stop:
            break
        heading = part_heading(blocks[index])
        if heading is None:
            continue
        kind, numeral, title, heading_rows[index] = heading
        current = out.parts[-1] if out.parts else None
        if current is not None and current.kind == kind and index - current.headings[-1] <= SAME_HEADING_WITHIN and (not numeral or not current.numeral or numeral == current.numeral):
            current.headings.append(index)
            current.title += " / " + title
            continue
        out.parts.append(Part(kind, title, index, headings=[index], numeral=numeral))
    for part, following in zip(out.parts, out.parts[1:] + [None]):
        part.end = (following.start if following is not None else stop) - 1
    behind = sum(len(heading_lines(blocks[i])) for i in range(stop, len(blocks)))
    if behind:
        out.notes.append(("behind", f"{behind} article heading(s) stand behind the signature of the report, in an annex or a note; what is printed under them was not read",
                          stop if stop < len(blocks) else None))
    if stop == len(blocks):
        out.notes.append(("unsigned", "no signature of the rapporteur and no annex heading was found: the last part runs to the end of the document", None))
    discussed = [n for n, part in enumerate(out.parts) if part.kind in (ARTICLES, VOTES)]
    if not discussed:
        outside = sum(len(heading_lines(blocks[i])) for i in body if i < stop)
        if outside:
            out.refused = (f"no part of the report is headed as the article-by-article discussion or as the votes, and {outside} article heading(s) stand in it: "
                           "what is printed under them was not read")
        else:
            out.notes.append(("no-discussion", "no part of the report is headed as the article-by-article discussion or as the votes, and it prints no article heading", None))
            _votes_outside(out, blocks, [i for i in body if i < stop], heading_rows)
        return out
    inside: set[int] = set()
    for n in discussed:
        part = out.parts[n]
        inside.update(range(part.start, part.end + 1))
        found: list[Found] = find_passages(blocks, part.start, part.end)
        first = len(out.passages)
        out.passages += [(n, passage) for passage in found]
        for index in range(part.start, part.end + 1):
            for vote in block_votes(index, blocks[index], heading_rows.get(index, 0)):
                # The passage the sentence stands in: the last one of its language that holds the block from its heading on.
                # A sentence about the text as a whole, its title or a chapter stands under no article, wherever it is printed.
                held = None if vote.kind == TEXT else next((first + k for k in range(len(found) - 1, -1, -1)
                                                             if found[k].language in (vote.language, "und") and _holds(found[k], index, vote.line)), None)
                out.votes.append((n, held, vote))
    outside = sum(len(heading_lines(blocks[i])) for i in body if i < stop and i not in inside)
    if outside:
        out.notes.append(("outside", f"{outside} article heading(s) stand outside the article-by-article discussion and the votes; what is printed under them was not read", None))
    _votes_outside(out, blocks, [i for i in body if i < stop and i not in inside], heading_rows)
    if not out.passages:
        out.notes.append(("no-passage", "the part headed as the discussion of the articles or as the votes prints no article heading", None))
    return out
