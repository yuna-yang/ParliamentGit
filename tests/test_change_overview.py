import html
import re
import tempfile
from datetime import date, timedelta
from io import StringIO
from pathlib import Path
from unittest import mock

from django.core.management import CommandError, call_command
from django.utils import timezone

from legislation.bulktexts import adopted_text_q, is_adopted_text
from legislation.diffing import compare, normalise_paragraphs, renumbered_only
from legislation.models import ChangeSummary, TextBlock, TextStage
from legislation.stagefinder import rebuild_detected
from reader.changes import coverage, draw_sample
from sources.importer import import_case
from sources.models import Document, Dossier, SourceSnapshot

from .test_bulktexts import BulkTextBase, Site, page
from .test_compare import case as compare_case
from .test_stagefinder import adopted_pdf, bill_pdf, law_page, pointer_pdf, site

MEMBER, GOVERNMENT = "WETSVOORSTEL - KAMER", "WETSONTWERP - KAMER"


def block(response) -> str:
    """The change block of a dossier page, so that wording checks do not trip over the rest of the page."""
    text = response.content.decode()
    start = text.index('<section id="text-changed"')
    return text[start:text.index("</section>", start)]


def count_link(code, a, b, lang, n, what, language):
    return f'href="/d/{code}/compare/?from={a}&amp;to={b}&amp;lang={lang}">{n}<span class="vh"> {what}, {language}</span></a>'


class Base(BulkTextBase):
    def load(self, s=None):
        s = s or site()
        self.read_pages(s)
        self.texts(s)
        return s

    def build(self, legislature="56"):
        out = StringIO()
        call_command("build_change_summary", legislature, stdout=out)
        return out.getvalue()

    def three_dossiers(self):
        """56K7: a members' bill with one article reworded. 56K8: an adopted text that only points to the bill.
        56K9: no adopted text, so nothing to compare."""
        only_adopted = page(8, kinds=[("004", "AANGENOMEN TEKST")]).replace(b"OVERGEZONDEN ONTWERP", MEMBER.encode())
        self.load(Site({7: law_page(7), 8: only_adopted, 9: page(9, kinds=[("002", "AMENDEMENT")])},
                       bodies={"56K0007001": bill_pdf(), "56K0007004": adopted_pdf(), "56K0007005": pointer_pdf(),
                               "56K0008001": bill_pdf(), "56K0008004": pointer_pdf("001", "0008")}))


