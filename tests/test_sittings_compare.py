"""Fix item VOT-2 (sittings-rules-0.3, vote-count-0.3): the two vote checks of a sitting compare each vote with what
the report prints, source by source. The reader's stored figures (at the vote, in the annex, the ballots) are set
against the check's own second reading of the same places; a status the reader stores (annulled, quorum not reached)
is compared with what the second reading finds; and where both readings agree on each source but the body and the
annex print different figures, the row is "the sources differ" with both printed values. Offline: every report is
built here, after the cases of the diagnosis (s48, s49, s60, s81, s92, s102, s110, s135, s140, s146, s159)."""
from io import StringIO

from unittest import mock

from django.core.management import call_command
from django.test import SimpleTestCase

from crosscheck import sittings as sitting_checks
from crosscheck import votes as second
from crosscheck.models import AGREE, CONFLICT, DISAGREE, UNANSWERED, SittingCheck
from proceedings.models import Ballot, RollCall
from sources.bulk import import_legislature

from .report_builder import ABST, NO, YES, fr, nl, p
from .test_bulktexts import Site, page, policy
from .test_bulkvotes import DEFINITIVE, BulkVoteBase, VoteSite
from .vote_fixtures import AMENDMENT_1, AMENDMENT_3, BEGIN, block, count_line, heading, names, question, report56, result, standard, taken

ENC = "windows-1252"
REJECTED = ("Bijgevolg is het amendement verworpen.", "En conséquence, l'amendement est rejeté.")
GREEN = nl("Er branden 53 groene lichtjes; de andere lichtjes spelen geen rol. Dat betekent dat 53 leden de urgentie steunen.")
TOLD = nl("Er wordt overgegaan tot een elektronische telling.") + fr("Il est procédé au comptage électronique.")
NOT_REACHED = nl("Het quorum is niet bereikt.") + fr("Le quorum n'est pas atteint.")


def took_part(n):
    return nl(f"{n} leden hebben deelgenomen aan de stemming. Het quorum is niet bereikt.") + fr(f"{n} membres ont pris part au vote. Le quorum n'est donc pas atteint.")


TECHNICAL = (nl("Wegens technische redenen is het detail van de stemming niet beschikbaar.")
             + fr("Pour des raisons techniques, le détail du vote n'est pas disponible."))


def counts_only(number, yes, no, abstain):
    """The heading of a vote in the annex, the sentence that its names are not available, and its counts only (s140)."""
    return p(f"Naamstemming - Vote nominatif: {number}") + TECHNICAL + "".join(p(a) + p(str(n)) + p(b) for (a, b), n in
                                                                            zip((("Ja", "Oui"), ("Nee", "Non"), ("Onthoudingen", "Abstentions")), (yes, no, abstain)))


ONE = question(*AMENDMENT_1) + taken(1, 3, 2, 1)
DATES = {80: "Donderdag 4 december 2025", 81: "Donderdag 11 december 2025", 82: "Donderdag 8 januari 2026", 83: "Donderdag 15 januari 2026",
         84: "Donderdag 22 januari 2026", 85: "Donderdag 29 januari 2026", 86: "Donderdag 5 februari 2026", 87: "Donderdag 12 februari 2026",
         88: "Donderdag 19 februari 2026", 89: "Donderdag 26 februari 2026", 90: "Donderdag 5 maart 2026", 91: "Donderdag 12 maart 2026"}
LISTED = {n: line.split(" ", 1)[1] for n, line in DATES.items()}


def at(number, body, annex="", **kw):
    return report56(body, annex, sitting=number, date_line=DATES[number], **kw)


