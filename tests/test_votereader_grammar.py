"""Fix item VOT-3 (vote-reader-0.3): the vote reader's grammar of markers and headings. A marker is read in either
order of its two words and with spaces where the report puts them; the marker of an electronic count states that
form; a heading of the annex is read in either language order with any dash and a status in brackets; an annulled
vote is stored as annulled, with no result and no names; a list of names stops at any line shaped like a heading; the
section of electronic counts opens the annex; and a marker is carried over only when the question whether an earlier
result holds stands before it. Offline: every report is built here, on the cases of the diagnosis (s12, s22, s48, s49,
s60, s92, s96, s110, s117, s127)."""
import ast
import csv
import io
import json
from pathlib import Path

from django.conf import settings
from django.test import Client, SimpleTestCase

from proceedings import votereader
from proceedings.models import RollCall
from proceedings.votereader import read_votes
from releases.datasets import BY_NAME, csv_lines

from .report_builder import ABST, NO, YES, fr, nl, p
from .test_bulkvotes import DEFINITIVE, BulkVoteBase, VoteSite
from .vote_fixtures import AMENDMENT_1, AMENDMENT_3, BEGIN, block, count_line, heading, names, question, report56, result, taken

CARRY = (nl("Mag de uitslag van de vorige stemming ook gelden voor deze stemming? (Ja)")
         + fr("Peut-on considérer que le résultat du vote précédent est valable pour celui-ci? (Oui)"))
REJECTED = result("Bijgevolg is het amendement verworpen.", "En conséquence, l'amendement est rejeté.")
QUORUM = (nl("Er wordt overgegaan tot een elektronische telling.") + fr("Il est procédé au comptage électronique.")
          + p("(Elektronische telling/comptage électronique 1)") + nl("Er branden 76 groene lichtjes; de andere lichtjes spelen geen rol.")
          + nl("Bijgevolg is het quorum bereikt.") + fr("En conséquence, le quorum est atteint."))
TOLD = (nl("Uitslag van de telling: {n} leden hebben JA geantwoord.") + fr("Résultat du comptage: {n} membres ont répondu OUI."))


def votes_of(raw):
    return {v.number: v for v in read_votes(raw).votes}


def item(body):
    return heading(9, "Wetsontwerp houdende een test (1550/8)", "Projet de loi portant un test (1550/8)", anchor="_Toc9") + body


def marked(marker, yes=3, no=2, abstain=1):
    """A vote taken under a marker printed as given."""
    return BEGIN + p(marker) + block(yes, no, abstain) + REJECTED


def carried_as(marker):
    return question(*AMENDMENT_3) + CARRY + p(marker) + REJECTED


def count_heading(text, yes):
    return p(text) + p("Ja") + p(str(yes)) + p("Oui")


def quorum_report(line, yes=76):
    """s48, s49, s50: a report that prints "Dit verslag heeft geen bijlage." and then the section of electronic counts."""
    raw = report56(item(QUORUM), criv=False, with_annex=False)
    section = "<h1>ELEKTRONISCHE TELLING</h1><h1>COMPTAGE ELECTRONIQUE</h1>" + count_heading(line, yes)
    return raw.replace(b"</body>", section.encode("windows-1252") + b"</body>")


