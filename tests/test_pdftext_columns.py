"""PDF-3 (pdftext-0.5): columns are measured against the page's own text, not against a fixed 8 pt.

Up to pdftext-0.4 a gutter was a strip of at least 8 pt, counted on whole-point bins, in which word spaces narrower
than 8 pt were bridged, and any band of one to three lines took every gap of 8 pt as a gutter. Two columns with a
6 pt gutter were read as one line ("Volksgezondheid en van de minister die de Economische Volksgezondheid en van de
minister die de Economische", 56K1620001 p.481), a line that ran close to the gutter was taken as a full-width line
(56K0266001 p.11), and a heading wrapped over two lines was cut into three columns (56K0191004 p.4)."""
from django.test import SimpleTestCase

from legislation.pdftext import EXTRACTOR_VERSION, extract_blocks

from .pdf_builder import justified, pdf, show, turned, width, words_at

NL = ["Volksgezondheid en van de minister die de", "Economische Zaken onder zijn bevoegdheid",
      "heeft, bepalen welke informatie door de", "minister tot wiens bevoegdheid de",
      "Volksgezondheid behoort, moet worden", "meegedeeld aan de Commissie."]
FR = ["Santé publique et du ministre qui a les", "Affaires économiques dans ses attributions,",
      "déterminer quelles informations doivent", "être communiquées par le ministre qui a",
      "la Santé publique dans ses attributions", "à la Commission."]


def body(raw, page=1):
    return [b for b in extract_blocks(raw)[1] if b.role == "body" and b.page == page]


def columns_of(blocks):
    """(columns, column, text) of each block."""
    return [(b.columns, b.column, b.text) for b in blocks]


def bilingual(left, right, x0=68.6, split=289.7, start=295.75, x1=516.8, top=120, pitch=12):
    """Two justified columns (the last line of each ragged), the left one ending at `split`, the right one starting at
    `start`."""
    items = []
    for i, (a, b) in enumerate(zip(left, right)):
        y = top + i * pitch
        last = i == len(left) - 1
        items += words_at(x0, y, a.split()) if last else justified(x0, split, y, a)
        items += words_at(start, y, b.split()) if last else justified(start, x1, y, b)
    return items


