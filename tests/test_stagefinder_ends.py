"""Where a version starts and ends when the usual mark is misprinted or missing, and documents that hold a part of a bill."""
from unittest import mock

from django.test import SimpleTestCase

from legislation.models import TextPart, TextStage
from legislation.stagefinder import MAX_BLOCKS, NotFound, find_in_adopted, find_in_main, printed_behind, rebuild_detected
from sources.models import Dossier

from .pdf_builder import pdf
from .test_bulktexts import BulkTextBase
from .test_stagefinder import blocks, lines, site, span

FORMULA = [(5, "nl", "WETSONTWERP"), (5, "fr", "PROJET DE LOI"), (5, "nl", "FILIP, Koning der Belgen,"), (5, "fr", "PHILIPPE, Roi des Belges,")]
START = [(5, "nl", "HOOFDSTUK 1"), (5, "fr", "CHAPITRE 1er")]
LAST = [(6, "nl", "Deze wet treedt in werking op 1 januari 2026."), (6, "fr", "La présente loi entre en vigueur le 1er janvier 2026.")]
CLOSING = [(6, "nl", "Gegeven te Brussel, 18 januari 2026"), (6, "fr", "Donné à Bruxelles, le 18 janvier 2026"), (6, "nl", "FILIP")]


def bill(start=START, last=LAST, closing=CLOSING, formula=FORMULA, more=()):
    return blocks((1, "nl", "WETSONTWERP"), *formula, *start, *last, *closing, *more)


class GovernmentBillEndTests(SimpleTestCase):
    def found(self, bl, title=""):
        return span(find_in_main(bl, "WETSONTWERP - KAMER", title), bl)

    TEXT = [text for _, _, text in START + LAST]

    def test_a_closing_line_without_its_comma_is_outside_the_text(self):  # 56K1314001
        for line in ("Gegeven te Brussel 18 januari 2026,", "Gegeven te Brussel 18 januari 2026", "Gegeven te Brussel, 18 januari 206."):
            with self.subTest(line):
                self.assertEqual(self.found(bill(closing=[(6, "nl", line), *CLOSING[1:]])), self.TEXT)

    def test_an_article_that_gives_assent_without_a_comma_is_text(self):
        last = [(6, "nl", "Instemming wordt verleend."), (6, "fr", "Assentiment est donné à l’accord du 4 avril 2024 entre l’État et la Région.")]
        self.assertEqual(self.found(bill(last=last))[2:], [text for _, _, text in last])

    def test_the_promulgation_formula_is_outside_the_text(self):  # 56K1766001
        formula = [(6, "nl", "Kondigen deze wet af, bevelen dat zij met ’s Lands zegel zal worden bekleed."), (6, "fr", "Promulguons la présente loi, ordonnons qu’elle soit revêtue du sceau.")]
        self.assertEqual(self.found(bill(closing=[*formula, *CLOSING])), self.TEXT)

    def test_the_end_of_an_article_cut_by_a_page_is_no_closing_line(self):
        cut = [(5, "fr", "Assentiment est"), (6, "fr", "donné à l’accord de coopération du 4 avril 2024.")] + [(6, "nl", f"Zin {i} van dit artikel.") for i in range(9)]
        self.assertEqual(self.found(bill(last=cut))[-1], "Zin 8 van dit artikel.")

    def test_a_promulgation_formula_cut_by_a_page_is_outside_the_text(self):
        formula = [(6, "nl", "Kondigen deze wet af, bevelen dat zij met ’s Lands"), (6, "fr", "Promulguons la présente loi, ordonnons qu’elle soit"),
                   (7, "nl", "zegel zal worden bekleed."), (7, "fr", "revêtue du sceau de l’État.")]
        self.assertEqual(self.found(bill(closing=[*formula, *CLOSING])), self.TEXT)

    def test_a_misprinted_heading_beside_the_start_belongs_to_the_text(self):  # 56K0986001
        self.assertEqual(self.found(bill(start=[(5, "nl", "HOOFSTUK 1"), START[1]]))[:2], ["HOOFSTUK 1", "CHAPITRE 1er"])

    def test_words_before_the_start_that_are_no_heading_stay_out(self):
        for text in ("Hebben wij besloten en besluiten wij:", "BIJLAGE 12", "WIJ GROETEN"):
            with self.subTest(text):
                self.assertEqual(self.found(bill(start=[(5, "nl", text), *START[1:]]))[0], "CHAPITRE 1er")


