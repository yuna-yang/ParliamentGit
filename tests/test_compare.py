import random

from django.test import SimpleTestCase

from legislation.diffing import _paired, compare, cut_headings, diff_words, division_number, key, normalise_paragraphs, opening, renumbered_only, tokens
from legislation.models import TextBlock, TextStage
from legislation.pdftext import flow, lines_of
from sources.importer import ImportErrorReport, import_case

from .fiche_builder import fiche
from .pdf_builder import pdf, two_columns
from .test_import_and_reader import CaseDir, ImportBase


def ops(a, b):
    return [(s.op, s.text) for s in diff_words(a, b)]


class DiffEngineTests(SimpleTestCase):
    """Synthetic suite: each case is a known edit and the exact marking expected for it."""

    def test_identical(self):
        self.assertEqual(ops("De wet wordt gewijzigd.", "De wet wordt gewijzigd."), [("equal", "De wet wordt gewijzigd.")])

    def test_insertion_deletion_replacement(self):
        self.assertEqual(ops("De minister beslist.", "De bevoegde minister beslist."), [("equal", "De "), ("insert", "bevoegde "), ("equal", "minister beslist.")])
        self.assertEqual(ops("De bevoegde minister beslist.", "De minister beslist."), [("equal", "De "), ("delete", "bevoegde "), ("equal", "minister beslist.")])
        self.assertEqual(ops("binnen dertig dagen", "binnen zestig dagen"), [("equal", "binnen "), ("delete", "dertig"), ("insert", "zestig"), ("equal", " dagen")])

    def test_numbers_and_punctuation_are_changes(self):
        self.assertEqual(ops("artikel 3, § 2", "artikel 4, § 2"), [("equal", "artikel "), ("delete", "3"), ("insert", "4"), ("equal", ", § 2")])
        self.assertEqual(ops("de wet.", "de wet;"), [("equal", "de wet"), ("delete", "."), ("insert", ";")])
        self.assertIn(("insert", "niet "), ops("Het is toegestaan.", "Het is niet toegestaan."))

    def test_extraction_noise_is_not_a_change(self):
        self.assertEqual([o for o, _ in ops("le texte est iden-tique", "le texte est identique")], ["equal"])
        self.assertEqual([o for o, _ in ops("l’article  7bis", "l'article 7bis")], ["equal"])
        self.assertEqual([o for o, _ in ops("“Der Staat”", "\"Der Staat\"")], ["equal"])

    def test_hyphens_between_digits_and_signs_are_never_ignored(self):
        for a, b in (("in de artikelen 10-12 bedoelde gevallen.", "in de artikelen 1012 bedoelde gevallen."),
                     ("een bedrag van -5 euro.", "een bedrag van 5 euro."), ("de leden 1-3 en 5", "de leden 13 en 5")):
            with self.subTest(a=a):
                self.assertFalse(compare([("x", a)], [("y", b)]).identical)
                self.assertNotEqual([o for o, _ in ops(a, b)], ["equal"])

    def test_encoding_differences_are_not_changes(self):
        self.assertEqual([o for o, _ in ops("co\u00adoperatie", "cooperatie")], ["equal"])
        self.assertEqual([o for o, _ in ops("cafe\u0301", "caf\u00e9")], ["equal"])
        self.assertEqual([o for o, _ in ops("niet\u2011bindend", "niet-bindend")], ["equal"])

    def test_accents_are_changes_and_case_and_spaces_are_not(self):
        self.assertIn(("insert", "été"), ops("a ete", "a été"))
        self.assertEqual([op for op, _ in ops("etla durée de staat", "et la durée de Staat")], ["equal"])
        for a, b in (("etla durée", "et la durée"), ("ARTIKEL 2", "Artikel 2"), ("10 000 euro", "10000 euro"), ("de weder-partij", "de wederpartij")):
            with self.subTest(b=b):
                self.assertEqual([r.kind for r in compare([("a", a)], [("b", b)]).rows], ["equal"])
        self.assertEqual([r.kind for r in compare([("a", "artikelen 10-12")], [("b", "artikelen 1012")]).rows], ["deleted", "inserted"])

    def test_empty_sides(self):
        self.assertEqual(ops("", "nieuw"), [("insert", "nieuw")])
        self.assertEqual(ops("oud", ""), [("delete", "oud")])
        self.assertEqual(ops("", ""), [])

    def test_tokens_keep_all_characters(self):
        text = "Art. 7bis, § 1er – l’État (fédéral): “x”.\u00a0Fin"
        self.assertEqual("".join(tokens(text)), text)

    def test_paragraph_alignment(self):
        left = [("a1", "Artikel 1. De wet is van toepassing."), ("a2", "Artikel 2. De minister beslist binnen dertig dagen."), ("a3", "Artikel 3. Opgeheven bepaling over iets anders.")]
        right = [("b1", "Artikel 1. De wet is van toepassing."), ("b2", "Artikel 1/1. Een volledig nieuwe bepaling wordt hier ingevoegd."),
                 ("b3", "Artikel 2. De minister beslist binnen zestig dagen.")]
        c = compare(left, right)
        self.assertEqual([(r.kind, r.left_ref, r.right_ref) for r in c.rows],
                         [("equal", "a1", "b1"), ("inserted", "", "b2"), ("changed", "a2", "b3"), ("deleted", "a3", "")])
        self.assertEqual(c.counts, {"equal": 1, "changed": 1, "moved": 0, "inserted": 1, "deleted": 1})
        self.assertFalse(c.identical)
        self.assertTrue(compare(left, left).identical)
        self.assertEqual(compare([], []).rows, [])

    def test_a_list_printed_elsewhere_does_not_draw_the_text_around_it_along(self):  # as in 56K1803
        def text(side, minister, days, moved):
            rows = ["Artikel 1. Deze wet regelt iets.", f"Artikel 2. De {minister} beslist over de aanvraag.", "Artikel 3. De Koning bepaalt de vorm.",
                    f"Artikel 4. Het beroep wordt ingesteld binnen {days} dagen.", "Artikel 5. Deze wet treedt in werking."]
            items = ["de gemeenten;", "de provincies;"]
            return [(f"{side}{n}", row) for n, row in enumerate(items + rows if moved else rows + items)]

        c = compare(text("a", "minister", "dertig", False), text("b", "directeur", "zestig", True))
        self.assertEqual(c.counts, {"equal": 3, "changed": 2, "moved": 2, "inserted": 0, "deleted": 0})
        self.assertEqual([r.right_ref for r in c.rows if r.right_ref], [f"b{n}" for n in range(7)])
        self.assertEqual([r.left_ref for r in c.earlier], [f"a{n}" for n in range(7)])
        self.assertEqual([r.kind for r in c.rows[:2]], ["moved", "moved"])

    def test_no_other_way_to_pair_in_order_is_better(self):
        """On small random texts: the most identical pairs, then the most pairs at least half alike, then the highest
        similarity (the longest common sequence of words, by the plain table)."""
        def value(a, b):
            if a == b:
                return (1, 1, 1000)
            a, b = a.split(), b.split()
            table = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
            for i, x in enumerate(a):
                for j, y in enumerate(b):
                    table[i + 1][j + 1] = table[i][j] + 1 if x == y else max(table[i][j + 1], table[i + 1][j])
            size = len(a) + len(b)
            return (0, 1, round(2000 * table[-1][-1] / size)) if 4 * table[-1][-1] >= size else None

        draw = random.Random(56)
        for _ in range(400):
            left, right = ([" ".join(draw.choices(("aa", "bij", "cent", "dan", "een"), k=draw.randint(1, 4))) for _ in range(draw.randint(0, 8))] for _ in range(2))
            best = [[(0, 0, 0)] * (len(right) + 1) for _ in range(len(left) + 1)]
            for i, a in enumerate(left):
                for j, b in enumerate(right):
                    pair = value(a, b)
                    best[i + 1][j + 1] = max(best[i][j + 1], best[i + 1][j], *([tuple(map(sum, zip(best[i][j], pair)))] if pair else []))
            rows = compare([(f"a{n}", t) for n, t in enumerate(left)], [(f"b{n}", t) for n, t in enumerate(right)]).rows
            pairs = [value(r.left_text, r.right_text) for r in rows if r.kind in ("equal", "changed")]
            self.assertNotIn(None, pairs)
            self.assertEqual(tuple(map(sum, zip((0, 0, 0), *pairs))), best[-1][-1], (left, right))
            # nothing is lost or shown twice, and each version keeps its order
            self.assertEqual(sorted(r.left_index for r in rows if r.left_index >= 0), list(range(len(left))))
            self.assertEqual([r.right_index for r in rows if r.right_index >= 0], list(range(len(right))))

    def test_result_is_deterministic(self):
        a, b = "een twee drie vier vijf zes", "een drie twee vier zes zeven"
        self.assertEqual(ops(a, b), ops(a, b))



