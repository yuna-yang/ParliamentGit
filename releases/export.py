"""The export of one dossier: every stated fact with the place it was read from, as plain JSON-able data.

The same function feeds the working-copy API and the frozen payload of a release, so the two cannot drift.
Layout version FORMAT changes when a field is renamed or removed; adding a field does not change it.

Only stored facts belong in `export_dossier`: its digest decides whether a release may be published ("nothing changed
since release N"). What is derived from those facts by a command that can be run again at any time, such as the stored
paragraph counts, is given by a function of its own and added to the working copy alone.
"""
from __future__ import annotations

import hashlib
import json

from crosscheck.models import CONFLICT, UNANSWERED
from legislation.models import Amendment
from proceedings.models import RollCall, Sitting
from sources.models import Dossier, SourceSnapshot

FORMAT = "parliamentgit-dossier-1"


def _d(value):
    return value.isoformat() if value else None


def _source(snap: SourceSnapshot | None):
    if snap is None:
        return None
    return {"url": snap.url, "kind": snap.kind, "sha256": snap.sha256, "content_sha256": snap.content_sha256,
            "retrieved_at": snap.retrieved_at.isoformat(), "origin": snap.origin}


def canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def digest(payload: dict) -> str:
    return hashlib.sha256(canonical(payload)).hexdigest()


def dossier_entry(dossier: Dossier) -> dict:
    """What is stated about the dossier itself. Shared by the export and the paged list, so the two cannot drift."""
    return {
        "code": dossier.code, "jurisdiction": dossier.jurisdiction, "chamber": dossier.chamber, "legislature": dossier.legislature,
        "number": dossier.number, "title": dossier.title, "submitted_on": _d(dossier.submitted_on),
        # false: the page prints that date in a row without a label and it equals the main document's labelled filing date
        "submitted_on_label_printed": dossier.submission_label_printed,
        "chamber_vote_on": _d(dossier.chamber_vote_on), "senate_vote_on": _d(dossier.senate_vote_on), "law_dated_on": _d(dossier.law_dated_on),
        "gazette_published_on": _d(dossier.gazette_published_on), "status_labels": dossier.status_labels,
        "source": _source(dossier.latest_snapshot),
        "parser_versions": dossier.last_run.parser_versions if dossier.last_run else {},
    }


def document_entry(doc) -> dict:
    text = getattr(doc, "text", None)
    xml = getattr(doc, "xml", None)
    entry = {
        "code": doc.code_raw, "body": doc.body, "number": doc.number, "is_main": doc.is_main, "type_label": doc.type_label,
        "filed_on": _d(doc.filed_on), "distributed_on": _d(doc.distributed_on), "pdf_url": doc.pdf_url, "notes": doc.notes,
        "authors": [{"printed": a.printed, "name": a.name_raw, "party": a.party_raw, "role": a.role_raw} for a in doc.authors.all()],
        "text": None if text is None else {
            "pages": text.page_count, "extractor": text.extractor_version, "source": _source(text.snapshot),
            "xml_sha256": hashlib.sha256(xml.xml.encode("utf-8")).hexdigest() if xml else None,
            "references": xml.references if xml else [],
        },
    }
    if text is not None and text.second_copy_page:  # only then, so that a text stored whole is frozen as before
        entry["text"] |= {"second_copy_from_page": text.second_copy_page, "note": text.second_copy_note}
    return entry


def documents_of(dossier: Dossier):
    return dossier.documents.select_related("text__snapshot", "xml").prefetch_related("authors").order_by("body", "number")


def stage_entry(st) -> dict:
    entry = {
        "key": st.key, "label": st.label, "document": st.document.number, "from_anchor": st.from_anchor, "to_anchor": st.to_anchor,
        "same_as": st.same_as.key if st.same_as else None, "evidence_anchor": st.evidence_anchor, "note": st.note,
        "origin": st.origin, "finder": st.finder_version,  # "detected": located by software, checked by no one
        "text": {lang: [{"anchor": a, "text": t} for a, t in st.paragraphs(lang)] for lang in st.languages()},
    }
    if unread := st.unread():  # only then, so that a version read whole is frozen as before
        entry["not_read"] = [{"anchor": anchor, "page": page, "language": language} for anchor, page, language in unread]
    return entry


def roll_call_entry(rc) -> dict:
    names = {"yes": [], "no": [], "abstain": []}
    for ballot in rc.ballots.select_related("member").order_by("member__name_printed"):
        names[ballot.choice].append(ballot.member.name_printed)
    return {"number": rc.number, "yes": rc.yes, "no": rc.no, "abstain": rc.abstain,
            "body": {"yes": rc.body_yes, "no": rc.body_no, "abstain": rc.body_abstain, "total": rc.body_total},
            "totals_agree": rc.totals_agree, "annex_paragraph": rc.annex_index, "names": names}


def decision_entry(d) -> dict:
    return {
        "sitting": d.sitting.number, "paragraph": d.index, "kind": d.kind, "roll_call": d.roll_call.number if d.roll_call else None,
        "subject": {"fr": d.subject_fr, "nl": d.subject_nl, "from_heading": d.subject_from_heading},
        "outcome": {"fr": d.outcome_fr, "nl": d.outcome_nl}, "cited_refs": d.cited_refs,
        "statement_kind": d.statement_kind, "quote": d.quote,
        "editor_link": {"amendment": {"document": d.amendment.document.number, "number": d.amendment.number} if d.amendment else None,
                        "whole_text": d.whole_text, "note": d.link_note},
    }


