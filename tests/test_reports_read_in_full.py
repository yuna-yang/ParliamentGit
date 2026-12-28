"""Committee reports read in full (change read-reports-in-full): every heading under which a committee votes, every
form in which a report prints a vote, and no "read in part" for a sentence that is no vote. Every sentence here is made
up after a form met on 2026-12-27 in the stored reports of legislature 56; nothing is fetched."""
from types import SimpleNamespace

from django.test import SimpleTestCase

from legislation import passages, reports
from reader.discussion import article_id, article_sort

PART_NL = "III. — BESPREKING VAN DE CONSIDERANSEN EN HET VERZOEKEND GEDEELTE EN STEMMINGEN"
PART_FR = "III. — DISCUSSION DES CONSIDÉRANTS ET DU DISPOSITIF ET VOTES"


def doc(*pages) -> list:
    """Blocks of a report: one list per page from page 2 on (page 1 is the cover), each entry (language, text)."""
    blocks = [SimpleNamespace(page=1, language="nl", text="VERSLAG", anchor="p1-1")]
    for page, entries in enumerate(pages, start=2):
        blocks += [SimpleNamespace(page=page, language=language, text=text, anchor=f"p{page}-{n}") for n, (language, text) in enumerate(entries, start=1)]
    return blocks


def signed():
    return ("nl", "De rapporteur,\nCor TESTER")


def read(*entries):
    return reports.read_report(doc([*entries, signed()]))


def heading(text: str, language="nl"):
    return reports.part_heading(SimpleNamespace(text=text, language=language, page=2, anchor="p2-1"))


def sentences_of(found) -> list:
    return [vote.sentence for _, _, vote in found.votes]


def keys(found) -> list:
    return [key for key, _, _ in found.notes]


class HeadingTests(SimpleTestCase):
    def test_the_discussion_of_the_articles_in_every_form_met(self):
        for title in ("III. — ARTIKELSGEWIJZE BESPREKING EN STEMMINGEN", "III. — ARTIKELGEWIJZE BESPREKING EN STEMMINGEN",
                      "III. — ARTIKELSGEWIJZE BESPREKING\n– STEMMINGEN", "III. — DISCUSSION DES ARTICLES\n– VOTES", "II. — BESPREKING EN STEMMINGEN",
                      "II. — DISCUSSION ET VOTES", "III. — BESPREKING VAN HET ENIG ARTIKEL EN STEMMINGEN", "DISCUSSIONS DES ARTICLES ET VOTES"):
            with self.subTest(title=title):
                kind = heading(title)
                self.assertIsNotNone(kind)
                self.assertEqual((kind[0], kind[4]), (reports.ARTICLES, True))

    def test_a_vote_on_something_else_than_articles_opens_a_voting_part_without_article_numbers(self):
        for title in (PART_NL, PART_FR, "VI. — STEMMING OVER DE CONSIDERANSEN EN HET VERZOEKEND GEDEELTE VAN",
                      "IV. — BESPREKING VAN OMWERKINGSAMENDEMENT NR. 23 EN STEMMINGEN", "II. — BESPREKING VAN EN STEMMINGEN OVER DE\nCONSIDERANSEN EN PUNTEN",
                      "V. — VOTES SUR LES CONSIDÉRANTS ET LES DEMANDES",
                      "IV. — VERGADERING\nMET TOEPASSING VAN ARTIKEL 82.1\nVAN HET KAMERREGLEMENT"):
            with self.subTest(title=title):
                kind = heading(title)
                self.assertEqual((kind[0], kind[4]), (reports.VOTES, False))

    def test_a_numeral_without_a_dash_only_before_a_recognised_title(self):
        self.assertEqual(heading("III. STEMMINGEN")[:2], (reports.VOTES, "III"))
        self.assertEqual(heading("III. VOTES")[:2], (reports.VOTES, "III"))
        for name in ("V. PEETERS", "I. DE SMET", "V. VAN QUICKENBORNE"):
            with self.subTest(name=name):
                self.assertIsNone(heading(name))

    def test_other_parts_stay_other(self):
        for title in ("II. — ALGEMENE BESPREKING", "III. — BESPREKING", "IV. — BESPREKING VAN DE AMENDEMENTEN", "II. — DISCUSSION GÉNÉRALE",
                      "IV. — ANALYSE VAN DE OVEREENSTEMMING MET HET RECHT"):
            with self.subTest(title=title):
                self.assertEqual(heading(title)[0], reports.OTHER)

    def test_two_headings_with_one_numeral_are_one_part_of_the_stronger_kind(self):
        found = read(("nl", "III. — ARTIKELSGEWIJZE BESRPEKING EN STEMMINGEN"), ("fr", "III. — DISCUSSION DES ARTICLES ET VOTES"),
                     ("nl", "Art. 1\nArtikel 1 wordt eenparig aangenomen."))
        self.assertEqual([p.kind for p in found.parts], [reports.ARTICLES])
        self.assertEqual(len(found.passages), 1)


