from django.db import models

from sources.models import ImmutableError, ImmutableQuerySet


class Release(models.Model):
    """A numbered, frozen copy of everything the application states about one dossier.

    A release is what can be cited: its address and its content never change. Corrections are a new release.
    """

    number = models.PositiveIntegerField(unique=True)
    dossier_code = models.CharField(max_length=20, db_index=True)
    created_at = models.DateTimeField()
    note = models.TextField(help_text="What this release is, or what changed since the previous one")
    payload = models.JSONField()
    sha256 = models.CharField(max_length=64, help_text="Digest of the canonical JSON of the payload")
    open_review_items = models.PositiveIntegerField(default=0, help_text="Unsettled points knowingly published")

    objects = ImmutableQuerySet.as_manager()

    class Meta:
        ordering = ["-number"]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ImmutableError("a release cannot be changed; publish a new one")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableError("a release cannot be deleted")

    def __str__(self) -> str:
        return f"release {self.number} ({self.dossier_code})"
