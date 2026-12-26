from django.core import checks
from django.core.management.base import BaseCommand
from django.db import DEFAULT_DB_ALIAS

from reader.readiness import ARCHIVE_SAMPLE

# What was looked at, and no more: the content of a few stored copies is compared, the existence of all.
READY = ("Ready: public mode is on, the migrations are applied, every stored copy has its file in the archive (the content of "
         f"the {ARCHIVE_SAMPLE} oldest and the {ARCHIVE_SAMPLE} newest was compared with its digest; restore.sh verify-archive reads "
         "every file), the search index and the paragraph counts are complete, and a refresh run completed in the last days.")


class Command(BaseCommand):
    help = ("Say whether this deployment is ready to be public: Django's deployment checks and the site's own "
            "(reader/readiness.py) against the database. Ends with an error and lists what is missing, each with the "
            "command that provides it; a warning of Django's own checks refuses too. Notes about the owner's open "
            "choices are printed and refuse nothing.")
    requires_system_checks = []  # the command is the check: run once, with the database, below

    def handle(self, *args, **options):
        # Raises SystemCheckError (exit status 1) when anything of level warning or above was found.
        self.check(include_deployment_checks=True, databases=[DEFAULT_DB_ALIAS], fail_level=checks.WARNING)
        self.stdout.write(self.style.SUCCESS(READY))
