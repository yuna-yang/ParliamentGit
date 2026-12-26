"""The reader of every vote of a plenary report (proceedings.votereader) and the reader of the list of sittings, on
built fixtures in the layouts measured on legislature 56. No request, no database."""
from datetime import date

from django.test import SimpleTestCase

from proceedings.report import ReportParseError, parse_report
from proceedings.sittinglist import SittingListError, parse_sitting_list
from proceedings.votereader import READER_VERSION, REMARK_WITHIN, read_votes

from . import report_builder
from .report_builder import ABST, NO, YES, nl, p
from .vote_fixtures import (ADOPTED, AMENDMENT_1, REMARK, block, carried, count_line, counted, group_block, heading, names, question, report56,
                            sitting_list, standard, taken)

F5 = '<script id="f5_cspm">(function(){var f5_cspm={f5_p:\'ABCDEF0123456789\'};})();</script>'


def one(body, annex="", **kw):
    """The votes of a report built from one agenda item."""
    item = heading(9, "Wetsontwerp houdende een test (1550/8)", "Projet de loi portant un test (1550/8)", anchor="_Toc9")
    return {v.number: v for v in read_votes(report56(item + body, annex, **kw)).votes}


class StandardSittingTests(SimpleTestCase):
    def check(self, found):
        self.assertEqual((found.held_on, found.part_printed, found.criv, found.markers), (date(2025, 12, 4), "Namiddag", [(56, 80)], 6))
        self.assertEqual(found.notes, [], "a speech before a vote, a remark right after its result: nothing is left unplaced")
        votes = {v.number: v for v in found.votes}
        self.assertEqual(sorted(votes), [1, 2, 3, 4, 5])
        self.assertEqual([v.not_read for v in found.votes], [""] * 5)
        self.assertEqual([(v.form, v.yes, v.no, v.abstain) for v in found.votes],
                         [("named", 3, 2, 1), ("named", 5, 0, 1), ("named", 4, 2, 0), ("count", 4, None, None), ("named", 6, 0, 0)])
        self.assertEqual(votes[1].names, {"yes": YES, "no": NO, "abstain": ABST})
        self.assertEqual((votes[1].body_yes, votes[1].body_no, votes[1].body_abstain, votes[1].body_total), (3, 2, 1, 6))
        self.assertEqual(votes[4].names, {"yes": [], "no": [], "abstain": []})
        first, second = votes[1].questions
        self.assertEqual((first.carried_over, second.carried_over), (False, True))
        self.assertEqual((first.question_nl, first.question_fr), (f"Stemming over {AMENDMENT_1[0]}", f"Vote sur {AMENDMENT_1[1]}"))
        self.assertIn("amendement nr. 3", second.question_nl)
        self.assertEqual((first.kind, first.kind_evidence, second.kind), ("amendment", "Stemming over amendement", "amendment"))
        self.assertEqual([(r.number, r.documents, r.printed, r.source) for r in first.references], [("1550", "8", "(1550/8)", "question")])
        self.assertEqual((first.outcome_nl, first.outcome_fr), ("Bijgevolg is het amendement verworpen.", "En conséquence, l'amendement est rejeté."))
        self.assertEqual(first.anchor, "_Toc12")
        self.assertEqual([h["text"][:30] for h in first.heading], ["12 Aangehouden amendementen op", "12 Amendements réservés au pro"])
        whole = votes[2].questions[0]
        self.assertEqual((whole.kind, whole.kind_evidence, whole.question_nl, whole.question_index), ("whole", "Geheel van", "", None))
        self.assertEqual([(r.number, r.source) for r in whole.references], [("1550", "heading")])
        self.assertEqual(whole.outcome_nl, ADOPTED[0])
        return votes

    def test_older_layout_with_the_newer_annex_heading(self):
        votes = self.check(read_votes(standard()))
        self.assertEqual({h["language"] for h in votes[2].questions[0].heading}, {""}, "an h2 says nothing reliable about its language")

    def test_newer_layout_with_cover_and_table_of_contents(self):
        raw = standard(layout="new")
        votes = self.check(read_votes(raw))
        self.assertEqual([h["language"] for h in votes[2].questions[0].heading], ["nl", "fr"])
        with self.assertRaises(ReportParseError, msg="the first reader looks for the date in the first 60 paragraphs"):
            parse_report(raw)

    def test_older_annex_heading_and_zero_padded_counts(self):
        self.check(read_votes(standard(old_annex=True)))

    def test_a_printed_note_about_a_vote_is_kept_as_printed_and_never_applied(self):
        votes = {v.number: v for v in read_votes(standard()).votes}
        self.assertEqual([r["text"] for r in votes[2].remarks], [REMARK])
        self.assertEqual(votes[2].names["yes"], YES + NO, "the ballots are the list of names, whatever the note says")
        self.assertEqual([v.remarks for n, v in votes.items() if n != 2], [[], [], [], []])

    def test_motion_count_and_two_dossier_numbers(self):
        votes = {v.number: v for v in read_votes(standard()).votes}
        motion, advice, two = votes[3].questions[0], votes[4].questions[0], votes[5].questions[0]
        self.assertEqual((motion.kind, motion.references), ("motion", []), "“(nr. 62)” is the number of an interpellation, not a document")
        self.assertEqual(motion.outcome_nl, "De eenvoudige motie is aangenomen. Bijgevolg vervalt de motie van aanbeveling.")
        self.assertEqual((advice.kind, advice.references, votes[4].body_yes), ("", [], 4))
        self.assertEqual(advice.outcome_nl, "Bijgevolg neemt de Kamer het verzoek aan.")
        self.assertEqual((two.kind, [(r.number, r.documents) for r in two.references]), ("", [("1551", "3"), ("1552", "2")]))

    def test_the_script_the_site_appends_does_not_become_a_name(self):
        votes = {v.number: v for v in read_votes(standard(tail=F5)).votes}
        self.assertEqual((votes[5].not_read, votes[5].names["yes"]), ("", YES + NO + ABST))

    def test_legislature_55_layout_reads_like_the_first_reader(self):
        raw = report_builder.report()
        old, new = parse_report(raw), read_votes(raw)
        self.assertEqual({v.number: v.names for v in new.votes}, {n: a.names for n, a in old.annex_votes.items()})
        self.assertEqual([(q.index, v.number, q.carried_over, q.outcome_nl) for v in new.votes for q in v.questions],
                         [(b.index, b.number, b.carried_over, b.outcome_nl) for b in sorted(old.body_votes, key=lambda b: (b.number, b.index))])
        self.assertEqual([v.not_read for v in new.votes], ["", "", ""])


