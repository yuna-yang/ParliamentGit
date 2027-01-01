from dataclasses import dataclass
import json
from io import StringIO
from pathlib import Path
from unittest import mock

from django.core.management import call_command
from django.test import SimpleTestCase

from legislation.models import TextBlock, TextStage
from legislation.stagefinder import MAX_BLOCKS, NotFound, find_in_adopted, find_in_main, own_text, rebuild_detected
from sources.bulk import holds_editor_records
from sources.importer import import_case
from sources.models import Document, Dossier, ImportRun

from .pdf_builder import pdf, two_columns
from .test_bulktexts import BulkTextBase, Site, page
from .test_compare import case as compare_case


@dataclass
class B:
    anchor: str
    page: int
    language: str
    text: str


def blocks(*rows):
    """rows: (page, language, text); anchors are numbered in order."""
    return [B(f"b{i}", p, lang, text) for i, (p, lang, text) in enumerate(rows)]


def span(found, all_blocks):
    anchors = [b.anchor for b in all_blocks]
    return [b.text for b in all_blocks[anchors.index(found.from_anchor): anchors.index(found.to_anchor) + 1]]


TAG = '<span class="tag">text compared</span>'
COVER = [(1, "nl", "WETSVOORSTEL"), (1, "fr", "PROPOSITION DE LOI"), (1, "nl", "tot wijziging van iets")]


