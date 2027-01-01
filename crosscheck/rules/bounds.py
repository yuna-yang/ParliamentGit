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
from ..outcome import SHARES_BLOCKS, TEXT_ROLES, Outcome, Unit, method, unanswered

RULES = "bounds-rules-0.7"
# Where the methods agree on the last paragraph and all of them take it from one and the same thing: agreement, and no
# confirmation by a second method. Counted apart (detail["last_paragraph_rests_on"]).
RESTS_ON = {
    "end-of-document": "the document prints no closing line and no annex, no other stored version ends with the same paragraph, and every method takes the last paragraph for the end of the text",
    "end-of-another-document": "the document prints no closing line and no annex, and the other document that ends with the same paragraph prints none either: both are taken to end with their last paragraph",
    "annex-heading": "every method stops at the heading of the annex behind the text, and no other stored version ends with the same paragraph at a mark of another kind",
}
REASONS = {
    "pointer": "the document only says that its text is that of another document",
    "ambiguous-pointer": "the document says that its text is that of another document, and does not name exactly one document of its dossier",
    "partial-pointer": "the document holds only some articles of the bill and prints none of them: it refers to pages of another document",
    "target-has-no-text": "the document says that its text is that of another document, of which no version is stored",
    "pointer-not-stored": "the first way reads that the text is that of another document, which has a version, and no version is stored for the document",
    "refused-at-store": "the first way locates a text, but it was refused when the dossier's versions were stored",
    "no-text-heading": "the document is of a kind (a report of hearings, say) in which the first way knows no heading that opens a text",
    "not-found": "the first way finds no version in the document (the row gives its reason)",
    "version-not-in-blocks": "the stored version names a paragraph that is not among the stored blocks",
    "amended-edge": "the only other way that gives paragraphs is the wording shared with another document, and the words where the text starts or ends are not shared: they were amended, or are not the text",
    "numbering-jump": "the printed numbers of the articles skip one or more, so the run of articles stops there, and the wording shared with another document leaves the first or the last paragraph open",
    "rewritten-resolution": "a text without numbered articles that shares its wording with no other document of the dossier: it was rewritten, and nothing else marks its edges",
    "only-first-way": "no second way gives a first and last paragraph or the pages of the bill",
}

# No tolerance, at the start or at the end: every way counts the headings of the first division, and nothing printed
# explains a difference. Four blocks are a whole article in two languages.
MIN_ALIGN_BLOCKS = 8  # an adopted document with fewer blocks behind its front pages only points to another document

FIRST_WAY = "headings and closing lines"
SHARED_WORDING = "wording shared with another document"
REQUESTS = "run of recitals and requests"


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
        bills: dict[int, bounds.Bill | None] = {}

        def blocks_of(doc, held=held):
            if doc.pk not in held:
                held[doc.pk] = list(TextBlock.objects.filter(doc_text=doc.text, role__in=TEXT_ROLES).only("anchor", "page", "language", "text"))
            return held[doc.pk]

        def bill_of(main, bills=bills, blocks_of=blocks_of):
            """The bill of a main document and what stands behind it; None when it is not stored or its articles do not say where the bill ends."""
            if main is None:
                return None
            if main.pk not in bills:
                try:
                    bills[main.pk] = bounds.Bill(blocks_of(main))
                except bounds.NoAnswer:
                    bills[main.pk] = None
            return bills[main.pk]

        texts = [(doc.code_raw, doc.is_main, doc.text.snapshot.sha256, doc.text.extractor_version) for doc in docs]
        # Another document confirms an end by its own version, so every version of the dossier is an input of each row.
        ends = sorted((s.document_id, s.from_anchor, s.to_anchor) for s in stages.values())
        for doc in docs:
            stage = stages.get(doc.pk)
            located = sorted(stages) if stage is None else (stage.from_anchor, stage.to_anchor, pointed_to(stage), stage.finder_version)
            yield Unit(d, doc, doc.number, [FINDER_VERSION, bounds.ARTICLE_RUN, bounds.REQUEST_RUN, bounds.ALIGNMENT, bounds.BOOKMARKS, MIN_ALIGN_BLOCKS,
                                           doc.type_label, texts, ends, located],
                       lambda d=d, doc=doc, docs=docs, stage=stage, blocks_of=blocks_of, bill_of=bill_of, stages=stages: verdict(d, doc, docs, stage, blocks_of, bill_of, stages))


