"""Bring in the amendment sheets of the dossiers read in bulk, and read the amendments printed on them.

The PDF of each document the dossier page lists as an amendment sheet is obtained exactly as the bulk text step
obtains a version of the bill (legislation.bulktexts.read_document: from the archive when it is there, otherwise from
the official site at the pace it asks for), its text is stored, and the amendments are read from that text by
legislation.amendments. One document per transaction. Nobody checks these readings: they are stored with the origin
"software", what the reader could not read is stored as not read with the reason, and no review item is opened.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from django.db import InterfaceError, OperationalError, transaction
from django.utils import timezone

from sources import archive
from sources.bulk import curated_reason
from sources.fetch import FetchPolicy
from sources.models import Document, Dossier, SourceSnapshot

from .amendments import PARSER_VERSION
from .bulktexts import OUTCOMES as TEXT_OUTCOMES
from .bulktexts import PROBLEMS, _DatabaseLost, policy_allows, read_document
from .handlers import is_amendment_sheet, store_sheet
from .models import DocumentText, SheetReading
from .pdftext import EXTRACTOR_VERSION

# reread: the text was held already and the sheet was read again from it (a newer reader, or a text stored by another step).
OUTCOMES = TEXT_OUTCOMES + ("reread",)
STATES = ("full", "part", "refused")  # every amendment read; some; none
READ_SECONDS = 2.0  # per sheet, beside the pause: measured on the trial of 20 sheets on 2026-12-25 (141 s for 20 requests)


def sheet_documents(dossier: Dossier) -> list[Document]:
    """The Chamber documents the dossier page lists as amendment sheets, in document order."""
    return sorted((d for d in dossier.documents.all() if d.body == dossier.chamber and is_amendment_sheet(d)), key=lambda d: d.number)


def sheet_state(reading: SheetReading) -> dict:
    """What a stored reading amounts to: {state, read, not_read, reasons: [(amendment number or None, reason)]}."""
    amendments = list(reading.document.amendments.all())
    unread = [a for a in amendments if a.not_read]
    read = len(amendments) - len(unread)
    state = "refused" if not read else "full" if not unread and not reading.notes else "part"
    reasons = [(None, reading.refused)] if reading.refused else []
    reasons += [(a.number, a.not_read) for a in unread] + [(None, note["message"]) for note in reading.notes]
    return {"state": state, "read": read, "not_read": len(unread), "reasons": reasons}


def is_current(doc: Document) -> bool:
    """True when the text held for the sheet is the one the running extractor makes of the listed file, and the
    amendments were read from it by the running reader, as software."""
    text = DocumentText.objects.filter(document=doc).select_related("snapshot").first()
    if text is None or text.extractor_version != EXTRACTOR_VERSION or text.snapshot.url != doc.pdf_url:
        return False
    return SheetReading.objects.filter(document=doc, reader_version=PARSER_VERSION, origin="software").exists()


def text_is_current(doc: Document) -> bool:
    text = DocumentText.objects.filter(document=doc).select_related("snapshot").first()
    return text is not None and text.extractor_version == EXTRACTOR_VERSION and text.snapshot.url == doc.pdf_url


@dataclass
class SheetReport:
    counts: dict = field(default_factory=lambda: dict.fromkeys(OUTCOMES, 0))
    states: dict = field(default_factory=lambda: dict.fromkeys(STATES, 0))  # of the sheets read in this run
    amendments_read: int = 0
    amendments_not_read: int = 0
    problems: list = field(default_factory=list)  # (document code, outcome, message)
    documents: int = 0  # sheets gone through that were not up to date
    curated: int = 0
    stopped: str = ""
    limit_reached: bool = False


def _sheets(legislature: int, first: int, last: int):
    """(dossier, its sheets) for every dossier of the legislature in the range that lists a sheet, in number order."""
    numbers = sorted(int(n) for n in Dossier.objects.filter(jurisdiction="BE", chamber="K", legislature=legislature)
                     .values_list("number", flat=True) if n.isdigit() and first <= int(n) <= last)
    for number in numbers:
        dossier = (Dossier.objects.filter(jurisdiction="BE", chamber="K", legislature=legislature, number=str(number))
                   .prefetch_related("documents").first())
        docs = sheet_documents(dossier) if dossier is not None else []
        if docs:
            yield dossier, docs


def _check(legislature: int, first: int, last: int, *limits: int) -> None:
    if not (1 <= legislature <= 999 and 1 <= first <= last <= 99999):
        raise ValueError("legislature must be 1-999 and 1 <= first <= last <= 99999")
    if min(limits) < 0:
        raise ValueError("the limits must not be negative")


def plan(legislature: int, first: int = 1, last: int = 99999, *, limit: int = 0, policy: FetchPolicy | None = None) -> dict:
    """What import_amendments would do, without doing it and without a request: how many sheets, how many of them
    would be asked of the site, and how long that takes at the pace the site asks for."""
    _check(legislature, first, last, limit)
    policy = policy or FetchPolicy.from_settings()
    out = {"sheets": 0, "curated": 0, "fresh": 0, "reread": 0, "archive": 0, "request": 0, "no-file": 0, "too-large": 0, "beyond-limit": 0}
    todo = 0
    for dossier, docs in _sheets(legislature, first, last):
        if curated_reason(dossier.code, dossier):
            out["curated"] += 1
            continue
        for doc in docs:
            out["sheets"] += 1
            if is_current(doc):
                out["fresh"] += 1
                continue
            if limit and todo >= limit:
                out["beyond-limit"] += 1
                continue
            todo += 1
            if not doc.pdf_url:
                out["no-file"] += 1
            elif text_is_current(doc):
                out["reread"] += 1
            elif SourceSnapshot.objects.filter(url=doc.pdf_url, kind="pdf").exists():
                out["archive"] += 1  # a copy was obtained before; it is asked for again only when that copy is no PDF
            elif not policy_allows(doc, policy):
                out["too-large"] += 1
            else:
                out["request"] += 1
    out["seconds"] = round(out["request"] * (policy.min_interval + READ_SECONDS))
    return out


def import_amendments(legislature: int, first: int = 1, last: int = 99999, *, limit: int = 0, stop_after_failures: int = 5,
                      stop_after_not_pdf: int = 10, refetch_unreadable: bool = False, policy: FetchPolicy | None = None,
                      log: Callable[[dict], None] = lambda entry: None) -> SheetReport:
    """limit: go through at most this many sheets that are not up to date (0 = all); a sheet that is, costs nothing
    and is not counted, so the same command with the same limit goes on where the last run stopped."""
    _check(legislature, first, last, limit, stop_after_failures, stop_after_not_pdf)
    policy = policy or FetchPolicy.from_settings()  # one policy for the whole run, so the pause between requests holds
    report = SheetReport()
    failure_run = not_pdf_run = 0
    at = f"{legislature}K"
    try:
        for dossier, docs in _sheets(legislature, first, last):
            at = dossier.code
            if curated_reason(dossier.code, dossier):
                report.curated += 1
                continue
            for doc in docs:
                at = doc.code_raw
                if is_current(doc):
                    report.counts["fresh"] += 1
                    continue
                if limit and report.documents >= limit:
                    report.stopped, report.limit_reached = f"the limit of {limit} sheets was reached; run again to go on", True
                    return report
                report.documents += 1
                outcome, message, requested, found = read_sheet_document(doc, policy, refetch_unreadable)
                report.counts[outcome] += 1
                if outcome in PROBLEMS:
                    report.problems.append((doc.code_raw, outcome, message))
                if found is not None:
                    report.states[found["state"]] += 1
                    report.amendments_read += found["read"]
                    report.amendments_not_read += found["not_read"]
                log({"code": doc.code_raw, "outcome": outcome, "message": message, "requested": requested,
                     "sheet": found and {"state": found["state"], "read": found["read"], "not_read": found["not_read"],
                                         "reasons": [{"amendment": number, "reason": reason} for number, reason in found["reasons"]]},
                     "at": timezone.now().isoformat(timespec="seconds")})
                if not requested:
                    continue  # nothing was asked of the site, so nothing was learnt about its state
                failure_run = failure_run + 1 if outcome == "failed" else 0
                not_pdf_run = not_pdf_run + 1 if outcome == "not-pdf" else 0
                if stop_after_failures and failure_run >= stop_after_failures:
                    report.stopped = f"{failure_run} requests in a row failed: the site or the connection is in trouble, stopped to avoid hammering it"
                    return report
                if stop_after_not_pdf and not_pdf_run >= stop_after_not_pdf:
                    report.stopped = (f"{not_pdf_run} answers in a row were not PDF files: the site may be answering with something else "
                                      "(maintenance, a block); stopped")
                    return report
    except KeyboardInterrupt:
        report.stopped = f"interrupted by the user at {at}; run again to continue"
    except (_DatabaseLost, OperationalError, InterfaceError) as exc:
        detail = str(exc) if isinstance(exc, _DatabaseLost) else f"{type(exc).__name__}: {exc}"
        report.stopped = f"the database could not be reached at {at} ({detail}); run again to continue"
    return report


def read_sheet_document(doc: Document, policy: FetchPolicy, refetch_unreadable: bool = False, *, allow_request: bool = True,
                        around_store: Callable | None = None) -> tuple[str, str, bool, dict | None]:
    """Obtain and store the text of one amendment sheet and read its amendments: (outcome, message, whether a request
    was made, what was read as sheet_state gives it, or None when nothing was). allow_request and around_store are
    those of bulktexts.read_document, for the scheduled refresh."""
    found: dict = {}

    def read(current: Document) -> list[str]:
        found.update(sheet_state(store_sheet(current, "software")))
        return [_note(found)]

    if doc.pdf_url and text_is_current(doc):  # the text is held: no request, only the reading
        try:
            with transaction.atomic():
                # As in read_document: a page import or an editor's import of the same dossier may be under way.
                dossier = Dossier.objects.select_for_update().filter(pk=doc.dossier_id).first()
                current = Document.objects.filter(pk=doc.pk, pdf_url=doc.pdf_url).first() if dossier is not None else None
                if current is None:
                    return "skipped", f"{doc.code_raw}: the dossier page no longer lists this document at this address; run again", False, None
                reason = curated_reason(dossier.code, dossier)
                if reason:
                    return "skipped", f"{doc.code_raw}: the dossier {reason}", False, None
                note = read(current)[0]
        except (OperationalError, InterfaceError) as exc:
            raise _DatabaseLost(f"{type(exc).__name__}: {exc}") from exc
        except archive.ArchiveError as exc:
            return "failed", f"{doc.code_raw}: {type(exc).__name__}: {exc}", False, None
        return "reread", note, False, found
    outcome, message, requested = read_document(doc, policy, refetch_unreadable, allow_request=allow_request,
                                                around_store=around_store, after_text=read)
    return outcome, message, requested, (found if outcome == "stored" else None)


def _note(found: dict) -> str:
    words = {"full": "every amendment read", "part": "read in part", "refused": "no amendment could be read"}[found["state"]]
    return f"{words}: {found['read']} read, {found['not_read']} not read" + (
        "; " + "; ".join(reason for _, reason in found["reasons"][:3]) if found["reasons"] else "")
