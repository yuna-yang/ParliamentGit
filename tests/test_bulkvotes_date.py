"""Fix item VOT-5 (vote:P14): a report dated another day than the list of sittings gives is taken for the report of its
sitting when its own closing line prints the listed date; every other mismatch of dates is still refused. Sitting 78
of legislature 56 is listed on 2025-11-28; its report prints "Donderdag 27 november 2025" at the top (the sitting of 27
November, resumed at 08.08 on the 28th) and ends with "De vergadering wordt gesloten op vrijdag 28 november om 13.42
uur.". All reports here are built in the tests; no request leaves them."""
import importlib
from datetime import date

from django.apps import apps

from proceedings.models import ListedSitting, RollCall, Sitting
from proceedings.votereader import READER_VERSION
from sources.importer import import_case

from . import report_builder as rb
from .report_builder import nl
from .test_bulkvotes import DEFINITIVE, BulkVoteBase, VoteSite
from .test_votes import case
from .vote_fixtures import report56

ROW = (78, "vrijdag AM", "28 november 2025", DEFINITIVE)
NEXT_SITTING = "De vergadering wordt gesloten. Volgende vergadering vrijdag 28 november 2025 om 13.45 uur."
CLOSED_ON_THE_LISTED_DAY = "De vergadering wordt gesloten op vrijdag 28 november om 13.42 uur."


def resumed(*closing, date_line="Donderdag 27 november 2025"):
    """A report of sitting 78 shaped as the stored one: no vote, no annex, the given lines at its end."""
    body = (nl("De vergadering van donderdag 27 november 2025 wordt hervat om 08.08 uur en voorgezeten door de heer Test, voorzitter.")
            + nl("De voorzitter: Collega's, ik sluit dus formeel de vergadering van 27 november. Over enkele minuten start de vergadering van 28 november.")
            + "".join(nl(line) for line in closing))
    return report56(body, sitting=78, criv=False, with_annex=False, date_line=date_line, part="Voormiddag")


