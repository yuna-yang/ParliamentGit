"""The verdict "the sources differ", the reason classes of "not comparable", and one rules file per check (fix item PREP-1).

Every document is built here: nothing is fetched and no official PDF is used.
"""
import csv
import io
import json
from html import unescape
from io import StringIO
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase

from crosscheck import outcome, runner, sittings
from crosscheck.bounds import NoAnswer
from crosscheck.models import AGREE, CONFLICT, DISAGREE, HOLDS, TOLERANCE, UNANSWERED, CrossCheck, SittingCheck
from crosscheck.outcome import Outcome, OutcomeRefused, known_reason, method
from crosscheck.rules import page as page_rules
from crosscheck.signatories import Side, compare
from legislation.models import TextStage
from sources import archive
from sources.models import Document

from .discussion_builder import bill
from .report_builder import p as vote_p
from .test_crosscheck import Base, unloadable_page
from .test_discussion import DiscussionBase
from .test_vote_pages import Base as VoteBase
from .vote_fixtures import heading, report56

TWO = [{"value": "2023-11-24", "source": "dossier page", "place": "line “Datum indiening” of the page", "read_by": ["dossier page parser", "text search of the stored page"]},
       {"value": "2023-11-20", "source": "cover of the PDF", "place": "page 1, block p1-4", "read_by": ["first page, Dutch", "first page, French"]}]


def printed(*entries):
    return {"printed": [dict(entry) for entry in entries]}


