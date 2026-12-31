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
holds is told by its running text, never by its position, and by its number line only when the text does not tell: a
number line may be printed in the other language ("N° 99 de M. De Witte" over Dutch text on 56K1405010).

Rule: nothing is guessed. An amendment whose markers do not come in that order, or that holds something the reader
cannot place (no target line it knows, a table, a line across both columns, a heading in one language only, a line in
capitals, a second target or justification heading after its justification began, a last line that reads like a
signature the reader does not know), is returned as not read, with the reasons, and keeps only its heading. Lines
before the first heading that read like an amendment are reported on the sheet. Pure: block records in, records out.
Nothing is inferred about support or outcome; a "(retiré)" / "(ingetrokken)" marker is recorded as printed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .pdftext import NOT_TEXT

# 0.2: line-by-line state machine per column; bracket lines, sub-amendments, more target forms; not-read reasons.
# 0.3: nothing unknown is taken into a justification (capitals, a second target or justification heading); a minister's
#      name in a paragraph of its own and a signature with a stray mark are signatures; a heading met twice also fails
#      the amendment it cut; lines before the first heading that read like an amendment are reported.
# 0.4: every name line that closes a paragraph is a signature, whatever their number; a misprinted bracket or an elided
#      name ("Roberto d’Amico") does not end the names above it; the last words of a sentence that end on a bracket are no
#      signature; names between a heading and its target sign that amendment; a sentence that opens
#      with "De minister" is no signature.
# 0.5: a heading may lack its preposition or stand in the other language; the language of a column comes from its running
#      text; a lower-case "nr. 6 van" is a citation; two columns that number an amendment differently are told apart
#      from a heading met twice; a German third column is left out, with a note.
PARSER_VERSION = "amendments-0.5"
MID = 297.5  # points: the middle of an A4 page, between the two columns
MARGIN = 8.0  # a block may reach this far over the middle and still belong to one column

