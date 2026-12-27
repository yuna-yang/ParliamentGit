"""Work item 25, the reader's side: the Votes page of a dossier read in bulk, the pages of sittings, the coverage
figures, the comparison's link, the data files and JSON lists, and the cross-check of each sitting. Offline: every
report and list is built here."""
import csv
import io
import json
from io import StringIO
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase

from crosscheck import sittings as sitting_checks
from crosscheck import votes as second
from crosscheck.models import AGREE, DISAGREE, UNANSWERED, SittingCheck
from proceedings.models import Ballot, ListedSitting, RollCall
from reader.sittings import vote_days, vote_figures
from releases.datasets import BY_NAME, csv_lines
from sources.bulk import holds_editor_records, import_legislature
from sources.importer import import_case
from sources.models import Dossier

from . import report_builder as rb
from .report_builder import ABST, NO, YES, nl, p
from .test_bulktexts import Site, page, policy
from .test_bulkvotes import DEFINITIVE, NO_ANNEX, ROWS, BulkVoteBase, VoteSite
from .test_votes import case
from .vote_fixtures import AMENDMENT_1, REMARK, group_block, heading, names, question, report56, standard, taken

NOTICE = "read by software (vote-reader-0.4) from the integral reports of the plenary sittings, and not checked by an editor"
UNREADABLE = report56(heading(5, "Wetsontwerp houdende een test (1550/9)", "Projet de loi portant un test (1550/9)", anchor="_Toc5") + taken(1, 3, 2, 1),
                      names(1, YES[:2], NO, ABST, printed={"yes": 3}), sitting=83, date_line="Donderdag 18 december 2025")


class Base(BulkVoteBase):
    sitting_81 = NO_ANNEX  # the report of sitting 81 the site serves

    def setUp(self):
        super().setUp()
        self.dossiers(1550, 1551, 1553)
        self.report = self.run_votes(VoteSite(ROWS, {80: standard(), 81: self.sitting_81}, broken=[83]))

    def dossiers(self, *numbers):
        site = Site({number: page(number, kinds=[]) for number in numbers})
        for number in numbers:
            with mock.patch("sources.importer.fetch", site):
                import_legislature(56, number, number, refresh_days=0, stop_after_missing=0, stop_after_failures=0, policy=policy())

    def html(self, url, status=200):
        response = self.client.get(url)
        self.assertEqual(response.status_code, status, url)
        return response.content.decode()


