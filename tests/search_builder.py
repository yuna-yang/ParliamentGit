"""Builds dossiers, documents and stored paragraphs directly in the database, for the search and topic tests."""
import hashlib

from django.utils import timezone

from legislation.models import DocumentText, TextBlock
from legislation.pdftext import EXTRACTOR_VERSION
from legislation.searchindex import index_text
from sources.models import Document, Dossier, SourceSnapshot, StageEvent


def snapshot(url: str, kind: str = "pdf") -> SourceSnapshot:
    digest = hashlib.sha256(url.encode()).hexdigest()
    return SourceSnapshot.objects.create(url=url, kind=kind, sha256=digest, content_sha256=digest, retrieved_at=timezone.now(),
                                         byte_length=1, origin="live")


def dossier(number: int, title: str, kind: str = "WETSVOORSTEL - KAMER", status=("HANGEND KAMER",), legislature: int = 56, **extra) -> Dossier:
    """A dossier with its main document 001, as the bulk page step stores them. `extra` are other printed rows."""
    page = snapshot(f"https://www.dekamer.be/flwb/html/{legislature}/N/{legislature}K{number:04d}.html", "dossier-fiche")
    d = Dossier.objects.create(jurisdiction="BE", chamber="K", legislature=legislature, number=str(number), title=title,
                               status_labels=list(status), extra=extra, latest_snapshot=page)
    document(d, "001", kind, is_main=True)
    return d


def document(d: Dossier, number: str, kind: str, is_main: bool = False) -> Document:
    code = f"{d.legislature}K{int(d.number):04d}{number}"
    return Document.objects.create(dossier=d, code_raw=code, body="K", number=number, is_main=is_main, type_label=kind,
                                   pdf_url=f"https://www.dekamer.be/FLWB/PDF/{d.legislature}/{int(d.number):04d}/{code}.pdf",
                                   snapshot=d.latest_snapshot)


def text(d: Dossier, number: str, blocks, index: bool = True) -> DocumentText:
    """Store paragraphs for a document: blocks are (language, text) or (language, text, role). index=False leaves
    the paragraphs out of the search index, as texts stored before the index existed are."""
    doc = d.documents.get(number=number)
    stored = DocumentText.objects.create(document=doc, snapshot=snapshot(doc.pdf_url), page_count=1, extractor_version=EXTRACTOR_VERSION)
    TextBlock.objects.bulk_create([
        TextBlock(doc_text=stored, order=i, anchor=f"p1-{i}", page=1, band=i, column=0, columns=1, language=b[0], text=b[1],
                  role=b[2] if len(b) > 2 else "body", x0=0, top=i, x1=1, bottom=i + 1)
        for i, b in enumerate(blocks, start=1)])
    if index:
        index_text(stored)
    return stored


def calendar(d: Dossier, *lines) -> None:
    """Procedure calendar lines: (date, stage label, organ, label)."""
    for position, (on, stage, organ, label) in enumerate(lines):
        StageEvent.objects.create(dossier=d, position=position, stage_no="1", stage_label=stage, organ=organ, on=on, label=label,
                                  snapshot=d.latest_snapshot)
