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
from collections import namedtuple
from dataclasses import dataclass
from datetime import date, datetime
from typing import Callable, Iterable, Iterator

from django.db.models import IntegerField
from django.db.models.functions import Cast

from crosscheck.models import CONFLICT, UNANSWERED, CrossCheck
from legislation.discussion import numbering_of
from legislation.models import Amendment, DocumentText, Passage, TextStage, VoteSentence
from legislation.pdftext import NOT_TEXT
from people.models import Person, PrintedName, RegisterLine, RosterName
from proceedings.models import Ballot, Decision, Intervention, RollCall, VoteQuestion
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


Outcome = namedtuple("Outcome", "status key reason method")


def name_outcomes() -> dict:
    """{(legislature, printed text): Outcome} for every printed name `match_names` stored: one query for a whole file,
    never one per row. A text without a stored outcome is not in it (the names were not matched yet)."""
    rows = PrintedName.objects.values_list("legislature", "printed", "status", "person__key", "reason", "method_version")
    return {(legislature, printed): Outcome(status, key or "", reason, method) for legislature, printed, status, key, reason, method in rows.iterator(chunk_size=CHUNK)}


def _amendments() -> Iterable:
    outcomes = name_outcomes()
    rows = (Amendment.objects.select_related("document__dossier", "document__text__snapshot", "document__sheet_reading").prefetch_related("parts")
            .annotate(n=Cast("document__dossier__number", IntegerField()))
            .order_by("document__dossier__legislature", "document__dossier__chamber", "n", "document__number", "number", "id"))
    for am in rows.iterator(chunk_size=CHUNK):
        am.signed_outcomes = [outcomes.get((am.document.dossier.legislature, line["text"])) for line in am.signatures]
        yield am


def _signed(attribute: str, separator: str = "; ") -> Callable:
    """One value per signature line, in printed order, joined like signed_printed; empty for a line without a stored outcome."""
    return lambda am: separator.join(getattr(o, attribute) if o else "" for o in am.signed_outcomes)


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
            "annex": "a proposal that the sheet prints as an annex to the amendment",
            "justification": "the justification the sponsor gives"}
    return tuple(Column(f"{role}_{lang}", f"{name}: {text}. Empty when the amendment was not read or prints none.", _part(lang, role))
                 for role, text in what.items() for lang, name in (("nl", "Dutch"), ("fr", "French")))


def _roll_calls() -> Iterable:
    return (Decision.objects.filter(roll_call__isnull=False).select_related("dossier", "sitting__snapshot", "roll_call", "amendment__document")
            .order_by("sitting__held_on", "sitting__number", "index", "id").iterator(chunk_size=CHUNK))


BallotRow = namedtuple("BallotRow", "legislature sitting held_on vote name_printed choice url sha256 retrieved_at")


def _ballots() -> Iterable:
    """Plain values, not model objects: with the votes of a whole legislature this file has several hundred thousand
    rows, and building four objects per row made it five times slower (measured on 46,417 rows: 4.5 s against 0.9 s).
    The outcome of the printed name is looked up in one dictionary made for the whole file."""
    outcomes = name_outcomes()
    rows = (Ballot.objects.order_by("roll_call__sitting__held_on", "roll_call__sitting__number", "roll_call__number", "member__name_printed", "id")
            .values_list("roll_call__sitting__legislature", "roll_call__sitting__number", "roll_call__sitting__held_on", "roll_call__number",
                         "member__name_printed", "choice", "roll_call__sitting__snapshot__url", "roll_call__sitting__snapshot__sha256",
                         "roll_call__sitting__snapshot__retrieved_at"))
    for row in rows.iterator(chunk_size=CHUNK):
        yield BallotRow._make(row), outcomes.get((row[0], row[4]))


def _roster() -> Iterable:
    return (RosterName.objects.select_related("person", "snapshot").order_by("legislature", "person__family_name", "person__given_name", "person__key", "source", "printed", "id")
            .iterator(chunk_size=CHUNK))


def _register_lines() -> Iterable:
    keys = dict(Person.objects.exclude(register_id=None).values_list("register_id", "key"))
    for line in RegisterLine.objects.select_related("snapshot").order_by("legislature", "register_id", "begin", "role_id").iterator(chunk_size=CHUNK):
        line.person_key = keys.get(line.register_id, "")
        yield line


