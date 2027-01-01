"""CNT-4 (diff-0.6, second-count-0.3): notes at the foot of a page are no paragraphs, the number that calls a note is no
wording, and a paragraph cut by a page is one. Every case is asked of both ways."""
from types import SimpleNamespace
from unittest import mock

from django.core.management import call_command
from django.test import SimpleTestCase

from crosscheck import counts
from crosscheck.models import AGREE, DISAGREE, CrossCheck
from crosscheck.rules import counts as rules
from legislation import diffing, matching
from legislation.models import ChangeSummary, TextBlock, TextStage
from legislation.notecalls import calls_of, raise_calls, without_calls

from .test_crosscheck import Base


def block(anchor, text, role="body", language="nl"):
    return SimpleNamespace(anchor=anchor, page=int(anchor[1:].split("-")[0]), role=role, language=language, text=text)


def first_way(blocks):
    """The paragraphs of these blocks without notes and calls, as the comparison cuts them."""
    calls = calls_of(blocks)
    own = [(b.anchor, *[raise_calls(b.text, calls.get(b.anchor, set()))] * 2) for b in blocks if b.role == "body"]
    return [without_calls(p[1]) for p in diffing.normalise_paragraphs(own)]


def second_way(blocks):
    own = [(b.anchor, b.page, b.role, b.text) for b in blocks]
    return counts.paragraphs(counts.without_notes(own, [(b.anchor, b.page, b.role, b.language, b.text) for b in blocks]))


class CallTests(SimpleTestCase):
    def both(self, *blocks):
        found = first_way(list(blocks))
        self.assertEqual(found, second_way(list(blocks)))
        return found

    def test_a_number_that_a_note_on_the_page_has_is_a_call(self):
        for text, number, plain in (
                ("Stelt vast dat Enabel8 actief is.", "8", "Stelt vast dat Enabel actief is."), ("waarin zij dit lanceerden;5", "5", "waarin zij dit lanceerden;"),
                ("hoogrisicogebieden (2016)2;", "2", "hoogrisicogebieden (2016);"), ("for the first year”10;", "10", "for the first year”;"),
                ("inzake UAV’s5 in het land.", "5", "inzake UAV’s in het land."), ("de wet van 26 april 20244 en", "4", "de wet van 26 april 2024 en"),
                ("bedreigingen (UAS3/drones).", "3", "bedreigingen (UAS/drones)."), ("Zij beslist binnen de maand.7", "7", "Zij beslist binnen de maand.")):
            with self.subTest(text=text):
                self.assertEqual(self.both(block("p3-1", text), block("p3-2", number, "footnote", "und"), block("p3-3", "Een noot.", "footnote")), [plain])
                self.assertEqual(self.both(block("p3-1", text), block("p3-2", f"{number} Een noot.", "footnote")), [plain])
                self.assertEqual(self.both(block("p3-1", text), block("p4-2", f"{number} Een noot.", "footnote")), [text])  # on another page
                self.assertEqual(self.both(block("p3-1", text), block("p3-2", "19 Een noot.", "footnote")), [text])

    def test_a_number_of_the_text_stays(self):
        note = block("p3-9", "2 Een noot.", "footnote")
        for text in ("een oppervlakte van 30 km2 of 5 m2.", "de uitstoot van CO2.", "zie Art.2 en art. 2.", "de norm A2.", "het is 1.2 en 3,2.", "punt 12 en 2024.", "Regel2.1 geldt.",
                     "met twee2% meer.", "de code X92.", "artikel (2) en “2."):
            with self.subTest(text=text):
                self.assertEqual(self.both(block("p3-1", text), note), [text])

    def test_two_places_on_a_page_leave_both(self):
        note = block("p3-9", "2 Een noot.", "footnote")
        self.assertEqual(self.both(block("p3-1", "De NIS2 richtlijn."), block("p3-2", "Het plan2 loopt."), note), ["De NIS2 richtlijn.", "Het plan2 loopt."])
        self.assertEqual(self.both(block("p3-1", "Het plan2 loopt."), block("p3-2", "Le plan2 court.", language="fr"), note), ["Het plan loopt.", "Le plan court."])

    def test_the_call_is_shown_and_not_compared(self):
        left, right = raise_calls("dat Enabel8 actief is;9 en", {"8", "9"}), raise_calls("dat Enabel actief is;1 en", {"1"})
        self.assertEqual(left, "dat Enabel\u2060⁸ actief is;\u2060⁹ en")
        row = diffing.compare([("p1-1", left)], [("p2-1", right)]).rows[0]
        self.assertEqual((row.kind, row.right_text), ("equal", right))
        row = diffing.compare([("p1-1", left)], [("p2-1", right.replace("actief", "nooit"))]).rows[0]
        self.assertEqual([(s.op, s.text.strip()) for s in row.segments if s.op != "equal"], [("delete", "actief"), ("insert", "nooit")])
        self.assertEqual("".join(s.text for s in row.segments if s.op != "delete"), right.replace("actief", "nooit"))
        self.assertEqual((matching.squeeze(left), matching.squeeze(right)), ("datenabelactiefisen",) * 2)
        self.assertNotEqual(diffing.form("30 m²"), diffing.form("30 m"))  # a raised figure of the text is none

    def test_a_call_behind_a_heading_leaves_it_a_heading(self):
        note = block("p3-9", "8 Een noot.", "footnote")
        for heading, under, one in (("HOOFDSTUK II8", "Definities", "HOOFDSTUK II\nDefinities"), ("Bijlage bij de wet8", "De tekst.", None)):
            with self.subTest(heading=heading):
                found = first_way([block("p3-1", heading), block("p3-2", under), note])
                self.assertEqual(found, [one] if one else [heading[:-1], under])
                own = [block("p3-1", heading), block("p3-2", under), note]
                self.assertEqual([counts.same(t) for t in second_way(own)], [counts.same(t) for t in found])
        call = "\u2060⁸"
        for text in ("Art. 3" + call, "Art. 4 (nieuw)" + call):
            self.assertTrue(diffing.article_alone(text))
        self.assertEqual([p[0] for p in diffing.cut_headings([("a", "x", "De wet geldt.\nHOOFDSTUK II" + call + "\nDefinities")])], ["a"] * 3)
        self.assertEqual(matching.plain("Enabel" + call + " is"), "Enabel is")

    def test_a_note_with_a_call_at_its_end_does_not_leave_the_paragraph_open(self):
        self.assertEqual(self.both(block("p3-1", "waarin zij dit lanceerden;5"), block("p3-2", "5 Noot.", "footnote"), block("p4-1", "en later")), ["waarin zij dit lanceerden;", "en later"])

    def test_the_halves_of_a_paragraph_with_a_note_between_them(self):
        self.assertEqual(self.both(block("p3-1", "op voorwaarde dat het schaap"), block("p3-2", "5", "footnote", "und"), block("p4-1", "werd gevaccineerd.")),
                         ["op voorwaarde dat het schaap werd gevaccineerd."])


