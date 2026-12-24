"""Parser for the integral report of a plenary sitting of the Belgian Chamber (HTML export of a Word document),
e.g. https://www.dekamer.be/doc/PCRI/html/55/ip304x.html.

The report prints every roll-call vote twice:

* in the body, at the moment of the vote: "(Stemming/vote 71)" followed by Ja/Oui, Nee/Non, Onthoudingen/Abstentions
  and Totaal/Total counts, then a sentence stating the result. When the house agrees that "the result of the previous
  vote also holds", the marker is repeated WITHOUT counts: one roll call then decides several questions.
* in the annex "DETAIL VAN DE NAAMSTEMMINGEN": "Vote nominatif - Naamstemming: 071", the three counts again, and the
  members' names ("Family Given", comma separated) under each choice.

Pure: bytes in, records out. The parser reads structure only; which question a vote decided is taken from the
paragraphs printed before the marker and is never guessed beyond that. Counts that do not agree with the number of
names raise ReportParseError (layout drift), because every later statement rests on them.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from lxml import html as lxml_html

PARSER_VERSION = "plenary-report-0.1"
DEFAULT_ENCODING = "windows-1252"

_WS = re.compile(r"\s+")
_ITEM_NO = re.compile(r"^(\d{1,3})\s+(.+)$", re.S)
_REF = re.compile(r"\((\d{3,4})/([0-9][0-9\-/, ]*)\)")
_VOTE_MARK = re.compile(r"^\(Stemming/vote (\d+)\)$")
_ANNEX_HEAD = re.compile(r"^Vote nominatif - Naamstemming: (\d+)$")
_SPEECH = re.compile(r"^(\d{1,3}\.\d{2})\s+(.{2,80}?)\s*(?:\(([^()]{1,40})\))?:\s")
_DATE_NL = re.compile(r"^(maandag|dinsdag|woensdag|donderdag|vrijdag|zaterdag|zondag) (\d{1,2}) (\w+) (\d{4})$", re.I)
_MONTHS_NL = {m: i for i, m in enumerate(
    "januari februari maart april mei juni juli augustus september oktober november december".split(), start=1)}
_CRIV = re.compile(r"CRIV (\d{1,3}) PLEN (\d{1,4})")
# The clerk prints the Dutch or the French label first, depending on the language of the chair at that moment.
_COUNT_LABELS = ({"Ja", "Oui"}, {"Nee", "Non"}, {"Onthoudingen", "Abstentions"}, {"Totaal", "Total"})
_ANNEX_SECTIONS = (("yes", "Oui", "Ja"), ("no", "Non", "Nee"), ("abstain", "Abstentions", "Onthoudingen"))
_CARRIED = ("vorige stemming", "vote précédent")


class ReportParseError(ValueError):
    """The page is not a plenary report this parser can read reliably."""


@dataclass
class Para:
    index: int  # position among the non-empty paragraphs of the report: the citable anchor
    tag: str  # p | h1 | h2
    language: str  # fr | nl | "" (from the paragraph style; headings and shared lines are "")
    text: str


@dataclass
class Item:
    number: str  # as printed, "70"
    start: int
    end: int  # exclusive
    headings: list[str] = field(default_factory=list)
    refs: list[str] = field(default_factory=list)  # as printed, "3719/1-2"


@dataclass
class BodyVote:
    index: int  # paragraph index of the "(Stemming/vote N)" marker
    number: int
    item: Item | None
    carried_over: bool
    yes: int | None = None
    no: int | None = None
    abstain: int | None = None
    total: int | None = None
    subject_fr: str = ""
    subject_nl: str = ""
    subject_index: int | None = None
    subject_from_heading: bool = False
    outcome_fr: str = ""
    outcome_nl: str = ""
    outcome_index: int | None = None
    refs: list[str] = field(default_factory=list)


@dataclass
class AnnexVote:
    index: int
    number: int
    counts: dict  # yes/no/abstain -> int
    names: dict  # yes/no/abstain -> [str]
    end: int  # exclusive paragraph index


@dataclass
class Speech:
    index: int
    ref: str  # "71.03"
    speaker: str
    party: str
    language: str


@dataclass
class ReportRec:
    legislature: int | None
    sitting_number: int | None
    held_on: date
    part_printed: str
    paras: list[Para]
    items: list[Item]
    body_votes: list[BodyVote]
    annex_votes: dict  # number -> AnnexVote
    speeches: list[Speech]


def _norm(text: str) -> str:
    return _WS.sub(" ", text.replace("\xa0", " ").replace("\xad", "")).strip()


def _language(cls: str) -> str:
    return "fr" if cls.endswith("FR") else "nl" if cls.endswith("NL") else ""


def _int(text: str, what: str) -> int:
    if not text.isdigit():
        raise ReportParseError(f"{what}: expected a number, found {text[:40]!r}")
    return int(text)


def parse_report(raw: bytes, *, encoding: str = DEFAULT_ENCODING) -> ReportRec:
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
    paras: list[Para] = []
    for el in body.iter("p", "h1", "h2"):
        t = _norm(el.text_content())
        if t:
            paras.append(Para(len(paras), el.tag, _language(el.get("class") or ""), t))
    if len(paras) < 10:
        raise ReportParseError("almost no text: not a plenary report (blocked page or layout changed?)")

    held_on, part = None, ""
    for i, p in enumerate(paras[:60]):
        m = _DATE_NL.match(p.text)
        if m:
            month = _MONTHS_NL.get(m.group(3).lower())
            if not month:
                raise ReportParseError(f"sitting date {p.text!r}: unknown month")
            try:
                held_on = date(int(m.group(4)), month, int(m.group(2)))
            except ValueError as exc:
                raise ReportParseError(f"sitting date {p.text!r} is not a valid date") from exc
            if i + 1 < len(paras) and len(paras[i + 1].text) <= 20 and paras[i + 1].text[0].isalpha():
                part = paras[i + 1].text
            break
    if held_on is None:
        raise ReportParseError("Dutch sitting date (e.g. 'Donderdag 2 mei 2024') not found at the top of the report")
    criv = {(int(m.group(1)), int(m.group(2))) for p in paras for m in _CRIV.finditer(p.text)}
    if len(criv) > 1:
        raise ReportParseError(f"report names several sittings: {sorted(criv)}")
    legislature, sitting_number = next(iter(criv)) if criv else (None, None)

    annex_start = next((p.index for p in paras if p.tag == "h1" and "NAAMSTEMMINGEN" in p.text.upper() and "DETAIL" in p.text.upper()), len(paras))

    # ---- agenda items: consecutive h2 headings (French and Dutch) sharing a number
    items: list[Item] = []
    for p in paras[:annex_start]:
        if p.tag == "h2":
            m = _ITEM_NO.match(p.text)
            number = m.group(1) if m else ""
            if items and items[-1].start + len(items[-1].headings) == p.index and items[-1].number == number:
                items[-1].headings.append(p.text)
            else:
                if items:
                    items[-1].end = p.index
                items.append(Item(number=number, start=p.index, end=annex_start, headings=[p.text]))
        elif p.tag == "h1" and items and items[-1].end == annex_start:
            items[-1].end = p.index
    for it in items:
        it.refs = [f"{a}/{b.strip()}" for h in it.headings for a, b in _REF.findall(h)]
        it.refs = list(dict.fromkeys(it.refs))

    def item_at(index: int) -> Item | None:
        for it in items:
            if it.start <= index < it.end:
                return it
        return None

    # ---- body votes
    body_votes: list[BodyVote] = []
    subject = {"fr": None, "nl": None}  # language -> Para
    for p in paras[:annex_start]:
        if p.tag == "h2":
            subject = {"fr": None, "nl": None}
            continue
        if p.language == "fr" and p.text.startswith("Vote sur "):
            subject["fr"] = p
            continue
        if p.language == "nl" and p.text.startswith("Stemming over "):
            subject["nl"] = p
            continue
        m = _VOTE_MARK.match(p.text)
        if not m:
            continue
        vote = BodyVote(index=p.index, number=int(m.group(1)), item=item_at(p.index), carried_over=False)
        nxt = paras[p.index + 1 : p.index + 13]
        labels = tuple({nxt[i].text, nxt[i + 2].text} for i in (0, 3, 6, 9)) if len(nxt) == 12 else ()
        if labels == _COUNT_LABELS:
            vote.yes, vote.no = _int(nxt[1].text, f"vote {vote.number} Ja"), _int(nxt[4].text, f"vote {vote.number} Nee")
            vote.abstain, vote.total = _int(nxt[7].text, f"vote {vote.number} Onthoudingen"), _int(nxt[10].text, f"vote {vote.number} Totaal")
            after = p.index + 13
        else:
            before = " ".join(q.text for q in paras[max(0, p.index - 3) : p.index])
            if not any(c in before for c in _CARRIED):
                raise ReportParseError(
                    f"vote marker {p.text} (paragraph {p.index}) has neither a count block nor a 'previous vote also holds' question before it"
                )
            vote.carried_over = True
            after = p.index + 1
        if subject["fr"] or subject["nl"]:
            vote.subject_fr = subject["fr"].text if subject["fr"] else ""
            vote.subject_nl = subject["nl"].text if subject["nl"] else ""
            vote.subject_index = min(s.index for s in subject.values() if s)
        elif vote.item is not None:
            heads = vote.item.headings
            vote.subject_fr, vote.subject_nl = heads[0], heads[-1] if len(heads) > 1 else ""
            vote.subject_index, vote.subject_from_heading = vote.item.start, True
        vote.refs = list(dict.fromkeys(f"{a}/{b.strip()}" for s in (vote.subject_fr, vote.subject_nl) for a, b in _REF.findall(s)))
        for q in paras[after : after + 2]:
            if q.tag != "p" or q.language not in ("fr", "nl") or _SPEECH.match(q.text) or q.text.startswith(("Vote sur ", "Stemming over ")):
                break
            if q.language == "fr" and not vote.outcome_fr:
                vote.outcome_fr = q.text
            elif q.language == "nl" and not vote.outcome_nl:
                vote.outcome_nl = q.text
            else:
                break
            vote.outcome_index = vote.outcome_index if vote.outcome_index is not None else q.index
        body_votes.append(vote)
        subject = {"fr": None, "nl": None}

    # ---- annex: names per vote
    annex_votes: dict[int, AnnexVote] = {}
    heads = [p for p in paras[annex_start:] if _ANNEX_HEAD.match(p.text)]
    for n, head in enumerate(heads):
        number = int(_ANNEX_HEAD.match(head.text).group(1))
        end = heads[n + 1].index if n + 1 < len(heads) else len(paras)
        chunk = paras[head.index + 1 : end]
        counts, names, pos = {}, {}, 0
        for key, label_fr, label_nl in _ANNEX_SECTIONS:
            if len(chunk) < pos + 3 or chunk[pos].text != label_fr or chunk[pos + 2].text != label_nl:
                raise ReportParseError(f"annex of vote {number}: expected '{label_fr} n {label_nl}' at paragraph {head.index + 1 + pos}")
            counts[key] = _int(chunk[pos + 1].text, f"annex of vote {number} {label_nl}")
            pos += 3
            listed: list[str] = []
            if pos < len(chunk) and chunk[pos].text not in {s[1] for s in _ANNEX_SECTIONS}:
                listed = [x.strip() for x in chunk[pos].text.split(",") if x.strip()]
                pos += 1
            if len(listed) != counts[key]:
                raise ReportParseError(f"annex of vote {number}: {label_nl} says {counts[key]} but {len(listed)} names are printed")
            if len(set(listed)) != len(listed):
                raise ReportParseError(f"annex of vote {number}: a name is printed twice under {label_nl}")
            names[key] = listed
        everyone = names["yes"] + names["no"] + names["abstain"]
        if len(set(everyone)) != len(everyone):
            raise ReportParseError(f"annex of vote {number}: a name appears under two choices")
        if pos != len(chunk):
            raise ReportParseError(f"annex of vote {number}: unexpected text after the names (paragraph {head.index + 1 + pos})")
        if number in annex_votes:
            raise ReportParseError(f"annex lists vote {number} twice")
        annex_votes[number] = AnnexVote(head.index, number, counts, names, end)

    speeches = []
    for p in paras[:annex_start]:
        m = _SPEECH.match(p.text) if p.tag == "p" else None
        if m:
            speeches.append(Speech(p.index, m.group(1), m.group(2).strip(), (m.group(3) or "").strip(), p.language))
    return ReportRec(legislature, sitting_number, held_on, part, paras, items, body_votes, annex_votes, speeches)