class ClosingLineTests(BulkVoteBase):
    def read(self, report, row=ROW):
        site = VoteSite([row], {78: report})
        out = self.run_votes(site)
        return out, ListedSitting.objects.get(number=78), Sitting.objects.get(number=78)

    def test_a_report_closed_on_the_listed_day_is_read_with_both_dates(self):
        report, listing, sitting = self.read(resumed(NEXT_SITTING, CLOSED_ON_THE_LISTED_DAY))
        self.assertEqual((report.counts["read"], report.counts["refused"], report.stored_refused, report.problems), (1, 0, [], []))
        self.assertEqual((listing.refused, listing.reader_version, listing.sitting_id), ("", READER_VERSION, sitting.pk))
        self.assertEqual((sitting.held_on, sitting.report_dated, sitting.part_printed), (date(2025, 11, 28), date(2025, 11, 27), "Voormiddag"))
        self.assertEqual(RollCall.objects.count(), 0, "the report numbers no vote")

    def test_a_closing_line_without_op_and_with_the_year_is_read(self):
        _, listing, sitting = self.read(resumed("De vergadering wordt gesloten vrijdag 28 november 2025 om 13.42 uur."))
        self.assertEqual((listing.refused, sitting.report_dated), ("", date(2025, 11, 27)))

    def test_a_report_of_the_listed_day_keeps_no_second_date(self):
        _, listing, sitting = self.read(resumed(CLOSED_ON_THE_LISTED_DAY, date_line="Vrijdag 28 november 2025"))
        self.assertEqual((listing.refused, sitting.held_on, sitting.report_dated), ("", date(2025, 11, 28), None))

    def test_a_closing_line_that_does_not_print_the_listed_date_is_refused(self):
        cases = {
            "another day": ("De vergadering wordt gesloten op zaterdag 29 november om 01.10 uur.", "zaterdag 29 november” (2025-11-29 in the year of its date line)"),
            "a weekday that is not the listed date's": ("De vergadering wordt gesloten op donderdag 28 november om 13.42 uur.",
                                                        "donderdag 28 november” (2025-11-28 in the year of its date line)"),
            "another year": ("De vergadering wordt gesloten op vrijdag 28 november 2026 om 13.42 uur.", "vrijdag 28 november 2026”"),
        }
        for case, (line, printed) in cases.items():
            with self.subTest(case):
                report, listing, sitting = self.read(resumed(line))
                self.assertEqual((report.counts["refused"], report.counts["read"]), (1, 0))
                self.assertEqual(listing.refused, "the report is dated 2025-11-27, the list gives 2025-11-28 for sitting 78; "
                                                  f"its closing line prints “{printed}, not the listed date")
                self.assertIsNone(sitting.report_dated)

    def test_a_yearless_closing_line_is_read_in_the_year_of_the_date_line(self):
        # 28 November 2014 was a Friday too: weekday, day and month alone would take a report dated eleven years before the list.
        _, listing, sitting = self.read(resumed(CLOSED_ON_THE_LISTED_DAY, date_line="Donderdag 27 november 2014"))
        self.assertEqual(listing.refused, "the report is dated 2014-11-27, the list gives 2025-11-28 for sitting 78; "
                                          "its closing line prints “vrijdag 28 november” (2014-11-28 in the year of its date line), not the listed date")
        self.assertIsNone(sitting.report_dated)

    def test_a_yearless_closing_line_before_the_date_line_is_read_in_the_next_year(self):
        row = (78, "donderdag AM", "1 januari 2026", DEFINITIVE)
        _, listing, sitting = self.read(resumed("De vergadering wordt gesloten op donderdag 1 januari om 01.10 uur.", date_line="Woensdag 31 december 2025"), row)
        self.assertEqual((listing.refused, sitting.held_on, sitting.report_dated), ("", date(2026, 1, 1), date(2025, 12, 31)))

    def test_a_closing_year_the_report_prints_is_taken_as_printed(self):
        # The report states that year itself: no bound on the length of a sitting is assumed.
        _, listing, sitting = self.read(resumed("De vergadering wordt gesloten vrijdag 28 november 2025 om 13.42 uur.", date_line="Donderdag 27 november 2014"))
        self.assertEqual((listing.refused, sitting.report_dated), ("", date(2014, 11, 27)))

    def test_closing_lines_that_print_one_date_with_and_without_the_year_are_read(self):
        _, listing, sitting = self.read(resumed(CLOSED_ON_THE_LISTED_DAY, "De vergadering wordt gesloten vrijdag 28 november 2025 om 13.42 uur."))
        self.assertEqual((listing.refused, sitting.report_dated), ("", date(2025, 11, 27)))

    def test_a_list_date_before_the_date_line_is_refused_whatever_the_closing_line_prints(self):
        cases = {
            "a closing line that prints the listed date": (resumed(CLOSED_ON_THE_LISTED_DAY, date_line="Zaterdag 29 november 2025"),
                                                           " (its closing line prints “vrijdag 28 november”)"),
            "no dated closing line": (resumed(date_line="Zaterdag 29 november 2025"), ""),
        }
        for case, (file, named) in cases.items():
            with self.subTest(case):
                _, listing, _ = self.read(file)
                self.assertEqual(listing.refused, "the report is dated 2025-11-29, the list gives 2025-11-28 for sitting 78; "
                                                  f"the list gives an earlier day than the report's date line{named}")

    def test_two_closing_lines_that_print_different_dates_are_refused(self):
        _, listing, _ = self.read(resumed("De vergadering wordt gesloten op donderdag 27 november om 23.59 uur.", CLOSED_ON_THE_LISTED_DAY))
        self.assertEqual(listing.refused, "the report is dated 2025-11-27, the list gives 2025-11-28 for sitting 78; "
                                          "its closing lines print different dates (“donderdag 27 november”, “vrijdag 28 november”)")

    def test_a_closing_date_that_is_no_date_is_refused(self):
        _, listing, _ = self.read(resumed("De vergadering wordt gesloten op vrijdag 31 november om 13.42 uur."))
        self.assertEqual(listing.refused, "the report is dated 2025-11-27, the list gives 2025-11-28 for sitting 78; "
                                          "its closing line prints “vrijdag 31 november”, which is not a date")

    def test_the_listed_date_printed_anywhere_else_does_not_take_the_file(self):
        cases = {
            "as the next sitting": resumed(NEXT_SITTING),
            "in a speech only": resumed(),
            "in a closing line that names no day": resumed("De vergadering wordt gesloten om 13.42 uur."),
            "in a closing line inside a longer paragraph": resumed("Ik zeg u dat De vergadering wordt gesloten op vrijdag 28 november om 13.42 uur."),
        }
        for case, file in cases.items():
            with self.subTest(case):
                report, listing, _ = self.read(file)
                self.assertEqual(report.counts["refused"], 1)
                self.assertEqual(listing.refused, "the report is dated 2025-11-27, the list gives 2025-11-28 for sitting 78; "
                                                  "no closing line of it prints a date")

    def test_the_sitting_page_shows_both_dates(self):
        self.read(resumed(CLOSED_ON_THE_LISTED_DAY))
        page = self.client.get("/sittings/56/78/").content.decode()
        self.assertIn('<time datetime="2025-11-28">28 November 2025</time>', page)
        self.assertIn('Date printed at the top of the report</dt><dd><time datetime="2025-11-27">27 November 2025</time>', page)
        self.assertIn("closing line prints the later day, the date the Chamber lists the sitting under", page)


