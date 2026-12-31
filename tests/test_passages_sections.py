"""The three pure readers of the discussion of the articles: article headings and passages, the parts of a main
document, and the parts and vote sentences of a committee report. Blocks are written here; nothing is fetched."""
from collections import namedtuple

from django.test import SimpleTestCase

from legislation import discussion, passages, reports, sections
from legislation.passages import Heading, article_key, articles_of, find_passages, heading_lines, numbered_articles, opening_article, passage_lines, read_heading

B = namedtuple("B", "anchor page language text top bottom", defaults=(0.0, 10.0))  # ten points high: a line of body text


def blocks(*rows):
    """rows: (page, language, text); anchors are numbered in order."""
    return [B(f"b{i}", page, language, text) for i, (page, language, text) in enumerate(rows)]


def printed(all_blocks, found):
    return [text for _, text in passage_lines(all_blocks, found)]


class HeadingTests(SimpleTestCase):
    def test_headings_are_read_in_the_forms_the_chamber_prints(self):
        for line, articles in (("Art. 5", ("5",)), ("Artikel 5", ("5",)), ("Article 1er", ("1",)), ("Article premier", ("1",)), ("ARTIKEL 12", ("12",)),
                               ("Artikelen 5 tot 9", ("5", "6", "7", "8", "9")), ("Art. 5 à 9", ("5", "6", "7", "8", "9")), ("Art. 2 en 3", ("2", "3")),
                               ("Articles 7 et 8", ("7", "8")), ("Art. 4/1 (nieuw)", ("4/1",)), ("Art. 3 (vroegere art. 3, 4 en 5)", ("3",)),
                               ("Art. 4 (nieuw) tot 7 (nieuw)", ("4", "5", "6", "7")), ("Art. 2bis", ("2bis",)), ("Art. 12.", ("12",)),
                               ("Art. 2, 4 en 6 tot 8", ("2", "4", "6", "7", "8")), ("Enig artikel", ("unique",)), ("Article unique", ("unique",))):
            with self.subTest(line=line):
                self.assertEqual(read_heading(line), Heading(line, articles))

    def test_a_range_between_numbers_that_are_not_whole_gives_its_two_ends_and_says_so(self):
        self.assertEqual(read_heading("Art. 5/1 tot 5/4"), Heading("Art. 5/1 tot 5/4", ("5/1", "5/4"), ends_only=True))

    def test_a_line_that_is_more_than_a_heading_is_none(self):
        for line in ("Artikel 12 van dezelfde wet wordt opgeheven.", "Art. 5, § 2", "Artikel 3, tweede lid", "Art. 5 tot", "Artikelsgewijze bespreking", "Art. X+1",
                     "Art. 5 WO", "Arthur Tester (Open Vld)", "De artikelen 7 en 8", ""):
            with self.subTest(line=line):
                self.assertIsNone(read_heading(line))

    def test_one_spelling_for_a_number(self):
        self.assertEqual([article_key(n) for n in ("1er", "1ste", "premier", "5/1", "2 bis", "2bis", "007")], ["1", "1", "1", "5/1", "2bis", "2bis", "7"])
        with self.assertRaises(ValueError):
            article_key("vijf")

    def test_the_article_a_paragraph_of_a_text_stands_under(self):
        self.assertEqual(opening_article("Art. 5. De Koning bepaalt de nadere regels."), "5")
        self.assertEqual(opening_article("Art. 3 (vroeger art. 4) Deze wet treedt in werking."), "3")
        self.assertEqual(opening_article("Enig artikel De wet wordt opgeheven."), "unique")
        self.assertIsNone(opening_article("Artikel 12 van dezelfde wet wordt opgeheven."))  # a sentence about another act
        self.assertIsNone(opening_article("“Art. 12. De tekst die wordt ingevoegd.”"))  # an article quoted from another act
        text = ["WETSONTWERP", "HOOFDSTUK 1", "Algemene bepaling", "Artikel 1 Deze wet regelt een aangelegenheid.", "Art. 2 Het plafond wordt verhoogd.",
                "Het bedrag wordt jaarlijks aangepast.", "HOOFDSTUK 2", "Slotbepaling", "Art. 3 Deze wet treedt in werking."]
        self.assertEqual(articles_of(text), [None, None, None, "1", "2", "2", None, None, "3"])

    def test_an_article_quoted_from_another_act_does_not_open_an_article_of_the_text(self):
        # The opening quote mark stands on the paragraph before: the quoted article's own paragraph opens with a bare heading.
        text = ["Art. 5. Deze wet regelt een aangelegenheid.", "Art. 6. In dezelfde wet wordt een artikel 14/3 ingevoegd, luidende:",
                "“Afdeling 3 – Nieuwe regels", "Art. 14/3. De minister bepaalt de nadere regels.", "Hij doet dat jaarlijks.”",
                "Art. 7. In artikel 74 van dezelfde wet worden de woorden vervangen.", "Art. 8. Artikel 74 van dezelfde wet wordt vervangen als volgt:",
                "Art. 74. Een aangehaald artikel met een heel nummer.", "Art. 74/1. Nog een aangehaald artikel.", "Art. 9. Deze wet treedt in werking."]
        self.assertEqual(articles_of(text), ["5", "6", "6", "6", "6", "7", "8", "8", "8", "9"])
        # Articles 7/1 and 7/2 inserted into another act by article 6 of the text, before the text's own article 7.
        text = ["Art. 6. In dezelfde wet worden de artikelen 7/1 en 7/2 ingevoegd, luidende:", "“Art. 7/1. Eerste.", "Art. 7/2. Tweede.”",
                "Art. 7. Slot.", "Art. 8. Inwerkingtreding."]
        self.assertEqual(articles_of(text), ["6", "6", "6", "7", "8"])

    def test_after_a_heading_the_text_misses_no_paragraph_is_tied_to_the_article_before_it(self):
        # "Art 19" (no full stop) and "Art. 43 iscaal" (a lost letter) are not read as headings: where the next heading
        # read skips a number, the paragraphs since the last heading in turn may stand under either article.
        text = ["Art. 17. Een artikel.", "Art. 18. In artikel 4 wordt de bepaling opgeheven.", "Art 19 Artikel 4bis van dezelfde wet wordt opgeheven.", "Onderafdeling 5",
                "Wijziging van het koninklijk besluit", "Art. 20. Artikel 1bis wordt opgeheven.", "Art. 21. Deze wet treedt in werking."]
        self.assertEqual(articles_of(text), ["17", "18", None, None, None, "20", "21"])

    def test_an_article_number_printed_twice_ties_nothing_to_either(self):
        text = ["Art. 124. Artikel 150 wordt gewijzigd.", "Art. 125. Artikel 75 wordt aangevuld.", "Het lid luidt als volgt.",
                "Art. 125. De artikelen 121 en 123 treden in werking.", "Afdeling 4", "Art. 127. In artikel 48 worden de woorden vervangen.", "Art. 128. Slot."]
        self.assertEqual(articles_of(text), ["124", None, None, "125", None, "127", "128"])

    def test_an_article_quoted_with_the_number_of_the_next_article_ties_nothing_to_either(self):
        # Article 6 inserts an article 7 into another act; the text's own article 7 follows. Which heading is the text's own
        # cannot be told from the numbers: from the first of the two up to the second, no paragraph stands under an article.
        text = ["Art. 5. Een artikel.", "Art. 6. In dezelfde wet wordt een artikel 7 ingevoegd, luidende:", "“Afdeling 2", "Art. 7. Een ingevoegd artikel.”",
                "Art. 7. Deze wet treedt in werking.", "Art. 8. Slot."]
        self.assertEqual(articles_of(text), ["5", "6", "6", None, "7", "8"])

    def test_inserted_articles_of_an_adopted_text_follow_their_article(self):
        text = ["Artikel 1. Aangelegenheid.", "Art. 2. Een wijziging.", "Art. 2/1 (nieuw). Een ingevoegd artikel.", "Art. 2bis. Nog een.", "Art. 3. Slot."]
        self.assertEqual(articles_of(text), ["1", "2", "2/1", "2bis", "3"])


