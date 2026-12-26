from django.core.management.base import BaseCommand, CommandError

from people.names import METHOD_VERSION, ORIGIN_WORDS, STATUSES
from people.roster import PLACES, build_roster, match_names
from sources.models import Dossier

PLACE_WORDS = {"signature": "signature lines under amendments", "heading": "names in the headings of amendments", "ballot": "names printed under plenary votes (ballots)"}


class Command(BaseCommand):
    help = ("Make the roster of one legislature from the stored register lines and the stored author lines that carry a member "
            "key, then join every name the stored amendments and the stored votes print to a person of it. Makes no request. A name is matched only when "
            "exactly one person of the legislature fits; every other name is stored as not matched, with the reason. Everything is "
            "made again at every run, so run it after `read_register`, `import_amendments`, `import_votes` or a reading of dossier pages.")

    def add_arguments(self, parser):
        parser.add_argument("legislature", type=int, help="e.g. 56")

    def handle(self, *args, legislature, **options):
        if not 1 <= legislature <= 999:
            raise CommandError("legislature must be 1-999")
        if not Dossier.objects.filter(legislature=legislature).exists():  # a mistyped number must not look like a finished run
            raise CommandError(f"no dossier of legislature {legislature} is stored")
        roster = build_roster(legislature)
        self.stdout.write(f"Roster of legislature {legislature}: {roster.persons} person(s). {roster.both} have a member key of the dossier pages and a number of the "
                          f"register, joined by name ({roster.numbers_equal} where the two numbers are equal, {roster.numbers_differ} where they differ); "
                          f"{roster.key_only} a member key only; {roster.register_only} a number of the register only.")
        for line in roster.not_joined + roster.problems:
            self.stdout.write(f"  {line}")
        if roster.without_seat:
            self.stdout.write(f"  not on the roster, listed by the register in a group and not in the plenary assembly: "
                              + "; ".join(f"{name} ({label})" for name, label in roster.without_seat))
        if not roster.persons:
            raise CommandError("the roster is empty: no author line with a member key and no register line is stored for this legislature")
        report = match_names(legislature)
        self.stdout.write(f"Printed names ({METHOD_VERSION}; {ORIGIN_WORDS}): {report.distinct} distinct text(s) in {report.amendments} amendment(s) and {report.ballots} ballot(s); "
                          f"{report.removed} stored text(s) no longer printed were removed.")
        for place in PLACES:
            forms, uses = report.forms[place], report.uses[place]
            total_forms, total_uses = sum(forms.values()), sum(uses.values())
            self.stdout.write(f"  {PLACE_WORDS[place]}: {total_forms} distinct, printed {total_uses} time(s)")
            for status, words in STATUSES:
                share = f" ({uses[status] / total_uses:.1%})" if total_uses else ""
                self.stdout.write(f"    {status}: {forms[status]} distinct, {uses[status]} time(s){share} - {words}")
        self.stdout.write("  of the matched texts: " + ", ".join(f"{how} {count}" for how, count in sorted(report.how.items())))
        if roster.problems:
            raise CommandError(f"{len(roster.problems)} line(s) above need a person to look; the names were matched with the roster as it is")