class SentenceTests(SimpleTestCase):
    VOTES = {
        "nl": ("Considerans A wordt eenparig aangenomen.", "Verzoek 1.2 wordt aangenomen met 11 stemmen en 1 onthouding.",
               "De verzoeken 2.2 tot 2.4 worden achtereenvolgens aangenomen met 13 stemmen tegen een.", "Punt 3 wordt aangenomen met 14 stemmen en 3 onthoudingen.",
               "De consideransen A en B worden achtereenvolgens eenparig aangenomen.", "Stellingname 4 wordt eenparig aangenomen.",
               "Het ongewijzigde artikel 5 wordt aangenomen met 9 tegen 7 stemmen.", "Vervolgens wordt artikel 19 aangenomen met 10 stemmen tegen 1.",
               "Vervolgens wordt het gehele verzoek 0 eenparig aangenomen.", "Art. 2 wordt aangenomen met 12 stemmen en 4 onthoudingen.",
               "De aanbevelingen nrs. 1 tot 41 worden achtereenvolgens eenparig aangenomen.", "XIV.1 Artikel XIV.1 wordt aangenomen met 12 stemmen.",
               "Het aldus aangevulde verzoek wordt eenparig aangenomen.", "Amendement nr. 8 dat artikel 10 vervangt wordt eenparig aangenomen.",
               "Het gehele aldus verbeterde wetsontwerp werd bij naamstemming aangenomen met 11 stemmen tegen 1.",
               "Amendement nr. 5, dat ertoe strekt dat de Koning kan optreden, wordt verworpen.",
               "De artikelen 2 en 3 worden aangenomen met 12 stemmen en 1 onthouding.",
               "Amendement nr. 1 dat ertoe strekt het voorgestelde artikel 4 aan te vullen, wordt aangenomen met eenparigheid van stemmen.",
               "Amendement nr. 9 dat een artikel 31 (nieuw) invoegt, wordt verworpen met 13 tegen 2 stemmen.",
               "Het gehele, aldus gewijzigde en aldus wetgevingstechnisch en taalkundig verbeterde wetsontwerp wordt bij naamstemming aangenomen.",
               "Verklaring Punten 1 tot 2.1 De punten 1 tot 2.1 worden achtereenvolgens eenparig aangenomen.",
               "De stellingnames 2 en 3 worden achtereenvolgens eenparig aangenomen.", "De overwegingen A tot C worden achtereenvolgens eenparig aangenomen.",
               "De verklaringen 1 tot 3 worden achtereenvolgens eenparig aangenomen.", "Na een naamstemming wordt het enig artikel van het ontwerp eenparig aangenomen.",
               "Het aan de commissie voorgelegde artikel 143 wordt bij naamstemming eenparig aangenomen.",
               "Het door de heer Tester ingediende amendement nr. 93 wordt ingetrokken.", "Om die reden worden de amendementen nrs. 1 tot 19 ingetrokken.",
               "Gelet op de indiening van amendement nr. 6 wordt amendement nr. 3 ingetrokken.",
               "Het gehele, aldus geamendeerde alsook taalkundig verbeterde wetsontwerp wordt bij naamstemming aangenomen.",
               "Over dit artikel worden geen opmerkingen gemaakt, het wordt eenparig aangenomen.",
               "“Instelling van maatregelen voor mantelzorgers”, wordt aangenomen met 15 stemmen en 1 onthouding.",
               "De wijziging van het opschrift wordt aangenomen met 13 stemmen tegen een.", "Dat verzoek wordt verworpen met 9 tegen 5 stemmen.", "Het zesde lid wordt aangenomen met 9 tegen 2 stemmen.",
               "De commissie brengt met 9 tegen 3 stemmen en 1 onthouding een gunstig advies uit over sectie 02.",
               "Meer specifiek worden de artikelen 2, 4 en 5 ongewijzigd aangenomen.",
               "De uitslag van de naamstemming is dezelfde voor de artikelen 80 tot 84, die eveneens in eerste lezing zijn aangenomen."),
        "fr": ("Le considérant A est adopté à l'unanimité.", "La demande 3.7 est adoptée à l'unanimité.", "Les demandes 14 à 16 sont successivement adoptées à l'unanimité.",
               "Le point 4 est adopté à l'unanimité.", "Ensuite, l'article 48 est adopté, sans modification, par 11 voix contre 2.",
               "La disposition c) de l'article 13 est adoptée par 9 voix contre 3.", "La demande 0 est ensuite adoptée à l'unanimité dans son ensemble.",
               "C. Intitulé L'intitulé est adopté à l'unanimité.", "B. Demandes Demande 1 L'amendement n° 5 visant à remplacer la demande 1 est adoptée par 9 voix.",
               "L'ensemble du projet de loi a été adopté par 11 voix et 2 abstentions par vote nominatif.",
               "Les recommandations nos 1 à 41 sont successivement adoptées à l'unanimité.", "Cette demande est adoptée par 12 voix.",
               "L'article 6 tel que modifié est adopté par 11 voix contre une.", "L'ensemble, tel qu'il a été corrigé, est adopté à l'unanimité.",
               "Les amendements nos 7 et 8, ainsi que l'article 3, ainsi modifié, sont successivement adoptés par 11 voix.",
               "L'amendement n° 24 qui remplace l'article 92, est adopté par 11 voix contre une.",
               "L'amendement n° 16 tendant à insérer un considérant afin de souligner que le contrôle compte, est adopté par 13 voix contre une.",
               "À l'issue d'un vote nominatif, l'article unique, tel qu'il a été modifié, est adopté à l'unanimité.",
               "Moyennant quelques corrections d'ordre légistique, l'ensemble du projet de loi est adopté, par vote nominatif, à l'unanimité.",
               "Les autres articles du projet de loi sont successivement adoptés par 9 voix et 3 abstentions.", "La déclaration 5 est adoptée par 13 voix contre une.",
               "La commission émet, par 9 voix contre 3 et une abstention, un avis favorable sur la section 02 du projet de loi.",
               "Par 9 voix contre 2 et 2 abstentions, la commission a émis un avis favorable sur la section 44 du projet de loi.",
               "Plus spécifiquement, les articles 2, 4 et 5 sont adoptés sans modification.",
               "Ce vote nominatif est le même pour les articles 80 à 84, adoptés également en première lecture."),
    }
    NOT_VOTES = {
        "nl": ("Artikel 18 van de wet – dat zou worden vervangen – bepaalt dat ingeval “het beroep wordt verworpen” de beslissing uitvoerbaar wordt.",
               "Het is heugelijk dat de tekst wordt aangenomen.", "Het wetsontwerp moet nog in de commissie worden goedgekeurd.",
               "Het wetsontwerp lijkt nog tijdig te kunnen worden aangenomen.", "Indien het amendement wordt aangenomen, stemt zijn fractie voor.",
               "Het voorstel van resolutie werd in 2022 met 12 stemmen aangenomen.", "De wet werd in de plenaire vergadering met 90 stemmen aangenomen.",
               "Het wetsontwerp werd in eerste lezing met 9 tegen 4 stemmen aangenomen.", "“Artikel 5 wordt eenparig aangenomen.”",
               "Dat voorstel wordt echter beschouwd als achterhaald."),
        "fr": ("Il est heureux que la Commission européenne ait adopté une attitude plus pragmatique.", "Il est essentiel que la commission adopte une législation valable.",
               "Il est dès lors impératif que le texte soumis soit adopté et publié.",
               "Il est apparu clairement que peu de choses changeraient si cette législation était adoptée.",
               "L'article doit être adopté avant la fin de l'année.", "La résolution a été adoptée à l'unanimité en 2022.",
               "La proposition a été adoptée en séance plénière par 90 voix.", "L'article 2 est modifié par la loi adoptée hier.",
               "L'amendement en question est également basé sur la résolution du Parlement européen adoptée le 24 octobre 2024.",
               "La proposition est conforme à la résolution adoptée en 2022."),
    }

    def test_every_form_of_a_vote_is_read(self):
        for language, found in self.VOTES.items():
            for sentence in found:
                with self.subTest(sentence=sentence):
                    self.assertIsNotNone(reports.read_vote(sentence, language))

    def test_a_sentence_that_only_speaks_of_voting_is_none(self):
        for language, found in self.NOT_VOTES.items():
            for sentence in found:
                with self.subTest(sentence=sentence):
                    self.assertIsNone(reports.read_vote(sentence, language))

    def test_what_a_sentence_names_first(self):
        self.assertEqual(reports.read_vote("Vervolgens wordt het ongewijzigde artikel 48 aangenomen.", "nl"), "article")
        self.assertEqual(reports.read_vote("Verzoek 3 wordt eenparig aangenomen.", "nl"), "text")
        self.assertEqual(reports.read_vote("B. Demandes Demande 1 L'amendement n° 5 est adopté.", "fr"), "amendment")
        self.assertEqual(reports.read_vote("Ce vote nominatif est le même pour les articles 80 à 84.", "fr"), "article")

    def test_an_article_named_for_something_else_than_the_vote_is_not_what_is_voted(self):
        request = "Het verzoek om met toepassing van artikel 28.1 Rgt. een hoorzitting te houden wordt verworpen met 9 tegen 5 stemmen."
        self.assertEqual(reports.read_vote(request, "nl"), "text")
        self.assertEqual(reports.read_vote("La demande d'organiser une audition en vertu de l'article 28.1 du Règlement est rejetée par 9 voix.", "fr"), "text")
        glued = "CHAPITRE 2 Modifications du Code Art. 2/1 à 2/4 (nouveaux) Les amendements nos 1 et 2 sont rejetés par 9 voix contre 4."
        self.assertEqual(reports.read_vote(glued, "fr"), "amendment")

    def test_a_sentence_after_an_item_letter_is_a_sentence_of_its_own(self):
        self.assertEqual(reports.sentences("Hij verwijst naar considerans F. Amendement nr. 3 wordt verworpen."),
                         ["Hij verwijst naar considerans F.", "Amendement nr. 3 wordt verworpen."])
        self.assertEqual(reports.sentences("M. Dupont intervient."), ["M. Dupont intervient."])

    def test_a_sentence_ends_after_a_closing_quotation_mark(self):
        self.assertEqual(reports.sentences("“17. de invoering op 1 januari 2026.” Amendement nr. 25 wordt aangenomen."),
                         ["“17. de invoering op 1 januari 2026.”", "Amendement nr. 25 wordt aangenomen."])
        self.assertEqual(reports.sentences("Points 8 à 13 tendant à insérer les considérants R à W. Les amendements sont adoptés."),
                         ["Points 8 à 13 tendant à insérer les considérants R à W.", "Les amendements sont adoptés."])

    def test_no_sentence_runs_across_a_star(self):
        self.assertEqual(reports.sentences("Artikel 6 wordt aangenomen. * Het gehele voorstel wordt aangenomen."),
                         ["Artikel 6 wordt aangenomen.", "Het gehele voorstel wordt aangenomen."])

    def test_a_word_broken_with_a_non_breaking_hyphen_is_read_whole(self):
        found = read(("nl", PART_NL), ("nl", "De artikelen 4 tot 20 worden achtereenvolgens aan‑\ngenomen met 11 stemmen."))
        self.assertEqual(sentences_of(found), ["De artikelen 4 tot 20 worden achtereenvolgens aan‑genomen met 11 stemmen."])

    def test_a_block_of_undetermined_language_is_read(self):
        found = read(("nl", PART_NL), ("und", "Artikel 5/1 wordt eenparig aangenomen."))
        self.assertEqual([(v.language, v.sentence) for _, _, v in found.votes], [("nl", "Artikel 5/1 wordt eenparig aangenomen.")])