class PassageTests(SimpleTestCase):
    def test_a_passage_runs_from_its_heading_to_the_next_heading_of_its_language(self):
        rows = blocks((4, "nl", "TOELICHTING BIJ DE ARTIKELEN"), (4, "fr", "Article 1er"), (4, "nl", "Artikel 1"), (4, "fr", "Cet article précise le fondement."),
                      (4, "nl", "Dit artikel bepaalt de grondslag."), (4, "und", "12"), (4, "fr", "Art. 2"), (4, "nl", "Art. 2"), (4, "nl", "Dit artikel verhoogt het plafond."),
                      (4, "fr", "Cet article relève le plafond."))
        found = find_passages(rows, 0, len(rows) - 1)
        self.assertEqual([(p.language, p.heading.printed, p.heading.articles) for p in found],
                         [("fr", "Article 1er", ("1",)), ("nl", "Artikel 1", ("1",)), ("fr", "Art. 2", ("2",)), ("nl", "Art. 2", ("2",))])
        # A block without a determined language (a footnote number) belongs to the passage of each language it stands in.
        self.assertEqual(printed(rows, found[0]), ["Article 1er", "Cet article précise le fondement.", "12"])
        self.assertEqual(printed(rows, found[1]), ["Artikel 1", "Dit artikel bepaalt de grondslag.", "12"])
        self.assertEqual(printed(rows, found[3]), ["Art. 2", "Dit artikel verhoogt het plafond."])

    def test_a_heading_printed_inside_a_block_is_found_from_its_stored_lines(self):
        rows = blocks((6, "nl", "III. — STEMMINGEN\nArtikel 1\nDit artikel geeft geen aanleiding tot opmerkingen.\nArtikel 1 wordt eenparig aangenomen."),
                      (6, "nl", "Art. 2\nArtikel 2 wordt aangenomen met 12 stemmen\nen 2 onthoudingen.\nArt. 3\nArtikel 3 wordt eenparig aangenomen."))
        found = find_passages(rows, 0, 1)
        self.assertEqual([(p.heading.printed, p.start, p.start_line, p.end, p.end_line) for p in found],
                         [("Artikel 1", 0, 1, 0, None), ("Art. 2", 1, 0, 1, 3), ("Art. 3", 1, 3, 1, None)])
        self.assertEqual(printed(rows, found[0]), ["Artikel 1\nDit artikel geeft geen aanleiding tot opmerkingen.\nArtikel 1 wordt eenparig aangenomen."])
        self.assertEqual(printed(rows, found[1]), ["Art. 2\nArtikel 2 wordt aangenomen met 12 stemmen\nen 2 onthoudingen."])

    def test_a_number_inside_a_sentence_is_no_heading(self):
        block = B("b0", 3, "nl", "De minister verwijst naar de bespreking van\nartikel 5\nen naar het advies, zoals bepaald in,\nArt. 6\nvan de wet.")
        self.assertEqual(heading_lines(block), [])

    def test_a_division_heading_and_a_line_of_asterisks_end_the_passage_above_them(self):
        rows = blocks((5, "nl", "Art. 2"), (5, "nl", "Over dit artikel worden geen opmerkingen gemaakt."), (5, "nl", "HOOFDSTUK 2\nWijzigingen van de wet"),
                      (5, "nl", "Art. 3"), (5, "nl", "Dit artikel wordt aangenomen."), (5, "nl", "* * *"), (5, "nl", "Het gehele wetsontwerp wordt aangenomen."))
        found = find_passages(rows, 0, len(rows) - 1)
        self.assertEqual([printed(rows, p) for p in found], [["Art. 2", "Over dit artikel worden geen opmerkingen gemaakt."], ["Art. 3", "Dit artikel wordt aangenomen."]])

    def test_articles_of_a_text_are_counted_in_their_order_and_per_division(self):
        rows = blocks((7, "nl", "HOOFDSTUK 1"), (7, "nl", "Artikel 1"), (7, "nl", "Art. 2. In artikel 12 worden de woorden vervangen."), (7, "fr", "Art. 2"),
                      (7, "nl", "Art. 12. Een aangehaald artikel van een andere wet."), (7, "nl", "HOOFDSTUK 2"), (7, "und", "Art. 3"))
        self.assertEqual(numbered_articles(rows, 0, len(rows) - 1, "nl"), (3, (2, 1)))
        self.assertEqual(numbered_articles(rows, 0, len(rows) - 1, "fr"), (0, ()))  # no article 1 in French: nothing is counted


MAIN = [(1, "fr", "PROJET DE LOI"), (1, "nl", "WETSONTWERP"), (2, "nl", "Afkortingen bij de nummering van de publicaties"),
        (3, "fr", "EXPOSÉ DES MOTIFS"), (3, "nl", "MEMORIE VAN TOELICHTING"), (3, "nl", "Dames en heren,"), (3, "nl", "ALGEMENE TOELICHTING"),
        (3, "nl", "Dit ontwerp verhoogt een plafond."), (4, "fr", "COMMENTAIRE DES ARTICLES"), (4, "nl", "TOELICHTING BIJ DE ARTIKELEN"), (4, "nl", "Artikel 1"),
        (4, "nl", "Dit artikel bepaalt de grondslag."), (5, "fr", "AVANT-PROJET DE LOI"), (5, "nl", "VOORONTWERP VAN WET"),
        (5, "nl", "onderworpen aan het advies van de Raad van State"), (5, "nl", "Artikel 1"),
        (6, "nl", "ADVIES VAN DE RAAD VAN STATE NR. 77.763/2 VAN 17 JUNI 2025"), (6, "fr", "AVIS DU CONSEIL D’ÉTAT N° 77.763/2 DU 17 JUIN 2025"),
        (6, "nl", "Memorie van toelichting"), (6, "nl", "De memorie moet worden aangevuld."), (7, "fr", "PROJET DE LOI"), (7, "nl", "WETSONTWERP"),
        (7, "nl", "Artikel 1"), (8, "nl", "COÖRDINATIE VAN DE ARTIKELEN"), (9, "nl", "BIJLAGE")]


