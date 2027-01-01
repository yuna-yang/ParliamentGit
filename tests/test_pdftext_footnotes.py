"""PDF-19 (pdftext-0.10): a note at the foot of a column is a block of role "footnote"; every reader of the text still sees it."""
import unittest
from unittest import mock

from django.test import SimpleTestCase

from crosscheck.models import AGREE
from crosscheck import outcome
from crosscheck.rules import text as text_rules
from legislation.amendments import read_sheet
from legislation.handlers import rebuild_xml
from legislation.models import TEXT_ROLES, TextBlock, TextStage
from legislation.pdftext import FOOTNOTE, NOT_TEXT, extract_blocks
from legislation.searchindex import index_text
from legislation.xmldoc import build_xml, render_html
from reader.search import Filters, block_hits, parse

from . import test_amendment_reader, test_amendments_annexes, test_amendments_headings, test_amendments_signatures, test_amendments_targets
from .pdf_builder import pdf, sized
from .test_amendment_reader import RIGHT, plain, plain_rows
from .test_duplicate_copy import Stored
from .test_pdftext_cells import line
from .test_pdftext_columns import bilingual
from .test_pdftext_halves import FR, NL, PAGE


def rule(x, y, length=70.9):
    """The short line above the notes, as the Chamber draws it: a filled box of 0.3 pt."""
    return b"q 0 g %g %g %g 0.3 re f Q\n" % (x, 842 - y, length)


def note(x, y, number, *lines, size=8, mark=4.7):
    """A note whose raised number stands before its first line."""
    return [sized(x, y - 3, number, mark), *(sized(x + (4 * len(number) if i == 0 else 0), y + 9.6 * i, text, size) for i, text in enumerate(lines))]


def apart(x, y, number, *lines):
    """A note whose number stands in a column of its own."""
    return [sized(x, y - 3, number, 4.7), *(sized(x + 14, y + 9.6 * i, text, 8) for i, text in enumerate(lines))]


TEXT = bilingual([*NL, *NL], [*FR, *FR], top=100, **PAGE)
DUTCH, FRENCH = ("Wet van 26 april 2024 tot vaststelling van een kader", "voor de netwerken van de overheid."), ("Loi du 26 avril 2024 établissant un cadre pour", "les réseaux des autorités.")


def notes(*items, before=()):
    """The texts of the footnotes of a page; before: whole pages before it."""
    found = extract_blocks(pdf([*before, list(items)]))[1]
    page = max(b.page for b in found)
    return [b.text for b in found if b.page == page and b.role == FOOTNOTE]


