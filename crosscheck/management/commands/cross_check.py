import re

from django.core.management.base import BaseCommand, CommandError

from crosscheck import sittings
from crosscheck.runner import CHECKS, run, totals
from sources.models import Dossier


def one_mark(row: dict) -> str:
    return f" (of which {row['on_one_mark']} with no second method for the last paragraph)" if row["on_one_mark"] else ""


def by_reason(row: dict) -> str:
    """The rows not comparable per reason class, as printed after their number: " (pointer 371, only-first-way 4)". A
    row stored without a class is counted as "no class"."""
    if not row["reasons"]:
        return ""
    return " (" + ", ".join(f"{reason['key'] or 'no class'} {reason['count']}" for reason in row["reasons"]) + ")"


class Command(BaseCommand):
    help = ("Answer each extraction step a second and a third way by program and store the answers side by side: where a "
            "version of the text starts and ends, the text read from each PDF, the number and date of each document, the dossier "
            "page against its own rules, the counts of changed paragraphs, the amendments on each sheet, the persons who put each sheet "
            "forward (after `match_names`); and for every plenary "
            "sitting read in bulk, the votes its report numbers and the counts of each vote. Makes no request: it "
            "reads stored rows and the stored copies of the PDFs and reports. A unit whose row was made from the same inputs by the same "
            "method and rules versions is not computed again, so a run can be stopped and started again. Prints per check the rows on which "
            "the methods agree, agree within the tolerance or disagree, the rows whose sources differ (the methods read each source alike and the "
            "Chamber's documents print two values), and the rows not comparable per reason class. Agreement of the methods is "
            "evidence, not proof, and no person has looked. Ends with an error when it could not run, a stored copy is missing, an outcome "
            "was refused or a unit failed (the other units are still computed); a disagreement is a result, not an error.")

    def add_arguments(self, parser):
        parser.add_argument("legislature", type=int, help="e.g. 56")
        names = sorted(CHECKS) + list(sittings.KINDS)
        parser.add_argument("--check", action="append", choices=names, metavar="NAME",
                            help=f"only this check (may be given more than once): {', '.join(names)}")
        parser.add_argument("--dossier", metavar="CODE", help="only this dossier, e.g. 56K1550; the checks of sittings are then left out")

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
        of_sittings = [kind for kind in sittings.KINDS if check is None or kind in check]
        if one is not None and check and set(check) <= set(sittings.KINDS):
            raise CommandError(f"{', '.join(check)}: a check of sittings takes no dossier")
        of_dossiers = [kind for kind in check if kind in CHECKS] if check else None
        report = run(legislature, kinds=of_dossiers, dossier=one, progress=progress) if of_dossiers is None or of_dossiers else None
        for kind in (of_dossiers or sorted(CHECKS)) if report else []:
            self.stdout.write(f"{kind}: {report.computed[kind]} computed, {report.current[kind]} already current, {report.removed[kind]} row(s) of "
                              f"vanished units removed, {report.seconds[kind]:.0f} s")
        self.stdout.write(f"stored for legislature {legislature} (all dossiers):")
        for row in totals(legislature):
            if row["one_source"]:  # rules on one source: never printed as agreement of methods
                self.stdout.write(f"  {row['kind']}: {row['total']} dossier page(s) against the rules (one source, no second method); no rule broken {row['holds']}, "
                                  f"a rule broken {row['broken']}, no rule could be tested {row['unanswered']}{by_reason(row)}")
                continue
            self.stdout.write(f"  {row['kind']}: {row['total']} compared; all methods agree {row['agree']}{one_mark(row)}, within tolerance {row['tolerance']}, "
                              f"disagree {row['disagree']}, not comparable {row['unanswered']}{by_reason(row)}; the sources differ: {row['conflict']}")
        failed = list(report.failed) if report else []
        if one is None and of_sittings:
            made = sittings.run(legislature, kinds=of_sittings, progress=progress)
            for kind in of_sittings:
                self.stdout.write(f"{kind}: {made.computed[kind]} computed, {made.current[kind]} already current, {made.removed[kind]} row(s) of "
                                  f"vanished units removed, {made.seconds[kind]:.0f} s")
            failed += made.failed
        self.stdout.write(f"stored for the plenary sittings of legislature {legislature} read in bulk:")
        for row in sittings.totals(legislature):
            self.stdout.write(f"  {row['kind']}: {row['total']} sitting(s) compared; all methods agree {row['agree']}, disagree {row['disagree']}, "
                              f"not comparable {row['unanswered']}{by_reason(row)}; the sources differ: {row['conflict']}")
        if failed:
            for kind, code, key, message in failed[:50]:
                self.stderr.write(f"  {kind} {code} {key}: {message}")
            raise CommandError(f"{len(failed)} unit(s) could not be computed; nothing was stored for them")
