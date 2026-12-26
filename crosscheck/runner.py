"""Run the cross-checks over what is stored and keep what each method answered.

Every check asks one question of one dossier or document in two or more ways written apart (see the module of each
way for what the ways share) and stores the answers side by side with a verdict:

* agree: every method that answered gives the same answer;
* tolerance: they differ by no more than the tolerance stated for the check (never counted as agreement);
* disagree: they differ by more: a person has to look;
* unanswered: the first way gave no answer, or no second way did, so nothing was compared.

The check of a dossier page against rules has one source and no second method. Its rows are not agreement of methods
and have verdicts of their own: holds (no rule that could be tested is broken) and broken.

Nothing here asks the official site for anything: the inputs are stored rows and the stored copies of the PDFs. A
unit (one dossier or document under one check) is computed in a transaction of its own and skipped when the row it
has was made from the same inputs by the same method versions, so a run can be stopped and started again.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Callable, Iterator

from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone

from legislation.bulktexts import is_adopted_text, version_documents
from legislation.models import ChangeSummary, DocumentText, SheetReading, TextBlock, TextStage
from sources import archive
from sources.models import Document, Dossier

from . import bounds, counts, facts, parts, pdfwords, sheets, signatories
from .models import AGREE, BROKEN, DISAGREE, HOLDS, TOLERANCE, UNANSWERED, CrossCheck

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
# Share of a document's letters and digits that only one reader gives, and share of its stored lines that do not
# stand as one run in the second reader's text.
TEXT_CHARACTERS = 0.001
TEXT_LINES = 0.01
# Paragraphs by which the unordered count may exceed the count in reading order: the larger of 2 and this share of
# the paragraphs of the two versions together.
COUNT_SHARE = 0.02
# The first two pages are compared on their characters only. On the cover the name of the house is set in capitals of two
# sizes, which the file holds apart from the rest of their words, and the page behind it is a table of abbreviations: in
# a sample of 70 documents these were the two lines that did not stand as one run in nearly every document. So are the
# header and footer of every page: the first reader gives the page number twice in many documents ("33" on page 3).
COVER_PAGES = 2
RUNNER = "cross-check-0.2"  # the rules that turn the methods' answers into a verdict; part of every digest
MIN_ALIGN_BLOCKS = 8  # an adopted document with fewer blocks after its first two pages only points to another document


class CouldNotRun(Exception):
    """A unit could not be computed for a reason that is the installation's, not the document's (a stored copy is missing)."""


@dataclass
class Outcome:
    methods: list
    verdict: str
    summary: str = ""
    measure: int = 0
    detail: dict = field(default_factory=dict)


@dataclass
class Unit:
    dossier: Dossier
    document: Document | None
    key: str
    inputs: list  # everything the outcome depends on, for the digest
    compute: Callable[[], Outcome]


def method(name: str, version: str, answer=None, reason: str = "", shares: str = "") -> dict:
    return {"name": name, "version": version, "answer": answer, "reason": reason, "shares": shares}


def _load(digest: str, what: str) -> bytes:
    try:
        return archive.load(digest)
    except archive.ArchiveError as exc:
        raise CouldNotRun(f"the stored copy of {what} cannot be read: {exc}") from exc


def unit_key(doc: Document) -> str:
    """The key of a unit about one document. A dossier page can list several documents of the other house under one
    number (eleven Senate documents numbered 001 on one page of legislature 56): those are told apart by their full
    code, which is unique within a dossier; the house's own documents keep their number."""
    return doc.number if doc.body == doc.dossier.chamber else doc.code_raw


def _dossiers(legislature: int, dossier: Dossier | None):
    rows = Dossier.objects.filter(legislature=legislature) if dossier is None else Dossier.objects.filter(pk=dossier.pk)
    rows = rows.prefetch_related(Prefetch("documents", queryset=Document.objects.select_related("text__snapshot")))
    return sorted(rows, key=lambda d: (int(d.number) if d.number.isdigit() else 0, d.number))


# ---------------------------------------------------------------- where a version starts and ends

FIRST_WAY = "headings and closing lines"
SHARES_BLOCKS = "the stored blocks of the document (one PDF reader)"


def _bounds_units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    from legislation.stagefinder import FINDER_VERSION

    editors = set(TextStage.objects.filter(dossier__legislature=legislature, origin="editor").values_list("dossier_id", flat=True))
    for d in _dossiers(legislature, dossier):
        if d.pk in editors:  # versions an editor declared were not found by a program
            continue
        docs = [doc for doc in version_documents(d) if hasattr(doc, "text")]
        if not docs:
            continue
        stages = {s.document_id: s for s in d.text_stages.select_related("same_as__document")}
        held: dict[int, list] = {}

        def blocks_of(doc, held=held):
            if doc.pk not in held:
                held[doc.pk] = list(TextBlock.objects.filter(doc_text=doc.text, role="body").only("anchor", "page", "language", "text"))
            return held[doc.pk]

        texts = [(doc.code_raw, doc.text.snapshot.sha256, doc.text.extractor_version) for doc in docs]
        for doc in docs:
            stage = stages.get(doc.pk)
            located = None if stage is None else (stage.from_anchor, stage.to_anchor, stage.same_as.document.number if stage.same_as_id else "", stage.finder_version)
            yield Unit(d, doc, doc.number, [FINDER_VERSION, bounds.ARTICLE_RUN, bounds.ALIGNMENT, bounds.BOOKMARKS, BOUNDS_START_BLOCKS, BOUNDS_END_BLOCKS, MIN_ALIGN_BLOCKS,
                                           doc.type_label, texts, located],
                       lambda d=d, doc=doc, docs=docs, stage=stage, blocks_of=blocks_of: _bounds(d, doc, docs, stage, blocks_of))


