"""Source handler for document PDFs, and the manifest expectations about their text."""
from __future__ import annotations

from sources import checks
from sources.importer import Context, Handler, ImportErrorReport, register
from sources.manifest import ManifestError, register_expect_keys
from sources.models import Document

from .models import DocumentText, TextBlock
from .pdftext import EXTRACTOR_VERSION, PdfTextError, extract_blocks, flow


def _parse_pdf(raw, spec, snapshot, manifest):
    if not raw.startswith(b"%PDF-"):
        raise ImportErrorReport(f"{spec.url}: not a PDF file (snapshot {snapshot.sha256[:12]} kept as evidence)")
    try:
        return extract_blocks(raw)
    except PdfTextError as exc:
        raise ImportErrorReport(f"{spec.url} (snapshot {snapshot.sha256[:12]} kept as evidence): {exc}") from exc


def _apply_pdf(parsed, spec, snapshot, ctx: Context) -> None:
    page_count, blocks = parsed
    dossier = ctx.dossier
    try:
        doc = Document.objects.get(dossier=dossier, body=dossier.chamber, number=spec.document)
    except Document.DoesNotExist:
        raise ImportErrorReport(f"{spec.url}: the dossier page lists no document {spec.document}") from None
    if doc.pdf_url != spec.url:
        raise ImportErrorReport(
            f"{spec.url}: the dossier page gives a different address for document {spec.document} ({doc.pdf_url})"
        )
    DocumentText.objects.filter(document=doc).delete()
    text = DocumentText.objects.create(document=doc, snapshot=snapshot, page_count=page_count, extractor_version=EXTRACTOR_VERSION)
    per_page: dict[int, int] = {}
    rows = []
    for order, b in enumerate(blocks, start=1):
        per_page[b.page] = per_page.get(b.page, 0) + 1
        rows.append(TextBlock(
            doc_text=text, order=order, anchor=f"p{b.page}-{per_page[b.page]}", page=b.page, band=b.band, column=b.column,
            columns=b.columns, language=b.language, role=b.role, text=b.text, x0=b.x0, top=b.top, x1=b.x1, bottom=b.bottom,
        ))
    TextBlock.objects.bulk_create(rows)


register("pdf", Handler(parser_version=EXTRACTOR_VERSION, parse=_parse_pdf, apply=_apply_pdf, order=20))
register_expect_keys(text=list)

_TEXT_KEYS = {"document", "page", "language", "contains"}


def check_text(manifest, dossier) -> tuple[int, list[str]]:
    """[[expect.text]] document="001" page=3 language="nl" contains="..." : the passage is in that page and language."""
    problems, n = [], 0
    for i, item in enumerate(manifest.expect.get("text", [])):
        where = f"expect.text[{i}]"
        if not isinstance(item, dict) or set(item) - _TEXT_KEYS or not {"document", "contains"} <= set(item):
            raise ManifestError(f"{where}: needs 'document' and 'contains'; optional 'page', 'language'")
        n += 1
        blocks = TextBlock.objects.filter(doc_text__document__dossier=dossier, doc_text__document__body=dossier.chamber,
                                          doc_text__document__number=item["document"], role="body")
        if not blocks.exists():
            problems.append(f"{where}: document {item['document']} has no extracted text")
            continue
        if "page" in item:
            blocks = blocks.filter(page=item["page"])
        if "language" in item:
            blocks = blocks.filter(language=item["language"])
        wanted = " ".join(str(item["contains"]).split())
        if not any(wanted in flow(b.text) for b in blocks):
            problems.append(f"{where}: {wanted[:60]!r} not found in document {item['document']}"
                            + (f" page {item['page']}" if "page" in item else "") + (f" ({item['language']})" if "language" in item else ""))
    return n, problems


checks.CHECKS.append(check_text)