class RenumberingTests(Base):
    """Found by reading sampled comparisons of legislature 56: an adopted text prints "Art. 61 (vroeger art. 51)" on a
    line of its own, which was counted as an added paragraph, and the article under it as reworded."""

    OLD = [("a1", "Art. 2"), ("a2", "De minister beslist binnen dertig dagen."), ("a3", "Art. 3"), ("a4", "De wet treedt in werking op 1 mei.")]
    NEW = [("b1", "Art. 2"), ("b2", "De minister beslist binnen dertig dagen."), ("b3", "Art. 3 (nieuw)"), ("b4", "Een nieuwe bepaling wordt ingevoegd."),
           ("b5", "Art. 4 (vroeger art. 3)"), ("b6", "De wet treedt in werking op 1 mei.")]

    def test_a_renumbered_or_new_heading_is_joined_to_its_paragraph(self):
        joined = [t for _, t in normalise_paragraphs(self.NEW)]
        self.assertEqual(joined, ["Art. 2 De minister beslist binnen dertig dagen.", "Art. 3 (nieuw) Een nieuwe bepaling wordt ingevoegd.",
                                  "Art. 4 (vroeger art. 3) De wet treedt in werking op 1 mei."])
        for heading in ("Art. 4 (ancien art. 3)", "Art. 5 (nouveau)", "Art. 4 (vroeger art.3)", "Art. 4 (vroeger art. 3 partim)", "Art. 12/1 (vroeger art. 11)"):
            with self.subTest(heading=heading):
                self.assertEqual(len(normalise_paragraphs([("x", heading), ("y", "Tekst van het artikel.")])), 1)
        # a sentence that only starts like a heading stays a paragraph of its own
        self.assertEqual(len(normalise_paragraphs([("x", "Art. 4 (vroeger art. 3) wordt opgeheven."), ("y", "Tekst.")])), 2)

    def test_new_article_is_one_added_paragraph_and_a_renumbered_one_is_not_reworded(self):
        result = compare(normalise_paragraphs(self.OLD), normalise_paragraphs(self.NEW))
        self.assertEqual(result.counts, {"equal": 1, "changed": 1, "inserted": 1, "deleted": 0})
        changed = next(r for r in result.rows if r.kind == "changed")
        self.assertTrue(renumbered_only(changed.left_text, changed.right_text))

    def test_renumbered_only_means_the_same_words_under_another_number(self):
        self.assertTrue(renumbered_only("Art. 3 De wet treedt in werking.", "Art. 4 (vroeger art. 3) De wet treedt in wer-king."))
        self.assertTrue(renumbered_only("Art. 3. La loi entre en vigueur.", "Art. 4 (ancien art. 3). La loi entre en vigueur."))
        self.assertFalse(renumbered_only("Art. 3 De wet treedt in werking.", "Art. 4 (vroeger art. 3) De wet treedt niet in werking."))
        self.assertFalse(renumbered_only("In artikel 3 wordt het cijfer 5 vervangen.", "In artikel 4 wordt het cijfer 5 vervangen."))  # a reference inside the text is wording
        self.assertFalse(renumbered_only("De wet treedt in werking.", "De wet treedt in werking!"))

    def test_stored_counts_tell_renumbered_from_reworded(self):
        from .pdf_builder import pdf
        from .test_stagefinder import lines

        adopted = pdf([lines(("PROJET DE LOI", "WETSONTWERP"), ("Texte adopté", "Tekst aangenomen"), ("par la commission", "door de commissie")),
                       lines(("Article 1er", "Artikel 1"), ("La loi règle une matière.", "Deze wet regelt een aangelegenheid."),
                             ("Art. 2 (nouveau)", "Art. 2 (nieuw)"), ("Le ministre décide.", "De minister beslist."),
                             ("Art. 3 (ancien art. 2)", "Art. 3 (vroeger art. 2)"), ("La loi entre en vigueur.", "De wet treedt in werking op 1 januari."))])
        self.load(site(**{"56K0007004": adopted}))
        self.build()
        nl = ChangeSummary.objects.get(language="nl")
        self.assertEqual((nl.unchanged, nl.reworded, nl.renumbered, nl.removed, nl.added), (1, 1, 1, 0, 1))
        self.assertEqual(nl.changed, 1)  # the added article; the renumbered one is not a change of wording
        text = block(self.client.get("/d/56K7/"))
        self.assertIn(count_link("56K7", "d001", "d005", "nl", 1, "of the reworded differ only in their article number", "Dutch"), text)
        self.assertIn("renumbered", text)
        row = self.client.get("/overview/56/").content.decode()
        self.assertIn(count_link("56K7", "d001", "d005", "nl", 1, "of the reworded differ only in their article number", "56K7"), row)


