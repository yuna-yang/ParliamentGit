"""The rules of the check "pdf-text": is the stored text of a document what its PDF holds?

The stored text (pdfplumber) against a second reading of the same file with PDFium (crosscheck.pdfwords).

Left out of both counts: the areas the stored text marks as not text (blocks of kind "not-text": a passage whose font
gives no letters, with its area; its text is the reason, never counted), in the body or in a page margin and in any
language, the marks of letters missing in a stored line (U+FFFD; "(cid:N)" in texts stored before pdftext-0.8), and the
glyphs for which PDFium gives no Unicode value (crosscheck.pdfwords). A stored line that does not stand as one run where PDFium shows letters of different
characters drawn on one spot is counted apart, as layered: the spot must lie on the line's share of its block's height.
Letters that do not read across the page as stored (text set sideways) give no spot, only a count: there a share of a
block's height is no line, and their lines count apart.
Letters PDFium reads with a Unicode value inside a not-text area count as letters only the second reading gives, unless the
stored text holds them beyond what is read outside the areas, in a block at their place (a letter standing over a glyph
without letters).

A text stored without a second copy of the document (fix item PDF-8): the file must have twice the pages, and PDFium's
own words of the second half must be those of the first, page against page and in their order (second_copy_share), and
both halves the same text in letters, figures and numbers (other_text); both are code of its own, nothing of the first
way's. Only the first copy is then compared; its not-text areas are left out of both.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from typing import Iterator

from legislation.models import TextBlock
from sources.models import Dossier

from .. import outcome, pdfwords
from ..models import AGREE, DISAGREE, TOLERANCE
from ..outcome import TEXT_ROLES, Outcome, Unit, method, unanswered, unit_key

RULES = "text-rules-0.4-dev3"  # 0.4: printed rows, lines cut too often, word spaces and the language of a block (PDF-14); 0.3: a second copy of the document is confirmed with PDFium and left out of the comparison
REASONS = {
    "second-reader-failed": "the second reader (PDFium) cannot read the file or one of its pages",
    "coded-font": "the text is in a font that gives no letters: neither reader can read it, and nothing else is left to compare",
    "overlapping-layers": "the only differences are lines where two texts are drawn over each other: neither reader gives the text a person sees",
}
NOT_TEXT = "not-text"  # the kind of a stored block whose font gives no letters (item PDF-6): its area, never its text

# Share of a document's letters and digits that only one reader gives, and share of its stored lines that do not
# stand as one run in the second reader's text. 0 since text-rules-0.2: once the first way reads columns, sideways
# text, raised characters and declared text, what such a share hid was wrong text (lines of two columns read as one).
# A share comes back only with a residual whose cause is named and measured (checkpoint CP-1 of the fix plan).
TEXT_CHARACTERS = 0
TEXT_LINES = 0
# The first two pages are compared on their characters only. On the cover the name of the house is set in capitals of two
# sizes, which the file holds apart from the rest of their words, and the page behind it is a table of abbreviations: in
# a sample of 70 documents these were the two lines that did not stand as one run in nearly every document. So are the
# header and footer of every page. Measured again with pdfium-text-0.2 on 70 other documents (seed 2027): 94 of the 5,355
# body lines of pages 1 and 2 still do not stand as one run, in 41 documents, nearly all the table of abbreviations
# ("CRIV" beside its meaning on one line), so the first two pages stay characters only until the first way reads tables.
COVER_PAGES = 2
OWN_WORDS = {"fr": ("le", "la", "les", "des", "du", "et", "une", "dans", "pour", "que", "qui", "par", "sur", "est", "aux", "au"),
             "nl": ("het", "een", "van", "voor", "dat", "op", "zijn", "aan", "wordt", "niet", "bij", "door", "deze")}
TOLD = 4  # of these words that a column must hold to tell its language
TOLD_TIMES = 10  # how many times more words of the other language it must hold than of its own
NAMED_PAGES = 20  # pages a summary names; the detail lists every page with a font that gives no letters
TWICE_SHARE = 0.95  # of the words of the longer copy, as PDFium reads them, the share the other copy holds in order
TWICE_PAGE = 0.5  # the least share of one page


def units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    for text in outcome.texts(legislature, dossier):
        doc = text.document
        yield Unit(doc.dossier, doc, unit_key(doc),
                   [pdfwords.READER, pdfwords.MIN_LINE, TEXT_CHARACTERS, TEXT_LINES, COVER_PAGES, TWICE_SHARE, TWICE_PAGE, text.snapshot.sha256, text.extractor_version,
                    text.page_count, text.second_copy_page],
                   lambda text=text: verdict(text))


def line_boxes(box: tuple, count: int) -> list[tuple]:
    """The box of each of the `count` printed lines of a stored block: a stored block has one box, so each line, in
    order from the top, gets its share of the block's height. A spot of overlapping letters then counts for the line it
    lies on, not for every line of its block."""
    x0, top, x1, bottom = box
    step = (bottom - top) / count
    return [(x0, top + n * step, x1, top + (n + 1) * step) for n in range(count)]


def other_language(blocks: list[tuple]) -> int:
    """How many columns of a page are stored in a language that their own words contradict. blocks: (text, language, x0, x1)
    of its body blocks. A column is the blocks of one language on one half of what is printed: judged as a whole, since a
    Dutch column may quote a French sentence. It is contradicted when it holds at least TOLD of the common words of the
    other language and TOLD_TIMES as many as of its own (a name can hold one: "La Louvière"); the words are ones that the
    two languages do not share. A paragraph printed on both halves and stored in a language of each is a quotation in one of
    them: a column that also holds a word of its own language is judged without it (56K0913001 p.68, 56K1545001 p.30)."""
    middle = (min(b[2] for b in blocks) + max(b[3] for b in blocks)) / 2 if blocks else 0
    columns: dict[tuple, list[str]] = defaultdict(list)
    printed: dict[str, set] = defaultdict(set)
    for block, language, x0, x1 in blocks:
        half = (x0 + x1) / 2 > middle
        columns[language, half].append(block)
        printed[_letters(block)].add((language, half))
    wrong = 0
    for (language, half), texts in columns.items():
        rest = [text for text in texts if not any(other != language and side != half for other, side in printed[_letters(text)])]
        told = _own_words(rest)
        if not told.get(language):
            told = _own_words(texts)
        wrong += language in told and max(told.values()) >= max(TOLD, TOLD_TIMES * told[language])
    return wrong


def _letters(text: str) -> str:
    return "".join(re.findall(r"[^\W_]", text))


def _own_words(texts: list[str]) -> dict[str, int]:
    """How many of the common words of each language these texts hold."""
    words = Counter(re.findall(r"[^\W\d_]+", "\n".join(texts).casefold()))
    return {name: sum(words[word] for word in own) for name, own in OWN_WORDS.items()}


def second_copy_share(first: list[str], second: list[str]) -> tuple[float, float]:
    """How far the second half of a file reads as its first half: the share of the words of the longer half that stand on
    the same page of the other in the same order, over all pages and for the least alike page."""
    shared = total = 0
    lowest = 1.0
    for a, b in zip(first, second):
        a, b = re.findall(r"\w+", a.casefold()), re.findall(r"\w+", b.casefold())
        longer = max(len(a), len(b))
        if not longer:
            continue
        same = sum(block.size for block in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks())
        shared, total = shared + same, total + longer
        lowest = min(lowest, same / longer)
    return (shared / total, lowest) if total else (0.0, 0.0)


def other_text(first: list[str], second: list[str]) -> str:
    """Why the second half of a file is not the same text as its first, or "": two amendments with one long justification
    pass the shares. Lines and pages that broke elsewhere change neither the letters and figures of a half nor its
    numbers; a page that holds those of its counterpart must hold them in the same order, and no page may both have
    numbers its counterpart lacks and lack numbers it has (a moved page break does only one of the two)."""
    def figures(words):
        return Counter(w for w in words if any(c.isdigit() for c in w))

    halves = [[re.findall(r"[^\W_]+", page.casefold()) for page in half] for half in (first, second)]
    for one, two in zip(*halves):
        a, b = "".join(one), "".join(two)
        if a != b and sorted(a) == sorted(b):
            return "a page holds the letters and figures of its counterpart in another order"
        if figures(one) - figures(two) and figures(two) - figures(one):
            return "a page holds other numbers than its counterpart"
    one, two = ([word for page in half for word in page] for half in halves)
    if sorted("".join(one)) != sorted("".join(two)):
        return "the two halves do not hold the same letters and figures"
    if figures(one) != figures(two):
        return "the two halves do not hold the same numbers"
    return ""


def verdict(text) -> Outcome:
    raw = outcome.load_copy(text.snapshot.sha256, text.document.code_raw)
    stored = method("pdfplumber (the stored text)", text.extractor_version, {"pages": text.page_count}, shares="the stored PDF file")
    body: dict[int, list[str]] = defaultdict(list)
    boxes: dict[int, list[tuple]] = defaultdict(list)
    edge: dict[int, list[str]] = defaultdict(list)  # header and footer, and everything on the first pages: characters only
    areas: dict[int, list[tuple]] = defaultdict(list)
    spoken: dict[int, list[tuple]] = defaultdict(list)  # page -> (text, language, x0, x1) of its body blocks
    held: dict[int, list[tuple]] = defaultdict(list)  # (text, box) of every block that is text: where the stored letters are
    margin_areas = 0  # not-text areas that are page headers or footers: left out as any other, counted apart
    for page, role, block, margin, language, *box in TextBlock.objects.filter(doc_text=text).order_by("order").values_list("page", "role", "text", "margin", "language", "x0", "top", "x1", "bottom"):
        if role == NOT_TEXT:
            areas[page].append(tuple(box))
            margin_areas += margin
            continue
        held[page].append((block, tuple(box)))
        if role in TEXT_ROLES and page > COVER_PAGES:
            printed = block.split("\n")
            spoken[page].append((block, language, box[0], box[2]))
            body[page].extend(printed)
            boxes[page].extend(line_boxes(tuple(box), len(printed)))
        else:
            edge[page].extend(block.split("\n"))
    again = text.second_copy_page
    areas_read = dict(areas)
    if again:  # the second copy has its areas at the same places of its pages
        areas_read |= {page + text.page_count: boxes_ for page, boxes_ in areas.items()}
    try:
        pages = pdfwords.read_document(raw, not_text=areas_read)
    except pdfwords.SecondReadError as exc:
        return unanswered([stored, method("PDFium", pdfwords.READER, None, str(exc))], "second-reader-failed", f"The second reader gives no text: {exc}")
    second = method("PDFium", pdfwords.READER, {"pages": len(pages)}, shares="the stored PDF file")
    expected = text.page_count * (2 if again else 1)
    if len(pages) != expected:
        said = f"{text.page_count} pages" + (f" of a file of {expected}" if again else "")
        return Outcome([stored, second], DISAGREE, f"The stored text has {said}, the second reader finds {len(pages)}.", abs(len(pages) - expected))
    twice_note, twice_detail = "", {}
    if again:
        halves = [p.text for p in pages[:text.page_count]], [p.text for p in pages[text.page_count:]]
        (share, lowest), other = second_copy_share(*halves), other_text(*halves)
        twice_detail = {"second_copy_from_page": again, "second_copy_share": round(share, 4), "second_copy_lowest_page": round(lowest, 4),
                        "second_copy_other_text": other}
        if again != text.page_count + 1 or share < TWICE_SHARE or lowest < TWICE_PAGE or other:
            return Outcome([stored, second], DISAGREE, f"The second reader does not confirm a second copy from page {again}: {share:.1%} of the words of the two halves "
                           f"match in order, and {lowest:.1%} on the least alike page" + (f"; {other}" if other else "") + ".", text.page_count, twice_detail)
        twice_note = (f" The file holds the document twice from page {again}: the second reader reads {share:.1%} of the words of the two copies alike, and only the "
                      "first copy was compared.")
        pages = pages[:text.page_count]
    total: Counter = Counter()
    left_out: Counter = Counter()
    differing, coded_pages, spot_pages = [], [], []
    for number, reading in enumerate(pages, start=1):
        tongue = other_language(spoken.get(number, []))
        page = pdfwords.compare_page(body.get(number, []), reading, characters_only=edge.get(number, []), boxes=boxes.get(number, []),
                                     blocks=held.get(number, []))
        stored_letters = sum(len(pdfwords.stored_letters(line)) for line in [*body.get(number, []), *edge.get(number, [])])
        total.update(characters=page.characters, only_stored=page.only_stored, only_second=page.only_second, lines=page.lines, apart=page.apart,
                     backwards=page.backwards, coded=page.coded, layered=page.layered, coded_second=reading.coded, in_not_text=reading.in_not_text,
                     readable_in_not_text=page.readable_unstored, stored_letters=stored_letters, spots_sideways=reading.sideways_spots,
                     cut=page.cut, spaces=page.spaces, signs=page.signs, tongues=tongue)
        left_out.update(reading.left_out)
        if page.coded or reading.coded or areas.get(number):
            coded_pages.append(number)
        if reading.spots:
            spot_pages.append(number)
        if page.only_stored or page.only_second or page.readable_unstored or page.apart or page.layered or page.cut or page.spaces or tongue:
            differing.append({"page": number, "only_stored": page.only_stored, "only_second": page.only_second, "readable_unstored": page.readable_unstored,
                              "lines": page.lines, "apart": page.apart, "backwards": page.backwards, "coded": page.coded, "layered": page.layered, "cut": page.cut, "spaces": page.spaces, "other_language": tongue})
    stored["answer"].update(characters=total["stored_letters"], lines=total["lines"])
    second["answer"].update(characters=total["characters"])
    # Letters PDFium reads with a Unicode value inside an area the stored text marks as not text, and that the stored text
    # does not hold at their place: the first way may have dropped readable text there, so they count as letters only the
    # second reading gives.
    odd = total["only_stored"] + total["only_second"] + total["readable_in_not_text"]
    broken = total["cut"] + total["spaces"] + total["tongues"]
    detail = {**twice_detail, "only_stored": total["only_stored"], "only_second": total["only_second"], "lines": total["lines"], "lines_apart": total["apart"],
              "lines_backwards": total["backwards"], "lines_layered": total["layered"], "lines_cut": total["cut"], "word_spaces": total["spaces"], "other_language": total["tongues"], "unknown_signs": total["signs"], "lines_coded": total["coded"], "pages_coded": len(coded_pages),
              "coded_page_numbers": coded_pages,
              "coded_second": total["coded_second"], "not_text_blocks": sum(len(a) for a in areas.values()), "not_text_margin": margin_areas,
              "in_not_text": total["in_not_text"],
              "readable_in_not_text": total["readable_in_not_text"], "left_out": dict(sorted(left_out.items())), "pages_with_layers": spot_pages[:20],
              "spots_sideways": total["spots_sideways"],
              "pages_differing": len(differing),
              "worst_pages": sorted(differing, key=lambda p: -(p["only_stored"] + p["only_second"] + p["readable_unstored"] + p["apart"] + p["layered"] + p["cut"] + p["spaces"] + p["other_language"]))[:10]}
    in_margin = f" ({margin_areas} of them in a page header or footer)" if margin_areas else ""
    named = ", ".join(map(str, coded_pages[:NAMED_PAGES])) + (f" and {len(coded_pages) - NAMED_PAGES} more" if len(coded_pages) > NAMED_PAGES else "")
    coded_note = (f" On {len(coded_pages)} page(s) (page{'s' if len(coded_pages) > 1 else ''} {named}) text is in a font that gives no letters ({total['coded']} stored line(s) with letters missing, "
                  f"{detail['not_text_blocks']} area(s) marked as not text{in_margin}, {total['coded_second']} glyph(s) without a letter in the second reading): "
                  "it was left out of both counts." if coded_pages else "") + twice_note
    if coded_pages and not total["characters"] and not total["stored_letters"] and not total["readable_in_not_text"]:
        return unanswered([stored, second], "coded-font", "Every page with text is in a font that gives no letters: neither reader can read it, and nothing is "
                          "left to compare." + coded_note, detail)
    if not odd and not total["apart"] and not broken:
        if total["layered"]:
            return unanswered([stored, second], "overlapping-layers", f"The only differences are {total['layered']} stored line(s) where two texts are drawn over "
                              f"each other (pages {', '.join(map(str, spot_pages[:20]))}): neither reader gives the text a person sees there." + coded_note, detail, total["layered"])
        return Outcome([stored, second], AGREE, "Both readers give the same letters and digits on every page, and after the first two pages every stored line of the "
                       "body stands as one run in the second reader's text or as one printed row, with its words parted as printed." + coded_note, 0, detail)
    within = odd <= TEXT_CHARACTERS * max(total["characters"], 1) and total["apart"] <= TEXT_LINES * max(total["lines"], 1) and not broken
    summary = (f"{total['only_stored']} letter(s) or digit(s) only in the stored text and {total['only_second']} only in the second reading, of {total['characters']}; "
               f"{total['apart']} of {total['lines']} stored lines do not stand as one run in the second reading"
               + (f", {total['backwards']} of them read backwards" if total["backwards"] else "")
               + (f"; {total['layered']} more where two texts are drawn over each other" if total["layered"] else "")
               + (f"; {total['cut']} place(s) where a printed line is cut at a word space" if total["cut"] else "")
               + (f"; {total['spaces']} place(s) where words are run together or cut" if total["spaces"] else "")
               + (f"; {total['tongues']} column(s) in another language than stored" if total["tongues"] else "")
               + (f"; {total['readable_in_not_text']} letter(s) or digit(s) the second reading reads in areas the stored text marks as not text"
                  if total["readable_in_not_text"] else "")
               + f"; {len(differing)} of {len(pages)} page(s) differ." + coded_note)
    return Outcome([stored, second], TOLERANCE if within else DISAGREE, summary, odd + total["apart"] + broken, detail)