def kinds(left, right):
    """[(kind, number of the earlier paragraph, of the later one)] of two texts, cut as the site cuts them."""
    sides = [normalise_paragraphs([(str(n), text) for n, text in enumerate(side)]) for side in (left, right)]
    return [(r.kind, r.left_index, r.right_index) for r in compare(*sides).rows]


class PartnerTests(SimpleTestCase):
    """Which paragraph of the earlier version a paragraph of the later one is compared with."""

    def test_moved_paragraphs_are_marked_once_in_the_order_of_the_later_version(self):
        first, second, third = "De minister beslist binnen dertig dagen.", "Het hof van beroep doet uitspraak.", "De griffie bewaart alle stukken van het dossier."
        self.assertEqual(kinds([first, second, third], [third, first, second]), [("moved", 2, 0), ("equal", 0, 1), ("equal", 1, 2)])
        self.assertEqual(kinds([first, second, third], [third.replace("alle", "de"), first, second])[0], ("moved", 2, 0))  # 7 of 8 words
        self.assertEqual([k[0] for k in kinds([first, second, third], ["De griffie bewaart geen kopie van het vonnis.", first, second])],
                         ["inserted", "equal", "equal", "deleted"])  # half alike is not enough elsewhere

    def test_as_many_as_possible_are_paired_as_moved(self):
        a, b = "Een twee drie vier vijf zeven.", "Een twee drie vier vijf."  # b fits both of the later ones, a only the first
        later = ["Een twee drie vier vijf zeven acht.", "Een twee drie vier vijf zes."]
        rows = kinds([*(f"{w} staat vast." for w in ("Kat", "Hond", "Vis")), a, b], [*later, *(f"{w} staat vast." for w in ("Kat", "Hond", "Vis"))])
        self.assertEqual([k[0] for k in rows], ["moved", "moved", "equal", "equal", "equal"])

    def test_printed_note_names_the_partner_however_much_is_reworded(self):
        earlier = ["Art. 1", "Deze wet regelt een aangelegenheid.", "Art. 2", "De minister beslist binnen dertig dagen.", "Art. 3", "De Koning bepaalt de kosten."]
        later = ["Art. 1", "Deze wet regelt een aangelegenheid.", "Art. 2 (nieuw)", "De minister beslist binnen dertig dagen na advies.",
                 "Art. 3 (vroeger art. 2)", "Beroep staat open bij het hof.", "Art. 4 (ancien art. 3)", "De Koning bepaalt de kosten."]
        self.assertEqual(kinds(earlier, later), [("equal", 0, 0), ("inserted", -1, 1), ("changed", 1, 2), ("changed", 2, 3)])
        # when the earlier version prints notes itself: the same note, or the article without one; "(nieuw)" then tells nothing
        self.assertEqual(kinds(later, later), [("equal", n, n) for n in range(4)])
        # a note that names no article, or two, is left aside
        self.assertEqual(kinds(earlier[:4], ["Art. 5 (vroeger art. 9)", "De minister beslist binnen dertig dagen."]), [("deleted", 0, -1), ("changed", 1, 0)])
        twice = ["Art. 2", "Beroep staat open.", "Art. 2", "De minister beslist binnen dertig dagen."]
        self.assertEqual(kinds(twice, ["Art. 3 (vroeger art. 2)", "De minister beslist binnen dertig dagen."]), [("deleted", 0, -1), ("changed", 1, 0)])

    def test_articles_that_cross_are_each_shown_beside_their_own(self):
        earlier = ["Art. 2", "De minister beslist.", "Art. 3", "Het hof doet uitspraak."]
        later = ["Art. 2 (vroeger art. 3)", "Het hof doet uitspraak.", "Art. 3 (vroeger art. 2)", "De minister beslist."]
        rows = compare(*(normalise_paragraphs([(str(n), t) for n, t in enumerate(side)]) for side in (earlier, later)))
        self.assertEqual([(r.kind, r.left_index, r.right_index) for r in rows.rows], [("changed", 1, 0), ("changed", 0, 1)])
        self.assertEqual([r.left_index for r in rows.earlier], [0, 1])

    def test_division_is_known_by_its_title(self):
        rows = kinds(["HOOFDSTUK 1", "Algemene bepaling", "HOOFDSTUK 2", "Slotbepaling"],
                     ["HOOFDSTUK 1", "Algemene bepaling", "HOOFDSTUK 2", "Wijziging van het Strafwetboek", "HOOFDSTUK 3", "Slotbepaling"])
        self.assertEqual(rows, [("equal", 0, 0), ("inserted", -1, 1), ("changed", 1, 2)])

    def test_heading_that_opens_a_paragraph(self):
        for text, name, former in (("Art. 4 (vroeger art. 3) Tekst.", ("art", "4"), ("art", "3")), ("Article 1er La loi.", ("art", "1"), None), ("Art 18 Tekst.", ("art", "18"), None),
                                   ("Art. 12/1 (nieuw) Tekst.", ("art", "12/1"), ("", "new")), ("CHAPITRE III (ancien chapitre II)", ("hoofdstuk", "3"), ("hoofdstuk", "2")),
                                   ("HOOFDSTUK 5 (VROEGER HOOFDSTUK 4) Slot", ("hoofdstuk", "5"), ("hoofdstuk", "4")), ("Art. 9.1.48. Tekst.", ("art", "9.1.48"), None)):
            with self.subTest(text=text):
                self.assertEqual(opening(text)[:2], (name, former))
        for text in ("Artikel 12 van dezelfde wet wordt opgeheven.", "art. 3 Tekst.", "Artikelen 3 en 4", "De wet."):
            with self.subTest(text=text):
                self.assertIsNone(opening(text))
        self.assertIsNone(opening("Hoofdstuk 4, afdeling 2, en hoofdstukken 5 en 7 van deze wet treden in werking."))
        self.assertIsNone(opening("Titel 3 van het Wetboek wordt opgeheven."))

    def test_number_of_a_joined_division_can_be_told_from_a_heading_stored_with_its_title(self):
        joined = normalise_paragraphs([("a", "HOOFDSTUK 2"), ("b", "Slotbepaling"), ("c", "Titre 1er. Les sûretés personnelles."), ("d", "HOOFDSTUK 3"),
                                       ("e", "Enig artikel. Deze wet treedt in werking.")])
        self.assertEqual([division_number(text) for _, text in joined], ["HOOFDSTUK 2", "", "", ""])  # a sole article is a heading, not a title

    def test_article_heading_with_any_note_is_joined_to_its_text(self):
        for number in ("Art. 5 (vroegere art. 7 en 8)", "Art. 17 (anciens art. 16 et 17)", "Art. 3 ( vroeger art. 11)", "Art. 9.1.48.",
                       "Art. 30 (vroeger art. 21) Art. 30 (ancien art. 21)"):
            with self.subTest(number=number):
                self.assertEqual(len(normalise_paragraphs([("a", number), ("b", "In het Wetboek wordt een artikel ingevoegd.")])), 1)
        rows = kinds(["Art. 7", "De minister beslist.", "Art. 8", "Het hof doet uitspraak."],
                     ["Art. 5 (vroegere art. 7 en 8)", "De minister beslist en het hof doet uitspraak."])
        self.assertEqual(rows, [("changed", 0, 0), ("deleted", 1, -1)])

    def test_paragraph_moved_word_for_word_is_not_left_over_for_one_like_it(self):
        stay = ["De Koning bepaalt de vorm.", "Het beroep schorst niet.", "Deze wet treedt in werking op 1 mei."]
        text = "Een afschrift van de beslissing wordt aan alle partijen gestuurd."
        rows = kinds([*stay, text.replace("gestuurd", "gestuurd vandaag"), text], [text, *stay])
        self.assertEqual(rows, [("moved", 4, 0), ("equal", 0, 1), ("equal", 1, 2), ("equal", 2, 3), ("deleted", 3, -1)])

    def test_renumbered_article_differs_in_nothing_but_its_heading(self):
        self.assertTrue(renumbered_only("Art. 9.1.51. Héritiers", "Art. 9.1.50. (ancien art. 9.1.51.) Héritiers"))
        self.assertFalse(renumbered_only("Art. 9.1.51. Héritiers", "Art. 9.1.50. Héritier"))