class StoredCountTests(Base):
    def test_command_stores_the_counts_of_the_first_and_last_version_per_language(self):
        self.load()
        out = self.build()
        rows = {r.language: r for r in ChangeSummary.objects.select_related("from_stage", "to_stage")}
        self.assertEqual(sorted(rows), ["fr", "nl"])
        nl, fr = rows["nl"], rows["fr"]
        self.assertEqual((nl.from_stage.key, nl.to_stage.key), ("d001", "d005"))
        self.assertEqual((nl.unchanged, nl.reworded, nl.removed, nl.added, nl.same_by_statement, nl.not_counted), (1, 1, 0, 0, False, ""))
        self.assertEqual((fr.unchanged, fr.reworded, fr.removed, fr.added, fr.same_by_statement, fr.not_counted), (2, 0, 0, 0, False, ""))
        self.assertTrue(nl.engine_version.startswith("diff-") and nl.finder_version.startswith("stagefinder-") and nl.summary_version)
        self.assertIn("1 dossier(s) with two or more versions: 2 row(s) written, 0 already current, 0 not counted", out)
        self.assertIn("0 row(s) written, 2 already current, 0 not counted", self.build())  # a second run writes nothing
        self.assertEqual(ChangeSummary.objects.count(), 2)

    def test_command_makes_no_request_and_writes_a_log(self):
        s = self.load()
        before = list(s.requested)
        with mock.patch("sources.importer.fetch", s):
            out = self.build()
        self.assertEqual(s.requested, before)
        log = sorted((Path(self.archive_dir) / "var" / "bulk").glob("56K-changes-*.jsonl"))[-1]
        self.assertIn(str(log), out)
        self.assertIn('"code": "56K7"', log.read_text(encoding="utf8"))

    def test_latest_version_that_only_points_to_the_earliest_is_a_true_zero(self):
        self.three_dossiers()
        self.build()
        nl = ChangeSummary.objects.get(dossier__number="8", language="nl")
        self.assertEqual((nl.unchanged, nl.reworded, nl.removed, nl.added, nl.same_by_statement, nl.not_counted), (2, 0, 0, 0, True, ""))
        text = block(self.client.get("/d/56K8/"))
        self.assertIn("same text by the document's own statement", text)
        self.assertIn(count_link("56K8", "d001", "d004", "nl", 0, "reworded", "Dutch"), text)
        self.assertNotIn("not been counted", text)

    def test_language_missing_in_one_version_is_stored_with_its_reason(self):
        self.load()
        adopted = TextStage.objects.get(key="d004")
        TextBlock.objects.filter(doc_text__document=adopted.document, language="fr").update(language="nl")
        out = self.build()
        fr = ChangeSummary.objects.get(language="fr")
        self.assertEqual(fr.not_counted, "The two versions have no text in that language.")
        self.assertEqual((fr.unchanged, fr.reworded, fr.removed, fr.added), (0, 0, 0, 0))
        self.assertIn("2 row(s) written, 0 already current, 1 not counted", out)
        self.assertIn("56K7 fr: The two versions have no text in that language.", out)
        self.assertIn('<th scope="row">French</th><td colspan="5">Not counted: The two versions have no text in that language.</td>', block(self.client.get("/d/56K7/")))
        self.assertIn("0 row(s) written, 2 already current, 1 not counted", self.build())  # the reason is current too: nothing is tried again

    def test_counts_are_made_again_after_the_code_or_the_versions_changed(self):
        self.load()
        self.build()
        with mock.patch("legislation.models.SUMMARY_VERSION", "summary-test"):
            self.assertEqual(ChangeSummary.objects.current().count(), 0)
            self.assertIn("have not been counted yet", block(self.client.get("/d/56K7/")))
            self.assertIn("2 row(s) written, 0 already current", self.build())
            self.assertEqual(ChangeSummary.objects.count(), 2)  # replaced, not added
            self.assertEqual(ChangeSummary.objects.current().count(), 2)
        rebuild_detected(Dossier.objects.get())  # the versions are stored again: counts made for the old rows are gone
        self.assertEqual(ChangeSummary.objects.count(), 0)
        self.assertIn("have not been counted yet", block(self.client.get("/d/56K7/")))
        self.assertIn("2 row(s) written", self.build())

    def test_a_count_made_for_other_versions_is_not_shown(self):
        self.load()
        self.build()
        first = TextStage.objects.get(key="d001")
        ChangeSummary.objects.update(to_stage=first)  # as if the row had been made for another pair
        self.assertIn("have not been counted yet", block(self.client.get("/d/56K7/")))
        self.assertIn("2 row(s) written, 0 already current", self.build())

    def test_counts_that_do_not_start_from_the_main_document_say_so(self):
        from .pdf_builder import pdf
        from .test_stagefinder import lines

        self.load(site(**{"56K0007001": pdf([lines(("Scan", "Scan sans texte utile"))])}))  # no version in the main document
        self.build()
        nl = ChangeSummary.objects.select_related("from_stage", "to_stage").get(language="nl")
        self.assertEqual((nl.from_stage.key, nl.to_stage.key, nl.same_by_statement), ("d004", "d005", True))
        self.assertIn("not from the dossier's main document", block(self.client.get("/d/56K7/")))
        self.assertContains(self.client.get("/overview/56/"), "starts from document 004, not from the main document")
        self.assertEqual({f["key"]: f["value"] for f in coverage(56)}["from_main"], 0)

    def test_legislature_without_compared_dossiers_is_reported_and_bad_numbers_are_refused(self):
        self.assertIn("0 dossier(s) with two or more versions", self.build("56"))
        with self.assertRaisesMessage(CommandError, "1-999"):
            self.build("0")

    def test_versions_declared_by_an_editor_are_counted_too(self):
        import_case(compare_case().manifest(), offline=True)
        self.build("55")
        nl = ChangeSummary.objects.get(language="nl")
        self.assertEqual((nl.from_stage.key, nl.to_stage.key, nl.unchanged, nl.reworded, nl.renumbered, nl.removed, nl.added), ("bill", "plenary", 1, 1, 0, 0, 0))
        text = block(self.client.get("/d/55K9999/"))
        self.assertIn("an editor", text)
        self.assertNotIn("found by software", text)
        self.assertNotIn("annexes", text)  # which blocks belong to a version was the editor's choice
        self.assertIn("counts as one removed and one added", text)

    def test_query_for_adopted_texts_agrees_with_the_rule_of_the_text_step(self):
        self.three_dossiers()
        Document.objects.filter(code_raw="56K0009002").update(type_label="Artikelen in 2e lezing aangenomen")
        by_rule = {d.pk for d in Document.objects.all() if is_adopted_text(d)}
        self.assertEqual(set(Document.objects.filter(adopted_text_q()).values_list("pk", flat=True)), by_rule)
        self.assertEqual(len(by_rule), 4)