# "Nr. 12 van ..." / "N° 12 de ..."; the sheets also print "N 12 de", "Nr° 12 de" and "Nr. 6. van". A capital N, a number,
# and then who tables it: behind a preposition, or by a title ("Nr. 1 mevrouw Pas"), or a name with "et consorts". In
# lower case it is a citation: "nr. 6 van mevrouw Van den Bosch, dat ..." (56K0251006), "nr. 20 van 20 juli 1970".
_HEAD = re.compile(r"^N(?:[rR]\.?)?\s?[°ºo]?\s*(\d+)(\.?)\s+(\S.*)$")
_BY_TITLE = (  # looked for before the preposition: "Nr. 10 de heren Vereeck en Vermeersch"
    ("nl", re.compile(r"^((?:de\s+(?:heer|heren|dames|regering)|mevrouw|mevr\.|dhr\.)(?=\s|$).*)$", re.I)),
    ("fr", re.compile(r"^((?:MM?\.|Mmes?(?=\s)|le\s+gouvernement(?=\s|$)).*)$", re.I)),
)
# With a capital it is a preposition only before a title ("N° 10 De Mme Merckx"): otherwise it begins a name ("De Smet").
_TITLE_NEXT = r"(?=(?i:de\s+(?:heer|heren|dames|regering)|mevrouw|mevr\.|dhr\.|mm?\.|mmes?|gouvernement)(?:\s|$))"
_BY_PREPOSITION = (
    ("nl", re.compile(rf"^(?:(?:van|VAN)\s+(?!\d)|(?i:van)\s+{_TITLE_NEXT})(\S.*)$")),
    ("fr", re.compile(rf"^(?:(?:des?|du|DES?|DU)\s+(?!\d)|(?i:des?|du)\s+{_TITLE_NEXT}|[dD][’'](?!\d))(\S.*)$")),
)
_BY_NAME = (("fr", re.compile(r"^([A-ZÀ-Ý][a-zà-ÿ].* et consorts)$")), ("nl", re.compile(r"^([A-ZÀ-Ý][a-zà-ÿ].* (?:c\.s\.|en consorten))$")))
_HEAD_LIKE = re.compile(r"^N(?:[rR]\.?)?\s?[°ºo]?\s*\d+\.?\s+(?i:van|von|des?|du|d[’'])\s*(?!\d)\S")
_MARKER = re.compile(r"\(([^()]{3,40})\)\s*$")
_WITHDRAWN = ("retiré", "retirés", "retirée", "retrait", "ingetrokken")  # in either column: a heading may stand in the other language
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
# After the bracket the PDF text may hold a stray mark ("(Ecolo-Groen)#" on 56K0034003); the line is kept as extracted. A
# mark that ends a sentence is not a stray one: "Geneeskunde van België (KAGB)." closes a justification (56K0674004).
_STRAY = r"[^\w\s().,;:!?”»\"]{0,2}"
_NAME_LINE = re.compile(rf"^[A-ZÀ-Ý][\w’'\-]*\.?(?: {_NAME_WORD}){{1,6}} \([^()\d\n]{{1,30}}\){_STRAY}$")
# The same line misprinted: a bracket that is missing, doubled or not set apart ("Goffin MR)", "Dermagne (PS))",
# "Vanrobaeys(Vooruit)"), a mark before the name, or an elided name ("d’Amico"). It is a signature only when its label is
# one the sheet prints correctly elsewhere, or when it stands between two name lines (_signs).
_LOOSE_WORD = rf"(?:{_NAME_WORD}|[dD][’'][A-ZÀ-Ý][\w’'\-]*)"
_LOOSE_NAME = re.compile(rf"^[^\w\s()]?(?P<name>[A-ZÀ-Ý][\w’'\-]*\.?(?: {_LOOSE_WORD}){{1,6}})\s*\((?P<label>[^()\d]{{1,30}})\)*{_STRAY}$")
_NO_OPENING = re.compile(rf"^[^\w\s()]?(?P<words>[A-ZÀ-Ý][^()\d]{{3,80}})\)+{_STRAY}$")
_LOOSE_WORDS = re.compile(rf"^[A-ZÀ-Ý][\w’'\-]*\.?(?: {_LOOSE_WORD}){{1,6}}$")
_BARE_NAME = re.compile(rf"^[A-ZÀ-Ý][\w’'\-]*\.?(?: {_NAME_WORD}){{1,5}}$")  # "Ann Example": a signature only under a minister's title
_ALMOST_SIGNED = re.compile(rf"^[A-ZÀ-Ý][\w’'\-]*\.?(?: {_NAME_WORD}){{1,6}} \([^()\n]{{1,30}}\)\W*$")
_MINISTER = re.compile(r"^(De|La|Le)\s+(eerste\s+minister|premi[eè]re?\s+ministre|vice-|minister|ministre|staatssecretaris|secr[ée]taire\s+d[’']\s?[ÉE]tat)", re.I)
_SENTENCE_END = (".", ":", ";", "?", "!", "…", "”", "»", "\"", ")")
TITLE_MAX_LINES = 8  # a minister's title in a paragraph of its own
TITLE_MAX = 100  # characters; "De minister van Asiel en Migratie," is a line of its own
# A target line standing alone, in the two forms that are not found inside a sentence: an article with its number, and
# any provision marked as new. Before the first heading either is the sign of an amendment. Inside a justification a
# provision marked as new is one too; an article alone is not, since a justification may comment article by article
# ("Art. 134/1" over "Dit artikel ..." on 56K0963003), unless quoted wording follows it as it does in an amendment.
CITED_REACH = 3  # lines: a second line of names and a line in brackets may stand between a heading and its target
ARTICLE_REACH = 2  # paragraphs after an article line in which wording in quotation marks makes it a target
_ARTICLE_ALONE = re.compile(r"^(?:Art\.|Artikel(?:en)?|Articles?)\s*\d[\w./\-]*(?:\s+(?:tot(?:\s+en\s+met)?|à|en|et)\s+\d[\w./\-]*)?(?:\s*\([^()]{1,20}\))?$")
_NEW = re.compile(r"\((?:nieuw|nieuwe|nouveau|nouveaux|nouvelle|nouvelles)\)$")
_QUOTE_OPEN = ("“", "\"", "«")
_NOTE_TEXT = re.compile(r"^\d{1,3} \S")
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


