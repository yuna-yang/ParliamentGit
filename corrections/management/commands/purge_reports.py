"""Erase what the report form promised not to keep. Meant to run once a day."""
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from corrections.models import ErrorReport


class Command(BaseCommand):
    help = "Erase reply addresses of old reports and delete old reports (periods: REPORT_CONTACT_DAYS, REPORT_KEEP_DAYS)."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Count what would be erased and change nothing")

    def handle(self, *args, dry_run=False, **options):
        now = timezone.now()
        contacts = ErrorReport.objects.filter(created_at__lt=now - timedelta(days=settings.REPORT_CONTACT_DAYS)).exclude(contact="")
        # The form states the period without conditions, so old reports go whatever their status. A public correction
        # that came from one keeps its entry (the link is emptied, "found through a reader's report" stays).
        old = ErrorReport.objects.filter(created_at__lt=now - timedelta(days=settings.REPORT_KEEP_DAYS))
        waiting = ErrorReport.objects.filter(created_at__lt=now - timedelta(days=settings.REPORT_CONTACT_DAYS), status="new").count()
        n_contacts, n_old = contacts.count(), old.count()
        if not dry_run:
            contacts.update(contact="")
            old.delete()
        verb = "Would erase" if dry_run else "Erased"
        self.stdout.write(f"{verb} {n_contacts} reply address(es) older than {settings.REPORT_CONTACT_DAYS} days "
                          f"and {n_old} report(s) older than {settings.REPORT_KEEP_DAYS} days.")
        if waiting:
            self.stderr.write(f"{waiting} report(s) older than {settings.REPORT_CONTACT_DAYS} days have not been settled: read them at the review desk "
                              f"before they are deleted at {settings.REPORT_KEEP_DAYS} days.")