def printed(anchor, lines):
    """A paragraph as a stored version gives it: the anchor, the text on one line, and the text with its printed lines."""
    return (anchor, flow(lines), lines)


def one(left_lines, right_lines):
    """The comparison of two one-paragraph texts given with their printed lines."""
    return compare(normalise_paragraphs([printed("a", left_lines)]), normalise_paragraphs([printed("b", right_lines)]))


class LineEndTests(SimpleTestCase):
    """A word broken at the end of a printed line. Found in legislature 56: some PDFs print the soft hyphen (U+00AD) or
    the non-breaking hyphen (U+2011) there, after which the block reads "discrimi nerende"; a line that ends in
    "netwerk-" before "en" was read as "netwerk-en". The stored block keeps the line ends, and only they are evidence."""

    def test_soft_hyphen_at_a_line_end_is_the_joined_word(self):
        whole, broken = "Een discriminerende maatregel is verboden.", "Een discrimi\u00ad\nnerende maatregel is verboden."
        for left, right in ((whole, broken), (broken, whole)):  # the rule is the same in both directions
            with self.subTest(left=left):
                result = one(left, right)
                self.assertTrue(result.identical)
                self.assertEqual((result.counts["equal"], result.counts["changed"], result.line_ends), (1, 0, 1))
                row = result.rows[0]
                self.assertEqual((row.kind, row.line_ends), ("equal", 1))
                self.assertEqual((row.left_text, row.right_text), (flow(left), flow(right)))  # each side stays as it is printed

    def test_without_the_stored_lines_nothing_is_counted_as_a_line_end(self):
        result = compare([("a", "Een discriminerende maatregel is verboden.")], [("b", "Een discrimi\u00ad nerende maatregel is verboden.")])
        self.assertEqual((result.identical, result.line_ends), (True, 0))  # they differ in a space, which is no change by itself
        self.assertTrue(one("Een discriminerende maatregel\nis verboden.", "Een discrimi nerende maatregel\nis verboden.").identical)

    def test_non_breaking_hyphen_at_a_line_end_in_french(self):
        result = one("La loi est partielle\u2011\nment abrogée.", "La loi est partiellement abrogée.")
        self.assertEqual((result.identical, result.line_ends), (True, 1))
        # that PDF prints the same character for every hyphen: a compound broken after its hyphen is still the compound
        result = one("Le vice\u2011\npremier ministre décide.", "Le vice-premier ministre décide.")
        self.assertEqual((result.identical, result.line_ends), (True, 1))

    def test_line_that_ends_in_a_hanging_hyphen(self):
        """ "netwerk- en informatiebeveiliging": the hyphen stands for the rest of a later word, a space follows."""
        broken = "De netwerk-\nen informatiebeveiliging wordt geregeld."
        for other in ("De netwerk- en informatiebeveiliging wordt geregeld.", "De netwerk\u2011 en informatiebeveiliging wordt geregeld."):
            for left, right in ((broken, other), (other, broken)):
                with self.subTest(left=left):
                    result = one(left, right)
                    self.assertEqual((result.identical, result.line_ends), (True, 1))
        # without a hyphen on the other side they differ in a hyphen and a space: no change, and not read from the line end
        result = one(broken, "De netwerk en informatiebeveiliging wordt geregeld.")
        self.assertEqual((result.identical, result.line_ends), (True, 0))

    def test_hanging_hyphen_whose_words_come_back_later_in_the_paragraph(self):
        """Found in 56K1766: "inlichtingen-" / "en veiligheidsdiensten" at a line end, and the same words again further on.
        Read the other way the line end is "inlichtingen- en", space included, so it is the same place whichever version
        is named first."""
        broken = ("De regeling van de inlichtingen-\nen veiligheidsdiensten, namelijk de burgerlijke inlichtingen- en\n"
                  "veiligheidsdienst;")
        other = "De regeling van de\ninlichtingen- en veiligheidsdiensten;"
        gone = ", namelijk de burgerlijke inlichtingen- en veiligheidsdienst"
        for left, right, op in ((broken, other, "delete"), (other, broken, "insert")):
            with self.subTest(left=left):
                row = one(left, right).rows[0]
                self.assertEqual((row.kind, row.line_ends), ("changed", 1))
                self.assertEqual([(s.op, s.text) for s in row.segments if s.op != "equal"], [(op, gone)])
                self.assertEqual((row.left_text, row.right_text), (flow(left), flow(right)))  # the page shows "inlichtingen-en" as stored

    def test_same_result_whichever_version_is_named_first(self):
        """Found in review: where a word with a hanging hyphen stands several times and the two printings break the
        line at another of them, a break was read in one direction and not in the other (unchanged one way, reworded
        the other). The two are now aligned in both orders and the alignment that leaves fewer words apart is taken."""
        cases = (("netwerk- netwerk-\nnetwerk-", "netwerk-\nnetwerk- netwerk-"),
                 ("uit niet-\nniet- niet- informatie en voer", "uit\u00ad\nniet- niet-\nniet- informatie\nen voer"),
                 ("De netwerk-\nen informatiebeveiliging, de netwerk- en\ninformatiesystemen en de netwerk-\nen andere diensten.",
                  "De netwerk- en informatiebeveiliging, de netwerk-\nen informatiesystemen en de\nnetwerk- en andere diensten."))
        for left, right in cases:
            with self.subTest(left=left):
                there, back = one(left, right), one(right, left)
                self.assertEqual((there.counts["equal"], there.counts["changed"], there.line_ends), (back.counts["equal"], back.counts["changed"], back.line_ends))
        there = one(*cases[2])
        self.assertEqual((there.identical, there.line_ends), (True, 3))  # two line ends in one printing, one in the other

    def test_many_printings_of_the_same_words_compare_alike_in_both_directions(self):
        """A drawn sample of paragraphs printed twice with other line ends, half of them with one word replaced: the
        kind of the row and the number of words set aside never depend on the direction, each side is shown as it is
        printed, and a replaced word is never set aside."""
        import random

        draw = random.Random(2026)
        words = ["de", "wet", "netwerk-", "en", "informatie", "niet-", "roker", "e-mail", "uit", "voer", "discrimi", "nerende", "discriminerende",
                 "rechten", "recht", "maatregel", "regel", "bis", "of", "transmissie-", "10-12", "Koning", "non-", "non", "netwerken"]

        def lines(chosen: list[str]) -> str:
            out, line = [], ""
            for word in chosen:
                turn = draw.random()
                if turn < 0.25 and len(word) > 3 and word.isalpha():  # the word broken at a line end, three ways
                    cut = draw.randint(1, len(word) - 2)
                    out.append(f"{line} {word[:cut]}".strip() + draw.choice(["\u00ad", "\u2011", "-"]))
                    line = word[cut:]
                elif turn < 0.5 and line:
                    out.append(line)
                    line = word
                else:
                    line = f"{line} {word}".strip()
            return "\n".join(out + [line])

        squeezed = lambda text: "".join(text.split())  # noqa: E731
        set_aside = 0
        for n in range(1500):
            base = [draw.choice(words) for _ in range(draw.randint(2, 12))]
            other, replaced = list(base), False
            if n % 2:
                at, word = draw.randrange(len(other)), draw.choice(words)
                replaced, other[at] = key(word) != key(other[at]), word
            left, right = printed("a", lines(base)), printed("b", lines(other))
            there, back = _paired(left, right), _paired(right, left)
            with self.subTest(left=left[2], right=right[2]):
                self.assertEqual((there.kind, there.line_ends), (back.kind, back.line_ends))
                self.assertEqual((there.left_text, there.right_text), (left[1], right[1]))
                if there.kind == "changed":  # what is marked is the later version's own words, and what is struck the earlier one's
                    self.assertEqual(squeezed("".join(s.text for s in there.segments if s.op != "delete")), squeezed("".join(tokens(right[1]))))
                    self.assertEqual([squeezed(s.text) for s in there.segments if s.op == "delete"], [squeezed(s.text) for s in back.segments if s.op == "insert"])
                self.assertFalse(replaced and there.kind == "equal")
            set_aside += there.line_ends
        self.assertGreater(set_aside, 300)  # the sample does exercise the rule

    def test_reading_that_does_not_make_the_place_equal_is_given_up(self):
        """The other version holds the joined word, but elsewhere: the broken word stays a difference and nothing is counted."""
        for left, right in (("De discrimi\u00ad\nnerende regel geldt.", "De regel geldt voor discriminerende zaken."),
                            ("De netwerk-\nen regel geldt hier voor iedereen.", "De regel geldt hier voor iedereen, ook netwerk- en andere.")):
            for a, b in ((left, right), (right, left)):
                with self.subTest(left=a):
                    result = one(a, b)
                    self.assertEqual((result.counts["changed"], result.line_ends), (1, 0))
                    plain = compare([("a", flow(a))], [("b", flow(b))])  # exactly the comparison made without the stored lines
                    self.assertEqual([(s.op, s.text) for s in result.rows[0].segments], [(s.op, s.text) for s in plain.rows[0].segments])

    def test_compounds_need_no_reading_of_the_line_end(self):
        same = (("Een niet-\ndiscriminerende maatregel.", "Een niet-discriminerende maatregel."),  # read as one word already
                ("De vice-\neersteminister beslist.", "De vice-eersteminister beslist."),
                ("Un e-mail est envoyé,\nc'est-à-dire un courriel.", "Un e-mail est envoyé, c'est-à-dire\nun courriel."))
        for left, right in same:
            with self.subTest(left=left):
                result = one(left, right)
                self.assertEqual((result.identical, result.line_ends), (True, 0))  # equal as before: nothing was set aside
        spaced = (("Een niet-\ndiscriminerende maatregel.", "Een niet discriminerende maatregel."),
                  ("Een e-\nmail wordt verzonden.", "Een e mail wordt verzonden."),
                  ("Un courriel, c'est-\nà-dire un e-mail.", "Un courriel, c'est à dire un e-mail."),
                  ("De vice-\neersteminister beslist.", "De vice eersteminister beslist."),
                  ("Het recht van de Unie\u2011\nRecht en plicht.", "Het recht van de UnieRecht en plicht."))
        for left, right in spaced:  # a hyphen and a space apart, neither of which is a change; nothing is read from the line end
            with self.subTest(left=left):
                result = one(left, right)
                self.assertEqual((result.identical, result.line_ends), (True, 0))

    def test_broken_word_beside_a_change_of_wording(self):
        result = one("De discrimi\u00ad\nnerende maatregel geldt dertig dagen.", "De discriminerende maatregel geldt zestig dagen.")
        row = result.rows[0]
        self.assertEqual((row.kind, row.line_ends, result.line_ends), ("changed", 1, 1))
        self.assertEqual([(s.op, s.text) for s in row.segments if s.op != "equal"], [("delete", "dertig"), ("insert", "zestig")])
        self.assertEqual("".join(s.text for s in row.segments if s.op != "delete"), "De discriminerende maatregel geldt zestig dagen.")
        self.assertEqual(ops("a b", "a c"), [("equal", "a "), ("delete", "b"), ("insert", "c")])  # diff_words without lines is unchanged

    def test_word_broken_in_both_versions_at_another_place(self):
        result = one("De dis\u00ad\ncriminerende maatregel.", "De discrimi\u2011\nnerende maatregel.")
        self.assertEqual((result.identical, result.line_ends), (True, 2))  # one line end on each side

    def test_word_broken_across_two_blocks(self):
        left = normalise_paragraphs([printed("a", "De wet verbiedt elke discrimi\u00ad"), printed("b", "nerende maatregel.")])
        self.assertEqual([(anchor, text) for anchor, text, _ in left], [("a", "De wet verbiedt elke discrimi\u00ad nerende maatregel.")])
        result = compare(left, [("c", "De wet verbiedt elke discriminerende maatregel.")])
        self.assertEqual((result.identical, result.line_ends), (True, 1))

    def test_renumbered_article_with_a_broken_word_is_still_only_renumbered(self):
        result = one("Art. 3\nDe discriminerende maatregel is verboden.", "Art. 4 (vroeger art. 3)\nDe discrimi\u00ad\nnerende maatregel is verboden.")
        row = result.rows[0]
        self.assertEqual((row.kind, row.line_ends, row.renumbered), ("changed", 1, True))
        other = one("Art. 3\nDe discriminerende maatregel is verboden.", "Art. 4 (vroeger art. 3)\nDe discrimi\u00ad\nnerende maatregel is toegestaan.")
        self.assertEqual((other.rows[0].line_ends, other.rows[0].renumbered), (1, False))
        plain = compare([("a", "Art. 3 De wet treedt in werking.")], [("b", "Art. 4 (vroeger art. 3) De wet treedt in werking.")])
        self.assertTrue(plain.rows[0].renumbered)


