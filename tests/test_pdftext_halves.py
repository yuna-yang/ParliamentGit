"""PDF-16 (pdftext-0.10): the gutter between the two languages of a page holds for its headings and tables."""
from django.test import SimpleTestCase

from .pdf_builder import justified
from .test_pdftext_cells import blocks, line, lines
from .test_pdftext_columns import bilingual

NL = ["De artikelen van het ontwerp hebben betrekking op een", "regeling die in de wet van de vorige eeuw staat en",
      "die vandaag geen nut meer heeft voor de burgers en de", "ondernemingen. De opbrengst van de regeling is zeer",
      "bescheiden en de kosten van de inning zijn hoger dan", "wat zij de Schatkist ieder jaar nog oplevert."]
FR = ["Les articles du projet de loi concernent un régime qui", "trouve son origine dans la loi du dix-neuvième siècle et",
      "qui n'a plus aucune utilité pour les citoyens ni pour les", "entreprises. Les recettes de ce régime sont par ailleurs",
      "très modestes et les frais de la perception dépassent ce", "qu'il rapporte encore chaque année au Trésor."]

PAGE = dict(x0=48, split=289, start=306, x1=547)
RULE = line(297.5, 90, 760)


def page(*items, rule=True, columns=True):
    """A sheet with a drawn rule between its Dutch and its French half, and these things lower on it."""
    return [*([RULE] if rule else []), *(bilingual([*NL, *NL], [*FR, *FR], top=100, **PAGE) if columns else []), *items]