class VotesPageTests(Base):
    def test_votes_of_a_bulk_dossier_are_shown_as_printed_with_the_software_notice(self):
        text = self.html("/d/56K1550/votes/")
        self.assertIn(NOTICE, text)
        self.assertIn("because the report prints this dossier's number (1550)", text)
        self.assertIn("3 questions put to 2 votes", text)
        self.assertNotIn("settl", text, "whether a vote settled its question is for the printed result to say")
        self.assertIn("2 of the 4 sittings the Chamber lists for legislature 56 have been read", text)
        self.assertEqual(text.count('<span class="tag">read by software, not checked by an editor</span>'), 3)
        self.assertIn("Stemming over amendement nr. 1 van Cor Tester op artikel 3. (1550/8)", text)
        self.assertIn("Vote sur l&#x27;amendement n° 1 de Cor Tester à l&#x27;article 3. (1550/8)", text)
        self.assertIn("12 Aangehouden amendementen op het wetsontwerp houdende een test (1550/1-8)", text)
        self.assertIn("an amendment <span class=\"small\">(read from the printed words “Stemming over amendement”)</span>", text)
        self.assertIn("a text as a whole", text)
        self.assertIn('(1550/8): <a href="/d/56K1550/votes/">dossier 56K1550</a>', text)
        self.assertIn("(printed in the agenda heading; no question is printed for this vote)", text)
        self.assertIn("Result of vote 1 applied to a further question", text)
        self.assertIn("the house agreed that the result of vote 1 also holds for it", text)
        self.assertIn("Bijgevolg neemt de Kamer het wetsontwerp aan.", text)
        self.assertIn('href="https://www.dekamer.be/doc/PCRI/html/56/ip080x.html#_Toc12"', text)
        self.assertIn('<a href="/sittings/56/80/#v1">plenary sitting 80</a>', text)
        self.assertIn("<td>3</td><td>2</td><td>1</td><td>6</td>", text)
        # The names stand once per vote, under its first question; the further question points to them.
        self.assertEqual((text.count("All 6 names as printed"), text.count("Tester Cor, Janssens Eva") + text.count("Janssens Eva, Tester Cor")), (2, 1))
        self.assertIn('are listed <a href="#bs80-p', text)
        self.assertIn(REMARK, text)
        self.assertIn("It is not applied: the names below are the list the report prints.", text)
        for absent in ("Moties ingediend", "Verzoek om advies", "No plenary votes are stored", "Groen", "verified", "Each decision is shown with the report"):
            self.assertNotIn(absent, text)
        self.assertFalse(holds_editor_records(Dossier.objects.get(number="1550")), "votes read in bulk do not make a dossier an editor's")

    def test_a_vote_that_was_not_read_is_listed_with_its_reason_and_without_names(self):
        self.run_votes(VoteSite(ROWS, {83: UNREADABLE}))
        text = self.html("/d/56K1550/votes/")
        self.assertIn("3 questions put to 2 votes; 1 more could not be read", text)
        self.assertIn("3 of the 4 sittings", text)
        listed = text[text.index('id="votes-not-read"'):]
        self.assertIn("Vote 1 of <a href=\"/sittings/56/83/#v1\">plenary sitting 83</a>", listed)
        self.assertIn("Not read: “Ja” is printed as 3 and 2 name(s) are printed under it.", listed)
        self.assertIn("5 Wetsontwerp houdende een test (1550/9)", listed)
        self.assertNotIn("names as printed", listed)
        self.assertEqual(Ballot.objects.filter(roll_call__sitting__number=83).count(), 0)

    def test_a_dossier_without_votes_says_how_much_was_read(self):
        text = self.html("/d/56K1553/votes/")
        self.assertIn("No plenary votes are stored for this dossier.", text)
        self.assertIn("2 of the 4 sittings the Chamber lists for legislature 56 have been read", text)
        self.assertNotIn(NOTICE, text)

    def test_a_number_printed_with_another_is_shown_on_both_dossiers(self):
        text = self.html("/d/56K1551/votes/")
        self.assertIn("16 Wetsontwerp over het eerste (1551/3) en wetsvoorstel over het tweede (1552/2)", text)
        self.assertIn("(1552/2): no dossier 1552 of legislature 56 is stored", text)
        self.assertIn("kind not stated", text)

    def test_the_comparison_links_to_the_votes_and_names_no_cause(self):
        dossier = Dossier.objects.get(number="1550")
        self.assertEqual([str(day) for day in vote_days(dossier)], ["2025-12-04"])
        text = self.html("/d/56K1550/compare/")
        self.assertIn("a vote that prints this dossier's number took place on <time datetime=\"2025-12-04\">4 December 2025</time>", text)
        self.assertIn('<a href="/d/56K1550/votes/">the votes of this dossier</a>', text)
        self.assertIn("It is not shown here as the cause of any change between these versions", text)
        self.assertNotIn("vote-days", self.html("/d/56K1553/compare/"))


