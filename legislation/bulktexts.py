"""Bring in the text of the documents that are versions of a bill's text, for dossiers read in bulk.

For a dossier that lists at least one adopted text, the PDF of the main document and of each adopted text is obtained
(from the archive when it is already there, otherwise from the official site at the pace it asks for), its text is
extracted with the same extractor as case imports, and stored one document at a time. Which part of a document is the
bill's text is then looked for by legislation.stagefinder.

With the scope "main" the same is done for the main document of every dossier, so that the text of bills that never
moved can be read and searched; no version of the text is looked for in a dossier without an adopted text.
"""
from __future__ import annotations

from contextlib import nullcontext
from dataclasses import dataclass, field
from typing import Callable

from django.db import Error as DatabaseError
from django.db import InterfaceError, OperationalError, transaction
from django.utils import timezone

from sources import archive
from sources.bulk import curated_reason
from sources.fetch import FetchError, FetchPolicy, FetchTooLarge
from sources.importer import ImportErrorReport, ImportResult, acquire
from sources.manifest import SourceSpec
from sources.models import Document, Dossier, SourceSnapshot

from .handlers import _parse_pdf, rebuild_xml, store_text
from .models import DocumentText
from .pdftext import EXTRACTOR_VERSION
from .stagefinder import rebuild_detected
from .xmldoc import XmlBuildError

# Type labels as printed on the Dutch dossier page: text adopted in committee or in plenary; articles adopted at the
# first vote, in plenary, in second reading.
ADOPTED_PREFIXES = ("AANGENOMEN TEKST", "ARTIKELEN")
# not-pdf: the site answered with something that is not the document. unreadable: a PDF whose text cannot be used.
OUTCOMES = ("stored", "fresh", "no-file", "too-large", "skipped", "not-pdf", "unreadable", "failed")
PROBLEMS = ("not-pdf", "unreadable", "failed")
# adopted: the main document and the adopted texts of dossiers that list an adopted text. main: the main document of every dossier.
SCOPES = ("adopted", "main")
# The order of the scope "main", read from the type label printed for the main document: bills, then other proposals
# (resolutions, revisions of the Constitution, rules of the Chamber), then everything else (reports, lists, budgets).
BILL_PREFIXES = ("WETSONTWERP", "WETSVOORSTEL", "OVERGEZONDEN ONTWERP")
PROPOSAL_PREFIX = "VOORSTEL"
# Seconds one requested document takes beyond the pause: download, reading the PDF and storing its text. The mean of
# the live trial of 15 main documents on 2026-12-25 (101 s from the first to the fifteenth, so 7.2 s each; see README,
# "Verified"); only used to announce a duration.
READ_SECONDS = 2.2


class _Skip(Exception):
    """Raised inside the storing transaction: the dossier or the document changed while its PDF was being obtained."""


class _DatabaseLost(Exception):
    pass


def is_adopted_text(doc: Document) -> bool:
    return not doc.is_main and doc.type_label.upper().startswith(ADOPTED_PREFIXES)


def adopted_text_q():
    """The rule of is_adopted_text as a query condition on documents (the labels are ASCII, so the case rule is the same)."""
    from django.db.models import Q

    q = Q()
    for prefix in ADOPTED_PREFIXES:
        q |= Q(type_label__istartswith=prefix)
    return Q(is_main=False) & q


def version_documents(dossier: Dossier) -> list[Document]:
    """The Chamber documents that print a version of the dossier's text, in document order; empty when the dossier
    lists no adopted text (there is then nothing to compare the main document with)."""
    docs = sorted((d for d in dossier.documents.all() if d.body == dossier.chamber), key=lambda d: d.number)
    if not any(is_adopted_text(d) for d in docs):
        return []
    return [d for d in docs if d.is_main or is_adopted_text(d)]


def main_documents(dossier: Dossier) -> list[Document]:
    """The Chamber main document of a dossier, in document order (a dossier page can list more than one)."""
    return sorted((d for d in dossier.documents.all() if d.is_main and d.body == dossier.chamber), key=lambda d: d.number)


@dataclass
class TextReport:
    counts: dict = field(default_factory=lambda: dict.fromkeys(OUTCOMES, 0))
    problems: list = field(default_factory=list)  # (document code, outcome, message)
    dossiers: int = 0  # dossiers with version documents that were gone through; scope "main": main documents gone through
    curated: int = 0
    waiting: int = 0  # documents that still need a request, left for a next run by the limit (scope "main") or by archive_only
    stopped: str = ""
    limit_reached: bool = False


