"""PDF-15 (pdftext-0.10): columns and cells that were stored joined into one line."""
import io

import pdfplumber
from django.test import SimpleTestCase

from legislation.pdftext import drawn_boxes, extract_blocks, painted_page

from .pdf_builder import justified, pdf, turned, width, words_at
from .test_pdftext_columns import FR, NL, bilingual

PROSE = ["De minister licht de bepalingen van het ontwerp toe en wijst", "op de gevolgen die zij hebben voor de gemeenten en voor de",
         "diensten die de aanvragen van de burgers moeten behandelen", "binnen de termijn van dertig dagen die de wet hun daarvoor", "oplegt en die niet verlengd kan worden zonder akkoord."]


def line(x, top, bottom, width=0.5, colour="0 G"):
    return b"q %s %g w %g %g m %g %g l S Q\n" % (colour.encode(), width, x, 842 - top, x, 842 - bottom)


def blocks(*items):
    found = extract_blocks(pdf([list(items)]))[1]
    return [[cell for line in b.text.split("\n") for cell in line.split("\t")] for b in found if b.role == "body"]


def lines(*items):
    return [cell for block in blocks(*items) for cell in block]


class RuledCellTests(SimpleTestCase):
    def prose(self, top=300):
        return [(60, top + 12 * i, text) for i, text in enumerate(PROSE)]

    def test_the_words_of_one_row_are_parted_by_a_drawn_rule(self):
        """56K0484001 p.15: a table row alone among lines that take no gutter."""
        row = [(60, 200, "Korte beschrijving van het ontwerp"), (235, 200, "Afdeling 4 van het besluit")]
        for rules in ([line(228, 188, 206)], [line(228, 188, 197), line(228, 197, 206)],  # whole, and piece by piece
                      [b"q 0 G .5 w 55 636 173 18 re S 228 636 200 18 re S Q\n"]):  # the sides of drawn boxes
            with self.subTest(rules=rules):
                found = lines(*rules, *row, *self.prose())
                self.assertIn("Korte beschrijving van het ontwerp", found)
                self.assertIn("Afdeling 4 van het besluit", found)
                self.assertTrue(set(PROSE) <= set(found))
        self.assertIn("Korte beschrijving van het ontwerp Afdeling 4 van het besluit", lines(row[0], (217, 200, row[1][2]), *self.prose()))

    def test_a_rule_that_is_not_seen_parts_nothing(self):
        """56K1574001 p.16: the middle line of the page under a sheet painted over it."""
        x = 60 + 98  # in a word space of the first line
        for name, items in {"covered": [line(x, 100, 700), b"q 1 g 0 0 595 842 re f Q\n"], "white": [line(x, 100, 700, colour="1 G")],
                            "grey on grey": [b"q .9 g 50 400 500 200 re f Q\n", line(x, 295, 355, colour=".9 G")]}.items():
            with self.subTest(name):
                self.assertEqual(lines(*items, *self.prose()), PROSE)

    def test_a_rule_over_a_sheet_is_seen(self):
        with pdfplumber.open(io.BytesIO(pdf([[b"q 1 g 0 0 595 842 re f Q\n", line(200, 100, 160)]]))) as doc:
            page, _ = painted_page(doc, doc.pages[0])
            (x0, top, x1, bottom), = drawn_boxes(page)
        self.assertEqual([round(v, 1) for v in ((x0 + x1) / 2, top, bottom)], [200, 100, 160])

    def test_a_rule_covered_in_part_is_seen_beside_the_cover(self):
        with pdfplumber.open(io.BytesIO(pdf([[line(200, 100, 160), b"q 1 g 100 712 200 100 re f Q\n"]]))) as doc:
            page, _ = painted_page(doc, doc.pages[0])
            (_, top, _, bottom), = drawn_boxes(page)
        self.assertEqual((round(top), round(bottom)), (130, 160))

    def test_a_rule_half_under_the_ground_of_a_cell_is_seen(self):
        with pdfplumber.open(io.BytesIO(pdf([[line(200, 100, 160, width=1), b"q .9 g 199.9 660 100 100 re f Q\n"]]))) as doc:
            page, _ = painted_page(doc, doc.pages[0])
            self.assertEqual(len([b for b in drawn_boxes(page) if b[2] - b[0] <= 2]), 1)

    def test_a_short_upright_sign_parts_no_line(self):
        """The "|" of a form, drawn as a line."""
        self.assertEqual(lines((60, 200, "Positieve impact"), line(140, 192, 201), (146, 200, "Geen impact"), *self.prose())[0], "Positieve impact Geen impact")

    def test_wrapped_cells_between_rules_are_read_cell_by_cell(self):
        found = blocks(line(228, 188, 230), (60, 200, "Korte beschrijving"), (60, 212, "van het ontwerp"), (235, 200, "Afdeling 4 van"), (235, 212, "het besluit"), *self.prose())
        self.assertEqual(found[:2], [["Korte beschrijving", "van het ontwerp"], ["Afdeling 4 van", "het besluit"]])

    def test_one_path_that_draws_a_whole_grid(self):
        """56K1911001 p.57: every rule of a table in one filled path."""
        grid = b"q 0 g 55 600 300 1 re 55 660 300 1 re 200 600 1 61 re f Q\n"
        with pdfplumber.open(io.BytesIO(pdf([[grid]]))) as doc:
            page, _ = painted_page(doc, doc.pages[0])
            self.assertEqual(sum(1 for x0, top, x1, bottom in drawn_boxes(page) if bottom - top > 50 and abs(x0 - 200) < 1), 1)

    def test_the_rows_of_a_table_between_two_columns_of_text(self):
        """56K0855001 p.12: the text above and under the table has one gutter, the rows have a rule between all cells."""
        left = ["Activiteit 3 : de uitgaven verbonden aan", "de opdrachten uitgevoerd door het", "Ministerie van Landsverdediging, zoals"]
        right = ["Activité 3 : les dépenses liées aux", "missions accomplies par le ministère", "de la Défense, telles que décrites"]
        cells, xs = ["(in duizend", "2023", "2024", "2025", "2026", "2027", "2028", "(en milliers"], [55]
        items = []
        for top in (100, 148):
            for i, (a, b) in enumerate(zip(left, right)):
                items += [*justified(60, 245, top + 12 * i, a), *justified(265, 440, top + 12 * i, b)]
        xs[1:] = [55 + sum(width(text) + 5 for text in cells[:n + 1]) for n in range(len(cells))]
        items += [line(x, 126, 140) for x in xs]
        items += [(x - 2 - width(text), 136, text) for x, text in zip(xs[1:], cells)]  # each up to its rule, 2 pt from it
        found = lines(*items)
        self.assertTrue(set(cells) <= set(found), found)
        self.assertTrue(set(left + right) <= set(found), found)


