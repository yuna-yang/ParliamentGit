"""Why it changed (work item 28): what the documents print under an article number, stored with whose numbering it
follows, the bulk step for the committee reports, and every place it is shown or served. The documents are built
(tests/discussion_builder.py); nothing is fetched."""
import csv
import io
import json
from datetime import timedelta
from io import StringIO
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, override_settings

from crosscheck.models import AGREE, DISAGREE, UNANSWERED, CrossCheck
from legislation import discussion
from legislation.bulkreports import import_reports, plan
from legislation.models import DiscussedCount, DiscussionReading, DocumentSection, DocumentText, Passage, VoteSentence
from sources.models import Document, Dossier, ImportRun

from .crosscheck_builder import ARTICLES, adopted_text, government_page
from .discussion_builder import FOUR_ARTICLE_DRAFT, OPINION, bill, report
from .test_bulkamendments import BulkAmendmentBase
from .test_bulktexts import Site, page, policy

# The adopted text rewords article 2 (the plafond): the paragraph of article 2 is the change the passages stand beside.
ADOPTED = (("Le plafond visé à l'article 12 de la loi du 3 juillet 1978 est porté à mille deux cents euros par an.",
            "Het plafond bedoeld in artikel 12 van de wet van 3 juli 1978 wordt verhoogd tot twaalfhonderd euro per jaar."), *ARTICLES[1:])
KINDS = [("002", "AMENDEMENT"), ("003", "VERSLAG"), ("004", "AANGENOMEN TEKST")]
AFFIRMATIVE = ("why it changed", "why the text changed", "the reason for the change", "the reason of the change", "is the reason", "the cause of", "caused")


@override_settings(DISCUSSION_SHOWN=True)
class DiscussionBase(BulkAmendmentBase):
    def site(self, main=None, rapport=None, kinds=KINDS, **bodies):
        return Site({7: government_page(7, kinds=kinds)},
                    bodies={"56K0007001": main or bill(), "56K0007003": rapport or report(), "56K0007004": adopted_text(articles=ADOPTED)} | bodies)

    def load(self, site=None, reports=True, read=True):
        site = site or self.site()
        self.read_pages(site)
        self.texts(site)  # the main document and the adopted text, and the versions found in them
        if reports:
            self.reports(site)
        if read:
            call_command("read_discussion", "56", stdout=StringIO())
        return site

    def reports(self, site, **kw):
        with mock.patch("sources.importer.fetch", site):
            return import_reports(56, **({"policy": policy()} | kw))

    def section(self, kind) -> DocumentSection:
        return DocumentSection.objects.get(kind=kind)