class SittingPageTests(Base):
    def test_sitting_read_in_bulk(self):
        text = self.html("/sittings/56/80/")
        self.assertIn("read by software (vote-reader-0.4) from the integral report, and not checked by an editor", text)
        self.assertIn("5 votes read, on 6 questions.", text)
        self.assertNotIn("settl", text)
        self.assertIn("read: 5 votes read", text)
        self.assertEqual(text.count('<article class="panel" id="v'), 5)
        self.assertIn("<h2>Electronic count 4", text)
        self.assertIn("<strong>Electronic count:</strong> 4 members answered yes. The report prints this one figure and no names", text)
        self.assertIn("a motion", text)
        self.assertIn("none is read for this vote: it is tied to no dossier.", text)
        self.assertIn('(1551/3): <a href="/d/56K1551/votes/">dossier 56K1551</a>', text)
        self.assertIn("(1552/2): no dossier 1552 of legislature 56 is stored", text)
        self.assertIn('<a href="https://www.dekamer.be/doc/PCRI/html/56/ip080x.html">', text)
        self.assertIn("Further question the result was applied to", text)
        self.assertEqual(text.count("All 6 names as printed in the list of this vote"), 4)
        self.assertIn("No name is joined to a person's record or to a political group", text)
        self.assertNotIn('id="checks"', text)
        self.assertNotIn("Groen", text)

    def test_counts_per_language_group_are_shown_only_where_printed(self):
        special = report56(heading(7, "Voorstel van bijzondere wet (743/11)", "Proposition de loi spéciale (743/11)")
                           + taken(1, 3, 2, 1, counts=group_block([(2, 3, 1), (1, 2, 1), (0, 1, 1), (3, 6, 3)])), names(1, YES, NO, ABST),
                           sitting=83, date_line="Donderdag 18 december 2025")
        self.run_votes(VoteSite(ROWS, {83: special}))
        text = self.html("/sittings/56/83/")
        self.assertIn("Counts per language group, as the report prints them for this vote", text)
        self.assertIn('<tr><th scope="row">Yes</th><td>2</td><td>3</td><td>1</td></tr>', text)
        self.assertNotIn("Counts per language group", self.html("/sittings/56/80/"))

    def test_what_the_reader_could_not_place_is_listed_with_the_sitting_and_ties_no_vote_to_a_dossier(self):
        unplaced = report56(heading(5, "Wetsontwerp houdende een test (1550/9)", "Projet de loi portant un test (1550/9)", anchor="_Toc5")
                            + question(*AMENDMENT_1) + nl("Het amendement wordt ingetrokken.") + taken(1, 3, 2, 1)
                            + nl("5.01 Cor Tester (Open): Ik heb nog een vraag.") + p("(Over de motie wordt later gestemd.)"),
                            names(1, YES, NO, ABST), sitting=83, date_line="Donderdag 18 december 2025")
        report = self.run_votes(VoteSite(ROWS, {83: unplaced}))
        self.assertEqual((report.votes_read, report.notes), (1, 3))
        text = self.html("/sittings/56/83/")
        self.assertIn("1 vote read, on 1 question.", text)
        self.assertIn("What the software met in this report and could not place (3)", text)
        self.assertIn("it is taken for the question of no vote", text)
        self.assertIn("no document number and no kind are read for it from the agenda heading", text)
        self.assertIn("it is attached to no vote: &#x27;(Over de motie wordt later gestemd.)&#x27;", text)
        self.assertIn("none is read for this vote: it is tied to no dossier.", text)
        self.assertNotIn("Printed after this vote", text)
        self.assertNotIn("plenary sitting 83", self.html("/d/56K1550/votes/"), "the vote is on no dossier's page: the report prints no question for it")
        self.assertNotIn("could not place", self.html("/sittings/56/80/"))

    def test_what_was_not_read_and_what_is_not_there(self):
        text = self.html("/sittings/56/81/")
        # vote-reader-0.4: vote 1 is read without names (the report has no annex); vote 2 has no result printed.
        self.assertIn("1 vote read, on 1 question; 1 not read", text)
        self.assertIn("read: 1 vote read, 1 not read", text)
        self.assertIn("<h3>Vote 2: not read</h3>", text)
        self.assertIn("has no annex of names (“Detail van de naamstemmingen”)", text)
        self.assertIn("Printed at the vote: 3 yes, 0 no, 1 abstained, total 4.", text)
        self.assertNotIn("names as printed", text)
        self.assertIn("The Chamber has not published the report of this sitting yet", self.html("/sittings/56/82/"))
        self.assertIn("The report of this sitting has not been read.", self.html("/sittings/56/83/"))
        self.html("/sittings/56/99/", 404)
        self.html("/sittings/57/", 404)
        self.html("/sittings/57/1/", 404)

    def test_refused_file_and_case_file_sitting(self):
        rows = [(80, "donderdag PM", "5 december 2025", "voorlopige versie")]
        self.run_votes(VoteSite(rows, {80: standard()}))
        text = self.html("/sittings/56/80/")
        self.assertIn("was not taken for its report, and no vote was read from it: the report is dated 2025-12-04, the list gives 2025-12-05 for sitting 80; no closing line of it prints a date.", text)
        self.assertNotIn("<article", text)
        self.run_votes(VoteSite([(77, "donderdag Avond", "2 mei 2024", DEFINITIVE)], {77: rb.report()}, legislature=55), legislature=55)
        import_case(case().manifest(), offline=True)
        text = self.html("/sittings/55/77/")
        self.assertIn("This sitting was read for a case file. Only the votes on the dossier of that case file are stored", text)
        self.assertIn('Roll-call vote 1: 3 yes, 2 no, 1 abstained · <a href="/d/55K9999/votes/">votes of dossier 55K9999</a>', text)
        self.assertIn("read for a case file", self.html("/sittings/55/"))

    def test_list_of_sittings(self):
        text = self.html("/sittings/56/")
        self.assertIn("4 sittings listed by the Chamber", text)
        self.assertIn("2 read, 1 not read yet, 0 refused, 1 not published yet, 0 read for a case file.", text)
        rows = text[text.index('<table class="overview" id="sittings">'):]
        self.assertLess(rows.index('id="s83"'), rows.index('id="s80"'), "newest first")
        self.assertIn('<th scope="row"><a href="/sittings/56/80/">80</a></th>', rows)
        self.assertIn('<th scope="row">83</th>', rows)
        self.assertIn("read: 5 votes read", rows)
        self.assertIn("read: 1 vote read, 1 not read", rows)
        self.assertIn("the Chamber has not published the report yet", rows)
        self.assertIn("not read yet (waits for import_votes)", rows)
        self.assertIn('<span lang="nl">nog niet beschikbaar</span>', rows)


