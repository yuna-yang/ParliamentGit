"""Source handler for document PDFs, and the manifest expectations about their text."""
from __future__ import annotations

from sources import checks
from sources.importer import Context, Handler, ImportErrorReport, register
from sources.manifest import ManifestError, register_expect_keys
from sources.models import Document

from .models import DocumentText, TextBlock
from .pdftext import EXTRACTOR_VERSION, TEXT_ROLES, PdfTextError, extract_blocks, flow, second_copy


def _parse_pdf(raw, spec, snapshot, manifest):
    if not raw.startswith(b"%PDF-"):
        raise ImportErrorReport(f"{spec.url}: not a PDF file (snapshot {snapshot.sha256[:12]} kept as evidence)")
    try:
        return extract_blocks(raw)
    except PdfTextError as exc:
        raise ImportErrorReport(f"{spec.url} (snapshot {snapshot.sha256[:12]} kept as evidence): {exc}") from exc


def store_text(doc: Document, snapshot, parsed) -> DocumentText:
    """Replace the document's text with the blocks extracted from one PDF snapshot. Call inside a transaction. Of a file
    that holds its document twice (pdftext.second_copy) the first copy is stored, and the record says where the second
    starts."""
    page_count, blocks = parsed
    again = second_copy(page_count, blocks)
    if again:
        page_count, blocks = again - 1, [b for b in blocks if b.page < again]
    DocumentText.objects.filter(document=doc).delete()
    text = DocumentText.objects.create(document=doc, snapshot=snapshot, page_count=page_count, second_copy_page=again, extractor_version=EXTRACTOR_VERSION)
    per_page: dict[int, int] = {}
    rows = []
    for order, b in enumerate(blocks, start=1):
        per_page[b.page] = per_page.get(b.page, 0) + 1
        rows.append(TextBlock(
            doc_text=text, order=order, anchor=f"p{b.page}-{per_page[b.page]}", page=b.page, band=b.band, column=b.column,
            columns=b.columns, language=b.language, role=b.role, text=b.text, margin=b.margin, x0=b.x0, top=b.top, x1=b.x1, bottom=b.bottom,
        ))
    TextBlock.objects.bulk_create(rows)
    from .searchindex import index_text

    index_text(text)  # on PostgreSQL the new paragraphs are searchable at once; elsewhere there is no index
    return text


def _apply_pdf(parsed, spec, snapshot, ctx: Context) -> None:
    dossier = ctx.dossier
    try:
        doc = Document.objects.get(dossier=dossier, body=dossier.chamber, number=spec.document)
    except Document.DoesNotExist:
        raise ImportErrorReport(f"{spec.url}: the dossier page lists no document {spec.document}") from None
    if doc.pdf_url != spec.url:
        raise ImportErrorReport(
            f"{spec.url}: the dossier page gives a different address for document {spec.document} ({doc.pdf_url})"
        )
    store_text(doc, snapshot, parsed)


def drop_texts_outside_case(ctx: Context) -> None:
    """A case file is the whole list of a dossier's sources: a text the bulk text step stored earlier for a document the
    file does not name is removed, so the same case file gives the same records whatever ran before it."""
    if ctx.manifest.bulk:
        return
    named = {s.document for s in ctx.manifest.sources if s.kind == "pdf"}
    dossier = ctx.dossier
    DocumentText.objects.filter(document__dossier=dossier).exclude(document__body=dossier.chamber, document__number__in=named).delete()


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
                                          doc_text__document__number=item["document"], role__in=TEXT_ROLES)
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


# ---------------------------------------------------------------- amendments on amendment sheets

from sources.importer import register_post_apply  # noqa: E402
from sources.review import raise_item  # noqa: E402

from .amendments import PARSER_VERSION as AMENDMENT_PARSER, read_sheet, sponsor_names  # noqa: E402
from .models import Amendment, AmendmentPart, AmendmentSponsor, SheetReading  # noqa: E402

AMENDMENT_TYPE_PREFIXES = ("AMENDEMENT",)  # type label on the dossier page, as printed (Dutch page)


def is_amendment_sheet(doc: Document) -> bool:
    return doc.type_label.upper().startswith(AMENDMENT_TYPE_PREFIXES)