class ColumnTests(SimpleTestCase):
    def test_version(self):
        self.assertEqual(EXTRACTOR_VERSION, "pdftext-0.10-dev6")

    def test_a_gutter_narrower_than_the_word_spaces_of_its_lines(self):
        """56K1620001 p.481: justified columns 6 pt apart, with word spaces of 7.9 to 20 pt on the same lines. No width
        rule finds that gutter; the right column starts at one x on every line and the left one ends at one x."""
        blocks = body(pdf([bilingual(NL, FR)]))
        self.assertEqual(columns_of(blocks), [(2, 0, "\n".join(NL)), (2, 1, "\n".join(FR))])
        self.assertEqual([b.language for b in blocks], ["nl", "fr"])  # the language of each new column (f)

    def test_a_line_that_runs_close_to_the_gutter_is_split_too(self):
        """56K0266001 p.11: a ragged left column whose longest lines end 6 pt from the right column. Those lines were
        taken as full-width lines across the gutter, so the two languages were read as one line."""
        left = ["1. Het Internationaal Monetair Fonds stelt voor", "dat de quota's van de lidstaten",
                "ingevolge de bepalingen van deze", "worden verhoogd tot de bedragen die voorkomen",
                "naast hun naam in bijlage 1", "die bij deze Resolutie gevoegd is."]
        right = ["1. Le Fonds monétaire international propose,", "que, sous réserve des dispositions",
                 "de la présente résolution, les quotes-parts", "des membres du Fonds soient",
                 "augmentées à concurrence des montants", "proposés en regard de leur nom."]
        start = 300.0
        items = []
        for i, (a, b) in enumerate(zip(left, right)):
            y = 160 + 11 * i
            close = i in (0, 3)  # these end 6 pt before the right column
            items += justified(70, start - 6, y, a) if close else words_at(70, y, a.split())
            items += words_at(start, y, b.split())
        self.assertLess(max(70 + width(a) for i, a in enumerate(left) if i not in (0, 3)), start - 8)
        blocks = body(pdf([items]))
        self.assertEqual(columns_of(blocks), [(2, 0, "\n".join(left)), (2, 1, "\n".join(right))])

    def test_justified_prose_with_rivers_stays_one_column(self):
        """A river is a chain of wide word spaces that runs down a justified paragraph. Free on every line of a short
        paragraph, 9 pt wide, but drifting by 2.5 pt a line and narrower than 2.5 word spaces: no column."""
        halves = [("Le texte de la loi est complété par un alinéa qui", "précise les conditions dans lesquelles"),
                  ("le Roi peut fixer les modalités de la procédure", "selon laquelle la demande est introduite"),
                  ("auprès du service compétent de la Commission qui", "statue dans un délai de trente jours"),
                  ("à compter de la réception de la demande complète", "et notifie sa décision au demandeur par"),
                  ("lettre recommandée avec accusé de réception dans", "les formes prévues par le présent arrêté.")]
        items = []
        for i, (a, b) in enumerate(halves):
            drift = 2.5 * i
            a_end, b_start = 296 - drift, 305 + drift  # the strip 296 to 305 is free on every line
            items += justified(50, a_end, 200 + 12 * i, a) + justified(b_start, 545, 200 + 12 * i, b)
        paragraph = [f"{a} {b}" for a, b in halves]
        self.assertEqual(columns_of(body(pdf([items]))), [(1, 0, "\n".join(paragraph))])

    def test_a_river_on_a_few_lines_of_a_long_paragraph_stays_one_column(self):
        """Four lines of twelve have a space of 10 pt or more at about the same place, drifting by 2.5 pt a line as a
        river does; the other eight lines run through it."""
        lines = ["La présente loi règle une matière visée à l'article 74 de la Constitution et entre en vigueur le jour de sa",
                 "publication au Moniteur belge, sauf pour les dispositions dont le Roi fixe la date d'entrée en vigueur par un arrêté",
                 "délibéré en Conseil des ministres, et au plus tard le premier jour du sixième mois qui suit celui de cette publication.",
                 "Le Roi peut, par un arrêté délibéré en Conseil des ministres, modifier les dispositions légales en vigueur pour les",
                 "mettre en concordance avec les dispositions de la présente loi et",
                 "coordonner ces dispositions avec celles qui les auraient expressément",
                 "ou implicitement modifiées avant la coordination. Les arrêtés pris",
                 "en vertu de cet article cessent de produire leurs effets s'ils",
                 "n'ont pas été confirmés par la loi dans les douze mois qui suivent leur publication au Moniteur belge. Le ministre",
                 "qui a la Justice dans ses attributions fait rapport chaque année à la Chambre des représentants sur l'application",
                 "de la présente loi et sur les arrêtés pris en exécution de celle-ci, ainsi que sur les mesures prises par les services",
                 "compétents pour assurer le respect des obligations qui en découlent pour les entreprises concernées."]
        items = []
        for i, line in enumerate(lines):
            if 4 <= i <= 7:  # the river: these lines are set in two halves, 10 pt apart
                words, drift = line.split(), 2.5 * (i - 4)
                half = len(words) // 2
                items += justified(50, 296 + drift, 200 + 12 * i, " ".join(words[:half])) + justified(306 + drift, 545, 200 + 12 * i, " ".join(words[half:]))
            else:
                items += justified(50, 545, 200 + 12 * i, line)
        self.assertEqual(columns_of(body(pdf([items]))), [(1, 0, "\n".join(lines))])

    def test_a_short_band_takes_the_page_gutter_only(self):
        """56K0191004 p.4: an amendment heading wrapped over two lines, with a wide space in the middle of the Dutch
        line. A band of one to three lines no longer gets gutters of its own: it takes the page's, measured on the
        lines of its columns. Centred headings in each column are split at the page's gutter too."""
        heading = words_at(49.8, 198, "Nr. 7 van mevrouw Gabriëls".split())
        end = 49.8 + width("Nr. 7 van mevrouw Gabriëls")
        heading += words_at(end + 9.0, 198, "en de heer".split()) + words_at(306.5, 198, "N° 7 de Mme Gabriëls et M. Van Quickenborne".split())
        heading += words_at(48.2, 210, "Van Quickenborne".split())
        article = [(138.6, 234, "Art. 3 (nieuw)"), (391.0, 234, "Art. 3 (nouveau)")]
        text = bilingual(["In artikel 19, eerste lid, van dezelfde wet", "laatstelijk gewijzigd bij wet van",
                          "6 december 2022, worden de volgende", "wijzigingen aangebracht in de tekst",
                          "van de bepaling onder 1°."],
                         ["Dans l'article 19, alinéa 1er, de la même", "loi, modifié en dernier lieu par la loi",
                          "du 6 décembre 2022, les modifications", "suivantes sont apportées dans le texte",
                          "de la disposition sous 1°."], x0=48.2, split=289.2, start=306.1, x1=547.1, top=282)
        blocks = body(pdf([heading + article + text]))
        self.assertEqual(columns_of(blocks[:4]), [
            (2, 0, "Nr. 7 van mevrouw Gabriëls en de heer\nVan Quickenborne"),
            (2, 1, "N° 7 de Mme Gabriëls et M. Van Quickenborne"),
            (2, 0, "Art. 3 (nieuw)"), (2, 1, "Art. 3 (nouveau)")])
        self.assertEqual({b.columns for b in blocks}, {2})

    def test_two_short_aligned_columns_alone_on_a_page(self):
        """A band of fewer than four lines on a page with nothing else to measure: its own gutter, if the strip is
        wider than 2.5 word spaces and the right column starts at one x on at least two lines."""
        items = words_at(60, 300, "Donné à Bruxelles, le 3 juin 2025".split()) + words_at(320, 300, "Gegeven te Brussel, 3 juni 2025".split())
        items += words_at(60, 312, "PHILIPPE".split()) + words_at(320, 312, "FILIP".split())
        self.assertEqual(columns_of(body(pdf([items]))), [
            (2, 0, "Donné à Bruxelles, le 3 juin 2025\nPHILIPPE"), (2, 1, "Gegeven te Brussel, 3 juni 2025\nFILIP")])

    def test_sub_columns_inside_a_column(self):
        """56K1550001 p.85 and 56K1847001 p.23: in an impact-analysis form, the rows "a. | b." and the paragraphs
        beside them stand in two sub-columns under a full-width question. The arrow and number marks stay with their
        text."""
        items = []
        for i, line in enumerate(["Impact sur le développement des petites et moyennes entreprises et sur leur",
                                  "charge administrative, telle que mesurée par le formulaire de la loi du",
                                  "15 décembre 2013, dont les questions sont reprises ci-dessous dans",
                                  "l'ordre du formulaire."]):
            items += words_at(60, 60 + 12 * i, line.split())
        items += words_at(60, 120, "2. Quels documents et informations chaque groupe doit-il fournir ?".split())
        left = ["S'il y a des formalités dans la", "réglementation actuelle*, répondez", "aux questions 2a à 4a."]
        right = ["S'il y a des formalités dans la", "réglementation en projet**, répondez", "aux questions 2b à 4b."]
        for i, (a, b) in enumerate(zip(left, right)):
            y = 152 + 12 * i
            if i == 0:  # the arrows of the form, here a dash: a mark that stays with its text
                items += [(62, y, "-"), (300, y, "-")]
            items += words_at(75, y, a.split()) + words_at(315, y, b.split())
        for k, y in enumerate((242, 306, 370)):
            items += words_at(60, y - 32, f"{k + 3}. Comment s'effectue la récolte des informations, par groupe ?".split())
            items += [(75, y, "a."), (92, y, "Formulaire"), (300.5, y, "b.")]
        blocks = body(pdf([items]))
        two = [(b.column, b.text) for b in blocks if b.columns == 2]
        self.assertEqual(two[:2], [(0, "- " + "\n".join(left)), (1, "- " + "\n".join(right))])
        self.assertEqual(two[2:4], [(0, "a. Formulaire"), (1, "b.")])
        full = [b.text for b in blocks if b.columns == 1]
        self.assertIn("2. Quels documents et informations chaque groupe doit-il fournir ?", full)

    def test_a_list_mark_stays_with_its_text(self):
        """A number in a hanging indent is not a column: "1." and its words are one paragraph."""
        items = []
        points = [["Le Roi fixe les conditions dans lesquelles la demande est", "introduite auprès du service compétent de",
                   "l'administration, qui en accuse réception dans les huit", "jours ouvrables."],
                  ["La Commission statue dans un délai de trente jours à compter", "de la réception de la demande complète."]]
        y = 200
        for k, lines in enumerate(points):
            items.append((50, y, f"{k + 1}."))
            for line in lines:
                items += words_at(70, y, line.split())
                y += 12
            y += 20
        texts = [b.text for b in body(pdf([items]))]
        self.assertEqual(texts, [f"{k + 1}. " + "\n".join(lines) for k, lines in enumerate(points)])

    def test_a_drawn_rule_is_evidence_of_a_gutter(self):
        """Centred lines leave no aligned edge, and a strip of 6 pt is narrower than 2.5 word spaces: only the rule
        drawn in it makes it a gutter."""
        left = ["Recettes", "Recettes courantes", "Recettes de capital", "Total des recettes"]
        right = ["Ontvangsten", "Lopende ontvangsten", "Kapitaalontvangsten", "Totaal ontvangsten"]
        items = []
        for i, (a, b) in enumerate(zip(left, right)):
            y = 300 + 12 * i
            items += [(294 - width(a) - 10 * (i % 2), y, a), (300 + 10 * (i % 2), y, b)]
        rule = b"0.5 w 297 560 m 297 500 l S\n"  # from y = 282 to 342 from the top
        self.assertEqual(columns_of(body(pdf([items + [rule]]))), [(2, 0, "\n".join(left)), (2, 1, "\n".join(right))])
        self.assertEqual(columns_of(body(pdf([items]))), [(1, 0, "\n".join(f"{a} {b}" for a, b in zip(left, right)))])

    def test_a_drawn_rule_that_starts_under_the_headings_of_its_columns(self):
        """56K0289001 p.53: a coordination of articles, the article's heading over each column, the rule between the
        columns drawn from the line under the headings; the right column holds one word, "Opgeheven", 8.5 pt from the
        left one, whose word spaces are 3.84 pt. The headings stand apart by their wide space; every other line that
        shows the gutter lies beside the rule."""
        space = 3.84
        left = ["Indien een magistraat bij een periodieke", "de beoordeling onvoldoende heeft verkregen,", "leidt dit gedurende zes maanden tot de",
                "inhouding van de laatste driejaarlijkse", "verhoging bedoeld in de artikelen 360", "en 360bis, dit onverminderd de",
                "tuchtrechtelijke gevolgen.", "De magistraat wordt daarvan op de", "hoogte gebracht door de korpschef."]
        first = 293.6 - width(left[0]) - left[0].count(" ") * (space - width(" "))
        items = words_at(136.4, 88, "Art. 360quater".split(), space) + words_at(386, 88, "Art. 360quater".split(), space)
        for i, line in enumerate(left):
            items += words_at(first if i == 0 else 52.7, 105 + 13 * i, line.split(), space)
        items += [(302.1, 105, "Opgeheven"), b"0.5 w 297.9 740 m 297.9 580 l S\n"]  # from y = 102 to 262 from the top
        self.assertEqual(columns_of(body(pdf([items]))), [(2, 0, "\n".join(["Art. 360quater"] + left)), (2, 1, "Art. 360quater\nOpgeheven")])

    def test_three_language_columns_stay_columns(self):
        """56K1480003 p.11: French, Dutch and German side by side, justified, with narrow gutters."""
        fr = ["Le texte de la loi est remplacé", "par la disposition suivante qui", "entre en vigueur le jour de sa", "publication au Moniteur."]
        nl = ["De tekst van de wet wordt", "vervangen door de volgende", "bepaling die in werking treedt", "op de dag van de publicatie."]
        de = ["Der Text des Gesetzes wird", "durch die folgende Bestimmung", "ersetzt, die am Tag ihrer", "Veröffentlichung gilt."]
        items = []
        for i, row in enumerate(zip(fr, nl, de)):
            for (x0, x1), text in zip(((50, 209), (215, 374), (380, 545)), row):
                items += words_at(x0, 400 + 12 * i, text.split()) if i == 3 else justified(x0, x1, 400 + 12 * i, text)
        blocks = body(pdf([items]))
        self.assertEqual([(b.columns, b.column, b.language) for b in blocks], [(3, 0, "fr"), (3, 1, "nl"), (3, 2, "de")])
        self.assertEqual([b.text for b in blocks], ["\n".join(fr), "\n".join(nl), "\n".join(de)])


    def test_footnote_numbers_stand_apart_from_their_notes(self):
        """56K0354001 p.4: the notes at the foot of two language columns, each number 11 pt before its note and the
        second line of a note under its text. The number keeps a column of its own, as the amendment reader expects."""
        items = bilingual(NL, FR, x0=50, split=289, start=306, x1=545)
        notes = [("3", "Artikel 9, Code van medische deontologie.", "Article 9, Code de déontologie médicale."),
                 ("4", "De Morgen, 22 oktober 2014, blz. 6.", "De Morgen, 22 octobre 2014, p. 6."),
                 ("5", "Art. 9 van de wet van 20 februari 1939 op de", "Article 9 de la loi du 20 février 1939 sur la")]
        for i, (mark, nl, fr) in enumerate(notes):
            y = 300 + 10 * i
            items += [(50, y, mark), *words_at(66.6, y, nl.split()), (306, y, mark), *words_at(322.6, y, fr.split())]
        items += [*words_at(66.6, 330, "bescherming van de titel.".split()), *words_at(322.6, 330, "protection du titre.".split())]
        foot = [b for b in body(pdf([items])) if b.top >= 290]
        self.assertEqual({(b.columns, b.column) for b in foot}, {(4, 0), (4, 1), (4, 2), (4, 3)})
        self.assertEqual([b.text for b in foot if b.column == 0], ["3\n4\n5"])
        self.assertTrue(next(b.text for b in foot if b.column == 1).startswith("Artikel 9, Code"))

    def test_a_list_indent_met_in_the_space_between_two_titles_cuts_nothing(self):
        """56K0949009 p.1: the numbered list of the documents of a dossier ("001: Wetsvoorstel.") makes a gutter at
        the indent of its text, on more than four lines. A centred title above it, in two columns, has that indent in
        the wide space between its languages on most lines, and one French line starts before it. The indent divides
        nothing there: the title stays one paragraph in each column, and the list keeps its numbers with their text."""
        nl = ["betreffende het versturen", "van een sensibiliseringsbrief", "inzake de veiligheid waarvoor",
              "de toegang tot bepaalde gegevens"]
        fr = ["relative à l’envoi", "d’une lettre de sensibilisation", "aux enjeux sécuritaires pour lesquels",
              "du Registre national des personnes"]
        items = []
        for i, (a, b) in enumerate(zip(nl, fr)):
            y = 200 + 14 * i
            items += words_at(170 - width(a) / 2, y, a.split()) + words_at(425 - width(b) / 2, y, b.split())
        docs = [("001:", "Wetsvoorstel.", "Proposition de loi."), ("002:", "Advies.", "Avis."),
                ("003:", "Amendementen.", "Amendements."), ("004:", "Verslag.", "Rapport."), ("005:", "Tekst.", "Texte.")]
        for i, (n, a, b) in enumerate(docs):
            y = 300 + 12 * i
            items += [(50, y, n), (72, y, a), (306, y, n), (328, y, b)]
        blocks = body(pdf([items]))
        self.assertEqual(columns_of(blocks), [(2, 0, "\n".join(nl)), (2, 1, "\n".join(fr)),
                                              (2, 0, "\n".join(f"{n} {a}" for n, a, _ in docs)),
                                              (2, 1, "\n".join(f"{n} {b}" for n, _, b in docs))])

    def test_a_drawn_rule_divides_two_lines_alone_on_a_page(self):
        """56K1914006 p.28: the justification of an amendment, a heading and one line in each language, then the
        signatures; a rule is drawn down the middle of the page. Two lines are too few to show a gutter by its
        edges, but text is never set across a drawn rule."""
        items = [(124.8, 198, "VERANTWOORDING"), (393.9, 198, "JUSTIFICATION"),
                 *words_at(59.5, 221, "Zie de verantwoording bij amendement nr. 32.".split()),
                 *words_at(317.5, 221, "Voir la justification de l’amendement n° 32.".split()),
                 *(item for i in range(4) for item in words_at(334.5, 244 + 12 * i, f"Lid {i} (Partij)".split())),
                 b"0.5 w 297.6 680 m 297.6 400 l S\n"]
        blocks = body(pdf([items]))
        self.assertEqual(columns_of(blocks)[:4], [(2, 0, "VERANTWOORDING"), (2, 1, "JUSTIFICATION"),
                                                  (2, 0, "Zie de verantwoording bij amendement nr. 32."),
                                                  (2, 1, "Voir la justification de l’amendement n° 32.")])

    def test_a_short_band_whose_second_column_starts_before_the_page_gutter_edge(self):
        """The colophon of every bill (56K1734001 p.2): two one-line paragraphs whose French text starts 4 pt before
        the edge of the columns below it. The cut lies in the middle of the gutter, so the line still shows it."""
        items = [*words_at(56.9, 137, "De regering heeft dit wetsontwerp op".split()),
                 *words_at(302.1, 137, "Le gouvernement a déposé ce projet de loi le".split()),
                 *words_at(56.9, 149, "15 september 2026 ingediend.".split()), *words_at(302.1, 149, "15 septembre 2026.".split())]
        items += bilingual(NL, FR, x0=56.9, split=289, start=306.2, x1=540, top=300)
        blocks = body(pdf([items]))
        self.assertEqual(columns_of(blocks)[:2], [(2, 0, "De regering heeft dit wetsontwerp op\n15 september 2026 ingediend."),
                                                  (2, 1, "Le gouvernement a déposé ce projet de loi le\n15 septembre 2026.")])

    def test_an_ordinary_space_at_a_gutter_is_no_gap(self):
        """56K1847001 p.23: the questions of an impact-analysis form, a mark ("-", "2.") before the text of each, and an
        answer typed under them whose first word ends just before the indent. A space of one word space at the cut does
        not show the gutter: the answer is one line, and the marks stay with their text."""
        lines = [("-", "Indien er kmo’s betrokken zijn, beantwoord dan vraag 2."), ("2.", "Identificeer de positieve en negatieve impact."),
                 ("-", "Indien er een negatieve impact is, beantwoord vraag 3."), ("3.", "Is deze impact verhoudingsgewijs zwaarder?"),
                 ("4.", "Staat deze impact in verhouding tot het doel?")]
        items = []
        for i, (mark, text) in enumerate(lines):
            items += [(115, 200 + 12 * i, mark), *words_at(131, 200 + 12 * i, text.split())]
        answer = "De versterkte solidariteitsbijdrage betreft de kmo’s niet"
        items += words_at(113.5, 260, answer.split())
        self.assertEqual(columns_of(body(pdf([items]))), [(1, 0, "\n".join([f"{m} {t}" for m, t in lines] + [answer]))])

    def test_a_wide_space_on_a_line_alone_divides_it(self):
        """56K1621001 p.40: the slides of an annex, each headed by one line with its source on the left and its
        number on the right, and no gutter on the page. A space of two em or more on a band of one to three lines
        that takes no gutter of the page divides it; the space of a heading wrapped over two lines (9 pt) does not."""
        items = [(60, 100, "NIRAS"), *words_at(480, 100, "SLIDE 37".split()),
                 *(show(60, 130 + 12 * i, f"Een regel tekst nummer {i} op de dia over de berging.") for i in range(5)),
                 *words_at(60, 220, "Nr. 7 van mevrouw Gabriëls".split()), *words_at(60 + width("Nr. 7 van mevrouw Gabriëls") + 9, 220, "en de heer".split())]
        blocks = body(pdf([items]))
        self.assertEqual(columns_of(blocks)[:2], [(2, 0, "NIRAS"), (2, 1, "SLIDE 37")])
        self.assertEqual(columns_of(blocks)[-1], (1, 0, "Nr. 7 van mevrouw Gabriëls en de heer"))

    def test_each_row_of_answers_between_two_questions(self):
        """56K1036001 p.24: the administrative charges of an impact-analysis form, each question across the page and
        under it one row of two answers, "a." for the rules in force and "b." for the draft. One row alone shows the
        gutter by a space of two em or more; the rows together, with the two instructions above them, make it a gutter
        of the page."""
        items = [*words_at(113, 100, "- Als er formaliteiten zijn in de".split()), *words_at(309.4, 100, "- Als er formaliteiten zijn in het".split()),
                 *words_at(129.9, 110, "huidige regelgeving, antwoord dan".split()), *words_at(325.5, 110, "ontwerp van regelgeving, antwoord".split())]
        questions = ["Welke documenten moet elke betrokken doelgroep verschaffen?", "Hoe worden deze documenten ingezameld?",
                     "Welke is de periodiciteit van de formaliteiten?"]
        for i, question in enumerate(questions):
            y = 135 + 34 * i
            items += [(114.6, y, f"{i + 2}."), *words_at(129.9, y, question.split()),
                      *words_at(132.5, y + 14, f"a. Geen formaliteit {i}".split()), *words_at(310, y + 14, f"b. Geen nieuwe last {i}".split())]
        blocks = body(pdf([items]))
        rows = [(b.columns, b.column, b.text) for b in blocks if b.text.startswith(("a. ", "b. "))]
        self.assertEqual(rows, [(2, c, f"{'ab'[c]}. Geen {'formaliteit' if c == 0 else 'nieuwe last'} {i}") for i in range(3) for c in (0, 1)])
        self.assertIn((1, 0, "2. Welke documenten moet elke betrokken doelgroep verschaffen?"), columns_of(blocks))

    def test_a_row_of_answers_whose_second_mark_stands_apart_from_its_text(self):
        """56K1958001 p.79: under each question one row, "a. ... doit" and "b. Réglementation en projet : idem", the
        answer under "a." going on for two lines. The space before "b." is 28 pt, the one after it 14 pt: not 2.5 times
        as wide, but clearly wider (1.5 times), and two em; each row shows the gutter on its own."""
        items, a = [], "a. Réglementation actuelle : le bénéficiaire doit".split()
        end = 132.2 + width(" ".join(a))
        for i, question in enumerate(["Quels documents chaque groupe concerné doit-il fournir ?", "Comment s’effectue la récolte des informations ?",
                                      "Quelle est la périodicité des formalités ?", "Quelles mesures sont prises pour alléger la charge ?"]):
            y = 100 + 60 * i
            items += words_at(114.5, y, f"{i + 2}. {question}".split()) + words_at(132.2, y + 15, a)
            items += [(end + 28, y + 15, "b."), *words_at(end + 28 + width("b.") + 14, y + 15, "Réglementation en projet : idem".split())]
            items += words_at(149.4, y + 27, "faire lire électroniquement sa carte".split()) + words_at(149.4, y + 39, "par l’infirmier à domicile.".split())
        blocks = body(pdf([items]))
        self.assertEqual([b.text for b in blocks if b.column == 1], ["b. Réglementation en projet : idem"] * 4)
        self.assertFalse([b.text for b in blocks if "doit b." in b.text])
        self.assertTrue(all(b.text.endswith("doit\nfaire lire électroniquement sa carte\npar l’infirmier à domicile.")
                            for b in blocks if "actuelle" in b.text))

    def test_a_label_beside_its_answer_under_a_heading(self):
        """56K0569001 p.74: a heading across the form, and under it a label of two lines with its answer 23 pt to the
        right of its first line. The heading runs through the strip; the lines under it are cut from it and divided."""
        items = [*words_at(92.2, 131, "Bronnen gebruikt om de impactanalyse uit te voeren, en hun gegevens .d.".split()),
                 *words_at(97, 151, "Statistieken, referentiedocumenten, organisaties en".split()), (348, 151, "N/A"),
                 *words_at(97, 161, ["contactpersonen:"])]
        self.assertEqual(columns_of(body(pdf([items]))), [(1, 0, "Bronnen gebruikt om de impactanalyse uit te voeren, en hun gegevens .d."),
                                                          (2, 0, "Statistieken, referentiedocumenten, organisaties en\ncontactpersonen:"),
                                                          (2, 1, "N/A")])

    def test_signatures_side_by_side_in_each_language(self):
        """56K1089001 p.18: under a report in two languages, "De griffier," and "De voorzitter," on one line of the
        Dutch column, 60 pt apart, and the same in French. A space of two em divides a column of a band of one to
        three lines."""
        items = bilingual(NL, FR, x0=50, split=289, start=306, x1=545)
        items += [(70, 260, "De griffier,"), (190, 260, "De voorzitter,"), (326, 260, "Le greffier,"), (446, 260, "Le président,")]
        signatures = [b for b in body(pdf([items])) if b.top >= 250]
        self.assertEqual(columns_of(signatures), [(4, 0, "De griffier,"), (4, 1, "De voorzitter,"),
                                                  (4, 2, "Le greffier,"), (4, 3, "Le président,")])

    def test_justified_lines_alone_beside_a_dense_table(self):
        """56K1468001 p.25: two justified columns of a budget report above a table whose rows are 9 pt apart. The table
        sets the page's pitch, so lines of prose two type heights apart are each a band of their own. A line that fills
        its columns to both edges of the gutter takes it on its own. (At the report's own 14 pt the full lines run on
        into each other since pdftext-0.6, see test_pdftext_lines.)"""
        items = bilingual(NL, FR, pitch=20)
        for i in range(12):
            y = 220 + 9 * i
            items += [(60, y, f"Post {i}"), (320 - width(f"{i}5"), y, f"{i}5"), (380 - width(f"{i}7"), y, f"{i}7")]
        prose = [b for b in body(pdf([items])) if b.top < 210]
        self.assertEqual(columns_of(prose)[:2], [(2, 0, NL[0]), (2, 1, FR[0])])
        self.assertTrue(all(b.columns == 2 for b in prose))

    def test_a_line_of_codes_is_no_figure(self):
        """56K1178004 p.3: an amendment in two languages listing NACE codes, four or more to a line. A cell of more than
        three words is no figure, so the band stays prose in two columns, not a table."""
        codes = ["86101, 86102, 86103, 86104,", "86109, 86210, 86220, 86230,", "86901, 86903, 86905, 86906,",
                 "87101, 87109, 87203, 87205,"]
        items = [item for i, line in enumerate(codes) for x in (50, 306) for item in words_at(x, 200 + 12 * i, line.split())]
        self.assertEqual(columns_of(body(pdf([items]))), [(2, 0, "\n".join(codes)), (2, 1, "\n".join(codes))])

    def test_a_mark_with_its_sign_set_apart(self):
        """56K1619009 p.1: the list of documents on a cover, in two languages, numbered "001:", and once "002 :" with a
        space before the colon. The mark stays with its text, the sign apart or not."""
        rows = [("001:", "Projet de loi."), ("002 :", "Amendements."), ("003:", "Rapport de la première lecture."),
                ("004:", "Articles adoptés en première lecture.")]
        items = []
        for i, (mark, text) in enumerate(rows):
            y = 400 + 12 * i
            items += [*words_at(50, y, f"00{i + 1}: Stuk nummer {i + 1}.".split()), *words_at(306, y, mark.split()),
                      *words_at(336, y, text.split())]
        blocks = body(pdf([items]))
        self.assertEqual([b.text for b in blocks if b.column == 1], ["\n".join(f"{m} {t}" for m, t in rows)])

    def test_roman_numbers_are_list_marks(self):
        """56K1501006 p.3: a table of contents numbered "I." to "IV.", the text 25 pt after the number."""
        rows = [("I.", "Procedure"), ("II.", "Inleidende uiteenzetting"), ("III.", "Algemene bespreking"), ("IV.", "Stemmingen")]
        items = [item for i, (n, text) in enumerate(rows) for item in ((50, 200 + 12 * i, n), *words_at(75, 200 + 12 * i, text.split()))]
        self.assertEqual(columns_of(body(pdf([items]))), [(1, 0, "\n".join(f"{n} {t}" for n, t in rows))])