class DossierBlockTests(Base):
    def test_both_pages_show_the_counts_as_links_with_the_limits_beside_them(self):
        self.load()
        self.build()
        for url in ("/d/56K7/", "/d/56K7/compare/", "/d/56K7/compare/?from=d001&to=d004&lang=fr"):
            with self.subTest(url=url):
                text = block(self.client.get(url))
                self.assertIn("Text changed in the Chamber", text)
                self.assertIn("Text as introduced (document 001)", text)
                self.assertIn("Adopted text (document 005)", text)
                for lang, language, counts in (("nl", "Dutch", (1, 1, 0, 0)), ("fr", "French", (2, 0, 0, 0))):
                    for n, what in zip(counts, ("unchanged", "reworded", "removed", "added"), strict=True):
                        self.assertIn(count_link("56K7", "d001", "d005", lang, n, what, language), text)
                for limit in ("counts as one removed and one added", "runs together what the other sets apart", "footnotes printed at the foot of a page are compared", "annexes are left out",
                              "found by software and not checked by an editor", "do not say who changed it"):
                    self.assertIn(limit, text)
                for banned in ("by members", "by parliament", "against the government", "%", "score", "main document"):
                    self.assertNotIn(banned, text)

    def test_pages_say_when_nothing_is_counted_and_show_no_block_without_two_versions(self):
        self.three_dossiers()
        text = block(self.client.get("/d/56K7/"))
        self.assertIn("have not been counted yet", text)
        self.assertIn("build_change_summary", text)
        self.assertNotIn("<table", text)
        self.assertIn("have not been counted yet", block(self.client.get("/d/56K7/compare/")))
        for url in ("/d/56K9/", "/d/56K9/compare/"):
            self.assertNotContains(self.client.get(url), 'id="text-changed"')

    def test_json_of_the_dossier_carries_the_current_counts(self):
        from releases.export import export_dossier

        self.load()
        self.assertEqual(export_dossier(Dossier.objects.get())["change_summary"], [])
        self.build()
        entries = {e["language"]: e for e in export_dossier(Dossier.objects.get())["change_summary"]}
        self.assertEqual(sorted(entries), ["fr", "nl"])
        nl = entries["nl"]
        self.assertEqual((nl["from"], nl["to"], nl["unchanged"], nl["reworded"], nl["removed"], nl["added"], nl["same_by_statement"], nl["not_counted"]),
                         ("d001", "d005", 1, 1, 0, 0, False, ""))
        self.assertTrue(nl["engine"] and nl["finder"] and nl["summary"] and nl["counted_at"])
        self.assertEqual(self.client.get("/api/v1/dossiers/56K7/").json()["change_summary"][0]["from"], "d001")