class FigureTests(Base):
    def test_coverage_counts_votes_and_how_they_link_to_dossiers(self):
        figures = {f["key"]: f["value"] for f in vote_figures(56)}
        self.assertEqual(figures, {
            "sittings_listed": 4, "sittings_read": 2, "sittings_refused": 0, "votes_read": 6, "votes_annulled": 0, "votes_counts": 1, "votes_no_quorum": 0,
            "votes_conflicts": 0, "votes_names_not_printed": 1, "questions_not_read": 0, "votes_not_read": 1, "ballots": 24, "vote_questions": 8,
            "questions_one_dossier": 4, "questions_several": 0, "questions_unknown": 0, "questions_no_number": 4,
            "dossiers_with_votes": 2, "votes_editor": 0})
        # The figures are printed in this order: "Of those, electronic counts" must follow the votes read it refers to.
        keys = [f["key"] for f in vote_figures(56)]
        self.assertEqual(keys[keys.index("votes_read") + 1], "votes_counts")
        self.dossiers(1552)
        figures = {f["key"]: f["value"] for f in vote_figures(56)}
        self.assertEqual((figures["questions_one_dossier"], figures["questions_several"], figures["dossiers_with_votes"]), (3, 1, 3))
        Dossier.objects.filter(number__in=["1551", "1552"]).delete()
        figures = {f["key"]: f["value"] for f in vote_figures(56)}
        self.assertEqual((figures["questions_one_dossier"], figures["questions_unknown"], figures["questions_no_number"]), (3, 1, 4))

    def test_overview_and_coverage_command_print_the_same_figures(self):
        out = StringIO()
        call_command("coverage", "56", stdout=out)
        text = self.html("/overview/56/")
        for figure in vote_figures(56):
            self.assertIn(f"{figure['text']}: {figure['value']}", out.getvalue())
            self.assertIn(f"<dt>{figure['text']}</dt><dd>{figure['value']}</dd>".replace("'", "&#x27;"), text)
        self.assertIn('<a href="/sittings/56/">The plenary sittings and the votes read from their reports</a>', text)