class MainDocumentTests(SimpleTestCase):
    def test_members_bill_runs_from_its_first_article_to_before_date_and_signatures(self):
        bl = blocks(*COVER, (2, "nl", "TOELICHTING"), (2, "nl", "Dit voorstel wijzigt artikel 1 van de wet."),
                    (3, "nl", "WETSVOORSTEL"), (3, "fr", "PROPOSITION DE LOI"),
                    (3, "nl", "Artikel 1"), (3, "fr", "Article 1er"), (3, "nl", "Deze wet regelt iets."), (3, "fr", "La loi règle."),
                    (3, "nl", "10 juli 2024"), (3, "fr", "10 juillet 2024"), (3, "und", "Ann Example (cd&v) Bea Sample (MR)"))
        self.assertEqual(span(find_in_main(bl, "WETSVOORSTEL - KAMER"), bl), ["Artikel 1", "Article 1er", "Deze wet regelt iets.", "La loi règle."])

    def test_division_heading_before_the_first_article_belongs_to_the_text(self):
        bl = blocks(*COVER, (4, "nl", "WETSVOORSTEL"), (4, "nl", "HOOFDSTUK 1"), (4, "nl", "Algemene bepaling"), (4, "nl", "Artikel 1"),
                    (4, "nl", "Deze wet regelt iets."))
        self.assertEqual(span(find_in_main(bl, "WETSVOORSTEL - KAMER"), bl)[0], "HOOFDSTUK 1")

    def test_heading_on_the_cover_alone_is_not_the_text(self):
        bl = blocks(*COVER, (2, "nl", "TOELICHTING"), (2, "nl", "Artikel 1"), (2, "nl", "Uitleg bij het artikel."))
        with self.assertRaisesMessage(NotFound, "after the first page"):
            find_in_main(bl, "WETSVOORSTEL - KAMER")

    def test_members_bill_without_an_article_after_its_heading_is_refused(self):
        bl = blocks(*COVER, (3, "nl", "WETSVOORSTEL"), (3, "nl", "Een inleidende zin."), (3, "nl", "Nog een zin."))
        with self.assertRaisesMessage(NotFound, "right after the heading"):
            find_in_main(bl, "WETSVOORSTEL - KAMER")

    def test_government_bill_skips_the_royal_formula_and_ends_before_gegeven_te(self):
        bl = blocks((1, "nl", "WETSONTWERP"), (9, "nl", "VOORONTWERP VAN WET"), (9, "nl", "Artikel 1"), (9, "nl", "Oude tekst."),
                    (12, "nl", "WETSONTWERP"), (12, "fr", "PROJET DE LOI"), (12, "nl", "FILIP,"), (12, "nl", "Koning der Belgen,"),
                    *[(12, "nl", f"formule {i}") for i in range(20)],
                    (13, "nl", "Artikel 1"), (13, "nl", "Deze wet regelt iets."), (13, "nl", "Art. 2"), (13, "nl", "Zij treedt in werking."),
                    (13, "nl", "Gegeven te Brussel, 6 oktober 2024"), (13, "nl", "FILIP"), (14, "nl", "BIJLAGE"), (14, "nl", "Artikel 1"))
        self.assertEqual(span(find_in_main(bl, "WETSONTWERP - KAMER"), bl), ["Artikel 1", "Deze wet regelt iets.", "Art. 2", "Zij treedt in werking."])

    def test_government_bill_whose_blocks_run_together(self):
        bl = blocks((5, "nl", "WETSONTWERP"), (5, "nl", "FILIP, Koning der Belgen, hebben Wij besloten: Artikel 1 Deze wet regelt iets."),
                    (5, "nl", "Art. 2 Het contingent is 27.500."), (5, "nl", "Art. 3 Deze wet treedt in werking. Gegeven te Brussel, 12 november 2024"))
        found = span(find_in_main(bl, "WETSONTWERP - KAMER"), bl)
        self.assertEqual((found[0][:6], found[-1][:6], len(found)), ("FILIP,", "Art. 3", 3))

    def test_government_bill_without_its_closing_line_is_refused(self):
        bl = blocks((5, "nl", "WETSONTWERP"), (5, "nl", "Artikel 1"), (5, "nl", "Deze wet regelt iets, gegeven te zijner tijd."))
        with self.assertRaisesMessage(NotFound, "Gegeven te"):
            find_in_main(bl, "WETSONTWERP - KAMER")

    def test_resolution_starts_at_the_address_and_drops_the_signature(self):
        bl = blocks((1, "nl", "VOORSTEL VAN RESOLUTIE"), (6, "nl", "VOORSTEL VAN RESOLUTIE"), (6, "fr", "PROPOSITION DE RÉSOLUTION"),
                    (6, "nl", "de Kamer van volksvertegenwoordigers,"), (6, "nl", "A. gelet op iets;"), (6, "nl", "1. vraagt iets."),
                    (6, "und", "Els Voorbeeld (cd&v)"))
        self.assertEqual(span(find_in_main(bl, "VOORSTEL VAN RESOLUTIE - KAMER"), bl), ["A. gelet op iets;", "1. vraagt iets."])

    def test_resolution_without_the_address_after_its_heading_is_refused(self):
        bl = blocks((1, "nl", "VOORSTEL VAN RESOLUTIE"), (6, "nl", "VOORSTEL VAN RESOLUTIE"), (6, "nl", "A. gelet op iets;"))
        with self.assertRaisesMessage(NotFound, "no address to the Chamber"):
            find_in_main(bl, "VOORSTEL VAN RESOLUTIE - KAMER")

    def test_notes_after_the_signatures_are_left_out(self):
        bl = blocks(*COVER, (3, "nl", "WETSVOORSTEL"), (3, "nl", "Artikel 1"), (3, "nl", "Deze wet regelt iets.6"),
                    (3, "nl", "10 juli 2024"), (3, "fr", "10 juillet 2024"), (3, "und", "Ann Example (cd&v) Bea Sample (MR)"),
                    (3, "und", "6"), (3, "nl", "Verordening (EU) nr. 359/2011 van de Raad."), (3, "fr", "Règlement (UE) n° 359/2011."))
        self.assertEqual(span(find_in_main(bl, "WETSVOORSTEL - KAMER"), bl), ["Artikel 1", "Deze wet regelt iets.6"])

    def test_dutch_date_printed_before_the_french_column_does_not_end_the_text(self):
        bl = blocks(*COVER, (3, "nl", "WETSVOORSTEL"), (3, "nl", "Artikel 1"), (3, "nl", "Deze wet regelt iets."), (3, "nl", "10 juli 2024"),
                    (3, "fr", "Article 1er"), (3, "fr", "La loi règle."), (3, "fr", "10 juillet 2024"), (3, "und", "Ann Example (cd&v)"))
        found = span(find_in_main(bl, "WETSVOORSTEL - KAMER"), bl)
        self.assertEqual((found[0], found[-1]), ("Artikel 1", "La loi règle."))
        self.assertEqual(own_text("10 juli 2024", True), "")  # the stray date is dropped when the version is read

    def test_sentence_without_a_determined_language_at_the_end_is_kept(self):
        bl = blocks(*COVER, (3, "nl", "WETSVOORSTEL"), (3, "nl", "Artikel 1"), (3, "nl", "Deze wet regelt iets."),
                    (3, "und", "catarrhale, notamment en matière de surveillance."), (3, "und", "00587"))
        self.assertEqual(span(find_in_main(bl, "WETSVOORSTEL - KAMER"), bl)[-1], "catarrhale, notamment en matière de surveillance.")

    def test_government_bill_closing_line_run_into_the_last_article_in_both_languages(self):
        bl = blocks((5, "nl", "WETSONTWERP"), (5, "fr", "PROJET DE LOI"), (5, "nl", "Artikel 1"), (5, "fr", "Article 1er"),
                    (5, "nl", "Art. 2 Zij treedt in werking. Gegeven te Brussel,13 november 2024 FILIP Van Koningswege:"),
                    (5, "fr", "Art. 2 Elle entre en vigueur. Donné à Bruxelles, le 13 novembre 2024 PHILIPPE Par le Roi:"), (5, "nl", "De minister van Werk,"))
        found = span(find_in_main(bl, "WETSONTWERP - KAMER"), bl)
        self.assertEqual((found[0], found[-1][:28], len(found)), ("Artikel 1", "Art. 2 Elle entre en vigueur", 4))
        self.assertEqual([own_text(t, True) for t in found[2:]], ["Art. 2 Zij treedt in werking.", "Art. 2 Elle entre en vigueur."])

    def test_government_bill_french_last_article_between_the_two_closing_lines(self):
        bl = blocks((5, "nl", "WETSONTWERP"), (5, "nl", "Artikel 1"), (5, "nl", "Art. 2 Zij geldt. Gegeven te Brussel, 26 november 2024."),
                    (5, "fr", "Art. 2 Elle s'applique."), (5, "fr", "Donné à Bruxelles, le 26 novembre 2024."), (5, "nl", "FILIP"))
        self.assertEqual(span(find_in_main(bl, "WETSONTWERP - KAMER"), bl)[-1], "Art. 2 Elle s'applique.")

    def test_government_bill_starts_at_the_formula_block_that_holds_the_first_article(self):
        bl = blocks((5, "nl", "WETSONTWERP"), (5, "nl", "FILIP, Koning der Belgen, waarvan de tekst hierna volgt: TITEL 1 Algemene bepaling Artikel 1 Deze wet regelt iets."),
                    (5, "nl", "TITEL 2 Wijzigingen HOOFDSTUK 1 Accijnzen Art. 2 Iets."), (6, "nl", "HOOFDSTUK 1"), (6, "nl", "Art. 3 Nog iets."),
                    (6, "nl", "Gegeven te Brussel, 2 december 2024"))
        found = span(find_in_main(bl, "WETSONTWERP - KAMER"), bl)
        self.assertEqual((found[0][:6], len(found)), ("FILIP,", 4))
        self.assertEqual(own_text(found[0], True), "TITEL 1 Algemene bepaling Artikel 1 Deze wet regelt iets.")
        self.assertEqual(own_text("PHILIPPE, Roi des Belges, à tous, présents et à venir, Salut.", True), "")  # formula alone: no bill text
        self.assertEqual(own_text("Filip is een naam in artikel 1.", False), "Filip is een naam in artikel 1.")  # only in a main document

    def test_other_printed_forms_of_the_kings_line(self):
        for dutch, french in (("Gegeven te L’Île-d’Yeu, 5 augustus 2026.", "Donné à L’Île-d’Yeu, le 5 août 2026."),
                              ("Gegeven te Brussel, op 17 november 2025.", "Donné à Bruxelles, le 17 novembre 2025."),
                              ("Gedaan te Brussel, 19 oktober 2026", "Fait à Bruxelles, le 19 octobre 2026"),
                              ("Brussel, 30 juni 2025", "Bruxelles, le 30 juin 2025")):
            for merged in (False, True):
                with self.subTest(dutch=dutch, merged=merged):
                    last = [(5, "nl", f"Art. 2 Zij treedt in werking. {dutch}"), (5, "fr", f"Art. 2 Elle entre en vigueur. {french}")] if merged else \
                           [(5, "nl", "Art. 2 Zij treedt in werking."), (5, "fr", "Art. 2 Elle entre en vigueur."), (5, "nl", dutch), (5, "fr", french)]
                    bl = blocks((5, "nl", "WETSONTWERP"), (5, "nl", "Artikel 1 Het akkoord, gedaan te Brussel op 29 maart 2023, heeft gevolg."),
                                (5, "fr", "Article 1er L'accord, fait à Bruxelles le 29 mars 2023, sortira son effet."), *last, (5, "nl", "FILIP"), (5, "fr", "PHILIPPE"))
                    found = span(find_in_main(bl, "WETSONTWERP - KAMER"), bl)
                    self.assertEqual([own_text(t, True) for t in found],
                                     ["Artikel 1 Het akkoord, gedaan te Brussel op 29 maart 2023, heeft gevolg.", "Article 1er L'accord, fait à Bruxelles le 29 mars 2023, sortira son effet.",
                                      "Art. 2 Zij treedt in werking.", "Art. 2 Elle entre en vigueur."])
        bl = blocks((5, "nl", "WETSONTWERP"), (5, "nl", "Artikel 1"), (5, "nl", "Art. 2 Zij geldt. Brussel, 24 oktober 2025. FILIP Van Koningswege:"), (5, "nl", "De minister,"))
        self.assertEqual([own_text(t, True) for t in span(find_in_main(bl, "WETSONTWERP - KAMER"), bl)], ["Artikel 1", "Art. 2 Zij geldt."])
        self.assertEqual(own_text("Art. 2 Zij geldt. Gedaan te Brussel, 29 maart 2023", True, tail=False), "Art. 2 Zij geldt. Gedaan te Brussel, 29 maart 2023")  # only at the end of a version
        self.assertEqual(own_text("Het akkoord, gedaan te Brussel, 29 maart 2023", True), "Het akkoord, gedaan te Brussel, 29 maart 2023")  # and only as a sentence of its own
        bl = blocks((5, "nl", "WETSONTWERP"), (5, "nl", "Artikel 1"), (5, "nl", "Brussel, 30 juni 2025"), (5, "nl", "De minister,"))  # no King after it
        with self.assertRaisesMessage(NotFound, "Gegeven te"):
            find_in_main(bl, "WETSONTWERP - KAMER")

    def test_formula_printed_in_two_blocks_and_special_laws(self):
        bl = blocks((5, "nl", "ONTWERP VAN BIJZONDERE WET"), (5, "fr", "PROJET DE LOI SPÉCIALE"), (5, "nl", "FILIP, Koning der Belgen, Onze Groet. Op de voordracht van de minister,"),
                    (5, "fr", "PHILIPPE, Roi des Belges, Salut. Sur la proposition du ministre,"),
                    (5, "nl", "HEBBEN WIJ BESLOTEN: het ontwerp in te dienen waarvan de tekst hierna volgt: HOOFDSTUK 1 Inleiding Artikel 1 Deze wet regelt iets."),
                    (5, "fr", "NOUS AVONS ARRÊTÉ: le projet de loi spéciale dont la teneur suit:"), (5, "fr", "CHAPITRE 1er Introduction Article 1er La loi règle."),
                    (5, "nl", "Gegeven te Brussel, 2 mei 2026"))
        found = span(find_in_main(bl, "WETSONTWERP - KAMER"), bl)
        self.assertEqual([own_text(t, True) for t in found], ["HOOFDSTUK 1 Inleiding Artikel 1 Deze wet regelt iets.", "", "CHAPITRE 1er Introduction Article 1er La loi règle."])
        self.assertEqual(own_text("De wet wordt vervangen, waarvan de tekst hierna volgt: Artikel 1 Iets.", True, head=False),
                         "De wet wordt vervangen, waarvan de tekst hierna volgt: Artikel 1 Iets.")  # only at the head of a version
        bl = blocks(*COVER, (3, "nl", "VOORSTEL VAN BIJZONDERE WET"), (3, "nl", "Artikel 1"), (3, "nl", "Deze bijzondere wet regelt iets."))
        self.assertEqual(span(find_in_main(bl, "WETSVOORSTEL - KAMER"), bl)[0], "Artikel 1")

    def test_annexes_before_the_kings_line_are_left_out(self):
        bl = blocks((5, "nl", "WETSONTWERP"), (5, "nl", "Artikel 1"), (5, "nl", "De bijlagen gelden."), (6, "und", "BIJLAGE I"), (6, "und", "2026 35"),
                    (6, "und", "Brussel, 24 oktober 2025."), (6, "und", "FILIP Van Koningswege:"))
        self.assertEqual(span(find_in_main(bl, "WETSONTWERP - KAMER"), bl), ["Artikel 1", "De bijlagen gelden."])

    def test_kings_line_is_not_confused_with_an_article_that_gives_assent(self):
        assent = "Art. 2 Assentiment est donné à l’Accord de coopération du 4 avril 2024 entre l’État fédéral et la Région."
        self.assertEqual(own_text(assent, True), assent)
        bl = blocks((5, "nl", "WETSONTWERP"), (5, "nl", "Artikel 1"), (5, "fr", "Article 1er"), (5, "nl", "Art. 2 Instemming wordt verleend met het Akkoord."),
                    (5, "fr", assent), (5, "fr", "aériennes dans le système d’échange de quotas."), (5, "nl", "Gegeven te Brussel, 2 mei 2024"),
                    (5, "fr", "Donné à Bruxelles, le 1er mai 2024"), (5, "nl", "FILIP"))
        self.assertEqual(span(find_in_main(bl, "WETSONTWERP - KAMER"), bl)[-1], "aériennes dans le système d’échange de quotas.")

    def test_bill_signed_on_the_first_of_a_month_and_a_french_line_several_blocks_on(self):
        bl = blocks((5, "nl", "WETSONTWERP"), (5, "nl", "Artikel 1"), (5, "nl", "Art. 18 Deze wet treedt in werking. Gegeven te Brussel, 1 maart 2026"),
                    (5, "fr", "Art. 18 La loi entre en vigueur le 8 décembre 2025."), (5, "fr", "Le Roi peut fixer une date antérieure."),
                    (5, "fr", "Donné à Bruxelles, le 1er mars 2026."), (5, "nl", "FILIP"), (5, "fr", "PHILIPPE"), (5, "nl", "Brussel, 3 maart 2026"))
        found = span(find_in_main(bl, "WETSONTWERP - KAMER"), bl)
        self.assertEqual(found[-1], "Le Roi peut fixer une date antérieure.")
        self.assertEqual(own_text("Art. 13 Il entre en vigueur. Donné à Bruxelles, le 1er décembre 2025", True), "Art. 13 Il entre en vigueur.")

    def test_date_and_signatures_run_into_the_last_article_of_a_members_bill(self):
        bl = blocks(*COVER, (3, "nl", "WETSVOORSTEL"), (3, "nl", "Artikel 1"),
                    (3, "nl", "Art. 4 Deze wet treedt in werking op 1 september 2025. 28 mei 2025 Ann Example (cd&v) Bea Sample (Les Engagés)"),
                    (3, "und", "CHAPITRE 3 Entrée en vigueur Art. 4 La présente loi entre en vigueur le 1er septembre 2025. 28 mai 2025"))
        found = span(find_in_main(bl, "WETSVOORSTEL - KAMER"), bl)
        self.assertEqual([own_text(t, True) for t in found[1:]], ["Art. 4 Deze wet treedt in werking op 1 september 2025.",
                                                                  "CHAPITRE 3 Entrée en vigueur Art. 4 La présente loi entre en vigueur le 1er septembre 2025."])
        kept = "Het akkoord, opgemaakt te Manilla op 4 december 1965."
        self.assertEqual(own_text(kept, True), kept)  # a date that is part of the sentence stays
        self.assertEqual(own_text("Art. 4 Zij geldt. 28 mei 2025 Ann Example (cd&v)", False), "Art. 4 Zij geldt. 28 mei 2025 Ann Example (cd&v)")  # adopted texts are not cut

    def test_heading_words_printed_again_after_the_signatures_are_not_the_heading(self):
        bl = blocks((5, "nl", "WETSONTWERP"), (5, "nl", "Artikel 1"), (5, "nl", "Deze wet regelt iets."), (5, "nl", "Gegeven te Brussel, 18 oktober 2024"),
                    (5, "nl", "FILIP"), (7, "und", "Wetsontwerp"), (7, "nl", "Gecoördineerde tekst"))
        self.assertEqual(span(find_in_main(bl, "WETSONTWERP - KAMER"), bl), ["Artikel 1", "Deze wet regelt iets."])

    def test_government_bill_without_an_article_before_its_closing_line_is_refused(self):
        bl = blocks((5, "nl", "WETSONTWERP"), (5, "nl", "Een zin zonder artikel."), (5, "nl", "Gegeven te Brussel, 18 oktober 2024"))
        with self.assertRaisesMessage(NotFound, "no first article between"):
            find_in_main(bl, "WETSONTWERP - KAMER")

    def test_one_block_is_a_text(self):
        bl = blocks(*COVER, (3, "nl", "WETSVOORSTEL"), (3, "nl", "Enig artikel De wet wordt opgeheven."), (3, "nl", "10 juli 2024"), (3, "und", "Ann Example (cd&v)"))
        self.assertEqual(span(find_in_main(bl, "WETSVOORSTEL - KAMER"), bl), ["Enig artikel De wet wordt opgeheven."])

    def test_other_kinds_of_main_document_are_refused(self):
        with self.assertRaisesMessage(NotFound, "not handled"):
            find_in_main(blocks((2, "nl", "Artikel 1"), (2, "nl", "x")), "BELEIDSNOTA - KAMER")

    def test_tables_and_overlong_texts_are_refused(self):
        table = [(4, "nl", "WETSVOORSTEL"), (4, "nl", "Artikel 1"), (4, "nl", "De kredieten zijn:")] + [(4, "und", "12.345")] * 6 + [(4, "nl", "Slot.")]
        with self.assertRaisesMessage(NotFound, "tables or figures"):
            find_in_main(blocks(*table), "WETSVOORSTEL - KAMER")
        long = [(4, "nl", "WETSVOORSTEL"), (4, "nl", "Artikel 1")] + [(4, "nl", "Een zin."), (4, "und", "1.234")] * (MAX_BLOCKS // 2 + 1)
        with self.assertRaisesMessage(NotFound, "too long to compare"):
            find_in_main(blocks(*long), "WETSVOORSTEL - KAMER")


class AccountsAnnexTests(SimpleTestCase):
    """A general accounts bill prints its tables behind a heading "TABELLEN" / "TABLEAUX" of its own, with no word of an
    annex (56K0216 document 003 p.6, 56K1736 document 003 p.6)."""

    def test_an_adopted_text_ends_before_the_heading_of_its_tables(self):
        bl = blocks(*COVER, (3, "nl", "Artikel 1"), (3, "fr", "Article 1er"), (3, "nl", "De rekening staat in de tabel A."),
                    (3, "fr", "Le compte est repris dans le tableau A."), (6, "und", "TABELLEN"), (6, "und", "TABLEAUX"),
                    (6, "und", "Tabel A"), (7, "nl", "Samenvatting van de balans en de rekening van het jaar."))
        self.assertEqual(span(find_in_adopted(bl, 56, "216", "3"), bl),
                         ["Artikel 1", "Article 1er", "De rekening staat in de tabel A.", "Le compte est repris dans le tableau A."])

    def test_the_word_in_a_sentence_or_in_ordinary_case_is_text(self):
        bl = blocks(*COVER, (3, "nl", "Artikel 1"), (3, "fr", "Article 1er"), (3, "nl", "TABELLEN met de cijfers gaan hierbij."),
                    (3, "nl", "Tabellen"), (3, "nl", "Deze wet treedt in werking."))
        self.assertEqual(len(span(find_in_adopted(bl, 56, "216", "3"), bl)), 5)


class AdoptedTextTests(SimpleTestCase):
    def find(self, bl, number="004"):
        return find_in_adopted(bl, 56, "288", number)

    def test_runs_from_the_first_article_after_the_cover_to_before_the_closing_line(self):
        bl = blocks((1, "nl", "WETSONTWERP"), (1, "nl", "Tekst aangenomen"), (1, "fr", "Texte adopté"), (1, "nl", "door de commissie voor Economie"),
                    (1, "nl", "Zie:"), (3, "nl", "Artikel 1"), (3, "fr", "Article 1er"), (3, "nl", "Deze wet regelt iets."),
                    (4, "nl", "Brussel, 14 november 2024."), (4, "nl", "De voorzitter van de Kamer,"), (4, "und", "Peter Voorbeeld"))
        found = self.find(bl)
        self.assertEqual(span(found, bl), ["Artikel 1", "Article 1er", "Deze wet regelt iets."])
        self.assertEqual(found.label, "Text adopted in committee")

    def test_adopted_resolution_and_a_text_without_a_closing_line(self):
        bl = blocks((1, "nl", "Tekst aangenomen door de plenaire vergadering"), (3, "nl", "De Kamer van volksvertegenwoordigers,"),
                    (3, "fr", "La Chambre des représentants,"), (3, "nl", "A. gelet op iets;"), (3, "nl", "1. vraagt iets."), (3, "und", "00587"))
        found = self.find(bl)
        self.assertEqual((span(found, bl), found.label), (["A. gelet op iets;", "1. vraagt iets."], "Text adopted in plenary"))

    def test_document_holding_part_of_a_bill_or_a_split_off_bill_says_so(self):
        part = blocks((1, "nl", "Artikelen aangenomen in eerste lezing"), (1, "nl", "(Art. 65 tot 74)"), (3, "nl", "HOOFDSTUK 1"), (3, "nl", "Art. 65 Iets."))
        self.assertEqual((self.find(part).part, span(self.find(part), part)), ("articles 65 to 74", ["HOOFDSTUK 1", "Art. 65 Iets."]))
        french = blocks((1, "fr", "Art. (56 à 88)"), (1, "nl", "(art. 56 tot 88)"), (3, "nl", "De tekst is dezelfde als de artikelen (DOC 56 0288/003, blz. 36-54)."))
        with self.assertRaisesMessage(NotFound, "holds only articles 56 to 88 of the bill, and none of them is printed in it"):
            self.find(french)
        split = blocks((1, "nl", "Door de commissie gesplitst wetsvoorstel (toepassing van artikel 72.2 van het Reglement)"), (3, "nl", "Artikel 1 (nieuw)"), (3, "nl", "Iets."))
        self.assertTrue(self.find(split).split)  # which of the split bills continues this one is decided when storing
        self.assertFalse(self.find(blocks((1, "nl", "Tekst aangenomen"), (3, "nl", "Artikel 1"), (3, "nl", "Iets."))).split)

    def test_statement_gives_the_pages_it_names(self):
        for sentence, pages in (("De tekst is dezelfde als (DOC 56 0288/003, blz. 36-54).", (36, 54)), ("Le texte est identique (voir DOC 56 0288/003, p. 3 à 5).", (3, 5)),
                                ("De artikelen zijn dezelfde als (DOC 56 0288/003, blz. 5 en 6).", (5, 6)), ("Le texte est identique (DOC 56 0288/003, p. 3).", (3, 3)),
                                ("De tekst is dezelfde als (DOC 56 0288/003).", ())):
            with self.subTest(sentence=sentence):
                self.assertEqual(self.find(blocks((1, "nl", "Tekst aangenomen"), (2, "nl", sentence))).pages, pages)

    def test_other_language_opening_missed_by_the_pattern_is_taken_along(self):
        bl = blocks((1, "nl", "Tekst aangenomen"), (3, "nl", "HOOFSTUK 1 Algemene bepaling Artikel 1 Deze wet regelt iets."), (3, "fr", "CHAPITRE 1er"), (3, "fr", "Article 1er La loi règle."))
        self.assertEqual(span(self.find(bl), bl)[0][:8], "HOOFSTUK")

    def test_annexes_are_left_out(self):
        for heading in ("BIJLAGE BIJ HET WETSONTWERP", "Bijlage 1. Internationale Bank Resolutie nr. 696", "ANNEXE", "Bijlage", "Annexe au projet de loi",
                        "Bijlage bij de wet", "Samenwerkingsakkoord tussen de Federale Overheid en het Waalse Gewest", "Gezien om gevoegd te worden bij de wet van"):
            with self.subTest(heading=heading):
                bl = blocks((1, "nl", "Tekst aangenomen"), (3, "nl", "Artikel 1"), (3, "nl", "De uitzondering in bijlage geldt."), (4, "nl", heading),
                            (4, "nl", "Tekst van de bijlage."), (4, "nl", "Brussel, 17 december 2024"))
                self.assertEqual(span(self.find(bl), bl), ["Artikel 1", "De uitzondering in bijlage geldt."])
        bl = blocks((1, "nl", "Tekst aangenomen"), (3, "nl", "Artikel 1"), (3, "nl", "Bijlage wordt vervangen door wat volgt."), (3, "nl", "Slot."))
        self.assertEqual(len(span(self.find(bl), bl)), 3)  # a sentence that begins with the word is not a heading

    def test_names_of_adoptions(self):
        for printed, label in ((["Tekst aangenomen door de plenaire vergadering en aan de Koning ter bekrachtiging voorgelegd"], "Text adopted in plenary, submitted for royal assent"),
                               (["Tekst aangenomen door de plenaire vergadering en overgezonden aan de Senaat"], "Text adopted in plenary, sent to the Senate"),
                               (["Tekst aangenomen", "door de commissie voor Justitie"], "Text adopted in committee"),
                               (["Tekst aangenomen in tweede lezing", "door de commissie voor Justitie"], "Text adopted in committee at second reading"),
                               (["Tekst aangenomen in tweede lezing", "ddoooorr ddee ccoommmmiissssiiee"], "Text adopted in committee at second reading"),  # letters doubled by the PDF
                               (["Tekst aangenomen", "Texte adopté", "door de plenaire vergadering", "par la séance plénière", "en aan de Koning", "et soumis",
                                 "ter bekrachtiging voorgelegd"], "Text adopted in plenary, submitted for royal assent"),  # one block a line, French in between
                               (["Artikelen aangenomen in eerste lezing", "door de commissie voor Financiën"], "Articles adopted in committee at first reading"),
                               (["Tekst aangenomen", "door de plenaire vergadering", "Kamer van volksvertegenwoordigers Stukken: Doc 56 0610/ (2024/2025): 005: Artikelen aangenomen in eerste lezing."],
                                "Text adopted in plenary"),  # the list of documents names earlier adoptions
                               (["Tekst aangenomen", "Zie: 008: tekst aangenomen door de plenaire vergadering."], "")):  # the list of documents is not the name
            with self.subTest(printed=printed):
                bl = blocks(*[(1, "nl", line) for line in printed], (3, "nl", "Artikel 1"), (3, "nl", "Iets."))
                self.assertEqual(self.find(bl).label, label)

    def test_statement_that_the_text_is_the_same_as_another_document(self):
        one = blocks((1, "nl", "Tekst aangenomen door de plenaire vergadering"),
                     (2, "nl", "De tekst aangenomen door de plenaire vergadering is dezelfde als de tekst aangenomen door de commissie (DOC 56 0288/003)."))
        found = self.find(one)
        self.assertEqual((found.same_as, found.evidence_anchor, found.from_anchor), ("003", "b1", ""))
        split = blocks((2, "fr", "Le texte adopté par la séance plénière est identique De tekst aangenomen"),
                       (2, "und", "au texte adopté par la commission (voir DOC 56 0288/003, p. 3 à 5). is dezelfde als"))
        self.assertEqual(self.find(split).same_as, "003")

    def test_other_printed_forms_of_the_statement(self):
        for rows in ([(1, "nl", "De tekst aangenomen in tweede lezing is de-zelfde als de artikelen aangenomen in eerste lezing (DOC 56 0288/003)."),
                      (1, "fr", "Le texte adopté en deuxième lecture est iden-tique à celui des articles adoptés (DOC 56 0288/003).")],  # on the cover, words broken at line ends
                     [(1, "nl", "De artikelen aangenomen door de commissie zijn dezelfde als de artikelen van het wetsvoorstel (DOC 56 0288/003, blz. 5 en 6).")],
                     [(2, "fr", "Le texte et les tableaux adoptés par la séance plénière sont identiques au texte déposé (DOC 56 0288/003, pp. 270 à 538).")],
                     [(2, "und", "De tekst aangenomen door de plenaire vergadering Le texte adopté par la séance plénière est identique"),
                      (2, "und", "is dezelfde als de tekst aangenomen in tweede lezing au texte adopté en deuxième lecture par la commission"),
                      (2, "und", "door de commissie (DOC 56 0288/003). (DOC 56 0288/003)."), (2, "nl", "Brussel, 16 juli 2026. De voorzitter,")]):
            with self.subTest(rows=rows[0][2][:40]):
                self.assertEqual(self.find(blocks((1, "nl", "Tekst aangenomen"), *rows)).same_as, "003")
        late = blocks((2, "nl", "De tekst is dezelfde als de tekst van de commissie."), (2, "nl", "Brussel, 16 juli 2026."), (2, "nl", "Zie DOC 56 0288/003."))
        with self.assertRaisesMessage(NotFound, "without naming exactly one"):  # a number after the closing line is not part of the sentence
            self.find(late)

    def test_statement_that_names_no_single_other_document_of_the_dossier_is_refused(self):
        for sentence in ("De tekst is dezelfde als de tekst van de commissie.",                       # names none
                         "De tekst is dezelfde als (DOC 56 0288/003) en (DOC 56 0288/001).",          # names two
                         "De tekst is dezelfde als (DOC 56 0288/004).",                                # names itself
                         "De tekst is dezelfde als (DOC 56 0999/003).", "De tekst is dezelfde als (DOC 55 0288/003)."):  # another dossier
            with self.subTest(sentence=sentence), self.assertRaisesMessage(NotFound, "without naming exactly one"):
                self.find(blocks((1, "nl", "Tekst aangenomen"), (2, "nl", sentence)))

    def test_document_with_neither_text_nor_statement_is_refused(self):
        with self.assertRaisesMessage(NotFound, "no first article"):
            self.find(blocks((1, "nl", "Artikel 1"), (2, "nl", "Een losse zin.")))


def lines(*pairs):
    """A page on which every (French, Dutch) pair is a paragraph of its own."""
    return two_columns([p[0] for p in pairs], [p[1] for p in pairs], gap_after=range(len(pairs)))


def bill_pdf(second="De wet treedt in werking op 1 januari."):
    return pdf([lines(("PROPOSITION DE LOI", "WETSVOORSTEL")),
                lines(("DÉVELOPPEMENTS", "TOELICHTING"), ("La loi doit changer.", "De wet moet veranderen.")),
                lines(("PROPOSITION DE LOI", "WETSVOORSTEL"), ("Article 1er", "Artikel 1"), ("La loi règle une matière.", "Deze wet regelt een aangelegenheid."),
                      ("Art. 2", "Art. 2"), ("La loi entre en vigueur.", second), ("10 juillet 2024", "10 juli 2024"))])


def adopted_pdf(second="De wet treedt in werking op 1 maart."):
    return pdf([lines(("PROJET DE LOI", "WETSONTWERP"), ("Texte adopté", "Tekst aangenomen"), ("par la commission", "door de commissie")),
                lines(("Article 1er", "Artikel 1"), ("La loi règle une matière.", "Deze wet regelt een aangelegenheid."),
                      ("Art. 2", "Art. 2"), ("La loi entre en vigueur.", second))])


def pointer_pdf(to="004", dossier="0007"):
    return pdf([lines(("Texte adopté en séance", "Tekst aangenomen in plenum")),
                lines((f"Identique (DOC 56 {dossier}/{to}).", f"De tekst is dezelfde als (DOC 56 {dossier}/{to})."))])


def law_page(number):
    """The builder prints the main document as a transmitted draft; these tests need a members' bill."""
    return page(number).replace(b"OVERGEZONDEN ONTWERP", b"WETSVOORSTEL - KAMER")


def site(**bodies):
    return Site({7: law_page(7)}, bodies={"56K0007001": bill_pdf(), "56K0007004": adopted_pdf(), "56K0007005": pointer_pdf()} | bodies)


class DetectedVersionTests(BulkTextBase):
    def test_storing_texts_finds_the_versions_and_the_site_compares_them(self):
        s = site()
        self.read_pages(s)
        self.texts(s)
        stages = list(TextStage.objects.order_by("order"))
        self.assertEqual([(st.key, st.origin, bool(st.same_as_id)) for st in stages],
                         [("d001", "detected", False), ("d004", "detected", False), ("d005", "detected", True)])
        self.assertEqual(stages[1].label, "Text adopted in committee (document 004)")
        self.assertEqual(stages[0].label, "Text as introduced (document 001)")
        self.assertTrue(all(st.finder_version for st in stages))
        self.assertEqual([t for _, t in stages[0].paragraphs("nl")],
                         ["Artikel 1", "Deze wet regelt een aangelegenheid.", "Art. 2", "De wet treedt in werking op 1 januari."])
        response = self.client.get("/d/56K7/compare/?lang=nl")
        self.assertContains(response, "found by software")
        self.assertContains(response, "decided by software (stagefinder-")
        self.assertContains(response, "Amendments and votes have not been read for this dossier")
        self.assertContains(response, "1 paragraph changed")
        self.assertNotContains(response, "an editor's choice")
        self.assertNotContains(response, "which tabled amendment proposes it")
        import html, re
        change = self.client.get(html.unescape(re.search(r'href="(/d/56K7/compare/change/[^"]+)"', response.content.decode()).group(1)))
        self.assertContains(change, "found by software and not checked by an editor")
        from releases.export import export_dossier
        self.assertEqual({(s["key"], s["origin"], bool(s["finder"])) for s in export_dossier(Dossier.objects.get())["text_stages"]},
                         {("d001", "detected", True), ("d004", "detected", True), ("d005", "detected", True)})
        self.assertContains(self.client.get("/d/56K7/compare/?from=d004&to=d005"), "same text by the document's own statement")
        self.assertContains(self.client.get("/?compared=1"), TAG)
        self.assertContains(self.client.get("/"), "For 1 of them two or more versions of the text have been located")
        self.assertContains(self.client.get("/"), "software found the versions")

    def test_page_refresh_keeps_detected_versions_and_the_dossier_stays_a_bulk_dossier(self):
        s = site()
        self.read_pages(s)
        self.texts(s)
        self.assertFalse(holds_editor_records(Dossier.objects.get()))
        TextStage.objects.filter(key="d005").delete()  # the refresh finds it again
        report = self.read_pages(s)
        self.assertEqual((report.counts["imported"], report.counts["curated"]), (1, 0))
        self.assertEqual([(st.key, st.origin) for st in TextStage.objects.order_by("order")], [("d001", "detected"), ("d004", "detected"), ("d005", "detected")])

    def test_text_step_logs_why_a_document_gave_no_version(self):
        s = site(**{"56K0007004": pdf([lines(("Scan", "Scan sans texte utile"))])})
        self.read_pages(s)
        lines_logged = []
        self.texts(s, log=lines_logged.append)
        by_doc = {entry.get("code"): entry.get("message", "") for entry in lines_logged}
        self.assertIn("no version of the text found: no first article", by_doc["56K0007004"])
        self.assertIn("no version of the text found: says its text is the same as document 004", by_doc["56K0007005"])
        self.assertNotIn("no version", by_doc["56K0007001"])

    def test_dossier_without_any_version_makes_no_claim_about_an_editor(self):
        s = site()
        self.read_pages(s)
        response = self.client.get("/d/56K7/compare/")
        self.assertContains(response, "No two versions of this text have been identified, so nothing is compared.")
        self.assertNotContains(response, "an editor's choice")
        self.assertNotContains(response, "found by software")

    def test_government_bill_is_read_without_formula_and_closing_line_in_both_languages(self):
        french = ["PROJET DE LOI", "PHILIPPE, Roi des Belges,", "Article 1er La loi règle une matière.", "Art. 2 La loi entre en vigueur.", "Donné à Bruxelles, le 2 mai 2024", "PHILIPPE"]
        dutch = ["WETSONTWERP", "FILIP, Koning der Belgen,", "Artikel 1 Deze wet regelt een aangelegenheid.", "Art. 2 Deze wet treedt in werking.", "Gegeven te Brussel, 2 mei 2024", "FILIP"]
        bill = pdf([lines(("PROJET DE LOI", "WETSONTWERP")), two_columns(french, dutch, gap_after={0, 2, 4, 5})])  # formula+article and article+closing line: one block each
        s = Site({7: page(7).replace(b"OVERGEZONDEN ONTWERP", b"WETSONTWERP - KAMER")}, bodies={"56K0007001": bill, "56K0007004": adopted_pdf(), "56K0007005": pointer_pdf()})
        self.read_pages(s)
        self.texts(s)
        first = TextStage.objects.get(key="d001")
        self.assertEqual([t for _, t in first.paragraphs("nl")], ["Artikel 1 Deze wet regelt een aangelegenheid.", "Art. 2 Deze wet treedt in werking."])
        self.assertEqual([t for _, t in first.paragraphs("fr")], ["Article 1er La loi règle une matière.", "Art. 2 La loi entre en vigueur."])
        # with their stored lines, for the comparison: only the lines of what is the bill's text, never the formula or the closing line
        self.assertEqual([(text, lines) for _, text, lines in first.printed("nl")],
                         [("Artikel 1 Deze wet regelt een aangelegenheid.", "Artikel 1 Deze wet regelt een aangelegenheid."), ("Art. 2 Deze wet treedt in werking.", "Art. 2 Deze wet treedt in werking.")])

    def test_statement_naming_only_some_pages_of_the_other_text_gives_no_version(self):
        some = pdf([lines(("Texte adopté en séance", "Tekst aangenomen in plenum")),
                    lines(("Identique (DOC 56 0007/004, p. 3).", "De tekst is dezelfde als (DOC 56 0007/004, blz. 3)."))])
        s = site(**{"56K0007005": some})
        self.read_pages(s)
        self.texts(s)
        dossier = Dossier.objects.get()
        self.assertEqual(rebuild_detected(dossier)[1], [("56K0007005", "says its text is the same as pages 3 to 3 of document 004, only a part of that text")])
        self.assertEqual([st.key for st in TextStage.objects.order_by("order")], ["d001", "d004"])

    def test_statement_naming_pages_that_hold_the_whole_other_text_is_a_version(self):
        whole = pdf([lines(("Texte adopté en séance", "Tekst aangenomen in plenum")),
                     lines(("Identique (DOC 56 0007/004, p. 2 à 9).", "De tekst is dezelfde als (DOC 56 0007/004, blz. 2 tot 9)."))])
        s = site(**{"56K0007005": whole})
        self.read_pages(s)
        self.texts(s)
        self.assertEqual(rebuild_detected(Dossier.objects.get())[1], [])
        self.assertEqual([st.key for st in TextStage.objects.order_by("order")], ["d001", "d004", "d005"])

    def test_of_the_bills_a_committee_split_only_the_first_is_a_version(self):
        def split_text(second):
            return pdf([lines(("Proposition de loi scindée par la commission", "Door de commissie gesplitst wetsvoorstel"), ("Texte adopté", "Tekst aangenomen")),
                        lines(("Article 1er", "Artikel 1"), ("La loi règle une matière.", "Deze wet regelt een aangelegenheid."), ("Art. 2", "Art. 2"), ("La loi entre en vigueur.", second))])
        s = site(**{"56K0007004": split_text("De wet treedt in werking op 1 maart."), "56K0007005": split_text("De wet treedt in werking op 1 april.")})
        self.read_pages(s)
        self.texts(s)
        self.assertEqual(rebuild_detected(Dossier.objects.get())[1],
                         [("56K0007005", "a bill split off by the committee; document 004 is taken as the one that continues this bill")])
        self.assertEqual([st.key for st in TextStage.objects.order_by("order")], ["d001", "d004"])

    def test_version_far_longer_in_one_language_is_refused(self):
        french = ["Texte adopté", "Article 1er", "La loi règle une matière."] + [f"Paragraphe {i} de la loi en français." for i in range(12)]
        dutch = ["Tekst aangenomen", "Artikel 1", "Deze wet regelt een aangelegenheid."]
        lopsided = pdf([lines(("Texte adopté", "Tekst aangenomen")), two_columns(french[1:], dutch[1:], gap_after=range(14))])
        s = site(**{"56K0007004": lopsided})
        self.read_pages(s)
        self.texts(s)
        reasons = dict(rebuild_detected(Dossier.objects.get())[1])
        self.assertIn("differ too much in length", reasons["56K0007004"])
        self.assertFalse(TextStage.objects.filter(key="d004").exists())

    def test_one_version_alone_is_not_listed_as_compared(self):
        s = site(**{"56K0007004": pdf([lines(("Scan", "Scan sans texte utile"))]), "56K0007005": pointer_pdf()})
        self.read_pages(s)
        self.texts(s)
        self.assertEqual([st.key for st in TextStage.objects.all()], ["d001"])  # 005 points to 004, in which nothing was found
        self.assertNotContains(self.client.get("/"), TAG)
        self.assertNotContains(self.client.get("/?compared=1"), "/d/56K7/")
        response = self.client.get("/d/56K7/compare/")
        self.assertContains(response, "Software could mark out only one version")
        self.assertContains(response, "/d/56K7/doc/001/#")
        self.assertNotContains(response, "These versions were found")

    def test_versions_follow_the_stored_texts_and_a_pointer_to_a_lost_version_is_dropped(self):
        s = site()
        self.read_pages(s)
        self.texts(s)
        dossier = Dossier.objects.get()
        Document.objects.get(code_raw="56K0007004").text.delete()
        made, problems = rebuild_detected(dossier)
        self.assertEqual((made, [st.key for st in TextStage.objects.all()]), (1, ["d001"]))
        self.assertEqual(problems, [("56K0007005", "says its text is the same as document 004, in which no version was found")])

    def test_a_version_is_found_and_read_through_its_notes(self):
        """Where a version starts and ends does not depend on which blocks are notes (PDF-19); its text leaves them out (CNT-4)."""
        s = site()
        self.read_pages(s)
        self.texts(s)
        dossier = Dossier.objects.get()

        def found():
            return [(st.key, st.from_anchor, st.to_anchor, [[(block.anchor, text) for block, text, _ in st.located(language)] for language in ("nl", "fr")]) for st in TextStage.objects.order_by("order")]
        before = rebuild_detected(dossier), found()
        TextBlock.objects.filter(role="body").update(role="footnote")
        self.assertEqual((rebuild_detected(dossier), found()), before)
        self.assertTrue(before[1][0][3][0])
        self.assertEqual(TextStage.objects.order_by("order")[0].paragraphs("nl"), [])

    def test_editor_versions_are_never_replaced_by_detected_ones(self):
        import_case(compare_case().manifest(), offline=True)
        dossier = Dossier.objects.get()
        self.assertEqual(rebuild_detected(dossier), (0, []))
        self.assertEqual(list(TextStage.objects.values_list("origin", flat=True)), ["editor"] * 3)
        self.assertNotContains(self.client.get(f"/d/{dossier.code}/compare/"), "found by software")

    def test_case_import_replaces_detected_versions(self):
        case = compare_case()
        import_case(case.manifest(), offline=True)
        dossier = Dossier.objects.get()
        first = TextStage.objects.first()
        TextStage.objects.create(dossier=dossier, key="d099", order=9, label="found", document=first.document,
                                 from_anchor=first.from_anchor, to_anchor=first.to_anchor, origin="detected", finder_version="x")
        import_case(case.manifest(), offline=True)
        self.assertEqual(list(TextStage.objects.values_list("origin", flat=True)), ["editor"] * 3)

    def test_command_finds_versions_in_stored_texts_and_leaves_case_dossiers_alone(self):
        s = Site({7: law_page(7), 8: law_page(8)}, bodies={"56K0007001": bill_pdf(), "56K0007004": adopted_pdf(), "56K0007005": pointer_pdf(),
                                                  "56K0008001": bill_pdf(), "56K0008004": adopted_pdf(), "56K0008005": pointer_pdf("009", "0008")})
        self.read_pages(s)
        self.texts(s)
        TextStage.objects.all().delete()
        ImportRun.objects.create(case_code="56K8", started_at=Dossier.objects.get(number="8").last_run.started_at, origin="offline",
                                 parser_versions={"dossier-fiche": "x", "pdf": "y"})
        out = StringIO()
        with mock.patch("sources.importer.fetch", s):
            before = list(s.requested)
            call_command("find_versions", "56", stdout=out)
        self.assertEqual(s.requested, before, "no request is made")
        self.assertIn("1 dossiers examined, 1 with two or more versions; with a case file, skipped: 1", out.getvalue())
        self.assertEqual(set(TextStage.objects.values_list("dossier__number", flat=True)), {"7"})

    def test_command_prints_and_logs_each_refusal(self):
        s = site(**{"56K0007004": pdf([lines(("Scan", "Scan sans texte utile"))])})
        self.read_pages(s)
        self.texts(s)
        out = StringIO()
        call_command("find_versions", "56", stdout=out)
        self.assertIn("1 dossiers examined, 0 with two or more versions", out.getvalue())
        self.assertIn("1 document(s): no first article, first division or address to the Chamber after the first page", out.getvalue())
        self.assertIn("1 document(s): says its text is the same as document 004, in which no version was found", out.getvalue())
        log = sorted((Path(self.archive_dir) / "var" / "bulk").glob("56K-versions-*.jsonl"))[-1].read_text(encoding="utf8")
        entry = json.loads(log.splitlines()[0])
        self.assertEqual((entry["code"], entry["versions"], [p["document"] for p in entry["problems"]]), ("56K7", 1, ["56K0007004", "56K0007005"]))

    def test_command_leaves_a_dossier_alone_when_an_editor_import_lands_before_the_write(self):
        s = site()
        self.read_pages(s)
        self.texts(s)
        TextStage.objects.all().delete()
        answers = iter(["", "an import run read more than the dossier page"])  # first check passes, the one under the lock does not
        out = StringIO()
        with mock.patch("legislation.management.commands.find_versions.curated_reason", lambda code, dossier: next(answers)):
            call_command("find_versions", "56", stdout=out)
        self.assertFalse(TextStage.objects.exists())
        self.assertIn("0 dossiers examined", out.getvalue())