class OverviewTests(Base):
    def setUp(self):
        super().setUp()
        self.three_dossiers()
        Document.objects.filter(code_raw="56K0008001").update(type_label=GOVERNMENT)
        self.build()

    def test_coverage_comes_first_and_the_command_prints_the_same_figures(self):
        figures = coverage(56)
        self.assertEqual({f["key"]: f["value"] for f in figures},
                         {"dossiers": 3, "adopted": 2, "compared": 2, "by_software": 2, "by_editor": 0, "from_main": 2,
                          "counted_nl": 2, "counted_fr": 2, "not_counted": 0, "waiting": 0})
        response = self.client.get("/overview/56/")
        text = response.content.decode()
        out = StringIO()
        call_command("coverage", "56", stdout=out)
        for f in figures:
            self.assertIn(f"<dt>{html.escape(f['text'])}</dt><dd>{f['value']}</dd>", text)
            self.assertIn(f"{f['text']}: {f['value']}", out.getvalue())
        self.assertIn("No editor has checked", text)
        self.assertLess(text.index("No editor has checked"), text.index("<table"))
        self.assertLess(text.index("<dd>3</dd>"), text.index("<table"))
        for banned in ("by members", "by parliament", "against the government", "score", "ranking"):
            self.assertNotIn(banned, text)

    def test_coverage_counts_what_waits_for_the_command(self):
        ChangeSummary.objects.filter(dossier__number="8").delete()
        by_key = {f["key"]: f["value"] for f in coverage(56)}
        self.assertEqual((by_key["compared"], by_key["counted_nl"], by_key["waiting"]), (2, 1, 1))

    def test_table_lists_each_compared_dossier_with_type_committee_amendments_and_counts(self):
        text = self.client.get("/overview/56/").content.decode()
        self.assertLess(text.index("/d/56K8/"), text.index("/d/56K7/"))  # by dossier number, newest first: no order of merit
        self.assertNotIn('href="/d/56K9/"', text)
        row = text[text.index('<tr id="d56K7"'):]
        row = row[:row.index("</tr>")]
        for part in (MEMBER, "member bill", "GRONDWET (OPENBAAR)", '<td class="num">1</td>', "001 → 005",
                     "found by software, not checked by an editor",
                     count_link("56K7", "d001", "d005", "nl", 1, "unchanged", "56K7"), count_link("56K7", "d001", "d005", "nl", 1, "reworded", "56K7"),
                     count_link("56K7", "d001", "d005", "nl", 0, "removed", "56K7"), count_link("56K7", "d001", "d005", "nl", 0, "added", "56K7")):
            self.assertIn(part, row)
        other = text[text.index('<tr id="d56K8"'):]
        self.assertIn("government bill", other[:other.index("</tr>")])
        self.assertIn("same text by statement of the document", other[:other.index("</tr>")])

    def test_filter_by_type_language_and_sort_by_changed_paragraphs(self):
        only = self.client.get("/overview/56/", {"type": GOVERNMENT}).content.decode()
        self.assertIn('<tr id="d56K8"', only)
        self.assertNotIn('<tr id="d56K7"', only)
        self.assertIn("1 of 2 compared dossiers", only)
        by_change = self.client.get("/overview/56/", {"sort": "changed"}).content.decode()
        self.assertLess(by_change.index('<tr id="d56K7"'), by_change.index('<tr id="d56K8"'))
        french = self.client.get("/overview/56/", {"lang": "fr"}).content.decode()
        self.assertIn(count_link("56K7", "d001", "d005", "fr", 2, "unchanged", "56K7"), french)
        self.assertIn("No compared dossier", self.client.get("/overview/56/", {"type": "BEGROTING - KAMER"}).content.decode())

    def test_unknown_sort_language_and_legislature_are_refused(self):
        self.assertEqual(self.client.get("/overview/56/", {"sort": "best"}).status_code, 400)
        self.assertEqual(self.client.get("/overview/56/", {"lang": "de"}).status_code, 400)
        self.assertEqual(self.client.get("/overview/57/").status_code, 404)

    def test_table_is_paged_and_keeps_the_choices(self):
        with mock.patch("reader.overview.PER_PAGE", 1):
            first = self.client.get("/overview/56/", {"sort": "changed", "lang": "fr"}).content.decode()
            self.assertIn("Page 1 of 2", first)
            self.assertIn('href="?lang=fr&amp;sort=changed&amp;page=2#compared"', first)
            second = self.client.get("/overview/56/", {"sort": "changed", "lang": "fr", "page": "2"}).content.decode()
            self.assertIn("Page 2 of 2", second)
            self.assertNotEqual('<tr id="d56K7"' in first, '<tr id="d56K7"' in second)

    def test_outdated_counts_are_left_out_of_the_table(self):
        with mock.patch("legislation.models.SUMMARY_VERSION", "summary-test"):
            text = self.client.get("/overview/56/").content.decode()
        self.assertNotIn('<tr id="d56K7"', text)
        self.assertIn("No compared dossier", text)

    def test_start_page_links_to_the_overview(self):
        self.assertContains(self.client.get("/"), 'href="/overview/56/"')


