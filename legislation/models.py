from django.contrib.postgres.search import SearchVectorField
from django.db import models

from sources.models import Document, SourceSnapshot


class DocumentText(models.Model):
    """The text extracted from the PDF of one parliamentary document."""

    document = models.OneToOneField(Document, on_delete=models.CASCADE, related_name="text")
    snapshot = models.ForeignKey(SourceSnapshot, on_delete=models.PROTECT, related_name="+", help_text="The PDF")
    page_count = models.PositiveIntegerField()
    extractor_version = models.CharField(max_length=40)
    search_version = models.CharField(max_length=20, blank=True, default="", help_text=(
        "Version of the search index rule its paragraphs were indexed with (legislation.searchindex); empty: not in the "
        "index. Always empty on SQLite, which has no index"))

    def __str__(self) -> str:
        return f"text of {self.document}"


class TextBlock(models.Model):
    """One paragraph-sized piece of a PDF page, with its place on the page. The anchor is what statements cite."""

    LANGUAGES = [("fr", "French"), ("nl", "Dutch"), ("de", "German"), ("und", "not determined")]

    doc_text = models.ForeignKey(DocumentText, on_delete=models.CASCADE, related_name="blocks")
    order = models.PositiveIntegerField(help_text="Reading order within the document")
    anchor = models.CharField(max_length=20, help_text="Stable within one PDF snapshot, e.g. p3-7")
    page = models.PositiveIntegerField()
    band = models.PositiveIntegerField(help_text="Horizontal strip of the page")
    column = models.PositiveSmallIntegerField()
    columns = models.PositiveSmallIntegerField(help_text="Number of columns in the band")
    language = models.CharField(max_length=3, choices=LANGUAGES)
    role = models.CharField(max_length=8, choices=[("body", "body"), ("running", "page header or footer")])
    text = models.TextField(help_text="As extracted, one printed line per line")
    x0 = models.FloatField()
    top = models.FloatField()
    x1 = models.FloatField()
    bottom = models.FloatField()

    class Meta:
        ordering = ["doc_text_id", "order"]
        constraints = [
            models.UniqueConstraint(fields=["doc_text", "order"], name="uniq_block_order"),
            models.UniqueConstraint(fields=["doc_text", "anchor"], name="uniq_block_anchor"),
        ]

    @property
    def flow(self) -> str:
        from .pdftext import flow

        return flow(self.text)


# Who vouches for a reading of an amendment sheet, as for a version of the text (TextStage.ORIGINS).
AMENDMENT_ORIGINS = [("editor", "read for a case file and followed up by an editor"), ("software", "read by software, not checked by an editor")]


class SheetReading(models.Model):
    """That an amendment sheet's stored text was read for amendments, by which reader, and what could not be read.
    One per sheet read. The amendments themselves are Amendment rows; a sheet from which none could be read has none."""

    document = models.OneToOneField(Document, on_delete=models.CASCADE, related_name="sheet_reading")
    origin = models.CharField(max_length=8, choices=AMENDMENT_ORIGINS, default="editor")
    reader_version = models.CharField(max_length=40)
    refused = models.TextField(blank=True, default="", help_text="Why nothing could be read from the sheet; empty when something was")
    notes = models.JSONField(default=list, help_text="[{key, message, anchor}] about the sheet as a whole, e.g. numbers that are not consecutive")

    def __str__(self) -> str:
        return f"reading of {self.document}"


class BlockSearch(models.Model):
    """The search index row of one body paragraph: its words as PostgreSQL reads them in the text search configuration
    of the paragraph's stored language. Derived from the block by legislation.searchindex and never edited; it goes
    with its block. A table of its own, so that no query of a block reads a vector and no migration rewrites the
    block table. The GIN index on `vector` is made by the migration on PostgreSQL only; on SQLite the table stays empty."""

    block = models.OneToOneField(TextBlock, primary_key=True, on_delete=models.CASCADE, related_name="search")
    config = models.CharField(max_length=10, help_text="Text search configuration the vector was built with: dutch, french, german or simple")
    vector = SearchVectorField()


