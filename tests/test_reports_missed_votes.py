"""Committee votes the reader missed (change read-missed-committee-votes): a sentence cut by the end of a block, broken
words, other wordings of an act of the committee, and replies article by article inside the general discussion. Every
sentence here is made up after a form met on 2026-12-28 in the stored reports of legislature 56; nothing is fetched."""
from django.test import SimpleTestCase

from legislation import reports

from .test_reports_read_in_full import doc, keys, read, sentences_of, signed

VOTES = ("nl", "III. — STEMMINGEN")


def nl(*texts):
    return sentences_of(read(VOTES, *[("nl", text) for text in texts]))


def fr(*texts):
    return sentences_of(read(("fr", "III. — VOTES"), *[("fr", text) for text in texts]))


class CutSentenceTests(SimpleTestCase):
    def test_a_sentence_cut_by_the_end_of_a_block_is_read_on_in_its_own_language(self):
        self.assertEqual(sentences_of(read(VOTES, ("nl", "Amendement nr. 2 wordt aangenomen met 10 stemmen"), ("fr", "L'amendement n° 2 est adopté."),
                                           ("nl", "tegen 3."))),
                         ["Amendement nr. 2 wordt aangenomen met 10 stemmen tegen 3.", "L'amendement n° 2 est adopté."])

    def test_a_block_that_does_not_carry_the_sentence_on_is_left_alone(self):
        self.assertEqual(nl("Over dit punt sprak de commissie", "Artikel 3 wordt eenparig aangenomen."), ["Artikel 3 wordt eenparig aangenomen."])
        self.assertEqual(nl("De heer Tester vraagt of het amendement", "tijdig is ingediend."), [])


class MendedWordTests(SimpleTestCase):
    def test_a_letter_spaced_line_and_a_printed_count_without_its_participle(self):
        self.assertEqual(len(nl("Artikel 4 wordt a a n g e n o m e n met 9 stemmen tegen 2.")), 1)
        self.assertEqual(len(nl("Amendement nr. 3 wordt met 9 tegen 2 stemmen.")), 1)
        # Outside the voting parts a sentence without a result word is not taken.
        self.assertEqual(sentences_of(read(("nl", "II. — ALGEMENE BESPREKING"), ("nl", "Amendement nr. 3 wordt met 9 tegen 2 stemmen."))), [])


class WithdrawalTests(SimpleTestCase):
    def test_a_numbered_withdrawal_said_in_another_sentence(self):
        for sentence in ("De heer Tester (N) trekt vervolgens zijn amendement nr. 4 in.",
                         "Om die reden trekt de N-VA-fractie haar oorspronkelijke amendement nr. 1 in.",
                         "De heer Tester geeft aan amendement nr. 5 in te trekken ingevolge amendement nr. 9.",
                         "De heer Tester antwoordt dat het amendement nr. 3 omwille van de fout wordt ingetrokken.",
                         "Vervolgens geeft de heer Tester aan dat hij zijn amendementen nrs. 3 en 5 intrekt.",
                         "Mevrouw Tester dient amendement nr. 1 (DOC 56 0001/002) in, dat vervolgens wordt ingetrokken ten voordele van amendement nr. 4."):
            with self.subTest(sentence=sentence):
                self.assertEqual(nl(sentence), [sentence])
        for sentence in ("Mme Tester décide de retirer l'amendement n° 1 (DOC 56 0001/002).",
                         "M. Tester annonce retirer les amendements n° 3 et 4.",
                         "M. Tester répond que l'amendement n° 3 est retiré.",
                         "M. Tester annonce le retrait des amendements n° 3 et 4.",
                         "M. Tester décide de retirer l'amendement n ° 9."):
            with self.subTest(sentence=sentence):
                self.assertEqual(fr(sentence), [sentence])

    def test_a_wish_a_question_a_future_or_an_unnumbered_withdrawal_is_no_withdrawal(self):
        for sentence in ("De heer Tester wenst amendement nr. 4 in te trekken.", "Zal de heer Tester amendement nr. 4 intrekken?",
                         "De heer Tester vraagt of amendement nr. 4 wordt ingetrokken.", "De heer Tester trekt zijn amendement in."):
            with self.subTest(sentence=sentence):
                self.assertEqual(nl(sentence), [])
        for sentence in ("Mme Tester indique qu'elle souhaite retirer l'amendement n° 16.", "M. Tester annonce que les amendements nos 6 à 9 seront retirés."):
            with self.subTest(sentence=sentence):
                self.assertEqual(fr(sentence), [])


class CommitteeDecisionTests(SimpleTestCase):
    def test_a_decision_on_a_request_in_the_active_voice_or_a_further_request(self):
        for sentence in ("De commissie verwerpt het verzoek met 10 tegen 3 stemmen.",
                         "De commissie onderschrijft met 9 tegen 4 stemmen en 1 onthouding het standpunt van de minister.",
                         "De commissie heeft hun verzoek met 9 tegen 4 stemmen afgewezen.",
                         "Een tweede verzoek van het lid werd verworpen met 10 stemmen tegen 3."):
            with self.subTest(sentence=sentence):
                self.assertEqual(nl(sentence), [sentence])
        sentence = "La commission se rallie, par 10 voix contre 4, au point de vue de la ministre."
        self.assertEqual(fr(sentence), [sentence])
        sentence = "La commission souscrit, par 9 voix contre 4 et une abstention, à la position adoptée par la ministre."
        self.assertEqual(fr(sentence), [sentence])

    def test_a_report_approval_another_body_or_reported_speech_is_no_vote(self):
        for sentence in ("De commissie heeft het verslag goedgekeurd met 12 stemmen.", "De Europese Commissie verwerpt het verzoek met eenparigheid.",
                         "De heer Tester zegt dat de commissie het verzoek verwerpt.", "“De commissie verwerpt het verzoek met 10 tegen 3 stemmen.”"):
            with self.subTest(sentence=sentence):
                self.assertEqual(nl(sentence), [])


