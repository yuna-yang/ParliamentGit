import shutil
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from sources import archive
from sources.fetch import FetchPolicy
from sources.importer import ImportErrorReport, import_case
from sources.manifest import load_manifest
from sources.models import Document, Dossier, ImmutableError, ImportRun, SourceSnapshot

from .fiche_builder import author_row_b, fiche, sub_doc

F5 = b'<script id="f5_cspm">(function(){var token="%s";})();</script>'


class CaseDir:
    """A temporary manifest + saved page, like an editor would prepare."""

    def __init__(self, page: bytes, expect: str = "", dossier="9999"):
        self.root = Path(tempfile.mkdtemp())
        self.page = self.root / "page.html"
        self.page.write_bytes(page)
        self.manifest_path = self.root / "case.toml"
        self.manifest_path.write_text(
            f"""
[case]
jurisdiction = "BE"
chamber = "K"
legislature = 55
dossier = "{dossier}"
[[source]]
kind = "dossier-fiche"
language = "nl"
url = "https://www.dekamer.be/flwb/html/55/N/55K{dossier}.html"
file = "page.html"
retrieved_at = 2026-12-01T10:00:00Z
{expect}
""",
            encoding="utf8",
        )

    def manifest(self):
        return load_manifest(self.manifest_path)


class ImportBase(TestCase):
    def setUp(self):
        self.archive_dir = Path(tempfile.mkdtemp())
        ov = override_settings(SOURCE_ARCHIVE_DIR=self.archive_dir)
        ov.enable()
        self.addCleanup(ov.disable)
        self.addCleanup(shutil.rmtree, self.archive_dir, True)