class NotReadTests(SimpleTestCase):
    """A vote that does not add up is returned as not read, with the reason and without names; the others are read."""

    def refused(self, body, annex, **kw):
        votes = one(body + taken(2, 6, 0, 0), annex + names(2, YES + NO + ABST), **kw)
        self.assertEqual((votes[2].not_read, len(votes[2].names["yes"])), ("", 6), "one bad vote does not discard the others")
        self.assertEqual(votes[1].names, {"yes": [], "no": [], "abstain": []}, "no ballot of a vote that was not read")
        return votes[1].not_read

    def test_fewer_names_than_the_printed_count(self):
        reason = self.refused(taken(1, 3, 2, 1), names(1, YES[:2], NO, ABST, printed={"yes": 3}))
        self.assertEqual(reason, "“Ja” is printed as 3 and 2 name(s) are printed under it")

    def test_a_name_printed_twice_or_under_two_answers(self):
        self.assertIn("printed twice", self.refused(taken(1, 3, 2, 1), names(1, YES[:2] + YES[:1], NO, ABST)))
        self.assertEqual(self.refused(taken(1, 3, 2, 1), names(1, YES, NO[:1] + YES[:1], ABST)), "a name is printed under two answers")

    def test_text_that_is_no_name(self):
        reason = self.refused(taken(1, 3, 2, 1), names(1, YES[:2] + ["De vergadering wordt gesloten om 23.15 uur"], NO, ABST))
        self.assertIn("cannot be read as a name", reason)

    def test_counts_at_the_vote_and_with_the_names_differ(self):
        # Since vote-reader-0.4 (VOT-4) the vote is read with both values kept: tests/test_votereader_questions.py.
        votes = one(taken(1, 3, 2, 1), names(1, YES, NO[:1], ABST))
        self.assertEqual((votes[1].not_read, [c["words"] for c in votes[1].conflicts]), ("", ["the body prints 3/2/1, the annex 3/1/1"]))

    def test_total_is_not_the_sum(self):
        votes = one(taken(1, 3, 2, 1, total=7), names(1, YES, NO, ABST))
        self.assertEqual((votes[1].not_read, [c["words"] for c in votes[1].conflicts]), ("", ["printed total 7; the counts add up to 6"]))

    def test_incomplete_block_of_counts(self):
        cut = p("Ja") + p("3") + p("Oui") + p("Nee") + p("2") + p("Non")
        reason = self.refused(taken(1, 3, 2, 1, counts=cut), names(1, YES, NO, ABST))
        self.assertIn("the block of counts stops after 2 of its 4 lines", reason)

    def test_no_list_of_names_for_one_vote(self):
        self.assertEqual(self.refused(taken(1, 3, 2, 1), ""), "the annex prints no list of names for this vote")

    def test_a_vote_only_the_annex_lists(self):
        votes = one(taken(2, 6, 0, 0), names(1, YES, NO, ABST) + names(2, YES + NO + ABST))
        self.assertIn("no marker of it stands in the body", votes[1].not_read)
        self.assertEqual((votes[1].questions, votes[2].not_read), ([], ""))

    def test_a_marker_with_neither_counts_nor_the_question_about_an_earlier_result(self):
        # vote-reader-0.4: the problem marks the question; the vote taken before stays read.
        votes = one(taken(1, 3, 2, 1) + question(*AMENDMENT_1) + carried(1, ask=False), names(1, YES, NO, ABST))
        self.assertEqual(votes[1].not_read, "")
        self.assertIn("has neither a block of counts nor the question", votes[1].questions[1].not_read)
        never = one(question(*AMENDMENT_1) + carried(1, ask=False), names(1, YES, NO, ABST))
        self.assertIn("has neither a block of counts nor the question", never[1].not_read, "a vote with no result printed in the body is not read")

    def test_a_report_without_annex(self):
        found = read_votes(report56(heading(3, "Agenda", "Ordre du jour") + taken(1, 3, 0, 1) + taken(2, 4, 0, 0), criv=False, with_annex=False))
        self.assertEqual([(v.number, v.body_yes, v.yes, v.names["yes"]) for v in found.votes], [(1, 3, None, []), (2, 4, None, [])])
        # vote-reader-0.4: read with the counts at the vote, and the reason the names are not printed.
        self.assertTrue(all(not v.not_read and "has no annex" in v.names_not_printed for v in found.votes))
        self.assertEqual(found.criv, [])

    def test_a_vote_number_printed_for_two_votes(self):
        votes = one(taken(1, 3, 2, 1) + taken(1, 3, 2, 1), names(1, YES, NO, ABST))
        self.assertIn("printed for two votes that were taken", votes[1].not_read)