REPORTS = {
    80: standard(),
    # s81: no annex. The two votes are printed once, at the vote, without names.
    81: at(81, heading(3, "Regeling van de werkzaamheden", "Ordre des travaux") + BEGIN + p("(Stemming/vote 1)") + block(5, 0, 1)
           + result("Bijgevolg neemt de Kamer de agendawijziging aan.", "")
           + BEGIN + p("(Stemming/vote 2)") + block(6, 0, 0) + result("Bijgevolg neemt de Kamer de agendawijziging aan.", ""), criv=False, with_annex=False),
    # s60: vote 2 stated annulled in the body and headed "(geannuleerd/annulé)" in the annex, with a list under it.
    82: at(82, ONE + p("(Stemming nr. 2 is geannuleerd.)") + p("(Le vote n° 2 est annulé.)") + question(*AMENDMENT_3) + taken(3, 3, 2, 1),
           names(1, YES, NO, ABST) + p("Naamstemming - Vote nominatif: 2 (geannuleerd/annulé)") + p("Ja") + p("2") + p("Oui") + p("Peeters Ann, Tester Cor")
           + p("Nee") + p("0") + p("Non") + p("Onthoudingen") + p("0") + p("Abstentions") + names(3, YES, NO, ABST)),
    # s110: the quorum not reached, the members who took part printed at the vote, the names in the annex.
    83: at(83, ONE + BEGIN + p("(Stemming/vote 2)") + took_part(5), names(1, YES, NO, ABST) + names(2, (), YES + NO, ())),
    # s92: an electronic count marked as a vote, its figure printed as green lights; s49: a count after which the
    # report says only that the quorum was not reached.
    84: at(84, ONE + TOLD + p("(Stemming/vote 2)") + GREEN + result("De urgentie wordt verworpen.", "L'urgence est rejetée.")
           + TOLD + p("(Elektronische telling/comptage électronique 3)") + NOT_REACHED,
           names(1, YES, NO, ABST) + count_line(2, 53) + count_line(3, 75)),
    # s135 v10: body 3/2/0, annex 3/0/2 with the two names under the abstentions.
    85: at(85, question(*AMENDMENT_1) + taken(1, 3, 2, 0), names(1, YES, (), NO)),
    # s159: vote 1 as s135, and vote 2 prints a total that is not the sum of its counts (s102 v38: "Totaal 36").
    86: at(86, question(*AMENDMENT_1) + taken(1, 3, 2, 0) + question(*AMENDMENT_3) + taken(2, 3, 2, 1, total=60),
           names(1, YES, (), NO) + names(2, YES, NO, ABST)),
    # s140 v4: the names are not available "for technical reasons"; the counts are printed.
    87: at(87, ONE + question(*AMENDMENT_3) + taken(2, 3, 2, 1), names(1, YES, NO, ABST) + counts_only(2, 3, 2, 1)),
    # a sitting with a conflict and a real disagreement (a ballot of vote 2 is deleted below)
    88: at(88, question(*AMENDMENT_1) + taken(1, 3, 2, 0) + question(*AMENDMENT_3) + taken(2, 3, 2, 1), names(1, YES, (), NO) + names(2, YES, NO, ABST)),
    # A block of counts and then only "the quorum is not reached" (vote 2), or the members who took part as many as the
    # block's total (vote 3, s155 v2): the reader stores the same for both, the status and the block's total.
    89: at(89, ONE + BEGIN + p("(Stemming/vote 2)") + block(3, 2, 1) + NOT_REACHED + BEGIN + p("(Stemming/vote 3)") + block(3, 2, 1) + took_part(6),
           names(1, YES, NO, ABST) + names(2, YES, NO, ABST) + names(3, YES, NO, ABST)),
}