def main_rank(type_label: str) -> int:
    """The place of a main document in the order of the scope "main": 0 a bill, 1 another proposal, 2 anything else."""
    label = type_label.upper()
    return 0 if label.startswith(BILL_PREFIXES) else 1 if label.startswith(PROPOSAL_PREFIX) else 2


def is_fresh(doc: Document) -> bool:
    """The document holds a text made by the current extractor from the address the dossier page gives now."""
    held = getattr(doc, "text", None)
    return held is not None and held.extractor_version == EXTRACTOR_VERSION and held.snapshot.url == doc.pdf_url


@dataclass
class MainPlan:
    """What a run is about to do, counted before the first request: for the scope "main" (plan_main) or "adopted"
    (plan_adopted)."""

    documents: list  # documents to obtain, in the order they are gone through
    fresh: int  # documents that hold a current text: nothing to do
    curated: int  # scope "main": main documents of dossiers with case-file records; scope "adopted": such dossiers. Not touched
    to_request: int  # with archive_only: what the run leaves waiting
    archived: int  # a PDF answer for the address is in the archive: read from there
    too_large: int  # listed over the size limit: not requested
    no_file: int  # the dossier page prints no file
    dossiers: int = 0  # scope "adopted": dossiers with version documents that the run goes through
    beyond_limit: int = 0  # scope "adopted": such dossiers past the limit of the run

    def requests(self, limit: int, again: int = 0) -> int:
        """The most requests the run makes. again: archived copies that are asked for again if they cannot be read
        (refetch_unreadable); whether they can is only known when each is read, so they count as an upper bound."""
        most = self.to_request + again
        return min(most, limit) if limit else most

    def seconds(self, policy: FetchPolicy, limit: int, again: int = 0) -> float:
        return self.requests(limit, again) * (policy.min_interval + READ_SECONDS)


def plan_main(legislature: int, first: int, last: int, policy: FetchPolicy) -> MainPlan:
    """The Chamber main documents of a legislature whose text is not current, bills first (see main_rank), the newest
    dossier first inside each group."""
    docs = [d for d in Document.objects.filter(dossier__jurisdiction="BE", dossier__chamber="K", dossier__legislature=legislature,
                                               is_main=True, body="K").select_related("dossier", "text__snapshot")
            if d.dossier.number.isdigit() and first <= int(d.dossier.number) <= last]
    todo = [d for d in docs if not is_fresh(d)]
    curated = [d for d in todo if curated_reason(d.dossier.code, d.dossier)]
    held = {d.pk for d in curated}
    todo = sorted((d for d in todo if d.pk not in held), key=lambda d: (main_rank(d.type_label), -int(d.dossier.number), d.number))
    return MainPlan(documents=todo, fresh=len(docs) - len(todo) - len(curated), curated=len(curated), **_where_from(todo, policy))


def plan_adopted(legislature: int, first: int, last: int, policy: FetchPolicy, limit: int = 0) -> MainPlan:
    """What import_texts with the scope "adopted" would do: the version documents of the dossiers that list an adopted
    text, gone through in the same order and with the same limit of dossiers as the run, counted without a request."""
    numbers = sorted(int(n) for n in Dossier.objects.filter(jurisdiction="BE", chamber="K", legislature=legislature)
                     .values_list("number", flat=True) if n.isdigit() and first <= int(n) <= last)
    todo, fresh, curated, dossiers, beyond = [], 0, 0, 0, 0
    for number in numbers:  # one dossier at a time and in the order of the run, which the limit of dossiers follows
        dossier = (Dossier.objects.filter(jurisdiction="BE", chamber="K", legislature=legislature, number=str(number))
                   .prefetch_related("documents__text__snapshot").first())
        docs = version_documents(dossier) if dossier is not None else []
        if not docs:
            continue
        if limit and dossiers >= limit:
            beyond += 1
        elif curated_reason(dossier.code, dossier):
            curated += 1
        else:
            dossiers += 1
            for d in docs:
                if is_fresh(d):
                    fresh += 1
                else:
                    todo.append(d)
    return MainPlan(documents=todo, fresh=fresh, curated=curated, dossiers=dossiers, beyond_limit=beyond, **_where_from(todo, policy))


