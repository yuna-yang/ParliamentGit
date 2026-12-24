from io import StringIO

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase

from proceedings.models import Ballot, Decision, Intervention, Member, Passage, RollCall, Sitting
from proceedings.names import name_key, same_person_candidates
from proceedings.report import ReportParseError, parse_report
from sources.importer import ImportErrorReport, import_case
from sources.models import ReviewItem, SourceSnapshot

from . import report_builder as rb
from .fiche_builder import fiche
from .test_amendments import SHEET
from .test_import_and_reader import CaseDir, ImportBase


class ReportParserTests(SimpleTestCase):
    def test_sitting_items_votes_annex_and_speeches(self):
        r = parse_report(rb.report())
        self.assertEqual((r.legislature, r.sitting_number, str(r.held_on), r.part_printed), (55, 77, "2024-05-02", "Avond"))
        self.assertEqual([(i.number, i.refs) for i in r.items], [("5", ["9999/1-3"]), ("6", ["9999/1"]), ("7", ["1234/1"])])
        v1, carried, v2, v3 = r.body_votes
        self.assertEqual((v1.number, v1.yes, v1.no, v1.abstain, v1.total, v1.carried_over), (1, 3, 2, 1, 6, False))
        self.assertEqual(v1.subject_nl, "Stemming over amendement nr. 1 van Cor Tester op artikel 3. (9999/3)")
        self.assertEqual((v1.refs, v1.outcome_nl), (["9999/3"], "Bijgevolg is het amendement verworpen."))
        self.assertEqual((carried.number, carried.carried_over, carried.yes), (1, True, None))
        self.assertIn("amendement nr. 3", carried.subject_nl)
        self.assertEqual((v2.subject_from_heading, v2.yes, v2.total), (True, 5, 6))  # French label printed first
        self.assertIn("Geheel van het testontwerp", v2.subject_nl)
        self.assertEqual(r.annex_votes[1].names["no"], ["Tester Cor", "Janssens Eva"])
        self.assertEqual(r.annex_votes[2].counts, {"yes": 5, "no": 0, "abstain": 1})
        self.assertEqual([(s.ref, s.speaker, s.party) for s in r.speeches], [("6.01", "Bea De Smet", "Groen")])

    def bad(self, message, **kw):
        with self.assertRaisesMessage(ReportParseError, message):
            parse_report(rb.report(**kw))

    def test_layout_drift_is_refused(self):
        self.bad("but 3 names are printed", annexes=rb.annex(1, rb.YES, rb.NO, rb.ABST, yes_count=4))
        self.bad("appears under two choices", annexes=rb.annex(1, rb.YES, ["Peeters Ann"], ()))
        self.bad("printed twice", annexes=rb.annex(1, ["Peeters Ann", "Peeters Ann"]))
        self.bad("lists vote 1 twice", annexes=rb.annex(1, rb.YES) + rb.annex(1, rb.YES))
        self.bad("sitting date", date_line="2 mei 2024")
        self.bad("neither a count block", items=rb.item(5, "A", "B", "9999/1", rb.p("(Stemming/vote 1)")))
        with self.assertRaisesMessage(ReportParseError, "almost no text"):
            parse_report(b"<html><body><p>Access denied</p></body></html>")

    def test_names_match_on_all_words_only(self):
        members = [type("M", (), {"name_printed": n})() for n in ("De Smet Bea", "De Smet Carl", "Tester Cor")]
        self.assertEqual([m.name_printed for m in same_person_candidates("Bea, De Smet", members)], ["De Smet Bea"])
        self.assertEqual(same_person_candidates("De Smet", members), [])  # a family name alone never matches
        self.assertEqual(name_key("Cor, Tester"), name_key("Tester Cor"))


SOURCES = """
[[source]]
kind = "pdf"
document = "003"
url = "https://www.dekamer.be/FLWB/PDF/55/9999/55K9999003.pdf"
file = "sheet.pdf"
retrieved_at = 2026-12-02T10:00:00Z
[[source]]
kind = "plenary-report"
url = "https://www.dekamer.be/doc/PCRI/html/55/ip077x.html"
file = "report.html"
retrieved_at = 2026-12-02T11:00:00Z
"""
LINKS = """
[[decision_link]]
sitting = 77
vote = 1
subject_contains = "amendement nr. 1 van Cor Tester"
document = "003"
amendment = 1
note = "Same number and sponsor as on the sheet."
[[decision_link]]
sitting = 77
vote = 2
subject_contains = "Geheel van het testontwerp"
whole_text = true
note = "Heading says the bill as a whole."
[[statement]]
sitting = 77
kind = "withdrawal"
quote = "On me signale que M. Mock a retiré son amendement n° 2."
document = "003"
amendment = 1
note = "Test link."
"""
EXPECT = """
[expect]
[[expect.vote]]
sitting = 77
number = 1
yes = 3
no = 2
abstain = 1
[[expect.ballot]]
sitting = 77
vote = 1
member = "Tester Cor"
choice = "{choice}"
[[expect.decision]]
sitting = 77
kind = "roll-call"
vote = 1
amendment = 1
outcome_nl_contains = "verworpen"
[[expect.decision]]
sitting = 77
kind = "carried-over"
"""