class FootnoteTests(SimpleTestCase):
    def both(self, make, y=700):
        return [rule(48, y - 12), rule(306, y - 12), *make(48, y, "1", *DUTCH), *make(306, y, "1", *FRENCH)]

    def test_notes_of_both_languages(self):
        """56K0129002 p.11, 56K0326002 p.2."""
        self.assertEqual(notes(*TEXT, *self.both(note)), ["1 " + "\n".join(DUTCH), "1 " + "\n".join(FRENCH)])

    def test_numbers_in_a_column_of_their_own(self):
        """56K0129001 p.10, 56K1158001 p.10: the numbers are blocks, and so are the notes."""
        items = [x for n, y in enumerate((700, 724), 4) for x in (*apart(48, y, str(n), *DUTCH), *apart(306, y, str(n), *FRENCH))]
        found = notes(*TEXT, rule(48, 688), rule(306, 688), *items)
        self.assertIn("4", found)
        self.assertEqual(sorted(" ".join(found).split()), sorted(" ".join(["4", "5", *DUTCH, *FRENCH] * 2).split()))

    def test_only_the_role_differs_from_the_page_without_the_rule(self):
        page = [*TEXT, *note(48, 700, "1", *DUTCH), *note(306, 700, "1", *FRENCH)]
        plain, ruled = (extract_blocks(pdf([items]))[1] for items in (page, [*page, rule(48, 688), rule(306, 688)]))
        self.assertEqual({b.role for b in plain}, {"body"})
        self.assertEqual([(b.text, b.band, b.column, b.language, b.x0, b.top) for b in plain], [(b.text, b.band, b.column, b.language, b.x0, b.top) for b in ruled])

    def test_notes_in_the_type_of_the_text_above(self):
        """56K1754001 p.298: a quotation as small as the notes under it."""
        above = [sized(48, 600 + 12 * i, text, 8) for i, text in enumerate(NL)]
        self.assertEqual(len(notes(*above, rule(48, 688, 122), *note(48, 700, "19", *DUTCH))), 1)

    def test_signs_and_numbers_in_brackets(self):
        """56K1416001 p.35 and 56K1020001 p.9: the mark is no raised number, the type is smaller than the text."""
        for mark in ("*", "‡", "(4)"):
            with self.subTest(mark=mark):
                self.assertEqual(notes(*TEXT, rule(48, 688), sized(48, 700, f"{mark} {DUTCH[0]}", 8)), [f"{mark} {DUTCH[0]}"])
                self.assertEqual(notes(*TEXT, rule(48, 688), sized(48, 700, f"{mark} {DUTCH[0]}", 10)), [])

    def test_a_column_without_notes_keeps_its_text(self):
        """Notes in one language only: the text that runs to the foot of the other column is no note."""
        right = [(306, 700 + 12 * i, text) for i, text in enumerate(FR[:5])]
        self.assertEqual(notes(*TEXT, *right, rule(48, 688), *note(48, 700, "1", *DUTCH)), ["1 " + "\n".join(DUTCH)])


    def test_the_number_may_touch_the_word_or_stand_in_brackets(self):
        """56K1235001 p.217 ("1Artikel 6"), 56K0487001 p.173 ("[1] Avis"), 56K1921001 p.272 (a number of 5.5 in type of 6.8)."""
        tight = [sized(48, 697, "1", 4.7), sized(50.7, 700, "Artikel 6, lid 1, van de verordening", 8)]
        self.assertEqual(notes(*TEXT, rule(48, 688), *tight), ["1Artikel 6, lid 1, van de verordening"])
        brackets = [sized(48, 697, "[1]", 4.7), sized(56, 700, "Advies van 29 februari 2018", 8)]
        self.assertEqual(notes(*TEXT, rule(48, 688), *brackets), ["[1] Advies van 29 februari 2018"])
        self.assertEqual(len(notes(*TEXT, rule(48, 688), *note(48, 700, "9", *DUTCH, mark=6.5))), 1)
        self.assertEqual(notes(*TEXT, rule(48, 688), sized(48, 700, "3de lid van de wet van 2024", 8)), [])  # a number in the type of the text

    def test_notes_that_run_on_from_the_page_before(self):
        """56K0963005 p.60: the page opens its notes in the middle of note 3."""
        first = [*TEXT, rule(48, 688), *note(48, 700, "3", *DUTCH)]
        rest = [*TEXT, rule(48, 688), sized(48, 700, "en de stelsels voor de netwerken,", 8), *note(48, 712, "4", *DUTCH)]
        self.assertTrue(notes(*rest, before=[first])[0].startswith("en de stelsels"))
        self.assertEqual(notes(*rest), [])  # no page before
        self.assertEqual(notes(*rest, before=[first, TEXT]), [])  # a page without notes stands between
        self.assertTrue(notes(*rest, before=[first, rest])[0].startswith("en de stelsels"))  # over two pages

    def test_the_line_next_above_the_notes_is_theirs(self):
        """56K1754001 p.285: a phrase underlined at the edge of the column stands above the line of the notes."""
        first = [*TEXT, rule(48, 650, 50), rule(48, 688), *note(48, 700, "3", *DUTCH)]
        rest = [*TEXT, rule(48, 640, 60), rule(48, 688), sized(48, 700, "en de stelsels voor de netwerken,", 8)]
        self.assertEqual(notes(*rest, before=[first]), ["en de stelsels voor de netwerken,"])

    def test_a_number_above_its_note(self):
        """56K0866001 p.112: the number stands on a line of its own."""
        self.assertEqual(len(notes(*TEXT, rule(48, 688), sized(48, 700, "6", 5.8), sized(48, 709, "Art. 2, 3\\260 van de wet", 8))), 1)
        self.assertEqual(notes(*TEXT, rule(48, 688), sized(48, 700, "15", 4.3), sized(48, 740, "Net profit", 5.8)), [])  # a slide

    def test_what_stands_under_another_line_or_in_other_type_does_not_run_on(self):
        first = [*TEXT, rule(48, 688), *note(48, 700, "3", *DUTCH)]
        self.assertEqual(notes(*TEXT, rule(306, 688), sized(306, 700, "et les systèmes des réseaux,", 8), before=[first]), [])  # the other column
        for line_, size in ((rule(48, 688, 100), 8), (rule(48, 688), 10), (rule(48, 688), 6)):
            with self.subTest(size=size):
                self.assertEqual(notes(*TEXT, line_, sized(48, 700, "en de stelsels voor de netwerken,", size), before=[first]), [])


