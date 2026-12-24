from io import StringIO
from pathlib import Path
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import override_settings

from legislation.models import TextStage
from sources.bulk import import_legislature
from sources.fetch import Fetched, FetchError, FetchPolicy
from sources.importer import import_case
from sources.models import Dossier, SourceSnapshot

from .fiche_builder import fiche
from .test_compare import case as compare_case
from .test_import_and_reader import ImportBase


def page(number: int, leg="56", title=None) -> bytes:
    return fiche(code=f"{leg}K{number:04d}", dossier=f"{number:04d}", leg=leg, title=title or f"Wetsvoorstel nummer {number} over iets", subdocs=[])


class Site:
    """Stands in for the official site: pages by number, 404 for the rest, optional trouble."""

    def __init__(self, pages: dict, broken=(), garbled=(), status=None, interrupt=()):
        self.pages, self.broken, self.garbled, self.requested = pages, set(broken), set(garbled), []
        self.status, self.interrupt, self.policies = status or {}, set(interrupt), []

    def __call__(self, url, policy=None):
        number = int(url.rsplit("K", 1)[1].split(".")[0])
        self.requested.append(number)
        self.policies.append(policy)
        if number in self.interrupt:
            raise KeyboardInterrupt
        if number in self.status:
            raise FetchError(f"{url}: HTTP {self.status[number]}", status=self.status[number])
        if number in self.broken:
            raise FetchError(f"{url}: TimeoutError: timed out")
        if number in self.garbled:
            return Fetched(body=b"<html><body>Onderhoud</body></html>", content_type="text/html", charset="iso-8859-1", final_url=url)
        if number not in self.pages:
            raise FetchError(f"{url}: HTTP 404 Not Found", status=404)
        return Fetched(body=self.pages[number], content_type="text/html", charset="iso-8859-1", final_url=url)


def policy():
    return FetchPolicy(allowed_hosts=("www.dekamer.be",), max_bytes=10**7, timeout=5, min_interval=0.0, user_agent="test")


def run(site, first=1, last=20, **kw):
    options = dict(refresh_days=30, stop_after_missing=3, stop_after_failures=2, policy=policy()) | kw
    with mock.patch("sources.importer.fetch", site):
        return import_legislature(56, first, last, **options)