class DataTests(Base):
    def rows(self, name):
        return list(csv.DictReader(io.StringIO("".join(csv_lines(BY_NAME[name])))))

    def test_votes_file_has_a_row_per_question_read_or_not(self):
        rows = self.rows("votes")
        self.assertEqual([(r["sitting"], r["vote"], r["paragraph"] != "", r["carried_over"]) for r in rows],
                         [("80", "1", True, "false"), ("80", "1", True, "true"), ("80", "2", True, "false"), ("80", "3", True, "false"),
                          ("80", "4", True, "false"), ("80", "5", True, "false"), ("81", "1", True, "false"), ("81", "2", True, "false")])
        first, whole, count, two, once, unread = rows[0], rows[2], rows[4], rows[5], rows[6], rows[7]
        self.assertEqual((first["kind"], first["kind_evidence"], first["dossiers_printed"], first["references_printed"], first["reference_source"]),
                         ("amendment", "Stemming over amendement", "1550", "(1550/8)", "question"))
        self.assertEqual((first["yes"], first["no"], first["abstain"], first["total_at_vote"], first["read"], first["origin"], first["reader_version"]),
                         ("3", "2", "1", "6", "true", "software", "vote-reader-0.4"))
        self.assertEqual((first["source_url"], first["report_anchor"], first["held_on"]), ("https://www.dekamer.be/doc/PCRI/html/56/ip080x.html", "_Toc12", "2025-12-04"))
        self.assertEqual((whole["kind"], whole["question_nl"], whole["reference_source"], whole["remarks_printed"]), ("whole", "", "heading", REMARK))
        self.assertIn("13 Geheel van het wetsontwerp houdende een test (1550/8) / 13 Ensemble du projet", whole["heading_printed"])
        self.assertEqual((count["form"], count["yes"], count["no"], count["yes_at_vote"]), ("count", "4", "", "4"))
        self.assertEqual((two["dossiers_printed"], two["references_printed"]), ("1551;1552", "(1551/3);(1552/2)"))
        self.assertEqual((once["read"], once["yes"], once["yes_at_vote"], once["total_at_vote"], once["not_read"]), ("true", "", "3", "4", ""))
        self.assertIn("has no annex", once["names_not_printed"])
        self.assertEqual((unread["read"], unread["yes"], unread["yes_at_vote"]), ("false", "", ""))
        self.assertIn("has neither a block of counts", unread["not_read"])
        self.assertEqual(len(self.rows("ballots")), 24)
        self.assertEqual({(b["sitting"], b["vote"]) for b in self.rows("ballots")}, {("80", "1"), ("80", "2"), ("80", "3"), ("80", "5")})
        response = self.client.get("/downloads/votes.csv")
        self.assertEqual(len(b"".join(response.streaming_content).decode().splitlines()), 9)
        self.assertIn('<h3 id="dict-votes">votes.csv</h3>', self.html("/downloads/"))

    def test_paged_json_lists(self):
        votes = json.loads(self.html("/api/v1/legislatures/56/votes/?page_size=3"))
        self.assertEqual((votes["count"], votes["pages"], votes["order"]), (7, 3, "sitting number, then vote number, ascending"))
        first = votes["results"][0]
        self.assertEqual((first["sitting"], first["vote"], first["form"], first["read"], first["yes"], first["origin"], first["reader"]),
                         (80, 1, "named", True, 3, "software", "vote-reader-0.4"))
        self.assertEqual([(q["carried_over"], q["kind"], q["references"][0]["dossier"]) for q in first["questions"]],
                         [(False, "amendment", "56K1550"), (True, "amendment", "56K1550")])
        self.assertEqual((first["source"]["kind"], first["page"]), ("plenary-report", "/sittings/56/80/#v1"))
        last = json.loads(self.html("/api/v1/legislatures/56/votes/?page_size=3&page=2"))["results"]
        self.assertEqual([(v["sitting"], v["vote"], v["read"]) for v in last], [(80, 4, True), (80, 5, True), (81, 1, True)])
        self.assertIn("has no annex", last[2]["names_not_printed"])
        self.assertEqual([r["dossier"] for r in last[1]["questions"][0]["references"]], ["56K1551", None])
        ballots = json.loads(self.html(first["ballots"] + "?page_size=2"))
        self.assertEqual((ballots["count"], ballots["results"]), (6, [{"name_printed": "De Smet Bea", "choice": "yes", "person": None}, {"name_printed": "De Smet Carl", "choice": "yes", "person": None}]))
        self.assertEqual(json.loads(self.html("/api/v1/legislatures/56/votes/80/4/ballots/"))["count"], 0, "an electronic count prints no names")
        mine = json.loads(self.html("/api/v1/dossiers/56K1550/votes/"))
        self.assertEqual([(q["vote"]["vote"], q["carried_over"], q["kind"]) for q in mine["results"]], [(1, False, "amendment"), (1, True, "amendment"), (2, False, "whole")])
        self.assertEqual(json.loads(self.html("/api/v1/dossiers/56K1553/votes/"))["count"], 0)
        self.assertIn("error", json.loads(self.html("/api/v1/legislatures/57/votes/", 404)))
        self.assertIn("error", json.loads(self.html("/api/v1/legislatures/56/votes/80/9/ballots/", 404)))
        self.assertIn("error", json.loads(self.html("/api/v1/dossiers/56K9/votes/", 404)))
        self.assertIn("error", json.loads(self.html("/api/v1/legislatures/56/votes/?page_size=1000", 400)))
        self.assertIn("/api/v1/legislatures/<number>/votes/", self.html("/api/v1/"))