class SectionTests(SimpleTestCase):
    def test_parts_are_marked_from_the_printed_headings_in_both_languages(self):
        rows = blocks(*MAIN)
        found = sections.read_sections(rows)
        self.assertEqual((found.refused, found.notes), ("", []))
        self.assertEqual([(s.kind, rows[s.start].page, [rows[i].text for i in s.headings], s.end - s.start + 1) for s in found.sections], [
            # "ALGEMENE TOELICHTING" goes on with the memorandum; it opens no second one.
            (sections.MEMORANDUM, 3, ["EXPOSÉ DES MOTIFS", "MEMORIE VAN TOELICHTING", "ALGEMENE TOELICHTING"], 5),
            (sections.COMMENTARY, 4, ["COMMENTAIRE DES ARTICLES", "TOELICHTING BIJ DE ARTIKELEN"], 4),
            (sections.DRAFT, 5, ["AVANT-PROJET DE LOI", "VOORONTWERP VAN WET"], 4),
            # The Council of State heads its remarks "Memorie van toelichting": in lower case that is no heading of a part.
            (sections.OPINION, 6, ["ADVIES VAN DE RAAD VAN STATE NR. 77.763/2 VAN 17 JUNI 2025", "AVIS DU CONSEIL D’ÉTAT N° 77.763/2 DU 17 JUIN 2025"], 4),
            (sections.BILL, 7, ["PROJET DE LOI", "WETSONTWERP"], 3),
            (sections.COORDINATION, 8, ["COÖRDINATIE VAN DE ARTIKELEN"], 1),
            (sections.ANNEX, 9, ["BIJLAGE"], 1)])

    def test_the_words_of_the_cover_open_no_part_and_a_document_without_headings_is_refused(self):
        found = sections.read_sections(blocks((1, "nl", "WETSONTWERP"), (1, "nl", "MEMORIE VAN TOELICHTING"), (2, "nl", "Een tekst zonder opschriften.")))
        self.assertEqual(found.sections, [])
        self.assertIn("no heading of a part", found.refused)

    def test_a_members_bill_and_what_stands_the_other_way_round(self):
        rows = blocks((1, "nl", "WETSVOORSTEL"), (3, "nl", "TOELICHTING"), (3, "nl", "Dames en heren,"), (4, "nl", "TOELICHTING BIJ DE ARTIKELEN"), (4, "nl", "Artikel 1"),
                      (5, "nl", "WETSVOORSTEL"), (5, "nl", "Artikel 1"))
        self.assertEqual([s.kind for s in sections.read_sections(rows).sections], [sections.MEMORANDUM, sections.COMMENTARY, sections.BILL])
        twice = sections.read_sections(rows + blocks((6, "nl", "TOELICHTING BIJ DE ARTIKELEN"), (6, "nl", "Artikel 1")))
        self.assertEqual([key for key, _, _ in twice.notes], ["order-commentary"])
        no_bill = sections.read_sections(rows[:5])
        self.assertEqual([key for key, _, _ in no_bill.notes], ["no-bill"])

    def test_article_headings_in_the_memorandum_without_a_commentary_heading_are_counted_as_not_read(self):
        # 95 main documents of legislature 56 print "Art. 2" headings in their explanation with no heading of the
        # commentary above them (2026-12-26). Nothing printed under them is read; the reader says how many there are.
        rows = blocks((1, "nl", "WETSVOORSTEL"), (3, "nl", "TOELICHTING"), (3, "nl", "Dames en heren,"), (3, "nl", "Art. 2"), (3, "nl", "Dit artikel verhoogt het plafond."),
                      (3, "nl", "Art. 3"), (3, "nl", "Dit artikel regelt de inwerkingtreding."), (5, "nl", "WETSVOORSTEL"), (5, "nl", "Artikel 1"))
        found = sections.read_sections(rows)
        self.assertEqual([s.kind for s in found.sections], [sections.MEMORANDUM, sections.BILL])
        (note,) = found.notes
        self.assertEqual((note[0], note[2]), ("outside", 1))
        self.assertIn("2 article heading(s) stand in the general part of the explanatory memorandum", note[1])
        self.assertEqual(sections.read_sections(blocks(*MAIN)).notes, [], "the bill's own article headings are no such heading")

    def test_the_draft_heading_printed_in_one_block_with_its_title_opens_the_draft(self):
        nl = ("VOORONTWERP VAN WET\nonderworpen aan het advies van de Raad van State\nVoorontwerp van wet houdende instemming met de\n"
              "Wijzigingen aan de Overeenkomst houdende oprich-\nting van het Fonds, aangenomen op de jaarvergadering van 23 mei 2023")
        fr = ("AVANT-PROJET DE LOI\nsoumis à l’avis du Conseil d’État\nAvant-projet de loi portant assentiment aux\n"
              "Amendements à l’Accord portant création du Fonds, adoptés à l’assemblée annuelle du 23 mai 2023")
        rows = blocks((3, "nl", "MEMORIE VAN TOELICHTING"), (4, "nl", "TOELICHTING BIJ DE ARTIKELEN"), (4, "nl", "Art. 2"), (4, "nl", "Dit artikel behoeft geen commentaar."),
                      (5, "nl", nl), (5, "fr", fr), (5, "nl", "Artikel 1"), (5, "nl", "Deze wet regelt een aangelegenheid."), (7, "nl", "WETSONTWERP"), (7, "nl", "Artikel 1"))
        found = sections.read_sections(rows)
        self.assertEqual([(s.kind, s.start, s.end) for s in found.sections],
                         [(sections.MEMORANDUM, 0, 0), (sections.COMMENTARY, 1, 3), (sections.DRAFT, 4, 7), (sections.BILL, 8, 9)])
        self.assertEqual(found.sections[2].headings, [4, 5])
        self.assertEqual([sections.printed_heading(rows[i]) for i in (4, 5)],
                         ["VOORONTWERP VAN WET onderworpen aan het advies van de Raad van State", "AVANT-PROJET DE LOI soumis à l’avis du Conseil d’État"])
        commentary = find_passages(rows, 1, 3)
        self.assertEqual([p.heading.articles for p in commentary], [("2",)], "the draft's own article 1 is no commentary")

    def test_a_mixed_case_draft_heading_needs_the_submission_line(self):
        nl, fr = "onderworpen aan het advies van de Raad van State", "soumis à l’avis du Conseil d’État"
        before = [(3, "nl", "MEMORIE VAN TOELICHTING"), (4, "nl", "TOELICHTING BIJ DE ARTIKELEN"), (4, "nl", "Art. 2")]
        after = [(9, "nl", "Artikel 1"), (10, "nl", "WETSONTWERP")]
        for draft in (  # the forms the Chamber prints
                [(5, "nl", "Voorontwerp van wet"), (5, "fr", "Avant-projet de loi"), (5, "nl", nl), (5, "fr", fr)],
                [(5, "nl", f"Voorontwerp van wet (1) {nl}"), (5, "fr", f"Avant-projet de loi (1) {fr}")],
                [(5, "nl", "Voorontwerp van wet"), (5, "nl", nl + "\nVoorontwerp van wet houdende diverse bepalingen")],
                [(5, "fr", "Avant-projet de loi"), (5, "fr", "soumis à l’avis du\nConseil d’État")]):
            with self.subTest(draft=draft):
                found = sections.read_sections(blocks(*before, *draft, *after))
                self.assertEqual([(s.kind, s.start) for s in found.sections][2:], [(sections.DRAFT, 3), (sections.BILL, len(before) + len(draft) + 1)])

    def test_the_draft_words_in_other_letters_without_that_line_open_nothing(self):
        opinion = (6, "nl", "ADVIES VAN DE RAAD VAN STATE NR. 77.763/2 VAN 17 JUNI 2025")
        said = "Het ontwerp werd onderworpen aan het advies van de Raad van State."
        for within, inside in (
                (opinion, [(27, "nl", "VoorontwerP Van wet"), (27, "und", "aVant-Projet De loi"), (27, "nl", "11. " + said)]),  # a sub-heading of the opinion
                ((7, "nl", "Regelgevingsimpactanalyse"), [(73, "nl", "Titel van het ontwerp van regelgeving"), (73, "nl", "Voorontwerp van wet"),
                                                          (73, "nl", "Korte beschrijving van het ontwerp van regelgeving")]),  # a field of the form
                ((8, "nl", "BIJLAGE"), [(324, "und", "NOTE EXTERNE"), (324, "und", "Avant-projet de loi"), (324, "und", "dispositions diverses")]),  # an annexed note
                (opinion, [(27, "nl", "Voorontwerp van wet"), (27, "nl", "1."), (27, "nl", "2."), (27, "nl", "3."),
                           (27, "nl", "onderworpen aan het advies van de Raad van State")])):  # too far off
            with self.subTest(inside=inside):
                rows = blocks(within, *inside, (90, "nl", "WETSONTWERP"))
                self.assertEqual([s.start for s in sections.read_sections(rows).sections], [0, len(rows) - 1])

    def test_the_forms_of_that_block(self):
        title = "\nVoorontwerp van wet tot vaststelling van het gespaard compensatiekrediet en tot wijziging van diverse bepalingen"
        for head in ("VOORONTWERP VAN WET 1\nonderworpen aan het advise van Raad van State", "VOORONTWERP VAN WET (2)\nonderworpen aan het advise van de Raad van State",
                     "AVANT-PROJET DE LOI\nsoumis à l’avis du\nConseil d’État", "VOORONTWERP VAN WET\nonderworpen aan het advies van de Raad van State:"):
            with self.subTest(head=head):
                self.assertEqual(sections.heading_kind(B("b0", 3, "nl", head + title * 3)), sections.DRAFT)

    def test_a_block_that_only_starts_like_a_draft_opens_nothing(self):
        said = "onderworpen aan het advies van de Raad van State"
        for text in ("VOORONTWERP VAN WET TOT OMZETTING\nVAN DE SLAPP-RICHTLIJN (EU 2024/1069)",  # the title in an annex
                     "VOORONTWERP VAN WET\nHFST 3 - Afdeling 10 - Wijzigingen betreffende het belastingkrediet" + " voor eigen middelen" * 6,
                     f"Voorontwerp van wet\n{said}\nVoorontwerp van wet houdende diverse bepalingen" + " over de energie" * 8,  # not in capitals
                     f"VOORONTWERP VAN WET\nHet ontwerp werd {said}." + " Het advies werd gevolgd." * 6,
                     f"Zie hierna.\nVOORONTWERP VAN WET\n{said}" + " en de tekst werd aangepast" * 5,
                     f"WETSONTWERP\n{said}" + " en de tekst werd aangepast" * 5):
            with self.subTest(text=text[:60]):
                block = B("b0", 3, "nl", text)
                self.assertEqual((sections.heading_kind(block), sections.printed_heading(block)), ("", ""))

    def test_the_bills_words_over_a_column_of_a_table_open_no_second_bill(self):  # 56K1951001
        bill = [(5, "nl", "WETSONTWERP"), (5, "fr", "PROJET DE LOI"), (5, "nl", "Artikel 1")]
        table = [(7, "und", "CONCORDANTIETABEL RICHTLIJN - WETSONTWERP"), (7, "und", "WETSONTWERP"), (7, "und", "Artikel 1. § 2"), (8, "und", "PROJET DE LOI")]
        self.assertEqual([(s.kind, s.start, s.end) for s in sections.read_sections(blocks(*bill, *table)).sections], [(sections.BILL, 0, 2), (sections.COORDINATION, 3, 6)])
        # a second bill does: by its number, or by the King's name behind it
        for more in ([(9, "nl", "WETSONTWERP (II)")], [(9, "nl", "WETSONTWERP"), (9, "nl", "FILIP, Koning der Belgen,")]):
            self.assertEqual([s.kind for s in sections.read_sections(blocks(*bill, *table[:1], (7, "und", "Artikel 1. § 2"), *more)).sections], [sections.BILL, sections.COORDINATION, sections.BILL])
        # a table before the bill does not hide the bill's own heading, also when its language is not known (56K1469001)
        rows = blocks(*table[:1], (7, "und", "Artikel 1. § 2"), (9, "und", "WETSONTWERP"), (9, "nl", "Artikel 1"))
        self.assertEqual([s.kind for s in sections.read_sections(rows).sections], [sections.COORDINATION, sections.BILL])

    def test_heading_kinds(self):
        for text, kind in (("VOORONTWERP VAN WET (1)", sections.DRAFT), ("Avant-projet de loi", sections.DRAFT), ("COMMENTAIRES DES ARTICLES", sections.COMMENTARY),
                           ("TOELICHTING BIJ DE ARTIKELEN VAN HET WETSONTWERP", sections.COMMENTARY), ("DÉVELOPPEMENTS", sections.MEMORANDUM),
                           ("PROPOSITION DE LOI", sections.BILL), ("ONTWERP VAN BIJZONDERE WET", sections.BILL), ("RIA formulier - v2 - oct. 2014", sections.IMPACT),
                           ("BIJLAGE 2", sections.ANNEX), ("Toelichting bij de artikelen", ""), ("Wetsontwerp", ""), ("ADVIES VAN DE GEGEVENSBESCHERMINGSAUTORITEIT", ""),
                           ("RAAD VAN STATE AFDELING WETGEVING\nADVIES 79.182/2-3 VAN 13 MEI 2026", sections.OPINION), ("CONSEIL D’ÉTAT, SECTION DE LÉGISLATION\nAVIS 79.182/2-3 VAN 13 MAI 2026", sections.OPINION),
                           ("ADVIES NR. 2.414", ""), ("RAAD VAN STATE AFDELING WETGEVING ADVIES", ""), ("RAAD VAN STATE AFDELING WETGEVING", ""), ("Raad van State, afdeling Wetgeving advies 79.182", ""),  # 56K0496001: another council's opinion
                           ("TOELICHTING BIJ DE ARTIKELEN " + "x" * 200, "")):
            with self.subTest(text=text):
                self.assertEqual(sections.heading_kind(B("b0", 3, "nl", text)), kind)