def amendments_of(dossier: Dossier):
    """The amendments stored for a dossier, read or not, by sheet and number."""
    return (Amendment.objects.filter(document__dossier=dossier).select_related("document__sheet_reading")
            .prefetch_related("parts", "sponsors__listed_author").order_by("document__number", "number", "id"))


def amendment_entry(am) -> dict:
    """One amendment as stored. `origin` says who read it; `not_read` is empty, or the reason the reader gave for not
    placing its text (then `parts` holds only what is printed above the text: the heading and the lines under it)."""
    return {
        "document": am.document.number, "number": am.number,
        "sponsor_printed": {"fr": am.sponsor_printed_fr, "nl": am.sponsor_printed_nl},
        "withdrawn_printed": {"fr": am.withdrawn_printed_fr, "nl": am.withdrawn_printed_nl},
        "sponsors": [{"name_printed": s.name_printed, "listed_author": s.listed_author.printed if s.listed_author else None}
                     for s in am.sponsors.all()],
        "parts": [{"language": p.language, "role": p.role, "anchor": p.anchor, "text": p.text} for p in am.parts.all()],
        "parser": am.parser_version,
        "origin": am.origin, "not_read": am.not_read, "incomplete": am.incomplete, "sub_amendment_of": am.parent_number, "signed_printed": am.signatures, "reader_notes": am.reader_notes,
    }


def export_dossier(dossier: Dossier) -> dict:
    documents = [document_entry(doc) for doc in documents_of(dossier)]
    amendments = [amendment_entry(am) for am in amendments_of(dossier)]
    stages = [stage_entry(st) for st in dossier.text_stages.select_related("document", "same_as")]
    decisions = list(dossier.decisions.select_related("sitting", "roll_call", "amendment__document").order_by("sitting__held_on", "sitting__number", "index"))
    sittings = []
    for sitting in Sitting.objects.filter(pk__in={d.sitting_id for d in decisions}).select_related("snapshot").order_by("held_on", "number"):
        calls = [roll_call_entry(rc) for rc in
                 RollCall.objects.filter(pk__in={d.roll_call_id for d in decisions if d.sitting_id == sitting.pk and d.roll_call_id}).order_by("number")]
        sittings.append({"number": sitting.number, "held_on": _d(sitting.held_on), "source": _source(sitting.snapshot), "roll_calls": calls,
                         "speakers": [{"paragraph": i.index, "speaker_printed": i.speaker_printed, "party_printed": i.party_printed}
                                      for i in dossier.interventions.filter(sitting=sitting).order_by("index")]})
    return {
        "format": FORMAT,
        "dossier": dossier_entry(dossier),
        "calendar": [{"on": _d(e.on), "stage": e.stage_label, "organ": e.organ, "label": e.label} for e in dossier.stage_events.all()],
        "documents": documents,
        "amendments": amendments,
        "text_stages": stages,
        "sittings": sittings,
        "decisions": [decision_entry(d) for d in decisions],
        "open_review_items": [{"kind": r.kind, "message": r.message} for r in dossier.review_items.editorial().filter(status="open").order_by("kind", "key")],
    }


def change_summary(dossier: Dossier) -> list[dict]:
    """Counts of changed paragraphs between the first and the last version, as stored by build_change_summary; only
    those made by the running code. The comparison itself is the authority: these repeat its counts.

    Not part of `export_dossier`, so not of a release: the rows are deleted whenever the dossier's versions are stored
    again, are missing until the count command has run, and carry the time and code versions of the run. A release
    that held them would differ from its predecessor although nothing the dossier states had changed."""
    return [{
        "language": c.language, "from": c.from_stage.key, "to": c.to_stage.key, "unchanged": c.unchanged, "reworded": c.reworded,
        "renumbered_only": c.renumbered,  # of the reworded: only the article number that opens the paragraph differs
        "moved": c.moved, "removed": c.removed, "added": c.added,
        # read from the stored line ends and set aside: words broken at a line end, headings that stood inside a block
        "line_ends_set_aside": c.line_ends, "heading_cuts": c.headings_cut,
        "same_by_statement": c.same_by_statement, "not_counted": c.not_counted,
        "engine": c.engine_version, "finder": c.finder_version, "summary": c.summary_version, "counted_at": c.computed_at.isoformat(),
    } for c in dossier.change_summaries.current().select_related("from_stage", "to_stage")]


def cross_checks(dossier: Dossier) -> list[dict]:
    """What several program methods, written apart, answered about the dossier and its documents, as stored by
    `manage.py cross_check`. Agreement is evidence, not proof, and no person has looked.

    Like the counts above, not part of `export_dossier` and so of no release: the rows are remade whenever the
    command runs and carry its time and method versions."""
    return [{
        "check": c.kind, "document": c.document.code_raw if c.document_id else "", "language": c.key if c.kind == "change-counts" else "",
        "verdict": c.verdict, "summary": c.summary, "reason_class": c.detail.get("reason_class", "") if c.verdict == UNANSWERED else "",
        "printed": c.detail["printed"] if c.verdict == CONFLICT else [],
        "difference": c.measure, "methods": c.methods, "compared_at": c.computed_at.isoformat(),
    } for c in dossier.cross_checks.select_related("document").order_by("kind", "key", "id")]
