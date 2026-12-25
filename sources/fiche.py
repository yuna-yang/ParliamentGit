"""Parser for the Belgian Chamber dossier fiche (Dutch layout), e.g. https://www.dekamer.be/flwb/html/55/N/55K3719.html.

Pure: bytes in, dataclasses out. No Django, no network. Every value is kept as printed; absent optional values are
None or empty. Anything that makes the page unusable (no dossier code, no title, no documents, a malformed date, a page
cut off before its end) raises FicheParseError naming what is wrong. A row that prints a value the parser does not
understand is kept, never dropped: under its printed label in `extra`, and when it has no label, as a note of the
document it stands under or in `extra` under the stage it closes.

The status is the header row with an empty label; some pages have none. On those the Chamber prints the submission-date
row with an empty label as well (208 of the 1,961 pages of legislature 56 read on 2026-12-24, e.g. 56K0001: mostly
reports and lists). Such a date is never a status. It is taken as the submission date only when the page confirms it:
it must equal the filing date printed, with its label, for the dossier's own main document. The page still does not
print that label, so `extra` records it under UNLABELLED_SUBMISSION and the site says so beside the date.

Rows without a label elsewhere (counted on the same 1,961 pages): the row that closes each stage of the procedure holds
a remark on 79 of 1,629 stages (e.g. "VOOR ADVIES/POUR AVIS", "ART. 1-64"), and one document block prints its
filing-date row without the label (56K0229, a Senate document). Nothing on the page confirms what that last date is,
so it is not a filing date: it is kept as a printed line of the document.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from html import escape
from urllib.parse import urljoin

from lxml import html as lxml_html

PARSER_VERSION = "fiche-nl-0.6"
DEFAULT_ENCODING = "iso-8859-1"  # dekamer.be serves this without a charset header (observed 2026-12-24)
END_MARKER = "Chronologisch overzicht"  # last link of every fiche seen; its absence means a truncated page
# Keys of `extra` chosen here, for what the page prints without a label (every other key is a printed label).
UNLABELLED_SUBMISSION = "submission date printed without a label"  # value: the date as printed
NO_LABEL = "(no label)"  # "<stage number>. <stage name> / (no label)": the remark in the row that closes a stage


class FicheParseError(ValueError):
    """The page does not look like a complete Chamber dossier fiche we can read."""


@dataclass
class AuthorRec:
    printed: str  # the whole entry as printed
    name_raw: str
    party_raw: str = ""
    role_raw: str = ""
    member_key: str = ""


@dataclass
class DocRec:
    body: str  # "K" (Chamber) or "S" (Senate)
    number: str  # as printed, "001"
    code_raw: str  # full printed code, "55K3719001" / "55S0481001"
    is_main: bool = False
    type_label: str = ""
    filed_on: date | None = None
    distributed_on: date | None = None
    size_kb: int | None = None
    pdf_url: str = ""
    notes: list[str] = field(default_factory=list)
    extra: dict = field(default_factory=dict)
    authors: list[AuthorRec] = field(default_factory=list)


@dataclass
class StageEvent:
    stage_no: str  # "1"
    stage_label: str  # "COMMISSIE KAMER"
    organ: str  # "GRONDWET EN INSTITUTIONELE VERNIEUWING (OPENBAAR)"
    on: date
    label: str  # "IN BESPREKING"


@dataclass
class FicheRec:
    legislature: int
    chamber: str
    number: str
    title: str
    submitted_on: date | None = None
    chamber_vote_on: date | None = None
    senate_vote_on: date | None = None
    law_dated_on: date | None = None
    gazette_published_on: date | None = None
    gazette_number: str = ""
    status_labels: list[str] = field(default_factory=list)
    extra: dict = field(default_factory=dict)
    documents: list[DocRec] = field(default_factory=list)
    events: list[StageEvent] = field(default_factory=list)


_DATE_RE = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")
_DATE_PREFIX_RE = re.compile(r"^(\d{2}/\d{2}/\d{4})\b\s*(.*)$", re.S)
_CODE_RE = re.compile(r"(\d{1,3})\s*([A-Z])\s*(\d{1,5})")
_FULL_CODE_RE = re.compile(r"\b(\d{1,3})([KS])(\d{4})(\d{3})\b")
_SIZE_RE = re.compile(r"(\d+)\s*Kb", re.I)
_PDF_RE = re.compile(r"(\d{1,3})K(\d{4})(\d{3})\.pdf$", re.I)
_ROLE_RE = re.compile(r"\(([^()]{2,30})\)\s*$")
_MEMBER_RE = re.compile(r"[?&]key=([0-9A-Za-z_]{1,20})(?=[&#]|$)", re.ASCII)  # the whole value, or no key at all
_STAGE_RE = re.compile(r"^(\d+)\.\s*(.+)$")

_HEADER_DATES = {
    "Indieningsdatum": "submitted_on",
    "Stemming Kamer": "chamber_vote_on",
    "Stemming Senaat": "senate_vote_on",
    "Datum wet": "law_dated_on",
    "Staatsblad datum": "gazette_published_on",
}


def detect_encoding(raw: bytes, header_charset: str | None = None) -> str:
    """Charset from the HTTP header, else a <meta> in the first 2 KB, else the site default."""
    if header_charset:
        return header_charset
    m = re.search(rb"charset=([A-Za-z0-9_\-]+)", raw[:2048])
    return m.group(1).decode("ascii") if m else DEFAULT_ENCODING


def _norm(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\xa0", " ").replace("\u2003", " ")).strip()


def _parse_date(text: str, what: str) -> date | None:
    t = _norm(text)
    if not t:
        return None
    m = _DATE_RE.match(t)
    if not m:
        raise FicheParseError(f"{what}: {t!r} is not a dd/mm/yyyy date")
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError as exc:
        raise FicheParseError(f"{what}: {t!r} is not a valid date") from exc


def _fragments(cell) -> list:
    """Split a table cell on <br> into small element trees (one per printed line)."""
    inner = escape(cell.text or "") + "".join(lxml_html.tostring(ch, encoding="unicode") for ch in cell)
    return [lxml_html.fragment_fromstring(f"<div>{chunk}</div>") for chunk in re.split(r"</?br\s*/?>", inner, flags=re.I)]


def _lines(cell) -> list[str]:
    return [t for t in (_norm(f.text_content()) for f in _fragments(cell)) if t]


def _parse_authors(cell) -> list[AuthorRec]:
    authors: list[AuthorRec] = []
    for frag in _fragments(cell):
        raw_text = frag.text_content().replace("\xa0", " ")
        printed = _norm(raw_text)
        if not printed:
            continue
        link = frag.find(".//a")
        member_key = ""
        if link is not None:
            m = _MEMBER_RE.search(link.get("href", "").strip())
            member_key = m.group(1) if m else ""
        role = ""
        rm = _ROLE_RE.search(printed)
        if rm:
            role = rm.group(1).strip()
            raw_text = raw_text[: raw_text.rfind("(")]
        if link is not None:
            name = _norm(link.text_content())
            party = _norm(raw_text).replace(name, "", 1).strip()
        elif "\u2003" in raw_text:
            parts = [_norm(p) for p in raw_text.split("\u2003") if _norm(p)]
            name = parts[0] if parts else ""
            party = parts[1] if len(parts) > 1 else ""
        else:
            # No profile link and no separator: name and party cannot be told apart. Keep the entry whole.
            name, party = _norm(raw_text), ""
        if not name:
            raise FicheParseError(f"author entry without a name: {printed!r}")
        authors.append(AuthorRec(printed=printed, name_raw=name, party_raw=party, role_raw=role, member_key=member_key))
    return authors


def _absolute(href: str, base_url: str) -> str:
    url = urljoin(base_url, href.strip())
    return "https://" + url[len("http://") :] if url.startswith("http://") else url


def _put(extra: dict, label: str, value: str) -> None:
    """Keep every printed value; a repeated label is joined, never overwritten."""
    if value:
        extra[label] = f"{extra[label]} | {value}" if label in extra else value


def parse_fiche(raw: bytes, *, base_url: str, encoding: str = DEFAULT_ENCODING) -> FicheRec:
    try:
        text = raw.decode(encoding)
    except (LookupError, UnicodeDecodeError) as exc:
        raise FicheParseError(f"cannot decode page as {encoding!r}: {exc}") from exc
    try:
        doc = lxml_html.document_fromstring(text)
    except Exception as exc:  # lxml raises several types for empty/invalid input
        raise FicheParseError(f"cannot parse HTML: {exc}") from exc

    story = doc.xpath("//div[@id='Story']")
    if not story:
        raise FicheParseError("no <div id='Story'> container: not a Chamber dossier fiche (layout changed?)")
    story = story[0]
    if END_MARKER not in text:
        raise FicheParseError(f"page ends before the {END_MARKER!r} link: truncated download or layout change")

    h3 = story.xpath(".//h3")
    code = _CODE_RE.search(_norm(h3[0].text_content())) if h3 else None
    if not code:
        raise FicheParseError("dossier code (e.g. 55K3719) not found in the page heading")
    h4 = story.xpath(".//h4")
    title = _norm(h4[0].text_content()) if h4 else ""
    if not title:
        raise FicheParseError("dossier title not found in the page")

    rec = FicheRec(
        legislature=int(code.group(1)), chamber=code.group(2), number=code.group(3).lstrip("0") or "0", title=title
    )
    own_code = f"{rec.legislature}{rec.chamber}{rec.number.zfill(4)}"

    mode = "header"  # header -> main_doc <-> sub / linked -> stage
    main: DocRec | None = None
    sub: DocRec | None = None
    stage: tuple[str, str, str] | None = None
    seen: set[str] = set()
    unlabelled_date: str = ""  # a header date printed with an empty label, as printed

    def add_doc(d: DocRec) -> None:
        if d.code_raw in seen:
            raise FicheParseError(f"document {d.code_raw} is listed twice")
        seen.add(d.code_raw)
        rec.documents.append(d)

    for tr in story.iter("tr"):
        tds = tr.xpath("./td")
        if not tds:
            continue
        c0 = tds[0]
        cls0 = c0.get("class", "")
        label = _norm(c0.text_content())
        value = tds[1] if len(tds) > 1 else None
        vtext = _norm(value.text_content()) if value is not None else ""

        # ---- nested sub-document table (classes td0xs / td0xs1) ----
        if cls0.startswith("td0xs"):
            if mode != "sub" or main is None:
                raise FicheParseError(f"sub-document row outside a 'Subdocumenten' block: {label!r}")
            if re.match(r"^\d{3}\b", label):  # a new sub-document starts, with or without a PDF link
                number = label[:3]
                link = c0.xpath(".//a[@href]")
                href = link[-1].get("href", "") if link else ""
                if main.body == "K":
                    pm = _PDF_RE.search(href)
                    if href and not pm:
                        raise FicheParseError(f"sub-document link {href!r} does not look like a Chamber PDF")
                    if pm and (f"{int(pm.group(1))}K{pm.group(2)}" != own_code or pm.group(3) != number):
                        raise FicheParseError(f"document link {href!r} does not belong to {own_code}/{number}")
                sub = DocRec(
                    body=main.body,
                    number=number,
                    code_raw=main.code_raw[:-3] + number,
                    pdf_url=_absolute(href, base_url) if href else "",
                )
                sm = _SIZE_RE.search(label)
                sub.size_kb = int(sm.group(1)) if sm else None
                dm = _DATE_PREFIX_RE.match(vtext)
                if dm:
                    sub.filed_on = _parse_date(dm.group(1), f"document {sub.code_raw} date")
                    sub.type_label = dm.group(2).strip()
                else:
                    sub.type_label = vtext
                add_doc(sub)
            elif not label and not vtext:
                continue  # spacer row
            elif sub is None:
                raise FicheParseError(f"sub-document detail row before any sub-document: {label!r} {vtext!r}")
            elif label == "Datum ronddeling":
                sub.distributed_on = _parse_date(vtext, f"document {sub.code_raw} distribution date")
            elif value is not None and (label.startswith("Auteur") or (not label and value.xpath(".//img"))):
                sub.authors.extend(_parse_authors(value))
            elif not label:
                sub.notes.append(vtext)
            else:
                _put(sub.extra, label, vtext)
            continue

        # ---- a main document row ("Document Kamer" / "Document Senaat") ----
        if label.startswith("Document") and c0.xpath(".//b") and label != "Document type":
            body = "S" if "Senaat" in label else "K" if "Kamer" in label else ""
            if not body or value is None:
                raise FicheParseError(f"unrecognised document row {label!r}")
            cm = _FULL_CODE_RE.search(vtext)
            if not cm or cm.group(2) != body:
                raise FicheParseError(f"{label!r} row without a printed document code: {vtext[:80]!r}")
            link = value.xpath(".//a[@href]")
            href = link[-1].get("href", "") if link else ""
            if body == "K" and f"{int(cm.group(1))}K{cm.group(3)}" != own_code:
                raise FicheParseError(f"main document {cm.group(0)} is not a document of {own_code}")
            unavailable = not href and "niet beschikbaar" in vtext  # printed for a document the Chamber has not put online (seen on 56K0004)
            if body == "K" and not unavailable:
                pm = _PDF_RE.search(href)
                if not pm or f"{int(pm.group(1))}K{pm.group(2)}" != own_code:
                    raise FicheParseError(f"main document link {href!r} is not a PDF of {own_code}")
            main = DocRec(
                body=body, number=cm.group(4), code_raw=cm.group(0), is_main=True,
                pdf_url=_absolute(href, base_url) if href else "",
            )
            if unavailable:
                main.notes.append("(niet beschikbaar)")
            sub = None
            lines = _lines(value)
            sm = _SIZE_RE.search(" ".join(lines))
            main.size_kb = int(sm.group(1)) if sm else None
            for line in lines[1:]:  # line 0 is the link + size; then the type label; then the session line
                if line.startswith("Zittingsperiode"):
                    main.extra["session"] = line
                elif not main.type_label:
                    main.type_label = line
                else:
                    main.notes.append(line)
            add_doc(main)
            mode = "main_doc"
            continue

        if mode == "header":
            if label in _HEADER_DATES and value is not None:
                setattr(rec, _HEADER_DATES[label], _parse_date(vtext, label))
            elif label == "Staatsblad nr.":
                rec.gazette_number = vtext
            elif label == "" and value is not None:
                if value.xpath(".//a"):  # the "Volledige Fiche" link row is navigation, not a status
                    pass
                elif _DATE_RE.match(vtext):  # the submission-date row of a page without a status; checked after the documents
                    if unlabelled_date:
                        raise FicheParseError(f"the header prints two dates without a label: {unlabelled_date} and {vtext}")
                    unlabelled_date = vtext
                else:
                    for line in _lines(value):
                        if any(ch.isdigit() for ch in line) or not any(ch.isalpha() for ch in line):
                            raise FicheParseError(f"the status row prints {line!r}, which is not a status label (layout changed?)")
                        rec.status_labels.append(line)
            elif value is not None and label:
                _put(rec.extra, label, " | ".join(_lines(value)))
            continue

        if label.startswith("Subdocumenten"):
            mode, sub = "sub", None
            continue
        if label.startswith("Gekoppeld"):
            links = [
                {"code": _norm(a.text_content()), "url": _absolute(a.get("href", ""), base_url)}
                for a in (value.xpath(".//a[@href]") if value is not None else [])
                if _norm(a.text_content())
            ]
            rec.extra.setdefault("linked_documents", []).extend(links)
            continue
        sm = _STAGE_RE.match(label)
        if sm and c0.xpath(".//b"):
            stage = (sm.group(1), sm.group(2).strip(), vtext)
            mode = "stage"
            continue

        if mode == "stage":
            if label == "Kalender" and value is not None and stage is not None:
                for line in _lines(value):
                    dm = _DATE_PREFIX_RE.match(line)
                    if not dm:
                        raise FicheParseError(f"calendar line without a date in stage {stage[0]}: {line!r}")
                    rec.events.append(StageEvent(stage[0], stage[1], stage[2], _parse_date(dm.group(1), "calendar"), dm.group(2).strip()))
            elif label and vtext:
                key = f"{stage[0]}. {stage[1]} / {label}" if stage and label in ("Rapporteur", "Verslag", "Incident") else label
                _put(rec.extra, key, " | ".join(_lines(value)))
            elif vtext and stage is not None:  # the row that closes a stage: usually empty, sometimes a remark on that stage
                _put(rec.extra, f"{stage[0]}. {stage[1]} / {NO_LABEL}", " | ".join(_lines(value)))
            continue

        if mode in ("main_doc", "sub") and main is not None and value is not None:
            if not label:
                # Kept as printed lines of the document, as for a sub-document. A date here is not taken for the
                # filing date: unlike the header date, no labelled row of the page says the same.
                main.notes.extend(_lines(value))
            elif label == "Indieningsdatum":
                main.filed_on = _parse_date(vtext, f"document {main.code_raw} filing date")
            elif label == "Datum ronddeling":
                main.distributed_on = _parse_date(vtext, f"document {main.code_raw} distribution date")
            elif label.startswith("Auteur"):
                main.authors.extend(_parse_authors(value))
            else:
                _put(main.extra, label, vtext)

    if not rec.documents:
        raise FicheParseError("no documents found on the page (layout changed?)")
    if unlabelled_date:
        on = _parse_date(unlabelled_date, "header date without a label")
        own_main = next((d for d in rec.documents if d.is_main and d.body == rec.chamber), None)
        filed = own_main.filed_on if own_main is not None else None
        if rec.submitted_on is not None or filed != on:
            raise FicheParseError(
                f"the header prints {unlabelled_date} without a label and the page does not say what that date is: "
                f"header Indieningsdatum {rec.submitted_on or 'not printed'}, "
                f"Indieningsdatum of the main document {filed or 'not printed'}")
        rec.submitted_on = on
        rec.extra[UNLABELLED_SUBMISSION] = unlabelled_date
    return rec
