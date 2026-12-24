from django.core.management.base import BaseCommand, CommandError
from django.db import Error as DatabaseError

from sources.archive import ArchiveError
from sources.fetch import FetchError
from sources.importer import ImportErrorReport, import_case

from ._case import resolve_manifest


class Command(BaseCommand):
    help = "Import the sources listed in a case manifest. Use --offline to read local files instead of fetching."

    def add_arguments(self, parser):
        parser.add_argument("case", help="dossier code (55K3719) or path to a manifest .toml")
        parser.add_argument("--offline", action="store_true", help="read the manifest's local 'file' entries; no network")

    def handle(self, *args, case, offline, **options):
        manifest = resolve_manifest(case)
        try:
            result = import_case(manifest, offline=offline)
        except (ImportErrorReport, FetchError, ArchiveError) as exc:
            raise CommandError(str(exc)) from exc
        except DatabaseError as exc:
            raise CommandError(f"{manifest.code}: database refused the import, nothing was changed: {exc}") from exc
        self.stdout.write(
            f"{result.code}: {result.documents} documents; "
            f"snapshots created={result.snapshots_created} reused={result.snapshots_reused}"
        )
        for message in result.messages:
            self.stdout.write(f"note: {message}")
