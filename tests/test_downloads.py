import csv
import html
import io
import re

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings

from legislation.models import TextBlock, TextStage
from proceedings.models import Ballot, Decision
from releases.datasets import TABLES, editor_case_ids, safe_cell
from sources.bulk import holds_editor_records
from sources.importer import import_case
from sources.models import Document, Dossier

from .test_compare import case as compare_case
from .test_import_and_reader import ImportBase
from .test_stagefinder import BulkTextBase, site
from .test_votes import case as votes_case


def rows_of(response) -> list[dict]:
    """The CSV of a streamed answer, read the way a researcher's tool would."""
    text = b"".join(response.streaming_content).decode("utf-8")
    return list(csv.DictReader(io.StringIO(text, newline="")))


class CellTests(SimpleTestCase):
    def test_cells_cannot_start_a_formula(self):
        for start in "=+-@\t\r":
            self.assertEqual(safe_cell(start + "SUM(A1)"), "'" + start + "SUM(A1)")
        self.assertEqual(safe_cell("De wet = de wet"), "De wet = de wet")  # only the first character matters to a spreadsheet
        self.assertEqual(safe_cell(""), "")
        self.assertEqual((safe_cell(-3), safe_cell("-3")), ("-3", "'-3"))  # a number is no text; text that looks like one is guarded

    def test_values_are_written_as_text_iso_dates_and_true_false(self):
        from datetime import date, datetime, timezone

        self.assertEqual([safe_cell(v) for v in (None, True, False, 12, date(2024, 5, 2), datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc))],
                         ["", "true", "false", "12", "2024-05-02", "2026-12-02T10:00:00+00:00"])

    def test_every_table_has_the_source_and_origin_columns(self):
        self.assertEqual([t.name for t in TABLES], ["dossiers", "documents", "text_versions", "amendments", "roll_calls", "votes", "ballots", "roster", "register_lines", "cross_checks", "passages", "committee_votes", "paragraphs"])
        for table in TABLES:
            names = [c.name for c in table.columns]
            self.assertEqual(len(names), len(set(names)), table.name)
            for needed in ("origin", "source_url", "source_sha256", "source_retrieved_at"):
                self.assertIn(needed, names, table.name)
            self.assertTrue(all(c.description.strip() for c in table.columns), table.name)

    def test_licence_setting_is_checked(self):
        from parliamentgit.settings import data_licence

        self.assertEqual(data_licence("", ""), ("", ""))
        self.assertEqual(data_licence(" CC BY 4.0 ", "https://creativecommons.org/licenses/by/4.0/"), ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"))
        for name, url in (("", "https://creativecommons.org/licenses/by/4.0/"), ("CC BY 4.0", "http://creativecommons.org/"), ("CC BY 4.0", "javascript:alert(1)")):
            with self.assertRaises(ImproperlyConfigured):
                data_licence(name, url)

    def test_licence_is_cc_by_unless_the_deployment_says_otherwise(self):
        from parliamentgit.settings import data_licence_setting

        cc_by = ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/")
        self.assertEqual(data_licence_setting({}), cc_by)
        self.assertEqual(data_licence_setting({"DATA_LICENCE_NAME": "CC BY 4.0", "DATA_LICENCE_URL": cc_by[1]}), cc_by)
        self.assertEqual(data_licence_setting({"DATA_LICENCE_NAME": ""}), ("", ""), "an empty name says that none is chosen")
        self.assertEqual(data_licence_setting({"DATA_LICENCE_NAME": "CC0 1.0"}), ("CC0 1.0", ""), "another licence does not inherit the address")
        with self.assertRaisesMessage(ImproperlyConfigured, "DATA_LICENCE_URL is set without DATA_LICENCE_NAME"):
            data_licence_setting({"DATA_LICENCE_URL": cc_by[1]})

    def test_the_running_settings_name_cc_by_when_the_environment_names_nothing(self):
        import os

        from django.conf import settings

        if "DATA_LICENCE_NAME" not in os.environ and "DATA_LICENCE_URL" not in os.environ:
            self.assertEqual((settings.DATA_LICENCE_NAME, settings.DATA_LICENCE_URL), ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"))


@override_settings(DISCUSSION_SHOWN=True)  # every file offered; tests/test_discussion.py checks what the switch leaves out
class DownloadTests(ImportBase):
    def setUp(self):
        super().setUp()
        import_case(compare_case().manifest(), offline=True)

    def test_page_prints_the_dictionary_the_files_are_made_from(self):
        response = self.client.get("/downloads/")
        self.assertEqual(response.status_code, 200)
        page = response.content.decode()
        for table in TABLES:
            link = f'href="/downloads/{table.name}.csv' if not table.per_dossier else f'action="/downloads/{table.name}.csv"'
            self.assertIn(link, page, table.name)
            section = page.split(f'id="dict-{table.name}"')[1].split("</table>")[0]
            self.assertEqual(re.findall(r"<tr><td>([a-z_0-9]+)</td>", section), [c.name for c in table.columns], table.name)
            for column in table.columns:
                self.assertIn(html.escape(column.description), section, f"{table.name}.{column.name}")
        self.assertIn("Official acts carry no copyright in Belgium", page)
        self.assertIn("leading apostrophe", page)
        self.assertNotIn("<script", page)
        self.assertContains(self.client.get("/"), '<a href="/downloads/">Data and downloads</a>')

    def test_header_is_the_dictionary_and_rows_carry_their_source(self):
        for table in TABLES:
            if table.per_dossier:
                continue
            with self.subTest(table=table.name):
                response = self.client.get(f"/downloads/{table.name}.csv")
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.streaming)
                self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
                self.assertIn(f'filename="belgianlawdiff-{table.name}.csv"', response["Content-Disposition"])
                text = b"".join(response.streaming_content).decode("utf-8")
                self.assertEqual(next(csv.reader(io.StringIO(text, newline=""))), [c.name for c in table.columns])
                self.assertEqual(self.client.post(f"/downloads/{table.name}.csv").status_code, 405)
        dossier = Dossier.objects.get()
        (row,) = rows_of(self.client.get("/downloads/dossiers.csv"))
        self.assertEqual((row["dossier"], row["title"], row["chamber_vote_on"], row["origin"], row["editor_case"]),
                         ("55K9999", dossier.title, "2024-05-02", "software", "true"))
        self.assertEqual((row["source_url"], row["source_sha256"], row["source_retrieved_at"]),
                         (dossier.latest_snapshot.url, dossier.latest_snapshot.sha256, "2026-12-01T10:00:00+00:00"))
        documents = rows_of(self.client.get("/downloads/documents.csv"))
        self.assertEqual(len(documents), Document.objects.count())
        first = next(d for d in documents if d["document"] == "55K9999001")
        pdf = Document.objects.get(code_raw="55K9999001").text.snapshot
        self.assertEqual((first["text_source_url"], first["text_source_sha256"], first["source_sha256"], first["origin"], first["text_pages"]),
                         (pdf.url, pdf.sha256, dossier.latest_snapshot.sha256, "software", "1"))
        self.assertTrue(all(len(d["source_sha256"]) == 64 and d["source_url"].startswith("https://www.dekamer.be/") for d in documents))
        printed = {d["document"]: d["authors_printed"] for d in documents}
        for doc in Document.objects.prefetch_related("authors"):
            self.assertEqual(printed[doc.code_raw], " | ".join(a.printed for a in doc.authors.all()))
        self.assertTrue(any(" | " in v for v in printed.values()))  # a document with more than one author line

    def test_declared_versions_are_the_editors(self):
        versions = rows_of(self.client.get("/downloads/text_versions.csv"))
        self.assertEqual([(v["dossier"], v["key"], v["origin"], v["finder_version"], v["same_as"], v["text_in_document"]) for v in versions],
                         [("55K9999", "bill", "editor", "", "", "55K9999001"), ("55K9999", "committee", "editor", "", "", "55K9999002"),
                          ("55K9999", "plenary", "editor", "", "committee", "55K9999002")])
        pointer = TextStage.objects.get(key="plenary").document.text.snapshot
        self.assertEqual((versions[2]["document"], versions[2]["source_sha256"]), ("55K9999003", pointer.sha256))  # the document that makes the statement

    def test_a_title_cannot_start_a_formula(self):
        Dossier.objects.update(title='=HYPERLINK("https://evil.example","x")')
        (row,) = rows_of(self.client.get("/downloads/dossiers.csv"))
        self.assertEqual(row["title"], '\'=HYPERLINK("https://evil.example","x")')

    def test_paragraphs_of_one_dossier(self):
        response = self.client.get("/downloads/paragraphs.csv?dossier=55K9999")
        self.assertTrue(response.streaming)
        self.assertIn('filename="belgianlawdiff-paragraphs-55K9999.csv"', response["Content-Disposition"])
        rows = rows_of(response)
        self.assertEqual(len(rows), TextBlock.objects.count())
        block = TextBlock.objects.filter(doc_text__document__number="002", text__contains="\n").first()
        row = next(r for r in rows if (r["document"], r["anchor"]) == ("55K9999002", block.anchor))
        self.assertEqual((row["text"], row["page"], row["language"], row["origin"], row["source_sha256"]),
                         (block.text, str(block.page), block.language, "software", block.doc_text.snapshot.sha256))  # printed lines kept
        for url, status in (("/downloads/paragraphs.csv", 400), ("/downloads/paragraphs.csv?dossier=", 400), ("/downloads/paragraphs.csv?dossier=x", 400),
                            ("/downloads/paragraphs.csv?dossier=55K1", 404), ("/downloads/paragraphs.csv?dossier=55K9999&all=1", 400),
                            ("/downloads/dossiers.csv?legislature=55", 400), ("/downloads/members.csv", 404), ("/downloads/?x=1", 400)):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, status)
        self.assertContains(self.client.get("/downloads/paragraphs.csv"), "?dossier=", status_code=400)

    def test_a_dossier_code_with_anything_after_it_is_refused(self):
        """A line end after the code must not reach the name of the file in the answer's header."""
        for code in ("55K9999%0A", "55K9999%0D%0A", "%0A55K9999", "55K9999%20", "٥٥K9999"):
            with self.subTest(code=code):
                response = self.client.get(f"/downloads/paragraphs.csv?dossier={code}")
                self.assertEqual(response.status_code, 400)
                self.assertIn("?dossier=", response.content.decode())
        self.assertEqual(self.client.get("/downloads/paragraphs.csv?dossier=55K09999")["Content-Disposition"],
                         'attachment; filename="belgianlawdiff-paragraphs-55K9999.csv"')  # named by the stored code, not by the address

    def test_licence_named_by_the_publisher_is_shown(self):
        with override_settings(DATA_LICENCE_NAME="CC BY 4.0", DATA_LICENCE_URL="https://creativecommons.org/licenses/by/4.0/"):
            page = self.client.get("/downloads/").content.decode()
        self.assertIn('<a href="https://creativecommons.org/licenses/by/4.0/" rel="license">CC BY 4.0</a>', page)
        self.assertNotIn("licence not yet chosen", page)
        self.assertIn("It covers these files, the JSON interface, the feeds and the data dictionary below", page)
        with override_settings(DATA_LICENCE_NAME="", DATA_LICENCE_URL=""):
            self.assertContains(self.client.get("/downloads/"), "licence not yet chosen by the publisher")
        with override_settings(DATA_LICENCE_NAME="CC0 1.0", DATA_LICENCE_URL=""):
            self.assertContains(self.client.get("/downloads/"), "<strong>CC0 1.0</strong>")

    def test_batch_test_for_an_editors_case_agrees_with_the_importer(self):
        cases = editor_case_ids()
        for dossier in Dossier.objects.all():
            self.assertEqual(dossier.pk in cases, holds_editor_records(dossier))
        self.assertEqual(len(cases), 1)


