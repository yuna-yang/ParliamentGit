"""Fix item VOT-4 (vote-reader-0.4): questions, results and printed conflicts. A problem marks the smallest unit it
touches (a question, the names of a vote, or the vote) and never refuses the vote taken; "een vorige stemming" means
the vote the marker names, taken earlier; the result of a count printed as green lights, or not at all in the body,
is read; a vote without quorum is stored as "quorum not reached, n took part"; an explanation of vote keeps its
question; values the report prints twice differently are both kept, with their source and place; a vote whose names
the report does not print keeps its counts. Offline: every report is built here, on the cases of the diagnosis (s48,
s49, s72, s81, s92, s95, s97, s102, s110, s135, s140, s145, s146, s155, s159, and the naturalisation headings)."""
import csv
import io
import json

from django.test import Client, SimpleTestCase

from proceedings import votereader
from proceedings.models import RollCall, VoteQuestion, VoteReference
from proceedings.votereader import read_votes
from releases.datasets import BY_NAME, csv_lines

from .report_builder import ABST, NO, YES, fr, nl, p
from .test_bulkvotes import DEFINITIVE, BulkVoteBase, VoteSite
from .test_votereader_grammar import REJECTED, count_heading, item, marked, quorum_report, votes_of
from .vote_fixtures import AMENDMENT_1, AMENDMENT_3, BEGIN, block, carried, count_line, counted, heading, names, question, report56, taken

EARLIER = (nl("Mag de uitslag van een vorige stemming ook gelden voor deze stemming? (Ja)")
           + fr("Peut-on considérer que le résultat d’un vote précédent est valable pour celui-ci? (Oui)"))
PREVIOUS = (nl("Mag de uitslag van de vorige stemming ook gelden voor deze stemming? (Ja)")
            + fr("Peut-on considérer que le résultat du vote précédent est valable pour celui-ci? (Oui)"))
TWO = names(1, YES, NO, ABST) + names(2, YES + NO + ABST)


def took_part(n):
    return nl(f"{n} leden hebben deelgenomen aan de stemming. Het quorum is niet bereikt.") + fr(f"{n} membres ont pris part au vote. Le quorum n'est donc pas atteint.")


def carry(asked, number):
    return question(*AMENDMENT_3) + asked + p(f"(Stemming/vote {number})") + REJECTED


class VersionTests(SimpleTestCase):
    def test_version(self):
        self.assertEqual(votereader.READER_VERSION, "vote-reader-0.4")