class NoFootnoteTests(SimpleTestCase):
    def test_the_list_of_documents_on_a_cover(self):
        """56K0326002 p.1: the same line, smaller type, no mark."""
        self.assertEqual(notes(*TEXT, rule(48, 688, 57), sized(60, 700, "Zie:", 9), sized(48, 716, "Doc 56 0326/ (2024/2025):", 7),
                               sized(48, 726, "001: Voorstel van resolutie.", 7)), [])

    def test_a_sign_is_measured_by_the_text_of_its_own_column(self):
        """Text in the same type above the line of this column, larger type in the other one; and larger type in the page's header alone."""
        small = [sized(48, 100 + 12 * i, text, 8) for i, text in enumerate([*NL, *NL][:12])]
        large = [sized(306, 100 + 14 * i, text, 10) for i, text in enumerate([*FR, *FR, *FR][:24])]
        self.assertEqual(notes(*small, *large, rule(48, 688), sized(48, 700, "* Doorhalen wat niet past.", 8)), [])
        self.assertEqual(notes(sized(48, 50, "ADVIES VAN DE RAAD", 12), rule(48, 688), sized(48, 700, "* Doorhalen wat niet past.", 8)), [])

    def test_the_date_of_a_cover(self):
        """56K0070001 p.1: "25 juillet 2024" under a short line, smaller than the title above it."""
        self.assertEqual(notes(sized(306, 400, "PROPOSITION DE LOI", 14), rule(306, 500, 62), sized(306, 520, "25 juillet 2024", 10)), [])

    def test_articles_lists_and_figures_under_a_line(self):
        for text in ("Art. 3", "1. De wet treedt in werking.", "1° de woorden worden vervangen", "2 400 000 euro", "* De wet treedt in werking."):
            with self.subTest(text=text):
                self.assertEqual(notes(*TEXT, rule(48, 688), (48, 700, text), (48, 712, "De rest van de bepaling blijft staan.")), [])

    def test_a_small_number_in_a_table_or_a_chart(self):
        """56K0716001 p.14: the figures of an axis are set smaller than the words beside them; its lines touch others."""
        number = note(60, 700, "120", *DUTCH)
        self.assertEqual(notes(*TEXT, *number), [])
        self.assertEqual(notes(*TEXT, rule(60, 688), line(60, 688, 740), *number), [])
        self.assertEqual(notes(*TEXT, rule(60, 688), rule(130.9, 688), *number), [])

    def test_a_long_line_and_one_that_begins_elsewhere(self):
        self.assertEqual(notes(*TEXT, rule(48, 688, 499), *note(48, 700, "1", *DUTCH)), [])
        self.assertEqual(notes(*TEXT, rule(20, 688), *note(48, 700, "1", *DUTCH)), [])
        self.assertEqual(notes(*TEXT, rule(48, 688, 12), *note(48, 700, "1", *DUTCH)), [])


