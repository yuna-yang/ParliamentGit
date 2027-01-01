"""Store what the readers find in a stored text about the discussion of the articles, and say whose article numbers
each part follows.

Three readers work on the stored blocks of a document and make no request: legislation.sections (the parts of a main
document), legislation.reports (the parts and the vote sentences of a committee report) and legislation.passages (the
passages under an article heading). This module stores what they find, with the origin "software" and their versions,
and decides one thing more: the numbering basis of a part.

A passage is tied to the article numbers its heading prints. Those numbers are the numbers of one particular text:

* the commentary on the articles speaks of the bill printed in the same document, unless it is about the articles of
  an agreement that the bill approves: its heading names the agreement, or the bill approves one, the heading names no
  bill, and a passage prints an article number that the bill's own text does not reach;
* the Council of State gives its opinion on the preliminary draft, whose articles can be numbered otherwise than the
  bill's. The numbers of the opinion are never translated and never set beside the bill's: its passages are listed
  for the dossier with the words "numbers of the preliminary draft", and shown beside no change. The basis note says
  whether the draft and the bill print the same number of articles, divided alike over their chapters; equal counts
  do not establish that each article kept its number. Where article headings of the opinion stand under a
  sub-heading of its examination of an agreement, they number the agreement's articles: the numbering is then "not
  established";
* a report of the first reading, or one that names no reading, speaks of the main document, unless an adopted text
  precedes it in the dossier; a report of the second reading speaks of the articles adopted at first reading, when
  the dossier lists exactly one such document before it.

In every other case the numbering is "not established": the passages are listed for the dossier and are shown beside
no change. Nothing here compares wording.
"""
from __future__ import annotations

import re
from collections import Counter

from django.db.models import Q
from django.utils import timezone

from sources.models import Document

from . import reports, sections
from .bulktexts import ADOPTED_PREFIXES, main_rank
from .models import DISCUSSION_ORIGIN, DiscussionReading, DocumentSection, Passage, TextBlock, VoteSentence
from .pdftext import NOT_TEXT, TEXT_ROLES, UNREAD
from .passages import PASSAGES_VERSION, Found, find_passages, heading_lines, in_comparison, numbered_articles, under_agreement
from .pdftext import flow
from .stagefinder import GIVEN

BASIS_VERSION = "basis-0.4"  # the rules below on whose article numbers a part follows; raise it when they change
MAIN_VERSION = f"{sections.SECTIONS_VERSION} {PASSAGES_VERSION} {BASIS_VERSION}"
REPORT_VERSION = f"{reports.REPORTS_VERSION} {PASSAGES_VERSION} {BASIS_VERSION}"
REPORT_PREFIXES = ("VERSLAG", "AANVULLEND VERSLAG")
FIRST_READING_PREFIX = "ARTIKELEN"  # "ARTIKELEN BIJ 1E STEMMING AANGENOMEN": the text a second reading starts from
PLAIN_REPORT = "VERSLAG"
_PAGE_READING = (("first", re.compile(r"EERSTE\s+LEZING|PREMI[ÈE]RE\s+LECTURE", re.IGNORECASE)),
                 ("second", re.compile(r"TWEEDE\s+LEZING|DEUXI[ÈE]ME\s+LECTURE", re.IGNORECASE)))
SECTION_NAMES = dict(sections.KINDS) | dict(reports.SECTION_KINDS)
# The heading of a commentary can say which text it speaks of; the bill is looked for first.
_NAMES_BILL = re.compile(r"\b(?:wetsontwerp|wetsvoorstel|projet de loi|proposition de loi)\b", re.IGNORECASE)
_NAMES_AGREEMENT = re.compile(r"(?:akkoord|verdrag|overeenkomst|protocol|handvest)\b|\b(?:accord|convention|traité|protocole|charte)\b", re.IGNORECASE)
# The title on the cover of a bill that approves an agreement, matched at the start of its block: a bill that only
# amends a law "houdende instemming met ..." opens otherwise.
_APPROVES = re.compile(r"(?:(?:wetsontwerp|wetsvoorstel|projet de loi|proposition de loi) )?"
                       r"(?:houdende (?:instemming|goedkeuring van (?:het |de )?(?:samenwerkingsakkoord|akkoord|verdrag|overeenkomst|protocol))|"
                       r"portant (?:assentiment|approbation de (?:l['’]|la )?(?:accord|convention|traité|protocole)))\b")


