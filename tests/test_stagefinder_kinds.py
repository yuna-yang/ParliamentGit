"""Main documents of other kinds than a bill or a resolution, the tables behind a budget, and the code of a refusal."""
from django.test import SimpleTestCase

from crosscheck.rules.bounds import REASONS
from legislation import stagefinder
from legislation.stagefinder import NotFound, _signatures, find_in_adopted, find_in_main

from .test_stagefinder import blocks, span

ARTICLES = [(3, "nl", "Artikel 1"), (3, "fr", "Article 1er"), (3, "nl", "Deze tekst regelt iets."), (3, "fr", "Ce texte règle quelque chose."),
            (3, "nl", "Art. 2"), (3, "fr", "Art. 2"), (3, "nl", "Zij treedt in werking in 2026."), (3, "fr", "Elle entre en vigueur en 2026.")]
TEXT = [text for _, _, text in ARTICLES]
SIGNED = [(4, "nl", "8 januari 2025"), (4, "fr", "8 janvier 2025"), (4, "und", "Ann Example (N-VA)")]


class ProposalTests(SimpleTestCase):
    def found(self, bl, kind):
        return span(find_in_main(bl, kind), bl)

    def test_a_proposal_to_change_the_rules(self):  # 56K0637001
        bl = blocks((1, "nl", "VOORSTEL TOT WIJZIGING VAN HET REGLEMENT"), (2, "nl", "TOELICHTING"), (3, "nl", "VOORSTEL"), (3, "fr", "PROPOSITION"), *ARTICLES, *SIGNED,
                    (5, "und", "TABEL | TABLEAU"), (5, "nl", "Artikel 1"))
        self.assertEqual(self.found(bl, "VOORSTEL REGLEMENT - KAMER"), TEXT)
        self.assertEqual(self.found(bl, "VOORSTEL ONDERZOEKSCOMMISSIE - KAMER"), TEXT)  # 56K0228001 has the same heading

    def test_the_text_before_the_signatures_is_the_proposal_and_not_a_second_one_behind_them(self):  # 56K1634001
        second = [(9, "nl", "VOORSTEL"), (9, "fr", "PROPOSITION"), (9, "nl", "HOOFDSTUK 1"), (9, "fr", "CHAPITRE 1ER"), (9, "nl", "Het verslag."), (9, "fr", "Le compte rendu.")]
        bl = blocks((1, "nl", "VOORSTEL TOT WIJZIGING VAN HET REGLEMENT"), (3, "nl", "VOORSTEL"), (3, "fr", "PROPOSITION"), *ARTICLES, *SIGNED,
                    (5, "nl", "VOORSTEL"), (5, "fr", "PROPOSITION"), (5, "nl", "tot vervanging van het reglement"), (5, "nl", "TOELICHTING"), *second)
        self.assertEqual(self.found(bl, "VOORSTEL REGLEMENT - KAMER"), TEXT)

    def test_a_bracket_printed_twice_in_the_signatures(self):  # 56K1364001, 56K0193001
        bl = blocks((1, "nl", "WETSVOORSTEL"), (3, "nl", "WETSVOORSTEL"), *ARTICLES, (4, "nl", "29 augustus 2024"), (4, "fr", "29 août 2024"), (4, "nl", "Ann Example (cd&v) Bea Sample (cd&v)) Carl Voorbeeld (N-VA) Dora Exemple (PS)"))
        self.assertEqual(self.found(bl, "WETSVOORSTEL - KAMER"), TEXT)

    def test_names_with_a_misprint_are_signatures(self):  # 56K0160001, 56K1120001, 56K0040001, 56K0599001
        for names in ("Ann Example (PS)\nBea Sample (PS)#", "Ann Example (cd&v)\nBea Sample (cd&v", "Ann Example (Ecolo-Groen)\nBea Van der Sample Ecolo-Groen)\nCarl Voorbeeld (Ecolo-Groen)"):
            with self.subTest(names):
                bl = blocks((1, "nl", "WETSVOORSTEL"), (3, "nl", "WETSVOORSTEL"), *ARTICLES, (4, "nl", "10 juli 2024"), (4, "fr", "10 juillet 2024"), (4, "nl", names))
                self.assertEqual(self.found(bl, "WETSVOORSTEL - KAMER"), TEXT)

    def test_lines_with_a_bracket_that_are_no_names(self):
        for text in ("De Koning (bis)\nkan het bedrag aanpassen (jaarlijks", "1° het bedrag (euro)\n2° de datum (dag"):
            with self.subTest(text):
                bl = blocks((1, "nl", "WETSVOORSTEL"), (3, "nl", "WETSVOORSTEL"), *ARTICLES, (4, "nl", text))
                self.assertEqual(self.found(bl, "WETSVOORSTEL - KAMER")[-1], text)

    def test_a_misprinted_name_counts_only_under_a_date_and_beside_a_right_one(self):
        museums = "Koninklijk Museum voor Midden-Afrika (Tervuren)\nKoninklijke Bibliotheek van België (Brussel"
        self.assertEqual(self.found(blocks((1, "nl", "WETSVOORSTEL"), (3, "nl", "WETSVOORSTEL"), *ARTICLES, (4, "nl", museums)), "WETSVOORSTEL - KAMER")[-1], museums)
        self.assertFalse(_signatures(blocks((1, "nl", "Ann Example (PS\nBea Sample (PS"))[0]))
        self.assertFalse(_signatures(blocks((1, "nl", "Ann Example (PS)\nBedrag van 300 euro (netto"))[0]))

    def test_a_date_with_a_comma(self):  # 56K1321001
        bl = blocks((1, "nl", "WETSVOORSTEL"), (3, "nl", "WETSVOORSTEL"), *ARTICLES, (4, "nl", "15 januari 2026,"), (4, "fr", "15 janvier 2026"), (4, "nl", "Ann Example (N-VA)"))
        self.assertEqual(self.found(bl, "WETSVOORSTEL - KAMER"), TEXT)

    def test_a_long_list_of_names_is_read_at_once(self):
        names = " ".join(f"Ann Example{n} (cd&v)" for n in range(60)) + " en"  # a pattern that tries every split never ends
        bl = blocks((1, "nl", "WETSVOORSTEL"), (3, "nl", "WETSVOORSTEL"), *ARTICLES, (4, "nl", "29 augustus 2024"), (4, "nl", names))
        self.assertEqual(self.found(bl, "WETSVOORSTEL - KAMER")[-1], names)

    def test_the_last_french_paragraph_between_the_two_dates_is_text(self):  # 56K1265001, 56K1112001, 56K1341001
        bl = blocks((1, "nl", "WETSVOORSTEL"), (3, "nl", "WETSVOORSTEL"), *ARTICLES[:-1], (4, "nl", "30 september 2025"), ARTICLES[-1], (4, "fr", "30 septembre 2025"), (4, "nl", "Ann Example (VB)"))
        self.assertEqual(self.found(bl, "WETSVOORSTEL - KAMER"), [*TEXT[:-1], "30 september 2025", TEXT[-1]])
        one = blocks((1, "nl", "WETSVOORSTEL"), (3, "nl", "WETSVOORSTEL"), *ARTICLES[:-1], (4, "nl", "30 april 2026"), ARTICLES[-1], (4, "nl", "Ann Example (VB)"))  # 56K1577001 prints one date
        self.assertEqual(self.found(one, "WETSVOORSTEL - KAMER"), [*TEXT[:-1], "30 april 2026", TEXT[-1]])
        self.assertEqual(stagefinder.own_text("30 september 2025", True), "")  # the date is dropped where the text is read per language

    def test_a_french_date_with_its_article(self):  # 56K0355001
        bl = blocks((1, "nl", "WETSVOORSTEL"), (3, "nl", "WETSVOORSTEL"), *ARTICLES, (4, "nl", "26 september 2024"), (4, "fr", "Le 26 septembre 2024"), (4, "und", "Ann Example (DéFI)"))
        self.assertEqual(self.found(bl, "WETSVOORSTEL - KAMER"), TEXT)

    def test_an_explanatory_text_that_closes_with_its_own_date_is_not_the_proposal(self):
        for more in ([], [(2, "nl", "Dames en Heren, dit voorstel is nodig.")] * 14):
            bl = blocks((1, "nl", "WETSVOORSTEL"), (2, "nl", "WETSVOORSTEL"), (2, "nl", "TOELICHTING"), *more, *SIGNED, (3, "nl", "WETSVOORSTEL"), *ARTICLES, *SIGNED)
            self.assertEqual(self.found(bl, "WETSVOORSTEL - KAMER"), TEXT)

    def test_a_declaration_of_revision(self):  # 56K0558001
        article = [(5, "nl", "Enig artikel"), (5, "fr", "Article unique"), (5, "nl", "Er bestaat grond tot herziening."), (5, "fr", "Il y a lieu à révision.")]
        for dutch, french in (("VOORSTEL VAN VERKLARING", "PROPOSITION DE DÉCLARATION"), ("VOORSTEL TOT HERZIENING", "PROPOSITION DE RÉVISION"), ("VOORSTEL", "PROPOSITION"),
                              ("VOORSTEL TOT HERZIENING VAN DE GRONDWET", "PROPOSITION DE RÉVISION DE LA CONSTITUTION")):
            with self.subTest(dutch):
                bl = blocks((1, "nl", dutch), (5, "nl", dutch), (5, "fr", french), *article, *SIGNED)
                self.assertEqual(self.found(bl, "VOORSTEL TOT HERZIENING - KAMER"), [text for _, _, text in article])

    def test_a_budget_is_read_as_a_government_bill(self):  # 56K0450001
        bl = blocks((1, "nl", "WETSONTWERP"), (2, "nl", "WETSONTWERP"), (2, "fr", "PROJET DE LOI"), (2, "nl", "FILIP, Koning der Belgen,"), *ARTICLES,
                    (4, "nl", "Gegeven te Brussel, 28 oktober 2024."), (4, "fr", "Donné à Bruxelles, le 28 octobre 2024."), (4, "nl", "FILIP"), (5, "nl", "TABEL 1"), (5, "und", "12.000"))
        self.assertEqual(self.found(bl, "BEGROTING - KAMER"), TEXT)

    def test_a_bill_sent_by_the_senate(self):  # 56K0953001
        bl = blocks((1, "nl", "WETSONTWERP"), (1, "fr", "PROJET DE LOI"), (2, "nl", "Afkortingen"), *ARTICLES, (3, "nl", "Brussel, 20 juni 2025"),
                    (3, "fr", "Bruxelles, le 20 juin 2025"), (3, "nl", "De voorzitter van de Senaat,"))
        self.assertEqual(self.found(bl, "OVERGEZONDEN ONTWERP"), TEXT)
        self.assertEqual(find_in_main(bl, "OVERGEZONDEN ONTWERP").label, "Text sent by the Senate")
        with self.assertRaisesMessage(NotFound, "no first article"):
            find_in_main(blocks((1, "nl", "Artikel 1"), (2, "nl", "Afkortingen")), "OVERGEZONDEN ONTWERP")


