"""The rules of the check "pdf-text": is the stored text of a document what its PDF holds?

The stored text (pdfplumber) against a second reading of the same file with PDFium (crosscheck.pdfwords).
"""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Iterator

from legislation.models import TextBlock
from sources.models import Dossier

from .. import outcome, pdfwords
from ..models import AGREE, DISAGREE, TOLERANCE
from ..outcome import Outcome, Unit, method, unanswered, unit_key

RULES = "text-rules-0.1"
REASONS = {
    "second-reader-failed": "the second reader (PDFium) cannot read the file or one of its pages",
}

# Share of a document's letters and digits that only one reader gives, and share of its stored lines that do not
# stand as one run in the second reader's text.
TEXT_CHARACTERS = 0.001
TEXT_LINES = 0.01
# The first two pages are compared on their characters only. On the cover the name of the house is set in capitals of two
# sizes, which the file holds apart from the rest of their words, and the page behind it is a table of abbreviations: in
# a sample of 70 documents these were the two lines that did not stand as one run in nearly every document. So are the
# header and footer of every page: the first reader gives the page number twice in many documents ("33" on page 3).
COVER_PAGES = 2


def units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    for text in outcome.texts(legislature, dossier):
        doc = text.document
        yield Unit(doc.dossier, doc, unit_key(doc),
                   [pdfwords.READER, pdfwords.MIN_LINE, TEXT_CHARACTERS, TEXT_LINES, COVER_PAGES, text.snapshot.sha256, text.extractor_version, text.page_count],
                   lambda text=text: verdict(text))


def verdict(text) -> Outcome:
    raw = outcome.load_copy(text.snapshot.sha256, text.document.code_raw)
    stored = method("pdfplumber (the stored text)", text.extractor_version, {"pages": text.page_count}, shares="the stored PDF file")
    try:
        pages = pdfwords.read_pages(raw)
    except pdfwords.SecondReadError as exc:
        return unanswered([stored, method("PDFium", pdfwords.READER, None, str(exc))], "second-reader-failed", f"The second reader gives no text: {exc}")
    second = method("PDFium", pdfwords.READER, {"pages": len(pages)}, shares="the stored PDF file")
    if len(pages) != text.page_count:
        return Outcome([stored, second], DISAGREE, f"The stored text has {text.page_count} pages, the second reader finds {len(pages)}.", abs(len(pages) - text.page_count))
    body: dict[int, list[str]] = defaultdict(list)
    edge: dict[int, list[str]] = defaultdict(list)  # header and footer, and everything on the first pages: characters only
    for page, role, block in TextBlock.objects.filter(doc_text=text).order_by("order").values_list("page", "role", "text"):
        (body if role == "body" and page > COVER_PAGES else edge)[page].extend(block.split("\n"))
    total: Counter = Counter()
    differing = []
    for number, second_text in enumerate(pages, start=1):
        page = pdfwords.compare_page(body.get(number, []), second_text, characters_only=edge.get(number, []))
        total.update(characters=page.characters, only_stored=page.only_stored, only_second=page.only_second, lines=page.lines, apart=page.apart,
                     backwards=page.backwards, coded=page.coded, coded_pages=bool(page.coded))
        if page.only_stored or page.only_second or page.apart:
            differing.append({"page": number, "only_stored": page.only_stored, "only_second": page.only_second, "lines": page.lines, "apart": page.apart,
                              "backwards": page.backwards, "coded": page.coded})
    stored["answer"].update(characters=total["characters"] - total["only_second"] + total["only_stored"], lines=total["lines"])
    second["answer"].update(characters=total["characters"])
    odd = total["only_stored"] + total["only_second"]
    detail = {"only_stored": total["only_stored"], "only_second": total["only_second"], "lines": total["lines"], "lines_apart": total["apart"],
              "lines_backwards": total["backwards"], "lines_coded": total["coded"], "pages_coded": total["coded_pages"], "pages_differing": len(differing),
              "worst_pages": sorted(differing, key=lambda p: -(p["only_stored"] + p["only_second"] + p["apart"]))[:10]}
    if not odd and not total["apart"]:
        return Outcome([stored, second], AGREE, "Both readers give the same letters and digits on every page, and after the first two pages every stored line of the body stands as one run in the second reader's text.", 0, detail)
    within = odd <= TEXT_CHARACTERS * max(total["characters"], 1) and total["apart"] <= TEXT_LINES * max(total["lines"], 1)
    summary = (f"{total['only_stored']} letter(s) or digit(s) only in the stored text and {total['only_second']} only in the second reading, of {total['characters']}; "
               f"{total['apart']} of {total['lines']} stored lines do not stand as one run in the second reading"
               + (f", {total['backwards']} of them read backwards" if total["backwards"] else "") + f"; {len(differing)} of {len(pages)} page(s) differ."
               + (f" On {total['coded_pages']} page(s) the stored text holds font codes “(cid:…)” in place of letters ({total['coded']} lines): "
                  "the font gives no characters, so neither reader can read that text." if total["coded"] else ""))
    return Outcome([stored, second], TOLERANCE if within else DISAGREE, summary, odd + total["apart"], detail)