def plan(legislature: int, first: int = 1, last: int = 99999, *, scope: str = "adopted", limit: int = 0,
         policy: FetchPolicy | None = None) -> tuple[MainPlan, FetchPolicy]:
    """The plan of import_texts for the scope, with the fetch policy it was counted with; no request, nothing written."""
    _check(legislature, first, last, limit, scope)
    policy = policy or FetchPolicy.from_settings()
    return (plan_main(legislature, first, last, policy) if scope == "main" else plan_adopted(legislature, first, last, policy, limit=limit)), policy


def _check(legislature: int, first: int, last: int, limit: int, scope: str, *stop_limits: int) -> None:
    if not (1 <= legislature <= 999 and 1 <= first <= last <= 99999):
        raise ValueError("legislature must be 1-999 and 1 <= first <= last <= 99999")
    if min((limit, *stop_limits)) < 0:
        raise ValueError("limit and the two stop limits must not be negative")
    if scope not in SCOPES:
        raise ValueError(f"scope must be one of {', '.join(SCOPES)}")


def _where_from(todo: list, policy: FetchPolicy) -> dict:
    """How each document not current would be obtained: no file, from the archive, not requested (too large), or a request."""
    latest = {}  # address -> digest of the last answer kept for it, the one read_document reads
    urls = sorted({d.pdf_url for d in todo if d.pdf_url})
    for start in range(0, len(urls), 500):  # in parts: SQLite refuses a very long list of values in one query
        for url, digest in (SourceSnapshot.objects.filter(kind="pdf", url__in=urls[start:start + 500])
                            .order_by("retrieved_at", "id").values_list("url", "sha256")):
            latest[url] = digest
    counts = dict.fromkeys(("no_file", "archived", "too_large", "to_request"), 0)
    for d in todo:  # the same order of questions as read_document asks them
        counts["no_file" if not d.pdf_url else "archived" if d.pdf_url in latest and _archived_pdf(latest[d.pdf_url])
               else "too_large" if not policy_allows(d, policy) else "to_request"] += 1
    return counts


def archived_pdf(url: str) -> bool:
    """Whether the last answer kept for the address is a PDF: read_document then reads it without a request."""
    digest = SourceSnapshot.objects.filter(kind="pdf", url=url).order_by("-retrieved_at", "-id").values_list("sha256", flat=True).first()
    return digest is not None and _archived_pdf(digest)


def _archived_pdf(digest: str) -> bool:
    """Whether the archived answer is a PDF, by its first bytes: the test read_document applies to the whole file. An answer that
    was something else (a maintenance page, a block) is kept as evidence under the same kind and is asked for again.
    A file that cannot be opened counts as a PDF here: read_document makes no request for it and lists it as failed."""
    try:
        with archive.archive_path(digest).open("rb") as held:
            return held.read(5) == b"%PDF-"
    except OSError:
        return True


