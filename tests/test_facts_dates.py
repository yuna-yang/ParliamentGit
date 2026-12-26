"""The date a document prints is a fact of its own (fix item FCT-1): the cover prints the document's own date, the
dossier page its filing date and its distribution date. A cover date from 21 days before filing up to the later of the
two page dates, but at most 90 days after filing unless the cover marks itself as a replacement, matches; outside it the sources differ, once the Dutch and the French cover agree and a plain text
search of the stored dossier page confirms the page's dates.

Every document is built here: nothing is fetched and no official PDF is used.
"""
from datetime import date
from unittest import mock

from django.test import SimpleTestCase

from crosscheck import facts, outcome
from crosscheck.models import AGREE, CONFLICT, DISAGREE
from crosscheck.outcome import CouldNotRun
from crosscheck.rules import facts as facts_rules
from legislation.models import DocumentText
from sources.models import Document

from .crosscheck_builder import adopted_text, government_bill, government_page
from .fiche_builder import fiche, sub_doc
from .test_crosscheck import Base

REPLACED = (("EN REMPLACEMENT DU DOCUMENT DISTRIBUÉ PRÉCÉDEMMENT", "TER VERVANGING VAN HET VROEGER RONDGEDEELDE STUK"),)


def page_with_dates(filed: str, distributed: str) -> bytes:
    """The dossier page of the tests, with other filing and distribution dates printed for document 004 only."""
    page = government_page(7)
    start = page.index(b"56K0007004.pdf")
    end = page.index(b"&nbsp;</td></tr>", start)  # the end of 004's rows
    part = page[start:end].replace(b"04/04/2025", filed.encode(), 1).replace(b"05/04/2025", distributed.encode(), 1)
    assert filed.encode() in part and distributed.encode() in part, "the builder's page no longer prints 004's dates"
    return page[:start] + part + page[end:]


class WindowTests(SimpleTestCase):
    filed, distributed = date(2025, 4, 4), date(2025, 4, 9)

    def relation(self, cover, filed=filed, distributed=distributed):
        return facts.cover_relation(cover, filed, distributed)

    def test_a_cover_on_either_page_date_or_between_them_matches(self):
        self.assertEqual(self.relation(date(2025, 4, 4)), "the filing date")
        self.assertEqual(self.relation(date(2025, 4, 9)), "the distribution date")
        self.assertEqual(self.relation(date(2025, 4, 6)), "a date between the filing date and the distribution date")

    def test_a_cover_up_to_21_days_before_filing_matches_and_no_more(self):
        self.assertEqual(facts.COVER_BEFORE_FILING, 21)
        self.assertEqual(self.relation(date(2025, 3, 17)), "18 days before the filing date")
        self.assertEqual(self.relation(date(2025, 3, 14)), "21 days before the filing date")
        self.assertEqual(self.relation(date(2025, 4, 3)), "1 day before the filing date")
        self.assertIsNone(self.relation(date(2025, 3, 13)))  # 22 days before
        self.assertIsNone(self.relation(date(2025, 4, 10)))  # after the distribution date

    def test_the_upper_edge_is_the_later_page_date(self):
        # A page that prints a distribution date before the filing date (seen on legislature 56): a cover equal to the
        # filing date still matches, and one after the filing date does not.
        self.assertEqual(self.relation(date(2025, 9, 18), date(2025, 9, 18), date(2025, 9, 11)), "the filing date")
        self.assertEqual(self.relation(date(2025, 9, 8), date(2025, 9, 18), date(2025, 9, 11)), "10 days before the filing date")
        self.assertIsNone(self.relation(date(2025, 9, 19), date(2025, 9, 18), date(2025, 9, 11)))
        # No distribution date printed: the window ends on the filing date.
        self.assertEqual(self.relation(date(2025, 4, 4), distributed=None), "the filing date")
        self.assertIsNone(self.relation(date(2025, 4, 5), distributed=None))

    def test_the_window_edges(self):
        self.assertEqual(facts.cover_window(self.filed, self.distributed), (date(2025, 3, 14), date(2025, 4, 9)))
        self.assertEqual(facts.cover_window(date(2025, 9, 18), date(2025, 9, 11)), (date(2025, 8, 28), date(2025, 9, 18)))
        self.assertEqual(facts.cover_window(self.filed, None), (date(2025, 3, 14), self.filed))
        # A distribution date years after filing (56K1446001: filed 2023-03-26, distributed 2026-03-26) does not stretch the
        # window: it ends at most COVER_AFTER_FILING days after filing, unless the cover marks itself as a replacement.
        self.assertEqual(facts.cover_window(date(2023, 3, 26), date(2026, 3, 26)), (date(2023, 3, 5), date(2023, 6, 24)))
        self.assertEqual(facts.cover_window(date(2023, 3, 26), date(2026, 3, 26), replacement=True), (date(2023, 3, 5), date(2026, 3, 26)))

    def test_a_cover_after_filing_matches_for_at_most_90_days(self):
        self.assertEqual(facts.COVER_AFTER_FILING, 90)
        filed = date(2026, 7, 16)
        self.assertEqual(self.relation(date(2026, 9, 18), filed, date(2026, 9, 18)), "the distribution date")  # 64 days (56K1591004)
        self.assertEqual(self.relation(date(2026, 10, 14), filed, date(2026, 10, 14)), "the distribution date")  # 90 days
        self.assertEqual(self.relation(date(2026, 10, 14), filed, date(2026, 11, 30)), "a date between the filing date and the distribution date")
        self.assertIsNone(self.relation(date(2026, 10, 15), filed, date(2026, 10, 15)))  # 91 days: the cover's date is not the page's
        self.assertIsNone(self.relation(date(2026, 3, 26), date(2023, 3, 26), date(2026, 3, 26)))  # 56K1446001
        # A replacement is compared with the latest date the page prints, however late.
        self.assertEqual(facts.cover_relation(date(2026, 10, 15), filed, date(2026, 10, 15), replacement=True), "the distribution date")


