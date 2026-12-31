"""Lines in capitals, annexes, tables and paragraphs across both columns on an amendment sheet (amendments-0.7, plan item AMD-4).

Each test rebuilds, with invented wording, a layout seen on a real sheet of legislature 56; the sheet is named in the test.
"""
from django.test import SimpleTestCase

from legislation.amendments import read_sheet

from .test_amendment_reader import LEFT, RIGHT, Sheet

HEAD = ("Nr. 1 van de heer Tester", "N° 1 de M. Tester")
TARGET = ("Art. 3", "Art. 3")
DELETE = ("Dit artikel weglaten.", "Supprimer cet article.")
WHY = (("VERANTWOORDING", "JUSTIFICATION"), ("Omdat het beter is.", "Parce que c’est mieux."))
WIDE = (48.0, 547.0)
NAMES = "Jan Tester (N-VA)"


def start(*rows, head=HEAD, target=TARGET):
    return Sheet().rows(head, target, *rows)


def roles(am, language):
    return "".join(p.role[0] for p in am.parts if p.language == language and p.role != "heading")


def keys(found):
    return [n.key for n in found.notes]


def next_page(sheet, since):
    for b in sheet.blocks[since:]:
        b.page += 1
    return sheet


class CapitalsTests(SimpleTestCase):
    def test_capitals_that_go_on_with_a_sentence_are_no_heading(self):  # 56K0854012: the name of a ministry
        row = ("Sectie 14 – FOD\nBUITENLANDSE ZAKEN,\nBUITENLANDSE HANDEL EN\nSAMENWERKING, het bedrag vervangen.",
               "Section 14 – SPF\nAFFAIRES ÉTRANGÈRES,\nCOMMERCE EXTÉRIEUR ET\nCOOPÉRATION, remplacer le montant.")
        am = read_sheet(start(row, *WHY).blocks).amendments[0]
        self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "tij", "tij"))

    def test_a_heading_the_reader_does_not_know_is_still_refused(self):
        am = read_sheet(start(DELETE, ("ALGEMENE BESCHOUWING", "CONSIDÉRATION GÉNÉRALE"), *WHY).blocks).amendments[0]
        self.assertIn("a line in capitals at", am.not_read)

    def test_forms_of_the_justification_heading(self):  # 56K1378035, 56K0743003, 56K1360003, 56K1508003
        for pair in ((".VERANTWOORDING", ".JUSTIFICATION"), ("VERANTWOORDING", "VERANTWOORDING"), ("TOELICHTING", "REMARQUE"),
                     ("VERANTWOORDING\n(AMENDEMENTEN NRS. 9 TOT 12)", "JUSTIFICATION\n(AMENDEMENTS NOS 9 À 12)")):
            with self.subTest(pair):
                am = read_sheet(start(DELETE, pair, WHY[1]).blocks).amendments[0]
                self.assertEqual((am.not_read, roles(am, "nl")[:3], roles(am, "fr")[:3]), ("", "tij", "tij"))

    def test_a_chapter_in_capitals_under_the_article_is_a_target(self):  # 56K0963031
        rows = (("HOOFDSTUK 3 (NIEUW)", "CHAPITRE 3 (NOUVEAU)"), ("Een hoofdstuk 3 invoegen, luidende:", "Insérer un chapitre 3, rédigé comme suit:"),
                ("“Hoofdstuk 3. Een.”", "“Chapitre 3. Un.”"))
        am = read_sheet(start(*rows, *WHY).blocks).amendments[0]
        self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "ttipj", "ttipj"))

    def test_a_justification_heading_under_an_unfinished_line(self):
        row = ("Dit artikel weglaten\nVERANTWOORDING\nOmdat het beter is.", "Supprimer cet article\nJUSTIFICATION\nParce que c’est mieux.")
        am = read_sheet(start(row).blocks).amendments[0]
        self.assertEqual((am.not_read, am.text("nl", "instruction"), am.text("nl", "justification")), ("", "Dit artikel weglaten", "Omdat het beter is."))

    def test_an_unknown_heading_under_an_unfinished_line_is_refused(self):
        row = ("Dit artikel weglaten\nALGEMENE BESCHOUWING\nIets.", "Supprimer cet article\nCONSIDÉRATION GÉNÉRALE\nAutre.")
        self.assertIn("a line in capitals at", read_sheet(start(row, *WHY).blocks).amendments[0].not_read)

    def test_remarque_inside_quoted_wording_is_wording(self):
        rows = (("Het artikel vervangen als volgt:", "Remplacer l’article par ce qui suit:"), ("“Een.\nOPMERKING\nTwee.”", "“Un.\nREMARQUE\nDeux.”"))
        am = read_sheet(start(*rows, *WHY).blocks).amendments[0]
        self.assertEqual((am.not_read, roles(am, "fr"), am.text("fr", "proposed")), ("", "tipj", "“Un.\nREMARQUE\nDeux.”"))

    def test_quoted_capitals_are_wording(self):
        rows = (("Het opschrift vervangen als volgt:", "Remplacer l’intitulé par ce qui suit:"), ("“HOOFDSTUK 2. EEN”", "“CHAPITRE 2. UN”"))
        am = read_sheet(start(*rows, *WHY).blocks).amendments[0]
        self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "tipj", "tipj"))