def is_report(doc: Document) -> bool:
    """The dossier page lists the document as a committee report (and not as the dossier's main document)."""
    return not doc.is_main and doc.type_label.upper().startswith(REPORT_PREFIXES)


def report_q() -> Q:
    """The rule of is_report as a query condition on documents (the labels are ASCII)."""
    return Q(is_main=False) & (Q(type_label__istartswith=REPORT_PREFIXES[0]) | Q(type_label__istartswith=REPORT_PREFIXES[1]))


def is_bill(doc: Document) -> bool:
    """A main document that prints a bill or another proposal: the documents the sections reader is written for."""
    return doc.is_main and main_rank(doc.type_label) <= 1


def kind_of(doc: Document) -> str:
    return "report" if is_report(doc) else "main" if is_bill(doc) else ""


def reader_version(kind: str) -> str:
    return {"main": MAIN_VERSION, "report": REPORT_VERSION}[kind]


def is_current(doc: Document) -> bool:
    """The stored text of the document was read for its discussion by the running readers."""
    kind = kind_of(doc)
    return bool(kind) and DiscussionReading.objects.filter(doc_text__document=doc, kind=kind, reader_version=reader_version(kind)).exists()


def read_stored(doc: Document) -> DiscussionReading:
    """Read the stored text of a main document or a report and replace what was held for it. Makes no request. Call
    inside a transaction. Raises ValueError for a document of another kind and Document.text.RelatedObjectDoesNotExist
    for one without a stored text: both are mistakes of the caller."""
    kind = kind_of(doc)
    if not kind:
        raise ValueError(f"{doc.code_raw}: “{doc.type_label}” is neither the main document of a bill nor a committee report")
    text = doc.text
    blocks = body_blocks(text)
    DiscussionReading.objects.filter(doc_text=text).delete()
    return (_store_main if kind == "main" else _store_report)(doc, text, blocks)


def body_blocks(text) -> list:
    """The body blocks and footnotes of a stored text in reading order, as the readers take them; one that follows passages that
    could not be read names their languages (gap_before), so that no sentence is carried on across them. A page's header
    or footer that could not be read is no such passage."""
    out, gaps = [], set()
    for block in text.blocks.filter(role__in=(*TEXT_ROLES, NOT_TEXT), margin=False).order_by("order"):
        if block.role == NOT_TEXT:
            gaps.add(block.language)
            continue
        block.gap_before, gaps = frozenset(gaps), set()
        out.append(block)
    return out


def _notes(notes: list, blocks: list) -> list:
    return [{"key": key, "message": message, "anchor": blocks[index].anchor if index is not None else ""} for key, message, index in notes]


def _section(reading, order: int, kind: str, heading: str, blocks: list, start: int, end: int, basis: tuple) -> DocumentSection:
    numbering, document, note = basis
    return DocumentSection.objects.create(reading=reading, order=order, kind=kind, heading=heading, anchor=blocks[start].anchor, to_anchor=blocks[end].anchor,
                                          page=blocks[start].page, to_page=blocks[end].page, numbering=numbering, basis_document=document, basis_note=note)


def _passages(section: DocumentSection, found: list[Found], blocks: list, first_order: int) -> list[Passage]:
    return Passage.objects.bulk_create([
        Passage(section=section, order=first_order + n, language=p.language, heading=p.heading.printed, articles=list(p.heading.articles),
                ends_only=p.heading.ends_only, anchor=blocks[p.start].anchor, line=p.start_line, to_anchor=blocks[p.end].anchor, to_line=p.end_line,
                from_order=blocks[p.start].order, to_order=blocks[p.end].order, page=blocks[p.start].page, to_page=blocks[p.end].page)
        for n, p in enumerate(found)])


