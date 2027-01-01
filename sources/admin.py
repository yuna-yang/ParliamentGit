"""The editor's review desk. Evidence and imported records are read-only here; only review items can be settled."""
from django.contrib import admin

from .models import ChangeEvent, Document, Dossier, ImportRun, RefreshRun, ReviewItem, SourceSnapshot

admin.site.site_header = "Belgian Law Diff · review desk"
admin.site.site_title = "Belgian Law Diff review desk"


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ReviewItem)
class ReviewItemAdmin(admin.ModelAdmin):
    list_display = ("dossier", "kind", "key", "status", "message", "last_seen")
    list_filter = ("status", "kind", "dossier")
    fields = ("dossier", "kind", "key", "message", "detail", "first_seen", "last_seen", "status", "note")
    readonly_fields = ("dossier", "kind", "key", "message", "detail", "first_seen", "last_seen")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def formfield_for_choice_field(self, db_field, request, **kwargs):
        if db_field.name == "status":  # 'gone' is set by the import only
            kwargs["choices"] = [c for c in ReviewItem.STATUS if c[0] != "gone"]
        return super().formfield_for_choice_field(db_field, request, **kwargs)

    def save_model(self, request, obj, form, change):
        if obj.status in ("resolved", "dismissed") and not obj.note.strip():
            from django.core.exceptions import ValidationError

            raise ValidationError("A note saying why is required to resolve or dismiss an item.")
        super().save_model(request, obj, form, change)


@admin.register(SourceSnapshot)
class SnapshotAdmin(ReadOnlyAdmin):
    list_display = ("url", "kind", "origin", "retrieved_at", "sha256")
    list_filter = ("kind", "origin")


@admin.register(Dossier)
class DossierAdmin(ReadOnlyAdmin):
    list_display = ("__str__", "title")


@admin.register(Document)
class DocumentAdmin(ReadOnlyAdmin):
    list_display = ("code_raw", "type_label", "filed_on")


@admin.register(ImportRun)
class ImportRunAdmin(ReadOnlyAdmin):
    list_display = ("case_code", "started_at", "origin", "parser_versions")


@admin.register(RefreshRun)
class RefreshRunAdmin(ReadOnlyAdmin):
    """Every run of the scheduled refresh. A row without an end is running, or was killed (see docs/DEPLOYMENT.md)."""

    list_display = ("started_at", "ended_at", "legislature", "requests", "completed", "outcome", "stopped")
    list_filter = ("legislature",)

    @admin.display(description="Outcome")
    def outcome(self, obj):
        if obj.ended_at is None:
            return f"no end recorded; last sign of life {obj.alive_at:%Y-%m-%d %H:%M}"
        return obj.error or "nothing failed"


@admin.register(ChangeEvent)
class ChangeEventAdmin(ReadOnlyAdmin):
    list_display = ("detected_at", "dossier", "kind", "subject", "run")
    list_filter = ("kind",)
    list_select_related = ("dossier", "run")