def pointed_to(stage: TextStage | TextPart) -> str:
    """The number of the document whose text a version says it has; "" for a version or a part with its own text."""
    return stage.same_as.document.number if isinstance(stage, TextStage) and stage.same_as_id else ""


def verdict(dossier, doc, docs, stage, blocks_of, bill_of, stages) -> Outcome:
    from legislation.stagefinder import FINDER_VERSION, NotFound, find_in_adopted, find_in_main, own_blocks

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
            target = next((o for o in docs if o.number == found.same_as), None)
            no_first = "refused-at-store" if not found.same_as else "pointer-not-stored" if target and target.pk in stages else "target-has-no-text"
        except NotFound as exc:
            reason = f"no version found: {exc}"
            no_first = exc.code  # one of legislation.stagefinder.REFUSALS, each a reason above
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
    # An annex behind an adopted text, which no line closes: the two next ways read the text before it.
    marks = {} if doc.is_main or pointer else bounds.annex_marks(blocks, bill_of(next((o for o in docs if o.is_main), None)))
    annex = min(marks.values(), default=None)
    text = blocks[:annex]
    before_annex = {} if annex is None else {"annex_from": blocks[annex].anchor}
    shares_annex = "" if annex is None else "; where the annex behind the text starts"
    no_articles = not_shared = jump = False
    # 2. the run of numbered articles; in a report, that of the recitals and requests of the resolution it prints
    report = doc.is_main and doc.type_label.upper().startswith("VERSLAG")
    name = REQUESTS if report else "run of numbered articles"
    try:
        if not_run:
            raise bounds.NoAnswer(not_run)
        spans[name] = bounds.by_requests(text) if report else bounds.by_article_run(text, needs_closing=doc.is_main)
        methods.append(method(name, bounds.REQUEST_RUN if report else bounds.ARTICLE_RUN, {**shown(spans[name]), **before_annex},
                              shares=SHARES_BLOCKS + ("; the section of the report behind the text" if report else "; the dating line that closes the text" + shares_annex)))
    except bounds.NoAnswer as exc:
        no_articles, jump = isinstance(exc, bounds.NoArticles), isinstance(exc, bounds.NumberingJump)
        methods.append(method(name, bounds.REQUEST_RUN if report else bounds.ARTICLE_RUN, None, str(exc)))
    # 3. the wording of another document of the dossier
    name = SHARED_WORDING
    shared: bounds.Shared | None = None
    others = []
    try:
        if not_run:
            raise bounds.NoAnswer(not_run)
        if doc.is_main:
            # Every adopted text: the first one may hold only some of the articles, or words a later one put back.
            others = [o for o in docs if not o.is_main and len(bounds.own_pages(blocks_of(o))) >= MIN_ALIGN_BLOCKS]
            if not others:
                raise bounds.NoAnswer("no adopted text of the dossier is stored with its own text")
        else:
            others = [o for o in docs if o.pk != doc.pk and len(bounds.own_pages(blocks_of(o))) >= MIN_ALIGN_BLOCKS]
            if not others:
                raise bounds.NoAnswer("no other document of the dossier that prints the text is stored")
        shared = bounds.by_alignment(text, *(blocks_of(o) for o in others))
        spans[name] = shared.span
        ranges = {key: [blocks[lo].anchor, blocks[hi].anchor] for key, (lo, hi) in (("from_range", shared.first), ("to_range", shared.last)) if lo != hi}
        against = "document" + ("s " if len(others) > 1 else " ") + ", ".join(o.number for o in others)
        methods.append(method(name, bounds.ALIGNMENT, {**shown(spans[name]), **ranges, **before_annex, "aligned_with": against},
                              shares=SHARES_BLOCKS + "; the dating line that closes the text; with the run of articles, how the heading of an article 1 is read" + shares_annex))
    except bounds.NoAnswer as exc:
        not_shared = isinstance(exc, bounds.NotShared)
        methods.append(method(name, bounds.ALIGNMENT, None, str(exc)))
    # 4. the bookmarks of the PDF (government bills)
    pages = None
    if doc.is_main:
        name = "bookmarks of the PDF"
        try:
            if not_run:
                raise bounds.NoAnswer(not_run)
            if len(bills := bounds.numbered_bills(blocks)) > 1:
                raise bounds.NoAnswer(f"the file holds {len(bills)} numbered bills, and its bookmarks do not say which one is this dossier's")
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
    if answered < 2 and no_articles and not_shared:
        return unanswered(methods, "rewritten-resolution", "Only the first way answered: the text has no numbered articles, and no other document of the dossier shares its wording.")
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

    def settles(group: dict) -> bool:
        """Whether two methods of the group give its paragraphs; one that leaves an edge open gives none there."""
        return apart(group) == (0, 0) and len(group) - (SHARED_WORDING in group and (open_first or open_last)) > 1

    start, end = apart(spans)
    inside = on_pages(spans)
    against = {name: from_first(name) for name in spans if name != FIRST_WAY}
    differing = sorted(name for name, (ds, de) in against.items() if ds or de)
    detail = {"against_first": against, "beyond_tolerance": differing, "starts_apart": start, "ends_apart": end, "inside_bookmark": None if pages is None else inside,
              "paragraph_methods": len(spans), "pages_only": False}
    # What the shared wording leaves open: an edge for which it allows more than one paragraph, the first way's among them.
    # That its run stops at that very paragraph is no confirmation: the words behind it are not shared, whoever wrote them.
    left_open = ""
    open_edge = False
    unconfirmed = [hi - lo if SHARED_WORDING in spans and lo <= point <= hi else 0
                   for point, (lo, hi) in ((first.start, shared.first), (first.end, shared.last))] if shared else [0, 0]
    if any(unconfirmed):
        detail["paragraph_methods"] = len(spans) - 1
        detail["unconfirmed_blocks"] = unconfirmed
        open_edge = True
        where = " and ".join(what for what, blocks_open in zip(("starts", "ends"), unconfirmed) if blocks_open)
        edge = " and ".join(what for what, blocks_open in zip(("first", "last"), unconfirmed) if blocks_open)
        left_open = (f" The {SHARED_WORDING} cannot say where the text {where}, because the words there are not shared: it allows the {edge} paragraph "
                     "the first way gives and does not confirm it.")
        if len(spans) == 2 and start == end == 0 and inside:
            return unanswered(methods, "numbering-jump" if jump else "amended-edge", (f"{methods[1]['reason'][0].upper()}{methods[1]['reason'][1:]}." if jump else
                              f"No {methods[1]['name'].replace('numbered ', '')} was read to compare with.") + left_open + ("" if pages is None else
                              f" The PDF's bookmark puts the bill on pages {pages[0]} to {pages[1]}, where the first way's text lies; it gives no paragraph."), detail)

    def ended(other) -> str:
        """What closes the stored version of another document that ends with the same last paragraph; "" when it ends otherwise or has no text of its own."""
        version = stages.get(other.pk)
        if version is None or pointed_to(version):
            return ""
        of = blocks_of(other)
        at = {block.anchor: i for i, block in enumerate(of)}
        if version.from_anchor not in at or version.to_anchor not in at:
            return ""
        return bounds.ends_alike(blocks, first.end, of, (at[version.from_anchor], at[version.to_anchor]))

    def last_paragraph_rests(last: int) -> str:
        """What the agreement on the last paragraph rests on, where that is not two methods with marks of their own; noted in detail."""
        at_annex = annex is not None and not any(bounds.words(b.text) and not bounds.is_stray(b.text) for b in blocks[last + 1:annex])
        given = ["closing line"] if REQUESTS in spans else []  # the run ends with the last request, the first way at the next section
        if (run := spans.get("run of numbered articles")) is not None:
            given.append("closing line" if run.ends else "annex" if at_annex else "end of document")
        if SHARED_WORDING in spans and not unconfirmed[1]:
            # The words another document holds say where a text ends only with a line that closes it here, or where it ends there too.
            given.append("annex" if at_annex else "closing line" if bounds.closes(blocks, last) == "line" else "end of document")
        said = ""
        # Another version that ends there too confirms it when something else closes that version, also where the shared wording leaves the end open.
        weak = ""
        if "closing line" not in given and (alike := {o.number: mark for o in others if (mark := ended(o))}):
            here = "heading" if at_annex else "end"
            like = next((number for number, mark in alike.items() if mark != here), "")
            weak = "" if like else next(iter(alike))
            detail["ends_like"] = like or weak
            said = f" Document {like or weak} ends with the same paragraph."
            given += ["another text"] if like else []
        if given.count("annex") == 2:
            detail["annex_counts_once"] = True
            said += f" The run of articles and the {SHARED_WORDING} stop before the annex by one rule: for the last paragraph they count as one method."
        if "closing line" in given or "another text" in given or ("annex" in given and any(at == annex for mark, at in marks.items() if mark != "heading")):
            return said
        key = "annex-heading" if "annex" in given else "end-of-another-document" if weak else "end-of-document"
        detail["last_paragraph_rests_on"] = key
        return said + f" No second method confirms the last paragraph: {RESTS_ON[key]}."

    if len(spans) == 1:  # the first way and the bookmark alone: pages were compared, no paragraph was
        detail["pages_only"] = True
        if inside:
            return Outcome(methods, TOLERANCE, f"No other method gives paragraphs. The PDF's bookmark puts the bill on pages {pages[0]} to {pages[1]}: the first way's text "
                           "starts on the first of them and ends within them. A bookmark gives pages, not paragraphs: no method confirms the first or the last "
                           "paragraph.", 0, detail)
        return Outcome(methods, DISAGREE, f"No other method gives paragraphs. The PDF's bookmark puts the bill on pages {pages[0]} to {pages[1]}, and the first way's text "
                       f"(pages {blocks[first.start].page} to {blocks[first.end].page}) does not start on the first of them and end within them.", 1, detail)
    # Where the text ends in each language: of the stored version, as the site gives it, and of the run of articles.
    run = spans.get("run of numbered articles")
    apart_by_language, inner = [], []
    if start == end == 0 and run is not None and run.ends and not isinstance(stage, TextPart):
        held = blocks[first.start:first.end + 1]
        names = {"nl": "Dutch", "fr": "French"}
        detail["ends_by_language"] = {}
        if len(run.ends) == 1 and {block.language for block in held} >= {"nl", "fr"}:
            other = next(name for language, name in names.items() if language != run.ends[0][0])
            detail["one_language"] = run.ends[0][0]
            left_open += f" No run of articles closed by a dating line was read in {other}, so the end of the text was not compared in that language."
        for language, at in run.ends:
            if blocks[at].language != language:  # no paragraph of its own under the last heading
                continue
            own = own_blocks(held, doc.is_main, language)
            given = {block.anchor for block, _ in own}
            inner += [block.anchor for block in held if block.language == language and block.anchor not in given and block.text.strip()]
            last = next((block.anchor for block, _ in reversed(own) if block.language == language), "")
            detail["ends_by_language"][language] = [last, blocks[at].anchor]
            if last != blocks[at].anchor:
                apart_by_language.append(f"in {names[language]} the stored version ends at {last or 'no paragraph'} and the run of articles at {blocks[at].anchor}")
    if inner:
        detail["left_out"] = inner
        left_open += (f" Inside the stored range {', '.join(inner)} {'is' if len(inner) == 1 else 'are'} no text of the bill (a dating line or a formula), and the site leaves "
                      f"{'it' if len(inner) == 1 else 'them'} out.")
    if apart_by_language:
        return Outcome(methods, DISAGREE, f"The methods give the same first and last paragraph, but {'; '.join(apart_by_language)}.{left_open}", 1, detail)
    if start == end == 0 and inside:
        rests = last_paragraph_rests(first.end)
        return Outcome(methods, AGREE, f"{len(spans) - open_edge} methods give the same first and last paragraph.{left_open}{rests}" + ("" if pages is None else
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
    if answered > 2:
        # The one method without which the others agree, when there is exactly one such method.
        rest = {n: {k: v for k, v in spans.items() if k != n} for n in spans}
        alone = [n for n in spans if settles(rest[n]) and on_pages(rest[n])]
        if pages is not None and settles(spans):
            alone.append("bookmarks of the PDF")
        if len(alone) == 1:
            detail["alone"] = alone[0]
            summary += f" Without the {alone[0]} the other methods agree."
    return Outcome(methods, DISAGREE, summary.strip(), max(start, end, 0 if inside else 1), detail)