class CarriedOverAndSpecialTests(SimpleTestCase):
    def test_result_of_a_named_earlier_vote(self):
        body = taken(1, 3, 2, 1) + taken(2, 6, 0, 0) + question(*AMENDMENT_1) + carried(1, of=1)
        votes = one(body, names(1, YES, NO, ABST) + names(2, YES + NO + ABST))
        self.assertEqual(([q.carried_over for q in votes[1].questions], votes[1].not_read), ([False, True], ""))

    def test_previous_vote_must_be_the_one_taken_just_before(self):
        body = taken(1, 3, 2, 1) + taken(2, 6, 0, 0) + question(*AMENDMENT_1) + carried(1)
        votes = one(body, names(1, YES, NO, ABST) + names(2, YES + NO + ABST))
        self.assertEqual(votes[1].not_read, "", "vote-reader-0.4: the problem marks the question carried over, not the vote taken")
        self.assertIn("is not the vote taken just before it", votes[1].questions[1].not_read)

    def test_question_names_another_vote_than_the_marker(self):
        body = taken(1, 3, 2, 1) + taken(2, 6, 0, 0) + question(*AMENDMENT_1) + carried(1, of=2)
        votes = one(body, names(1, YES, NO, ABST) + names(2, YES + NO + ABST))
        self.assertEqual(votes[1].not_read, "")
        self.assertIn("names vote 2, the marker vote 1", votes[1].questions[1].not_read)

    def test_counts_per_language_group_are_kept_as_printed(self):
        counts = group_block([(2, 3, 1), (1, 2, 1), (0, 1, 1), (3, 6, 3)])
        votes = one(taken(1, 3, 2, 1, counts=counts), names(1, YES, NO, ABST))
        self.assertEqual((votes[1].not_read, votes[1].body_yes, votes[1].body_total), ("", 3, 6))
        self.assertEqual(votes[1].group_totals, {"columns": ["N", "Tot.", "F"], "yes": [2, 3, 1], "no": [1, 2, 1], "abstain": [0, 1, 1], "total": [3, 6, 3]})
        wrong = one(taken(1, 3, 2, 1, counts=group_block([(2, 3, 2), (1, 2, 1), (0, 1, 1), (3, 6, 3)])), names(1, YES, NO, ABST))
        self.assertIn("do not add up to the column “Tot.”", wrong[1].not_read)

    def test_electronic_count_must_agree_in_both_languages_and_with_the_annex(self):
        self.assertEqual(one(counted(1, 90), count_line(1, 90))[1].not_read, "")
        self.assertIn("different results", one(counted(1, 90, yes_fr=91), count_line(1, 90))[1].not_read)
        differ = one(counted(1, 90), count_line(1, 89))[1]  # vote-reader-0.4: both kept
        self.assertEqual((differ.not_read, [c["words"] for c in differ.conflicts]), ("", ["the body prints 90 members in favour, the annex 89"]))
        self.assertEqual(one(counted(1, 90) + taken(2, 6, 0, 0), names(2, YES + NO + ABST))[1].not_read, "the annex prints no line for this electronic count")
        self.assertIn("disagree on whether", one(counted(1, 6), names(1, YES + NO + ABST))[1].not_read)

    def test_french_label_first(self):
        votes = one(taken(1, 3, 2, 1, counts=block(3, 2, 1, french_first=True)), names(1, YES, NO, ABST, french_first=True))
        self.assertEqual((votes[1].not_read, votes[1].yes), ("", 3))