class Amendment(models.Model):
    """One numbered amendment printed on an amendment sheet. Everything is as printed; no outcome is stored here.
    An amendment the reader could not read keeps its number, its heading and the reason (`not_read`), nothing else."""

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="amendments")
    number = models.PositiveIntegerField()
    sponsor_printed_fr = models.TextField(blank=True, default="")
    sponsor_printed_nl = models.TextField(blank=True, default="")
    withdrawn_printed_fr = models.TextField(blank=True, default="", help_text="Marker in the heading, e.g. (retiré)")
    withdrawn_printed_nl = models.TextField(blank=True, default="")
    parent_number = models.PositiveIntegerField(null=True, blank=True, help_text=(
        "For a sub-amendment: the number of the amendment it is about, as printed under the heading in both languages"))
    signatures = models.JSONField(default=list, help_text="[{text, anchor}] signature lines as printed")
    parser_version = models.CharField(max_length=40)
    origin = models.CharField(max_length=8, choices=AMENDMENT_ORIGINS, default="editor")
    not_read = models.TextField(blank=True, default="", help_text="Why the reader could not read this amendment; empty when it did")

    class Meta:
        ordering = ["document_id", "number"]
        constraints = [models.UniqueConstraint(fields=["document", "number"], name="uniq_amendment_number")]

    @property
    def marked_withdrawn(self) -> bool:
        return bool(self.withdrawn_printed_fr or self.withdrawn_printed_nl)

    def __str__(self) -> str:
        return f"{self.document} amendment {self.number}"


class AmendmentPart(models.Model):
    ROLES = [("heading", "heading"), ("marker", "line in brackets under the heading"), ("target", "provision targeted"),
             ("instruction", "amending instruction"), ("proposed", "proposed text"), ("justification", "justification"),
             ("footnote", "footnote")]

    amendment = models.ForeignKey(Amendment, on_delete=models.CASCADE, related_name="parts")
    order = models.PositiveIntegerField()
    language = models.CharField(max_length=3)
    role = models.CharField(max_length=14, choices=ROLES)
    text = models.TextField()
    anchor = models.CharField(max_length=20, help_text="Anchor of the text block this was read from")

    class Meta:
        ordering = ["amendment_id", "order"]
        constraints = [models.UniqueConstraint(fields=["amendment", "order"], name="uniq_part_order")]


class AmendmentSponsor(models.Model):
    """A sponsor named in an amendment heading. For a case file it is linked to an author listed for the sheet when
    exactly one matches, and an editor follows the link up; for a sheet read by software it is the printed name only."""

    amendment = models.ForeignKey(Amendment, on_delete=models.CASCADE, related_name="sponsors")
    position = models.PositiveSmallIntegerField()
    name_printed = models.TextField(help_text="Name as printed in the heading, without the title (M., de heer)")
    listed_author = models.ForeignKey("sources.DocumentAuthor", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["amendment_id", "position"]
        constraints = [models.UniqueConstraint(fields=["amendment", "position"], name="uniq_sponsor_position")]


class DocumentXml(models.Model):
    """Project XML of a document's text and the HTML produced from it by XSLT at import time."""

    document = models.OneToOneField(Document, on_delete=models.CASCADE, related_name="xml")
    xml = models.TextField()
    html = models.TextField(help_text="Fragment produced by legislation/xslt/document.xsl")
    references = models.JSONField(default=list, help_text="[{from, printed, document, page, status}]")
    schema_version = models.CharField(max_length=20)


class TextStage(models.Model):
    """A version of the bill's text located in the documents (transmitted, adopted in committee, adopted in
    plenary ...): declared by an editor in a case file, or found by software from the marks the Chamber prints
    (origin "detected", never checked by a person). Either a run of text blocks, or a pointer: the document itself
    says its text is identical to another stage."""

    ORIGINS = [("editor", "declared by an editor"), ("detected", "found by software, not checked")]

    dossier = models.ForeignKey("sources.Dossier", on_delete=models.CASCADE, related_name="text_stages")
    key = models.SlugField(max_length=40)
    order = models.PositiveSmallIntegerField()
    label = models.TextField()
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="+")
    from_anchor = models.CharField(max_length=20, blank=True, default="")
    to_anchor = models.CharField(max_length=20, blank=True, default="")
    same_as = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    evidence_anchor = models.CharField(max_length=20, blank=True, default="", help_text="For a pointer: the block that says so")
    note = models.TextField(blank=True, default="")
    origin = models.CharField(max_length=8, choices=ORIGINS, default="editor")
    finder_version = models.CharField(max_length=40, blank=True, default="", help_text="For a detected version: the finder that located it")

    class Meta:
        ordering = ["dossier_id", "order"]
        constraints = [models.UniqueConstraint(fields=["dossier", "key"], name="uniq_stage_key")]

    def source(self) -> "TextStage":
        stage, seen = self, set()
        while stage.same_as_id and stage.pk not in seen:
            seen.add(stage.pk)
            stage = stage.same_as
        return stage

    def printed(self, language: str) -> list[tuple[str, str, str]]:
        """(anchor, text on one line, the same text with its stored line ends) of this stage in one language. The
        lines are evidence for the comparison alone (a word broken at a line end, a heading on a line of its own);
        nothing is displayed from them. flow(lines) is always the text."""
        from .pdftext import flow, lines_of

        src = self.source()
        blocks = list(src.document.text.blocks.filter(role="body"))
        anchors = [b.anchor for b in blocks]
        start, end = anchors.index(src.from_anchor), anchors.index(src.to_anchor)
        # A block whose language could not be determined (a centred "Art. 3", a number) belongs to every language's text.
        out = [(b.anchor, flow(b.text), b.text) for b in blocks[start : end + 1] if b.language in (language, "und")]
        if src.origin == "detected":  # closing lines and formulas the PDF runs into the first or last article
            from .stagefinder import FORMULA_BLOCKS, TAIL_BLOCKS, own_text

            main, last = src.document.is_main, len(out) - TAIL_BLOCKS
            own = [(anchor, text, own_text(text, main, i < FORMULA_BLOCKS, i >= last), lines) for i, (anchor, text, lines) in enumerate(out)]
            out = [(anchor, part, lines if part == text else lines_of(lines, part)) for anchor, text, part, lines in own if part]
        return out

    def paragraphs(self, language: str) -> list[tuple[str, str]]:
        """(anchor, text on one line) of this stage in one language."""
        return [(anchor, text) for anchor, text, _ in self.printed(language)]

    def languages(self) -> list[str]:
        src = self.source()
        blocks = list(src.document.text.blocks.filter(role="body"))
        anchors = [b.anchor for b in blocks]
        start, end = anchors.index(src.from_anchor), anchors.index(src.to_anchor)
        found = {b.language for b in blocks[start : end + 1]}
        return [lang for lang in ("nl", "fr", "de") if lang in found]