def _bounds(dossier, doc, docs, stage, blocks_of) -> Outcome:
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
    # 1. the first way: what the site shows (the stored version), with the finder's own reason when there is none
    if stage is None:
        try:
            found = find_in_main(blocks, doc.type_label) if doc.is_main else find_in_adopted(blocks, dossier.legislature, dossier.number, doc.number)
            reason = ("the finder locates a text here, but no version is stored for the document: it was refused when the dossier's versions were "
                      "stored (see find_versions)" if not found.same_as else f"the finder reads that the text is that of document {found.same_as}, and no version is stored")
        except NotFound as exc:
            reason = f"no version found: {exc}"
        methods.append(method(FIRST_WAY, FINDER_VERSION, None, reason))
    elif stage.same_as_id:
        pointer = stage.same_as.document.number
        methods.append(method(FIRST_WAY, stage.finder_version, {"same_as": pointer}))
    elif stage.from_anchor not in index or stage.to_anchor not in index:
        methods.append(method(FIRST_WAY, stage.finder_version, None, "the stored version names a paragraph that is not among the stored blocks"))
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
    name = "wording shared with another document"
    try:
        if not_run:
            raise bounds.NoAnswer(not_run)
        if doc.is_main:
            other = next((o for o in docs if not o.is_main and sum(1 for b in blocks_of(o) if b.page > bounds.FRONT_PAGES) >= MIN_ALIGN_BLOCKS), None)
            if other is None:
                raise bounds.NoAnswer("no adopted text of the dossier is stored with its own text")
            spans[name] = bounds.by_alignment(blocks, blocks_of(other), in_order=True)
            against = f"document {other.number}"
        else:
            others = [o for o in docs if o.pk != doc.pk]
            if not others:
                raise bounds.NoAnswer("no other document of the dossier that prints the text is stored")
            spans[name] = bounds.by_alignment(blocks, [b for o in others for b in blocks_of(o)])
            against = "document" + ("s " if len(others) > 1 else " ") + ", ".join(o.number for o in others)
        methods.append(method(name, bounds.ALIGNMENT, {**shown(spans[name]), "aligned_with": against}, shares=SHARES_BLOCKS))
    except bounds.NoAnswer as exc:
        methods.append(method(name, bounds.ALIGNMENT, None, str(exc)))
    # 4. the bookmarks of the PDF (government bills)
    pages = None
    if doc.is_main:
        name = "bookmarks of the PDF"
        try:
            if not_run:
                raise bounds.NoAnswer(not_run)
            raw = _load(doc.text.snapshot.sha256, doc.code_raw)
            try:
                marks, page_count = bounds.read_bookmarks(raw)
            except Exception as exc:  # PDFium raises its own error type on a file it cannot open
                if type(exc).__name__ != "PdfiumError":
                    raise
                raise bounds.NoAnswer(f"PDFium cannot open the file: {exc}") from exc
            pages = bounds.bill_pages(marks, page_count)
            methods.append(method(name, bounds.BOOKMARKS, {"first_page": pages[0], "last_page": pages[1]}, shares="the stored PDF file"))
        except bounds.NoAnswer as exc:
            methods.append(method(name, bounds.BOOKMARKS, None, str(exc)))

    if pointer:
        return Outcome(methods, UNANSWERED, f"The document says its text is that of document {pointer}; there is no first and last paragraph to compare.")
    # A bookmark answers with pages, never with a paragraph: it is counted apart from the methods that give paragraphs,
    # and what it can say is only that a text starts on the first page of the part marked as the bill and ends inside it.
    answered = len(spans) + (pages is not None)
    if FIRST_WAY not in spans:
        others = [s for n, s in spans.items()]
        tail = ("No other way answered." if not others else "One other way answered." if len(others) == 1 else
                "The two other ways give the same first and last paragraph." if others[0] == others[1] else "The two other ways answer differently.")
        return Outcome(methods, UNANSWERED, f"The first way gives no first and last paragraph ({methods[0]['reason']}). {tail}")
    if answered < 2:
        return Outcome(methods, UNANSWERED, "Only the first way answered.")

    def apart(group: dict) -> tuple[int, int]:
        starts, ends = [s.start for s in group.values()], [s.end for s in group.values()]
        return max(starts) - min(starts), max(ends) - min(ends)

    def on_pages(group: dict) -> bool:
        return pages is None or all(blocks[s.start].page == pages[0] and pages[0] <= blocks[s.end].page <= pages[1] for s in group.values())

    def within(group: dict) -> bool:
        start, end = apart(group)
        return start <= BOUNDS_START_BLOCKS and end <= BOUNDS_END_BLOCKS and on_pages(group)

    start, end = apart(spans)
    inside = on_pages(spans)
    first = spans[FIRST_WAY]
    against = {name: [span.start - first.start, span.end - first.end] for name, span in spans.items() if name != FIRST_WAY}
    beyond = sorted(name for name, (ds, de) in against.items() if abs(ds) > BOUNDS_START_BLOCKS or abs(de) > BOUNDS_END_BLOCKS)
    detail = {"against_first": against, "beyond_tolerance": beyond, "starts_apart": start, "ends_apart": end, "inside_bookmark": None if pages is None else inside,
              "paragraph_methods": len(spans), "pages_only": False}
    if len(spans) == 1:  # the first way and the bookmark alone: pages were compared, no paragraph was
        detail["pages_only"] = True
        if inside:
            return Outcome(methods, TOLERANCE, f"No other method gives paragraphs. The PDF's bookmark puts the bill on pages {pages[0]} to {pages[1]}: the first way's text "
                           "starts on the first of them and ends within them. A bookmark gives pages, not paragraphs: no method confirms the first or the last "
                           "paragraph.", 0, detail)
        return Outcome(methods, DISAGREE, f"No other method gives paragraphs. The PDF's bookmark puts the bill on pages {pages[0]} to {pages[1]}, and the first way's text "
                       f"(pages {blocks[first.start].page} to {blocks[first.end].page}) does not start on the first of them and end within them.", BOUNDS_START_BLOCKS + 1, detail)
    if start == end == 0 and inside:
        return Outcome(methods, AGREE, f"{len(spans)} methods give the same first and last paragraph." + ("" if pages is None else
                       f" The PDF's bookmark puts the bill on pages {pages[0]} to {pages[1]}: the text starts on the first of them and ends within them (pages, not paragraphs)."),
                       0, detail)

    def moved(by: int, what: str) -> str:
        return f"{what} {abs(by)} block{'s' if abs(by) != 1 else ''} {'later' if by > 0 else 'earlier'}"

    parts = []
    for name, (ds, de) in against.items():
        differs = [moved(by, what) for by, what in ((ds, "starts"), (de, "ends")) if by]
        parts.append(f"the {name} {' and '.join(differs)}" if differs else f"the {name} gives the same first and last paragraph")
    summary = f"Against the first way: {'; '.join(parts)}."
    if pages is not None:
        summary += (f" The PDF's bookmark puts the bill on pages {pages[0]} to {pages[1]}" + (", where every answer starts and within which every answer ends." if inside else
                    ", and not every answer starts on the first of them and ends within them."))
    verdict = TOLERANCE if within(spans) else DISAGREE
    summary += f" Tolerance: {BOUNDS_START_BLOCKS} blocks at the start, none at the end."
    if verdict == DISAGREE and answered > 2:
        # The one method without which the others agree within the tolerance, when there is exactly one such method.
        alone = [n for n in spans if within({k: v for k, v in spans.items() if k != n})]
        if pages is not None and start <= BOUNDS_START_BLOCKS and end <= BOUNDS_END_BLOCKS:
            alone.append("bookmarks of the PDF")
        if len(alone) == 1:
            detail["alone"] = alone[0]
            summary += f" Without the {alone[0]} the other methods agree within the tolerance."
    return Outcome(methods, verdict, summary.strip(), max(start, end, 0 if inside else BOUNDS_START_BLOCKS + 1), detail)


