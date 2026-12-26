from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from reader.changes import coverage
from reader.sittings import vote_figures
from sources.models import Dossier


class Command(BaseCommand):
    help = "Print, from the database, the coverage figures the overview page of a legislature shows. Makes no request and writes nothing."

    def add_arguments(self, parser):
        parser.add_argument("legislature", type=int, help="e.g. 56")

    def handle(self, *args, legislature, **options):
        if not 1 <= legislature <= 999:
            raise CommandError("legislature must be 1-999")
        if not Dossier.objects.filter(legislature=legislature).exists():
            raise CommandError(f"no dossier of legislature {legislature} is stored")
        self.stdout.write(f"Coverage of legislature {legislature}, counted from the database on {timezone.now():%Y-%m-%d %H:%M} UTC")
        for figure in coverage(legislature) + vote_figures(legislature):
            self.stdout.write(f"{figure['text']}: {figure['value']}")