def gutter_table(left, right, top=80, rows=6):
    """A table at the top of the left column whose figures end at `left` and whose second column starts at `right`:
    a gutter of the page between `left` and `right`, measured on its aligned edges."""
    items = []
    for i in range(rows):
        y, figure = top + 12 * i, f"{i + 1}.208"
        items += [(60, y, f"Post {i}"), (left - width(figure), y, figure), (right, y, f"Totaal {i}")]
    return items


class FalseColumnTests(SimpleTestCase):
    """A gutter of the page, measured on a table, is taken by a band only where the band's own lines show it: the text
    after the cut starts at one x or the text before it ends at one x, or each space there stands out from the other
    spaces of its line. The stretched spaces of a justified line are all alike (56K1469001 p.114 and p.127)."""

    def test_a_justified_paragraph_under_a_table_gutter_stays_whole(self):
        """56K1469001 p.114: a paragraph of four lines in the Dutch column whose stretched spaces lie over the gutter of a
        table higher on the page; the last line does not reach it."""
        nl = ["Sinds begrotingsaanpassing 2017 zijn alle", "elementen van dit basisbedrag definitief,",
              "voorheen werd nog gewerkt met voorlopige", "gegevens."]
        fr = ["Tous les éléments de ce montant de base", "sont définitifs depuis le contrôle de", "l’année 2017; auparavant des données",
              "provisoires étaient utilisées."]
        items = gutter_table(234, 242) + bilingual(NL, FR, x0=60, split=289, start=306, x1=545, top=180)
        items += bilingual(nl, fr, x0=60, split=289, start=306, x1=545, top=280)
        prose = [b for b in body(pdf([items])) if b.top >= 270]
        self.assertEqual(columns_of(prose), [(2, 0, "\n".join(nl)), (2, 1, "\n".join(fr))])

    def test_a_justified_heading_under_a_table_gutter_stays_whole(self):
        """56K1469001 p.127: a heading of three lines; the first has a word that starts at the right edge of a table's
        gutter, the second one that ends at its left edge, each beside a stretched space."""
        nl = ["10. Overdracht van federale PB naar de", "gemeenten van het Brusselse", "Hoofdstedelijke Gewest"]
        fr = ["10. Transfert d’IPP fédéral aux communes de", "la Région de Bruxelles-Capitale"]
        items = gutter_table(215.4, 221.6) + bilingual(NL, FR, x0=60, split=289, start=306, x1=545, top=180)
        items += justified(60, 289, 280, nl[0]) + justified(76, 289, 292, nl[1]) + words_at(76, 304, nl[2].split())
        items += justified(306, 545, 280, fr[0]) + words_at(306, 292, fr[1].split())
        heading = [b for b in body(pdf([items])) if b.top >= 270]
        self.assertEqual(columns_of(heading), [(2, 0, "\n".join(nl)), (2, 1, "\n".join(fr))])

    def test_two_lines_that_end_where_a_table_column_ends_stay_whole(self):
        """56K1469001 p.100: a paragraph of two lines in the Dutch column, each with a word that ends, by chance, where
        the figures of a table higher on the page end, an ordinary space after it."""
        end, space = 200.0, 5.5
        first, second = (["De", "aanpassingsfactor", "(t)", "gebruikt"], ["bij", "de"]), (["berekening", "van", "de", "btw-overdracht"], ["(t)", "is", "onder"])
        items = gutter_table(end, end + 8) + bilingual(NL, FR, x0=60, split=289, start=306, x1=545, top=180)
        for y, (before, after) in ((280, first), (292, second)):
            items += words_at(end - width(" ".join(before)) - (len(before) - 1) * (space - width(" ")), y, before, space)
            items += words_at(end + space, y, after, space)
        items += words_at(306, 280, "Le facteur d’adaptation (t) utilisé lors du".split()) + words_at(306, 292, "calcul est basé sur le".split())
        prose = [b for b in body(pdf([items])) if b.top >= 270]
        self.assertEqual(columns_of(prose), [(2, 0, "De aanpassingsfactor (t) gebruikt bij de\nberekening van de btw-overdracht (t) is onder"),
                                             (2, 1, "Le facteur d’adaptation (t) utilisé lors du\ncalcul est basé sur le")])

    def test_the_heading_of_a_table_whose_cells_are_set_apart_by_spaces_alike(self):
        """56K0450003 p.35, 56K0014001 p.85: the heading of a table of figures, each cell set right over its column. The
        spaces between the cells are alike, as the stretched spaces of a justified line are, but the words of a cell are
        set apart by an ordinary space: no three spaces alike in a row, so each cell is a column."""
        items, ends = [], (230, 330, 430)
        items += [(60, 100, "Omschrijving")] + [(e - width(h), 100, h) for e, h in zip(ends, ["Vastgelegd", "Huidige aanpassing", "Aangepast"])]
        for i in range(6):
            y = 125 + 12 * i
            items += words_at(60, y, f"Post {i}".split()) + [(e - width(f"{i + 1}.20{k}"), y, f"{i + 1}.20{k}") for k, e in enumerate(ends)]
        items += [show(60, 300 + 12 * i, f"Een regel tekst nummer {i} over de begroting van het jaar.") for i in range(4)]
        heading = [b for b in body(pdf([items])) if b.top < 110]
        self.assertEqual(columns_of(heading), [(4, 0, "Omschrijving"), (4, 1, "Vastgelegd"), (4, 2, "Huidige aanpassing"), (4, 3, "Aangepast")])

    def test_a_heading_line_that_runs_through_one_column_of_its_table(self):
        """The heading of a table in the same band as its rows, its first cell running over the first column of
        figures, the others set apart by spaces alike. Cut out of the band as a full-width line, it takes the gutters of
        the band where it leaves a space, with no evidence of its own (56K0450003 p.35)."""
        ends = (230, 300, 370, 440)
        items = words_at(60, 100, "Omschrijving van de begrotingspost".split()) + [(e - width(h), 100, h) for e, h in zip(ends[1:], ["A1", "A2", "A3"])]
        for i in range(6):
            y = 112 + 12 * i
            items += words_at(60, y, f"Post {i}".split()) + [(e - width(f"{i + 1}.20{k}"), y, f"{i + 1}.20{k}") for k, e in enumerate(ends)]
        items += [show(60, 300 + 12 * i, f"Een regel tekst nummer {i} over de begroting van het jaar.") for i in range(4)]
        heading = [b for b in body(pdf([items])) if b.columns == 4]
        self.assertEqual(columns_of(heading), [(4, 0, "Omschrijving van de begrotingspost"), (4, 1, "A1"), (4, 2, "A2"), (4, 3, "A3")])

    def test_a_table_still_takes_its_gutter(self):
        """The table that makes the gutter is read row by row, its cells apart."""
        table = [b for b in body(pdf([gutter_table(234, 242)]))]
        self.assertEqual(columns_of(table), [(1, 0, "\n".join(f"Post {i}\t{i + 1}.208\tTotaal {i}" for i in range(6)))])

    def test_a_two_line_justified_paragraph_with_wide_spaces_stays_whole(self):
        """56K1243008 p.50: a vote sentence of two lines in the Dutch column, its first line justified with spaces of
        two em and more over the end of the second. Such spaces are all alike: no column."""
        items = bilingual(NL, FR, x0=60, split=289, start=306, x1=545, top=120)
        items += justified(60, 289, 220, "Het amendement wordt verworpen") + words_at(60, 232, "met 9 tegen 5 stemmen.".split())
        items += words_at(306, 220, "L’amendement est rejeté par 9 voix contre 5.".split())
        vote = [b for b in body(pdf([items])) if b.top >= 210]
        self.assertEqual(columns_of(vote), [(2, 0, "Het amendement wordt verworpen\nmet 9 tegen 5 stemmen."),
                                            (2, 1, "L’amendement est rejeté par 9 voix contre 5.")])

    def test_a_two_line_justified_paragraph_alone_on_a_page_stays_whole(self):
        items = [show(60, 100 + 12 * i, f"Een regel tekst nummer {i} over de begroting van het jaar.") for i in range(5)]
        items += justified(60, 545, 200, "Het amendement nummer 31 wordt verworpen") + words_at(60, 212, "met 9 tegen 5 stemmen.".split())
        last = body(pdf([items]))[-1]
        self.assertEqual((last.columns, last.text), (1, "Het amendement nummer 31 wordt verworpen\nmet 9 tegen 5 stemmen."))