class HalvesTests(SimpleTestCase):
    def test_headings_at_different_heights(self):
        """56K0674004 p.3, 56K0671002 p.4: no line of the band has words in both halves."""
        for name, items in {
            "side by side": [(125, 330, "VERANTWOORDING"), (394, 338, "JUSTIFICATION")],
            "French first": [(394, 330, "JUSTIFICATION"), (125, 341, "VERANTWOORDING"), (317, 352, "Voir la justification de l'amendement 5."),
                             (60, 363, "Zie de verantwoording van amendement 5.")],
        }.items():
            for rule in (True, False):
                with self.subTest(name, rule=rule):
                    found = blocks(*page(*items, rule=rule))
                    for _, _, text in items:
                        side = [b for b in found if text in b]
                        self.assertEqual(len(side), 1, found)
                        self.assertFalse(any(other in side[0] for x, _, other in items if (x < 297) != (dict((t, a) for a, _, t in items)[text] < 297)), found)

    def test_prose_at_different_heights(self):
        """56K1112002 p.24: the lines of the two halves alternate, a full-width line under them."""
        items = [*justified(48, 289, 330, NL[0]), *justified(306, 547, 335, FR[0]), *justified(48, 289, 341, NL[1]), *justified(306, 547, 346, FR[1]),
                 (230, 358, "Frieda Gijbels en Kathleen Depoorter")]
        found = blocks(*page(*items))
        self.assertIn([NL[0], NL[1]], found)
        self.assertIn([FR[0], FR[1]], found)

    def test_lines_one_under_the_other_are_no_columns(self):
        """A short line on the left and one on the right below it stand in no two columns, unless the rule between the
        halves stands beside both (56K1379005 p.17, 56K1536002 p.13)."""
        items = [(60, 330, "Gedaan te Brussel"), (420, 342, "De voorzitter")]
        for bottom in (None, 250):
            with self.subTest(bottom=bottom):
                rule = [line(297.5, 90, bottom)] if bottom else []
                self.assertIn(["Gedaan te Brussel", "De voorzitter"], blocks(*rule, *page(*items, rule=False)))
        found = blocks(*page(*items))
        self.assertIn(["Gedaan te Brussel"], found)
        self.assertIn(["De voorzitter"], found)

    def test_a_page_of_one_language_has_no_halves(self):
        """Lines at different heights beside a gutter between two columns of one language: a label and its answers."""
        items = [(125, 330, "VERANTWOORDING"), (394, 338, "TOELICHTING")]
        found = blocks(*bilingual([*NL, *NL], [*NL[::-1], *NL[::-1]], top=100, **PAGE), *items)
        self.assertIn(["VERANTWOORDING", "TOELICHTING"], found)

    FIGURES = [(x, 330 + 15 * i, text) for i in range(6) for x, text in ((138, str(1980 + i)), (192, str(150 + i)), (396, str(1980 + i)), (450, str(150 + i)))]

    def test_no_table_crosses_the_rule_between_the_halves(self):
        """56K1405009 p.6: the same table of figures in both halves."""
        cells = [str(v) for i in range(6) for v in (1980 + i, 150 + i)]
        for name, rules in {"the page's rule": [], "and the tables' own": [line(x, 318, 412) for x in (130, 175, 230, 388, 435, 490)]}.items():
            with self.subTest(name):
                found = blocks(*rules, *page(*self.FIGURES))
                self.assertEqual(found.count(cells), 2, found)

    def test_a_table_over_the_whole_page_stays_one(self):
        """56K0855001 p.11 and p.14: the rule between the halves ends above a table that runs across the page, or goes on
        through it."""
        rows = [[("Vastleggingen", 48), *((str(4700 + i), 130 + 45 * i) for i in range(7)), ("Engagements", 460)],
                [("Vereffeningen", 48), *((str(3900 + i), 130 + 45 * i) for i in range(7)), ("Liquidations", 460)]] * 2
        items = [(x, 330 + 14 * i, text) for i, row in enumerate(rows) for text, x in row]
        for bottom in (250, 760):
            with self.subTest(bottom=bottom):
                found = blocks(line(297.5, 90, bottom), *page(*items, rule=False))
                self.assertIn([text for row in rows for text, _ in row], found)

    def test_equal_figures_under_the_rule_stay_in_their_row(self):
        """56K0855001 p.6: the same amount for every year, in a table that stands below the end of the rule."""
        rows = [["Vastleggingen", *["312"] * 6, "Engagements"], ["Vereffeningen", *["312"] * 6, "Liquidations"]] * 2
        items = [(x, 330 + 14 * i, text) for i, row in enumerate(rows) for x, text in zip((48, 140, 185, 230, 330, 375, 420, 470), row)]
        self.assertIn([text for row in rows for text in row], blocks(line(297.5, 90, 250), *page(*items, rule=False)))

    def test_equal_figures_with_the_rule_through_them_stay_in_their_row(self):
        """A table across the page begins with its label on the left and ends with it on the right; two tables both begin
        with theirs. The amount is the same for every year, so the figures alone do not tell."""
        rows = [["Vastleggingen", *["312"] * 6, "Engagements"], ["Vereffeningen", *["312"] * 6, "Liquidations"]]
        for name, table in {"amounts": rows * 2, "under years": [["(in euro)", *(str(y) for y in range(2024, 2030)), "(en euros)"], *rows * 2]}.items():
            with self.subTest(name):
                items = [(x, 330 + 14 * i, text) for i, row in enumerate(table) for x, text in zip((48, 140, 185, 230, 330, 375, 420, 470), row)]
                self.assertIn([text for row in table for text in row], blocks(*page(*items)))

    def test_two_tables_with_labels_and_equal_figures(self):
        rows = [("Uitgaven", "Dépenses"), ("Ontvangsten", "Recettes"), ("Saldo", "Solde")] * 2
        items = [(x, 330 + 14 * i, text) for i, (nl, fr) in enumerate(rows)
                 for x, text in ((60, nl), (160, str(100 + i)), (210, "312"), (320, fr), (420, str(100 + i)), (470, "312"))]
        found = blocks(*page(*items))
        for side in (0, 1):
            self.assertIn([cell for i, row in enumerate(rows) for cell in (row[side], str(100 + i), "312")], found)

    def test_the_longest_rule_in_the_gutter_is_the_one_between_the_languages(self):
        """56K1405009 p.6: short strokes in the gutter besides the rule of the page."""
        cells = [str(v) for i in range(6) for v in (1980 + i, 150 + i)]
        found = blocks(line(294, 92, 130), *page(*self.FIGURES), line(300, 700, 740))
        self.assertEqual(found.count(cells), 2, found)

    def test_a_rule_that_begins_lower_parts_no_table(self):
        """56K0855001 p.6: the table stands above the rule between the halves."""
        items = [(x, 100 + 15 * i, text) for x, y, text in self.FIGURES[:4] for i in range(6)]
        rule = line(297.5, 215, 420)
        found = blocks(rule, *bilingual([*NL, *NL], [*FR, *FR], top=230, **PAGE), *items)
        self.assertFalse(any(b == ["1980", "150"] * 6 for b in found), found)

    def test_four_lines_beside_a_drawn_rule_show_the_two_languages(self):
        """56K0671002 p.4: a short sheet; without the rule four lines are too few."""
        items = [(125, 330, "VERANTWOORDING"), (394, 338, "JUSTIFICATION")]
        found = blocks(line(297.5, 90, 250), *bilingual(NL[:4], FR[:4], top=100, **PAGE), *items)
        self.assertIn(["VERANTWOORDING"], found)
        self.assertIn(["JUSTIFICATION"], found)

    def test_a_row_of_asterisks_is_no_pair_of_columns(self):
        """56K0912001 p.8: two asterisks beside each other, a third between them and lower."""
        for items in ([(280, 330, "*"), (310, 335, "*"), (295, 341, "*")], [(167, 330, "*"), (424, 330, "*")]):
            with self.subTest(items=items):
                found = blocks(*page(*items))
                self.assertEqual(sum("*" in b or "* *" in b for b in found), 1, found)

    def test_few_lines_without_a_rule_show_no_two_languages(self):
        """56K1038001 p.33: four lines beside each other on a page of tables."""
        items = [(125, 330, "VERANTWOORDING"), (394, 338, "JUSTIFICATION")]
        found = blocks(*bilingual(NL[:4], FR[:4], top=100, **PAGE), *items)
        self.assertIn(["VERANTWOORDING", "JUSTIFICATION"], found)

    def test_a_table_with_labels_in_two_languages_stays_one(self):
        """The label in Dutch, the figures, the label in French: the figures stay with the label before them."""
        nl = ["Uitgaven van de dienst voor het jaar", "Ontvangsten van de dienst en de regie", "Saldo van de rekening op het einde", "Personeel van de dienst in het jaar"]
        fr = ["Dépenses du service pour cette année", "Recettes du service et de la régie", "Solde du compte à la fin de l'année", "Personnel du service dans l'année"]
        items = [item for i in range(12) for item in ((48, 100 + 15 * i, nl[i % 4]), (260, 100 + 15 * i, str(1000 + i)), (320, 100 + 15 * i, fr[i % 4]))]
        found = blocks(*items)
        self.assertIn([cell for i in range(12) for cell in (nl[i % 4], str(1000 + i))], found)
        found = blocks(*items, (48, 330, "Algemeen totaal"), (320, 337, "Total général"))
        self.assertIn(["Algemeen totaal", "Total général"], found)

    def test_one_stretched_line_printed_four_times_makes_no_columns(self):
        """56K1378029 p.31: the same justified line under each rate."""
        text = "accijns: 0 euro per MWh (bovenste"
        items = [item for i in range(5) for item in (*justified(60, 289, 330 + 60 * i, text), (48, 342 + 60 * i, "verbrandingswaarde);"),
                                                     *justified(306, 547, 330 + 60 * i, "droit d'accise: 0 euro par MWh (pouvoir calori"), (306, 342 + 60 * i, "fique supérieur);"))]
        found = lines(*page(*items))
        self.assertEqual(found.count(text), 5, [x for x in found if x not in (*NL, *FR)])

    def test_a_form_with_equal_rows_keeps_its_columns(self):
        """The rows of a form are equal too, but their spaces are not stretched."""
        items = [item for i in range(5) for item in ((60, 100 + 14 * i, "Advies"), (200, 100 + 14 * i, "Ja"), (260, 100 + 14 * i, "Neen"))]
        self.assertEqual(lines(*items), [cell for cell in ("Advies", "Ja", "Neen") for _ in range(5)])