class StoredLinesTests(SimpleTestCase):
    """A detected version leaves out the royal formula and the closing line a block runs into its article; the lines of
    what is left are still needed, because the first block of a government bill is where headings run together."""

    BLOCK = "FILIP,\nKoning der Belgen,\nOnze groet.\nHOOFDSTUK 1\nAlgemene bepaling\nArtikel 1\nDeze wet regelt een aan-\ngelegenheid.\nGegeven te Brussel, 2 mei 2024"

    def test_lines_of_a_part_of_a_block(self):
        part = "HOOFDSTUK 1 Algemene bepaling Artikel 1 Deze wet regelt een aan-gelegenheid."
        lines = lines_of(self.BLOCK, part)
        self.assertEqual(lines, "HOOFDSTUK 1\nAlgemene bepaling\nArtikel 1\nDeze wet regelt een aan-\ngelegenheid.")
        self.assertEqual(flow(lines), part)
        self.assertEqual(lines_of("Onze groet. Artikel 1\nDeze wet regelt iets.", "Artikel 1 Deze wet regelt iets."), "Artikel 1\nDeze wet regelt iets.")  # cut inside a line
        self.assertEqual(lines_of(self.BLOCK, flow(self.BLOCK)), "\n".join(self.BLOCK.split("\n")))  # the whole block

    def test_part_that_cannot_be_placed_comes_back_on_one_line(self):
        for block, part in (("Art. 2\nDe wet.\nArt. 2\nDe wet.", "Art. 2 De wet."),  # stands twice
                            (self.BLOCK, "Dit staat er niet"), (self.BLOCK, "")):
            with self.subTest(part=part):
                self.assertEqual(lines_of(block, part), part)