# The counting rule of reader.changes; raise it when the meaning of a count changes.
# 0.2: a version that runs on into an annex is not counted; an opening "Artikel 12 van ..." is wording, not a heading.
# 0.3: a paragraph that differs only by a word broken at a line end is unchanged; what was set aside is counted.
SUMMARY_VERSION = "summary-0.3"


def code_versions() -> dict:
    """The versions of the code that shape a count: the comparison, the finder (its own_text trims a detected version
    whenever it is read) and the counting rule. A stored count made with other versions is outdated."""
    from .diffing import ENGINE_VERSION
    from .stagefinder import FINDER_VERSION

    return {"engine_version": ENGINE_VERSION, "finder_version": FINDER_VERSION, "summary_version": SUMMARY_VERSION}


class ChangeSummaryQuerySet(models.QuerySet):
    def current(self):
        """Rows made by the running code. Rows made for versions that were stored again no longer exist (cascade)."""
        return self.filter(**code_versions())

    def counted(self):
        return self.current().filter(not_counted="")


class ChangeSummary(models.Model):
    """How many paragraphs of a dossier's earliest version are unchanged, reworded or removed in its latest version,
    and how many were added, in one language. Derived from the comparison of those two versions by
    `build_change_summary`, so that an overview need not compare hundreds of texts per request. The comparison page is
    the authority; this row only repeats its counts."""

    dossier = models.ForeignKey("sources.Dossier", on_delete=models.CASCADE, related_name="change_summaries")
    language = models.CharField(max_length=3)
    # Versions are replaced, never edited: when a dossier's versions are stored again, its counts go with the old rows.
    from_stage = models.ForeignKey(TextStage, on_delete=models.CASCADE, related_name="+")
    to_stage = models.ForeignKey(TextStage, on_delete=models.CASCADE, related_name="+")
    unchanged = models.PositiveIntegerField(default=0)
    reworded = models.PositiveIntegerField(default=0, help_text="Paired with a paragraph of the later version that is at least half alike")
    renumbered = models.PositiveIntegerField(default=0, help_text="Of the reworded: those that differ only in the article number that opens them")
    removed = models.PositiveIntegerField(default=0)
    added = models.PositiveIntegerField(default=0)
    line_ends = models.PositiveIntegerField(default=0, help_text="Words broken at a stored line end that were not taken for a change")
    headings_cut = models.PositiveIntegerField(default=0, help_text="Headings set apart from the block they were stored in, in both versions together")
    same_by_statement = models.BooleanField(default=False, help_text="The later version only states that its text is the earlier one")
    not_counted = models.TextField(blank=True, default="", help_text="Why no count could be made; the counts are then zero and mean nothing")
    engine_version = models.CharField(max_length=40)
    finder_version = models.CharField(max_length=40, help_text="Finder of the code that counted, not of the versions")
    summary_version = models.CharField(max_length=40)
    computed_at = models.DateTimeField()

    objects = ChangeSummaryQuerySet.as_manager()

    class Meta:
        ordering = ["dossier_id", "language"]
        constraints = [models.UniqueConstraint(fields=["dossier", "language"], name="uniq_change_summary")]

    @property
    def changed(self) -> int:
        """Paragraphs whose wording changed, was removed or was added; a paragraph that was only renumbered is not one."""
        return self.reworded - self.renumbered + self.removed + self.added