class TwoBillsTests(SimpleTestCase):
    """56K1619001 and 56K1620001 are one file with two bills."""

    COVER = [(1, "nl", "WETSONTWERP (I)"), (1, "fr", "PROJET DE LOI (I)"), (1, "nl", "houdende diverse bepalingen inzake gezondheid (I)"),
             (1, "nl", "WETSONTWERP (II)"), (1, "fr", "PROJET DE LOI (II)"), (1, "nl", "tot wijziging van de wet van 14 juli 1994, voor wat betreft controle")]

    def both(self):
        rows = list(self.COVER)
        for number, page in (("I", 5), ("II", 9)):
            rows += [(page, "nl", f"WETSONTWERP ({number})"), (page, "fr", f"PROJET DE LOI ({number})"), (page, "nl", "FILIP, Koning der Belgen,"), (page, "nl", "Artikel 1"),
                     (page, "nl", f"Tekst van wet {number}."), (page, "nl", "Gegeven te Brussel, 17 juni 2026."), (page, "nl", "FILIP")]
        return blocks(*rows)

    def test_the_title_tells_which_bill_is_the_dossiers(self):
        bl = self.both()
        for title, number in (("Wetsontwerp houdende diverse bepalingen inzake gezondheid (I)", "I"), ("Wetsontwerp tot wijziging van de wet van 14 juli 1994, voor wat betreft controle.", "II")):
            with self.subTest(number):
                self.assertEqual(span(find_in_main(bl, "WETSONTWERP - KAMER", title), bl), ["Artikel 1", f"Tekst van wet {number}."])

    def test_a_table_of_contents_is_no_heading_of_a_bill(self):
        rows = [(b.page, b.language, b.text) for b in self.both()]
        rows[len(self.COVER):len(self.COVER)] = [(2, "nl", "WETSONTWERP (I)"), (2, "nl", "WETSONTWERP (II)")]
        bl = blocks(*rows)
        self.assertEqual(span(find_in_main(bl, "WETSONTWERP - KAMER", "Wetsontwerp tot wijziging van de wet van 14 juli 1994, voor wat betreft controle"), bl), ["Artikel 1", "Tekst van wet II."])

    def test_a_title_that_fits_neither_or_both_gives_no_version(self):
        for title, fits in (("Wetsontwerp over iets anders", "none"), ("", "none"), ("Wetsontwerp", "none"), ("van de", "none")):
            with self.subTest(title), self.assertRaisesMessage(NotFound, f"the document holds 2 bills, and the dossier's title fits {fits} of them"):
                find_in_main(self.both(), "WETSONTWERP - KAMER", title)


