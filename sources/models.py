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

    KINDS = [("dossier-fiche", "dossier page"), ("pdf", "PDF document"), ("plenary-report", "plenary report"),
             ("plenary-list", "list of plenary sittings")]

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
    page_checked_at = models.DateTimeField(null=True, blank=True, help_text=(
        "When the scheduled refresh last compared the dossier page with the official site, changed or not"))
    page_failed_at = models.DateTimeField(null=True, blank=True, help_text=(
        "When the scheduled refresh last asked for the dossier page and could not compare it: the request failed or the "
        "page could not be read. With the time above it gives the dossier's place in the queue of the next runs"))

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


class ReviewItemQuerySet(models.QuerySet):
    def editorial(self):
        """The points an editor must read. Not the items the scheduled refresh opens for a step that failed: those
        say that a request or a reading went wrong, are an operator's to follow up, and are never published with a
        dossier or a release."""
        return self.exclude(kind__startswith="refresh-")


class ReviewItem(models.Model):
    """Something the software could not settle and an editor must look at. Never deleted by an import.

    Items of a kind that starts with "refresh-" are opened by the scheduled refresh for a step that failed (see
    sources.refresh). They have no import run, and no dossier when they concern a number that is not stored yet:
    the key is then the dossier code. They are listed on the review desk and left out of everything public
    (`editorial()`)."""

    STATUS = [("open", "open"), ("resolved", "resolved by an editor"), ("dismissed", "dismissed by an editor"),
              ("gone", "no longer raised by the import")]

    dossier = models.ForeignKey(Dossier, null=True, blank=True, on_delete=models.CASCADE, related_name="review_items")
    kind = models.CharField(max_length=40)
    key = models.CharField(max_length=120, help_text="Stable identity of the issue within the dossier")
    message = models.TextField()
    detail = models.JSONField(default=dict)
    status = models.CharField(max_length=10, choices=STATUS, default="open")
    note = models.TextField(blank=True, default="", help_text="The editor's reasoning")
    first_seen = models.DateTimeField()
    last_seen = models.DateTimeField()
    last_run = models.ForeignKey(ImportRun, null=True, blank=True, on_delete=models.PROTECT, related_name="+")

    objects = ReviewItemQuerySet.as_manager()

    class Meta:
        ordering = ["dossier_id", "status", "kind", "key"]
        constraints = [
            models.UniqueConstraint(fields=["dossier", "kind", "key"], name="uniq_review_item"),
            # Rows without a dossier are all different to the rule above (NULL equals nothing), so they get their own.
            models.UniqueConstraint(fields=["kind", "key"], condition=models.Q(dossier__isnull=True), name="uniq_review_item_without_dossier"),
        ]

    def __str__(self) -> str:
        return f"{self.dossier or '(no dossier)'} {self.kind} {self.key}"


class RefreshRun(models.Model):
    """One run of the scheduled refresh (sources.refresh). The row without an end is the lock: the database allows one."""

    legislature = models.PositiveSmallIntegerField()
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True, help_text="Empty while the run is going on, or when it was killed")
    alive_at = models.DateTimeField(help_text="Last sign of life: written after every dossier and document")
    slot = models.PositiveSmallIntegerField(default=1, editable=False, help_text="Always 1; carries the rule that one run is open at a time")
    max_requests = models.PositiveIntegerField(help_text="The most requests this run may make")
    requests = models.PositiveIntegerField(default=0, help_text="Requests made to the official site")
    counts = models.JSONField(default=dict, help_text="Outcomes per step")
    problems = models.JSONField(default=list, help_text="[{code, step, outcome, message}] for every step that failed")
    stopped = models.TextField(blank=True, default="", help_text="Why the run ended before going through everything; empty when it did")
    error = models.TextField(blank=True, default="", help_text="Empty when nothing failed")
    completed = models.BooleanField(default=False, help_text=(
        "Yes when the run went through its steps to their end, also when it stopped at its limit of requests or because "
        "the site was in trouble. No while it runs, and for a run that was interrupted, ended on an error or was closed by an operator"))

    class Meta:
        ordering = ["-started_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["slot"], condition=models.Q(ended_at__isnull=True), name="one_open_refresh_run")]

    def __str__(self) -> str:
        return f"refresh of legislature {self.legislature} started {self.started_at:%Y-%m-%d %H:%M}"


class ChangeEvent(models.Model):
    """One difference between a dossier's stored rows before and after a write made by the scheduled refresh.

    Nothing here is inferred: `before` and `after` are the stored values (as printed by the source, or as found by
    software for a version), and `snapshot` is the stored copy that shows the new state. Reading stored pages again
    with a newer parser, or finding versions again, creates no event: that is not a change at the source."""

    KINDS = [
        ("dossier-new", "new dossier"),
        ("document-listed", "new document listed"),
        ("status-changed", "status changed"),
        ("milestone-added", "milestone date added"),
        ("calendar-added", "calendar line added"),
        ("text-stored", "text stored"),
        ("version-found", "version found"),
        ("version-changed", "version changed"),
        ("other", "other change on the dossier page"),
    ]

    dossier = models.ForeignKey(Dossier, on_delete=models.CASCADE, related_name="change_events")
    kind = models.CharField(max_length=20, choices=KINDS)
    subject = models.CharField(max_length=200, blank=True, default="", help_text=(
        "What within the dossier: a document code, the name of a date field, a stage, the key of a version, the fields that differ"))
    before = models.JSONField(null=True, blank=True, help_text="The stored value before the write; empty when there was none")
    after = models.JSONField(null=True, blank=True, help_text="The stored value after the write; empty when it is gone")
    snapshot = models.ForeignKey(SourceSnapshot, on_delete=models.PROTECT, related_name="+", help_text="The stored copy that shows the new state")
    run = models.ForeignKey(RefreshRun, on_delete=models.PROTECT, related_name="events")
    detected_at = models.DateTimeField()

    class Meta:
        ordering = ["-detected_at", "-id"]
        indexes = [models.Index(fields=["-detected_at", "-id"], name="change_event_newest"),
                   models.Index(fields=["dossier", "-detected_at"], name="change_event_dossier"),
                   models.Index(fields=["kind", "-detected_at"], name="change_event_kind")]

    def __str__(self) -> str:
        return f"{self.dossier} {self.kind} {self.subject}".strip()