def _capitals(line: str) -> bool:
    return line == line.upper() and sum(ch.isalpha() for ch in line) >= CAPITALS_MIN


def _article_alone(line: str) -> bool:
    return line[:1].isupper() and len(line) <= TARGET_MAX and bool(_ARTICLE_ALONE.match(line))


def _new_target(line: str) -> bool:
    return line[:1].isupper() and len(line) <= TARGET_MAX and bool(_TARGET.match(line) and _NEW.search(line))


def _title(line: str) -> bool:
    """A minister's title on a line of its own, which the name follows: "De minister van Justitie,"."""
    return bool(_MINISTER.match(line)) and line.endswith(",") and len(line) <= TITLE_MAX


def _heading(line: str) -> tuple[str, int, str] | None:
    """(language of the wording, number, who tables it as printed) of an amendment's number line."""
    m = _HEAD.match(line)
    if m is None:
        return None
    # "Nr. 6. van de heer ..." is a heading; "Nr. 2. De Koning ..." and "Nr. 2. Mevrouw ..." are numbered sentences.
    for language, pattern in _BY_PREPOSITION if m[2] else (*_BY_TITLE, *_BY_PREPOSITION, *_BY_NAME):
        if who := pattern.match(m[3]):
            if m[2] and not re.match(_TITLE_NEXT, who[1]):
                return None
            return language, int(m[1]), " ".join(who[1].split())
    return None


def _languages(blocks) -> list[str]:
    """The language of the left and of the right column of the sheet: the one most of its text is in, "" when the text
    does not tell two languages apart. On the 804 sheets of legislature 56 the left one is Dutch, the right one French."""
    letters: list[dict] = [{}, {}]
    for b in blocks:
        if b.role == "body" and b.columns == 2 and b.language in LANGUAGE_NAMES:
            letters[b.column][b.language] = letters[b.column].get(b.language, 0) + len(b.text)
    found = [max(side, key=side.get, default="") for side in letters]
    return found if all(found) and found[0] != found[1] else ["", ""]


def _ends(line: str) -> bool:
    """Whether a sentence may end with this line; the mark of a footnote after it does not count."""
    return line.rstrip("0123456789").endswith(_SENTENCE_END)


def _minister(lines: list[str]) -> bool:
    """A paragraph that is a minister's signature: the title, on one or more lines, and the name behind its last comma
    or still to come. "De minister antwoordt bevestigend" opens a sentence (56K0294002, 56K0297007)."""
    text = " ".join(lines)
    name = text.rpartition(",")[2].strip()
    return (bool(_MINISTER.match(text)) and "," in text and len(lines) <= TITLE_MAX_LINES
            and sum(bool(_MINISTER.match(line)) for line in lines) == 1
            and (not name or bool(_BARE_NAME.match(name) or _NAME_LINE.match(name))))


def _label(text: str) -> str:
    """A group's label without its marks, so that "(Ecolo/Groen" is the label of "(Ecolo-Groen)"."""
    return "".join(ch for ch in text.casefold() if ch.isalpha())


def _name_line(line: str) -> bool:
    return bool(_NAME_LINE.match(line)) and not _NEW.search(line.casefold())  # "HOOFDSTUK I (NIEUW)" is a target


def _labels(blocks) -> frozenset:
    """The labels the sheet prints in brackets behind a name, in lines printed as they should be."""
    return frozenset(_label(line[line.rindex("("):]) for b in blocks if b.role == "body"
                     for line in map(str.strip, b.text.split("\n")) if _name_line(line))