class NumberTests(SimpleTestCase):
    def test_a_suffix_behind_the_second_part_of_a_number(self):
        """"Artikel 15/10bis van dezelfde wet" was read as the heading of article 15."""
        for text, number in (("Artikel 15/10bis van dezelfde wet", None), ("Article 15/10bis de la même loi", None), ("Art. 15/10bis", "15/10bis"), ("Art. 4bis/1ter. De wet", "4bis/1ter"), ("Art. 3/1 De wet", "3/1")):
            with self.subTest(text=text):
                one, two = diffing.opening(text), counts.heading(text)
                self.assertEqual((one and one.name[1], two and two.name[1]), (number, number))


class PageCutTests(SimpleTestCase):
    JOINED = [("dat het schaap voor 1 juni", "2025 werd gevaccineerd."), ("afdrachten van de Verenigde", "Naties op 28 augustus."), ("remplacés par les mots", "“Le Roi fixe”."),
              ("criteria voor segmentatie", "(demografische kenmerken) vast te stellen."), ("visés à l’article 10, § 1er, alinéa 1er,", "5°, pour autant que les liens existent."),
              ("bedoeld in artikel 37,", "§ 3, van de wet."), ("met uitzondering van artikel 2,", "§ 2 tot en met 6, van de wet."), ("sont insérés entre les mots “Le", "Roi peut” et la suite."), ("meer dan het veelvoud van", "1.000 euro."),
              ("Art. 5 In de wet van", "20 mei 2021 wordt een lid ingevoegd."), ("modifiant les règlements 663/2009/", "CE et 715/2009/CE du Conseil."), ("de NACE-codes 86.101, 86.104,", "86.109 en 86.210."),
              ("toezicht door het", "Agentschap (FAGG).")]
    APART = [("een duurzame vorm; of", "2° door een verslag."), ("een duurzame vorm; of", "— een verslag."), ("op een markt, of", "(ii) aan de autoriteiten."), ("met de doelstelling", "4. het vraagstuk."),
             ("met de doelstelling", "2.1. een netwerk."), ("met de doelstelling", "F. gelet op de verordening."), ("Art. 7.4.42. Ignorance du mandataire", "Lorsque le mandataire ignore."), ("Titel 6. Kanscontracten", "Spel en weddenschap."),
             ("“XXXVII. Afbraak van woningen", "§ 1. Het tarief geldt."), ("visées à l’article 11", "Art. 14 (ancien art. 15)"), ("est complété par la phrase suivante", "“Le Roi peut déroger."), ("TABEL D", "Brussel telt mee."),
             ("Tabel 3 met de tarieven", "Brussel telt mee."), ("6", "Brussel telt mee."), ("1970\t10 jaar", "1972\t12 jaar"), ("EN_65052", "EN_65065 telt"), ("zij is afgelopen", "Bijlage bij de wet"),
             ("zij is afgelopen", "HOOFDSTUK 2"), ("zij is afgelopen.", "Brussel telt mee."), ("zij is afgelopen", "927.209")]

    def cut(self, first, second, pages=("p3-9", "p4-1"), above=()):
        blocks = [block(f"p3-{n}", text) for n, text in enumerate(above)] + [block(pages[0], first), block(pages[1], second)]
        one, two = first_way(blocks), second_way(blocks)
        self.assertEqual([counts.same(t) for t in one], [counts.same(t) for t in two], (first, second))
        return len(blocks) - len(one)

    def test_a_cut_paragraph_is_one(self):
        for first, second in self.JOINED:
            with self.subTest(first=first, second=second):
                self.assertEqual(self.cut(first, second), 1)
                self.assertEqual(self.cut(first, second, ("p3-9", "p3-10")), 0)  # no page between them

    def test_what_is_no_cut_stays_apart(self):
        for first, second in self.APART:
            with self.subTest(first=first, second=second):
                self.assertEqual(self.cut(first, second), 0)

    def test_the_title_under_a_number_is_whole(self):
        self.assertEqual(self.cut("Hotelbewaargeving", "Brusselse hotels tellen mee.", above=["HOOFDSTUK 3"]), 1)  # the number and its title, no more
        self.assertEqual(self.cut("In de stad", "Brussel geldt dit.", above=["Art. 3"]), 2)

    def test_a_paragraph_over_three_pages(self):
        blocks = [block("p3-1", "zoals bepaald door de Verenigde"), block("p4-1", "Naties en door de Europese"), block("p5-1", "Unie in haar verordening.")]
        self.assertEqual(first_way(blocks), ["zoals bepaald door de Verenigde Naties en door de Europese Unie in haar verordening."])
        self.assertEqual(second_way(blocks), first_way(blocks))

    def test_paragraphs_without_a_page_are_left_alone(self):
        for anchors in (("", ""), ("a", "b"), ("p1", "p2")):
            self.assertEqual(len(diffing.join_continuations([(anchors[0], "voor 1 juni"), (anchors[1], "2025 werd")])), 2)