NO_PASSAGES = ("", None, "")


def _store_main(doc: Document, text, blocks: list) -> DiscussionReading:
    found = sections.read_sections(blocks)
    reading = DiscussionReading.objects.create(doc_text=text, kind="main", origin=DISCUSSION_ORIGIN, reader_version=MAIN_VERSION, refused=found.refused,
                                               notes=_notes(found.notes, blocks), read_at=timezone.now())
    kinds = Counter(s.kind for s in found.sections)
    count = 0
    for order, part in enumerate(found.sections):
        passages, basis = [], NO_PASSAGES
        heading = " / ".join(sections.printed_heading(blocks[i]) for i in part.headings)
        if part.kind in (sections.COMMENTARY, sections.OPINION):
            passages = find_passages(blocks, part.start, part.end, opinion=part.kind == sections.OPINION)
            basis = (commentary_basis(doc, kinds, heading, passages, blocks, found.sections) if part.kind == sections.COMMENTARY
                     else opinion_basis(blocks, found.sections, kinds, part, passages))
        row = _section(reading, order, part.kind, heading, blocks, part.start, part.end, basis)
        _passages(row, passages, blocks, count)
        count += len(passages)
    return reading


def approves_an_agreement(blocks: list) -> bool:
    """The title printed on the cover says that the bill gives assent to, or approves, an agreement."""
    return any(_APPROVES.match(" ".join(flow(b.text).split()).casefold()) for b in blocks if b.page == 1)


def last_own_article(blocks: list) -> int:
    """The highest article number that the headings of a bill's own text print: per language, those up to the block
    with the line the bill is given on ("Gegeven te ...", "Donné à ..."); what is printed behind it, such as the
    agreement the bill approves, is not counted. The lower of the two languages; 0 when a language prints no such line."""
    found = []
    for language in ("nl", "fr"):
        own = [b for b in blocks if b.language == language]
        given = next((i for i, b in enumerate(own) if GIVEN.search(flow(b.text))), None)
        if own and given is None:
            return 0
        if own:
            found.append(max((int(n.group()) for b in own[:given + 1] for _, h in heading_lines(b) for a in h.articles if (n := re.match(r"\d+", a))), default=0))
    return min(found, default=0)


def commentary_basis(doc: Document, kinds: Counter, heading: str, passages: list, blocks: list, parts: list) -> tuple:
    """Whose article numbers a commentary follows: the bill's, or none that is established."""
    if kinds[sections.COMMENTARY] != 1 or kinds[sections.BILL] != 1:
        return ("uncertain", None, f"The document prints {kinds[sections.COMMENTARY]} commentaries on the articles and {kinds[sections.BILL]} heading(s) of a bill "
                                   "after its first page: which text a commentary speaks of is not established.")
    said = "The commentary speaks of the articles of the bill printed in this document."
    if _NAMES_BILL.search(heading):
        return "document", doc, said
    if _NAMES_AGREEMENT.search(heading):
        return "uncertain", None, "The heading of the commentary names an agreement, not the bill: its article numbers are not taken as those of the bill."
    if not approves_an_agreement(blocks):
        return "document", doc, said
    bill = next(p for p in parts if p.kind == sections.BILL)
    last = last_own_article(blocks[bill.start:bill.end + 1])
    printed = max((int(n.group()) for p in passages for a in p.heading.articles if (n := re.match(r"\d+", a))), default=0)
    if not passages or last and printed <= last:
        return "document", doc, said
    unsettled = "whether the commentary speaks of the articles of the bill or of the agreement is not established."
    if not last:
        return "uncertain", None, f"The bill approves an agreement and where its own articles end was not found: {unsettled}"
    return ("uncertain", None, f"The bill approves an agreement. The commentary prints a heading for article {printed} and the bill's own text ends at "
                               f"article {last}: {unsettled}")