def _votes() -> Iterable:
    """(vote, question) for every question of every vote read in bulk; a vote without a question (the annex lists it,
    the body never marks it) gives one row with the question None."""
    rolls = (RollCall.objects.filter(origin=SOFTWARE).select_related("sitting__snapshot").prefetch_related("questions__references")
             .order_by("sitting__legislature", "sitting__number", "number", "id"))
    for roll in rolls.iterator(chunk_size=CHUNK):
        for question in list(roll.questions.all()) or [None]:
            yield roll, question


def _vote_rows() -> int:
    return VoteQuestion.objects.filter(roll_call__origin=SOFTWARE).count() + RollCall.objects.filter(origin=SOFTWARE, questions__isnull=True).count()


def _q(attribute: str, default=""):
    return lambda row: getattr(row[1], attribute) if row[1] is not None else default


def _refs(row, attribute: str) -> str:
    if row[1] is None:
        return ""
    return ";".join(dict.fromkeys(getattr(r, attribute) for r in row[1].references.all()))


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
            Column("text_second_copy_from_page", "Page of the PDF on which a second copy of the whole document starts, when the file holds it twice: that copy is not stored; empty otherwise.",
                   lambda doc: getattr(_text(doc), "second_copy_page", None)),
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
            Column("signed_printed", "The signature lines printed under the amendment, as printed, separated by “; ”. An amendment that was not read has them only when nothing "
                   "that was not read puts them in doubt.",
                   lambda am: "; ".join(s["text"] for s in am.signatures)),
            Column("signed_person_keys", "For each signature line, in the same order and separated the same way: the key of the person software joined the printed "
                   "name to (the address of the person's page, /m/<key>/), or nothing when it joined none. Matched by software, not checked by an editor: "
                   "a name is joined only when exactly one person of the legislature's roster has it.", _signed("key")),
            Column("signed_name_match", "For each signature line, in the same order: matched, ambiguous (several persons fit), government (printed with a title "
                   "of the government: joined to no member), not-a-name, none (nobody has this name); nothing when the names were not matched yet.", _signed("status")),
            Column("signed_name_match_reasons", "For each signature line, in the same order, the reason in words, separated by “ | ”.", _signed("reason", " | ")),
            Column("name_match_method", "Version of the rules that joined the names; empty when no name of the amendment was matched.",
                   lambda am: next((o.method for o in am.signed_outcomes if o), "")),
            *_part_columns(),
            Column("first_anchor", "Anchor of the block the amendment's heading stands in, in the stored text of the sheet.",
                   lambda am: next((p.anchor for p in am.parts.all() if p.role == "heading"), "")),
            Column("not_read", "Empty when the amendment was read. Otherwise the reason the software gave for not placing its text; read the amendment in the official PDF.",
                   lambda am: am.not_read),
            Column("incomplete", "yes when something the sheet prints with the amendment is not in this row: it was not read (not_read says why), or a table in its justification or an "
                   "annex was left out (reader_notes says what, and where it stands); no otherwise.", lambda am: "yes" if am.incomplete else "no"),
            Column("reader_notes", "What the software says about an amendment it read, separated by “ | ”: where the quotation marks of the sheet did not tell the proposed wording from the instruction, which mark, and "
                   "by what it told the two apart; and where a table in the justification, or an annex behind the names, was left out. Empty when there is nothing to say, also where a "
                   "misprinted mark left the division clear.", lambda am: " | ".join(n["message"] for n in am.reader_notes)),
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
        name="votes", title="Votes read from the plenary reports",
        row_is="One row per question put to a vote that software read from the integral report of a plenary sitting: the vote itself, and each further question "
               "the house applied its result to. A vote the software could not read has its row too, with the reason and without counts taken from names. "
               "Nobody checked these rows. The roll calls of editors' case files are in the roll calls file.",
        rows=_votes, count=_vote_rows,
        columns=(
            Column("legislature", "Number of the legislature.", lambda r: r[0].sitting.legislature),
            Column("sitting", "Number of the plenary sitting (of its integral report).", lambda r: r[0].sitting.number),
            Column("held_on", ("Date of the sitting as the Chamber's list of sittings gives it (ISO date). The report prints it at its top, or, for a sitting closed "
                    "on a later day, at its top the earlier day and in its closing line the listed day; the page of the sitting shows both."),
                   lambda r: r[0].sitting.held_on),
            Column("vote", "Number of the vote within the sitting, as printed. With legislature and sitting it joins to the ballots file.", lambda r: r[0].number),
            Column("form", "“named”: a vote by name, with a list of names. “count”: an electronic count: the report prints how many members answered yes and no names.",
                   lambda r: r[0].form),
            Column("read", "“true” when the vote was read: its counts as printed, and its names where the report prints them and they add up to the counts "
                   "printed with them (see names_not_printed and conflicts). “false”: see not_read and status.", lambda r: not r[0].not_read and r[0].status != "annulled"),
            Column("not_read", "Why the software did not read the vote; empty when it did. A vote that was not read has no row in the ballots file.", lambda r: r[0].not_read),
            Column("status", "“annulled” when the report states the vote annulled: it has no result and no row in the ballots file. “no-quorum” when the report "
                   "states that the quorum was not reached: the vote settled nothing (it is no rejection), total_at_vote is the members who took part when the report prints that number, and its "
                   "names are in the ballots file as printed. Empty for a vote taken.", lambda r: r[0].status),
            Column("names_not_printed", "Why the report prints no names for this vote, whose counts are read (no annex, technical reasons, the file ends); "
                   "such a vote has no row in the ballots file. Empty when the names are printed.", lambda r: r[0].names_not_printed),
            Column("conflicts", "What the report prints twice, differently, for this vote, as JSON: a list of {unit, words, values: [{source, place, what, "
                   "value}]}, unit counts (at the vote and with the list), total (the printed total and the sum of the counts), took-part, or references "
                   "(the Dutch and the French question). Both values as printed; nothing is corrected. Empty when there is none.",
                   lambda r: json.dumps(r[0].conflicts, ensure_ascii=False, separators=(",", ":")) if r[0].conflicts else ""),
            Column("paragraph", "Position of the vote marker of this question in the report as this site read it; empty when the body of the report has no marker for the vote.",
                   _q("index")),
            Column("carried_over", "“true” when no vote was taken on this question: the house applied the result of this vote to it.", _q("carried_over")),
            Column("question_not_read", "What of this question is not read and why (which earlier result was applied, which document it is about); empty when all "
                   "of it is.", _q("not_read")),
            Column("question_nl", "The question as printed, Dutch; empty when the report prints none (the vote then stands under the agenda heading).", _q("question_nl")),
            Column("question_fr", "The question as printed, French.", _q("question_fr")),
            Column("heading_printed", "The agenda heading above the vote as printed, its lines joined by “ / ”.",
                   lambda r: " / ".join(line["text"] for line in r[1].heading) if r[1] is not None else ""),
            Column("kind", "What was voted on, only when the printed line says it in so many words: amendment, article, point, whole (a text as a whole), motion; "
                   "empty when the print does not say. Nothing is inferred.", _q("kind")),
            Column("kind_evidence", "The printed words the kind was read from.", _q("kind_evidence")),
            Column("dossiers_printed", "Numbers of the dossiers the report prints for this question, joined by “;” (1550 for a printed “(1550/8)”). Read as dossiers of "
                   "the sitting's legislature; the only link from a vote to a dossier. Empty when none is printed.", lambda r: _refs(r, "dossier_number")),
            Column("references_printed", "The document references as printed, joined by “;”: (1550/8).", lambda r: _refs(r, "printed")),
            Column("reference_source", "“question”: printed in the question. “heading”: printed in the agenda heading, because no question is printed for this vote.",
                   lambda r: _refs(r, "source")),
            Column("outcome_nl", "The sentence stating the result, as printed right after the vote, Dutch; empty when none was found there.", _q("outcome_nl")),
            Column("outcome_fr", "The sentence stating the result, French.", _q("outcome_fr")),
            Column("yes", "Votes in favour as printed with the list of names (for an electronic count: the figure printed in the annex); empty when not printed.",
                   lambda r: r[0].yes),
            Column("no", "Votes against as printed with the list of names; empty for an electronic count.", lambda r: r[0].no),
            Column("abstain", "Abstentions as printed with the list of names; empty for an electronic count.", lambda r: r[0].abstain),
            Column("yes_at_vote", "Votes in favour as printed at the moment of the vote in the body of the report.", lambda r: r[0].body_yes),
            Column("no_at_vote", "Votes against as printed at the moment of the vote.", lambda r: r[0].body_no),
            Column("abstain_at_vote", "Abstentions as printed at the moment of the vote.", lambda r: r[0].body_abstain),
            Column("total_at_vote", "Total as printed at the moment of the vote.", lambda r: r[0].body_total),
            Column("language_group_counts", "Counts per language group as JSON, only where the report prints them (a vote that needs a majority in each language "
                   "group): columns N, Tot., F. Empty otherwise. No counts per political group are printed in the reports, and none are made here.",
                   lambda r: json.dumps(r[0].group_totals, ensure_ascii=False, separators=(",", ":")) if r[0].group_totals else ""),
            Column("remarks_printed", "Notes the report prints after the vote about how a member voted, as printed, joined by a space. They are not applied to the ballots.",
                   lambda r: " ".join(remark["text"] for remark in r[0].remarks)),
            Column("report_anchor", "Name of the anchor of the agenda heading in the official file: source_url#report_anchor opens the report at that item.", _q("anchor")),
            Column("reader_version", "Version of the software that read the vote.", lambda r: r[0].reader_version),
            ORIGIN_SOFTWARE,
            *_source("", "the integral report of the sitting", lambda r: r[0].sitting.snapshot),
        ),
    ),
    Table(
        name="ballots", title="Ballots", row_is="One row per name printed under a roll call: how that member voted on that question. A ballot says how, not why. "
        "The file holds the ballots of the roll calls of case files and of every vote read in bulk; legislature, sitting and vote join a row to the roll calls file "
        "or to the votes file.",
        rows=_ballots, count=Ballot.objects.count,
        columns=(
            Column("legislature", "Number of the legislature.", lambda r: r[0].legislature),
            Column("sitting", "Number of the plenary sitting.", lambda r: r[0].sitting),
            Column("held_on", "Date of the sitting (ISO date): printed at the top of the report; for a sitting read in bulk, the date in the Chamber's list of "
                   "sittings, which the report must print at its top or in its closing line to be read.", lambda r: r[0].held_on),
            Column("vote", "Number of the roll call within the sitting.", lambda r: r[0].vote),
            Column("name_printed", "The name as printed in the annex (family name first).", lambda r: r[0].name_printed),
            Column("choice", "“yes”, “no” or “abstain”, by the list the name is printed in.", lambda r: r[0].choice),
            Column("person_key", "Key of the person software joined the printed name to (the address of the person's page, /m/<key>/); empty when it joined "
                   "none. Matched by software, not checked by an editor: only when exactly one person of the legislature's roster has the name.",
                   lambda r: r[1].key if r[1] else ""),
            Column("name_match", "matched, ambiguous (several persons fit) or none (nobody has this name); empty when the names were not matched yet.",
                   lambda r: r[1].status if r[1] else ""),
            Column("name_match_reason", "The reason in words.", lambda r: r[1].reason if r[1] else ""),
            ORIGIN_SOFTWARE,
            *_source("", "the integral report of the sitting", lambda r: r[0]),
        ),
    ),
    Table(
        name="roster", title="Roster of a legislature: the name forms of each person",
        row_is="One row per form of a person's name that a stored source prints in one legislature: the Chamber's member register (its data service, "
               "data.dekamer.be, which calls its data test data) or the author lines of dossier pages that carry the person's member key. The persons of a "
               "legislature are those its rows name; a printed name is matched against these forms. Names and keys only: no other data about a person is stored.",
        rows=_roster, count=RosterName.objects.count,
        columns=(
            Column("legislature", "Number of the legislature.", lambda n: n.legislature),
            Column("person_key", "Key of the person on this site: the member key the dossier pages print, or actr_<number> for a person only the register lists.",
                   lambda n: n.person.key),
            Column("member_key", "Key in the profile link of the Chamber's dossier pages; empty when no stored page prints one.", lambda n: n.person.member_key),
            Column("register_number", "Number of the person in the Chamber's data service; empty when not found there. Joined to the member key by the full "
                   "name, never by the number.", lambda n: n.person.register_id),
            Column("source", "register (the Chamber's data service) or dossier-page (author lines with the member key).", lambda n: n.source),
            Column("name_printed", "The name as the source prints it: “Family, Given” in the register, “Given, Family” on a dossier page.", lambda n: n.printed),
            Column("family_name", "The family name read from it.", lambda n: n.family_name),
            Column("given_name", "The given name read from it.", lambda n: n.given_name),
            Column("lines", "How many stored lines of the source print this form.", lambda n: n.lines),
            ORIGIN_SOFTWARE,
            *_source("", "the newest stored answer or page that prints the form", lambda n: n.snapshot),
        ),
    ),
    Table(
        name="register_lines", title="Seats and political groups as the member register prints them",
        row_is="One row per dated line of the Chamber's data service (data.dekamer.be) about a person in a legislature: a seat in the plenary assembly, or "
               "the membership of a political group, with the begin and end it prints. The service says of its data that they are test data, not necessarily "
               "complete or up to date: a row says what the service printed when it was read, not which group a person belongs to.",
        rows=_register_lines, count=RegisterLine.objects.count,
        columns=(
            Column("legislature", "Number of the legislature.", lambda r: r.legislature),
            Column("person_key", "Key of the person on this site; empty when the line is about a person on no roster (listed in a group and not in the plenary assembly).",
                   lambda r: r.person_key),
            Column("register_number", "Number of the person in the data service.", lambda r: r.register_id),
            Column("line_number", "Number of this line in the data service.", lambda r: r.role_id),
            Column("kind", "seat (the plenary assembly) or group (a political group).", lambda r: r.kind),
            Column("name_printed", "The name as printed, “Family, Given”.", lambda r: r.name_printed),
            Column("label_nl", "The name of the body as printed, Dutch: the group label (“PS”, “Anders.”) or PLENUMVERGADERING.", lambda r: r.label_nl),
            Column("label_fr", "The same, French.", lambda r: r.label_fr),
            Column("body_path", "The full name of the body as printed, Dutch.", lambda r: r.body_path),
            Column("function", "The function as printed, Dutch.", lambda r: r.function),
            Column("begin", "Begin as printed (ISO date).", lambda r: r.begin),
            Column("end", "End as printed (ISO date); empty when none is printed.", lambda r: r.end),
            Column("status_printed", "active or passive, as printed.", lambda r: r.status_printed),
            ORIGIN_SOFTWARE,
            *_source("", "the answer of the data service the line was read from", lambda r: r.snapshot),
        ),
    ),
    Table(
        name="cross_checks", title="Cross-checks of the extraction steps",
        row_is="One row per question that several program methods, written apart, answered about one dossier or document: where a version of the text starts and "
               "ends, the text read from a PDF, the number and date of a document, the counts of changed paragraphs, the amendments on a sheet, the persons who put a sheet forward; and one row per "
               "dossier page tested against rules it must satisfy on its own (one source, no second method). Agreement of the methods is evidence, not proof: "
               "methods that share an input share its errors, and no person has looked.",
        rows=_cross_checks, count=CrossCheck.objects.count,
        columns=(
            Column("dossier", "Code of the dossier.", lambda c: c.dossier.code),
            Column("check", "Which question: version-bounds, pdf-text, document-facts, page-rules, change-counts, amendment-numbers, sheet-signatories or document-parts. The page /checks/<legislature>/ "
                   "describes the methods of each and what they share.", lambda c: c.kind),
            Column("document", "Code of the document the row is about; empty for a row about the dossier as a whole.", lambda c: c.document.code_raw if c.document_id else ""),
            Column("language", "nl or fr for a count of changed paragraphs; empty otherwise.", lambda c: c.key if c.kind == "change-counts" else ""),
            Column("verdict", "“agree”: every method that answered gives the same answer. “tolerance”: they differ by no more than the tolerance stated for the check "
                   "(not counted as agreement). “disagree”: they differ by more, so at least one is wrong. “conflict”: the sources differ: the methods agree on "
                   "what each source prints and the Chamber's documents print two different values (see printed); neither agreement nor disagreement, and "
                   "nothing is corrected. “unanswered”: fewer than two methods could answer, so nothing was compared (see reason_class). The check page-rules has one source and no second method, so its rows are never “agree”: “holds” (no rule that could be "
                   "tested is broken; this does not say the page was read rightly), “broken” (at least one rule is), “unanswered” (no rule could be tested).",
                   lambda c: c.verdict),
            Column("methods_answered", "How many of the methods gave an answer. For version-bounds this counts the bookmark of the PDF too, which gives pages and not "
                   "paragraphs. For page-rules: how many of the rules could be tested (a rule is not tested when the page prints no values for it).",
                   lambda c: c.answered),
            Column("summary", "In words: what differs, or why nothing was compared.", lambda c: c.summary),
            Column("reason_class", "For a row that is “unanswered”: why, as a fixed key of its check (the page /checks/<legislature>/ lists the keys of each "
                   "check in words); empty otherwise.", lambda c: c.detail.get("reason_class", "") if c.verdict == UNANSWERED else ""),
            Column("printed", "For a row that is “conflict”: what each source prints, as JSON: a list of {value, source, place, read_by}, read_by naming the "
                   "readings of that source that give the value; empty otherwise.",
                   lambda c: json.dumps(c.detail["printed"], ensure_ascii=False, separators=(",", ":")) if c.verdict == CONFLICT else ""),
            Column("difference", "Size of the difference in the unit of the check: blocks of text (version-bounds), characters plus lines (pdf-text), facts "
                   "(document-facts), rules broken (page-rules), paragraphs (change-counts), amendment numbers (amendment-numbers), persons named by one side only "
                   "(sheet-signatories), parts of a document (document-parts). 0 when the methods agree.",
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
               "where the passage stands, not its text (the text is in the paragraphs of the document). Nothing here says that a passage led to a change of the text.",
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
                   "draft printed in the same document, whose numbers can differ from the bill's; they are never translated), uncertain (not established; also for "
                   "a heading of a report that prints numbers with dots only).",
                   lambda p: numbering_of(p.section, p.articles)[0]),
            Column("numbering_document", "Code of the document whose versions of the text the passage is shown beside on this site; empty when it is shown beside none.",
                   lambda p: document.code_raw if (document := numbering_of(p.section, p.articles)[1]) else ""),
            Column("numbering_note", "What the numbering was taken from, or why it is not established.", lambda p: numbering_of(p.section, p.articles)[2]),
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
        row_is="One row per sentence of a committee report that prints a vote of the committee on an article, an amendment, the text or another thing voted on, exactly as printed. "
               "The sentence is the whole record: no result is derived from it for an article or an amendment, and no member's vote is in it.",
        rows=_vote_sentences, count=VoteSentence.objects.count,
        columns=(
            Column("dossier", "Code of the dossier.", lambda v: _read_from(v).dossier.code),
            Column("document", "Code of the committee report.", lambda v: _read_from(v).code_raw),
            Column("reading", "first or second, as the first page of the report prints; empty when it prints neither.", lambda v: v.section.reading.reading),
            Column("language", "nl or fr.", lambda v: v.language),
            Column("sentence", "The sentence as printed, on one line; a hyphen at the end of a printed line is kept.", lambda v: v.sentence),
            Column("names_first", "What the sentence names first: article, amendment, text (the text as a whole, another part of it or another thing voted on) or unnamed (it speaks of what "
                   "the sentence before it names). A reading aid; it says nothing about the result.", lambda v: v.kind),
            Column("under_heading", "The article heading the sentence is printed under, as printed; empty when it stands under none, names the text as a whole, or names "
                   "articles that the heading with dotted numbers before it does not print.",
                   lambda v: v.passage.heading if v.passage_id else ""),
            Column("under_articles", "The article numbers that heading names, separated by “; ”. They are numbers of the text the report discusses "
                   "(see the passages file), not of every version; empty when under_heading is.", lambda v: "; ".join(v.passage.articles) if v.passage_id else ""),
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
            Column("role", "“body” for text, “footnote” for a note at the foot of a column, “running” for a page header or footer, “not-text” for what could not be read: a passage, or a page header or footer (see page_margin).", lambda b: b.role),
            Column("text", "The text as read, one printed line per line; a word split at a line end keeps its hyphen. A mark “�” stands where letters are "
                   "missing in a line because a font gives none. Empty for what could not be read.", lambda b: "" if b.role == NOT_TEXT else b.text),
            Column("not_read", "Why it could not be read (role “not-text”); empty otherwise.", lambda b: b.text if b.role == NOT_TEXT else ""),
            Column("page_margin", "“yes” when what could not be read stands in the page's top or bottom margin, where page headers and footers are "
                   "printed; empty otherwise.", lambda b: "yes" if b.margin else ""),
            Column("extractor", "Version of the software that read the text from the PDF.", lambda b: b.doc_text.extractor_version),
            ORIGIN_SOFTWARE,
            *_source("", "the PDF", lambda b: b.doc_text.snapshot),
        ),
    ),
)
BY_NAME = {t.name: t for t in TABLES}
