"""Reader of every named vote of one integral report of a plenary sitting (HTML export of a Word document), for the
reports read in bulk. https://www.dekamer.be/doc/PCRI/html/56/ip080x.html is one.

A state machine over the markers the Chamber prints, because the reports of one legislature do not share one layout
(measured on 15 reports of legislature 56 and 2 of legislature 55, 2026-12-26):

* headings are `h1`/`h2` in the older files and paragraphs of class `Titre1NL`/`Titre2FR` in the newer ones, which
  also start with a table of contents (class `som…`) that repeats every heading;
* the list of names is headed "Vote nominatif - Naamstemming: 071" or "Naamstemming - Vote nominatif: 11", and each
  count is printed "Oui n Ja" or "Ja n Oui";
* a "(Stemming/vote n)" marker is followed by a block of counts (a vote was taken), by "Uitslag van de telling: n
  leden hebben JA geantwoord" (an electronic count: supporters are counted, no names are printed), or by nothing (the
  house agreed that the result of the previous vote also holds for a further question);
* a report can announce votes and print no list of names at all ("Dit verslag heeft geen bijlage").

Pure: bytes in, records out. Nothing is guessed. A vote whose names do not add up to the counts printed for it, whose
two printed counts differ, or whose names cannot be read is returned as not read, with the reason and without names.
Which dossier a vote is about is read from the document number the report prints in the question or, when no question
is printed, in the agenda heading; a kind (amendment, article, point, whole text, motion) only from the words of that
line. Notes printed after a vote ("(Mme X a voté comme son groupe.)") are returned as printed and never applied.

What stands near a vote and is not printed for it is not given to it (measured on the same 17 reports, 456 printed
questions and 38 notes; version 0.2):

* a question belongs to the marker that follows it only when nothing but the sentences of the voting itself stands
  between them. A question followed by other text was put to no numbered vote: it is noted, and a vote that then
  follows without a question of its own gets neither a document number nor a kind, not even the heading's;
* a note in brackets belongs to a vote only right after its result: within REMARK_WITHIN paragraphs after the counts
  and before the next numbered speech. One that stands elsewhere is noted for the sitting and attached to no vote;
* a bracket such as "(2024/2025)" or "(2019/1937)", with a number of more than three digits after the stroke, is not a
  document of a dossier (the documents of the 17 reports are numbered up to 46): it is noted and not stored.

Version 0.3 (fix item VOT-3, on the 158 reports of legislature 56): a marker or a heading is known by its two words in
either order, with the spaces the report puts or omits; the words of an electronic count state that form; the section
of electronic counts opens the annex even after "Dit verslag heeft geen bijlage."; a list of names stops at any line
shaped like a heading; a vote the report states annulled is returned with the status "annulled", no counts and no
names; and a question is carried over only where the question whether an earlier result holds stands before its
marker. This grammar is the reader's own: the second reading in crosscheck.votes is written apart and shares none of it.

Version 0.4 (fix item VOT-4, same reports): a problem marks the smallest unit it touches, a question
(Question.not_read), the names of a vote (Vote.names_not_printed) or the vote (Vote.not_read), and never refuses the
vote taken for a question carried over. "De vorige stemming" is the vote taken just before the marker; "een vorige
stemming" the vote the marker names, taken earlier in the sitting. The green-lights sentence gives the figure of a
count, and a count whose body prints no figure is read from the annex. A vote after which the report states that the
quorum was not reached has the status "no-quorum", the members who took part as its total when the report prints that
number, and its names as printed; so has an electronic count after which the report states it (s49).
An explanation of vote (a numbered speech or a member asking the floor, closed by the start of the vote) keeps the
question. What the report prints twice differently (counts at the vote and with the names, a total that is not the
sum, the members who took part and a total, the references of the Dutch and the French question) is kept with both
values, their source and place (Vote.conflicts), and nothing is corrected. A vote whose names the report does not
print (no annex, "for technical reasons", the file ends after a count) keeps its counts. "verslag nr. 519/1" without
brackets is a reference.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from lxml import html as lxml_html

from .report import _CRIV, _DATE_NL, _MONTHS_NL, DEFAULT_ENCODING, ReportParseError, _norm

READER_VERSION = "vote-reader-0.4"

# The grammar of the markers and headings (version 0.3, measured on the 158 reports of legislature 56: 2,142 markers
# "(Stemming/vote n)", 14 "(Vote/stemming n)", "(Stemming/vote 138 )", "(Stemming/vote1 )", 4 markers of an electronic
# count "(Elektronische telling/comptage électronique 1)"; annex headings of counts in both language orders, with a
# dash with or without spaces, and one "(geannuleerd/annulé)"). Each label is the two words of one kind of vote, in
# either order around "/" (markers) or a dash (headings), with any run of spaces, or none, between the parts.
_WORDS = {"vote": (r"stemming", r"vote"), "count": (r"elektronische\s*telling", r"comptage\s*[ée]lectronique"),
          "named": (r"naamstemming", r"vote\s*nominatif")}
_DASH = "[\\-\u2010-\u2015\u2212]"


def _either(words: tuple[str, str], joint: str) -> str:
    a, b = words
    return rf"(?:{a}\s*{joint}\s*{b}|{b}\s*{joint}\s*{a})"


# "(Stemming/vote 12)": the number after the words, or before them; one number, never both.
_MARK = re.compile(rf"^\(\s*(?:(?P<before>[0-9]{{1,4}})\s*)?(?:(?P<vote>{_either(_WORDS['vote'], '/')})|(?P<count>{_either(_WORDS['count'], '/')}))"
                   rf"\s*(?(before)|(?P<after>[0-9]{{1,4}}))\s*\)$", re.I)
# "Naamstemming - Vote nominatif: 43 (geannuleerd/annulé)", "Comptage électronique – Elektronische telling: 2".
_ANNEX_HEADING = re.compile(rf"^(?:(?P<named>{_either(_WORDS['named'], _DASH)})|(?P<count>{_either(_WORDS['count'], _DASH)}))"
                            rf"\s*:\s*(?P<number>[0-9]{{1,4}})\s*(?:\((?P<status>[^()]*)\))?$", re.I)
# Any paragraph that ends like a heading of the annex, ":" and a number with or without a bracket after it, closes the
# list of names above it: no printed name has that shape, and a heading this reader does not know is never a name.
_HEADING_SHAPE = re.compile(r":\s*[0-9]+\s*(?:\([^()]*\))?$")
# The status of an annulled vote after its heading, in one language or both, in either order: "(geannuleerd/annulé)".
_ANNULLED_STATUS = re.compile(r"^(?:geannuleerd(?:\s*/\s*annul[ée])?|annul[ée](?:\s*/\s*geannuleerd)?)$", re.I)
# The sentence of the body that states a vote annulled, in either language.
_ANNULLED_SAID = (re.compile(r"^\(\s*Stemming\s+nr\.?\s*([0-9]{1,4})\s+is\s+geannuleerd\s*\.?\s*\)$", re.I),
                  re.compile(r"^\(\s*Le\s+vote\s+n\s*[°o]\.?\s*([0-9]{1,4})\s+est\s+annul[ée]\s*\.?\s*\)$", re.I))
# The annex starts with the section of the lists of names, or, in a report that prints only electronic counts, with
# the section of those counts (whatever sentence before it says that the report has no annex).
_ANNEX_START = re.compile(r"D[ÉE]TAIL (?:VAN DE NAAMSTEMMINGEN|DES VOTES NOMINATIFS)|^(?:ELEKTRONISCHE\s+TELLING|COMPTAGE\s+[ÉE]LECTRONIQUE)$", re.I)
_QUESTION = re.compile(r"^(Stemming over|Vote sur) ", re.I)
_COUNT_NL = re.compile(r"^Uitslag van de telling: (\d+) leden hebben JA geantwoord\.?$", re.I)
_COUNT_FR = re.compile(r"^R[ée]sultat du comptage: (\d+) membres ont r[ée]pondu OUI\.?$", re.I)
# The question whether an earlier result also holds, of three kinds (census of the 158 reports of legislature 56: 540
# pairs, 155 and 8): the vote taken just before, "Mag de uitslag van de vorige stemming ook gelden voor deze stemming?
# (Ja)" / "... le résultat du vote précédent ..."; a vote named by its number, "Mag de uitslag van stemming 9 ..." /
# "... le résultat du vote 9 ..."; and an earlier vote, "Mag de uitslag van een vorige stemming ..." / "... le résultat
# d’un vote précédent ..." (s102), which the marker's number names.
_CARRIED = (re.compile(r"uitslag van (?:(?P<previous>de vorige stemming)|(?P<earlier>een vorige stemming)|stemming (?:nr\.? ?)?(?P<number>\d+))", re.I),
            re.compile(r"r[ée]sultat (?:(?P<previous>du vote pr[ée]c[ée]dent)|(?P<earlier>d['’]un vote pr[ée]c[ée]dent)|du vote (?:n[°o] ?)?(?P<number>\d+))", re.I))
# The result of an electronic count stated as the lights the chair sees (s48, s92; Dutch only in the reports).
_GREEN = re.compile(r"^Er branden (\d+) groene lichtjes; de andere lichtjes spelen geen rol\.", re.I)
# A vote whose quorum was not reached (s110, s155): the members who took part, in one paragraph per language.
_TOOK_PART = (re.compile(r"^(\d+) leden hebben deelgenomen aan de stemming\.\s*Het quorum is niet bereikt\.?$", re.I),
              re.compile(r"^(\d+) membres ont pris part au vote\.\s*Le quorum n['’]est (?:donc )?pas atteint\.?$", re.I))
# The same statement without the number who took part, right after the marker (s49, an electronic count: census of the
# 158 reports, the only one under a marker; s48 and s50 print "Het quorum is bereikt.", which is an ordinary result).
_NO_QUORUM = (re.compile(r"^Het quorum is niet bereikt\.?$", re.I), re.compile(r"^Le quorum n['’]est (?:donc )?pas atteint\.?$", re.I))
# Under the heading of a vote in the annex, instead of its names (s140).
_TECHNICAL = (re.compile(r"^Wegens technische redenen is het detail van de stemming niet beschikbaar\.?$", re.I),
              re.compile(r"^Pour des raisons techniques, le d[ée]tail du vote n['’]est pas disponible\.?$", re.I))
# A member asking the floor ("Mevrouw Bury vraagt het woord.", s97): with a numbered speech, what opens an explanation of vote.
_FLOOR = re.compile(r"(?:\bvraagt het woord|\bdemande la parole)\.?$", re.I)
# A vote that needs a majority in each language group prints its counts in three columns under this heading.
GROUP_COLUMNS = ("N", "Tot.", "F")
_SPEECH = re.compile(r"^\d{1,3}\.\d{2}\s+\S")
# A document of a dossier as the reports print it: "(853/8)", "(853/1-8)", "(1619/7+8)". An interpellation is printed
# "(nr. 62)" and an oral question "(56001259P)": neither has this shape, and neither is a dossier.
_REF = re.compile(r"\((\d{1,4})/(\d[\d\-+,/ ]{0,40})\)")
# The report of the committee for naturalisations, printed without brackets: "verslag nr. 519/1" / "rapport n° 519/1".
_REF_REPORT = re.compile(r"\b(?:verslag\s+nr\.?|rapport\s+n\s*[°o]\.?)\s*(\d{1,4})/(\d{1,4})\b", re.I)
DOCUMENT_DIGITS = 3  # a number after the stroke with more digits is a year or another act, not a document of the dossier
# A note in brackets about how a member voted, printed after the result.
_REMARK = re.compile(r"^\(.*\b(gestemd|stemde|stemmen|vot[ée]e?s?|voter|onthouden|abstenue?s?|vergist|tromp[ée]e?s?)\b.*\)$", re.I)
_START_OF_VOTE = ("Begin van de stemming", "Vraagt iemand het woord", "Quelqu'un demande-t-il la parole", "Quelqu’un demande-t-il la parole")
# The sentences of the voting itself, in either language first: with the question whether an earlier result also holds
# (_CARRIED) they are all that the reports print between a question and the marker of its vote.
_RITUAL = ("Begin van de stemming", "Début du vote", "Heeft iedereen gestemd", "Tout le monde a-t-il voté", "Einde van de stemming", "Fin du vote",
           "Uitslag van de stemming", "Résultat du vote")

CHOICES = ("yes", "no", "abstain")
_LABELS = {"yes": {"Ja", "Oui"}, "no": {"Nee", "Non"}, "abstain": {"Onthoudingen", "Abstentions"}, "total": {"Totaal", "Total"}}

# The kind of thing voted on, only where the printed line says it in so many words. Questions first, then headings.
_QUESTION_KINDS = (
    ("amendment", re.compile(r"^(Stemming over (?:het )?(?:sub)?amendement|Vote sur le (?:sous-)?amendement|Vote sur l['’]amendement)", re.I)),
    ("article", re.compile(r"^(Stemming over (?:het )?artikel|Vote sur l['’]article)", re.I)),
    ("point", re.compile(r"^(Stemming over (?:het )?punt|Vote sur le point)", re.I)),
)
_HEADING_KINDS = (
    ("whole", re.compile(r"^(Geheel van|Ensemble d)", re.I)),
    ("motion", re.compile(r"^(Moties?|Motions?)\b", re.I)),
)
KINDS = ("amendment", "article", "point", "whole", "motion")
_ITEM_NUMBER = re.compile(r"^\d{1,3}\s+")
NAME_MAX = 80
RESULT_WITHIN = 6  # the sentences that state the result stand within this many paragraphs after the marker or its counts
# A note in brackets about a member's vote stands within this many paragraphs after the marker or its counts: after the
# result in both languages and "Reden van onthouding?" in both, at most 4 paragraphs further in the reports measured.
REMARK_WITHIN = 8


@dataclass
class Para:
    index: int  # position among the non-empty paragraphs of the report, as in proceedings.report
    role: str  # section | item | toc | para
    language: str  # nl | fr | "" : from the class the report gives the paragraph, never from its words
    text: str
    anchor: str = ""  # name of the anchor the official file puts on a heading


@dataclass
class Reference:
    number: str  # dossier number as printed, "853"
    documents: str  # document numbers as printed, "1-8"
    printed: str  # "(853/1-8)"
    source: str  # question | heading


@dataclass
class Question:
    index: int  # paragraph of the "(Stemming/vote n)" marker
    carried_over: bool
    question_nl: str = ""
    question_fr: str = ""
    question_index: int | None = None
    heading: list = field(default_factory=list)  # [{"text", "language"}] the agenda heading as printed, line by line
    heading_index: int | None = None
    anchor: str = ""
    outcome_nl: str = ""
    outcome_fr: str = ""
    outcome_index: int | None = None
    kind: str = ""
    kind_evidence: str = ""
    references: list = field(default_factory=list)
    not_read: str = ""  # what of this question is not read and why (its carry-over, its document numbers); "" when all is

    def mark(self, reason: str) -> None:
        self.not_read = f"{self.not_read}; {reason}" if self.not_read else reason


@dataclass
class Vote:
    number: int
    form: str = "named"  # named | count
    yes: int | None = None  # as printed with the list of names
    no: int | None = None
    abstain: int | None = None
    body_yes: int | None = None  # as printed at the moment of the vote
    body_no: int | None = None
    body_abstain: int | None = None
    body_total: int | None = None
    body_index: int | None = None
    annex_index: int | None = None
    # Counts per language group, only where the report prints them (a vote that needs a majority in each group):
    # {"columns": ["N", "Tot.", "F"], "yes": [84, 138, 54], "no": [...], "abstain": [...], "total": [...]}
    group_totals: dict = field(default_factory=dict)
    names: dict = field(default_factory=lambda: {c: [] for c in CHOICES})
    questions: list = field(default_factory=list)
    remarks: list = field(default_factory=list)  # [{"index", "language", "text"}] as printed
    not_read: str = ""
    status: str = ""  # "annulled" when the report states it: then no counts and no names
    body_form: str = ""  # the form the body states (by the words of the marker, a block of counts or the sentence of a count); "" when it states none
    annulled_at: int | None = None  # the paragraph of the body that states it annulled
    took_part: int | None = None  # with the status "no-quorum": the members the report says took part
    names_not_printed: str = ""  # why the report prints no names for this vote, whose counts are read; "" when it does
    # What the report prints twice differently for this vote: [{unit, words, values: [{source, place, what, value}]}],
    # unit counts | total | took-part | references (with "questions": the paragraphs of the markers whose questions print
    # it; the same difference printed again in a question carried over is that conflict, not another). Nothing is corrected.
    conflicts: list = field(default_factory=list)

    def refuse(self, reason: str) -> None:
        self.not_read = self.not_read or reason

    def conflict(self, unit: str, words: str, *values: dict, question: int | None = None) -> None:
        if question is not None:
            same = next((c for c in self.conflicts if (c["unit"], c["words"]) == (unit, words)), None)
            if same is not None:
                same["questions"].append(question)
                return
        self.conflicts.append({"unit": unit, "words": words, "values": list(values), **({"questions": [question]} if question is not None else {})})


def _printed(source: str, index: int | None, what: str, value) -> dict:
    """One value as the report prints it, for Vote.conflicts: source as crosscheck.outcome.PRINTED_SOURCES names it."""
    return {"source": source, "place": f"paragraph {index}", "what": what, "value": value}


BODY, ANNEX, DUTCH, FRENCH = "body of the report", "annex of the report", "Dutch column", "French column"


@dataclass
class SittingVotes:
    held_on: date | None  # the Dutch date line of the report; None when the report prints none
    part_printed: str
    criv: list  # (legislature, sitting number) pairs the report names in "CRIV 56 PLEN 080"
    paragraphs: int
    markers: int  # "(Stemming/vote n)" markers met in the body
    votes: list
    notes: list = field(default_factory=list)  # what the reader met and could not place, in words


def marker(text: str) -> tuple[int, str] | None:
    """(number, form) of a vote marker of the body, form "count" when its words name an electronic count and "" when
    they do not; None for any other paragraph."""
    m = _MARK.match(text)
    if m is None:
        return None
    return int(m.group("before") or m.group("after")), "count" if m.group("count") else ""


def annex_heading(text: str) -> tuple[int, str, str] | None:
    """(number, form, status as printed in its brackets or "") of a heading of the annex; None for any other paragraph."""
    m = _ANNEX_HEADING.match(text)
    if m is None:
        return None
    return int(m.group("number")), "named" if m.group("named") else "count", (m.group("status") or "").strip()


def _annulled_status(printed: str) -> bool:
    """Whether the bracket after a heading says "annulled", in one language or both ("geannuleerd/annulé")."""
    return _ANNULLED_STATUS.match(printed.strip()) is not None


def _annulled_said(text: str) -> int | None:
    for pattern in _ANNULLED_SAID:
        m = pattern.match(text)
        if m:
            return int(m.group(1))
    return None


def _role(tag: str, cls: str) -> str:
    if cls.startswith("som"):
        return "toc"
    if tag == "h1" or cls.startswith("Titre1"):
        return "section"
    if tag == "h2" or cls.startswith("Titre2"):
        return "item"
    return "para"


def paragraphs(raw: bytes, encoding: str = DEFAULT_ENCODING) -> list[Para]:
    try:
        text = raw.decode(encoding)
    except (LookupError, UnicodeDecodeError) as exc:
        raise ReportParseError(f"cannot decode report as {encoding!r}: {exc}") from exc
    try:
        doc = lxml_html.document_fromstring(text)
    except Exception as exc:  # lxml raises several types for empty or broken input
        raise ReportParseError(f"cannot parse HTML: {exc}") from exc
    body = doc.find("body")
    if body is None:
        raise ReportParseError("no <body>: not a report page")
    # The Chamber's front end appends a script after </html> (see sources.archive): the HTML parser puts it inside the
    # last paragraph of the report, which is the last list of names.
    for element in list(body.iter("script", "style")):
        element.drop_tree()
    out: list[Para] = []
    for el in body.iter("p", "h1", "h2"):
        t = _norm(el.text_content())
        if not t:
            continue
        cls = el.get("class") or ""
        role = _role(el.tag, cls)
        anchor = ""
        if role == "item":
            named = el.xpath(".//a[@name]")
            anchor = (named[0].get("name") or "") if named else ""
            if not re.fullmatch(r"[A-Za-z0-9_.\-]{1,80}", anchor):
                anchor = ""
        out.append(Para(len(out), role, "nl" if cls.endswith("NL") else "fr" if cls.endswith("FR") else "", t, anchor))
    if len(out) < 10:
        raise ReportParseError("almost no text: not a plenary report (blocked page or layout changed?)")
    return out


def _references(lines: list[Para], source: str, notes: list[str]) -> list[Reference]:
    """The documents of dossiers these paragraphs print. A bracket of that shape with a number of more than
    DOCUMENT_DIGITS digits after the stroke is not one: it is noted once, where it is first printed."""
    found: dict = {}
    odd: dict = {}
    for line in lines:
        for m in [*_REF.finditer(line.text), *_REF_REPORT.finditer(line.text)]:
            ref = Reference(m.group(1).lstrip("0") or "0", m.group(2).strip(), m.group(0), source)
            if any(len(n) > DOCUMENT_DIGITS for n in re.findall(r"\d+", ref.documents)):
                odd.setdefault(ref.printed, line.index)
            else:
                found.setdefault((ref.number, ref.documents), ref)
    for printed, index in odd.items():
        note = (f"“{printed}” in the {'agenda heading' if source == 'heading' else source} at paragraph {index} has the shape of a document reference, "
                f"but a number of more than {DOCUMENT_DIGITS} digits after the stroke: not read as a document of a dossier")
        if note not in notes:
            notes.append(note)
    return list(found.values())


def _ritual(text: str) -> bool:
    return text.startswith(_RITUAL) or any(pattern.search(text) for pattern in _CARRIED)


def _kind(question: list[str], heading: list[str]) -> tuple[str, str]:
    for lines, table in ((question, _QUESTION_KINDS), (heading, _HEADING_KINDS)):
        for line in lines:
            line = _ITEM_NUMBER.sub("", line)
            for kind, pattern in table:
                m = pattern.match(line)
                if m:
                    return kind, m.group(1)
        if lines:  # a printed question decides alone: the heading above it names the whole item, not this vote
            return "", ""
    return "", ""


def _number(text: str) -> bool:
    return text.isascii() and text.isdigit() and len(text) <= 4


def _count_block(paras: list[Para], start: int) -> tuple[dict | None, int, str]:
    """The block "Ja n Oui / Nee n Non / Onthoudingen n Abstentions / Totaal n Total" from paragraph `start`:
    (counts or None, paragraphs used, problem). Either label may come first. Under the heading "N Tot. F" every line
    prints three numbers: the Dutch language group, everyone, the French language group. counts maps each of yes, no,
    abstain and total to the list of numbers printed on its line."""
    texts = [p.text for p in paras[start : start + 3]]
    width = 3 if tuple(texts) == GROUP_COLUMNS else 1
    pos, counts = start + (3 if width == 3 else 0), {}
    for key in ("yes", "no", "abstain", "total"):
        line = [p.text for p in paras[pos : pos + width + 2]]
        if len(line) < width + 2 or {line[0], line[-1]} != _LABELS[key]:
            if not counts and width == 1:
                return None, 0, ""
            return None, pos - start, f"the block of counts stops after {len(counts)} of its 4 lines"
        if not all(_number(x) for x in line[1:-1]):
            return None, pos - start, f"the block of counts prints {' '.join(line[1:-1])[:30]!r} where {width} number(s) are expected"
        counts[key] = [int(x) for x in line[1:-1]]
        pos += width + 2
    if width == 3 and any(row[0] + row[2] != row[1] for row in counts.values()):
        return None, pos - start, "the two language groups do not add up to the column “Tot.” in the block of counts"
    return counts, pos - start, ""


def _annex_block(vote: Vote, tokens: list[str], index: int, last: bool) -> None:
    """Read the three lists of names of one vote from the paragraphs printed under its heading in the annex (paragraph
    `index`; `last`: the report ends with this block)."""
    technical = 0
    while technical < len(tokens) and any(pattern.match(tokens[technical]) for pattern in _TECHNICAL):
        technical += 1
    if technical:
        # "Wegens technische redenen is het detail van de stemming niet beschikbaar.": the counts follow, and no name.
        tokens = tokens[technical:]
        if len(tokens) != 9:
            return vote.refuse("the annex states that the detail of this vote is not available and does not print its three counts after it")
    pos = 0
    for n, key in enumerate(CHOICES):
        three = tokens[pos : pos + 3]
        if len(three) < 3 or {three[0], three[2]} != _LABELS[key] or not (three[1].isascii() and three[1].isdigit()):
            return vote.refuse(f"the list of names does not print “{' / '.join(sorted(_LABELS[key]))}” with a number where it is expected")
        setattr(vote, key, int(three[1]))
        pos += 3
        following = _LABELS[CHOICES[n + 1]] if n + 1 < len(CHOICES) else set()
        names: list[str] = []
        while pos < len(tokens) and tokens[pos] not in following:
            names += [x.strip() for x in tokens[pos].split(",") if x.strip()]
            pos += 1
        vote.names[key] = names
    if technical:
        vote.names = {c: [] for c in CHOICES}
        vote.names_not_printed = (f"the annex states that the detail of this vote is not available for technical reasons (paragraph {index + 1}): "
                                  "it prints the counts without names")
        return
    if last and vote.abstain and not vote.names["abstain"] and len(tokens) == pos:
        # s145: the file ends right after "Onthoudingen 20 Abstentions": the names of the vote are not printed in full.
        vote.names = {c: [] for c in CHOICES}
        vote.names_not_printed = (f"the annex prints {vote.abstain} abstention(s) and no name under them, and the report ends there: "
                                  "the names of this vote are not printed in full")
        return
    for key in CHOICES:
        names, printed = vote.names[key], getattr(vote, key)
        bad = next((x for x in names if len(x) > NAME_MAX or any(ch.isdigit() for ch in x) or ":" in x or "(" in x), None)
        if bad is not None:
            return vote.refuse(f"a name under “{sorted(_LABELS[key])[0]}” cannot be read as a name: {bad[:60]!r}")
        if len(names) != printed:
            return vote.refuse(f"“{sorted(_LABELS[key])[0]}” is printed as {printed} and {len(names)} name(s) are printed under it")
        if len(set(names)) != len(names):
            return vote.refuse(f"a name is printed twice under “{sorted(_LABELS[key])[0]}”")
    everyone = [x for key in CHOICES for x in vote.names[key]]
    if len(set(everyone)) != len(everyone):
        vote.refuse("a name is printed under two answers")


def read_votes(raw: bytes, *, encoding: str = DEFAULT_ENCODING) -> SittingVotes:
    """Every vote the report numbers, in the order of their numbers. Raises ReportParseError when the bytes are not a
    report at all; everything else that cannot be read is a vote returned as not read, or a note."""
    paras = paragraphs(raw, encoding)
    held_on, part = None, ""
    for i, p in enumerate(paras):
        m = _DATE_NL.match(p.text) if p.role == "para" else None
        if m:
            month = _MONTHS_NL.get(m.group(3).lower())
            try:
                held_on = date(int(m.group(4)), month or 0, int(m.group(2)))
            except ValueError as exc:
                raise ReportParseError(f"sitting date {p.text!r} is not a valid date") from exc
            if i + 1 < len(paras) and len(paras[i + 1].text) <= 20 and paras[i + 1].text[0].isalpha():
                part = paras[i + 1].text
            break
    criv = sorted({(int(m.group(1)), int(m.group(2))) for p in paras for m in _CRIV.finditer(p.text)})
    annex_start = next((p.index for p in paras if p.role == "section" and _ANNEX_START.search(p.text)), len(paras))

    votes: dict[int, Vote] = {}
    notes: list[str] = []

    def vote_of(number: int) -> Vote:
        return votes.setdefault(number, Vote(number))

    # ---- the body: one question per marker
    heading: list[Para] = []
    heading_open = False  # the last paragraph was a heading: the next heading continues the same block
    question: dict = {}
    orphan: Para | None = None  # a printed question that other text followed before any marker: it was put to no numbered vote
    # An explanation of vote between a question and its marker (s72, s95, s97): the paragraph that opened it, and
    # whether the start of the vote has closed it. The question waits for its marker meanwhile.
    floor_at: int | None = None
    floor_closed = False
    last: Vote | None = None  # the vote whose result is being printed: notes in brackets belong to it
    last_question: Question | None = None
    taken: Vote | None = None  # the last vote that was taken: a marker without counts applies its result
    result_before = 0  # the result of a vote is looked for before this paragraph
    remarks_before = 0  # and a note in brackets about it before this one
    markers = 0
    i = 0
    while i < annex_start:
        p = paras[i]
        if p.role == "toc":
            i += 1
            continue
        if p.role in ("item", "section"):
            if p.role == "item":
                heading = heading + [p] if heading_open else [p]
                heading_open = True
            else:
                heading, heading_open = [], False
            question, orphan, last, last_question = {}, None, None, None
            floor_at, floor_closed = None, False
            i += 1
            continue
        heading_open = False
        m = marker(p.text)
        if m is None:
            whole = p.text.startswith("(") and p.text.endswith(")")
            void = _annulled_said(p.text) if whole else None
            if void is not None:
                # "(Stemming nr. 43 is geannuleerd.)": the report states that vote annulled. It is no remark about a vote.
                gone = vote_of(void)
                gone.status, gone.annulled_at = "annulled", gone.annulled_at if gone.annulled_at is not None else p.index
                i += 1
                continue
            if _QUESTION.match(p.text):
                language = p.language or ("nl" if p.text.lower().startswith("stemming") else "fr")
                if language in question:  # a second question in the same language before any vote: the first was not voted on by name
                    question = {}
                question[language] = p
                floor_at, floor_closed = None, False
                last, last_question = None, None
                i += 1
                continue
            if question:
                # Between a question and the marker of its vote the reports print the sentences of the voting, and at
                # most an explanation of vote: a numbered speech or a member asking the floor, closed by the start of
                # the vote. Anything else means the question was put to no numbered vote.
                if _ritual(p.text):
                    floor_closed = floor_at is not None
                elif floor_at is None and not floor_closed and (_SPEECH.match(p.text) or _FLOOR.search(p.text)):
                    floor_at = p.index
                elif floor_at is None or floor_closed:
                    orphan = min(question.values(), key=lambda x: x.index)
                    notes.append(f"the question printed at paragraph {orphan.index} is followed by other text (paragraph {p.index}) before any vote marker: "
                                 f"it is taken for the question of no vote: {orphan.text[:120]!r}")
                    question, floor_at, floor_closed = {}, None, False
            if p.text.startswith(_START_OF_VOTE) or _SPEECH.match(p.text):
                last, last_question = None, None
            elif whole and _REMARK.match(p.text):
                if last is not None and p.index < remarks_before:
                    last.remarks.append({"index": p.index, "language": p.language, "text": p.text})
                else:
                    notes.append(f"paragraph {p.index} prints a note in brackets that reads as a remark about a vote and does not stand right after a vote: "
                                 f"it is attached to no vote: {p.text[:200]!r}")
            elif last is not None:
                if (last_question is not None and not whole and "?" not in p.text and p.language in ("nl", "fr")
                        and not getattr(last_question, f"outcome_{p.language}") and p.index < result_before):
                    setattr(last_question, f"outcome_{p.language}", p.text)
                    last_question.outcome_index = p.index if last_question.outcome_index is None else last_question.outcome_index
                elif last_question is not None and not whole:
                    last_question = None  # the result is printed right after the vote or not at all
            i += 1
            continue

        markers += 1
        number, said = m
        vote = vote_of(number)
        q = Question(index=p.index, carried_over=False)
        if question and floor_at is not None and not floor_closed:
            # An explanation of vote that the start of the vote did not close: the question was put to no numbered vote.
            orphan = min(question.values(), key=lambda x: x.index)
            notes.append(f"the question printed at paragraph {orphan.index} is followed by other text (paragraph {floor_at}) before any vote marker: "
                         f"it is taken for the question of no vote: {orphan.text[:120]!r}")
            question = {}
        floor_at, floor_closed = None, False
        counts, used, problem = _count_block(paras, i + 1)
        told = []
        for x in paras[i + 1 : i + 3]:  # the result of an electronic count, in one or both languages, or as green lights
            hit = _COUNT_NL.match(x.text) or _COUNT_FR.match(x.text) or _GREEN.match(x.text)
            if hit is None:
                break
            told.append(hit)
        after = i + 1 + used + len(told)
        took = []  # (members who took part, paragraph) where the report states that the quorum was not reached
        for x in paras[after : after + 2]:
            hit = next((m2 for pattern in _TOOK_PART for m2 in [pattern.match(x.text)] if m2), None)
            if hit is None:
                break
            took.append((int(hit.group(1)), x))  # also the printed result of the vote: read below as its result
        lacking = []  # "Het quorum is niet bereikt." without the number who took part (s49): also read below as the result
        for x in paras[after : after + 2] if not took else []:
            if not any(pattern.match(x.text) for pattern in _NO_QUORUM):
                break
            lacking.append(x)
        twice = vote.body_index is not None and (counts is not None or told or took or lacking or said == "count")
        if said == "count":
            vote.form = vote.body_form = "count"  # the words of the marker name an electronic count
        if twice:
            vote.refuse(f"the number {number} is printed for two votes that were taken (paragraphs {vote.body_index} and {p.index})")
            taken = vote
        elif said == "count" and (counts is not None or problem):
            vote.refuse(f"the marker at paragraph {p.index} names an electronic count, and a block of counts of a vote by name follows it")
            taken = vote
        elif counts is not None:
            vote.body_form = vote.body_form or "named"
            everyone = 1 if len(counts["yes"]) == 3 else 0  # the column "Tot." when the block has three
            vote.body_yes, vote.body_no, vote.body_abstain, vote.body_total = (counts[key][everyone] for key in ("yes", "no", "abstain", "total"))
            vote.body_index = p.index
            if everyone:
                vote.group_totals = {"columns": list(GROUP_COLUMNS), **counts}
            taken = vote
        elif problem:
            vote.refuse(f"paragraph {p.index}: {problem}")
            taken = vote
        elif told:
            vote.form = vote.body_form = "count"
            if len({int(t.group(1)) for t in told}) != 1:
                vote.refuse(f"paragraph {p.index}: the Dutch and the French sentence print different results of the count")
            else:
                vote.body_yes, vote.body_index = int(told[0].group(1)), p.index
            green = next((hit for hit in told if hit.re is _GREEN and hit.string[hit.end():].strip()), None)
            if green is not None:  # "Er branden 53 groene lichtjes; ... Dat betekent dat 53 leden de urgentie steunen.": its own result
                q.outcome_nl, q.outcome_index = green.string, paras[i + 1 + told.index(green)].index
            taken = vote
        elif said == "count" or took or lacking:
            # A count whose body prints no figure ("Het quorum is (niet) bereikt.", s49, s50): its figure is the annex's.
            # A vote by name whose body prints only who took part (s110): its counts are the annex's.
            vote.body_index = p.index
            taken = vote
        else:
            asked_before = [m2 for x in paras[max(0, i - 3) : i] for pattern in _CARRIED for m2 in [pattern.search(x.text)] if m2]
            kinds = {int(m2.group("number")) if m2.group("number") else "previous" if m2.group("previous") else "earlier" for m2 in asked_before}
            if not asked_before:
                why = f"the marker at paragraph {p.index} has neither a block of counts nor the question whether the result of an earlier vote also holds before it"
                if vote.body_index is None:
                    vote.refuse(why)  # nothing printed in the body gives this vote a result
                else:
                    q.mark(f"{why}: how this question was decided is not stated")
            elif len(kinds) > 1:
                q.mark(f"the Dutch and the French question before the marker at paragraph {p.index} ask about different earlier votes: which result was applied is not stated")
            else:
                kind = kinds.pop()
                if isinstance(kind, int) and kind != number:
                    q.mark(f"the question before the marker at paragraph {p.index} names vote {kind}, the marker vote {number}: which result was applied is not stated")
                elif vote.body_index is None:
                    q.mark(f"the marker at paragraph {p.index} applies the result of an earlier vote, but vote {number} was not taken before it")
                elif kind == "previous" and (taken is None or taken.number != number):
                    q.mark(f"the marker at paragraph {p.index} applies the result of the previous vote, but vote {number} is not the vote taken just before it")
            # Carried over only where the report asks whether an earlier result holds.
            q.carried_over = bool(asked_before)
        if lacking and not vote.not_read:
            # "Het quorum is niet bereikt." alone: no result, never a rejection; who took part is not stated.
            vote.status = "no-quorum"
        if took and not vote.not_read:
            # "65 leden hebben deelgenomen aan de stemming. Het quorum is niet bereikt.": no result, never a rejection.
            vote.status, vote.took_part = "no-quorum", took[0][0]
            figures = {n for n, _ in took}
            if len(figures) > 1:
                by = {x.language: (n, x.index) for n, x in took}
                vote.conflict("took-part", f"the Dutch sentence prints {by.get('nl', ('?',))[0]} members who took part, the French {by.get('fr', ('?',))[0]}",
                              *(_printed(DUTCH if lang == "nl" else FRENCH, index, "members who took part", {"took_part": n}) for lang, (n, index) in sorted(by.items())))
            if vote.body_total is None:
                vote.body_total = vote.took_part
            elif vote.body_total != vote.took_part:
                vote.conflict("took-part", f"the block of counts prints a total of {vote.body_total}; the report says {vote.took_part} members took part",
                              _printed(BODY, p.index, "total printed with the counts", {"total": vote.body_total}),
                              _printed(BODY, took[0][1].index, "members who took part", {"took_part": vote.took_part}))
        q.question_nl = question["nl"].text if "nl" in question else ""
        q.question_fr = question["fr"].text if "fr" in question else ""
        q.question_index = min(x.index for x in question.values()) if question else None
        q.heading = [{"text": h.text, "language": h.language} for h in heading]
        q.heading_index = heading[0].index if heading else None
        q.anchor = next((h.anchor for h in heading if h.anchor), "")
        asked = [x for x in (q.question_nl, q.question_fr) if x]
        if orphan is not None and not asked:
            # A question was printed under this heading and put to no vote; this vote prints none. Whether the heading
            # names what this vote is about is then not stated: nothing is read from it.
            notes.append(f"vote {number} (marker at paragraph {p.index}) follows the question at paragraph {orphan.index}, which was put to no vote, and "
                         "prints no question of its own: no document number and no kind are read for it from the agenda heading")
        else:
            q.kind, q.kind_evidence = _kind(asked, [h.text for h in heading])
            own = {language: _references([line], "question", []) for language, line in question.items()}
            if len(own) == 2 and all(own.values()) and {(r.number, r.documents) for r in own["nl"]} != {(r.number, r.documents) for r in own["fr"]}:
                # s146 v26: "(1696/5)" in the Dutch question, "(1695/5)" in the French: no document number is read.
                printed = {language: "; ".join(r.printed for r in refs) for language, refs in own.items()}
                q.mark(f"the Dutch question prints {printed['nl']} and the French question {printed['fr']}: no document number is read for it")
                vote.conflict("references", f"the Dutch question prints {printed['nl']}, the French {printed['fr']}",
                              _printed(DUTCH, question["nl"].index, "references printed in the question", printed["nl"]),
                              _printed(FRENCH, question["fr"].index, "references printed in the question", printed["fr"]), question=p.index)
            else:
                q.references = _references(list(question.values()), "question", notes) or ([] if asked else _references(heading, "heading", notes))
        result_before, remarks_before = after + RESULT_WITHIN, after + REMARK_WITHIN
        vote.questions.append(q)
        last, last_question, question, orphan = vote, q, {}, None
        i = after

    # ---- the annex: one block per vote
    # (number or None for a heading this reader does not know, form, status as printed, paragraph of the heading, paragraphs under it)
    blocks: list[tuple[int | None, str, str, int, list[str]]] = []
    for p in paras[annex_start:]:
        if p.role in ("section", "toc"):
            continue
        found = annex_heading(p.text)
        if found is not None:
            blocks.append((*found, p.index, []))
        elif _HEADING_SHAPE.search(p.text):
            blocks.append((None, "", "", p.index, []))
            notes.append(f"paragraph {p.index} of the annex has the shape of the heading of a vote and is not one this reader knows: it and what follows it "
                         f"up to the next heading were not read: {p.text[:80]!r}")
        elif blocks:
            blocks[-1][4].append(p.text)
        else:
            notes.append(f"paragraph {p.index} of the annex stands before the first vote and was not read: {p.text[:80]!r}")
    seen: set[int] = set()
    for k, (number, form, status, index, tokens) in enumerate(blocks):
        if number is None:
            continue
        known = number in votes
        vote = vote_of(number)
        if number in seen:
            vote.refuse(f"the annex lists vote {number} twice")
            continue
        seen.add(number)
        vote.annex_index = index
        if status and _annulled_status(status):
            # The annex heads the vote "(geannuleerd/annulé)": whatever it prints under the heading is no result.
            vote.status = "annulled"
            if vote.body_form not in ("", form):
                vote.refuse("the body and the annex disagree on whether this is a vote by name or an electronic count")
            vote.form = form
            continue
        if status:
            vote.refuse(f"the annex prints “({status})” after the heading of this vote: a status this reader does not know")
            continue
        if vote.status == "annulled":
            vote.refuse(f"the body states this vote annulled (paragraph {vote.annulled_at}), and the annex heads it as a vote without that status")
            continue
        if not known:
            vote.form = form
            vote.refuse("the annex lists this vote, but no marker of it stands in the body of the report: what it was about is not stated")
        if vote.body_form and form != vote.body_form:
            vote.refuse("the body and the annex disagree on whether this is a vote by name or an electronic count")
            continue
        vote.form = form  # the body states the same form, or none (a marker refused for printing no figure): the annex says it
        if form == "count":
            if len(tokens) == 3 and {tokens[0], tokens[2]} == _LABELS["yes"] and tokens[1].isascii() and tokens[1].isdigit():
                vote.yes = int(tokens[1])
            else:
                vote.refuse("the annex does not print the electronic count as one line “Ja n Oui”")
        else:
            _annex_block(vote, tokens, index, last=k == len(blocks) - 1)

    for vote in votes.values():
        if vote.status == "annulled":
            marked = [q.index for q in vote.questions]
            if marked:
                vote.refuse(f"the report states this vote annulled and the body marks it at paragraph {marked[0]} as a vote taken: which holds is not stated")
            else:
                vote.body_index = vote.annulled_at  # where the body says so, when it does
            vote.yes = vote.no = vote.abstain = None  # an annulled vote has no result
            vote.names = {c: [] for c in CHOICES}  # and no ballot, whatever names are printed under its heading
            continue
        body = {"yes": vote.body_yes, "no": vote.body_no, "abstain": vote.body_abstain}
        annex = {"yes": vote.yes, "no": vote.no, "abstain": vote.abstain}
        if vote.not_read:
            pass
        elif vote.annex_index is None and annex_start < len(paras):
            vote.refuse("the annex prints no line for this electronic count" if vote.form == "count" else "the annex prints no list of names for this vote")
        elif vote.form == "count":
            if vote.annex_index is None and vote.body_yes is None:
                vote.refuse("the report has no annex and prints no figure of this electronic count")
            elif vote.annex_index is not None and vote.body_yes is not None and vote.body_yes != vote.yes:
                vote.conflict("counts", f"the body prints {vote.body_yes} members in favour, the annex {vote.yes}",
                              _printed(BODY, vote.body_index, "figure of the count at the vote", {"yes": vote.body_yes}),
                              _printed(ANNEX, vote.annex_index, "figure of the count in the annex", {"yes": vote.yes}))
        elif vote.body_yes is None and vote.status != "no-quorum":
            vote.refuse("no block of counts of this vote is printed in the body: it has no result there")
        else:
            if vote.annex_index is None:
                # s81: "Dit verslag heeft geen bijlage.": the counts at the vote are all the report prints.
                vote.names_not_printed = "the report has no annex of names (“Detail van de naamstemmingen”): it prints this vote once, without names"
            elif vote.body_yes is not None and body != annex:
                vote.conflict("counts", f"the body prints {vote.body_yes}/{vote.body_no}/{vote.body_abstain}, the annex {vote.yes}/{vote.no}/{vote.abstain}",
                              _printed(BODY, vote.body_index, "counts printed at the vote", body), _printed(ANNEX, vote.annex_index, "counts printed with the list of names", annex))
            elif vote.body_yes is None and vote.took_part is not None and None not in annex.values() and vote.took_part != sum(annex.values()):
                vote.conflict("took-part", f"the body says {vote.took_part} members took part; the annex counts add up to {sum(annex.values())}",
                              _printed(BODY, vote.body_index, "members who took part", {"took_part": vote.took_part}),
                              _printed(ANNEX, vote.annex_index, "yes, no and abstentions printed with the list of names", {"total": sum(annex.values())}))
            if vote.body_yes is not None and vote.body_total is not None and vote.body_total != sum(body.values()):
                vote.conflict("total", f"printed total {vote.body_total}; the counts add up to {sum(body.values())}",
                              _printed(BODY, vote.body_index, "total printed", {"total": vote.body_total}),
                              _printed(BODY, vote.body_index, "yes, no and abstentions printed", body))
        if vote.not_read:
            vote.names = {c: [] for c in CHOICES}  # no ballot of a vote that was not read
    return SittingVotes(held_on, part, criv, len(paras), markers, [votes[n] for n in sorted(votes)], notes)
