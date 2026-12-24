from datetime import date, timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from corrections.forms import TRAP, clean_text
from corrections.models import Correction, ErrorReport, clean_local_path

GOOD = {"page": "/d/55K3469/compare/", "message": "Vote 14 is given as 126 yes; the report prints 125.", "contact": "", TRAP: ""}
OPEN = override_settings(SITE_CONTACT="Test Editor, editor@example.org")


class LocalPathTests(TestCase):
    def test_paths_of_this_site_pass(self):
        for value in ("", "/", "/d/55K3469/compare/?from=bill&to=plenary&lang=nl", "/d/55K3469/doc/004/#p3-12", "  /corrections/ "):
            with self.subTest(value=value):
                self.assertEqual(clean_local_path(value), value.strip())

    def test_everything_else_is_refused(self):
        for value in ("//evil.example/x", "https://evil.example/", "javascript:alert(1)", "d/55K3469/", "/a b", "/a\\b", "/<script>", '/"x', "/" + "a" * 300):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    clean_local_path(value)


@OPEN
class ReportTests(TestCase):
    def test_form_is_prefilled_with_a_local_page_only(self):
        html = self.client.get("/report/?page=/d/55K3469/votes/").content.decode()
        self.assertIn('value="/d/55K3469/votes/"', html)
        self.assertIn("csrfmiddlewaretoken", html)
        for hostile in ("//evil.example/", "https://evil.example/", "/x<script>"):
            self.assertNotIn("evil", self.client.get("/report/", {"page": hostile}).content.decode())
            self.assertNotIn("<script>", self.client.get("/report/", {"page": hostile}).content.decode().split("<main")[1].split("</main>")[0])

    def test_a_report_is_stored_and_never_shown(self):
        response = self.client.post("/report/", GOOD | {"contact": "reader@example.org"})
        self.assertRedirects(response, "/report/sent/")
        report = ErrorReport.objects.get()
        self.assertEqual((report.page, report.message, report.contact, report.status), (GOOD["page"], GOOD["message"], "reader@example.org", "new"))
        for url in ("/report/sent/", "/corrections/", "/report/"):
            html = self.client.get(url).content.decode()
            self.assertNotIn("reader@example.org", html)
            self.assertNotIn("125", html)

    def test_invalid_reports_are_explained_and_not_stored(self):
        cases = {"message": ("too short", "at least 15 characters"), "contact": ("not-an-address", "valid email"), "page": ("https://evil.example/", "page of this site")}
        for field, (value, expected) in cases.items():
            with self.subTest(field=field):
                response = self.client.post("/report/", GOOD | {field: value})
                self.assertEqual(response.status_code, 400)
                self.assertIn(expected, response.content.decode())
        self.assertEqual(self.client.post("/report/", GOOD | {"message": "x" * 4001}).status_code, 400)
        self.assertEqual(self.client.post("/report/", {}).status_code, 400)
        self.assertEqual(ErrorReport.objects.count(), 0)

    def test_control_characters_are_removed_and_line_breaks_kept(self):
        self.client.post("/report/", GOOD | {"message": "First line of the report.\r\nSecond\x07 line\x1b[0m."})
        self.assertEqual(ErrorReport.objects.get().message, "First line of the report.\nSecond line[0m.")
        self.assertEqual(self.client.post("/report/", GOOD | {"message": "A null\x00 character in a long enough text."}).status_code, 400)
        self.assertEqual(ErrorReport.objects.count(), 1)

    def test_filled_trap_field_stores_nothing_and_looks_the_same(self):
        response = self.client.post("/report/", GOOD | {TRAP: "http://spam.example"})
        self.assertRedirects(response, "/report/sent/")
        self.assertRedirects(self.client.post("/report/", GOOD | {TRAP: "h" * 5000, "message": ""}), "/report/sent/")  # checked before anything else
        self.assertEqual(ErrorReport.objects.count(), 0)
        html = self.client.get("/report/").content.decode()
        self.assertIn(f'<div class="vh" aria-hidden="true"><label for="id_{TRAP}">', html)
        self.assertIn('tabindex="-1" autocomplete="off" data-1p-ignore', html)

    def test_oversized_post_is_refused_before_it_is_read_or_echoed(self):
        response = self.client.post("/report/", GOOD | {"message": "x" * 70000})
        self.assertEqual(response.status_code, 413)
        self.assertLess(len(response.content), 8000)
        self.assertIn("too large", response.content.decode())
        self.assertEqual(ErrorReport.objects.count(), 0)

    def test_errors_are_tied_to_their_fields_and_announced_in_the_title(self):
        html = self.client.post("/report/", GOOD | {"message": "short", "contact": "nope", "page": "x"}).content.decode()
        self.assertIn("<title>Not sent: Report an error", html)
        for name in ("page", "message", "contact"):
            self.assertIn(f'id="id_{name}_error"', html)
            self.assertIn(f'<a href="#id_{name}">', html)
            self.assertRegex(html, rf'name="{name}"[^>]*aria-invalid="true"')
            self.assertRegex(html, rf'name="{name}"[^>]*aria-describedby="[^"]*id_{name}_error')
        self.assertRegex(html, r'name="contact"[^>]*aria-describedby="[^"]*id_contact_helptext')
        clean = self.client.get("/report/").content.decode()
        self.assertIn("<title>Report an error", clean)
        self.assertNotIn("_error", clean)
        self.assertNotIn("Path of the page the report is about", clean)  # the editors' help text is not the readers'

    def test_the_reader_is_told_who_receives_the_report_and_for_how_long(self):
        html = self.client.get("/report/").content.decode()
        for part in ("Test Editor, editor@example.org", "legitimate interest", "at the latest after 90 days", "deleted 730 days after", "csrftoken",
                     "Data Protection Authority", "erased"):
            self.assertIn(part, html)

    def test_only_the_form_sets_a_cookie_and_it_ends_with_the_session(self):
        response = self.client.get("/report/")
        self.assertEqual(response.cookies["csrftoken"]["max-age"], "")
        for url in ("/", "/corrections/", "/report/sent/"):
            self.assertEqual(len(Client().get(url).cookies), 0, url)

    def test_settling_reports_reopens_the_form(self):
        with override_settings(REPORTS_PER_HOUR=1):
            self.assertEqual(self.client.post("/report/", GOOD).status_code, 302)
            self.assertEqual(self.client.post("/report/", GOOD).status_code, 429)
            ErrorReport.objects.update(status="spam")
            self.assertEqual(self.client.post("/report/", GOOD).status_code, 302)

    def test_cross_site_post_is_refused(self):
        strict = Client(enforce_csrf_checks=True)
        self.assertEqual(strict.post("/report/", GOOD).status_code, 403)
        self.assertEqual(ErrorReport.objects.count(), 0)

    @override_settings(REPORTS_PER_HOUR=2)
    def test_hourly_limit_keeps_the_text_and_recovers(self):
        for _ in range(2):
            self.assertEqual(self.client.post("/report/", GOOD).status_code, 302)
        blocked = self.client.post("/report/", GOOD)
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("was not stored", blocked.content.decode())
        self.assertIn("Vote 14 is given as 126 yes", blocked.content.decode())
        self.assertEqual(ErrorReport.objects.count(), 2)
        ErrorReport.objects.update(created_at=timezone.now() - timedelta(hours=1, minutes=1))
        self.assertEqual(self.client.post("/report/", GOOD).status_code, 302)

    def test_other_methods_are_refused(self):
        self.assertEqual(self.client.put("/report/").status_code, 405)
        self.assertEqual(self.client.post("/corrections/").status_code, 405)

    def test_contact_is_erased_when_the_report_is_settled_by_any_write_path(self):
        report = ErrorReport.objects.create(page="/", message="A long enough message.", contact="reader@example.org")
        report.status = "declined"
        report.save(update_fields=["status"])
        self.assertEqual(ErrorReport.objects.get().contact, "")
        other = ErrorReport.objects.create(page="/", message="A long enough message.", contact="reader@example.org")
        with self.assertRaises(IntegrityError), transaction.atomic():
            ErrorReport.objects.filter(pk=other.pk).update(status="spam")  # the database refuses to settle and keep the address
        self.assertEqual(ErrorReport.objects.get(pk=other.pk).status, "new")