def import_texts(legislature: int, first: int = 1, last: int = 99999, *, limit: int = 0, stop_after_failures: int = 5,
                 stop_after_not_pdf: int = 10, refetch_unreadable: bool = False, scope: str = "adopted", archive_only: bool = False,
                 announce: Callable[[MainPlan, FetchPolicy], None] = lambda plan, policy: None, policy: FetchPolicy | None = None,
                 log: Callable[[dict], None] = lambda entry: None) -> TextReport:
    """limit: scope "adopted": go through at most this many dossiers that have version documents; scope "main": make
    at most this many requests (0 = no limit).
    refetch_unreadable: ask the site again for a document whose archived PDF cannot be read (a damaged download).
    archive_only: make no request at all: a document whose copy is in the archive is read from there, the others are
    counted as waiting (report.waiting) and left as they are. It does not go with refetch_unreadable.
    announce: scope "main" only, called with the plan of the run and its fetch policy before the first document is gone through."""
    _check(legislature, first, last, limit, scope, stop_after_failures, stop_after_not_pdf)
    if archive_only and refetch_unreadable:
        raise ValueError("archive_only makes no request: it does not go with refetch_unreadable")
    policy = policy or FetchPolicy.from_settings()  # one policy for the whole run, so the pause between requests holds
    report = TextReport()
    failure_run = not_pdf_run = 0
    at = f"{legislature}K"

    def obtain(doc: Document, allow_request: bool = True) -> bool:
        """Go through one document and keep the books; True when a request was made. Sets report.stopped when a
        stop rule ends the run. A document left waiting for a next run is counted and nothing else."""
        nonlocal failure_run, not_pdf_run
        outcome, message, requested = read_document(doc, policy, refetch_unreadable, allow_request=allow_request)
        if outcome == "no-budget":
            report.waiting += 1
            return False
        report.counts[outcome] += 1
        if outcome in PROBLEMS:
            report.problems.append((doc.code_raw, outcome, message))
        log({"code": doc.code_raw, "outcome": outcome, "message": message, "requested": requested,
             "at": timezone.now().isoformat(timespec="seconds")})
        if not requested:
            return False  # nothing was asked of the site, so nothing was learnt about its state
        # Counted in a row of requests. A PDF that came back, readable or not, shows the site serves documents.
        failure_run = failure_run + 1 if outcome == "failed" else 0
        not_pdf_run = not_pdf_run + 1 if outcome == "not-pdf" else 0
        if stop_after_failures and failure_run >= stop_after_failures:
            report.stopped = f"{failure_run} requests in a row failed: the site or the connection is in trouble, stopped to avoid hammering it"
        elif stop_after_not_pdf and not_pdf_run >= stop_after_not_pdf:
            report.stopped = (f"{not_pdf_run} answers in a row were not PDF files: the site may be answering with something else "
                              "(maintenance, a block); stopped")
        return True

    try:
        if scope == "main":
            plan = plan_main(legislature, first, last, policy)
            report.counts["fresh"], report.curated = plan.fresh, plan.curated
            announce(plan, policy)
            requests = 0
            for doc in plan.documents:
                at = doc.code_raw
                # Past the limit the run goes on without requests: what the archive holds is still read.
                waiting = report.waiting
                requests += obtain(doc, allow_request=not archive_only and (not limit or requests < limit))
                report.dossiers += report.waiting == waiting  # counted as it goes, so a run that is stopped says how far it came
                if report.stopped:
                    return report
            if report.waiting and not archive_only:
                report.stopped, report.limit_reached = (f"the limit of {limit} requests was reached; {report.waiting} document(s) still need a "
                                                        "request; run again to go on"), True
            return report
        numbers = sorted(int(n) for n in Dossier.objects.filter(jurisdiction="BE", chamber="K", legislature=legislature)
                         .values_list("number", flat=True) if n.isdigit() and first <= int(n) <= last)
        for number in numbers:
            at = f"{legislature}K{number}"
            dossier = (Dossier.objects.filter(jurisdiction="BE", chamber="K", legislature=legislature, number=str(number))
                       .prefetch_related("documents").first())
            docs = version_documents(dossier) if dossier is not None else []
            if not docs:
                continue
            if limit and report.dossiers >= limit:
                report.stopped, report.limit_reached = f"the limit of {limit} dossiers was reached; raise it to go on", True
                break
            if curated_reason(dossier.code, dossier):
                report.curated += 1
                continue
            report.dossiers += 1
            for doc in docs:
                at = doc.code_raw
                obtain(doc, allow_request=not archive_only)
                if report.stopped:
                    return report
    except KeyboardInterrupt:
        report.stopped = f"interrupted by the user at {at}; run again to continue"
    except (_DatabaseLost, OperationalError, InterfaceError) as exc:
        detail = str(exc) if isinstance(exc, _DatabaseLost) else f"{type(exc).__name__}: {exc}"
        report.stopped = f"the database could not be reached at {at} ({detail}); run again to continue"
    return report