def _misprinted(line: str) -> list[str]:
    """The labels a misprinted name line may carry, [] when the line does not read like one. Without its opening bracket
    ("Jean Luc Crucke MR)") every end of the line behind two words of a name may be the label."""
    if m := _LOOSE_NAME.match(line):
        return [_label(m["label"])]
    m = _NO_OPENING.match(line)
    words = m["words"].split() if m else []
    return [_label(" ".join(words[k:])) for k in range(2, len(words)) if _LOOSE_WORDS.match(" ".join(words[:k]))]


def _signs(lines: list[str], i: int, labels: frozenset) -> bool:
    """Whether line i of a paragraph is a name line. A misprinted one is when the sheet prints its label correctly under
    another name, or when it stands between two name lines ("Goffin MR)" on 56K1093006, which prints no other "MR")."""
    if _name_line(lines[i]):
        return True
    found = _misprinted(lines[i])
    return bool(found) and (not labels.isdisjoint(found) or (0 < i < len(lines) - 1 and _name_line(lines[i - 1]) and _name_line(lines[i + 1])))


def _name_left(lines: list[str], labels: frozenset) -> str:
    """The first line of a text that reads like a signature all the same, whatever ends it: a name with a label of the
    sheet, or a line that starts no later than a sentence does and ends on such a label in brackets ("(PS)" under a name)."""
    for i, line in enumerate(lines):
        core = line.rstrip(" .,;:!?”»\"")
        if not _NEW.search(core.casefold()) and not labels.isdisjoint(_misprinted(core)):
            return line
        if line.endswith(")") and "(" in line and _label(line[line.rindex("("):]) in labels and (i == 0 or _ends(lines[i - 1]) or line.startswith("(")):
            return line
    return ""


def _tail(lines: list[str], labels: frozenset) -> int:
    """Where the signatures that close a paragraph begin: the lines from there on are names. A paragraph's names stand
    under a finished sentence, so a name line that goes on with an unfinished one belongs to it."""
    tail = len(lines)
    while tail:
        if _signs(lines, tail - 1, labels):
            tail -= 1
        elif tail >= 2 and _BARE_NAME.match(lines[tail - 1]) and _title(lines[tail - 2]):
            tail -= 2  # a minister's title and name under the last sentence of a paragraph (56K0914005)
        else:
            break
    if (0 < tail < len(lines) and not _title(lines[tail]) and not _ends(lines[tail - 1])
            and _heading(lines[tail - 1]) is None):
        tail += 1
    return tail


def _signatures(lines: list[str], anchor: str) -> list[tuple[str, str]]:
    """One signature per printed line; a minister's title and the name under it are one."""
    out, i = [], 0
    while i < len(lines):
        pair = i + 1 < len(lines) and _title(lines[i]) and _BARE_NAME.match(lines[i + 1])
        out.append((f"{lines[i]} {lines[i + 1]}" if pair else lines[i], anchor))
        i += 2 if pair else 1
    return out


def _side(b) -> int | str:
    """Of a block in a band of one or two columns: 0 = left column, 1 = right column, "wide" = across the middle."""
    if b.columns == 2:
        return b.column
    return 0 if b.x1 <= MID + MARGIN else 1 if b.x0 >= MID - MARGIN else "wide"


_ENUMERATOR = re.compile(r"^(?:\(?[a-z0-9]{1,3}[)°.]|[-–—•])$", re.I)