class GutterTests(SimpleTestCase):
    """Columns with no drawn rule between them."""
    LEFT = ["Auteur", "Bevoegd regeringslid", "Contactpersoon beleidscel", "Overheidsdienst", "Titel van het ontwerp", "Impactanalyses", "Bronnen", "Toelichting"]
    RIGHT = ["David Clarinval", "Minister van Landbouw", "Caroline De Praeter", "FOD Volksgezondheid", "Wet houdende bekrachtiging", "Ja", "Geen bronnen", "Zie de memorie"]

    def form(self, long):
        """A form whose answers start at x 200, and one label `long` that ends 4.2 pt or 5.5 pt before it."""
        items = [item for i, (a, b) in enumerate(zip(self.LEFT, self.RIGHT)) for item in ((60, 100 + 30 * i, a), (200, 100 + 30 * i, b))]
        return [*items, (200 - long - width("Contactpersoon overheidsdienst"), 340, "Contactpersoon overheidsdienst"), (200, 340, "Erik Pottie")]

    def test_a_label_as_long_as_its_column_is_wide(self):
        """56K0484001 p.15: one label ends near the answers, and hides the gutter of the other lines no more."""
        for long in (5.5, 9):
            with self.subTest(long):
                found = lines(*self.form(long))
                self.assertTrue({"Contactpersoon overheidsdienst", "Erik Pottie", *self.LEFT, *self.RIGHT} <= set(found), found)

    def test_two_labels_that_together_leave_too_narrow_a_strip(self):
        """One label ends near the answers and another answer starts a little before them."""
        items = [item for i, (a, b) in enumerate(zip([*self.LEFT, *self.LEFT], [*self.RIGHT, *self.RIGHT]))
                 for item in ((60, 100 + 30 * i, a), (199 if i == 3 else 200, 100 + 30 * i, b))]
        found = lines(*items, (194.6 - width("Contactpersoon overheidsdienst"), 700, "Contactpersoon overheidsdienst"), (200, 700, "Erik Pottie"))
        self.assertTrue({"Contactpersoon overheidsdienst", "Erik Pottie", *self.LEFT, *self.RIGHT} <= set(found), found)

    def test_loosely_set_prose_is_not_cut(self):
        """Four lines whose stretched spaces meet at one place by chance, but for one line."""
        prose = ["aanvraag in overheid b koning regering op commissie termijn de", "aanvraag zij 12 en dat koning voorstel bepaling besluit voor regering b te",
                 "in c de commissie volksgezondheid van in dat en termijn van het", "besluit te in op die en lid a dossier in artikel aanvraag bepaling artikel b"]
        self.assertEqual(lines(*[item for i, text in enumerate(prose) for item in justified(60, 410, 460 + 12 * i, text)]), prose)

    def test_signs_in_a_ruled_table_stay_in_their_cells(self):
        middle = ["%", "€", "Geen", "a)", "§", "II."]
        items = [line(x, 90, 90 + 20 * len(middle)) for x in (55, 190, 270, 400)]
        for i, sign in enumerate(middle):
            items += [(60, 104 + 20 * i, "Gemeente %s" % "ABCDEF"[i]), (195, 104 + 20 * i, sign), (275, 104 + 20 * i, "Goedgekeurd %s" % "ABCDEF"[i])]
        found = lines(*items)
        self.assertTrue({*middle, *("Goedgekeurd %s" % c for c in "ABCDEF")} <= set(found), found)

    def test_signs_and_letters_of_a_table_without_rules_stay_in_their_cells(self):
        for middle in (["%", "Geen"] * 3, ["€", "Geen"] * 3, ["Geen", "a)", "b)", "Geen", "II.", "c)"]):
            with self.subTest(middle):
                items = []
                for i, sign in enumerate(middle):
                    items += [(60, 104 + 20 * i, "Gemeente %s" % "ABCDEF"[i]), (195, 104 + 20 * i, sign), (275, 104 + 20 * i, "Goedgekeurd %s" % "ABCDEF"[i])]
                found = lines(*items)
                self.assertEqual(sum(text in middle for text in found), 6, found)

    def test_a_drawn_rule_keeps_a_mark_from_the_next_cell(self):
        items = [line(x, 90, 210) for x in (55, 190, 270, 400)]
        for i, sign in enumerate("abcdef"):
            items += [(60, 104 + 20 * i, "Gemeente"), (195, 104 + 20 * i, sign + ")"), (275, 104 + 20 * i, "Goedgekeurd")]
        found = lines(*items)
        self.assertEqual(found.count("Goedgekeurd"), 6, found)

    def test_an_indented_list_of_two_lines_beside_its_translation(self):
        """56K1822001 p.42: the first line of each side is indented, so neither edge is that of the page's gutter on
        both sides; the page shows the gutter on many lines."""
        items = bilingual([*NL, *NL[:5], ""], [*FR, *FR[:5], ""], x0=60, split=255, start=264, x1=460, top=300)
        items += [*justified(64, 255, 200, "1° het uitvoeren van alle testen en van"), *justified(269, 460, 200, "1° procéder à un test écrit et oral et à une"),
                  (60, 212, "risicotaxatie;"), (264, 212, "évaluation des risques ;")]
        found = lines(*items)
        stretched = [*justified(65, 255, 240, "3° uitvoeren van testen"), *justified(269, 460, 240, "3° mener des recherches scientifiques, y"),
                     *justified(60, 255, 252, NL[0]), *justified(264, 460, 252, FR[0]), *justified(60, 255, 264, NL[1]), *justified(264, 460, 264, FR[1])]
        self.assertIn("3° uitvoeren van testen", lines(*items[:-2], *stretched))  # 56K1822001 p.44
        for text in ("1° het uitvoeren van alle testen en van", "1° procéder à un test écrit et oral et à une", "risicotaxatie;", "évaluation des risques ;"):
            self.assertIn(text, found)

    def test_a_word_of_a_stretched_line_at_the_edge_of_a_column_is_not_cut_off(self):
        """56K1469001 p.108: a justified line of prose whose last word starts where a table's column does."""
        rows = [item for i in range(10) for item in ((60, 300 + 14 * i, "Dotatie"), (222, 300 + 14 * i, "%d.%d" % (100 + i, i)))]
        words, x = "Depuis l'année budgétaire 2016 la dotation".split(), 222
        line_, at = [(222, 200, words[-1])], 222
        for word in reversed(words[:-1]):
            at -= 11 + width(word)
            line_.append((at, 200, word))
        self.assertIn(" ".join(words), lines(*sorted(line_), (at, 212, "résiduaire est calculée"), *rows))

    def test_one_short_cell_beside_a_justified_column(self):
        """56K1182001 p.169: "Opgeheven" beside an article of several lines."""
        text = ["3° hij die in een van de in artikel 444", "van het Strafwetboek bedoelde gevallen", "aanzet tot haat of geweld jegens een",
                "groep, een gemeenschap of de leden", "ervan, wegens een van de criteria,"]
        items = [item for i, t in enumerate(text) for item in justified(60, 236, 200 + 12 * i, t)]
        found = lines(*items, (249, 200, "Opgeheven"))
        self.assertEqual(sorted(found), sorted([*text, "Opgeheven"]))

    def test_a_list_mark_goes_with_its_text(self):
        """56K1571001 p.94: "b." stands alone between two answers."""
        nl = ["Pour le secteur des dispositifs", "enregistrement des informations", "surveillance du marché dans", "disponible sur le site web"]
        items = []
        for k in range(3):
            y = 100 + 80 * k
            items += [(60, y, "a."), (80, y, nl[0]), (250, y, "b."), (275, y, "Pas de changement"), (275, y + 12, "pour les médicaments")]
            items += [(80, y + 12 * i, t) for i, t in enumerate(nl) if i]
        found = lines(*items)
        self.assertEqual(found.count("b. Pas de changement"), 3, found)

    def test_a_row_of_asterisks_is_one_line(self):
        self.assertIn("* * *", lines((220, 200, "*"), (240, 200, "*"), (260, 200, "*"), line(250, 100, 300),
                                     *[(60, 300 + 12 * i, t) for i, t in enumerate(PROSE)]))