class AdoptedEndTests(SimpleTestCase):
    ARTICLE = [(3, "nl", "Artikel 1"), (3, "fr", "Article 1er"), (3, "nl", "Instemming wordt verleend."), (3, "fr", "Assentiment est donné.")]

    def found(self, *rows, behind=(set(), set())):
        bl = blocks((1, "nl", "Tekst aangenomen"), *rows)
        found = find_in_adopted(bl, 56, "288", "003", behind)
        return span(found, bl), found.part

    def test_an_agreement_printed_behind_the_text_is_left_out(self):  # 56K0288003
        for heading in ("SAMENWERKINGSAKKOORD\nACCORD DE COOPERATION", "ACCORD DE COOPÉRATION", "Accord de coopération du 13 février 2024\nentre l’État fédéral et la Région",
                        "Samenwerkingsakkoord van 13 februari\n2024 tussen de Federale Staat en het Gewest"):
            with self.subTest(heading):
                self.assertEqual(self.found(*self.ARTICLE, (4, "nl", heading), (4, "nl", "Artikel 1. Dit akkoord regelt iets."))[0], [t for _, _, t in self.ARTICLE])

    def test_an_agreements_name_as_the_title_of_a_chapter_is_text(self):
        chapter = [(4, "nl", "HOOFDSTUK 2"), (4, "fr", "CHAPITRE 2"), (4, "nl", "Samenwerkingsakkoord van 13 februari 2024 tussen de Federale Staat en het Gewest"),
                   (4, "fr", "Accord de coopération du 13 février 2024 entre l’État fédéral et la Région"), (4, "nl", "Art. 2"), (4, "nl", "Dit artikel regelt iets.")]
        self.assertEqual(self.found(*self.ARTICLE, *chapter)[0][-1], "Dit artikel regelt iets.")
        main = bill(last=[(5, "nl", "Artikel 1"), *((5, language, text) for _, language, text in chapter)])
        self.assertEqual(span(find_in_main(main, "WETSONTWERP - KAMER"), main)[-1], "Dit artikel regelt iets.")

    def test_a_sentence_about_an_agreement_is_text(self):
        for sentence in ("Samenwerkingsakkoord van 13 februari 2024 wordt goedgekeurd.", "samenwerkingsakkoord waarin de wet voorziet."):
            with self.subTest(sentence):
                self.assertEqual(self.found(*self.ARTICLE, (4, "nl", sentence))[0][-1], sentence)

    TABLE = "Samenvatting geconsolideerde balans en resultatenrekening boekjaar 2024"

    def test_tables_the_bill_prints_behind_the_kings_line_are_left_out(self):  # 56K1038003
        main = bill(more=[(7, "nl", self.TABLE)])
        behind = printed_behind(main, find_in_main(main, "WETSONTWERP - KAMER"))
        text = [*self.ARTICLE, *((4, language, words) for _, language, words in LAST)]
        self.assertEqual(self.found(*text, (4, "nl", self.TABLE), (4, "und", "1 2 3"), behind=behind)[0], [t for _, _, t in text])
        # behind another paragraph than the bill's last one the same words are text, and so is an article added at the end
        self.assertEqual(len(self.found(*self.ARTICLE, (4, "nl", self.TABLE), behind=behind)[0]), 5)
        self.assertEqual(len(self.found(*text, (4, "nl", "Art. 3"), (4, "nl", "Een nieuw artikel van de commissie."), behind=behind)[0]), 8)

    def test_the_last_paragraph_printed_again_behind_the_kings_line_stays(self):
        main = bill(more=[(7, language, text) for _, language, text in LAST])
        behind = printed_behind(main, find_in_main(main, "WETSONTWERP - KAMER"))
        text = [*self.ARTICLE, *((4, language, words) for _, language, words in LAST)]
        self.assertEqual(self.found(*text, behind=behind)[0], [t for _, _, t in text])

    def test_an_agreement_behind_a_short_heading_is_left_out(self):
        treaty = [(7, "nl", "VERDRAG"), (7, "fr", "CONVENTION"), (7, "nl", "De verdragsluitende staten zijn het volgende overeengekomen.")]
        main = bill(more=treaty)
        behind = printed_behind(main, find_in_main(main, "WETSONTWERP - KAMER"))
        text = [*self.ARTICLE, *((4, language, words) for _, language, words in LAST)]
        self.assertEqual(self.found(*text, *treaty, behind=behind)[0], [t for _, _, t in text])
        self.assertEqual(self.found(*text, treaty[0], (7, "nl", "Een zin die nergens anders gedrukt staat."), behind=behind)[0][-2], "VERDRAG")

    def test_every_range_of_the_cover_is_named(self):  # 56K1378010
        for printed, held in (("(art. 71 tot 74 en 130 tot 133)", "articles 71 to 74 and 130 to 133"), ("(Art. 5, 7 à 9 et 12)", None), ("(art. 1 tot 3, 7 tot 9 en 12)", "articles 1 to 3, 7 to 9 and 12")):
            with self.subTest(printed):
                self.assertEqual(self.found((1, "nl", printed), *self.ARTICLE)[1], held or "")

    def test_a_document_with_some_articles_keeps_its_bounds_and_says_which(self):
        cover = [(1, "nl", "Artikelen aangenomen in eerste lezing"), (1, "nl", "(Art. 65 tot 74)")]
        for heading in ("TITEL 3", "HOOFDSTUK 12", "Art. 65"):
            with self.subTest(heading):
                self.assertEqual(self.found(*cover, (3, "nl", heading), (3, "nl", "Iets.")), ([heading, "Iets."], "articles 65 to 74"))

    def test_only_a_long_text_of_tables_is_refused(self):
        def long(every):
            return [(3, "nl", "Artikel 1"), *((3, "und" if i % every == 0 else "nl", f"Zin {i}.") for i in range(1, MAX_BLOCKS + 5))]

        self.assertEqual(len(self.found(*long(100))[0]), MAX_BLOCKS + 5)
        with self.assertRaisesMessage(NotFound, "too long to compare"):
            self.found(*long(5))