class ReportTests(SimpleTestCase):
    KIND = "VERSLAG - KAMER"
    HEAD = [(1, "nl", "VOORSTEL VAN RESOLUTIE"), (3, "nl", "I. — PROCEDURE"), (3, "fr", "I. — PROCÉDURE"), (3, "nl", "De commissie gaat uit van een basistekst.")]
    BODY = [(3, "nl", "A. gelet op iets;"), (3, "fr", "A. vu quelque chose;"), (3, "nl", "II. – de Staten die iets doen;"), (3, "nl", "III. – VERZOEKT DE REGERING:"), (3, "nl", "1. vraagt iets."), (3, "fr", "1. demande quelque chose.")]
    NEXT = [(4, "nl", "II. — ALGEMENE BESPREKING"), (4, "fr", "II. — DISCUSSION GÉNÉRALE"), (4, "nl", "Een lid vraagt het woord.")]

    def test_the_base_text_runs_from_behind_the_address_to_the_next_section(self):  # 56K0742001, and 56K1315001: all in one block
        apart = [(3, "nl", "Basistekst voor de bespreking"), (3, "fr", "Texte de base pour la discussion"), (3, "nl", "Voorstel van resolutie over iets"),
                 (3, "fr", "Proposition de résolution"), (3, "nl", "De Kamer van volksvertegenwoordigers,"), (3, "fr", "La Chambre des représentants,")]
        joined = [(3, "nl", "BASISTEKST VOOR DE BESPREKING\nVoorstel van resolutie\nDe Kamer van volksvertegenwoordigers,"),
                  (3, "fr", "TEXTE DE BASE POUR LA DISCUSSION\nProposition de résolution\nLa Chambre des représentants,")]
        for heading in (apart, joined):
            with self.subTest(len(heading)):
                bl = blocks(*self.HEAD, *heading, *self.BODY, *self.NEXT)
                found = find_in_main(bl, self.KIND)
                self.assertEqual(span(found, bl), [text for _, _, text in self.BODY])
                self.assertEqual(found.label, "Base text of the discussion in committee")

    def test_a_report_without_a_text_or_without_a_mark(self):  # 56K1131001 prints hearings
        heading = [(3, "nl", "Basistekst voor de bespreking"), (3, "nl", "De Kamer van volksvertegenwoordigers,")]
        for rows, message, code in (([*self.HEAD, *self.NEXT], "prints no text under", "no-text-heading"), ([*self.HEAD, heading[0], *self.BODY], "no address", "not-found"),
                                    ([*self.HEAD, *heading, *self.BODY], "not the next one of the report", "not-found"),
                                    ([*self.HEAD[3:], *heading, *self.BODY, *self.NEXT], "no numbered section", "not-found")):
            with self.subTest(message), self.assertRaisesMessage(NotFound, message) as caught:
                find_in_main(blocks(*rows), self.KIND)
            self.assertEqual(caught.exception.code, code)


    def test_the_next_section_in_small_letters_or_unread(self):  # 56K1232001, altered: the text ran on to the end of the report
        heading = [(3, "nl", "Basistekst voor de bespreking"), (3, "nl", "De Kamer van volksvertegenwoordigers,")]
        later = [(6, "nl", "III. — STEMMINGEN"), (6, "nl", "Er wordt gestemd.")]
        small = [(4, "nl", "II. — Algemene bespreking"), *self.NEXT[2:], *later]
        bl = blocks(*self.HEAD, *heading, *self.BODY, *small)
        self.assertEqual(span(find_in_main(bl, self.KIND), bl), [text for _, _, text in self.BODY])
        for unread in ([(4, "nl", "Algemene bespreking"), *self.NEXT[2:], *later], [*self.NEXT[2:]]):
            with self.assertRaisesMessage(NotFound, "not the next one of the report"):
                find_in_main(blocks(*self.HEAD, *heading, *self.BODY, *unread), self.KIND)