class OutcomeTests(SimpleTestCase):
    methods = [method("a", "a-0.1", {"x": 1}), method("b", "b-0.1", {"x": 2})]

    def test_sources_differ_needs_two_values_from_different_printed_sources_each_read_twice(self):
        made = Outcome(self.methods, CONFLICT, "The dossier page and the cover print different dates.", 1, printed(*TWO))
        self.assertEqual(made.verdict, CONFLICT)
        one_reading = {**TWO[1], "read_by": ["first page, Dutch"]}
        same_reader = {**TWO[1], "read_by": ["first page, Dutch", "first page, Dutch"]}
        cases = {
            "no printed values": {},
            "one printed value": printed(TWO[0]),
            "not a list": {"printed": {"dossier page": "2023-11-24"}},
            "the same source twice": printed(TWO[0], {**TWO[1], "source": "dossier page"}),
            "the same value": printed(TWO[0], {**TWO[1], "value": "2023-11-24"}),
            "no place": printed(TWO[0], {**TWO[1], "place": ""}),
            "no source": printed(TWO[0], {**TWO[1], "source": " "}),
            "no value": printed(TWO[0], {**TWO[1], "value": None}),
            "one reading of a source": printed(TWO[0], one_reading),
            "one reader named twice": printed(TWO[0], same_reader),
            "a reason class": {**printed(*TWO), "reason_class": "pointer"},
            "two spellings of one source": printed(TWO[0], {**TWO[1], "source": "Dossier page"}),
            "a source that is not on the list": printed(TWO[0], {**TWO[1], "source": "front page"}),
            "one reader spelled twice": printed(TWO[0], {**TWO[1], "read_by": ["first page, Dutch", "First page, Dutch "]}),
        }
        for name, detail in cases.items():
            with self.subTest(name), self.assertRaises(OutcomeRefused):
                Outcome(self.methods, CONFLICT, "differ", 1, detail)

    def test_not_comparable_needs_a_reason_class_and_no_other_verdict_has_one(self):
        self.assertEqual(Outcome(self.methods, UNANSWERED, "The document says its text is that of document 004.", detail={"reason_class": "pointer"}).detail,
                         {"reason_class": "pointer"})
        for detail in ({}, {"reason_class": ""}, {"reason_class": "Pointer"}, {"reason_class": "the document points"}, {"reason_class": 3}):
            with self.subTest(detail=detail), self.assertRaises(OutcomeRefused):
                Outcome(self.methods, UNANSWERED, "not compared", detail=detail)
        for verdict in (AGREE, TOLERANCE, DISAGREE):
            with self.subTest(verdict=verdict), self.assertRaises(OutcomeRefused):
                Outcome(self.methods, verdict, "x", detail={"reason_class": "pointer"})
        with self.assertRaises(OutcomeRefused):
            Outcome(self.methods, "maybe", "x")

    def test_every_check_has_its_own_rules_file_and_version(self):
        self.assertEqual(sorted(runner.CHECKS), sorted(kind for kind, _ in CrossCheck.KINDS))
        versions = {kind: module.RULES for kind, module in runner.CHECKS.items()}
        self.assertEqual(versions, {"version-bounds": "bounds-rules-0.4", "pdf-text": "text-rules-0.4-dev2", "document-facts": "facts-rules-0.4", "page-rules": "page-rules-0.1",
                                    "change-counts": "counts-rules-0.1", "amendment-numbers": "sheets-rules-0.3", "document-parts": "parts-rules-0.2",
                                    "sheet-signatories": "signatories-rules-0.2"})
        self.assertEqual(sittings.RULES, "sittings-rules-0.3")
        self.assertFalse(hasattr(runner, "RUNNER"), "no rules version is shared by all checks")
        for kind, module in runner.CHECKS.items():
            with self.subTest(kind=kind):
                self.assertTrue(module.REASONS and all(outcome.REASON_KEY.fullmatch(key) and words for key, words in module.REASONS.items()))
        self.assertNotEqual(runner.digest("pdf-text", [1]), runner.digest("document-facts", [1]))

    def test_every_printed_source_is_one_of_the_list(self):
        self.assertIn("dossier page", outcome.PRINTED_SOURCES)
        for entry in TWO:
            self.assertIn(entry["source"], outcome.PRINTED_SOURCES)
        from pathlib import Path

        api = (Path(__file__).resolve().parent.parent / "docs" / "API.md").read_text(encoding="utf-8")
        line = next(line for line in api.splitlines() if line.startswith("| `printed` |"))
        self.assertIn("`source` is one of a fixed list: " + ", ".join(f"`{name}`" for name in outcome.PRINTED_SOURCES) + ".", line)  # the file and the code say the same list

    def test_a_check_with_one_source_cannot_say_the_sources_differ_and_each_check_keeps_to_its_verdicts(self):
        conflict = Outcome(self.methods, CONFLICT, "differ", 1, printed(*TWO))
        with self.assertRaisesMessage(OutcomeRefused, "page-rules"):
            known_reason(conflict, page_rules.REASONS, "page-rules", runner.verdicts_of("page-rules"))
        self.assertIs(known_reason(conflict, runner.CHECKS["document-facts"].REASONS, "document-facts", runner.verdicts_of("document-facts")), conflict)
        with self.assertRaises(OutcomeRefused):
            known_reason(Outcome(self.methods, HOLDS, "x"), runner.CHECKS["document-facts"].REASONS, "document-facts", runner.verdicts_of("document-facts"))
        with self.assertRaises(OutcomeRefused):
            known_reason(Outcome(self.methods, TOLERANCE, "x"), sittings.REASONS["vote-totals"], "vote-totals", sittings.VERDICTS)

    def test_rules_of_a_page_that_prints_no_values_name_their_reason(self):
        result = page_rules.verdict(dict(submitted_on=None, status_labels=[], law_dated_on=None, gazette_published_on=None, documents=[]))
        self.assertEqual((result.verdict, result.detail["reason_class"]), (UNANSWERED, "no-values-printed"))


class SignatoryReasonTests(SimpleTestCase):
    NAMES = {"1": "Bea Sample", "2": "Cor Van Tester"}

    def side(self, persons="", open=(), lines=None, incomplete=0):
        return Side(frozenset(persons), False, tuple(open), len(persons) + len(open) if lines is None else lines, incomplete)

    def test_each_branch_that_does_not_compare_has_its_class_and_the_signatures_come_first(self):
        cases = (
            (self.side(""), self.side("1"), "no-signature-read"),
            (self.side("1", open=["Bea Sampel: no person"]), self.side("1"), "signature-not-joined"),
            (self.side("1"), self.side(""), "no-author-listed"),
            (self.side("1"), self.side("1", open=["Zed, Other: none"]), "author-not-joined"),
            (self.side("1", incomplete=2), self.side("12"), "signatures-incomplete"),
            (self.side(""), self.side(""), "no-signature-read"),  # both sides fail: the summary names both, the class is the signatures'
        )
        for signed, listed, reason in cases:
            with self.subTest(reason=reason):
                verdict, summary, _, detail = compare(signed, listed, self.NAMES)
                self.assertEqual((verdict, detail["reason_class"]), (UNANSWERED, reason))
        _, summary, _, _ = compare(self.side(""), self.side(""), self.NAMES)
        self.assertEqual(summary, "Not compared: no signature line was read on the sheet and the dossier page lists no author for the sheet.")
        self.assertNotIn("reason_class", compare(self.side("12"), self.side("12"), self.NAMES)[3])