class VoteDownloadTests(ImportBase):
    def test_roll_calls_and_ballots(self):
        import_case(votes_case().manifest(), offline=True)
        calls = rows_of(self.client.get("/downloads/roll_calls.csv"))
        self.assertEqual(len(calls), Decision.objects.filter(roll_call__isnull=False).count())
        self.assertEqual([(c["dossier"], c["sitting"], c["held_on"], c["vote"], c["decision_kind"], c["yes"], c["no"], c["abstain"], c["totals_agree"]) for c in calls],
                         [("55K9999", "77", "2024-05-02", "1", "roll-call", "3", "2", "1", "true"), ("55K9999", "77", "2024-05-02", "1", "carried-over", "3", "2", "1", "true"),
                          ("55K9999", "77", "2024-05-02", "2", "roll-call", "5", "0", "1", "true")])
        self.assertEqual([(c["editor_link_amendment_document"], c["editor_link_amendment_number"], c["editor_link_whole_text"]) for c in calls],
                         [("55K9999003", "1", "false"), ("", "", "false"), ("", "", "true")])
        self.assertEqual({c["origin"] for c in calls}, {"software"})
        self.assertIn("verworpen", calls[0]["outcome_nl"])
        ballots = rows_of(self.client.get("/downloads/ballots.csv"))
        self.assertEqual(len(ballots), Ballot.objects.count())
        self.assertIn(("77", "1", "Tester Cor", "no"), [(b["sitting"], b["vote"], b["name_printed"], b["choice"]) for b in ballots])
        self.assertEqual({b["source_url"] for b in ballots}, {"https://www.dekamer.be/doc/PCRI/html/55/ip077x.html"})
        self.assertEqual({len(b["source_sha256"]) for b in ballots}, {64})