class SecondReadingTests(SimpleTestCase):
    """What the check reads itself, with patterns of its own."""

    def test_the_printed_total_is_read_beside_the_counts(self):
        found = second.count(standard(), ENC)
        self.assertEqual(found["at_vote"][1], [3, 2, 1], "the triples are unchanged")
        self.assertEqual(found["totals"], {1: 6, 2: 6, 3: 6, 5: 6})
        found = second.count(REPORTS[86], ENC)
        self.assertEqual((found["at_vote"][2], found["totals"][2]), ([3, 2, 1], 60))

    def test_green_lights_are_the_figure_of_a_count(self):
        found = second.count(REPORTS[84], ENC)
        self.assertEqual((found["at_vote"].get(2), found["body_forms"].get(2)), ([53, None, None], "count"))
        self.assertEqual((found["in_annex"][2], found["in_annex"][3]), ([53, None, None], [75, None, None]))
        self.assertNotIn(3, found["at_vote"], "a count after which only the quorum is stated has no figure in the body")

    def test_a_quorum_not_reached_and_the_members_who_took_part(self):
        found = second.count(REPORTS[83], ENC)
        self.assertEqual((found["no_quorum"], found["took_part"]), ([2], {2: 5}))
        self.assertEqual((found["at_vote"].get(2), found["in_annex"][2]), (None, [0, 5, 0]))
        alone = second.count(REPORTS[84], ENC)
        self.assertEqual((alone["no_quorum"], alone["took_part"]), ([3], {}))
        # "Het quorum is bereikt." is no statement that it was not; a majority not reached is no quorum not reached
        reached = at(83, ONE + TOLD + p("(Elektronische telling/comptage électronique 2)") + nl("Het quorum is bereikt.") + fr("Le quorum est atteint.")
                     + question(*AMENDMENT_3) + taken(3, 3, 2, 1)
                     + fr("La majorité des suffrages de chaque groupe n'est pas atteinte. Le quorum des présences dans chaque groupe linguistique est atteint."),
                     names(1, YES, NO, ABST) + count_line(2, 76) + names(3, YES, NO, ABST))
        self.assertEqual(second.count(reached, ENC)["no_quorum"], [])

    def test_the_names_not_available_and_the_counts_under_that_sentence(self):
        found = second.count(REPORTS[87], ENC)
        self.assertEqual((found["in_annex"][2], found["names"][2], found["names_not_available"]), ([3, 2, 1], [0, 0, 0], [2]))
        other = at(87, ONE, p("Naamstemming - Vote nominatif: 1") + nl("Een zin die hier niet hoort.") + p("Ja") + p("3") + p("Oui"))
        self.assertNotIn(1, second.count(other, ENC)["in_annex"], "only the sentence that the names are not available stands between heading and counts")

    def test_a_report_without_annex_is_known_by_its_sentence_and_no_heading(self):
        self.assertTrue(second.count(REPORTS[81], ENC)["no_annex"])
        self.assertFalse(second.count(standard(), ENC)["no_annex"])
        # s48 and s111: the sentence is printed and an annex follows it all the same
        said = at(84, ONE, names(1, YES, NO, ABST), criv=False, with_annex=True).replace(b"De vergadering is gesloten.", b"Dit verslag heeft geen bijlage.")
        self.assertIn(b"geen bijlage", said)
        self.assertFalse(second.count(said, ENC)["no_annex"])
        # a report that says nothing of an annex and has no heading is not taken for one without annex
        silent = at(84, ONE, criv=False, with_annex=False).replace(b"Dit verslag heeft geen bijlage.", b"")
        self.assertFalse(second.count(silent, ENC)["no_annex"])


def stored_vote(number, *, not_read="", status="", body=(None, None, None), total=None, annex=(None, None, None), ballots=(0, 0, 0), form="named"):
    """One vote as crosscheck.sittings._units gives it from the stored rows."""
    return {"number": number, "form": form, "not_read": bool(not_read), "status": status, "names_not_printed": False, "body": list(body), "body_total": total,
            "annex": list(annex), "ballots": list(ballots), "conflicts": [], "markers": 1, "carried": 0, "in_annex": True, "body_index": 10 * number,
            "annex_index": None if not_read else 100 + number}


def read_votes(**by_vote):
    """What the second reading finds, for votes given as {"v<n>": {"body": .., "total": .., "annex": .., "names": .., "no_quorum": ..}}."""
    found = {"annulled_in_body": [], "status": {}, "no_quorum": [], "at_vote": {}, "totals": {}, "took_part": {}, "in_annex": {}, "names": {},
             "no_annex": False, "marked_at": {}, "headed_at": {}}
    for key, v in by_vote.items():
        n = int(key[1:])
        found["at_vote"][n], found["totals"][n], found["in_annex"][n], found["names"][n] = v.get("body"), v.get("total"), v.get("annex"), v.get("names")
        found["marked_at"][n], found["headed_at"][n] = 5 * n, 50 + n
        if v.get("no_quorum"):
            found["no_quorum"].append(n)
    return found