class StoredTests(Base):
    """A bill and its adopted text in the database, one block of the bill made a note."""

    def setUp(self):
        super().setUp()
        self.load()
        self.bill = TextStage.objects.get(document__number="001")
        self.blocks = TextBlock.objects.filter(doc_text__document=self.bill.document)

    def test_a_note_is_no_paragraph_of_a_version(self):
        before = self.bill.printed("nl")
        last = self.blocks.get(anchor=self.bill.source().to_anchor)
        language = last.language if last.language != "und" else "nl"
        before = self.bill.printed(language)
        self.blocks.filter(pk=last.pk).update(role="footnote")
        self.assertEqual(self.bill.printed(language), before[:-1])
        self.assertEqual(len(self.bill.located(language)), len(before))
        self.assertEqual(self.bill.paragraphs(language), [(a, t) for a, t, _ in before[:-1]])

    def test_both_ways_leave_it_out_and_a_way_that_does_not_is_a_disagreement(self):
        anchor = self.bill.paragraphs("nl")[-1][0]
        self.blocks.filter(anchor=anchor).update(role="footnote")
        ChangeSummary.objects.all().delete()
        call_command("build_change_summary", "56", verbosity=0, stdout=mock.Mock())
        self.check("--check", "change-counts")
        row = self.row("change-counts", "nl")
        self.assertEqual((row.verdict, row.measure), (AGREE, 0), row.summary)
        CrossCheck.objects.all().delete()
        with mock.patch.object(counts, "without_notes", side_effect=lambda own, _: [(a, p, t) for a, p, _, t in own]):
            self.check("--check", "change-counts")
        self.assertEqual(self.row("change-counts", "nl").verdict, DISAGREE)

    def test_the_check_reads_the_raised_numbers_of_the_first_way(self):
        self.assertEqual(rules._plain("Enabel\u2060⁸ en 30 m² of Enabel\u2060¹⁰."), "Enabel en 30 m² of Enabel.")
