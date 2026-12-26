import re

from django.core.management.base import BaseCommand, CommandError

from crosscheck.runner import CHECKS, run, totals
from sources.models import Dossier


class Command(BaseCommand):
    help = ("Answer each extraction step a second and a third way by program and store the answers side by side: where a "
            "version of the text starts and ends, the text read from each PDF, the number and date of each document, the dossier "
            "page against its own rules, the counts of changed paragraphs, the amendments on each sheet. Makes no request: it "
            "reads stored rows and the stored copies of the PDFs. A unit whose row was made from the same inputs by the same "
            "method versions is not computed again, so a run can be stopped and started again. Agreement of the methods is "
            "evidence, not proof, and no person has looked. Ends with an error when it could not run, a stored copy is missing or a "
            "unit failed (the other units are still computed); a disagreement is a result, not an error.")

    def add_arguments(self, parser):
        parser.add_argument("legislature", type=int, help="e.g. 56")
        parser.add_argument("--check", action="append", choices=sorted(CHECKS), metavar="NAME",
                            help=f"only this check (may be given more than once): {', '.join(sorted(CHECKS))}")
        parser.add_argument("--dossier", metavar="CODE", help="only this dossier, e.g. 56K1550")

    def handle(self, *args, legislature, check, dossier, **options):
        if not 1 <= legislature <= 999:
            raise CommandError("legislature must be 1-999")
        if not Dossier.objects.filter(legislature=legislature).exists():  # a mistyped number must not look like a finished run
            raise CommandError(f"no dossier of legislature {legislature} is stored")
        one = None
        if dossier is not None:
            match = re.fullmatch(r"(\d{1,3})([A-Z])(\d{1,5})", dossier, re.ASCII)
            if not match or int(match.group(1)) != legislature:
                raise CommandError(f"{dossier!r} is not the code of a dossier of legislature {legislature} (for example {legislature}K1550)")
            one = Dossier.objects.filter(legislature=legislature, chamber=match.group(2), number=match.group(3).lstrip("0") or "0").first()
            if one is None:
                raise CommandError(f"dossier {dossier} is not stored")

        def progress(kind: str, done: int) -> None:
            if done % 200 == 0:
                self.stdout.write(f"  {kind}: {done} gone through")
                self.stdout.flush()

        check = list(dict.fromkeys(check)) if check else None  # the option may be repeated; a check named twice runs and is printed once
        report = run(legislature, kinds=check, dossier=one, progress=progress)
        for kind in check or sorted(CHECKS):
            self.stdout.write(f"{kind}: {report.computed[kind]} computed, {report.current[kind]} already current, {report.removed[kind]} row(s) of "
                              f"vanished units removed, {report.seconds[kind]:.0f} s")
        self.stdout.write(f"stored for legislature {legislature} (all dossiers):")
        for row in totals(legislature):
            if row["one_source"]:  # rules on one source: never printed as agreement of methods
                self.stdout.write(f"  {row['kind']}: {row['total']} dossier page(s) against the rules (one source, no second method); no rule broken {row['holds']}, "
                                  f"a rule broken {row['broken']}, no rule could be tested {row['unanswered']}")
                continue
            self.stdout.write(f"  {row['kind']}: {row['total']} compared; all methods agree {row['agree']}, within tolerance {row['tolerance']}, "
                              f"disagree {row['disagree']}, not comparable {row['unanswered']}")
        if report.failed:
            for kind, code, key, message in report.failed[:50]:
                self.stderr.write(f"  {kind} {code} {key}: {message}")
            raise CommandError(f"{len(report.failed)} unit(s) could not be computed; nothing was stored for them")