REPORT = [(1, "nl", "VERSLAG VAN DE TWEEDE LEZING"), (1, "fr", "RAPPORT DE LA DEUXIÈME LECTURE"), (1, "nl", "namens de commissie voor Sociale Zaken"),
          (3, "nl", "I. — PROCEDURE"), (3, "nl", "De commissie heeft de artikelen besproken."), (3, "fr", "I. — PROCÉDURE"),
          (5, "nl", "II. — ARTIKELSGEWIJZE BESPREKING EN\nSTEMMINGEN\nHOOFDSTUK 1\nAlgemene bepalingen\nArtikel 1\nOver dit artikel worden geen opmerkingen gemaakt.\n"
                    "Artikel 1 wordt eenparig aangenomen."),
          (5, "fr", "II. — DISCUSSION DES ARTICLES ET\nVOTES\nCHAPITRE 1ER\nDispositions générales\nArticle 1er\nCet article ne donne lieu à aucune observation.\n"
                    "Il est adopté à l’unanimité."),
          (5, "nl", "Art. 2\nMevrouw Mock c.s. dient amende-\nment nr. 4 (DOC 56 0007/005) in.\nAmendement nr. 4 wordt verworpen met 9 te-\ngen 6 stemmen en 2 onthoudingen.\n"
                    "Artikel 2 wordt aangenomen met 11 stem-\nmen tegen 1 en 2 onthoudingen."),
          (5, "fr", "Art. 2\nMme Mock et consorts présentent l’amen-\ndement n° 4 (DOC 56 0007/005).\nL’amendement n° 4 est rejeté par 9 voix contre 6 et\n2 abstentions.\n"
                    "L’article 2 est adopté par 11 voix contre une et 2 abstentions."),
          (6, "nl", "* * *\nHet gehele, aldus geamendeerde en wetgevingstechnisch verbeterde wetsontwerp wordt bij naamstemming aangenomen met 9 stemmen tegen 1.\n"
                    "Hebben voorgestemd: Cor Tester, Dan Mock."),
          (6, "nl", "De rapporteur,"), (6, "nl", "Cor TESTER"),
          (7, "und", "NOTA TER ATTENTIE VAN DE COMMISSIE VOOR SOCIALE ZAKEN"), (7, "und", "Art. 2"), (7, "und", "Men vervange het woord."), (7, "und", "Art. 9"),
          (7, "und", "Artikel 9 wordt best aangenomen in een andere vorm.")]


