from django.db import models

from .fiche import UNLABELLED_SUBMISSION


class ImmutableError(ValueError):
    """Raised when code tries to change or delete stored evidence."""


class ImmutableQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ImmutableError("SourceSnapshot rows are immutable evidence; update() is not allowed.")

    def delete(self):
        raise ImmutableError("SourceSnapshot rows are immutable evidence; delete() is not allowed.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ImmutableError("SourceSnapshot rows are immutable evidence; bulk_update() is not allowed.")


class SourceSnapshot(models.Model):
    """Immutable record of the exact bytes obtained for a source. Never updated, never deleted by the application."""

    KINDS = [("dossier-fiche", "dossier page"), ("pdf", "PDF document"), ("plenary-report", "plenary report")]

    url = models.URLField(max_length=500, help_text="Official URL of the source as named in the manifest")
    final_url = models.URLField(max_length=500, blank=True, default="", help_text="URL after redirects (live only)")
    kind = models.CharField(max_length=20, choices=KINDS)
    sha256 = models.CharField(max_length=64, help_text="Digest of the raw bytes as received")
    content_sha256 = models.CharField(
        max_length=64, help_text="Digest after removing per-request noise (see sources.archive.normalise)"
    )
    retrieved_at = models.DateTimeField(help_text="When the bytes left the official site (manifest value for offline files)")
    content_type = models.CharField(max_length=100, blank=True, default="")
    encoding = models.CharField(max_length=40, blank=True, default="")
    byte_length = models.PositiveIntegerField()
    origin = models.CharField(max_length=10, choices=[("live", "fetched by this application"), ("offline", "copy supplied by an editor")])
    rights_note = models.TextField(blank=True, default="")

    objects = ImmutableQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["url", "sha256"], name="uniq_snapshot_url_digest")]
        ordering = ["retrieved_at", "id"]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ImmutableError("SourceSnapshot is immutable; create a new snapshot instead of updating one.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableError("SourceSnapshot is immutable evidence and cannot be deleted by the application.")

    def __str__(self) -> str:
        return f"{self.url} @ {self.sha256[:12]}"


class ImportRun(models.Model):
    """One execution of import_case: when the sources were read and which parser versions produced the records."""

    case_code = models.CharField(max_length=20)
    started_at = models.DateTimeField()
    origin = models.CharField(max_length=10)
    parser_versions = models.JSONField(default=dict)

    class Meta:
        ordering = ["started_at", "id"]


class Dossier(models.Model):
    """One parliamentary dossier (e.g. Belgian Chamber legislature 55, dossier 3719 = 55K3719)."""

    jurisdiction = models.CharField(max_length=8, help_text="ISO country code, e.g. BE")
    chamber = models.CharField(max_length=8, help_text="K = Chamber of Representatives")
    legislature = models.PositiveSmallIntegerField()
    number = models.CharField(max_length=8, help_text="Dossier number as a string, e.g. 3719")
    title = models.TextField()
    # Milestone dates exactly as the dossier page lists them. They are different facts; never merge them.
    submitted_on = models.DateField(null=True, blank=True)
    chamber_vote_on = models.DateField(null=True, blank=True)
    senate_vote_on = models.DateField(null=True, blank=True)
    law_dated_on = models.DateField(null=True, blank=True)
    gazette_published_on = models.DateField(null=True, blank=True)
    gazette_number = models.TextField(blank=True, default="")
    status_labels = models.JSONField(default=list, help_text="Status lines as printed")
    extra = models.JSONField(default=dict, help_text="Other labelled rows, kept as printed")
    latest_snapshot = models.ForeignKey(SourceSnapshot, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    last_run = models.ForeignKey(ImportRun, null=True, blank=True, on_delete=models.PROTECT, related_name="+")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["jurisdiction", "chamber", "legislature", "number"], name="uniq_dossier_identity")
        ]

    @property
    def code(self) -> str:
        """Public code such as 55K3719."""
        return f"{self.legislature}{self.chamber}{self.number}"

    @property
    def submission_label_printed(self) -> bool | None:
        """False when the page prints the submission date in a row without a label: the parser reads that date as
        the submission date only because it equals the labelled filing date of the main document, and the overview,
        the timeline and the JSON say so beside the date. None when there is no submission date."""
        if self.submitted_on is None:
            return None
        return UNLABELLED_SUBMISSION not in self.extra

    def __str__(self) -> str:
        return self.code


