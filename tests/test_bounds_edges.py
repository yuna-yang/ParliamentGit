"""Shared wording never crosses what the Chamber prints around a text, and picks the bill among the parts that hold
its articles (fix item BND-2). Every document is built here; the comments name the documents each case stands for."""
from django.test import SimpleTestCase

from crosscheck import bounds
from crosscheck.bounds import NoAnswer, Span

from legislation.stagefinder import own_blocks

from .test_stagefinder import blocks


def article(page, number, amount, note=""):
    """One article in two languages: two headings and two sentences."""
    return [(page, "nl", f"Art. {number}{note}" if number > 1 else "Artikel 1"), (page, "fr", f"Art. {number}{note}" if number > 1 else "Article 1er"),
            (page, "nl", f"In artikel {number + 20} van de wet van 3 juli 1978 wordt het bedrag vervangen door {amount} euro per jaar."),
            (page, "fr", f"Dans l'article {number + 20} de la loi du 3 juillet 1978, le montant est remplacé par {amount} euros par an.")]


def articles(page, amounts=(100, 200, 300)):
    return [row for number, amount in enumerate(amounts, start=1) for row in article(page, number, amount)]


COVER = [(1, "nl", "WETSONTWERP"), (1, "fr", "PROJET DE LOI"), (2, "nl", "Afkortingen bij de nummering van de publicaties")]
TITLE = [(5, "nl", "WETSONTWERP"), (5, "fr", "PROJET DE LOI")]
CLOSING = [(6, "nl", "Gegeven te Brussel, 18 mei 2026"), (6, "fr", "Donné à Bruxelles, le 18 mai 2026"), (6, "nl", "FILIP"), (6, "fr", "PHILIPPE")]
ADDRESS = [(3, "nl", "De Kamer van volksvertegenwoordigers,"), (3, "fr", "La Chambre des représentants,")]
REQUESTS = [(3, "nl", "A. gelet op de stijgende verkoop van vervoerbewijzen via digitale kanalen;"),
            (3, "fr", "A. vu la croissance des ventes de titres de transport par des canaux numériques;"),
            (3, "nl", "1. vraagt de federale regering een proefproject met treinpunten op te zetten;"),
            (3, "fr", "1. demande au gouvernement fédéral de lancer un projet pilote de points train;")]


