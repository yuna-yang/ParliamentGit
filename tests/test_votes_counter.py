"""Fix item VOT-1 (vote-count-0.2): the cross-check reads the votes of a report with a recogniser of its own, not with the
vote reader's patterns. Lines are normalised (no spaces, accents folded, lower case); a marker is a bracketed line of
two label words and a number in either order; occurrences of every vote are counted; annex headings are read in any
order with any dash and a status in brackets; and the numbers must run from 1 to the highest without a gap. Offline:
every report is built here (the cases are those of the diagnosis: s12, s22, s48, s49, s60, s96, s117, s127, s129)."""
import ast
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from crosscheck import sittings as sitting_checks
from crosscheck import votes as second
from crosscheck.models import AGREE, DISAGREE, SittingCheck
from proceedings import votereader

from .report_builder import ABST, NO, YES, fr, nl, p
from .test_bulkvotes import DEFINITIVE, BulkVoteBase, VoteSite
from .vote_fixtures import (AMENDMENT_1, AMENDMENT_3, BEGIN, block, count_line, counted, heading, names, question, report56, result,
                            standard, taken)

ENC = "windows-1252"
CARRY = (nl("Mag de uitslag van de vorige stemming ook gelden voor deze stemming? (Ja)")
         + fr("Peut-on considérer que le résultat du vote précédent est valable pour celui-ci? (Oui)"))
REJECTED = result("Bijgevolg is het amendement verworpen.", "En conséquence, l'amendement est rejeté.")


def carried_as(marker):
    """A further question decided by applying the result of the vote just taken, with its marker printed as given."""
    return question(*AMENDMENT_3) + CARRY + p(marker) + REJECTED


def heading_line(text, yes):
    """An annex heading of an electronic count printed as given, with its one line of figures."""
    return p(text) + p("Ja") + p(str(yes)) + p("Oui")