class CommandTests(Base):
    def test_every_row_not_comparable_names_its_reason_and_the_totals_count_each(self):
        self.load(sheets_too=True)
        out = self.check()
        pointer = self.row("version-bounds", "005")
        self.assertEqual((pointer.verdict, pointer.detail["reason_class"]), (UNANSWERED, "pointer"))
        self.assertEqual(self.row("document-facts", "005").detail["reason_class"], "nothing-to-compare")
        self.assertIn("version-bounds: 3 compared; all methods agree 2, within tolerance 0, disagree 0, not comparable 1 (pointer 1); the sources differ: 0", out)
        self.assertIn("document-facts: 4 compared; all methods agree 2, within tolerance 0, disagree 0, not comparable 2 (nothing-to-compare 2); the sources differ: 0", out)
        self.assertIn("pdf-text: 4 compared; all methods agree 4, within tolerance 0, disagree 0, not comparable 0; the sources differ: 0", out)
        for row in CrossCheck.objects.all():
            with self.subTest(kind=row.kind, key=row.key):
                self.assertEqual("reason_class" in row.detail, row.verdict == UNANSWERED)
                if row.verdict == UNANSWERED:
                    self.assertIn(row.detail["reason_class"], runner.CHECKS[row.kind].REASONS)

    def test_a_first_way_without_an_answer_and_a_first_way_alone_have_classes_of_their_own(self):
        broken = government_bill_without_dating_line()
        self.load(**{"56K0007001": broken})
        with mock.patch("crosscheck.bounds.by_article_run", side_effect=NoAnswer("no article 1")), \
                mock.patch("crosscheck.bounds.by_alignment", side_effect=NoAnswer("no adopted text of the dossier is stored with its own text")):
            self.check("--check", "version-bounds")
        self.assertEqual(self.row("version-bounds", "001").detail["reason_class"], "not-found")
        self.assertEqual(self.row("version-bounds", "004").detail["reason_class"], "only-first-way")

    def test_a_file_the_second_reader_cannot_read_is_not_comparable_for_that_reason(self):
        self.load(sheets_too=True)
        digests = {Document.objects.get(code_raw=code).text.snapshot.sha256 for code in ("56K0007004", "56K0007002")}
        bad = unloadable_page()
        with mock.patch.object(outcome, "load_copy", side_effect=lambda digest, what: bad if digest in digests else archive.load(digest)):
            self.check()
        self.assertEqual(self.row("pdf-text", "004").detail["reason_class"], "second-reader-failed")
        self.assertEqual(self.row("amendment-numbers", "002").detail["reason_class"], "second-reader-failed")

    def test_a_version_no_longer_located_is_not_comparable_for_that_reason(self):
        self.load()
        with mock.patch.object(TextStage, "printed", side_effect=ValueError("the stored version names no stored block")):
            self.check("--check", "change-counts")
        row = self.row("change-counts", "nl")
        self.assertEqual((row.verdict, row.detail["reason_class"]), (UNANSWERED, "version-not-located"))

    def test_a_reason_class_the_check_does_not_list_is_refused_and_nothing_is_stored(self):
        self.load()
        err = StringIO()
        with mock.patch.dict(runner.CHECKS["document-facts"].REASONS, clear=True), self.assertRaisesMessage(CommandError, "unit(s) could not be computed"):
            call_command("cross_check", "56", "--check", "document-facts", stdout=StringIO(), stderr=err)
        self.assertIn("document-facts 56K7 005: the outcome was refused: the reason class 'nothing-to-compare' is not one of this check's", err.getvalue())
        self.assertFalse(CrossCheck.objects.filter(kind="document-facts", key="005").exists())
        self.assertTrue(CrossCheck.objects.filter(kind="document-facts", key="001").exists())

    def test_a_rules_check_that_says_the_sources_differ_is_refused_and_nothing_is_stored(self):
        self.load()
        err = StringIO()
        made = Outcome([method("a", "a-0.1", {"holds": True, "detail": ""})], CONFLICT, "differ", 1, printed(*TWO))
        with mock.patch("crosscheck.rules.page.verdict", return_value=made), self.assertRaisesMessage(CommandError, "unit(s) could not be computed"):
            call_command("cross_check", "56", "--check", "page-rules", stdout=StringIO(), stderr=err)
        self.assertIn("the outcome was refused", err.getvalue())
        self.assertFalse(CrossCheck.objects.filter(kind="page-rules").exists())

    def test_a_change_to_the_rules_of_one_check_computes_that_check_again_and_no_other(self):
        self.load()
        self.check()
        with mock.patch("crosscheck.rules.text.RULES", "text-rules-9.9"):
            out = self.check()
        self.assertIn("pdf-text: 3 computed, 0 already current", out)
        for kind in runner.CHECKS:
            if kind != "pdf-text":
                self.assertIn(f"{kind}: 0 computed,", out)