class EdgeTests(SimpleTestCase):
    def edge(self, *rows):
        return bounds.edges(blocks(*[(3, "nl", text) for text in rows]))

    def test_what_is_printed_around_a_text(self):
        for text in ("De Kamer van volksvertegenwoordigers,", "La Chambre des représentants", "WETSVOORSTEL", "PROJET DE LOI SPÉCIALE", "AVANT-PROJET DE LOI",
                     "VOORONTWERP VAN BIJZONDERE WET", "Wetsontwerp – Projet de loi", "PROPOSITION DE\nRÉSOLUTION", "VOORSTEL", "Zie:", "Voir:", "Doc 56 0674/ (2024/2025):\n001: Wetsvoorstel van mevrouw X c.s.\n002: Amendementen.", "Kondigen deze wet af, bevelen dat zij met ’s Lands zegel wordt bekleed.",
                     "FILIP,", "PHILIPPE", "Le ministre du Budget est chargé de présenter, en Notre nom, à la Chambre des représentants le projet de loi dont la teneur suit:",
                     "De eerste minister en de minister van Justitie zijn ermee belast in onze naam bij de Kamer het ontwerp van wet in te dienen, waarvan de tekst hierna volgt:",
                     "hebben Wij besloten en besluiten Wij:", "Nous avons arrêté et arrêtons:", "(nieuw opschrift)", "(nouvel intitulé)",
                     "Gegeven te Brussel, op 17 november 2025.", "Gegeven te Brussel,23 november 2025", "Donné à L’Île-d’Yeu, le 1er août 2026", "Gedaan te Brussel op 9 mei 2026",
                     "Gegeven te Brussel, 18 mei 2026\nDonné à Bruxelles, le 18 mai 2026", "3 april 2026\n3 avril 2026", "3 april 2026\nEls Van Hoof (cd&v)",
                     "Brussel, 16 juli 2026.", "Gegeven te Brussel 18 januari 2026,", "Bruxelles, le 16 juillet 2026.", "Els Van Hoof (cd&v)\nJean-Luc Crucke (Les Engagés)"):
            with self.subTest(text=text):
                self.assertEqual(self.edge("Een paragraaf.", text, "Een andere paragraaf."), {1})

    def test_what_a_text_itself_holds_is_no_edge(self):
        for text in ("Artikel 1", "Art. 2", "HOOFDSTUK 1", "Inwerkingtreding", "HOOFDSTUK II (NIEUW)", "Deze wet treedt in werking op 1 januari 2025.",
                     "La présente loi produit ses effets le 19 août 2023.", "Assentiment est donné à l’accord de coopération du 13 février 2024",
                     "Wetsontwerp tot wijziging van de wet van 3 juli 1978", "Projet pilote de points train", "Zie artikel 3.", "De minister van Justitie is belast met de uitvoering van deze wet.",
                     "De minister belast met Energie brengt jaarlijks verslag uit over onze bevoorrading.", "De minister belast met de strijd tegen armoede in onze samenleving brengt verslag uit.", "La demande adressée au ministre chargé de la Santé vise à protéger notre population.", "TOTAAL KOSTEN (II. A. & B.)",
                     "Dotation spécifique à l'Observatoire (ORB) pour le centre d'excellence (projet STCE)"):  # 56K1038003, 56K0714006
            with self.subTest(text=text):
                self.assertEqual(self.edge("Een paragraaf.", text, "Een andere paragraaf."), set())

    def test_a_date_alone_without_a_date_or_a_name_near_it_is_no_edge(self):  # in a table
        self.assertEqual(self.edge("Een paragraaf.", "2 september 2024", "Een andere paragraaf."), set())

    def test_the_date_of_one_language_before_the_last_paragraph_of_the_other(self):  # 56K0272001, 56K1112001
        # It is no part of the text (own_blocks leaves it out), and the text goes on behind it: only the second date is an edge.
        rows = [(3, "nl", "Laatste zin."), (3, "nl", "2 september 2024"), (3, "fr", "Avant-dernière phrase."), (3, "fr", "Dernière phrase."), (3, "fr", "2 septembre 2024"), (3, "und", "Ann Example (PS)")]
        self.assertEqual(bounds.edges(blocks(*rows)), {4, 5})
        self.assertEqual([b.text for b, _ in own_blocks(blocks(*rows[:4]), True, "nl")], ["Laatste zin."])
        self.assertEqual([b.text for b, _ in own_blocks(blocks(*rows[:4]), True, "fr")], ["Avant-dernière phrase.", "Dernière phrase."])
        same = [(p, "nl" if text == "2 septembre 2024" else language, text) for p, language, text in rows]
        self.assertIn(1, bounds.edges(blocks(*same)))  # not two languages
        named = [*rows[:3], (3, "fr", "Bea Sample (PS)"), *rows[4:]]
        self.assertIn(1, bounds.edges(blocks(*named)))  # names between the dates: two closing lines
        far = [*rows[:2], *[(3, "fr", f"Phrase {n}.") for n in range(bounds.OTHER_COLUMN + 1)], *rows[4:]]
        self.assertNotIn(1, bounds.edges(blocks(*far)))  # alone: no date and no name near it
        near = [*rows[:2], *[(3, "fr", f"Phrase {n}.") for n in range(8)], (3, "fr", "2 septembre 2024"), (3, "und", "Ann Example (PS)")]
        self.assertEqual(bounds.edges(blocks(*near)), {10, 11})
        between = [*rows[:2], (3, "nl", "Nog een zin."), *rows[4:]]  # Dutch text goes on: a date in a list
        self.assertIn(1, bounds.edges(blocks(*between)))

    def test_a_misprinted_year_is_a_dating_line(self):  # 56K1620001
        self.assertEqual(self.edge("Laatste zin.", "22 juni 206.", "22 juin 2026.", "Een zin."), {1, 2})
        self.assertEqual(self.edge("Laatste zin.", "Gegeven te Brussel, 22 juni 206.", "Een zin."), {1})
        self.assertEqual(self.edge("Laatste zin.", "De wet van 22 juni 206.", "Een zin."), set())

    def test_a_changed_title_is_marked_above_the_articles_only(self):
        self.assertEqual(self.edge("Artikel 1", "Een zin.", "(nieuw opschrift)", "Art. 2"), set())

    def test_a_date_alone_counts_beside_another_date_or_above_a_name_and_one_name_below_a_date(self):
        self.assertEqual(self.edge("Laatste zin.", "3 april 2026", "3 avril 2026", "Els Van Hoof (cd&v)"), {1, 2, 3})
        self.assertEqual(self.edge("Laatste zin.", "3 april 2026", "Els Van Hoof (cd&v)"), {1, 2})
        self.assertEqual(self.edge("Laatste zin.", "Brussel, 3 april 2026", "Els Van Hoof (cd&v)"), {1, 2})
        self.assertEqual(self.edge("Els Van Hoof (cd&v)", "Een zin."), set())


