"""Editors read reports and write corrections here. A report's text and page are the reader's and cannot be altered."""
from django.contrib import admin

from .models import Correction, ErrorReport


@admin.register(ErrorReport)
class ErrorReportAdmin(admin.ModelAdmin):
    list_display = ("created_at", "page", "status", "short")
    list_filter = ("status",)
    fields = ("created_at", "page", "message", "contact", "status", "note")
    readonly_fields = ("created_at", "page", "message", "contact")

    def has_add_permission(self, request):
        return False

    @admin.display(description="message")
    def short(self, obj):
        return obj.message[:80]


@admin.register(Correction)
class CorrectionAdmin(admin.ModelAdmin):
    list_display = ("published_on", "dossier", "page", "was")
    list_filter = ("dossier",)
    raw_id_fields = ("report",)
    readonly_fields = ("found_by_reader",)
