from django.core.management.base import BaseCommand, CommandError

from sources.checks import collect_mismatches

from ._case import resolve_manifest


class Command(BaseCommand):
    help = "Compare a stored case with the expectations in its manifest; non-zero exit on any mismatch."

    def add_arguments(self, parser):
        parser.add_argument("case", help="dossier code (55K3719) or path to a manifest .toml")

    def handle(self, *args, case, **options):
        manifest = resolve_manifest(case)
        problems = collect_mismatches(manifest)
        if problems:
            raise CommandError("check failed:\n - " + "\n - ".join(problems))
        self.stdout.write(f"{manifest.code}: all expectations met")