class CarryOverTests(SimpleTestCase):
    """vote:P5: which earlier vote a carry-over question means; a problem with it marks only that question."""

    def test_an_earlier_vote_is_the_one_the_marker_names_when_it_was_taken_before(self):
        """s102 v37: vote 38 is taken between vote 37 and the eight questions that apply "een vorige stemming"."""
        body = item(marked("(Stemming/vote 1)") + marked("(Stemming/vote 2)", 6, 0, 0) + carry(EARLIER, 1) + carry(EARLIER, 1))
        found = read_votes(report56(body, TWO))
        vote = found.votes[0]
        self.assertEqual((vote.not_read, vote.names["yes"], [q.carried_over for q in vote.questions]), ("", YES, [False, True, True]))
        self.assertEqual([q.not_read for q in vote.questions], ["", "", ""])
        self.assertEqual(found.notes, [])

    def test_an_earlier_vote_must_have_been_taken(self):
        body = item(marked("(Stemming/vote 2)", 6, 0, 0) + carry(EARLIER, 1) + marked("(Stemming/vote 1)"))
        vote = votes_of(report56(body, TWO))[1]
        carried = vote.questions[0]
        self.assertEqual((carried.carried_over, vote.not_read), (True, ""), "the vote taken afterwards is read")
        self.assertIn("vote 1 was not taken before it", carried.not_read)

    def test_the_previous_vote_must_be_the_one_taken_just_before(self):
        body = item(marked("(Stemming/vote 1)") + marked("(Stemming/vote 2)", 6, 0, 0) + carry(PREVIOUS, 1))
        vote = votes_of(report56(body, TWO))[1]
        self.assertEqual((vote.not_read, vote.names["no"]), ("", NO), "the vote taken is not refused for a question carried over")
        self.assertEqual(vote.questions[0].not_read, "")
        self.assertTrue(vote.questions[1].carried_over)
        self.assertIn("is not the vote taken just before it", vote.questions[1].not_read)

    def test_a_question_naming_another_vote_than_its_marker(self):
        asked = nl("Mag de uitslag van stemming 2 ook gelden voor deze stemming? (Ja)") + fr("Peut-on considérer que le résultat du vote 2 est valable pour celui-ci? (Oui)")
        vote = votes_of(report56(item(marked("(Stemming/vote 1)") + marked("(Stemming/vote 2)", 6, 0, 0) + carry(asked, 1)), TWO))[1]
        self.assertEqual(vote.not_read, "")
        self.assertIn("names vote 2, the marker vote 1", vote.questions[1].not_read)

    def test_the_two_languages_ask_about_different_votes(self):
        mixed = nl("Mag de uitslag van de vorige stemming ook gelden voor deze stemming? (Ja)") + fr("Peut-on considérer que le résultat d’un vote précédent est valable pour celui-ci? (Oui)")
        vote = votes_of(report56(item(marked("(Stemming/vote 1)") + carry(mixed, 1)), names(1, YES, NO, ABST)))[1]
        self.assertEqual(vote.not_read, "")
        self.assertIn("the Dutch and the French question", vote.questions[1].not_read)

    def test_a_bare_marker_of_a_vote_taken_earlier_marks_only_its_question(self):
        body = item(marked("(Stemming/vote 1)") + question(*AMENDMENT_3) + p("(Stemming/vote 1)") + REJECTED)
        vote = votes_of(report56(body, names(1, YES, NO, ABST)))[1]
        self.assertEqual((vote.not_read, vote.questions[1].carried_over), ("", False))
        self.assertIn("neither a block of counts nor the question", vote.questions[1].not_read)