def amendment_sheet_q():
    """The rule of is_amendment_sheet as a query condition on documents (the label is ASCII, so the case rule is the same)."""
    from django.db.models import Q

    q = Q()
    for prefix in AMENDMENT_TYPE_PREFIXES:
        q |= Q(type_label__istartswith=prefix)
    return q


def _family_name(listed: str) -> str:
    """The dossier page prints authors as 'Given, Family'."""
    return listed.split(",", 1)[1].strip() if "," in listed else listed.strip()


def _sheets_around(doc: Document) -> tuple[Document | None, Document | None, bool]:
    """Of the amendment sheets the dossier page lists, in document order: the one before this sheet, the one after it,
    and whether this sheet is the first."""
    dossier = doc.dossier
    sheets = sorted((d for d in dossier.documents.filter(body=dossier.chamber) if is_amendment_sheet(d)), key=lambda d: d.number)
    earlier, later = [d for d in sheets if d.number < doc.number], [d for d in sheets if d.number > doc.number]
    return (earlier[-1] if earlier else None), (later[0] if later else None), not earlier


def start_note(doc: Document) -> dict | None:
    """Amendments are numbered through a dossier, one sheet going on where the sheet before it stopped (in the trial of
    2026-12-25 each of the 9 sheets that were the first of their dossier started at 1). The reader sees a heading it
    does not know between two it knows, as a gap in the numbers; at the start or the end of a sheet only the
    neighbouring sheet can show it. None when the numbers follow, or when the sheet before is not read: then nothing
    is known, and the amendments page says that its text is not stored."""
    from django.db.models import Max, Min

    first = doc.amendments.aggregate(n=Min("number"))["n"]
    if first is None:
        return None
    before, _, is_first = _sheets_around(doc)
    if is_first:
        message = (f"this is the first amendment sheet listed for the dossier and it starts at number {first}, not at 1: an amendment at its "
                   "start may stand under a heading that was not recognised, and was not read") if first != 1 else ""
    else:
        last = before.amendments.aggregate(n=Max("number"))["n"]
        message = (f"this sheet starts at number {first} while the sheet before it ({before.code_raw}) ends at {last}: an amendment at the end "
                   "of that sheet or at the start of this one may stand under a heading that was not recognised, and was not read"
                   ) if last is not None and first != last + 1 else ""
    return {"key": "start", "message": message, "anchor": ""} if message else None


def _set_start_note(doc: Document, raise_issue=None) -> None:
    reading = SheetReading.objects.filter(document=doc).first()
    if reading is None:
        return
    note = start_note(doc)
    notes = [n for n in reading.notes if n.get("key") != "start"] + ([note] if note else [])
    if notes != reading.notes:
        reading.notes = notes
        reading.save(update_fields=["notes"])
    if note and raise_issue is not None:
        raise_issue("amendment-sheet", f"{doc.code_raw}-start", f"{doc.code_raw}: {note['message']}")


