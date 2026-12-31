"""Lines and paragraphs from the height of the letters (fix item PDF-4).

The builder's y is a baseline: a 10 pt line at y has its letters from y - 7.9 to y + 2.1, so two lines 12 pt apart are
single-spaced, 24 pt apart a blank line lies between them (or the text is set double).
"""
from django.test import SimpleTestCase

from legislation.pdftext import EXTRACTOR_VERSION, extract_blocks

from .pdf_builder import justified, pdf, sized, width, words_at
from .test_pdftext_columns import FR, NL, bilingual

# one paragraph of running text: every line but the last is full to 547
FULL = ["De minister stelt vast dat de wet van toepassing is op alle personen die in het",
        "land verblijven en dat de rechten van elk van hen door deze bepalingen worden",
        "beschermd, ook wanneer zij niet in het bevolkingsregister zijn ingeschreven of",
        "wanneer hun verblijf maar tijdelijk is."]


def blocks(items, page=1):
    return [b for b in extract_blocks(pdf([items]))[1] if b.role == "body" and b.page == page]


def texts(items):
    return [b.text for b in blocks(items)]


def paragraph(y, lines, pitch, x0=48, x1=547, size=10):
    """A justified paragraph: every line but the last runs from x0 to x1."""
    items = []
    for i, line in enumerate(lines[:-1]):
        words = line.split()
        space = (x1 - x0 - sum(width(w, size) for w in words)) / (len(words) - 1)
        x = x0
        for word in words:
            items.append(sized(x, y + i * pitch, word, size))
            x += width(word, size) + space
    items.append(sized(x0, y + (len(lines) - 1) * pitch, lines[-1], size))
    return items


class VersionTests(SimpleTestCase):
    def test_version(self):
        self.assertEqual(EXTRACTOR_VERSION, "pdftext-0.10-dev2")