class CountsInWordsTests(SimpleTestCase):
    """vote:P2 and vote:P6: the result of an electronic count printed as green lights, or not at all in the body."""

    def test_the_green_lights_give_the_figure_of_a_quorum_count(self):
        """s48: "Er branden 76 groene lichtjes; de andere lichtjes spelen geen rol." and "Ja 76 Oui" in the annex."""
        found = read_votes(quorum_report("Elektronische telling – Comptage électronique: 1"))
        vote = found.votes[0]
        self.assertEqual((vote.form, vote.body_yes, vote.yes, vote.not_read, vote.conflicts), ("count", 76, 76, "", []))
        self.assertEqual(vote.questions[0].outcome_nl, "Bijgevolg is het quorum bereikt.")
        self.assertEqual(found.notes, [])

    def test_the_green_lights_after_a_plain_marker_state_a_count(self):
        """s92 v1 and v2: "(Stemming/vote 1)", then the green lights with a sentence after them."""
        body = item(p("(Stemming/vote 1)") + nl("Er branden 53 groene lichtjes; de andere lichtjes spelen geen rol. Dat betekent dat 53 leden de urgentie steunen.")
                    + p("(Stemming/vote 2)") + nl("Er branden 74 groene lichtjes; de andere lichtjes spelen geen rol. 74 leden stemmen tegen het urgentieverzoek."))
        votes = votes_of(report56(body, count_heading("Elektronische telling – Comptage électronique: 1", 53) + count_heading("Elektronische telling – Comptage électronique: 2", 74)))
        self.assertEqual([(v.form, v.body_yes, v.yes, v.not_read) for v in votes.values()], [("count", 53, 53, ""), ("count", 74, 74, "")])
        self.assertTrue(votes[1].questions[0].outcome_nl.endswith("Dat betekent dat 53 leden de urgentie steunen."), "the sentence goes on with its own result")

    def test_a_count_whose_body_prints_no_figure_is_read_from_the_annex(self):
        """s50: after the marker of the count only "Het quorum is bereikt."."""
        body = item(p("(Elektronische telling/comptage électronique 1)") + nl("Het quorum is bereikt.") + fr("Le quorum est atteint."))
        vote = votes_of(report56(body, count_heading("Elektronische telling – Comptage électronique: 1", 76)))[1]
        self.assertEqual((vote.form, vote.body_yes, vote.yes, vote.not_read, vote.status), ("count", None, 76, "", ""))
        self.assertEqual(vote.questions[0].outcome_nl, "Het quorum is bereikt.")

    def test_a_count_after_which_the_report_states_the_quorum_not_reached(self):
        """s49: "(Elektronische telling/comptage électronique 1)", then "Het quorum is niet bereikt." / "Le quorum n'est
        pas atteint.": the status no-quorum, as for a vote (s110). The body prints no number who took part, so none is
        stored; the figure of the count is the annex's."""
        body = item(p("(Elektronische telling/comptage électronique 1)") + nl("Het quorum is niet bereikt.") + fr("Le quorum n'est pas atteint."))
        vote = votes_of(report56(body, count_heading("Elektronische telling – Comptage électronique: 1", 75)))[1]
        self.assertEqual((vote.form, vote.body_yes, vote.yes, vote.not_read, vote.status, vote.took_part, vote.body_total, vote.conflicts),
                         ("count", None, 75, "", "no-quorum", None, None, []))
        self.assertEqual(vote.questions[0].outcome_nl, "Het quorum is niet bereikt.", "the sentence is kept as the result printed")

    def test_a_count_whose_body_and_annex_differ_keeps_both(self):
        vote = votes_of(report56(item(counted(1, 90)), count_line(1, 89)))[1]
        self.assertEqual((vote.not_read, vote.body_yes, vote.yes), ("", 90, 89))
        self.assertEqual([(c["unit"], [(v["source"], v["value"]) for v in c["values"]]) for c in vote.conflicts],
                         [("counts", [("body of the report", {"yes": 90}), ("annex of the report", {"yes": 89})])])


class QuorumTests(SimpleTestCase):
    """vote:P7: "65 leden hebben deelgenomen aan de stemming. Het quorum is niet bereikt." Owner default: "quorum not
    reached, n took part", never a rejection."""

    def test_a_vote_without_quorum_and_without_counts_in_the_body(self):
        """s110 v1: the ritual, the marker, the participation in both languages; the annex lists 0, 65 (here 2) and 0."""
        found = read_votes(report56(item(BEGIN + p("(Stemming/vote 1)") + took_part(2)), names(1, (), YES[:2], ())))
        vote = found.votes[0]
        self.assertEqual((vote.status, vote.body_total, vote.not_read, vote.names["no"], vote.conflicts), ("no-quorum", 2, "", YES[:2], []))
        self.assertEqual((vote.questions[0].carried_over, vote.questions[0].not_read), (False, ""))
        self.assertEqual(vote.questions[0].outcome_nl, "2 leden hebben deelgenomen aan de stemming. Het quorum is niet bereikt.", "the result as printed")
        self.assertEqual(found.notes, [])

    def test_a_vote_with_counts_whose_quorum_was_not_reached(self):
        """s155 v2: "Ja 74 / Nee 1 / Onthoudingen 0 / Totaal 75", then "75 leden hebben deelgenomen ...": stored before
        this item as an ordinary vote."""
        vote = votes_of(report56(item(question(*AMENDMENT_1) + BEGIN + p("(Stemming/vote 1)") + block(3, 2, 1) + took_part(6)), names(1, YES, NO, ABST)))[1]
        self.assertEqual((vote.status, vote.body_total, vote.yes, vote.not_read, vote.conflicts), ("no-quorum", 6, 3, "", []))

    def test_the_figure_of_who_took_part_against_the_total(self):
        vote = votes_of(report56(item(BEGIN + p("(Stemming/vote 1)") + block(3, 2, 1) + took_part(7)), names(1, YES, NO, ABST)))[1]
        self.assertEqual((vote.status, vote.not_read), ("no-quorum", ""))
        self.assertEqual([(c["unit"], [v["value"] for v in c["values"]]) for c in vote.conflicts], [("took-part", [{"total": 6}, {"took_part": 7}])])
        lacking = votes_of(report56(item(BEGIN + p("(Stemming/vote 1)") + took_part(3)), names(1, (), YES[:2], ())))[1]
        self.assertEqual([(c["unit"], [(v["source"], v["value"]) for v in c["values"]]) for c in lacking.conflicts],
                         [("took-part", [("body of the report", {"took_part": 3}), ("annex of the report", {"total": 2})])])

    def test_a_vote_after_which_only_the_quorum_is_stated(self):
        """The statement without the number who took part: no-quorum, nothing to compare with the annex, no conflict."""
        vote = votes_of(report56(item(BEGIN + p("(Stemming/vote 1)") + nl("Het quorum is niet bereikt.") + fr("Le quorum n'est pas atteint.")),
                                 names(1, (), YES[:2], ())))[1]
        self.assertEqual((vote.status, vote.took_part, vote.body_total, vote.not_read, vote.names["no"], vote.conflicts), ("no-quorum", None, None, "", YES[:2], []))