class ImportTests(ImportBase):
    def test_import_creates_snapshot_documents_authors_events(self):
        case = CaseDir(fiche(senate=True))
        result = import_case(case.manifest(), offline=True)
        self.assertEqual((result.snapshots_created, result.documents), (1, 4))
        snap = SourceSnapshot.objects.get()
        self.assertEqual((snap.origin, snap.kind, snap.byte_length), ("offline", "dossier-fiche", case.page.stat().st_size))
        self.assertEqual(snap.retrieved_at.isoformat(), "2026-12-01T10:00:00+00:00")  # the editor's date, not "now"
        self.assertEqual(archive.archive_path(snap.sha256).read_bytes(), case.page.read_bytes())
        d = Dossier.objects.get()
        self.assertEqual((d.code, d.gazette_number, d.latest_snapshot_id), ("55K9999", "110", snap.id))
        self.assertEqual(d.stage_events.count(), 2)
        self.assertEqual(d.documents.get(code_raw="55S0481001").body, "S")
        self.assertEqual([a.name_raw for a in d.documents.get(number="003", body="K").authors.all()], ["Cor, Tester", "Dan, Mock"])
        run = ImportRun.objects.get()
        self.assertEqual(run.parser_versions, {"dossier-fiche": "fiche-nl-0.4"})
        self.assertEqual(d.last_run_id, run.id)

    def test_reimport_of_unchanged_page_is_idempotent_even_with_per_request_noise(self):
        case = CaseDir(fiche() + F5 % b"aaa")
        import_case(case.manifest(), offline=True)
        case.page.write_bytes(fiche() + F5 % b"bbb")  # same page, new anti-bot token
        result = import_case(case.manifest(), offline=True)
        self.assertEqual((result.snapshots_created, result.snapshots_reused), (0, 1))
        self.assertEqual((SourceSnapshot.objects.count(), Dossier.objects.count(), Document.objects.count()), (1, 1, 3))

    def test_changed_page_makes_second_snapshot_and_keeps_first(self):
        case = CaseDir(fiche())
        import_case(case.manifest(), offline=True)
        first = SourceSnapshot.objects.get()
        case.page.write_bytes(fiche(subdocs=[sub_doc("002", "VERSLAG", "04/04/2024", "04/04/2024")]))
        result = import_case(case.manifest(), offline=True)
        self.assertEqual(SourceSnapshot.objects.count(), 2)
        self.assertTrue(archive.archive_path(first.sha256).exists())
        self.assertEqual(Document.objects.count(), 2)
        self.assertIn("no longer listed", result.messages[0])

    def test_snapshot_is_immutable_by_every_orm_route(self):
        import_case(CaseDir(fiche()).manifest(), offline=True)
        snap = SourceSnapshot.objects.get()
        snap.url = "https://www.dekamer.be/other"
        with self.assertRaises(ImmutableError):
            snap.save()
        with self.assertRaises(ImmutableError):
            snap.delete()
        with self.assertRaises(ImmutableError):
            SourceSnapshot.objects.filter(pk=snap.pk).update(sha256="0" * 64)
        with self.assertRaises(ImmutableError):
            SourceSnapshot.objects.all().delete()
        self.assertEqual(SourceSnapshot.objects.get().url, "https://www.dekamer.be/flwb/html/55/N/55K9999.html")

    def test_altered_archive_file_is_detected(self):
        case = CaseDir(fiche())
        import_case(case.manifest(), offline=True)
        path = archive.archive_path(SourceSnapshot.objects.get().sha256)
        path.chmod(0o666)
        path.write_bytes(b"tampered")
        with self.assertRaisesMessage(archive.ArchiveError, "does not match"):
            import_case(case.manifest(), offline=True)

    def test_duplicate_document_code_is_refused_by_the_database(self):
        from django.db import IntegrityError, transaction
        import_case(CaseDir(fiche()).manifest(), offline=True)
        doc = Document.objects.first()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Document.objects.create(dossier=doc.dossier, code_raw=doc.code_raw, body="K", number=doc.number, snapshot=doc.snapshot)

    def test_parse_failure_keeps_snapshot_but_writes_no_dossier(self):
        case = CaseDir(fiche(with_title=False))
        with self.assertRaisesMessage(ImportErrorReport, "title"):
            import_case(case.manifest(), offline=True)
        self.assertEqual((SourceSnapshot.objects.count(), Dossier.objects.count(), ImportRun.objects.count()), (1, 0, 0))

    def test_truncated_page_does_not_delete_existing_documents(self):
        case = CaseDir(fiche())
        import_case(case.manifest(), offline=True)
        whole = fiche()
        case.page.write_bytes(whole[: whole.index(b"003.pdf")])
        with self.assertRaisesMessage(ImportErrorReport, "truncated"):
            import_case(case.manifest(), offline=True)
        self.assertEqual(Document.objects.count(), 3)

    def test_page_of_other_dossier_is_refused(self):
        subs = [sub_doc("002", "VERSLAG", "04/04/2024", "04/04/2024", dossier="1111")]
        case = CaseDir(fiche(code="55K1111", dossier="1111", subdocs=subs))
        with self.assertRaisesMessage(ImportErrorReport, "manifest says 55K9999"):
            import_case(case.manifest(), offline=True)
        self.assertEqual(Dossier.objects.count(), 0)

    def test_offline_without_file_and_missing_file(self):
        case = CaseDir(fiche())
        text = case.manifest_path.read_text(encoding="utf8")
        case.manifest_path.write_text(text.replace('file = "page.html"\nretrieved_at = 2026-12-01T10:00:00Z\n', ""), encoding="utf8")
        with self.assertRaisesMessage(ImportErrorReport, "'file' entry"):
            import_case(case.manifest(), offline=True)
        case2 = CaseDir(fiche())
        case2.page.unlink()
        with self.assertRaisesMessage(ImportErrorReport, "cannot read"):
            import_case(case2.manifest(), offline=True)

    def test_empty_and_oversize_file(self):
        with self.assertRaisesMessage(ImportErrorReport, "empty"):
            import_case(CaseDir(b"").manifest(), offline=True)
        with override_settings(SOURCE_FETCH_MAX_BYTES=100):
            with self.assertRaisesMessage(ImportErrorReport, "limit"):
                import_case(CaseDir(fiche()).manifest(), offline=True)

    def test_long_printed_values_fit(self):
        case = CaseDir(fiche(gazette_no="x" * 300, subdocs=[sub_doc("002", "T" * 400, "04/04/2024", "04/04/2024", [author_row_b("N" * 300, "P" * 200)])]))
        import_case(case.manifest(), offline=True)
        self.assertEqual(len(Dossier.objects.get().gazette_number), 300)