class DottedArticleTests(SimpleTestCase):
    def test_a_report_on_a_code_is_cut_at_its_dotted_article_headings(self):
        found = read(("nl", "III. — ARTIKELSGEWIJZE BESPREKING EN STEMMINGEN"), ("nl", "Art. 1.11 en 1.12\nOver deze artikelen worden geen opmerkingen gemaakt."),
                     ("nl", "Art. 2.11\nArtikel 2.11 wordt eenparig aangenomen."))
        self.assertEqual([p.heading.articles for _, p in found.passages], [("1.11", "1.12"), ("2.11",)])
        self.assertEqual([k for _, k, _ in found.votes], [1])

    def test_a_book_number_and_a_title_behind_the_number(self):
        self.assertEqual(passages.read_heading("Art. XIV.1", dotted=True).articles, ("XIV.1",))
        self.assertEqual(passages.read_heading("Art. 9.1.2. Definities", dotted=True).articles, ("9.1.2",))
        self.assertIsNone(passages.read_heading("Art. 3. Met het oog op de toepassing van de", dotted=True), "the first line of a quoted article")
        self.assertIsNone(passages.read_heading("Art. XIV.1"))
        self.assertEqual(sorted(["XV.1", "XIV.2", "XIV.11"], key=article_sort), ["XIV.2", "XIV.11", "XV.1"])

    def test_the_readers_of_main_documents_keep_to_whole_numbers(self):
        self.assertIsNone(passages.read_heading("Art. 2.11"))
        self.assertEqual(passages.read_heading("Art. 7.1.1", dotted=True).articles, ("7.1.1",))

    def test_dotted_numbers_sort_and_link_apart(self):
        self.assertEqual(sorted(["111", "2.1", "XIV.1", "1.11", "unique", "1.2", "7"], key=article_sort),
                         ["7", "111", "unique", "1.2", "1.11", "2.1", "XIV.1"], "numbers with dots are a group of their own, behind the whole numbers")
        self.assertNotEqual(article_id("1.11"), article_id("111"))