# ---------------------------------------------------------------- the text read from the PDF


def _texts(legislature: int, dossier: Dossier | None):
    rows = DocumentText.objects.filter(document__dossier__legislature=legislature).select_related("document__dossier", "snapshot")
    if dossier is not None:
        rows = rows.filter(document__dossier=dossier)
    return rows.order_by("document__dossier_id", "document__body", "document__number")


def _text_units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    for text in _texts(legislature, dossier):
        doc = text.document
        yield Unit(doc.dossier, doc, unit_key(doc),
                   [pdfwords.READER, pdfwords.MIN_LINE, TEXT_CHARACTERS, TEXT_LINES, COVER_PAGES, text.snapshot.sha256, text.extractor_version, text.page_count],
                   lambda text=text: _text(text))


def _text(text) -> Outcome:
    raw = _load(text.snapshot.sha256, text.document.code_raw)
    stored = method("pdfplumber (the stored text)", text.extractor_version, {"pages": text.page_count}, shares="the stored PDF file")
    try:
        pages = pdfwords.read_pages(raw)
    except pdfwords.SecondReadError as exc:
        return Outcome([stored, method("PDFium", pdfwords.READER, None, str(exc))], UNANSWERED, f"The second reader gives no text: {exc}")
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


# ---------------------------------------------------------------- number and date of a document