class HeadingLineTests(SimpleTestCase):
    """Found in 56K1754: the bill as introduced stores "HOOFDSTUK 1 / Algemene bepaling / Artikel 1 / Deze wet ..." as
    one block, the adopted text sets each apart. The lines of the block show where the headings are."""

    GLUED = "HOOFDSTUK 1\nAlgemene bepaling\nArtikel 1\nDeze wet regelt een aangelegenheid\nals bedoeld in artikel 74 van de Grondwet."
    APART = [("q1", "HOOFDSTUK 1"), ("q2", "Algemene bepaling"), ("q3", "Artikel 1"), ("q4", "Deze wet regelt een aangelegenheid als bedoeld in artikel 74 van de Grondwet.")]

    def test_block_is_cut_at_its_heading_lines(self):
        cut = cut_headings([printed("p1", self.GLUED)])
        self.assertEqual([(anchor, text) for anchor, text, _ in cut],
                         [("p1", "HOOFDSTUK 1"), ("p1", "Algemene bepaling"), ("p1", "Artikel 1 Deze wet regelt een aangelegenheid als bedoeld in artikel 74 van de Grondwet.")])
        self.assertEqual("\n".join(lines for _, _, lines in cut), self.GLUED)  # every line is kept, in order
        result = compare(normalise_paragraphs([printed("p1", self.GLUED)]), normalise_paragraphs(self.APART))
        self.assertEqual((result.identical, result.counts["equal"]), (True, 2))  # the division with its title, the article
        self.assertEqual([r.left_ref for r in result.rows], ["p1", "p1"])  # every piece is cited by the block it stands in
        uncut = compare(normalise_paragraphs([("p1", flow(self.GLUED))]), normalise_paragraphs(self.APART))  # a release holds no lines
        self.assertFalse(uncut.identical)

    def test_french_forms(self):
        glued = "sur les écrits bancaires.\nCHAPITRE 1ER\nDisposition générale\nArticle 1er\nLa présente loi règle une matière.\nSection 1re\nChamp d'application\nArt. 2\nLa loi s'applique."
        self.assertEqual([text for _, text, _ in cut_headings([printed("p1", glued)])],
                         ["sur les écrits bancaires.", "CHAPITRE 1ER", "Disposition générale", "Article 1er La présente loi règle une matière.", "Section 1re",
                          "Champ d'application", "Art. 2 La loi s'applique."])

    def test_division_heading_with_the_note_of_its_former_number(self):
        """Found in legislature 56: an adopted text prints "HOOFDSTUK 9 (VROEGER HOOFDSTUK 5)" above the title of the chapter."""
        glued = "De wet treedt in werking.\nHOOFDSTUK 9 (VROEGER HOOFDSTUK 5)\nSlotbepalingen\nArt. 30 (vroeger art. 12)\nDe Koning bepaalt de datum."
        self.assertEqual([text for _, text, _ in cut_headings([printed("p1", glued)])],
                         ["De wet treedt in werking.", "HOOFDSTUK 9 (VROEGER HOOFDSTUK 5)", "Slotbepalingen", "Art. 30 (vroeger art. 12) De Koning bepaalt de datum."])
        french = "CHAPITRE 3/1 (NOUVEAU)\nDispositions finales\nTITRE II (ANCIEN TITRE Ier)\nEntrée en vigueur"
        self.assertEqual([text for _, text, _ in cut_headings([printed("p1", french)])],
                         ["CHAPITRE 3/1 (NOUVEAU)", "Dispositions finales", "TITRE II (ANCIEN TITRE Ier)", "Entrée en vigueur"])

    def test_what_is_not_a_heading_line_is_left_alone(self):
        for lines in ("De straf is die bedoeld in\nartikel 8.",  # a reference at the end of a sentence
                      "In afwijking van het bepaalde in\nArtikel 8\nvan dezelfde wet wordt opgeheven.",  # the sentence runs on
                      "een strafbaar feit bedoeld in boek II, titel 4,\nHoofdstuk 1",  # the line before it is left open
                      "de woorden “titel 4,\nhoofdstuk 1”;", "Artikel 1 van de wet\nwordt opgeheven.", "Een zin.\nNog een zin op de volgende regel."):
            with self.subTest(lines=lines):
                self.assertEqual(cut_headings([printed("p1", lines)]), [printed("p1", lines)])
        pair = [("p1", "HOOFDSTUK 1 Algemene bepaling")]  # no stored lines: nothing can be told
        self.assertEqual(cut_headings(pair), pair)


