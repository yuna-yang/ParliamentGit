"""The signature lines of an amendment (fix item AMD-1). Invented names; each test names the sheet its layout comes from."""
from django.test import SimpleTestCase

from tests.test_amendment_reader import Sheet, government, plain, plain_rows, read

NAMES = [f"{given} Tester ({group})" for given, group in
         zip(("Ann", "Bob", "Cor", "Dé", "Eva", "Fay", "Gus", "Hal", "Ida", "Jan", "Kim", "Lou"),
             ("N-VA", "PS", "MR", "Vooruit", "cd&v", "Les Engagés", "VB", "PVDA-PTB", "Ecolo-Groen", "Anders.", "DéFI", "Open Vld"))]
RIGHT = (334.0, 482.0)


def signed(am):
    return [text for text, _ in am.signatures]


class SignatureLineTests(SimpleTestCase):
    def test_more_than_eight_names_all_sign(self):  # 56K0416003 no. 1 (9 lines), 56K0743003 (10 and 12 lines)
        for count in (8, 9, 12):
            am, = read(plain().single("\n".join(NAMES[:count]), x=RIGHT)).amendments
            self.assertEqual((am.not_read, signed(am)), ("", NAMES[:count]))
            self.assertEqual(am.text("fr", "justification"), "Parce que c’est mieux pour la loi.")

    def test_a_name_line_with_a_misprinted_bracket_or_an_elided_name_signs_with_the_others(self):
        for line in ("Roberto d’Amico (PVDA-PTB)",  # 56K0909027 nos. 47 to 52, 56K1942002
                     "Philippe Goffin MR)", "Anja Vanrobaeys(Vooruit)", "Pierre-Yves Dermagne (PS))",  # 56K1093006, 56K1178005, 56K0909027 no. 70
                     "Jeroen Van Lysebettens (Ecolo/Groen", "Aurore Tourneur (Les Engagés", "#Christoph D’Haese (N-VA)"):  # 56K0300011, 56K0743003, 56K1403004
            for place in (0, 5, len(NAMES)):  # first, in the middle, last
                lines = NAMES[:place] + [line] + NAMES[place:]
                am, = read(plain().single("\n".join(lines), x=RIGHT)).amendments
                self.assertEqual((line, am.not_read, signed(am)), (line, "", lines))
        # The label may be printed correctly elsewhere on the sheet only (56K0909027 no. 47 has no other sign of it).
        s = plain().single("Kurt Moons (VB", x=RIGHT).rows(*plain_rows(2)).single("Gus Tester (VB)", x=RIGHT)
        self.assertEqual([signed(am) for am in read(s).amendments], [["Kurt Moons (VB"], ["Gus Tester (VB)"]])

    def test_a_misprinted_line_whose_label_the_sheet_prints_nowhere_is_not_guessed(self):
        am, = read(plain().single("Ann Tester (N-VA)\nKurt Moons (XYZ", x=RIGHT)).amendments
        self.assertIn("amendment 1 (fr): a line at p1-13 reads like a signature whose group the reader does not know ('Kurt Moons (XYZ')", am.not_read)
        # Between two name lines it can be nothing else: 56K1093006 prints "Goffin MR)" five times and "(MR)" nowhere.
        lines = ["Ann Tester (N-VA)", "Kurt Moons XYZ)", "Bob Tester (PS)"]
        am, = read(plain().single("\n".join(lines), x=RIGHT)).amendments
        self.assertEqual((am.not_read, signed(am)), ("", lines))
        am, = read(plain().row(None, "Voir aussi l’avis du Conseil d’État (CE)")).amendments
        self.assertEqual(signed(am), [])

    def test_a_line_that_ends_a_sentence_is_no_signature(self):
        # 56K0674004 no. 14, 56K0810002 no. 1, 56K0912002 no. 2, 56K1158002 no. 22, 56K1378031 no. 68
        for before, line in (("Zie het advies van de Academie voor", "Geneeskunde van België (KAGB)."), ("Voorgesteld wordt het", "Indicatief Programma (MIP).”"),
                             ("De groep staat onder leiding van het", "Comité Tester (militairen);")):
            s = plain()
            s.blocks[-2].text = f"{before}\n{line}"
            am, = read(s).amendments
            self.assertEqual((am.not_read, signed(am), am.text("nl", "justification")), ("", [], f"{before}\n{line}"))

    def test_a_name_line_under_an_unfinished_sentence_belongs_to_the_sentence(self):
        s = plain()
        s.blocks[-2].text = "Dit bleek uit de verklaring van\nAnn Tester (N-VA)\nBob Tester (PS)"
        am, = read(s).amendments
        self.assertEqual(signed(am), [])  # which of the two names signs cannot be told: the amendment is not read
        self.assertIn("the last line at p1-11 reads like a signature and is not one the reader knows ('Ann Tester (N-VA)')", am.not_read)
        more, = read(Sheet().rows(*plain_rows()[:-1], (s.blocks[-2].text, None), ("De wet is duidelijk.", "La loi est claire."))).amendments
        self.assertIn("text at p1-12 follows the names at p1-11 in the same column", more.not_read)  # also when more follows

    def test_a_stray_full_stop_under_the_names(self):  # 56K0913002, last page
        am, = read(plain().single("Ann Tester (N-VA)\nBob Tester (PS)\n.", x=RIGHT)).amendments
        self.assertEqual((am.not_read, signed(am)), ("", ["Ann Tester (N-VA)", "Bob Tester (PS)"]))
        self.assertEqual(am.text("fr", "justification"), "Parce que c’est mieux pour la loi.")

    def test_names_that_close_the_paragraph_the_target_stands_in(self):
        s = Sheet().row("Nr. 1 van mevrouw Mock", "N° 1 de Mme Mock").row("Art. 3\nDit artikel weglaten.", "Art. 3\nSupprimer cet article.\nAnn Tester (N-VA)")
        am, = read(s).amendments
        self.assertEqual((am.not_read, signed(am), am.text("fr", "instruction")), ("", ["Ann Tester (N-VA)"], "Supprimer cet article."))

    def test_names_between_the_heading_and_the_target_sign_with_it(self):
        for rows in ([("Nr. 1 van mevrouw Mock", "N° 1 de Mme Mock\nAnn Tester (N-VA)")], [("Nr. 1 van mevrouw Mock", "N° 1 de Mme Mock"), (None, "Ann Tester (N-VA)")]):
            am, = read(Sheet().rows(*rows, *plain_rows()[1:]).single("Bob Tester (PS)", x=RIGHT)).amendments
            self.assertEqual((am.not_read, signed(am), am.sponsors_printed["fr"]), ("", ["Ann Tester (N-VA)", "Bob Tester (PS)"], "Mme Mock"))

    def test_a_target_marked_as_new_is_no_signature(self):  # "Considerans P (nieuw)" on 56K0054002
        s = Sheet().row("Nr. 1 van mevrouw Mock", "N° 1 de Mme Mock").rows(("Considerans P (nieuw)", "Considérant P (nouveau)"), *plain_rows()[2:])
        am, = read(s).amendments
        self.assertEqual((am.not_read, signed(am), am.text("nl", "target"), am.text("fr", "target")), ("", [], "Considerans P (nieuw)", "Considérant P (nouveau)"))
        s = Sheet().row("Nr. 1 van mevrouw Mock", "N° 1 de Mme Mock").rows(("HOOFDSTUK I (NIEUW)", "CHAPITRE IER (NOUVEAU)"), *plain_rows()[2:])  # 56K0300007
        am, = read(s).amendments
        self.assertEqual((am.not_read, signed(am), am.text("nl", "target")), ("", [], "HOOFDSTUK I (NIEUW)"))

    def test_a_sentence_that_opens_with_the_minister_is_no_signature(self):  # 56K0294002 no. 1, 56K0297007 no. 11, 56K1112002 no. 4
        for sentence in ("De minister antwoordt bevestigend”.8", "De Ministerraad keurde in tweede lezing\neen voorontwerp goed dat de regeling wil",
                         "De minister van Werk besliste, na overleg,\nom de regeling te ontwikkelen"):
            am, = read(plain().row(sentence, None).row("Dat blijkt uit het verslag.", None)).amendments
            self.assertEqual((am.not_read, signed(am)), ("", []))
            self.assertIn(sentence, am.text("nl", "justification"))
        for title in ("De minister van Pensioenen, Ann Example", "De minister van Pensioenen,\nbelast met Grootstedenbeleid,\nAnn Example"):
            am, = read(plain().row(title, None)).amendments
            self.assertEqual((am.not_read, signed(am)), ("", [title.replace("\n", " ")]))

    def test_an_amendment_whose_wording_is_not_read_keeps_the_names_that_sign_it(self):
        names = ["Ann Tester (N-VA)", "Bob Tester (PS)"]
        why = plain_rows()[-2:]
        shifted = [("1° het eerste lid weglaten;", "1° supprimer l’alinéa 1er; 2° remplacer l’alinéa 2 par ce qui suit:"),
                   ("2° het tweede lid vervangen als volgt:", "“Deux.”"), ("”Twee.”", "3° supprimer l’alinéa 3.")]
        for reason, rows in (
            ("a quotation mark", [*plain_rows()[:2], *shifted, *why]),  # 56K0125004
            ("announces wording and none was found", [*plain_rows()[:2], ("Dit artikel vervangen als volgt:", "Remplacer cet article par ce qui suit:"), *why]),  # 56K0502004 no. 3
            ("a line in capitals", [*plain_rows()[:-1], ("ALGEMENE OPMERKING", None), why[-1]]),  # 56K0743003 no. 56
        ):
            with self.subTest(reason):
                am, = read(Sheet().rows(*rows).single("\n".join(names), x=RIGHT)).amendments
                self.assertIn(reason, am.not_read)
                self.assertEqual((signed(am), {p.role for p in am.parts}), (names, {"heading"}))

    def test_no_name_is_kept_when_a_line_that_was_not_read_may_be_one(self):
        rows, ann, bob = plain_rows(), "Ann Tester (N-VA)", "Bob Tester (PS)"
        caps, bare = ("ALGEMENE OPMERKING", None), ("Zonder artikel.", "Art. 3")
        wide = (200.0, 400.0)
        cases = {
            "a name in the column that was not read": Sheet().rows(*rows[:-1], caps, rows[-1], (ann, bob)),
            "a misprinted name in a column without a target": Sheet().rows(rows[0], bare, *rows[2:], ("Ann Tester (N-VA", bob)),
            "a misprinted name in that column": Sheet().rows(*rows[:-1], caps, rows[-1], ("Ann Tester (N-VA", bob)),
            "a misprinted name in a paragraph across both columns": plain().single(f"{ann}\nBob Probe, MR", x=wide).single("Cor Tester (PS)", x=wide),
            "a minister's title and name in two paragraphs": plain().single("De eerste minister,", x=wide).single("Bart Example", x=wide)
                                                                    .single("De minister van Justitie,\nAnn Example", x=wide),
            "a name at the foot of a text across both columns": plain().single(f"Wij danken allen voor de steun (PS).\n{ann}", x=wide).single("Cor Tester (PS)", x=wide),
            "a misprinted name in a column that an unclosed bracket takes in": Sheet().rows(rows[0], ("(ingetrokken", "(retiré)"), *rows[1:], ("Ann Tester (N-VA", bob)),
            "a name in the paragraph that was not read": plain().single(ann, x=wide).row(f"BIJLAGE BIJ DE TEKST\nDe griffier zegt dit.\n{bob}", None),
        }
        for name, sheet in cases.items():
            with self.subTest(name):
                am, = read(sheet).amendments
                self.assertNotEqual(am.not_read, "")
                self.assertEqual(signed(am), [])

    def test_a_heading_the_reader_does_not_know_gives_its_names_to_no_other_amendment(self):
        rows = plain_rows()
        s = Sheet().rows(rows[0], ("Zonder artikel.", "Sans article."), *rows[2:]).single("Ann Tester (N-VA)", x=RIGHT)
        am, = read(s.rows(("Nr. 2 vn de heer Ander", "N° 2 dde M. Autre"), *rows[1:]).single("Bob Tester (PS)", x=(200.0, 400.0))).amendments
        self.assertEqual(signed(am), [])

    def test_names_under_an_amendment_without_a_target_sign_it(self):  # 56K0532005 nos. 7 and 8
        rows, names = plain_rows(), "Ann Tester (N-VA)\nBob Tester (PS)"
        none = ("Zonder artikel.", "Sans article.")
        am, = read(Sheet().rows(rows[0], none, *rows[2:]).row(names, None)).amendments
        self.assertIn("no target line", am.not_read)
        self.assertEqual((signed(am), {p.role for p in am.parts}), (names.split("\n"), {"heading"}))
        am, = read(Sheet().rows(rows[0], none, *rows[2:]).row("Ann Tester (N-VA)", None).row("Bob Tester (PS)", None)).amendments
        self.assertEqual(signed(am), names.split("\n"))
        am, second = read(Sheet().rows(rows[0], none, *rows[2:]).row("Ann Tester (N-VA)", "Bob Tester (PS)").rows(*plain_rows(2))).amendments
        self.assertEqual((second.not_read, signed(second)), ("", []))
        self.assertEqual(signed(am), names.split("\n"))
        am, = read(Sheet().rows(rows[0], none, *rows[2:]).row(names, None).row("Nog een zin.", None)).amendments
        self.assertIn("follows the names", am.not_read)  # they may be part of the text
        self.assertEqual(signed(am), [])

    def test_a_name_on_a_later_page_is_never_lost_in_silence(self):
        rows, none, wide = plain_rows(), ("Zonder artikel.", "Sans article."), (200.0, 400.0)
        lost = lambda: Sheet().rows(rows[0], none, *rows[2:])
        half = lambda: Sheet().rows(*rows[:-1], ("ALGEMENE OPMERKING", None), rows[-1])
        for name, sheet, later in (("prose first", half(), ("De tekst loopt hier gewoon door.", "Bob Tester (PS)")), ("another form", lost(), ("Bob Probe MR)", "Cor Tester (PS)")),
                                   ("a dash", lost(), ("Bob Probe - MR", "Cor Tester (PS)")), ("an unclosed bracket", lost(), ("Bob Probe (MR", "Cor Tester (PS)"))):
            with self.subTest(name):
                sheet.single("Ann Tester (N-VA)", x=wide)
                since = len(sheet.blocks)
                for line in later:
                    sheet.row(line, None) if sheet.blocks[-1].columns == 2 or name == "prose first" else sheet.single(line, x=wide)
                for b in sheet.blocks[since:]:
                    b.page = 2
                am, = read(sheet).amendments
                self.assertNotEqual(signed(am), ["Ann Tester (N-VA)"])
                self.assertTrue(am.not_read)

    def test_an_annex_on_a_later_page_says_nothing_about_the_names(self):  # 56K0963003 no. 6, 56K0714007 no. 5
        rows = plain_rows()
        sheet = Sheet().rows(rows[0], ("Zonder artikel.", "Sans article."), *rows[2:]).single("Ann Tester (N-VA)", x=(200.0, 400.0))
        since = len(sheet.blocks)
        sheet.rows(("ADVIES VAN DE RAAD VAN STATE", "AVIS DU CONSEIL D’ÉTAT"), ("Tekst.", "Texte.")).single("Jan Expert (VRG)", x=(200.0, 400.0))
        for b in sheet.blocks[since:]:
            b.page = 2
        self.assertEqual(signed(read(sheet).amendments[0]), ["Ann Tester (N-VA)"])

    def test_names_behind_a_line_in_capitals_on_a_later_page_may_go_on_with_the_others(self):
        rows, wide = plain_rows(), (200.0, 400.0)
        lost = lambda: Sheet().rows(rows[0], ("Zonder artikel.", "Sans article."), *rows[2:])
        half = Sheet().rows(*rows[:-1], ("ALGEMENE OPMERKING", None), rows[-1]).row(None, "Ann Tester (N-VA)")
        for name, sheet, later in (("a column goes on", half, ("TWEEDE OPMERKING", "Tekst.", "Bob Tester (N-VA)")),
                                   ("a sentence on an annex", Sheet().rows(rows[0], ("Zonder artikel.", "Sans article."), *rows[2:]).single("Ann Tester (N-VA)", x=wide), ("Bijlage III wordt aangepast.", "Bob Tester (N-VA)")),
                                   ("capitals", lost().single("Ann Tester (N-VA)", x=wide), ("BOB PROBE MR)", "Cor Probe MR)")),
                                   ("ministers", lost().single("De minister van Justitie,\nAnn Example", x=wide), ("DE MINISTER VAN FINANCIËN,", "BOB EXAMPLE"))):
            with self.subTest(name):
                since = len(sheet.blocks)
                for line in later:
                    sheet.row(line, None) if sheet is half else sheet.single(line, x=wide)
                for b in sheet.blocks[since:]:
                    b.page = 2
                self.assertEqual(signed(read(sheet).amendments[0]), [])

    def test_a_doubtful_line_in_a_column_that_was_read_counts_too(self):
        rows, wide = plain_rows(), (200.0, 400.0)
        rows = [*rows[:2], ("Dit artikel vervangen als volgt:", "Remplacer cet article par ce qui suit:"), *rows[-2:]]
        sheet = Sheet().rows(*rows).single("Ann Tester (N-VA)", x=wide).rows(("Nr. 2van de heer Ander", "N° 2de M. Autre"), ("Artikel 5 weglaten.", "Supprimer l’article 5.")).single("Bob Tester (PS)", x=wide)
        self.assertEqual(signed(read(sheet).amendments[0]), [])
        sheet = Sheet().rows(*rows, ("Een zin.\nBob Probe – MR", "Une phrase.")).single("Ann Tester (N-VA)", x=wide)
        self.assertEqual(signed(read(sheet).amendments[0]), [])

    def test_the_titles_of_a_budget_in_a_bracket_that_never_closes_are_no_names(self):  # 56K1470003 no. 24
        rows = plain_rows()
        for line in ("TABEL 1 – Dotaties en departementale begrotingen", "Sectie 14 – FOD Buitenlandse zaken, Buitenlandse"):
            with self.subTest(line):
                am = read(Sheet().rows(rows[0], ("(op de tabellen,", "(aux tableaux)"), (line, "Art. 5"), *rows[2:]).single("Ann Tester (N-VA)", x=(200.0, 400.0))).amendments[0]
                self.assertEqual((signed(am), bool(am.not_read)), (["Ann Tester (N-VA)"], True))

    def test_the_names_of_an_annex_or_of_the_next_amendment_sign_nothing_here(self):
        rows, none, wide = plain_rows(), ("Zonder artikel.", "Sans article."), (200.0, 400.0)
        bracket = ("(Subamendement op amendement nr. 4", "(Sous-amendement à l’amendement n° 4")
        for name, sheet in (
            ("annex, capitals in one column", Sheet().rows(*rows, ("BIJLAGE BIJ DE TEKST", "Annexe"), ("Tekst.", "Texte."))),
            ("annex behind two lost columns", Sheet().rows(rows[0], none, *rows[2:], ("BIJLAGE", "ANNEXE"), ("Tekst.", "Texte."))),
            ("heading without a space", Sheet().rows(rows[0], none, *rows[2:], ("Nr. 2van de heer Ander", "N° 2de M. Autre"), *rows[1:])),
            ("heading with the word", Sheet().rows(rows[0], none, *rows[2:], ("Amendement 2 van de heer Ander", "Amendement 2 de M. Autre"), *rows[1:])),
            ("number with a letter", Sheet().rows(rows[0], none, *rows[2:], ("Nr. 2bis van de heer Ander", "N° 2bis de M. Autre"), *rows[1:])),
            ("number of two parts", Sheet().rows(rows[0], none, *rows[2:], ("Nr. 2/1 van de heer Ander", "N° 2/1 de M. Autre"), *rows[1:])),
            ("sub-amendment", Sheet().rows(rows[0], none, *rows[2:], ("Sub-amendement nr. 2 van de heer Ander", "Sous amendement n° 2 de M. Autre"), *rows[1:])),
            ("annex to a decree", Sheet().rows(rows[0], none, *rows[2:], ("Bijlage bij het koninklijk besluit", "Annexe à l’arrêté royal"), ("Tekst.", "Texte."))),
            ("heading taken into a bracket", Sheet().rows(rows[0], bracket, *rows[1:], ("Nr. 2 vn de heer Ander", "N° 2 dde M. Autre"), *rows[1:])),
        ):
            with self.subTest(name):
                am = read(sheet.single("Bob Tester (PS)", x=wide)).amendments[0]
                self.assertEqual((signed(am), bool(am.not_read)), ([], True))

    def test_a_passage_without_letters_leaves_the_names_in_doubt_in_lost_columns_too(self):
        rows = plain_rows()
        sheet = Sheet().rows(rows[0], ("Zonder artikel.", "Sans article."), *rows[2:]).single("Ann Tester (N-VA)", x=(200.0, 400.0)).single("#", x=(200.0, 400.0))
        sheet.blocks[-1].role, sheet.blocks[-1].margin = "not-text", False
        self.assertEqual(signed(read(sheet).amendments[0]), [])

    def test_a_name_in_any_other_form_takes_the_names_away(self):
        rows = plain_rows()
        for line in ("Bob Probe – MR", "Bob Probe, MR", "van der Probe Bob (MR)", "d’Probe Bob (MR)", "1 Bob Probe (MR)", "Şule Probe (MR)", "Bob Probe (MR) en Cor Probe (LE)"):
            with self.subTest(line):
                am, = read(Sheet().rows(*rows[:-1], ("ALGEMENE OPMERKING", None), rows[-1], (line, "Ann Tester (N-VA)"))).amendments
                self.assertEqual(signed(am), [])

    def test_a_name_across_the_page_inside_the_justification_leaves_the_names_in_doubt(self):
        rows, wide = plain_rows(), (200.0, 400.0)
        rows = [*rows[:2], ("Dit artikel vervangen als volgt:", "Remplacer cet article par ce qui suit:"), *rows[-2:]]
        for line in ("Bob Probe", "Bob Probe - MR"):
            with self.subTest(line):
                am, = read(Sheet().rows(*rows).single(line, x=wide).single("Ann Tester (N-VA)", x=wide)).amendments
                self.assertEqual((signed(am), bool(am.not_read)), ([], True))

    def test_every_place_that_was_not_read_counts_and_not_the_first_alone(self):
        rows, cells = plain_rows(), (("a", (50.0, 100.0)), ("b", (110.0, 200.0)), ("c", (310.0, 400.0)))
        s = Sheet().rows(*rows[:2]).band_of(*cells).rows(*rows[2:]).single("Ann Tester (N-VA)", x=RIGHT)
        am, = read(s.band_of(*cells, ("d (PS)", (410.0, 500.0))).single("Bob Tester (PS)", x=(200.0, 400.0))).amendments
        self.assertEqual(signed(am), [])

    def test_a_heading_in_capitals_in_both_columns_may_open_an_annex_that_others_sign(self):
        am, = read(plain().rows(("ALGEMENE OPMERKING", "OBSERVATION GÉNÉRALE"), ("Tekst.", "Texte.")).single("Bob Tester (PS)", x=RIGHT)).amendments
        self.assertEqual(signed(am), [])

    def test_an_amendment_that_may_hold_words_of_another_keeps_no_name(self):
        s = plain().single("Ann Tester (N-VA)", x=RIGHT).rows(*plain_rows(3)).single("Bob Tester (PS)", x=RIGHT)
        first, third = read(s).amendments
        self.assertIn("the sheet goes from number 1 to 3", first.not_read)
        self.assertEqual((signed(first), signed(third)), ([], ["Bob Tester (PS)"]))

    def test_names_on_both_sides_of_what_was_not_read_sign_nothing(self):
        ministers = ["De minister van Justitie, Ann Example", "La ministre de la Justice, Ann Example"]
        for later, names in ((False, ministers), (True, [])):  # 56K0714007 prints tables behind the names, signed by nobody
            s = government().rows(("De minister van Justitie,", "La ministre de la Justice,"), ("Ann Example", "Ann Example"))
            before = len(s.blocks)
            s.rows(("ALGEMENE UITGAVEN", "Les dépenses générales."), ("De uitgaven staan hier.", "Les dépenses sont ici."))
            if later:
                s.single("Bob Tester (PS)", x=RIGHT)
            for b in s.blocks[before:]:
                b.page = 2
            am, = read(s).amendments
            self.assertIn("a line in capitals", am.not_read)
            self.assertEqual(signed(am), names)

    def test_a_name_that_the_text_keeps_makes_the_amendment_not_read(self):  # no sheet of legislature 56 prints these; found in review
        ann, bob = "Ann Tester (N-VA)", "Bob Tester (PS)"
        for rows in ([("Nr. 1 van de heren Mock, Tester en Prob", f"N° 1 de MM. Mock,\nTester et Prob\n{ann}\n{bob}"), *plain_rows()[1:]],  # a heading on two lines
                     [*plain_rows()[:3], ("“Art. 3. De wet is opgeheven.”", f"“Art. 3. La loi est abrogée\n{ann}\n{bob}")],  # wording that is never closed
                     [*plain_rows(), (None, bob), (None, f"{ann}."), (None, ann)],
                     [*plain_rows(), (None, f"Philippe Goffin MR)\n{ann}\n{bob}")], [*plain_rows(), (None, ann), (None, "Philippe Goffin MR)")],
                     [*plain_rows(), ("De minister van Justitie Ann Example", None)]):
            am, = read(Sheet().rows(*rows)).amendments
            self.assertRegex(am.not_read, "signature|sign nothing", rows[-1])
            self.assertEqual(am.signatures, [])
        end = "La loi est claire."
        for text in (f"{end}\nKurt Moons (VB", f"{end}\nAnja Vanrobaeys(Vooruit)", f"{end}\nRoberto d’Amico (PVDA-PTB)", "Philippe Goffin MR)\nBen Goffin MR)",
                     f"Ann Tester\n(Ecolo-Groen)\n{bob}\nCor Tester (Ecolo-Groen)", f"{ann} {bob}\n{ann}\n{bob}", f"Tester (PS)\n{bob}",
                     "De minister van Justitie,\nAnn Example\nDe minister van Asiel,\nbelast met Grootstedenbeleid,\nBob Example"):
            am, = read(plain().row(None, text)).amendments
            self.assertNotEqual((am.not_read, text), ("", text))

    def test_names_that_text_follows_in_the_same_column_sign_nothing(self):
        am, = read(plain().rows((None, "Ont été entendus:\nAnn Tester (N-VA)\nBob Tester (PS)"), (None, "Ils sont favorables."))).amendments
        self.assertIn("amendment 1 (fr): text at p1-14 follows the names at p1-13 in the same column", am.not_read)
        am, = read(plain().rows((None, "Ann Tester (N-VA)"), (None, "1 Avis n° 77/990 du 10 septembre 2026."))).amendments
        self.assertEqual((am.not_read, signed(am)), ("", ["Ann Tester (N-VA)"]))  # a footnote (56K0296004)
        s = plain().single("Ann Tester (N-VA)", x=RIGHT)  # a second paragraph of names is not text
        self.assertEqual(signed(read(s.single("Bob Tester (PS)", x=RIGHT)).amendments[0]), ["Ann Tester (N-VA)", "Bob Tester (PS)"])

    def test_the_mark_of_a_footnote_may_stand_between_the_last_sentence_and_the_names(self):
        am, = read(plain().row(None, "La loi est claire.1\nAnn Tester (N-VA)")).amendments
        self.assertEqual((am.not_read, signed(am)), ("", ["Ann Tester (N-VA)"]))

    def test_a_label_without_its_opening_bracket_behind_a_name_of_three_words(self):
        for line, other in (("Jean Luc Crucke MR)", "Ann Tester (MR)"), ("Jean Luc Crucke Les Engagés)", "Ann Tester (Les Engagés)")):
            am, = read(plain().single(f"{line}\n{other}", x=RIGHT)).amendments
            self.assertEqual((am.not_read, signed(am)), ("", [line, other]))

    def test_a_minister_signs_with_a_group_too(self):
        am, = read(plain().row("De minister van Justitie, Ann Example (N-VA)", None)).amendments
        self.assertEqual((am.not_read, signed(am)), ("", ["De minister van Justitie, Ann Example (N-VA)"]))