class ColumnTests(SimpleTestCase):
    def test_the_lines_of_both_columns_in_one_paragraph(self):  # 56K0671002, 56K1379005
        for name, text in {
            "Dutch first": "VERANTWOORDING\nJUSTIFICATION\nZie amendement nr. 2.\nVoir l’amendement n° 2.",
            "French first": "JUSTIFICATION\nVERANTWOORDING\nVoir l’amendement n° 2.\nZie amendement nr. 2.",
        }.items():
            with self.subTest(name):
                am = read_sheet(start(DELETE).single(text, WIDE).single(NAMES).blocks).amendments[0]
                self.assertEqual((am.not_read, am.text("nl", "justification"), am.text("fr", "justification")), ("", "Zie amendement nr. 2.", "Voir l’amendement n° 2."))
                self.assertEqual([s[0] for s in am.signatures], [NAMES])

    def test_the_names_under_both_columns_at_the_end_of_such_a_paragraph(self):
        text = f"VERANTWOORDING\nJUSTIFICATION\nZie amendement nr. 2.\nVoir l’amendement n° 2.\n{NAMES}"
        am = read_sheet(start(DELETE).single(text, WIDE).blocks).amendments[0]
        self.assertEqual((am.not_read, [s[0] for s in am.signatures], am.text("fr", "justification")), ("", [NAMES], "Voir l’amendement n° 2."))

    def test_the_same_words_twice(self):  # 56K0785003, 56K1536002
        for text in ("Art. 3\nArt. 3",):
            sheet = Sheet().rows(HEAD).single(text, WIDE).rows(DELETE, *WHY)
            am = read_sheet(sheet.blocks).amendments[0]
            self.assertEqual((am.not_read, am.text("nl", "target"), am.text("fr", "target")), ("", "Art. 3", "Art. 3"))

    def test_two_titles_of_which_one_proves_its_language(self):  # 56K1112002
        am = read_sheet(start(DELETE, *WHY[:1]).single("Gegevensbescherming\nProtection des données", WIDE).rows(WHY[1]).blocks).amendments[0]
        self.assertEqual((am.not_read, am.text("nl", "justification").split("\n")[0], am.text("fr", "justification").split("\n")[0]), ("", "Gegevensbescherming", "Protection des données"))

    def test_columns_of_different_length_are_not_divided(self):
        head = "VERANTWOORDING\nJUSTIFICATION\n"
        for text in ("Zie de uitleg van het amendement\nVoir la justification de la loi.\nnr. 2, dat door hem is ingediend\nen dat hetzelfde beoogt.",
                     "Zie de uitleg van het amendement.\nVoir la justification\nde l’amendement n° 2 de M. Tester\nqui poursuit le même but."):
            with self.subTest(text):
                am = read_sheet(start(DELETE).single(head + text, WIDE).single(NAMES).blocks).amendments[0]
                self.assertIn("runs across both columns", am.not_read)

    def test_lines_whose_language_is_not_proved_are_not_divided(self):
        for text in ("Begroting 2026\nKrediet 100", "Zie amendement nr. 2.\nOmdat het beter is.", "Het bedrag vervangen door\n“100 miljoen euro”.", "Artikel 4 weglaten.\nHet derde lid vervangen.",
                     "Dit artikel weglaten.\nSupprimer cet article.\nVERANTWOORDING\nJUSTIFICATION\nZie nr. 2."):
            with self.subTest(text):
                am = read_sheet(start().single(text, WIDE).rows(DELETE, *WHY).blocks).amendments[0]
                self.assertIn("runs across both columns", am.not_read)