class IndependenceTests(SimpleTestCase):
    SOURCE = Path(settings.BASE_DIR) / "crosscheck" / "votes.py"

    def test_the_check_imports_nothing_from_the_vote_reader(self):
        tree = ast.parse(self.SOURCE.read_text(encoding="utf-8"))
        imported = [node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
        imported += [alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names]
        self.assertFalse([name for name in imported if "proceedings" in name or "votereader" in name], imported)
        self.assertFalse([node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.level], "no relative import either")

    def test_no_pattern_of_the_reader_is_written_in_the_check(self):
        source = self.SOURCE.read_text(encoding="utf-8")
        patterns = [value.pattern for value in vars(votereader).values() if isinstance(value, re.Pattern)]
        patterns += [p.pattern for value in vars(votereader).values() if isinstance(value, tuple) for p in value if isinstance(p, re.Pattern)]
        self.assertGreater(len(patterns), 5)
        self.assertEqual([x for x in patterns if x in source], [])
        self.assertEqual(second.COUNTER, "vote-count-0.2")


class NormalisedLineTests(SimpleTestCase):
    def test_normal_form_has_no_space_no_accent_and_no_capital(self):
        self.assertEqual(second.normal("(Elektronische telling/comptage électronique 1)"), "(elektronischetelling/comptageelectronique1)")
        self.assertEqual(second.normal("  Résultat du VOTE . "), "resultatduvote.")

    def test_a_marker_is_two_label_words_and_a_number_in_either_order(self):
        for printed, read in (("(Stemming/vote 138 )", (138, "")), ("(Stemming/vote1 )", (1, "")), ("(Vote/stemming 61)", (61, "")),
                              ("(stemming / vote 7)", (7, "")), ("(Elektronische telling/comptage électronique 1)", (1, "count")),
                              ("(Comptage electronique/Elektronische telling 2)", (2, "count"))):
            self.assertEqual(second.marker(second.normal(printed)), read, printed)
        for printed in ("(Stemming nr. 43 is geannuleerd.)", "(Le vote n° 43 est annulé.)", "(M. Denis Ducarme a voté comme son groupe.)",
                        "(Stemming/vote)", "(Stemming/stemming 4)", "(Stemming/vote 4", "Stemming/vote 4", "(Instemming)", "(1550/8)"):
            self.assertIsNone(second.marker(second.normal(printed)), printed)

    def test_an_annex_heading_in_any_order_with_any_dash_and_a_status(self):
        for printed, read in (("Naamstemming - Vote nominatif: 11", (11, "named", "")), ("Vote nominatif - Naamstemming: 071", (71, "named", "")),
                              ("Comptage électronique – Elektronische telling: 2", (2, "count", "")),
                              ("Elektronische telling- Comptage électronique: 1", (1, "count", "")),
                              ("elektronische telling — comptage electronique:3", (3, "count", "")),
                              ("Naamstemming - Vote nominatif: 43 (geannuleerd/annulé)", (43, "named", "annulled")),
                              ("Naamstemming - Vote nominatif: 44 (uitgesteld/reporté)", (44, "named", "(uitgesteld/reporte)"))):
            self.assertEqual(second.annex_heading(second.normal(printed)), read, printed)
        for printed in ("Naamstemming: 4", "Vote nominatif - Naamstemming", "Stemming over amendement nr. 3 - artikel: 4", "Ja 3 Oui",
                        "Naamstemming - Naamstemming: 4", "Naamstemming - Vote nominatif: 4a", "Naamstemming - Vote nominatif: 4 (x"):
            self.assertIsNone(second.annex_heading(second.normal(printed)), printed)


class CountTests(SimpleTestCase):
    def test_the_standard_sitting_reads_as_before_and_counts_every_occurrence(self):
        found = second.count(standard(), ENC)
        self.assertEqual((found["markers"], found["lists"]), ([1, 2, 3, 4, 5], [1, 2, 3, 4, 5]))
        self.assertEqual(found["occurrences"], {1: 2, 2: 1, 3: 1, 4: 1, 5: 1})
        self.assertEqual(found["carried"], {1: 1})
        self.assertEqual(found["at_vote"], {1: [3, 2, 1], 2: [5, 0, 1], 3: [4, 2, 0], 4: [4, None, None], 5: [6, 0, 0]})
        self.assertEqual(found["names"], {1: [3, 2, 1], 2: [5, 0, 1], 3: [4, 2, 0], 5: [6, 0, 0]})
        self.assertEqual(found["body_forms"], {1: "named", 2: "named", 3: "named", 4: "count", 5: "named"})
        self.assertEqual(found["annex_forms"], {1: "named", 2: "named", 3: "named", 4: "count", 5: "named"})
        self.assertEqual((found["status"], found["unnumbered"], found["gaps"]), ({}, [], []))

    def test_carried_markers_printed_otherwise_are_occurrences_of_the_same_vote(self):
        """s117: vote 61 was taken once and carried over to 14 further questions with the marker "(Vote/stemming 61)"."""
        body = question(*AMENDMENT_1) + taken(1, 3, 2, 1) + carried_as("(Vote/stemming 1)") * 14 + carried_as("(Stemming/vote1 )")
        found = second.count(report56(body, names(1, YES, NO, ABST)), ENC)
        self.assertEqual((found["markers"], found["occurrences"], found["carried"]), ([1], {1: 16}, {1: 15}))
        self.assertEqual(found["unnumbered"], [])

    def test_numbered_electronic_counts_in_the_quorum_form(self):
        """s48 and s49: a quorum count marked "(Elektronische telling/comptage électronique 1)", its heading in the annex with
        no space before the dash, after the sentence that the report has no annex."""
        body = (nl("Er wordt overgegaan tot een elektronische telling.") + fr("Il est procédé au comptage électronique.")
                + p("(Elektronische telling/comptage électronique 1)") + nl("Er branden 76 groene lichtjes; de andere lichtjes spelen geen rol."))
        raw = report56(body, heading_line("Elektronische telling- Comptage électronique: 1", 76), criv=False)
        found = second.count(raw, ENC)
        self.assertEqual((found["markers"], found["lists"], found["body_forms"], found["annex_forms"]), ([1], [1], {1: "count"}, {1: "count"}))
        self.assertEqual((found["in_annex"], found["at_vote"]), ({1: [76, None, None]}, {}))

    def test_a_count_heading_printed_french_first_ends_the_names_before_it(self):
        """s12: "Comptage électronique – Elektronische telling: 2" after the abstentions of vote 1 is a heading, not a name."""
        body = question(*AMENDMENT_1) + taken(1, 3, 2, 1) + counted(2, 4)
        raw = report56(body, names(1, YES, NO, ABST) + heading_line("Comptage électronique – Elektronische telling: 2", 4))
        found = second.count(raw, ENC)
        self.assertEqual((found["lists"], found["names"], found["in_annex"]), ([1, 2], {1: [3, 2, 1]}, {1: [3, 2, 1], 2: [4, None, None]}))
        self.assertEqual(found["annex_forms"], {1: "named", 2: "count"})

    def test_a_line_shaped_like_any_heading_ends_a_list_of_names(self):
        raw = report56(question(*AMENDMENT_1) + taken(1, 3, 2, 1), names(1, YES, NO, ABST) + p("Hoofdelijke stemming - Scrutin: 2") + p("Tester Cor"))
        self.assertEqual(second.count(raw, ENC)["names"], {1: [3, 2, 1]})

    def test_an_annulled_vote_is_a_numbered_vote_and_no_gap(self):
        """s60: vote 43 has no marker and its heading prints "(geannuleerd/annulé)"; a vote left out by every method is a gap."""
        body = (question(*AMENDMENT_1) + taken(1, 3, 2, 1) + p("(Stemming nr. 2 is geannuleerd.)") + p("(Le vote n° 2 est annulé.)")
                + taken(3, 3, 2, 1))
        annex =names(1, YES, NO, ABST) + p("Naamstemming - Vote nominatif: 2 (geannuleerd/annulé)") + names(3, YES, NO, ABST)
        found = second.count(report56(body, annex), ENC)
        self.assertEqual((found["markers"], found["lists"], found["status"], found["gaps"]), ([1, 3], [1, 2, 3], {2: "annulled"}, []))
        self.assertEqual(found["names"][1], [3, 2, 1], "the names of vote 1 stop at the heading of the annulled vote")
        missing = second.count(report56(body.replace("(Stemming nr. 2 is geannuleerd.)", ""), names(1, YES, NO, ABST) + names(3, YES, NO, ABST)), ENC)
        self.assertEqual(missing["gaps"], [2])

    def test_a_sign_of_a_vote_that_no_marker_numbers_is_listed(self):
        """A vote held ("Uitslag van de stemming", then counts) whose marker the recogniser cannot read is listed, never
        dropped; a marker that stands without the ritual (s129) still counts, and an electronic count that the report
        prints without a number (s117, art. 61 of the Rules) is not a numbered vote and no sign."""
        body = (question(*AMENDMENT_1) + taken(1, 3, 2, 1) + BEGIN + p("(Stemmung-vote 2)") + block(4, 2, 0) + REJECTED
                + nl("Vraagt iemand het woord voor een stemverklaring? (Nee)") + p("(Stemming/vote 3)") + block(5, 1, 0) + REJECTED
                + nl("Er wordt overgegaan tot een elektronische telling.") + nl("Uitslag van de telling: 100 leden hebben JA geantwoord.")
                + fr("Résultat du comptage: 100 membres ont répondu OUI."))
        found = second.count(report56(body, names(1, YES, NO, ABST) + names(3, YES, NO, ABST)), ENC)
        self.assertEqual((found["markers"], found["occurrences"]), ([1, 3], {1: 1, 3: 1}))
        self.assertEqual([sign["sign"] for sign in found["unnumbered"]], ["the sentence of the result of a vote", "a block of counts"])
        self.assertTrue(all(sign["text"] and isinstance(sign["line"], int) for sign in found["unnumbered"]))
        self.assertEqual(found["at_vote"], {1: [3, 2, 1], 3: [5, 1, 0]})

    def test_a_file_without_text_is_refused(self):
        with self.assertRaises(second.SecondReadError):
            second.count(b"<html><body><p>Even geduld</p></body></html>", ENC)
        with self.assertRaises(second.SecondReadError):
            second.count(b"\xff\xfe", "no-such-encoding")


SITTINGS = {80: "4 december 2025", 84: "8 januari 2026", 85: "15 januari 2026", 86: "22 januari 2026", 87: "29 januari 2026", 88: "5 februari 2026"}
DATES = {80: "Donderdag 4 december 2025", 84: "Donderdag 8 januari 2026", 85: "Donderdag 15 januari 2026", 86: "Donderdag 22 januari 2026",
         87: "Donderdag 29 januari 2026", 88: "Donderdag 5 februari 2026"}


def at(number, body, annex):
    return report56(body, annex, sitting=number, date_line=DATES[number])


class SittingCheckTests(BulkVoteBase):
    """The reader's stored votes against the check's reading: per vote, how often the body marks it, whether the annex
    lists it, its form, and the series 1..n."""

    def setUp(self):
        super().setUp()
        one = question(*AMENDMENT_1) + taken(1, 3, 2, 1)
        reports = {
            80: standard(),
            # s117: carried over with markers the reader does not know: one stored question, three printed markers
            84: at(84, one + carried_as("(Vote/stemming 1)") * 2, names(1, YES, NO, ABST)),
            # s12: an electronic count whose heading is printed French first: the reader finds no line of it in the annex
            85: at(85, one + counted(2, 4), names(1, YES, NO, ABST) + heading_line("Comptage électronique – Elektronische telling: 2", 4)),
            # s48: a numbered quorum count, which the reader does not store
            86: at(86, one + p("(Elektronische telling/comptage électronique 2)") + nl("Er branden 76 groene lichtjes."),
                   names(1, YES, NO, ABST) + heading_line("Elektronische telling- Comptage électronique: 2", 76)),
            # s60: vote 2 annulled and printed in the annex only
            87: at(87, one + taken(3, 3, 2, 1), names(1, YES, NO, ABST) + p("Naamstemming - Vote nominatif: 2 (geannuleerd/annulé)")
                   + names(3, YES, NO, ABST)),
            # a vote that no method finds: the series 1, 3 has a gap
            88: at(88, one + taken(3, 3, 2, 1), names(1, YES, NO, ABST) + names(3, YES, NO, ABST)),
        }
        rows = [(n, "donderdag PM", day, DEFINITIVE) for n, day in sorted(SITTINGS.items(), reverse=True)]
        self.run_votes(VoteSite(rows, reports))
        sitting_checks.run(56, kinds=["vote-numbers"])
        self.rows = {c.sitting.number: c for c in SittingCheck.objects.filter(kind="vote-numbers").select_related("sitting")}

    def test_the_standard_sitting_agrees_on_numbers_occurrences_lists_and_forms(self):
        row = self.rows[80]
        self.assertEqual((row.verdict, row.summary), (AGREE, "Three counts give the same 5 vote number(s), each marked as often in the body, "
                                                              "listed in the annex and of the same form."))
        reader, body, annex = (m["answer"] for m in row.methods)
        self.assertEqual((reader["in_body"], body["in_body"]), ({"1": 2, "2": 1, "3": 1, "4": 1, "5": 1}, {"1": 2, "2": 1, "3": 1, "4": 1, "5": 1}))
        self.assertEqual((reader["carried"], body["carried"], reader["in_annex"], annex["numbers"]), ({"1": 1}, {"1": 1}, [1, 2, 3, 4, 5], [1, 2, 3, 4, 5]))
        self.assertEqual((reader["forms"]["4"], body["forms"]["4"], annex["forms"]["4"]), ("count", "count", "count"))
        self.assertEqual(row.methods[1]["version"], "vote-count-0.2")

    def test_a_vote_marked_more_often_than_the_reader_stored_disagrees(self):
        row = self.rows[84]
        self.assertEqual((row.verdict, row.measure), (DISAGREE, 1))
        self.assertIn("vote 1: the reader stores 1 marker(s) (0 carried over), the second reading finds 3 (2 carried over)", row.summary)

    def test_a_list_the_reader_did_not_find_in_the_annex_disagrees(self):
        row = self.rows[85]
        self.assertEqual(row.verdict, DISAGREE)
        self.assertIn("vote 2: the reader read no line for it in the annex, the second reading finds its heading", row.summary)

    def test_a_numbered_count_the_reader_does_not_store_disagrees(self):
        row = self.rows[86]
        self.assertEqual(row.verdict, DISAGREE)
        self.assertEqual([m["answer"]["numbers"] for m in row.methods], [[1], [1, 2], [1, 2]])
        self.assertIn("vote 2: the reader stores no vote", row.summary)
        self.assertEqual(row.methods[1]["answer"]["forms"], {"1": "named", "2": "count"})

    def test_an_annulled_vote_is_listed_and_is_no_gap(self):
        row = self.rows[87]
        self.assertEqual(row.verdict, DISAGREE)
        self.assertEqual(row.methods[2]["answer"]["status"], {"2": "annulled"})
        self.assertIn("vote 2: the reader stores no vote, the second reading finds it in the annex (annulled)", row.summary)
        self.assertNotIn("missing from the series", row.summary)

    def test_a_number_no_method_finds_is_a_gap_in_the_series(self):
        row = self.rows[88]
        self.assertEqual((row.verdict, row.measure), (DISAGREE, 1))
        self.assertIn("The numbers do not run from 1 to 3 without a gap: 2 missing from the series in every method.", row.summary)

    def test_a_vote_stored_as_not_read_still_counts_its_markers(self):
        """The occurrences of a vote are compared whatever the reader then made of it."""
        self.assertEqual(self.rows[85].methods[0]["answer"]["in_body"], {"1": 1, "2": 1})