class BoundaryTests(SimpleTestCase):
    def test_a_run_stops_at_the_dating_line_though_both_documents_print_the_same_annex(self):
        # 56K0216001, 56K0713001, 56K1038001: tables behind the signatures, in both documents.
        tables = [(7, "nl", f"Dienst {n} ontvangsten {n * 11} uitgaven {n * 13} saldo {n * 17} euro") for n in range(1, 30)]
        bill = blocks(*COVER, *TITLE, *articles(5), *CLOSING, *tables)
        adopted = blocks(*COVER, *articles(3), *tables)
        self.assertEqual(bounds.by_alignment(bill, adopted).span, Span(5, 16))

    def test_the_address_and_the_heading_above_a_resolution_are_not_the_text(self):
        # 56K0238005: heading and address were counted as text, since both documents print them.
        rows = [*COVER, (3, "nl", "VOORSTEL VAN RESOLUTIE"), (3, "fr", "PROPOSITION DE RÉSOLUTION"), *ADDRESS, *REQUESTS]
        both = blocks(*rows)
        self.assertEqual(bounds.by_alignment(both, blocks(*rows, (4, "nl", "3 april 2026"), (4, "fr", "3 avril 2026"))).span, Span(7, 10))

    def test_a_word_cut_at_a_line_end_is_the_word_the_other_document_prints_whole(self):
        # 56K0228003: "parlemen-taire" against "parlementaire".
        self.assertEqual(bounds.words("une commission parlemen-\ntaire"), bounds.words("une commission\nparlementaire"))
        self.assertEqual(bounds.words("arbeids-referentie"), ["arbeidsreferentie"])
        self.assertEqual(bounds.words("artikel 3 - 4, a-1"), ["artikel", "3", "4", "a", "1"])  # a dash or a hyphen before a figure joins nothing

    def test_the_second_page_is_read_unless_it_lists_the_abbreviations(self):
        # 56K0367001, 56K1256009: a short adopted text begins on page 2.
        short = blocks((1, "nl", "Tekst aangenomen door de commissie"), *articles(2))
        long = blocks(*COVER, *TITLE, *articles(5), *CLOSING)
        self.assertEqual(bounds.by_alignment(short, long).span, Span(1, 12))
        self.assertEqual(bounds.by_alignment(long, short).span, Span(5, 16))

    def test_the_second_page_of_each_document_is_judged_by_itself(self):
        # One of two other documents lists the abbreviations; the short one beside it begins on page 2.
        short = blocks((1, "nl", "Tekst aangenomen door de commissie"), *articles(2))
        self.assertEqual(bounds.by_alignment(blocks(*COVER, *TITLE, *articles(5), *CLOSING), blocks(*COVER, (3, "nl", "Dit is een verslag.")), short).span, Span(5, 16))

    def test_a_text_that_speaks_of_an_abbreviation_is_not_the_list_of_them(self):
        rows = [*articles(2), (2, "nl", "De afkorting FSMA wordt vervangen door de volledige naam van die autoriteit.")]
        both = blocks((1, "nl", "Tekst aangenomen door de commissie"), *rows)
        self.assertEqual(bounds.by_alignment(both, both).span, Span(1, 13))

    def test_a_document_that_only_points_to_another_brings_its_closing_lines_into_no_text(self):
        # 56K0191013 beside 56K0191014: the pointer prints the same date and signatures on its second page.
        closing = [(4, "nl", "Brussel, 16 juli 2026."), (4, "fr", "Bruxelles, le 16 juillet 2026."), (4, "nl", "De voorzitter van de Kamer\nvan volksvertegenwoordigers,"),
                   (4, "nl", "De griffier van de Kamer\nvan volksvertegenwoordigers,")]
        adopted = blocks(*COVER, *articles(3), *closing)
        others = blocks(*COVER, *TITLE, *articles(5), *CLOSING) + blocks((1, "nl", "Tekst aangenomen"), (2, "nl", "De tekst is dezelfde als document 013."), *[(2, a, b) for _, a, b in closing])
        self.assertEqual(bounds.by_alignment(adopted, others).span, Span(3, 14))