def _fact_units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    for text in _texts(legislature, dossier):
        doc = text.document
        if doc.body != doc.dossier.chamber:
            continue
        yield Unit(doc.dossier, doc, doc.number, [facts.COVER, facts.PROPERTIES, text.snapshot.sha256, text.extractor_version, doc.dossier.code, doc.code_raw,
                                                   str(doc.filed_on), doc.snapshot_id],
                   lambda text=text: _facts(text))


def _number(legislature: int, dossier, document: str) -> str:
    return f"{legislature}K{int(dossier):04d}/{document}"


def _facts(text) -> Outcome:
    doc, dossier = text.document, text.document.dossier
    listed = {"number": _number(dossier.legislature, dossier.number, doc.number), "date": doc.filed_on.isoformat() if doc.filed_on else None}
    methods = [method("dossier page", "as stored", listed, shares="nothing with the two below")]
    first_page = list(TextBlock.objects.filter(doc_text=text, page=1).order_by("order").values_list("role", "text"))
    cover = facts.cover_facts([line for role, block in first_page if role == "running" for line in block.split("\n")],
                              [line for role, block in first_page if role == "body" for line in block.split("\n")])
    printed = {"number": _number(*cover["numbers"][0]) if len(cover["numbers"]) == 1 else None,
               "date_nl": cover["dates"]["nl"][0].isoformat() if len(cover["dates"]["nl"]) == 1 else None,
               "date_fr": cover["dates"]["fr"][0].isoformat() if len(cover["dates"]["fr"]) == 1 else None}
    why = []
    if printed["number"] is None:
        why.append(f"the first page prints {len(cover['numbers'])} document numbers in its header")
    for language, name in (("nl", "Dutch"), ("fr", "French")):
        if printed[f"date_{language}"] is None:
            why.append(f"the first page prints {len(cover['dates'][language])} dates in {name} on a line of their own")
    methods.append(method("first page of the PDF", facts.COVER, printed if any(printed.values()) else None, "; ".join(why), shares=SHARES_BLOCKS))
    raw = _load(text.snapshot.sha256, doc.code_raw)
    try:
        keyword = facts.keyword_number(facts.read_keywords(raw))
        unread = "" if keyword else "the file's properties hold no keyword that reads as one document number"
    except Exception as exc:  # PDFium raises its own error type on a file it cannot open
        if type(exc).__name__ != "PdfiumError":
            raise
        keyword, unread = None, f"PDFium cannot open the file: {exc}"  # the file was not read: do not say it holds no keyword
    methods.append(method("properties of the PDF file", facts.PROPERTIES, {"number": _number(*keyword)} if keyword else None, unread, shares="the stored PDF file"))
    numbers = {m["name"]: m["answer"]["number"] for m in methods if m["answer"] and m["answer"].get("number")}
    dates = {name: value for name, value in (("dossier page", listed["date"]), ("first page, Dutch", printed["date_nl"]), ("first page, French", printed["date_fr"])) if value}
    if len(numbers) < 2 and len(dates) < 2:
        return Outcome(methods, UNANSWERED, "Neither the first page nor the properties of the PDF give a number or a date to compare with the dossier page.")
    differing = []
    if len(set(numbers.values())) > 1:
        differing.append("number: " + ", ".join(f"{name} {value}" for name, value in numbers.items()))
    if len(set(dates.values())) > 1:
        differing.append("date: " + ", ".join(f"{name} {value}" for name, value in dates.items()))
    if differing:
        return Outcome(methods, DISAGREE, "; ".join(differing) + ".", len(differing))
    compared = [what for what, values in (("number", numbers), ("date", dates)) if len(values) >= 2]
    return Outcome(methods, AGREE, f"The {' and the '.join(compared)} of the document {'are' if len(compared) > 1 else 'is'} the same in {max(len(numbers), len(dates))} places.")


# ---------------------------------------------------------------- the dossier page against its own rules


def _rule_units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    for d in _dossiers(legislature, dossier):
        values = dict(submitted_on=d.submitted_on, status_labels=list(d.status_labels), law_dated_on=d.law_dated_on, gazette_published_on=d.gazette_published_on,
                      documents=[{"number": doc.number, "filed_on": doc.filed_on, "distributed_on": doc.distributed_on, "adopted_text": is_adopted_text(doc)}
                                 for doc in sorted(d.documents.all(), key=lambda doc: doc.number) if doc.body == d.chamber])
        yield Unit(d, None, "", [facts.RULES, json.dumps(values, default=str, sort_keys=True)], lambda values=values: _rules(values))


