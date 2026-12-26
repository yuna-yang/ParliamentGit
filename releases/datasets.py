"""The CSV files of the downloads page: one definition per table, used both to write the file and to print the data
dictionary, so the two cannot drift.

A table is a list of columns (name, description, how to read the value from a row) and a source of rows that is
iterated from the database in chunks: a file is never held in memory. Every row carries the official URL and the
digest of the stored copy it was read from, and `origin`: "software" when this site's software read or found the
row and no editor checked it, "editor" when an editor entered it in a case file.
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from datetime import date, datetime
from typing import Callable, Iterable, Iterator

from django.db.models import IntegerField
from django.db.models.functions import Cast

from crosscheck.models import CrossCheck
from legislation.models import Amendment, DocumentText, Passage, TextStage, VoteSentence
from proceedings.models import Ballot, Decision, Intervention
from sources.bulk import PAGE_KIND
from sources.models import Document, Dossier, ImportRun

CHUNK = 2000
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")
SOFTWARE, EDITOR = "software", "editor"


@dataclass(frozen=True)
class Column:
    name: str
    description: str
    get: Callable


@dataclass(frozen=True)
class Table:
    name: str
    title: str
    row_is: str  # what one row is, for the page
    columns: tuple
    rows: Callable[..., Iterable]
    count: Callable[[], int] | None = None
    per_dossier: bool = False


def safe_cell(value) -> str:
    """A value as the text of a cell. A cell that would start a formula in a spreadsheet gets a leading apostrophe
    (OWASP "CSV injection", CWE-1236); the data dictionary says so, because legal text often starts with a dash."""
    if value is None:
        return ""
    if value is True or value is False:
        return "true" if value else "false"
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, int):
        return str(value)  # a number carries no text; a negative one is not a formula
    text = str(value)
    return "'" + text if text.startswith(FORMULA_STARTS) else text


class _Echo:
    def write(self, value):
        return value


def csv_lines(table: Table, **scope) -> Iterator[str]:
    """The file line by line: the header, then one line per row as the database gives them."""
    writer = csv.writer(_Echo())
    yield writer.writerow([c.name for c in table.columns])
    for row in table.rows(**scope):
        yield writer.writerow([safe_cell(c.get(row)) for c in table.columns])


def editor_case_ids() -> set:
    """Dossiers that hold, or were ever built from, an editor's case file: the same test as
    sources.bulk.holds_editor_records, made for all dossiers at once (a test compares the two)."""
    ids = set(TextStage.objects.filter(origin="editor").values_list("dossier_id", flat=True))
    ids |= set(Decision.objects.values_list("dossier_id", flat=True))
    ids |= set(Intervention.objects.values_list("dossier_id", flat=True))
    codes = {code for code, versions in ImportRun.objects.values_list("case_code", "parser_versions") if set(versions or {}) - {PAGE_KIND}}
    if codes:
        ids |= {d.pk for d in Dossier.objects.only("legislature", "chamber", "number") if d.code in codes}
    return ids


def _source(prefix: str, what: str, snapshot: Callable) -> tuple:
    """The three columns that name a stored copy. `snapshot(row)` may give None where a row has no such copy."""
    def of(attribute):
        return lambda row: getattr(snapshot(row), attribute, None)

    return (
        Column(f"{prefix}source_url", f"Official URL of {what}.", of("url")),
        Column(f"{prefix}source_sha256", f"SHA-256 digest of the stored copy of {what}, as received from the official site.", of("sha256")),
        Column(f"{prefix}source_retrieved_at", f"When the stored copy of {what} was taken from the official site (ISO 8601, UTC).", of("retrieved_at")),
    )


ORIGIN_SOFTWARE = Column("origin", "Always “software”: read from the official source by this site's software; no editor checked this row.", lambda row: SOFTWARE)
EDITOR_CASE = ("“true” when the dossier is kept in an editor's case file (the editor named its sources and declared what must be found in them); "
               "“false” when it was read in bulk and nobody checked it.")


def _dossiers() -> Iterable:
    cases = editor_case_ids()
    rows = Dossier.objects.select_related("latest_snapshot").annotate(n=Cast("number", IntegerField())).order_by("legislature", "chamber", "n", "id")
    for d in rows.iterator(chunk_size=CHUNK):
        d.editor_case = d.pk in cases
        yield d


def _documents() -> Iterable:
    cases = editor_case_ids()
    rows = (Document.objects.select_related("dossier", "snapshot", "text__snapshot").prefetch_related("authors")
            .annotate(n=Cast("dossier__number", IntegerField())).order_by("dossier__legislature", "dossier__chamber", "n", "body", "number", "id"))
    for doc in rows.iterator(chunk_size=CHUNK):
        doc.editor_case = doc.dossier_id in cases
        yield doc


def _text(doc):
    return getattr(doc, "text", None)


def _text_versions() -> Iterable:
    return (TextStage.objects.select_related("dossier", "document__text__snapshot", "same_as__document")
            .annotate(n=Cast("dossier__number", IntegerField())).order_by("dossier__legislature", "dossier__chamber", "n", "order", "id")
            .iterator(chunk_size=CHUNK))


def _amendments() -> Iterable:
    return (Amendment.objects.select_related("document__dossier", "document__text__snapshot").prefetch_related("parts")
            .annotate(n=Cast("document__dossier__number", IntegerField()))
            .order_by("document__dossier__legislature", "document__dossier__chamber", "n", "document__number", "number", "id")
            .iterator(chunk_size=CHUNK))


_READING = "section__reading__doc_text__document"


def _passages() -> Iterable:
    return (Passage.objects.select_related(f"{_READING}__dossier", "section__reading__doc_text__snapshot", "section__basis_document")
            .annotate(n=Cast(f"{_READING}__dossier__number", IntegerField()))
            .order_by(f"{_READING}__dossier__legislature", f"{_READING}__dossier__chamber", "n", f"{_READING}__number", "order", "id")
            .iterator(chunk_size=CHUNK))


def _vote_sentences() -> Iterable:
    return (VoteSentence.objects.select_related(f"{_READING}__dossier", "section__reading__doc_text__snapshot", "passage")
            .annotate(n=Cast(f"{_READING}__dossier__number", IntegerField()))
            .order_by(f"{_READING}__dossier__legislature", f"{_READING}__dossier__chamber", "n", f"{_READING}__number", "order", "id")
            .iterator(chunk_size=CHUNK))


def _read_from(row):
    """The document a passage or a vote sentence was read from."""
    return row.section.reading.doc_text.document


def _cross_checks() -> Iterable:
    return (CrossCheck.objects.select_related("dossier__latest_snapshot", "document__text__snapshot")
            .annotate(n=Cast("dossier__number", IntegerField())).order_by("dossier__legislature", "dossier__chamber", "n", "kind", "key", "id")
            .iterator(chunk_size=CHUNK))


def _cross_check_source(check):
    """The stored copy a cross-check row is about: the PDF of its document, or the dossier page for a row about the dossier."""
    return check.document.text.snapshot if check.document_id and hasattr(check.document, "text") else check.dossier.latest_snapshot


def _part(language: str, role: str) -> Callable:
    """The paragraphs of an amendment stored under one heading in one language, in printed order, a blank line between
    two. The parts come from the prefetch: no query per cell."""
    return lambda am: "\n\n".join(p.text for p in am.parts.all() if p.language == language and p.role == role)


def _part_columns() -> tuple:
    what = {"target": "what the amendment is about (an article, a chapter, the title), as printed under its heading",
            "instruction": "the instruction (what to replace, insert or delete)",
            "proposed": "the wording the amendment proposes, as printed between quotation marks",
            "justification": "the justification the sponsor gives"}
    return tuple(Column(f"{role}_{lang}", f"{name}: {text}. Empty when the amendment was not read or prints none.", _part(lang, role))
                 for role, text in what.items() for lang, name in (("nl", "Dutch"), ("fr", "French")))


def _roll_calls() -> Iterable:
    return (Decision.objects.filter(roll_call__isnull=False).select_related("dossier", "sitting__snapshot", "roll_call", "amendment__document")
            .order_by("sitting__held_on", "sitting__number", "index", "id").iterator(chunk_size=CHUNK))


def _ballots() -> Iterable:
    return (Ballot.objects.select_related("roll_call__sitting__snapshot", "member")
            .order_by("roll_call__sitting__held_on", "roll_call__sitting__number", "roll_call__number", "member__name_printed", "id")
            .iterator(chunk_size=CHUNK))


def _paragraphs(dossier=None) -> Iterable:
    """Every block of every stored text; of one dossier when one is given. The whole collection is over a million
    rows: the page offers it per dossier only (see the design record of add-citations-and-data).
    One query per document, so a row costs one object and no join."""
    texts = DocumentText.objects.select_related("document__dossier", "snapshot")
    if dossier is not None:
        texts = texts.filter(document__dossier=dossier)
    for text in texts.order_by("document__dossier_id", "document__body", "document__number", "id"):
        for block in text.blocks.order_by("order").iterator(chunk_size=CHUNK):
            block.doc_text = text
            yield block


TABLES = (
    Table(
        name="dossiers", title="Dossiers", row_is="One row per dossier, as its page on the Chamber's site prints it.", rows=_dossiers, count=Dossier.objects.count,
        columns=(
            Column("dossier", "Code of the dossier: legislature, K for the Chamber, number (55K3719).", lambda d: d.code),
            Column("jurisdiction", "Country code (BE).", lambda d: d.jurisdiction),
            Column("chamber", "K = Chamber of Representatives.", lambda d: d.chamber),
            Column("legislature", "Number of the legislature.", lambda d: d.legislature),
            Column("number", "Number of the dossier within the legislature.", lambda d: d.number),
            Column("title", "Title as printed on the Dutch dossier page.", lambda d: d.title),
            Column("submitted_on", "Submission date as listed (ISO date); empty when the page lists none.", lambda d: d.submitted_on),
            Column("submitted_on_label_printed", "“false” when the page prints the submission date in a row without a label (it then equals the labelled filing "
                   "date of the main document); “true” when the row is labelled; empty without a date.", lambda d: d.submission_label_printed),
            Column("chamber_vote_on", "Date of the vote in the Chamber as listed on the dossier page (ISO date).", lambda d: d.chamber_vote_on),
            Column("senate_vote_on", "Date of the vote in the Senate as listed on the dossier page (ISO date).", lambda d: d.senate_vote_on),
            Column("law_dated_on", "Date of the law as listed (ISO date). Not the date it takes effect.", lambda d: d.law_dated_on),
            Column("gazette_published_on", "Date of publication in the Official Gazette as listed (ISO date).", lambda d: d.gazette_published_on),
            Column("gazette_number", "Number in the Official Gazette as printed.", lambda d: d.gazette_number),
            Column("status_printed", "Status lines as printed, separated by “ | ”; empty when the page prints no status.", lambda d: " | ".join(d.status_labels)),
            Column("editor_case", EDITOR_CASE, lambda d: d.editor_case),
            ORIGIN_SOFTWARE,
            *_source("", "the dossier page", lambda d: d.latest_snapshot),
        ),
    ),
    Table(
        name="documents", title="Documents", row_is="One row per document listed on a dossier page (Chamber documents and the Senate documents the page lists).",
        rows=_documents, count=Document.objects.count,
        columns=(
            Column("dossier", "Code of the dossier.", lambda doc: doc.dossier.code),
            Column("document", "Code of the document as printed (55K3719004).", lambda doc: doc.code_raw),
            Column("body", "K = Chamber document, S = Senate document listed on the page.", lambda doc: doc.body),
            Column("number", "Number of the document as printed (004).", lambda doc: doc.number),
            Column("is_main", "“true” for the dossier's main document.", lambda doc: doc.is_main),
            Column("type_printed", "Type label as printed (Dutch).", lambda doc: doc.type_label),
            Column("filed_on", "Filing date printed next to the document (ISO date).", lambda doc: doc.filed_on),
            Column("distributed_on", "Distribution date as printed (ISO date).", lambda doc: doc.distributed_on),
            Column("pdf_url", "Official URL of the document's PDF as listed; empty when the page gives none.", lambda doc: doc.pdf_url),
            Column("authors_printed", "Author lines as printed, in their order, separated by “ | ”. A listed author tabled the document; it says nothing about a vote.",
                   lambda doc: " | ".join(a.printed for a in doc.authors.all())),
            Column("notes_printed", "Other lines printed with the document, separated by “ | ”.", lambda doc: " | ".join(str(n) for n in doc.notes)),
            Column("text_pages", "Pages of the PDF whose text this site stores; empty when the text is not stored.", lambda doc: getattr(_text(doc), "page_count", None)),
            Column("text_extractor", "Version of the software that read the text from the PDF.", lambda doc: getattr(_text(doc), "extractor_version", None)),
            *_source("text_", "the PDF the stored text was read from (empty when no text is stored)", lambda doc: getattr(_text(doc), "snapshot", None)),
            Column("editor_case", EDITOR_CASE, lambda doc: doc.editor_case),
            ORIGIN_SOFTWARE,
            *_source("", "the dossier page that lists the document", lambda doc: doc.snapshot),
        ),
    ),
    Table(
        name="text_versions", title="Text versions",
        row_is="One row per version of a bill's text located in the stored documents (as introduced, adopted in committee, adopted in plenary …).",
        rows=_text_versions, count=TextStage.objects.count,
        columns=(
            Column("dossier", "Code of the dossier.", lambda st: st.dossier.code),
            Column("key", "Name of the version within the dossier, as used in addresses (from=, to=).", lambda st: st.key),
            Column("position", "Order of the version within the dossier, from 0.", lambda st: st.order),
            Column("label", "Label of the version.", lambda st: st.label),
            Column("document", "Code of the document the version is located in, or that makes the statement in same_as.", lambda st: st.document.code_raw),
            Column("from_anchor", "Anchor of the first paragraph of the version in that document; empty for a statement.", lambda st: st.from_anchor),
            Column("to_anchor", "Anchor of the last paragraph of the version; empty for a statement.", lambda st: st.to_anchor),
            Column("same_as", "Key of the version this one is identical to by the document's own statement; empty otherwise.", lambda st: st.same_as.key if st.same_as else ""),
            Column("evidence_anchor", "Anchor of the paragraph that makes that statement.", lambda st: st.evidence_anchor),
            Column("text_in_document", "Code of the document whose paragraphs are the text of this version (differs from document for a statement).",
                   lambda st: st.source().document.code_raw),
            Column("note", "Note recorded with the version.", lambda st: st.note),
            Column("origin", "“editor”: declared by an editor in a case file. “software”: found by software from the headings and closing lines the Chamber prints, "
                   "and checked by no editor; it may start or end a few lines off.", lambda st: SOFTWARE if st.origin == "detected" else EDITOR),
            Column("finder_version", "For a version found by software: the version of the finder.", lambda st: st.finder_version),
            *_source("", "the PDF of the document named in the column document", lambda st: st.document.text.snapshot),
        ),
    ),
    Table(
        name="amendments", title="Amendments",
        row_is="One row per amendment found on an amendment sheet whose text is stored: read, or found and not read (then not_read gives the reason and the "
               "text columns are empty). An amendment is a proposal; nothing here says whether it was adopted.",
        rows=_amendments, count=Amendment.objects.count,
        columns=(
            Column("dossier", "Code of the dossier.", lambda am: am.document.dossier.code),
            Column("document", "Code of the amendment sheet.", lambda am: am.document.code_raw),
            Column("number", "Number of the amendment as printed in its heading.", lambda am: am.number),
            Column("sub_amendment_of", "Number of the amendment this one amends, when the sheet prints that under the heading; empty otherwise.", lambda am: am.parent_number),
            Column("heading_nl", "The sponsors as printed in the Dutch heading (“Nr. 3 van …”), without the number.", lambda am: am.sponsor_printed_nl),
            Column("heading_fr", "The sponsors as printed in the French heading (“N° 3 de …”).", lambda am: am.sponsor_printed_fr),
            Column("withdrawn_printed_nl", "The marker printed under the Dutch heading when the sheet marks the amendment as withdrawn; empty otherwise.", lambda am: am.withdrawn_printed_nl),
            Column("withdrawn_printed_fr", "The same marker, French.", lambda am: am.withdrawn_printed_fr),
            Column("signed_printed", "The signature lines printed under the amendment, as printed, separated by “; ”. No person is identified beyond the printed name.",
                   lambda am: "; ".join(s["text"] for s in am.signatures)),
            *_part_columns(),
            Column("first_anchor", "Anchor of the block the amendment's heading stands in, in the stored text of the sheet.",
                   lambda am: next((p.anchor for p in am.parts.all() if p.role == "heading"), "")),
            Column("not_read", "Empty when the amendment was read. Otherwise the reason the software gave for not placing its text; read the amendment in the official PDF.",
                   lambda am: am.not_read),
            Column("reader_version", "Version of the software that read the amendment.", lambda am: am.parser_version),
            Column("origin", "“software”: read by software from the sheet, checked by no editor; a paragraph may stand under the wrong heading. "
                   "“editor”: read by the same software for a case file, where an editor follows up what it could not settle.",
                   lambda am: SOFTWARE if am.origin == "software" else EDITOR),
            *_source("", "the PDF of the amendment sheet", lambda am: am.document.text.snapshot),
        ),
    ),
    Table(
        name="roll_calls", title="Roll calls",
        row_is="One row per question a dossier was put to a roll-call vote on in plenary. A roll call whose result the house applied to a further question has a row for each question.",
        rows=_roll_calls, count=Decision.objects.filter(roll_call__isnull=False).count,
        columns=(
            Column("dossier", "Code of the dossier the question concerns, by the document references the report prints.", lambda d: d.dossier.code),
            Column("legislature", "Number of the legislature.", lambda d: d.sitting.legislature),
            Column("sitting", "Number of the plenary sitting (of its integral report).", lambda d: d.sitting.number),
            Column("held_on", "Date printed at the top of the report (ISO date).", lambda d: d.sitting.held_on),
            Column("vote", "Number of the roll call within the sitting. With legislature and sitting it joins to the ballots file.", lambda d: d.roll_call.number),
            Column("decision_kind", "“roll-call”: the vote was taken on this question. “carried-over”: the house applied the result of the previous roll call to this question.",
                   lambda d: d.kind),
            Column("paragraph", "Position of the vote marker in the report as stored on this site.", lambda d: d.index),
            Column("subject_nl", "The question as printed, Dutch.", lambda d: d.subject_nl),
            Column("subject_fr", "The question as printed, French.", lambda d: d.subject_fr),
            Column("outcome_nl", "The result as printed, Dutch.", lambda d: d.outcome_nl),
            Column("outcome_fr", "The result as printed, French.", lambda d: d.outcome_fr),
            Column("yes", "Votes in favour, as counted in the annex of the report.", lambda d: d.roll_call.yes),
            Column("no", "Votes against, as counted in the annex.", lambda d: d.roll_call.no),
            Column("abstain", "Abstentions, as counted in the annex.", lambda d: d.roll_call.abstain),
            Column("totals_agree", "“true” when the count printed at the vote, the count in the annex and the number of names all agree.", lambda d: d.roll_call.totals_agree),
            Column("annex_paragraph", "Position of the list of names in the report as stored on this site.", lambda d: d.roll_call.annex_index),
            Column("editor_link_amendment_document", "Entered by an editor: code of the amendment sheet this question decided; empty when no editor linked it.",
                   lambda d: d.amendment.document.code_raw if d.amendment else ""),
            Column("editor_link_amendment_number", "Entered by an editor: number of the amendment on that sheet.", lambda d: d.amendment.number if d.amendment else ""),
            Column("editor_link_whole_text", "Entered by an editor: “true” when this is the vote on the whole text.", lambda d: d.whole_text),
            Column("editor_link_note", "Entered by an editor: the reason for the link.", lambda d: d.link_note),
            Column("origin", "Always “software” for the vote itself (question, result, counts): read from the report by software. The editor_link columns are an editor's.",
                   lambda d: SOFTWARE),
            *_source("", "the integral report of the sitting", lambda d: d.sitting.snapshot),
        ),
    ),
    Table(
        name="ballots", title="Ballots", row_is="One row per name printed under a roll call: how that member voted on that question. A ballot says how, not why.",
        rows=_ballots, count=Ballot.objects.count,
        columns=(
            Column("legislature", "Number of the legislature.", lambda b: b.roll_call.sitting.legislature),
            Column("sitting", "Number of the plenary sitting.", lambda b: b.roll_call.sitting.number),
            Column("held_on", "Date printed at the top of the report (ISO date).", lambda b: b.roll_call.sitting.held_on),
            Column("vote", "Number of the roll call within the sitting.", lambda b: b.roll_call.number),
            Column("name_printed", "The name as printed in the annex (family name first). No person is identified beyond this printed name.", lambda b: b.member.name_printed),
            Column("choice", "“yes”, “no” or “abstain”, by the list the name is printed in.", lambda b: b.choice),
            ORIGIN_SOFTWARE,
            *_source("", "the integral report of the sitting", lambda b: b.roll_call.sitting.snapshot),
        ),
    ),
    Table(
        name="cross_checks", title="Cross-checks of the extraction steps",
        row_is="One row per question that several program methods, written apart, answered about one dossier or document: where a version of the text starts and "
               "ends, the text read from a PDF, the number and date of a document, the counts of changed paragraphs, the amendments on a sheet; and one row per "
               "dossier page tested against rules it must satisfy on its own (one source, no second method). Agreement of the methods is evidence, not proof: "
               "methods that share an input share its errors, and no person has looked.",
        rows=_cross_checks, count=CrossCheck.objects.count,
        columns=(
            Column("dossier", "Code of the dossier.", lambda c: c.dossier.code),
            Column("check", "Which question: version-bounds, pdf-text, document-facts, page-rules, change-counts, amendment-numbers or document-parts. The page /checks/<legislature>/ "
                   "describes the methods of each and what they share.", lambda c: c.kind),
            Column("document", "Code of the document the row is about; empty for a row about the dossier as a whole.", lambda c: c.document.code_raw if c.document_id else ""),
            Column("language", "nl or fr for a count of changed paragraphs; empty otherwise.", lambda c: c.key if c.kind == "change-counts" else ""),
            Column("verdict", "“agree”: every method that answered gives the same answer. “tolerance”: they differ by no more than the tolerance stated for the check "
                   "(not counted as agreement). “disagree”: they differ by more, so at least one is wrong. “unanswered”: fewer than two methods could answer, so "
                   "nothing was compared. The check page-rules has one source and no second method, so its rows are never “agree”: “holds” (no rule that could be "
                   "tested is broken; this does not say the page was read rightly), “broken” (at least one rule is), “unanswered” (no rule could be tested).",
                   lambda c: c.verdict),
            Column("methods_answered", "How many of the methods gave an answer. For version-bounds this counts the bookmark of the PDF too, which gives pages and not "
                   "paragraphs. For page-rules: how many of the rules could be tested (a rule is not tested when the page prints no values for it).",
                   lambda c: c.answered),
            Column("summary", "In words: what differs, or why nothing was compared.", lambda c: c.summary),
            Column("difference", "Size of the difference in the unit of the check: blocks of text (version-bounds), characters plus lines (pdf-text), facts "
                   "(document-facts), rules broken (page-rules), paragraphs (change-counts), amendment numbers (amendment-numbers), parts of a document (document-parts). 0 when the methods agree.",
                   lambda c: c.measure),
            Column("answers", "What each method answered, as JSON: a list of {name, version, answer, reason, shares} in a fixed order; answer is null when the method "
                   "could not answer (for page-rules: when the rule could not be tested) and reason says why; shares names the input the method has in common "
                   "with others.",
                   lambda c: json.dumps(c.methods, ensure_ascii=False, separators=(",", ":"))),
            Column("compared_at", "When the row was made (ISO 8601, UTC).", lambda c: c.computed_at),
            Column("origin", "Always “software”: every method is a program, and no editor checked this row.", lambda c: SOFTWARE),
            *_source("", "what the row is about: the PDF of its document, or the dossier page for a row about the dossier as a whole", _cross_check_source),
        ),
    ),
    Table(
        name="passages", title="Passages printed under an article heading",
        row_is="One row per passage: what a document prints under one article heading, in one language, in the commentary on the articles, in the opinion of the "
               "Council of State or in the article-by-article part of a committee report. A passage is tied to an article by its printed heading alone. The row gives "
               "where the passage stands, not its text (the text is in the paragraphs of the document). Nothing here says a passage is why a text changed.",
        rows=_passages, count=Passage.objects.count,
        columns=(
            Column("dossier", "Code of the dossier.", lambda p: _read_from(p).dossier.code),
            Column("document", "Code of the document the passage is printed in.", lambda p: _read_from(p).code_raw),
            Column("document_type", "The type of that document as the dossier page prints it.", lambda p: _read_from(p).type_label),
            Column("part", "The part of the document the passage stands in: commentary (commentary on the articles), opinion (opinion of the Council of State), "
                   "article-discussion or votes (the part of a committee report so headed).", lambda p: p.section.kind),
            Column("part_heading", "The heading of that part as printed; a Dutch and a French heading joined by “ / ”.", lambda p: p.section.heading),
            Column("reading", "For a committee report: first or second, as its first page prints; empty when it prints neither, and for other documents.",
                   lambda p: p.section.reading.reading),
            Column("language", "nl, fr, or und when the language of the heading's block could not be determined.", lambda p: p.language),
            Column("heading", "The article heading as printed.", lambda p: p.heading),
            Column("articles", "The article numbers the heading names, as printed, in one spelling (“1er” is 1), separated by “; ”. A range of whole numbers is spelled "
                   "out; “unique” is the heading of a text of one article.", lambda p: "; ".join(p.articles)),
            Column("range_ends_only", "“true” when the heading prints a range between numbers that are not whole (5/1 to 5/4): only its first and last number are listed.",
                   lambda p: p.ends_only),
            Column("numbering", "Whose article numbers the heading follows: document (the document named in numbering_document), preliminary-draft (the preliminary "
                   "draft printed in the same document, whose numbers can differ from the bill's; they are never translated), uncertain (not established).",
                   lambda p: p.section.numbering),
            Column("numbering_document", "Code of the document whose versions of the text the passage is shown beside on this site; empty when it is shown beside none.",
                   lambda p: p.section.basis_document.code_raw if p.section.basis_document_id else ""),
            Column("numbering_note", "What the numbering was taken from, or why it is not established.", lambda p: p.section.basis_note),
            Column("page", "Page of the PDF the heading stands on.", lambda p: p.page),
            Column("to_page", "Page of the PDF the passage ends on.", lambda p: p.to_page),
            Column("anchor", "Anchor of the block of the heading in the stored text of the document.", lambda p: p.anchor),
            Column("line", "Line of that block the heading stands on, from 0.", lambda p: p.line),
            Column("to_anchor", "Anchor of the last block of the passage.", lambda p: p.to_anchor),
            Column("page_path", "Path of the passage on this site, where it is shown as printed.",
                   lambda p: f"/d/{_read_from(p).dossier.code}/discussion/{_read_from(p).number}/{p.ref}/"),
            Column("reader_version", "Versions of the software that marked the part and the passage.", lambda p: p.section.reading.reader_version),
            ORIGIN_SOFTWARE,
            *_source("", "the PDF of the document", lambda p: p.section.reading.doc_text.snapshot),
        ),
    ),
    Table(
        name="committee_votes", title="Sentences of committee reports that print a vote",
        row_is="One row per sentence of a committee report that prints a vote of the committee on an article, an amendment or the text, exactly as printed. "
               "The sentence is the whole record: no result is derived from it for an article or an amendment, and no member's vote is in it.",
        rows=_vote_sentences, count=VoteSentence.objects.count,
        columns=(
            Column("dossier", "Code of the dossier.", lambda v: _read_from(v).dossier.code),
            Column("document", "Code of the committee report.", lambda v: _read_from(v).code_raw),
            Column("reading", "first or second, as the first page of the report prints; empty when it prints neither.", lambda v: v.section.reading.reading),
            Column("language", "nl or fr.", lambda v: v.language),
            Column("sentence", "The sentence as printed, on one line; a hyphen at the end of a printed line is kept.", lambda v: v.sentence),
            Column("names_first", "What the sentence names first: article, amendment, text (the text as a whole, its title or a division) or unnamed (it speaks of what "
                   "the sentence before it names). A reading aid; it says nothing about the result.", lambda v: v.kind),
            Column("under_heading", "The article heading the sentence is printed under, as printed; empty when it stands under none or names the text as a whole.",
                   lambda v: v.passage.heading if v.passage_id else ""),
            Column("under_articles", "The article numbers that heading names, separated by “; ”. They are numbers of the text the report discusses "
                   "(see the passages file), not of every version.", lambda v: "; ".join(v.passage.articles) if v.passage_id else ""),
            Column("page", "Page of the PDF the sentence stands on.", lambda v: v.page),
            Column("anchor", "Anchor of the block the sentence stands in, in the stored text of the report.", lambda v: v.anchor),
            Column("reader_version", "Versions of the software that read the report.", lambda v: v.section.reading.reader_version),
            ORIGIN_SOFTWARE,
            *_source("", "the PDF of the report", lambda v: v.section.reading.doc_text.snapshot),
        ),
    ),
    Table(
        name="paragraphs", title="Paragraphs of the stored texts", per_dossier=True, rows=_paragraphs,
        row_is="One row per block of text read from a PDF: usually a paragraph, sometimes a heading, a table cell or a signature line. Offered for one dossier at a time.",
        columns=(
            Column("dossier", "Code of the dossier.", lambda b: b.doc_text.document.dossier.code),
            Column("document", "Code of the document.", lambda b: b.doc_text.document.code_raw),
            Column("anchor", "Anchor of the block within this stored copy of the PDF (p3-7: page 3, block 7); what statements on this site cite.", lambda b: b.anchor),
            Column("position", "Reading order within the document, from 0.", lambda b: b.order),
            Column("page", "Page of the PDF file (can differ from the number printed on the sheet).", lambda b: b.page),
            Column("band", "Horizontal strip of the page the block stands in.", lambda b: b.band),
            Column("column_index", "Column within the strip, from 0.", lambda b: b.column),
            Column("columns_in_band", "Number of columns in the strip.", lambda b: b.columns),
            Column("language", "fr, nl, de, or und when the software could not determine the language.", lambda b: b.language),
            Column("role", "“body” for text, “running” for a page header or footer.", lambda b: b.role),
            Column("text", "The text as read, one printed line per line; a word split at a line end keeps its hyphen.", lambda b: b.text),
            Column("extractor", "Version of the software that read the text from the PDF.", lambda b: b.doc_text.extractor_version),
            ORIGIN_SOFTWARE,
            *_source("", "the PDF", lambda b: b.doc_text.snapshot),
        ),
    ),
)
BY_NAME = {t.name: t for t in TABLES}
