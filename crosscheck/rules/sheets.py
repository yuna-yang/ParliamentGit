"""The rules of the check "amendment-numbers": which amendments does an amendment sheet hold?

The amendments stored by the reader against the Dutch and the French headings counted in a second reading of the PDF
(crosscheck.sheets).
"""
from __future__ import annotations

from typing import Iterator

from legislation.models import SheetReading
from sources.models import Dossier

from .. import outcome, pdfwords, sheets
from ..models import AGREE, DISAGREE
from ..outcome import SHARES_BLOCKS, Outcome, Unit, method, unanswered, unit_key

RULES = "sheets-rules-0.1"
REASONS = {
    "second-reader-failed": "the second reader (PDFium) cannot read the file or one of its pages",
    "reader-refused": "the amendment reader refused the sheet",
}


def units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    rows = SheetReading.objects.filter(document__dossier__legislature=legislature).select_related("document__dossier", "document__text__snapshot")
    if dossier is not None:
        rows = rows.filter(document__dossier=dossier)
    for reading in rows.order_by("document__dossier_id", "document__number"):
        doc = reading.document
        if not hasattr(doc, "text"):
            continue
        numbers = sorted(doc.amendments.values_list("number", flat=True))
        again = [doc.text.second_copy_page] if doc.text.second_copy_page else []  # only then: other digests stay
        yield Unit(doc.dossier, doc, unit_key(doc), [sheets.COUNTER, pdfwords.READER, doc.text.snapshot.sha256, reading.reader_version, reading.refused, numbers, *again],
                   lambda reading=reading, numbers=numbers: verdict(reading, numbers))


def verdict(reading, numbers: list[int]) -> Outcome:
    doc = reading.document
    first = method("amendment reader", reading.reader_version, None if reading.refused else {"count": len(numbers), "numbers": numbers},
                   f"the reader refused the sheet: {reading.refused}" if reading.refused else "", shares=SHARES_BLOCKS)
    raw = outcome.load_copy(doc.text.snapshot.sha256, doc.code_raw)
    names = (("nl", "Dutch headings in a second reading of the PDF"), ("fr", "French headings in a second reading of the PDF"))
    try:
        pages = pdfwords.read_pages(raw)
        found = sheets.heading_numbers(pages)
        other_headings = False
        if again := doc.text.second_copy_page:
            # A second copy repeats the headings of the first and is counted once. This reading tests that itself: other
            # headings in the second half are amendments, so both halves are then counted.
            first_half = sheets.heading_numbers(pages[:again - 1])
            other_headings = sheets.heading_numbers(pages[again - 1:]) != first_half
            if not other_headings:
                found = first_half
    except pdfwords.SecondReadError as exc:
        return unanswered([first] + [method(name, sheets.COUNTER, None, str(exc)) for _, name in names], "second-reader-failed", f"The second reader gives no text: {exc}")
    methods = [first] + [method(name, sheets.COUNTER, {"count": len(found[language]), "numbers": sorted(found[language])}, shares="the stored PDF file and the second reader")
                         for language, name in names]
    if reading.refused:
        return unanswered(methods, "reader-refused",
                          f"The amendment reader refused the sheet; the second reading finds {len(found['nl'])} Dutch and {len(found['fr'])} French headings.")
    lists = [numbers, sorted(found["nl"]), sorted(found["fr"])]
    if lists[0] == lists[1] == lists[2]:
        return Outcome(methods, AGREE, f"Three counts give the same {len(numbers)} amendment number(s).")
    everything = set().union(*map(set, lists))
    odd = sorted(n for n in everything if not all(lst.count(n) == 1 for lst in lists))
    halves = " The second half of the file holds other amendment headings than the first, so both halves are counted." if other_headings else ""
    return Outcome(methods, DISAGREE, f"The counts are {len(lists[0])} (reader), {len(lists[1])} (Dutch headings) and {len(lists[2])} (French headings); "
                   f"numbers not found once by all three: {', '.join(map(str, odd[:30]))}{' …' if len(odd) > 30 else ''}." + halves, len(odd))