class ReaderTests(Stored):
    """A note is text of the document: what read it as body before reads it still, except the versions that are compared (CNT-4)."""

    def setUp(self):
        text = [(48, 90, "Artikel 1"), (306, 90, "Article 1"), *TEXT]
        page = [*text, rule(48, 688), rule(306, 688), *note(48, 700, "1", *DUTCH), *note(306, 700, "1", *FRENCH)]
        self.text = self.store([[(60, 100, "Wetsontwerp")], [(60, 100, "Inhoud")], page])
        self.blocks = list(self.text.blocks.filter(role=FOOTNOTE))

    def test_stored_shown_and_marked(self):
        self.assertEqual([b.language for b in self.blocks], ["nl", "fr"])
        xml, _ = build_xml(self.text.document, self.text, {})
        self.assertEqual(xml.count(b'role="footnote"'), 2)
        html = render_html(xml, "/d/56K0007/doc/")
        self.assertIn(f'<p id="{self.blocks[0].anchor}" class="blk footnote" lang="nl">', html)
        self.assertIn('title="Dutch, footnote"', html)

    def test_found_cited_and_compared(self):
        self.assertIn(self.blocks[0].pk, block_hits(parse("netwerken"), Filters(), 10))
        self.assertEqual(self.client.get(f"/d/56K0007/doc/001/cite/?block={self.blocks[0].anchor}").status_code, 200)
        inside = list(self.text.blocks.filter(role__in=TEXT_ROLES, page=3).values_list("anchor", flat=True))
        stage = TextStage.objects.create(dossier=self.text.document.dossier, key="a", order=1, label="a", document=self.text.document,
                                         from_anchor=inside[0], to_anchor=self.blocks[-1].anchor)  # a version whose last block is a note
        self.assertIn(self.blocks[0].anchor, [block.anchor for block, _, _ in stage.located("nl")])
        self.assertNotIn(self.blocks[0].anchor, [anchor for anchor, _ in stage.paragraphs("nl")])
        self.assertEqual(stage.languages(), ["nl", "fr"])

    def test_a_reader_finds_a_note_and_opens_it(self):
        """From the search page to the paragraph on the page of its document, as for any other paragraph."""
        anchor = self.blocks[0].anchor
        rebuild_xml(self.text.document.dossier)
        index_text(self.text)  # the index of PostgreSQL leaves no note out; elsewhere there is none
        self.assertContains(self.client.get("/search/", {"q": "netwerken"}), f'/d/56K7/doc/001/#{anchor}')
        self.assertContains(self.client.get("/d/56K0007/doc/001/"), f'id="{anchor}"')

    def test_the_checks_know_the_same_roles(self):
        """crosscheck keeps a list of its own, so that a change here cannot quietly change what is checked."""
        self.assertEqual(outcome.TEXT_ROLES, TEXT_ROLES)
        self.assertEqual({role for role, _ in TextBlock._meta.get_field("role").choices}, {*TEXT_ROLES, "running", NOT_TEXT})

    def test_the_second_reading_checks_the_lines_of_notes(self):
        with mock.patch.object(outcome, "load_copy", return_value=self.raw):
            found = text_rules.verdict(self.text)
        self.assertEqual(found.verdict, AGREE, found)