class ExplanationOfVoteTests(SimpleTestCase):
    """vote:P8 (s72, s95, s97): an explanation of vote between a question and its marker does not orphan the question."""

    def assertKept(self, between):
        found = read_votes(report56(item(question(*AMENDMENT_1) + between + BEGIN + p("(Stemming/vote 1)") + block(3, 2, 1) + REJECTED), names(1, YES, NO, ABST)))
        q = found.votes[0].questions[0]
        self.assertEqual((q.kind, [r.printed for r in q.references], found.notes), ("amendment", ["(1550/8)"], []))
        self.assertTrue(q.question_nl)

    def test_a_numbered_speech_and_the_chair(self):
        self.assertKept(nl("07.01 Dieter Keuten (VB): Ik wil mijn stemverklaring beginnen.") + nl("Optimist of pessimist, het verdient steun.")
                        + nl("De voorzitter: Bedankt, mijnheer Keuten.") + p("(Applaus)") + fr("(Applaudissements)"))

    def test_a_member_asking_the_floor(self):
        self.assertKept(nl("Mevrouw Bury vraagt het woord.") + nl("29.01 Katleen Bury (VB): Mijnheer de voorzitter, ik herhaal het.")
                        + nl("De voorzitter: Wij gaan nu over tot de stemming. Een stemverklaring kan straks bij het geheel."))

    def test_a_speech_not_closed_by_the_start_of_the_vote_still_orphans(self):
        body = question(*AMENDMENT_1) + nl("07.01 Dieter Keuten (VB): Ik wil mijn stemverklaring beginnen.") + p("(Stemming/vote 1)") + block(3, 2, 1)
        found = read_votes(report56(item(body), names(1, YES, NO, ABST)))
        self.assertEqual((found.votes[0].questions[0].question_nl, len(found.notes)), ("", 2))

    def test_a_second_question_after_the_speech_is_the_one_voted_on(self):
        body = (question(*AMENDMENT_1) + nl("07.01 Dieter Keuten (VB): Ik heb een vraag.") + question(*AMENDMENT_3)
                + BEGIN + p("(Stemming/vote 1)") + block(3, 2, 1))
        q = read_votes(report56(item(body), names(1, YES, NO, ABST))).votes[0].questions[0]
        self.assertIn("amendement nr. 3", q.question_nl)


