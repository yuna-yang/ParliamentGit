from django.core import checks
from django.core.management.base import BaseCommand
from django.db import DEFAULT_DB_ALIAS

from reader.readiness import ARCHIVE_SAMPLE

# What was looked at, and no more: the content of a few stored copies is compared, the existence of all.
READY = ("Ready: public mode is on, the migrations are applied, every stored copy has its file in the archive (the content of "
         f"the {ARCHIVE_SAMPLE} oldest and the {ARCHIVE_SAMPLE} newest was compared with its digest; restore.sh verify-archive reads "
         "every file), the search index and the paragraph counts are complete, and a refresh run completed in the last days.")
# The steps of a first deployment that this command does not ask about: the site works without it, and whether it ran
# is the owner's choice (where it did not, the dossier page says so of each version found by software). The same
# holds for the votes of a legislature (work item 25): without them the pages of sittings do not exist; and for the
# discussion of the articles (work item 28): without it no passage stands beside a change; and for the person lookup
# (work item 26): without it a printed name is shown as printed, joined to nobody.
NOT_LOOKED_AT = ("Not looked at: whether the extraction was cross-checked. That step is optional and makes no request; after the "
                 "data is loaded, and again when texts were added: docker compose run --rm import cross_check <legislature> "
                 "(docs/DEPLOYMENT.md, \"Bringing the data over\"). Nor whether the votes of the plenary were read. That step is optional "
                 "too and asks the Chamber's site, one request per 5 seconds; the plan of it, without a request: docker compose run "
                 "--rm import import_votes <legislature> --dry-run (docs/DEPLOYMENT.md, \"Reading the votes of the plenary\"). "
                 "Nor whether the discussion of the articles was read: read_discussion <legislature> asks nothing of the site, and "
                 "import_reports <legislature> asks the site for the committee reports, one request per 5 seconds; the plan of "
                 "it, without a request: docker compose run --rm import import_reports <legislature> --dry-run (docs/DEPLOYMENT.md, "
                 "\"Reading the committee reports\"). Nor whether the person lookup ran: read_register <legislature> asks the "
                 "Chamber's data service (data.dekamer.be), one request per 5 seconds, and match_names <legislature> asks nothing "
                 "(docs/DEPLOYMENT.md, \"The person lookup\").")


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
        self.stdout.write(NOT_LOOKED_AT)