class ContinuedColumnTests(SimpleTestCase):
    """The last lines of a text in two columns, alone on the next page (56K1620001 p.518)."""
    EDGES = dict(x0=68.6, split=289.7, start=295.8, x1=516.9)

    def second_page(self, first, *items):
        return [b.text for b in extract_blocks(pdf([first, list(items)]))[1] if b.role == "body" and b.page == 2]

    def test_the_last_lines_go_on_in_the_columns_of_the_page_before(self):
        text = "3° op verzoek van de ministers, onder leiding van"
        found = self.second_page(bilingual([*NL, *NL], [*FR, *FR], **self.EDGES), *justified(68.6, 289.7, 100, text), (68.6, 112, "Kenniscentrum."),
                                 *justified(295.8, 516.9, 100, text), (295.8, 112, "Kenniscentrum."))
        self.assertEqual(found, [text + "\nKenniscentrum."] * 2)

    def test_full_lines_after_a_page_of_columns_stay_whole(self):
        found = self.second_page(bilingual([*NL, *NL], [*FR, *FR], **self.EDGES),
                                 *[item for i, text in enumerate(PROSE[:2]) for item in justified(68.6, 516.9, 100 + 12 * i, text)])
        self.assertEqual(found, ["\n".join(PROSE[:2])])

    def test_a_column_of_numbers_is_not_carried_over(self):
        """56K1416001 p.38: the number of a footnote stays with its note."""
        notes = [item for i in range(10) for item in ((60, 100 + 14 * i, str(i % 9 + 1)), (74, 100 + 14 * i, NL[i % 6]))]
        self.assertEqual(self.second_page(notes, (60, 100, "1"), (74, 100, "GwH 14 mei 2020, nr. 67/2020,"), (74, 112, "overweging B.33.")),
                         ["1 GwH 14 mei 2020, nr. 67/2020,\noverweging B.33."])

    def test_one_line_of_prose_that_fits_the_columns_by_chance(self):
        """Its space at the gutter is as wide as its others."""
        left, right = "op verzoek van de ministers en onder leiding van", "het Kenniscentrum dat de aanvraag onderzoekt en"
        x0 = 289.7 - width(left) - 6.1 * left.count(" ")
        items = [*justified(x0, 289.7, 100, left), *justified(295.8, 295.8 + width(right) + 6.1 * right.count(" "), 100, right)]
        self.assertEqual(self.second_page(bilingual([*NL, *NL], [*FR, *FR], **self.EDGES), *items), [left + " " + right])

    def test_two_cells_that_do_not_fill_the_columns_stay_as_they_are(self):
        """The line has words on both sides of the gutter of the page before, and touches none of its edges."""
        text = "Volksgezondheid en van de minister die de Economische Zaken"
        found = self.second_page(bilingual([*NL, *NL], [*FR, *FR], **self.EDGES), *words_at(60, 100, text.split()))
        self.assertEqual(found, [text])

    def test_columns_of_turned_text_are_not_carried_over_a_page_without_any(self):
        text = "3° op verzoek van de ministers, onder leiding van"
        columns = [turned(90, x, y, word) for x, y, word in bilingual([*NL, *NL], [*FR, *FR], **self.EDGES)]
        rest = [turned(90, x, y, word) for x, y, word in (*justified(68.6, 289.7, 100, text), (68.6, 112, "Kenniscentrum."),
                                                          *justified(295.8, 516.9, 100, text), (295.8, 112, "Kenniscentrum."))]
        last = [[b.text for b in extract_blocks(pdf([columns, *between, rest]))[1] if b.page == 2 + len(between)] for between in ([], [[(60, 100, PROSE[0])]])]
        self.assertEqual(last[0], [text + "\nKenniscentrum."] * 2)
        self.assertNotEqual(last[1], last[0])

    def test_two_lines_that_fill_two_columns_by_themselves(self):
        """56K1532001 p.153: the first line is stretched, the second is not; the page has no other columns."""
        a, b = "Art. VI.56. En cas de communication par", "téléphonie vocale, l'identité de l'entreprise et le"
        right = width(b)
        items = [*justified(60, 60 + right, 100, a), (60, 112, b), *justified(69 + right, 69 + 2 * right, 100, a), (69 + right, 112, b)]
        self.assertEqual(blocks(*items), [[a, b], [a, b]])
