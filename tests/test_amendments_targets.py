"""What an amendment is about, and which of its words are proposed wording (amendments-0.6, plan item AMD-3).

Each test rebuilds, with invented wording, a layout seen on a real sheet of legislature 56; the sheet is named in the test.
"""
from django.test import SimpleTestCase

from legislation.amendments import _TARGET, read_sheet

from .test_amendment_reader import Sheet

HEAD = ("Nr. 1 van de heer Tester", "N° 1 de M. Tester")
TARGET = ("Art. 3", "Art. 3")
REPLACE = ("Dit artikel vervangen als volgt:", "Remplacer cet article par ce qui suit:")
WHY = (("VERANTWOORDING", "JUSTIFICATION"), ("Omdat het beter is.", "Parce que c’est mieux."))


def read(*rows, target=TARGET, head=HEAD, why=WHY):
    return read_sheet(Sheet().rows(*((head,) if isinstance(head[0], str) else head), *([target] if target else []), *rows, *why).blocks).amendments[0]


def roles(am, language):
    return "".join(p.role[0] for p in am.parts if p.language == language and p.role in ("target", "instruction", "proposed"))


class TargetTests(SimpleTestCase):
    def test_the_forms_a_target_has(self):
        for line in (
            "Punt 12/2 (nieuw)", "Point 1", "Verzoeken 5 tot en met 8", "Demandes 1.1 à 1.6.", "Consideransen V tot Z (nieuw)", "Considérants V à Z (nouveaux)",
            "Opschrift, consideransen en verzoeken", "Intitulé, considérants et demandes", "Enig verzoek", "Beschikkend gedeelte", "Dispositif", "Déclaration 6",
            "L’intitulé", "Littera A 50.110 Parlementaire vergoedingen", "A: Art. 2/1 (nieuw)", "A) Art. 24", "1/ Art. 15", "Art.203", "Art 37/2 (nouveau)", "Art .3",
            "8/1 (nieuw)", "8/1 (nouveau)", "Art. 3", "Enig artikel", "Hoofdstuk 2/1 (nieuw)", "Bijlage",
        ):
            with self.subTest(line=line):
                self.assertTrue(_TARGET.match(line))

    def test_what_is_no_target(self):
        for line in ("Traduction SVP en Français", "Puntsgewijs", "Artistiek", "Pointage", "8/1 van de wet", "12 euro", "rt. 18/9 (nieuw)", "Titelhouder"):
            with self.subTest(line=line):
                self.assertFalse(_TARGET.match(line))

    def test_a_letter_over_the_first_part_belongs_to_the_target(self):  # 56K0135002
        am = read(("Art. 3", "Art. 3"), REPLACE, ("“Art. 3. Nieuw.”", "“Art. 3. Nouveau.”"), target=("A.", "A."))
        self.assertEqual((am.not_read, am.text("nl", "target")), ("", "A.\n\nArt. 3"))

    def test_an_instruction_under_the_heading_needs_no_target(self):
        for name, row in {
            "56K0532005": ("In artikel 9 wordt in de tekst het woord “een” vervangen door het woord “twee”.", "Dans l’article 9, remplacer le mot “un” par le mot “deux”."),
            "56K0849003": ("De amendementen nrs. 1 en 5 intrekken.", "Retirer les amendements nos 1 et 5."),
        }.items():
            with self.subTest(name):
                am = read(row, target=None)
                self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "i", "i"))

    def test_under_a_heading_that_names_the_amendment_it_amends_the_instruction_needs_no_article(self):  # 56K0297003
        row = ("De woorden “voor 1 april” telkens vervan-\ngen door de woorden “voor 1 juni”.", "Remplacer chaque fois les mots “avant le 1er avril” par les mots “avant le 1er juin”.")
        am = read(row, target=None, head=(HEAD, ("(subamendement op amendement nr. 4)", "(sous-amendement à l’amendement n° 4)")))
        self.assertEqual((am.not_read, am.parent, roles(am, "nl")), ("", 4, "i"))
        self.assertIn("no target line", read(row, target=None).not_read)

    def test_an_instruction_that_opens_like_a_target(self):  # 56K0326004: "Verzoek 1 vervangen door:" is no target
        am = read(("Verzoek 1 vervangen door:", "Remplacer la demande 1 par ce qui suit:"), ("“1. een.”", "“1. un.”"), target=None)
        self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "ip", "ip"))

    def test_a_target_over_two_lines(self):  # 56K0501003, 56K1405004
        for target in (("Littera A Vergoedingen voor\nleden", "Littera A Indemnités des\nmembres"), ("Art. 1/1, 2/1,\n3/1 en 4 (nieuw)", "Art. 1/1, 2/1,\n3/1 et 4 (nouveaux)")):
            with self.subTest(target):
                am = read(REPLACE, ("“Een.”", "“Un.”"), target=target)
                self.assertEqual((am.not_read, am.text("nl", "target").split(), roles(am, "nl").lstrip("t")), ("", target[0].split(), "ip"))

    def test_the_next_part_of_an_amendment_has_its_own_target(self):  # 56K1244003: also where the mark before it never closes
        second = (REPLACE, ("“Twee.”", "“Deux.”"))
        for name, rows, first in (
            ("one line", (("B: Art. 5 (nieuw)", "B: Art. 5 (nouveau)"),), ("A: Art. 3", "A: Art. 3")),
            ("numbers", (("2/ Art. 5", "2/ Art. 5"),), ("1/ Art. 3", "1/ Art. 3")),
            ("letter alone", (("B.", "B."), ("Art. 5", "Art. 5")), ("A. Art. 3", "A. Art. 3")),
        ):
            with self.subTest(name):
                am = read(REPLACE, ("“Een.", "“Un."), *rows, *second, target=first)
                self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "tip" + "t" * len(rows) + "ip", "tip" + "t" * len(rows) + "ip"))

    def test_an_article_line_between_two_instructions_is_a_target(self):  # 56K1536005, 56K1405004
        weg = ("Dit artikel weglaten.", "Supprimer cet article.")
        self.assertEqual(roles(read(weg, ("Art. 5", "Art. 5"), weg), "nl"), "titi")
        parts = read(("A) Art. 3 (nieuw)", "A) Art. 3 (nouveau)"), weg, ("B) Art. 4 (nieuw)", "B) Art. 4 (nouveau)"), weg, target=("Art. 3 en 4 (nieuw)", "Art. 3 et 4 (nouveaux)"))
        self.assertEqual((parts.not_read, roles(parts, "nl"), roles(parts, "fr")), ("", "ttiti", "ttiti"))

    def test_a_list_of_changes_directly_under_the_heading_needs_no_target(self):  # 56K0956002 no. 1, 56K1280045 no. 84
        points = ("1° vóór verzoek 1 de woorden “een” weglaten;", "1° avant la demande 1, supprimer les mots “un”;"), ("2° verzoek 4 weglaten.", "2° supprimer la demande 4.")
        am = read(("De volgende wijzigingen aanbrengen:", "Apporter les modifications suivantes:"), *points, target=None)
        self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "iii", "iii"))
        am = read(("In hetzelfde artikel de volgende wijzigingen aanbrengen:", "Dans le même article, apporter les modifications suivantes:"), *points, target=None)
        self.assertIn("no target line", am.not_read)  # it points to an article the sheet does not name

    def test_a_list_of_changes_is_told_by_its_numbers_and_not_by_its_paragraphs(self):
        order = ("De volgende wijzigingen aanbrengen:", "Apporter les modifications suivantes:")
        one, two = ("1° verzoek 1 weglaten;", "1° supprimer la demande 1;"), ("2° in afdeling 2, een woord weglaten.", "2° dans la section 2, supprimer un mot.")
        join = lambda *rows: tuple("\n".join(cells) for cells in zip(*rows))
        for name, rows in (("one paragraph", (join(order, one, two),)), ("order and first change", (join(order, one), two)), ("two changes", (order, join(one, two))),
                           ("points under a change", (order, ("1° in artikel 4:", "1° dans l’article 4:"), ("a) het eerste lid weglaten;", "a) supprimer l’alinéa 1er;"), two))):
            with self.subTest(name):
                self.assertEqual(read(*rows, target=None).not_read, "")
        vague = ("2° het eerste lid weglaten.", "2° supprimer l’alinéa 1er.")
        nested = ("1° de woorden “in de zin van “dit” artikel 3” weglaten.", "1° supprimer les mots “au sens de “cet” article 3”.")
        for name, rows in (("one paragraph", (join(order, one, vague),)), ("two changes", (order, join(one, vague))), ("nested marks", (order, nested))):
            with self.subTest(name):
                self.assertIn("does not name the provision", read(*rows, target=None).not_read)

    def test_a_list_of_changes_by_letters(self):
        rows = (("De volgende wijzigingen aanbrengen:\na) artikel 4 weglaten;\nb) artikel 5 weglaten.", "Apporter les modifications suivantes:\na) supprimer l’article 4;\nb) supprimer l’article 5."),)
        self.assertEqual(read(*rows, target=None).not_read, "")

    def test_a_list_of_changes_to_another_amendment_needs_no_provision(self):  # lettered: 56K1536006 no. 39; one column: 56K0144004 no. 3
        sub_of = ("(Subamendement op amendement nr. 4)", "(Sous-amendement à l’amendement n° 4)")
        order, one = ("De volgende wijzigingen aanbrengen:", "Apporter les modifications suivantes:"), ("a) de woorden “een” weglaten;", "a) supprimer les mots “un”;")
        for rows in ((order, one), (("In het amendement de volgende wijzigingen aanbrengen:", order[1]), ("1° de woorden “een” weglaten.", "1° supprimer les mots “un”."))):
            with self.subTest(rows[0][0]):
                self.assertEqual(read(*rows, target=sub_of).not_read, "")

    def test_a_list_of_changes_that_does_not_say_what_it_changes_is_not_read(self):
        order = ("De volgende wijzigingen aanbrengen:", "Apporter les modifications suivantes:")
        for why, rows in (
            ("does not name the provision", (order, ("1° het eerste lid weglaten;", "1° supprimer l’alinéa 1er;"), ("2° verzoek 4 weglaten.", "2° supprimer la demande 4."))),
            ("no numbered change", (order, ("Verzoek 4 weglaten.", "Supprimer la demande 4."))),
            ("does not name the provision", (order, ("1° de woorden “een” vervangen door “twee”;", "1° remplacer les mots “un” par “deux”;"))),
            ("does not name the provision", (order, ("1° in het tweede lid de woorden “artikel 3” weglaten.", "1° dans l’alinéa 2, supprimer les mots “article 3”."))),
            ("does not name the provision", (order, ("1° de woorden “de begroting” weglaten.", "1° supprimer les mots “le budget”."))),
            ("same numbered changes", (order, ("1° verzoek 1 weglaten;", "1° supprimer la demande 1;"), ("2° verzoek 4 weglaten.", None))),
            ("only one column", ((order[0], "Dans l’article 5, supprimer l’alinéa 1er."), ("1° verzoek 4 weglaten.", "1° supprimer la demande 4."))),
        ):
            with self.subTest(why):
                am = read(*rows, target=None)
                self.assertIn("no target line (article) found after the heading, and", am.not_read)
                self.assertIn(why, am.not_read)

    def test_a_justification_is_no_instruction(self):
        am = read(("Dit amendement strekt ertoe artikel 5 te wijzigen.", "Cet amendement vise à modifier l’article 5."), target=None, why=())
        self.assertIn("no target line (article) found after the heading", am.not_read)

    def test_a_justification_heading_with_a_bracket_in_lower_case(self):  # 56K1650002
        am = read(REPLACE, ("“Een.”", "“Un.”"), why=(("VERANTWOORDING (amendementen nrs. 1 tot 3)", "JUSTIFICATION (amendements n° 1 à 3)"), WHY[1]))
        self.assertEqual((am.not_read, roles(am, "nl")), ("", "tip"))

    def test_a_note_at_the_foot_of_the_page(self):  # 56K0129002: no instruction; "2 % op ..." (56K0530002) is not a note
        am = read(REPLACE, ("“Een van de EU1;”", "“Un de l’Union1;”"), ("1 Zie de wet.", "1 Voir la loi."))
        self.assertEqual((am.not_read, roles(am, "nl"), am.text("fr", "footnote")), ("", "tip", "1 Voir la loi."))
        am = read(REPLACE, ("“Een:", "“Un:"), ("2 % op de schijf.”", "2 % sur la tranche.”"))
        self.assertEqual((am.not_read, roles(am, "nl")), ("", "tipp"))

    def test_an_instruction_that_names_no_article_is_not_enough(self):
        for row in (("Het eerste lid vervangen door “een”.", "Remplacer l’alinéa 1er par “un”."), ("Dit artikel weglaten.", "Supprimer cet article."),
                    ("In paragraaf 2 het woord “een” weglaten.", "Au § 2, supprimer le mot “un”.")):
            with self.subTest(row=row):
                self.assertIn("no target line (article) found after the heading", read(row, target=None).not_read)

    def test_a_sentence_that_says_nothing_to_do_is_no_instruction(self):  # 56K0909018
        am = read(("Art. 3", "Traduction SVP en Français"), REPLACE, target=None)
        self.assertIn("no target line (article) found after the heading; the sheet prints 'Traduction SVP en Français'", am.not_read)


    def test_a_lettered_list_inside_the_wording_is_no_next_part(self):
        opens = ("“Art. 3. De lijst bevat:", "“Art. 3. La liste contient:")
        first = ("A. Art. 3", "A. Art. 3")
        am = read(REPLACE, opens, ("A. Hoofdstuk een", "A. Chapitre un"), ("B. Hoofdstuk twee.”", "B. Chapitre deux.”"), target=first)
        self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "tippp", "tippp"))
        for name, rows in {
            "a letter alone": (("B.", "B."), ("Hoofdstuk twee.”", "Chapitre deux.”")),
            "articles without an instruction": (("B. Art. 4", "B. Art. 4"), ("C. Art. 5”", "C. Art. 5”")),
            "a part that is skipped": (("C: Art. 5", "C: Art. 5"), REPLACE, ("“Twee.”", "“Deux.”")),
        }.items():
            with self.subTest(name):
                self.assertRegex(read(REPLACE, opens, *rows, target=first).not_read, "reads like (the next|a) part of the amendment")

    def test_wording_ended_by_the_next_part_has_a_note(self):  # 56K1244003 no. 42
        am = read(REPLACE, ("“Een.", "“Un."), ("B: Art. 5", "B: Art. 5"), REPLACE, ("“Twee.”", "“Deux.”"), target=("A: Art. 3", "A: Art. 3"))
        self.assertEqual((am.not_read, roles(am, "nl"), sorted(n.key for n in am.notes)), ("", "tiptip", ["wording-1-fr", "wording-1-nl"]))
        self.assertIn("where the next part of the amendment begins", am.notes[0].message)

    def test_the_instruction_of_a_part_may_name_its_article(self):  # the same role in both columns
        am = read(REPLACE, ("“Een.”", "“Un.”"), ("B: Artikel 5 weglaten.", "B: Supprimer l’article 5."), target=("A: Art. 3", "A: Art. 3"))
        self.assertEqual((roles(am, "nl"), roles(am, "fr")), ("tipi", "tipi"))

    def test_a_part_that_begins_in_open_wording_and_has_no_instruction_is_not_read(self):
        opens, first = ("“Een.", "“Un."), ("A: Art. 3", "A: Art. 3")
        for name, rows in {
            "nothing": (("B: Art. 5", "B: Art. 5"),), "a letter": (("B.", "B."),),
            "a sentence of the law": (("B. Art. 5", "B. Art. 5"), ("Dit artikel is van toepassing op:", "Le présent article s’applique:")),
        }.items():
            with self.subTest(name):
                self.assertIn("no instruction follows it", read(REPLACE, opens, *rows, target=first).not_read)

    def test_a_part_whose_instructions_have_letters_too(self):
        am = read(("A. het eerste lid weglaten;", "A. supprimer l’alinéa 1er;"), ("B. het tweede lid weglaten.", "B. supprimer l’alinéa 2."),
                  ("B: Art. 5", "B: Art. 5"), ("Dit artikel weglaten.", "Supprimer cet article."), target=("A: Art. 3", "A: Art. 3"))
        self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "tiiti", "tiiti"))

    def test_wording_behind_a_number_or_a_target_is_wording(self):
        after = ("In artikel 3 een paragraaf 3 invoegen na paragraaf 2", "Dans l’article 3, insérer un paragraphe 3 après le paragraphe 2")
        self.assertEqual(roles(read(after, ("“§ 3. Een.”", "“§ 3. Un.”")), "nl"), "tip")
        am = read(REPLACE, ("“Een.”", "“Un.”"), ("B: Art. 5", "B: Art. 5"), ("“Art. 5. Twee.”", "“Art. 5. Deux.”"), target=("A: Art. 3", "A: Art. 3"))
        self.assertEqual((roles(am, "nl"), roles(am, "fr")), ("tiptp", "tiptp"))

    def test_numbers_that_are_no_mark_of_a_note(self):
        for name, first, rows, expected in (
            ("m2", ("“Per m2 geldt:", "“Par m2 vaut:"), (("2 euro per dag;”", "2 euros par jour;”"),), "tipp"),
            ("CO2", ("“De CO2-heffing bedraagt:", "“La taxe CO2 est de:"), (("2 euro per ton.”", "2 euros par tonne.”"),), "tipp"),
            ("a decimal", ("“Het bedraagt 0,5 procent, met", "“Il est de 0,5 pour cent, avec"), (("5 euro per dag.”", "5 euros par jour.”"),), "tipp"),
            ("paper", ("“Op papiermaat A4 staan", "“Le format A4 contient"), (("4 bladen per dag.”", "4 feuilles par jour.”"),), "tipp"),
            ("text follows", ("“In artikel5 staat:", "“L’article5 dit:"), (("5 euro per dag;", "5 euros par jour;"), ("6 euro per week.”", "6 euros par semaine.”")), "tippp"),
            ("a note behind a full stop", ("“Een1.”", "“Un1.”"), (("1 Zie de wet.", "1 Voir la loi."),), "tip"),
        ):
            with self.subTest(name):
                am = read(REPLACE, first, *rows)
                self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", expected, expected))

    def test_a_sentence_of_the_sponsors_is_no_instruction(self):
        for row in (("Met dit amendement willen wij artikel 5 vervangen.", "Par cet amendement nous voulons remplacer l’article 5."),
                    ("De indieners willen artikel 5 aanpassen.", "Les auteurs veulent adapter l’article 5.")):
            with self.subTest(row):
                self.assertIn("no target line", read(row, target=None).not_read)

    def test_a_justification_heading_in_lower_case(self):
        am = read(REPLACE, ("“Een.”", "“Un.”"), ("Verantwoording", "Justification"), ("Omdat het beter is.", "Parce que c’est mieux."), why=())
        self.assertEqual((am.not_read, roles(am, "nl"), am.text("nl", "justification")), ("", "tip", "Omdat het beter is."))
        form = read(REPLACE, ("“Formulier:", "“Formulaire:"), ("Verantwoording:", "Justification:"), ("Twee.”", "Deux.”"), why=())
        self.assertIn("it may be part of the wording", form.not_read)