class OpinionBasisTests(SimpleTestCase):
    """The Council of State speaks of the preliminary draft. Its numbers are said, never set beside the bill's."""

    def basis(self, draft_divided: bool, bill_divided: bool):
        def text(divided):
            rows = []
            for language, word in (("nl", "HOOFDSTUK"), ("fr", "CHAPITRE")):
                rows += ([(5, language, f"{word} 1")] if divided else []) + [(5, language, "Artikel 1" if language == "nl" else "Article 1er"), (5, language, "Art. 2")]
                rows += ([(5, language, f"{word} 2")] if divided else []) + [(5, language, "Art. 3")]
            return rows
        rows = blocks(*text(draft_divided), *text(bill_divided))
        half = len(text(draft_divided))
        parts = [sections.Section(sections.OPINION, 0, 0), sections.Section(sections.DRAFT, 0, half - 1), sections.Section(sections.BILL, half, len(rows) - 1)]
        kinds = {sections.OPINION: 1, sections.DRAFT: 1, sections.BILL: 1}
        return discussion.opinion_basis(rows, parts, kinds, parts[0], [])

    def test_an_opinion_is_listed_only_even_when_the_draft_and_the_bill_print_alike(self):
        numbering, document, note = self.basis(True, True)
        self.assertEqual((numbering, document), ("preliminary-draft", None))
        self.assertIn("both print 3 article(s), in Dutch and in French, divided alike over their chapters", note)
        self.assertIn("shown beside no change", note)
        numbering, document, note = self.basis(False, False)
        self.assertEqual(document, None)
        self.assertNotIn("divided alike", note)

    def test_chapters_printed_in_only_one_of_the_two_texts_are_a_different_division(self):
        for draft_divided, bill_divided in ((True, False), (False, True)):
            with self.subTest(draft=draft_divided, bill=bill_divided):
                numbering, document, note = self.basis(draft_divided, bill_divided)
                self.assertEqual(document, None)
                self.assertIn("divide them differently over their chapters", note)
                self.assertNotIn("divided alike", note)