class LanguageTableTests(SimpleTestCase):
    """A table keeps the columns of each language apart: the figures join the language column on their left (on their
    right when no language column stands there), so no stored line holds two languages."""

    def test_a_bilingual_contents_page_with_page_numbers_over_99(self):
        """56K1468001 p.4: the contents in Dutch and in French side by side, each entry with its page number."""
        nl = [f"Hoofdstuk {k} – De rente van de schuld" for k in range(1, 6)]
        fr = [f"Chapitre {k} – Les charges de la dette" for k in range(1, 6)]
        items = []
        for i, (a, b) in enumerate(zip(nl, fr)):
            y, page = 200 + 12 * i, str(137 + i)
            items += [*words_at(50, y, a.split()), (280 - width(page), y, page), *words_at(306, y, b.split()), (540 - width(page), y, page)]
        blocks = body(pdf([items]))
        self.assertEqual([(b.column, b.language, b.text) for b in blocks],
                         [(0, "nl", "\n".join(f"{a}\t{137 + i}" for i, a in enumerate(nl))),
                          (1, "fr", "\n".join(f"{b}\t{137 + i}" for i, b in enumerate(fr)))])

    def test_bilingual_footnotes_numbered_over_99(self):
        """Footnotes 112 and 113 in each language, each number set apart from its note: the Dutch notes and the French
        notes are never one block."""
        items = bilingual(NL, FR, x0=50, split=289, start=306, x1=545)
        notes = [("112", "de bedoelde tekst is die van de wet van", "le texte visé est celui de la loi du"),
                 ("113", "zie het advies van de Raad van State over", "voir l’avis du Conseil d’État sur le")]
        for i, (mark, nl, fr) in enumerate(notes):
            y = 300 + 10 * i
            items += [(50, y, mark), *words_at(78, y, nl.split()), (306, y, mark), *words_at(334, y, fr.split())]
        items += [*words_at(78, 320, "het ontwerp van de regering.".split()), *words_at(334, 320, "le projet du gouvernement.".split())]
        foot = [b for b in body(pdf([items])) if b.top >= 290]
        self.assertEqual({b.language for b in foot}, {"nl", "fr"})
        self.assertTrue(all("de bedoelde" not in b.text or "le texte" not in b.text for b in foot))
        self.assertEqual([b.text.replace("\t", " ") for b in foot if b.language == "nl"],
                         ["112 de bedoelde tekst is die van de wet van\n113 zie het advies van de Raad van State over\nhet ontwerp van de regering."])

    def test_a_bilingual_table_keeps_each_language_apart(self):
        rows = [("Huurgelden van de gebouwen", "1.353", "Loyers des bâtiments"), ("Prestaties van het personeel", "550", "Prestations du personnel"),
                ("Onroerende voorheffing", "1.208", "Précompte immobilier"), ("Rente op de schuld", "455", "Intérêts de la dette"),
                ("Totaal van de uitgaven", "3.566", "Total des dépenses")]
        items = []
        for i, (nl, figure, fr) in enumerate(rows):
            y = 300 + 12 * i
            items += [(60, y, nl), (330 - width(figure), y, figure), (360, y, fr)]
        blocks = body(pdf([items]))
        self.assertEqual([(b.columns, b.column, b.language, b.text) for b in blocks],
                         [(2, 0, "nl", "\n".join(f"{nl}\t{figure}" for nl, figure, _ in rows)),
                          (2, 1, "fr", "\n".join(fr for _, _, fr in rows))])