class NotReadTests(SimpleTestCase):
    """Review of VOT-2: a vote stored as not read is compared on what the reader kept of it and on nothing else, and is
    never counted as a vote compared: a sitting none of whose votes is read is not comparable (no-vote-read)."""
    listing = mock.Mock(refused="", reader_version="vote-reader-0.4")
    first = {"version": "vote-reader-0.4", "reason": "", "shares": sitting_checks.SHARES}

    def totals(self, rolls, found):
        return sitting_checks._totals(self.listing, rolls, found, self.first, ("markers", "headings", "at the vote", "annex"))

    def test_a_vote_not_read_with_figures_kept_is_not_a_vote_compared(self):
        kept = stored_vote(1, not_read="the annex lists this vote twice", body=(3, 2, 0), total=5)
        o = self.totals([kept], read_votes(v1={"body": [3, 2, 0], "total": 5, "annex": [3, 0, 2], "names": [3, 0, 2]}))
        self.assertEqual((o.verdict, o.detail["reason_class"]), (UNANSWERED, "no-vote-read"), o.summary)
        self.assertEqual((o.detail["votes_read"], o.detail["votes_not_read"]), (0, 1))
        self.assertNotIn("the body and the annex print the same figures", o.summary)

    def test_a_figure_kept_for_a_vote_not_read_that_the_report_does_not_print_is_a_disagreement(self):
        kept = stored_vote(1, not_read="the annex lists this vote twice", body=(3, 2, 0), total=5)
        o = self.totals([kept], read_votes(v1={"body": [3, 2, 1], "total": 6, "annex": [3, 2, 1], "names": [3, 2, 1]}))
        self.assertEqual(o.verdict, DISAGREE, o.summary)
        self.assertTrue(o.summary.startswith("The figures differ for 1 vote(s) not read (compared only on what the reader kept for them): "
                                             "vote 1: the counts at the vote stored 3/2/0, read a second time 3/2/1"), o.summary)
        self.assertEqual((o.measure, o.detail["votes_read"]), (1, 0))
        # beside a vote read that agrees, the vote read is the one compared, and the vote not read is named apart
        rolls = [stored_vote(1, body=(3, 2, 1), total=6, annex=(3, 2, 1), ballots=(3, 2, 1)),
                 stored_vote(2, not_read="the annex lists this vote twice", body=(3, 2, 0), total=5)]
        o = self.totals(rolls, read_votes(v1={"body": [3, 2, 1], "total": 6, "annex": [3, 2, 1], "names": [3, 2, 1]},
                                          v2={"body": [3, 2, 1], "total": 6, "annex": [3, 2, 1], "names": [3, 2, 1]}))
        self.assertEqual(o.verdict, DISAGREE, o.summary)
        self.assertTrue(o.summary.startswith("The figures differ for 1 vote(s) not read (compared only on what the reader kept for them): vote 2:"), o.summary)
        rolls[0]["ballots"] = [3, 1, 1]
        o = self.totals(rolls, read_votes(v1={"body": [3, 2, 1], "total": 6, "annex": [3, 2, 1], "names": [3, 2, 1]},
                                          v2={"body": [3, 2, 1], "total": 6, "annex": [3, 2, 1], "names": [3, 2, 1]}))
        self.assertTrue(o.summary.startswith("The figures differ for 1 of 1 vote(s) compared and 1 vote(s) not read (compared only on what the reader kept "
                                             "for them): vote 1:"), o.summary)

    def test_beside_a_vote_read_the_vote_not_read_is_named_and_compared_in_part(self):
        rolls = [stored_vote(1, body=(3, 2, 1), total=6, annex=(3, 2, 1), ballots=(3, 2, 1)),
                 stored_vote(2, not_read="the annex lists this vote twice", body=(3, 2, 0), total=5)]
        o = self.totals(rolls, read_votes(v1={"body": [3, 2, 1], "total": 6, "annex": [3, 2, 1], "names": [3, 2, 1]},
                                          v2={"body": [3, 2, 0], "total": 5, "annex": [3, 0, 2], "names": [3, 0, 2]}))
        self.assertEqual(o.verdict, AGREE, o.summary)
        self.assertTrue(o.summary.startswith("For each of the 1 vote(s) compared"), o.summary)
        self.assertIn("1 not read (vote 2): compared only on the figures the reader kept for it, which the second reading gives the same; "
                      "the body is not compared with the annex for it.", o.summary)
        self.assertEqual(o.detail["not_compared"], {"2": "not read, compared in part"})

    def test_a_vote_not_read_carries_no_status_of_quorum(self):
        """The reader stores "quorum not reached" only for a vote it read: a vote not read is not "taken" either."""
        unread = stored_vote(1, not_read="names an electronic count, and a block of counts of a vote by name follows it")
        o = self.totals([unread], read_votes(v1={"body": [3, 2, 1], "total": 6, "annex": [3, 2, 1], "names": [3, 2, 1], "no_quorum": True}))
        self.assertEqual((o.verdict, o.detail["reason_class"]), (UNANSWERED, "no-vote-read"), o.summary)
        self.assertNotIn("stores it taken", o.summary)
        # the reader does store "annulled" for a vote not read: that status is still compared
        found = read_votes(v1={"body": None, "annex": None})
        found["annulled_in_body"] = [1]
        o = self.totals([unread], found)
        self.assertEqual(o.verdict, DISAGREE, o.summary)
        self.assertIn("vote 1: the reader stores it not annulled, the second reading finds it annulled", o.summary)