class AnnexTests(SimpleTestCase):
    annex = (("Bijlage bij amendement nr. 1", "Annexe à l’amendement n° 1"), ("Voorstel tot herziening van artikel 93", "Proposition de révision de l’article 93"),
             ("De indieners willen dit.", "Les auteurs veulent cela."), ("VOORSTEL", "PROPOSITION"), ("Enig artikel", "Article unique"),
             ("Artikel 93 wordt vervangen als volgt:", "L’article 93 est remplacé par ce qui suit:"), ("“Een.”", "“Un.”"))

    def test_a_proposal_annexed_to_the_amendment(self):  # 56K1480002, 56K1480006
        am = read_sheet(start(DELETE, *self.annex, *WHY).blocks).amendments[0]
        self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "tiaaaaaaaj", "tiaaaaaaaj"))

    def test_the_last_change_of_the_amendment_behind_the_annex(self):  # 56K1480006 no. 20
        last = ("3° in bijlage VI, het eerste lid doen vervallen.", "3° dans l’annexe VI, supprimer l’alinéa 1er.")
        am = read_sheet(start(DELETE, *self.annex, last, *WHY).blocks).amendments[0]
        self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "tiaaaaaaaij", "tiaaaaaaaij"))

    def test_the_last_changes_are_told_from_the_list_of_the_proposal(self):  # 56K1480006 no. 23: "doen" over "vervallen"
        first = ("1° het eerste lid weglaten;", "1° supprimer l’alinéa 1er;")
        two = ("2° in bijlage V, het eerste lid doen\nvervallen;", "2° dans l’annexe V, supprimer\nl’alinéa 1er;")
        three = ("3° in bijlage VI, het tweede lid weglaten.", "3° dans l’annexe VI, supprimer l’alinéa 2.")
        for name, rows, expected in (("two", (two, three), "ii"), ("a list from 1°", (first, two, three), "aaa")):
            with self.subTest(name):
                am = read_sheet(start(DELETE, *self.annex, *rows, *WHY).blocks).amendments[0]
                self.assertEqual((am.not_read, roles(am, "nl")[9:-1], roles(am, "fr")[9:-1]), ("", expected, expected))

    def test_forms_of_the_justification_heading_behind_the_proposal(self):
        for pair in (("Verantwoording", "Justification"), ("VERANTWOORDING", "VERANTWOORDING"), (".VERANTWOORDING", ".JUSTIFICATION")):
            with self.subTest(pair):
                am = read_sheet(start(DELETE, *self.annex, pair, WHY[1]).blocks).amendments[0]
                self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "tiaaaaaaaj", "tiaaaaaaaj"))

    def test_an_annex_without_the_line_voorstel_is_refused(self):
        am = read_sheet(start(DELETE, *self.annex[:3], *WHY).blocks).amendments[0]
        self.assertIn("does not begin with a line “VOORSTEL”", am.not_read)

    def test_a_minister_signs_under_the_annex(self):
        names = ("De minister van Justitie,\nAnn Example", "La ministre de la Justice,\nAnn Example")
        am = read_sheet(start(DELETE, *WHY, *self.annex, names).blocks).amendments[0]
        self.assertEqual((am.not_read, len(am.signatures), roles(am, "nl")), ("", 2, "tijaaaaaaa"))

    def test_an_instruction_that_puts_the_annex_in_place_is_not_read(self):  # 56K0651002
        sheet = start(("Bijlage 2 vervangen door de\nbijgevoegde bijlage.", "Remplacer l’annexe 2 par l’annexe\nci-jointe."), *WHY).single(NAMES)
        since = len(sheet.blocks)
        found = read_sheet(next_page(sheet.rows(("Een brief.", "Une lettre.")), since).blocks)
        self.assertIn("puts an annex in place", found.amendments[0].not_read)
        for nl, attached in {"De tabel vervangen door de tabel gevoegd als bijlage bij dit amendement.": True, "De tabel die bij dit amendement is gevoegd invoegen.": True,
                             "De tabel gevoegd bij het wetsontwerp weglaten.": False}.items():
            with self.subTest(nl):
                sheet = start((nl, "Supprimer le tableau."), *WHY).single(NAMES)
                since = len(sheet.blocks)
                found = read_sheet(next_page(sheet.rows(("Een brief.", "Une lettre.")), since).blocks)
                self.assertEqual("puts an annex in place" in found.amendments[0].not_read, attached)

    def test_more_names_over_the_page_are_signatures(self):
        for name, add, count in (("across", lambda s: s.single("An Mock (PS)\nBob Mock (MR)", WIDE), 3),
                                 ("a minister", lambda s: s.rows(("De minister van Begroting,\nBob Example", "Le ministre du Budget,\nBob Example")), 3)):
            with self.subTest(name):
                sheet = start(DELETE, *WHY).single(NAMES, WIDE)
                since = len(sheet.blocks)
                am = read_sheet(next_page(add(sheet), since).blocks).amendments[0]
                self.assertEqual((am.not_read, len(am.signatures), keys(am)), ("", count, []))

    def test_a_misprinted_heading_over_the_page_is_no_annex(self):
        for rows in ((("Nr. 2 vn de heer Tester", "N° 2 dde M. Tester"), ("Art. 4", "Art. 4")), (("Art. 4 (nieuw)", "Art. 4 (nouveau)"),)):
            with self.subTest(rows):
                sheet = start(DELETE, *WHY).single(NAMES)
                since = len(sheet.blocks)
                found = read_sheet(next_page(sheet.rows(*rows, DELETE, *WHY).single(NAMES), since).blocks)
                self.assertIn("reads like the beginning of another amendment", found.amendments[0].not_read)

    def test_names_in_one_column_do_not_close_the_other(self):
        sheet = start(DELETE, WHY[0], ("Eerste deel.\nJan Tester (N-VA)", "Première partie."))
        since = len(sheet.blocks)
        found = read_sheet(next_page(sheet.rows(("Tweede deel.", "Deuxième partie.")).single(NAMES), since).blocks)
        self.assertIn("follows the names", found.amendments[0].not_read)

    def test_a_change_that_belongs_to_nobody_for_sure_is_refused(self):
        for name, rows in {"numbers that differ": (("2° in bijlage V, het lid weglaten.", "3° dans l’annexe V, supprimer l’alinéa."),),
                           "one column": (("3° in bijlage VI, het lid weglaten.", "Encore."),),
                           "points under it": (("3° in bijlage V, de volgende wijzigingen aanbrengen:", "3° dans l’annexe V, apporter les modifications suivantes:"),
                                               ("a) het lid weglaten.", "a) supprimer l’alinéa."))}.items():
            with self.subTest(name):
                self.assertIn("stands between the proposal and the justification", read_sheet(start(DELETE, *self.annex, *rows, *WHY).blocks).amendments[0].not_read)

    def test_one_column_that_goes_on_over_the_page_is_no_annex(self):  # 56K1378029 no. 6
        sheet = start(DELETE, *WHY).single(NAMES)
        since = len(sheet.blocks)
        am = read_sheet(next_page(sheet.rows((None, "Et parce que la phrase continue.")), since).blocks).amendments[0]
        self.assertEqual((am.not_read, keys(am), roles(am, "fr")), ("", [], "tijj"))

    def test_an_amendment_behind_an_annex_under_an_unknown_heading_is_told(self):
        sheet = start(DELETE, *WHY).single(NAMES)
        since = len(sheet.blocks)
        found = read_sheet(next_page(sheet.rows(("2. Van de heer Tester", "2. De M. Tester"), ("Art. 4", "Art. 4"), DELETE, *WHY), since).blocks)
        self.assertEqual((keys(found), found.state), (["behind-annex"], "part"))

    def test_the_annex_of_another_amendment_opens_no_annex(self):
        rows = (("Bijlage bij amendement nr. 7", "Annexe à l’amendement n° 7"),) + self.annex[1:]
        am = read_sheet(start(DELETE, *rows, *WHY).blocks).amendments[0]
        self.assertNotIn("a", roles(am, "nl"))

    def test_an_annex_behind_the_names_on_a_later_page(self):  # 56K0963005, 56K1243003
        sheet = start(DELETE, *WHY).single(NAMES)
        since = len(sheet.blocks)
        sheet.rows(("ADVIES VAN DE RAAD VAN STATE", "AVIS DU CONSEIL D’ÉTAT"), ("De Raad zegt dit.", "Le Conseil dit cela.")).single("A\t1\t2", WIDE)
        found = read_sheet(next_page(sheet, since).blocks)
        am = found.amendments[0]
        self.assertEqual((am.not_read, roles(am, "nl"), keys(am), am.notes[0].anchor), ("", "tij", ["annex-1"], sheet.blocks[since].anchor))
        self.assertIn("“ADVIES VAN DE RAAD VAN STATE”", am.notes[0].message)

    def test_text_behind_the_names_on_the_same_page_is_still_refused(self):
        am = read_sheet(start(DELETE, *WHY).single(NAMES).rows(("Nog een zin.", "Encore une phrase.")).blocks).amendments[0]
        self.assertIn("follows the names", am.not_read)

    def test_the_next_amendment_on_a_later_page_is_no_annex(self):
        sheet = start(DELETE, *WHY).single(NAMES)
        since = len(sheet.blocks)
        sheet.rows(("Nr. 2 van de heer Tester", "N° 2 de M. Tester"), ("Art. 4", "Art. 4"), DELETE, *WHY).single(NAMES)
        found = read_sheet(next_page(sheet, since).blocks)
        self.assertEqual([(a.number, a.not_read, keys(a), roles(a, "nl")) for a in found.amendments], [(1, "", [], "tij"), (2, "", [], "tij")])

    def test_an_amendment_behind_an_annex_is_read(self):
        sheet = start(DELETE, *WHY).single(NAMES)
        since = len(sheet.blocks)
        sheet.rows(("Een brief.", "Une lettre."), ("Nr. 2 van de heer Tester", "N° 2 de M. Tester"), ("Art. 4", "Art. 4"), DELETE, *WHY).single(NAMES)
        found = read_sheet(next_page(sheet, since).blocks)
        self.assertEqual([(a.number, a.not_read, keys(a), roles(a, "nl")) for a in found.amendments], [(1, "", ["annex-1"], "tij"), (2, "", [], "tij")])

    def test_annexes_to_all_amendments_end_the_reading(self):  # 56K1480002
        sheet = start(DELETE, *WHY).rows(("Bijlagen bij het geheel van de amendementen", "Annexes à l’ensemble des amendements"), ("EEN", "UN"), ("Twee.", "Deux."))
        found = read_sheet(sheet.blocks)
        self.assertEqual((found.amendments[0].not_read, roles(found.amendments[0], "nl"), keys(found)), ("", "tij", ["annex-to-all"]))
        signed = start(DELETE, *WHY).single(NAMES)
        since = len(signed.blocks)
        found = read_sheet(next_page(signed.rows(("Bijlagen bij het geheel van de amendementen", "Annexes à l’ensemble des amendements"), ("Twee.", "Deux.")), since).blocks)
        self.assertEqual((keys(found.amendments[0]), keys(found), found.state), ([], ["annex-to-all"], "part"))


    def test_every_document_of_an_annex_is_named(self):  # 56K0963005
        sheet = start(DELETE, *WHY).single(NAMES)
        for page, title in enumerate(("ADVIES VAN DE RAAD", "Tabel 3 toont dat de kosten dalen.", "Avis n° 36/2025 du 21 mai"), 2):
            sheet.single(title, WIDE)
            sheet.blocks[-1].page = page
        am = read_sheet(sheet.blocks).amendments[0]
        self.assertEqual((am.not_read, keys(am)), ("", ["annex-1"]))
        self.assertIn("to page 4, the sheet prints an annex (“ADVIES VAN DE RAAD”; from ", am.notes[0].message)
        self.assertIn("“Avis n° 36/2025 du 21 mai”); it was not read", am.notes[0].message)