class LineTests(SimpleTestCase):
    """A word belongs to the line whose top-to-bottom extent overlaps most of its box."""

    def test_a_subscript_stays_in_its_word(self):
        # 56K0963020 p.9: the 2 of CO2 is 58 % of the type size, lowered so that 59 % of its box lies in the line
        x = 48 + width("gram CO")
        items = [(48, 120, "gram CO"), sized(x, 123.5, "2", 6), (x + width("2", 6) + width(" "), 120, "per kilometer uitstoot van de wagen"),
                 (48, 132, "voor het aanslagjaar dat volgt op het jaar")]
        self.assertEqual(texts(items), ["gram CO2 per kilometer uitstoot van de wagen\nvoor het aanslagjaar dat volgt op het jaar"])

    def test_a_subscript_glued_to_the_word_that_follows_it(self):
        x = 48 + width("CO")
        items = [(48, 120, "CO"), sized(x, 123.5, "2", 6), (x + width("2", 6), 120, "-uitstootgehalte van de wagen")]
        self.assertEqual(texts(items), ["CO2-uitstootgehalte van de wagen"])

    def test_a_printed_space_beside_small_letters_stays(self):
        # 56K1127001 p.24: "Chapitre 1er – Corrections", the "er – " set small, the spaces printed
        x = 48 + width("Chapitre 1")
        items = [(48, 120, "Chapitre 1"), sized(x, 117, "er \u2013 ", 5), (x + width("er \u2013 ", 5), 120, "Corrections")]
        self.assertEqual([t.replace("\u2013", "-") for t in texts(items)], ["Chapitre 1er - Corrections"])

    def test_a_raised_footnote_call_stays_in_its_line(self):
        x = 48 + width("les données")
        items = [(48, 120, "les données"), sized(x, 115, "8", 5.8), (x + width("8", 5.8) + width(" "), 120, "sont traitées par le service"),
                 (48, 132, "qui les conserve pendant dix ans au plus.")]
        self.assertEqual(texts(items), ["les données8 sont traitées par le service\nqui les conserve pendant dix ans au plus."])

    def test_a_raised_number_before_a_space_stays_a_word_of_its_own(self):
        items = [sized(48, 116, "8", 5.8), (48 + width("8", 5.8) + width(" "), 120, "Zie het advies van de Raad van State.")]
        self.assertEqual(texts(items), ["8 Zie het advies van de Raad van State."])

    def test_a_speck_of_a_letter_is_not_put_into_the_line_and_cuts_no_paragraph(self):
        # 56K1754001 p.88: a 0.1 pt "4" behind each footnote call, painted and seen by no reader
        items = [(48, 120, "de dringende redenen die de minister aanvoert"), sized(120, 119, "4", 0.1),
                 (48, 132, "zijn niet van aard om de termijn te verkorten."), (48, 144, "Het advies wordt daarom niet gevraagd.")]
        # it stands at the end of its paragraph, so it cuts no sentence in two (56K1754001 p.86)
        self.assertEqual(texts(items), ["de dringende redenen die de minister aanvoert\nzijn niet van aard om de termijn te verkorten.\n"
                                        "Het advies wordt daarom niet gevraagd.\n4"])

    def test_a_speck_above_the_first_line_of_a_column_is_stored_at_the_end_of_its_paragraph(self):
        items = [sized(48, 96, "7", 0.1), (48, 108, "alpha beta gamma"), (48, 120, "delta epsilon zeta")]
        self.assertEqual(texts(items), ["alpha beta gamma\ndelta epsilon zeta\n7"])

    def test_small_figures_stay_in_their_row(self):
        items = []
        for i, (label, figure) in enumerate((("Huurgelden van de gebouwen", "1.353"), ("Erelonen van de deskundigen", "2.877"))):
            items += [(48, 120 + 14 * i, label), sized(420, 120 + 14 * i, figure, 6)]
        said = blocks(items)
        self.assertEqual([line.split() for b in said for line in b.text.split("\n")],
                         [["Huurgelden", "van", "de", "gebouwen", "1.353"], ["Erelonen", "van", "de", "deskundigen", "2.877"]])

    def test_two_rows_printed_over_each_other_stay_two_lines(self):
        # 56K0853007 p.86: two letter-spaced titles 4 pt apart, their words crossing from left to right
        items = [(90, 120, "Totalen voor de opbrengst van leningen"), (93, 124, "verrichtingen zonder invloed op het saldo")]
        self.assertEqual([line for text in texts(items) for line in text.split("\n")],
                         ["Totalen voor de opbrengst van leningen", "verrichtingen zonder invloed op het saldo"])

    def test_a_tall_sign_beside_small_lines_does_not_join_them(self):
        # 56K1538001 p.202: a ">" 30 pt high beside three lines of 7.6 pt type
        items = [sized(48, 140, ">", 30)]
        lines = ["Indien ja, leg uit welke de gevolgen zijn", "vermeld de maatregelen die u neemt", "om de gevolgen te compenseren."]
        items += [sized(90, 122 + 10 * i, line, 7.6) for i, line in enumerate(lines)]
        said = [line for b in blocks(items) for line in b.text.split("\n")]
        self.assertEqual([line for line in said if line != ">"], lines)

    def test_capitals_of_two_sizes_make_one_word(self):
        # the cover's "KAMER": a tall K and the other letters smaller, on one baseline
        x = 48 + width("K", 16)
        items = [sized(48, 120, "K", 16), sized(x, 120, "AMER", 11), sized(x + width("AMER", 11) + 5, 120, "van volksvertegenwoordigers", 11)]
        self.assertEqual(texts(items), ["KAMER van volksvertegenwoordigers"])


# the running header of a page: it shows where the page's text ends on the right
HEAD = [(48, 40, "DOC 56 1550/001"), (547 - width("123"), 40, "123")]


def signatures(y0=120):
    """The page of 56K1550001 p.123: the last article, the dating line and the signatures, two languages."""
    rows = [(0, "De artikelen 18 en 23 treden in werking op een", "Les articles 18 et 23 entrent en vigueur à la date"),
            (12, "door de Koning te bepalen datum en ten laatste", "que le Roi détermine et au plus tard le premier"),
            (24, "op 1 januari 2027.", "janvier 2027."),
            (48, "Gegeven te Brussel, 18 mei 2026", "Donné à Bruxelles, le 18 mai 2026"),
            (72, "FILIP", "PHILIPPE"),
            (96, "Van Koningswege:", "Par le Roi:"),
            (120, "De minister van Justitie,", "La ministre de la Justice,"),
            (144, "Annelies Verlinden", "Annelies Verlinden")]
    return [item for dy, nl, fr in rows for item in ((60, y0 + dy, nl), (310, y0 + dy, fr))]


