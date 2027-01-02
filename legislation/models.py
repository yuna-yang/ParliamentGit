from django.contrib.postgres.search import SearchVectorField
from django.db import models

from sources.models import Document, SourceSnapshot

from .pdftext import FOOTNOTE, NOT_TEXT, TEXT_ROLES, UNREAD


def with_gaps(blocks: list, last: int) -> int:
    """The index of the last block that belongs to blocks[last] (text and not-text blocks in reading order): when that
    block marks letters missing in its lines, the areas stored after it are those letters."""
    if UNREAD in blocks[last].text:
        while last + 1 < len(blocks) and blocks[last + 1].role == NOT_TEXT:
            last += 1
    return last


class DocumentText(models.Model):
    """The text extracted from the PDF of one parliamentary document."""

    document = models.OneToOneField(Document, on_delete=models.CASCADE, related_name="text")
    snapshot = models.ForeignKey(SourceSnapshot, on_delete=models.PROTECT, related_name="+", help_text="The PDF")
    page_count = models.PositiveIntegerField()
    second_copy_page = models.PositiveIntegerField(null=True, blank=True, help_text=(
        "Page of the PDF on which a second copy of the whole document starts; it is not stored"))
    extractor_version = models.CharField(max_length=40)
    search_version = models.CharField(max_length=20, blank=True, default="", help_text=(
        "Version of the search index rule its paragraphs were indexed with (legislation.searchindex); empty: not in the "
        "index. Always empty on SQLite, which has no index"))

    def __str__(self) -> str:
        return f"text of {self.document}"

    @property
    def second_copy_note(self) -> str:
        """What the site says of a file that holds its document twice; empty for every other text."""
        if self.second_copy_page is None:
            return ""
        return f"the file holds the document twice from page {self.second_copy_page}; the second copy is not stored"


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
    role = models.CharField(max_length=8, choices=[("body", "body"), ("footnote", "footnote"), ("running", "page header or footer"),
                                                    ("not-text", "not read: the font gives no letters")])
    text = models.TextField(help_text="As extracted, one printed line per line")
    margin = models.BooleanField(default=False, help_text="Not-text blocks only: the lines stand in the top or bottom margin, "
                                                          "where page headers and footers are printed")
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

    @property
    def open_notes(self) -> list:
        """The notes that say something of the sheet may be missing."""
        return [note for note in self.notes if not note.get("key", "").startswith("wording-")]

    def notes_on(self, number: int) -> list:
        """The notes on one amendment that was read: how a misprint was settled (key "wording-<number>-<language>"), and what the
        sheet prints with it that was not read."""
        return [note for note in self.notes if note.get("key", "").startswith(f"wording-{number}-")] + self.left_out_of(number)

    def left_out_of(self, number: int) -> list:
        """The notes on what the sheet prints with one amendment and was not read: a table in its justification ("table-<number>"),
        an annex behind its names ("annex-<number>"), annexes to all the amendments of the sheet ("annex-to-all")."""
        return [note for note in self.notes if note.get("key") in (f"table-{number}", f"annex-{number}", "annex-to-all")]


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
    An amendment the reader could not read keeps its number, its heading, the reason (`not_read`) and, when that reason
    leaves no doubt about them, the names that sign it; nothing else."""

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

    @property
    def reader_notes(self) -> list:
        """[{message, anchor}]: what the reader settled in an amendment that it read, as a misprinted
        quotation mark, and what is printed with it and was not read, as a table in the justification."""
        reading = getattr(self.document, "sheet_reading", None)
        return [{"message": n["message"], "anchor": n["anchor"]} for n in reading.notes_on(self.number)] if reading else []

    @property
    def incomplete(self) -> bool:
        """Whether something the sheet prints with this amendment is not in its parts: it was not read at all, or a table or
        an annex was left out."""
        reading = getattr(self.document, "sheet_reading", None)
        return bool(self.not_read or reading and reading.left_out_of(self.number))

    def __str__(self) -> str:
        return f"{self.document} amendment {self.number}"


class AmendmentPart(models.Model):
    ROLES = [("heading", "heading"), ("marker", "line in brackets under the heading"), ("target", "provision targeted"),
             ("instruction", "amending instruction"), ("proposed", "proposed text"), ("justification", "justification"),
             ("annex", "proposal annexed to the amendment"), ("footnote", "footnote")]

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

    def located(self, language: str) -> list[tuple]:
        """(block, its text on one line, the same with its stored line ends) of this stage in one language, as the finder or
        the editor marked it out: with the notes at the foot of its pages."""
        return self._cut(language)[0]

    def printed(self, language: str) -> list[tuple[str, str, str]]:
        """(anchor, text on one line, the same text with its stored line ends) of this stage in one language. The
        lines are evidence for the comparison alone (a word broken at a line end, a heading on a line of its own);
        nothing is displayed from them. flow(lines) is always the text. The notes at the foot of a page are left out: they
        are no paragraphs of the text. A number that calls one is written raised, and the comparison passes over it."""
        from .notecalls import calls_of, raise_calls

        own, blocks = self._cut(language)
        calls = calls_of(blocks)
        return [(b.anchor, *(raise_calls(t, calls.get(b.anchor, set())) for t in (text, lines))) for b, text, lines in own if b.role != FOOTNOTE]

    def _cut(self, language: str) -> tuple[list[tuple], list]:
        """What located() gives, and all blocks of the document."""
        from .pdftext import flow, lines_of

        src = self.source()
        blocks = list(src.document.text.blocks.filter(role__in=TEXT_ROLES))
        anchors = [b.anchor for b in blocks]
        start, end = anchors.index(src.from_anchor), anchors.index(src.to_anchor)
        if src.origin == "detected":  # without closing lines, formulas and dates that stand in or between its paragraphs
            from .stagefinder import own_blocks

            own = own_blocks(blocks[start : end + 1], src.document.is_main, language)
            return [(b, part, b.text if part == flow(b.text) else lines_of(b.text, part)) for b, part in own], blocks
        # A block whose language could not be determined (a centred "Art. 3", a number) belongs to every language's text.
        return [(b, flow(b.text), b.text) for b in blocks[start : end + 1] if b.language in (language, "und")], blocks

    def unread(self, language: str | None = None) -> list[tuple[str, int, str]]:
        """(anchor, page, language) of the passages of this stage that could not be read (blocks of role "not-text"),
        in one language (with those of no determined language) or in all: the stage is compared and counted without
        them. What could not be read in a page's margins is a header or footer and is no passage of the stage."""
        src = self.source()
        # values, not model instances: one query, whatever the number of blocks
        blocks = list(TextBlock.objects.filter(doc_text=src.document.text, role__in=(*TEXT_ROLES, NOT_TEXT), margin=False)
                      .order_by("order").values_list("anchor", "page", "role", "text", "language", named=True))
        anchors = [b.anchor for b in blocks]
        start, end = anchors.index(src.from_anchor), with_gaps(blocks, anchors.index(src.to_anchor))
        return [(b.anchor, b.page, b.language) for b in blocks[start : end + 1]
                if b.role == NOT_TEXT and (language is None or b.language in (language, "und"))]

    def paragraphs(self, language: str) -> list[tuple[str, str]]:
        """(anchor, text on one line) of this stage in one language."""
        return [(anchor, text) for anchor, text, _ in self.printed(language)]

    def languages(self) -> list[str]:
        src = self.source()
        blocks = list(src.document.text.blocks.filter(role__in=TEXT_ROLES))
        anchors = [b.anchor for b in blocks]
        start, end = anchors.index(src.from_anchor), anchors.index(src.to_anchor)
        found = {b.language for b in blocks[start : end + 1]}
        return [lang for lang in ("nl", "fr", "de") if lang in found]