def store_sheet(doc: Document, origin: str, raise_issue=None) -> SheetReading | None:
    """Read the amendments of one sheet from its stored text and replace what was held for it. Call inside a
    transaction. Returns None, and stores nothing, when the sheet has no stored text.

    origin "software" (dossiers read in bulk): nobody follows up, so what could not be read is stored as not read and
    shown as such, and a sponsor is the name the heading prints and nothing more. origin "editor" (a case file): the
    same is stored, raise_issue(kind, key, message, **detail) opens a review item for each point, and a sponsor is
    joined to the author the dossier page lists for the sheet under that family name, which the editor follows up."""
    raise_issue = raise_issue or (lambda *args, **kwargs: None)
    doc.amendments.all().delete()
    SheetReading.objects.filter(document=doc).delete()
    following = _sheets_around(doc)[1]
    text = DocumentText.objects.filter(document=doc).first()
    if text is None:
        if following is not None:
            _set_start_note(following)  # it has no read sheet before it any more
        return None
    sheet = read_sheet(list(text.blocks.all()))
    reading = SheetReading.objects.create(document=doc, origin=origin, reader_version=AMENDMENT_PARSER, refused=sheet.refused,
                                          notes=[{"key": n.key, "message": n.message, "anchor": n.anchor} for n in sheet.notes + sheet.settled])
    if sheet.refused:
        raise_issue("amendment-sheet", f"{doc.code_raw}-none", f"{doc.code_raw} is listed as an amendment sheet but {sheet.refused}")
    for issue in sheet.issues:
        raise_issue("amendment-sheet", f"{doc.code_raw}-{issue.key}", f"{doc.code_raw}: {issue.message}", anchor=issue.anchor)
    authors = list(doc.authors.all())
    for rec in sheet.amendments:
        am = Amendment.objects.create(
            document=doc, number=rec.number, origin=origin, not_read=rec.not_read, parent_number=rec.parent,
            sponsor_printed_fr=rec.sponsors_printed.get("fr", ""), sponsor_printed_nl=rec.sponsors_printed.get("nl", ""),
            withdrawn_printed_fr=rec.withdrawn_printed.get("fr", ""), withdrawn_printed_nl=rec.withdrawn_printed.get("nl", ""),
            signatures=[{"text": t, "anchor": a} for t, a in rec.signatures], parser_version=AMENDMENT_PARSER,
        )
        AmendmentPart.objects.bulk_create(
            AmendmentPart(amendment=am, order=i, language=p.language, role=p.role, text=p.text, anchor=p.anchor)
            for i, p in enumerate(rec.parts))
        fr, nl = sponsor_names(rec.sponsors_printed.get("fr", "")), sponsor_names(rec.sponsors_printed.get("nl", ""))
        if fr and nl and [n.casefold() for n in fr] != [n.casefold() for n in nl]:
            raise_issue("amendment-sponsor", f"{doc.code_raw}-{rec.number}-languages",
                        f"{doc.code_raw} amendment {rec.number}: the French and Dutch headings name different sponsors ({fr} / {nl})")
        for pos, name in enumerate(nl or fr):
            listed = None
            if origin == "editor":
                # Exact family-name match within the authors listed for this very sheet; anything else is left unlinked
                # and goes to the editor. Not for a sheet read by software: the author line of the dossier page carries
                # a political group, and nobody would check that the name on the sheet is that person.
                matches = [a for a in authors if _family_name(a.name_raw).casefold() == name.casefold()]
                listed = matches[0] if len(matches) == 1 else None
                if listed is None:
                    raise_issue("amendment-sponsor", f"{doc.code_raw}-{rec.number}-{pos}",
                                f"{doc.code_raw} amendment {rec.number}: sponsor {name!r} matches {len(matches)} of the authors listed for the sheet",
                                listed=[a.name_raw for a in authors])
            AmendmentSponsor.objects.create(amendment=am, position=pos, name_printed=name, listed_author=listed)
    _set_start_note(doc, raise_issue)
    if following is not None:
        _set_start_note(following)
    reading.refresh_from_db(fields=["notes"])
    return reading


def build_amendments(ctx: Context) -> None:
    """After an import of the dossier: read every amendment sheet that has a stored text again. For a case file the
    points that could not be settled go to the review desk; a dossier read in bulk has no editor (raise_item opens
    nothing for it) and its readings are stored as made by software."""
    dossier = ctx.dossier
    origin = "software" if ctx.manifest.bulk else "editor"
    # In document order: a sheet is set against the sheet before it (start_note), which is then already read again.
    for doc in dossier.documents.filter(body=dossier.chamber).prefetch_related("authors").order_by("number"):
        if is_amendment_sheet(doc):
            store_sheet(doc, origin, lambda kind, key, message, **detail: raise_item(ctx, kind, key, message, **detail))


register_post_apply(drop_texts_outside_case, order=5)
register_post_apply(build_amendments, order=10)
register_expect_keys(amendment=list)
_AM_KEYS = {"document", "number", "sponsor", "withdrawn", "target_nl", "proposed_nl_contains", "proposed_fr_contains"}


