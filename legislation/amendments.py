"""Read the individual amendments printed on an amendment sheet from its text blocks.

A Chamber amendment sheet prints each amendment in two columns, one per language (French left and Dutch right in
legislature 55, Dutch left and French right in legislature 56):

    Nr. 2 van de heer Loones              N° 2 de M. Loones
    (subamendement op amendement nr. 1)   (sous-amendement à l'amendement n° 1)
    Art. 3/1 (nieuw)                      Art. 3/1 (nouveau)
    Een artikel 3/1 invoegen, luidende:   Insérer un article 3/1, rédigé comme suit:
    “Art. 3/1. ...”                       “Art. 3/1. ...”
    VERANTWOORDING                        JUSTIFICATION
    ...                                   ...
                Sander Loones (N-VA)

The reader is a state machine over those printed markers, one per column of the page: number line, lines in brackets
under it, target, instruction and proposed wording, justification, signatures. A paragraph of the PDF may hold one of
these or several of them on successive lines, so the markers are looked for line by line. Which language a column
holds is read from its own number line ("Nr. N van" / "N° N de"), never from its position.

Rule: nothing is guessed. An amendment whose markers do not come in that order, or that holds something the reader
cannot place (no target line it knows, a table, a line across both columns, a heading in one language only), is
returned as not read, with the reasons, and keeps only its heading. Pure: block records in, records out. Nothing is
inferred about support or outcome; a "(retiré)" / "(ingetrokken)" marker is recorded as printed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# 0.2: line-by-line state machine per column; bracket lines, sub-amendments, more target forms; not-read reasons.
PARSER_VERSION = "amendments-0.2"
MID = 297.5  # points: the middle of an A4 page, between the two columns
MARGIN = 8.0  # a block may reach this far over the middle and still belong to one column

# "Nr. 12 van ..." / "N° 12 de ...". The preposition gives the language; the sheets also print "N 12 de" and "Nr° 12 de".
# A capital N and no number after the preposition: "nr. 20 van 20 juli 1970" at the start of a line is a royal decree.
_HEAD = (
    ("nl", re.compile(r"^N(?:[rR]\.?)?\s?[°ºo]?\s*(\d+)\s+(?:van|VAN)\s+(?!\d)(\S.*)$")),
    ("fr", re.compile(r"^N(?:[rR]\.?)?\s?[°ºo]?\s*(\d+)\s+(?:(?:des?|du|DES?|DU)\s+|[dD][’'])(?!\d)(\S.*)$")),
)
_HEAD_LIKE = re.compile(r"^N(?:[rR]\.?)?\s?[°ºo]?\s*\d+\s+(?:van|des?|du|d[’'])\s*(?!\d)\S", re.I)
_MARKER = re.compile(r"\(([^()]{3,40})\)\s*$")
_WITHDRAWN = {"fr": ("retiré", "retirés", "retirée"), "nl": ("ingetrokken",)}
_SUB = re.compile(r"(?:subamendement|sous-amendement)", re.I)
_SUB_OF = re.compile(r"amendement\s+n(?:r\.?|\s?[°ºo])\s*(\d+)", re.I)
_JUSTIFICATION = {"fr": ("JUSTIFICATION",), "nl": ("VERANTWOORDING", "TOELICHTING")}
# The provision an amendment is about, as the sheets name it. A form that is not here is not guessed at.
_TARGET = re.compile(
    r"^(Art\.|Artikel(?:en)?|Articles?|Enig artikel|Article unique|Opschrift|Intitulé|Hoofdstuk|Chapitre|Titel|Titre|Afdeling|Section|"
    r"Onderafdeling|Sous-section|Boek|Livre|Deel|Partie|Bijlagen?|Annexes?|Considerans|Considérant|Verzoek|Demande|Addendum|"
    r"Tabel(?:len)?|Tableaux?)(?=[\s.]|$)", re.I)
CAPITALS_MIN = 8  # letters; a shorter line in capitals ("§ 2", "II") is not a heading
TARGET_MAX = 120  # characters; a longer line that opens with one of these words is a sentence, not a target
_TITLES = re.compile(r"^(MM\.|MMES|MME|M\.|DE HEREN|DE DAMES|DE HEER|MEVROUW|MEVR\.|DHR\.)\s+", re.I)
_NOBODY = re.compile(r"^(de regering|du gouvernement|le gouvernement|gouvernement|regering)$", re.I)
# A signature line: "Sander Loones (N-VA)". Every word of the name is capitalised or a particle, so that the last line
# of a justification that ends on a bracket ("... rechtgezet (zie supra)") is not taken for one.
_NAME_WORD = r"(?:[A-ZÀ-Ý][\w’'\-]*\.?|de|den|der|van|von|le|la|du|des|d[’']|ter|ten|te|el|al|di|da|dos|[’']t)"
_NAME_LINE = re.compile(rf"^[A-ZÀ-Ý][\w’'\-]*\.?(?: {_NAME_WORD}){{1,6}} \([^()\d\n]{{1,30}}\)$")
_MINISTER = re.compile(r"^(De|La|Le)\s+(eerste\s+minister|premi[eè]re?\s+ministre|vice-|minister|ministre|staatssecretaris|secr[ée]taire\s+d[’']\s?[ÉE]tat)", re.I)
SIGNATURE_MAX_LINES = 8
_QUOTE_OPEN = ("“", "\"", "«")
_NOTE_MARK = re.compile(r"^(?:\d{1,3}|\(\d{1,3}\)|\*{1,3})$")
LANGUAGE_NAMES = {"fr": "French", "nl": "Dutch"}


@dataclass
class PartRec:
    language: str
    role: str  # heading | marker | target | instruction | proposed | justification | footnote
    text: str
    anchor: str


@dataclass
class Issue:
    key: str
    message: str
    anchor: str = ""


@dataclass
class AmendmentRec:
    number: int
    sponsors_printed: dict = field(default_factory=dict)  # language -> "de heer Loones"
    withdrawn_printed: dict = field(default_factory=dict)  # language -> "(ingetrokken)"
    sub_of: dict = field(default_factory=dict)  # language -> number of the amendment this one amends, as printed
    signatures: list = field(default_factory=list)  # [(text, anchor)]
    parts: list = field(default_factory=list)
    problems: list = field(default_factory=list)  # [Issue]: why this amendment is not read

    def text(self, language: str, role: str) -> str:
        return "\n\n".join(p.text for p in self.parts if p.language == language and p.role == role)

    @property
    def not_read(self) -> str:
        """Why the amendment could not be read, "" when it was."""
        return "; ".join(dict.fromkeys(i.message for i in self.problems))

    @property
    def parent(self) -> int | None:
        numbers = set(self.sub_of.values())
        return numbers.pop() if len(numbers) == 1 else None


@dataclass
class SheetRec:
    amendments: list = field(default_factory=list)
    notes: list = field(default_factory=list)  # [Issue] about the sheet as a whole
    refused: str = ""  # why nothing could be read from the sheet

    @property
    def issues(self) -> list:
        return [i for a in self.amendments for i in a.problems] + self.notes

    @property
    def state(self) -> str:
        """full: every amendment read; part: some; refused: none."""
        read = sum(1 for a in self.amendments if not a.problems)
        if not read:
            return "refused"
        return "full" if read == len(self.amendments) and not self.notes else "part"


def sponsor_names(printed: str) -> list[str]:
    """'MM. Loones et De Roover' -> ['Loones', 'De Roover']. 'et consorts' / 'c.s.' is dropped (it names nobody), and
    so is the government ('de regering', 'du gouvernement')."""
    text = " ".join(printed.split())
    if _NOBODY.match(text):
        return []
    text = _TITLES.sub("", text)
    text = re.sub(r"\s+(et consorts|c\.s\.|cs\.)$", "", text, flags=re.I)
    names = re.split(r"\s*,\s*|\s+(?:et|en)\s+", text)
    return [_TITLES.sub("", n).strip() for n in names if _TITLES.sub("", n).strip()]


def _side(b) -> int | str:
    """Of a block in a band of one or two columns: 0 = left column, 1 = right column, "wide" = across the middle."""
    if b.columns == 2:
        return b.column
    return 0 if b.x1 <= MID + MARGIN else 1 if b.x0 >= MID - MARGIN else "wide"


_ENUMERATOR = re.compile(r"^(?:\(?[a-z0-9]{1,3}[)°.]|[-–—•])$", re.I)


def _placed(blocks) -> dict:
    """What to do with each body block of a band of three or more columns: {anchor: (side, text, footnote) | "skip" |
    "table" | "wide"}. Two layouts are read. A footnote: a mark (digits) and the note beside it. A point of a list whose
    letter or number stands apart ("b)" and its words): the two are one paragraph. Anything else in several columns
    within one language is a table, which is not rebuilt."""
    bands: dict = {}
    for b in blocks:
        if b.role == "body" and b.columns >= 3:
            bands.setdefault((b.page, b.band), []).append(b)
    out = {}
    for members in bands.values():
        sides: dict = {0: [], 1: []}
        for b in members:
            if b.x1 <= MID + MARGIN:
                sides[0].append(b)
            elif b.x0 >= MID - MARGIN:
                sides[1].append(b)
            else:
                out[b.anchor] = "wide"
        for side, found in sides.items():
            cols = sorted({b.column for b in found})
            marks = [b for b in found if b.column == cols[0]] if len(cols) == 2 else []
            texts = [b for b in found if len(cols) == 2 and b.column == cols[1]]
            if len(found) == 1:
                out[found[0].anchor] = (side, found[0].text, False)
            elif marks and all(_NOTE_MARK.match(b.text.strip()) for b in marks):  # the notes at the foot of the page
                out.update({b.anchor: "skip" for b in marks})
                paired = len(marks) == len(texts)
                for mark, b in zip(marks if paired else texts, texts):
                    out[b.anchor] = (side, f"{mark.text.strip()} {b.text}" if paired else b.text, True)
            elif len(marks) == 1 and len(texts) == 1 and _ENUMERATOR.match(marks[0].text.strip()):
                out[marks[0].anchor] = "skip"
                out[texts[0].anchor] = (side, f"{marks[0].text.strip()} {texts[0].text}", False)
            else:
                out.update({b.anchor: "table" for b in found})
    return out


class _Column:
    """Where one column of the page is in its current amendment."""

    def __init__(self):
        self.am: AmendmentRec | None = None
        self.language = ""
        self.phase = ""  # head | body | just | lost
        self.head_anchor = self.target_anchor = ""
        self.bracket: list[str] = []  # lines of a bracket that is still open
        self.bracketed = False  # a bracket line was seen under the heading: the names are over
        self.quote = 0  # quotation marks of the proposed wording that are still open
        self.straight = False
        self.previous = ""


def read_sheet(blocks) -> SheetRec:
    """blocks: objects with .role .text .anchor .page .band .column .columns .x0 .x1, in reading order."""
    sheet = SheetRec()
    amendments: dict[int, AmendmentRec] = {}
    order: list[int] = []  # numbers in the order their first heading was met
    beside: dict[int, AmendmentRec | None] = {}  # number -> the amendment the other column was in at that moment
    first_side: dict[int, int] = {}
    columns = [_Column(), _Column()]
    latest: AmendmentRec | None = None
    placed = _placed(blocks)

    def fail(am: AmendmentRec, kind: str, message: str, anchor: str = "", language: str = "") -> None:
        key = f"{kind}-{am.number}" + (f"-{language}" if language else "")
        if not any(i.key == key for i in am.problems):
            am.problems.append(Issue(key, f"amendment {am.number}{f' ({language})' if language else ''}: {message}", anchor))

    def add(col: _Column, role: str, text: str, anchor: str) -> None:
        last = col.am.parts[-1] if col.am.parts else None
        if last is not None and (last.language, last.role, last.anchor) == (col.language, role, anchor):
            last.text += "\n" + text
        else:
            col.am.parts.append(PartRec(col.language, role, text, anchor))

    def close_bracket(col: _Column, anchor: str) -> None:
        text = " ".join(col.bracket)
        col.bracket = []
        inner = text.strip("() ").casefold()
        if inner in _WITHDRAWN[col.language]:
            col.am.withdrawn_printed[col.language] = text
        elif _SUB.search(inner):
            parent = _SUB_OF.search(text)
            if parent:
                col.am.sub_of[col.language] = int(parent.group(1))

    for b in blocks:
        if b.role != "body":
            continue
        where = placed.get(b.anchor) if b.columns >= 3 else _side(b)
        if where == "skip":
            continue
        side, text, footnote = where if isinstance(where, tuple) else (where, b.text, False)
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        if not lines:
            continue
        if footnote:
            col = columns[side]
            if col.am is not None and col.phase in ("body", "just"):
                add(col, "footnote", "\n".join(lines), b.anchor)
            continue
        tail = len(lines)  # the lines from here on are signatures: the names that close a paragraph, or the whole of it
        while tail and len(lines) - tail < SIGNATURE_MAX_LINES and _NAME_LINE.match(lines[tail - 1]):
            tail -= 1
        signed = tail == 0
        if side in ("wide", "table"):
            if latest is None:
                continue  # the cover page
            if signed:
                latest.signatures.extend((line, b.anchor) for line in lines)
            elif side == "wide":
                fail(latest, "wide", f"the text at {b.anchor} runs across both columns and cannot be given to one language ({lines[0][:60]!r})", b.anchor)
            else:
                fail(latest, "table", f"the text at {b.anchor} stands in several columns within one language (a table?), which the reader does not rebuild", b.anchor)
            continue
        col = columns[side]
        if col.am is not None and col.phase in ("body", "just"):
            col.am.signatures.extend((line, b.anchor) for line in lines[tail:])
            lines = lines[:tail]
            if not lines:
                continue
            if not col.quote and not col.straight and _MINISTER.match(lines[0]) and len(lines) <= SIGNATURE_MAX_LINES and not any(line.endswith((".", ":", ";")) for line in lines):
                col.am.signatures.append((" ".join(lines), b.anchor))
                continue
        for i, line in enumerate(lines):
            head = next(((language, m) for language, pattern in _HEAD if (m := pattern.match(line))), None)
            if head is not None:
                language, m = head
                number, rest = int(m.group(1)), " ".join(m.group(2).split())
                am = amendments.get(number)
                if am is None:
                    am = amendments[number] = AmendmentRec(number=number)
                    order.append(number)
                    beside[number], first_side[number] = columns[1 - side].am, side
                col.am, col.language, col.phase, col.head_anchor = am, language, "head", b.anchor
                col.bracket, col.bracketed, col.quote, col.straight, col.previous = [], False, 0, False, ""
                latest = am
                if language in am.sponsors_printed:
                    fail(am, "duplicate", f"two {LANGUAGE_NAMES[language]} headings carry this number", b.anchor, language)
                    col.phase = "lost"
                    continue
                marker = _MARKER.search(rest)
                if marker:
                    if marker.group(1).casefold() in _WITHDRAWN[language]:
                        am.withdrawn_printed[language] = marker.group(0).strip()
                    else:
                        fail(am, "marker", f"unrecognised marker {marker.group(0)!r} in the heading", b.anchor, language)
                    rest = rest[: marker.start()].strip()
                am.sponsors_printed[language] = rest
                add(col, "heading", line, b.anchor)
                continue
            if col.am is None or col.phase == "lost":
                if col.am is None and latest is not None and _HEAD_LIKE.match(line):
                    sheet.notes.append(Issue(f"heading-like-{b.anchor}", f"a line at {b.anchor} looks like an amendment heading and was not read as one ({line[:60]!r})", b.anchor))
                continue
            am, language = col.am, col.language
            if _HEAD_LIKE.match(line):
                fail(am, "heading-like", f"a line at {b.anchor} looks like the heading of another amendment and was not read as one ({line[:60]!r})", b.anchor, language)
            if col.phase == "head":
                if col.bracket or line.startswith("("):
                    col.bracket.append(line)
                    col.bracketed = True
                    add(col, "marker", line, b.anchor)
                    if line.endswith(")"):
                        close_bracket(col, b.anchor)
                elif _TARGET.match(line) and len(line) <= TARGET_MAX:
                    add(col, "target", line, b.anchor)
                    col.phase, col.target_anchor = "body", (b.anchor if i == 0 else "")
                elif b.anchor == col.head_anchor and not col.bracketed:
                    am.sponsors_printed[language] += " " + line  # the names run on over a second line
                    add(col, "heading", line, b.anchor)
                else:
                    fail(am, "target", f"no target line (article) found after the heading; the sheet prints {line[:60]!r}", b.anchor, language)
                    col.phase = "lost"
                continue
            if col.phase == "body":
                capitals = line == line.upper() and sum(ch.isalpha() for ch in line) >= CAPITALS_MIN
                if capitals and line.startswith(_JUSTIFICATION[language]):  # also inside wording whose quotation marks never close
                    col.phase, col.quote, col.straight = "just", 0, False
                    if line.rstrip(" :") not in _JUSTIFICATION[language]:
                        add(col, "justification", line, b.anchor)  # "VERANTWOORDING (AMENDEMENTEN 5 TOT 9)": kept as printed
                    continue
                if capitals and not col.quote and not col.straight:
                    fail(am, "capitals", f"a line in capitals at {b.anchor} is not a heading the reader knows ({line[:60]!r})", b.anchor, language)
                    col.phase = "lost"
                    continue
                if b.anchor == col.target_anchor and i == 1 and len(lines) == 2 and line.startswith("("):
                    add(col, "target", line, b.anchor)  # "Art. 5/1 tot 5/3" over "(nieuw)"
                    continue
                if col.quote or col.straight or (line.startswith(_QUOTE_OPEN) and (i == 0 or col.previous.endswith((":", ".")))):
                    role = "proposed"
                    col.quote = max(0, col.quote + line.count("“") + line.count("«") - line.count("”") - line.count("»"))
                    if line.count('"') % 2:
                        col.straight = not col.straight
                else:
                    role = "instruction"
                add(col, role, line, b.anchor)
                col.previous = line
                continue
            add(col, "justification", line, b.anchor)

    for col in columns:
        if col.am is not None and col.phase == "head":
            fail(col.am, "target", "no target line (article) found after the heading", col.head_anchor, col.language)
    result = [amendments[n] for n in sorted(amendments)]
    for am in result:
        for language in ("fr", "nl"):
            if language not in am.sponsors_printed:
                fail(am, "heading", f"no {LANGUAGE_NAMES[language]} heading found", "", language)
                victim = beside.get(am.number)
                if victim is not None and victim is not am:
                    fail(victim, "run-on", f"the {LANGUAGE_NAMES[language]} heading of amendment {am.number} was not recognised, so words of that "
                                           "amendment may stand under this one", "", language)
            elif not am.text(language, "instruction") and not am.text(language, "proposed") and not any(
                    i.key == f"target-{am.number}-{language}" for i in am.problems):
                fail(am, "empty", "no amending text found", "", language)
        for language in am.sponsors_printed:
            # Words in quotation marks inside an instruction open and close there. A mark that closes what the
            # instructions never opened means the sheet's marks do not pair: wording may stand under the wrong heading.
            open_marks = 0
            for part in am.parts:
                if part.language == language and part.role == "instruction":
                    for ch in part.text:
                        open_marks += (ch in "“«") - (ch in "”»")
                        if open_marks < 0:
                            fail(am, "quote", f"a quotation mark at {part.anchor} closes wording that the instruction did not open, so the "
                                              "proposed wording cannot be told from the instruction", part.anchor, language)
                            break
                if open_marks < 0:
                    break
        if set(am.withdrawn_printed.get(language, "") != "" for language in am.sponsors_printed) == {True, False}:
            fail(am, "withdrawn", "withdrawal marker printed in one language only")
        if len(set(am.sub_of.values())) > 1 or (am.sub_of and set(am.sub_of) != set(am.sponsors_printed)):
            fail(am, "sub", f"the two languages do not name the same amendment as the one this sub-amendment is about ({am.sub_of})")
    for earlier, later in zip(order, order[1:]):
        if later != earlier + 1:
            sheet.notes.append(Issue("numbering", f"amendment numbers are not consecutive: {earlier} is followed by {later}"))
            fail(amendments[earlier], "gap", f"the sheet goes from number {earlier} to {later}: an amendment between them may not have been "
                                             "recognised, and its words may stand under this one")
    for am in result:
        if am.problems:  # nothing half read is kept: the heading and what is printed in brackets under it, as printed
            am.parts = [p for p in am.parts if p.role in ("heading", "marker")]
            am.signatures = []  # which lines sign an amendment is known only when its text was placed
    sheet.amendments = result
    if not result:
        sheet.refused = "no amendment heading (“Nr. N van ...” / “N° N de ...”) was found in its text"
    return sheet


def parse_amendments(blocks) -> tuple[list[AmendmentRec], list[Issue]]:
    """The amendments of a sheet and everything that could not be read, as one list."""
    sheet = read_sheet(blocks)
    return sheet.amendments, sheet.issues
