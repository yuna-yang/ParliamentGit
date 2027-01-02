"""The amendment reader on the layouts met in the trial of 20 sheets of legislature 56 (2026-12-25).

Each test rebuilds, with invented wording, a layout seen on a real sheet; the sheet is named in the test. The official
PDFs are not committed: the blocks are built here in the shape the PDF extractor gives them.
"""
from types import SimpleNamespace

from django.test import SimpleTestCase

from legislation.amendments import read_sheet, sponsor_names

LEFT, RIGHT = (48.0, 289.0), (306.0, 547.0)


class Sheet:
    """Builds the blocks of a sheet: Dutch in the left column, French in the right one, one band per row."""

    def __init__(self):
        self.blocks, self.band = [], 0

    def _add(self, text, column, columns, x, language="und"):
        self.blocks.append(SimpleNamespace(text=text, anchor=f"p1-{len(self.blocks) + 1}", role="body", page=1, band=self.band,
                                           column=column, columns=columns, x0=x[0], x1=x[1], language=language,
                                           top=0.0, bottom=10.0 * (text.count("\n") + 1)))
        return self.blocks[-1].anchor

    def row(self, nl=None, fr=None):
        """One paragraph in each column, side by side."""
        self.band += 1
        if nl is not None:
            self._add(nl, 0, 2, LEFT, "nl")
        if fr is not None:
            self._add(fr, 1, 2, RIGHT, "fr")
        return self

    def rows(self, *pairs):
        for nl, fr in pairs:
            self.row(nl, fr)
        return self

    def single(self, text, x=(76.0, 228.0)):
        """A paragraph alone in its band: under the left column unless x says otherwise."""
        self.band += 1
        self._add(text, 0, 1, x)
        return self

    def band_of(self, *cells):
        """A band of several columns: cells are (text, (x0, x1))."""
        self.band += 1
        for i, (text, x) in enumerate(cells):
            self._add(text, i, len(cells), x)
        return self


def plain_rows(number=1, who_nl="de heer Tester", who_fr="M. Tester"):
    return ((f"Nr. {number} van {who_nl}", f"N° {number} de {who_fr}"),
            ("Art. 3", "Art. 3"),
            ("Het eerste lid vervangen als volgt:", "Remplacer l’alinéa 1er par ce qui suit:"),
            ("“De nieuwe tekst van het eerste lid.”", "“Le texte nouveau de l’alinéa 1er.”"),
            ("VERANTWOORDING", "JUSTIFICATION"),
            ("Omdat het beter is voor de wet.", "Parce que c’est mieux pour la loi."))


def plain(number=1, who_nl="de heer Tester", who_fr="M. Tester"):
    """An amendment as most sheets print it: every element a paragraph of its own."""
    return Sheet().rows(*plain_rows(number, who_nl, who_fr))


def government(number=1):
    """The same amendment tabled by the government, which signs with a minister's title and name."""
    return Sheet().rows((f"Nr. {number} van de regering", f"N° {number} du gouvernement"), *plain_rows(number)[1:])


def read(sheet):
    return read_sheet(sheet.blocks)


