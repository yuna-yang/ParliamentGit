"""Marks that end a text and must not be missed or taken for one without a sign (fix item BND-8). The comments name the documents
each case stands for; the altered forms do not occur in legislature 56."""
from types import SimpleNamespace

from django.test import SimpleTestCase

from crosscheck import bounds
from crosscheck.bounds import NoAnswer
from crosscheck.models import AGREE
from crosscheck.rules import bounds as rules
from legislation import stagefinder
from legislation.models import TextStage
from legislation.stagefinder import NotFound, find_in_main
from sources.models import Document

from .test_bounds_amended import REWORDED
from .test_bounds_annexes import MAIN, RowCase, table
from .test_bounds_edges import CLOSING, COVER, TITLE, article, articles
from .test_stagefinder import blocks, span


def pair(page, n, mark=". "):
    return [(page, "nl", f"{n}{mark}vraagt maatregel {n};"), (page, "fr", f"{n}{mark}demande la mesure {n};")]


class SectionTests(SimpleTestCase):
    def test_the_heading_of_a_section(self):
        for text, number in (("II. — ALGEMENE BESPREKING", "II"), ("II. - Algemene bespreking", "II"), ("II. – de Staten die iets doen", None), ("II. — Verzoekt de regering:", None),
                             ("II. — Zij vraagt iets; en meer", None), ("II. — Zij vraagt iets.", None), ("II. — Gelet op het verslag,", None), ("II ALGEMENE BESPREKING", None)):
            with self.subTest(text):
                found = stagefinder.REPORT_SECTION.match(text)
                self.assertEqual(found and found.group(1), number)

    HEAD = [(1, "nl", "VERSLAG"), (3, "nl", "I. — PROCEDURE"), (3, "nl", "Basistekst voor de bespreking"), (3, "nl", "De Kamer van volksvertegenwoordigers,"), (3, "fr", "La Chambre des représentants,")]
    BODY = [row for letter in "ABC" for row in ((3, "nl", f"{letter}. gelet op {letter};"), (3, "fr", f"{letter}. vu {letter};"))] + pair(3, 1) + pair(3, 2) + pair(4, 3)
    NEXT = [(4, "nl", "II. — ALGEMENE BESPREKING"), (4, "fr", "II. — DISCUSSION GÉNÉRALE"), (4, "nl", "1. Een lid spreekt."), (5, "nl", "III. — STEMMINGEN")]

    def finder(self, *rows):
        bl = blocks(*rows)
        return span(find_in_main(bl, "VERSLAG - KAMER"), bl)

    def check(self, *rows):
        found = bounds.by_requests(blocks(*rows))
        return [text for _, _, text in rows[found.start:found.end + 1]]

    def test_both_ways_read_the_base_text(self):
        text = [text for _, _, text in self.BODY]
        self.assertEqual(self.finder(*self.HEAD, *self.BODY, *self.NEXT), text)
        self.assertEqual(self.check(*self.HEAD, *self.BODY, *self.NEXT), text)

    def test_a_heading_inside_the_text_is_refused(self):
        inner = [*self.BODY[:8], (3, "nl", "II. — VERZOEKEN AAN DE REGERING"), *self.BODY[8:]]
        run_on = [*self.BODY[:-1], (4, "fr", self.BODY[-1][2] + "\nII. — DISCUSSION GÉNÉRALE")]
        small = [*self.BODY[:-1], (4, "fr", self.BODY[-1][2] + "\nII. — Discussion générale")]
        for name, rows in (("requests go on", [*inner, *self.NEXT]), ("heading in the last paragraph", [*run_on, self.NEXT[0], *self.NEXT[2:]]), ("in small letters", [*small, self.NEXT[0], *self.NEXT[2:]])):
            with self.subTest(name):
                with self.assertRaisesMessage(NotFound, "does not stand where the text ends"):
                    self.finder(*self.HEAD, *rows)
                with self.assertRaises(NoAnswer):
                    self.check(*self.HEAD, *rows)

    def test_what_stands_between_the_last_request_and_the_section(self):
        words = [(4, "nl", "De voorzitter licht de tekst toe.")]
        text = [text for _, _, text in self.BODY]
        self.assertEqual(self.check(*self.HEAD, *self.BODY, *words, *self.NEXT), text)  # and the finder takes it: the methods disagree
        listed = [(4, "nl", "— een eerste punt;"), (4, "fr", "— un premier point;"), (4, "nl", "en wat daarbij hoort.")]
        self.assertEqual(self.check(*self.HEAD, *self.BODY, *listed, *self.NEXT), text + [t for _, _, t in listed])
        # A dash, or a next number, behind the full stop of the last request belongs to no list.
        closed = [*self.BODY[:-2], (4, "nl", "3. vraagt maatregel 3."), (4, "fr", "3. demande la mesure 3.")]
        for behind in ("— De voorzitter licht de tekst toe.", "4. Een lid vraagt het woord."):
            self.assertEqual(self.check(*self.HEAD, *closed, (4, "nl", behind), *self.NEXT), [t for _, _, t in closed])
        # A page number or a note in between says nothing about the full stop above it, and a closing quotation mark does not hide it.
        quoted = [*self.BODY[:-2], (4, "nl", "3. vraagt “maatregel 3.”"), (4, "fr", "3. demande « la mesure 3. »")]
        for name, ends, between in (("page number", closed, [(4, "und", "12")]), ("note", closed, [(4, "nl", "1 Zie https://example.org/een-lang-adres en verder")]), ("quotation", quoted, []),
                                    ("the added paragraph ends as in a list", closed, [])):
            with self.subTest(name):
                added = "4. Een lid vraagt het woord" + (";" if "list" in name else ".")
                self.assertEqual(self.check(*self.HEAD, *ends, *between, (4, "nl", added), *self.NEXT), [t for _, _, t in ends])
        # A numbered point behind the next section says nothing about the list of requests either.
        self.assertEqual(self.check(*self.HEAD, *closed, (4, "nl", "4. Een lid vraagt het woord."), *self.NEXT, (5, "nl", "9. het punt van een lid;")), [t for _, _, t in closed])
        # A request in the middle of the list that ends in "etc." does not close it, when one behind it still ends as in a list.
        listed = [(3, "nl", "A. overwegende;"), (3, "fr", "A. considérant;")]
        for letter in "BC":
            listed += [(3, "nl", f"{letter}. overwegende dat;"), (3, "fr", f"{letter}. considérant que;")]
        for n, mark in ((1, ";"), (2, ", etc."), (3, ";"), (4, ";"), (5, ".")):
            listed += [(4, "nl", f"{n}. vraagt maatregel {n}{mark}"), (4, "fr", f"{n}. demande la mesure {n}{mark}")]
        self.assertEqual(self.check(*self.HEAD, *listed, *self.NEXT), [t for _, _, t in listed])
        # Requests that each end with a full stop are no such list: all of them are read.
        stops = [(p, lang, text.replace(";", ".")) for p, lang, text in self.BODY]
        self.assertEqual(self.check(*self.HEAD, *stops, *self.NEXT), [t for _, _, t in stops])
        # The same when the last request ends in a list of its own (56K1315001).
        inner = [*self.BODY, (4, "nl", "3.1. eerst dit;"), (4, "fr", "3.1. d'abord ceci;"), (4, "nl", "3.2. dan dat."), (4, "fr", "3.2. puis cela.")]
        self.assertEqual(self.check(*self.HEAD, *inner, (4, "nl", "4. Een lid vraagt het woord."), (4, "fr", "4. Un membre demande la parole."), *self.NEXT), [t for _, _, t in inner])
        for count, read in ((bounds.SECTION_WITHIN - 2, True), (bounds.SECTION_WITHIN + 1, False)):
            rows = [*self.HEAD, *self.BODY, *words * count, *self.NEXT]
            if read:
                self.assertEqual(self.check(*rows), text)
            else:
                with self.assertRaises(NoAnswer):
                    self.check(*rows)

    def test_sections_the_numbers_do_not_say(self):
        with self.assertRaisesMessage(NotFound, "no numbered section"):  # only in the list of contents on the cover
            self.finder(self.HEAD[0], (1, "nl", "I. — PROCEDURE"), *self.HEAD[2:], *self.BODY, *self.NEXT)
        last = stagefinder.ROMAN[-1]
        with self.assertRaisesMessage(NotFound, "is not the next one"):
            self.finder(self.HEAD[0], (3, "nl", f"{last}. — PROCEDURE"), *self.HEAD[2:], *self.BODY, *self.NEXT)

    def test_the_run_is_that_of_a_resolution(self):  # 56K1029001, 56K1202001 and 56K1380001 print "A." and "1." elsewhere
        for name, rows in (("two letters", [*self.BODY[:4], *self.BODY[6:]]), ("letters out of order", [*self.BODY[:2], (3, "nl", "D. en D;"), (3, "nl", "F. en F;"), *self.BODY[6:]])):
            with self.subTest(name), self.assertRaises(NoAnswer):
                self.check(*self.HEAD, *rows, *self.NEXT)
        cover = [(1, "nl", "A. Inhoud"), (1, "nl", "B. Inhoud")]  # a list on the cover opens nothing
        self.assertEqual(self.check(*cover, *self.HEAD, *self.BODY, *self.NEXT), [t for _, _, t in self.BODY])

    def test_sub_requests_and_the_points_of_a_recital(self):
        points = [(3, "und", f"{n}. {n} x {n};") for n in range(1, 6)]  # more than there are requests
        rows = [*self.BODY[:2], *points, *self.BODY[2:], (4, "nl", "3.1. eerst dit;"), (4, "fr", "3.1. d'abord ceci;")]
        self.assertEqual(self.check(*self.HEAD, *rows, *self.NEXT), [t for _, _, t in rows])
        # A point in the other language's recital must not count for this one: each language is read alone.
        french = [*self.BODY, (4, "fr", "4. demande encore ceci;")]
        self.assertEqual(self.check(*self.HEAD, *french, *self.NEXT)[-1], "4. demande encore ceci;")
        # A line that opens with a number and ends as a sentence does is a paragraph of the text.
        sentence = [*self.BODY[:-4], (4, "nl", "II. — zoals de Raad vraagt;"), *self.BODY[-4:]]
        self.assertEqual(self.check(*self.HEAD, *sentence, *self.NEXT), [t for _, _, t in sentence])