class SourcesDifferDisplayTests(Base):
    def setUp(self):
        super().setUp()
        self.load()
        self.check()
        CrossCheck.objects.filter(kind="document-facts", key="001").update(verdict=CONFLICT, summary="The dossier page and the cover print different dates.",
                                                                          measure=1, detail=printed(*TWO))

    def test_the_totals_count_the_rows_whose_sources_differ(self):
        out = self.check()
        self.assertIn("document-facts: 3 compared; all methods agree 1, within tolerance 0, disagree 0, not comparable 1 (nothing-to-compare 1); the sources differ: 1", out)
        html = self.client.get("/checks/56/").content.decode()
        totals = html[html.index('id="check-totals"'):html.index('id="rule-totals"')]
        self.assertIn("The sources differ", totals)
        self.assertIn('<a href="?check=document-facts&amp;verdict=conflict#rows">1<span class="vh"> rows where the sources differ, Number and date of a document</span></a>', totals)

    def test_the_list_and_the_view_of_one_dossier_show_both_printed_values(self):
        for address in ("/checks/56/?check=document-facts&verdict=conflict", "/checks/56/?dossier=56K7"):
            with self.subTest(address=address):
                response = self.client.get(address)
                self.assertEqual(response.status_code, 200)
                html = unescape(response.content.decode())
                row = html[html.index('id="c-56K7-document-facts-001"'):].split("</article>")[0]
                self.assertIn('<span class="tag">the sources differ</span>', row)
                for value in ("dossier page", "2023-11-24", "line “Datum indiening” of the page", "dossier page parser, text search of the stored page",
                              "cover of the PDF", "2023-11-20", "page 1, block p1-4", "first page, Dutch, first page, French"):
                    self.assertIn(value, row)
                self.assertNotIn("methods disagree", row)
        html = unescape(self.client.get("/checks/56/").content.decode())
        self.assertIn("the sources differ", html[html.index('id="methods"'):].lower())  # the page explains the verdict

    def test_a_row_not_comparable_says_its_reason_in_words(self):
        html = unescape(self.client.get("/checks/56/?check=version-bounds&verdict=unanswered").content.decode())
        row = html[html.index('id="c-56K7-version-bounds-005"'):].split("</article>")[0]
        self.assertIn("Not comparable because the document only says that its text is that of another document (reason class pointer).", row)
        methods = html[html.index('id="methods"'):]
        self.assertIn("pointer", methods)

    def test_the_file_and_the_working_copy_carry_the_reason_and_the_printed_values(self):
        response = self.client.get("/downloads/cross_checks.csv")
        rows = list(csv.DictReader(io.StringIO(b"".join(response.streaming_content).decode("utf-8-sig"))))
        by = {(r["check"], r["document"]): r for r in rows}
        self.assertEqual((by[("version-bounds", "56K0007005")]["reason_class"], by[("version-bounds", "56K0007005")]["printed"]), ("pointer", ""))
        conflict = by[("document-facts", "56K0007001")]
        self.assertEqual((conflict["verdict"], conflict["reason_class"], json.loads(conflict["printed"])), ("conflict", "", TWO))
        entries = {(e["check"], e["document"]): e for e in self.client.get("/api/v1/dossiers/56K7/").json()["cross_checks"]}
        self.assertEqual((entries[("version-bounds", "56K0007005")]["reason_class"], entries[("version-bounds", "56K0007005")]["printed"]), ("pointer", []))
        self.assertEqual(entries[("document-facts", "56K0007001")]["printed"], TWO)


class PartsReasonTests(DiscussionBase):
    def test_a_pdf_without_bookmarks_is_not_comparable_with_the_class_no_bookmarks(self):
        self.load(self.site(main=bill(bookmarks=False)), reports=False)
        call_command("cross_check", "56", "--check", "document-parts", stdout=StringIO())
        row = CrossCheck.objects.get(kind="document-parts")
        self.assertEqual((row.verdict, row.detail["reason_class"]), (UNANSWERED, "no-bookmarks"))


