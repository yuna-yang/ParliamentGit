import io
import tempfile
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from sources import archive
from sources.importer import ImportErrorReport, import_case
from sources.manifest import load_manifest
from sources.models import Document, Dossier, SourceSnapshot

from .fiche_builder import author_row_b, fiche, sub_doc

TOML = """
[case]
jurisdiction = "BE"
chamber = "K"
legislature = 55
dossier = "9999"
[[source]]
kind = "dossier-fiche"
language = "nl"
url = "https://www.dekamer.be/flwb/html/55/N/55K9999.html"
file = "page.html"
[expect]
document_count = 3
[[expect.document]]
number = "003"
type_label = "AMENDEMENT"
authors = ["Tester", "Mock"]
"""


class CaseTestBase(TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.archive_dir = Path(tempfile.mkdtemp())
        self.override = override_settings(SOURCE_ARCHIVE_DIR=self.archive_dir)
        self.override.enable()
        self.addCleanup(self.override.disable)
        (self.dir / "m.toml").write_text(TOML, encoding="utf8")
        self.page = self.dir / "page.html"
        self.page.write_bytes(fiche())
        self.manifest_path = self.dir / "m.toml"

    def run_import(self):
        return import_case(load_manifest(self.manifest_path), offline=True)


class ImportTests(CaseTestBase):
    def test_import_twice_is_idempotent(self):
        r1 = self.run_import()
        r2 = self.run_import()
        self.assertEqual((r1.snapshots_created, r2.snapshots_created, r2.snapshots_reused), (1, 0, 1))
        self.assertEqual(SourceSnapshot.objects.count(), 1)
        self.assertEqual(Dossier.objects.count(), 1)
        self.assertEqual(Document.objects.filter(body="K").count(), 3)
        self.assertEqual(Document.objects.get(number="003").authors.count(), 2)

    def test_archive_holds_exact_bytes(self):
        self.run_import()
        snap = SourceSnapshot.objects.get()
        self.assertEqual(archive.archive_path(snap.sha256).read_bytes(), self.page.read_bytes())
        self.assertEqual(snap.byte_length, len(self.page.read_bytes()))

    def test_changed_bytes_add_snapshot_and_keep_old(self):
        self.run_import()
        first = SourceSnapshot.objects.get()
        self.page.write_bytes(fiche(subdocs=[sub_doc("002", "VERSLAG", "04/04/2024", "04/04/2024", [author_row_b("Ann, Example", "cd&v")])]))
        r = self.run_import()
        self.assertEqual(SourceSnapshot.objects.count(), 2)
        self.assertTrue(SourceSnapshot.objects.filter(pk=first.pk).exists())
        self.assertEqual(Document.objects.filter(body="K").count(), 2)  # 003 no longer listed
        self.assertTrue(r.messages)
        self.assertEqual(Dossier.objects.get().latest_snapshot.sha256 != first.sha256, True)

    def test_snapshot_is_immutable(self):
        self.run_import()
        snap = SourceSnapshot.objects.get()
        snap.content_type = "x"
        with self.assertRaises(ValueError):
            snap.save()
        with self.assertRaises(ValueError):
            snap.delete()

    def test_malformed_page_changes_no_dossier_rows_but_keeps_evidence(self):
        self.run_import()
        before = list(Document.objects.values_list("pk", "type_label"))
        self.page.write_bytes(fiche(voted="garbage"))
        with self.assertRaisesMessage(ImportErrorReport, "dd/mm/yyyy"):
            self.run_import()
        self.assertEqual(list(Document.objects.values_list("pk", "type_label")), before)
        self.assertEqual(SourceSnapshot.objects.count(), 2)  # failed evidence retained

    def test_page_of_other_dossier_is_refused(self):
        self.page.write_bytes(fiche(code="55K1234", dossier="1234", subdocs=[sub_doc("002", "VERSLAG", "04/04/2024", "04/04/2024", dossier="1234")]))
        with self.assertRaisesMessage(ImportErrorReport, "manifest says 55K9999"):
            self.run_import()
        self.assertEqual(Dossier.objects.count(), 0)

    def test_offline_without_file(self):
        (self.dir / "m.toml").write_text(TOML.replace('file = "page.html"\n', ""), encoding="utf8")
        with self.assertRaisesMessage(ImportErrorReport, "'file'"):
            self.run_import()

    def test_missing_offline_file(self):
        self.page.unlink()
        with self.assertRaisesMessage(ImportErrorReport, "cannot read"):
            self.run_import()


class SharedPolicyTests(CaseTestBase):
    def test_all_sources_of_a_live_import_share_one_fetch_policy(self):
        from unittest import mock

        from sources.fetch import Fetched

        two = TOML.replace('file = "page.html"\n', "") + """
[[source]]
kind = "dossier-fiche"
language = "nl"
url = "https://www.dekamer.be/flwb/html/55/N/55K9999b.html"
"""
        (self.dir / "m.toml").write_text(two, encoding="utf8")
        seen = []

        def fake_fetch(url, policy=None):
            seen.append(policy)
            return Fetched(body=self.page.read_bytes(), content_type="text/html", charset="iso-8859-1", final_url=url)

        with mock.patch("sources.importer.fetch", fake_fetch):
            import_case(load_manifest(self.manifest_path), offline=False)
        self.assertEqual(len(seen), 2)
        self.assertIsNotNone(seen[0])
        self.assertIs(seen[0], seen[1])


class CommandTests(CaseTestBase):
    def call(self, name, *args):
        out = io.StringIO()
        call_command(name, *args, stdout=out)
        return out.getvalue()

    def test_import_and_check_pass(self):
        self.assertIn("55K9999: 3 documents", self.call("import_case", str(self.manifest_path), "--offline"))
        self.assertIn("all expectations met", self.call("check_case", str(self.manifest_path)))

    def test_check_fails_listing_every_mismatch(self):
        self.call("import_case", str(self.manifest_path), "--offline")
        (self.dir / "m.toml").write_text(TOML.replace("document_count = 3", "document_count = 5").replace('"Mock"', '"Nobody"'), encoding="utf8")
        with self.assertRaises(CommandError) as ctx:
            self.call("check_case", str(self.manifest_path))
        msg = str(ctx.exception)
        self.assertIn("expected 5 Chamber documents, found 3", msg)
        self.assertIn("Nobody", msg)

    def test_check_before_import(self):
        with self.assertRaisesMessage(CommandError, "not imported"):
            self.call("check_case", str(self.manifest_path))

    def test_bad_case_argument(self):
        with self.assertRaisesMessage(CommandError, "neither a dossier code"):
            self.call("check_case", "../../etc/passwd")


class ReaderTests(CaseTestBase):
    def setUp(self):
        super().setUp()
        self.run_import()

    def test_overview_lists_documents_in_filing_order_with_official_links(self):
        resp = self.client.get("/d/55K9999/")
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode()
        self.assertLess(html.index("55K9999001"), html.index("55K9999002"))
        self.assertLess(html.index("55K9999002"), html.index("55K9999003"))
        self.assertIn('href="https://www.dekamer.be/FLWB/PDF/55/9999/55K9999003.pdf"', html)
        self.assertIn("Cor, Tester (Open Vld)", html)
        self.assertIn("APRÈS RAPPORT / NA VERSLAG", html)  # accents survive the whole path
        self.assertIn("Sénat/Senaat", html)
        self.assertIn(SourceSnapshot.objects.get().sha256[:12], html)
        self.assertIn("snapshot " + SourceSnapshot.objects.get().sha256[:8], html)  # per-document provenance

    def test_no_stance_wording(self):
        html = self.client.get("/d/55K9999/").content.decode().lower()
        for word in ("supports", "opposes", "influence"):
            self.assertNotIn(word, html)
        self.assertIn("does not show how that person voted", html)

    def test_unknown_dossier_404_plain(self):
        resp = self.client.get("/d/55K0001/")
        self.assertEqual(resp.status_code, 404)
        self.assertNotIn(b"Traceback", resp.content)

    def test_malformed_code_does_not_route(self):
        self.assertEqual(self.client.get("/d/..%2Fetc/").status_code, 404)

    def test_hostile_title_is_escaped(self):
        d = Dossier.objects.get()
        d.title = "<script>alert(1)</script>"
        d.save()
        html = self.client.get("/d/55K9999/").content.decode()
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_unapproved_link_host_is_not_linked(self):
        Document.objects.filter(number="003").update(pdf_url="https://evil.example/x.pdf")
        html = self.client.get("/d/55K9999/").content.decode()
        self.assertNotIn("evil.example", html)