ARTICLES_PART = ("nl", "III. — ARTIKELSGEWIJZE BESPREKING EN STEMMINGEN")


def placed(found) -> list:
    """(the sentence, the heading of the passage it is filed under or None) of every vote."""
    return [(vote.sentence, found.passages[k][1].heading.printed if k is not None else None) for _, k, vote in found.votes]


class DottedPlacementTests(SimpleTestCase):
    """A report on a code: the votes and the headings are both printed with dotted numbers, and a heading in an unusual
    form is missed. A vote that names an article the heading before it does not print is filed under no article."""

    def test_a_vote_on_the_bills_article_is_not_filed_under_an_inserted_one(self):
        found = read(ARTICLES_PART, ("nl", "Art. 2"), ("nl", "Art. 7.1.1\nArtikel 7.1.1 wordt eenparig aangenomen."),
                     ("nl", "Het geheel van het aldus geamendeerde artikel 2 wordt aangenomen met 10 stemmen en 2 onthoudingen."))
        self.assertEqual(placed(found), [("Artikel 7.1.1 wordt eenparig aangenomen.", "Art. 7.1.1"),
                                         ("Het geheel van het aldus geamendeerde artikel 2 wordt aangenomen met 10 stemmen en 2 onthoudingen.", None)])

    def test_another_dotted_number_is_not_filed_under_this_one(self):
        found = read(ARTICLES_PART, ("nl", "Art. 9.1.11\nOver dit artikel worden geen opmerkingen gemaakt."),
                     ("nl", "Amendement nr. 5 en het aldus geamendeerde arti-\nkel 9.1.19 worden achtereenvolgens aangenomen met 11 stemmen."),
                     ("nl", "De artikelen 9.1.20 en 9.1.21 worden aangenomen met 11 stemmen."),
                     ("nl", "Dit artikel wordt aangenomen met 11 stemmen."))
        self.assertEqual([heading for _, heading in placed(found)], [None, None, "Art. 9.1.11"], "a sentence that names no number stays where it is printed")

    def test_a_range_holds_the_numbers_between_its_ends_and_one_named_number_is_enough(self):
        found = read(ARTICLES_PART, ("nl", "Art. 1.1 tot 1.4\nArtikel 1.2 wordt aangenomen met 11 tegen 4 stemmen."),
                     ("nl", "De artikelen 1.3 en 1.4 worden aangenomen met 10 tegen 4 stemmen."),
                     ("nl", "Artikel 1.5 wordt aangenomen met 10 tegen 4 stemmen."),
                     ("nl", "Amendement nr. 1 tot wijziging van artikel 1.2 en artikel 2 wordt verworpen met 10 stemmen."))
        self.assertEqual([heading for _, heading in placed(found)], ["Art. 1.1 tot 1.4", "Art. 1.1 tot 1.4", None, "Art. 1.1 tot 1.4"])

    def test_whole_number_headings_keep_a_sentence_where_it_is_printed(self):
        found = read(ARTICLES_PART, ("nl", "Art. 4\nArtikel 3 wordt eenparig aangenomen."))
        self.assertEqual([heading for _, heading in placed(found)], ["Art. 4"])

    def test_headings_with_a_wrapped_title_or_two_titled_articles(self):
        for text, articles, ends in (
                ("Art. 9.1.19. Opzegging van de borgtocht\nvoor onbepaalde duur", ("9.1.19",), False),
                ("Art. 7.4.38. Overlijden, ontbinding, insolvabiliteit of\nhandelingsonbekwaamheid van de lasthebber", ("7.4.38",), False),
                ("Art. 7.2.2. Qualification: vente ou contrat de service", ("7.2.2",), False),
                ("Art. 9.1.20. (Omvang van de dekking) en art. 9.1.21.\n(Pluraliteit van borgen)", ("9.1.20", "9.1.21"), False),
                ("Art. 9.1.4. (Naissance) à 9.1.7. (Interprétation)", ("9.1.4", "9.1.7"), True),
                ("Art. 9.1.38. (Recht op terugvordering van de zekerheids-\nsteller) tot art. 9.1.41. (Rechten van de zekerheidssteller\nvan de autonome garantie na nakoming)",
                 ("9.1.38", "9.1.41"), True)):
            with self.subTest(text=text):
                found = passages.heading_lines(SimpleNamespace(text=text), dotted=True)
                self.assertEqual([(line, heading.articles, heading.ends_only) for line, heading in found], [(0, articles, ends)])
                self.assertEqual(passages.heading_lines(SimpleNamespace(text=text)), [], "the readers of main documents keep to whole numbers")

    def test_the_first_lines_of_a_quoted_article_are_no_heading(self):
        for text in ("Art. 7.2.3. De koper betaalt de prijs op de plaats\nen op het tijdstip die",
                     "Art. 7.2.3. De verkoper levert het goed\naan de koper.",
                     "Art. 7.2.3. De verkoper levert het goed,\nmet toebehoren",
                     "Artikel 7.2.3 van het Burgerlijk Wetboek regelt\nde levering van het goed"):
            with self.subTest(text=text):
                self.assertEqual(passages.heading_lines(SimpleNamespace(text=text), dotted=True), [])