class PitchTests(SimpleTestCase):
    """A column's pitch is its smallest frequent gap, or its line height; one blank line ends a paragraph and a band."""

    def test_the_dating_line_of_a_signature_page_is_a_block_of_its_own(self):
        said = [(b.column, b.text) for b in blocks(HEAD + signatures())]
        self.assertIn((0, "Gegeven te Brussel, 18 mei 2026"), said)
        self.assertIn((1, "Donné à Bruxelles, le 18 mai 2026"), said)
        self.assertIn((0, "De artikelen 18 en 23 treden in werking op een\ndoor de Koning te bepalen datum en ten laatste\nop 1 januari 2027."), said)
        self.assertFalse([t for _, t in said if "Gegeven" in t and "Donné" in t])  # the two languages stay apart

    def test_lines_each_a_blank_line_apart_are_each_a_paragraph(self):
        lines = ["Gegeven te Brussel, 2 mei 2026", "FILIP", "Van Koningswege:", "De minister van Justitie,", "Annelies Verlinden"]
        self.assertEqual(texts(HEAD + [(60, 120 + 24 * i, line) for i, line in enumerate(lines)]), lines)

    def test_one_wrapped_line_among_blank_lines(self):
        items = [(60, 120, "Gegeven te Brussel, 2 mei 2026"), (160, 144, "FILIP"),
                 (60, 168, "De minister van Binnenlandse Zaken en van Institutionele"), (60, 180, "Hervormingen,"),
                 (60, 204, "Bernard Quintin"), (60, 228, "De minister van Justitie,")]
        self.assertEqual(texts(HEAD + items), ["Gegeven te Brussel, 2 mei 2026", "FILIP",
                                        "De minister van Binnenlandse Zaken en van Institutionele\nHervormingen,",
                                        "Bernard Quintin", "De minister van Justitie,"])

    def test_two_full_lines_of_four_do_not_make_the_blank_lines_a_pitch(self):
        # 56K0913001 p.104: two of the four lines above a blank line happen to be too long for the next first word
        minister = "De minister van Asiel en Migratie, de minister van Binnenlandse Zaken,"
        items = justified(48, 547, 120, FULL[1]) + justified(48, 547, 132, FULL[2])
        items += [(60, 156, "Gegeven te Brussel, 5 juni 2025."), (160, 180, "FILIP"), (130, 204, "Van Koningswege:"),
                  (525 - width(minister), 242, minister), (300, 266, "Anneleen Van Bossuyt")]
        self.assertIn("Gegeven te Brussel, 5 juni 2025.", texts(HEAD + items))

    def test_a_double_spaced_page_is_not_one_paragraph_per_line(self):
        items = paragraph(120, FULL, 24) + paragraph(240, FULL, 24)
        self.assertEqual([t.count("\n") + 1 for t in texts(items)], [4, 4])

    def test_a_double_spaced_page_under_a_single_spaced_heading(self):
        items = [(200, 90, "HOOFDSTUK 3"), (200, 102, "Algemene bepalingen"), (200, 114, "van deze wet")]
        items += paragraph(160, FULL, 24) + paragraph(280, FULL, 24) + paragraph(400, FULL, 24)
        self.assertEqual([t.count("\n") + 1 for t in texts(items)], [3, 4, 4, 4])

    def test_a_single_spaced_quote_does_not_set_the_pitch_of_a_double_spaced_page(self):
        # the quote's three distances are a quarter of all of them: enough to be frequent, not to be the leading
        items = paragraph(120, FULL, 24) + paragraph(240, FULL, 24) + paragraph(360, FULL, 12, x0=76, x1=519)
        self.assertEqual([t.count("\n") + 1 for t in texts(items)], [4, 4, 4])

    def test_a_single_spaced_quote_in_the_band_of_double_spaced_text(self):
        # the quote follows at the leading of the text, with no blank line: it splits no line off the paragraph above
        items = paragraph(120, FULL, 24) + paragraph(240, FULL, 24) + paragraph(336, FULL, 12, x0=76, x1=519)
        self.assertEqual([t.count("\n") + 1 for t in texts(items)], [4, 8])

    def test_small_type_set_wide_keeps_its_paragraphs(self):
        # 56K1754001 p.279: 8 pt type 15.3 pt apart, 30.7 between paragraphs
        items = paragraph(120, FULL, 15.3, size=8) + paragraph(120 + 3 * 15.3 + 30.7, FULL, 15.3, size=8)
        self.assertEqual([t.count("\n") + 1 for t in texts(items)], [4, 4])

    def test_notes_in_small_type_do_not_set_the_pitch_of_the_body(self):
        items = paragraph(120, FULL, 12) + paragraph(180, FULL, 12)
        items += [sized(48, 400 + 9.6 * i, line, 8) for i, line in enumerate(FULL * 3)]
        self.assertEqual([t.count("\n") + 1 for t in texts(items)], [4, 4, 12])

    def test_one_blank_line_ends_a_paragraph_on_a_page_of_many_blank_lines(self):
        items = [(48, 120, "Art. 4"), *paragraph(144, FULL[:2], 12), (48, 180, "Art. 5"), (48, 204, "Deze wet treedt in werking."),
                 (48, 228, "Art. 6"), (48, 252, "Zij wordt bekendgemaakt.")]
        self.assertEqual([t.split("\n")[0] for t in texts(items)],
                         ["Art. 4", FULL[0], "Art. 5", "Deze wet treedt in werking.", "Art. 6", "Zij wordt bekendgemaakt."])

    def test_a_raised_call_glued_to_its_word_does_not_make_the_line_taller(self):
        # 56K1754001 p.344: 8.5 pt type 15.4 pt apart, "(AIA)33" with the call raised in one line of the paragraph
        lines = ["kan het worden beschouwd als een systeem in de zin van de verordening",
                 "over artificiele intelligentie, volgens welke de beoordeling zonder", "vertraging een wezenlijk onderdeel is."]
        x = 48 + width(lines[0], 8.5)
        items = [sized(48, 120, lines[0], 8.5), sized(x, 116, "33", 5.5),
                 sized(48, 135.4, lines[1], 8.5), sized(48, 150.8, lines[2], 8.5)]
        self.assertEqual([t.count("\n") + 1 for t in texts(items)], [3])

    def test_small_type_set_wide_above_footnotes_of_the_same_size(self):
        # 56K1754001 p.298: a quoted letter in 6.8 pt, indented and justified, 12.3 pt apart, over footnotes in 6.8 pt
        # 8.2 pt apart
        letter = ["Wij stellen vragen bij de manier waarop de termijnen moeten worden gemotiveerd door",
                  "de diensten, afhankelijk van de datum waarop de feiten zijn gepleegd, ontvangen of",
                  "doorgestuurd aan de bevoegde overheid. Moet daarbij bijzondere aandacht gaan naar",
                  "de inwerkingtreding van het nieuwe wetboek, of heeft deze hervorming een beperkte",
                  "weerslag op de beoordeling van de aanvragen die wij ontvangen? Kunt u voor klachten",
                  "en verzoeken om inlichtingen die na april worden ingediend ook nader toelichten",
                  "welk strafrechtelijk kader als basis dient voor het onderzoek van de dossiers."]
        quoted = paragraph(120, letter, 12.3, x0=128, x1=470, size=6.8)
        notes = [sized(48, 400 + 8.2 * i, line, 6.8) for i, line in enumerate(FULL)]
        self.assertEqual([t.count("\n") + 1 for t in texts(HEAD + quoted + notes)], [7, 4])

    def test_two_justified_columns_above_a_dense_table_are_one_paragraph_each(self):
        # 56K1468001 p.25: two columns 14 pt from line to line above a table whose rows are 9 pt apart
        items = bilingual(NL, FR, pitch=14)
        for i in range(12):
            y = 220 + 9 * i
            items += [(60, y, f"Post {i}"), (320 - width(f"{i}5"), y, f"{i}5"), (380 - width(f"{i}7"), y, f"{i}7")]
        prose = [(b.column, b.text) for b in blocks(items) if b.top < 210]
        self.assertEqual(prose, [(0, "\n".join(NL)), (1, "\n".join(FR))])

    def test_full_lines_above_a_dense_table_stay_one_paragraph(self):
        # 56K1468001 p.25: prose 14 pt from line to line above a table whose rows are 9 pt apart
        items = paragraph(120, FULL, 14) + [(60, 220 + 9 * i, f"Post {i}") for i in range(12)]
        self.assertEqual(texts(items)[0].count("\n") + 1, 4)

    def test_a_row_of_a_table_that_stands_a_blank_line_from_the_next_is_read_as_a_row(self):
        # 56K0216001 p.33, 56K0530004 p.61: rows set a blank line apart, two columns of amounts
        items = []
        for i, (label, one, two) in enumerate((("Toewijzing aan het fonds", "16 387,25", "45 592,30"),
                                                ("Toewijzing aan de dienst", "28 637,94", "12 004,10"))):
            y = 120 + 24 * i
            items += [(48, y, label), (330 - width(one), y, one), (450 - width(two), y, two)]
        self.assertEqual(texts(HEAD + items), ["Toewijzing aan het fonds\t16 387,25\t45 592,30",
                                               "Toewijzing aan de dienst\t28 637,94\t12 004,10"])

    def test_no_blank_line_fits_in_less_than_half_a_type_height(self):
        # 56K0853007 p.83: table headings 6 pt high set 5.5 pt apart, the next row 8.5 pt below: 2.5 pt of white
        items = [sized(48, y, text, 6) for y, text in ((120, "Voorgestelde raming"), (125.5, "ontvangsten van het jaar"),
                                                       (131, "in duizenden euro"), (139.5, "AANWIJZING DER BESTUREN"))]
        self.assertEqual(len(texts(items)), 1)

    def test_words_of_one_line_shown_one_by_one(self):
        self.assertEqual(texts(words_at(48, 120, ["De", "wet"]) + justified(48, 547, 132, "treedt in werking.")),
                         ["De wet\ntreedt in werking."])

