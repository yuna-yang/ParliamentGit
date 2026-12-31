"""The rules of the check "document-parts": on which page of a government bill's main document do the preliminary
draft, the opinion of the Council of State and the bill itself start?

The headings the section reader marked (legislation.sections) against the bookmarks of the PDF (crosscheck.parts). A
bookmark opens a file, a heading a printed part: a heading that numbers the next part of its kind inside the same file is
no difference, and the row names it.
"""
from __future__ import annotations

from typing import Iterator

from sources.models import Dossier

from .. import bounds, outcome, parts
from ..models import AGREE, DISAGREE
from ..outcome import SHARES_BLOCKS, Outcome, Unit, method, unanswered, unit_key

RULES = "parts-rules-0.2"  # 0.2: a second part of a kind, numbered in its heading, inside the file its kind's bookmark opens
REASONS = {
    "second-reader-failed": "PDFium cannot open the file, so its bookmarks cannot be read",
    "no-bookmarks": "the PDF has no bookmarks",
    "no-part-bookmark": "no bookmark of the PDF names a preliminary draft, an opinion or a bill",
    "reader-refused": "the reader of the printed headings marked no part",
}
GOVERNMENT_BILL = "WETSONTWERP"  # the main documents the typesetting leaves bookmarks in


def units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    from legislation.models import DiscussionReading

    rows = DiscussionReading.objects.filter(kind="main", doc_text__document__dossier__legislature=legislature,
                                            doc_text__document__type_label__istartswith=GOVERNMENT_BILL).select_related("doc_text__document__dossier", "doc_text__snapshot")
    if dossier is not None:
        rows = rows.filter(doc_text__document__dossier=dossier)
    for reading in rows.order_by("doc_text__document__dossier_id", "doc_text__document__number"):
        doc = reading.doc_text.document
        yield Unit(doc.dossier, doc, unit_key(doc), [parts.PARTS, reading.reader_version, reading.refused, reading.doc_text.snapshot.sha256, reading.doc_text.extractor_version],
                   lambda reading=reading: verdict(reading))


def verdict(reading) -> Outcome:
    doc = reading.doc_text.document
    printed: dict[str, list[int]] = {}
    headed: dict[str, list[tuple[int, str]]] = {}
    for kind, page, heading in reading.sections.filter(kind__in=parts.COMPARED).order_by("order").values_list("kind", "page", "heading"):
        printed.setdefault(kind, []).append(page)
        headed.setdefault(kind, []).append((page, heading))
    first = method("printed headings", reading.reader_version, None if reading.refused else {kind: sorted(set(pages)) for kind, pages in printed.items()},
                   f"the reader marked no part: {reading.refused}" if reading.refused else "", shares=SHARES_BLOCKS)
    name = "bookmarks of the PDF"
    raw = outcome.load_copy(reading.doc_text.snapshot.sha256, doc.code_raw)
    marks = None
    try:
        try:
            marks, _ = bounds.first_copy(*bounds.read_bookmarks(raw), reading.doc_text.second_copy_page)
        except Exception as exc:  # PDFium raises its own error type on a file it cannot open
            if type(exc).__name__ != "PdfiumError":
                raise
            raise bounds.NoAnswer(f"PDFium cannot open the file: {exc}") from exc
        marked = parts.bookmark_parts(marks)
    except bounds.NoAnswer as exc:
        reason = "second-reader-failed" if marks is None else "no-bookmarks" if not marks else "no-part-bookmark"
        return unanswered([first, method(name, parts.PARTS, None, str(exc))], reason, f"The bookmarks give no answer: {exc}.")
    methods = [first, method(name, parts.PARTS, marked, shares="the stored PDF file")]
    if reading.refused:
        return unanswered(methods, "reader-refused", "The reader of the printed headings marked no part; the bookmarks name " + ", ".join(sorted(marked)) + ".")
    words = dict(zip(parts.COMPARED, ("preliminary draft", "opinion of the Council of State", "bill")))
    further = parts.further_parts(headed, marked, parts.file_pages(marks))
    detail = {"further_parts": further} if further else {}
    differ = []
    for kind in parts.COMPARED:
        a, b = sorted(set(printed.get(kind, [])) - set(further.get(kind, []))), marked.get(kind, [])
        if a != b:
            said = lambda pages: "no page" if not pages else "page " + ", ".join(map(str, pages))  # noqa: E731
            differ.append(f"the {words[kind]}: {said(a)} by the headings, {said(b)} by the bookmarks")
    also = "".join(f" The headings number a further {words[kind]} on page {', '.join(map(str, pages))}, in the file the same bookmark opens." for kind, pages in further.items())
    if not differ:
        return Outcome(methods, AGREE, "Both put " + ", ".join(f"the {words[kind]} on page {', '.join(map(str, marked[kind]))}" for kind in parts.COMPARED if kind in marked) + "." + also, detail=detail)
    return Outcome(methods, DISAGREE, "They differ on " + "; ".join(differ) + "." + also, len(differ), detail)