class TextPart(models.Model):
    """Where the bill's text stands in a document that is no version of the whole bill: only some of its articles (one
    committee's share of a programme law), or a second bill the committee split off. Found by software, checked by nobody.
    Kept apart from TextStage so that no page compares or counts it as if the other articles had been removed."""

    KINDS = [("articles", "some articles of the bill"), ("split-off", "a bill the committee split off")]

    document = models.OneToOneField(Document, on_delete=models.CASCADE, related_name="text_part")
    kind = models.CharField(max_length=10, choices=KINDS)
    holds = models.CharField(max_length=200, help_text="What the cover says it holds: “articles 65 to 74”")
    label = models.TextField()
    from_anchor = models.CharField(max_length=20)
    to_anchor = models.CharField(max_length=20)
    finder_version = models.CharField(max_length=40)

    class Meta:
        ordering = ["document_id"]


# The counting rule of reader.changes; raise it when the meaning of a count changes.
# 0.2: a version that runs on into an annex is not counted; an opening "Artikel 12 van ..." is wording, not a heading.
# 0.3: a paragraph that differs only by a word broken at a line end is unchanged; what was set aside is counted.
# 0.4: the paragraphs are paired in one alignment of the whole text (diff-0.4).
# 0.5: moved paragraphs are counted apart; differences only in spaces or capitals are none (diff-0.5).
# 0.6: notes at the foot of a page are no paragraphs; a paragraph cut by a page is one (diff-0.6).
SUMMARY_VERSION = "summary-0.6"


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
    """How many paragraphs of a dossier's earliest version are unchanged, reworded, moved or removed in its latest version,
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
    moved = models.PositiveIntegerField(default=0, help_text="Stands elsewhere in the later version, at least 80% alike")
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
        """Paragraphs whose wording changed, that moved, or were removed or added; a paragraph that was only renumbered is not one."""
        return self.reworded - self.renumbered + self.moved + self.removed + self.added


# ---------------------------------------------------------------- discussion of the articles (work item 28)

DISCUSSION_ORIGIN = "software"  # every reading below is made by software and checked by no editor


class DiscussionReading(models.Model):
    """One reading of a stored text for the parts it prints and the passages printed under an article heading: of a
    main document (legislation.sections) or of a committee report (legislation.reports). It hangs on the stored text:
    when a document's text is stored again, the reading made of the old text goes with it."""

    KINDS = [("main", "main document of a bill"), ("report", "committee report")]

    doc_text = models.OneToOneField(DocumentText, on_delete=models.CASCADE, related_name="discussion")
    kind = models.CharField(max_length=8, choices=KINDS)
    origin = models.CharField(max_length=8, default=DISCUSSION_ORIGIN, help_text="Always software: nobody checked the reading")
    reader_version = models.CharField(max_length=80)
    reading = models.CharField(max_length=8, blank=True, default="", help_text="For a report: first | second, as its first page prints; empty when it prints neither")
    reading_printed = models.TextField(blank=True, default="", help_text="The words of the first page the reading was taken from")
    refused = models.TextField(blank=True, default="", help_text="Why nothing was read; the reading then has no passage")
    notes = models.JSONField(default=list, help_text="[{key, message, anchor}] about the document as a whole")
    read_at = models.DateTimeField()

    class Meta:
        ordering = ["doc_text_id"]

    def __str__(self) -> str:
        return f"discussion reading of {self.doc_text.document}"