def case(report=None, links=LINKS, choice="no"):
    c = CaseDir(fiche(), SOURCES + links + EXPECT.format(choice=choice))
    (c.root / "sheet.pdf").write_bytes(SHEET)
    (c.root / "report.html").write_bytes(report or rb.report())
    return c


class VoteImportTests(ImportBase):
    def test_roll_calls_ballots_decisions_links_and_idempotence(self):
        c = case()
        import_case(c.manifest(), offline=True)
        result = import_case(c.manifest(), offline=True)
        self.assertEqual(result.snapshots_created, 0)
        sitting = Sitting.objects.get()
        self.assertEqual((sitting.number, str(sitting.held_on)), (77, "2024-05-02"))
        self.assertEqual(sorted(RollCall.objects.values_list("number", "yes", "no", "abstain", "totals_agree")), [(1, 3, 2, 1, True), (2, 5, 0, 1, True)])
        self.assertEqual((Ballot.objects.count(), Member.objects.count()), (12, 6))  # vote 3 belongs to another dossier
        kinds = list(Decision.objects.values_list("kind", "roll_call__number", "amendment__number", "whole_text"))
        self.assertEqual(kinds, [("statement", None, 1, False), ("roll-call", 1, 1, False), ("carried-over", 1, None, False), ("roll-call", 2, None, True)])
        self.assertEqual(Intervention.objects.get().speaker_printed, "Bea De Smet")
        self.assertFalse(Passage.objects.filter(text__contains="Ander ontwerp").exists())  # other dossiers' items are not kept
        item = ReviewItem.objects.get()
        self.assertEqual(item.kind, "decision-link")  # the carried-over decision has no editor link
        self.assertIn("amendement nr. 3", item.message)
        out = StringIO()
        call_command("check_case", str(c.manifest_path), stdout=out)
        self.assertIn("all expectations met", out.getvalue())

    def test_check_catches_a_wrong_ballot(self):
        c = case(choice="yes")
        import_case(c.manifest(), offline=True)
        with self.assertRaisesMessage(CommandError, "Tester Cor voted no in vote 1, expected yes"):
            call_command("check_case", str(c.manifest_path))

    def test_body_and_annex_disagreement_is_kept_and_flagged(self):
        items = rb.item(5, "Projet", "Ontwerp", "9999/1", rb.vote(1, 3, 2, 2, total=7))
        c = case(report=rb.report(items=items, annexes=rb.annex(1, rb.YES, rb.NO, rb.ABST)), links="")
        import_case(c.manifest(), offline=True)
        rc = RollCall.objects.get()
        self.assertEqual((rc.abstain, rc.body_abstain, rc.totals_agree), (1, 2, False))
        self.assertTrue(ReviewItem.objects.filter(kind="vote-totals").exists())
        self.assertContains(self.client.get("/d/55K9999/votes/"), "The annex figures are shown")
        with self.assertRaisesMessage(CommandError, "body and annex counts disagree"):
            call_command("check_case", str(c.manifest_path))

    def test_imports_that_must_stop(self):
        cases = [
            (dict(report=rb.report(items=rb.item(7, "Autre", "Ander", "1234/1", ""))), "no agenda item of this report cites dossier 9999"),
            (dict(report=rb.report(sitting=78)), "the address says 77"),
            (dict(report=rb.report(annexes=rb.annex(2, rb.YES))), "annex has no names"),
            (dict(report=b"<html><body><p>blocked</p></body></html>"), "almost no text"),
            (dict(links=LINKS.replace("nr. 1 van Cor Tester", "nr. 9 van Niemand")), "0 decisions of vote 1"),
            (dict(links=LINKS.replace("amendement nr. 1 van Cor Tester", "Cor Tester")), "2 decisions of vote 1"),
            (dict(links=LINKS.replace("retiré son amendement n° 2", "retiré son amendement n° 7")), "occur in 0 stored paragraphs"),
            (dict(links=LINKS.replace("amendment = 1\nnote = \"Same", "amendment = 8\nnote = \"Same")), "amendment 8 was not read"),
            (dict(links=LINKS.replace("whole_text = true", "whole_text = true\ndocument = \"003\"\namendment = 1")), "give either"),
            (dict(links=LINKS.replace("sitting = 77\nvote = 2", "sitting = 12\nvote = 2")), "sitting 12 is not among the reports"),
        ]
        for kw, message in cases:
            with self.subTest(message=message), self.assertRaisesMessage(ImportErrorReport, message):
                import_case(case(**kw).manifest(), offline=True)
        self.assertEqual((Sitting.objects.count(), Decision.objects.count(), RollCall.objects.count()), (0, 0, 0))
        self.assertGreater(SourceSnapshot.objects.filter(kind="plenary-report").count(), 0)

    def test_per_request_script_does_not_make_a_new_snapshot(self):
        c = case(report=rb.report(tail='<script id="f5_cspm">var a="1";</script>'))
        import_case(c.manifest(), offline=True)
        (c.root / "report.html").write_bytes(rb.report(tail='<script id="f5_cspm">var a="2";</script>'))
        import_case(c.manifest(), offline=True)
        self.assertEqual(SourceSnapshot.objects.filter(kind="plenary-report").count(), 1)

    def test_republished_report_replaces_what_was_read(self):
        c = case()
        import_case(c.manifest(), offline=True)
        (c.root / "report.html").write_bytes(rb.report(annexes=rb.annex(1, rb.YES, rb.NO, rb.ABST) + rb.annex(2, rb.YES + rb.NO + rb.ABST) + rb.annex(3, ["Peeters Ann"]),
                                                       items=None).replace(b"De vergadering wordt geopend om 20.17 uur.", b"De vergadering wordt geopend om 20.18 uur."))
        import_case(c.manifest(), offline=True)  # the new annex says 6/0/0 for vote 2, the body 5/0/1: flagged, not fatal
        self.assertEqual(SourceSnapshot.objects.filter(kind="plenary-report").count(), 2)
        self.assertEqual((RollCall.objects.get(number=2).yes, RollCall.objects.get(number=2).totals_agree), (6, False))
        self.assertEqual((Decision.objects.count(), Sitting.objects.count()), (4, 1))
        self.assertEqual(Sitting.objects.get().snapshot, SourceSnapshot.objects.filter(kind="plenary-report").order_by("id").last())


    def test_republished_report_leaves_a_trace_on_other_dossiers(self):
        from sources.models import Dossier

        c = case()
        import_case(c.manifest(), offline=True)
        other = Dossier.objects.create(jurisdiction="BE", chamber="K", legislature=55, number="1234", title="Ander ontwerp")
        Decision.objects.create(dossier=other, sitting=Sitting.objects.get(), index=1, kind="statement")
        (c.root / "report.html").write_bytes(rb.report().replace(b"om 20.17 uur", b"om 20.18 uur"))
        import_case(c.manifest(), offline=True)
        self.assertEqual(other.decisions.count(), 0)
        item = ReviewItem.objects.get(dossier=other, kind="report-changed")
        self.assertEqual(item.status, "open")
        page = self.client.get("/d/55K1234/votes/").content.decode()
        self.assertIn("changed at the source while dossier 55K9999 was imported", page)
        self.assertNotIn("No plenary votes are stored", page)
        self.assertFalse(ReviewItem.objects.filter(dossier__number="9999", kind="report-changed").exists())

    def test_plenary_page_shows_only_this_dossiers_paragraphs(self):
        c = case()
        import_case(c.manifest(), offline=True)
        sitting = Sitting.objects.get()
        Passage.objects.create(sitting=sitting, index=99990, kind="para", item_number="7", text="Paragraaf van een ander dossier")
        html = self.client.get("/d/55K9999/plenary/77/").content.decode()
        self.assertNotIn("Paragraaf van een ander dossier", html)
        self.assertIn("Naamstemming", html)  # the annex of its own votes is still shown