class CoverMarkerTests(SimpleTestCase):
    def test_a_replacement_is_read_as_a_whole_phrase_in_either_language(self):
        cover = facts.cover_facts(["DOC 56 0500/001"], ["21 november 2024", "TER VERVANGING VAN HET VROEGER RONDGEDEELDE", "STUK",
                                                        "EN REMPLACEMENT DU DOCUMENT DISTRIBUÉ", "PRÉCÉDEMMENT"])
        self.assertEqual(cover["replaces"], ["fr", "nl"])
        self.assertEqual(facts.cover_facts([], ["TER VERVANGING VAN HET VROEGER RONDGEDEELDE", "STUK/1"])["replaces"], ["nl"])
        # A title that speaks of a replacement is no marker.
        for body in (["tot vervanging van artikel 163quater"], ["Vervanging van een Nederlandstalig lid"], ["en vue du remplacement des paiements"]):
            with self.subTest(body=body):
                self.assertEqual(facts.cover_facts([], body)["replaces"], [])


class PageSearchTests(SimpleTestCase):
    def page(self, **kw) -> str:
        subdocs = [sub_doc("002", "AMENDEMENT", "04/04/2025", "05/04/2025", dossier="0007", leg="56"),
                   sub_doc("003", "VERSLAG", "10/04/2025", "", dossier="0007", leg="56")]
        return fiche(code="56K0007", dossier="0007", leg="56", subdocs=subdocs, **kw).decode("latin-1")

    def test_the_dates_of_the_documents_own_part_of_the_page(self):
        page = self.page()
        self.assertEqual(facts.page_dates(page, "56K0007001"), {"filed": date(2023, 11, 24), "distributed": date(2023, 11, 28)})
        self.assertEqual(facts.page_dates(page, "56K0007002"), {"filed": date(2025, 4, 4), "distributed": date(2025, 4, 5)})
        # No distribution date in its part: the dates printed further down (the calendar of a stage) are not taken.
        self.assertEqual(facts.page_dates(page, "56K0007003"), {"filed": date(2025, 4, 10), "distributed": None})

    def test_a_document_the_page_does_not_list_gives_no_answer(self):
        self.assertIsNone(facts.page_dates(self.page(), "56K0007009"))