class SecondReadingTests(SimpleTestCase):
    def test_counts_from_the_text_of_the_file(self):
        found = second.count(standard(), "windows-1252")
        self.assertEqual((found["markers"], found["lists"]), ([1, 2, 3, 4, 5], [1, 2, 3, 4, 5]))
        self.assertEqual(found["at_vote"], {1: [3, 2, 1], 2: [5, 0, 1], 3: [4, 2, 0], 4: [4, None, None], 5: [6, 0, 0]})
        self.assertEqual(found["in_annex"], found["at_vote"])
        self.assertEqual(found["names"], {1: [3, 2, 1], 2: [5, 0, 1], 3: [4, 2, 0], 5: [6, 0, 0]})
        newer = second.count(standard(layout="new", old_annex=True), "windows-1252")
        self.assertEqual((newer["markers"], newer["in_annex"]), (found["markers"], found["in_annex"]))
        with self.assertRaises(second.SecondReadError):
            second.count(b"<html><body><p>Even geduld</p></body></html>", "windows-1252")


class SittingCheckTests(Base):
    def check(self, *args):
        out, err = StringIO(), StringIO()
        try:
            call_command("cross_check", "56", *args, stdout=out, stderr=err)
        except CommandError as exc:
            return out.getvalue(), err.getvalue(), str(exc)
        return out.getvalue(), err.getvalue(), ""

    def rows(self):
        return {(c.sitting.number, c.kind): c for c in SittingCheck.objects.select_related("sitting")}

    def test_two_checks_per_sitting_and_the_words_on_the_pages(self):
        out, _, error = self.check("--check", "vote-numbers", "--check", "vote-totals")
        self.assertEqual(error, "")
        self.assertIn("vote-numbers: 2 computed, 0 already current", out)
        self.assertIn("vote-numbers: 2 sitting(s) compared; all methods agree 2, disagree 0, not comparable 0", out)
        self.assertIn("vote-totals: 2 sitting(s) compared; all methods agree 2, disagree 0, not comparable 0", out)
        self.assertNotIn("version-bounds:", out.split("stored for legislature")[0], "only the checks named are run")
        rows = self.rows()
        numbers, totals = rows[(80, "vote-numbers")], rows[(80, "vote-totals")]
        self.assertEqual((numbers.verdict, numbers.summary, [m["answer"]["numbers"] for m in numbers.methods]),
                         (AGREE, "Three counts give the same 5 vote number(s), each marked as often in the body, listed in the annex and of the same form.", [[1, 2, 3, 4, 5]] * 3))
        self.assertEqual((totals.verdict, totals.methods[0]["answer"]["1"]["names"], totals.methods[1]["answer"]["4"]["body"], totals.detail["votes_read"]),
                         (AGREE, [3, 2, 1], [4, None, None], 5))
        self.assertTrue(all(m["shares"] for c in rows.values() for m in c.methods))
        # Sitting 81 has no annex (fix item VOT-2): the annex cannot answer, the two votes marked agree with the reader,
        # and vote 1, read without names, is compared on the counts printed at the vote. Vote 2 is not read.
        none = rows[(81, "vote-numbers")]
        self.assertEqual((none.verdict, none.methods[2]["answer"]), (AGREE, None))
        unnamed = rows[(81, "vote-totals")]
        self.assertEqual((unnamed.verdict, unnamed.methods[0]["answer"]["1"]["body"], unnamed.methods[1]["answer"]["1"]["body"], unnamed.methods[2]["answer"]),
                         (AGREE, [3, 0, 1], [3, 0, 1], None))
        self.assertEqual(unnamed.detail["not_compared"], {"2": "not read"})
        again, _, _ = self.check("--check", "vote-totals")
        self.assertIn("vote-totals: 0 computed, 2 already current", again)
        page_text = self.html("/sittings/56/80/")
        self.assertIn("<strong>Which votes does the report of a sitting number?</strong> 3 program methods agree. Three counts give the same 5 vote number(s), each marked as often in the body, listed in the annex and of the same form.", page_text)
        self.assertIn("Agreement is evidence, not proof", page_text)
        self.assertIn("2 program methods agree. Two counts give the same 2 vote number(s)", self.html("/sittings/56/81/"))
        checks = self.html("/checks/56/")
        self.assertIn('id="sitting-totals"', checks)
        for text in (page_text, checks, out):
            self.assertNotIn("verified", text.lower())

    def test_a_stored_ballot_that_differs_from_the_file_is_a_disagreement(self):
        self.check("--check", "vote-totals")
        Ballot.objects.filter(roll_call__sitting__number=80, roll_call__number=3, choice="no").first().delete()
        out, _, _ = self.check("--check", "vote-totals")
        self.assertIn("vote-totals: 1 computed, 1 already current", out)
        row = self.rows()[(80, "vote-totals")]
        self.assertEqual((row.verdict, row.measure, row.summary),
                         (DISAGREE, 1, "The figures differ for 1 of 5 vote(s) compared: vote 3: the ballots stored 4/1/0, the names counted in the annex 4/2/0."))
        self.assertEqual((row.methods[0]["answer"]["3"]["names"], row.methods[1]["answer"]["3"]["body"], row.methods[2]["answer"]["3"]["names"]),
                         ([4, 1, 0], [4, 2, 0], [4, 2, 0]))

    def test_rows_of_a_sitting_no_longer_read_in_bulk_are_removed_and_trouble_is_an_error(self):
        self.check("--check", "vote-numbers")
        ListedSitting.objects.filter(number=81).update(reader_version="", sitting=None)
        RollCall.objects.filter(sitting__number=81).delete()
        report = sitting_checks.run(56, kinds=["vote-numbers"])
        self.assertEqual((report.removed["vote-numbers"], sorted(n for n, _ in self.rows())), (1, [80]))
        self.assertIn("a check of sittings takes no dossier", self.check("--check", "vote-totals", "--dossier", "56K1550")[2])
        with mock.patch("crosscheck.sittings.votes.count", side_effect=RuntimeError("boom")):
            ListedSitting.objects.filter(number=80).update(notes=["x"], refused="")
            SittingCheck.objects.all().delete()
            _, err, error = self.check("--check", "vote-numbers")
        self.assertIn("vote-numbers sitting 80", err)
        self.assertIn("1 unit(s) could not be computed", error)
        self.assertEqual(SittingCheck.objects.count(), 0)