class StorageTests(DiscussionBase):
    def test_passages_are_stored_with_whose_article_numbers_they_follow(self):
        self.load()
        main, rapport = Document.objects.get(code_raw="56K0007001"), Document.objects.get(code_raw="56K0007003")
        commentary, opinion, discussed = self.section("commentary"), self.section("opinion"), self.section("article-discussion")
        # The commentary speaks of the bill printed in its own document.
        self.assertEqual((commentary.numbering, commentary.basis_document), ("document", main))
        # The Council of State speaks of the preliminary draft. Here the draft and the bill print the same number of
        # articles, which does not establish that each kept its number: the passages are listed, beside no paragraph.
        self.assertEqual((opinion.numbering, opinion.basis_document), ("preliminary-draft", None))
        self.assertIn("both print 4 article(s)", opinion.basis_note)
        self.assertIn("so the opinion is listed and shown beside no change", opinion.basis_note)
        # A report that names no reading, with no adopted text before it, discusses the articles of the main document.
        self.assertEqual((discussed.numbering, discussed.basis_document), ("document", main))
        self.assertEqual(set(DiscussionReading.objects.values_list("origin", flat=True)), {"software"})
        self.assertEqual(sorted({tuple(p.articles) for p in Passage.objects.filter(section=commentary)}), [("1",), ("2",), ("3",)])
        self.assertEqual(sorted({tuple(p.articles) for p in Passage.objects.filter(section=opinion)}), [("2",)])
        votes = list(VoteSentence.objects.filter(section__reading__doc_text__document=rapport, language="nl").values_list("sentence", "kind"))
        self.assertIn(("Amendement nr. 1 wordt verworpen met 10 tegen 4 stemmen.", "amendment"), votes)
        self.assertIn(("Het gehele wetsontwerp wordt aangenomen met 10 tegen 4 stemmen.", "text"), votes)
        whole = VoteSentence.objects.get(sentence="Het gehele wetsontwerp wordt aangenomen met 10 tegen 4 stemmen.")
        self.assertIsNone(whole.passage, "a sentence about the text as a whole stands under no article")
        art2 = VoteSentence.objects.get(sentence="Artikel 2 wordt aangenomen met 9 tegen 4 stemmen en 1 onthouding.")
        self.assertEqual(art2.passage.articles, ["2"])

    def test_an_opinion_on_a_draft_numbered_otherwise_is_listed_and_shown_beside_nothing(self):
        self.load(self.site(main=bill(draft=FOUR_ARTICLE_DRAFT)))
        opinion = self.section("opinion")
        self.assertEqual((opinion.numbering, opinion.basis_document), ("preliminary-draft", None))
        self.assertIn("The preliminary draft prints 5 article(s) and the bill 4", opinion.basis_note)
        self.assertTrue(opinion.passages.exists())
        html = self.client.get("/d/56K7/compare/?lang=nl").content.decode()
        self.assertNotIn("the Council of State", html.split('class="diff"')[1].split("</div>")[0], "a passage of the draft's numbering stands beside no paragraph")
        page_ = self.client.get("/d/56K7/discussion/").content.decode()
        self.assertIn("listed only, shown beside no change", page_)
        self.assertIn("The preliminary draft prints 5 article(s) and the bill 4", page_)

    def test_an_opinion_on_an_agreement_ends_at_its_signatures_and_numbers_no_draft(self):
        agreement = (("Texte de l'accord de coopération", "Tekst van het samenwerkingsakkoord"), *OPINION[2:], ("Le greffier,", "De griffier,"))
        self.load(self.site(main=bill(opinion=agreement)), reports=False)
        opinion = self.section("opinion")
        self.assertEqual((opinion.numbering, opinion.basis_document), ("uncertain", None))
        self.assertIn("2 of the 2 passages of this opinion stand under a sub-heading of its examination of an agreement", opinion.basis_note)
        blocks = DocumentText.objects.get(document__code_raw="56K0007001").blocks
        for passage in opinion.passages.all():
            held = [b.text for b in blocks.filter(order__gte=passage.from_order, order__lte=passage.to_order)]
            self.assertFalse([t for t in held if "griffier" in t or "greffier" in t], held)
        page_ = self.client.get("/d/56K7/discussion/").content.decode()
        self.assertIn("2 of the 2 passages of this opinion stand under a sub-heading of its examination of an agreement", page_)
        self.assertNotIn("numbers of the preliminary draft", page_)

    def test_whose_numbering_a_report_follows_is_taken_from_the_dossier_page_or_left_open(self):
        self.read_pages(Site({7: page(7, kinds=[("002", "ARTIKELEN BIJ 1E STEMMING AANGENOMEN"), ("003", "VERSLAG"), ("004", "AANVULLEND VERSLAG")]),
                              8: page(8, kinds=[("002", "AANGENOMEN TEKST"), ("003", "VERSLAG")])}))
        second = Document.objects.get(code_raw="56K0007003")
        numbering, basis, note = discussion.report_basis(second, "second")
        self.assertEqual((numbering, basis.code_raw), ("document", "56K0007002"))
        self.assertIn("articles adopted at first reading", note)
        self.assertEqual(discussion.report_basis(second, "")[:2], ("uncertain", None), "an adopted text precedes a report that names no second reading")
        self.assertEqual(discussion.report_basis(Document.objects.get(code_raw="56K0007004"), "")[:2], ("uncertain", None), "a supplementary report")
        self.assertEqual(discussion.report_basis(Document.objects.get(code_raw="56K0008003"), "first")[:2], ("uncertain", None))

    def test_reading_again_replaces_what_was_held_and_a_new_text_takes_its_reading_with_it(self):
        self.load()
        before = Passage.objects.count()
        main = Document.objects.get(code_raw="56K0007001")
        with self.captureOnCommitCallbacks():
            discussion.read_stored(main)
        self.assertEqual(Passage.objects.count(), before)
        self.assertEqual(DiscussionReading.objects.filter(doc_text__document=main).count(), 1)
        DocumentText.objects.filter(document=main).delete()
        self.assertFalse(DocumentSection.objects.filter(kind="commentary").exists())

    def test_a_document_of_another_kind_is_refused(self):
        self.load(reports=False, read=False)
        with self.assertRaises(ValueError):
            discussion.read_stored(Document.objects.get(code_raw="56K0007004"))