class ReportTests(SimpleTestCase):
    def test_parts_passages_and_vote_sentences_of_a_report_of_the_second_reading(self):
        rows = blocks(*REPORT)
        found = reports.read_report(rows)
        self.assertEqual((found.reading, found.reading_printed, found.refused), ("second", "VERSLAG VAN DE TWEEDE LEZING", ""))
        # The heading of a part stands on the first lines of a block that goes on with the chapter and the first article.
        self.assertEqual([(p.kind, p.numeral, p.title, p.start, p.end) for p in found.parts], [
            (reports.OTHER, "I", "I. — PROCEDURE / I. — PROCÉDURE", 3, 5),
            (reports.ARTICLES, "II", "II. — ARTIKELSGEWIJZE BESPREKING EN STEMMINGEN / II. — DISCUSSION DES ARTICLES ET VOTES", 6, 10)])
        self.assertEqual([(part, p.language, p.heading.printed, p.start_line) for part, p in found.passages],
                         [(1, "nl", "Artikel 1", 4), (1, "fr", "Article 1er", 4), (1, "nl", "Art. 2", 0), (1, "fr", "Art. 2", 0)])
        self.assertEqual([(passage, v.language, v.kind, v.sentence) for _, passage, v in found.votes], [
            (0, "nl", "article", "Artikel 1 wordt eenparig aangenomen."),
            (1, "fr", "unnamed", "Il est adopté à l'unanimité."),  # it speaks of what the sentence before it names
            # As printed: the hyphen of a word broken at a line end is kept ("te-gen"), and the sentence is read all the same.
            (2, "nl", "amendment", "Amendement nr. 4 wordt verworpen met 9 te-gen 6 stemmen en 2 onthoudingen."),
            (2, "nl", "article", "Artikel 2 wordt aangenomen met 11 stem-men tegen 1 en 2 onthoudingen."),
            (3, "fr", "amendment", "L'amendement n° 4 est rejeté par 9 voix contre 6 et 2 abstentions."),
            (3, "fr", "article", "L'article 2 est adopté par 11 voix contre une et 2 abstentions."),
            # About the text as a whole: under no article, wherever it is printed. The names printed after it are not read.
            (None, "nl", "text", "Het gehele, aldus geamendeerde en wetgevingstechnisch verbeterde wetsontwerp wordt bij naamstemming aangenomen met 9 stemmen tegen 1.")])
        # The note of the legal service behind the signature prints article headings of its own: counted, never read.
        self.assertEqual([(key, index) for key, _, index in found.notes], [("behind", 11)])  # the note points at the signature
        self.assertIn("2 article heading(s) stand behind the signature", found.notes[0][1])
        self.assertFalse(any("Tester" in v.sentence or "Mock" in v.sentence for _, _, v in found.votes))

    def test_a_report_that_names_no_reading_or_two(self):
        rows = blocks((1, "nl", "VERSLAG"), (1, "nl", "namens de commissie"), (2, "nl", "III. — STEMMINGEN"), (2, "nl", "Artikel 1"), (2, "nl", "Artikel 1 wordt aangenomen."))
        found = reports.read_report(rows)
        self.assertEqual((found.reading, [p.kind for p in found.parts], len(found.passages), len(found.votes)), ("", [reports.VOTES], 1, 1))
        self.assertEqual([key for key, _, _ in found.notes], ["unsigned"])
        both = reports.read_report(blocks((1, "nl", "VERSLAG VAN DE EERSTE LEZING"), (1, "nl", "VERSLAG VAN DE TWEEDE LEZING"), *[tuple(b)[1:4] for b in rows[2:]]))
        self.assertEqual((both.reading, [key for key, _, _ in both.notes][0]), ("", "reading"))

    def test_article_headings_outside_a_part_this_reader_reads_are_refused_not_read(self):
        rows = blocks((1, "nl", "VERSLAG"), (2, "nl", "II. — ALGEMENE BESPREKING"), (2, "nl", "Art. 2"), (2, "nl", "Artikel 2 wordt aangenomen."), (2, "nl", "De rapporteur,"))
        found = reports.read_report(rows)
        self.assertEqual((found.passages, found.votes), ([], []))
        self.assertIn("1 article heading(s) stand in it", found.refused)
        # Without any article heading there is nothing left unread: a note, not a refusal (a report on a resolution, a hearing).
        none = reports.read_report(blocks((1, "nl", "VERSLAG"), (2, "nl", "II. — ALGEMENE BESPREKING"), (2, "nl", "De minister antwoordt."), (2, "nl", "De rapporteur,")))
        self.assertEqual((none.refused, [key for key, _, _ in none.notes]), ("", ["no-discussion"]))
        one_page = reports.read_report(blocks((1, "nl", "VERSLAG"), (1, "nl", "ZIE DOC 56 1700/002")))
        self.assertEqual((one_page.refused, [key for key, _, _ in one_page.notes]), ("", ["no-text"]))
        mixed = reports.read_report(blocks((1, "nl", "VERSLAG"), (2, "nl", "II. — ALGEMENE BESPREKING"), (2, "nl", "Art. 9"), (2, "nl", "III. — STEMMINGEN"), (2, "nl", "Art. 2"),
                                           (2, "nl", "De rapporteur,")))
        self.assertEqual(([key for key, _, _ in mixed.notes], len(mixed.passages)), (["outside"], 1))

    def test_a_vote_sentence_before_an_article_heading_in_the_same_block_is_kept_under_its_own_passage(self):
        block = B("b0", 5, "nl", "Artikel 2 wordt eenparig aangenomen.\nArt. 3\nOver dit artikel worden geen opmerkingen gemaakt.\nArtikel 3 wordt eenparig aangenomen.")
        self.assertEqual([(v.line, v.sentence) for v in reports.block_votes([block], 0, 1, set())],
                         [(0, "Artikel 2 wordt eenparig aangenomen."), (2, "Artikel 3 wordt eenparig aangenomen.")])  # line: where its stretch starts
        rows = blocks((1, "nl", "VERSLAG"), (2, "nl", "III. — STEMMINGEN"), (2, "nl", "Art. 2\nOver dit artikel worden geen opmerkingen gemaakt."), (2, "nl", block.text),
                      (2, "nl", "Art. 4\nArtikel 4 wordt eenparig aangenomen.\nArt. 5\nArtikel 5 wordt eenparig aangenomen."), (2, "nl", "De rapporteur,"))
        found = reports.read_report(rows)
        self.assertEqual([found.passages[k][1].heading.printed if k is not None else None for _, k, _ in found.votes], ["Art. 2", "Art. 3", "Art. 4", "Art. 5"])
        self.assertEqual([v.sentence[:9] for _, _, v in found.votes], ["Artikel 2", "Artikel 3", "Artikel 4", "Artikel 5"])

    def test_vote_sentences_of_a_resolution_are_read_under_their_heading(self):
        # A report on a resolution: its votes stand under "BESPREKING VAN EN STEMMING OVER DE CONSIDERANSEN EN DE VERZOEKEN".
        rows = blocks((1, "nl", "VERSLAG"), (2, "nl", "II. — ALGEMENE BESPREKING"), (2, "nl", "De minister antwoordt."),
                      (2, "nl", "III. — BESPREKING VAN EN STEMMING OVER DE CONSIDERANSEN EN DE VERZOEKEN"),
                      (2, "nl", "Amendement nr. 1 wordt aangenomen met 11 stemmen en 1 onthouding.\nConsiderans A wordt eenparig aangenomen."), (2, "nl", "De rapporteur,"))
        found = reports.read_report(rows)
        self.assertEqual((found.refused, [(found.parts[n].kind, k) for n, k, _ in found.votes]), ("", [("votes", None), ("votes", None)]))
        self.assertEqual([key for key, _, _ in found.notes], [])

    def test_what_is_a_vote_sentence_and_what_is_not(self):
        for sentence, language, kind in (
                ("De artikelen 7 en 8 worden achtereenvolgens eenparig aangenomen.", "nl", "article"),
                ("Amendement nr. 2 en het aldus gewijzigde artikel 3 worden achtereenvolgens eenparig aangenomen.", "nl", "amendment"),
                ("Het aldus geamendeerde artikel 4 wordt aangenomen met 10 stemmen en 4 onthoudingen.", "nl", "article"),
                ("Dit artikel, dat de bevoegdheidsgrondslag bevat, wordt eenparig aangenomen.", "nl", "article"),
                ("Amendement nr. 12 tot vervanging van artikel 2 wordt ingetrokken.", "nl", "amendment"),
                ("Het opschrift wordt eenparig aangenomen.", "nl", "text"),
                ("Les articles 2 à 6 sont successivement adoptés par 14 voix et trois abstentions.", "fr", "article"),
                ("Les amendements nos 3 et 4 sont successivement rejetés par 9 voix contre 4.", "fr", "amendment"),
                ("L'ensemble de la proposition de loi, telle qu'elle a été modifiée, est adopté, par vote nominatif, par 12 voix contre 4.", "fr", "text"),
                ("Ils sont successivement adoptés par 10 voix contre 4.", "fr", "unnamed"),
                ("Het wordt eenparig aangenomen.", "nl", "unnamed")):
            with self.subTest(sentence=sentence):
                self.assertEqual(reports.read_vote(sentence, language), kind)
        for sentence, language in (("De heer Tester verwijst naar de wijzigingen die recent door de Kamer werden aangenomen.", "nl"),
                                   ("Mevrouw Mock vraagt of artikel 5 zal worden aangenomen.", "nl"),
                                   ("Mme Mock précise que les amendements sont antérieurs à la réglementation adoptée entretemps.", "fr"),
                                   ("Artikel 5 wordt besproken.", "nl"), ("Artikel 1 wordt eenparig aangenomen.", "de"),
                                   ("Artikel 5 wordt aangenomen " + "en nog eens " * 80 + "aangenomen.", "nl")):
            with self.subTest(sentence=sentence):
                self.assertIsNone(reports.read_vote(sentence, language))

    def test_sentences_are_cut_at_their_end_and_not_at_an_abbreviation(self):
        self.assertEqual(reports.sentences("De heer Tester dient amendement nr. 3 (DOC 56 0007/002) in. Het strekt ertoe art. 5 te wijzigen. * * * Het geheel wordt aangenomen."),
                         ["De heer Tester dient amendement nr. 3 (DOC 56 0007/002) in.", "Het strekt ertoe art. 5 te wijzigen.", "Het geheel wordt aangenomen."])
        self.assertEqual(reports.sentences("M. Tester présente l'amendement n° 150, qui vise à supprimer l'article 57, § 1. L'amendement n° 150 est rejeté."),
                         ["M. Tester présente l'amendement n° 150, qui vise à supprimer l'article 57, § 1.", "L'amendement n° 150 est rejeté."])

    def test_modules_state_their_versions(self):
        self.assertEqual((passages.PASSAGES_VERSION, sections.SECTIONS_VERSION, reports.REPORTS_VERSION), ("passages-0.5", "sections-0.5", "reports-0.7"))


