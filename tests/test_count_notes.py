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

from reader.changes import annex_heading

from .test_crosscheck import Base


def block(anchor, text, role="body", language="nl"):
    return SimpleNamespace(anchor=anchor, page=int(anchor[1:].split("-")[0]), role=role, language=language, text=text)


def first_way(blocks):
    """The paragraphs of these blocks without notes and calls, as the comparison cuts them."""
    calls = calls_of(blocks)
    own = [(b.anchor, *[raise_calls(b.text, calls.get(b.anchor, ()))] * 2) for b in blocks if b.role == "body"]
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
                ("bedreigingen (Uas3/drones).", "3", "bedreigingen (Uas/drones)."), ("Zij beslist binnen de maand.7", "7", "Zij beslist binnen de maand.")):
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

    def test_a_number_that_belongs_to_its_word_stays(self):
        """A number taken for a call is a change nobody sees: in doubt it is left in the text."""
        note = block("p3-9", "2 Een noot.\n6 Een noot.\n9 Een noot.", "footnote")
        for text in ("In artikel 20112 van hetzelfde Wetboek.", "L’article 20139 du Code.", "De norm Euro6 geldt.", "de uitstoot van NH3, SF6, tCO2 en kgCO2.", "van artikel6 en chapitre9.", "Artikel6 geldt.",
                     "per m²2 en 10km2.", "de waarden PM2 en CH9.", "De NIS2 richtlijn, punt 2.", "een bedrag van 20112 euro."):
            with self.subTest(text=text):
                self.assertEqual(self.both(block("p3-1", text), note), [text])
        # printed with its number where no such note stands: a name, here too
        self.assertEqual(self.both(block("p3-1", "Het Plan2 loopt."), note, block("p7-1", "Volgens Plan2 is het zo.")), ["Het Plan2 loopt.", "Volgens Plan2 is het zo."])
        # an abbreviation is not printed without the number, but the number stands nowhere else: the note is called here
        self.assertEqual(self.both(block("p3-1", "inmenging (FIMI2) en"), note), ["inmenging (FIMI) en"])
        # an abbreviation the document prints without the number too
        self.assertEqual(self.both(block("p3-1", "Een UAS2 is een drone, punt 2."), note, block("p7-1", "Elke UAS telt.")), ["Een UAS is een drone, punt 2.", "Elke UAS telt."])
        for left, right in (("artikel 20112 van", "artikel 20116 van"), ("punt 2 van NIS2 en 6", "punt 2 van NIS6 en 6"), ("zie artikel2 van", "zie artikel6 van")):
            one, two = first_way([block("p3-1", left), note]), first_way([block("p3-1", right), note])
            self.assertNotEqual(one, two)

    def test_where_a_call_stands(self):
        """Behind a curly quotation mark, a French one with its space, a date with a comma, an act, and two calls side by side."""
        note = block("p3-9", "1 Noot.\n7 Noot.\n8 Noot.\n9 Noot.", "footnote")
        for text, plain in (("van de ‘economie’7 en", "van de ‘economie’ en"), ("het elfde lid.’7 En", "het elfde lid.’ En"), ("(wet van 1980)’.7", "(wet van 1980)’."), ("« dispositions légales »7 et", "« dispositions légales » et"),
                            ("van 12 januari 2007,8 de", "van 12 januari 2007, de"), ("la loi d’avril 20197 est", "la loi d’avril 2019 est"), ("die doelstelling.”8”9", "die doelstelling.””"), ("die lijst;8,9", "die lijst;8,9")):
            with self.subTest(text=text):
                self.assertEqual(self.both(block("p3-1", text), note), [plain])
        act = block("p1-1", "Verordening 2016/679 geldt.")
        self.assertEqual(self.both(act, block("p3-1", "verordening 2016/6797 en"), note)[1:], ["verordening 2016/679 en"])
        self.assertEqual(self.both(block("p3-1", "verordening 2016/6797 en"), note), ["verordening 2016/6797 en"])

    def test_the_order_of_the_calls_changes_nothing(self):
        for calls in ([("stelling.", "8", 0), ("stelling.8”", "9", 0)], [("stelling.8”", "9", 0), ("stelling.", "8", 0)]):
            self.assertEqual(raise_calls("die doelstelling.8”9", calls), "die doelstelling.\u2060⁸”\u2060⁹")

    def test_only_the_place_that_was_found_is_raised(self):
        """The same letters with the same number stand in the block twice; one of them is no call."""
        note = block("p3-9", "7 Noot.\n8 Noot.\n9 Noot.", "footnote")
        for text, plain in (("la loi d’avril 20197 et l’article 20197 du Code", "la loi d’avril 2019 et l’article 20197 du Code"), ("van 12 januari 2007,8 en het bedrag 2007,8 euro", "van 12 januari 2007, en het bedrag 2007,8 euro"),
                            ("het bedrag 2007,8 euro van 12 januari 2007,8 en", "het bedrag 2007,8 euro van 12 januari 2007, en"), ("de lijst8;9 en het plan9 geldt", "de lijst;9 en het plan geldt")):
            with self.subTest(text=text):
                self.assertEqual(self.both(block("p3-1", text), note), [plain])

    def test_a_number_beside_a_call_that_cannot_be_told_stays(self):
        """The call is hidden in "2022/25552": the other number is not the only place, and a change of it has to be seen."""
        note = block("p3-9", "1 Noot.\n2 Noot.\n3 Noot.", "footnote")
        for text in ("Richtlijn 2022/25552 (hierna: NIS2) geldt.", "voertuigen van categorie2 volgens 2022/25552 en", "een boete van d'1 million d'euros", "meer dan qu’1 an", "les articles 1er,2 et la loi", "de artikelen INSP.3 en volgende",
                     "de woorden ”2 jaar”", "Verordening 715/20092 geldt voor categorie2 en", "Richtlijn EU/2022/25552 en categorie2",
                     "op 51°35’2” NB", "zoals bedoeld in artikel.2, § 1, en", "de tabel.2 van de", "zoals in artikel.2, § 1 en het plan2 geldt", "De wet geldt.2 § 2. Voertuigen van categorie2 zijn", "finie.2 œuvre", "(\"2 jaar\") en"):
            with self.subTest(text=text):
                self.assertEqual(self.both(block("p3-1", text), note), [text])
        # a block without a language stands in both languages
        self.assertEqual(self.both(block("p3-1", "De lijst2 geldt."), block("p3-2", "Zone2", language="und"), note), ["De lijst2 geldt.", "Zone2"])
        self.assertEqual(self.both(block("p3-1", "De lijst geldt."), block("p3-2", "Onderwijs2", language="und"), note), ["De lijst geldt.", "Onderwijs"])

    def test_two_places_on_a_page_leave_both(self):
        note = block("p3-9", "2 Een noot.", "footnote")
        self.assertEqual(self.both(block("p3-1", "De lijst2 geldt."), block("p3-2", "Het plan2 loopt."), note), ["De lijst2 geldt.", "Het plan2 loopt."])
        self.assertEqual(self.both(block("p3-1", "De NIS2 richtlijn."), block("p3-2", "Het plan2 loopt."), note), ["De NIS2 richtlijn.", "Het plan loopt."])
        self.assertEqual(self.both(block("p3-1", "Het plan2 loopt."), block("p3-2", "Le plan2 court.", language="fr"), note), ["Het plan loopt.", "Le plan court."])

    def test_the_call_is_shown_and_not_compared(self):
        left, right = raise_calls("dat Enabel8 actief is;9 en", {("Enabel", "8", 0), ("is;", "9", 0)}), raise_calls("dat Enabel actief is;1 en", {("is;", "1", 0)})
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
        for heading, under, one in (("HOOFDSTUK II. OPDRACHTEN8", "De tekst.", None), ("Bijlage bij de wet8", "De tekst.", None)):
            with self.subTest(heading=heading):
                found = first_way([block("p3-1", heading), block("p3-2", under), note, block("p9-1", "OPDRACHTEN.")])[:2]
                self.assertEqual(found, [one] if one else [heading[:-1], under])
                own = [block("p3-1", heading), block("p3-2", under), note, block("p9-1", "OPDRACHTEN.")]
                self.assertEqual([counts.same(t) for t in second_way(own)][:2], [counts.same(t) for t in found])
        call = "\u2060⁸"
        for text in ("Art. 3" + call, "Art. 4 (nieuw)" + call):
            self.assertTrue(diffing.article_alone(text))
        self.assertEqual([p[0] for p in diffing.cut_headings([("a", "x", "De wet geldt.\nHOOFDSTUK II" + call + "\nDefinities")])], ["a"] * 3)
        self.assertEqual(matching.plain("Enabel" + call + " is"), "Enabel is")

    def test_a_note_with_a_call_at_its_end_does_not_leave_the_paragraph_open(self):
        self.assertEqual(self.both(block("p3-1", "waarin zij dit lanceerden;5"), block("p3-2", "5 Noot.", "footnote"), block("p4-1", "en later")), ["waarin zij dit lanceerden;", "en later"])

    def test_a_sentence_about_an_annex_is_none_with_a_call_behind_it(self):
        self.assertEqual(annex_heading(["Art. 3 De wet.", "Bijlage II bij de wet wordt vervangen.\u2060⁵"]), "")
        self.assertEqual(annex_heading(["Art. 3 De wet.", "Bijlage II bij de wet\u2060⁵"]), "Bijlage II bij de wet")

    def test_likeness_is_measured_without_calls(self):
        self.assertEqual(diffing.words("Enabel\u2060⁸ is\u2060⁹"), ("enabel", "is"))

    def test_a_word_cut_by_the_page_is_whole(self):
        self.assertEqual(self.both(block("p3-1", "de samen-"), block("p4-1", "werking geldt.")), ["de samen-werking geldt."])

    def test_notes_in_brackets(self):
        for note in ("(5) Een noot.", "[5] Een noot."):
            self.assertEqual(self.both(block("p3-1", "de lijst5 geldt."), block("p3-2", note, "footnote")), ["de lijst geldt."])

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
              ("toezicht door het", "Agentschap (FAGG)."), ("artikel 57/6, § 3, eerste lid,", "6° van de wet van 15 december."), ("in de bepalingen onder", "1° en 2° van het artikel."),
              ("bedoeld in artikel 2,", "§ 2 tot 6 van de wet."), ("volgens de regels van de", "(EU) Verordening."), ("bedoeld in", "1°/1, van de wet."), ("de Staat of,", "6° van de wet"), ("zij is afgelopen", "ELke Peeters"),
              ("worden de woorden “een lidstaat”", "vervangen door de woorden."), ("les mots « un État »", "sont remplacés par les mots."), ("artikel 3 van verordening (EU)", "bedoelde systeem.")]
    APART = [("een duurzame vorm; of", "2° door een verslag."), ("een duurzame vorm; of", "— een verslag."), ("op een markt, of", "(ii) aan de autoriteiten."), ("met de doelstelling", "4. het vraagstuk."),
             ("met de doelstelling", "2.1. een netwerk."), ("met de doelstelling", "F. gelet op de verordening."), ("Art. 7.4.42. Ignorance du mandataire", "Lorsque le mandataire ignore."), ("Titel 6. Kanscontracten", "Spel en weddenschap."),
             ("“XXXVII. Afbraak van woningen", "§ 1. Het tarief geldt."), ("visées à l’article 11", "Art. 14 (ancien art. 15)"), ("est complété par la phrase suivante", "“Le Roi peut déroger."), ("TABEL D", "Brussel telt mee."),
             ("Tabel 3 met de tarieven", "Brussel telt mee."), ("6", "Brussel telt mee."), ("1970\t10 jaar", "1972\t12 jaar"), ("EN_65052", "EN_65065 telt"), ("zij is afgelopen", "Bijlage bij de wet"),
             ("zij is afgelopen", "HOOFDSTUK 2"), ("zij is afgelopen.", "Brussel telt mee."), ("zij is afgelopen", "927.209"), ("zij is afgelopen", "Enig artikel geldt"), ("zij is afgelopen", "Article unique telt"),
             *(("zij is afgelopen", f"{word} nieuwe zin") for word in ("Le", "La", "De", "Het", "Een", "Du", "Lorsque", "Als", "Wanneer", "Il", "Op", "Bij", "Dans", "Pour")),
             *((("de lijst omvat het volgende", mark + " Uitgaven van de Staat")) for mark in ("A)", "II)", "1.1)", "123)", "1°)", "(A)", "*", "∙", "III.", "VII.", "17bis.", "1°bis", "1°/1", "§ 2", "DEEL 2", "Partie II", "Ondertitel 2",
                                                                                              "Sous-titre 1er")),
             ("de lijst omvat het volgende", "•Een punt"), ("“Bijlage 3 bij de wet", "Brussel telt mee."), ("een duurzame vorm of", "6° van de wet"), ("een duurzame vorm en", "6° van de wet"),
             ("de lijst omvat het volgende", "§ 5/1bis. Uitgaven van de Staat"), ("de lijst omvat het volgende", "§ 5/1bis Uitgaven van de Staat"), ("worden de woorden “een lidstaat”", "Brussel telt mee."),
             ("de zin “De Koning beslist.”", "vervangen door"), ("la phrase « Le Roi décide. »", "remplacée par"), ("worden de woorden “een lidstaat”", "b) vervangen door")]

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

    def test_a_short_last_line_ends_its_paragraph(self):
        full, short = "van de wet die geldt voor de instellingen", "minder dan 100 mm Hg"
        for lines, second, one in ((f"{full}\n{full[:36]}", "Uitgesloten is hij.", True), (f"{full}\n{short}", "Uitgesloten zolang het duurt.", False), (short, "Uitgesloten zolang het duurt.", False),
                                   (f"{short}\n{full}", "Brussel telt mee.", True)):
            with self.subTest(lines=lines):
                blocks = [("p3-1", full + " zelf.", full + " zelf."), ("p3-2", lines.replace("\n", " "), lines), ("p4-1", second, second)]
                found = [p[1] for p in diffing.normalise_paragraphs(blocks)]
                self.assertEqual(len(found), 2 if one else 3)
                self.assertEqual(counts.paragraphs([(a, int(a[1]), t) for a, _, t in blocks]), found)

    def test_the_words_and_the_width_are_the_same_in_both_ways(self):
        """They are part of the definition, written out twice; a word dropped from one alone would only show on a page that has it."""
        self.assertEqual(set(diffing._BEGINS), set(counts._STARTERS))
        self.assertEqual(set(diffing._LEAVES_OPEN), set(counts._HANGING))
        for length, joined in ((66, False), (72, True)):
            lines = "w" * 99 + ".\n" + "w" * length
            blocks = [("p3-1", lines.replace("\n", " "), lines), ("p4-1", "Brussel telt mee.", "Brussel telt mee.")]
            self.assertEqual((len(diffing.normalise_paragraphs(blocks)) == 1, len(counts.paragraphs([(a, int(a[1]), t) for a, _, t in blocks])) == 1), (joined, joined))

    def test_only_the_next_page_goes_on(self):
        self.assertEqual(self.cut("de Verenigde", "Naties", ("p3-9", "p5-1")), 0)
        self.assertEqual(self.cut("de Verenigde", "Naties", ("p3-9", "p2-1")), 0)

    def test_both_ways_know_the_same_marks(self):
        """Every mark that can be put together from these pieces, before words that go on and words that do not."""
        wrong = []
        for opened in ("", "("):
            for core in ("1", "12", "123", "1234", "a", "bb", "ccc", "A", "EU", "BTW", "i", "iv", "II", "XIV", "1.1", "1.10", "1.100", "17bis", "1bis", "x1"):
                for degree in ("", "°", "°bis", "°/1", "°/2bis", "/1", "/1ter"):
                    for end in ("", ".", ")", ",", ".)", ".."):
                        for after in ("Uitgaven tellen", "van de wet", "en zo", "de wet"):
                            for above in ("volgens de Staat", "een vorm of"):
                                text = f"{opened}{core}{degree}{end} {after}"
                                one = diffing._runs_over(None, above, text)
                                if one != counts._cut_by_page("", above, text):
                                    wrong.append((above, text, one))
        self.assertEqual(wrong[:12], [])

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

    def test_calls_are_told_from_the_whole_document_and_lines_are_kept(self):
        before = self.bill.printed("nl")
        anchor, text, lines = before[1]
        page = int(anchor[1:].split("-")[0])
        self.assertGreater(len([p for p in before if "\n" in p[2]]), 0)
        self.blocks.filter(anchor=anchor).update(text=lines + "\nHet Plan2 loopt")
        TextBlock.objects.create(doc_text=self.bill.document.text, order=9999, anchor=f"p{page}-99", page=page, band=99, column=0, columns=1, language="nl", role="footnote", text="2 Een noot.",
                                 x0=0, top=0, x1=1, bottom=1)
        self.assertIn("Plan\u2060² loopt", self.bill.printed("nl")[1][2])  # the note stands behind the version
        TextBlock.objects.create(doc_text=self.bill.document.text, order=10000, anchor="p99-1", page=99, band=1, column=0, columns=1, language="nl", role="body", text="Volgens Plan2 is het zo.",
                                 x0=0, top=0, x1=1, bottom=1)
        self.assertIn("Plan2 loopt", self.bill.printed("nl")[1][2])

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