class ClosingMarkTests(SimpleTestCase):
    """Names under a date that are printed otherwise, and a second text behind a first one whose names were not read."""
    KIND = "VOORSTEL REGLEMENT - KAMER"
    TEXT = [(3, "nl", "Artikel 1"), (3, "fr", "Article 1er"), (3, "nl", "Het Reglement wordt vervangen."), (3, "fr", "Le Règlement est remplacé.")]
    HEADING = [(3, "nl", "VOORSTEL"), (3, "fr", "PROPOSITION")]
    DATES = [(3, "nl", "8 juni 2026"), (3, "fr", "8 juin 2026")]
    BEHIND = [(4, "nl", "Vergelijkende tabel van de bepalingen."), (4, "fr", "Tableau comparatif des dispositions.")]

    def last(self, *rows):
        bl = blocks((1, "nl", "VOORSTEL"), *self.HEADING, *self.TEXT, *rows)
        return span(find_in_main(bl, self.KIND), bl)[-1]

    def test_names_under_a_date_in_both_languages(self):
        for names in ("Ann Example (PS)", "Ann Example", "Ann Example (PS", "Ann Example PS)", "Ann Example (PS)*", "Bea Van der Sample\nCarl D’Voorbeeld"):
            for dates in (self.DATES, [(3, "nl", "8 juni 2026\n8 juin 2026")]):
                with self.subTest(names=names, dates=len(dates)):
                    self.assertEqual(self.last(*dates, (3, "und", names), *self.BEHIND), "Le Règlement est remplacé.")

    def test_a_name_alone_under_one_date_is_no_signature(self):
        for under in ("Moniteur Belge", "Hoofdstuk Twee", "Art. Een"):
            with self.subTest(under):
                self.assertEqual(self.last(self.DATES[0], (3, "nl", under), *self.BEHIND), "Tableau comparatif des dispositions.")
        self.assertEqual(self.last(*self.DATES, (3, "nl", "Hoofdstuk Twee"), *self.BEHIND), "Tableau comparatif des dispositions.")

    def test_a_second_text_ends_the_first_when_its_names_were_not_read(self):  # 56K1634001, altered
        second = [(5, "nl", "VOORSTEL"), (5, "fr", "PROPOSITION"), (5, "nl", "Artikel 1"), (5, "nl", "Een ander reglement."), (5, "nl", "8 juni 2026"), (5, "nl", "Ann Example (PS)")]
        for behind in (second, [(5, "nl", "BIJLAGE"), *second[2:]]):
            with self.subTest(behind[0][2]):
                self.assertEqual(self.last(*self.DATES, (3, "und", "?"), *behind), "Le Règlement est remplacé.")

    def test_a_list_of_articles_of_the_constitution_is_no_text(self):  # 56K1949001
        rows = [(1, "nl", "VOORSTEL VAN VERKLARING"), (3, "nl", "VOORSTEL VAN VERKLARING"), (3, "nl", "Artikel 1"), (3, "nl", "Art. 2")]
        with self.assertRaises(NotFound):
            find_in_main(blocks(*rows), "VOORSTEL VAN VERKLARING - KAMER")


