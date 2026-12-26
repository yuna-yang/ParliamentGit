"""Bring in the committee reports of the dossiers that have a comparison, and read their discussion of the articles.

The PDF of each document the dossier page lists as a report (VERSLAG, AANVULLEND VERSLAG) is obtained exactly as the
bulk text step obtains a version of the bill (legislation.bulktexts.read_document: from the archive when it is there,
otherwise from the official site at the pace it asks for), its text is stored, and legislation.discussion reads from
that text the passages printed under an article heading and the sentences that print a vote of the committee. One
document per transaction. Nobody checks these readings: they are stored with the origin "software".

Only dossiers with two or more versions of their text are read: a passage is shown beside a change, and without a
comparison there is no change to show it beside. The main documents need no request: their text is stored already and
`read_discussion` reads it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from django.db import DatabaseError, InterfaceError, OperationalError, transaction
from django.utils import timezone

from sources import archive
from sources.bulk import curated_reason
from sources.fetch import FetchPolicy
from sources.models import Document, Dossier

from . import discussion
from .bulktexts import OUTCOMES as TEXT_OUTCOMES
from .bulktexts import PROBLEMS, _DatabaseLost, archived_pdf, policy_allows, read_document
from .models import DocumentText, TextStage
from .pdftext import EXTRACTOR_VERSION

# reread: the text was held already and the report was read again from it (a newer reader, or a text stored by another step).
OUTCOMES = TEXT_OUTCOMES + ("reread",)
STATES = discussion.STATES
UNREAD = ("part", "refused")  # states in which article headings of the report were left unread
# Per report, beside the pause. Measured on the trial of 18 reports on 2026-12-26: 203.8 s for 18 requests, of which
# 90 s of pause; one report of 452 pages took 105 s by itself, the 17 others 0.5 s each on average.
READ_SECONDS = 6.3


def report_documents(dossier: Dossier) -> list[Document]:
    """The Chamber documents the dossier page lists as committee reports, in document order."""
    return sorted((d for d in dossier.documents.all() if d.body == dossier.chamber and discussion.is_report(d)), key=lambda d: d.number)


def text_is_current(doc: Document) -> bool:
    text = DocumentText.objects.filter(document=doc).select_related("snapshot").first()
    return text is not None and text.extractor_version == EXTRACTOR_VERSION and text.snapshot.url == doc.pdf_url


def is_current(doc: Document) -> bool:
    """The text held for the report is the one the running extractor makes of the listed file, and the running
    readers read it."""
    return text_is_current(doc) and discussion.is_current(doc)


@dataclass
class ReportRun:
    counts: dict = field(default_factory=lambda: dict.fromkeys(OUTCOMES, 0))
    states: dict = field(default_factory=lambda: dict.fromkeys(STATES, 0))  # of the reports read in this run
    passages: int = 0
    listed_only: int = 0  # of those passages: numbering not established, so shown beside no change
    votes: int = 0
    problems: list = field(default_factory=list)  # (document code, outcome, message)
    documents: int = 0  # reports for which the site was asked or a text was read: what the limit counts
    curated: int = 0
    waiting: int = 0  # with archive_only: reports that would have to be asked of the site, left as they are
    stopped: str = ""
    limit_reached: bool = False


def _reports(legislature: int, first: int, last: int):
    """(dossier, its reports) for every dossier of the legislature in the range that has a comparison and lists a
    report, in number order."""
    compared = set(TextStage.objects.filter(dossier__legislature=legislature, order__gte=1).values_list("dossier_id", flat=True))
    numbers = sorted(int(n) for n in Dossier.objects.filter(jurisdiction="BE", chamber="K", legislature=legislature, pk__in=compared)
                     .values_list("number", flat=True) if n.isdigit() and first <= int(n) <= last)
    for number in numbers:
        dossier = (Dossier.objects.filter(jurisdiction="BE", chamber="K", legislature=legislature, number=str(number))
                   .prefetch_related("documents").first())
        docs = report_documents(dossier) if dossier is not None else []
        if docs:
            yield dossier, docs


def _check(legislature: int, first: int, last: int, *limits: int) -> None:
    if not (1 <= legislature <= 999 and 1 <= first <= last <= 99999):
        raise ValueError("legislature must be 1-999 and 1 <= first <= last <= 99999")
    if min(limits) < 0:
        raise ValueError("the limits must not be negative")


def plan(legislature: int, first: int = 1, last: int = 99999, *, limit: int = 0, policy: FetchPolicy | None = None,
         archive_only: bool = False) -> dict:
    """What import_reports would do, without doing it and without a request: how many reports, how many of them would
    be asked of the site, and how long that takes at the pace the site asks for. A report is counted as read from the
    archive only when the last answer kept for its address is a PDF, as read_document reads it; any other answer is
    asked for again, so it is counted under "request". With archive_only the reports under "request" do not use up the limit
    and, without a limit, are those the run leaves waiting. With a limit the plan counts an archived copy or a stored
    text against it before it is read; the run does not count one it cannot read and goes on, so it may leave more
    waiting, never fewer."""
    _check(legislature, first, last, limit)
    policy = policy or FetchPolicy.from_settings()
    out = {"dossiers": 0, "reports": 0, "curated": 0, "fresh": 0, "reread": 0, "archive": 0, "request": 0, "no-file": 0, "too-large": 0, "beyond-limit": 0}
    todo = 0
    for dossier, docs in _reports(legislature, first, last):
        if curated_reason(dossier.code, dossier):
            out["curated"] += 1
            continue
        out["dossiers"] += 1
        for doc in docs:
            out["reports"] += 1
            if is_current(doc):
                out["fresh"] += 1
                continue
            if limit and todo >= limit:
                out["beyond-limit"] += 1
                continue
            if not doc.pdf_url:
                kind = "no-file"
            elif text_is_current(doc):
                kind = "reread"
            elif archived_pdf(doc.pdf_url):
                kind = "archive"
            else:
                kind = "request" if policy_allows(doc, policy) else "too-large"
            out[kind] += 1
            # Nothing can be done for these, and with archive_only nothing is done for a request: they do not use up the limit.
            todo += kind not in ("no-file", "too-large") and not (archive_only and kind == "request")
    out["seconds"] = round(out["request"] * (policy.min_interval + READ_SECONDS))
    return out


def import_reports(legislature: int, first: int = 1, last: int = 99999, *, limit: int = 0, stop_after_failures: int = 5,
                   stop_after_not_pdf: int = 10, refetch_unreadable: bool = False, archive_only: bool = False,
                   policy: FetchPolicy | None = None, log: Callable[[dict], None] = lambda entry: None) -> ReportRun:
    """limit: ask the site for, or read the stored text of, at most this many reports (0 = all). A report that is up to
    date is not counted, and neither is one for which nothing can be done (no file on the dossier page, listed over
    the size limit, an archived copy that cannot be read): those are reported on every run and never use up the
    limit, so the same command with the same limit goes on where the last run stopped. A report whose request fails,
    or whose answer is not a PDF, is asked for again on every run and does count.
    archive_only: make no request at all: a report whose copy is in the archive is read from there; one that would need a
    request (no PDF kept for its address, not listed over the size limit) is counted as waiting (report.waiting), is not
    logged and does not use up the limit. It does not go with refetch_unreadable."""
    _check(legislature, first, last, limit, stop_after_failures, stop_after_not_pdf)
    if archive_only and refetch_unreadable:
        raise ValueError("archive_only makes no request: it does not go with refetch_unreadable")
    policy = policy or FetchPolicy.from_settings()  # one policy for the whole run, so the pause between requests holds
    report = ReportRun()
    failure_run = not_pdf_run = 0
    at = f"{legislature}K"
    try:
        for dossier, docs in _reports(legislature, first, last):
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
                    report.stopped, report.limit_reached = f"the limit of {limit} reports was reached; run again to go on", True
                    return report
                outcome, message, requested, found = read_report_document(doc, policy, refetch_unreadable, allow_request=not archive_only)
                if outcome == "no-budget":  # archive_only, and no copy in the archive: left as it is
                    report.waiting += 1
                    continue
                report.documents += requested or found is not None
                report.counts[outcome] += 1
                if outcome in PROBLEMS:
                    report.problems.append((doc.code_raw, outcome, message))
                if found is not None:
                    report.states[found["state"]] += 1
                    report.passages += found["passages"]
                    report.listed_only += found["listed_only"]
                    report.votes += found["votes"]
                log({"code": doc.code_raw, "outcome": outcome, "message": message, "requested": requested,
                     "report": found and {key: found[key] for key in ("state", "passages", "shown", "listed_only", "votes", "reasons")},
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


def read_report_document(doc: Document, policy: FetchPolicy, refetch_unreadable: bool = False, *, allow_request: bool = True,
                         around_store: Callable | None = None) -> tuple[str, str, bool, dict | None]:
    """Obtain and store the text of one report and read its discussion of the articles: (outcome, message, whether a
    request was made, what was read as discussion.state gives it, or None when nothing was). allow_request and
    around_store are those of bulktexts.read_document."""
    found: dict = {}

    def read(current: Document) -> list[str]:
        found.update(discussion.state(discussion.read_stored(current)))
        return [_note(found)]

    if doc.pdf_url and text_is_current(doc):  # the text is held: no request, only the reading
        try:
            with transaction.atomic():
                # As in read_document: a page import or an editor's import of the same dossier may be under way.
                dossier = Dossier.objects.select_for_update().filter(pk=doc.dossier_id).first()
                current = Document.objects.filter(pk=doc.pk, pdf_url=doc.pdf_url).select_related("text").first() if dossier is not None else None
                if current is None:
                    return "skipped", f"{doc.code_raw}: the dossier page no longer lists this document at this address; run again", False, None
                reason = curated_reason(dossier.code, dossier)
                if reason:
                    return "skipped", f"{doc.code_raw}: the dossier {reason}", False, None
                note = read(current)[0]
        except (OperationalError, InterfaceError) as exc:
            raise _DatabaseLost(f"{type(exc).__name__}: {exc}") from exc
        except DatabaseError as exc:  # as in read_document: a value the database refuses is this report's problem, not the run's
            return "unreadable", (f"{doc.code_raw}: the database refused the reading of this report ({type(exc).__name__}: {exc}); "
                                  "what was held for it is kept"), False, None
        except archive.ArchiveError as exc:
            return "failed", f"{doc.code_raw}: {type(exc).__name__}: {exc}", False, None
        return "reread", note, False, found
    outcome, message, requested = read_document(doc, policy, refetch_unreadable, allow_request=allow_request,
                                                around_store=around_store, after_text=read)
    return outcome, message, requested, (found if outcome == "stored" else None)


def _note(found: dict) -> str:
    words = {"read": "article headings read", "part": "read in part", "none": "no article heading to read", "refused": "the discussion of the articles could not be read"}
    return (f"{words[found['state']]}: {found['passages']} passage(s), {found['votes']} vote sentence(s)"
            + (f", {found['listed_only']} passage(s) whose numbering is not established" if found["listed_only"] else "")
            + ("; " + "; ".join(found["reasons"][:3]) if found["reasons"] else ""))