class BulkDownloadTests(BulkTextBase):
    def test_versions_found_by_software_say_so(self):
        s = site()
        self.read_pages(s)
        self.texts(s)
        versions = rows_of(self.client.get("/downloads/text_versions.csv"))
        self.assertEqual([(v["key"], v["origin"]) for v in versions], [("d001", "software"), ("d004", "software"), ("d005", "software")])
        self.assertTrue(all(v["finder_version"].startswith("stagefinder-") for v in versions))
        (dossier,) = rows_of(self.client.get("/downloads/dossiers.csv"))
        self.assertEqual((dossier["editor_case"], dossier["origin"]), ("false", "software"))

    def test_change_between_versions_found_by_software_is_cited_as_such(self):
        s = site()
        self.read_pages(s)
        self.texts(s)
        page = self.client.get("/d/56K7/compare/?lang=nl").content.decode()
        change = html.unescape(re.search(r'href="(/d/56K7/compare/change/[^"]+)"', page).group(1))
        text = html.unescape(self.client.get(change).content.decode())
        for words in ("The versions compared were found by software and not checked by an editor. Official source:",
                      "De vergeleken versies zijn door software gevonden en niet door een redacteur nagekeken.",
                      "Les versions comparées ont été trouvées par un logiciel et n'ont pas été vérifiées par un rédacteur."):
            self.assertIn(words, text)
        self.assertEqual(text.count("found by software and not checked by an editor. Official source:"), 1)
        self.assertGreaterEqual(text.count("The versions compared were found by software and not checked by an editor."), 3)  # sentence, BibTeX, CSL-JSON