def _rules(values: dict) -> Outcome:
    """One source, no second method: the verdicts are HOLDS and BROKEN, never agreement. A rule the page prints no values
    for has no answer (it was not tested; the reason says which values are missing) and is not counted as holding."""
    results = facts.page_rules(**values)
    shares = "the dossier page (one source)"
    methods = [method(r["rule"], facts.RULES, None, r["detail"], shares=shares) if r["holds"] is None else
               method(r["rule"], facts.RULES, {"holds": r["holds"], "detail": r["detail"]}, shares=shares) for r in results]
    tested = [r for r in results if r["holds"] is not None]
    broken = [r for r in tested if not r["holds"]]
    untested = len(results) - len(tested)
    could = f"{len(tested)} of the {len(results)} rules could be tested" + (
        f"; {untested} could not, because the page prints no values for {'it' if untested == 1 else 'them'}" if untested else "")
    if broken:
        return Outcome(methods, BROKEN, " ".join(f"{r['rule']}: not so ({r['detail']})." for r in broken) + f" {could[0].upper()}{could[1:]}.", len(broken))
    if not tested:
        return Outcome(methods, UNANSWERED, f"None of the {len(results)} rules could be tested: the page prints no values for them.")
    return Outcome(methods, HOLDS, f"No rule is broken: {could}.")


# ---------------------------------------------------------------- the counts of changed paragraphs

COUNT_KEYS = ("unchanged", "reworded", "removed", "added")


def _count_units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    rows = (ChangeSummary.objects.counted().filter(dossier__legislature=legislature, same_by_statement=False)
            .select_related("dossier", "from_stage__document", "to_stage__document").order_by("dossier_id", "language"))
    if dossier is not None:
        rows = rows.filter(dossier=dossier)
    for row in rows:
        yield Unit(row.dossier, None, row.language, [counts.PAIRER, counts.ALIKE, COUNT_SHARE, row.pk, row.computed_at.isoformat(), row.engine_version,
                                                     row.finder_version, row.summary_version, [getattr(row, k) for k in COUNT_KEYS]],
                   lambda row=row: _counts(row))


def _counts(row) -> Outcome:
    from legislation.diffing import normalise_paragraphs

    first = {key: getattr(row, key) for key in COUNT_KEYS}
    shares = "the two versions as located and cut into paragraphs by the site"
    methods = [method("pairing in reading order", row.engine_version, first, shares=shares)]
    try:
        # With their stored lines, as the first count takes them: it divides a block at a heading printed inside it.
        left = [paragraph[1] for paragraph in normalise_paragraphs(row.from_stage.printed(row.language))]
        right = [paragraph[1] for paragraph in normalise_paragraphs(row.to_stage.printed(row.language))]
    except ValueError:
        methods.append(method("pairing without order", counts.PAIRER, None, "a version can no longer be located in the stored blocks"))
        return Outcome(methods, UNANSWERED, "A version can no longer be located in the stored blocks, so the second count was not made.")
    second = counts.count_unordered(left, right)
    methods.append(method("pairing without order", counts.PAIRER, second, shares=shares))
    if first["unchanged"] + first["reworded"] + first["removed"] != len(left) or first["unchanged"] + first["reworded"] + first["added"] != len(right):
        return Outcome(methods, DISAGREE, f"The stored counts do not add up to the paragraphs of the two versions as they are stored now ({len(left)} and {len(right)}): "
                       "the versions changed since the count, or the count is wrong.", abs(len(left) - first["unchanged"] - first["reworded"] - first["removed"]) or 1)
    more_same = second["unchanged"] - first["unchanged"]
    more_paired = second["unchanged"] + second["reworded"] - first["unchanged"] - first["reworded"]
    measure = max(abs(more_same), abs(more_paired))
    detail = {"from": row.from_stage.key, "to": row.to_stage.key, "paragraphs_earlier": len(left), "paragraphs_later": len(right),
              "more_unchanged_without_order": more_same, "more_paired_without_order": more_paired}
    if all(first[key] == second[key] for key in COUNT_KEYS):
        return Outcome(methods, AGREE, "Both ways give the same four counts.", 0, detail)
    allowed = max(2, COUNT_SHARE * (len(left) + len(right)))
    summary = (f"Without regard to order {more_same:+d} paragraph(s) are unchanged and {more_paired:+d} are unchanged or reworded, of {len(left)} and {len(right)} "
               f"(tolerance: {allowed:g}). More without order means paragraphs that moved, or a pairing in reading order that slipped.")
    return Outcome(methods, TOLERANCE if measure <= allowed else DISAGREE, summary, measure, detail)


# ---------------------------------------------------------------- the amendments on a sheet


def _sheet_units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    rows = SheetReading.objects.filter(document__dossier__legislature=legislature).select_related("document__dossier", "document__text__snapshot")
    if dossier is not None:
        rows = rows.filter(document__dossier=dossier)
    for reading in rows.order_by("document__dossier_id", "document__number"):
        doc = reading.document
        if not hasattr(doc, "text"):
            continue
        numbers = sorted(doc.amendments.values_list("number", flat=True))
        yield Unit(doc.dossier, doc, unit_key(doc), [sheets.COUNTER, pdfwords.READER, doc.text.snapshot.sha256, reading.reader_version, reading.refused, numbers],
                   lambda reading=reading, numbers=numbers: _sheet(reading, numbers))