class ConflictTests(SimpleTestCase):
    """vote:P12, vote:P13 and vote:P17: the report prints two values; both are kept, the vote is read (owner default:
    keep the ballots), and nothing is corrected."""

    def test_counts_at_the_vote_and_with_the_names_differ(self):
        """s135 v10, s146 v12, s159 v21: "no" in the body, "abstained" in the annex, with the names."""
        found = read_votes(report56(item(question(*AMENDMENT_1) + taken(1, 3, 2, 1)), names(1, YES, ABST, NO)))
        vote = found.votes[0]
        self.assertEqual((vote.not_read, (vote.body_yes, vote.body_no, vote.body_abstain), (vote.yes, vote.no, vote.abstain), vote.names["abstain"]),
                         ("", (3, 2, 1), (3, 1, 2), NO))
        conflict, = vote.conflicts
        self.assertEqual((conflict["unit"], conflict["words"]), ("counts", "the body prints 3/2/1, the annex 3/1/2"))
        self.assertEqual([(v["source"], v["place"], v["value"]) for v in conflict["values"]],
                         [("body of the report", f"paragraph {vote.body_index}", {"yes": 3, "no": 2, "abstain": 1}),
                          ("annex of the report", f"paragraph {vote.annex_index}", {"yes": 3, "no": 1, "abstain": 2})])

    def test_a_printed_total_that_is_not_the_sum(self):
        """s102 v38 (Totaal 36 for 136), s159 v20 and v29: the vote and its names are kept."""
        vote = votes_of(report56(item(taken(1, 3, 2, 1, total=7)), names(1, YES, NO, ABST)))[1]
        self.assertEqual((vote.not_read, vote.names["yes"], vote.body_total), ("", YES, 7))
        conflict, = vote.conflicts
        self.assertEqual((conflict["unit"], conflict["words"]), ("total", "printed total 7; the counts add up to 6"))
        self.assertEqual([(v["source"], v["what"], v["value"]) for v in conflict["values"]],
                         [("body of the report", "total printed", {"total": 7}), ("body of the report", "yes, no and abstentions printed", {"yes": 3, "no": 2, "abstain": 1})])

    def test_the_two_languages_print_different_documents(self):
        """s146 v26: "(1696/5)" in the Dutch question, "(1695/5)" in the French."""
        asked = nl("Stemming over amendement nr. 9 van Kristien Verbelen cs op artikel 3. (1696/5)") + fr("Vote sur l'amendement n° 9 de Kristien Verbelen cs à l'article 3. (1695/5)")
        vote = votes_of(report56(item(asked + taken(1, 3, 2, 1)), names(1, YES, NO, ABST)))[1]
        q = vote.questions[0]
        self.assertEqual((vote.not_read, q.references, q.kind), ("", [], "amendment"))
        self.assertIn("(1696/5)", q.not_read)
        self.assertIn("(1695/5)", q.not_read)
        self.assertEqual([(c["unit"], c["questions"], [(v["source"], v["value"]) for v in c["values"]]) for c in vote.conflicts],
                         [("references", [q.index], [("Dutch column", "(1696/5)"), ("French column", "(1695/5)")])])

    def test_the_same_difference_on_the_questions_carried_over_is_one_conflict(self):
        """s146 v26 prints the same two numbers in six questions: one conflict, which names every question it is printed in."""
        asked = nl("Stemming over amendement nr. 9 van Kristien Verbelen cs op artikel 3. (1696/5)") + fr("Vote sur l'amendement n° 9 de Kristien Verbelen cs à l'article 3. (1695/5)")
        again = nl("Stemming over amendement nr. 10 van Kristien Verbelen cs op artikel 4. (1696/5)") + fr("Vote sur l'amendement n° 10 de Kristien Verbelen cs à l'article 4. (1695/5)")
        vote = votes_of(report56(item(asked + taken(1, 3, 2, 1) + again + carried(1)), names(1, YES, NO, ABST)))[1]
        self.assertEqual([q.references for q in vote.questions], [[], []])
        self.assertEqual([(c["unit"], c["questions"]) for c in vote.conflicts], [("references", [q.index for q in vote.questions])])

    def test_a_report_number_printed_without_brackets(self):
        """The naturalisation headings: "in haar verslag nr. 519/1" / "son rapport n° 519/1"."""
        title = heading(32, "Voorstel tot verwerping door de commissie voor de Naturalisaties van de dossiers die in haar verslag nr. 519/1 op bladzijde 3 zijn opgenomen",
                        "Proposition de rejet faite par la commission des Naturalisations en ce qui concerne les dossiers repris dans son rapport n° 519/1, à la page 3")
        found = read_votes(report56(title + taken(1, 3, 2, 1), names(1, YES, NO, ABST)))
        self.assertEqual([(r.number, r.documents, r.source) for r in found.votes[0].questions[0].references], [("519", "1", "heading")])


