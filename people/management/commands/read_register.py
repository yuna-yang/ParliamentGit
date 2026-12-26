from django.core.management.base import BaseCommand, CommandError

from people.roster import RosterError, read_register
from sources.fetch import FetchPolicy


class Command(BaseCommand):
    help = ("Ask the Chamber's data service (data.dekamer.be) for the bodies of one legislature: the plenary assembly and each "
            "political group, with the persons the service lists in them and the dates it prints. Makes requests: two lists and one "
            "per body (18 for legislature 56 on 26 December 2026), through the site's fetcher, one request per 5 seconds. Every answer "
            "is stored as a snapshot; the stored lines of the legislature are replaced only when every body was read. The service "
            "says of its data that they are test data, not necessarily complete or up to date. Reads names, numbers, dates and "
            "labels and nothing else about a person. Run `match_names` afterwards.")

    def add_arguments(self, parser):
        parser.add_argument("legislature", type=int, help="e.g. 56")
        parser.add_argument("--max-requests", type=int, default=30, help="the most requests this run may make (default 30)")

    def handle(self, *args, legislature, max_requests, **options):
        if not 1 <= legislature <= 999:
            raise CommandError("legislature must be 1-999")
        if max_requests < 1:
            raise CommandError("--max-requests must be at least 1")
        policy = FetchPolicy.from_settings()
        self.stdout.write(f"Reading the register of legislature {legislature}: at most {max_requests} requests, one per {policy.min_interval:g} s.")
        self.stdout.flush()
        try:
            report = read_register(legislature, policy=policy, max_requests=max_requests)
        except RosterError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(f"{report.requests} request(s); {report.snapshots_created} answer(s) stored, {report.snapshots_reused} the same as a stored one.")
        self.stdout.write(f"{len(report.bodies)} bodies: " + ", ".join(f"{label} {lines}" for label, lines in report.bodies))
        self.stdout.write(f"{report.seats} line(s) of seats and {report.groups} of group membership, about {report.persons} person(s).")
        for body, role_id, printed, reason in report.not_read:
            self.stdout.write(f"  not read: line {role_id} of {body} ({printed!r}): {reason}")
        for text in report.disclaimers:
            self.stdout.write(f"The service says: {text!r}" if text else "An answer carried no notice about the state of the data.")
        self.stdout.write(f"Now run: manage.py match_names {legislature}")