def _placed(blocks) -> dict:
    """What to do with each body block that does not simply stand left or right: {anchor: (side, text, footnote) |
    "skip" | "german" | "table" | "wide"}. Three layouts of three or more columns are read. A page in Dutch, French and
    German (56K1480003), whose German column is left out. A footnote: a mark (digits) and the note beside it. A point of
    a list whose letter or number stands apart ("b)" and its words): the two are one paragraph. Anything else in several
    columns within one language is a table, which is not rebuilt."""
    bands: dict = {}
    for b in blocks:
        if b.role == "body" and b.columns >= 3:
            bands.setdefault((b.page, b.band), []).append(b)
    out = {}
    three: dict = {}  # page -> [(left, right) of its Dutch, French and German column]
    for (page, _), members in bands.items():
        if [b.language for b in members] == ["nl", "fr", "de"]:
            before = three.get(page, [(b.x0, b.x1) for b in members])
            three[page] = [(min(x0, b.x0), max(x1, b.x1)) for (x0, x1), b in zip(before, members)]
    for b in blocks:  # every paragraph of such a page goes by the column it stands in, whatever stands beside it
        if b.role != "body" or not three:
            continue
        if b.page not in three:
            if b.language == "de":  # German where the three columns are not known: it is not told what stands beside it
                out[b.anchor] = "wide"
            continue
        lines = [line.strip() for line in b.text.split("\n") if line.strip()]
        names = [bool(_misprinted(line) or _MINISTER.match(line)) for line in lines]
        place = next((i for i, (x0, x1) in enumerate(three[b.page]) if x0 - MARGIN <= b.x0 and b.x1 <= x1 + MARGIN), None)
        if place is None or (place == 2 and any(names) and not all(map(_name_line, lines))):
            out[b.anchor] = "wide"
        elif place == 2 and not any(names):
            out[b.anchor] = "german"
        else:  # the names stand in the last column, once
            out[b.anchor] = (min(place, 1), b.text, False)
    for (page, _), members in bands.items():
        if page in three:
            continue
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
        self.cited = 0  # lines in which a target would make a heading of the lower-case "nr. 2 van ..." just met
        self.title: tuple[int, str] | None = None  # a minister's title whose name has not come: (place among the signatures, anchor)
        self.signed = ""  # where names were read under the text of this amendment in this column
        self.count = 0  # paragraphs of this column gone through
        self.article: tuple[str, int] | None = None  # the last article line met inside the justification: (anchor, count then)