def _sheet(reading, numbers: list[int]) -> Outcome:
    doc = reading.document
    first = method("amendment reader", reading.reader_version, None if reading.refused else {"count": len(numbers), "numbers": numbers},
                   f"the reader refused the sheet: {reading.refused}" if reading.refused else "", shares=SHARES_BLOCKS)
    raw = _load(doc.text.snapshot.sha256, doc.code_raw)
    names = (("nl", "Dutch headings in a second reading of the PDF"), ("fr", "French headings in a second reading of the PDF"))
    try:
        found = sheets.heading_numbers(pdfwords.read_pages(raw))
    except pdfwords.SecondReadError as exc:
        return Outcome([first] + [method(name, sheets.COUNTER, None, str(exc)) for _, name in names], UNANSWERED, f"The second reader gives no text: {exc}")
    methods = [first] + [method(name, sheets.COUNTER, {"count": len(found[language]), "numbers": sorted(found[language])}, shares="the stored PDF file and the second reader")
                         for language, name in names]
    if reading.refused:
        return Outcome(methods, UNANSWERED, f"The amendment reader refused the sheet; the second reading finds {len(found['nl'])} Dutch and {len(found['fr'])} French headings.")
    lists = [numbers, sorted(found["nl"]), sorted(found["fr"])]
    if lists[0] == lists[1] == lists[2]:
        return Outcome(methods, AGREE, f"Three counts give the same {len(numbers)} amendment number(s).")
    everything = set().union(*map(set, lists))
    odd = sorted(n for n in everything if not all(lst.count(n) == 1 for lst in lists))
    return Outcome(methods, DISAGREE, f"The counts are {len(lists[0])} (reader), {len(lists[1])} (Dutch headings) and {len(lists[2])} (French headings); "
                   f"numbers not found once by all three: {', '.join(map(str, odd[:30]))}{' …' if len(odd) > 30 else ''}.", len(odd))


# ---------------------------------------------------------------- the parts of a main document

GOVERNMENT_BILL = "WETSONTWERP"  # the main documents the typesetting leaves bookmarks in


def _part_units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    from legislation.models import DiscussionReading

    rows = DiscussionReading.objects.filter(kind="main", doc_text__document__dossier__legislature=legislature,
                                            doc_text__document__type_label__istartswith=GOVERNMENT_BILL).select_related("doc_text__document__dossier", "doc_text__snapshot")
    if dossier is not None:
        rows = rows.filter(doc_text__document__dossier=dossier)
    for reading in rows.order_by("doc_text__document__dossier_id", "doc_text__document__number"):
        doc = reading.doc_text.document
        yield Unit(doc.dossier, doc, unit_key(doc), [parts.PARTS, reading.reader_version, reading.refused, reading.doc_text.snapshot.sha256, reading.doc_text.extractor_version],
                   lambda reading=reading: _parts(reading))


def _parts(reading) -> Outcome:
    doc = reading.doc_text.document
    printed: dict[str, list[int]] = {}
    for kind, page in reading.sections.filter(kind__in=parts.COMPARED).order_by("order").values_list("kind", "page"):
        printed.setdefault(kind, []).append(page)
    first = method("printed headings", reading.reader_version, None if reading.refused else {kind: sorted(set(pages)) for kind, pages in printed.items()},
                   f"the reader marked no part: {reading.refused}" if reading.refused else "", shares=SHARES_BLOCKS)
    name = "bookmarks of the PDF"
    raw = _load(reading.doc_text.snapshot.sha256, doc.code_raw)
    try:
        try:
            marks, _ = bounds.read_bookmarks(raw)
        except Exception as exc:  # PDFium raises its own error type on a file it cannot open
            if type(exc).__name__ != "PdfiumError":
                raise
            raise bounds.NoAnswer(f"PDFium cannot open the file: {exc}") from exc
        marked = parts.bookmark_parts(marks)
    except bounds.NoAnswer as exc:
        return Outcome([first, method(name, parts.PARTS, None, str(exc))], UNANSWERED, f"The bookmarks give no answer: {exc}.")
    methods = [first, method(name, parts.PARTS, marked, shares="the stored PDF file")]
    if reading.refused:
        return Outcome(methods, UNANSWERED, "The reader of the printed headings marked no part; the bookmarks name " + ", ".join(sorted(marked)) + ".")
    words = dict(zip(parts.COMPARED, ("preliminary draft", "opinion of the Council of State", "bill")))
    differ = []
    for kind in parts.COMPARED:
        a, b = sorted(set(printed.get(kind, []))), marked.get(kind, [])
        if a != b:
            said = lambda pages: "no page" if not pages else "page " + ", ".join(map(str, pages))  # noqa: E731
            differ.append(f"the {words[kind]}: {said(a)} by the headings, {said(b)} by the bookmarks")
    if not differ:
        return Outcome(methods, AGREE, "Both put " + ", ".join(f"the {words[kind]} on page {', '.join(map(str, marked[kind]))}" for kind in parts.COMPARED if kind in marked) + ".")
    return Outcome(methods, DISAGREE, "They differ on " + "; ".join(differ) + ".", len(differ))