class DocumentSection(models.Model):
    """A part of a document as its printed headings mark it: the commentary on the articles, the opinion of the
    Council of State, the article-by-article discussion of a report. `numbering` says whose article numbers the
    headings inside it follow; `basis_document` is set only when passages of this part may be shown beside a change
    of a version printed in that document."""

    NUMBERINGS = [("document", "the article numbers of the document named"), ("preliminary-draft", "the article numbers of the preliminary draft"),
                  ("uncertain", "not established"), ("", "the part is not read for passages")]

    reading = models.ForeignKey(DiscussionReading, on_delete=models.CASCADE, related_name="sections")
    order = models.PositiveIntegerField()
    kind = models.CharField(max_length=20)
    heading = models.TextField(help_text="As printed; a Dutch and a French heading joined by ' / '")
    anchor = models.CharField(max_length=20, help_text="Block of the heading")
    to_anchor = models.CharField(max_length=20)
    page = models.PositiveIntegerField()
    to_page = models.PositiveIntegerField()
    numbering = models.CharField(max_length=20, choices=NUMBERINGS, blank=True, default="")
    basis_document = models.ForeignKey(Document, null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    basis_note = models.TextField(blank=True, default="", help_text="What the numbering was taken from, or why it is not established")

    class Meta:
        ordering = ["reading_id", "order"]
        constraints = [models.UniqueConstraint(fields=["reading", "order"], name="uniq_section_order")]


class Passage(models.Model):
    """What a document prints under one article heading, in one language: from the heading to the line before the
    next heading. The tie to an article is the printed heading alone."""

    section = models.ForeignKey(DocumentSection, on_delete=models.CASCADE, related_name="passages")
    order = models.PositiveIntegerField(help_text="Within the reading")
    language = models.CharField(max_length=3)
    heading = models.TextField(help_text="The heading line as printed")
    articles = models.JSONField(help_text="The article numbers the heading names, as printed, in one spelling; a range of whole numbers is spelled out")
    ends_only = models.BooleanField(default=False, help_text="The heading prints a range between numbers that are not whole: only its two ends are listed")
    anchor = models.CharField(max_length=20, help_text="Block of the heading")
    line = models.PositiveIntegerField(default=0, help_text="Line of that block the heading stands on, from 0")
    to_anchor = models.CharField(max_length=20)
    to_line = models.PositiveIntegerField(null=True, blank=True, help_text="Lines of the last block that belong to the passage; empty: all")
    from_order = models.PositiveIntegerField(help_text="TextBlock.order of the heading's block")
    to_order = models.PositiveIntegerField()
    page = models.PositiveIntegerField()
    to_page = models.PositiveIntegerField()

    class Meta:
        ordering = ["section__reading_id", "order"]
        constraints = [models.UniqueConstraint(fields=["section", "order"], name="uniq_passage_order")]

    @property
    def ref(self) -> str:
        """How the passage is addressed within its document: the block of its heading and the line it stands on."""
        return f"{self.anchor}.{self.line}"


class VoteSentence(models.Model):
    """A sentence of a committee report that prints a vote of the committee, as printed. It is the whole record of
    that vote on this site: no result is derived from it for an article or an amendment."""

    section = models.ForeignKey(DocumentSection, on_delete=models.CASCADE, related_name="vote_sentences")
    passage = models.ForeignKey(Passage, null=True, blank=True, on_delete=models.CASCADE, related_name="vote_sentences")
    order = models.PositiveIntegerField(help_text="Within the reading")
    language = models.CharField(max_length=3)
    sentence = models.TextField(help_text="As printed, on one line")
    kind = models.CharField(max_length=10, help_text="What the sentence names first: article | amendment | text | unnamed")
    anchor = models.CharField(max_length=20)
    page = models.PositiveIntegerField()

    class Meta:
        ordering = ["section__reading_id", "order"]


class DiscussedCount(models.Model):
    """Of the paragraphs of a dossier's earliest version that are reworded, moved or removed in its latest: how many stand
    under an article number for which a passage is shown beside them. Derived by `read_discussion` from the same
    comparison the page shows, so that an overview need not compare hundreds of texts per request."""

    dossier = models.ForeignKey("sources.Dossier", on_delete=models.CASCADE, related_name="discussed_counts")
    language = models.CharField(max_length=3)
    from_stage = models.ForeignKey(TextStage, on_delete=models.CASCADE, related_name="+")
    to_stage = models.ForeignKey(TextStage, on_delete=models.CASCADE, related_name="+")
    changed = models.PositiveIntegerField(default=0, help_text="Paragraphs of the earliest version reworded, moved or removed")
    with_passage = models.PositiveIntegerField(default=0, help_text="Of those: with at least one passage shown beside them")
    not_counted = models.TextField(blank=True, default="")
    versions = models.CharField(max_length=200, help_text="Comparison engine and readers of the code that counted")
    computed_at = models.DateTimeField()

    class Meta:
        ordering = ["dossier_id", "language"]
        constraints = [models.UniqueConstraint(fields=["dossier", "language"], name="uniq_discussed_count")]