class KindAndReferenceTests(SimpleTestCase):
    def kind(self, title, asked=None):
        body = heading(4, title, title) + (question(*asked) if asked else "") + taken(1, 3, 2, 1)
        q = read_votes(report56(body, names(1, YES, NO, ABST))).votes[0].questions[0]
        return q.kind, [(r.printed, r.source) for r in q.references]

    def test_kind_only_from_the_first_printed_words(self):
        self.assertEqual(self.kind("Geheel van het wetsvoorstel (77/4)"), ("whole", [("(77/4)", "heading")]))
        self.assertEqual(self.kind("Wetsontwerp tot wijziging van het geheel van de regels (77/4)")[0], "", "“geheel” inside a title says nothing")
        self.assertEqual(self.kind("Motie van vertrouwen ingediend door de eerste minister"), ("motion", []))
        self.assertEqual(self.kind("Wetsontwerp (9/1)", ("artikel 5. (9/3)", "l'article 5. (9/3)")), ("article", [("(9/3)", "question")]))
        self.assertEqual(self.kind("Voorstel van resolutie (9/1)", ("punt 4. (9/4)", "le point 4. (9/4)"))[0], "point")
        self.assertEqual(self.kind("Wetsontwerp (9/1)", ("het subamendement nr. 7 op amendement nr. 2. (9/5)", "le sous-amendement n° 7. (9/5)"))[0], "amendment")

    def test_a_printed_question_decides_alone(self):
        kind, refs = self.kind("Geheel van het wetsvoorstel (77/4)", ("het verzoek tot terugzending.", "la demande de renvoi."))
        self.assertEqual((kind, refs), ("", []), "the heading names the item, the question the vote: neither kind nor number is borrowed")

    def test_what_is_and_is_not_a_document_reference(self):
        self.assertEqual(self.kind("Wetsontwerp (1619/7+8)")[1], [("(1619/7+8)", "heading")])
        self.assertEqual(self.kind("Wetsontwerp (853/1-8)")[1], [("(853/1-8)", "heading")])
        self.assertEqual(self.kind("Vraag van mevrouw X over de test (56001259P)")[1], [])
        self.assertEqual(self.kind("Interpellatie (nr. 62) en MOT nr. 62/1")[1], [])

    def test_a_number_printed_in_one_language_only_is_found(self):
        body = heading(4, "Wetsontwerp (nieuw opschrift)", "Projet de loi (nouvel intitulé) (551/7)") + taken(1, 3, 2, 1)
        q = read_votes(report56(body, names(1, YES, NO, ABST))).votes[0].questions[0]
        self.assertEqual([r.number for r in q.references], ["551"])

    def test_the_result_is_taken_right_after_the_vote_or_not_at_all(self):
        far = taken(1, 3, 2, 1, outcome=("", "")) + "".join(p(f"Tussenkomst {n}.") for n in range(8)) + nl("Bijgevolg is dit een latere zin.")
        q = one(far, names(1, YES, NO, ABST))[1].questions[0]
        self.assertEqual((q.outcome_nl, q.outcome_fr, q.outcome_index), ("", "", None))


