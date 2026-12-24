"""Parser for the Belgian Chamber dossier fiche (Dutch layout), e.g. https://www.dekamer.be/flwb/html/55/N/55K3719.html.

Pure: bytes in, dataclasses out. No Django, no network. Every value is kept as printed; absent optional values are
None. Anything that makes the page unusable (no dossier code, no title, no documents, a malformed date) raises
FicheParseError naming what is wrong, so layout drift is loud instead of silently producing an empty dossier.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from html import escape
from urllib.parse import urljoin

from lxml import html as lxml_html

PARSER_VERSION = "fiche-nl-0.1"
DEFAULT_ENCODING = "iso-8859-1"  # dekamer.be serves this without a charset header (observed 2026-12-24)


class FicheParseError(ValueError):
    """The page does not look like a Chamber dossier fiche we can read."""


@dataclass
class AuthorRec:
    name_raw: str
    party_raw: str = ""
    role_raw: str = ""
    member_key: str = ""


@dataclass
class DocRec:
    body: str  # "K" or "S"
    number: str  # as printed, "001"
    type_label: str = ""
    filed_on: date | None = None
    distributed_on: date | None = None
    size_kb: int | None = None
    pdf_url: str = ""
    notes: list[str] = field(default_factory=list)
    extra: dict = field(default_factory=dict)
    authors: list[AuthorRec] = field(default_factory=list)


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


_DATE_RE = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")
_DATE_PREFIX_RE = re.compile(r"^(\d{2}/\d{2}/\d{4})\b\s*(.*)$", re.S)
_CODE_RE = re.compile(r"(\d{1,3})\s*([A-Z])\s*(\d{1,5})")
_SIZE_RE = re.compile(r"(\d+)\s*Kb", re.I)
_PDF_RE = re.compile(r"(\d{1,3})K(\d{4})(\d{3})\.pdf$", re.I)
_ROLE_RE = re.compile(r"\(([^()]{2,30})\)\s*$")
_MEMBER_RE = re.compile(r"[?&]key=(\d+)")

_HEADER_DATES = {
    "Indieningsdatum": "submitted_on",
    "Stemming Kamer": "chamber_vote_on",
    "Stemming Senaat": "senate_vote_on",
    "Datum wet": "law_dated_on",
    "Staatsblad datum": "gazette_published_on",
}
_TRAILING_EXTRA = ("Eurovoc-hoofddescriptor", "Eurovoc descriptoren", "Bevoegdheid", "Artikel Grondwet")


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
    return [
        lxml_html.fragment_fromstring(f"<div>{chunk}</div>")
        for chunk in re.split(r"<br\s*/?>", inner, flags=re.I)
    ]


def _lines(cell) -> list[str]:
    """Cell text split on <br>, normalised, empty lines dropped."""
    return [t for t in (_norm(f.text_content()) for f in _fragments(cell)) if t]


def _parse_authors(cell) -> list[AuthorRec]:
    authors: list[AuthorRec] = []
    for frag in _fragments(cell):
        raw_text = frag.text_content().replace("\xa0", " ")
        if not _norm(raw_text):
            continue
        link = frag.find(".//a")
        member_key = ""
        if link is not None:
            m = _MEMBER_RE.search(link.get("href", ""))
            member_key = m.group(1) if m else ""
        role = ""
        rm = _ROLE_RE.search(_norm(raw_text))
        if rm:
            role = rm.group(1).strip()
            raw_text = raw_text[: raw_text.rfind("(")]
        if link is not None:
            name = _norm(link.text_content())
            party = _norm(raw_text).replace(name, "", 1).strip()
        else:
            parts = [_norm(p) for p in raw_text.split("\u2003") if _norm(p)]
            name = parts[0] if parts else ""
            party = parts[1] if len(parts) > 1 else ""
        if not name:
            raise FicheParseError(f"author entry without a name: {_norm(raw_text)!r}")
        authors.append(AuthorRec(name_raw=name, party_raw=party, role_raw=role, member_key=member_key))
    return authors


def _absolute(href: str, base_url: str) -> str:
    url = urljoin(base_url, href.strip())
    return "https://" + url[len("http://") :] if url.startswith("http://") else url


def _check_pdf_belongs(pm: re.Match, rec: FicheRec, href: str) -> None:
    if int(pm.group(1)) != rec.legislature or pm.group(2).lstrip("0") != rec.number:
        raise FicheParseError(f"document link {href!r} belongs to another dossier than {rec.legislature}{rec.chamber}{rec.number}")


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

    mode = "header"  # header -> main_doc -> sub -> linked/main_doc (senate) -> procedure
    current: DocRec | None = None
    sub: DocRec | None = None
    seen: set[tuple[str, str]] = set()

    def add_doc(d: DocRec) -> None:
        key = (d.body, d.number)
        if key in seen:
            raise FicheParseError(f"document {d.body}/{d.number} is listed twice")
        seen.add(key)
        rec.documents.append(d)

    for tr in story.iter("tr"):
        tds = tr.xpath("./td")
        if not tds:
            continue
        c0 = tds[0]
        cls0 = c0.get("class", "")
        label = _norm(c0.text_content())
        value = tds[1] if len(tds) > 1 else None

        # ---- nested sub-document table (classes td0xs / td0xs1) ----
        if mode == "sub" and cls0.startswith("td0xs"):
            link = c0.xpath(".//a[contains(@href,'.pdf')]")
            if link and re.match(r"^\d{3}\b", label):
                href = link[0].get("href", "")
                pm = _PDF_RE.search(href)
                if not pm:
                    raise FicheParseError(f"sub-document link {href!r} does not look like a Chamber PDF")
                _check_pdf_belongs(pm, rec, href)
                sub = DocRec(body="K", number=pm.group(3), pdf_url=_absolute(href, base_url))
                sm = _SIZE_RE.search(label)
                sub.size_kb = int(sm.group(1)) if sm else None
                if value is not None:
                    vt = _norm(value.text_content())
                    dm = _DATE_PREFIX_RE.match(vt)
                    if dm:
                        sub.filed_on = _parse_date(dm.group(1), f"document {sub.number} date")
                        sub.type_label = dm.group(2).strip()
                    else:
                        sub.type_label = vt
                add_doc(sub)
            elif sub is not None and label == "Datum ronddeling" and value is not None:
                sub.distributed_on = _parse_date(value.text_content(), f"document {sub.number} distribution date")
            elif sub is not None and label.startswith("Auteur") and value is not None:
                sub.authors.extend(_parse_authors(value))
            elif sub is not None and label == "" and value is not None:
                vt = _norm(value.text_content())
                if vt:
                    if "(" in vt and ")" in vt and value.xpath(".//img") :
                        sub.authors.extend(_parse_authors(value))
                    else:
                        sub.notes.append(vt)
            continue

        # ---- top-level rows ----
        if label.startswith("Document") and c0.xpath(".//b"):
            body = "S" if "Senaat" in label else "K" if "Kamer" in label else ""
            if not body or value is None:
                raise FicheParseError(f"unrecognised document row {label!r}")
            link = value.xpath(".//a[@href][last()]")
            href = link[0].get("href", "") if link else ""
            lines = _lines(value)
            pm = _PDF_RE.search(href)
            if body == "K":
                if not pm:
                    raise FicheParseError(f"main document link {href!r} does not look like a Chamber PDF")
                _check_pdf_belongs(pm, rec, href)
                number = pm.group(3)
            else:
                mm = re.search(r"(\d{3})\s*$", link[0].text_content().strip()) if link else None
                number = mm.group(1) if mm else ""
                if not number:
                    raise FicheParseError("Senate document row without a document number")
            current = DocRec(body=body, number=number, pdf_url=_absolute(href, base_url) if href else "")
            sm = _SIZE_RE.search(" ".join(lines))
            current.size_kb = int(sm.group(1)) if sm else None
            for line in lines[1:]:  # line 0 is the link + size; then the type label; then the session line
                if line.startswith("Zittingsperiode"):
                    current.extra["session"] = line
                elif not current.type_label:
                    current.type_label = line
            add_doc(current)
            mode = "main_doc"
            continue

        if mode == "header":
            if label in _HEADER_DATES and value is not None:
                setattr(rec, _HEADER_DATES[label], _parse_date(value.text_content(), label))
            elif label == "Staatsblad nr." and value is not None:
                rec.gazette_number = _norm(value.text_content())
            elif label == "" and value is not None:
                if not value.xpath(".//a"):  # the "Volledige Fiche" link row is navigation, not a status
                    rec.status_labels.extend(_lines(value))
            elif value is not None and label:
                rec.extra[label] = " | ".join(_lines(value))
            continue

        if label.startswith("Subdocumenten"):
            mode = "sub"
            continue
        if label.startswith("Gekoppeld"):
            mode = "linked"
            continue
        if re.match(r"^\d+\.", label):  # "1. COMMISSIE KAMER": procedure section, parsed in a later change
            mode = "procedure"
            continue

        if mode == "main_doc" and current is not None and value is not None:
            if label == "Indieningsdatum":
                current.filed_on = _parse_date(value.text_content(), f"document {current.number} filing date")
            elif label == "Datum ronddeling":
                current.distributed_on = _parse_date(value.text_content(), f"document {current.number} distribution date")
            elif label.startswith("Auteur"):
                current.authors.extend(_parse_authors(value))
            elif label in ("Document type", "Verzendingsdatum", "Einddatum", "Status"):
                current.extra[label] = _norm(value.text_content())
            continue

        if mode in ("procedure", "main_doc", "sub", "linked") and label in _TRAILING_EXTRA and value is not None:
            rec.extra[label] = _norm(value.text_content())

    if not rec.documents:
        raise FicheParseError("no documents found on the page (layout changed?)")
    return rec