class TableTests(SimpleTestCase):
    def found(self, *rows):
        bl = blocks((1, "nl", "WETSONTWERP"), *ARTICLES, *rows)
        return span(find_in_adopted(bl, 56, "853", "007"), bl)

    def test_the_tables_of_a_budget_start_an_annex(self):  # 56K0450003, 56K0530004, 56K0853007 with a part's heading above
        for rows in (["TABEL 1", "TABLEAU 1"], ["TABEL VAN DE VOORLOPIGE KREDIETEN\nPER PROGRAMMA", "TABLEAU DES CREDITS PROVISOIRES"],
                     ["EERSTE DEEL", "PREMIÈRE PARTIE", "TABEL GEVOEGD BIJ DE WET", "TABLEAU ANNEXE À LA LOI"], ["DEEL 1", "PARTIE 1", "TABELLEN GEVOEGD BIJ DE WET"]):
            with self.subTest(rows[0]):
                self.assertEqual(self.found(*[(5, "nl", t) for t in rows], (5, "nl", "Uitgaven van het departement: 12.000 euro.")), TEXT)

    def test_the_tables_before_the_kings_line_of_a_budget(self):
        bl = blocks((1, "nl", "WETSONTWERP"), (2, "nl", "WETSONTWERP"), (2, "nl", "FILIP, Koning der Belgen,"), *ARTICLES, (4, "nl", "EERSTE DEEL"), (4, "nl", "TABEL 1"),
                    (4, "nl", "Uitgaven van het departement."), (5, "nl", "Gegeven te Brussel, 28 oktober 2024."), (5, "nl", "FILIP"))
        self.assertEqual(span(find_in_main(bl, "BEGROTING - KAMER"), bl), TEXT)

    def test_a_part_heading_above_the_first_article_opens_the_text(self):  # 56K0853007
        parts = [(3, "nl", "EERSTE DEEL"), (3, "fr", "PREMIÈRE PARTIE")]
        bl = blocks((1, "nl", "TEKST AANGENOMEN"), *parts, *ARTICLES)
        self.assertEqual(span(find_in_adopted(bl, 56, "853", "7"), bl), ["EERSTE DEEL", "PREMIÈRE PARTIE", *TEXT])

    def test_a_table_an_article_puts_into_another_act_is_text(self):
        rows = ["Art. 3", "De tabel bij dezelfde wet wordt vervangen als volgt:", "TABEL 1", "Tarief A: 12 euro.", "Art. 4", "Deze wet treedt in werking op 1 januari 2027."]
        self.assertEqual(self.found(*[(5, "nl", t) for t in rows]), TEXT + rows)

    def test_a_table_named_in_a_sentence_or_a_part_of_the_text_starts_none(self):
        for rows in (["Tabel 1 van dezelfde wet wordt vervangen."], ["EERSTE DEEL", "PREMIÈRE PARTIE", "Nog een regel van de wet."]):
            with self.subTest(rows[0]):
                self.assertEqual(self.found(*[(5, "nl", t) for t in rows]), TEXT + rows)


class RefusalCodeTests(SimpleTestCase):
    def test_every_code_is_a_reason_of_the_check_and_no_other_can_be_raised(self):
        self.assertLessEqual(set(stagefinder.REFUSALS), set(REASONS))
        self.assertEqual(NotFound("no heading").code, "not-found")
        with self.assertRaisesMessage(ValueError, "unknown refusal code 'other'"):
            NotFound("no heading", "other")

    def test_the_code_of_each_refusal(self):
        same = (2, "nl", "De tekst is dezelfde als de tekst van de commissie.")
        for refuse, code in ((lambda: find_in_main(blocks((2, "nl", "x")), "BELEIDSNOTA - KAMER"), "no-text-heading"),
                             (lambda: find_in_main(blocks((2, "nl", "x")), "WETSVOORSTEL - KAMER"), "not-found"),
                             (lambda: find_in_adopted(blocks((1, "nl", "x"), same), 56, "216", "3"), "ambiguous-pointer"),
                             (lambda: find_in_adopted(blocks((1, "nl", "(art. 56 tot 88)"), same), 56, "216", "3"), "partial-pointer")):
            with self.subTest(code), self.assertRaises(NotFound) as caught:
                refuse()
            self.assertEqual(caught.exception.code, code)
