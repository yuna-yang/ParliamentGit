from collections import Counter
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from legislation.models import DocumentText
from legislation.stagefinder import FINDER_VERSION, rebuild_detected
from sources.bulk import curated_reason, jsonl_logger
from sources.models import Dossier


class Command(BaseCommand):
    help = ("For dossiers read in bulk that hold texts: look in the stored texts for the bill's own text in each document and "
            "store what is found as detected versions. Makes no request; run it after a new finder version. Dossiers with a "
            "case file are left alone.")

    def add_arguments(self, parser):
        parser.add_argument("legislature", type=int, help="e.g. 56")

    def handle(self, *args, legislature, **options):
        if not 1 <= legislature <= 999:
            raise CommandError("legislature must be 1-999")
        log_path = Path(settings.BASE_DIR) / "var" / "bulk" / f"{legislature}K-versions-{timezone.now():%Y%m%dT%H%M%S}.jsonl"
        log = jsonl_logger(log_path)
        ids = (DocumentText.objects.filter(document__dossier__legislature=legislature, document__dossier__jurisdiction="BE",
                                           document__dossier__chamber="K").values_list("document__dossier", flat=True).distinct())
        dossiers = sorted(Dossier.objects.filter(pk__in=ids).prefetch_related("documents"), key=lambda d: int(d.number) if d.number.isdigit() else 0)
        examined = comparable = curated = 0
        reasons: Counter = Counter()
        for dossier in dossiers:
            if curated_reason(dossier.code, dossier):
                curated += 1
                continue
            with transaction.atomic():
                locked = Dossier.objects.select_for_update().filter(pk=dossier.pk).first()
                if locked is None or curated_reason(locked.code, locked):  # an editor's import landed meanwhile
                    curated += 1
                    continue
                made, problems = rebuild_detected(locked)
            examined += 1
            comparable += made >= 2
            for code, reason in problems:
                reasons[reason.split(" (")[0][:80]] += 1
            log({"code": dossier.code, "versions": made, "problems": [{"document": c, "reason": r} for c, r in problems]})
        self.stdout.write(f"{FINDER_VERSION}: {examined} dossiers examined, {comparable} with two or more versions; with a case file, skipped: {curated}")
        for reason, n in reasons.most_common():
            self.stdout.write(f"  {n} document(s): {reason}")
        self.stdout.write(f"log: {log_path}")