def make(number, status, kind, submitted=None, days=None, law=None, gazette=None, legislature=56):
    """A dossier as the page step stores it, without going through a page: these tests are about counting."""
    snap = SourceSnapshot.objects.create(url=f"https://www.dekamer.be/flwb/html/{legislature}/N/x{number}.html", kind="dossier-fiche", sha256=f"{number:064d}",
                                         content_sha256=f"{number:064d}", retrieved_at=timezone.now(), byte_length=1, origin="offline")
    d = Dossier.objects.create(jurisdiction="BE", chamber="K", legislature=legislature, number=str(number), title=f"Dossier {number}",
                               status_labels=status, submitted_on=submitted, law_dated_on=law, gazette_published_on=gazette,
                               chamber_vote_on=submitted + timedelta(days=days) if days is not None else None, latest_snapshot=snap)
    Document.objects.create(dossier=d, code_raw=f"{legislature}K{number:04d}001", body="K", number="001", is_main=True, type_label=kind, snapshot=snap)
    return d


class WhereBillsStopTests(BulkTextBase):
    def setUp(self):
        super().setUp()
        day = date(2025, 1, 6)
        make(1, ["HANGEND KAMER"], MEMBER, day)
        make(2, ["HANGEND KAMER"], MEMBER)
        make(3, ["HANGEND KAMER"], GOVERNMENT, day)
        for n, days in ((4, 10), (5, 60), (6, 20)):
            make(n, ["AANGENOMEN KAMER"], GOVERNMENT, day, days, law=day + timedelta(days=90), gazette=day + timedelta(days=99) if n == 4 else None)
        make(7, ["AANGENOMEN KAMER", "BEEINDIGD SENAAT"], MEMBER, day, 30)
        make(8, [], "VERSLAG - KAMER", day, -18)
        make(9, ["HANGEND KAMER"], MEMBER, day, legislature=55)  # another legislature: never counted here

    def table(self):
        text = self.client.get("/overview/56/").content.decode()
        start = text.index('<table id="stop"')
        return text[start:text.index("</table>", start)]

    def test_dossiers_are_counted_by_printed_status_and_type(self):
        table = self.table()
        for part in ("HANGEND KAMER", "AANGENOMEN KAMER + BEEINDIGD SENAAT", "no status printed", "VERSLAG - KAMER", "all types"):
            self.assertIn(part, table)
        self.assertLess(table.index("AANGENOMEN KAMER + BEEINDIGD SENAAT"), table.index("no status printed"))

    def test_median_days_from_submission_to_chamber_vote(self):
        table = self.table()
        row = table[table.index('data-group="AANGENOMEN KAMER|WETSONTWERP - KAMER"'):]
        row = row[:row.index("</tr>")]
        self.assertIn("20 days", row)
        self.assertIn(">3<", row)
        pending = table[table.index('data-group="HANGEND KAMER|WETSVOORSTEL - KAMER"'):]
        self.assertIn("–", pending[:pending.index("</tr>")])  # no dossier with both dates: no median
        page_text = self.client.get("/overview/56/").content.decode()
        self.assertIn("dated before the submission date", page_text)
        self.assertIn('<a href="/d/56K8/">56K8</a>', page_text)

    def test_every_count_opens_exactly_the_dossiers_counted(self):
        links = re.findall(r'<a href="(/\?[^"]+)">(\d+)<', self.table())
        self.assertGreater(len(links), 20)
        for href, shown in links:
            with self.subTest(href=href):
                response = self.client.get(html.unescape(href))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context["found"], int(shown))

    def test_start_page_filters_by_status_type_and_dates_and_says_so(self):
        response = self.client.get("/", {"legislature": "56", "status": "HANGEND KAMER", "type": MEMBER})
        self.assertEqual(response.context["found"], 2)
        self.assertContains(response, "status printed on the dossier page: HANGEND KAMER")
        self.assertContains(response, "main document printed as WETSVOORSTEL - KAMER")
        self.assertEqual(self.client.get("/", {"status": "HANGEND KAMER"}).context["found"], 4)  # also the one of legislature 55
        both = self.client.get("/", {"status": ["AANGENOMEN KAMER", "BEEINDIGD SENAAT"]})
        self.assertEqual([d.number for d in both.context["page"]], ["7"])
        self.assertEqual(self.client.get("/", {"status": "AANGENOMEN KAMER"}).context["found"], 3)  # the combined label is another status
        none = self.client.get("/", {"status": "-"})
        self.assertEqual([d.number for d in none.context["page"]], ["8"])
        self.assertContains(none, "no status printed on the dossier page")
        dated = self.client.get("/", {"legislature": "56", "has": ["submitted", "chamber_vote"]})
        self.assertEqual(dated.context["found"], 5)
        self.assertContains(dated, "with a submission date and a Chamber vote date")
        self.assertEqual(self.client.get("/", {"has": "gazette"}).context["found"], 1)
        self.assertEqual(self.client.get("/", {"type": "VERSLAG - KAMER"}).context["found"], 1)

    def test_filters_survive_paging_and_a_new_search(self):
        with mock.patch("reader.views.PER_PAGE", 1):
            text = self.client.get("/", {"status": "HANGEND KAMER", "type": MEMBER, "has": "submitted"}).content.decode()
        self.assertIn("status=HANGEND+KAMER", text)
        self.assertIn("type=WETSVOORSTEL+-+KAMER", text)
        self.assertIn("has=submitted", text)
        self.assertIn('<input type="hidden" name="status" value="HANGEND KAMER">', text)
        self.assertIn('<input type="hidden" name="type" value="WETSVOORSTEL - KAMER">', text)

    def test_unknown_or_oversized_filter_values_are_refused(self):
        self.assertEqual(self.client.get("/", {"has": "senate"}).status_code, 400)
        self.assertEqual(self.client.get("/", {"status": ["A"] * 9}).status_code, 400)
        self.assertEqual(self.client.get("/", {"type": "X" * 300}).status_code, 400)
        self.assertEqual(self.client.get("/", {"status": "NOOIT GEDRUKT"}).context["found"], 0)  # a status no page prints matches nothing