class ImportReportsTests(DiscussionBase):
    def test_reports_are_fetched_stored_and_read_and_nothing_else_is_requested(self):
        site = self.load(reports=False, read=False)
        del site.requested[:]
        found = plan(56, policy=policy())
        self.assertEqual((found["dossiers"], found["reports"], found["request"], found["fresh"]), (1, 1, 1, 0))
        self.assertEqual(site.requested, [], "the plan asks nothing")
        entries = []
        runs = ImportRun.objects.count()
        result = self.reports(site, log=entries.append)
        self.assertEqual(site.pdfs(), ["56K0007003"])
        self.assertEqual((result.counts["stored"], result.documents, result.states["read"], result.problems), (1, 1, 1, []))
        self.assertGreater(result.passages, 0)
        self.assertGreater(result.votes, 0)
        self.assertEqual(ImportRun.objects.count(), runs, "no import run: the text is stored as the bulk text step stores one")
        (entry,) = entries
        self.assertEqual((entry["code"], entry["outcome"], entry["requested"], entry["report"]["state"]), ("56K0007003", "stored", True, "read"))
        del site.requested[:]
        again = self.reports(site)
        self.assertEqual((site.requested, again.counts["fresh"], again.documents), ([], 1, 0))

    def test_a_new_reader_reads_the_stored_text_again_without_a_request(self):
        site = self.load(read=False)
        del site.requested[:]
        with mock.patch.object(discussion, "REPORT_VERSION", "reports-9.9 passages-0.1"):
            result = self.reports(site)
        self.assertEqual((site.requested, result.counts["reread"]), ([], 1))
        self.assertEqual(DiscussionReading.objects.get(kind="report").reader_version, "reports-9.9 passages-0.1")

    def test_dry_run_asks_nothing_and_writes_nothing(self):
        site = self.load(reports=False, read=False)
        del site.requested[:]
        out = StringIO()
        with mock.patch("sources.importer.fetch", site):
            call_command("import_reports", "56", "--dry-run", stdout=out)
        self.assertEqual(site.requested, [])
        self.assertFalse(DocumentText.objects.filter(document__code_raw="56K0007003").exists())
        self.assertIn("to ask of the site: 1 request(s)", out.getvalue())
        self.assertIn("dry run: nothing was requested and nothing was written", out.getvalue())

    def test_the_command_logs_each_report_and_fails_when_a_discussion_could_not_be_read(self):
        # The article headings stand under the general discussion: no part is headed as the discussion of the articles.
        site = self.load(self.site(rapport=report(heading=None)), reports=False, read=False)
        out = StringIO()
        with mock.patch("sources.importer.fetch", site), self.assertRaises(CommandError) as raised:
            call_command("import_reports", "56", stdout=out, stderr=StringIO())
        self.assertIn("in 1 report(s) the discussion of the articles could not be read", str(raised.exception))
        log = Path(out.getvalue().split("log: ")[1].split("\n")[0].strip())
        (line,) = [json.loads(row) for row in log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual((line["code"], line["outcome"], line["report"]["state"]), ("56K0007003", "stored", "refused"))
        self.assertIn("article heading(s) stand in it", line["report"]["reasons"][0])
        reading = DiscussionReading.objects.get(kind="report")
        self.assertEqual(Passage.objects.filter(section__reading=reading).count(), 0, "nothing under a heading it could not place is stored")

    def test_a_report_is_one_transaction_and_a_failed_reading_keeps_nothing_of_it(self):
        site = self.load(reports=False, read=False)
        with mock.patch.object(discussion, "_store_report", side_effect=RuntimeError("stop in the middle")), self.assertRaises(RuntimeError):
            self.reports(site)
        self.assertFalse(DocumentText.objects.filter(document__code_raw="56K0007003").exists())
        self.assertFalse(DiscussionReading.objects.exists())

    def test_dossier_from_a_case_file_is_left_alone(self):
        site = self.load(reports=False, read=False)
        ImportRun.objects.create(case_code="56K7", started_at=Dossier.objects.get(number="7").last_run.started_at, origin="offline",
                                 parser_versions={"dossier-fiche": "x", "pdf": "y"})
        del site.requested[:]
        result = self.reports(site)
        self.assertEqual((site.requested, result.curated, result.documents), ([], 1, 0))
        self.assertEqual(plan(56, policy=policy())["curated"], 1)

    def test_a_failed_request_is_a_problem_and_the_command_ends_with_an_error(self):
        site = self.load(reports=False, read=False)
        site.broken.add("56K0007003")
        with mock.patch("sources.importer.fetch", site), self.assertRaises(CommandError) as raised:
            call_command("import_reports", "56", stdout=StringIO(), stderr=StringIO())
        self.assertIn("1 request(s) failed", str(raised.exception))

    def test_arguments_are_checked(self):
        for args in (("0",), ("56", "--from", "9", "--to", "3"), ("56", "--limit", "-1")):
            with self.subTest(args=args), self.assertRaises(CommandError):
                call_command("import_reports", *args, "--dry-run", stdout=StringIO())


class ReadDiscussionTests(DiscussionBase):
    def test_the_command_reads_the_stored_texts_and_counts_the_paragraphs_with_a_passage(self):
        self.load(read=False)
        out = StringIO()
        with mock.patch("sources.importer.fetch", side_effect=AssertionError("read_discussion asks the official site for nothing")):
            call_command("read_discussion", "56", stdout=out)
        text = out.getvalue()
        self.assertIn("main documents of bills (sections-0.5 passages-0.5 basis-0.4): 1 read in this run", text)
        self.assertIn("committee reports (reports-0.7 passages-0.5 basis-0.4): 0 read in this run, 1 already current", text)
        nl = DiscussedCount.objects.get(language="nl")
        self.assertEqual((nl.changed, nl.with_passage, nl.not_counted), (1, 1, ""))
        self.assertIn("Dutch: 1 of 1 reworded, moved or removed paragraphs have a passage shown beside them", text)
        again = StringIO()
        call_command("read_discussion", "56", stdout=again)
        self.assertIn("0 count(s) written, 2 already current", again.getvalue())

    def test_a_legislature_of_which_nothing_is_stored_is_refused(self):
        with self.assertRaises(CommandError):
            call_command("read_discussion", "57", stdout=StringIO())


class PageTests(DiscussionBase):
    def setUp(self):
        super().setUp()
        self.load()

    def test_a_changed_paragraph_names_what_is_printed_under_its_article_number(self):
        html = self.client.get("/d/56K7/compare/?lang=nl").content.decode()
        diff = html.split('class="diff"')[1]
        self.assertEqual(diff.count("Printed under this article number: "), 1, "one changed paragraph, one line")
        line = diff.split("Printed under this article number: ")[1].split("</summary>")[0]
        self.assertTrue(line.startswith("the commentary (document 001, p. 4)"), line)
        self.assertNotIn("the Council of State", line, "an opinion speaks in the numbers of the preliminary draft: listed, beside no change")
        self.assertIn("the committee report (document 003, p. 3)", line)
        self.assertIn("/d/56K7/discussion/001/", diff)
        self.assertIn("56K0007001.pdf#page=4", diff, "each opens the page of the official PDF")
        lower = html.lower()
        for phrase in AFFIRMATIVE:
            self.assertNotIn(phrase, lower)

    def test_the_change_inspector_shows_the_passages_with_their_words(self):
        compare = self.client.get("/d/56K7/compare/?lang=nl").content.decode()
        link = compare.split('href="/d/56K7/compare/change/?')[1].split('"')[0].replace("&amp;", "&")
        html = self.client.get("/d/56K7/compare/change/?" + link).content.decode()
        self.assertIn("<h3>Printed under this article number</h3>", html)
        self.assertIn("Dit artikel verhoogt het plafond", html)
        self.assertIn("found by software, not checked by an editor", html)
        self.assertNotIn("of the preliminary draft", html)
        for phrase in AFFIRMATIVE:
            self.assertNotIn(phrase, html.lower())

    def test_discussion_page_lists_every_passage_by_article_and_what_was_not_read(self):
        response = self.client.get("/d/56K7/discussion/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn('aria-current="page">Discussion</a>', html)
        self.assertIn('id="art-2"', html)
        self.assertIn("Vote sentence as printed:", html)
        self.assertIn("Artikel 2 wordt aangenomen met 9 tegen 4 stemmen en 1 onthouding.", html)
        self.assertIn("Vote sentences listed under no article heading", html)
        self.assertIn('id="not-read"', html)
        self.assertIn("found by software", html)
        for phrase in AFFIRMATIVE:
            self.assertNotIn(phrase, html.lower())
        self.assertEqual(self.client.get("/d/56K9/discussion/").status_code, 404)

    def test_articles_4_1_and_41_have_an_id_each(self):
        first, second = Passage.objects.order_by("pk")[:2]
        Passage.objects.filter(pk=first.pk).update(articles=["4/1"])
        Passage.objects.filter(pk=second.pk).update(articles=["41"])
        html = self.client.get("/d/56K7/discussion/").content.decode()
        self.assertEqual((html.count('id="art-4-1"'), html.count('id="art-41"')), (1, 1))
        self.assertEqual(html.count('aria-labelledby="h-art-41"'), 1)

    def test_passage_page_prints_the_passage_with_the_official_pdf(self):
        p = Passage.objects.get(section__kind="commentary", language="nl", articles=["2"])
        response = self.client.get(f"/d/56K7/discussion/001/{p.ref}/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("Dit artikel verhoogt het plafond", html)
        self.assertNotIn("Dit artikel regelt de inwerkingtreding van de wet.", html, "the passage ends before the next heading")
        self.assertIn("56K0007001.pdf#page=4", html)
        self.assertEqual(self.client.get(f"/d/56K7/discussion/001/{p.anchor}.99/").status_code, 404)

    def test_search_labels_a_passage_of_a_report(self):
        response = self.client.get("/search/", {"q": "eenparig", "in": "text"})
        found = [(p["document"].code_raw, p["report"]) for p in response.context["results"]["passages"]]
        self.assertTrue(found)
        self.assertEqual({r for _, r in found}, {True})
        html = response.content.decode()
        self.assertIn("committee report: what was said and voted in committee, not the text of the bill", html)
        self.assertIn("1 of the 1 committee report the dossier pages list", html)

    def test_overview_and_coverage_count_the_discussion(self):
        figures = {f["key"]: f["value"] for f in __import__("reader.changes", fromlist=["coverage"]).coverage(56)}
        self.assertEqual((figures["commentary_read"], figures["opinion_read"], figures["reports"], figures["reports_stored"], figures["report_read"]), (1, 1, 1, 1, 1))
        self.assertEqual((figures["discussed_changed_nl"], figures["discussed_nl"]), (1, 1))
        self.assertEqual(figures["passages"], Passage.objects.count())
        self.assertContains(self.client.get("/overview/56/"), "Dossiers with at least one passage read from a committee report")
        self.assertEqual(figures["discussed_waiting"], 0)

    def test_counts_made_by_other_code_or_before_a_new_reading_are_not_added_up(self):
        from reader import changes, discussion as pages

        def figures():
            return {f["key"]: f["value"] for f in changes.coverage(56)}

        with mock.patch.object(pages, "COUNT_VERSION", "discussed-9.9"):
            now = figures()
        self.assertEqual((now["discussed_changed_nl"], now["discussed_nl"], now["discussed_waiting"]), (0, 0, 1))
        DiscussionReading.objects.filter(kind="main").update(read_at=DiscussedCount.objects.get(language="nl").computed_at + timedelta(seconds=1))
        now = figures()
        self.assertEqual((now["discussed_nl"], now["discussed_waiting"]), (0, 1), "a document read again after the count makes the count wait")


class OtherPartVoteTests(DiscussionBase):
    def test_a_vote_of_record_under_another_part_is_listed_with_that_part(self):
        self.load(self.site(rapport=report(general=(("Les amendements nos 4 à 6 sont retirés.", "De amendementen nrs. 4 tot 6 worden ingetrokken."),))))
        vote = VoteSentence.objects.get(sentence="De amendementen nrs. 4 tot 6 worden ingetrokken.")
        self.assertEqual((vote.section.kind, vote.section.numbering, vote.passage), ("other", "", None))
        html = self.client.get("/d/56K7/discussion/").content.decode()
        self.assertIn("Committee report, another part", html)
        self.assertIn("De amendementen nrs. 4 tot 6 worden ingetrokken.", html)

    def test_a_report_whose_vote_on_the_whole_is_stored_is_not_listed_as_not_read(self):
        votes = (("L'ensemble de la proposition est adopté par 10 voix contre 4.", "Het gehele voorstel wordt aangenomen met 10 tegen 4 stemmen."),)
        self.load(self.site(rapport=report(heading=None, discussion=votes)))
        html = self.client.get("/d/56K7/discussion/").content.decode()
        self.assertIn("Het gehele voorstel wordt aangenomen met 10 tegen 4 stemmen.", html)
        self.assertNotIn("no part of the report is headed", html.split('id="not-read"')[1])
        self.assertEqual(discussion.state(DiscussionReading.objects.get(kind="report"))["state"], "read")

    def test_a_withdrawal_alone_does_not_hide_an_unrecognised_voting_heading(self):
        votes = (("Les amendements nos 4 à 6 sont retirés.", "De amendementen nrs. 4 tot 6 worden ingetrokken."),)
        self.load(self.site(rapport=report(heading=None, discussion=votes)))
        html = self.client.get("/d/56K7/discussion/").content.decode()
        self.assertIn("De amendementen nrs. 4 tot 6 worden ingetrokken.", html)
        self.assertIn("no part of the report is headed", html.split('id="not-read"')[1])
        self.assertEqual(discussion.state(DiscussionReading.objects.get(kind="report"))["state"], "part")


    def test_a_procedural_vote_does_not_hide_an_unrecognised_voting_heading(self):
        votes = (("La demande d'organiser une audition est rejetée par 9 voix contre 5.", "Het verzoek om een hoorzitting te houden wordt verworpen met 9 tegen 5 stemmen."),)
        self.load(self.site(rapport=report(heading=None, discussion=votes)))
        self.assertTrue(VoteSentence.objects.filter(kind="text").exists())
        html = self.client.get("/d/56K7/discussion/").content.decode()
        self.assertIn("no part of the report is headed", html.split('id="not-read"')[1])
        self.assertEqual(discussion.state(DiscussionReading.objects.get(kind="report"))["state"], "part")

    def test_a_voting_part_that_prints_no_article_heading_is_not_listed_as_not_read(self):
        votes = (("Le considérant A est adopté à l'unanimité.", "Considerans A wordt eenparig aangenomen."),)
        self.load(self.site(rapport=report(discussion=votes, heading=("III. — DISCUSSION DES CONSIDÉRANTS ET VOTES", "III. — BESPREKING VAN DE CONSIDERANSEN EN STEMMINGEN"))))
        self.assertTrue(VoteSentence.objects.filter(sentence="Considerans A wordt eenparig aangenomen.").exists())
        not_read = self.client.get("/d/56K7/discussion/").content.decode().split('id="not-read"')[1]
        self.assertNotIn("prints no article heading", not_read)


CODE_ARTICLES = (
    ("Art. 2", "Art. 2"),
    ("Cet article insère le livre 7.", "Dit artikel voegt boek 7 in."),
    ("Art. 7.1.1", "Art. 7.1.1"),
    ("L'article 7.1.1 est adopté à l'unanimité.", "Artikel 7.1.1 wordt eenparig aangenomen."),
    ("L'ensemble de l'article 2 est adopté par 10 voix contre 4.", "Het geheel van artikel 2 wordt aangenomen met 10 tegen 4 stemmen."),
)


class DottedPassageTests(DiscussionBase):
    """The comparison reads whole article numbers: a passage under numbers with dots is listed and shown beside nothing,
    and every place that names a numbering says so."""

    def setUp(self):
        super().setUp()
        self.load(self.site(rapport=report(discussion=CODE_ARTICLES)))
        self.dotted = Passage.objects.get(section__kind="article-discussion", language="nl", articles=["7.1.1"])
        self.whole = Passage.objects.get(section__kind="article-discussion", language="nl", articles=["2"])

    def test_the_vote_on_article_2_is_under_no_article(self):
        self.assertIsNone(VoteSentence.objects.get(sentence="Het geheel van artikel 2 wordt aangenomen met 10 tegen 4 stemmen.").passage)
        self.assertEqual(VoteSentence.objects.get(sentence="Artikel 7.1.1 wordt eenparig aangenomen.").passage, self.dotted)

    def test_the_counts_do_not_take_a_dotted_passage_as_shown(self):
        reading = DiscussionReading.objects.get(kind="report")
        found = discussion.state(reading)
        self.assertEqual((found["passages"], found["shown"], found["listed_only"]), (4, 2, 2))
        self.assertIn(discussion.DOTTED_NOTE, found["reasons"])
        figures = {f["key"]: f["value"] for f in __import__("reader.changes", fromlist=["coverage"]).coverage(56)}
        listed = Passage.objects.filter(section__basis_document__isnull=True).count() + 2
        self.assertEqual(figures["passages_listed_only"], listed)

    def test_the_pages_say_listed_only_and_group_the_dotted_numbers_apart(self):
        html = self.client.get("/d/56K7/discussion/").content.decode()
        part = html.split('id="numbering"')[1].split("</section>")[0]
        self.assertIn("2 of its 4 passages shown beside changes of the text in document 001", part)
        self.assertLess(html.index('id="art-3"') if 'id="art-3"' in html else html.index('id="art-2"'), html.index('id="dotted"'))
        self.assertLess(html.index('id="dotted"'), html.index('id="art-7_1_1"'))
        self.assertIn("listed only", html.split('id="art-7_1_1"')[1].split("</section>")[0])
        self.assertNotIn("listed only", html.split('id="art-2"')[1].split("</section>")[0].split("Committee report")[1])
        dotted = self.client.get(f"/d/56K7/discussion/003/{self.dotted.ref}/").content.decode()
        self.assertIn("shown beside no change", dotted)
        self.assertNotIn("shown beside no change", self.client.get(f"/d/56K7/discussion/003/{self.whole.ref}/").content.decode())

    def test_the_api_and_the_file_name_no_numbering_document(self):
        rows = self.client.get("/api/v1/dossiers/56K7/passages/?page_size=100").json()["results"]
        found = {(r["articles"][0], r["numbering"], r["numbering_document"]) for r in rows if r["part"] == "article-discussion"}
        self.assertEqual(found, {("2", "document", "56K0007001"), ("7.1.1", "uncertain", None)})
        response = self.client.get("/downloads/passages.csv")
        csv_rows = list(csv.DictReader(io.StringIO(b"".join(response.streaming_content).decode("utf-8-sig"))))
        dotted = [r for r in csv_rows if r["articles"] == "7.1.1"]
        self.assertEqual({(r["numbering"], r["numbering_document"]) for r in dotted}, {("uncertain", "")})
        self.assertTrue(all(discussion.DOTTED_NOTE in r["numbering_note"] for r in dotted))


class SwitchedOffTests(DiscussionBase):
    """Until the owner switches it on (DISCUSSION_SHOWN=1), nothing of the discussion is shown; it is read and counted all the same."""

    def test_the_switch_is_off_unless_the_environment_sets_it(self):
        self.assertFalse(SimpleSettings.default)

    @override_settings(DISCUSSION_SHOWN=False)
    def test_nothing_of_it_is_shown_and_it_is_counted_all_the_same(self):
        self.load()
        compare = self.client.get("/d/56K7/compare/?lang=nl").content.decode()
        self.assertNotIn("Printed under this article number", compare)
        link = compare.split('href="/d/56K7/compare/change/?')[1].split('"')[0].replace("&amp;", "&")
        change = self.client.get("/d/56K7/compare/change/?" + link).content.decode()
        self.assertNotIn("Printed under this article number", change)
        self.assertNotIn("/discussion/", change)
        self.assertNotIn("/discussion/", self.client.get("/d/56K7/").content.decode(), "no Discussion tab")
        p = Passage.objects.filter(section__kind="commentary").first()
        for path in ("/d/56K7/discussion/", f"/d/56K7/discussion/001/{p.ref}/", "/downloads/passages.csv", "/downloads/committee_votes.csv",
                     "/api/v1/dossiers/56K7/passages/", "/api/v1/dossiers/56K7/committee-votes/"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)
        (listed,) = self.client.get("/api/v1/legislatures/56/dossiers/").json()["results"]
        self.assertNotIn("passages", listed["links"])
        self.assertNotIn("passages.csv", self.client.get("/downloads/").content.decode())
        self.assertNotIn("/passages/", json.dumps(self.client.get("/api/v1/").json()))
        self.assertNotContains(self.client.get("/overview/56/"), "Dossiers with at least one passage read from a committee report")
        self.assertNotIn("/discussion/", self.client.get("/search/", {"q": "eenparig", "in": "text"}).content.decode())
        figures = {f["key"]: f["value"] for f in __import__("reader.changes", fromlist=["coverage"]).coverage(56)}
        self.assertEqual((figures["discussed_changed_nl"], figures["discussed_nl"]), (1, 1), "read_discussion counts with the switch off")


class SimpleSettings:
    default = settings.DISCUSSION_SHOWN  # as the test settings have it, read before any test overrides it


class DataTests(DiscussionBase):
    def setUp(self):
        super().setUp()
        self.load()

    def test_paged_json_of_passages_and_committee_votes(self):
        data = self.client.get("/api/v1/dossiers/56K7/passages/").json()
        parts = {r["part"] for r in data["results"]}
        self.assertEqual(parts, {"commentary", "opinion", "article-discussion"})
        row = next(r for r in data["results"] if r["part"] == "commentary" and r["articles"] == ["2"] and r["language"] == "nl")
        self.assertEqual((row["document_code"], row["numbering"], row["numbering_document"], row["origin"]), ("56K0007001", "document", "56K0007001", "software"))
        self.assertIn("Dit artikel verhoogt het plafond", row["blocks"][-1]["text"])
        self.assertTrue(row["source"])
        votes = self.client.get("/api/v1/dossiers/56K7/committee-votes/?page_size=2").json()
        self.assertEqual(len(votes["results"]), 2)
        self.assertTrue(votes["next"])
        self.assertEqual(votes["results"][0]["origin"], "software")
        working = self.client.get("/api/v1/dossiers/56K7/").json()
        self.assertTrue(json.dumps(working))

    def test_csv_files_of_passages_and_committee_votes(self):
        for name, count in (("passages", Passage.objects.count()), ("committee_votes", VoteSentence.objects.count())):
            with self.subTest(name=name):
                response = self.client.get(f"/downloads/{name}.csv")
                self.assertEqual(response.status_code, 200)
                rows = list(csv.DictReader(io.StringIO(b"".join(response.streaming_content).decode("utf-8-sig"))))
                self.assertEqual(len(rows), count)
                self.assertEqual({r["origin"] for r in rows}, {"software"})
                self.assertTrue(all(r["source_sha256"] for r in rows))


class DocumentPartsCheckTests(DiscussionBase):
    def check(self) -> CrossCheck:
        call_command("cross_check", "56", "--check", "document-parts", stdout=StringIO())
        return CrossCheck.objects.get(kind="document-parts")

    def test_the_parts_agree_with_the_bookmarks_of_the_pdf(self):
        self.load(reports=False)
        row = self.check()
        self.assertEqual(row.verdict, AGREE, row.summary)
        self.assertEqual([m["name"] for m in row.methods], ["printed headings", "bookmarks of the PDF"])

    def test_a_bookmark_on_another_page_is_a_disagreement(self):
        self.load(self.site(main=bill(opinion_bookmark=4)), reports=False)
        row = self.check()
        self.assertEqual(row.verdict, DISAGREE)
        self.assertIn("the opinion of the Council of State", row.summary)

    def test_a_second_draft_numbered_in_its_heading_is_no_difference(self):  # 56K1379001
        self.load(reports=False)
        reading = DiscussionReading.objects.get(kind="main")
        draft = reading.sections.get(kind="preliminary-draft")
        DocumentSection.objects.create(reading=reading, order=90, kind="preliminary-draft", heading="VOORONTWERP VAN WET (2) onderworpen aan het advies van de Raad van State",
                                       anchor=draft.anchor, to_anchor=draft.anchor, page=draft.page + 100, to_page=draft.page + 100)
        row = self.check()
        self.assertEqual(row.verdict, DISAGREE, "behind the bookmark of the bill")
        opinion = reading.sections.get(kind="opinion")
        reading.sections.filter(order=90).update(kind="bill", heading="WETSONTWERP (2)")
        CrossCheck.objects.all().delete()
        row = self.check()
        self.assertEqual((row.verdict, row.detail["further_parts"]), (AGREE, {"bill": [draft.page + 100]}))
        self.assertIn(f"The headings number a further bill on page {draft.page + 100}, in the file the same bookmark opens.", row.summary)
        self.assertGreater(opinion.page, draft.page)

    def test_which_numbered_heading_is_a_further_part(self):
        from crosscheck.parts import file_pages, further_parts

        marks = [("56K1379001(W1379_MEM)", 0), ("56K1379001(W1379_AVP)", 22), ("56K1379001(W1379_RIA)", 59), ("56K1379001(W1379_RVS)", 73), ("_Hlk208829129", 30), ("56K1379001", None)]
        self.assertEqual(file_pages(marks), {1, 23, 60, 74})
        marked = {"preliminary-draft": [23], "opinion": [74]}
        for kind, headings, further in (
                ("preliminary-draft", [(23, "Voorontwerp van wet (1) onderworpen"), (35, "Voorontwerp van wet (2) onderworpen")], [35]),
                ("preliminary-draft", [(23, "VOORONTWERP VAN WET / AVANT-PROJET DE LOI"), (35, "AVANT-PROJET DE LOI SPÉCIALE 2")], [35]),
                ("preliminary-draft", [(23, "VOORONTWERP VAN WET (I)"), (30, "VOORONTWERP VAN WET (II)"), (35, "VOORONTWERP VAN WET (III)")], [30, 35]),
                ("preliminary-draft", [(23, "VOORONTWERP VAN WET 1"), (35, "VOORONTWERP VAN WET (2)"), (40, "VOORONTWERP VAN WET (2)")], [35]),
                ("preliminary-draft", [(23, "VOORONTWERP VAN WET"), (35, "VOORONTWERP VAN WET (3)")], None),
                ("preliminary-draft", [(23, "VOORONTWERP VAN WET"), (35, "VOORONTWERP VAN WET")], None),
                ("preliminary-draft", [(23, "VOORONTWERP VAN WET"), (65, "VOORONTWERP VAN WET (2)")], None),  # in the file of the impact analysis
                ("opinion", [(74, "ADVIES VAN DE RAAD VAN STATE"), (80, "ADVIES VAN DE RAAD VAN STATE OVER EEN VOORONTWERP VAN WET 2 MEI")], None)):
            with self.subTest(headings):
                self.assertEqual(further_parts({kind: headings}, marked, file_pages(marks)).get(kind), further)

    def test_a_pdf_without_bookmarks_is_not_comparable(self):
        self.load(self.site(main=bill(bookmarks=False)), reports=False)
        row = self.check()
        self.assertEqual(row.verdict, UNANSWERED)
        self.assertIn("the PDF has no bookmarks", row.summary)