class StoredPartTests(BulkTextBase):
    def stored(self, **bodies):
        s = site(**bodies)
        self.read_pages(s)
        self.texts(s)
        return Dossier.objects.get()

    def test_a_part_is_kept_apart_from_the_versions(self):
        part = pdf([lines(("Articles adoptés", "Artikelen aangenomen"), ("(Art. 2 à 3)", "(Art. 2 tot 3)")),
                    lines(("TITRE 2", "TITEL 2"), ("Art. 2", "Art. 2"), ("La loi entre en vigueur.", "De wet treedt in werking op 1 maart.")),
                    lines(("Le ministre établit la liste chaque année.", "Deze lijst wordt elk jaar door de minister gemaakt en is openbaar.")),
                    lines(("Le Roi fixe les règles de la procédure.", "Deze wet regelt een aangelegenheid van de procedure."))])
        dossier = self.stored(**{"56K0007004": part})
        held = TextPart.objects.get()
        self.assertEqual((held.document.number, held.kind, held.holds), ("004", "articles", "articles 2 to 3"))
        self.assertEqual([st.key for st in TextStage.objects.all()], ["d001"])  # 005 says its text is that of 004, which is no version
        self.assertIn(("56K0007004", "holds only articles 2 to 3 of the bill"), rebuild_detected(dossier)[1])
        self.assertEqual(TextPart.objects.count(), 1)  # stored again, not twice
        self.assertContains(self.client.get("/d/56K7/"), "Its cover says it holds only articles 2 to 3 of the bill, so it is not compared with the other versions")

    def test_a_second_split_off_bill_keeps_its_bounds(self):
        def split(second):
            return pdf([lines(("Proposition de loi scindée par la commission", "Door de commissie gesplitst wetsvoorstel"), ("Texte adopté", "Tekst aangenomen")),
                        lines(("Article 1er", "Artikel 1"), ("La loi règle une matière.", "Deze wet regelt een aangelegenheid."), ("Art. 2", "Art. 2"), ("La loi entre en vigueur.", second))])

        self.stored(**{"56K0007004": split("De wet treedt in werking op 1 maart."), "56K0007005": split("De wet treedt in werking op 1 april.")})
        self.assertEqual([(p.document.number, p.kind) for p in TextPart.objects.all()], [("005", "split-off")])
        self.assertEqual([st.key for st in TextStage.objects.order_by("order")], ["d001", "d004"])
        self.assertContains(self.client.get("/d/56K7/"), "Holds a bill the committee split off")

    def test_the_main_documents_title_and_tables_reach_the_finder(self):
        self.stored()
        with mock.patch("legislation.stagefinder.printed_behind", return_value=({"last"}, {"behind"})), \
                mock.patch("legislation.stagefinder.find_in_main", wraps=find_in_main) as main, mock.patch("legislation.stagefinder.find_in_adopted", wraps=find_in_adopted) as adopted:
            rebuild_detected(Dossier.objects.get())
        self.assertEqual(main.call_args.args[2], Dossier.objects.get().title)
        self.assertEqual({call.args[4] == ({"last"}, {"behind"}) for call in adopted.call_args_list}, {True})