def opinion_basis(blocks: list, parts: list, kinds: Counter, opinion, passages: list) -> tuple:
    """Whose article numbers one opinion follows: the preliminary draft's, or, where article headings of it stand under
    its examination of an agreement, none that is established."""
    agreement = under_agreement(blocks, opinion.start, opinion.end, passages)
    if agreement:
        return ("uncertain", None, f"The Council of State gives its opinion on the preliminary draft. {agreement} of the {len(passages)} passages of this opinion "
                                   "stand under a sub-heading of its examination of an agreement: their article numbers are the agreement's, not those of the "
                                   "preliminary draft." + (" Which text each of the others follows is not stored." if agreement < len(passages) else ""))
    said = "The Council of State gives its opinion on the preliminary draft: the article numbers of the opinion are those of the preliminary draft. "
    if kinds[sections.OPINION] != 1 or kinds[sections.DRAFT] != 1 or kinds[sections.BILL] != 1:
        return ("preliminary-draft", None, said + f"The document prints {kinds[sections.OPINION]} opinion(s), {kinds[sections.DRAFT]} preliminary draft(s) and "
                                                  f"{kinds[sections.BILL]} heading(s) of a bill, so the draft and the bill could not be set side by side.")
    draft = next(p for p in parts if p.kind == sections.DRAFT)
    bill = next(p for p in parts if p.kind == sections.BILL)
    counted = {(name, language): numbered_articles(blocks, part.start, part.end, language)
               for name, part in (("draft", draft), ("bill", bill)) for language in ("nl", "fr")}
    drafts, bills = {counted["draft", "nl"], counted["draft", "fr"]}, {counted["bill", "nl"], counted["bill", "fr"]}
    if any(n == 0 for n, _ in drafts | bills):
        return "preliminary-draft", None, said + "The articles of the preliminary draft or of the bill could not be counted in both languages."
    if len({n for n, _ in drafts}) > 1 or len({n for n, _ in bills}) > 1:
        return "preliminary-draft", None, said + "The Dutch and the French text do not print the same number of articles, so the draft and the bill could not be set side by side."
    (draft_count, draft_divisions), (bill_count, bill_divisions) = counted["draft", "nl"], counted["bill", "nl"]
    if draft_count != bill_count:
        return ("preliminary-draft", None, said + f"The preliminary draft prints {draft_count} article(s) and the bill {bill_count}: "
                                                  "the numbers of the opinion are not those of the bill.")
    if draft_divisions != bill_divisions or counted["draft", "fr"][1] != counted["bill", "fr"][1]:  # chapters in one of them only are a difference too
        return ("preliminary-draft", None, said + f"The preliminary draft and the bill both print {bill_count} article(s) but divide them differently over "
                                                  "their chapters: the numbers of the opinion may not be those of the bill.")
    return ("preliminary-draft", None, said + f"The preliminary draft and the bill both print {bill_count} article(s), in Dutch and in French"
                                              + (", divided alike over their chapters" if draft_divisions else ", neither divided into chapters")
                                              + ". That does not establish that each article kept its number, so the opinion is listed and shown beside no change.")


def page_reading(doc: Document) -> str:
    """The reading the dossier page prints beside a report ("EERSTE LEZING/PREMIÈRE LECTURE"): first | second | ""."""
    lines = " ".join(str(note) for note in doc.notes) if isinstance(doc.notes, list) else ""
    found = [name for name, pattern in _PAGE_READING if pattern.search(lines)]
    return found[0] if len(found) == 1 else ""