class CompareTests(BulkVoteBase):
    def setUp(self):
        super().setUp()
        with mock.patch("sources.importer.fetch", Site({1550: page(1550, kinds=[])})):  # the command needs a dossier of the legislature
            import_legislature(56, 1550, 1550, refresh_days=0, stop_after_missing=0, stop_after_failures=0, policy=policy())
        rows = [(n, "donderdag PM", LISTED[n], DEFINITIVE) for n in sorted(REPORTS, reverse=True)]
        self.run_votes(VoteSite(rows, REPORTS))
        Ballot.objects.filter(roll_call__sitting__number=88, roll_call__number=2, choice="no").first().delete()
        self.out = StringIO()
        call_command("cross_check", "56", "--check", "vote-numbers", "--check", "vote-totals", stdout=self.out)
        self.rows = {(c.sitting.number, c.kind): c for c in SittingCheck.objects.select_related("sitting")}

    def row(self, number, kind="vote-totals"):
        return self.rows[(number, kind)]

    def html(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, url)
        return response.content.decode()

    def test_versions(self):
        self.assertEqual((sitting_checks.RULES, second.COUNTER), ("sittings-rules-0.3", "vote-count-0.3"))

    def test_the_standard_sitting_agrees_vote_by_vote_and_source_by_source(self):
        row = self.row(80)
        self.assertEqual(row.verdict, AGREE, row.summary)
        reader, at_vote, annex = (m["answer"] for m in row.methods)
        self.assertEqual(reader["1"], {"status": "", "body": [3, 2, 1], "total": 6, "took_part": None, "annex": [3, 2, 1], "names": [3, 2, 1]})
        self.assertEqual(at_vote["1"], {"status": "", "body": [3, 2, 1], "total": 6, "took_part": None})
        self.assertEqual(annex["1"], {"annex": [3, 2, 1], "names": [3, 2, 1]})
        self.assertEqual((reader["4"]["body"], reader["4"]["annex"], reader["4"]["names"]), ([4, None, None], [4, None, None], None))
        self.assertEqual(self.row(80, "vote-numbers").verdict, AGREE)

    def test_a_report_without_annex_is_compared_on_the_counts_at_the_vote(self):
        """vote:P9: no annex section means the annex method cannot answer; the counts at the vote are compared."""
        numbers, totals = self.row(81, "vote-numbers"), self.row(81)
        self.assertEqual((numbers.verdict, numbers.methods[2]["answer"]), (AGREE, None), numbers.summary)
        self.assertIn("no annex", numbers.methods[2]["reason"])
        self.assertIn("the annex cannot answer", numbers.summary)
        self.assertEqual((totals.verdict, totals.methods[0]["answer"]["1"]["body"], totals.methods[1]["answer"]["1"]["body"]), (AGREE, [5, 0, 1], [5, 0, 1]))
        self.assertIsNone(totals.methods[2]["answer"])

    def test_an_annulled_vote_is_numbered_and_left_out_of_the_counts(self):
        numbers, totals = self.row(82, "vote-numbers"), self.row(82)
        self.assertEqual(numbers.verdict, AGREE, numbers.summary)
        self.assertEqual([m["answer"]["numbers"] for m in numbers.methods], [[1, 2, 3]] * 3)
        self.assertEqual((totals.verdict, totals.detail["not_compared"]), (AGREE, {"2": "annulled"}), totals.summary)
        self.assertIn("1 annulled", totals.summary)
        RollCall.objects.filter(sitting__number=82, number=2).update(status="")
        call_command("cross_check", "56", "--check", "vote-numbers", "--check", "vote-totals", stdout=StringIO())
        changed = SittingCheck.objects.get(sitting__number=82, kind="vote-numbers")
        self.assertEqual(changed.verdict, DISAGREE, "the digest holds the status: the row is computed again")
        self.assertIn("vote 2: the reader does not store it annulled, the second reading finds it stated annulled", changed.summary)
        self.assertEqual(SittingCheck.objects.get(sitting__number=82, kind="vote-totals").verdict, DISAGREE)

    def test_a_sitting_whose_only_vote_is_annulled_has_its_own_reason(self):
        RollCall.objects.filter(sitting__number=82).exclude(number=2).delete()
        call_command("cross_check", "56", "--check", "vote-totals", stdout=StringIO())
        row = SittingCheck.objects.get(sitting__number=82, kind="vote-totals")
        self.assertEqual((row.verdict, row.detail["reason_class"], row.summary), (UNANSWERED, "only-annulled", "Every vote of this sitting is stated annulled (1)."))

    def test_a_quorum_not_reached_compares_who_took_part(self):
        row = self.row(83)
        self.assertEqual(row.verdict, AGREE, row.summary)
        self.assertEqual((row.methods[0]["answer"]["2"]["took_part"], row.methods[1]["answer"]["2"]["took_part"], row.methods[1]["answer"]["2"]["status"]),
                         (5, 5, "no-quorum"))

    def test_a_quorum_not_reached_after_a_block_of_counts_states_no_members_who_took_part(self):
        """Review of VOT-2: after a block of counts the reader's stored total is the block's, whether or not a sentence
        says how many took part; the stored row does not say which, so no figure of members who took part is made up
        for the reader, and the second reading agrees when it finds none or the same figure as the total."""
        reader = {(r.number): (r.status, r.body_total, r.conflicts) for r in RollCall.objects.filter(sitting__number=89)}
        self.assertEqual((reader[2], reader[3]), (("no-quorum", 6, []), ("no-quorum", 6, [])), "the reader stores the two layouts alike")
        row = self.row(89)
        self.assertEqual(row.verdict, AGREE, row.summary)
        stored, at_vote = row.methods[0]["answer"], row.methods[1]["answer"]
        self.assertEqual([stored[n]["took_part"] for n in ("2", "3")], [None, None], "the reader stores no figure of its own for them")
        self.assertEqual([at_vote[n]["took_part"] for n in ("2", "3")], [None, 6])
        # a figure of members who took part other than the stored total, with no conflict stored, is a difference
        RollCall.objects.filter(sitting__number=89, number=3).update(body_total=7)
        call_command("cross_check", "56", "--check", "vote-totals", stdout=StringIO())
        changed = SittingCheck.objects.get(sitting__number=89, kind="vote-totals")
        self.assertEqual(changed.verdict, DISAGREE)
        self.assertIn("vote 3: the total printed at the vote stored 7, read a second time 6, the members who took part stored none apart from the total 7, "
                      "read a second time 6", changed.summary)

    def test_counts_printed_as_green_lights_or_not_at_all(self):
        row = self.row(84)
        self.assertEqual(row.verdict, AGREE, row.summary)
        reader, at_vote = row.methods[0]["answer"], row.methods[1]["answer"]
        self.assertEqual((reader["2"]["body"], at_vote["2"]["body"]), ([53, None, None], [53, None, None]))
        self.assertEqual((reader["3"]["status"], at_vote["3"]["status"], reader["3"]["body"], at_vote["3"]["body"]), ("no-quorum", "no-quorum", None, None))

    def test_body_and_annex_that_differ_are_the_sources_differ(self):
        row = self.row(85)
        self.assertEqual((row.verdict, row.measure), (CONFLICT, 1), row.summary)
        body, annex = row.detail["printed"]
        self.assertEqual((body["source"], annex["source"]), ("body of the report", "annex of the report"))
        self.assertEqual(body["value"], "for vote 1: 3 yes, 2 no, 0 abstentions, a total of 5")
        self.assertEqual(annex["value"], "for vote 1: 3 yes, 0 no, 2 abstentions, 5 names")
        self.assertEqual(len({r.casefold() for r in body["read_by"]}), 2)
        self.assertEqual(row.detail["conflicts"], [{"vote": 1, "units": ["counts"]}])
        self.assertIn("vote 1", body["place"])
        self.assertEqual(self.row(85, "vote-numbers").verdict, AGREE)

    def test_several_votes_whose_sources_differ_make_one_row_with_two_printed_values(self):
        row = self.row(86)
        self.assertEqual((row.verdict, row.measure), (CONFLICT, 2), row.summary)
        body, annex = row.detail["printed"]
        self.assertEqual(body["value"], "for vote 1: 3 yes, 2 no, 0 abstentions, a total of 5; for vote 2: 3 yes, 2 no, 1 abstentions, a total of 60")
        self.assertEqual(annex["value"], "for vote 1: 3 yes, 0 no, 2 abstentions, 5 names; for vote 2: 3 yes, 2 no, 1 abstentions, 6 names")
        self.assertEqual(row.detail["conflicts"], [{"vote": 1, "units": ["counts"]}, {"vote": 2, "units": ["total"]}])
        self.assertIn("the sources differ: 2", self.out.getvalue())

    def test_names_not_printed_skip_the_ballots_and_compare_the_counts(self):
        row = self.row(87)
        self.assertEqual(row.verdict, AGREE, row.summary)
        self.assertEqual((row.methods[0]["answer"]["2"]["names"], row.methods[2]["answer"]["2"]["annex"]), (None, [3, 2, 1]))

    def test_a_real_difference_beside_a_conflict_is_a_disagreement(self):
        row = self.row(88)
        self.assertEqual((row.verdict, row.measure), (DISAGREE, 1), row.summary)
        self.assertIn("vote 2: the ballots stored 3/1/1, the names counted in the annex 3/2/1", row.summary)
        self.assertIn("vote 1", row.summary, "the conflict is named too")
        self.assertNotIn("printed", row.detail)

    def test_a_conflict_the_reader_stores_and_the_check_does_not_find_is_a_disagreement(self):
        RollCall.objects.filter(sitting__number=80, number=1).update(conflicts=[{"unit": "total", "words": "x", "values": []}])
        call_command("cross_check", "56", "--check", "vote-totals", stdout=StringIO())
        row = SittingCheck.objects.get(sitting__number=80, kind="vote-totals")
        self.assertEqual(row.verdict, DISAGREE)
        self.assertIn("vote 1: the reader stores the sources differ on total, the second reading finds them the same", row.summary)

    def test_the_totals_of_the_command(self):
        out = self.out.getvalue()
        self.assertIn("vote-numbers: 10 sitting(s) compared; all methods agree 10, disagree 0", out)
        self.assertIn("vote-totals: 10 sitting(s) compared; all methods agree 7, disagree 1, not comparable 0; the sources differ: 2", out)

    def test_the_sitting_page_shows_both_printed_values(self):
        from html import unescape

        page = unescape(self.html("/sittings/56/86/"))
        item = page[page.index("For each vote"):].split("</li>")[0]
        self.assertIn("The sources differ: the Chamber's report prints two different values.", item)
        self.assertIn("The body of the report prints for vote 1: 3 yes, 2 no, 0 abstentions, a total of 5", item)
        self.assertIn("The annex of the report prints for vote 1: 3 yes, 0 no, 2 abstentions, 5 names", item)