class SignatureTests(SimpleTestCase):
    KIND = "VOORSTEL REGLEMENT - KAMER"
    HEADING = [(1, "nl", "VOORSTEL"), (3, "nl", "VOORSTEL"), (3, "fr", "PROPOSITION")]
    LAW = [(3, "nl", "Artikel 1"), (3, "fr", "Article 1er"), (3, "nl", "Het eerste."), (3, "fr", "Le premier."), (3, "nl", "Art. 2"), (3, "fr", "Art. 2"), (3, "nl", "Het tweede."), (3, "fr", "Le deuxième.")]
    MORE = [(5, "nl", "Art. 3"), (5, "fr", "Art. 3"), (5, "nl", "Het derde."), (5, "fr", "Le troisième.")]
    DATES = [(4, "nl", "8 juni 2026"), (4, "fr", "8 juin 2026")]
    SIGNED = [*DATES, (5, "und", "Ann Example (PS)")]

    def found(self, *rows, kind=KIND, heading=None):
        bl = blocks(*(heading or self.HEADING), *rows)
        return span(find_in_main(bl, kind), bl)

    def test_headings_and_lone_words_under_two_dates_are_no_names(self):
        text = [t for _, _, t in self.LAW]
        for under in ("HOOFDSTUK II", "CHAPITRE IV", "Afdeling I", "Section V", "Koninklijk Besluit", "Overgangsbepaling", "Ann Example\nDit is een zin van de tekst, die doorgaat."):
            with self.subTest(under):
                self.assertIn("Het derde.", self.found(*self.LAW, *self.DATES, (4, "nl", under), (5, "nl", "Het derde.")))
        # Names that stand in the middle of a page close nothing, whatever follows: the last article goes on, or quotes another.
        for after in ("Het tweede gaat verder.", "Art. 45. De Koning bepaalt iets."):
            self.assertEqual(self.found(*self.LAW, *self.DATES, (4, "nl", "Ann Example"), (4, "nl", after))[-1], after)
        self.assertEqual(self.found(*self.LAW, *self.DATES, (4, "nl", "Ann Example"), (4, "nl", "Bea Sample"), (4, "und", "12"), (5, "nl", "Een tabel.")), text)
        # What looks like a name, with the articles going on behind it.
        self.assertEqual(self.found(*self.LAW, *self.DATES, (4, "nl", "Extinction Contrat"), *self.MORE, *self.SIGNED)[-1], "Le troisième.")
        self.assertEqual(self.found(*self.LAW, *self.DATES, (4, "nl", "Ann Example"), *self.MORE[2:]), text)
        self.assertEqual(self.found(*self.LAW, (4, "nl", "8 juni\n2026"), (4, "fr", "8 juin\n2026"), (4, "nl", "Ann Example"), *self.MORE[2:]), text)  # a date over two lines

    def test_an_annex_inside_the_text(self):  # 56K0119001 prints one before its signatures
        for heading in ("BIJLAGE 1", "ANNEXE", "TABEL 1"):
            with self.subTest(heading):
                annex = [(5, "nl", heading), (5, "nl", "De bedragen staan hier.")]
                self.assertEqual(self.found(*self.LAW, *annex, *self.MORE, *self.SIGNED)[-1], "Le troisième.")
                self.assertEqual(self.found(*self.LAW, *annex, *self.MORE)[-1], "Le troisième.")  # without signatures too
        # An article put into another act stands last before the annex: the bill's own numbering still goes on.
        quoted = [(4, "nl", "“Art. 45. De Koning bepaalt iets.”"), (4, "nl", "Art. 45"), (4, "nl", "Nieuwe woorden.")]
        self.assertEqual(self.found(*self.LAW, *quoted, *annex, *self.MORE, *self.SIGNED[:0])[-1], "Le troisième.")
        # Without signatures and with nothing that goes on, an annex that opens a page ends the text; one in the middle of a page does not.
        behind = [(5, "nl", "BIJLAGE"), (5, "nl", "De bedragen staan hier in het lang.")]
        self.assertEqual(self.found(*self.LAW, *behind)[-1], "Le deuxième.")
        self.assertEqual(self.found(*self.LAW, (5, "nl", "Een slotzin."), *behind)[-1], behind[-1][2])
        # Signatures behind it: the annex belongs to the text, unless a text of its own opens there.
        self.assertEqual(self.found(*self.LAW, *behind, *self.SIGNED)[-1], behind[-1][2])
        self.assertEqual(self.found(*self.LAW, behind[0], *self.LAW[:4], *self.SIGNED)[-1], "Le deuxième.")

    def test_an_annex_inside_a_resolution(self):
        kind, heading = "VOORSTEL VAN RESOLUTIE - KAMER", [(1, "nl", "VOORSTEL VAN RESOLUTIE"), (3, "nl", "VOORSTEL VAN RESOLUTIE"), (3, "nl", "De Kamer van volksvertegenwoordigers,")]
        letters = [(3, "nl", "A. gelet op A;"), (3, "nl", "B. gelet op B;")]
        annex = [(5, "nl", "BIJLAGE 1"), (5, "nl", "De bedragen staan hier.")]
        for name, before, after in (("requests", [*letters, *pair(3, 1), *pair(3, 2)], pair(5, 3)), ("recitals", letters, [(5, "nl", "C. gelet op C;"), *pair(5, 1)]),
                                    ("an article of the Constitution", [(3, "nl", "Artikel 7 van de Grondwet, zo leest de Kamer, blijft."), *letters, *pair(3, 1), *pair(3, 2)], pair(5, 3)), ("letters behind Z", [(3, "nl", "Z. gelet op Z;")], [(5, "nl", "AA. gelet op AA;")]), ("the other language", [*letters, *pair(3, 1), *pair(3, 2)[:1]], pair(5, 2)[1:])):
            with self.subTest(name):
                self.assertEqual(self.found(*before, *annex, *after, kind=kind, heading=heading)[-1], after[-1][2])
        self.assertEqual(self.found(*letters, *pair(3, 1), *annex, (5, "nl", "1. Een eigen punt."), kind=kind, heading=heading)[-1], pair(3, 1)[-1][2])

    def test_an_explanatory_text_under_the_first_heading(self):  # the proposal comes under the second one
        rows = [(3, "nl", "Dit voorstel vervangt artikel 1."), (4, "nl", "VOORSTEL"), (4, "fr", "PROPOSITION"), *[(4, lang, text) for _, lang, text in self.LAW]]
        self.assertEqual(self.found(*rows, *self.SIGNED), [t for _, _, t in self.LAW])