def report_basis(doc: Document, cover_reading: str) -> tuple:
    """Whose article numbers the article headings of a report follow: (numbering, document or None, what it rests on)."""
    label = doc.type_label.upper().strip()
    if label != PLAIN_REPORT:
        return "uncertain", None, f"The dossier page lists this document as “{doc.type_label}”: which text its article numbers follow is not established."
    listed = page_reading(doc)
    if cover_reading and listed and cover_reading != listed:
        return ("uncertain", None, f"The first page of the report names the {cover_reading} reading and the dossier page the {listed} reading: "
                                   "which text its article numbers follow is not established.")
    reading = cover_reading or listed
    earlier = [d for d in doc.dossier.documents.all() if d.body == doc.body and d.number < doc.number]
    adopted = sorted((d for d in earlier if not d.is_main and d.type_label.upper().startswith(ADOPTED_PREFIXES)), key=lambda d: d.number)
    if reading == "second":
        firsts = [d for d in adopted if d.type_label.upper().startswith(FIRST_READING_PREFIX)]
        if len(firsts) == 1 and adopted[-1].pk == firsts[0].pk:
            return ("document", firsts[0], f"A report of the second reading: the committee discusses the articles adopted at first reading, which the dossier page "
                                           f"lists as document {firsts[0].number} (“{firsts[0].type_label}”).")
        return ("uncertain", None, f"A report of the second reading, and the dossier page lists {len(firsts)} document(s) with the articles adopted at first reading "
                                   f"before it ({len(adopted)} adopted text(s) in all): which text its article numbers follow is not established.")
    if adopted:
        return ("uncertain", None, f"An adopted text (document {adopted[-1].number}, “{adopted[-1].type_label}”) precedes this report in the dossier and the report "
                                   "names no second reading: which text its article numbers follow is not established.")
    mains = [d for d in doc.dossier.documents.all() if d.is_main and d.body == doc.body]
    if len(mains) != 1:
        return "uncertain", None, f"The dossier page lists {len(mains)} main documents: which text the article numbers of the report follow is not established."
    words = "A report of the first reading" if reading == "first" else "The report names no reading and no adopted text precedes it"
    return "document", mains[0], f"{words}: the committee discusses the articles of the main document ({mains[0].number})."


def _store_report(doc: Document, text, blocks: list) -> DiscussionReading:
    found = reports.read_report(blocks)
    reading = DiscussionReading.objects.create(doc_text=text, kind="report", origin=DISCUSSION_ORIGIN, reader_version=REPORT_VERSION, reading=found.reading,
                                               reading_printed=found.reading_printed, refused=found.refused, notes=_notes(found.notes, blocks), read_at=timezone.now())
    basis = report_basis(doc, found.reading)
    rows, stored = {}, {}
    count = 0
    for order, part in enumerate(found.parts):
        own = [(n, passage) for n, (index, passage) in enumerate(found.passages) if index == order]
        if part.kind not in (reports.ARTICLES, reports.VOTES) or (not part.follows and not own):
            said = NO_PASSAGES
        else:
            said = basis if part.follows else ("uncertain", None, "The heading of this part does not say that it discusses the articles of a text: "
                                                                  "which text the article numbers printed in it follow is not established.")
        rows[order] = _section(reading, order, part.kind, part.title, blocks, part.start, part.end, said)
        for (n, _), row in zip(own, _passages(rows[order], [p for _, p in own], blocks, count)):
            stored[n] = row
        count += len(own)
    VoteSentence.objects.bulk_create([
        VoteSentence(section=rows[part], passage=stored.get(passage) if passage is not None else None, order=order, language=vote.language,
                     sentence=vote.sentence, kind=vote.kind, anchor=blocks[vote.block].anchor, page=blocks[vote.block].page)
        for order, (part, passage, vote) in enumerate(found.votes)])
    return reading


DOTTED_NOTE = ("The heading prints only numbers with dots: the comparison of versions reads whole article numbers, and this software does not establish "
               "whose article such a number is (the text's own, or one the text inserts into a code).")


def numbering_of(section: DocumentSection, articles: list) -> tuple:
    """Whose article numbers one passage of a part follows, as every page and file says it: (numbering, the document
    whose versions it is shown beside or None, what that rests on). As the part's, except that a passage under numbers
    with dots alone is shown beside nothing."""
    if section.basis_document_id and not in_comparison(articles):
        return "uncertain", None, f"{section.basis_note} {DOTTED_NOTE}"
    return section.numbering, section.basis_document if section.basis_document_id else None, section.basis_note


