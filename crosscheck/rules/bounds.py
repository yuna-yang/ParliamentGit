"""The rules of the check "version-bounds": where a version of the text starts and ends in its document.

The first way (legislation.stagefinder, what the site shows) against the run of numbered articles, the wording shared
with another document of the dossier and, for government bills, the bookmarks of the PDF (crosscheck.bounds).
"""
from __future__ import annotations

from typing import Iterator

from legislation.bulktexts import version_documents
from legislation.models import TextBlock, TextPart, TextStage
from sources.models import Dossier

from .. import bounds, outcome
from ..models import AGREE, DISAGREE, TOLERANCE
from ..outcome import SHARES_BLOCKS, Outcome, Unit, method, unanswered

RULES = "bounds-rules-0.2"
REASONS = {
    "pointer": "the document only says that its text is that of another document",
    "pointer-not-stored": "the first way reads that the text is that of another document, and no version is stored for the document",
    "refused-at-store": "the first way locates a text, but it was refused when the dossier's versions were stored",
    "not-found": "the first way finds no version in the document (the row gives its reason)",
    "version-not-in-blocks": "the stored version names a paragraph that is not among the stored blocks",
    "amended-edge": "the only other way that gives paragraphs is the wording shared with another document, and the words where the text starts or ends are not shared: they were amended, or are not the text",
    "only-first-way": "no second way gives a first and last paragraph or the pages of the bill",
}

# Tolerances, each from the differences measured on legislature 56 on 2026-12-26 (README, "Verified").
# Blocks between the FIRST paragraphs two ways give. The article run starts at article 1 and the first way at the
# heading of the first division, which with its title in two languages is 4 blocks. Measured between those two ways
# over 647 documents: 0 blocks in 331, 1 in 1, 4 in 307, 5 in 3, and then 71 and more.
BOUNDS_START_BLOCKS = 6
# Blocks between the LAST paragraphs two ways give: none. Nothing printed explains a difference there. Between the first
# way and the article run the last paragraphs were the same in 620 of those 647 documents (1 block apart in 6, 3 in 1,
# 10 and more in 20). The shared wording ended 1 to 6 blocks away from the first way's end in 90 of 705 documents
# (earlier in 85): 4 blocks is a whole article in two languages, so at the end every difference is a disagreement for
# a person to look at.
BOUNDS_END_BLOCKS = 0
MIN_ALIGN_BLOCKS = 8  # an adopted document with fewer blocks behind its front pages only points to another document

FIRST_WAY = "headings and closing lines"
SHARED_WORDING = "wording shared with another document"


def units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    from legislation.stagefinder import FINDER_VERSION

    editors = set(TextStage.objects.filter(dossier__legislature=legislature, origin="editor").values_list("dossier_id", flat=True))
    for d in outcome.dossiers(legislature, dossier):
        if d.pk in editors:  # versions an editor declared were not found by a program
            continue
        docs = [doc for doc in version_documents(d) if hasattr(doc, "text")]
        if not docs:
            continue
        # What the first way located in a document: a version, or the text of a document that holds a part of the bill.
        stages = {p.document_id: p for p in TextPart.objects.filter(document__dossier=d)} | {s.document_id: s for s in d.text_stages.select_related("same_as__document")}
        held: dict[int, list] = {}

        def blocks_of(doc, held=held):
            if doc.pk not in held:
                held[doc.pk] = list(TextBlock.objects.filter(doc_text=doc.text, role="body").only("anchor", "page", "language", "text"))
            return held[doc.pk]

        texts = [(doc.code_raw, doc.text.snapshot.sha256, doc.text.extractor_version) for doc in docs]
        for doc in docs:
            stage = stages.get(doc.pk)
            located = None if stage is None else (stage.from_anchor, stage.to_anchor, pointed_to(stage), stage.finder_version)
            yield Unit(d, doc, doc.number, [FINDER_VERSION, bounds.ARTICLE_RUN, bounds.ALIGNMENT, bounds.BOOKMARKS, BOUNDS_START_BLOCKS, BOUNDS_END_BLOCKS, MIN_ALIGN_BLOCKS,
                                           doc.type_label, texts, located],
                       lambda d=d, doc=doc, docs=docs, stage=stage, blocks_of=blocks_of: verdict(d, doc, docs, stage, blocks_of))


def pointed_to(stage: TextStage | TextPart) -> str:
    """The number of the document whose text a version says it has; "" for a version or a part with its own text."""
    return stage.same_as.document.number if isinstance(stage, TextStage) and stage.same_as_id else ""