class OutsideTests(SimpleTestCase):
    def test_a_resolution_is_voted_under_its_own_heading_and_read(self):
        found = read(("nl", PART_NL), ("fr", PART_FR), ("nl", "Considerans A wordt eenparig aangenomen."), ("fr", "Le considérant A est adopté à l'unanimité."))
        self.assertEqual([(p.kind, p.follows) for p in found.parts], [(reports.VOTES, False)])
        self.assertEqual(len(found.votes), 2)
        self.assertEqual(keys(found), [], "nothing is left unread, and no note about article headings for a part that has none to print")

    def test_a_narrative_sentence_of_the_discussion_is_stored_nowhere(self):
        found = read(("nl", "II. — ALGEMENE BESPREKING"), ("fr", "Il est dès lors impératif que le texte soumis soit adopté."),
                     ("nl", "Dat voorstel wordt echter verworpen."), ("nl", "De aldus gewijzigde artikelen 5 en 6 worden aangenomen."))
        self.assertEqual(found.votes, [], "outside a voting part a sentence without a result formula is no vote of record")
        self.assertNotIn("votes-outside", keys(found))

    def test_a_vote_of_record_outside_the_voting_parts_is_kept_under_its_part(self):
        found = read(("nl", "I. — INLEIDENDE UITEENZETTING"), ("nl", "De amendementen nrs. 1 tot 6 worden ingetrokken en vervangen door de nrs. 7 tot 12."),
                     ("nl", "II. — ALGEMENE BESPREKING"), ("nl", "De amendementen 9, 15 en 20 worden vervolgens door de indieners ingetrokken."),
                     ("nl", "Het geheel wordt bij naamstemming eenparig aangenomen."), ("nl", "“Het geheel wordt bij naamstemming eenparig aangenomen.”"))
        self.assertEqual([(found.parts[n].title, pi) for n, pi, _ in found.votes],
                         [("I. — INLEIDENDE UITEENZETTING", None), ("II. — ALGEMENE BESPREKING", None), ("II. — ALGEMENE BESPREKING", None)])

    def test_votes_before_the_first_heading_are_kept(self):
        found = read(("nl", "De artikelen 1 en 2 worden achtereenvolgens eenparig aangenomen."), ("nl", "I. — BIJKOMENDE OPMERKINGEN"))
        self.assertEqual([(found.parts[n].title, found.parts[n].kind) for n, _, _ in found.votes], [("", reports.OTHER)])
        only = read(("nl", "Het geheel van de aanbevelingen wordt bij naamstemming eenparig aangenomen."))
        self.assertEqual(len(only.votes), 1)
        self.assertFalse(only.refused)

    def test_a_quotation_left_open_in_a_voting_part_hides_no_vote(self):
        found = read(("nl", "III. — STEMMINGEN"), ("nl", "“Boek 7. Bijzondere contracten.\nArtikel 7.1.1 wordt eenparig aangenomen."))
        self.assertEqual(len(found.votes), 1, "the text voted on is quoted and its closing mark is often not printed")

    def test_a_quotation_running_over_several_sentences_is_not_read_outside_the_voting_parts(self):
        found = read(("nl", "II. — ALGEMENE BESPREKING"), ("nl", "De spreker citeert: “Het verslag luidde toen. Artikel 2 wordt eenparig aangenomen.”"))
        self.assertEqual(found.votes, [])