class SecondTextTests(SimpleTestCase):
    FIRST = [*COVER, *TITLE, *articles(5), (6, "nl", "8 juni 2026"), (6, "fr", "8 juin 2026"), (6, "und", "Ann Example (PS)")]
    LATER = [*articles(8), (9, "nl", "8 juni 2026"), (9, "fr", "8 juin 2026"), (9, "und", "Ann Example (PS)")]

    def first(self, *between, rows=None):
        first = self.FIRST if rows is None else rows
        return bounds.by_article_run(blocks(*first, *between, *self.LATER)).end < len(first)

    def test_what_opens_another_text(self):
        self.assertTrue(self.first((8, "nl", "VOORSTEL")))
        self.assertTrue(self.first((8, "nl", "BIJLAGE"), (8, "nl", "VOORSTEL")))
        self.assertTrue(self.first((8, "nl", "BIJLAGE"), (8, "nl", "Het huidige reglement"), (8, "nl", "WETSVOORSTEL")))
        self.assertFalse(self.first((8, "nl", "Een zin van de toelichting."), (8, "nl", "VOORSTEL")))  # not at the top of a page

    def test_a_first_text_has_its_heading_right_above(self):
        prose = [(5, "nl", f"Zin {n} van de toelichting die een wet aanhaalt.") for n in range(bounds.TITLE_WITHIN + 1)]
        self.assertFalse(self.first((8, "nl", "VOORSTEL"), rows=[*COVER, *TITLE, *prose, *self.FIRST[5:]]))