def read_document(doc: Document, policy: FetchPolicy, refetch_unreadable: bool = False, *, allow_request: bool = True,
                  around_store: Callable | None = None, after_text: Callable | None = None) -> tuple[str, str, bool]:
    """Obtain, read and store the text of one document: (outcome, message, whether a request was made).

    The scheduled refresh (sources.refresh) uses the two keyword arguments. allow_request=False: where the site would
    have to be asked, nothing is asked, the document is left as it is and the outcome is "no-budget" (not one of
    OUTCOMES; import_texts past its limit of requests, and the three import steps with archive_only, count such a
    document as waiting for a run that may ask the site). around_store(dossier, document, snapshot) gives a context manager entered inside the storing transaction,
    around the write: what it records is committed or rolled back with the text.

    after_text(document) -> [notes] is for a document that prints no version of the bill's text (an amendment sheet, see
    legislation.bulkamendments): it runs in the storing transaction in place of the version finder."""
    code, url, requested = doc.code_raw, doc.pdf_url, False
    try:
        if not url:
            return "no-file", "the dossier page prints no file for this document", False
        held = DocumentText.objects.filter(document=doc).select_related("snapshot").first()
        if held is not None and held.extractor_version == EXTRACTOR_VERSION and held.snapshot.url == url:
            return "fresh", "", False
        reason = curated_reason(doc.dossier.code, doc.dossier)  # again for every document: an editor's import may land mid-dossier
        if reason:
            return "skipped", f"{code}: the dossier {reason}", False
        spec = SourceSpec(kind="pdf", url=url, document=doc.number)
        parsed = None
        snapshot = SourceSnapshot.objects.filter(url=url, kind="pdf").order_by("-retrieved_at", "-id").first()
        raw = archive.load(snapshot.sha256) if snapshot is not None else b""
        if raw.startswith(b"%PDF-"):  # the archive holds the document: no request
            try:
                parsed = _parse_pdf(raw, spec, snapshot, None)
            except ImportErrorReport:
                if not (refetch_unreadable and policy_allows(doc, policy)):
                    raise
        if parsed is None:  # nothing usable archived (nothing at all, an answer that was not the document, or a refetch)
            if not policy_allows(doc, policy):
                return "too-large", f"{code}: listed as {doc.size_kb} kB, over the limit of {policy.max_bytes // 1024} kB; not requested", False
            if not allow_request:
                return "no-budget", f"{code}: not requested, the run may make no more requests", False
            requested = True
            snapshot, raw = acquire(spec, offline=False, policy=policy, result=ImportResult(code=code))
            if not raw.startswith(b"%PDF-"):
                return "not-pdf", f"{url}: the answer is not a PDF file (snapshot {snapshot.sha256[:12]} kept as evidence)", True
            parsed = _parse_pdf(raw, spec, snapshot, None)
        with transaction.atomic():
            # The pause and the download take seconds: an editor's import, or a page refresh, may have landed meanwhile.
            # Locking the dossier row first puts this transaction and a page import of the same dossier one after the other.
            dossier = Dossier.objects.select_for_update().filter(pk=doc.dossier_id).first()
            current = Document.objects.filter(pk=doc.pk, pdf_url=url).first() if dossier is not None else None
            if current is None:
                raise _Skip("the dossier page no longer lists this document at this address; run again")
            reason = curated_reason(dossier.code, dossier)
            if reason:
                raise _Skip(f"the dossier {reason}")
            with around_store(dossier, current, snapshot) if around_store is not None else nullcontext():
                second_copy_note = store_text(current, snapshot, parsed).second_copy_note
                unopened = sum(1 for d, _ in rebuild_xml(dossier) if d.pk == current.pk)
                if after_text is not None:
                    unfound = after_text(current)
                else:
                    unfound = [f"no version of the text found: {why}" for code, why in rebuild_detected(dossier)[1] if code == current.code_raw]
    except _Skip as exc:
        return "skipped", f"{code}: {exc}", requested
    except FetchTooLarge as exc:
        return "too-large", str(exc), True
    except FetchError as exc:
        return "failed", str(exc), True
    except (ImportErrorReport, XmlBuildError) as exc:
        return "unreadable", str(exc) if code in str(exc) or url in str(exc) else f"{code}: {exc}", requested
    except (OperationalError, InterfaceError) as exc:
        raise _DatabaseLost(f"{type(exc).__name__}: {exc}") from exc  # the connection is gone; the next document would fail the same way
    except DatabaseError as exc:
        return "unreadable", f"{code}: the database refused this document's text ({type(exc).__name__}: {exc}); nothing was written for it", requested
    except archive.ArchiveError as exc:
        return "failed", f"{code}: {type(exc).__name__}: {exc}", requested
    notes = ([] if requested else ["from the archive"]) + ([f"{unopened} reference(s) to other documents cannot be opened"] if unopened else [])
    notes += ([second_copy_note] if second_copy_note else []) + unfound
    return "stored", "; ".join(notes), requested


def policy_allows(doc: Document, policy: FetchPolicy) -> bool:
    """False when the dossier page lists the document as larger than a response may be."""
    return not (doc.size_kb and doc.size_kb * 1024 > policy.max_bytes)