class SampleTests(BulkTextBase):
    def setUp(self):
        super().setUp()
        from legislation.models import code_versions

        self.out = Path(tempfile.mkdtemp()) / "checklist.md"
        kinds = [GOVERNMENT] * 30 + [MEMBER] * 8 + ["VOORSTEL VAN RESOLUTIE - KAMER"] * 2
        for n, kind in enumerate(kinds, start=101):
            d = make(n, ["AANGENOMEN KAMER"], kind)
            doc = d.documents.get()
            a, b = (TextStage.objects.create(dossier=d, key=key, order=i, label=key, document=doc, from_anchor="p1-1", to_anchor="p1-2",
                                             origin="detected", finder_version="stagefinder-test") for i, key in enumerate(("d001", "d002")))
            for lang in ("nl", "fr"):
                ChangeSummary.objects.create(dossier=d, language=lang, from_stage=a, to_stage=b, unchanged=n, reworded=2, removed=1, added=3,
                                             computed_at=timezone.now(), **code_versions())

    def run_command(self, *args):
        out = StringIO()
        call_command("sample_comparisons", "56", "--out", str(self.out), *args, stdout=out)
        return out.getvalue()

    def test_sample_is_spread_over_the_types_in_proportion(self):
        picked = draw_sample(56, 20, "2026")
        self.assertEqual(len(picked), 20)
        kinds = [p["type"] for p in picked]
        self.assertEqual((kinds.count(GOVERNMENT), kinds.count(MEMBER), kinds.count("VOORSTEL VAN RESOLUTIE - KAMER")), (15, 4, 1))
        self.assertEqual(len(draw_sample(56, 100, "2026")), 40)  # never more than there are

    def test_same_seed_same_dossiers_and_another_seed_another_draw(self):
        codes = [p["code"] for p in draw_sample(56, 20, "2026")]
        self.assertEqual(codes, [p["code"] for p in draw_sample(56, 20, "2026")])
        self.assertNotEqual(codes, [p["code"] for p in draw_sample(56, 20, "7")])

    def test_checklist_names_dossier_address_and_counts_and_is_never_overwritten(self):
        out = self.run_command("--size", "20", "--base-url", "http://localhost:8000")
        text = self.out.read_text(encoding="utf8")
        first = draw_sample(56, 20, "2026")[0]
        self.assertIn(f"http://localhost:8000/d/{first['code']}/compare/?from=d001&to=d002&lang=nl", text)
        self.assertIn(f"{first['nl'].unchanged} unchanged, 2 reworded (of which 0 only renumbered), 1 removed, 3 added", text)
        self.assertEqual(text.count("\n## "), 20)
        self.assertIn("20 of 40", out)
        self.assertIn(str(self.out), out)
        with self.assertRaisesMessage(CommandError, "already exists"):
            self.run_command()
        self.assertEqual(self.out.read_text(encoding="utf8"), text)

    def test_only_comparisons_found_by_software_with_current_counts_are_drawn(self):
        TextStage.objects.filter(dossier__number="101").update(origin="editor")
        ChangeSummary.objects.filter(dossier__number="102").update(summary_version="older")
        codes = {p["code"] for p in draw_sample(56, 100, "2026")}
        self.assertEqual(len(codes), 38)
        self.assertFalse({"56K101", "56K102"} & codes)

    def test_missing_folder_or_nothing_to_draw_stops_the_command(self):
        with self.assertRaisesMessage(CommandError, "does not exist"):
            call_command("sample_comparisons", "56", "--out", str(self.out.parent / "nowhere" / "x.md"), stdout=StringIO())
        with self.assertRaisesMessage(CommandError, "no comparison"):
            call_command("sample_comparisons", "57", "--out", str(self.out), stdout=StringIO())
        self.assertFalse(self.out.exists())