class ChoiceTests(SimpleTestCase):
    DRAFT = [(3, "nl", "VOORONTWERP VAN WET"), (3, "fr", "AVANT-PROJET DE LOI")]
    ADVICE = [(4, "nl", f"De Raad van State merkt over punt {n} op dat deze bepaling een nauwkeuriger verantwoording vergt.") for n in range(9)]

    def test_between_the_draft_and_the_bill_the_one_whose_words_are_held_is_the_text(self):
        # 56K0768001: the draft shares more paragraphs word for word, but stands with the opinion the adopted text has nothing of.
        bill = blocks(*COVER, *self.DRAFT, *articles(3), *self.ADVICE, *TITLE, *articles(5, (100, 200, 999)), *CLOSING)
        start = 3 + 2 + 12 + 9 + 2
        self.assertEqual(bounds.by_alignment(bill, blocks(*COVER, *articles(3))).span, Span(start, start + 11))

    def test_between_the_bill_and_the_coordinated_articles_behind_it_the_bill_is_the_text(self):
        # The coordinated text is the later one and has articles in both languages, but fewer of its words are held.
        coordinated = [(8, "nl", "COÖRDINATIE VAN DE ARTIKELEN"), *articles(8, (100, 200, 999)), *self.ADVICE]
        bill = blocks(*COVER, *TITLE, *articles(5), *CLOSING, *coordinated)
        self.assertEqual(bounds.by_alignment(bill, blocks(*COVER, *articles(3))).span, Span(5, 16))

    def test_a_table_that_repeats_the_articles_in_one_language_is_not_the_text(self):
        # 56K0867001: a table of correspondence prints the Dutch articles once more, with more words held word for word.
        table = [(8, "nl", "CONCORDANTIETABEL"), *[row for row in articles(8, (100, 200, 300)) if row[1] == "nl"] * 2]
        bill = blocks(*COVER, *TITLE, *articles(5), *CLOSING, *table)
        self.assertEqual(bounds.by_alignment(bill, blocks(*COVER, *articles(3))).span, Span(5, 16))

    def test_a_treaty_with_articles_of_its_own_behind_the_bill_is_not_the_text(self):
        # 56K0288001: the bill was amended, the annexed agreement is the same in both documents.
        treaty = [(8, "nl", "SAMENWERKINGSAKKOORD"), *articles(8, (7, 8, 9, 10, 11, 12, 13))]
        bill = blocks(*COVER, *TITLE, *articles(5, (100, 200, 999)), *CLOSING, *treaty)
        adopted = blocks(*COVER, *articles(3, (100, 200)), *treaty)
        self.assertEqual(bounds.by_alignment(bill, adopted).span.start, 5)
        self.assertLessEqual(bounds.by_alignment(bill, adopted).span.end, 16)

    SCOPE = [(3, "nl", "Artikel 1"), (3, "fr", "Article 1er"), (3, "nl", "Deze wet regelt een aangelegenheid als bedoeld in artikel 74 van de Grondwet."),
             (3, "fr", "La présente loi règle une matière visée à l'article 74 de la Constitution.")]

    def test_a_memorandum_that_quotes_article_1_does_not_make_the_bill_its_annex(self):
        comment = [(3, "nl", f"Dit artikel voert punt {n} uit van het advies dat de indieners eerder in de commissie hebben toegelicht.") for n in range(4)]
        text = [*self.SCOPE, *articles(5, (100, 200, 300, 400))[4:]]
        bill = blocks(*COVER, *self.SCOPE, (3, "nl", "Art. 2"), (3, "fr", "Art. 2"), *comment, *TITLE, *text, *CLOSING)
        self.assertEqual(bounds.by_alignment(bill, blocks(*COVER, *text)).span, Span(3 + 4 + 2 + 4 + 2, 3 + 4 + 2 + 4 + 2 + 15))

    def test_a_bill_with_one_heading_misread_is_still_the_bill(self):
        # The run then opens behind the misread heading.
        text = [(p, l, "Article ler" if t == "Article 1er" else t) for p, l, t in articles(5)]
        bill = blocks(*COVER, *self.DRAFT, *articles(3), *self.ADVICE, *TITLE, *text, *CLOSING)
        start = 3 + 2 + 12 + 9 + 2
        self.assertEqual(bounds.by_alignment(bill, blocks(*COVER, *articles(3))).span, Span(start + 2, start + 11))

    def test_the_kings_preamble_does_not_count_against_the_bill(self):
        preamble = [(5, "nl", "FILIP,"), (5, "fr", "PHILIPPE,"), (5, "nl", "Koning der Belgen, aan allen die nu zijn en hierna wezen zullen, Onze Groet."),
                    (5, "fr", "Roi des Belges, à tous, présents et à venir, Salut."),
                    (5, "nl", "De minister van Werk is ermee belast het ontwerp van wet, waarvan de tekst hierna volgt, in Onze naam in te dienen.")]
        bill = blocks(*COVER, *self.DRAFT, *articles(3), *CLOSING, *TITLE, *preamble, *articles(5), *CLOSING)
        start = 3 + 2 + 12 + 4 + 2 + 5
        self.assertEqual(bounds.by_alignment(bill, blocks(*COVER, *articles(3))).span, Span(start, start + 11))

    def test_without_articles_the_text_is_the_run_with_the_most_words_held(self):
        # The memorandum holds more of the shared words, inside sentences of its own.
        memo = [(3, language, f"Zoals {n} keer gevraagd: {text}") for n in range(3) for _, language, text in REQUESTS]
        rows = [*COVER, *memo, (3, "nl", "VOORSTEL VAN RESOLUTIE"), *ADDRESS, *REQUESTS, (4, "nl", "3 april 2026"), (4, "fr", "3 avril 2026")]
        self.assertEqual(bounds.by_alignment(blocks(*rows), blocks(*COVER, *ADDRESS, *REQUESTS)).span, Span(18, 21))

    def test_a_paragraph_held_word_for_word_outweighs_the_reworded_one_beside_it(self):
        # 56K1719003: of the last article only the Dutch sentence was reworded.
        last = [(5, "nl", "Art. 3"), (5, "fr", "Art. 3"), (5, "nl", "Deze wet treedt in werking de dag waarop ze in het Belgisch Staatsblad wordt bekendgemaakt."),
                (5, "fr", "La présente loi entre en vigueur le jour de sa publication.")]
        other = [*last[:2], (5, "nl", "De inwerkingtreding valt op een datum die de Koning voor elk artikel vaststelt."), last[3]]
        self.assertEqual(bounds.by_alignment(blocks(*COVER, *articles(3, (1, 2)), *last), blocks(*COVER, *articles(3, (1, 2)), *other)).span, Span(3, 14))

    def test_one_shared_paragraph_is_a_quotation_and_no_answer(self):
        # 56K0206001: the committee rewrote the resolution and kept one long request.
        request = "vraagt de federale regering " + " ".join(f"maatregel {word}" for word in "een twee drie vier vijf zes zeven acht negen tien elf twaalf dertien veertien vijftien zestien".split())
        rows = [(3, "nl", "Gelet op een eerder advies."), (3, "nl", request), (3, "nl", "Deze tekst staat enkel hier, in het voorstel zelf.")]
        with self.assertRaisesMessage(NoAnswer, "shares enough wording"):
            bounds.by_alignment(blocks(*COVER, *rows), blocks(*COVER, (3, "nl", request)))

    def test_a_document_without_shared_wording_between_its_edges_gives_no_answer(self):
        with self.assertRaisesMessage(NoAnswer, "shares enough wording"):
            bounds.by_alignment(blocks(*COVER, *ADDRESS, *REQUESTS[:1]), blocks(*COVER, *articles(3)))
        with self.assertRaisesMessage(NoAnswer, "no text after its first pages"):
            bounds.by_alignment(blocks(*COVER, *articles(3)), blocks(*COVER))