class ClosedFormTests(TestCase):
    def test_without_a_named_contact_nothing_is_collected(self):
        page = self.client.get("/report/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("cannot be sent through this site yet", page.content.decode())
        self.assertNotIn("<form", page.content.decode())
        self.assertEqual(len(page.cookies), 0)
        self.assertEqual(self.client.post("/report/", GOOD).status_code, 503)
        self.assertEqual(ErrorReport.objects.count(), 0)


class CleanTextTests(SimpleTestCase):
    def test_spaces_survive_and_hidden_characters_do_not(self):
        self.assertEqual(clean_text("L’article\u00a05\u00a0: 1\u202f250\u3000voix"), "L’article 5 : 1 250 voix")
        self.assertEqual(clean_text("a\u202eb\u200bc\x07d\x1be"), "abcde")
        self.assertEqual(clean_text("one\rtwo\r\nthree\u2028four\tfive  "), "one\ntwo\nthree\nfour\tfive")
        self.assertEqual(clean_text("été ‘quoted’ — 日本語"), "été ‘quoted’ — 日本語")


class PurgeTests(TestCase):
    def make(self, days, status="new", contact=""):
        report = ErrorReport.objects.create(page="/", message=f"Report aged {days} days, {status}.", contact=contact)
        ErrorReport.objects.filter(pk=report.pk).update(created_at=timezone.now() - timedelta(days=days))
        report.refresh_from_db()
        if status != "new":
            report.status = status
            report.save()
        return report

    def test_addresses_and_old_reports_are_erased_and_recent_ones_kept(self):
        fresh = self.make(10, contact="a@example.org")
        stale = self.make(91, contact="b@example.org")
        old = self.make(731, status="accepted")
        correction = Correction.objects.create(published_on=date(2026, 1, 1), was="a", now="b", report=old)
        out, err = StringIO(), StringIO()
        call_command("purge_reports", "--dry-run", stdout=out, stderr=err)
        self.assertIn("Would erase 1 reply address(es) older than 90 days and 1 report(s) older than 730 days", out.getvalue())
        self.assertEqual(ErrorReport.objects.count(), 3)
        out = StringIO()
        call_command("purge_reports", stdout=out, stderr=err)
        self.assertIn("Erased 1 reply address(es)", out.getvalue())
        self.assertIn("1 report(s) older than 90 days have not been settled", err.getvalue())
        self.assertEqual({r.pk: r.contact for r in ErrorReport.objects.all()}, {fresh.pk: "a@example.org", stale.pk: ""})
        correction.refresh_from_db()
        self.assertIsNone(correction.report_id)
        self.assertTrue(correction.found_by_reader)
        self.assertIn("Found through a reader's report.", self.client.get("/corrections/").content.decode())


class CorrectionLogTests(TestCase):
    def test_empty_log_says_so(self):
        self.assertIn("No correction has been published", self.client.get("/corrections/").content.decode())

    def test_entries_newest_first_with_escaped_text_and_private_report(self):
        report = ErrorReport.objects.create(page="/", message="Private words of the reader.", contact="reader@example.org")
        Correction.objects.create(published_on=date(2026, 12, 1), was="Older <b>entry</b>", now="Fixed", page="/d/55K3469/votes/")
        Correction.objects.create(published_on=date(2026, 12, 20), was="Newer entry", now="Fixed too", cause="A parsing error.", report=report)
        html = self.client.get("/corrections/").content.decode()
        self.assertLess(html.index("Newer entry"), html.index("Older"))
        for part in ("Older &lt;b&gt;entry&lt;/b&gt;", '<time datetime="2026-12-20">20 December 2026</time>', "A parsing error.", "Found through a reader's report.",
                     "Found by the editors.", 'href="/d/55K3469/votes/"'):
            self.assertIn(part, html)
        self.assertNotIn("Private words", html)
        self.assertNotIn("reader@example.org", html)

    def test_quoted_text_carries_its_language(self):
        Correction.objects.create(published_on=date(2026, 12, 1), was="Aangenomen", now="Verworpen", language="nl")
        Correction.objects.create(published_on=date(2026, 12, 2), was="English was", now="English now")
        html = self.client.get("/corrections/").content.decode()
        self.assertIn('<dd lang="nl">Aangenomen</dd>', html)
        self.assertIn('<dd lang="nl">Verworpen</dd>', html)
        self.assertIn("<dd>English was</dd>", html)

    def test_correction_page_must_be_local(self):
        with self.assertRaises(ValidationError):
            Correction(published_on=date(2026, 12, 1), was="a", now="b", page="https://evil.example/").full_clean()


@OPEN
class FooterAndDeskTests(TestCase):
    def test_every_page_links_to_the_log_and_to_a_report_about_itself(self):
        html = self.client.get("/").content.decode()
        self.assertIn('<a href="/corrections/">Corrections</a>', html)
        self.assertIn('href="/report/?page=%2F"', html)
        self.assertIn('href="/report/?page=%2Fcorrections%2F"', self.client.get("/corrections/").content.decode())
        self.assertIn('<a href="/report/">Report an error on this page</a>', self.client.get("/report/").content.decode())
        self.assertIn('href="/report/?page=%2Fcorrections%2F%3Fx%3D1%26y%3D2"', self.client.get("/corrections/?x=1&y=2").content.decode())

    def test_editors_cannot_alter_a_readers_words_or_invent_reports(self):
        get_user_model().objects.create_superuser("editor", password="x-test-only")
        self.client.login(username="editor", password="x-test-only")
        report = ErrorReport.objects.create(page="/", message="The reader's own words.")
        self.assertEqual(self.client.get("/review/corrections/errorreport/add/").status_code, 403)
        self.client.post(f"/review/corrections/errorreport/{report.pk}/change/", {"message": "Altered", "page": "/x", "status": "accepted", "note": "Checked against the report."})
        report.refresh_from_db()
        self.assertEqual((report.message, report.page, report.status, report.note), ("The reader's own words.", "/", "accepted", "Checked against the report."))

    def test_reports_are_not_readable_without_login(self):
        ErrorReport.objects.create(page="/", message="The reader's own words.")
        response = self.client.get("/review/corrections/errorreport/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/review/login/", response["Location"])
