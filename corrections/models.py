"""What readers report and what the site corrected. Reports are private to editors; corrections are public."""
import re

from django.core.exceptions import ValidationError
from django.db import models

PAGE_MAX = 300
_LOCAL_PATH = re.compile(r"^/[A-Za-z0-9._~!$&'()*+,;=:@%/?#\[\]-]*$")


def clean_local_path(value: str) -> str:
    """A path on this site, or ValidationError. Refuses other sites ("//host", "https:..."), backslashes and spaces,
    so a stored page can be shown as a link without sending an editor or a reader elsewhere."""
    value = (value or "").strip()
    if not value:
        return ""
    if len(value) > PAGE_MAX or value.startswith("//") or not _LOCAL_PATH.match(value):
        raise ValidationError("Give the address of a page of this site, starting with “/”.")
    return value


class ErrorReport(models.Model):
    """A reader's message that something on a page is wrong. Never shown publicly."""

    STATUSES = [("new", "new"), ("accepted", "accepted: a correction follows"), ("declined", "declined: the page is right"), ("spam", "not a report")]

    page = models.CharField(max_length=PAGE_MAX, blank=True, default="", validators=[clean_local_path], help_text="Path of the page the report is about")
    message = models.TextField()
    contact = models.EmailField(blank=True, default="", help_text="Given by the reader for a reply; erased when the report is settled")
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=STATUSES, default="new")
    note = models.TextField(blank=True, default="", help_text="Editor's note; not public")

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            # The promise made on the form, held by the database: no write path can settle a report and keep the address.
            models.CheckConstraint(condition=models.Q(status="new") | models.Q(contact=""), name="report_contact_only_while_new"),
        ]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d} {self.page or '(no page)'}"

    def save(self, *args, **kwargs):
        if self.status != "new":
            self.contact = ""  # the address was given for a reply to this report and is not kept beyond it
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = {*kwargs["update_fields"], "contact"}
        super().save(*args, **kwargs)


class Correction(models.Model):
    """A public entry: what the site said, what it says now, and since when."""

    published_on = models.DateField()
    dossier = models.ForeignKey("sources.Dossier", null=True, blank=True, on_delete=models.SET_NULL, related_name="corrections")
    page = models.CharField(max_length=PAGE_MAX, blank=True, default="", validators=[clean_local_path], help_text="Path of the corrected page")
    was = models.TextField(help_text="What the site said")
    now = models.TextField(help_text="What it says now")
    language = models.CharField(max_length=2, blank=True, default="", choices=[("nl", "Dutch"), ("fr", "French"), ("de", "German")],
                                help_text="Language of the two quoted texts, if they are not English")
    cause = models.TextField(blank=True, default="", help_text="Why it was wrong, in a sentence (English)")
    report = models.ForeignKey(ErrorReport, null=True, blank=True, on_delete=models.SET_NULL, related_name="corrections",
                               help_text="The reader's report that led to it, if any (stays private)")
    found_by_reader = models.BooleanField(default=False, editable=False, help_text="Set once a report was linked; survives the report's erasure")

    class Meta:
        ordering = ["-published_on", "-id"]

    def __str__(self):
        return f"{self.published_on} {self.was[:60]}"

    def save(self, *args, **kwargs):
        if self.report_id and not self.found_by_reader:
            self.found_by_reader = True  # what the public log says must not change when the report is later erased
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = {*kwargs["update_fields"], "found_by_reader"}
        super().save(*args, **kwargs)
