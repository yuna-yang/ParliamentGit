"""Import one case: retrieve (or read) each source, snapshot it immutably, parse it, upsert records atomically."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from . import archive
from .fetch import FetchPolicy, fetch
from .fiche import PARSER_VERSION, FicheParseError, detect_encoding, parse_fiche
from .manifest import CaseManifest, SourceSpec
from .models import Document, DocumentAuthor, Dossier, SourceSnapshot


class ImportErrorReport(RuntimeError):
    """Import stopped for one source; nothing in the dossier tables was changed for it."""


@dataclass
class ImportResult:
    code: str
    snapshots_created: int = 0
    snapshots_reused: int = 0
    documents: int = 0
    messages: list[str] = field(default_factory=list)


def _read_offline(spec: SourceSpec) -> tuple[bytes, str | None]:
    if spec.file is None:
        raise ImportErrorReport(f"{spec.url}: offline import needs a 'file' entry in the manifest source")
    try:
        size = spec.file.stat().st_size
        if size > settings.SOURCE_FETCH_MAX_BYTES:
            raise ImportErrorReport(f"{spec.file}: {size} bytes exceeds the limit of {settings.SOURCE_FETCH_MAX_BYTES}")
        return spec.file.read_bytes(), None
    except OSError as exc:
        raise ImportErrorReport(f"cannot read {spec.file}: {exc}") from exc


def import_case(manifest: CaseManifest, *, offline: bool, policy: FetchPolicy | None = None) -> ImportResult:
    result = ImportResult(code=manifest.code)
    if not offline:
        policy = policy or FetchPolicy.from_settings()  # one policy per run so request spacing holds across sources
    for spec in manifest.sources:
        _import_source(manifest, spec, offline=offline, policy=policy, result=result)
    return result


def _import_source(manifest, spec, *, offline, policy, result) -> None:
    if offline:
        raw, charset = _read_offline(spec)
        content_type, origin = "text/html", "offline"
    else:
        fetched = fetch(spec.url, policy)
        raw, charset, content_type, origin = fetched.body, fetched.charset, fetched.content_type, "live"
    encoding = detect_encoding(raw, charset)
    digest = archive.sha256_hex(raw)
    archive.store(raw)

    snapshot, created = SourceSnapshot.objects.get_or_create(
        url=spec.url,
        sha256=digest,
        defaults=dict(
            retrieved_at=timezone.now(),
            content_type=content_type,
            encoding=encoding,
            byte_length=len(raw),
            parser_version=PARSER_VERSION,
            origin=origin,
        ),
    )
    result.snapshots_created += int(created)
    result.snapshots_reused += int(not created)

    try:
        rec = parse_fiche(raw, base_url=spec.url, encoding=encoding)
    except FicheParseError as exc:
        raise ImportErrorReport(f"{spec.url} (snapshot {digest[:12]} kept as evidence): {exc}") from exc

    if (rec.legislature, rec.chamber, rec.number) != (manifest.legislature, manifest.chamber, manifest.number):
        raise ImportErrorReport(
            f"{spec.url}: page is dossier {rec.legislature}{rec.chamber}{rec.number} but the manifest says {manifest.code}"
        )

    with transaction.atomic():
        dossier, _ = Dossier.objects.update_or_create(
            jurisdiction=manifest.jurisdiction,
            chamber=rec.chamber,
            legislature=rec.legislature,
            number=rec.number,
            defaults=dict(
                title=rec.title,
                submitted_on=rec.submitted_on,
                chamber_vote_on=rec.chamber_vote_on,
                senate_vote_on=rec.senate_vote_on,
                law_dated_on=rec.law_dated_on,
                gazette_published_on=rec.gazette_published_on,
                gazette_number=rec.gazette_number,
                status_labels=rec.status_labels,
                extra=rec.extra,
                latest_snapshot=snapshot,
            ),
        )
        keep = set()
        for d in rec.documents:
            doc, _ = Document.objects.update_or_create(
                dossier=dossier,
                body=d.body,
                number=d.number,
                defaults=dict(
                    type_label=d.type_label,
                    filed_on=d.filed_on,
                    distributed_on=d.distributed_on,
                    size_kb=d.size_kb,
                    pdf_url=d.pdf_url,
                    notes=d.notes,
                    extra=d.extra,
                    snapshot=snapshot,
                ),
            )
            keep.add(doc.pk)
            doc.authors.all().delete()
            DocumentAuthor.objects.bulk_create(
                DocumentAuthor(
                    document=doc,
                    position=i,
                    name_raw=a.name_raw,
                    party_raw=a.party_raw,
                    role_raw=a.role_raw,
                    member_key=a.member_key,
                )
                for i, a in enumerate(d.authors)
            )
        removed = dossier.documents.exclude(pk__in=keep).delete()[0]
        if removed:
            result.messages.append(f"{removed} record(s) no longer listed on the page were removed from the current view (earlier snapshot still holds them)")
    result.documents = len(rec.documents)