class BulkImportTests(ImportBase):
    def test_pages_are_imported_gaps_skipped_and_the_end_of_numbering_found(self):
        site = Site({n: page(n) for n in (1, 2, 4, 5)})
        entries = []
        shared = policy()
        report = run(site, log=entries.append, policy=shared)
        self.assertTrue(all(p is shared for p in site.policies))  # one policy object, or the pause between requests is lost
        self.assertEqual(report.counts, {"imported": 4, "fresh": 0, "curated": 0, "missing": 4, "unreadable": 0, "failed": 0})
        self.assertIn("end of the legislature", report.stopped)
        self.assertEqual(site.requested, [1, 2, 3, 4, 5, 6, 7, 8])  # stops after three missing in a row, not at the first gap
        self.assertEqual(sorted(Dossier.objects.values_list("number", flat=True), key=int), ["1", "2", "4", "5"])
        self.assertEqual([e["outcome"] for e in entries], ["imported", "imported", "missing", "imported", "imported", "missing", "missing", "missing"])
        self.assertEqual(self.client.get("/d/56K4/").status_code, 200)

    def test_second_run_fetches_nothing_that_was_read_recently(self):
        site = Site({n: page(n) for n in (1, 2)})
        run(site, last=2)
        again = Site({n: page(n) for n in (1, 2)})
        report = run(again, last=2)
        self.assertEqual((report.counts["fresh"], again.requested), (2, []))
        forced = Site({n: page(n) for n in (1, 2)})
        self.assertEqual(run(forced, last=2, refresh_days=0).counts["imported"], 2)
        self.assertEqual(forced.requested, [1, 2])
        self.assertEqual(SourceSnapshot.objects.count(), 2)  # unchanged pages are not stored twice

    def test_freshness_is_counted_from_the_last_read_not_from_the_first_snapshot(self):
        from datetime import timedelta

        from django.utils import timezone

        pages = {1: page(1)}
        long_ago = timezone.now() - timedelta(days=40)
        with mock.patch("django.utils.timezone.now", return_value=long_ago):
            run(Site(pages), last=1)
        self.assertEqual(SourceSnapshot.objects.get().retrieved_at, long_ago)
        stale = Site(pages)
        self.assertEqual((run(stale, last=1).counts["imported"], stale.requested), (1, [1]))  # 40 days old: read again
        self.assertEqual(SourceSnapshot.objects.count(), 1)  # same content, so the snapshot keeps its first date
        again = Site(pages)
        self.assertEqual((run(again, last=1).counts["fresh"], again.requested), (1, []))  # read a moment ago: not fetched
        within = Site(pages)
        with mock.patch("django.utils.timezone.now", return_value=timezone.now() + timedelta(days=29)):
            self.assertEqual(run(within, last=1).counts["fresh"], 1)
        beyond = Site(pages)
        with mock.patch("django.utils.timezone.now", return_value=timezone.now() + timedelta(days=31)):
            self.assertEqual(run(beyond, last=1).counts["imported"], 1)

    def test_unreadable_page_is_kept_as_evidence_and_the_run_goes_on(self):
        site = Site({n: page(n) for n in (1, 2, 3)}, garbled={2})
        report = run(site, last=3)
        self.assertEqual((report.counts["imported"], report.counts["unreadable"]), (2, 1))
        self.assertEqual(report.problems[0][:2], ("56K2", "unreadable"))
        self.assertFalse(Dossier.objects.filter(number="2").exists())
        self.assertTrue(SourceSnapshot.objects.filter(url__endswith="56K0002.html").exists())
        self.assertEqual(report.stopped, "")

    def test_repeated_failures_stop_the_run_instead_of_hammering_the_site(self):
        site = Site({n: page(n) for n in range(1, 10)}, broken={2, 3, 4, 5})
        report = run(site, last=9)
        self.assertEqual(site.requested, [1, 2, 3])
        self.assertIn("in trouble", report.stopped)
        self.assertEqual((report.counts["imported"], report.counts["failed"]), (1, 2))
        apart = Site({n: page(n) for n in range(1, 6)}, broken={2, 4})
        report = run(apart, last=5, refresh_days=0)  # two failures, but not in a row
        self.assertEqual((report.stopped, apart.requested, report.counts["failed"]), ("", [1, 2, 3, 4, 5], 2))
        self.assertEqual([p[0] for p in report.problems], ["56K2", "56K4"])
        never = Site({n: page(n) for n in range(1, 10)}, broken={2, 3, 4})
        self.assertEqual((run(never, last=9, refresh_days=0, stop_after_failures=0).stopped, never.requested[-1]), ("", 9))  # 0 = never

    def test_only_404_means_no_such_number(self):
        site = Site({1: page(1)}, status={2: 503, 3: 500})
        report = run(site, last=9)
        self.assertEqual((report.counts["failed"], report.counts["missing"], site.requested), (2, 0, [1, 2, 3]))
        self.assertIn("in trouble", report.stopped)
        gaps = Site({1: page(1), 9: page(9)})
        report = run(gaps, last=9, stop_after_missing=0, refresh_days=0)
        self.assertEqual((report.stopped, report.counts["missing"], report.counts["imported"]), ("", 7, 2))

    def test_gaps_between_stored_dossiers_do_not_add_up_to_the_end(self):
        pages = {n: page(n) for n in (1, 3, 5, 7)}
        run(Site(pages), last=7, stop_after_missing=3)
        again = Site(pages)
        report = run(again, last=7, stop_after_missing=3)  # 2, 4 and 6 are missing, but never three numbers in a row
        self.assertEqual((report.stopped, report.counts["fresh"], report.counts["missing"], again.requested), ("", 4, 3, [2, 4, 6]))

    def test_stored_dossier_that_turns_404_is_trouble_not_the_end(self):
        run(Site({n: page(n) for n in range(1, 8)}), last=7)
        gone = Site({})
        report = run(gone, last=7, refresh_days=0, stop_after_missing=3)
        self.assertEqual((report.counts["missing"], report.counts["failed"], gone.requested), (0, 2, [1, 2]))
        self.assertIn("in trouble", report.stopped)
        self.assertIn("now answers 404", report.problems[0][2])
        self.assertEqual(Dossier.objects.count(), 7)

    def test_failures_in_the_tail_do_not_restart_the_count_of_missing_numbers(self):
        site = Site({1: page(1)}, broken=set(range(3, 200, 3)))
        report = run(site, last=199, stop_after_missing=3, stop_after_failures=2)
        self.assertEqual(site.requested, [1, 2, 3, 4, 5])  # 2, 4 and 5 are missing; the timeout at 3 neither counts nor resets
        self.assertIn("end of the legislature", report.stopped)

    def test_a_site_that_answers_with_something_else_stops_the_run(self):
        site = Site({}, garbled=set(range(1, 60)))
        report = run(site, last=59, stop_after_unreadable=4)
        self.assertEqual(site.requested, [1, 2, 3, 4])
        self.assertIn("something other than dossier pages", report.stopped)
        mixed = Site({n: page(n) for n in (1, 4)}, garbled={2, 3})
        self.assertEqual(run(mixed, last=4, refresh_days=0, stop_after_unreadable=3).stopped, "")

    def test_parser_crash_on_an_unseen_page_shape_is_one_unreadable_page(self):
        site = Site({n: page(n) for n in (1, 2, 3)})
        real = __import__("sources.importer", fromlist=["parse_fiche"]).parse_fiche

        def crash_on_two(raw, **kw):
            if "56K0002" in kw["base_url"]:
                raise AttributeError("'NoneType' object has no attribute 'text'")
            return real(raw, **kw)

        with mock.patch("sources.importer.parse_fiche", crash_on_two):
            report = run(site, last=3)
        self.assertEqual((report.counts["imported"], report.counts["unreadable"], site.requested), (2, 1, [1, 2, 3]))
        self.assertIn("parser failed with AttributeError", report.problems[0][2])

    def test_interrupt_and_lost_database_end_the_run_with_a_report(self):
        from django.db import OperationalError

        site = Site({n: page(n) for n in (1, 2, 3)}, interrupt={2})
        report = run(site, last=3)
        self.assertEqual((report.counts["imported"], report.last_number), (1, 1))
        self.assertIn("interrupted by the user at 56K2", report.stopped)
        with mock.patch("sources.bulk.import_case", side_effect=OperationalError("server closed the connection")):
            report = run(Site({}), first=5, last=9)
        self.assertIn("database could not be reached at 56K5", report.stopped)
        self.assertEqual(sum(report.counts.values()), 0)

    def test_editor_import_arriving_during_the_request_wins(self):
        from sources import bulk

        site = Site({1: page(1)})
        answers = iter(["", "an editor imported this dossier meanwhile"])
        with mock.patch.object(bulk, "curated_reason", lambda code, dossier: next(answers)):
            report = run(site, last=1)
        self.assertEqual((report.counts["curated"], site.requested), (1, [1]))
        self.assertFalse(Dossier.objects.exists())  # nothing of the page-only import was written

    def test_dossier_with_editor_records_is_never_overwritten(self):
        import_case(compare_case().manifest(), offline=True)  # 55K9999 with text versions from a case file
        self.assertEqual(TextStage.objects.count(), 3)
        site = Site({9999: page(9999, leg="55")})
        with mock.patch("sources.importer.fetch", site):
            report = import_legislature(55, 9999, 9999, refresh_days=0, stop_after_missing=0, stop_after_failures=0, policy=policy())
        self.assertEqual((report.counts["curated"], site.requested), (1, []))
        self.assertEqual(TextStage.objects.count(), 3)

    def test_every_kind_of_editor_record_protects_a_dossier(self):
        from datetime import date

        from legislation.models import DocumentText
        from proceedings.models import Decision, Intervention, Sitting
        from sources.models import Document, ImportRun

        def fresh_dossier():
            Dossier.objects.all().delete()
            run(Site({1: page(1)}), last=1)
            return Dossier.objects.get()

        def untouched():
            site = Site({1: page(1)})
            report = run(site, last=1, refresh_days=0)
            return report.counts["curated"] == 1 and site.requested == []

        dossier = fresh_dossier()
        snapshot = dossier.latest_snapshot
        sitting = Sitting.objects.create(jurisdiction="BE", chamber="K", legislature=56, number=7, held_on=date(2025, 1, 9), snapshot=snapshot)
        Decision.objects.create(dossier=dossier, sitting=sitting, index=3, kind="statement")
        self.assertTrue(untouched(), "a vote or statement")
        dossier = fresh_dossier()
        Intervention.objects.create(dossier=dossier, sitting=sitting, index=4, ref="01.01", speaker_printed="Ann Example")
        self.assertTrue(untouched(), "a speech")
        dossier = fresh_dossier()
        DocumentText.objects.create(document=Document.objects.filter(dossier=dossier).first(), snapshot=dossier.latest_snapshot, page_count=1, extractor_version="t")
        self.assertFalse(untouched(), "a text alone comes from the bulk text step, not from an editor: the page is read again")
        self.assertEqual(DocumentText.objects.count(), 1)
        dossier = fresh_dossier()
        self.assertFalse(untouched(), "a page-only dossier is read again")
        ImportRun.objects.create(case_code="56K1", started_at=dossier.last_run.started_at, origin="offline",
                                 parser_versions={"dossier-fiche": "x", "plenary-report": "y"})
        self.assertTrue(untouched(), "an earlier import from a case file kept elsewhere")

    def test_dossier_with_a_case_file_is_skipped(self):
        site = Site({3719: page(3719, leg="55")})
        with mock.patch("sources.importer.fetch", site):
            report = import_legislature(55, 3719, 3719, refresh_days=0, stop_after_missing=0, stop_after_failures=0, policy=policy())
        self.assertEqual((report.counts["curated"], site.requested), (1, []))  # manifests/55K3719.toml exists in the repository

    def test_bad_arguments_are_refused(self):
        for limit in ("refresh_days", "stop_after_missing", "stop_after_failures", "stop_after_unreadable"):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                import_legislature(56, 1, 2, **(dict(refresh_days=1, stop_after_missing=1, stop_after_failures=1, policy=policy()) | {limit: -1}))
        with self.assertRaises(ValueError):  # a period no date can hold
            import_legislature(56, 1, 2, refresh_days=1000000, stop_after_missing=1, stop_after_failures=1, policy=policy())
        for args in ((0, 1, 2), (1000, 1, 2), (56, 0, 2), (56, 5, 2), (56, 1, 100000)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                import_legislature(*args, refresh_days=1, stop_after_missing=1, stop_after_failures=1, policy=policy())
        with self.assertRaises(ValueError):
            import_legislature(56, 1, 2, refresh_days=-1, stop_after_missing=1, stop_after_failures=1, policy=policy())

    def test_command_reports_and_fails_loudly_when_pages_could_not_be_read(self):
        import tempfile

        with tempfile.TemporaryDirectory() as base, override_settings(BASE_DIR=Path(base)):
            out, err = StringIO(), StringIO()
            with mock.patch("sources.importer.fetch", Site({1: page(1), 2: page(2)}, garbled={2})), mock.patch("sources.fetch.FetchPolicy.from_settings", policy):
                with self.assertRaises(CommandError) as raised:
                    call_command("import_legislature", "56", "--to", "2", stdout=out, stderr=err)
            self.assertIn("1 page(s) could not be read", str(raised.exception))
            self.assertIn("imported: 1", out.getvalue())
            self.assertIn("56K2: unreadable", err.getvalue())
            (log,) = (Path(base) / "var" / "bulk").glob("56K-*.jsonl")
            import json

            lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            self.assertEqual([(e["code"], e["outcome"]) for e in lines], [("56K1", "imported"), ("56K2", "unreadable")])
            self.assertTrue(all(e["at"] for e in lines))
            site = Site({n: page(n) for n in (1, 2, 3)})
            out = StringIO()
            with mock.patch("sources.importer.fetch", site), mock.patch("sources.fetch.FetchPolicy.from_settings", policy):
                call_command("import_legislature", "56", "--from", "2", "--to", "3", "--refresh-days", "0", stdout=out)
            self.assertEqual(site.requested, [2, 3])
            self.assertIn("last number tried: 3", out.getvalue())
            out, err = StringIO(), StringIO()
            with mock.patch("sources.importer.fetch", Site({}, broken={5, 6, 7})), mock.patch("sources.fetch.FetchPolicy.from_settings", policy):
                with self.assertRaises(CommandError) as raised:
                    call_command("import_legislature", "56", "--from", "5", "--stop-after-failures", "2", stdout=out, stderr=err)
            self.assertIn("2 request(s) failed", str(raised.exception))
            self.assertIn("56K5: failed", err.getvalue())
            self.assertIn("stopped: 2 requests in a row failed", out.getvalue())
            with self.assertRaises(CommandError):
                call_command("import_legislature", "56", "--to", "0", stdout=StringIO())
            with mock.patch("sources.importer.fetch", Site({1: page(1)}, interrupt={1})), mock.patch("sources.fetch.FetchPolicy.from_settings", policy):
                with self.assertRaisesMessage(CommandError, "interrupted by the user"):
                    call_command("import_legislature", "56", "--refresh-days", "0", stdout=StringIO())


class IndexTests(ImportBase):
    def setUp(self):
        super().setUp()
        titles = {n: f"Wetsvoorstel {n} over {'spoorwegen' if n % 2 else 'visserij'}" for n in range(1, 61)}
        run(Site({n: page(n, title=t) for n, t in titles.items()}), last=60)

    def test_newest_first_by_number_not_by_text_and_fifty_to_a_page(self):
        html = self.client.get("/").content.decode()
        self.assertIn("60 dossiers, newest first. Page 1 of 2.", html)
        self.assertLess(html.index("/d/56K60/"), html.index("/d/56K59/"))
        self.assertLess(html.index("/d/56K59/"), html.index("/d/56K11/"))  # a text sort would put 6, 7, 8, 9 before 59
        self.assertNotIn("/d/56K10/", html)
        second = self.client.get("/?page=2").content.decode()
        self.assertIn("/d/56K10/", second)
        self.assertIn('rel="prev"', second)
        for odd in ("0", "999", "x", "-1", ""):
            self.assertEqual(self.client.get("/", {"page": odd}).status_code, 200)

    def test_filter_by_title_words_number_and_code(self):
        html = self.client.get("/", {"q": "visserij"}).content.decode()
        self.assertIn('<p role="status">30 of 60 dossiers match.', html)
        self.assertIn('value="visserij"', html)
        self.assertNotIn("spoorwegen", html)
        for query in ("56K0007", "56k7", "7", "0007"):
            with self.subTest(query=query):
                found = self.client.get("/", {"q": query}).content.decode()
                self.assertIn("/d/56K7/", found)  # a bare number also matches titles that contain it
        self.assertIn('<p role="status">1 of 60 dossiers match.', self.client.get("/", {"q": "56K0008"}).content.decode())
        for other in ("55K0008", "abcK8", "K8"):  # another legislature's code, or text that merely ends in K and a number
            with self.subTest(other=other):
                answer = self.client.get("/", {"q": other}).content.decode()
                self.assertIn("No dossier matches.", answer)
                self.assertNotIn("/d/56K8/", answer)
        both = self.client.get("/", {"q": "  SPOORWEGEN   wetsvoorstel "}).content.decode()
        self.assertIn("30 of 60", both)
        self.assertIn("No dossier matches.", self.client.get("/", {"q": "bestaat-niet"}).content.decode())
        paged = self.client.get("/", {"q": "wetsvoorstel"}).content.decode()
        self.assertIn('href="?q=wetsvoorstel&amp;page=2"', paged)
        self.assertIn("Next page</a>", paged)
        kept = self.client.get("/", {"legislature": "56", "compared": "1", "q": "a b"})
        self.assertEqual(kept.context["keep"], "q=a%20b&legislature=56&compared=1")
        self.assertIn('<input type="checkbox" id="compared" name="compared" value="1" checked>', kept.content.decode())

    def test_hostile_and_oversized_queries_are_harmless(self):
        html = self.client.get("/", {"q": '"><script>alert(1)</script>'}).content.decode()
        self.assertNotIn("<script>alert", html)
        self.assertEqual(self.client.get("/", {"q": "x" * 5000, "legislature": "99999999999999999999", "compared": "yes"}).status_code, 200)
        self.assertEqual(self.client.get("/", {"q": "a\x00b"}).status_code, 200)  # PostgreSQL refuses a NUL in a value
        for odd in ("²", "٥٦", "½", "-1", " 56", "9" * 5000):  # not plain digits, or too many for a number
            with self.subTest(odd=odd[:8]):
                answer = self.client.get("/", {"legislature": odd})
                self.assertEqual(answer.status_code, 200)
                self.assertIn("60 dossiers, newest first", answer.content.decode())

    def test_only_with_text_compared(self):
        import_case(compare_case().manifest(), offline=True)
        tag = '<span class="tag">text compared</span>'
        html = self.client.get("/", {"compared": "1"}).content.decode()
        self.assertIn('<p role="status">1 of 61 dossiers match.', html)
        self.assertEqual(html.count(tag), 1)
        self.assertIn('<option value="56">56</option>', html)
        only55 = self.client.get("/", {"legislature": "55"}).content.decode()
        self.assertIn('<p role="status">1 of 61 dossiers match.', only55)
        self.assertIn("/d/55K9999/", only55)
        self.assertNotIn("/d/56K", only55)
        self.assertIn('<option value="55" selected>55</option>', only55)
        first, second = self.client.get("/").content.decode(), self.client.get("/?page=2").content.decode()
        self.assertIn("For 1 of them", first)
        self.assertEqual((first.count(tag), second.count(tag)), (0, 1))  # page-only dossiers are not marked
        self.assertNotIn("/d/55K9999/", first)
        self.assertLess(second.index("/d/56K1/"), second.index("/d/55K9999/"))  # the newer legislature comes first