class SameRoleTests(SimpleTestCase):
    """The two languages of an amendment say the same: a paragraph has one role in both, whatever the line ends."""

    def read(self, nl, fr):
        return read_sheet(start((nl, fr), *WHY).single(NAMES).blocks).amendments[0]

    def test_wording_that_closes_the_paragraph_is_wording_in_both(self):  # 56K1619005, 56K1334002
        am = self.read("Dat lid aanvullen met de volgende zin: “De\nbestanden worden verwijderd.”", "Compléter cet alinéa par la phrase suivante:\n“Les fichiers sont supprimés.”")
        self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr"), am.notes), ("", "tipj", "tipj", []))
        self.assertEqual((am.text("nl", "instruction"), am.text("nl", "proposed")), ("Dat lid aanvullen met de volgende zin:", "“De\nbestanden worden verwijderd.”"))

    def test_quoted_words_inside_an_instruction_are_no_wording_in_either(self):  # 56K0183002, 56K1065003
        for nl, fr in (("De zin luidende “De persoon beslist.” weglaten.", "Supprimer la phrase rédigée comme suit:\n“La personne décide.”."),
                       ("Het opschrift aanvullen met de woorden:\n“voor 2025”.", "Compléter l’intitulé par les mots “pour 2025”.")):
            with self.subTest(nl):
                am = self.read(nl, fr)
                self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "tij", "tij"))
                self.assertEqual((am.text("nl", "instruction"), am.text("fr", "instruction")), (nl, fr))

    def test_straight_marks_and_the_number_of_a_note_behind_the_wording(self):
        for nl in ('Dat lid aanvullen met de volgende zin: "De bestanden gaan weg."', "Dat lid aanvullen met de volgende zin: “De bestanden gaan weg.”1"):
            with self.subTest(nl):
                am = self.read(nl, "Compléter cet alinéa par la phrase suivante:\n“Les fichiers sont supprimés.”")
                self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "tipj", "tipj"))

    def test_wording_whose_end_is_not_told_is_refused(self):
        am = self.read("1° aanvullen met de zin: “Een.”; 2° vervangen door: “Twee.”", "1° compléter par la phrase:\n“Un.”;\n2° remplacer par:\n“Deux.”")
        self.assertIn("proposed wording in one language and an instruction in the other", am.not_read)

    def test_wording_in_a_paragraph_of_its_own_in_one_language_only(self):
        sheet = start(("Het lid aanvullen met de volgende zin:", "Compléter l’alinéa par la phrase suivante: “Les fichiers sont supprimés.”"))
        am = read_sheet(sheet.single("“De bestanden worden verwijderd.”", LEFT).rows(*WHY).single(NAMES).blocks).amendments[0]
        self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr"), am.notes), ("", "tipj", "tipj", []))

    def test_a_paragraph_that_opens_with_a_number_is_no_note(self):
        sheet = start(DELETE, *WHY).band_of(("1 januari 2026 is de datum waarop de wet in werking treedt.", LEFT), ("1", (306.0, 308.0)), ("Voir l’avis.", (320.0, 547.0)))
        am = read_sheet(sheet.single(NAMES).blocks).amendments[0]
        self.assertEqual((roles(am, "nl"), am.text("nl", "footnote")), ("tijj", ""))

    def test_two_different_changes_are_told(self):  # 56K1315003
        sheet = start(("Deze considerans vervangen als volgt:", "Supprimer les mots “ce qui a été dit”."))
        sheet.single("“A. overwegende dat het volk beslist;”", LEFT)
        am = read_sheet(sheet.rows(*WHY).single(NAMES).blocks).amendments[0]
        self.assertEqual((am.not_read, keys(am)), ("", ["wording-1-print"]))
        self.assertIn("only the Dutch column prints proposed wording", am.notes[0].message)

    def test_a_note_at_the_foot_is_one_in_both_languages(self):  # 56K1249002
        sheet = start(DELETE, *WHY).single(NAMES).band_of(("1 AVG: verordening van 2016.", LEFT), ("1", (306.0, 308.0)), ("RGPD: règlement de 2016.", (320.0, 547.0)))
        sheet.blocks[-3].bottom = 8.1
        am = read_sheet(sheet.blocks).amendments[0]
        self.assertEqual((am.not_read, am.text("nl", "footnote"), am.text("fr", "footnote")), ("", "1 AVG: verordening van 2016.", "1 RGPD: règlement de 2016."))


    def test_a_note_under_a_justification_is_told_by_its_small_letters(self):  # 56K1508003, 56K0173003; 56K1378002 begins with "6 uur"
        for height, role in ((8.1, "f"), (9.0, "j")):
            with self.subTest(height):
                sheet = start(DELETE, *WHY).single(NAMES).rows(("1 DOC 55 3434/002.", "1 DOC 55 3434/002."))
                for b in sheet.blocks[-2:]:
                    b.bottom = b.top + height
                am = read_sheet(sheet.blocks).amendments[0]
                self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr"), len(am.signatures)), ("", "tij" + role, "tij" + role, 1))