class NamesNotPrintedTests(SimpleTestCase):
    """vote:P9, vote:P10, vote:P11: the report prints the counts of a vote and not its names."""

    def test_a_report_without_annex(self):
        """s81: "Dit verslag heeft geen bijlage." and no section after it."""
        found = read_votes(report56(heading(3, "Agenda", "Ordre du jour") + taken(1, 3, 0, 1) + taken(2, 4, 0, 0), criv=False, with_annex=False))
        self.assertEqual([(v.not_read, v.body_yes, v.yes, v.names["yes"]) for v in found.votes], [("", 3, None, []), ("", 4, None, [])])
        self.assertTrue(all("no annex" in v.names_not_printed for v in found.votes))

    def test_names_not_available_for_technical_reasons(self):
        """s140 v4: the heading, the two sentences, the counts and no name."""
        annex = (names(1, YES, NO, ABST) + p("Naamstemming - Vote nominatif: 2") + nl("Wegens technische redenen is het detail van de stemming niet beschikbaar.")
                 + fr("Pour des raisons techniques, le détail du vote n'est pas disponible.") + block(3, 2, 1)[: -len(p("Totaal") + p("6") + p("Total"))]
                 + names(3, YES + NO + ABST))
        votes = votes_of(report56(item(taken(1, 3, 2, 1) + taken(2, 3, 2, 1) + taken(3, 6, 0, 0)), annex))
        vote = votes[2]
        self.assertEqual((vote.not_read, (vote.yes, vote.no, vote.abstain), vote.names, vote.conflicts), ("", (3, 2, 1), {"yes": [], "no": [], "abstain": []}, []))
        self.assertIn("technical reasons", vote.names_not_printed)
        self.assertEqual((votes[1].not_read, votes[3].not_read, votes[3].names["yes"]), ("", "", YES + NO + ABST))

    def test_the_file_ends_after_a_count_without_names(self):
        """s145 v8: "Onthoudingen 20 Abstentions" and nothing after it: the names are not printed in full."""
        last = names(2, YES, NO, ABST, printed={"abstain": 1}).replace(p(", ".join(ABST)), "")
        vote = votes_of(report56(item(taken(1, 3, 2, 1) + taken(2, 3, 2, 1)), names(1, YES, NO, ABST) + last))[2]
        self.assertEqual((vote.not_read, (vote.yes, vote.no, vote.abstain), vote.names["yes"]), ("", (3, 2, 1), []))
        self.assertIn("the report ends", vote.names_not_printed)

    def test_a_short_list_in_the_middle_of_the_annex_is_still_not_read(self):
        short = names(1, YES, NO, ABST, printed={"abstain": 1}).replace(p(", ".join(ABST)), "")
        vote = votes_of(report56(item(taken(1, 3, 2, 1) + taken(2, 6, 0, 0)), short + names(2, YES + NO + ABST)))[1]
        self.assertIn("is printed as 1 and 0 name(s)", vote.not_read)
        self.assertEqual(vote.names_not_printed, "")