class Document(models.Model):
    """A numbered parliamentary document of a dossier (e.g. 55K3719004 = an amendment sheet)."""

    dossier = models.ForeignKey(Dossier, on_delete=models.CASCADE, related_name="documents")
    code_raw = models.CharField(max_length=20, help_text="Full printed code, e.g. 55K3719004 or 55S0481001")
    body = models.CharField(max_length=1, help_text="K = Chamber document, S = Senate document listed on the page")
    number = models.CharField(max_length=8, help_text="Document number as printed, e.g. 004")
    is_main = models.BooleanField(default=False)
    type_label = models.TextField(blank=True, default="", help_text="Type label exactly as printed")
    filed_on = models.DateField(null=True, blank=True, help_text="Date printed next to the document (filing)")
    distributed_on = models.DateField(null=True, blank=True, help_text="Datum ronddeling")
    size_kb = models.PositiveIntegerField(null=True, blank=True)
    pdf_url = models.URLField(max_length=500, blank=True, default="")
    notes = models.JSONField(default=list, help_text="Extra printed lines, e.g. 'APRES RAPPORT / NA VERSLAG'")
    extra = models.JSONField(default=dict)
    snapshot = models.ForeignKey(SourceSnapshot, on_delete=models.PROTECT, related_name="documents", help_text="Dossier page that lists this document")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["dossier", "code_raw"], name="uniq_document_code")]
        ordering = ["filed_on", "body", "number"]

    def __str__(self) -> str:
        return self.code_raw


class DocumentAuthor(models.Model):
    """An author as listed on the dossier page. Strings are kept as printed; no person identity is resolved here."""

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="authors")
    position = models.PositiveSmallIntegerField()
    printed = models.TextField(help_text="The whole entry as printed")
    name_raw = models.TextField()
    party_raw = models.TextField(blank=True, default="")
    role_raw = models.TextField(blank=True, default="")
    member_key = models.CharField(max_length=20, blank=True, default="", db_index=True, help_text="Chamber member key from the profile link, if any")

    @property
    def member_page_key(self) -> str:
        """The key when it has the form member pages accept; rows stored by an older parser may hold anything."""
        import re

        return self.member_key if re.fullmatch(r"[0-9A-Za-z_]{1,20}", self.member_key, re.ASCII) else ""

    class Meta:
        ordering = ["document_id", "position"]
        constraints = [models.UniqueConstraint(fields=["document", "position"], name="uniq_author_position")]


class StageEvent(models.Model):
    """A dated line of the procedure calendar on the dossier page (e.g. committee, 20/03/2024, AANGENOMEN)."""

    dossier = models.ForeignKey(Dossier, on_delete=models.CASCADE, related_name="stage_events")
    position = models.PositiveSmallIntegerField()
    stage_no = models.CharField(max_length=4)
    stage_label = models.TextField()
    organ = models.TextField(blank=True, default="")
    on = models.DateField()
    label = models.TextField()
    snapshot = models.ForeignKey(SourceSnapshot, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["dossier_id", "position"]
        constraints = [models.UniqueConstraint(fields=["dossier", "position"], name="uniq_stage_event_position")]


class ReviewItem(models.Model):
    """Something the software could not settle and an editor must look at. Never deleted by an import."""

    STATUS = [("open", "open"), ("resolved", "resolved by an editor"), ("dismissed", "dismissed by an editor"),
              ("gone", "no longer raised by the import")]

    dossier = models.ForeignKey(Dossier, on_delete=models.CASCADE, related_name="review_items")
    kind = models.CharField(max_length=40)
    key = models.CharField(max_length=120, help_text="Stable identity of the issue within the dossier")
    message = models.TextField()
    detail = models.JSONField(default=dict)
    status = models.CharField(max_length=10, choices=STATUS, default="open")
    note = models.TextField(blank=True, default="", help_text="The editor's reasoning")
    first_seen = models.DateTimeField()
    last_seen = models.DateTimeField()
    last_run = models.ForeignKey(ImportRun, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["dossier_id", "status", "kind", "key"]
        constraints = [models.UniqueConstraint(fields=["dossier", "kind", "key"], name="uniq_review_item")]

    def __str__(self) -> str:
        return f"{self.dossier} {self.kind} {self.key}"