# ---------------------------------------------------------------- who put a sheet forward


def _signatory_units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    """One unit per sheet that holds amendments. The joins of the printed names are those `match_names` stored; a
    signature line without a stored outcome keeps its side from answering, so a sheet read after the last run of
    `match_names` shows as not compared until it is run again."""
    from people.models import Person, PrintedName  # the roster is the other app's; imported here so that this module loads without it
    from people.names import METHOD_VERSION, MATCHED, GOVERNMENT, NOT_A_NAME, split_listed
    from people.roster import match_printed_name, name_digest, roster_of
    from legislation.models import Amendment
    from sources.models import DocumentAuthor

    roster = roster_of(legislature)
    words = {c.key: c.display for c in roster}
    by_member_key = dict(Person.objects.exclude(member_key="").filter(key__in=words).values_list("member_key", "key"))
    stored = {row["digest"]: row for row in PrintedName.objects.filter(legislature=legislature).values("digest", "status", "person__key", "reason")}
    rows = Amendment.objects.filter(document__dossier__legislature=legislature)
    authors = DocumentAuthor.objects.filter(document__dossier__legislature=legislature, document__amendments__isnull=False).distinct()
    if dossier is not None:
        rows, authors = rows.filter(document__dossier=dossier), authors.filter(document__dossier=dossier)
    signed = defaultdict(list)  # document -> the signature lines of each of its amendments
    for document_id, signatures in rows.order_by("number").values_list("document_id", "signatures"):
        signed[document_id].append([line["text"] for line in signatures])
    listed = defaultdict(list)
    for document_id, key, name in authors.order_by("position").values_list("document_id", "member_key", "name_raw"):
        listed[document_id].append((key, name))
    by_name: dict[str, tuple] = {}

    def named(name: str) -> tuple:  # a keyless author line: (status, person key, reason)
        if name not in by_name:
            try:
                family, given = split_listed(name)
            except ValueError:
                by_name[name] = (GOVERNMENT if any(word in name.casefold() for word in ("regering", "gouvernement")) else NOT_A_NAME, "", "")
            else:
                outcome = match_printed_name(f"{given} {family}", legislature, roster)
                by_name[name] = (outcome.status, outcome.person, outcome.reason)
        return by_name[name]

    for doc in Document.objects.filter(pk__in=list(signed)).select_related("dossier").order_by("dossier_id", "number"):
        lines = [[(text, stored.get(name_digest(text))) for text in texts] for texts in signed[doc.pk]]
        page = [(key, name, (MATCHED, by_member_key[key], "") if key in by_member_key else
                 ("none", "", f"member key {key} is no person of the stored roster") if key else named(name)) for key, name in listed[doc.pk]]
        inputs = [signatories.VERSION, METHOD_VERSION,
                  [[(text, row and (row["status"], row["person__key"])) for text, row in texts] for texts in lines], [(key, name, found[:2]) for key, name, found in page]]
        yield Unit(doc.dossier, doc, unit_key(doc), inputs, lambda lines=lines, page=page: _signatories(lines, page, words))


def _signatories(lines: list, page: list, words: dict) -> Outcome:
    from people.names import GOVERNMENT, MATCHED, METHOD_VERSION, NOT_A_NAME

    def side(found: list, incomplete: int = 0) -> signatories.Side:  # found: (printed, status, person key, reason)
        return signatories.Side(persons=frozenset(key for _, status, key, _ in found if status == MATCHED),
                                government=any(status == GOVERNMENT for _, status, _, _ in found),
                                open=tuple(f"{printed}: {reason or status}" for printed, status, _, reason in found if status not in (MATCHED, GOVERNMENT, NOT_A_NAME)),
                                lines=sum(1 for _, status, _, _ in found if status != NOT_A_NAME), incomplete=incomplete)

    flat = [(text, *((row["status"], row["person__key"] or "", row["reason"]) if row else ("no outcome", "", "no outcome is stored for this text: run match_names")))
            for texts in lines for text, row in texts]
    signed = side(flat, incomplete=sum(1 for texts in lines if not texts))
    listed = side([(name, status, key, reason) for _, name, (status, key, reason) in page])
    verdict, summary, measure, detail = signatories.compare(signed, listed, words)

    def answer(one: signatories.Side, **more) -> dict | None:
        if not one.answers:
            return None
        return {"persons": sorted(({"key": key, "name": words.get(key, key)} for key in one.persons), key=lambda p: (p["name"], p["key"])),
                "government": one.government, "lines": one.lines, **more}

    def reason(one: signatories.Side, nothing: str) -> str:
        return "" if one.answers else nothing if not one.lines else "not joined to one person: " + "; ".join(one.open[:5]) + (" …" if len(one.open) > 5 else "")

    detail["not_names"] = sum(1 for _, status, _, _ in flat if status == NOT_A_NAME)
    # The signatures name fewer persons than the page and some amendments have no signature line: the lines read are
    # no answer to "who signed the sheet". Stored as a method that could not answer, with the names it did read.
    holes = verdict == UNANSWERED and signed.answers and listed.answers
    first = (method("signature lines of the sheet", METHOD_VERSION, None, f"{signed.incomplete} of {len(lines)} amendment(s) have no signature line read, and the lines read name "
                    f"{len(signed.persons)} person(s): " + ", ".join(sorted(words.get(key, key) for key in signed.persons)[:20]))
             if holes else
             method("signature lines of the sheet", METHOD_VERSION, answer(signed, amendments=len(lines), without_signature=signed.incomplete),
                    reason(signed, "no signature line was read on the sheet")))
    first["shares"] = "the PDF of the sheet; the roster and the rules that join a name to a person"
    return Outcome([
        first,
        method("authors on the dossier page", signatories.VERSION, answer(listed), reason(listed, "the dossier page lists no author for the sheet"),
               shares="the dossier page; a member key on the line, and the roster only for a line without a key"),
    ], verdict, summary, measure, detail)