class StoredAndShownTests(BulkVoteBase):
    def test_the_new_states_are_stored_shown_and_exported(self):
        asked = nl("Stemming over amendement nr. 9 van Cor Tester op artikel 3. (1696/5)") + fr("Vote sur l'amendement n° 9 de Cor Tester à l'article 3. (1695/5)")
        nine = nl("Mag de uitslag van stemming 9 ook gelden voor deze stemming? (Ja)") + fr("Peut-on considérer que le résultat du vote 9 est valable pour celui-ci? (Oui)")
        body = item(question(*AMENDMENT_1) + taken(1, 3, 2, 1, total=7) + carry(nine, 1)
                    + BEGIN + p("(Stemming/vote 2)") + took_part(2)
                    + asked + taken(3, 6, 0, 0))
        report = report56(body, names(1, YES, NO, ABST) + names(2, (), YES[:2], ()) + names(3, YES + NO + ABST))
        run = self.run_votes(VoteSite([(80, "donderdag PM", "4 december 2025", DEFINITIVE)], {80: report}))
        self.assertEqual((run.votes_read, run.votes_not_read, run.votes_annulled, run.ballots), (3, 0, 0, 14))
        rolls = {r.number: r for r in RollCall.objects.filter(sitting__number=80)}
        self.assertEqual([(r.status, r.not_read, r.totals_agree, r.ballots.count(), [c["unit"] for c in r.conflicts]) for r in rolls.values()],
                         [("", "", False, 6, ["total"]), ("no-quorum", "", False, 2, []), ("", "", False, 6, ["references"])])
        self.assertEqual(rolls[2].body_total, 2)
        unread = VoteQuestion.objects.get(roll_call=rolls[1], carried_over=True)
        self.assertIn("names vote 9, the marker vote 1", unread.not_read)
        self.assertFalse(VoteReference.objects.filter(question__roll_call=rolls[3]).exists(), "a question whose two languages differ is tied to no dossier")
        page = Client().get("/sittings/56/80/").content.decode()
        for words in ("printed total 7; the counts add up to 6", "quorum not reached, 2 took part", "names vote 9, the marker vote 1", "(1696/5)", "The sources differ"):
            self.assertIn(words, page)
        self.assertNotIn("rejected", page.split('id="v2"')[1].split("</article>")[0])
        self.assertIn("3 votes read", page)
        from reader.sittings import vote_figures
        figures = {f["key"]: f["value"] for f in vote_figures(56)}
        self.assertEqual((figures["votes_read"], figures["votes_no_quorum"], figures["votes_conflicts"], figures["votes_names_not_printed"], figures["votes_not_read"]),
                         (3, 1, 2, 0, 0))
        rows = [row for row in csv.DictReader(io.StringIO("".join(csv_lines(BY_NAME["votes"]))))]
        by_vote = {row["vote"]: row for row in rows if row["carried_over"] == "false"}
        self.assertEqual([(by_vote[n]["read"], by_vote[n]["status"]) for n in ("1", "2", "3")], [("true", ""), ("true", "no-quorum"), ("true", "")])
        self.assertEqual(json.loads(by_vote["1"]["conflicts"])[0]["words"], "printed total 7; the counts add up to 6")
        self.assertIn("names vote 9", next(row["question_not_read"] for row in rows if row["carried_over"] == "true"))
        listed = {v["vote"]: v for v in json.loads(Client().get("/api/v1/legislatures/56/votes/").content)["results"]}
        self.assertEqual([(listed[n]["read"], listed[n]["status"], [c["unit"] for c in listed[n]["conflicts"]]) for n in (1, 2, 3)],
                         [(True, None, ["total"]), (True, "no-quorum", []), (True, None, ["references"])])
        self.assertIn("names vote 9", listed[1]["questions"][1]["not_read"])

    def test_a_vote_whose_names_are_not_printed(self):
        report = report56(heading(3, "Agenda", "Ordre du jour") + taken(1, 3, 0, 1), criv=False, with_annex=False)
        run = self.run_votes(VoteSite([(80, "donderdag PM", "4 december 2025", DEFINITIVE)], {80: report}))
        self.assertEqual((run.votes_read, run.votes_not_read, run.ballots), (1, 0, 0))
        roll = RollCall.objects.get(sitting__number=80)
        self.assertEqual((roll.not_read, roll.totals_agree, roll.body_yes, roll.yes), ("", False, 3, None))
        self.assertIn("no annex", roll.names_not_printed)
        page = Client().get("/sittings/56/80/").content.decode()
        self.assertIn("no annex", page)
        self.assertIn("3 yes, 0 no, 1 abstained", page)
        listed = json.loads(Client().get("/api/v1/legislatures/56/votes/").content)["results"][0]
        self.assertEqual((listed["read"], "no annex" in listed["names_not_printed"]), (True, True))

    def test_a_figure_printed_once_is_not_stored_as_agreeing(self):
        """totals_agree says two printings were compared and agree: a count printed only at the vote (no annex) or only
        in the annex (s50) has nothing to compare with."""
        once_in_body = report56(heading(3, "Agenda", "Ordre du jour") + counted(1, 80), criv=False, with_annex=False)
        body = item(p("(Elektronische telling/comptage électronique 1)") + nl("Het quorum is bereikt.") + fr("Le quorum est atteint.")
                    + counted(2, 90))
        once_in_annex = report56(body, count_heading("Elektronische telling – Comptage électronique: 1", 76) + count_line(2, 90),
                                 sitting=81, date_line="Donderdag 11 december 2025")
        self.run_votes(VoteSite([(81, "donderdag PM", "11 december 2025", DEFINITIVE), (80, "donderdag PM", "4 december 2025", DEFINITIVE)],
                                {80: once_in_body, 81: once_in_annex}))
        rolls = {(r.sitting.number, r.number): r for r in RollCall.objects.select_related("sitting")}
        self.assertEqual({key: (r.not_read, r.body_yes, r.yes, r.totals_agree) for key, r in rolls.items()},
                         {(80, 1): ("", 80, None, False), (81, 1): ("", None, 76, False), (81, 2): ("", 90, 90, True)})

    def test_a_count_without_quorum_is_shown_without_a_number_who_took_part(self):
        body = item(p("(Elektronische telling/comptage électronique 1)") + nl("Het quorum is niet bereikt.") + fr("Le quorum n'est pas atteint."))
        report = report56(body, count_heading("Elektronische telling – Comptage électronique: 1", 75))
        run = self.run_votes(VoteSite([(80, "donderdag PM", "4 december 2025", DEFINITIVE)], {80: report}))
        self.assertEqual((run.votes_read, run.votes_no_quorum), (1, 1))
        page = Client().get("/sittings/56/80/").content.decode()
        self.assertIn("quorum not reached", page)
        self.assertIn("75 members answered yes", page)
        self.assertNotIn("None", page.split('id="v1"')[1].split("</article>")[0])
        self.assertNotIn("took part", page.split('id="v1"')[1].split("</article>")[0])


class DossierVotesPageTests(BulkVoteBase):
    def test_a_vote_whose_names_are_not_printed_points_to_no_list(self):
        """s140 v4 and s145 v8 on /d/56K1593/ and /d/56K1601/: the card says the names are not printed, and no line
        sends the reader to a list of them."""
        from .test_vote_pages import Base
        Base.dossiers(self, 1550)
        report = report56(heading(3, "Agenda", "Ordre du jour") + question(*AMENDMENT_1) + taken(1, 3, 0, 1), criv=False, with_annex=False)
        self.run_votes(VoteSite([(80, "donderdag PM", "4 december 2025", DEFINITIVE)], {80: report}))
        page = Client().get("/d/56K1550/votes/").content.decode()
        self.assertIn("Names:</strong> not printed", page)
        self.assertNotIn("are listed <a", page)
