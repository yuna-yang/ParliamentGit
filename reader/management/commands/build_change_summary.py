from collections import Counter
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from legislation.models import TextStage, code_versions
from reader.changes import summarise
from sources.bulk import jsonl_logger
from sources.models import Dossier


class Command(BaseCommand):
    help = ("For every dossier of a legislature that has two or more versions of its text: count, per language, the paragraphs "
            "of the earliest version that are unchanged, reworded, moved or removed in the latest and those added, and store the counts "
            "for the dossier pages and the overview. Makes no request. A row is written only when none is current, so run it "
            "after find_versions, import_texts or an upgrade; 'not counted' rows hold the reason instead of counts.")

    def add_arguments(self, parser):
        parser.add_argument("legislature", type=int, help="e.g. 56")

    def handle(self, *args, legislature, **options):
        if not 1 <= legislature <= 999:
            raise CommandError("legislature must be 1-999")
        if not Dossier.objects.filter(legislature=legislature).exists():  # a mistyped number must not look like a finished count
            raise CommandError(f"no dossier of legislature {legislature} is stored")
        ids = TextStage.objects.filter(dossier__legislature=legislature, order__gte=1).values_list("dossier", flat=True).distinct()
        dossiers = sorted(Dossier.objects.filter(pk__in=ids), key=lambda d: int(d.number) if d.number.isdigit() else 0)
        log_path = Path(settings.BASE_DIR) / "var" / "bulk" / f"{legislature}K-changes-{timezone.now():%Y%m%dT%H%M%S}.jsonl"
        log = jsonl_logger(log_path)
        tally: Counter = Counter()
        reasons = []
        for dossier in dossiers:
            with transaction.atomic():
                # The lock puts this count and a step that stores the dossier's versions again one after the other.
                locked = Dossier.objects.select_for_update().filter(pk=dossier.pk).first()
                entries = summarise(locked) if locked is not None else []
            for entry in entries:
                tally["written" if entry["written"] else "current"] += 1
                if entry["not_counted"]:
                    tally["not counted"] += 1
                    reasons.append(f"{dossier.code} {entry['language']}: {entry['not_counted']}")
            log({"code": dossier.code, "rows": entries})
        self.stdout.write(f"{' '.join(code_versions().values())}: {len(dossiers)} dossier(s) with two or more versions: {tally['written']} row(s) written, "
                          f"{tally['current']} already current, {tally['not counted']} not counted")
        for reason in reasons:
            self.stdout.write(f"  {reason}")
        self.stdout.write(f"log: {log_path}")
