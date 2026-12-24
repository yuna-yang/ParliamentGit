from django.db import models

from sources.models import Document, SourceSnapshot


class DocumentText(models.Model):
    """The text extracted from the PDF of one parliamentary document."""

    document = models.OneToOneField(Document, on_delete=models.CASCADE, related_name="text")
    snapshot = models.ForeignKey(SourceSnapshot, on_delete=models.PROTECT, related_name="+", help_text="The PDF")
    page_count = models.PositiveIntegerField()
    extractor_version = models.CharField(max_length=40)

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