class SharedPolicyTests(ImportBase):
    def test_live_import_uses_one_policy_for_the_whole_run(self):
        from unittest import mock
        from sources.fetch import Fetched
        seen = []

        def fake_fetch(url, policy):
            seen.append(policy)
            return Fetched(fiche(), "text/html", None, url)

        with mock.patch("sources.importer.fetch", fake_fetch):
            import_case(CaseDir(fiche()).manifest(), offline=False)
        self.assertIsInstance(seen[0], FetchPolicy)
        self.assertEqual(SourceSnapshot.objects.get().origin, "live")


EXPECT_OK = """
[expect]
chamber_document_count = 3
[expect.dossier]
gazette_number = "110"
law_dated_on = "2024-05-15"
[[expect.document]]
number = "003"
type_label = "AMENDEMENT"
authors = ["Tester", "Mock"]
filed_on = "2024-04-25"
"""


class CommandTests(ImportBase):
    def test_import_and_check_pass(self):
        case = CaseDir(fiche(), EXPECT_OK)
        out = StringIO()
        call_command("import_case", str(case.manifest_path), "--offline", stdout=out)
        self.assertIn("55K9999: 3 documents", out.getvalue())
        call_command("check_case", str(case.manifest_path), stdout=out)
        self.assertIn("all expectations met", out.getvalue())

    def test_check_names_each_mismatch(self):
        case = CaseDir(fiche(), EXPECT_OK.replace("= 3", "= 7").replace('"Mock"', '"Nobody"').replace("2024-05-15", "2024-05-16"))
        call_command("import_case", str(case.manifest_path), "--offline", stdout=StringIO())
        with self.assertRaises(CommandError) as ctx:
            call_command("check_case", str(case.manifest_path))
        for part in ("expected 7 Chamber documents, found 3", "Nobody", "law_dated_on"):
            self.assertIn(part, str(ctx.exception))

    def test_check_without_expectations_fails(self):
        case = CaseDir(fiche())
        call_command("import_case", str(case.manifest_path), "--offline", stdout=StringIO())
        with self.assertRaisesMessage(CommandError, "nothing was checked"):
            call_command("check_case", str(case.manifest_path))

    def test_check_before_import_and_import_error_are_command_errors(self):
        with self.assertRaisesMessage(CommandError, "not imported"):
            call_command("check_case", str(CaseDir(fiche(), EXPECT_OK).manifest_path))
        with self.assertRaisesMessage(CommandError, "Story"):
            call_command("import_case", str(CaseDir(b"<html></html>").manifest_path), "--offline")
        with self.assertRaises(CommandError):
            call_command("import_case", "../../etc/passwd")


class ReaderTests(ImportBase):
    def setUp(self):
        super().setUp()
        case = CaseDir(fiche(title="&lt;script&gt;alert(1)&lt;/script&gt; Law on tests", senate=True))
        import_case(case.manifest(), offline=True)

    def test_overview_page(self):
        resp = self.client.get("/d/55K9999/")
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode()
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; Law on tests", html)
        self.assertNotIn("<script>alert(1)</script>", html)
        for part in ("55K9999003", "AMENDEMENT", "Cor, Tester", "(Open Vld)", "Senate document 55S0481001", "copy supplied by an editor",
                     "1 December 2026", "does not show how that person voted", "Procedure calendar", "listed in snapshot"):
            self.assertIn(part, html)
        self.assertLess(html.index("55K9999001"), html.index("55K9999003"))
        self.assertIn("default-src 'self'", resp.headers["Content-Security-Policy"])

    def test_no_stance_or_authorship_overclaim(self):
        html = self.client.get("/d/55K9999/").content.decode().lower()
        for word in ("supported", "opposed", "voted for", "voted against", "wrote the law"):
            self.assertNotIn(word, html)

    def test_unsafe_link_is_not_rendered(self):
        Document.objects.filter(number="002").update(pdf_url="javascript:alert(1)")
        self.assertNotIn("javascript:", self.client.get("/d/55K9999/").content.decode())

    def test_index_unknown_and_malformed(self):
        self.assertContains(self.client.get("/"), "55K9999")
        self.assertEqual(self.client.get("/d/55K1/").status_code, 404)
        self.assertEqual(self.client.get("/d/55K0009999/").status_code, 404)  # too many digits: no route
        self.assertEqual(self.client.get("/d/55k9999/").status_code, 404)  # lower case: no route
        self.assertEqual(self.client.get("/d/abc/").status_code, 404)
