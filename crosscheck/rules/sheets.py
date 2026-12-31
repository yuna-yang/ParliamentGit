"""The rules of the check "amendment-numbers": which amendments does an amendment sheet hold?

The amendments stored by the reader against the Dutch and the French headings counted in a second reading of the PDF
(crosscheck.sheets).
"""
from __future__ import annotations

import re
from dataclasses import replace
from typing import Iterator

from legislation.models import SheetReading
from sources.models import Dossier

from .. import outcome, pdfwords, sheets
from ..models import AGREE, CONFLICT, DISAGREE
from ..outcome import SHARES_BLOCKS, Outcome, Unit, method, unanswered, unit_key

RULES = "sheets-rules-0.3"  # 0.3: both printed headings of a misprinted one in the row; 0.2: a heading in the language of the other column counts for its column; columns with different numbers
_BESIDE = re.compile(r"the (Dutch|French) heading beside this one prints number (\d+)")  # the reader's reason (legislation.amendments)
LANGUAGES = {"nl": "Dutch", "fr": "French"}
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
        beside, single = differing(doc), one_sided(doc)  # in the digest only when there are any
        again = [doc.text.second_copy_page] if doc.text.second_copy_page else []  # only then: other digests stay
        yield Unit(doc.dossier, doc, unit_key(doc), [sheets.COUNTER, pdfwords.READER, doc.text.snapshot.sha256, reading.reader_version, reading.refused, numbers, *again, *([beside] if beside else []), *([{"one heading": single}] if single else [])],
                   lambda reading=reading, numbers=numbers, beside=beside, single=single: verdict(reading, numbers, beside, single))


def differing(doc) -> list:
    """[number, its heading as read, language of the heading beside it, the number printed there] for every amendment the
    reader refused because the two columns print different numbers."""
    out = []
    for am in doc.amendments.filter(not_read__contains="beside this one prints number").prefetch_related("parts"):
        for name, other in _BESIDE.findall(am.not_read):
            language = "nl" if name == "Dutch" else "fr"
            own = next((" ".join(p.text.split()) for p in am.parts.all() if p.role == "heading" and p.language != language), "")
            out.append([am.number, own, language, int(other)])
    return out


def one_sided(doc) -> list[int]:
    """The amendments for which the reader has no heading in one of the two columns."""
    languages: dict[int, set] = {}
    for am in doc.amendments.prefetch_related("parts"):
        languages[am.number] = {p.language for p in am.parts.all() if p.role == "heading"}
    return sorted(number for number, found in languages.items() if not found >= set(LANGUAGES))


def columns_differ(found: list, numbers: list[int], beside: list) -> list[dict]:
    """The two printed values when the only thing that keeps the counts apart is a number the two columns print
    differently, and the reader and this counter read the same number in each column; [] otherwise."""
    rest, pairs = list(found), {}
    for number, heading, language, other in beside:
        own = "fr" if language == "nl" else "nl"
        key = (number, other) if own == "nl" else (other, number)
        if key in pairs:  # the same two headings, told by the other amendment
            pairs[key][own] = (f"“{heading}”", pairs[key][own][1])
            continue
        mine, theirs = next(((a, b) for a in rest for b in rest if (a.language, a.number) == (own, number)
                             and (b.language, b.number) == (language, other) and a.page == b.page), (None, None))
        if not heading or mine is None:
            return []
        rest = [h for h in rest if h is not mine and h is not theirs]
        pairs[key] = {own: (f"“{heading}”", mine), language: (f"number {other}", theirs)}
    left = sheets.numbers(rest)
    agreed = sorted(left["nl"])
    if not pairs or agreed != sorted(left["fr"]) or len(set(agreed)) != len(agreed) or sorted({*agreed, *(b[0] for b in beside)}) != numbers:
        return []
    out = []
    for side, name in LANGUAGES.items():
        mine = [pair[side] for pair in pairs.values()]
        out.append({"source": f"{name} column", "value": ", ".join(str(h.number) for _, h in mine),
                    "place": f"the heading of the amendment on {', '.join(f'page {h.page}' for _, h in mine)}",
                    "read_by": [f"amendment reader: {', '.join(read for read, _ in mine)}",
                                f"second reading of the PDF: {', '.join(f'“{h.text}”' for _, h in mine)}"]})
    return out