class WordingTests(SimpleTestCase):
    def check(self, expected, *rows):
        am = read(*rows)
        self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", expected, expected))
        return am

    def test_a_mark_turned_round_is_wording_as_beside(self):  # 56K0176002, 56K1093006
        am = self.check("tip", REPLACE, ("”Art. 3. Nieuw.”", "“Art. 3. Nouveau.”"))
        self.assertEqual(am.text("nl", "proposed"), "”Art. 3. Nieuw.”")  # as printed

    def test_wording_without_its_opening_mark(self):  # 56K0461002, 56K1378033
        self.check("tippp", REPLACE, ("Art. 3. Nieuw:", "“Art. 3. Nouveau:"), ("a) een;", "a) un;"), ("b) twee.”", "b) deux.”"))

    def test_a_mark_that_never_closes_does_not_make_the_next_instruction_wording(self):  # 56K1105002
        self.check("tiipip", ("De volgende wijzigingen aanbrengen:", "Apporter les modifications suivantes:"),
                   ("1° het eerste lid vervangen als volgt:", "1° remplacer l’alinéa 1er par ce qui suit:"), ("“Een;", "“Un.”;"),
                   ("2° het tweede lid vervangen als volgt:", "2° remplacer l’alinéa 2 par ce qui suit:"), ("“Twee.”", "“Deux.”"))

    def test_a_misprint_inside_an_instruction_changes_nothing(self):  # 56K1062002
        self.check("ti", ("Tussen het woord “een” en het woord ”twee”, het woord “drie” invoegen.", "Insérer le mot “trois” entre le mot “un” et le mot “deux”."))

    def test_both_columns_misprinted_in_an_instruction_that_announces_nothing(self):  # 56K1127013
        self.check("ti", ("De woorden “een” vervangen door de woorden “twee”.”", "Remplacer les mots “un” par les mots “deux”.”"))

    def test_both_columns_misprinted_under_one_announcement(self):  # 56K1378033
        self.check("tippp", REPLACE, ("“Een;", "“Un;"), ("Vanaf juli:”.", "À partir de juillet:”."), ("De Koning kan.”", "Le Roi peut.”"))

    def test_an_instruction_between_two_wordings_is_found_without_the_marks(self):
        self.check("tipip", ("Het eerste lid vervangen als volgt:", "Remplacer l’alinéa 1er par ce qui suit:"), ("”Een.”", "”Un.”"),
                   ("Het tweede lid vervangen als volgt:", "Remplacer l’alinéa 2 par ce qui suit:"), ("”Twee.”", "”Deux.”"))

    def test_columns_whose_paragraphs_do_not_stand_side_by_side_are_not_read(self):
        am = read(REPLACE, ("”Art. 3. Nieuw.", "“Art. 3. Nouveau. Et la suite.”"), ("En het vervolg.”", None))
        self.assertIn("a quotation mark at", am.not_read)

    LISTED = (("a) het eerste lid vervangen als volgt:", "a) remplacer l’alinéa 1er par ce qui suit:"), ("“Een.", "“Un."),
              ("b) het tweede lid vervangen als volgt:", "b) remplacer l’alinéa 2 par ce qui suit:"), ("“Twee.”", "“Deux.”"))

    def test_a_mark_that_never_closes_in_both_columns(self):  # 56K1342003: the item after a) is an instruction, as a) is
        closed = (self.LISTED[0], ("“Een “x”.", "“Un “x”."), *self.LISTED[2:])
        am = self.check("tipip", *closed)
        self.assertEqual([n.key for n in am.notes], ["wording-1-nl", "wording-1-fr"])
        self.assertIn("neither fits its marks better", read(*self.LISTED).not_read)  # where the first wording ends is not printed

    def test_wording_that_itself_gives_orders(self):  # 56K1160002, 56K1401007: its list starts inside the wording
        self.check("tipppp", REPLACE, ("“Art. 3. In artikel 5:", "“Art. 3. Dans l’article 5:"), ("a) het woord “een” weglaten;", "a) supprimer le mot “un”;"),
                   ("b) het woord “twee” weglaten;", "b) supprimer le mot “deux”;"), ("c) het woord “drie” weglaten.”", "c) supprimer le mot “trois”.”"))

    def test_changes_that_stand_in_quotation_marks_are_not_read_as_wording(self):  # 56K1754005
        am = read(("De volgende wijzigingen aanbrengen:", "Apporter les modifications suivantes:"), ("“a) het eerste lid weglaten;", "“a) supprimer l’alinéa 1er;"),
                  ("b) het tweede lid weglaten.”", "b) supprimer l’alinéa 2.”"))
        self.assertIn("announces changes and the sheet prints them in quotation marks", am.not_read)

    def test_the_next_instruction_behind_wording_that_never_closes_is_not_wording(self):
        am = read(REPLACE, ("“Een.", "“Un."), ("Het tweede lid weglaten.", "Supprimer l’alinéa 2."))
        self.assertIn("do not divide the amendment alike", am.not_read)

    def test_an_instruction_that_goes_on_behind_a_bracket(self):  # 56K1280009 no. 17
        first = ("In de kolom (4)", "Dans la colonne (4)")
        am = read(first, ("“Krediet”, het bedrag “2”\nvervangen door “1”.", "“Crédit”, remplacer le montant “2”\npar “1”."))
        self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "tii", "tii"))

    def test_the_note_says_what_is_there(self):
        am = read(REPLACE, ("‘Een.”", "“Un.”"))
        self.assertIn("opens with the single mark ‘", am.notes[0].message)
        weg = ("De woorden “een” weglaten”.", "Supprimer les mots “un”.")
        self.assertIn("it has no proposed wording, as in the French column", read(weg).notes[0].message)

    def test_an_instruction_that_goes_on_with_a_quotation_mark(self):  # 56K0854012, over a page
        self.check("tii", ("Op de lijn “Een” het bedrag", "À la ligne “Un”, le montant"), ("“18” vervangen door “19”.", "“18” est remplacé par “19”."))

    def test_the_note_names_the_mark_and_the_column_the_division_came_from(self):
        am = read(REPLACE, ("”Art. 3. Nieuw.”", "“Art. 3. Nouveau.”"))
        note, = am.notes
        self.assertEqual((note.key, note.anchor), ("wording-1-nl", "p1-7"))
        self.assertIn("the quotation marks of the Dutch column are misprinted (the wording at p1-7 opens with the closing mark ”)", note.message)
        self.assertIn("as in the French column beside it", note.message)
        self.assertEqual(read(REPLACE, ("“Art. 3. Nieuw.”", "“Art. 3. Nouveau.”")).notes, [])

    def test_the_other_column_decides_only_when_it_is_certain_itself(self):
        for name, rows in {
            "it has a fault of its own": (("”Art. 3. Nieuw.”", "“Art. 3. Nouveau."), ("Artikel 4 weglaten.", "Supprimer l’article 4.")),
            "its marks close early": (("“Een.", "“Un.”"), ("Twee.”", "Deux."), ("Drie.", "Trois.”")),
        }.items():
            with self.subTest(name):
                self.assertIn("quotation mark", read(REPLACE, *rows).not_read)
        shifted = read(("1° het eerste lid weglaten;", "1° supprimer l’alinéa 1er; 2° remplacer l’alinéa 2 par ce qui suit:"),
                       ("2° het tweede lid vervangen als volgt:", "“Deux.”"), ("”Twee.”", "3° supprimer l’alinéa 3."))
        self.assertIn("a quotation mark at p1-9 closes wording", shifted.not_read)  # the paragraphs stand side by side and are not the same ones

    def test_announced_wording_that_announces_wording(self):  # 56K0272002, 56K1018002
        self.check("tipp", ("Dit artikel aanvullen met een bepaling onder c), luidende:", "Compléter cet article par un c), rédigé comme suit:"),
                   ("c) het 7° wordt vervangen als volgt:", "c) le 7° est remplacé par ce qui suit:"), ("“7° nieuw.”", "“7° nouveau.”"))

    def test_announced_wording_that_is_not_found(self):
        am = read(REPLACE, ("Art. 3. Nieuw.", "Art. 3. Nouveau."))
        self.assertIn("announces wording and none was found after it", am.not_read)
        self.check("tii", ("Dit verzoek wijzigen als volgt:", "Modifier cette demande:"), ("a) het woord “een” weglaten.", "a) supprimer le mot “un”."))  # 56K0492005

    def test_the_same_wording_inside_the_line_and_on_a_line_of_its_own(self):  # 56K1065003: one instruction in both (AMD-6)
        am = read(("Aanvullen met de volgende woorden:\n“voor 2025”.", "Compléter par les mots “pour 2025”."))
        self.assertEqual((am.not_read, roles(am, "nl"), roles(am, "fr")), ("", "ti", "ti"))