class OpinionEndTests(SimpleTestCase):
    """Where a passage of an opinion of the Council of State ends, and whose articles its headings number. The lines
    are those of 56K0288001, 56K0768001 and 56K1822001 as the stored text holds them."""

    def cut(self, *rows, opinion=True):
        all_blocks = blocks(*rows)
        found = find_passages(all_blocks, 0, len(all_blocks) - 1, opinion=opinion)
        return all_blocks, found, {f"{p.heading.printed}": printed(all_blocks, p) for p in found}

    def test_a_sub_heading_in_small_capitals_ends_the_passage_in_the_middle_of_a_block(self):
        rows = ((1, "nl", "Artikel 20\n8. Het aantal dagen moet worden bepaald waarna\nhet samenwerkingsakkoord in werking treedt.\n"
                          "onderzoek Van de Voorontwerpen Van wet en Van decreet\nVoorontwerp Van decreet Van de VlaaMse geMeenschap\n9. In het opschrift."),
                (1, "fr", "Article 20\n8. On précisera le nombre de jours.\naVant-projet de décret de la coMMunauté FlaMande\n9. La date sera insérée."))
        _, _, held = self.cut(*rows)
        self.assertEqual(held["Artikel 20"], ["Artikel 20\n8. Het aantal dagen moet worden bepaald waarna\nhet samenwerkingsakkoord in werking treedt."])
        self.assertEqual(held["Article 20"], ["Article 20\n8. On précisera le nombre de jours."])

    def test_sub_headings_of_one_block_and_signatures_end_the_passage(self):
        for block in ("Slotopmerking", "slotoPMerkinGen", "Bijlage", "Algemeen", "Voorontwerp Van wet", "B. samenwerkinGsakkoorD", "inwerkinGtredinG",
                      "Afdeling 3 van hoofdstuk 2 van het voorontwerp - algemeen", "onDerzoek Van De VoorontwerPen Van wet,\nVan Decreet en Van orDonnantie",
                      "hoofDstuk 2. Wijzigingen Van het Wetboek Van\nstrafVorDering", "De griffier,", "De griffier,\nDe voorzitter,", "*",
                      "Sous-section 4 de la section 3 du chapitre 2 - généralités"):
            with self.subTest(block=block):
                _, _, held = self.cut((1, "nl", "Artikel 5\n1. Men schrijve dit."), (1, "nl", block), (1, "nl", "2. Wat volgt."))
                self.assertEqual(held["Artikel 5"], ["Artikel 5\n1. Men schrijve dit."])

    def test_the_same_words_in_a_sentence_end_nothing(self):
        for block in ("Zoals blijkt uit het\nvoorontwerp van wet dat aan de\nRaad van State is voorgelegd.", "De griffier, die de zitting bijwoont, stelt vast.",
                      "Het verdrag *\nbepaalt dit.", "Dat volgt uit het\nsamenwerkingsakkoord", "overeenkomst\nwaarvan sprake is.",
                      "Men verwijst naar het\nonderzoek Van het VoorontwerP",
                      "Dit geldt ook voor de\nVoorontwerp van wet\ntot wijziging van de wet."):
            with self.subTest(block=block):
                _, _, held = self.cut((1, "nl", "Artikel 5\n1. Men schrijve dit."), (1, "nl", block))
                self.assertEqual(held["Artikel 5"], ["Artikel 5\n1. Men schrijve dit.", block])

    def test_a_line_that_ends_on_a_colon_is_no_sub_heading(self):
        block, = blocks((1, "nl", "Dat staat vast.\nTitel 2 – Hoofdstuk 2:"))
        self.assertEqual(passages.opinion_lines(block), [])

    def test_a_commentary_and_a_report_are_cut_as_before(self):
        rows = ((1, "nl", "Artikel 5\nDit artikel behoeft geen commentaar."), (1, "nl", "Algemeen"), (1, "nl", "De griffier,"))
        _, _, held = self.cut(*rows, opinion=False)
        self.assertEqual(held["Artikel 5"], ["Artikel 5\nDit artikel behoeft geen commentaar.", "Algemeen", "De griffier,"])

    def test_a_sub_heading_of_undetermined_language_ends_both_passages(self):
        _, _, held = self.cut((1, "nl", "Artikel 5\n1. Men schrijve dit."), (1, "fr", "Article 5\n1. On écrira ceci."), (1, "und", "Général"),
                              (1, "nl", "Nog over artikel 5."))
        self.assertEqual(held["Artikel 5"], ["Artikel 5\n1. Men schrijve dit."])
        self.assertEqual(held["Article 5"], ["Article 5\n1. On écrira ceci."])

    def test_a_closing_asterisk_of_nine_points_ends_the_passage(self):
        all_blocks = blocks((72, "nl", "Artikel 3\n1. Men schrijve dit."), (72, "und", "*"), (72, "nl", "Wat volgt."))
        all_blocks[1] = all_blocks[1]._replace(top=390.0, bottom=399.0)
        found = find_passages(all_blocks, 0, 2, opinion=True)
        self.assertEqual(printed(all_blocks, found[0]), ["Artikel 3\n1. Men schrijve dit."])

    def test_a_footnote_mark_at_the_foot_of_a_page_ends_nothing(self):
        all_blocks = blocks((72, "nl", "Artikel 3\nDe gemachtigden hebben aangegeven:"), (72, "und", "*"), (73, "nl", "Het voorstel is verantwoord."))
        all_blocks[1] = all_blocks[1]._replace(top=682.0, bottom=686.7)
        found = find_passages(all_blocks, 0, 2, opinion=True)
        self.assertEqual(printed(all_blocks, found[0]), ["Artikel 3\nDe gemachtigden hebben aangegeven:", "*", "Het voorstel is verantwoord."])

    def test_headings_that_run_on_in_lower_case_end_the_passage(self):
        above = "Men schrijve dit."
        for block in ("exaMen des aVant-projets de loi et de décrets\naVant-projet de décret de la coMMunauté FlaMande\n9. La date.",
                      "titeL 8 – justitie\nenig HooFdstuk – BekRacHtiging van Het BesLuit\nvan 12 decemBeR 2024",
                      "TITRE 8 – JUSTICE\ncHapitRe unique – conFiRmation de L’aRRêté RoyaL",
                      "aFDeling 9 – wijziging van De wet van 22 apRil 2019 inzake De\nkwaliteitsvolle pRaktijkvoeRing\nOver deze afdeling zijn geen opmerkingen te maken.",
                      "Section 4. ‑ Modifications de la loi\ndu 28 décembre 2011\nCette section n’appelle aucune observation.",
                      "Hoofstuk 3 – Diverse bepalingen", "*\nDe griffier,\nDe voorzitter,",
                      "La poRtée De l’aVant-pRojet",
                      "tekst Van het saMenwerkingsakkoorD tussen De staat"):
            with self.subTest(block=block):
                _, _, held = self.cut((1, "nl", f"Artikel 5\n{above}\n{block}"))
                self.assertEqual(held["Artikel 5"], [f"Artikel 5\n{above}"])

    def test_a_signature_title_is_printed_with_a_capital(self):
        _, _, held = self.cut((1, "nl", "Artikel 5\nHij wordt bijgestaan door\nde voorzitter,\nvan het comité."))
        self.assertEqual(held["Artikel 5"], ["Artikel 5\nHij wordt bijgestaan door\nde voorzitter,\nvan het comité."])

    def numbering_the_agreement(self, *rows):
        all_blocks, found, _ = self.cut(*rows)
        return passages.under_agreement(all_blocks, 0, len(all_blocks) - 1, found)

    def test_article_headings_under_the_examination_of_an_agreement_number_the_agreement(self):
        article = ((1, "nl", "Artikel 1\n6. In artikel 1 staat dit."), (1, "fr", "Article 1er\n6. L’article 1er dit ceci."))
        for heading in ("tekst Van het saMenwerkingsakkoorD", "onDerzoek Van De oVereenkomSt", "onderzoek Van het Verdrag", "B. samenwerkinGsakkoorD",
                        "onDerzoek Van het Voorontwerp Van wet en De tekSt Van De oVereenkomSt", "tekst Van het saMenwerkingsakkoorD\nAanhef"):
            with self.subTest(heading=heading):
                self.assertEqual(self.numbering_the_agreement((1, "nl", heading), article[0]), 1)
        self.assertEqual(self.numbering_the_agreement((1, "nl", "Onderzoek van de Overeenkomst"), (1, "fr", "Examen de l’Accord"), *article), 2)

    def test_article_headings_under_the_draft_again_or_under_no_sub_heading_keep_the_draft(self):
        article = (1, "nl", "Artikel 3\n2. In het voorontwerp staat dit.")
        for above in ((), ((1, "nl", "onDerzoek Van De oVereenkomst"), (1, "nl", "onDerzoek Van het VoorontwerP")),
                      ((1, "nl", "onDerzoek Van De oVereenkomst"), (1, "nl", "Voorontwerp Van instemminGswet")),
                      ((1, "nl", "onderzoek Van de inStemmingSwet"),), ((1, "nl", "Voorontwerp van wet houdende instemming met het akkoord"),),
                      ((1, "nl", "Zie het verdrag van de Raad van Europa."),),
                      ((1, "fr", "Examen de l’avant-projet de loi portant assentiment au protocole"),),
                      ((1, "nl", "tekst Van De inStemmingSwet bij het akkoorD"),),
                      ((1, "nl", "onDerzoek Van het VoorontwerP Van wet tot uitVoering Van het saMenwerkingsakkoorD"),)):
            with self.subTest(above=above):
                self.assertEqual(self.numbering_the_agreement(*above, article), 0)