def verdict(reading, numbers: list[int], beside: list, single: list) -> Outcome:
    doc = reading.document
    first = method("amendment reader", reading.reader_version, None if reading.refused else {"count": len(numbers), "numbers": numbers},
                   f"the reader refused the sheet: {reading.refused}" if reading.refused else "", shares=SHARES_BLOCKS)
    raw = outcome.load_copy(doc.text.snapshot.sha256, doc.code_raw)
    names = (("nl", "Dutch headings in a second reading of the PDF"), ("fr", "French headings in a second reading of the PDF"))
    try:
        pages = pdfwords.read_pages(raw)
        found = sheets.headings(pages)
        other_headings = False
        if again := doc.text.second_copy_page:
            # A second copy repeats the headings of the first and is counted once. This reading tests that itself: other
            # headings in the second half are amendments, so both halves are then counted.
            first_half = sheets.headings(pages[:again - 1])
            other_headings = sheets.heading_numbers(pages[again - 1:]) != sheets.numbers(first_half)
            if not other_headings:
                found = first_half
    except pdfwords.SecondReadError as exc:
        return unanswered([first] + [method(name, sheets.COUNTER, None, str(exc)) for _, name in names], "second-reader-failed", f"The second reader gives no text: {exc}")
    # A heading in the other column's language is the heading of its own column: which numbers a sheet holds is asked here,
    # not in which words. The row says so. This text has no columns: it is so only when the reader has a heading in each.
    moved = [h for h in sheets.one_language(found) if h.number not in single]
    twice = {h.number: [one.text for one in found if one.number == h.number] for h in moved}
    lines = [replace(h, language="fr" if h.language == "nl" else "nl") if h in moved else h for h in found]
    found = sheets.numbers(lines)
    methods = [first] + [method(name, sheets.COUNTER, {"count": len(found[language]), "numbers": sorted(found[language])}, shares="the stored PDF file and the second reader")
                         for language, name in names]
    misprint = "".join(f" The sheet prints the heading of amendment {h.number} in {LANGUAGES[h.language]} in both columns (page {h.page}): {' and '.join(f'“{text}”' for text in twice[h.number])}." for h in moved)
    shown = {"misprinted_headings": [{"number": h.number, "page": h.page, "language": h.language, "printed": twice[h.number]} for h in moved]} if moved else {}
    if reading.refused:
        return unanswered(methods, "reader-refused",
                          f"The amendment reader refused the sheet; the second reading finds {len(found['nl'])} Dutch and {len(found['fr'])} French headings." + misprint, **shown)
    lists = [numbers, sorted(found["nl"]), sorted(found["fr"])]
    if lists[0] == lists[1] == lists[2] and not beside:
        return Outcome(methods, AGREE, f"Three counts give the same {len(numbers)} amendment number(s)." + misprint, 0, shown)
    if printed := columns_differ(lines, numbers, beside):
        return Outcome(methods, CONFLICT, "The sources differ. " + " ".join(
            f"The {LANGUAGES[language]} heading beside amendment {number} prints number {other}." for number, _, language, other in beside)
            + " The reader and the second reading find the same two headings; nothing is corrected." + misprint, len(printed[0]["value"].split(", ")), {"printed": printed, **shown})
    everything = set().union(*map(set, lists))
    odd = sorted(n for n in everything if not all(lst.count(n) == 1 for lst in lists))
    halves = " The second half of the file holds other amendment headings than the first, so both halves are counted." if other_headings else ""
    return Outcome(methods, DISAGREE, f"The counts are {len(lists[0])} (reader), {len(lists[1])} (Dutch headings) and {len(lists[2])} (French headings); "
                   f"numbers not found once by all three: {', '.join(map(str, odd[:30]))}{' …' if len(odd) > 30 else ''}." + halves + misprint, len(odd), shown)