class TableMarkTests(SimpleTestCase):
    TEXT = [*COVER, *articles(5)]

    def tables(self, headings, rows, *extra):
        behind = [*[(7, "nl", heading) for heading in headings], *[(7, "und", f"post {n} 100 200 300") for n in range(rows)], *extra]
        return bounds.annex_marks(blocks(*self.TEXT, *behind), None).get("figures") == len(self.TEXT)

    def test_the_heading_of_a_table_near_the_top_of_the_page(self):
        self.assertTrue(self.tables(["EERSTE DEEL", "PREMIÈRE PARTIE", "TABEL 1"], 40))
        self.assertFalse(self.tables(["Een", "Twee", "Drie", "Vier", "TABEL 1"], 40))

    def test_an_article_number_among_the_figures(self):
        self.assertTrue(self.tables(["Overzicht"], 300))
        self.assertFalse(self.tables(["Overzicht"], 300, (8, "nl", "Art. 9"), (8, "nl", "Dit artikel gaat verder.")))


class RestsTests(RowCase):
    TEXT = [*COVER, *articles(5)]
    LAST = len(TEXT) - 1

    def test_the_recitals_are_read_only_in_a_report_that_is_the_main_document(self):
        for main, name in ((True, rules.REQUESTS), (False, "run of numbered articles")):
            self.assertEqual(self.verdict(self.TEXT, stage=(3, self.LAST), main=main, label="VERSLAG - KAMER").methods[1]["name"], name)

    def test_a_report_confirms_the_text_adopted_from_it(self):  # 56K1315001 and 56K1315002
        report = [*COVER, *articles(5), (6, "nl", "II. — ALGEMENE BESPREKING"), (6, "nl", "Een lid vraagt het woord en spreekt.")]
        row = self.verdict(self.TEXT, ("001", report), stage=(3, self.LAST), ends={"001": (3, self.LAST)})
        self.assertEqual((row.verdict, row.detail["ends_like"], row.detail.get("last_paragraph_rests_on")), (AGREE, "001", None), row.summary)

    def test_the_document_that_confirms_is_the_one_with_another_mark(self):
        row = self.verdict(self.TEXT, ("002", self.TEXT), ("001", MAIN), stage=(3, self.LAST), ends={"002": (3, self.LAST), "001": (5, 16)})
        self.assertEqual((row.detail["ends_like"], row.detail.get("last_paragraph_rests_on")), ("001", None), row.summary)

    def test_a_version_that_only_points_or_is_out_of_date_confirms_nothing(self):
        for version in (SimpleNamespace(same_as_id=None, from_anchor="p99-1", to_anchor="p99-2"), TextStage(from_anchor="", to_anchor="", same_as=TextStage(pk=9, document=Document(number="003")))):
            row = self.verdict(self.TEXT, ("001", MAIN), stage=(3, self.LAST), stages={1: version})
            self.assertEqual(row.detail["last_paragraph_rests_on"], "end-of-document")

    def test_an_annex_told_by_what_the_bill_prints_behind_it(self):  # a mark besides the heading
        rows = [*self.TEXT, (7, "nl", "BIJLAGE"), *table(7, 1)]
        self.assertEqual(self.verdict(rows, stage=(3, self.LAST)).detail.get("last_paragraph_rests_on"), "annex-heading")
        row = self.verdict(rows, stage=(3, self.LAST), bill=bounds.Bill(blocks(*MAIN)))
        self.assertEqual((row.verdict, row.detail.get("last_paragraph_rests_on")), (AGREE, None), row.summary)

    def test_a_closing_line_needs_no_other_document(self):
        row = self.verdict(MAIN, ("004", self.TEXT), stage=(5, 16), main=True, ends={"004": (3, self.LAST)})
        self.assertEqual((row.verdict, row.detail.get("ends_like"), row.detail.get("last_paragraph_rests_on")), (AGREE, None, None), row.summary)

    def test_a_closing_line_behind_shared_words_without_articles(self):
        prose = [(3, language, f"{n}. " + " ".join(f"{word}{n}x{k}" for k in range(14)) + ".") for n in range(1, 8) for language, word in (("nl", "woord"), ("fr", "mot"))]
        rows = [*COVER, *prose, (4, "nl", "18 mei 2026"), (4, "fr", "18 mai 2026"), (4, "nl", "Ann Example (PS)")]
        row = self.verdict(rows, ("003", [*COVER, *prose]), stage=(3, 16))
        self.assertEqual((row.verdict, row.detail.get("last_paragraph_rests_on")), (AGREE, None), row.summary)
        # Words that are not shared there confirm nothing.
        other = [*COVER, *prose[:-2], (3, "nl", "8. een ander slot, geheel herschreven door de commissie."), (3, "fr", "8. une autre fin, entièrement réécrite par la commission.")]
        row = self.verdict([*COVER, *articles(5), *CLOSING[:2]], ("003", [*COVER, *articles(5, (100, 200)), *other[-2:]]), stage=(3, self.LAST), main=True)
        self.assertEqual(row.detail.get("unconfirmed_blocks", [0, 0])[0], 0, row.summary)

    def test_an_edge_the_shared_words_leave_open_is_no_mark(self):
        # The last article was amended: the run of articles alone stops at the end, or before the annex, and there are no two methods to count as one.
        text = [*COVER, *articles(5, (100, 200)), *article(5, 3, 1)[:2], *REWORDED]
        for behind, key in (([], "end-of-document"), ([(7, "nl", "BIJLAGE"), *article(7, 1, 90)], "annex-heading")):
            with self.subTest(key):
                row = self.verdict([*text, *behind], ("003", [*COVER, *articles(3)]), stage=(3, len(text) - 1))
                self.assertTrue(row.detail["unconfirmed_blocks"][1], row.summary)
                self.assertEqual((row.detail["last_paragraph_rests_on"], "annex_counts_once" in row.detail), (key, False), row.summary)

    def test_what_is_printed_behind_a_paragraph(self):
        last, line = (3, "nl", "Het laatste lid van de tekst."), [(4, "nl", "18 mei 2026"), (4, "fr", "18 mai 2026")]
        for behind, mark in (([], "end"), (line, "line"), ([(3, "fr", "Le dernier alinéa du texte."), (3, "und", "12"), *line], "line"), ([(3, "nl", "Er volgt nog een lid."), *line], "")):
            with self.subTest(len(behind)):
                self.assertEqual(bounds.closes(blocks((3, "nl", "Een lid."), last, *behind), 1), mark)

    def test_the_last_article_under_a_heading_of_no_language(self):
        rows = [*COVER, *TITLE, *articles(5), (5, "und", "Art. 4"), (5, "fr", "Dernière phrase du texte français, sans pareille en néerlandais."), *CLOSING]
        row = self.verdict(rows, stage=(5, len(rows) - 5), main=True)
        self.assertEqual((row.verdict, list(row.detail["ends_by_language"])), (AGREE, ["fr"]), row.summary)

    def test_a_text_in_one_language_has_no_other_to_compare(self):
        rows = [row for row in [*COVER, *TITLE, *articles(5), *CLOSING] if row[1] == "nl"]
        row = self.verdict(rows, stage=(3, len(rows) - 3), main=True)
        self.assertEqual((row.verdict, "one_language" in row.detail), (AGREE, False), row.summary)