TABLE = [("Huurgelden van gebouwen", "353", "-127", "226"), ("Prestaties gedetacheerd personeel", "550", "251", "801"),
         ("Onroerende voorheffing", "1.208", "-208", "1.000"), ("Rente op commerciële schuld", "455", "555", "1.010"),
         ("Totaal", "2.566", "471", "3.037")]


def table_items(place=lambda fx, fy, text: (fx, fy, text)):
    items = []
    for i, (label, *figures) in enumerate(TABLE):
        y = 300 + 12 * i
        items.append(place(60, y, label))
        for right, figure in zip((320, 380, 440), figures):  # figures aligned on their right edge
            items.append(place(right - width(figure), y, figure))
    return items


class TableTests(SimpleTestCase):
    """A table is read row by row, by definition (plan section 6, pdf:T1): the cells of a row are separated by a tab.
    A band is a table when one of its columns holds figures."""

    def test_a_table_of_figures_is_read_row_by_row(self):
        blocks = body(pdf([table_items()]))
        self.assertEqual(columns_of(blocks), [(1, 0, "\n".join("\t".join(row) for row in TABLE))])

    def test_a_turned_table_goes_through_the_same_steps(self):
        raw = pdf([[(50, 100, "Le tableau suit."), *table_items(lambda fx, fy, text: turned(90, fx, fy, text))]])
        sideways = [b for b in body(raw) if b.rotation]
        self.assertEqual(columns_of(sideways), [(1, 0, "\n".join("\t".join(row) for row in TABLE))])

    def test_two_columns_of_words_are_no_table(self):
        """A list of names in two columns stays two columns (the electoral cantons of 56K0651001)."""
        items = []
        for i, (a, b) in enumerate([("Vielsalm", "Gouvy"), ("Neufchateau", "Libramont-Chevigny"), ("Bouillon", "Paliseul"), ("Virton", "Meix-devant-Virton")]):
            items += [(60, 300 + 13 * i, a), (300, 300 + 13 * i, b)]
        self.assertEqual(columns_of(body(pdf([items]))), [(2, 0, "Vielsalm\nNeufchateau\nBouillon\nVirton"),
                                                          (2, 1, "Gouvy\nLibramont-Chevigny\nPaliseul\nMeix-devant-Virton")])

    def test_a_page_without_columns_reads_as_before(self):
        items = [show(50, 200 + 12 * i, f"Une ligne de texte numéro {i} dans une seule colonne de la page.") for i in range(6)]
        self.assertEqual(columns_of(body(pdf([items]))), [(1, 0, "\n".join(f"Une ligne de texte numéro {i} dans une seule colonne de la page." for i in range(6)))])