def check_amendments(manifest, dossier) -> tuple[int, list[str]]:
    problems, n = [], 0
    for i, item in enumerate(manifest.expect.get("amendment", [])):
        where = f"expect.amendment[{i}]"
        if not isinstance(item, dict) or set(item) - _AM_KEYS or not {"document", "number"} <= set(item):
            raise ManifestError(f"{where}: needs 'document' and 'number'; optional {sorted(_AM_KEYS - {'document', 'number'})}")
        n += 1
        am = Amendment.objects.filter(document__dossier=dossier, document__body=dossier.chamber,
                                      document__number=item["document"], number=item["number"]).first()
        label = f"document {item['document']} amendment {item['number']}"
        if am is None:
            problems.append(f"{where}: {label} not found")
            continue
        if "sponsor" in item and item["sponsor"].casefold() not in [s.name_printed.casefold() for s in am.sponsors.all()]:
            problems.append(f"{where}: {label} sponsor {[s.name_printed for s in am.sponsors.all()]}, expected {item['sponsor']!r}")
        if "withdrawn" in item and am.marked_withdrawn != item["withdrawn"]:
            problems.append(f"{where}: {label} withdrawal marker printed: {am.marked_withdrawn}, expected {item['withdrawn']}")
        texts = {(p.language, p.role): [] for p in am.parts.all()}
        for p in am.parts.all():
            texts[(p.language, p.role)].append(flow(p.text))
        if "target_nl" in item and texts.get(("nl", "target"), [""])[0] != item["target_nl"]:
            problems.append(f"{where}: {label} target {texts.get(('nl', 'target'))}, expected {item['target_nl']!r}")
        for lang in ("nl", "fr"):
            wanted = item.get(f"proposed_{lang}_contains")
            if wanted and " ".join(wanted.split()) not in " ".join(texts.get((lang, "proposed"), [])):
                problems.append(f"{where}: {label} proposed text ({lang}) does not contain {wanted[:50]!r}")
    return n, problems


checks.CHECKS.append(check_amendments)


# ---------------------------------------------------------------- project XML and its rendering

from django.urls import reverse  # noqa: E402

from .models import DocumentXml  # noqa: E402
from .xmldoc import SCHEMA_VERSION, XmlBuildError, build_xml, render_html  # noqa: E402


def rebuild_xml(dossier) -> list[tuple[Document, dict]]:
    """Rebuild the XML and HTML of every text of the dossier (a reference's status depends on which other texts are
    held). Returns the references that cannot be opened. Raises XmlBuildError naming the document. Call inside a transaction."""
    texts = {d.number: d for d in dossier.documents.filter(body=dossier.chamber, text__isnull=False).select_related("text__snapshot", "dossier")}
    page_counts = {number: d.text.page_count for number, d in texts.items()}
    DocumentXml.objects.filter(document__dossier=dossier).delete()
    base = reverse("document", args=[dossier.code, "000"])[: -len("000/")]
    unopened = []
    for number, doc in texts.items():
        try:
            xml, references = build_xml(doc, doc.text, page_counts)
            html = render_html(xml, base)
        except XmlBuildError as exc:
            raise XmlBuildError(f"{doc.code_raw}: {exc}") from exc
        DocumentXml.objects.create(document=doc, xml=xml.decode("utf-8"), html=html, references=references, schema_version=SCHEMA_VERSION)
        unopened.extend((doc, ref) for ref in references if ref["status"] in ("not-imported", "no-such-page"))
    return unopened


def build_xml_documents(ctx: Context) -> None:
    try:
        unopened = rebuild_xml(ctx.dossier)
    except XmlBuildError as exc:
        raise ImportErrorReport(str(exc)) from exc
    for doc, ref in unopened:
        raise_item(ctx, "reference", f"{doc.code_raw}-{ref['from']}-{ref['document']}-{ref['page']}",
                   f"{doc.code_raw} {ref['from']}: the reference {ref['printed']} cannot be opened ({ref['status']})")


register_post_apply(build_xml_documents, order=20)
register_expect_keys(reference=list)