class MisprintTests(SimpleTestCase):
    def test_a_misprinted_year_closes_the_articles(self):  # 56K1620001 prints "Gegeven te Brussel, 22 juni 206."
        for lines in (("Gegeven te Brussel, 22 juni 206.", "Donné à Bruxelles, le 22 juin 206."), ("22 juni 206", "22 juin 206"), ("Gegeven te Brussel 22 juni 206", "Donné à Bruxelles 22 juin 206"), ("Brussel, 22 juni 206.", "Bruxelles, le 22 juin 206.")):
            with self.subTest(lines[0]):
                rows = [*COVER, *TITLE, *articles(5), (6, "nl", lines[0]), (6, "fr", lines[1]), (6, "nl", "FILIP")]
                self.assertEqual(bounds.by_article_run(blocks(*rows)).end, len(rows) - 4)

    def test_a_heading_in_the_wrong_language_is_no_jump(self):
        wrong = [(5, "nl", "Art. 4"), (5, "nl", "Zin."), (5, "nl", "Art. 5"), (5, "nl", "Zin."), (5, "fr", "Art. 3"), (5, "fr", "Zin van artikel 3.")]
        self.assertIsNone(bounds._jump(blocks(*COVER, *[r for r in articles(5, (1, 2)) if r[1] == "nl"], *wrong)))
        self.assertEqual(bounds._jump(blocks(*COVER, *[r for r in articles(5, (1, 2)) if r[1] == "nl"], *wrong[:4])), (2, 4))