# ---------------------------------------------------------------- running

CHECKS: dict[str, Callable] = {
    "version-bounds": _bounds_units,
    "pdf-text": _text_units,
    "document-facts": _fact_units,
    "page-rules": _rule_units,
    "change-counts": _count_units,
    "amendment-numbers": _sheet_units,
    "document-parts": _part_units,
    "sheet-signatories": _signatory_units,
}


@dataclass
class Report:
    computed: Counter = field(default_factory=Counter)  # kind -> units computed in this run
    current: Counter = field(default_factory=Counter)  # kind -> units whose row was already made from the same inputs
    removed: Counter = field(default_factory=Counter)  # kind -> rows of units that no longer exist
    failed: list = field(default_factory=list)  # (kind, dossier code, key, message)
    seconds: dict = field(default_factory=dict)


def digest(kind: str, inputs: list) -> str:
    return hashlib.sha256(json.dumps([RUNNER, kind, inputs], default=str, sort_keys=True).encode()).hexdigest()


def run(legislature: int, *, kinds: list[str] | None = None, dossier: Dossier | None = None,
        progress: Callable[[str, int], None] = lambda kind, done: None) -> Report:
    """Compute every unit of the named checks (all when None) that has no current row. With a dossier, only its units;
    rows of units that no longer exist are removed only by a run over the whole legislature."""
    import time

    report = Report()
    for kind in dict.fromkeys(kinds or CHECKS):  # a check named twice runs once
        started = time.monotonic()
        held = {(d, key): (pk, value) for pk, d, key, value in
                CrossCheck.objects.filter(kind=kind, dossier__legislature=legislature).values_list("pk", "dossier_id", "key", "input_digest")}
        seen = set()
        for done, unit in enumerate(CHECKS[kind](legislature, dossier), start=1):
            seen.add((unit.dossier.pk, unit.key))
            value = digest(kind, unit.inputs)
            if held.get((unit.dossier.pk, unit.key), (None, ""))[1] == value:
                report.current[kind] += 1
                continue
            try:
                outcome = unit.compute()
            except CouldNotRun as exc:
                report.failed.append((kind, unit.dossier.code, unit.key, str(exc)))
                continue
            except Exception as exc:  # noqa: BLE001 - not swallowed: listed with its kind, the command ends with an error
                # One document nobody foresaw must not keep every later unit and check from being computed, on this run
                # and on each run after it. Nothing is stored for the unit, so it is tried again and listed again.
                report.failed.append((kind, unit.dossier.code, unit.key, f"{type(exc).__name__}: {exc}"))
                continue
            with transaction.atomic():
                CrossCheck.objects.update_or_create(dossier=unit.dossier, kind=kind, key=unit.key, defaults=dict(
                    document=unit.document, methods=outcome.methods, verdict=outcome.verdict, summary=outcome.summary, measure=outcome.measure,
                    detail=outcome.detail, input_digest=value, computed_at=timezone.now()))
            report.computed[kind] += 1
            progress(kind, done)
        if dossier is None:
            gone = [pk for where, (pk, _) in held.items() if where not in seen]
            if gone:
                report.removed[kind] = CrossCheck.objects.filter(pk__in=gone).delete()[0]
        report.seconds[kind] = time.monotonic() - started
    return report


VERDICTS = (AGREE, TOLERANCE, DISAGREE, UNANSWERED, HOLDS, BROKEN)


def totals(legislature: int) -> list[dict]:
    """Per check: how many units have each verdict, from the stored rows. The command and the page print this list.
    one_source marks the check that is rules on one source: its rows are counted under holds and broken, apart from
    the checks in which methods agree or disagree."""
    found = Counter(CrossCheck.objects.filter(dossier__legislature=legislature).values_list("kind", "verdict"))
    out = []
    for kind, title in CrossCheck.KINDS:
        row = {"kind": kind, "title": title, "one_source": kind in CrossCheck.ONE_SOURCE, **{verdict: found[(kind, verdict)] for verdict in VERDICTS}}
        row["total"] = sum(row[verdict] for verdict in VERDICTS)
        out.append(row)
    return out