class RereadAfterMigrationTests(BulkVoteBase):
    """Migration 0005 marks the listings refused for a mismatch of dates as read under an earlier rule, so that
    `import_votes --archive-only` reads their stored copy again under the new rule, with no request."""

    def test_a_file_refused_for_its_date_is_read_again_from_the_archive_and_other_refusals_wait(self):
        site = VoteSite([ROW, (79, "vrijdag PM", "28 november 2025", DEFINITIVE)],
                        {78: resumed(CLOSED_ON_THE_LISTED_DAY), 79: b"<html><body><p>Even geduld, de pagina wordt geladen</p></body></html>"})
        self.run_votes(site)
        # As the rule before this change stored it.
        ListedSitting.objects.filter(number=78).update(refused="the report is dated 2025-11-27, the list gives 2025-11-28 for sitting 78")
        migration = importlib.import_module("proceedings.migrations.0005_sitting_report_dated")
        migration.read_date_refusals_again(apps, None)
        self.assertEqual(dict(ListedSitting.objects.values_list("number", "reader_version")), {78: f"{READER_VERSION} (old date rule)", 79: READER_VERSION})
        site.requested.clear()
        report = self.run_votes(site, archive_only=True)
        self.assertEqual((site.requested, report.counts["read"], report.waiting), ([], 1, 1), "79 was refused for another reason: it waits for a request")
        self.assertEqual([n for n, _ in report.stored_refused], [79])
        self.assertEqual(Sitting.objects.get(number=78).report_dated, date(2025, 11, 27))


class CaseFileTakeoverTests(BulkVoteBase):
    """A case file that takes over a sitting read in bulk makes it an editor's sitting: its date is the date line of the
    report the case file reads, and no second date is kept from the bulk reading."""

    def taken_over(self, report):
        self.run_votes(VoteSite([(77, "donderdag Avond", "2 mei 2024", DEFINITIVE)], {77: rb.report()}, legislature=55), legislature=55)
        # As the bulk step stores a report dated the day before the list, its closing line printing the listed day.
        Sitting.objects.filter(number=77).update(held_on=date(2024, 5, 3), report_dated=date(2024, 5, 2))
        ListedSitting.objects.filter(number=77).update(held_on=date(2024, 5, 3))
        result = import_case(case(report=report).manifest(), offline=True)
        self.assertTrue(any("had been read in bulk: its" in m for m in result.messages), result.messages)
        return Sitting.objects.get(number=77)

    def test_the_same_copy_of_the_report(self):
        sitting = self.taken_over(None)
        self.assertEqual((sitting.held_on, sitting.report_dated), (date(2024, 5, 2), None))

    def test_a_republished_copy_of_the_report(self):
        sitting = self.taken_over(rb.report(tail="<!-- republished -->"))
        self.assertEqual((sitting.held_on, sitting.report_dated), (date(2024, 5, 2), None))