def found_the_vote(votes) -> bool:
    """A report with no part headed as its votes stores only sentences of record. A printed result on the whole, or the
    committee's opinion on a part of a bill, shows that its vote was found; a withdrawal of amendments, a vote on a request
    (a hearing), or a vote on a single amendment or article shows no such thing."""
    return any(vote.kind == reports.TEXT and reports.decides_the_whole(vote.sentence) for vote in votes)


STATES = ("read", "part", "none", "refused")
# Notes that say article headings or vote sentences of the document itself were left unread. A heading behind the signature of a report
# (an annex, a note of the legal service) is outside what this reader reads by design, and is no such note.
UNREAD_NOTES = ("outside", "votes-outside")


def state(reading: DiscussionReading) -> dict:
    """What a stored reading amounts to, for the logs and the counts: {state, passages, votes, shown, listed_only, reasons}.
    state: "read" (passages under article headings or vote sentences were found and nothing was left out), "part"
    (article headings elsewhere in the document were not read, or no part is headed as the votes and no vote on the whole
    was found among the sentences stored; "votes-outside" is a note of readers before reports-0.3),
    "none" (the document prints neither in what this reader reads), "refused" (the reader could not read it). shown: passages that may stand beside a change;
    listed_only: the others, whose numbering is not established or whose heading prints numbers with dots only."""
    passages = Passage.objects.filter(section__reading=reading)
    total = passages.count()
    based = list(passages.filter(section__basis_document__isnull=False).values_list("articles", flat=True))
    shown = sum(map(in_comparison, based))
    reasons = ([reading.refused] if reading.refused else []) + [note["message"] for note in reading.notes]
    reasons += [s.basis_note for s in reading.sections.filter(basis_document__isnull=True).exclude(numbering="") if s.passages.exists()]
    if shown < len(based):
        reasons.append(DOTTED_NOTE)
    votes = list(VoteSentence.objects.filter(section__reading=reading).only("kind", "sentence"))
    unread = any(note["key"] in UNREAD_NOTES or (note["key"] == "no-discussion" and votes and not found_the_vote(votes)) for note in reading.notes)
    return {"state": "refused" if reading.refused else "part" if unread else "read" if total or votes else "none", "passages": total, "shown": shown,
            "listed_only": total - shown, "votes": len(votes), "reasons": reasons}


def passage_blocks(passage: Passage) -> list[dict]:
    """The printed text of a passage, block by block: [{anchor, page, text}] with the stored line ends. Of its first
    block the lines from the heading on, of its last block the lines before the next heading. A passage that could not
    be read stands in its place with an empty text and its reason under "not_read"."""
    text = passage.section.reading.doc_text
    printed = TextBlock.objects.filter(doc_text=text, role__in=(*TEXT_ROLES, NOT_TEXT), margin=False).order_by("order")
    held = list(printed.filter(order__gte=passage.from_order, order__lte=passage.to_order))
    if held and UNREAD in held[-1].text:  # the letters missing in its last block are the areas stored after it
        later = printed.filter(order__gt=passage.to_order)
        body = later.filter(role__in=TEXT_ROLES).values_list("order", flat=True).first()
        held += later.filter(role=NOT_TEXT) if body is None else later.filter(role=NOT_TEXT, order__lt=body)
    out = []
    for block in held:
        if passage.language != "und" and block.language not in (passage.language, "und"):
            continue
        if block.role == NOT_TEXT:
            out.append({"anchor": block.anchor, "page": block.page, "text": "", "not_read": block.text})
            continue
        rows = [line.strip() for line in block.text.split("\n") if line.strip()]
        lo = passage.line if block.order == passage.from_order else 0
        hi = passage.to_line if block.order == passage.to_order and passage.to_line is not None else len(rows)
        if rows[lo:hi]:
            out.append({"anchor": block.anchor, "page": block.page, "text": "\n".join(rows[lo:hi])})
    return out
