"""The printed parts of a main document: which blocks stand under which of the headings the Chamber prints.

The main document of a bill is several texts in one file. A government bill prints, in this order, the explanatory
memorandum (MEMORIE VAN TOELICHTING / EXPOSÉ DES MOTIFS) with its commentary on the articles (TOELICHTING BIJ DE
ARTIKELEN / COMMENTAIRE DES ARTICLES), the preliminary draft (VOORONTWERP VAN WET / AVANT-PROJET DE LOI), often an
impact analysis, the opinion of the Council of State (ADVIES VAN DE RAAD VAN STATE NR. ... / AVIS DU CONSEIL D'ÉTAT
N° ...), the bill itself (WETSONTWERP / PROJET DE LOI) and what is annexed to it. A members' bill prints its
explanation (TOELICHTING / DÉVELOPPEMENTS), often a commentary on the articles, and the bill (WETSVOORSTEL /
PROPOSITION DE LOI).

This reader marks those parts from the printed headings alone, in both languages. A part runs from its heading to the
block before the next heading this reader knows; what stands before the first heading (the cover, the summary) is no
part. It never guesses: a heading printed otherwise opens no part, and the part before it then runs on, which the
cross-check against the bookmarks of the PDF shows (crosscheck, check "document-parts"). The part named "bill" is
what is printed under the bill's heading, the royal formula and the signatures included: which of its paragraphs are
the text of the bill is the version finder's question (legislation.stagefinder), not this reader's.

Pure: blocks in, positions out. Deterministic, standard library only, no language model.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .passages import heading_lines
from .pdftext import flow

# 0.2: article headings printed in the general part of the memorandum, outside a part headed as the commentary on the
# articles, are counted and noted as not read (95 main documents of legislature 56 on 2026-12-26).
SECTIONS_VERSION = "sections-0.2"

MEMORANDUM, COMMENTARY, DRAFT, IMPACT, OPINION, BILL, COORDINATION, ANNEX = (
    "memorandum", "commentary", "preliminary-draft", "impact-analysis", "opinion", "bill", "coordination", "annex")
KINDS = [
    (MEMORANDUM, "explanatory memorandum, general part"),
    (COMMENTARY, "commentary on the articles"),
    (DRAFT, "preliminary draft"),
    (IMPACT, "impact analysis"),
    (OPINION, "opinion of the Council of State"),
    (BILL, "the bill"),
    (COORDINATION, "coordination or concordance tables"),
    (ANNEX, "annex"),
]
HEADING_MAX = 140  # characters; a longer block is a paragraph, not a heading
SAME_HEADING_WITHIN = 3  # blocks; the heading of a part is printed once per language, the second within this many blocks

_APOSTROPHE = str.maketrans({"’": "'", "‘": "'", "\u00a0": " ", "\u202f": " ", "\u2011": "-", "\u2010": "-"})
# Each pattern is matched against the whole heading, in lower case, on one line. `capitals`: the Chamber prints the
# heading in capitals, and the same words in lower case are a sub-heading of another text (the Council of State heads
# its remarks on the memorandum "Memorie van toelichting") or the opening words of a title.
_PATTERNS = (
    (MEMORANDUM, True, re.compile(r"(?:memorie van toelichting|algemene toelichting|toelichting|exposé des motifs|exposé général|développements?)")),
    (COMMENTARY, True, re.compile(r"(?:(?:artikelsgewijze )?toelichting bij (?:de |het )?artikel(?:en)?|artikelsgewijze (?:toelichting|bespreking|commentaar)|"
                                  r"bespreking van de artikelen|commentaar bij de artikelen|commentaires? (?:des articles|de l'article)|examen des articles|"
                                  r"analyse des articles)(?: (?:van het|du|de la) [a-zé' -]{4,40})?")),
    (DRAFT, False, re.compile(r"(?:voorontwerp van (?:bijzondere )?wet|avant-projet de loi(?: spéciale)?)(?: \(?(?:\d|[ivx]{1,4})\)?)?"
                              r"(?: (?:onderworpen aan het advi[es]{2} van (?:de )?raad van state|soumis à l'avis du conseil d'état))?")),
    (IMPACT, False, re.compile(r"(?:ria[- ]formulier|impactanalyse|regelgevingsimpactanalyse|geïntegreerde impactanalyse|analyse d'impact|formulaire air)\b.{0,60}")),
    (OPINION, True, re.compile(r"(?:advies van de raad van state|avis du conseil d'état)\b.{0,80}")),
    (BILL, True, re.compile(r"(?:wetsontwerp|wetsvoorstel|ontwerp van bijzondere wet|voorstel van (?:bijzondere |interpretatieve |kader)?wet|voorstel van resolutie|"
                            r"voorstel tot herziening van de grondwet|projet de loi(?: spéciale)?|proposition de loi(?: spéciale| interprétative|-cadre| cadre)?|"
                            r"proposition de résolution|proposition de révision de la constitution)(?: \(?(?:\d|[ivx]{1,4})\)?)?")),
    (COORDINATION, False, re.compile(r"(?:co[oö]rdinati[eë] van (?:de )?artikelen|coordination des articles|concordantietabel\b.{0,60}|tableau de correspondance\b.{0,60}|"
                                     r"basistekst|texte de base)")),
    (ANNEX, True, re.compile(r"(?:bijlagen?|annexes?)(?:/annexes?)?(?: (?:\d{1,3}|[a-z]|[ivx]{1,4}))?")),
)
# The kinds whose heading, printed again further on, goes on with the same part instead of opening a new one: the
# memorandum prints "ALGEMENE TOELICHTING" under "MEMORIE VAN TOELICHTING", often after a few opening sentences, and
# the form of an impact analysis prints its name on every page.
_CONTINUES = {MEMORANDUM, IMPACT}


def heading_kind(block) -> str:
    """The kind of part a block opens when the whole block is one of the headings this reader knows; "" otherwise."""
    printed = " ".join(flow(block.text).split()).translate(_APOSTROPHE)
    if not printed or len(printed) > HEADING_MAX:
        return ""
    text = printed.casefold().rstrip(" .:")
    for kind, capitals, pattern in _PATTERNS:
        if pattern.fullmatch(text) and (not capitals or printed == printed.upper()):
            return kind
    return ""


@dataclass
class Section:
    kind: str
    start: int  # index of the first block of the part (its heading), in the blocks given
    end: int = 0  # index of its last block
    headings: list = field(default_factory=list)  # indexes of the blocks that are its heading, one per language printed


@dataclass
class Reading:
    sections: list  # in the order printed
    notes: list = field(default_factory=list)  # [(key, message, block index or None)] about the document as a whole
    refused: str = ""  # why no part could be marked; then sections is empty


def read_sections(blocks: list) -> Reading:
    """blocks: the body blocks of a main document in reading order (objects with page, language, text)."""
    sections: list[Section] = []
    for index, block in enumerate(blocks):
        if block.page <= 1:  # the cover prints the kind of the document in the same words as the heading of the bill
            continue
        kind = heading_kind(block)
        if not kind:
            continue
        current = sections[-1] if sections else None
        if current is not None and current.kind == kind and (kind in _CONTINUES or index - current.headings[-1] <= SAME_HEADING_WITHIN):
            if index - current.headings[-1] <= SAME_HEADING_WITHIN:
                current.headings.append(index)
            continue
        sections.append(Section(kind, index, headings=[index]))
    if not sections:
        return Reading([], refused="no heading of a part (memorandum, commentary on the articles, preliminary draft, opinion, bill) is printed after the first page "
                                   "in a form this reader knows")
    for section, following in zip(sections, sections[1:] + [None]):
        section.end = (following.start if following is not None else len(blocks)) - 1
    notes = []
    kinds = [s.kind for s in sections]
    if BILL not in kinds:
        notes.append(("no-bill", "no heading of the bill itself was found after the first page: the part before it may run on into the bill", None))
    for earlier, later in ((BILL, MEMORANDUM), (BILL, COMMENTARY), (OPINION, COMMENTARY), (OPINION, MEMORANDUM)):
        # The Chamber prints these parts in one order. A heading that stands the other way round is a heading of
        # something else (a second bill in the same file, a quotation), and the parts around it may be cut wrongly.
        if earlier in kinds and later in kinds and kinds.index(earlier) < max(i for i, k in enumerate(kinds) if k == later):
            at = next(s for s in reversed(sections) if s.kind == later)
            notes.append((f"order-{later}", f"a heading of the {dict(KINDS)[later]} stands after the heading of the {dict(KINDS)[earlier]}: the document may hold more "
                                            "than one text, and its parts may be cut wrongly", at.start))
    # A memorandum can discuss the articles under headings of their own without a heading of the commentary above them
    # (members' bills often do). Those passages are not read: which text and which part they belong to is not printed.
    # They are counted and said, so that "no passage" never stands for "nothing printed".
    unread = [(s, sum(len(heading_lines(blocks[i])) for i in range(s.start, s.end + 1))) for s in sections if s.kind == MEMORANDUM]
    if sum(n for _, n in unread):
        first = next(s for s, n in unread if n)
        notes.append(("outside", f"{sum(n for _, n in unread)} article heading(s) stand in the general part of the explanatory memorandum, outside a part headed as the "
                                 "commentary on the articles; what is printed under them was not read", first.start))
    return Reading(sections, notes)