def read_sheet(blocks) -> SheetRec:
    """blocks: objects with .role .text .anchor .page .band .column .columns .x0 .x1, in reading order."""
    sheet = SheetRec()
    amendments: dict[int, AmendmentRec] = {}
    order: list[int] = []  # numbers in the order their first heading was met
    beside: dict[int, list] = {}  # number -> the amendments the two columns were in when its first heading was met
    first_side: dict[int, int] = {}
    columns = [_Column(), _Column()]
    latest: AmendmentRec | None = None
    placed, labels, languages = _placed(blocks), _labels(blocks), _languages(blocks)
    headings: dict[tuple, dict] = {}  # (page, band) -> {side: [(number, language)]}
    foreign: dict[tuple, dict] = {}  # (number, language) of a heading in the other language -> {language: letters under it}
    doubles: list[tuple] = []  # headings met twice: (page and band, amendment, language, anchor, line, what the column was in, its language)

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
        if inner in _WITHDRAWN:
            col.am.withdrawn_printed[col.language] = text
        elif _SUB.search(inner):
            parent = _SUB_OF.search(text)
            if parent:
                col.am.sub_of[col.language] = int(parent.group(1))

    def leave(col: _Column) -> None:
        """The column goes on to another amendment, or the sheet ends: what is still open in the one it leaves."""
        am = col.am
        if am is None:
            return
        if col.title is not None:
            fail(am, "title", f"the minister's title at {col.title[1]} is not followed by a name", col.title[1], col.language)
            col.title = None
        if col.phase not in ("body", "just"):
            return
        last = next((p for p in reversed(am.parts) if p.language == col.language and p.role != "footnote"), None)
        if last is not None and last.role in ("instruction", "justification"):
            line = last.text.split("\n")[-1]
            above = last.text.split("\n")[-2:-1]
            if _misprinted(line) and (not above or _ends(above[0])):
                fail(am, "signature", f"the last line at {last.anchor} reads like a signature whose group the reader does not know ({line[:60]!r})", last.anchor, col.language)
            if _MINISTER.match(last.text) and not _ends(line):
                fail(am, "signature", f"the last paragraph, at {last.anchor}, opens with a minister's title and ends no sentence ({last.text[:60]!r}): it may be a signature",
                     last.anchor, col.language)
            if not line.endswith(_SENTENCE_END[:-1]) and (_BARE_NAME.match(line) or _ALMOST_SIGNED.match(line) or _title(line)):
                fail(am, "signature", f"the last line at {last.anchor} reads like a signature and is not one the reader knows ({line[:60]!r})",
                     last.anchor, col.language)

    for b in blocks:
        if b.role == NOT_TEXT and b.margin:  # a page header or footer: left out, as a readable one is
            continue
        if b.role == NOT_TEXT:  # part of an amendment may be in it: that amendment is not read
            if latest is None:
                sheet.notes.append(Issue(f"unread-{b.anchor}", f"a passage at {b.anchor} before the first amendment heading could not be read "
                                                               f"({b.text}): an amendment may stand there", b.anchor))
            for col in columns:
                if col.am is not None and col.phase != "lost":
                    fail(col.am, "unread", f"a passage at {b.anchor} could not be read ({b.text}): part of this amendment may be in it", b.anchor)
            continue
        if b.role != "body":
            continue
        where = placed[b.anchor] if b.anchor in placed else _side(b)
        if where == "german" and not any(n.key == "german" for n in sheet.notes):
            sheet.notes.append(Issue("german", f"from {b.anchor} on, a third column in German stands beside the Dutch and French ones; it was not read", b.anchor))
        if where in ("skip", "german"):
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
        while len(lines) > 1 and not any(ch.isalnum() for ch in lines[-1]) and _signs(lines, len(lines) - 2, labels):
            lines.pop()  # a mark alone under the names: 56K0913002 ends on "."
        tail = _tail(lines, labels)
        signed = tail == 0
        # A misprinted name over the signatures, or in a paragraph of such lines, whose label the sheet prints nowhere else.
        unknown = tail and (tail < len(lines) or all(map(_misprinted, lines))) and not lines[tail - 1].endswith((".", ";", ":", ",")) \
            and bool(found := _misprinted(lines[tail - 1])) and labels.isdisjoint(found)
        if side in ("wide", "table"):
            if latest is None:
                continue  # the cover page
            if signed:
                latest.signatures.extend(_signatures(lines, b.anchor))
            elif side == "wide":
                fail(latest, "wide", f"the text at {b.anchor} runs across both columns and cannot be given to one language ({lines[0][:60]!r})", b.anchor)
            else:
                fail(latest, "table", f"the text at {b.anchor} stands in several columns within one language (a table?), which the reader does not rebuild", b.anchor)
            continue
        col = columns[side]
        col.count += 1
        if unknown and col.phase in ("body", "just"):
            fail(col.am, "signature", f"a line at {b.anchor} reads like a signature whose group the reader does not know ({lines[tail - 1][:60]!r})", b.anchor, col.language)
        # The names that close a paragraph sign the amendment that paragraph ends in. When a heading stands in it, that
        # is the amendment the heading starts, not the one the column was in (56K0909002: no. 21 is one paragraph, from
        # its heading to its two names, under the justification of no. 20). A column that has only met its heading so far
        # keeps the names apart too, whether its target stands above them in this paragraph or is still to come.
        closing = []
        if tail < len(lines) and (col.phase == "head" or any(map(_heading, lines[:tail]))):
            closing, lines = _signatures(lines[tail:], b.anchor), lines[:tail]
            tail = len(lines)
        if col.am is not None and col.phase in ("body", "just"):
            if col.title is not None:  # the paragraph before this one was a minister's title: this one has to be the name
                place, at = col.title
                col.title = None
                if len(lines) == 1 and _BARE_NAME.match(lines[0]) and not closing:  # 56K0913008, 56K0963003, 56K1093002
                    col.am.signatures[place] = (f"{col.am.signatures[place][0]} {lines[0]}", at)
                    continue
                fail(col.am, "title", f"the minister's title at {at} is not followed by a name ({lines[0][:60]!r})", at, col.language)
            if tail < len(lines):
                col.signed = b.anchor
            col.am.signatures.extend(_signatures(lines[tail:], b.anchor))
            lines = lines[:tail]
            if not lines:
                continue
            if not closing and not col.quote and not col.straight and _minister(lines):
                col.am.signatures.append((" ".join(lines), b.anchor))
                if lines[-1].endswith(","):
                    col.title = (len(col.am.signatures) - 1, b.anchor)
                continue
        for i, line in enumerate(lines):
            head = _heading(line)
            if head is not None:
                language, number, rest = head
                printed, language = language, languages[side] or language
                headings.setdefault((b.page, b.band), {}).setdefault(side, []).append((number, language))
                leave(col)
                left, left_language = col.am, col.language
                am = amendments.get(number)
                if am is None:
                    am = amendments[number] = AmendmentRec(number=number)
                    order.append(number)
                    beside[number], first_side[number] = [columns[1 - side].am, left], side
                col.am, col.language, col.phase, col.head_anchor = am, language, "head", b.anchor
                col.bracket, col.bracketed, col.quote, col.straight, col.previous, col.article, col.signed, col.cited = [], False, 0, False, "", None, "", 0
                if language in am.sponsors_printed:
                    doubles.append(((b.page, b.band), am, language, b.anchor, line, left, left_language))
                    col.phase = "lost"
                    continue
                latest = am
                marker = _MARKER.search(rest)
                if marker:
                    if marker.group(1).casefold() in _WITHDRAWN:
                        am.withdrawn_printed[language] = marker.group(0).strip()
                    else:
                        fail(am, "marker", f"unrecognised marker {marker.group(0)!r} in the heading", b.anchor, language)
                    rest = rest[: marker.start()].strip()
                am.sponsors_printed[language] = rest
                if printed != language:
                    foreign[number, language] = {}
                add(col, "heading", line, b.anchor)
                continue
            capitals = _capitals(line)
            if col.am is None or col.phase == "lost":
                if col.am is None and latest is not None and _HEAD_LIKE.match(line):
                    sheet.notes.append(Issue(f"heading-like-{b.anchor}", f"a line at {b.anchor} looks like an amendment heading and was not read as one ({line[:60]!r})", b.anchor))
                elif col.am is None and not any(n.key == "before-first" for n in sheet.notes) and (
                        _article_alone(line) or _new_target(line) or (capitals and line.startswith(_JUSTIFICATION["fr"] + _JUSTIFICATION["nl"]))):
                    # The cover page prints neither. An amendment under a heading the reader does not know prints both.
                    sheet.notes.append(Issue("before-first", f"before the first amendment heading the reader knows, a line at {b.anchor} reads like part of "
                                                             f"an amendment ({line[:60]!r}): an amendment may stand there under a heading that was not "
                                                             "recognised, and it was not read", b.anchor))
                continue
            am, language = col.am, col.language
            if (under := foreign.get((am.number, language))) is not None and b.language in LANGUAGE_NAMES:
                under[b.language] = under.get(b.language, 0) + len(line)
            over = col.cited > 0 and (_article_alone(line) or _new_target(line) or line.casefold() in ("opschrift", "intitulé"))
            col.cited = CITED_REACH if line[:1] == "n" and _heading("N" + line[1:]) else col.cited - 1
            if _HEAD_LIKE.match(line) or over:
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
            if col.signed and col.signed != b.anchor and not _NOTE_TEXT.match(lines[0]):  # a footnote stands under the names
                fail(am, "signature", f"text at {b.anchor} follows the names at {col.signed} in the same column: they may be part of it and sign nothing", b.anchor, language)
            if col.phase == "body":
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
            # The justification runs to the next heading. What an amendment does not print there is not taken into it:
            # it is the sign of an annex, or of another amendment under a heading the reader does not know.
            if capitals and line.startswith(_JUSTIFICATION[language]):
                fail(am, "justification", f"a second justification heading at {b.anchor}: words of another amendment may stand under this one", b.anchor, language)
            elif capitals:
                fail(am, "capitals", f"a line in capitals at {b.anchor} is not a heading the reader knows ({line[:60]!r})", b.anchor, language)
            elif _new_target(line):
                fail(am, "target-again", f"a line at {b.anchor} reads like the target of an amendment ({line[:60]!r}), inside the justification: "
                                         "words of another amendment or of an annex may stand under this one", b.anchor, language)
            elif (col.article is not None and col.count - col.article[1] <= ARTICLE_REACH and line.startswith(_QUOTE_OPEN)
                  and (i == 0 or col.previous.endswith(":"))):
                fail(am, "target-again", f"a line at {col.article[0]} reads like the target of an amendment and wording in quotation marks follows it at "
                                         f"{b.anchor}, inside the justification: words of another amendment or of an annex may stand under this one",
                     col.article[0], language)
            else:
                if _article_alone(line):
                    col.article = (b.anchor, col.count)
                add(col, "justification", line, b.anchor)
                col.previous = line
                continue
            col.phase = "lost"
        if closing and col.phase in ("head", "body", "just"):  # in the head phase: names under the heading, before the target
            col.am.signatures.extend(closing)

    for col in columns:
        leave(col)
        if col.am is not None and col.phase == "head":
            fail(col.am, "target", "no target line (article) found after the heading", col.head_anchor, col.language)
    result = [amendments[n] for n in sorted(amendments)]
    # Headings side by side with different numbers: one is a misprint ("Nr. 48" beside a second "N° 47" on 56K0743003),
    # and which one is not told, so the two texts side by side are given to no amendment. A number that is met there for
    # the second time leaves the amendment read under its first headings alone.
    again = {(place, language) for place, _, language, *_ in doubles}
    differ = set()
    for place, pair in headings.items():
        if len(pair) == 2 and len(pair[0]) == len(pair[1]) == 1 and pair[0][0][0] != pair[1][0][0]:
            for side, ((number, own),) in pair.items():
                other, language = pair[1 - side][0]
                if (place, own) not in again:
                    fail(amendments[number], "numbers", f"the {LANGUAGE_NAMES[language]} heading beside this one prints number {other}", "", language)
                    if language not in amendments[number].sponsors_printed:
                        differ.add(place)
    for (number, language), under in foreign.items():
        if max(under, key=under.get, default="") != language:
            fail(amendments[number], "language", f"the heading is not in {LANGUAGE_NAMES[language]}, the language of its column on this sheet, and the "
                                                 "text under it does not show that it is", "", language)
    for place, am, language, anchor, line, left, left_language in doubles:
        if place in differ:
            continue
        fail(am, "duplicate", f"two {LANGUAGE_NAMES[language]} headings carry this number", anchor, language)
        if left is not None and left is not am:  # if the line is running text of that amendment, its text was cut here
            fail(left, "cut", f"a line at {anchor} reads as a second {LANGUAGE_NAMES[language]} heading of amendment {am.number} "
                              f"({line[:60]!r}); what follows it in this column was not read", anchor, left_language)
    for am in result:
        for part in am.parts:  # whatever let a name into the text: an amendment that is read holds none
            line = _name_left(part.text.split("\n"), labels) if part.role not in ("marker", "target") else ""
            if line:
                fail(am, "signature", f"a line of the {part.role} at {part.anchor} reads like a signature ({line[:60]!r}): it may sign the amendment", part.anchor, part.language)
        for language in ("fr", "nl"):
            if any(i.key == f"numbers-{am.number}-{language}" for i in am.problems):
                continue
            if language not in am.sponsors_printed:
                fail(am, "heading", f"no {LANGUAGE_NAMES[language]} heading found", "", language)
                for victim in beside.get(am.number, []):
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