class SittingReasonTests(VoteBase):
    # Since vote-reader-0.4 a report without annex has its votes read without names; a sitting none of whose votes is
    # read is one whose only marker prints no result (no counts, no question whether an earlier result holds).
    sitting_81 = report56(heading(3, "Regeling van de werkzaamheden", "Ordre des travaux") + vote_p("(Stemming/vote 1)"), sitting=81, criv=False,
                          with_annex=False, date_line="Donderdag 11 december 2025")

    def test_the_vote_checks_name_their_reasons_and_a_sitting_whose_sources_differ_shows_both(self):
        out = StringIO()
        call_command("cross_check", "56", "--check", "vote-numbers", "--check", "vote-totals", stdout=out)
        self.assertIn("vote-totals: 2 sitting(s) compared; all methods agree 1, disagree 0, not comparable 1 (no-vote-read 1); the sources differ: 0", out.getvalue())
        rows = {(c.sitting.number, c.kind): c for c in SittingCheck.objects.select_related("sitting__snapshot")}
        self.assertEqual(rows[(81, "vote-totals")].detail["reason_class"], "no-vote-read")
        from proceedings.models import ListedSitting

        listing = ListedSitting.objects.get(legislature=56, number=80)
        none = sittings._outcomes(listing, [])["vote-totals"]
        self.assertEqual((none.verdict, none.summary, none.detail["reason_class"]), (UNANSWERED, "The sitting has no vote.", "no-numbered-vote"))
        for kind, reasons in sittings.REASONS.items():
            self.assertTrue(reasons and all(outcome.REASON_KEY.fullmatch(key) for key in reasons), kind)
        body = {"value": "75 yes, 0 no, 1 abstained", "source": "body of the report", "place": "vote 10, after the marker", "read_by": ["vote reader", "second reading"]}
        annex = {"value": "75 yes, 1 no, 0 abstained", "source": "annex of the report", "place": "list of vote 10", "read_by": ["vote reader", "second reading"]}
        SittingCheck.objects.filter(sitting__number=80, kind="vote-totals").update(verdict=CONFLICT, summary="Body and annex print different counts for vote 10.",
                                                                                  detail={"printed": [body, annex]})
        html = unescape(self.html("/sittings/56/80/"))
        item = html[html.index("For each vote: what does each place"):].split("</li>")[0]
        self.assertIn("The sources differ: the Chamber's report prints two different values.", item)
        for value in ("body of the report", "75 yes, 0 no, 1 abstained", "annex of the report", "75 yes, 1 no, 0 abstained", "list of vote 10"):
            self.assertIn(value, item)
        self.assertNotIn("Not comparable", item)
        checks = unescape(self.html("/checks/56/"))
        self.assertIn("The sources differ", checks[checks.index('id="sitting-totals"'):])
        # the counts per reason class of the vote checks are on the page of checks, and each vote check lists its classes
        below = checks[checks.index('id="sitting-reason-totals"'):].split("</ul>")[0]
        self.assertIn("1 the report numbers votes and none of them was read (each is stored as not read, with its reason) (<code>no-vote-read</code>)", below)
        classes = checks[checks.index('id="sitting-reason-classes"'):].split("</ul>")[0]
        for key in sittings.REASONS["vote-totals"]:
            self.assertIn(f"<code>{key}</code>", classes)
        context = self.client.get("/checks/56/").context["sitting_totals"]
        totals = {row["kind"]: row for row in context}
        self.assertEqual(totals["vote-totals"]["reasons"], [{"key": "no-vote-read", "words": sittings.REASONS["vote-totals"]["no-vote-read"], "count": 1}])

    def test_the_class_of_a_sitting_without_a_stored_vote_says_what_the_code_knows(self):
        words = sittings.REASONS["vote-totals"]["no-numbered-vote"]
        self.assertNotIn("the report numbers no vote", words)
        self.assertTrue(words.startswith("the vote reader stored no vote for this sitting"), words)


def government_bill_without_dating_line() -> bytes:
    from .crosscheck_builder import government_bill

    return (government_bill().replace(b"Donn\xe9 \xe0 Bruxelles, le 18 mai 2026", b"Fait a Bruxelles un jour de mai")
            .replace(b"Gegeven te Brussel, 18 mei 2026", b"Gedaan te Brussel op een dag"))