class FactsDatesTests(Base):
    def facts_row(self, key):
        return self.row("document-facts", key)

    def test_a_cover_dated_on_the_day_of_distribution_agrees_and_says_so(self):
        self.load(**{"56K0007004": adopted_text(cover_date=("5 avril 2025", "5 april 2025"))})
        self.check("--check", "document-facts")
        row = self.facts_row("004")
        self.assertEqual(row.verdict, AGREE, row.summary)
        self.assertEqual(row.detail["cover_matches"], "the distribution date")
        self.assertEqual(row.methods[0]["answer"], {"number": "56K0007/004", "date": "2025-04-04", "distributed": "2025-04-05"})
        self.assertIn("the cover prints the document's own date, 2025-04-05: the distribution date", row.summary)
        self.assertNotIn("printed", row.detail)

    def test_18_days_before_filing_agrees_and_22_days_before_is_the_sources_differ(self):
        self.load(**{"56K0007001": government_bill(cover_date=("6 novembre 2023", "6 november 2023")),
                     "56K0007004": adopted_text(cover_date=("13 mars 2025", "13 maart 2025"))})
        self.check("--check", "document-facts")
        self.assertEqual((self.facts_row("001").verdict, self.facts_row("001").detail["cover_matches"]), (AGREE, "18 days before the filing date"))
        row = self.facts_row("004")
        self.assertEqual(row.verdict, CONFLICT, row.summary)
        self.assertEqual(row.measure, 1)
        self.assertEqual(row.detail["printed"], [
            {"source": "dossier page", "value": "filing date 2025-04-04, distribution date 2025-04-05",
             "place": "the row of document 004 on the dossier page of 56K0007 (its date and “Datum ronddeling”)",
             "read_by": ["dossier page parser", "text search of the stored page"]},
            {"source": "cover of the PDF", "value": "2025-03-13", "place": "page 1, the date under the name of the house, in Dutch and in French",
             "read_by": ["first page, Dutch", "first page, French"]}])
        self.assertEqual(row.detail["page_search"], {"version": "page-search-0.1", "filed": "2025-04-04", "distributed": "2025-04-05"})
        self.assertEqual(row.detail["window"], ["2025-03-14", "2025-04-05"])
        self.assertIn("22 days before the filing date", row.summary)
        self.assertIn("nothing is corrected", row.summary)

    def test_a_year_mistyped_on_the_page_is_the_sources_differ(self):
        self.load(**{"56K0007001": government_bill(cover_date=("24 novembre 2022", "24 november 2022"))})
        self.check("--check", "document-facts")
        row = self.facts_row("001")
        self.assertEqual(row.verdict, CONFLICT, row.summary)
        self.assertEqual([p["value"] for p in row.detail["printed"]], ["filing date 2023-11-24, distribution date 2023-11-28", "2022-11-24"])

    def test_a_cover_after_the_distribution_date_is_the_sources_differ(self):
        self.load(**{"56K0007004": adopted_text(cover_date=("7 avril 2025", "7 april 2025"))})
        self.check("--check", "document-facts")
        row = self.facts_row("004")
        self.assertEqual(row.verdict, CONFLICT, row.summary)
        self.assertIn("2 days after the distribution date", row.summary)

    def test_the_two_languages_of_the_cover_must_print_the_same_date(self):
        self.load(**{"56K0007004": adopted_text(cover_date=("13 mars 2025", "14 maart 2025")),
                     "56K0007001": government_bill(cover_date=("2 novembre 2023", ""))})
        self.check("--check", "document-facts")
        differ = self.facts_row("004")
        self.assertEqual(differ.verdict, DISAGREE, differ.summary)
        self.assertIn("first page, Dutch 2025-03-14, first page, French 2025-03-13", differ.summary)
        one = self.facts_row("001")  # outside the window, and the cover read in one language only: one reading
        self.assertEqual(one.verdict, DISAGREE, one.summary)
        self.assertIn("only in French", one.summary)

    def test_a_page_value_the_text_search_does_not_find_disagrees(self):
        self.load()
        Document.objects.filter(code_raw="56K0007004").update(filed_on=date(2025, 6, 9))
        self.check("--check", "document-facts")
        row = self.facts_row("004")
        self.assertEqual(row.verdict, DISAGREE, row.summary)
        self.assertIn("the text search of the stored dossier page finds filing date 2025-04-04, distribution date 2025-04-05", row.summary)
        self.assertEqual(row.detail["page_search"], {"version": "page-search-0.1", "filed": "2025-04-04", "distributed": "2025-04-05"})

    def test_a_filing_date_mistyped_years_before_a_cover_on_the_distribution_date_is_the_sources_differ(self):
        # 56K1446001: the page prints filing 26/03/2023 and distribution 26/03/2026, the cover 26 March 2026. A window
        # running up to the distribution date would make the mistyped filing date agree.
        self.load(fiche_page=page_with_dates("26/03/2023", "26/03/2026"), **{"56K0007004": adopted_text(cover_date=("26 mars 2026", "26 maart 2026"))})
        self.check("--check", "document-facts")
        row = self.facts_row("004")
        self.assertEqual(row.verdict, CONFLICT, row.summary)
        self.assertEqual([p["value"] for p in row.detail["printed"]], ["filing date 2023-03-26, distribution date 2026-03-26", "2026-03-26"])
        self.assertEqual(row.detail["window"], ["2023-03-05", "2023-06-24"])
        self.assertIn("1096 days after the filing date", row.summary)
        self.assertIn("at most 90 days after filing", row.summary)

    def test_the_mirror_a_filing_date_mistyped_after_the_distribution_date_is_the_sources_differ(self):
        # 56K1236001: the page prints filing 08/04/2026 after its own distribution 09/01/2026; the cover is 9 January.
        self.load(fiche_page=page_with_dates("08/04/2026", "09/01/2026"), **{"56K0007004": adopted_text(cover_date=("9 janvier 2026", "9 januari 2026"))})
        self.check("--check", "document-facts")
        row = self.facts_row("004")
        self.assertEqual(row.verdict, CONFLICT, row.summary)
        self.assertIn("89 days before the filing date", row.summary)

    def test_a_replacement_cover_is_compared_with_the_latest_page_date(self):
        self.load(**{"56K0007004": adopted_text(cover_lines=REPLACED)})
        self.check("--check", "document-facts")
        row = self.facts_row("004")  # dated on its filing date, as most replacements are
        self.assertEqual((row.verdict, row.detail["cover_matches"], row.detail["replacement"]), (AGREE, "the filing date", True), row.summary)
        self.assertIn("The cover says the document replaces the one distributed before.", row.summary)
        # Its cover matched the filing date: the summary does not claim it was compared with the distribution date.
        self.assertNotIn("compared with", row.summary)
        self.assertNotIn("2025-04-05.", row.summary.split("(")[-1])
        self.assertTrue(row.methods[1]["answer"]["replacement"])

    LATE_PAGE, LATE_COVER = ("04/04/2025", "15/07/2025"), ("15 juillet 2025", "15 juli 2025")  # distributed 102 days after filing

    def test_a_replacement_dated_more_than_90_days_after_filing_agrees(self):
        self.load(fiche_page=page_with_dates(*self.LATE_PAGE), **{"56K0007004": adopted_text(cover_date=self.LATE_COVER, cover_lines=REPLACED)})
        self.check("--check", "document-facts")
        row = self.facts_row("004")
        self.assertEqual((row.verdict, row.detail["cover_matches"]), (AGREE, "the distribution date"), row.summary)
        self.assertIn("a replacement may be dated up to the latest date the page prints, 2025-07-15, more than 90 days after filing", row.summary)

    def test_the_same_cover_without_the_replacement_mark_is_the_sources_differ(self):
        self.load(fiche_page=page_with_dates(*self.LATE_PAGE), **{"56K0007004": adopted_text(cover_date=self.LATE_COVER)})
        self.check("--check", "document-facts")
        row = self.facts_row("004")
        self.assertEqual(row.verdict, CONFLICT, row.summary)
        self.assertIn("102 days after the filing date", row.summary)
        self.assertNotIn("replacement", row.summary)

    def test_a_replacement_reissued_after_distribution_is_the_sources_differ(self):
        self.load(**{"56K0007004": adopted_text(cover_date=("7 avril 2025", "7 april 2025"), cover_lines=REPLACED)})
        self.check("--check", "document-facts")
        row = self.facts_row("004")
        self.assertEqual(row.verdict, CONFLICT, row.summary)
        self.assertIn("a replacement, compared with the latest date the page prints for it, 2025-04-05", row.summary)
        page = " ".join(self.client.get("/checks/56/?check=document-facts&verdict=conflict").content.decode().split())
        self.assertIn("number 56K0007/004, date 2025-04-04, distributed 2025-04-05", page)  # the dossier page's answer, both dates
        self.assertIn("date in French 2025-04-07; marked as replacing the document distributed before", page)
        self.assertIn("filing date 2025-04-04, distribution date 2025-04-05", page)  # the printed value of the page

    def test_a_missing_copy_of_the_dossier_page_stops_the_unit(self):
        self.load(**{"56K0007004": adopted_text(cover_date=("7 avril 2025", "7 april 2025"))})
        text = DocumentText.objects.select_related("document__dossier", "document__snapshot", "snapshot").get(document__code_raw="56K0007004")
        load = outcome.load_copy

        def missing_page(digest, what):
            if digest == text.document.snapshot.sha256:
                raise CouldNotRun(f"the stored copy of {what} cannot be read: missing")
            return load(digest, what)

        with mock.patch.object(outcome, "load_copy", side_effect=missing_page), self.assertRaisesMessage(CouldNotRun, "the dossier page of 56K0007"):
            facts_rules.verdict(text)

    def test_the_distribution_date_is_an_input_of_the_unit(self):
        self.load()
        self.check("--check", "document-facts")
        Document.objects.filter(code_raw="56K0007004").update(distributed_on=date(2025, 4, 8))
        self.assertIn("document-facts: 1 computed, 2 already current", self.check("--check", "document-facts"))
