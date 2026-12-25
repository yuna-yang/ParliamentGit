from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from releases.export import digest, export_dossier
from releases.models import Release
from sources.checks import collect_mismatches
from sources.management.commands._case import resolve_manifest
from sources.models import Dossier


class Command(BaseCommand):
    help = "Freeze the current state of a case as a numbered release. Refuses when the case check fails."

    def add_arguments(self, parser):
        parser.add_argument("case", help="dossier code (55K3719) or path to a manifest .toml")
        parser.add_argument("--note", required=True, help="what this release is, or what changed")
        parser.add_argument("--allow-open-review", action="store_true", help="publish although review items are open; the release lists them")

    def handle(self, *args, case, note, allow_open_review, **options):
        if not note.strip():
            raise CommandError("--note must say what this release is")
        manifest = resolve_manifest(case)
        problems = collect_mismatches(manifest)
        if problems:
            raise CommandError("not published, the case check failed:\n - " + "\n - ".join(problems))
        dossier = Dossier.objects.get(jurisdiction=manifest.jurisdiction, chamber=manifest.chamber, legislature=manifest.legislature, number=manifest.number)
        open_items = dossier.review_items.editorial().filter(status="open").count()  # as the export lists them
        if open_items and not allow_open_review:
            raise CommandError(f"not published: {open_items} review item(s) are open. Settle them at /review/ or pass --allow-open-review to publish them as open.")
        payload = export_dossier(dossier)
        sha = digest(payload)
        with transaction.atomic():
            previous = Release.objects.filter(dossier_code=dossier.code).first()
            if previous and previous.sha256 == sha:
                raise CommandError(f"not published: nothing changed since release {previous.number}")
            number = (Release.objects.aggregate(n=Max("number"))["n"] or 0) + 1
            Release.objects.create(number=number, dossier_code=dossier.code, created_at=timezone.now(), note=note.strip(),
                                   payload=payload, sha256=sha, open_review_items=open_items)
        self.stdout.write(f"{dossier.code}: release {number} published, digest {sha[:12]}, address /r/{number}/d/{dossier.code}/")