OLD_FR = ["Article 2", "Le ministre décide dans les trente jours", "qui suivent la demande.", "Article 3", "La loi entre en vigueur le jour de sa publication."]
OLD_NL = ["Artikel 2", "De minister beslist binnen dertig dagen", "na de aanvraag.", "Artikel 3", "De wet treedt in werking op de dag van de publicatie."]
NEW_FR = ["Article 2", "Le ministre compétent décide dans les soixante", "jours qui suivent la demande.", "Article 3", "La loi entre en vigueur le jour de sa publication."]
NEW_NL = ["Artikel 2", "De bevoegde minister beslist binnen zestig", "dagen na de aanvraag.", "Artikel 3", "De wet treedt in werking op de dag van de publicatie."]
GAPS = (0, 2, 3)
BILL = pdf([two_columns(OLD_FR, OLD_NL, gap_after=GAPS)])
ADOPTED = pdf([two_columns(NEW_FR, NEW_NL, gap_after=GAPS)])
POINTER = pdf([two_columns(["Le texte adopté est identique au texte", "(DOC 55 9999/002, p. 1) de la commission."],
                           ["De aangenomen tekst is dezelfde als de tekst", "(DOC 55 9999/002, blz. 1) van de commissie."])])


def source(number, name):
    return f"""
[[source]]
kind = "pdf"
document = "{number}"
url = "https://www.dekamer.be/FLWB/PDF/55/9999/55K9999{number}.pdf"
file = "{name}"
retrieved_at = 2026-12-02T10:00:00Z
"""