class IndependenceTests(SimpleTestCase):
    def test_the_reader_imports_nothing_from_the_cross_check(self):
        tree = ast.parse((Path(settings.BASE_DIR) / "proceedings" / "votereader.py").read_text(encoding="utf-8"))
        imported = [node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
        imported += [alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names]
        self.assertFalse([name for name in imported if "crosscheck" in name], imported)

    def test_version(self):
        self.assertEqual(votereader.READER_VERSION, "vote-reader-0.3")


class MarkerTests(SimpleTestCase):
    def test_a_marker_in_either_order_and_with_spaces_where_the_report_puts_them(self):
        for printed, read in (("(Stemming/vote 138 )", (138, "")), ("(Stemming/vote1 )", (1, "")), ("(Vote/stemming 61)", (61, "")),
                              ("(stemming / vote 7)", (7, "")), ("( Stemming/vote 2)", (2, "")),
                              ("(Elektronische telling/comptage électronique 1)", (1, "count")),
                              ("(Comptage electronique/Elektronische telling 2)", (2, "count"))):
            self.assertEqual(votereader.marker(printed), read, printed)
        for printed in ("(Stemming nr. 43 is geannuleerd.)", "(Le vote n° 43 est annulé.)", "(Stemming/stemming 4)", "(Stemming/comptage électronique 4)",
                        "(Stemming/vote)", "(Stemming/vote 4", "Stemming/vote 4", "(Stemming/vote 4 5)", "(1550/8)", "(Mevrouw X heeft zoals haar fractie gestemd.)"):
            self.assertIsNone(votereader.marker(printed), printed)

    def test_a_vote_marked_with_its_words_turned_round_is_read_with_its_further_questions(self):
        """s117: vote 61 is taken under "(Stemming/vote 61)" and applied to 14 further amendments under "(Vote/stemming 61)"."""
        body = item(question(*AMENDMENT_1) + marked("(Stemming/vote 61)") + "".join(carried_as("(Vote/stemming 61)") for _ in range(14)))
        found = read_votes(report56(body, names(61, YES, NO, ABST)))
        vote = found.votes[0]
        self.assertEqual((found.markers, vote.not_read, len(vote.questions), sum(q.carried_over for q in vote.questions)), (15, "", 15, 14))
        self.assertEqual(found.notes, [], "no question is taken for the question of no vote, no marker for a remark")
        self.assertTrue(all(q.references for q in vote.questions), "every carried question keeps its printed document number")

    def test_a_marker_with_a_space_before_its_bracket_or_none_before_its_number(self):
        """s60 vote 138 and s127 vote 1."""
        votes = votes_of(report56(item(question(*AMENDMENT_1) + marked("(Stemming/vote 1 )") + carried_as("(Stemming/vote1 )")), names(1, YES, NO, ABST)))
        self.assertEqual((votes[1].not_read, [q.carried_over for q in votes[1].questions]), ("", [False, True]))


class ElectronicCountTests(SimpleTestCase):
    def test_the_marker_of_an_electronic_count_states_its_form(self):
        """s96: "(Elektronische telling/comptage électronique 1)" with the sentences of the count, listed under the names."""
        body = item(p("(Elektronische telling/comptage électronique 1)") + TOLD.format(n=135))
        vote = votes_of(report56(body, count_heading("Elektronische telling – Comptage électronique: 1", 135)))[1]
        self.assertEqual((vote.form, vote.body_yes, vote.yes, vote.not_read), ("count", 135, 135, ""))

    def test_a_quorum_count_whose_section_follows_the_sentence_that_there_is_no_annex(self):
        """s48, s49, s50: the count is stored as a count with the annex's figure; the body prints its result in words
        this reader does not read, so the vote is not read, and says what is missing."""
        for line in ("Elektronische telling – Comptage électronique: 1", "Elektronische telling- Comptage électronique: 1"):
            found = read_votes(quorum_report(line))
            vote = found.votes[0]
            self.assertEqual((vote.number, vote.form, vote.yes, vote.annex_index is not None, vote.questions[0].carried_over), (1, "count", 76, True, False), line)
            self.assertIn("no sentence “Uitslag van de telling", vote.not_read)
            self.assertEqual(found.notes, [], line)

    def test_a_count_marker_followed_by_counts_of_a_vote_by_name_is_not_read(self):
        vote = votes_of(report56(item(marked("(Elektronische telling/comptage électronique 1)")), names(1, YES, NO, ABST)))[1]
        self.assertIn("names an electronic count", vote.not_read)

    def test_a_count_heading_in_either_language_order_with_any_dash(self):
        """s12, s22: "Comptage électronique – Elektronische telling: 2" heads a count, ends the list of names above it,
        and is never read as a name."""
        body = item(question(*AMENDMENT_1) + marked("(Stemming/vote 1)") + p("(Stemming/vote 2)") + TOLD.format(n=128))
        for text in ("Comptage électronique – Elektronische telling: 2", "Elektronische telling- Comptage électronique: 2",
                     "Elektronische telling – Comptage électronique:2", "elektronische telling - comptage electronique: 2"):
            votes = votes_of(report56(body, names(1, YES, NO, ABST) + count_heading(text, 128)))
            self.assertEqual([(v.number, v.form, v.not_read, v.yes) for v in votes.values()], [(1, "named", "", 3), (2, "count", "", 128)], text)
        found = read_votes(report56(item(p("(Stemming/vote 1)") + TOLD.format(n=133)), count_heading("Comptage électronique – Elektronische telling: 1", 133)))
        self.assertEqual((found.notes, found.votes[0].not_read), ([], ""), "s22: the first block of the annex is read, nothing left before it")

    def test_the_form_a_body_does_not_state_is_the_annex_heading(self):
        """s92: a marker followed by the result in words: the annex heads an electronic count; the vote keeps that form
        and is not read for want of a figure at the vote."""
        body = item(p("(Stemming/vote 1)") + nl("Er branden 53 groene lichtjes; de andere lichtjes spelen geen rol. 53 leden steunen de urgentie."))
        vote = votes_of(report56(body, count_heading("Elektronische telling – Comptage électronique: 1", 53)))[1]
        self.assertEqual((vote.form, vote.yes, vote.questions[0].carried_over), ("count", 53, False))
        self.assertIn("neither a block of counts", vote.not_read)


class CarriedOverTests(SimpleTestCase):
    def test_a_marker_without_counts_is_carried_over_only_after_the_question_about_an_earlier_result(self):
        """s110: "Uitslag van de stemming" and then a marker with the participation in words: not carried over."""
        body = item(BEGIN + p("(Stemming/vote 1)") + nl("65 leden hebben deelgenomen aan de stemming. Het quorum is niet bereikt."))
        vote = votes_of(report56(body, names(1, (), YES[:2], ())))[1]
        self.assertEqual(vote.questions[0].carried_over, False)
        self.assertIn("neither a block of counts", vote.not_read)

    def test_a_refused_carry_over_still_says_the_question_was_printed(self):
        body = item(marked("(Stemming/vote 1)") + marked("(Stemming/vote 2)", 6, 0, 0) + carried_as("(Stemming/vote 1)"))
        vote = votes_of(report56(body, names(1, YES, NO, ABST) + names(2, YES + NO + ABST)))[1]
        self.assertEqual([q.carried_over for q in vote.questions], [False, True])
        self.assertIn("is not the vote taken just before it", vote.not_read)

    def test_the_question_about_a_previous_vote_not_named_is_a_carry_over_question(self):
        """s102 v37: "Mag de uitslag van een vorige stemming ..." / "... le résultat d’un vote précédent ...", then a bare
        marker naming a vote taken earlier but not just before. The question is printed, so each is carried over; which
        earlier vote "een vorige" means is not settled here, so the vote is still not read, with that reason."""
        for apostrophe in ("’", "'"):
            some = (nl("Mag de uitslag van een vorige stemming ook gelden voor deze stemming? (Ja)")
                    + fr(f"Peut-on considérer que le résultat d{apostrophe}un vote précédent est valable pour celui-ci? (Oui)"))
            body = item(marked("(Stemming/vote 1)") + marked("(Stemming/vote 2)", 6, 0, 0)
                        + "".join(question(*AMENDMENT_3) + some + p("(Stemming/vote 1)") + REJECTED for _ in range(2)))
            found = read_votes(report56(body, names(1, YES, NO, ABST) + names(2, YES + NO + ABST)))
            vote = {v.number: v for v in found.votes}[1]
            self.assertEqual([q.carried_over for q in vote.questions], [False, True, True], apostrophe)
            self.assertIn("is not the vote taken just before it", vote.not_read, apostrophe)
            self.assertNotIn("neither a block of counts", vote.not_read, apostrophe)
            self.assertEqual(found.notes, [], apostrophe)  # no question is taken for one put to no vote
            self.assertTrue(all(q.question_nl and q.references for q in vote.questions[1:]), apostrophe)


class AnnexHeadingTests(SimpleTestCase):
    def test_a_heading_of_names_in_either_order_with_any_dash(self):
        for text in ("Naamstemming - Vote nominatif: 1", "Vote nominatif - Naamstemming: 001", "Naamstemming – Vote nominatif:1", "vote nominatif—naamstemming : 1"):
            raw = report56(item(marked("(Stemming/vote 1)")), names(1, YES, NO, ABST).replace("Naamstemming - Vote nominatif: 1", text, 1))
            vote = votes_of(raw)[1]
            self.assertEqual((vote.not_read, vote.names["no"]), ("", NO), text)

    def test_an_annulled_vote_has_no_result_and_no_names(self):
        """s60: vote 43 is stated annulled in the body, in both languages, and headed "(geannuleerd/annulé)" in the
        annex over a full list; vote 42 before it keeps its names and no remark."""
        body = item(question(*AMENDMENT_1) + marked("(Stemming/vote 42)", 3, 2, 1) + nl("(Stemming nr. 43 is geannuleerd.)") + fr("(Le vote n° 43 est annulé.)")
                    + question(*AMENDMENT_3) + marked("(Stemming/vote 44)", 6, 0, 0))
        annulled = names(43, YES[:1], NO, ABST).replace("Vote nominatif: 43", "Vote nominatif: 43 (geannuleerd/annulé)")
        found = read_votes(report56(body, names(42, YES, NO, ABST) + annulled + names(44, YES + NO + ABST)))
        votes = {v.number: v for v in found.votes}
        self.assertEqual(sorted(votes), [42, 43, 44])
        self.assertEqual([(v.status, v.not_read) for v in votes.values()], [("", ""), ("annulled", ""), ("", "")])
        self.assertEqual((votes[42].remarks, votes[42].names["abstain"]), ([], ABST))
        gone = votes[43]
        self.assertEqual((gone.yes, gone.no, gone.abstain, gone.body_yes, gone.names, gone.questions), (None, None, None, None, {"yes": [], "no": [], "abstain": []}, []))
        self.assertIsNotNone(gone.annex_index)
        self.assertEqual(found.notes, [])

    def test_an_annulled_vote_stated_in_one_place_only(self):
        body = item(marked("(Stemming/vote 1)") + nl("(Stemming nr. 2 is geannuleerd.)") + marked("(Stemming/vote 3)", 6, 0, 0))
        votes = votes_of(report56(body, names(1, YES, NO, ABST) + names(3, YES + NO + ABST)))
        self.assertEqual((votes[2].status, votes[2].not_read, votes[2].annex_index), ("annulled", "", None))
        heading_only = names(2, YES, NO, ABST).replace("Vote nominatif: 2", "Vote nominatif: 2 (geannuleerd/annulé)")
        votes = votes_of(report56(item(marked("(Stemming/vote 1)") + marked("(Stemming/vote 3)", 6, 0, 0)), names(1, YES, NO, ABST) + heading_only + names(3, YES + NO + ABST)))
        self.assertEqual((votes[2].status, votes[2].not_read), ("annulled", ""))

    def test_an_annulled_vote_that_the_body_marks_as_taken_is_not_read(self):
        heading_only = names(1, YES, NO, ABST).replace("Vote nominatif: 1", "Vote nominatif: 1 (geannuleerd/annulé)")
        vote = votes_of(report56(item(marked("(Stemming/vote 1)")), heading_only))[1]
        self.assertEqual(vote.status, "annulled")
        self.assertIn("states this vote annulled and the body marks it", vote.not_read)
        self.assertEqual(vote.names, {"yes": [], "no": [], "abstain": []})

    def test_a_status_this_reader_does_not_know_is_not_read(self):
        postponed = names(1, YES, NO, ABST).replace("Vote nominatif: 1", "Vote nominatif: 1 (uitgesteld/reporté)")
        vote = votes_of(report56(item(marked("(Stemming/vote 1)")), postponed))[1]
        self.assertIn("“(uitgesteld/reporté)”", vote.not_read)
        self.assertEqual(vote.status, "")

    def test_a_list_of_names_stops_at_any_line_shaped_like_a_heading(self):
        """A heading this reader does not know ends the list above it: it is noted, and never read as a name."""
        body = item(marked("(Stemming/vote 1)") + marked("(Stemming/vote 2)", 6, 0, 0))
        odd = p("Geheime stemming - Vote secret: 7") + p("Ja") + p("4") + p("Oui")
        found = read_votes(report56(body, names(1, YES, NO, ABST) + odd + names(2, YES + NO + ABST)))
        self.assertEqual([(v.number, v.not_read) for v in found.votes], [(1, ""), (2, "")])
        self.assertEqual(len(found.notes), 1)
        self.assertIn("Geheime stemming - Vote secret: 7", found.notes[0])


class StoredAndShownTests(BulkVoteBase):
    def test_an_annulled_vote_is_stored_without_ballots_and_shown_as_annulled(self):
        body = item(question(*AMENDMENT_1) + marked("(Stemming/vote 1)") + nl("(Stemming nr. 2 is geannuleerd.)") + fr("(Le vote n° 2 est annulé.)")
                    + marked("(Stemming/vote 3)", 6, 0, 0))
        annulled = names(2, YES, NO, ABST).replace("Vote nominatif: 2", "Vote nominatif: 2 (geannuleerd/annulé)")
        report = report56(body, names(1, YES, NO, ABST) + annulled + names(3, YES + NO + ABST))
        run = self.run_votes(VoteSite([(80, "donderdag PM", "4 december 2025", DEFINITIVE)], {80: report}))
        self.assertEqual((run.votes_read, run.votes_annulled, run.votes_not_read, run.ballots), (2, 1, 0, 12))
        roll = RollCall.objects.get(sitting__number=80, number=2)
        self.assertEqual((roll.status, roll.not_read, roll.yes, roll.totals_agree, roll.ballots.count()), ("annulled", "", None, False, 0))
        self.assertEqual(RollCall.objects.filter(sitting__number=80, status="").count(), 2)
        page = Client().get("/sittings/56/80/").content.decode()
        self.assertIn("annulled", page)
        self.assertIn('id="v2"', page)
        self.assertNotIn("None yes", page)
        figures = {f["key"]: f["value"] for f in __import__("reader.sittings", fromlist=["vote_figures"]).vote_figures(56)}
        self.assertEqual((figures["votes_read"], figures["votes_annulled"], figures["votes_not_read"]), (2, 1, 0))
        rows = {row["vote"]: row for row in csv.DictReader(io.StringIO("".join(csv_lines(BY_NAME["votes"]))))}
        self.assertEqual([(rows[n]["read"], rows[n]["not_read"], rows[n]["status"], rows[n]["yes"]) for n in ("1", "2")],
                         [("true", "", "", "3"), ("false", "", "annulled", "")])
        listed = {v["vote"]: v for v in json.loads(Client().get("/api/v1/legislatures/56/votes/").content)["results"]}
        self.assertEqual([(listed[n]["read"], listed[n]["status"], listed[n]["yes"]) for n in (1, 2)], [(True, None, 3), (False, "annulled", None)])
        self.assertEqual(json.loads(Client().get("/api/v1/legislatures/56/votes/80/2/ballots/").content)["count"], 0)