def notes_column(x, y, number, lines):
    """A footnote in 8 pt: its number at x, its text 14.4 pt further right, 9.6 pt from line to line."""
    return [sized(x, y, number, 8)] + [sized(x + 14.4, y + 9.6 * i, line, 8) for i, line in enumerate(lines)]


class FootnoteTests(SimpleTestCase):
    """A change of type size is no running on: footnotes less than two type heights below the body start a band of
    their own."""

    def test_footnotes_close_under_a_full_last_line_do_not_cut_the_body_apart(self):
        # 56K0885001 p.7, 56K1508001 p.4: two columns, the last body line of each full, 8 pt notes 18.6 pt below (under
        # two type heights); the body's indent is where the text of the notes starts, so in one band the gutter between
        # a note's number and its text cuts the body lines that cross it out one by one
        dutch = ["De Kamer van volksvertegenwoordigers handelt in", "overeenstemming met het Kieswetboek aangezien het",
                 "onderzoek van de geloofsbrieven altijd plaatsvindt op", "grond van feitelijke en juridische overwegingen die"]
        french = ["La Chambre des representants respecte la regle du", "Code electoral des lors que la verification des",
                  "pouvoirs repose toujours sur des considerations de", "fait et de droit et jamais sur des raisons qui"]
        items = []
        for x0, x1, lines, x in ((48, 290, dutch, 62.4), (309, 547, french, 323.4)):
            items += justified(x, x1, 120, lines[0])
            items += [item for i, line in enumerate(lines[1:], start=1) for item in justified(x0, x1, 120 + 12 * i, line)]
        for x in (48, 309):
            items += notes_column(x, 175, "5", ["Bijzondere wet van 7 april 2023 tot", "wijziging van de bijzondere wet van", "hervorming der instellingen en tot", "wijziging van de bijzondere wet met", "betrekking tot de instellingen van",
                                              "8 augustus 1980 tot hervorming van"])
            items += notes_column(x, 175 + 6 * 9.6, "6", ["Wijziging van het Reglement van het",
                                                        "Vlaams Parlement aangenomen in de", "plenaire vergadering van tien mei", "en gepubliceerd in het verslag over", "de zitting van het jaar daarna als", "bijlage drie bij het reglement."])
            items += notes_column(x, 175 + 12 * 9.6, "7", ["Wet van 31 december 1983 tot", "hervorming der instellingen."])
        body = [b.text for b in blocks(HEAD + items) if b.top < 165]
        self.assertEqual(body, ["\n".join(dutch), "\n".join(french)])