def check_references(manifest, dossier) -> tuple[int, list[str]]:
    problems, n = [], 0
    for i, item in enumerate(manifest.expect.get("reference", [])):
        where = f"expect.reference[{i}]"
        if not isinstance(item, dict) or not {"document", "to_document", "status"} <= set(item) <= {"document", "to_document", "to_page", "status"}:
            raise ManifestError(f"{where}: needs 'document', 'to_document', 'status' and may give 'to_page' (leave it out for a reference to a whole document)")
        n += 1
        x = DocumentXml.objects.filter(document__dossier=dossier, document__body=dossier.chamber, document__number=item["document"]).first()
        refs = x.references if x else []
        if not any((r["document"], r["page"], r["status"]) == (item["to_document"], item.get("to_page"), item["status"]) for r in refs):
            problems.append(f"{where}: document {item['document']} has no reference to {item['to_document']} page {item.get('to_page', '(whole document)')} "
                            f"with status {item['status']} (found {[(r['document'], r['page'], r['status']) for r in refs]})")
    return n, problems


checks.CHECKS.append(check_references)


# ---------------------------------------------------------------- text stages declared by the editor

from sources.manifest import register_top_keys  # noqa: E402

from .models import TextPart, TextStage  # noqa: E402

register_top_keys("text_stage")
_STAGE_KEYS = {"key", "label", "document", "from_anchor", "to_anchor", "same_as", "evidence_anchor", "note"}


def build_text_stages(ctx: Context) -> None:
    """[[text_stage]] tables: which blocks are the text of the bill at each stage. Anything that does not fit stops the import."""
    dossier = ctx.dossier
    if ctx.manifest.bulk:  # no editor: the versions are whatever the finder locates in the stored texts
        from .stagefinder import rebuild_detected

        rebuild_detected(dossier)
        return
    TextStage.objects.filter(dossier=dossier).delete()
    TextPart.objects.filter(document__dossier=dossier).delete()
    made: dict[str, TextStage] = {}
    for i, st in enumerate(ctx.manifest.data.get("text_stage", [])):
        where = f"text_stage[{i}]"
        if not isinstance(st, dict) or set(st) - _STAGE_KEYS or not {"key", "label", "document"} <= set(st):
            raise ImportErrorReport(f"{where}: needs 'key', 'label', 'document' and either from_anchor + to_anchor or same_as + evidence_anchor")
        key = str(st["key"])
        if key in made:
            raise ImportErrorReport(f"{where}: stage key {key!r} is used twice")
        doc = dossier.documents.filter(body=dossier.chamber, number=str(st["document"]), text__isnull=False).first()
        if doc is None:
            raise ImportErrorReport(f"{where}: document {st['document']} has no imported text")
        anchors = list(doc.text.blocks.filter(role__in=TEXT_ROLES).values_list("anchor", flat=True))
        stage = TextStage(dossier=dossier, key=key, order=i, label=str(st["label"]), document=doc, note=str(st.get("note", "")))
        if "same_as" in st:
            if "from_anchor" in st or "to_anchor" in st or "evidence_anchor" not in st:
                raise ImportErrorReport(f"{where}: a pointer stage takes same_as + evidence_anchor and no anchor range")
            target = made.get(str(st["same_as"]))
            if target is None:
                raise ImportErrorReport(f"{where}: same_as names stage {st['same_as']!r}, which is not declared before it")
            src = target.source()
            pages = set(src.document.text.blocks.filter(anchor__in=[src.from_anchor, src.to_anchor]).values_list("page", flat=True))
            refs = [r for r in getattr(doc, "xml").references if r["from"] == st["evidence_anchor"]]
            # The reference may name a page of the target document or the document as a whole.
            if not any(r["status"] == "resolved" and r["document"] == src.document.number and (r["page"] is None or r["page"] in pages) for r in refs):
                raise ImportErrorReport(
                    f"{where}: block {st['evidence_anchor']} of document {doc.number} does not refer to document {src.document.number} "
                    f"(as a whole, or page {sorted(pages)}); a pointer stage needs the document's own statement as evidence")
            stage.same_as, stage.evidence_anchor = target, str(st["evidence_anchor"])
        else:
            first, last = str(st.get("from_anchor", "")), str(st.get("to_anchor", ""))
            if first not in anchors or last not in anchors or anchors.index(first) > anchors.index(last):
                raise ImportErrorReport(f"{where}: from_anchor {first!r} .. to_anchor {last!r} is not a run of blocks in document {doc.number}")
            stage.from_anchor, stage.to_anchor = first, last
        stage.save()
        made[key] = stage


register_post_apply(build_text_stages, order=30)