class LayoutTests(SimpleTestCase):
    def test_dutch_left_french_right_is_read_from_the_number_lines(self):  # every sheet of legislature 56, e.g. 56K0030002
        sheet = read(plain().single("Cor Tester (Open Vld)\nAnn Mock (N-VA)"))
        am, = sheet.amendments
        self.assertEqual((sheet.state, sheet.refused, sheet.notes, am.not_read), ("full", "", [], ""))
        self.assertEqual(am.sponsors_printed, {"nl": "de heer Tester", "fr": "M. Tester"})
        self.assertEqual((am.text("nl", "target"), am.text("fr", "target")), ("Art. 3", "Art. 3"))
        self.assertEqual(am.text("nl", "instruction"), "Het eerste lid vervangen als volgt:")
        self.assertEqual(am.text("fr", "proposed"), "“Le texte nouveau de l’alinéa 1er.”")
        self.assertEqual(am.text("nl", "justification"), "Omdat het beter is voor de wet.")
        self.assertEqual([text for text, _ in am.signatures], ["Cor Tester (Open Vld)", "Ann Mock (N-VA)"])  # one per printed line

    def test_whole_amendment_in_one_paragraph_is_read_line_by_line(self):  # government sheets, 56K0914005
        s = Sheet().row("Nr. 2 van de regering\nArt. 2/1 (nieuw)\nEen artikel 2/1 invoegen, luidende:\n“Art. 2/1. In artikel 9 worden de\nwoorden “, onverminderd” opgeheven.”",
                        "N° 2 du gouvernement\nArt. 2/1 (nouveau)\nInsérer un article 2/1, rédigé comme suit:\n“Art. 2/1. Dans l’article 9, les mots\n“, sans préjudice” sont abrogés.”")
        s.row("VERANTWOORDING\nZie de verantwoording van amendement nr. 4.", "JUSTIFICATION\nVoir la justification de l’amendement n° 4.")
        s.row("De minister van Asiel en Migratie,\nAnn Example", "La ministre de l’Asile et de la Migration,\nAnn Example")
        am, = read(s).amendments
        self.assertEqual(am.not_read, "")
        self.assertEqual(am.sponsors_printed, {"nl": "de regering", "fr": "gouvernement"})
        self.assertEqual(am.text("nl", "target"), "Art. 2/1 (nieuw)")
        self.assertEqual(am.text("fr", "instruction"), "Insérer un article 2/1, rédigé comme suit:")
        self.assertEqual(am.text("nl", "proposed"), "“Art. 2/1. In artikel 9 worden de\nwoorden “, onverminderd” opgeheven.”")
        self.assertEqual(am.text("fr", "justification"), "Voir la justification de l’amendement n° 4.")
        self.assertEqual([text for text, _ in am.signatures], ["De minister van Asiel en Migratie, Ann Example", "La ministre de l’Asile et de la Migration, Ann Example"])
        self.assertEqual(len({p.anchor for p in am.parts if p.language == "nl" and p.role != "justification"}), 1)  # all cite the one paragraph

    def test_names_that_run_over_a_second_line(self):  # 56K0034003
        s = plain(2, "de dames Mock en De Sutter en de heer\nAerts", "Mmes Mock et De Sutter et M. Aerts")
        am, = read(s).amendments
        self.assertEqual(am.sponsors_printed["nl"], "de dames Mock en De Sutter en de heer Aerts")
        self.assertEqual(sponsor_names(am.sponsors_printed["nl"]), ["Mock", "De Sutter", "Aerts"])
        self.assertEqual(am.not_read, "")

    def test_lines_in_brackets_under_the_heading_are_kept_as_printed(self):  # 56K0530002, 56K1280003
        s = Sheet().row("Nr. 1 van mevrouw Mock\n(onontvankelijk)", "N° 1 de Mme Mock")
        s.row(None, "(irrecevable)")
        s.rows(("Art. 16", "Art. 16"), ("Dit artikel weglaten.", "Supprimer cet article."))
        s.row("Nr. 2 van mevrouw Mock\n(op de tabellen gevoegd bij het ontwerp,\nblz. 481, 492)", "N° 2 de Mme Mock\n(aux tableaux annexés au projet,\npp. 481, 492)")
        s.rows(("Artikel 2.16.27", "Article 2.16.27"), ("Dit artikel weglaten.", "Supprimer cet article."))
        first, second = read(s).amendments
        self.assertEqual((first.not_read, second.not_read), ("", ""))
        self.assertEqual((first.text("nl", "marker"), first.text("fr", "marker")), ("(onontvankelijk)", "(irrecevable)"))
        self.assertEqual(first.withdrawn_printed, {})  # inadmissible is printed, and is not a withdrawal
        self.assertEqual(second.text("nl", "marker"), "(op de tabellen gevoegd bij het ontwerp,\nblz. 481, 492)")
        self.assertEqual(second.text("fr", "target"), "Article 2.16.27")

    def test_withdrawal_marker_and_sub_amendment(self):  # 56K1943005
        s = Sheet().row("Nr. 15 van mevrouw Mock\n(subamendement op amendement nr. 14)", "N° 15 de Mme Mock\n(sous-amendement à l’amendement n° 14)")
        s.rows(("Art. 4", "Art. 4"), ("Dit artikel weglaten.", "Supprimer cet article."))
        s.row("Nr. 16 van mevrouw Mock\n(ingetrokken)", "N° 16 de Mme Mock\n(retiré)")
        s.rows(("Art. 5", "Art. 5"), ("Dit artikel weglaten.", "Supprimer cet article."))
        sub, withdrawn = read(s).amendments
        self.assertEqual((sub.parent, sub.not_read), (14, ""))
        self.assertEqual(withdrawn.withdrawn_printed, {"nl": "(ingetrokken)", "fr": "(retiré)"})
        self.assertIsNone(withdrawn.parent)

    def test_sub_amendment_that_names_two_different_amendments_is_not_read(self):
        s = Sheet().row("Nr. 15 van mevrouw Mock\n(subamendement op amendement nr. 14)", "N° 15 de Mme Mock\n(sous-amendement à l’amendement n° 4)")
        s.rows(("Art. 4", "Art. 4"), ("Dit artikel weglaten.", "Supprimer cet article."))
        am, = read(s).amendments
        self.assertIn("do not name the same amendment", am.not_read)
        self.assertIsNone(am.parent)

    def test_target_forms(self):  # 56K0030002, 56K0034003, 56K0043002, 56K0909029, 56K0963003
        for nl, fr in (("Enig artikel", "Article unique"), ("Opschrift", "Intitulé"), ("Considerans Q (nieuw)", "Considérant Q (nouveau)"),
                       ("Verzoek 3", "Demande 3"), ("Art. 5/1 tot 5/3 (nieuw)", "Art. 5/1 à 5/3 (nouveaux)"), ("Art. 2bis (nieuw)", "Art. 2bis (nouveau)"),
                       ("Hoofdstuk 2/1 (nieuw)", "Chapitre 2/1 (nouveau)"), ("Addendum", "Addendum")):
            s = Sheet().rows(("Nr. 1 van de heer Tester", "N° 1 de M. Tester"), (nl, fr), ("Deze bepaling weglaten.", "Supprimer cette disposition."))
            am, = read(s).amendments
            self.assertEqual((am.not_read, am.text("nl", "target"), am.text("fr", "target")), ("", nl, fr))

    def test_unknown_target_is_not_guessed(self):
        s = Sheet().rows(("Nr. 1 van de heer Tester", "N° 1 de M. Tester"), ("Wat de bepaling betreft", "Art. 3"),
                         ("Deze bepaling weglaten.", "Supprimer cette disposition."))
        sheet = read(s)
        am, = sheet.amendments
        self.assertIn("amendment 1 (nl): no target line (article) found after the heading; the sheet prints 'Wat de bepaling betreft'", am.not_read)
        self.assertEqual({p.role for p in am.parts}, {"heading"})  # nothing half read is kept
        self.assertEqual((sheet.state, sheet.refused), ("refused", ""))

    def test_decree_number_at_the_start_of_a_line_is_not_a_heading(self):  # 56K0909029, 56K1378019
        s = plain()
        s.blocks[6].text = "“Art. 54/5. Artikel 1quater/1 van het koninklijk besluit\nnr. 20 van 20 juli 1970 wordt opgeheven.”"
        s.blocks[7].text = "“Art. 54/5. L’article 1erquater/1 de l’arrêté royal\nN° 20 du 20 juillet 1970 est abrogé.”"
        sheet = read(s)
        self.assertEqual(([a.number for a in sheet.amendments], sheet.state), ([1], "full"))

    def test_misprinted_number_signs_are_read(self):  # "N 12 de M. …" on 56K1932004, "Nr° 120 de Mmes" on 56K0909029
        for printed in ("N 1 de M. Tester", "Nr° 1 de M. Tester", "N°1 de M. Tester"):
            s = plain()
            s.blocks[1].text = printed
            am, = read(s).amendments
            self.assertEqual((am.not_read, am.sponsors_printed["fr"]), ("", "M. Tester"))

    def test_heading_in_one_language_only_spoils_the_amendment_before_it_too(self):
        s = plain(1)
        s.rows(("Nr. 2 van de heer Tester", "Amendement 2 de M. Tester"), ("Art. 4", "Art. 4"), ("Dit artikel weglaten.", "Supprimer cet article."))
        s.rows(("Nr. 3 van de heer Tester", "N° 3 de M. Tester"), ("Art. 5", "Art. 5"), ("Dit artikel weglaten.", "Supprimer cet article."))
        sheet = read(s)
        one, two, three = sheet.amendments
        self.assertIn("the French heading of amendment 2 was not recognised, so words of that amendment may stand under this one", one.not_read)
        self.assertIn("amendment 2 (fr): no French heading found", two.not_read)
        self.assertEqual((three.not_read, sheet.state), ("", "part"))

    def test_numbers_that_jump_are_reported_and_the_amendment_before_the_jump_is_not_read(self):
        s = plain(1)
        s.rows(("Nr. 3 van de heer Tester", "N° 3 de M. Tester"), ("Art. 5", "Art. 5"), ("Dit artikel weglaten.", "Supprimer cet article."))
        sheet = read(s)
        self.assertIn("the sheet goes from number 1 to 3", sheet.amendments[0].not_read)
        self.assertEqual(sheet.amendments[1].not_read, "")
        self.assertEqual([n.message for n in sheet.notes], ["amendment numbers are not consecutive: 1 is followed by 3"])

    def test_two_headings_with_one_number_are_not_read(self):
        s = plain(1)
        s.rows(("Nr. 1 van de heer Tester", "N° 1 de M. Tester"), ("Art. 5", "Art. 5"), ("Dit artikel weglaten.", "Supprimer cet article."))
        self.assertIn("two Dutch headings carry this number", read(s).amendments[0].not_read)

    def test_justification_heading_with_a_bracket_and_wording_whose_quotation_never_closes(self):  # 56K0909002, 56K0135005
        s = Sheet().rows(
            ("Nr. 9 van de heer Tester", "N° 9 de M. Tester"), ("Art. 64/4 (nieuw)", "Art. 64/4 (nouveau)"),
            ("Een artikel 64/4 invoegen, luidende:", "Insérer un article 64/4, rédigé comme suit:"),
            ("“Art. 64/4. In artikel 222 wordt een bepaling ingevoegd:", "“Art. 64/4. Dans l’article 222, il est inséré une disposition:"),
            ("“5° de meerwaarden op aandelen.", "“5° les plus-values sur actions."),
            ("VERANTWOORDING (AMENDEMENTEN 5 TOT 9)", "JUSTIFICATION (AMENDEMENTS 5 À 9)"),
            ("Zoals iedereen weet is dit nodig.", "Comme chacun le sait, c’est nécessaire."))
        am, = read(s).amendments
        self.assertEqual(am.not_read, "")
        self.assertEqual(am.text("nl", "proposed"), "“Art. 64/4. In artikel 222 wordt een bepaling ingevoegd:\n\n“5° de meerwaarden op aandelen.")
        self.assertEqual(am.text("nl", "justification"), "VERANTWOORDING (AMENDEMENTEN 5 TOT 9)\n\nZoals iedereen weet is dit nodig.")  # the bracket is kept as printed

    def test_instruction_after_closed_wording_is_an_instruction_again(self):
        s = Sheet().rows(
            ("Nr. 1 van de heer Tester", "N° 1 de M. Tester"), ("Art. 3", "Art. 3"),
            ("1° het eerste lid vervangen als volgt:", "1° remplacer l’alinéa 1er par ce qui suit:"),
            ("“De nieuwe tekst.”", "“Le texte nouveau.”"),
            ("2° in het tweede lid de woorden\n“dertig dagen” vervangen door de woorden “zestig dagen”.", "2° dans l’alinéa 2, remplacer les mots\n“trente jours” par les mots “soixante jours”."))
        am, = read(s).amendments
        self.assertEqual([p.role for p in am.parts if p.language == "nl"], ["heading", "target", "instruction", "proposed", "instruction"])
        self.assertEqual(am.text("fr", "proposed"), "“Le texte nouveau.”")  # words in quotation marks inside an instruction stay there

    def test_quotation_mark_that_closes_what_was_not_opened_is_settled_by_the_other_column(self):  # a misprint on 56K1378041 no. 159
        s = Sheet().rows(
            ("Nr. 1 van de heer Tester", "N° 1 de M. Tester"), ("Art. 88/1 (nieuw)", "Art. 88/1 (nouveau)"),
            ("Een hoofdstuk 7 invoegen, luidende:", "Insérer un chapitre 7, rédigé comme suit:"),
            ("“Hoofdstuk 7. Annualisering van de index” en\nverbeterde meting van de prijzen”", "“Chapitre 7. Annualisation de l’indice et\nmeilleure mesure des prix”"))
        am, = read(s).amendments
        self.assertEqual(am.not_read, "")
        self.assertEqual(am.text("nl", "proposed"), "“Hoofdstuk 7. Annualisering van de index” en\nverbeterde meting van de prijzen”")  # as printed
        self.assertEqual(am.text("nl", "instruction"), "Een hoofdstuk 7 invoegen, luidende:")

    def test_unknown_line_in_capitals_is_not_guessed(self):
        s = plain()
        s.blocks[8].text = "ALGEMENE BESCHOUWINGEN"
        am, = read(s).amendments
        self.assertIn("a line in capitals at p1-9 is not a heading the reader knows ('ALGEMENE BESCHOUWINGEN')", am.not_read)

    def test_footnotes_and_a_list_letter_that_stands_apart(self):  # 56K0030002 (notes), 56K0043002 (several marks), 56K0909029 ("b)")
        s = plain()
        s.band_of(("b)", (60.0, 70.0)), ("wordt het tweede lid opgeheven;", (85.0, 232.0)), ("b) l’alinéa 2 est abrogé;", RIGHT))
        s.band_of(("1", (48.0, 51.0)), ("Wet van 29 februari 2024.", (62.0, 289.0)), ("1", (306.0, 309.0)), ("Loi du 29 février 2024.", (320.0, 547.0)))
        s.band_of(("1", (48.0, 51.0)), ("2", (48.0, 51.0)), ("Wet A.\nWet B.", (62.0, 289.0)))
        s.blocks[-3].column, s.blocks[-2].column, s.blocks[-1].column = 0, 0, 1
        for b, place in zip(s.blocks[-3:], ((600.0, 604.6), (609.6, 614.2), (600.0, 617.6))):  # the 2 is level with the second line
            b.top, b.bottom = place
        for b in s.blocks[-3:]:
            b.columns = 4
        am, = read(s).amendments
        self.assertEqual(am.not_read, "")
        self.assertEqual(am.text("nl", "justification"), "Omdat het beter is voor de wet.\n\nb) wordt het tweede lid opgeheven;")
        self.assertEqual(am.text("nl", "footnote"), "1 Wet van 29 februari 2024.\n\n1 Wet A.\n2 Wet B.")
        self.assertEqual(am.text("fr", "footnote"), "1 Loi du 29 février 2024.")

    def notes(self, marks, texts, other="1 Voir l’avis."):
        """The Dutch footnotes of an amendment whose left column prints these: [(number, top)], [(words, top, bottom)]."""
        s = plain()
        s.band_of(*((mark, (48.0, 51.0)) for mark, _ in marks), *((text, (62.0, 289.0)) for text, _, _ in texts), (other, RIGHT))
        for b, place in zip(s.blocks[-len(marks) - len(texts) - 1:], [(0, top, top + 4.6) for _, top in marks] + [(1, top, bottom) for _, top, bottom in texts] + [(2, 700.0, 708.0)]):
            b.column, b.top, b.bottom, b.columns = *place, 3
        am, = read(s).amendments
        self.assertEqual(am.not_read, "")
        if {line.split()[0] for line in other.split("\n")} & {mark for mark, _ in marks}:
            self.assertEqual([p.text for p in am.parts if (p.language, p.role) == ("fr", "footnote")], [other])
        return [p.text for p in am.parts if (p.language, p.role) == ("nl", "footnote")]

    def test_a_number_that_stands_apart_opens_the_line_it_stands_level_with(self):
        # 56K0043002 no. 2, p. 5: three notes stored as one paragraph; lines 9.6 points apart
        self.assertEqual(self.notes([("1", 616.2), ("2", 664.2)], [("Een\na\nb\nc\nd\nTwee\ne", 616.3, 681.9)]), ["1 Een\na\nb\nc\nd\n2 Twee\ne"])
        # 56K0815002 p. 8: as many numbers as paragraphs, and the second paragraph still belongs to note 2
        self.assertEqual(self.notes([("2", 693.0), ("3", 750.6)], [("Twee,\nblz. 54.", 693.1, 710.7), ("Online:\na\nb\nDrie.", 721.9, 758.7)]), ["2 Twee,\nblz. 54.", "Online:\na\nb\n3 Drie."])
        # the first lines end a note of the page before
        self.assertEqual(self.notes([("*", 721.8)], [("slot.\nEen.", 712.3, 729.9)]), ["slot.\n* Een."])

    def test_the_note_of_the_other_column_is_known_by_a_number_that_opens_no_paragraph(self):  # found in review
        self.assertEqual(self.notes([("2", 609.6)], [("slot.\nWet van 1867.", 600.0, 617.6)], "2 Loi de 1867."), ["slot.\n2 Wet van 1867."])
        self.assertEqual(self.notes([("1", 604.5)], [("Wet van 1867.\nblz. 3.", 600.0, 617.6)], "1 Loi de 1867."), ["1", "Wet van 1867.\nblz. 3."])

        for mark in ("(1)", "*"):
            self.assertEqual(self.notes([(mark, 600.0)], [("Wet A.", 600.1, 608.1)], f"{mark} Loi A."), [f"{mark} Wet A."])
        self.assertEqual(self.notes([("2", 609.6)], [("slot.\nWet B.", 600.0, 617.6)], "fin.\n2 Loi B."), ["slot.\n2 Wet B."])

    def test_a_number_inside_a_sentence_opens_no_note(self):
        s = plain()
        s.band_of(("1", (48.0, 51.0)), ("Wet A.", (62.0, 289.0)), ("Un texte en petits caractères qui cite\n1 article de la loi et rien de plus.", RIGHT))
        for b, place in zip(s.blocks[-3:], ((0, 600.0, 604.6), (1, 600.1, 608.1), (2, 600.0, 617.6))):
            b.column, b.top, b.bottom = place
        am, = read(s).amendments
        self.assertEqual((am.text("nl", "footnote"), am.text("fr", "footnote")), ("1 Wet A.", ""))

    def test_white_in_a_paragraph_of_notes_is_seen_by_its_height(self):  # notes of 1, 1 and 6 lines with 7 points of white between them
        text = "A.\nB.\nC.\nc\nc\nc\nc\nc"
        self.assertEqual(self.notes([("2", 616.6)], [(text, 600.0, 600 + 8 * 9.6 - 1.6 + 14)], "9 Loi."), ["2", text])

    def test_a_number_whose_line_opens_with_the_same_number_is_kept_apart(self):  # a date, or the number printed twice
        self.assertEqual(self.notes([("1", 693.0), ("3", 702.6)], [("Een.\n3 maart 2020.", 693.1, 710.7)]), ["3", "1 Een.\n3 maart 2020."])

    def test_a_number_that_stands_level_with_no_line_is_kept_apart(self):
        self.assertEqual(self.notes([("1", 693.0), ("2", 707.0)], [("Een.\nTwee.\nDrie.", 693.1, 720.3)]), ["1", "2", "Een.\nTwee.\nDrie."])
        self.assertEqual(self.notes([("1", 693.0), ("2", 693.5)], [("Een.\nTwee.", 693.1, 710.7)]), ["1", "2", "Een.\nTwee."])  # two for one line

    def test_white_between_notes_of_one_paragraph_joins_no_number(self):
        # four notes of 1, 1, 1 and 8 lines with 4 points of white after each: the lines do not stand evenly apart
        tops, y = [], 600.0
        for count in (1, 1, 1, 8):
            tops.append(y)
            y += count * 9.6 + 4
        text = "\n".join(f"Noot {i}." for i in range(1, 12))
        found = self.notes([(str(i), top) for i, top in enumerate(tops, 1)], [(text, 600.0, y - 4 - 1.6)])
        self.assertEqual(found, ["1", "2", "3", "4", text])

    def test_a_note_that_prints_its_number_itself_gets_no_second_one_and_the_other_stays(self):
        self.assertEqual(self.notes([("1", 600.0)], [("1 Wet A.\nslot.", 600.1, 617.7)]), ["1", "1 Wet A.\nslot."])

    def test_table_and_text_across_both_columns_are_not_rebuilt(self):  # 56K0963003 (four columns), 56K1378019 (a chart legend)
        s = plain()
        s.band_of(("De griffier,", (91.0, 133.0)), ("De voorzitter,", (203.0, 257.0)), ("Le greffier,", (348.0, 392.0)), ("Le président,", (460.0, 520.0)))
        am, = read(s).amendments  # in the justification only the table is left out, and the amendment says so
        self.assertEqual((am.not_read, [n.key for n in am.notes], "griffier" in am.text("nl", "justification")), ("", ["table-1"], False))
        s = Sheet().rows(*plain_rows()[:4]).single("Légende Tableau", x=(263.0, 324.0)).rows(*plain_rows()[4:])
        self.assertIn("runs across both columns and cannot be given to one language ('Légende Tableau')", read(s).amendments[0].not_read)

    def test_signatures_that_close_a_paragraph_and_a_last_line_that_only_looks_like_one(self):  # 56K0909029 no. 155
        s = Sheet().row("Nr. 1 van de heer Tester\nArt. 3\nDit artikel weglaten.", "N° 1 de M. Tester\nArt. 3\nSupprimer cet article.")
        s.row("VERANTWOORDING\nDit wordt hiermee rechtgezet (zie supra)\nCor Tester (Open Vld)", "JUSTIFICATION\nVoir la justification de l’amendement n° 158.")
        am, = read(s).amendments
        self.assertEqual(am.text("nl", "justification"), "Dit wordt hiermee rechtgezet (zie supra)")
        self.assertEqual([text for text, _ in am.signatures], ["Cor Tester (Open Vld)"])

    def test_cover_page_running_lines_and_a_sheet_without_headings(self):
        s = Sheet().rows(("Wetsontwerp over iets", "Projet de loi sur quelque chose"), ("Amendementen", "Amendements"))
        sheet = read(s)
        self.assertEqual((sheet.amendments, sheet.state), ([], "refused"))
        self.assertIn("no amendment heading", sheet.refused)
        s = plain()
        s.blocks.insert(0, SimpleNamespace(text="Nr. 7 van de heer Kop", anchor="p1-0", role="running", page=1, band=0, column=0, columns=1, x0=48.0, x1=200.0))
        self.assertEqual([a.number for a in read(s).amendments], [1])

    def test_minister_title_and_name_in_two_paragraphs_are_one_signature(self):  # 56K0913008 nos. 33 and 34, 56K0963003 nos. 4 and 5, 56K1093002
        s = government().rows(("De eerste minister,", "Le premier ministre,"), ("Bart Example", "Bart Example"))
        sheet = read(s)
        am, = sheet.amendments
        self.assertEqual((am.not_read, sheet.state), ("", "full"))
        self.assertEqual(am.signatures, [("De eerste minister, Bart Example", "p1-13"), ("Le premier ministre, Bart Example", "p1-14")])
        self.assertEqual((am.text("nl", "justification"), am.text("fr", "justification")), ("Omdat het beter is voor de wet.", "Parce que c’est mieux pour la loi."))

    def test_minister_title_that_no_name_follows_is_not_guessed(self):
        s = government().rows(("De eerste minister,", "Le premier ministre,"), ("Dit hoort nog bij de verantwoording.", "Bart Example"))
        am, = read(s).amendments
        self.assertIn("amendment 1 (nl): the minister's title at p1-13 is not followed by a name ('Dit hoort nog bij de verantwoording.')", am.not_read)
        s = government().row("De eerste minister,", "Le premier ministre,")  # the sheet ends on the title
        self.assertIn("the minister's title at p1-13 is not followed by a name", read(s).amendments[0].not_read)
        s = government().row("De eerste minister,", "Le premier ministre,").rows(*plain_rows(2))  # the next amendment follows the title
        first, second = read(s).amendments
        self.assertIn("the minister's title at p1-13 is not followed by a name", first.not_read)
        self.assertEqual(second.not_read, "")

    def test_minister_signature_that_closes_a_paragraph(self):  # 56K0914005 no. 4, French column
        s = Sheet().row("Nr. 4 van de regering\nArt. 5\nDit artikel weglaten.", "N° 4 du gouvernement\nArt. 5\nSupprimer cet article.")
        s.row("VERANTWOORDING\nDit behoeft geen toelichting.", "JUSTIFICATION\nCeci ne nécessite pas de commentaire.\nLa ministre de l’Asile et de la Migration,\nAnn Example")
        s.single("De minister van Asiel en Migratie,\nAnn Example", x=(93.0, 244.0))
        am, = read(s).amendments
        self.assertEqual(am.not_read, "")
        self.assertEqual(am.text("fr", "justification"), "Ceci ne nécessite pas de commentaire.")
        self.assertEqual(sorted(text for text, _ in am.signatures), ["De minister van Asiel en Migratie, Ann Example", "La ministre de l’Asile et de la Migration, Ann Example"])

    def test_signature_lines_with_a_stray_mark_after_the_bracket_are_kept_as_extracted(self):  # 56K0034003 no. 9 ends "(Ecolo-Groen)#"
        s = plain().single("Cor Tester (Open Vld)\nAnn Mock (N-VA)#", x=(334.0, 471.0))
        am, = read(s).amendments
        self.assertEqual((am.not_read, [text for text, _ in am.signatures]), ("", ["Cor Tester (Open Vld)", "Ann Mock (N-VA)#"]))
        self.assertEqual(am.text("fr", "justification"), "Parce que c’est mieux pour la loi.")

    def test_last_line_that_reads_like_a_name_and_is_no_signature_the_reader_knows_is_not_kept_as_justification(self):
        s = plain().row("Cor Tester", "Cor Tester")  # a name without a group and without a minister's title above it
        sheet = read(s)
        self.assertIn("amendment 1 (nl): the last line at p1-13 reads like a signature and is not one the reader knows ('Cor Tester')", sheet.amendments[0].not_read)
        self.assertEqual(sheet.state, "refused")
        s = plain(1).row("Cor Tester", "Cor Tester").rows(*plain_rows(2))  # also when another amendment follows
        first, second = read(s).amendments
        self.assertIn("reads like a signature", first.not_read)
        self.assertEqual(second.not_read, "")
        s = plain()
        s.blocks[-2].text = "Omdat het beter is voor het Wetboek van Vennootschappen."  # a sentence that ends on capitalised words is one
        self.assertEqual(read(s).amendments[0].not_read, "")

    def test_what_is_printed_after_a_justification_is_not_attached_to_the_amendment(self):
        # An opinion annexed after the last amendment, under a heading in capitals.
        s = plain().rows(("ADVIES VAN DE RAAD VAN STATE NR. 77.237/16", "AVIS DU CONSEIL D’ÉTAT N° 77.237/16"),
                         ("De Raad van State heeft op 3 maart advies gegeven.", "Le Conseil d’État a donné son avis le 3 mars."))
        sheet = read(s)
        am, = sheet.amendments
        self.assertIn("amendment 1 (nl): a line in capitals at p1-13 is not a heading the reader knows ('ADVIES VAN DE RAAD VAN STATE NR. 77.237/16')", am.not_read)
        self.assertEqual((sheet.state, {p.role for p in am.parts}), ("refused", {"heading"}))
        # An amendment whose heading the reader does not know, after one it read: a target marked as new gives it away,
        s = plain().rows(("Amendement 2 – de heer Tester", "Amendement 2 – M. Tester"), ("Art. 9 (nieuw)", "Art. 9 (nouveau)"), ("Dit artikel weglaten.", "Supprimer cet article."))
        self.assertIn("amendment 1 (nl): a line at p1-15 reads like the target of an amendment ('Art. 9 (nieuw)'), inside the justification", read(s).amendments[0].not_read)
        # and so does an article line that wording in quotation marks follows, as in an amendment.
        s = plain().rows(("Amendement 2 – de heer Tester", "Amendement 2 – M. Tester"), ("Art. 9", "Art. 9"), ("Dit artikel vervangen als volgt:", "Remplacer cet article par ce qui suit:"),
                         ("“Art. 9. De nieuwe tekst.”", "“Art. 9. Le texte nouveau.”"))
        self.assertIn("amendment 1 (nl): a line at p1-15 reads like the target of an amendment and wording in quotation marks follows it at p1-19, inside the justification",
                      read(s).amendments[0].not_read)
        # A justification that comments article by article is one justification (56K0963003 no. 6).
        s = plain().rows(("Art. 134/1", "Art. 134/1"), ("Dit artikel brengt de nodige wijzigingen aan.", "Cet article apporte les modifications nécessaires."),
                         ("Art. 134/2", "Art. 134/2"), ("Dit artikel stelt de inwerkingtreding vast.", "Cet article fixe l’entrée en vigueur."))
        am, = read(s).amendments
        self.assertEqual((am.not_read, am.text("nl", "justification").count("\n\n")), ("", 4))
        # The same when it prints no target the reader knows: its justification heading is a second one.
        s = plain().rows(("Amendement 2 – de heer Tester", "Amendement 2 – M. Tester"), ("Wat de bepaling betreft", "Quant à la disposition"), ("VERANTWOORDING", "JUSTIFICATION"))
        self.assertIn("amendment 1 (nl): a second justification heading at p1-17", read(s).amendments[0].not_read)
        # An article named inside a sentence of the justification is running text.
        s = plain()
        s.blocks[-2].text = "Zie de wet.\nArtikel 5 van die wet bepaalt dat het kan,\nzoals ook blijkt uit\nartikel 9."
        self.assertEqual(read(s).amendments[0].not_read, "")

    def test_amendment_before_the_first_heading_the_reader_knows_is_reported_on_the_sheet(self):
        s = Sheet().rows(("Wetsontwerp over iets", "Projet de loi sur quelque chose"), ("Nr. 1 – de heer Tester", "N° 1 – M. Tester"), ("Art. 2", "Art. 2"),
                         ("Dit artikel weglaten.", "Supprimer cet article."), ("VERANTWOORDING", "JUSTIFICATION"), ("Omdat.", "Parce que."), *plain_rows(2))
        sheet = read(s)
        self.assertEqual(([a.number for a in sheet.amendments], sheet.amendments[0].not_read, sheet.state), ([2], "", "part"))
        self.assertEqual([n.message for n in sheet.notes], ["before the first amendment heading the reader knows, a line at p1-5 reads like part of an amendment ('Art. 2'): "
                                                            "an amendment may stand there under a heading that was not recognised, and it was not read"])
        self.assertEqual(read(plain().rows()).notes, [])  # a cover page above the first heading says nothing of the kind

    def test_running_text_that_reads_as_a_heading_already_on_the_sheet_spoils_the_amendment_it_stands_in(self):
        s = plain(1).rows(*plain_rows(2))
        s.row("Deze wijziging hangt samen met amendement\nNr. 1 van de heer Tester, dat hetzelfde beoogt.", "Cette modification est liée à un autre amendement.")
        s.row("Tweede alinea van de verantwoording.", "Deuxième alinéa de la justification.").rows(*plain_rows(3))
        one, two, three = read(s).amendments
        self.assertIn("amendment 1 (nl): two Dutch headings carry this number", one.not_read)
        self.assertIn("amendment 2 (nl): a line at p1-25 reads as a second Dutch heading of amendment 1 ('Nr. 1 van de heer Tester, dat hetzelfde beoogt.'); "
                      "what follows it in this column was not read", two.not_read)
        self.assertEqual(three.not_read, "")

    def test_names_that_close_the_paragraph_an_amendment_starts_in_sign_that_amendment(self):  # 56K0909002 nos. 20 and 21
        short_nl = "Nr. {n} van mevrouw Mock\nArt. 64/6\nIn titel 2 een hoofdstuk 12 invoegen, met als opschrift “Taks”."
        short_fr = "N° {n} de Mme Mock\nArt. 64/6\nDans le titre 2, insérer un chapitre 12 intitulé “Taxe”.\nAnn Mock (N-VA)\nBob Mock (N-VA)"
        s = plain().single("Cor Tester (Open Vld)", x=(334.0, 435.0)).row(short_nl.format(n=2), short_fr.format(n=2))
        s.rows(*plain_rows(3)).single("Cor Tester (Open Vld)")
        sheet = read(s)
        one, two, three = sheet.amendments
        self.assertEqual((sheet.state, [a.not_read for a in sheet.amendments]), ("full", ["", "", ""]))
        self.assertEqual([text for text, _ in one.signatures], ["Cor Tester (Open Vld)"])  # not the names printed under no. 2
        self.assertEqual([text for text, _ in two.signatures], ["Ann Mock (N-VA)", "Bob Mock (N-VA)"])
        self.assertEqual(two.text("fr", "instruction"), "Dans le titre 2, insérer un chapitre 12 intitulé “Taxe”.")
        self.assertEqual([text for text, _ in three.signatures], ["Cor Tester (Open Vld)"])
        # The same paragraph as the first on a sheet: the names sign it and are not words of its instruction.
        first, = read(Sheet().row(short_nl.format(n=1), short_fr.format(n=1))).amendments
        self.assertEqual((first.not_read, [text for text, _ in first.signatures]), ("", ["Ann Mock (N-VA)", "Bob Mock (N-VA)"]))
        self.assertEqual(first.text("fr", "instruction"), "Dans le titre 2, insérer un chapitre 12 intitulé “Taxe”.")
        # Names between a heading and its target sign the amendment the heading starts.
        early, = read(Sheet().row("Nr. 1 van mevrouw Mock", "N° 1 de Mme Mock\nAnn Mock (N-VA)").rows(*plain_rows()[1:])).amendments
        self.assertEqual((early.not_read, early.signatures, early.sponsors_printed["fr"]), ("", [("Ann Mock (N-VA)", "p1-2")], "Mme Mock"))

    def test_sponsor_names_leave_out_what_names_nobody(self):
        self.assertEqual(sponsor_names("de regering"), [])
        self.assertEqual(sponsor_names("gouvernement"), [])
        self.assertEqual(sponsor_names("mevrouw Vanrobaeys c.s."), ["Vanrobaeys"])