class RepliesInTheGeneralDiscussionTests(SimpleTestCase):
    ENTRIES = (("nl", "II. — BESPREKING"), ("nl", "A. Vragen van de leden"), ("nl", "De heer Tester stelt vragen."), ("nl", "B. Antwoorden van de minister"),
               ("fr", "B. Réponses du ministre"), ("nl", "Artikel 4"), ("nl", "De minister licht dit artikel toe."))

    def test_a_lettered_subdivision_with_article_headings_is_read_as_discussion(self):
        found = reports.read_report(doc([*self.ENTRIES, ("nl", "C. Replieken van de leden"), ("nl", "De heer Tester dankt."), VOTES,
                                         ("nl", "Artikel 4 wordt eenparig aangenomen."), signed()]))
        self.assertEqual([part.kind for part in found.parts], [reports.OTHER, reports.ARTICLES, reports.OTHER, reports.VOTES])
        self.assertEqual([p.heading.printed for _, p in found.passages], ["Artikel 4"])
        self.assertNotIn("Replieken", " ".join(str(p) for _, p in found.passages))
        self.assertNotIn("outside", keys(found))

    def test_a_subdivision_that_no_lettered_heading_closes_is_left_unread_and_said(self):
        found = reports.read_report(doc([*self.ENTRIES, VOTES, ("nl", "Artikel 4 wordt eenparig aangenomen."), signed()]))
        self.assertEqual(found.passages, [])
        self.assertIn("outside", keys(found))


class NotAnActOfTheCommitteeTests(SimpleTestCase):
    """Sentences a review made up against the first version of the new rules."""
    NL = ("De heer Tester trekt amendement nr. 3 niet in.",
          "De heer Tester deelt mee niet bereid te zijn amendement nr. 3 in te trekken.",
          "Mocht de minister dat bevestigen, dan trekt hij amendement nr. 3 in.",
          "De heer Tester geeft aan te overwegen amendement nr. 3 in te trekken.",
          "De heer Tester verklaart dat amendement nr. 3 pas in de plenaire vergadering wordt ingetrokken.",
          "De minister zegt dat in de Senaat amendement nr. 3 is ingetrokken.",
          "De spreker vraagt: aanvaardt de commissie het verzoek eenparig?",
          "Hopelijk aanvaardt de commissie het verzoek eenparig.",
          "De commissie hecht eraan dat de vraag eenparig wordt gesteld.",
          "Zodra amendement nr. 5 is aangenomen, trekt de heer Tester amendement nr. 3 in.",
          "Bij aanneming van amendement nr. 5 trekt de heer Tester amendement nr. 3 in.",
          "Een tweede vraag is of het voorstel dat met 9 stemmen tegen 3 werd aangenomen grondwettig is.")
    FR = ("M. Tester retire son amendement n° 3 si le ministre le confirme.",
          "En cas d'adoption de l'amendement n° 5, M. Tester retire son amendement n° 3.",
          "M. Tester retire son amendement n° 3, pour autant que le ministre confirme.",
          "Au cas où M. Tester retire son amendement n° 3, je retire le mien.",
          "Le ministre espère que M. Tester retire son amendement n° 3.",
          "Le ministre regrette que M. Tester retire son amendement n° 3.",
          "Selon l'orateur, la commission adopte la proposition à l'unanimité.",
          "La commission souscrit à la position adoptée à l'unanimité par le Conseil.",
          "La semaine passée, la commission a rejeté cette demande par 9 voix contre 3.",
          "Une deuxième demande porte sur la loi qui a été adoptée à l'unanimité.")

    def test_denied_conditional_reported_or_another_meetings(self):
        for language, sentences in (("nl", self.NL), ("fr", self.FR)):
            for sentence in sentences:
                with self.subTest(sentence=sentence):
                    self.assertIsNone(reports.read_vote(sentence, language))


class ContinuationBoundaryTests(SimpleTestCase):
    def test_a_vote_line_without_its_full_stop_takes_in_nothing_else(self):
        found = nl("Artikel 5 wordt aangenomen met 9 tegen 3 stemmen", "de heer Tester dient amendement nr. 4 in.")
        self.assertEqual(found, ["Artikel 5 wordt aangenomen met 9 tegen 3 stemmen"])

    def test_the_continuation_keeps_the_language_of_the_sentence(self):
        found = sentences_of(read(VOTES, ("nl", "Artikel 5 wordt aangenomen met 9 tegen 3 stemmen"), ("und", "en 1 onthouding"),
                                  ("fr", "par ailleurs, le ministre répond.")))
        self.assertEqual(found, ["Artikel 5 wordt aangenomen met 9 tegen 3 stemmen en 1 onthouding"])

    def test_a_speakers_initial_is_no_lettered_subdivision(self):
        found = read(("nl", "II. — BESPREKING"), ("nl", "B. De Tester (N) vraagt uitleg."), ("nl", "Artikel 1"), ("nl", "C. Tester (PS) antwoordt."))
        self.assertEqual([part.kind for part in found.parts], [reports.OTHER])