STAGES = """
[[text_stage]]
key = "bill"
label = "Bill as introduced"
document = "001"
from_anchor = "p1-1"
to_anchor = "p1-8"
[[text_stage]]
key = "committee"
label = "Text adopted in committee"
document = "002"
from_anchor = "p1-1"
to_anchor = "p1-8"
[[text_stage]]
key = "plenary"
label = "Text adopted in plenary"
document = "003"
same_as = "committee"
evidence_anchor = "p1-2"
"""


def case(stages=STAGES):
    c = CaseDir(fiche(), source("001", "bill.pdf") + source("002", "adopted.pdf") + source("003", "pointer.pdf") + stages)
    for name, raw in (("bill.pdf", BILL), ("adopted.pdf", ADOPTED), ("pointer.pdf", POINTER)):
        (c.root / name).write_bytes(raw)
    return c


class StageTests(ImportBase):
    def test_stages_and_comparison_page(self):
        import_case(case().manifest(), offline=True)
        bill, committee, plenary = TextStage.objects.all()
        self.assertEqual(bill.languages(), ["nl", "fr"])
        self.assertEqual([t for _, t in bill.paragraphs("nl")][1], "De minister beslist binnen dertig dagen na de aanvraag.")
        self.assertEqual(plenary.paragraphs("fr"), committee.paragraphs("fr"))
        html = self.client.get("/d/55K9999/compare/?from=bill&to=committee&lang=nl").content.decode()
        for part in ("1 paragraph changed, 0 moved, 0 added, 0 removed, 1 unchanged", "<ins><span class=\"vh\" lang=\"en\">added: </span>bevoegde ",
                     "<del><span class=\"vh\" lang=\"en\">removed: </span>dertig", "zestig", 'lang="nl" class="diff"', "htmx.min.js",
                     "/d/55K9999/doc/001/#p1-", "/d/55K9999/doc/002/#p1-", "an editor's choice"):
            self.assertIn(part, html)
        default = self.client.get("/d/55K9999/compare/").content.decode()
        self.assertIn("Bill as introduced → Text adopted in plenary", default)
        fr = self.client.get("/d/55K9999/compare/?from=bill&to=committee&lang=fr").content.decode()
        self.assertIn("compétent ", fr)
        self.assertNotIn("bevoegde", fr)

    def set_lines(self, key, starts, lines):
        """Give one stored Dutch block of a version other printed lines, as another printing of the PDF would."""
        stage = TextStage.objects.get(key=key)
        block = TextBlock.objects.get(doc_text__document=stage.document, language="nl", text__startswith=starts)
        TextBlock.objects.filter(pk=block.pk).update(text=lines)
        return stage, block

    def test_word_broken_at_a_line_end_is_not_marked_and_is_counted_on_the_page(self):
        import_case(case().manifest(), offline=True)
        url = "/d/55K9999/compare/?from=bill&to=committee&lang=nl"
        self.assertNotIn("broken at the end of a line", self.client.get(url).content.decode())
        stage, block = self.set_lines("committee", "De wet treedt in werking", "De wet treedt in wer\u00ad\nking op de dag van de publicatie.")
        html = self.client.get(url).content.decode()
        self.assertIn("1 paragraph changed, 0 moved, 0 added, 0 removed, 1 unchanged", html)  # as before: the broken word is no change
        self.assertIn("1 word broken at the end of a line in one version and printed whole in the other is not marked as a difference", html)
        rows = html.split('class="diff"')[1].split("</div>")[0]
        self.assertIn('<p class="row-equal">Artikel 3 De wet treedt in wer\u00ad king op de dag van de publicatie.', rows)  # not marked, and shown as printed
        self.assertEqual(rows.count("<ins>") + rows.count("<del>"), 3)  # only "bevoegde" and "dertig" -> "zestig" of the other article
        self.assertEqual([t for _, t in stage.paragraphs("nl")][-1], "De wet treedt in wer\u00ad king op de dag van de publicatie.")  # stored text as printed

    def test_page_states_what_is_read_from_line_ends_and_what_is_still_shown_as_a_change(self):
        import_case(case().manifest(), offline=True)
        note = self.client.get("/d/55K9999/compare/?from=bill&to=committee&lang=nl").content.decode().split('class="diff"')[1]
        for limit in ("A word broken at the end of a printed line", "is compared as the other version prints it",
                      "a line that holds only the number of an article, chapter, title, section or book is taken as a heading of its own",
                      "where the stored text shows the line ends", "both versions appear as printed, hyphens included",
                      "Still shown as a change although the wording is the same: several paragraphs, a list or a quoted text that one printing stores as one block "
                      "and the other as several, and a paragraph cut by a page break where the software cannot tell that it goes on.", "Notes printed at the foot of a page are left out of both versions where the software recognised them",
                      "Measured on the 350 comparisons of legislature 56 in December 2026, when many paragraphs cut by a page break were still among them: at least 255 of the 13,436 Dutch and 183 of the 13,112 French paragraphs"):
            with self.subTest(limit=limit):
                self.assertIn(limit, note)

    def test_heading_printed_inside_a_block_is_set_apart_and_counted_on_the_page(self):
        import_case(case().manifest(), offline=True)
        url = "/d/55K9999/compare/?from=bill&to=committee&lang=nl"
        _, heading = self.set_lines("bill", "Artikel 2", "HOOFDSTUK 1\nAlgemene bepaling\nArtikel 2\nDe minister beslist binnen dertig dagen\nna de aanvraag.")
        TextBlock.objects.filter(doc_text=heading.doc_text, language="nl", text__startswith="De minister beslist").delete()
        self.set_lines("committee", "Artikel 2", "HOOFDSTUK 1\nAlgemene bepaling\nArtikel 2")
        html = self.client.get(url).content.decode()
        self.assertIn("1 paragraph changed, 0 moved, 0 added, 0 removed, 2 unchanged", html)
        self.assertIn("in 4 places a block was divided at a heading printed inside it", html)
        self.assertIn("Both versions are shown as printed", html)

    def test_page_offers_the_optional_island_and_works_without_it(self):
        from django.contrib.staticfiles import finders

        import_case(case().manifest(), offline=True)
        html = self.client.get("/d/55K9999/compare/?from=bill&to=committee&lang=nl").content.decode()
        self.assertIn('<div id="compare-tools"></div>', html)  # empty until the script fills it
        self.assertIn("reader/island/compare-island.js", html)
        self.assertIn('<button type="submit">Compare</button>', html)  # the form works without any script
        self.assertNotIn("<script>", html)  # no inline script: the content security policy would block it
        for name in ("reader/island/compare-island.js", "reader/vendor/htmx.min.js"):
            self.assertIsNotNone(finders.find(name), name)

    def test_block_of_undetermined_language_is_part_of_every_language(self):
        from legislation.models import TextBlock

        import_case(case().manifest(), offline=True)
        bill = TextStage.objects.get(key="bill")
        before = len(bill.paragraphs("nl"))
        block = TextBlock.objects.filter(doc_text__document=bill.document, language="fr", role="body").first()
        TextBlock.objects.filter(pk=block.pk).update(language="und")
        self.assertEqual(len(bill.paragraphs("nl")), before + 1)
        self.assertIn(block.anchor, [a for a, _ in bill.paragraphs("fr")])

    def test_htmx_gets_the_explanation_and_the_new_language_list(self):
        import_case(case().manifest(), offline=True)
        hx = {"HX-Request": "true"}
        bad = self.client.get("/d/55K9999/compare/?from=bill&to=committee&lang=de", headers=hx)
        self.assertEqual(bad.status_code, 200)  # HTMX would not show a 404 body
        self.assertContains(bad, "no text in that language")
        self.assertContains(bad, '<select id="lang" name="lang" hx-swap-oob="true">')
        self.assertEqual(self.client.get("/d/55K9999/compare/?from=bill&to=committee&lang=de").status_code, 404)
        self.assertNotContains(self.client.get("/d/55K9999/compare/?from=bill&to=committee&lang=nl"), "hx-swap-oob")

    def test_missing_anchor_is_explained_not_a_crash(self):
        from legislation.models import TextBlock

        import_case(case().manifest(), offline=True)
        bill = TextStage.objects.get(key="bill")
        TextBlock.objects.filter(doc_text__document=bill.document, anchor=bill.to_anchor).delete()
        self.assertContains(self.client.get("/d/55K9999/compare/?from=bill&to=committee"), "can no longer be located", status_code=404)

    def test_pointer_stage_says_so_instead_of_comparing(self):
        import_case(case().manifest(), offline=True)
        html = self.client.get("/d/55K9999/compare/?from=committee&to=plenary&lang=nl").content.decode()
        self.assertIn("the same text by the document's own statement", html)
        self.assertIn("/d/55K9999/doc/003/#p1-2", html)
        self.assertNotIn("<ins>", html)

    def test_htmx_request_gets_only_the_result(self):
        import_case(case().manifest(), offline=True)
        resp = self.client.get("/d/55K9999/compare/?from=bill&to=committee&lang=nl", headers={"HX-Request": "true"})
        html = resp.content.decode()
        self.assertTrue(html.lstrip().startswith("<h2>"))
        self.assertNotIn("<html", html)
        self.assertIn("HX-Request", resp["Vary"])

    def test_unknown_version_or_language_and_no_stages(self):
        import_case(case().manifest(), offline=True)
        resp = self.client.get("/d/55K9999/compare/?from=nope&to=bill")
        self.assertEqual(resp.status_code, 404)
        self.assertContains(resp, "not known for this dossier", status_code=404)
        self.assertContains(self.client.get("/d/55K9999/compare/?lang=de"), "no text in that language", status_code=404)
        TextStage.objects.all().delete()
        self.assertContains(self.client.get("/d/55K9999/compare/"), "No two versions of this text have been identified")

    def test_bad_stage_declarations_stop_the_import(self):
        cases = [
            (STAGES.replace('to_anchor = "p1-8"\n[[text_stage]]\nkey = "committee"', 'to_anchor = "p9-9"\n[[text_stage]]\nkey = "committee"'), "is not a run of blocks"),
            (STAGES.replace('key = "committee"', 'key = "bill"'), "used twice"),
            (STAGES.replace('same_as = "committee"', 'same_as = "later"'), "not declared before it"),
            (STAGES.replace('evidence_anchor = "p1-2"', 'evidence_anchor = "p1-1"\nfrom_anchor = "p1-1"'), "takes same_as + evidence_anchor"),
            (STAGES.replace('same_as = "committee"', 'same_as = "bill"'), "does not refer to document 001"),
            (STAGES.replace('document = "002"', 'document = "007"'), "document 007 has no imported text"),
        ]
        for stages, message in cases:
            with self.subTest(message=message), self.assertRaisesMessage(ImportErrorReport, message):
                import_case(case(stages).manifest(), offline=True)
        self.assertEqual(TextStage.objects.count(), 0)