class TableTests(SimpleTestCase):
    CELLS = (("Jaar", (60.0, 90.0)), ("Dagen", (110.0, 140.0)), ("Tekort", (160.0, 190.0)), ("Année", (320.0, 350.0)), ("Jours", (400.0, 430.0)))

    def test_a_table_in_the_justification_is_left_out_with_a_note(self):  # 56K1378019, 56K1405009
        for name, add in {"across the page": lambda s: s.single("1980\t312\t1980\t312", WIDE).single("1981\t313\t1981\t313", WIDE),
                          "several columns": lambda s: s.band_of(*self.CELLS)}.items():
            with self.subTest(name):
                sheet = add(start(DELETE, *WHY)).rows(("Daarom dus.", "Voilà pourquoi.")).single(NAMES)
                am = read_sheet(sheet.blocks).amendments[0]
                self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr"), keys(am), len(am.signatures)), ("", "tijj", "tijj", ["table-1"], 1))

    def test_the_rows_of_the_table_that_stand_in_two_columns_go_with_it(self):  # 56K0963028, 56K1244003
        sheet = start(DELETE, *WHY).rows(("Een zin.", "Une phrase."))
        first = len(sheet.blocks)
        sheet.rows(("Preventief /\nPréventif", "Preventief, niet op verdenking")).band_of(*self.CELLS).rows(("Rij", "Ligne"))
        sheet.rows(("Schending /\nViolation", "Schending")).rows(("Daarom dus.", "Voilà pourquoi."))
        for b in sheet.blocks[first:first + 2] + sheet.blocks[-4:-2]:
            b.x1 = 320.0 if b.column == 0 else b.x1
        am = read_sheet(sheet.single(NAMES).blocks).amendments[0]
        self.assertEqual((am.not_read, am.text("nl", "justification"), am.text("fr", "justification")),
                         ("", "Omdat het beter is.\n\nEen zin.\n\nDaarom dus.", "Parce que c’est mieux.\n\nUne phrase.\n\nVoilà pourquoi."))
        self.assertIn("a table in the justification, from p1-13 on (“Preventief /", am.notes[0].message.replace(am.notes[0].anchor, "p1-13"))
        self.assertIn("paragraphs left out)", am.notes[0].message)

    def test_a_cell_that_reaches_over_the_middle_is_a_cell(self):  # 56K0963028
        sheet = start(DELETE, *WHY).band_of(("Werking", (51.0, 109.0)), ("Berichten scannen", (145.0, 318.0)), ("Transacties", (339.0, 510.0)))
        am = read_sheet(sheet.single(NAMES).blocks).amendments[0]
        self.assertIn("amendment 1: a table in the justification", am.notes[0].message)

    def test_a_table_begins_at_its_header_and_takes_the_cells_that_stand_alone(self):  # 56K0963028
        sheet = start(DELETE, *WHY).rows(("De gelijkenis is treffend:", "La ressemblance est frappante:"))
        first = len(sheet.blocks)
        sheet.rows(("Aspect /\nDomein", "Datamining (“control”)")).rows(("Preventief /\nPréventif", "Preventief, niet op verdenking"))
        for b, (x0, x1) in zip(sheet.blocks[first:], ((66.0, 260.0), (379.0, 501.0), (51.0, 312.0), (339.0, 539.0))):
            b.x0, b.x1 = x0, x1
        sheet.band_of(("Werking /\nFonctionnement", (51.0, 109.0)), ("Berichten scannen", (145.0, 318.0)), ("Transacties screenen", (339.0, 510.0)))
        am = read_sheet(sheet.rows(("Daarom dus.", "Voilà pourquoi.")).single(NAMES).blocks).amendments[0]
        self.assertEqual((am.not_read, am.text("nl", "justification").count("\n\n"), am.text("fr", "justification")),
                         ("", 2, "Parce que c’est mieux.\n\nLa ressemblance est frappante:\n\nVoilà pourquoi."))
        self.assertEqual(am.notes[0].anchor, sheet.blocks[first].anchor)
        self.assertIn("(“Aspect / Domein Datamining", am.notes[0].message)

    def test_a_line_over_a_table_that_announces_it_is_kept(self):  # 56K1405009
        sheet = start(DELETE, *WHY)
        first = len(sheet.blocks)
        sheet.rows(("Voorbeeld van een loopbaan:", "Exemple d’une carrière:"))
        sheet.blocks[first].x0, sheet.blocks[first + 1].x0 = 87.0, 364.0
        am = read_sheet(sheet.single("1980\t312\t1980\t312", WIDE).single(NAMES).blocks).amendments[0]
        self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "tijj", "tijj"))

    def test_text_under_a_graph_is_not_called_a_table(self):  # 56K1378007
        am = read_sheet(start(DELETE, *WHY).single("Légende", (266.0, 327.0)).single("Scenario 1 versus scenario 2", (191.0, 401.0)).single(NAMES).blocks).amendments[0]
        self.assertIn("text across both columns, as under or in a graph, in the justification", am.notes[0].message)
        self.assertIn("(“Légende Scenario 1 versus scenario 2”)", am.notes[0].message)

    def test_prose_beside_a_table_is_kept(self):
        prose = ("Dit is een belangrijke zin.", "Ceci est une phrase importante.")
        sheet = start(DELETE, *WHY).band_of(*self.CELLS).rows(prose).band_of(*self.CELLS).single(NAMES)
        am = read_sheet(sheet.blocks).amendments[0]
        self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "tijj", "tijj"))

    def test_names_without_a_party_are_not_left_out_when_nobody_else_signs(self):
        am = read_sheet(start(DELETE, *WHY).single("Ann Example\nBob Mock", WIDE).blocks).amendments[0]
        self.assertIn("may be names", am.not_read)

    def test_what_was_left_out_is_an_issue_of_the_sheet(self):
        found = read_sheet(start(DELETE, *WHY).single("1980\t312\t1980\t312", WIDE).single(NAMES).blocks)
        self.assertEqual((found.state, [i.key for i in found.issues]), ("part", ["table-1"]))

    def test_a_line_that_may_be_a_signature_is_never_left_out(self):
        am = read_sheet(start(DELETE, *WHY).single("Jan Tester (N-VA)\nAn Mock (PS", WIDE).single(NAMES).blocks).amendments[0]
        self.assertIn("runs across both columns", am.not_read)

    def test_a_table_in_the_instruction_is_refused(self):  # 56K0318003, 56K1378033
        am = read_sheet(start(DELETE).single("1980\t312\t1980\t312", WIDE).rows(*WHY).blocks).amendments[0]
        self.assertIn("runs across both columns", am.not_read)