def verdict(dossier, doc, docs, stage, blocks_of) -> Outcome:
    from legislation.stagefinder import FINDER_VERSION, NotFound, find_in_adopted, find_in_main

    blocks = blocks_of(doc)
    index = {b.anchor: i for i, b in enumerate(blocks)}

    def shown(span: bounds.Span) -> dict:
        first, last = blocks[span.start], blocks[span.end]
        return {"from": first.anchor, "to": last.anchor, "from_page": first.page, "to_page": last.page, "from_index": span.start, "to_index": span.end,
                "from_text": bounds.one_line(first.text)[:90], "to_text": bounds.one_line(last.text)[:90]}

    spans: dict[str, bounds.Span] = {}
    methods = []
    pointer = ""
    no_first = ""  # the reason class when the first way gives no first and last paragraph
    # 1. the first way: what the site shows (the stored version), with the finder's own reason when there is none
    if stage is None:
        try:
            found = find_in_main(blocks, doc.type_label, dossier.title) if doc.is_main else find_in_adopted(blocks, dossier.legislature, dossier.number, doc.number)
            reason = ("the finder locates a text here, but no version is stored for the document: it was refused when the dossier's versions were "
                      "stored (see find_versions)" if not found.same_as else f"the finder reads that the text is that of document {found.same_as}, and no version is stored")
            no_first = "pointer-not-stored" if found.same_as else "refused-at-store"
        except NotFound as exc:
            reason = f"no version found: {exc}"
            no_first = "not-found"
        methods.append(method(FIRST_WAY, FINDER_VERSION, None, reason))
    elif pointed_to(stage):
        pointer = pointed_to(stage)
        methods.append(method(FIRST_WAY, stage.finder_version, {"same_as": pointer}))
    elif stage.from_anchor not in index or stage.to_anchor not in index:
        methods.append(method(FIRST_WAY, stage.finder_version, None, "the stored version names a paragraph that is not among the stored blocks"))
        no_first = "version-not-in-blocks"
    else:
        spans[FIRST_WAY] = bounds.Span(index[stage.from_anchor], index[stage.to_anchor])
        methods.append(method(FIRST_WAY, stage.finder_version, shown(spans[FIRST_WAY]), shares=SHARES_BLOCKS + "; the dating line that closes the text"))
    not_run = "not run: the document only says that its text is that of another document" if pointer else ""
    # 2. the run of numbered articles
    name = "run of numbered articles"
    try:
        if not_run:
            raise bounds.NoAnswer(not_run)
        spans[name] = bounds.by_article_run(blocks, needs_closing=doc.is_main)
        methods.append(method(name, bounds.ARTICLE_RUN, shown(spans[name]), shares=SHARES_BLOCKS + "; the dating line that closes the text"))
    except bounds.NoAnswer as exc:
        methods.append(method(name, bounds.ARTICLE_RUN, None, str(exc)))
    # 3. the wording of another document of the dossier
    name = SHARED_WORDING
    shared: bounds.Shared | None = None
    try:
        if not_run:
            raise bounds.NoAnswer(not_run)
        if doc.is_main:
            # Every adopted text: the first one may hold only some of the articles, or words a later one put back.
            others = [o for o in docs if not o.is_main and len(bounds.own_pages(blocks_of(o))) >= MIN_ALIGN_BLOCKS]
            if not others:
                raise bounds.NoAnswer("no adopted text of the dossier is stored with its own text")
        else:
            others = [o for o in docs if o.pk != doc.pk]
            if not others:
                raise bounds.NoAnswer("no other document of the dossier that prints the text is stored")
        shared = bounds.by_alignment(blocks, *(blocks_of(o) for o in others))
        spans[name] = shared.span
        ranges = {key: [blocks[lo].anchor, blocks[hi].anchor] for key, (lo, hi) in (("from_range", shared.first), ("to_range", shared.last)) if lo != hi}
        against = "document" + ("s " if len(others) > 1 else " ") + ", ".join(o.number for o in others)
        methods.append(method(name, bounds.ALIGNMENT, {**shown(spans[name]), **ranges, "aligned_with": against},
                              shares=SHARES_BLOCKS + "; the dating line that closes the text; with the run of articles, how the heading of an article 1 is read"))
    except bounds.NoAnswer as exc:
        methods.append(method(name, bounds.ALIGNMENT, None, str(exc)))
    # 4. the bookmarks of the PDF (government bills)
    pages = None
    if doc.is_main:
        name = "bookmarks of the PDF"
        try:
            if not_run:
                raise bounds.NoAnswer(not_run)
            raw = outcome.load_copy(doc.text.snapshot.sha256, doc.code_raw)
            try:
                marks, page_count = bounds.first_copy(*bounds.read_bookmarks(raw), doc.text.second_copy_page)
            except Exception as exc:  # PDFium raises its own error type on a file it cannot open
                if type(exc).__name__ != "PdfiumError":
                    raise
                raise bounds.NoAnswer(f"PDFium cannot open the file: {exc}") from exc
            pages = bounds.bill_pages(marks, page_count)
            methods.append(method(name, bounds.BOOKMARKS, {"first_page": pages[0], "last_page": pages[1]}, shares="the stored PDF file"))
        except bounds.NoAnswer as exc:
            methods.append(method(name, bounds.BOOKMARKS, None, str(exc)))

    if pointer:
        return unanswered(methods, "pointer", f"The document says its text is that of document {pointer}; there is no first and last paragraph to compare.")
    # A bookmark answers with pages, never with a paragraph: it is counted apart from the methods that give paragraphs,
    # and what it can say is only that a text starts on the first page of the part marked as the bill and ends inside it.
    answered = len(spans) + (pages is not None)
    if FIRST_WAY not in spans:
        others = [s for n, s in spans.items()]
        tail = ("No other way answered." if not others else "One other way answered." if len(others) == 1 else
                "The two other ways give the same first and last paragraph." if others[0] == others[1] else "The two other ways answer differently.")
        return unanswered(methods, no_first, f"The first way gives no first and last paragraph ({methods[0]['reason']}). {tail}")
    if answered < 2:
        return unanswered(methods, "only-first-way", "Only the first way answered.")

    def beside(point: int, allowed: tuple[int, int]) -> int:
        """How far the nearest paragraph the shared wording allows stands from this one; 0 when it allows this one."""
        return min(max(point, allowed[0]), allowed[1]) - point

    def from_first(name: str) -> list[int]:
        if name == SHARED_WORDING:
            return [beside(first.start, shared.first), beside(first.end, shared.last)]
        return [spans[name].start - first.start, spans[name].end - first.end]

    def apart(group: dict) -> tuple[int, int]:
        points = [s for n, s in group.items() if n != SHARED_WORDING]
        if not points:
            return 0, 0
        starts, ends = [s.start for s in points], [s.end for s in points]
        start, end = max(starts) - min(starts), max(ends) - min(ends)
        if SHARED_WORDING in group:  # a range contradicts a paragraph outside it, and says nothing for one inside it
            start = max(start, *(abs(beside(s, shared.first)) for s in starts))
            end = max(end, *(abs(beside(e, shared.last)) for e in ends))
        return start, end

    def on_pages(group: dict) -> bool:
        """Whether each answer starts on the first page the bookmark gives and ends inside its pages; a range, whether it holds such paragraphs."""
        if pages is None:
            return True
        edges = [((s.start, s.start), (s.end, s.end)) if n != SHARED_WORDING else (shared.first, shared.last) for n, s in group.items()]
        return all(blocks[lo].page <= pages[0] <= blocks[hi].page and blocks[to_lo].page <= pages[1] and pages[0] <= blocks[to_hi].page for (lo, hi), (to_lo, to_hi) in edges)

    first = spans[FIRST_WAY]
    open_first, open_last = (shared is not None and lo != hi for lo, hi in ((shared.first, shared.last) if shared else ((0, 0), (0, 0))))
    # The tolerance at the start is for headings one way counts and another does not. A range holds those already.
    outside = open_first and beside(first.start, shared.first) != 0

    def near(group: dict) -> bool:
        start, end = apart(group)
        return start <= BOUNDS_START_BLOCKS and end <= BOUNDS_END_BLOCKS and not (outside and {FIRST_WAY, SHARED_WORDING} <= group.keys())

    def settles(group: dict) -> bool:
        """Whether two methods of the group give its paragraphs; one that leaves an edge open gives none there."""
        return near(group) and len(group) - (SHARED_WORDING in group and (open_first or open_last)) > 1
    start, end = apart(spans)
    inside = on_pages(spans)
    against = {name: from_first(name) for name in spans if name != FIRST_WAY}
    beyond = sorted(name for name, (ds, de) in against.items() if abs(ds) > BOUNDS_START_BLOCKS or abs(de) > BOUNDS_END_BLOCKS
                    or (outside and name == SHARED_WORDING))
    detail = {"against_first": against, "beyond_tolerance": beyond, "starts_apart": start, "ends_apart": end, "inside_bookmark": None if pages is None else inside,
              "paragraph_methods": len(spans), "pages_only": False}
    # What the shared wording leaves open: an edge for which it allows more than one paragraph, the first way's among them.
    # That its run stops at that very paragraph is no confirmation: the words behind it are not shared, whoever wrote them.
    left_open = ""
    unconfirmed = [hi - lo if SHARED_WORDING in spans and lo <= point <= hi else 0
                   for point, (lo, hi) in ((first.start, shared.first), (first.end, shared.last))] if shared else [0, 0]
    if any(unconfirmed):
        detail["paragraph_methods"] = len(spans) - 1
        detail["unconfirmed_blocks"] = unconfirmed
        where = " and ".join(what for what, blocks_open in zip(("starts", "ends"), unconfirmed) if blocks_open)
        edge = " and ".join(what for what, blocks_open in zip(("first", "last"), unconfirmed) if blocks_open)
        left_open = (f" The {SHARED_WORDING} cannot say where the text {where}, because the words there are not shared: it allows the {edge} paragraph "
                     "the first way gives and does not confirm it.")
        if len(spans) == 2 and start == end == 0 and inside:
            return unanswered(methods, "amended-edge", "No run of articles was read to compare with." + left_open + ("" if pages is None else
                              f" The PDF's bookmark puts the bill on pages {pages[0]} to {pages[1]}, where the first way's text lies; it gives no paragraph."), detail)
    if len(spans) == 1:  # the first way and the bookmark alone: pages were compared, no paragraph was
        detail["pages_only"] = True
        if inside:
            return Outcome(methods, TOLERANCE, f"No other method gives paragraphs. The PDF's bookmark puts the bill on pages {pages[0]} to {pages[1]}: the first way's text "
                           "starts on the first of them and ends within them. A bookmark gives pages, not paragraphs: no method confirms the first or the last "
                           "paragraph.", 0, detail)
        return Outcome(methods, DISAGREE, f"No other method gives paragraphs. The PDF's bookmark puts the bill on pages {pages[0]} to {pages[1]}, and the first way's text "
                       f"(pages {blocks[first.start].page} to {blocks[first.end].page}) does not start on the first of them and end within them.", BOUNDS_START_BLOCKS + 1, detail)
    if start == end == 0 and inside:
        return Outcome(methods, AGREE, f"{len(spans) - bool(left_open)} methods give the same first and last paragraph.{left_open}" + ("" if pages is None else
                       f" The PDF's bookmark puts the bill on pages {pages[0]} to {pages[1]}: the text starts on the first of them and ends within them (pages, not paragraphs)."),
                       0, detail)

    def moved(by: int, what: str) -> str:
        return f"{what} {abs(by)} block{'s' if abs(by) != 1 else ''} {'later' if by > 0 else 'earlier'}"

    parts = []
    for name, (ds, de) in against.items():
        if left_open and name == SHARED_WORDING and not ds and not de:
            continue
        differs = [moved(by, what) for by, what in ((ds, "starts"), (de, "ends")) if by]
        parts.append(f"the {name} {' and '.join(differs)}" if differs else f"the {name} gives the same first and last paragraph")
    summary = (f"Against the first way: {'; '.join(parts)}." if parts else "") + left_open
    if pages is not None:
        summary += (f" The PDF's bookmark puts the bill on pages {pages[0]} to {pages[1]}" + (", where every answer starts and within which every answer ends." if inside else
                    ", and not every answer starts on the first of them and ends within them."))
    result = TOLERANCE if near(spans) and inside else DISAGREE
    summary += f" Tolerance: {BOUNDS_START_BLOCKS} blocks at the start, none at the end{', and none beyond a range' if outside else ''}."
    if result == DISAGREE and answered > 2:
        # The one method without which the others agree within the tolerance, when there is exactly one such method.
        rest = {n: {k: v for k, v in spans.items() if k != n} for n in spans}
        alone = [n for n in spans if settles(rest[n]) and on_pages(rest[n])]
        if pages is not None and settles(spans):
            alone.append("bookmarks of the PDF")
        if len(alone) == 1:
            detail["alone"] = alone[0]
            summary += f" Without the {alone[0]} the other methods agree within the tolerance."
    return Outcome(methods, result, summary.strip(), max(start, end, 0 if inside else BOUNDS_START_BLOCKS + 1), detail)
