"""What a document's own PDF prints about itself, and rules a dossier page must satisfy on its own.

The first way to a document's number and date is the dossier page (sources.fiche). The PDF prints them too: the
number in the header of its first page ("DOC 56", "1550/001") and the date under the name of the house, once in Dutch
and once in French. The file also carries the number in its properties (the keyword "56k1550001"), which is read
with PDFium. These come from the document, not from the dossier page, so an error on the page or in its parser does
not repeat in them; the cover is read from the stored blocks (the same PDF reader as every stored text).

The rules have one source and are no second method: a dossier page that breaks one is either printed wrongly by the
Chamber or read wrongly by this site, and the list of pages that break one is what a person looks at. A page that
breaks none is not thereby read rightly, and a rule the page prints no values for is not tested.

Pure: texts and plain values in, plain values out.
"""
from __future__ import annotations

import re
from datetime import date

COVER = "pdf-cover-0.1"
PROPERTIES = "pdf-properties-0.1"
RULES = "page-rules-0.2"

_MONTHS = {
    "nl": ("januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober", "november", "december"),
    "fr": ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"),
}
_DAY_LINE = re.compile(r"^(\d{1,2})(?:er)?\s+([^\W\d_]+)\s+(\d{4})$")
_NUMBER = re.compile(r"(?<!\d)(\d{4})/(\d{3})(?!\d)")
_HOUSE_DOC = re.compile(r"\bDOC\s+(\d{2,3})\b")
_KEYWORD = re.compile(r"(?<!\d)(\d{2,3})\s*k\s*(\d{4})\s*(\d{3})(?!\d)", re.IGNORECASE)


def printed_date(line: str) -> tuple[str, date] | None:
    """(language, date) when the line is a date written out in Dutch or French and nothing else."""
    match = _DAY_LINE.match(" ".join(line.split()).casefold())
    if match is None:
        return None
    for language, months in _MONTHS.items():
        if match.group(2) in months:
            try:
                return language, date(int(match.group(3)), months.index(match.group(2)) + 1, int(match.group(1)))
            except ValueError:
                return None
    return None


def cover_facts(header: list[str], body: list[str]) -> dict:
    """What the first page prints: {"numbers": [(legislature, dossier, document)], "dates": {"nl": [...], "fr": [...]}}.
    header: the printed lines of the first page's header and footer, where the number stands; body: its other lines,
    where the date stands. Every value found is returned, so the caller can refuse a page that prints two."""
    houses = sorted({int(m.group(1)) for line in header for m in _HOUSE_DOC.finditer(line)})
    numbers = sorted({(int(m.group(1)), m.group(2)) for line in header for m in _NUMBER.finditer(line)})
    dates: dict[str, list[date]] = {"nl": [], "fr": []}
    for line in body:
        found = printed_date(line)
        if found and found[1] not in dates[found[0]]:
            dates[found[0]].append(found[1])
    return {"numbers": [(house, dossier, document) for house in houses for dossier, document in numbers], "dates": dates}


def keyword_number(keywords: str) -> tuple[int, int, str] | None:
    """(legislature, dossier, document) from the keyword the Chamber's typesetting writes in the file's properties."""
    found = {(int(m.group(1)), int(m.group(2)), m.group(3)) for m in _KEYWORD.finditer(keywords or "")}
    return found.pop() if len(found) == 1 else None


def read_keywords(raw: bytes) -> str:
    import pypdfium2

    pdf = pypdfium2.PdfDocument(raw)
    try:
        return pdf.get_metadata_dict().get("Keywords", "")
    finally:
        pdf.close()


def page_rules(*, submitted_on, status_labels: list[str], law_dated_on, gazette_published_on, documents: list[dict]) -> list[dict]:
    """The rules a dossier page must satisfy, each as {rule, holds, detail}. documents: the Chamber's own documents as
    {number, filed_on, distributed_on, adopted_text}. holds is None for a rule the page prints no values to test (no law
    date, no status that says adopted): such a rule was not tested, which is not the same as holding, and detail says
    what is missing."""
    numbers = sorted(d["number"] for d in documents)
    expected = [f"{n:03d}" for n in range(1, len(numbers) + 1)]
    missing = sorted(set(f"{n:03d}" for n in range(1, int(numbers[-1]) + 1)) - set(numbers)) if numbers and numbers[-1].isdigit() else []
    filed = [d for d in documents if d["filed_on"]]
    early = [d for d in filed if submitted_on and d["filed_on"] < submitted_on]
    both = [d for d in filed if d["distributed_on"]]
    backwards = [d for d in both if d["distributed_on"] < d["filed_on"]]
    adopted = any(label.upper().startswith("AANGENOMEN") and label.upper().endswith("KAMER") for label in status_labels)
    listed = any(d["adopted_text"] for d in documents)

    def rule(name: str, untested: str, broken: str) -> dict:
        """untested: why the rule cannot be tested ("" when it can); broken: what breaks it ("" when nothing does)."""
        return {"rule": name, "holds": None if untested else not broken, "detail": untested or broken}

    return [
        rule("The documents are numbered from 001 without a gap", "" if numbers else "the page lists no document of the Chamber",
             "" if numbers == expected else f"listed: {', '.join(numbers)}; not listed: {', '.join(missing) or 'none below the highest'}"),
        rule("No document is filed before the dossier's submission date",
             "the page prints no submission date" if not submitted_on else "" if filed else "no document has a filing date",
             "; ".join(f"document {d['number']} filed {d['filed_on']}, submission {submitted_on}" for d in early)),
        rule("No document is distributed before it is filed", "" if both else "no document has both a filing date and a distribution date",
             "; ".join(f"document {d['number']} filed {d['filed_on']}, distributed {d['distributed_on']}" for d in backwards)),
        rule("A dossier whose status is adopted in the Chamber lists an adopted text", "" if adopted else "the status printed is not “adopted in the Chamber”",
             "" if listed else f"status {' + '.join(status_labels)}; no adopted text among {len(documents)} document(s)"),
        rule("The law is not published before its date",
             "the page prints no date of the law" if not law_dated_on else "" if gazette_published_on else "the page prints no date of publication",
             f"law dated {law_dated_on}, published {gazette_published_on}" if law_dated_on and gazette_published_on and gazette_published_on < law_dated_on else ""),
    ]