class VotePageTests(ImportBase):
    def setUp(self):
        super().setUp()
        import_case(case().manifest(), offline=True)

    def test_votes_page_says_what_the_record_says(self):
        html = self.client.get("/d/55K9999/votes/").content.decode()
        for part in ("Roll-call vote 1", "Stemming over amendement nr. 1 van Cor Tester op artikel 3. (9999/3)",
                     "Link made by an editor: Same number and sponsor as on the sheet.", "<td>3</td><td>2</td><td>1</td><td>6</td>",
                     "Bijgevolg is het amendement verworpen.", "Cor, Tester (Open Vld), who tabled this amendment,", "<strong>voted no</strong>",
                     "annex name: Tester Cor", "Result of roll-call vote 1 applied to a further question", "No editor has yet linked this decision",
                     "Concerns</strong> the text as a whole", "Withdrawal announced by the chair", "that is not a rejection",
                     "6.01 Bea De Smet (Groen)", "1 point on this page waits for an editor", "/d/55K9999/plenary/77/#p"):
            self.assertIn(part, html)
        for word in ("supported", "opposed", "betrayed", "against his own"):
            self.assertNotIn(word, html.lower())

    def test_plenary_record_page(self):
        resp = self.client.get("/d/55K9999/plenary/77/")
        self.assertContains(resp, "Vote nominatif - Naamstemming: 001")
        self.assertContains(resp, "Copy supplied by an editor")
        self.assertNotContains(resp, "Naamstemming: 003")
        self.assertEqual(self.client.get("/d/55K9999/plenary/78/").status_code, 404)

    def test_page_without_reports(self):
        Sitting.objects.all().delete()
        self.assertContains(self.client.get("/d/55K9999/votes/"), "No plenary votes are stored for this dossier.")
