"""Topic pages: only the Eurovoc main descriptor the dossier page prints, exactly as printed."""
from datetime import date

from django.test import TestCase
from django.urls import reverse

from legislation.models import TextStage
from reader.topics import MAIN_DESCRIPTOR, printed_descriptors

from . import search_builder as make
from .fiche_builder import fiche
from .test_import_and_reader import CaseDir, ImportBase

ANIMALS = "WELZIJN VAN DIEREN"


class TopicTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.k3 = make.dossier(3, "Wetsvoorstel over proefdieren", **{MAIN_DESCRIPTOR: ANIMALS, "Eurovoc descriptoren": "DIERPROEF | WELZIJN VAN DIEREN",
                                                                         "Vrije trefwoorden": "PROEFDIER"})
        cls.k12 = make.dossier(12, "Wetsontwerp over dierenwelzijn", kind="WETSONTWERP - KAMER", status=("AANGENOMEN KAMER", "AANGENOMEN SENAAT"),
                               **{MAIN_DESCRIPTOR: ANIMALS})
        cls.k5 = make.dossier(5, "Wetsvoorstel over belastingen", status=(), **{MAIN_DESCRIPTOR: "FISCALITEIT <b>&"})
        make.dossier(6, "Voorstel zonder descriptor")
        make.dossier(7, "Verslag zonder descriptor", kind="VERSLAG - KAMER")
        make.calendar(cls.k12, (date(2025, 3, 1), "1. COMMISSIE KAMER", "GEZONDHEID", "IN BESPREKING"),
                      (date(2025, 6, 2), "2. PLENAIRE VERGADERING KAMER", "", "AANGENOMEN"),
                      (date(2025, 6, 2), "2. PLENAIRE VERGADERING KAMER", "", "STEMMING OVER HET GEHEEL"),
                      (date(2025, 4, 1), "1. COMMISSIE KAMER", "GEZONDHEID", "AANGENOMEN"))
        doc = cls.k12.documents.get(number="001")
        for order, key in enumerate(("d001", "d004")):
            TextStage.objects.create(dossier=cls.k12, key=key, order=order, label=key, document=doc, origin="detected", finder_version="t")

    def test_list_holds_every_printed_main_descriptor_with_its_count_and_states_the_coverage(self):
        response = self.client.get("/topics/")
        self.assertEqual([(t["descriptor"], t["dossiers"]) for t in response.context["topics"]], [("FISCALITEIT <b>&", 1), (ANIMALS, 2)])
        self.assertContains(response, "3 of the 5 stored dossiers (60%) print a main descriptor; the other 2 are under no topic here")
        self.assertContains(response, '<a href="/topics/WELZIJN%20VAN%20DIEREN/" lang="nl">WELZIJN VAN DIEREN</a>', html=True)
        self.assertContains(response, '<a href="/topics/" aria-current="page">Topics</a>')

    def test_page_of_a_descriptor_lists_its_dossiers_newest_first_with_what_is_printed(self):
        response = self.client.get(reverse("topic", args=[ANIMALS]))
        rows = response.context["rows"]
        self.assertEqual([(r["dossier"].code, r["kind"], r["gloss"], r["status"], r["compared"]) for r in rows],
                         [("56K12", "WETSONTWERP - KAMER", "government bill", "AANGENOMEN KAMER + AANGENOMEN SENAAT", True),
                          ("56K3", "WETSVOORSTEL - KAMER", "member bill", "HANGEND KAMER", False)])
        last = rows[0]["last"]
        self.assertEqual((last.on, last.label), (date(2025, 6, 2), "STEMMING OVER HET GEHEEL"), "the latest date; of one day, the line printed lower")
        self.assertIsNone(rows[1]["last"])
        html = response.content.decode()
        self.assertIn("2 dossiers whose page prints", html)
        self.assertIn('<time datetime="2025-06-02">2 Jun 2025</time>', html)
        self.assertIn("2. PLENAIRE VERGADERING KAMER: STEMMING OVER HET GEHEEL", html)
        self.assertIn("no calendar line printed", html)
        self.assertIn('<a href="/d/56K12/compare/">yes', html)

    def test_dossier_without_a_printed_status_says_so(self):
        response = self.client.get(reverse("topic", args=["FISCALITEIT <b>&"]))
        self.assertContains(response, '<td lang="nl">not printed</td>', html=True)

    def test_labels_are_escaped_and_addressed_as_printed(self):
        self.assertEqual(reverse("topic", args=["FISCALITEIT <b>&"]), "/topics/FISCALITEIT%20%3Cb%3E&/")
        html = self.client.get("/topics/").content.decode()
        self.assertIn("FISCALITEIT &lt;b&gt;&amp;", html)
        self.assertNotIn("<b>&", html)
        page = self.client.get("/topics/FISCALITEIT%20%3Cb%3E&/")
        self.assertEqual(page.status_code, 200)
        self.assertNotIn("<b>&", page.content.decode())

    def test_label_with_a_slash_or_a_question_mark_has_a_page(self):
        make.dossier(40, "Vreemd etiket", **{MAIN_DESCRIPTOR: "LUCHT/WATER? 100%"})
        make.dossier(41, "Leeg etiket", **{MAIN_DESCRIPTOR: ""})
        response = self.client.get("/topics/")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("", [t["descriptor"] for t in response.context["topics"]])
        address = reverse("topic", args=["LUCHT/WATER? 100%"])
        self.assertContains(response, f'href="{address}"')
        self.assertContains(self.client.get(address), "56K40")

    def test_descriptor_no_dossier_prints_is_not_found(self):
        for label in ("ONBEKEND", "welzijn van dieren", "DIERPROEF", "x" * 300):
            with self.subTest(label=label[:20]):
                self.assertEqual(self.client.get(f"/topics/{label}/").status_code, 404)

    def test_nothing_is_merged_or_inferred(self):
        make.dossier(13, "Over dieren", **{MAIN_DESCRIPTOR: "WELZIJN VAN DIEREN "})  # as printed, were the page to print it so
        make.dossier(14, "Ook over dierenwelzijn, maar zonder descriptor", **{"Eurovoc descriptoren": ANIMALS})
        listed = {t["descriptor"]: t["dossiers"] for t in self.client.get("/topics/").context["topics"]}
        self.assertEqual((listed[ANIMALS], listed["WELZIJN VAN DIEREN "]), (2, 1))

    def test_dossier_overview_shows_the_printed_rows_and_links_the_main_descriptor(self):
        html = self.client.get("/d/56K3/").content.decode()
        self.assertIn('<a href="/topics/WELZIJN%20VAN%20DIEREN/">WELZIJN VAN DIEREN</a>', html)
        self.assertIn("DIERPROEF · WELZIJN VAN DIEREN", html)
        self.assertIn("PROEFDIER", html)
        self.assertNotIn("Subject as printed on the dossier page", self.client.get("/d/56K6/").content.decode())
        self.assertEqual(printed_descriptors(self.k3), {"main": ANIMALS, "rows": [("Eurovoc descriptors", ["DIERPROEF", ANIMALS]), ("Free keywords", ["PROEFDIER"])]})

    def test_pages_of_a_large_topic(self):
        for n in range(100, 160):
            make.dossier(n, f"Dossier {n}", **{MAIN_DESCRIPTOR: "OVERHEID"})
        first = self.client.get(reverse("topic", args=["OVERHEID"]))
        self.assertEqual((len(first.context["rows"]), first.context["count"]), (50, 60))
        self.assertContains(first, 'href="?page=2" rel="next"')
        self.assertEqual(len(self.client.get(reverse("topic", args=["OVERHEID"]), {"page": "2"}).context["rows"]), 10)


class PrintedPageTests(ImportBase):
    def test_descriptor_read_from_a_dossier_page_reaches_its_topic(self):
        """The page parser keeps the row as printed; the topic pages read that row and nothing else."""
        from sources.importer import import_case

        row = '<tr><td class="td1x"><b>Eurovoc-hoofddescriptor</b></td><td class="td0x">WELZIJN VAN DIEREN</td></tr>'
        case = CaseDir(fiche(extra_header=row))
        import_case(case.manifest(), offline=True)
        response = self.client.get("/topics/")
        self.assertEqual([(t["descriptor"], t["dossiers"]) for t in response.context["topics"]], [(ANIMALS, 1)])
        self.assertContains(self.client.get(reverse("topic", args=[ANIMALS])), "55K9999")