ITEM = heading(9, "Wetsontwerp houdende een test (1550/8)", "Projet de loi portant un test (1550/8)", anchor="_Toc9")
SPEECH = nl("9.01 Cor Tester (Open): Mevrouw de voorzitster, ik heb nog een vraag.")


class NothingBorrowedTests(SimpleTestCase):
    """What stands near a vote and is not printed for it is not given to it (review of 2026-12-26): a question that was
    not put to a numbered vote, a note in brackets printed later, a bracket that is no document of a dossier."""

    def first(self, body, annex=None, item=ITEM):
        found = read_votes(report56(item + body, names(1, YES, NO, ABST) if annex is None else annex))
        return found, found.votes[0], found.votes[0].questions[0]

    def test_a_question_that_was_not_put_to_a_numbered_vote_is_not_given_to_the_next_vote(self):
        body = (question(*AMENDMENT_1) + nl("Het amendement wordt ingetrokken.") + nl("Wij stemmen nu over het geheel van het wetsvoorstel. (1777/4)")
                + taken(1, 3, 2, 1, outcome=ADOPTED))
        found, vote, q = self.first(body)
        self.assertEqual((vote.not_read, vote.names["yes"], q.outcome_nl), ("", YES, ADOPTED[0]), "the vote itself is read")
        self.assertEqual((q.question_nl, q.question_fr, q.question_index, q.kind, q.kind_evidence), ("", "", None, "", ""))
        self.assertEqual(q.references, [], "neither the amendment's number nor the heading's: the report prints no question for this vote")
        self.assertEqual(len(found.notes), 2, found.notes)
        self.assertIn("is followed by other text", found.notes[0])
        self.assertIn("Stemming over amendement nr. 1", found.notes[0])
        self.assertIn("vote 1", found.notes[1])
        self.assertIn("no document number and no kind are read for it", found.notes[1])

    def test_one_sentence_between_a_question_in_one_language_and_the_marker_is_enough(self):
        # Six paragraphs from question to marker, as when both languages are printed: the distance alone would not tell.
        body = nl(f"Stemming over {AMENDMENT_1[0]}") + nl("Het amendement wordt bij zitten en opstaan verworpen.") + taken(1, 3, 2, 1)
        found, _, q = self.first(body)
        self.assertEqual((q.question_nl, q.kind, q.references, len(found.notes)), ("", "", [], 2))

    def test_the_next_vote_under_the_heading_and_a_vote_with_its_own_question_are_read_as_before(self):
        body = (question(*AMENDMENT_1) + nl("Het amendement wordt ingetrokken.") + taken(1, 3, 2, 1) + taken(2, 6, 0, 0)
                + question(*AMENDMENT_1) + nl("Het amendement wordt ingetrokken.") + question("artikel 5. (1550/3)", "l'article 5. (1550/3)") + taken(3, 6, 0, 0))
        found = read_votes(report56(ITEM + body, names(1, YES, NO, ABST) + names(2, YES + NO + ABST) + names(3, YES + NO + ABST)))
        second, third = found.votes[1].questions[0], found.votes[2].questions[0]
        self.assertEqual([(r.printed, r.source) for r in second.references], [("(1550/8)", "heading")], "no question stood before this vote")
        self.assertEqual((third.kind, [(r.printed, r.source) for r in third.references]), ("article", [("(1550/3)", "question")]))
        self.assertEqual(len(found.notes), 3, found.notes)

    def test_a_question_dropped_before_a_new_heading_is_noted_and_changes_no_vote(self):
        body = question(*AMENDMENT_1) + nl("Het amendement wordt ingetrokken.") + heading(10, "Geheel van het wetsontwerp (1550/8)", "Ensemble (1550/8)") + taken(1, 3, 2, 1)
        found, _, q = self.first(body)
        self.assertEqual((q.kind, [(r.printed, r.source) for r in q.references], len(found.notes)), ("whole", [("(1550/8)", "heading")], 1))

    def test_a_bracket_far_after_a_vote_is_not_a_remark_about_it(self):
        later = ("".join(nl(f"9.{n:02d} Cor Tester (Open): Ik heb nog een vraag.") + nl("Het antwoord volgt.") for n in range(1, 15))
                 + p("(Over de motie wordt later gestemd.)") + p("(Les amendements et les articles sont réservés; il sera voté ultérieurement.)"))
        found, vote, _ = self.first(taken(1, 3, 2, 1) + p(REMARK) + later)
        self.assertEqual([r["text"] for r in vote.remarks], [REMARK])
        self.assertEqual(len(found.notes), 2, found.notes)
        self.assertTrue(all("does not stand right after a vote" in note for note in found.notes))
        self.assertIn("(Over de motie wordt later gestemd.)", found.notes[0])

    def test_a_remark_is_taken_only_before_the_next_speech_and_within_the_window(self):
        found, vote, _ = self.first(taken(1, 3, 2, 1) + SPEECH + p(REMARK))
        self.assertEqual((vote.remarks, len(found.notes)), ([], 1), "after a speech the note in brackets is no longer the vote's")
        filler = "".join(p(f"Mededeling {n}.") for n in range(REMARK_WITHIN))
        found, vote, _ = self.first(taken(1, 3, 2, 1, outcome=("", "")) + filler + p(REMARK))
        self.assertEqual((vote.remarks, len(found.notes)), ([], 1))
        found, vote, _ = self.first(taken(1, 3, 2, 1) + nl("Reden van onthouding? (Nee)") + p(REMARK) + p("(M. Cor Tester a voté comme son groupe.)"))
        self.assertEqual(([r["text"] for r in vote.remarks], found.notes), ([REMARK, "(M. Cor Tester a voté comme son groupe.)"], []))

    def test_a_bracket_with_a_number_of_four_digits_after_the_stroke_is_no_document(self):
        title = "Voorstel van resolutie over de begroting (2024/2025) en richtlijn (2019/1937), en het wetsontwerp (1619/7+8)"
        found = read_votes(report56(heading(4, title, title) + taken(1, 3, 2, 1) + taken(2, 6, 0, 0), names(1, YES, NO, ABST) + names(2, YES + NO + ABST)))
        for vote in found.votes:
            self.assertEqual([(r.number, r.printed) for r in vote.questions[0].references], [("1619", "(1619/7+8)")])
        self.assertEqual(len(found.notes), 2, "one note per bracket, not one per vote under the heading")
        self.assertIn("(2024/2025)", found.notes[0])
        self.assertIn("not read as a document of a dossier", found.notes[0])
        asked = question("artikel 5 van de wet (2019/1937). (9/3)", "l'article 5 de la loi (2019/1937). (9/3)")
        found, _, q = self.first(asked + taken(1, 3, 2, 1))
        self.assertEqual(([r.printed for r in q.references], len(found.notes)), (["(9/3)"], 1))


