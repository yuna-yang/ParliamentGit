"""What a document's own PDF prints about itself, and rules a dossier page must satisfy on its own.

The first way to a document's number and date is the dossier page (sources.fiche). The PDF prints them too: the
number in the header of its first page ("DOC 56", "1550/001") and the date under the name of the house, once in Dutch
and once in French. The file also carries the number in its properties (the keyword "56k1550001"), which is read
with PDFium. These come from the document, not from the dossier page, so an error on the page or in its parser does
not repeat in them; the cover is read from the stored blocks (the same PDF reader as every stored text).

The cover prints the document's own date: the day it was dated, signed or printed. The dossier page prints the day the
Chamber filed it and the day it was distributed. These are different facts (fix item FCT-1): a cover date matches the
page when it lies from COVER_BEFORE_FILING days before the filing date up to the later of the two page dates, but at
most COVER_AFTER_FILING days after filing unless it marks itself as a replacement (cover_window). Where it does not,
the page's dates are read a second time by a plain text search of the stored page (page_dates), written without the
page's parser: it shares the stored page and nothing else with it.

The rules have one source and are no second method: a dossier page that breaks one is either printed wrongly by the
Chamber or read wrongly by this site, and the list of pages that break one is what a person looks at. A page that
breaks none is not thereby read rightly, and a rule the page prints no values for is not tested.

Pure: texts and plain values in, plain values out.
"""
from __future__ import annotations

import html
import re
from datetime import date, timedelta

COVER = "pdf-cover-0.2"
PROPERTIES = "pdf-properties-0.1"
PAGE_SEARCH = "page-search-0.1"
RULES = "page-rules-0.2"
# The owner's default (decision Q12). Measured on the 4,099 rows of legislature 56 with both dates (work copy,
# 2026-12-26): the covers dated before filing lie 1, 2, 5, 10 and 18 days before it, the next one 89 days; every
# window from 18 to 88 days gives the same verdicts there.
COVER_BEFORE_FILING = 21  # days
# How far after filing a cover may be dated and still match (review of FCT-1, 2026-12-27): without a limit a filing date
# mistyped years early (56K1446001: filed 2023-03-26, distributed and cover 2026-03-26) agrees through the distribution
# date. A default like the 21 days. Measured on the 33 rows of legislature 56 whose cover is dated after filing (work copy):
# 1 to 22 days (Christmas recess), 30, 64 (a report of hearings distributed after the summer recess), then 123, 365, 366,
# 565 and 1,096 days, the dates the diagnosis found mistyped on the page; every limit from 64 to 122 days gives the same
# verdicts. A replacement is compared with the latest date the page prints, with no such limit.
COVER_AFTER_FILING = 90  # days

_MONTHS = {
    "nl": ("januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober", "november", "december"),
    "fr": ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"),
}
_DAY_LINE = re.compile(r"^(\d{1,2})(?:er)?\s+([^\W\d_]+)\s+(\d{4})$")
_NUMBER = re.compile(r"(?<!\d)(\d{4})/(\d{3})(?!\d)")
_HOUSE_DOC = re.compile(r"\bDOC\s+(\d{2,3})\b")
_KEYWORD = re.compile(r"(?<!\d)(\d{2,3})\s*k\s*(\d{4})\s*(\d{3})(?!\d)", re.IGNORECASE)
# The marker of a document printed again in place of the one distributed before, as the cover prints it (whole phrase).
_REPLACES = {"nl": "ter vervanging van het vroeger rondgedeelde stuk", "fr": "en remplacement du document distribué précédemment"}
# The dossier page as plain text: a document's code, a printed date, a tag.
_PAGE_CODE = re.compile(r"\d{2}[KS]\d{7}")
_PAGE_DATE = r"(\d{2})/(\d{2})/(\d{4})"
_TAG = re.compile(r"<[^>]*>")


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
    where the date stands. Every value found is returned, so the caller can refuse a page that prints two. "replaces"
    lists the languages in which the page prints that it replaces the document distributed before."""
    houses = sorted({int(m.group(1)) for line in header for m in _HOUSE_DOC.finditer(line)})
    numbers = sorted({(int(m.group(1)), m.group(2)) for line in header for m in _NUMBER.finditer(line)})
    dates: dict[str, list[date]] = {"nl": [], "fr": []}
    for line in body:
        found = printed_date(line)
        if found and found[1] not in dates[found[0]]:
            dates[found[0]].append(found[1])
    flat = " ".join(" ".join(body).split()).casefold()
    replaces = sorted(language for language, marker in _REPLACES.items() if marker in flat)
    return {"numbers": [(house, dossier, document) for house in houses for dossier, document in numbers], "dates": dates, "replaces": replaces}


def latest_page_date(filed: date, distributed: date | None) -> date:
    """The later of the filing and distribution dates (the filing date when the page prints no distribution date, or one
    before the filing date)."""
    return max(filed, distributed) if distributed else filed


def cover_window(filed: date, distributed: date | None, replacement: bool = False) -> tuple[date, date]:
    """The first and last date a cover may print and match the page: from COVER_BEFORE_FILING days before the filing
    date to the latest page date, but at most COVER_AFTER_FILING days after filing unless the cover marks itself as a
    replacement. A cover dated on the filing date always matches."""
    last = latest_page_date(filed, distributed)
    if not replacement:
        last = min(last, filed + timedelta(days=COVER_AFTER_FILING))
    return filed - timedelta(days=COVER_BEFORE_FILING), last


def cover_relation(cover: date, filed: date, distributed: date | None, replacement: bool = False) -> str | None:
    """Which of the page's dates the cover's date matches, in words, or None when it lies outside cover_window."""
    first, last = cover_window(filed, distributed, replacement)
    if not first <= cover <= last:
        return None
    if cover == filed:
        return "the filing date"
    if cover == distributed:
        return "the distribution date"
    if cover > filed:
        return "a date between the filing date and the distribution date"
    days = (filed - cover).days
    return f"{days} day{'s' if days > 1 else ''} before the filing date"


def page_dates(page: str, code: str) -> dict | None:
    """The filing and distribution dates the stored dossier page prints for the document `code`, by a plain text search
    (no HTML parser, nothing of sources.fiche): the document's part of the page runs from the first place its code
    stands (its link or its printed code) to the next other document code; its tags are dropped; the distribution date
    is the date after "Datum ronddeling", the filing date the date after "Indieningsdatum" or, where that label is not
    printed (a sub-document), the first date of the part when it stands before "Datum ronddeling". None when the code
    is not on the page. A date anywhere else on the page is not taken."""
    start = page.find(code)
    if start < 0:
        return None
    end = next((m.start() for m in _PAGE_CODE.finditer(page, start) if m.group(0) != code), len(page))
    text = " ".join(html.unescape(_TAG.sub(" ", page[start:end])).split())
    distributed = re.search(r"Datum ronddeling " + _PAGE_DATE, text)
    filed = re.search(r"Indieningsdatum " + _PAGE_DATE, text)
    if filed is None:
        first = re.search(_PAGE_DATE, text)
        filed = first if first and (distributed is None or first.start() < distributed.start()) else None

    def day(found):
        return date(int(found.group(3)), int(found.group(2)), int(found.group(1))) if found else None

    return {"filed": day(filed), "distributed": day(distributed)}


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