class PrintedAmendmentTests(SimpleTestCase):
    """AMD-5: from the printed page to the amendment, a note is a footnote of its amendment and never an instruction, a proposed
    wording or a justification. One note to a column, as 56K0129002 p. 11 and 22, 56K0326002 p. 2, 56K1588004 p. 4 and
    56K0054002 p. 2; and several, as 56K0043002 p. 5, where the numbers are blocks of their own and some are not kept."""

    def page(self, number, make, justified):
        rows = [("Nr. %d van de heer Tester" % number, "N° %d de M. Tester" % number), ("Art. 3", "Art. 3"), ("Het eerste lid vervangen als volgt:", "Remplacer l’alinéa 1er par ce qui suit:"),
                (f"“De nieuwe tekst van het eerste lid{number};”", f"“Le texte nouveau de l’alinéa premier{number};”")]
        rows += [("VERANTWOORDING", "JUSTIFICATION"), ("Omdat het beter is voor de wet.", "Parce que c’est mieux pour la loi.")] if justified else []
        items = [cell for i, (nl, fr) in enumerate(rows) for cell in ((48, 200 + 30 * i, nl), (306, 200 + 30 * i, fr))]
        items.append((76, 200 + 30 * len(rows), "Jan Tester (N-VA)"))
        return [*items, rule(48, 688), rule(306, 688), *make(48, 700, str(number), *DUTCH), *make(306, 700, str(number), *FRENCH)]

    def test_from_the_page_to_the_amendment(self):
        for make in (note, apart):
            for justified in (False, True):
                with self.subTest(make=make.__name__, justified=justified):
                    blocks = extract_blocks(pdf([self.page(1, make, justified), self.page(2, make, justified)]))[1]
                    self.assertEqual(sum(b.role == FOOTNOTE for b in blocks), 4)
                    for n, b in enumerate(blocks):
                        b.anchor = f"p{b.page}-{n + 1}"
                    sheet = read_sheet(blocks)
                    self.assertEqual([(a.number, a.not_read) for a in sheet.amendments], [(1, ""), (2, "")])
                    for a in sheet.amendments:
                        for language, lines in (("nl", DUTCH), ("fr", FRENCH)):
                            self.assertEqual(" ".join(a.text(language, "footnote").split()), " ".join((str(a.number), *lines)))
                            other = " ".join(p.text for p in a.parts if p.language == language and p.role != "footnote")
                            self.assertNotIn(lines[1], other)
                            self.assertNotIn(lines[0], other)
                        self.assertEqual(a.text("nl", "proposed"), f"“De nieuwe tekst van het eerste lid{a.number};”")

    def test_several_notes_with_their_numbers_apart(self):
        blocks = extract_blocks(pdf([[*self.page(1, apart, True), *apart(48, 724, "2", *DUTCH), *apart(306, 724, "2", *FRENCH)]]))[1]
        for n, b in enumerate(blocks):
            b.anchor = f"p{b.page}-{n + 1}"
        stored = {b.anchor: b.text for b in blocks if b.role == FOOTNOTE}
        self.assertTrue([text for text in stored.values() if text.isdecimal()])
        a, = read_sheet(blocks).amendments
        self.assertEqual({p.role for p in a.parts if p.anchor in stored}, {"footnote"})
        for language, lines in (("nl", DUTCH), ("fr", FRENCH)):
            self.assertEqual([a.text(language, "footnote").count(text) for text in lines], [2, 2])
            self.assertNotIn(lines[0], " ".join(p.text for p in a.parts if p.role != "footnote"))


class AmendmentReaderTests(SimpleTestCase):
    """The reader of amendment sheets takes a block of either role as text, in each of its steps."""

    def sheet(self):
        """Two amendments: notes beside their numbers, a letter that stands apart, a table of three columns, a passage across both columns."""
        sheet = plain()
        sheet.band_of(("b)", (60.0, 70.0)), ("wordt het tweede lid opgeheven;", (85.0, 232.0)), ("b) l’alinéa 2 est abrogé;", RIGHT))
        sheet.single("Jan Tester (N-VA)")
        sheet.band_of(("1", (48.0, 51.0)), ("Wet van 29 februari 2024.", (62.0, 289.0)), ("1", (306.0, 309.0)), ("Loi du 29 février 2024.", (320.0, 547.0)))
        sheet.rows(*plain_rows(2)).band_of(("2026", (80.0, 150.0)), ("2027", (230.0, 300.0)), ("2028", (400.0, 470.0)))
        return sheet.single("Jan Tester (N-VA)").rows(*plain_rows(3)).single("Jan Tester (N-VA) " * 4, (48.0, 547.0)).blocks

    def test_a_note_is_read_as_before(self):
        before = read_sheet(self.sheet())
        self.assertEqual(before.amendments[0].text("fr", "footnote"), "1 Loi du 29 février 2024.")
        blocks = self.sheet()
        for b in blocks:
            if b.text in ("1", "Wet van 29 februari 2024.", "Loi du 29 février 2024."):
                b.role = FOOTNOTE
        self.assertEqual(read_sheet(blocks), before)

    def test_no_step_reads_one_role_only(self):
        """The reader's own tests, with every paragraph of their sheets a footnote: each step that asks for text asks for both roles."""
        def noted(blocks):
            for b in blocks:
                b.role = FOOTNOTE if b.role == "body" else b.role
            return read_sheet(blocks)
        result = unittest.TestResult()
        for module in (test_amendment_reader, test_amendments_annexes, test_amendments_headings, test_amendments_signatures, test_amendments_targets):
            with mock.patch.object(test_amendment_reader, "read_sheet", noted), mock.patch.object(module, "read_sheet", noted, create=True):
                unittest.defaultTestLoader.loadTestsFromModule(module).run(result)
        self.assertGreater(result.testsRun, 100)
        self.assertEqual([test.id() for test, _ in result.failures + result.errors], [])
