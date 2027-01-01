"""Project XML for a document's text: build it from the stored blocks, validate it, and render it with XSLT.

The XML is the exchange form of what was read from a PDF (page, band, column, block, line) plus the references to
other documents found in the text, e.g. "(DOC 55 3719/001, p. 3)". It is validated against a Relax NG schema
before it is stored; the reader page is produced from it by an XSLT 1.0 stylesheet. Both run without file or
network access: the parser resolves no entities and loads no DTD, and the transform is denied all I/O.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from lxml import etree

from .pdftext import FOOTNOTE, NOT_TEXT

SCHEMA_VERSION = "document-4"  # 2: a passage that could not be read stands in its column as not-read (PDF-6); 3: the
# root names the page on which a second copy of the document starts in the PDF (PDF-8); 4: a footnote says so (PDF-19)
NS = "urn:parliamentgit:document:1"
_HERE = Path(__file__).resolve().parent
_REF = re.compile(r"\(\s*DOC\s+(\d{1,3})\s+(\d{3,4})/(\d{3})\s*(?:,\s*(?:p\.|blz\.|S\.)\s*(\d{1,4})\s*)?\)")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


class XmlBuildError(ValueError):
    """The document cannot be expressed as valid project XML."""


def safe_parser() -> etree.XMLParser:
    return etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, dtd_validation=False, huge_tree=False)


@lru_cache(maxsize=1)
def _schema() -> etree.RelaxNG:
    return etree.RelaxNG(etree.parse(str(_HERE / "schema" / "document.rng"), safe_parser()))


@lru_cache(maxsize=1)
def _stylesheet() -> etree.XSLT:
    return etree.XSLT(etree.parse(str(_HERE / "xslt" / "document.xsl"), safe_parser()), access_control=etree.XSLTAccessControl.DENY_ALL)


def find_references(text: str):
    """Yield (start, end, legislature, dossier number, document number, page) for printed document references.
    page is None when the reference names a whole document: "(DOC 55 3469/004)"."""
    for m in _REF.finditer(text):
        yield m.start(), m.end(), int(m.group(1)), m.group(2).lstrip("0") or "0", m.group(3), int(m.group(4)) if m.group(4) else None


def _clean(text: str) -> str:
    return _CONTROL.sub("", text)


def build_xml(document, text, page_counts: dict) -> tuple[bytes, list[dict]]:
    """Return (XML bytes, references). page_counts: document number -> page count for documents of the same dossier
    whose text is imported (used to say whether a reference can be opened)."""
    dossier = document.dossier
    root = etree.Element(f"{{{NS}}}document", nsmap={None: NS})
    root.set("code", document.code_raw)
    root.set("dossier", dossier.code)
    root.set("type-label", _clean(document.type_label))
    if document.filed_on:
        root.set("filed", document.filed_on.isoformat())
    root.set("source-url", text.snapshot.url)
    root.set("source-sha256", text.snapshot.sha256)
    root.set("extractor", text.extractor_version)
    root.set("pages", str(text.page_count))
    if text.second_copy_page:
        root.set("second-copy-from", str(text.second_copy_page))
    pages: dict[int, etree._Element] = {}
    for n in range(1, text.page_count + 1):
        pages[n] = etree.SubElement(root, f"{{{NS}}}page", n=str(n))
    references: list[dict] = []
    bands: dict[tuple[int, int], dict] = {}
    running = []
    for b in text.blocks.all():
        if b.role == "running":
            running.append(b)
            continue
        key = (b.page, b.band)
        if key not in bands:
            band = etree.SubElement(pages[b.page], f"{{{NS}}}band", columns=str(b.columns))
            bands[key] = {i: etree.SubElement(band, f"{{{NS}}}column", n=str(i)) for i in range(b.columns)}
        if b.role == NOT_TEXT:  # the reason is no text of the document: an element of its own
            not_read = etree.SubElement(bands[key][b.column], f"{{{NS}}}not-read", id=b.anchor)
            not_read.text = _clean(b.text)
            if b.margin:
                not_read.set("margin", "yes")
            continue
        block = etree.SubElement(bands[key][b.column], f"{{{NS}}}block", id=b.anchor, lang=b.language)
        if b.role == FOOTNOTE:
            block.set("role", FOOTNOTE)
        for raw_line in b.text.split("\n"):
            line = etree.SubElement(block, f"{{{NS}}}line")
            raw_line = _clean(raw_line)
            pos, last = 0, None
            for start, end, leg, dos, doc_no, page in find_references(raw_line):
                before = raw_line[pos:start]
                if last is None:
                    line.text = (line.text or "") + before
                else:
                    last.tail = (last.tail or "") + before
                if (leg, dos) != (dossier.legislature, dossier.number):
                    status = "other-dossier"
                elif doc_no not in page_counts:
                    status = "not-imported"
                elif page is not None and page > page_counts[doc_no]:
                    status = "no-such-page"
                else:
                    status = "resolved"
                last = etree.SubElement(line, f"{{{NS}}}ref", status=status, dossier=f"{leg}{dossier.chamber}{dos}", document=doc_no)
                if page is not None:
                    last.set("page", str(page))
                last.text = raw_line[start:end]
                references.append({"from": b.anchor, "printed": raw_line[start:end], "document": doc_no, "page": page, "status": status})
                pos = end
            rest = raw_line[pos:]
            if last is None:
                line.text = (line.text or "") + rest
            else:
                last.tail = (last.tail or "") + rest
    for b in running:  # schema order: bands first, then running text
        el = etree.SubElement(pages[b.page], f"{{{NS}}}running", id=b.anchor)
        el.text = _clean(b.text.replace("\n", " "))
    xml = etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)
    validate(xml)
    return xml, references


def validate(xml: bytes) -> etree._Element:
    try:
        tree = etree.fromstring(xml, safe_parser())
    except etree.XMLSyntaxError as exc:
        raise XmlBuildError(f"not well-formed XML: {exc}") from exc
    schema = _schema()
    if not schema.validate(tree):
        raise XmlBuildError(f"XML does not follow the document schema: {schema.error_log.last_error}")
    return tree


def render_html(xml: bytes, doc_base: str) -> str:
    tree = validate(xml)
    try:
        result = _stylesheet()(tree, **{"doc-base": etree.XSLT.strparam(doc_base)})
    except etree.XSLTError as exc:
        raise XmlBuildError(f"XSLT transform failed: {exc}") from exc
    return str(result)
