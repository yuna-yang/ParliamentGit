"""Import one case: obtain each source, snapshot it immutably, parse everything, then write all records in one transaction.

Source kinds are handled by registered handlers (see `register`). A handler parses bytes into plain records (no database)
and then applies them inside the shared transaction. Evidence (snapshots, archived bytes) is kept even when parsing
fails; dossier records change only when every source of the case parsed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from . import archive
from .fetch import FetchPolicy, fetch
from .fiche import PARSER_VERSION, FicheParseError, detect_encoding, parse_fiche
from .manifest import CaseManifest, SourceSpec
from .models import Document, DocumentAuthor, Dossier, ImportRun, SourceSnapshot, StageEvent


class ImportErrorReport(RuntimeError):
    """Import stopped; no dossier record was changed. The message names the source and the reason."""


@dataclass
class ImportResult:
    code: str
    snapshots_created: int = 0
    snapshots_reused: int = 0
    documents: int = 0
    messages: list[str] = field(default_factory=list)


@dataclass
class Context:
    manifest: CaseManifest
    run: ImportRun
    result: ImportResult
    dossier: Dossier | None = None
    raised: set = field(default_factory=set)  # (kind, key) of review items raised in this run


@dataclass
class Handler:
    parser_version: str
    parse: Callable  # (raw, spec, snapshot, manifest) -> parsed ; raises ImportErrorReport
    apply: Callable  # (parsed, spec, snapshot, ctx) -> None ; runs inside the transaction
    order: int = 50


HANDLERS: dict[str, Handler] = {}
POST_APPLY: list[tuple[int, Callable]] = []  # (order, hook(ctx)); run inside the transaction after all sources


def register_post_apply(hook: Callable, order: int) -> None:
    """Hooks run in ascending order: records that others link to (amendments) must be built first."""
    POST_APPLY.append((order, hook))
    POST_APPLY.sort(key=lambda pair: pair[0])


def register(kind: str, handler: Handler) -> None:
    HANDLERS[kind] = handler


def acquire(spec: SourceSpec, *, offline: bool, policy: FetchPolicy | None, result: ImportResult) -> tuple[SourceSnapshot, bytes]:
    """Obtain the bytes of one source and return its snapshot (existing when the content is unchanged)."""
    if offline:
        if spec.file is None:
            raise ImportErrorReport(f"{spec.url}: offline import needs a 'file' entry in the manifest source")
        try:
            size = spec.file.stat().st_size
            if size > settings.SOURCE_FETCH_MAX_BYTES:
                raise ImportErrorReport(f"{spec.file}: {size} bytes exceeds the limit of {settings.SOURCE_FETCH_MAX_BYTES}")
            raw = spec.file.read_bytes()
        except OSError as exc:
            raise ImportErrorReport(f"cannot read {spec.file}: {exc}") from exc
        charset, content_type, final_url, origin, when = None, "", "", "offline", spec.retrieved_at
    else:
        fetched = fetch(spec.url, policy)
        raw, charset, content_type, final_url = fetched.body, fetched.charset, fetched.content_type, fetched.final_url
        origin, when = "live", timezone.now()
    if not raw:
        raise ImportErrorReport(f"{spec.url}: empty source")
    content_digest = archive.sha256_hex(archive.normalise(raw, spec.kind))
    existing = SourceSnapshot.objects.filter(url=spec.url, content_sha256=content_digest).order_by("-retrieved_at", "-id").first()
    if existing is not None:
        result.snapshots_reused += 1
        return existing, archive.load(existing.sha256)
    digest = archive.sha256_hex(raw)
    archive.store(raw)
    snapshot = SourceSnapshot.objects.create(
        url=spec.url, final_url=final_url, kind=spec.kind, sha256=digest, content_sha256=content_digest,
        retrieved_at=when, content_type=content_type,
        encoding=detect_encoding(raw, charset) if spec.kind != "pdf" else "",
        byte_length=len(raw), origin=origin, rights_note=spec.rights_note,
    )
    result.snapshots_created += 1
    return snapshot, raw


def import_case(manifest: CaseManifest, *, offline: bool, policy: FetchPolicy | None = None,
                before_write: Callable[[], None] | None = None) -> ImportResult:
    """before_write, if given, runs first inside the transaction and may raise to abandon the import with nothing written."""
    result = ImportResult(code=manifest.code)
    if not offline:
        policy = policy or FetchPolicy.from_settings()  # one policy per run so request spacing holds across sources
    specs = sorted(manifest.sources, key=lambda s: HANDLERS[s.kind].order if s.kind in HANDLERS else 99)
    for spec in specs:
        if spec.kind not in HANDLERS:
            raise ImportErrorReport(f"{spec.url}: no handler installed for source kind {spec.kind!r}")
    parsed = []
    for spec in specs:
        snapshot, raw = acquire(spec, offline=offline, policy=policy, result=result)
        parsed.append((spec, snapshot, HANDLERS[spec.kind].parse(raw, spec, snapshot, manifest)))
    return write_parsed(manifest, parsed, result, origin="offline" if offline else "live", before_write=before_write)


def write_parsed(manifest: CaseManifest, parsed: list, result: ImportResult, *, origin: str,
                 before_write: Callable[[], None] | None = None) -> ImportResult:
    """Write the records of sources that are already snapshotted and parsed: one transaction, one import run.
    `parsed` holds (spec, snapshot, parsed item) in handler order. Besides import_case, the re-parse of stored dossier
    pages uses it (sources.bulk.reparse_legislature, origin "reparse"), so both write in exactly the same way."""
    with transaction.atomic():
        run = ImportRun.objects.create(
            case_code=manifest.code, started_at=timezone.now(), origin=origin,
            parser_versions={spec.kind: HANDLERS[spec.kind].parser_version for spec, _, _ in parsed},
        )
        ctx = Context(manifest=manifest, run=run, result=result)
        if before_write is not None:
            before_write()
        for spec, snapshot, item in parsed:
            HANDLERS[spec.kind].apply(item, spec, snapshot, ctx)
        for _, hook in POST_APPLY:
            hook(ctx)
        from .review import close_stale

        close_stale(ctx)
        open_items = ctx.dossier.review_items.editorial().filter(status="open").count()
        if open_items:
            result.messages.append(f"{open_items} item(s) need an editor's review (see /review/)")
    return result


# ---------------------------------------------------------------- dossier page handler


def _parse_fiche(raw, spec, snapshot, manifest):
    try:
        rec = parse_fiche(raw, base_url=spec.url, encoding=snapshot.encoding or "iso-8859-1")
    except FicheParseError as exc:
        raise ImportErrorReport(f"{spec.url} (snapshot {snapshot.sha256[:12]} kept as evidence): {exc}") from exc
    except Exception as exc:  # a page shape the parser has never met must stop this page, not the caller's whole run
        raise ImportErrorReport(f"{spec.url} (snapshot {snapshot.sha256[:12]} kept as evidence): "
                                f"the parser failed with {type(exc).__name__}: {exc}") from exc
    if (rec.legislature, rec.chamber, rec.number) != (manifest.legislature, manifest.chamber, manifest.number):
        raise ImportErrorReport(
            f"{spec.url}: page is dossier {rec.legislature}{rec.chamber}{rec.number} but the manifest says {manifest.code}"
        )
    return rec


def _apply_fiche(rec, spec, snapshot, ctx: Context) -> None:
    manifest = ctx.manifest
    dossier, _ = Dossier.objects.update_or_create(
        jurisdiction=manifest.jurisdiction, chamber=rec.chamber, legislature=rec.legislature, number=rec.number,
        defaults=dict(
            title=rec.title, submitted_on=rec.submitted_on, chamber_vote_on=rec.chamber_vote_on,
            senate_vote_on=rec.senate_vote_on, law_dated_on=rec.law_dated_on,
            gazette_published_on=rec.gazette_published_on, gazette_number=rec.gazette_number,
            status_labels=rec.status_labels, extra=rec.extra, latest_snapshot=snapshot, last_run=ctx.run,
        ),
    )
    ctx.dossier = dossier
    keep = set()
    for d in rec.documents:
        doc, _ = Document.objects.update_or_create(
            dossier=dossier, code_raw=d.code_raw,
            defaults=dict(
                body=d.body, number=d.number, is_main=d.is_main, type_label=d.type_label, filed_on=d.filed_on,
                distributed_on=d.distributed_on, size_kb=d.size_kb, pdf_url=d.pdf_url, notes=d.notes, extra=d.extra,
                snapshot=snapshot,
            ),
        )
        keep.add(doc.pk)
        doc.authors.all().delete()
        DocumentAuthor.objects.bulk_create(
            DocumentAuthor(document=doc, position=i, printed=a.printed, name_raw=a.name_raw, party_raw=a.party_raw,
                           role_raw=a.role_raw, member_key=a.member_key)
            for i, a in enumerate(d.authors)
        )
    removed = dossier.documents.exclude(pk__in=keep).delete()[0]
    if removed:
        ctx.result.messages.append(
            f"{removed} record(s) no longer listed on the dossier page were removed from the current view "
            "(earlier snapshots still hold them)"
        )
    dossier.stage_events.all().delete()
    StageEvent.objects.bulk_create(
        StageEvent(dossier=dossier, position=i, stage_no=e.stage_no, stage_label=e.stage_label, organ=e.organ,
                   on=e.on, label=e.label, snapshot=snapshot)
        for i, e in enumerate(rec.events)
    )
    ctx.result.documents = len(rec.documents)


register("dossier-fiche", Handler(parser_version=PARSER_VERSION, parse=_parse_fiche, apply=_apply_fiche, order=10))