class NotAReportTests(SimpleTestCase):
    def test_refused_whole(self):
        for raw, words in ((b"<html><body><p>Even geduld</p></body></html>", "almost no text"), (b"", "cannot parse HTML"),
                           (b"<html><body><p>\x81</p></body></html>", "cannot decode report as 'windows-1252'")):
            with self.assertRaises(ReportParseError) as caught:
                read_votes(raw)
            self.assertIn(words, str(caught.exception))

    def test_a_sitting_without_votes_and_without_date_line(self):
        found = read_votes(report56(heading(1, "Vragen", "Questions") + "".join(p(f"Vraag {n}") for n in range(12)), date_line="", criv=False))
        self.assertEqual((found.held_on, found.votes, found.markers), (None, [], 0))

    def test_version(self):
        self.assertEqual(READER_VERSION, "vote-reader-0.4")


ROWS = [(159, "donderdag PM", "17 december 2026", "voorlopige versie"), (158, "woensdag PM", "16 december 2026", "nog niet beschikbaar"),
        (80, "donderdag PM", "4 december 2025", "definitieve versie"), (1, "donderdag PM", "4 juli 2024", "definitieve versie")]


class SittingListTests(SimpleTestCase):
    def test_rows_in_number_order(self):
        rows = parse_sitting_list(sitting_list(ROWS), 56)
        self.assertEqual([(r.number, r.held_on, r.day_printed, r.status_printed, r.available) for r in rows], [
            (1, date(2024, 7, 4), "donderdag PM", "definitieve versie", True), (80, date(2025, 12, 4), "donderdag PM", "definitieve versie", True),
            (158, date(2026, 12, 16), "woensdag PM", "nog niet beschikbaar", False), (159, date(2026, 12, 17), "donderdag PM", "voorlopige versie", True)])
        self.assertEqual(rows[1].report_url, "https://www.dekamer.be/doc/PCRI/html/56/ip080x.html")

    def test_the_list_is_refused_whole(self):
        for raw, words in ((sitting_list(ROWS, table=False), "0 tables with the id “lst”"), (sitting_list([]), "holds no sitting"),
                           (sitting_list(ROWS, legislature=55), "report 159 of legislature 55"),
                           (sitting_list(ROWS + [(80, "donderdag AM", "4 december 2025", "definitieve versie")]), "listed twice"),
                           (sitting_list([(7, "donderdag PM", "31 februari 2025", "definitieve versie")]), "not a valid date"),
                           (sitting_list([(7, "donderdag PM", "4 Dezember 2025", "definitieve versie")]), "not a date in Dutch"),
                           (sitting_list([(7, "donderdag PM", "4 december 2025", "")]), "no state of the report"),
                           (sitting_list(ROWS).replace(b"<TD align", b"<TD>x</TD><TD align", 1), "6 cells where 5 are expected")):
            with self.assertRaises(SittingListError) as caught:
                parse_sitting_list(raw, 56)
            self.assertIn(words, str(caught.exception))
