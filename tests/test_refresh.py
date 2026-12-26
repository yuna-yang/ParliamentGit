"""The scheduled refresh: what it asks the site for, what it records, how it fails, the lock, the check-in, the pages."""
import json
import os
import re
import signal
from datetime import date, timedelta
from io import StringIO
from pathlib import Path
from unittest import mock, skipUnless

from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.core.management import CommandError, call_command
from django.db import IntegrityError, OperationalError, connection, transaction
from django.test import SimpleTestCase, override_settings
from django.utils import timezone

from legislation.models import ChangeSummary, DocumentText, TextStage
from sources import checkin, refresh
from sources.bulk import import_legislature, reparse_legislature
from sources.models import ChangeEvent, Document, Dossier, ImportRun, RefreshRun, ReviewItem, SourceSnapshot
from sources.refresh import RefreshLocked, is_final, run_refresh

from .fiche_builder import fiche, sub_doc
from .test_bulk import NO_STATUS, store_as_misread
from .test_bulktexts import BulkTextBase, Site, policy
from .test_import_and_reader import F5
from .test_stagefinder import adopted_pdf, bill_pdf

GAZETTE = '<tr><td class="td1x"> Staatsblad datum</td><td class="td0x">{}</td></tr>'
ADOPTED = [("002", "AANGENOMEN TEKST")]
GARBLED = b"<html><body>Onderhoud</body></html>"


def page(number: int, status="HANGEND KAMER", kinds=(), gazette="", **layout) -> bytes:
    """A dossier page of legislature 56; pending in the Chamber unless told otherwise."""
    dossier = f"{number:04d}"
    layout.setdefault("title", f"Wetsvoorstel nummer {number}")
    return fiche(code=f"56K{dossier}", dossier=dossier, leg="56", status=status, extra_header=GAZETTE.format(gazette) if gazette else "",
                 subdocs=[sub_doc(num, kind, "04/04/2025", "05/04/2025", dossier=dossier, leg="56") for num, kind in kinds], **layout)


def law(body: bytes) -> bytes:
    """The builder prints the main document as a transmitted draft; the version finder needs a members' bill."""
    return body.replace(b"OVERGEZONDEN ONTWERP", b"WETSVOORSTEL - KAMER")


class RefreshBase(BulkTextBase):
    def store(self, pages: dict, main_texts: bool = True) -> None:
        """Dossiers as the bulk steps left them: their pages (import_legislature) and the text of every main document
        (import_texts --scope main). main_texts=False: the pages only, as before that step existed."""
        self.read_pages(Site(pages), last=max(pages))
        if main_texts:
            self.texts(Site(pages), scope="main")

    def refresh(self, site, **kw):
        options = dict(max_requests=50, stop_after_missing=2, gap_window=0, policy=policy()) | kw
        with mock.patch("sources.importer.fetch", site):
            return run_refresh(56, **options)

    def kinds(self):
        return sorted(ChangeEvent.objects.values_list("kind", flat=True))


class FinalStatusTests(SimpleTestCase):
    def test_only_the_listed_statuses_are_final(self):
        on = date(2026, 1, 5)
        final = [(["VERWORPEN KAMER"], None), (["INGETROKKEN KAMER"], None), (["ZONDER VOORWERP KAMER"], None),
                 (["AANGENOMEN KAMER"], on), (["AANGENOMEN KAMER", "AANGENOMEN SENAAT"], on), (["AANGENOMEN KAMER", "BEEINDIGD SENAAT"], on)]
        open_ = [([], None), ([], on), (["HANGEND KAMER"], None), (["AANGENOMEN KAMER"], None), (["AANGENOMEN KAMER", "AANGENOMEN SENAAT"], None),
                 (["AANGENOMEN KAMER", "HANGEND SENAAT"], on), (["KANDIDAAT AANGENOMEN KAMER"], None), (["BEEINDIGD KAMER"], None),
                 (["BEEINDIGDKAMER"], None), (["VERWORPEN KAMER", "HANGEND SENAAT"], None), (["AANGENOMEN KAMER", "IETS ANDERS"], on),
                 (["AANGENOMEN SENAAT"], on)]
        for labels, gazette in final:
            with self.subTest(labels=labels):
                self.assertTrue(is_final(labels, gazette))
        for labels, gazette in open_:
            with self.subTest(labels=labels, gazette=gazette):
                self.assertFalse(is_final(labels, gazette))

    def test_nights_needed_to_revisit_every_open_dossier(self):
        self.assertEqual((refresh.nights(1614, 575), refresh.nights(10, 10), refresh.nights(0, 5), refresh.nights(7, 0)), (3, 1, 0, None))


class RefreshTests(RefreshBase):
    def test_unchanged_page_adds_nothing_but_the_time_it_was_compared(self):
        pages = {1: page(1), 2: page(2)}
        self.store(pages)
        before = (SourceSnapshot.objects.count(), ImportRun.objects.count())
        site = Site({n: body + F5 % b"another-token" for n, body in pages.items()})
        run = self.refresh(site)
        self.assertEqual((SourceSnapshot.objects.count(), ImportRun.objects.count(), ChangeEvent.objects.count()), (*before, 0))
        self.assertEqual(site.requested, ["56K0003", "56K0004", "56K0001", "56K0002"])
        self.assertEqual((run.counts["pages"]["unchanged"], run.counts["numbers"]["missing"], run.requests), (2, 2, 4))
        self.assertTrue(all(d.page_checked_at >= run.started_at for d in Dossier.objects.all()))
        self.assertEqual((run.error, run.problems, bool(run.ended_at)), ("", [], True))
        self.assertContains(self.client.get("/d/56K1/"), "found unchanged on")

    def test_page_printed_differently_with_the_same_records_writes_nothing(self):
        self.store({1: page(1)})
        before = (SourceSnapshot.objects.count(), ImportRun.objects.count())
        dossier = Dossier.objects.get()
        for _ in range(2):  # the second night meets the copy the first one kept
            run = self.refresh(Site({1: page(1) + b"<!-- printed at another moment -->"}))
        self.assertEqual((SourceSnapshot.objects.count(), ImportRun.objects.count(), ChangeEvent.objects.count()), (before[0] + 1, before[1], 0))
        self.assertEqual((run.counts["pages"]["same-records"], run.counts["pages"]["changed"], run.error), (1, 0, ""))
        after = Dossier.objects.get()
        self.assertEqual((after.latest_snapshot_id, after.last_run_id), (dossier.latest_snapshot_id, dossier.last_run_id))
        self.assertGreaterEqual(after.page_checked_at, run.started_at)

    def test_changed_status_gives_one_event_with_before_and_after(self):
        self.store({1: page(1)})
        old = Dossier.objects.get().latest_snapshot_id
        run = self.refresh(Site({1: page(1, status="AANGENOMEN KAMER")}))
        event = ChangeEvent.objects.get()
        dossier = Dossier.objects.get()
        self.assertEqual((event.kind, event.before, event.after), ("status-changed", ["HANGEND KAMER"], ["AANGENOMEN KAMER"]))
        self.assertEqual((event.dossier_id, event.run_id, event.snapshot_id), (dossier.pk, run.pk, dossier.latest_snapshot_id))
        self.assertNotEqual(old, dossier.latest_snapshot_id)
        self.assertEqual(dossier.status_labels, ["AANGENOMEN KAMER"])
        self.assertEqual((run.counts["pages"]["changed"], run.counts["events"]), (1, {"status-changed": 1}))
        self.assertEqual(ImportRun.objects.filter(case_code="56K1", origin="live").count(), 2)

    def test_new_document_milestone_and_calendar_line_each_give_an_event(self):
        self.store({1: page(1, voted="")})
        self.refresh(Site({1: page(1, voted="18/12/2026", kinds=[("002", "AMENDEMENT")], calendar_extra="18/12/2026 &nbsp; GESTEMD <br>")}))
        events = {e.kind: e for e in ChangeEvent.objects.all()}
        # The newly listed amendment sheet is fetched as a text is (work item 24), which the event for its text records.
        self.assertEqual(sorted(events), ["calendar-added", "document-listed", "milestone-added", "text-stored"])
        self.assertEqual(events["text-stored"].subject, "56K0001002")
        self.assertEqual((events["document-listed"].subject, events["document-listed"].after["type_label"]), ("56K0001002", "AMENDEMENT"))
        self.assertEqual((events["milestone-added"].subject, events["milestone-added"].before, events["milestone-added"].after),
                         ("chamber_vote_on", None, "2026-12-18"))
        self.assertEqual((events["calendar-added"].after["on"], events["calendar-added"].after["label"]), ("2026-12-18", "GESTEMD"))

    def test_newly_listed_amendment_sheet_is_fetched_and_its_amendments_are_read_by_software(self):
        from legislation.models import Amendment, SheetReading

        from .test_bulkamendments import sheet_pdf

        self.store({1: page(1)})
        listed = {1: page(1, kinds=[("002", "AMENDEMENT")])}
        site = Site(listed, bodies={"56K0001002": sheet_pdf(1, 2)})
        run = self.refresh(site)
        self.assertEqual(site.pdfs(), ["56K0001002"])
        self.assertEqual(list(Amendment.objects.values_list("document__code_raw", "number", "origin", "not_read")),
                         [("56K0001002", 1, "software", ""), ("56K0001002", 2, "software", "")])
        self.assertEqual((SheetReading.objects.get().origin, run.counts["texts"]["stored"], self.kinds()), ("software", 1, ["document-listed", "text-stored"]))
        self.assertEqual(ReviewItem.objects.count(), 0)  # nobody is assigned to a sheet read in bulk
        again = Site(listed, bodies={"56K0001002": sheet_pdf(1, 2)})
        self.refresh(again)
        self.assertEqual((again.pdfs(), Amendment.objects.count(), self.kinds()), ([], 2, ["document-listed", "text-stored"]))  # held and read: not asked again

    def test_amendment_sheet_waits_for_the_next_run_when_the_limit_of_requests_is_reached(self):
        from legislation.models import Amendment

        from .test_bulkamendments import sheet_pdf

        self.store({1: page(1)})
        listed = {1: page(1, kinds=[("002", "AMENDEMENT")])}
        site = Site(listed, bodies={"56K0001002": sheet_pdf(1, 2)})
        self.refresh(site, max_requests=1)  # the page takes the one request
        self.assertEqual((site.pdfs(), Amendment.objects.count()), ([], 0))
        later = Site(listed, bodies={"56K0001002": sheet_pdf(1, 2)})
        self.refresh(later)
        self.assertEqual((later.pdfs(), Amendment.objects.count()), (["56K0001002"], 2))  # owed by the earlier run

    def test_a_change_that_fits_no_kind_is_recorded_as_other(self):
        self.store({1: page(1)})
        self.refresh(Site({1: page(1, title="Wetsvoorstel met een andere titel")}))
        event = ChangeEvent.objects.get()
        self.assertEqual((event.kind, event.before, event.after),
                         ("other", {"title": "Wetsvoorstel nummer 1"}, {"title": "Wetsvoorstel met een andere titel"}))

    def test_new_numbers_above_the_highest_and_a_gap_below_it_are_read(self):
        self.store({1: page(1), 3: page(3)})
        site = Site({1: page(1), 2: page(2), 3: page(3), 4: page(4)})
        run = self.refresh(site, gap_window=5)
        # the gap, upward to two missing, then open ones; each new bill's main document right after its page
        self.assertEqual(site.requested[:7], ["56K0002", "56K0002001", "56K0004", "56K0004001", "56K0005", "56K0006", "56K0001"])
        self.assertEqual(sorted(Dossier.objects.values_list("number", flat=True)), ["1", "2", "3", "4"])
        self.assertEqual([(e.kind, e.dossier.code) for e in ChangeEvent.objects.order_by("dossier__number", "id")],
                         [("dossier-new", "56K2"), ("text-stored", "56K2"), ("dossier-new", "56K4"), ("text-stored", "56K4")])
        new = ChangeEvent.objects.get(dossier__number="4", kind="dossier-new")
        self.assertEqual((new.before, new.after["title"], new.after["documents"]), (None, "Wetsvoorstel nummer 4", ["56K0004001"]))
        self.assertEqual((run.counts["numbers"]["new"], run.counts["numbers"]["missing"]), (2, 2))
        self.assertEqual(ReviewItem.objects.count(), 0)

    def test_final_dossiers_are_not_fetched_and_the_others_are(self):
        self.store({1: page(1, status="VERWORPEN KAMER"), 2: page(2, status="AANGENOMEN KAMER", gazette="20/05/2026"), 3: page(3, status="AANGENOMEN KAMER"),
                    4: page(4, **NO_STATUS), 5: page(5, status="KANDIDAAT AANGENOMEN KAMER"), 6: page(6, status="ZONDER VOORWERP KAMER")})
        site = Site({})
        run = self.refresh(site, stop_after_missing=1, stop_after_failures=0)
        self.assertEqual(site.requested, ["56K0007", "56K0003", "56K0004", "56K0005"])
        self.assertEqual(run.counts["candidates"], {"open": 3, "final": 3})

    def test_budget_is_respected_and_the_dossier_checked_longest_ago_comes_first(self):
        pages = {n: page(n) for n in range(1, 6)}
        self.store(pages)
        first = Site(pages)
        run = self.refresh(first, max_requests=3, stop_after_missing=1)
        self.assertEqual((first.requested, run.requests), (["56K0006", "56K0001", "56K0002"], 3))
        self.assertIn("limit of 3 requests", run.stopped)
        self.assertEqual(run.error, "")  # reaching the limit is not a failure
        second = Site(pages)
        self.refresh(second, max_requests=3, stop_after_missing=1)
        self.assertEqual(second.requested, ["56K0006", "56K0003", "56K0004"])
        third = Site(pages)
        self.refresh(third, max_requests=3, stop_after_missing=1)
        self.assertEqual(third.requested, ["56K0006", "56K0005", "56K0001"])

    def test_dossier_from_a_case_file_is_skipped(self):
        self.store({1: page(1), 2: page(2)})
        ImportRun.objects.create(case_code="56K1", started_at=timezone.now(), origin="offline", parser_versions={"dossier-fiche": "x", "plenary-report": "y"})
        site = Site({1: page(1, status="AANGENOMEN KAMER"), 2: page(2)})
        run = self.refresh(site, stop_after_missing=1)
        self.assertEqual((site.requested, run.counts["pages"]["curated"]), (["56K0003", "56K0002"], 1))
        self.assertEqual((Dossier.objects.get(number="1").status_labels, ChangeEvent.objects.count()), (["HANGEND KAMER"], 0))

    def test_a_page_the_parser_refuses_leaves_the_dossier_untouched_and_the_run_goes_on(self):
        self.store({1: page(1), 2: page(2), 3: page(3)})
        runs = ImportRun.objects.count()
        site = Site({1: page(1, status="AANGENOMEN KAMER"), 2: GARBLED, 3: page(3, status="VERWORPEN KAMER")})
        run = self.refresh(site, stop_after_missing=1)
        self.assertEqual(site.requested, ["56K0004", "56K0001", "56K0002", "56K0003"])
        untouched = Dossier.objects.get(number="2")
        self.assertEqual((untouched.status_labels, untouched.page_checked_at), (["HANGEND KAMER"], None))
        self.assertGreaterEqual(untouched.page_failed_at, run.started_at)
        self.assertTrue(SourceSnapshot.objects.filter(url__endswith="56K0002.html").exclude(pk=untouched.latest_snapshot_id).exists(), "the refused page is kept")
        self.assertEqual((ImportRun.objects.count(), ChangeEvent.objects.count()), (runs + 2, 2))
        item = ReviewItem.objects.get()
        self.assertEqual((item.dossier_id, item.kind, item.key, item.status), (untouched.pk, "refresh-page", "56K2", "open"))
        self.assertIn("Story", item.message)
        self.assertEqual((run.counts["pages"]["unreadable"], run.counts["pages"]["changed"], len(run.problems)), (1, 2, 1))
        self.assertIn("1 step(s) failed", run.error)
        self.assertEqual(run.problems[0]["code"], "56K2")
        # a later run that reads the page closes the item
        again = self.refresh(Site({1: page(1, status="AANGENOMEN KAMER"), 2: page(2), 3: page(3, status="VERWORPEN KAMER")}), stop_after_missing=1)
        self.assertEqual((again.error, ReviewItem.objects.get().status), ("", "gone"))

    def test_unreadable_page_of_a_number_that_is_not_stored_gives_one_item_without_a_dossier(self):
        self.store({1: page(1)})
        for _ in range(2):
            run = self.refresh(Site({1: page(1), 2: GARBLED}))
        item = ReviewItem.objects.get()
        self.assertEqual((item.dossier, item.kind, item.key, item.status), (None, "refresh-page", "56K2", "open"))
        self.assertEqual((Dossier.objects.count(), run.counts["numbers"]["unreadable"]), (1, 1))
        self.assertNotEqual(run.error, "")
        self.refresh(Site({1: page(1), 2: page(2)}))
        self.assertEqual((ReviewItem.objects.get().status, Dossier.objects.count()), ("gone", 2))

    def test_failed_requests_are_reported_and_a_row_of_them_stops_the_fetching(self):
        pages = {n: page(n) for n in range(1, 6)}
        self.store(pages)
        site = Site(pages, broken={"56K0001", "56K0002", "56K0003"})
        run = self.refresh(site, stop_after_missing=1, stop_after_failures=2)
        self.assertEqual(site.requested, ["56K0006", "56K0001", "56K0002"])
        self.assertIn("2 requests in a row failed", run.stopped)
        self.assertIn("2 requests in a row failed", run.error)
        self.assertEqual(sorted(ReviewItem.objects.values_list("kind", "key")), [("refresh-fetch", "56K1"), ("refresh-fetch", "56K2")])
        again = Site(pages)
        self.refresh(again, stop_after_missing=1)
        # the two that failed were asked for, so they come after the three that were not reached
        self.assertEqual(again.requested, ["56K0006", "56K0003", "56K0004", "56K0005", "56K0001", "56K0002"])
        self.assertEqual(set(ReviewItem.objects.values_list("status", flat=True)), {"gone"})

    def three_nights_with_two_bad_pages(self, limit: str, message: str, **trouble) -> None:
        """Eight open dossiers of which the pages of 1 and 2 never answer properly again, and a limit of two in a row."""
        pages = {n: page(n) for n in range(1, 9)}
        self.store(pages)
        served, broken = pages | trouble.get("pages", {}), trouble.get("broken", ())
        first = Site(served, broken=broken)
        run = self.refresh(first, stop_after_missing=1, **{limit: 2})
        self.assertEqual(first.requested, ["56K0009", "56K0001", "56K0002"])
        self.assertIn(message, run.stopped)
        failed = Dossier.objects.get(number="1")
        self.assertEqual((failed.page_checked_at, failed.page_failed_at >= run.started_at), (None, True))
        served = served | {8: page(8, status="AANGENOMEN KAMER")}  # a change waits behind the two bad pages
        for night in (2, 3):
            site = Site(served, broken=broken)
            self.refresh(site, stop_after_missing=1, **{limit: 2})
            with self.subTest(night=night):  # every other open dossier is compared before the two are tried again
                self.assertEqual(site.requested, ["56K0009"] + [f"56K{n:04d}" for n in (3, 4, 5, 6, 7, 8, 1, 2)])
        self.assertEqual((Dossier.objects.get(number="8").status_labels, self.kinds()), (["AANGENOMEN KAMER"], ["status-changed"]))

    def test_requests_that_fail_every_night_do_not_keep_the_other_dossiers_waiting(self):
        self.three_nights_with_two_bad_pages("stop_after_failures", "2 requests in a row failed", broken={"56K0001", "56K0002"})

    def test_pages_the_parser_refuses_every_night_do_not_keep_the_other_dossiers_waiting(self):
        self.three_nights_with_two_bad_pages("stop_after_unreadable", "2 pages in a row could not be read", pages={1: GARBLED, 2: GARBLED})

    def test_an_unexpected_error_on_one_dossier_stops_that_dossier_only(self):
        self.store({1: page(1), 2: page(2)})
        from legislation import stagefinder

        real = stagefinder.rebuild_detected

        def finder(dossier):
            if dossier.number == "1":
                raise RuntimeError("finder bug")
            return real(dossier)

        with mock.patch("legislation.stagefinder.rebuild_detected", finder):
            run = self.refresh(Site({1: page(1, status="AANGENOMEN KAMER"), 2: page(2, status="VERWORPEN KAMER")}))
        self.assertEqual([d.status_labels for d in Dossier.objects.order_by("number")], [["HANGEND KAMER"], ["VERWORPEN KAMER"]])
        item = ReviewItem.objects.get()
        self.assertEqual((item.kind, item.key, item.status), ("refresh-page", "56K1", "open"))
        self.assertIn("RuntimeError: finder bug", item.message)
        self.assertEqual((run.counts["pages"]["unreadable"], run.counts["pages"]["changed"], ChangeEvent.objects.count()), (1, 1, 1))
        self.assertIn("1 step(s) failed", run.error)
        self.assertTrue(run.completed)

    def test_an_unexpected_error_on_one_text_stops_that_document_only(self):
        self.store({7: law(page(7)), 8: page(8)}, main_texts=False)
        from legislation import bulktexts

        real = bulktexts.read_document

        def reader(doc, *args, **kw):
            if doc.code_raw == "56K0007002":
                raise RuntimeError("extractor bug")
            return real(doc, *args, **kw)

        site = Site({7: law(page(7, kinds=ADOPTED)), 8: page(8, status="AANGENOMEN KAMER")}, bodies={"56K0007001": bill_pdf()})
        with mock.patch("legislation.bulktexts.read_document", reader):
            run = self.refresh(site, stop_after_missing=1)
        item = ReviewItem.objects.get()
        self.assertEqual((item.kind, item.key, item.dossier.code), ("refresh-text", "56K0007002", "56K7"))
        self.assertIn("RuntimeError: extractor bug", item.message)
        self.assertEqual(Dossier.objects.get(number="8").status_labels, ["AANGENOMEN KAMER"])  # the run went on
        # the request that may have been made is counted; dossier 8 lists no adopted text, so its main document is read
        self.assertEqual((site.requested, run.requests), (["56K0009", "56K0007", "56K0007001", "56K0008", "56K0008001"], 6))
        self.assertIn("1 step(s) failed", run.error)

    def test_a_lost_database_connection_still_ends_the_run(self):
        self.store({7: law(page(7)), 8: page(8)}, main_texts=False)
        from legislation import bulktexts

        for lost in (bulktexts._DatabaseLost("OperationalError: server closed the connection"), OperationalError("server closed the connection")):
            site = Site({7: law(page(7, kinds=ADOPTED, title=f"Titel {type(lost).__name__}")), 8: page(8, status="AANGENOMEN KAMER")})
            with self.subTest(lost=type(lost).__name__), mock.patch("legislation.bulktexts.read_document", side_effect=lost), self.assertRaises(type(lost)):
                self.refresh(site, stop_after_missing=1)
            run = RefreshRun.objects.first()
            # nothing is asked for after the document: the run did not go on to dossier 8, and reported no failed step
            self.assertEqual((site.requested[-1:], run.completed, ReviewItem.objects.count()), (["56K0007"] if site.requested else [], False, 0))
            self.assertEqual(Dossier.objects.get(number="8").status_labels, ["HANGEND KAMER"])
            self.assertIn("the run ended on an error", run.error)

    def test_stored_dossier_whose_page_is_gone_is_a_failure_not_a_missing_number(self):
        self.store({1: page(1)})
        run = self.refresh(Site({}), stop_after_missing=1)
        self.assertEqual((run.counts["pages"]["failed"], Dossier.objects.count()), (1, 1))
        self.assertIn("now answers 404", ReviewItem.objects.get().message)

    def test_second_run_right_after_the_first_creates_no_events(self):
        self.store({1: page(1)})
        changed = {1: page(1, status="AANGENOMEN KAMER", kinds=[("002", "AMENDEMENT")]), 2: page(2)}
        self.refresh(Site(changed))
        first = ChangeEvent.objects.count()
        snapshots, runs = SourceSnapshot.objects.count(), ImportRun.objects.count()
        run = self.refresh(Site(changed))
        # the status, the sheet listed and its text for dossier 1; dossier 2 is new and its main document is read with it
        self.assertEqual((first, ChangeEvent.objects.count(), SourceSnapshot.objects.count(), ImportRun.objects.count()), (5, 5, snapshots, runs))
        self.assertEqual((run.counts["pages"]["unchanged"], run.counts["events"]), (2, {}))

    def test_reading_stored_pages_again_creates_no_events(self):
        self.store({1: page(1), 2: page(2, **NO_STATUS)})
        store_as_misread(2)
        report = reparse_legislature(56)
        self.assertEqual((report.counts["changed"], ChangeEvent.objects.count(), RefreshRun.objects.count()), (1, 0, 0))

    def test_rows_made_by_an_older_parser_give_no_false_event(self):
        self.store({2: page(2, **NO_STATUS)})
        store_as_misread(2)  # status ["09/06/2024"], no submission date: what an older parser stored
        ImportRun.objects.filter(case_code="56K2").update(parser_versions={"dossier-fiche": "fiche-nl-0.4"})
        self.refresh(Site({2: page(2, calendar_extra="18/12/2026 &nbsp; GESTEMD <br>", **NO_STATUS)}))
        self.assertEqual(self.kinds(), ["calendar-added"])
        self.assertEqual(list(ImportRun.objects.filter(case_code="56K2").order_by("started_at", "id").values_list("origin", flat=True)), ["live", "reparse", "live"])

    def test_stored_copy_the_current_parser_refuses_stops_that_dossier(self):
        self.store({1: page(1)})
        ImportRun.objects.filter(case_code="56K1").update(parser_versions={"dossier-fiche": "fiche-nl-0.4"})
        real = __import__("sources.importer", fromlist=["parse_fiche"]).parse_fiche
        calls = []

        def refuse_the_stored_copy(raw, **kw):
            calls.append(1)
            if len(calls) == 2:  # the first call parses the new page, the second the stored copy
                raise ValueError("unknown layout")
            return real(raw, **kw)

        with mock.patch("sources.importer.parse_fiche", refuse_the_stored_copy):
            run = self.refresh(Site({1: page(1, status="AANGENOMEN KAMER")}))
        self.assertEqual((Dossier.objects.get().status_labels, ChangeEvent.objects.count(), run.counts["pages"]["unreadable"]), (["HANGEND KAMER"], 0, 1))
        self.assertIn("stored copy", ReviewItem.objects.get().message)

    def test_counts_that_do_not_add_up_roll_the_dossier_back(self):
        self.store({1: page(1)})
        with mock.patch("sources.refresh.written_as_parsed", return_value="2 documents were parsed and 1 is stored"):
            run = self.refresh(Site({1: page(1, status="AANGENOMEN KAMER")}))
        self.assertEqual((Dossier.objects.get().status_labels, ChangeEvent.objects.count()), (["HANGEND KAMER"], 0))
        self.assertIn("2 documents were parsed and 1 is stored", ReviewItem.objects.get(kind="refresh-page").message)
        self.assertNotEqual(run.error, "")
        self.assertEqual(refresh.written_as_parsed(2, 3, {"documents": [1, 2], "stage_events": [1, 2, 3]}), "")
        self.assertIn("3 calendar line", refresh.written_as_parsed(2, 3, {"documents": [1, 2], "stage_events": [1]}))

    def test_adopted_text_newly_listed_is_read_and_its_versions_found(self):
        self.store({7: law(page(7))}, main_texts=False)
        site = Site({7: law(page(7, kinds=ADOPTED))}, bodies={"56K0007001": bill_pdf(), "56K0007002": adopted_pdf()})
        run = self.refresh(site, stop_after_missing=1)
        self.assertEqual(site.requested, ["56K0008", "56K0007", "56K0007001", "56K0007002"])
        self.assertEqual(run.requests, 4)
        self.assertEqual(self.kinds(), ["document-listed", "text-stored", "text-stored", "version-found", "version-found"])
        text = ChangeEvent.objects.get(kind="text-stored", subject="56K0007002")
        self.assertEqual((text.snapshot.kind, text.snapshot_id, text.before), ("pdf", Document.objects.get(code_raw="56K0007002").text.snapshot_id, None))
        found = ChangeEvent.objects.get(kind="version-found", subject="d002")
        self.assertEqual((found.after["document"], found.after["label"], found.snapshot.kind), ("56K0007002", "Text adopted in committee (document 002)", "pdf"))
        self.assertEqual((TextStage.objects.count(), run.counts["texts"]["stored"], run.error), (2, 2, ""))
        # the paragraphs changed between the two versions are counted for the dossier the run wrote (work item 19)
        self.assertEqual((run.counts["summary"], ChangeSummary.objects.filter(dossier__number="7").counted().count()), ({"dossiers": 1}, 2))
        again = Site({7: law(page(7, kinds=ADOPTED))})
        self.refresh(again, stop_after_missing=1)
        self.assertEqual((again.requested, ChangeEvent.objects.count()), (["56K0008", "56K0007"], 5))

    def test_text_read_again_by_a_newer_extractor_gives_no_event(self):
        pages = {7: law(page(7, kinds=ADOPTED))}
        bodies = {"56K0007001": bill_pdf(), "56K0007002": adopted_pdf()}
        self.store(pages, main_texts=False)
        self.texts(Site(pages, bodies=bodies))
        DocumentText.objects.update(extractor_version="an-older-extractor")
        TextStage.objects.filter(key="d002").delete()  # what an older finder would have left out
        site = Site({7: law(page(7, kinds=ADOPTED, status="AANGENOMEN KAMER"))}, bodies=bodies)
        run = self.refresh(site, stop_after_missing=1)
        self.assertEqual((site.requested, self.kinds()), (["56K0008", "56K0007"], ["status-changed"]))
        self.assertEqual((run.counts["texts"], TextStage.objects.count()), ({"stored": 2}, 2))
        self.assertFalse(DocumentText.objects.filter(extractor_version="an-older-extractor").exists())

    def test_texts_the_budget_did_not_reach_are_read_first_by_the_next_run(self):
        self.store({7: law(page(7))}, main_texts=False)
        bodies = {"56K0007001": bill_pdf(), "56K0007002": adopted_pdf()}
        site = Site({7: law(page(7, kinds=ADOPTED))}, bodies=bodies)
        run = self.refresh(site, max_requests=3, stop_after_missing=1)
        self.assertEqual((site.requested, run.requests), (["56K0008", "56K0007", "56K0007001"], 3))
        self.assertEqual((DocumentText.objects.count(), run.counts["texts"]["no-budget"], run.error), (1, 1, ""))
        nxt = Site({7: law(page(7, kinds=ADOPTED))}, bodies=bodies)
        self.refresh(nxt, stop_after_missing=1)
        self.assertEqual(nxt.requested, ["56K0007002", "56K0008", "56K0007"])
        self.assertEqual((DocumentText.objects.count(), TextStage.objects.count()), (2, 2))
        self.assertEqual(self.kinds(), ["document-listed", "text-stored", "text-stored", "version-found", "version-found"])

    def test_text_stored_by_a_refresh_goes_into_the_search_index(self):
        # Work item 23: storing a text indexes it. The refresh stores through the same step, so the index is asked
        # for each text it stores, inside the storing transaction (on SQLite the call does nothing).
        from legislation import searchindex

        self.store({7: law(page(7))}, main_texts=False)
        site = Site({7: law(page(7, kinds=ADOPTED))}, bodies={"56K0007001": bill_pdf(), "56K0007002": adopted_pdf()})
        seen = []

        def index_text(doc_text):
            seen.append((doc_text.document.code_raw, transaction.get_connection().in_atomic_block))
            return real(doc_text)

        real = searchindex.index_text
        with mock.patch("legislation.searchindex.index_text", index_text):
            run = self.refresh(site, stop_after_missing=1)
        self.assertEqual((seen, run.counts["texts"]["stored"]), ([("56K0007001", True), ("56K0007002", True)], 2))

    @skipUnless(connection.vendor == "postgresql", "needs the PostgreSQL full-text index; on SQLite the search reads the stored text")
    def test_text_stored_by_a_refresh_is_found_by_the_search_without_running_the_build(self):
        from legislation.models import BlockSearch
        from legislation.searchindex import not_indexed

        self.store({7: law(page(7))}, main_texts=False)
        site = Site({7: law(page(7, kinds=ADOPTED))}, bodies={"56K0007001": bill_pdf(), "56K0007002": adopted_pdf()})
        self.refresh(site, stop_after_missing=1)
        self.assertEqual((DocumentText.objects.count(), not_indexed().count()), (2, 0))
        indexed = set(BlockSearch.objects.values_list("block__doc_text__document__code_raw", flat=True))
        self.assertEqual(indexed, {"56K0007001", "56K0007002"})
        word = next(w for w in re.findall(r"[a-z]{8,}", DocumentText.objects.get(document__code_raw="56K0007002").blocks.filter(role="body", language="nl").first().text.lower()))
        passages = self.client.get("/search/", {"q": word}).context["results"]["passages"]
        self.assertIn("56K0007002", {p["document"].code_raw for p in passages})

    def test_bill_that_appears_gets_the_text_of_its_main_document_in_the_same_run(self):
        """Work item 19b: a dossier that lists no adopted text has no versions, so the refresh never read its main
        document: a new bill had no text until `import_texts --scope main` was run by hand."""
        from legislation import searchindex

        self.store({1: page(1)})
        pages = {1: page(1), 2: law(page(2))}
        site, seen = Site(pages, bodies={"56K0002001": bill_pdf()}), []
        real = searchindex.index_text
        with mock.patch("legislation.searchindex.index_text", lambda doc_text: seen.append(doc_text.document.code_raw) or real(doc_text)):
            run = self.refresh(site)
        self.assertEqual(site.requested[:2], ["56K0002", "56K0002001"])  # the page, then the main document it lists
        text = DocumentText.objects.get(document__code_raw="56K0002001")
        self.assertTrue(text.blocks.filter(role="body", language="nl").exists())
        self.assertEqual((seen, run.counts["texts"], run.error), (["56K0002001"], {"stored": 1}, ""))  # indexed for the search as any stored text
        event = ChangeEvent.objects.get(kind="text-stored")
        self.assertEqual((event.dossier.code, event.subject, event.before, event.after["copy"], event.snapshot_id, event.run_id),
                         ("56K2", "56K0002001", None, text.snapshot.sha256, text.snapshot_id, run.pk))
        self.assertContains(self.client.get("/d/56K2/doc/001/"), "Deze wet regelt een aangelegenheid.")
        self.assertContains(self.client.get("/changes/?dossier=56K2"), "Text of document 56K0002001 stored")
        found = self.client.get("/search/", {"q": "aangelegenheid"}).context["results"]["passages"]
        self.assertIn("56K0002001", {p["document"].code_raw for p in found if p.get("document")})  # the new bill is found by the search
        again = Site(pages, bodies={"56K0002001": bill_pdf()})
        quiet = self.refresh(again)
        self.assertEqual((again.pdfs(), quiet.counts["events"], quiet.counts["texts"]), ([], {}, {}))  # held: not asked for again

    def test_changed_dossier_without_an_adopted_text_gets_its_main_text_only_when_it_holds_none(self):
        self.store({1: page(1), 2: page(2)}, main_texts=False)
        self.texts(Site({1: page(1)}), scope="main", first=1, last=1)  # dossier 1 holds its main text, dossier 2 does not
        site = Site({1: page(1, status="VERWORPEN KAMER"), 2: page(2, status="VERWORPEN KAMER")})
        run = self.refresh(site, stop_after_missing=1)
        self.assertEqual((site.pdfs(), run.counts["texts"]), (["56K0002001"], {"stored": 1}))
        self.assertEqual(sorted(ChangeEvent.objects.values_list("dossier__number", "kind")), [("1", "status-changed"), ("2", "status-changed"), ("2", "text-stored")])

    def test_main_text_the_limit_did_not_reach_is_read_first_by_the_next_run(self):
        self.store({1: page(1)})
        pages = {1: page(1), 2: page(2)}
        site = Site(pages)
        run = self.refresh(site, max_requests=1)  # the page of the new number takes the one request
        self.assertEqual((site.requested, run.counts["texts"], DocumentText.objects.filter(document__dossier__number="2").count()), (["56K0002"], {"no-budget": 1}, 0))
        self.assertIn("the limit of 1 requests", run.stopped)
        later = Site(pages)
        self.refresh(later)
        self.assertEqual((later.requested[0], DocumentText.objects.filter(document__dossier__number="2").count()), ("56K0002001", 1))  # owed by the earlier run
        self.assertEqual(sorted(ChangeEvent.objects.values_list("kind", flat=True)), ["dossier-new", "text-stored"])

    def test_main_document_that_cannot_be_fetched_is_reported_and_asked_for_again(self):
        self.store({1: page(1)})
        pages = {1: page(1), 2: page(2)}
        run = self.refresh(Site(pages, broken={"56K0002001"}))
        item = ReviewItem.objects.get()
        self.assertEqual((item.kind, item.key, item.dossier.code, item.status), ("refresh-text", "56K0002001", "56K2", "open"))
        self.assertEqual((run.counts["texts"], Dossier.objects.filter(number="2").count(), self.kinds()), ({"failed": 1}, 1, ["dossier-new"]))  # the page stays written
        self.assertIn("1 step(s) failed", run.error)
        again = Site(pages)
        run = self.refresh(again)
        self.assertEqual((again.requested[0], run.error, ReviewItem.objects.get().status, self.kinds()), ("56K0002001", "", "gone", ["dossier-new", "text-stored"]))

    def test_main_documents_that_fail_every_night_do_not_keep_the_rest_of_the_run_waiting(self):
        """Five new bills whose main document never answers are owed by every later run, which asks for them first. A
        row of failures among the texts owed ends that step, not the run: a new number and a changed page are still read."""
        self.store({1: page(1)})
        pages = {n: page(n) for n in range(1, 7)}
        broken = {f"56K000{n}001" for n in range(2, 7)}
        first = self.refresh(Site(pages, broken=broken))
        self.assertEqual((first.counts["texts"], first.stopped), ({"failed": 5}, ""))
        later = pages | {7: page(7), 1: page(1, status="AANGENOMEN KAMER")}
        for night in (2, 3):
            site, said = Site(later, broken=broken), []
            run = self.refresh(site, log=said.append)
            with self.subTest(night=night):
                self.assertEqual(site.requested[:5], sorted(broken))  # owed, asked for first, once each
                self.assertEqual([row["step"] for row in said if row["outcome"] == "left"], ["texts"])  # the log says the step was left
                self.assertEqual(site.pdfs().count("56K0002001"), 1)
                self.assertEqual((run.stopped, run.counts["texts"].get("failed")), ("", 5))
                self.assertIn("5 step(s) failed", run.error)
                self.assertEqual((Dossier.objects.filter(number="7").count(), Dossier.objects.get(number="1").status_labels), (1, ["AANGENOMEN KAMER"]))

    def test_a_site_that_answers_nothing_still_stops_the_run_after_the_texts_owed(self):
        self.store({1: page(1)})
        pages = {n: page(n) for n in range(1, 4)}
        broken = {"56K0002001", "56K0003001"}
        self.refresh(Site(pages, broken=broken), stop_after_failures=2)
        site = Site(pages, broken=broken | {"56K0004", "56K0005", "56K0001", "56K0002", "56K0003"})
        run = self.refresh(site, stop_after_failures=2, stop_after_missing=5)
        # two texts owed, then two numbers: four requests to a site in trouble, and the run ends and says so
        self.assertEqual(site.requested, ["56K0002001", "56K0003001", "56K0004", "56K0005"])
        self.assertIn("2 requests in a row failed", run.stopped)
        self.assertIn("2 requests in a row failed", run.error)

    def test_text_owed_that_failed_comes_after_one_that_was_never_asked_for(self):
        self.store({1: page(1)})
        pages = {n: page(n) for n in range(1, 5)}
        broken = {"56K0002001", "56K0003001"}
        first = Site(pages, broken=broken)
        run = self.refresh(first, max_requests=5)  # pages 2, 3 and 4 and the two files that fail: none left for the file of 4
        self.assertEqual((first.requested, run.counts["texts"]), (["56K0002", "56K0002001", "56K0003", "56K0003001", "56K0004"], {"failed": 2, "no-budget": 1}))
        site = Site(pages, broken=broken)
        run = self.refresh(site, stop_after_failures=2)
        self.assertEqual(site.requested[:3], ["56K0004001", "56K0002001", "56K0003001"])  # behind the two bad ones it would never be read
        self.assertEqual((DocumentText.objects.filter(document__code_raw="56K0004001").count(), run.stopped), (1, ""))
        self.assertIn("56K0001", site.requested)  # the open dossiers were still compared
        third = Site(pages, broken={"56K0003001"})
        self.refresh(third, stop_after_failures=2)
        self.assertEqual(third.requested[:2], ["56K0002001", "56K0003001"])  # the one that failed longest ago first

    def test_main_document_whose_stored_file_cannot_be_read_is_not_read_again_when_the_page_changes(self):
        """The file is in the archive and the reader refused it: reading it again gives the same. It is reported once, its
        review item stays open, and a later change of the dossier page does not make every night a night with a failed step."""
        self.store({1: page(1)})
        bodies = {"56K0002001": b"%PDF-1.4 broken"}
        run = self.refresh(Site({1: page(1), 2: page(2)}, bodies=bodies))
        self.assertEqual(run.counts["texts"], {"unreadable": 1})
        self.assertIn("1 step(s) failed", run.error)
        site = Site({1: page(1), 2: page(2, status="VERWORPEN KAMER")}, bodies=bodies)
        run = self.refresh(site)
        self.assertEqual((site.pdfs(), run.counts["texts"], run.error), ([], {}, ""))
        self.assertEqual((ReviewItem.objects.get().status, Dossier.objects.get(number="2").status_labels), ("open", ["VERWORPEN KAMER"]))

    def test_main_document_answered_by_something_else_is_asked_for_again_when_the_page_changes(self):
        self.store({1: page(1)})
        self.refresh(Site({1: page(1), 2: page(2)}, bodies={"56K0002001": b"<html>Onderhoud</html>"}))
        site = Site({1: page(1), 2: page(2, status="AANGENOMEN KAMER")})
        run = self.refresh(site)
        self.assertEqual((site.pdfs(), run.counts["texts"], ReviewItem.objects.get().status), (["56K0002001"], {"stored": 1}, "gone"))

    def test_main_document_that_is_not_a_pdf_is_reported_and_not_stored(self):
        self.store({1: page(1)})
        run = self.refresh(Site({1: page(1), 2: page(2)}, bodies={"56K0002001": b"<html>Onderhoud</html>"}))
        self.assertEqual((run.counts["texts"], DocumentText.objects.filter(document__dossier__number="2").count()), ({"not-pdf": 1}, 0))
        self.assertEqual((ReviewItem.objects.get().kind, self.kinds()), ("refresh-text", ["dossier-new"]))

    def test_text_that_cannot_be_read_opens_an_item_that_a_page_import_leaves_open(self):
        self.store({7: law(page(7))}, main_texts=False)
        changed = {7: law(page(7, kinds=ADOPTED))}
        run = self.refresh(Site(changed, bodies={"56K0007001": bill_pdf(), "56K0007002": b"<html>Onderhoud</html>"}), stop_after_missing=1)
        item = ReviewItem.objects.get()
        self.assertEqual((item.kind, item.key, item.dossier.code, item.status), ("refresh-text", "56K0007002", "56K7", "open"))
        self.assertEqual((run.counts["texts"]["stored"], run.counts["texts"]["not-pdf"]), (1, 1))
        self.assertIn("1 step(s) failed", run.error)
        with mock.patch("sources.importer.fetch", Site(changed)):
            import_legislature(56, 7, 7, refresh_days=0, stop_after_missing=0, stop_after_failures=0, policy=policy())
        self.assertEqual(ReviewItem.objects.get().status, "open")
        again = Site(changed)
        run = self.refresh(again, stop_after_missing=1)
        self.assertEqual((again.requested, run.error), (["56K0008", "56K0007"], ""))  # the answer is archived: not asked for again

    def test_change_summary_runs_for_touched_dossiers_and_is_not_required(self):
        self.store({1: page(1), 2: page(2)})
        run = self.refresh(Site({1: page(1, status="AANGENOMEN KAMER"), 2: page(2)}))
        self.assertEqual(run.counts["summary"], {"dossiers": 1})  # the real step: a dossier with one version has nothing to count
        with mock.patch("sources.refresh.change_summariser", return_value=None):  # a checkout without that code
            absent = self.refresh(Site({1: page(1, status="VERWORPEN KAMER"), 2: page(2)}))
        self.assertEqual((absent.counts["summary"], absent.error), ({"not installed": 1}, ""))
        seen = []
        with mock.patch("sources.refresh.change_summariser", return_value=lambda dossier: seen.append(dossier.code) or []):
            present = self.refresh(Site({1: page(1), 2: page(2, status="AANGENOMEN KAMER")}))
        self.assertEqual((seen, present.counts["summary"]), (["56K2"], {"dossiers": 1}))

    def test_change_summary_that_fails_for_a_dossier_is_reported_and_undoes_nothing(self):
        self.store({1: page(1), 2: page(2)})

        def fails(dossier):
            raise RuntimeError("cannot count")

        with mock.patch("sources.refresh.change_summariser", return_value=fails):
            run = self.refresh(Site({1: page(1, status="AANGENOMEN KAMER"), 2: page(2)}))
        item = ReviewItem.objects.get()
        self.assertEqual((item.kind, item.key, item.dossier.code), ("refresh-summary", "56K1", "56K1"))
        self.assertIn("cannot count", item.message)
        self.assertEqual((Dossier.objects.get(number="1").status_labels, ChangeEvent.objects.count(), run.counts["summary"]), (["AANGENOMEN KAMER"], 1, {"dossiers": 0}))
        self.assertIn("1 step(s) failed", run.error)
        # the next run tries the count again, although the page is unchanged, and closes the item when it succeeds
        seen = []
        with mock.patch("sources.refresh.change_summariser", return_value=lambda dossier: seen.append(dossier.code) or []):
            again = self.refresh(Site({1: page(1, status="AANGENOMEN KAMER"), 2: page(2)}))
        self.assertEqual((seen, again.counts["summary"], again.error, ReviewItem.objects.get().status), (["56K1"], {"dossiers": 1}, "", "gone"))

    def test_a_count_that_is_owed_is_not_made_for_a_dossier_that_got_a_case_file(self):
        self.store({1: page(1), 2: page(2)})

        def killed(dossier):
            raise KeyboardInterrupt

        with mock.patch("sources.refresh.change_summariser", return_value=killed), self.assertRaises(KeyboardInterrupt):
            self.refresh(Site({1: page(1, status="AANGENOMEN KAMER"), 2: page(2)}))
        ImportRun.objects.create(case_code="56K1", started_at=timezone.now(), origin="offline", parser_versions={"dossier-fiche": "x", "plenary-report": "y"})
        seen = []
        with mock.patch("sources.refresh.change_summariser", return_value=lambda dossier: seen.append(dossier.code) or []):
            run = self.refresh(Site({1: page(1, status="AANGENOMEN KAMER"), 2: page(2)}))
        self.assertEqual((seen, run.counts["summary"], run.error), ([], {"dossiers": 0}, ""))

    def two_versions(self) -> dict:
        """Dossier 7 with a bill and an adopted text, both read, and its changed paragraphs counted; dossier 8 beside it."""
        from reader.changes import summarise

        pages = {7: law(page(7, kinds=ADOPTED)), 8: page(8)}
        self.store(pages, main_texts=False)
        self.texts(Site(pages, bodies={"56K0007001": bill_pdf(), "56K0007002": adopted_pdf()}))
        with transaction.atomic():
            summarise(Dossier.objects.get(number="7"))
        self.assertEqual(ChangeSummary.objects.filter(dossier__number="7").counted().count(), 2)
        return pages

    def test_an_interrupted_run_leaves_the_dossiers_it_wrote_counted(self):
        pages = self.two_versions()
        site = Site(pages | {7: law(page(7, kinds=ADOPTED, status="AANGENOMEN KAMER"))}, interrupt={"56K0008"})
        with self.assertRaises(KeyboardInterrupt):
            self.refresh(site, stop_after_missing=1)
        run = RefreshRun.objects.get()
        self.assertEqual((self.kinds(), run.completed, run.counts["summary"]), (["status-changed"], False, {"dossiers": 1}))
        self.assertEqual(ChangeSummary.objects.filter(dossier__number="7").counted().count(), 2)

    def test_the_next_run_counts_what_a_run_that_did_not_finish_left_uncounted(self):
        pages = self.two_versions()
        changed = pages | {7: law(page(7, kinds=ADOPTED, status="AANGENOMEN KAMER"))}

        def killed(dossier):
            raise KeyboardInterrupt

        with mock.patch("sources.refresh.change_summariser", return_value=killed), self.assertRaises(KeyboardInterrupt):
            self.refresh(Site(changed), stop_after_missing=1)
        self.assertEqual((self.kinds(), ChangeSummary.objects.filter(dossier__number="7").count()), (["status-changed"], 0))
        run = self.refresh(Site(changed), stop_after_missing=1)
        self.assertEqual((run.counts["summary"], run.counts["events"], run.error), ({"dossiers": 1}, {}, ""))
        self.assertEqual(ChangeSummary.objects.filter(dossier__number="7").counted().count(), 2)
        with mock.patch("sources.refresh.change_summariser", side_effect=AssertionError("nothing is left to count")):
            later = self.refresh(Site(changed), stop_after_missing=1)
        self.assertEqual(later.counts["summary"], {})

    def test_bulk_import_counts_a_comparison_by_the_refresh_as_a_reading(self):
        pages = {1: page(1)}
        long_ago = timezone.now() - timedelta(days=40)
        with mock.patch("django.utils.timezone.now", return_value=long_ago):
            self.store(pages)
        self.refresh(Site(pages))
        site = Site(pages)
        with mock.patch("sources.importer.fetch", site):
            report = import_legislature(56, 1, 1, refresh_days=30, stop_after_missing=0, stop_after_failures=0, policy=policy())
        self.assertEqual((report.counts["fresh"], site.requested), (1, []))

    def test_bad_arguments_and_an_unknown_legislature_are_refused(self):
        self.store({1: page(1)})
        for bad in (dict(max_requests=0), dict(stop_after_missing=0), dict(gap_window=-1), dict(stop_after_failures=-1), dict(stop_after_unreadable=-1)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.refresh(Site({}), **bad)
        site = Site({})
        with mock.patch("sources.importer.fetch", site), self.assertRaisesMessage(ValueError, "no dossier of legislature 57"):
            run_refresh(57, max_requests=5, policy=policy())
        self.assertEqual((site.requested, RefreshRun.objects.count()), ([], 0))


class LockTests(RefreshBase):
    def open_run(self, alive_minutes_ago: int) -> RefreshRun:
        then = timezone.now() - timedelta(minutes=alive_minutes_ago)
        return RefreshRun.objects.create(legislature=56, started_at=then - timedelta(minutes=30), alive_at=then, max_requests=5)

    def test_the_database_allows_one_open_run(self):
        self.open_run(1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.open_run(0)
        RefreshRun.objects.update(ended_at=timezone.now())
        self.open_run(0)  # closed runs do not block

    def test_second_run_is_refused_with_the_age_of_the_open_one_and_makes_no_request(self):
        self.store({1: page(1)})
        self.open_run(90)
        site = Site({1: page(1)})
        with self.assertRaises(RefreshLocked) as raised:
            self.refresh(site)
        self.assertIn("last sign of life 1 h 30 min ago", str(raised.exception))
        self.assertIn("--clear-stale-lock", str(raised.exception))
        self.assertEqual((site.requested, RefreshRun.objects.count(), RefreshRun.objects.get().ended_at), ([], 1, None))

    def test_stale_lock_is_cleared_only_by_the_option_and_not_while_the_run_is_alive(self):
        self.store({1: page(1)})
        alive = self.open_run(1)
        out = StringIO()
        with self.assertRaisesMessage(CommandError, "probably still running"):
            call_command("refresh", "56", "--clear-stale-lock", stdout=out)
        self.assertIsNone(RefreshRun.objects.get().ended_at)
        RefreshRun.objects.filter(pk=alive.pk).update(alive_at=timezone.now() - timedelta(hours=2))
        call_command("refresh", "56", "--clear-stale-lock", stdout=out)
        cleared = RefreshRun.objects.get()
        self.assertIsNotNone(cleared.ended_at)
        self.assertIn("closed by an operator", cleared.error)
        self.assertIn("closed the run that started", out.getvalue())
        with self.assertRaisesMessage(CommandError, "no refresh run is open"):
            call_command("refresh", "56", "--clear-stale-lock", stdout=StringIO())
        run = self.refresh(Site({1: page(1)}))
        self.assertEqual(run.error, "")


class CommandTests(RefreshBase):
    def command(self, site, *args, pings=None, ping_error=None):
        out, err = StringIO(), StringIO()

        def get(url):
            pings.append(url)
            if ping_error:
                raise ping_error

        patches = [mock.patch("sources.importer.fetch", site), mock.patch("sources.fetch.FetchPolicy.from_settings", policy)]
        if pings is not None:
            patches.append(mock.patch("sources.checkin._get", get))
        try:
            for p in patches:
                p.start()
            call_command("refresh", "56", "--stop-after-missing", "1", *args, stdout=out, stderr=err)
        finally:
            for p in patches:
                p.stop()
            self.out, self.err = out.getvalue(), err.getvalue()

    def test_command_prints_counts_writes_a_log_and_the_run_row(self):
        self.store({n: page(n) for n in (1, 2, 3)})
        self.command(Site({1: page(1, status="AANGENOMEN KAMER"), 2: page(2), 3: page(3)}), "--max-requests", "3")
        self.assertIn("requests made: 3 of at most 3", self.out)
        self.assertIn("3 dossier(s) not final", self.out)
        self.assertIn("every open dossier is revisited within 2 run(s)", self.out)
        self.assertIn("status-changed: 1", self.out)
        self.assertIn("limit of 3 requests", self.out)
        (log,) = (Path(self.archive_dir) / "var" / "bulk").glob("56K-refresh-*.jsonl")
        lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([(e["code"], e["outcome"]) for e in lines], [("56K4", "missing"), ("56K1", "changed"), ("56K2", "unchanged")])
        run = RefreshRun.objects.get()
        self.assertEqual((run.requests, run.max_requests, run.legislature, bool(run.ended_at)), (3, 3, 56, True))

    def test_command_exits_with_an_error_when_a_step_failed(self):
        self.store({1: page(1), 2: page(2)})
        with self.assertRaisesMessage(CommandError, "1 step(s) failed"):
            self.command(Site({1: GARBLED, 2: page(2, status="AANGENOMEN KAMER")}))
        self.assertIn("56K1: unreadable", self.err)
        self.assertEqual(Dossier.objects.get(number="2").status_labels, ["AANGENOMEN KAMER"])  # the run went on

    def test_command_promises_no_revisit_when_the_run_stopped_on_trouble(self):
        self.store({n: page(n) for n in range(1, 6)})
        with self.assertRaisesMessage(CommandError, "2 requests in a row failed"):
            self.command(Site({}, broken={"56K0001", "56K0002"}), "--stop-after-failures", "2")
        self.assertIn("requests made: 3 of at most", self.out)
        self.assertNotIn("revisited within", self.out)
        self.assertNotIn("was gone through", self.out)
        self.assertIn("this run stopped before it had gone through the open dossiers", self.out)

    @override_settings(REFRESH_CHECKIN_URL="https://checks.example.org/ping/abc")
    def test_a_run_that_is_told_to_stop_closes_its_row_and_checks_in_as_failed(self):
        self.store({1: page(1), 2: page(2)})

        class Stopped(Site):  # what "docker stop" or systemd's timeout does while the second page is being asked for
            def __call__(self, url, policy=None):
                if url.endswith("56K0002.html"):
                    signal.raise_signal(signal.SIGTERM)
                return super().__call__(url, policy)

        pings, handler = [], signal.getsignal(signal.SIGTERM)
        with self.assertRaises(KeyboardInterrupt):
            self.command(Stopped({1: page(1, status="AANGENOMEN KAMER"), 2: page(2)}), pings=pings)
        run = RefreshRun.objects.get()
        self.assertIsNotNone(run.ended_at)
        self.assertIn("interrupted before it finished", run.error)
        self.assertEqual((pings[-1], run.counts["pages"]["changed"], ChangeEvent.objects.count()), ("https://checks.example.org/ping/abc/fail", 1, 1))
        self.assertIs(signal.getsignal(signal.SIGTERM), handler, "the command puts the earlier handler back")
        self.command(Site({1: page(1, status="AANGENOMEN KAMER"), 2: page(2)}), pings=[])  # no lock is left behind
        self.assertEqual(RefreshRun.objects.filter(ended_at__isnull=True).count(), 0)

    def test_command_refuses_bad_numbers_and_a_legislature_without_dossiers(self):
        for args in (("--max-requests", "0"), ("--gap-window", "-1")):
            with self.subTest(args=args), self.assertRaises(CommandError):
                self.command(Site({}), *args)
        with self.assertRaisesMessage(CommandError, "no dossier of legislature 56"):
            self.command(Site({}))

    @override_settings(REFRESH_CHECKIN_URL="https://checks.example.org/ping/abc")
    def test_check_in_at_start_and_end(self):
        self.store({1: page(1)})
        pings = []
        self.command(Site({1: page(1)}), pings=pings)
        self.assertEqual(pings, ["https://checks.example.org/ping/abc/start", "https://checks.example.org/ping/abc"])
        pings = []
        with self.assertRaises(CommandError):
            self.command(Site({1: GARBLED}), pings=pings)
        self.assertEqual(pings, ["https://checks.example.org/ping/abc/start", "https://checks.example.org/ping/abc/fail"])

    @override_settings(REFRESH_CHECKIN_URL="https://checks.example.org/ping/abc")
    def test_a_run_refused_by_the_lock_checks_in_as_failed(self):
        self.store({1: page(1)})
        RefreshRun.objects.create(legislature=56, started_at=timezone.now(), alive_at=timezone.now(), max_requests=5)
        pings, site = [], Site({1: page(1)})
        with self.assertRaisesMessage(CommandError, "another refresh run is open"):
            self.command(site, pings=pings)
        self.assertEqual((pings[-1], site.requested), ("https://checks.example.org/ping/abc/fail", []))

    @override_settings(REFRESH_CHECKIN_URL="https://checks.example.org/ping/abc")
    def test_failed_check_in_does_not_fail_the_run(self):
        self.store({1: page(1)})
        pings = []
        self.command(Site({1: page(1, status="AANGENOMEN KAMER")}), pings=pings, ping_error=OSError("no route to host"))
        self.assertEqual(len(pings), 2)
        self.assertIn("check-in failed", self.err)
        self.assertIn("no route to host", self.err)
        self.assertEqual((RefreshRun.objects.get().error, ChangeEvent.objects.count()), ("", 1))

    def test_no_check_in_when_the_setting_is_empty(self):
        self.store({1: page(1)})
        pings = []
        self.command(Site({1: page(1)}), pings=pings)
        self.assertEqual(pings, [])


class CheckinTests(SimpleTestCase):
    HOSTS = ("www.dekamer.be", "dekamer.be", "www.lachambre.be", "lachambre.be")

    def test_address_must_be_https_and_not_a_source_host(self):
        self.assertEqual(checkin.checked_url("", self.HOSTS), "")
        self.assertEqual(checkin.checked_url(" https://checks.example.org/ping/abc/ ", self.HOSTS), "https://checks.example.org/ping/abc")
        self.assertEqual(checkin.checked_url("https://notdekamer.be/x", self.HOSTS), "https://notdekamer.be/x")  # another name, not a part of it
        for bad in ("http://checks.example.org/ping/abc", "https://www.dekamer.be/x", "https://DEKAMER.be/x", "https://lachambre.be/x", "ftp://example.org/x",
                    "https://user:secret@example.org/x", "https://example.org:8443/x", "https:///x", "checks.example.org/ping", "https://example.org/x?run=1",
                    "https://example.org/x#frag", "https://exa mple.org/x", "https://www.dekamer.be./x", "https://dekamer.be./x",
                    "https://DeKamer.BE../x", "https://data.dekamer.be/x", "https://www.lachambre.be.:443/x"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                checkin.checked_url(bad, self.HOSTS)

    def test_settings_refuse_a_request_limit_below_one(self):
        from parliamentgit.settings import _whole_number

        for bad in ("0", "-5", "many"):
            with self.subTest(bad=bad), mock.patch.dict("os.environ", {"REFRESH_MAX_REQUESTS": bad}), self.assertRaisesMessage(ImproperlyConfigured, "REFRESH_MAX_REQUESTS"):
                _whole_number("REFRESH_MAX_REQUESTS", "600", 1)
        with mock.patch.dict("os.environ"):
            os.environ.pop("REFRESH_MAX_REQUESTS", None)
            self.assertEqual(_whole_number("REFRESH_MAX_REQUESTS", "600", 1), 600)

    def test_settings_refuse_a_bad_address_by_name(self):
        from parliamentgit.settings import refresh_checkin_url

        with self.assertRaisesMessage(ImproperlyConfigured, "REFRESH_CHECKIN_URL"):
            refresh_checkin_url("http://checks.example.org/ping/abc")
        self.assertEqual(refresh_checkin_url(""), "")

    def test_a_bad_address_in_the_running_settings_is_never_requested(self):
        for bad in ("http://checks.example.org/ping/abc", "https://www.dekamer.be/x"):
            with self.subTest(bad=bad), override_settings(REFRESH_CHECKIN_URL=bad), mock.patch("sources.checkin._get") as get:
                problems = []
                self.assertFalse(checkin.ping("/start", report=problems.append))
                get.assert_not_called()
                self.assertIn("refused", problems[0])

    def test_only_the_three_addresses_exist_and_redirects_are_refused(self):
        with override_settings(REFRESH_CHECKIN_URL="https://checks.example.org/ping/abc"), mock.patch("sources.checkin._get") as get:
            with self.assertRaises(ValueError):
                checkin.ping("/other")
            self.assertTrue(checkin.ping("/fail"))
            get.assert_called_once_with("https://checks.example.org/ping/abc/fail")
        with self.assertRaisesMessage(OSError, "redirect"):
            checkin._NoRedirect().redirect_request(None, None, 302, "Found", {}, "https://www.dekamer.be/")
        self.assertNotIn("contact", checkin.USER_AGENT.lower())


class PagesTests(RefreshBase):
    def changed(self):
        self.store({1: page(1), 7: law(page(7))}, main_texts=False)
        self.texts(Site({1: page(1)}), scope="main", first=1, last=1)  # dossier 1 holds its bill; dossier 7 gets its texts in the run
        return self.refresh(Site({1: page(1, status="AANGENOMEN KAMER"), 7: law(page(7, kinds=ADOPTED))},
                                 bodies={"56K0007001": bill_pdf(), "56K0007002": adopted_pdf()}))

    def test_recent_changes_page_lists_filters_and_refuses_what_it_does_not_know(self):
        self.changed()
        response = self.client.get("/changes/")
        self.assertContains(response, "<h1>Recent changes</h1>", html=True)
        self.assertContains(response, "HANGEND KAMER")
        self.assertContains(response, "AANGENOMEN KAMER")
        self.assertContains(response, 'href="/d/56K7/"')
        self.assertContains(response, "found by software and not checked by an editor")
        self.assertContains(response, "6 changes")
        only = self.client.get("/changes/?kind=status-changed")
        self.assertContains(only, "1 change of this kind")
        self.assertNotContains(only, 'href="/d/56K7/"')
        self.assertContains(self.client.get("/changes/?dossier=56K7"), "5 changes")
        self.assertEqual(self.client.get("/changes/?kind=nonsense").status_code, 400)
        self.assertEqual(self.client.get("/changes/?sort=up").status_code, 400)
        self.assertEqual(self.client.get("/changes/?dossier=zzz").status_code, 400)
        self.assertEqual(self.client.get("/changes/?dossier=56K999").status_code, 404)
        self.assertContains(self.client.get("/"), 'href="/changes/"')

    def test_recent_changes_are_paged_newest_first(self):
        run = self.changed()
        event = ChangeEvent.objects.filter(kind="status-changed").get()
        start = timezone.now() - timedelta(days=3)
        ChangeEvent.objects.bulk_create(ChangeEvent(dossier=event.dossier, kind="other", subject=f"title {i:02d}", before={"title": f"oud {i:02d}"},
                                                    after={"title": f"nieuw {i:02d}"}, snapshot=event.snapshot, run=run, detected_at=start + timedelta(minutes=i))
                                        for i in range(54))
        first = self.client.get("/changes/")
        self.assertContains(first, "Page 1 of 2")
        self.assertContains(first, "nieuw 53")
        self.assertNotContains(first, "nieuw 05")
        second = self.client.get("/changes/?page=2")
        self.assertContains(second, "nieuw 05")
        self.assertContains(second, "nieuw 00")
        self.assertContains(first, 'href="?page=2"')
        self.assertContains(self.client.get("/changes/?kind=other"), 'href="?kind=other&amp;page=2"')
        self.assertEqual(self.client.get("/changes/?page=x").status_code, 400)

    def test_changed_since_the_last_run(self):
        self.assertContains(self.client.get("/changes/latest/"), "No refresh run has finished yet")
        self.changed()
        response = self.client.get("/changes/latest/")
        self.assertContains(response, "Changed since the last run")
        self.assertContains(response, "compared 2 dossier pages")
        self.assertContains(response, "6 changes")
        quiet = self.refresh(Site({1: page(1, status="AANGENOMEN KAMER"), 7: law(page(7, kinds=ADOPTED))}))
        self.assertEqual(quiet.counts["events"], {})
        response = self.client.get("/changes/latest/")
        self.assertContains(response, "found no change")
        self.assertContains(response, "compared 2 dossier pages")
        self.refresh(Site({1: GARBLED, 7: law(page(7, kinds=ADOPTED))}))
        self.assertContains(self.client.get("/changes/latest/"), "met problems")

    def test_a_run_that_did_not_finish_is_not_shown_as_a_run_that_found_nothing(self):
        self.store({1: page(1), 2: page(2)})
        with self.assertRaises(KeyboardInterrupt):
            self.refresh(Site({1: page(1), 2: page(2)}, interrupt={"56K0001"}))
        run = RefreshRun.objects.get()
        self.assertEqual((run.problems, run.completed, "interrupted" in run.error), ([], False, True))
        response = self.client.get("/changes/latest/")
        self.assertContains(response, "This run did not finish")
        self.assertNotContains(response, "found no change")
        self.assertContains(response, "recorded no change before it ended")
        self.assertNotContains(response, "interrupted before it finished")  # the messages are the review desk's
        self.store({3: page(3)})
        done = self.refresh(Site({1: page(1), 2: page(2), 3: page(3)}))
        self.assertTrue(done.completed)
        self.assertNotContains(self.client.get("/changes/latest/"), "did not finish")

    def test_a_run_closed_by_an_operator_is_shown_as_not_finished(self):
        self.store({1: page(1)})
        RefreshRun.objects.create(legislature=56, started_at=timezone.now() - timedelta(hours=3), alive_at=timezone.now() - timedelta(hours=2), max_requests=5)
        call_command("refresh", "56", "--clear-stale-lock", stdout=StringIO())
        self.assertContains(self.client.get("/changes/latest/"), "This run did not finish")

    def test_changed_since_the_last_run_is_paged(self):
        run = self.changed()
        event = ChangeEvent.objects.filter(kind="status-changed").get()
        ChangeEvent.objects.bulk_create(ChangeEvent(dossier=event.dossier, kind="other", subject=f"title {i:02d}", before={"title": f"oud {i:02d}"},
                                                    after={"title": f"nieuw {i:02d}"}, snapshot=event.snapshot, run=run,
                                                    detected_at=run.started_at - timedelta(minutes=60 - i)) for i in range(54))
        first = self.client.get("/changes/latest/")
        self.assertContains(first, "60 changes in 2 dossiers")
        self.assertContains(first, "Page 1 of 2")
        self.assertContains(first, 'href="?page=2"')
        self.assertNotContains(first, "nieuw 05")
        self.assertEqual(first.content.count(b"<tr"), 51)  # the heading and fifty changes (each row of a change carries its anchor)
        second = self.client.get("/changes/latest/?page=2")
        self.assertContains(second, "nieuw 05")
        self.assertContains(second, "60 changes in 2 dossiers")
        self.assertEqual(second.content.count(b"<tr"), 11)
        self.assertEqual(self.client.get("/changes/latest/?page=3").status_code, 404)
        self.assertEqual(self.client.get("/changes/latest/?page=0").status_code, 400)
        self.assertEqual(self.client.get("/changes/latest/?kind=other").status_code, 400)

    def test_the_pages_answer_a_head_request(self):
        self.changed()
        for url in ("/changes/", "/changes/latest/", "/d/56K1/"):
            with self.subTest(url=url):
                self.assertEqual(self.client.head(url).status_code, 200)
        self.assertEqual(self.client.post("/changes/").status_code, 405)

    def test_only_what_the_source_printed_is_marked_as_dutch(self):
        self.store({1: page(1), 7: law(page(7))})
        self.refresh(Site({1: page(1, status="AANGENOMEN KAMER", title="Een andere titel"), 4: page(4), 7: law(page(7, kinds=ADOPTED))},
                          bodies={"56K0007001": bill_pdf(), "56K0007002": adopted_pdf()}), stop_after_missing=3, gap_window=5)
        html = self.client.get("/changes/").content.decode()
        self.assertNotIn('<td lang="nl">', html)
        for dutch in ("HANGEND KAMER", "AANGENOMEN KAMER", "Wetsvoorstel nummer 4", "AANGENOMEN TEKST", "Een andere titel"):
            with self.subTest(dutch=dutch):
                self.assertIn(f'<span lang="nl">{dutch}</span>', html)
        marked = " ".join(re.findall(r'<span lang="nl">(.*?)</span>', html, re.S))
        for english in ("document(s) listed", "status printed", "filed ", "page(s) read", "digest of the copy", "Text adopted in committee"):
            with self.subTest(english=english):
                self.assertIn(english, html)
                self.assertNotIn(english, marked)

    def test_a_failed_step_of_the_refresh_is_not_published_with_the_dossier(self):
        self.store({1: page(1)})
        run = self.refresh(Site({1: page(1)}, broken={"56K0001"}))
        dossier = Dossier.objects.get()
        self.assertEqual((ReviewItem.objects.get().kind, dossier.review_items.filter(status="open").count()), ("refresh-fetch", 1))
        self.assertEqual(len(run.problems), 1)
        self.assertEqual(self.client.get("/api/v1/dossiers/56K1/").json()["open_review_items"], [])
        self.assertEqual(dossier.review_items.editorial().count(), 0)

    def test_overview_lists_the_recent_changes_of_the_dossier(self):
        self.changed()
        response = self.client.get("/d/56K1/")
        self.assertContains(response, "<h2>Recent changes</h2>", html=True)
        self.assertContains(response, "Status as printed")
        self.assertContains(response, 'href="/changes/?dossier=56K1"')
        self.store({3: page(3)})
        self.assertNotContains(self.client.get("/d/56K3/"), "Recent changes</h2>")

    def test_review_desk_lists_runs_and_events_read_only(self):
        self.changed()
        get_user_model().objects.create_superuser("editor", "editor@example.org", "a-long-password-1")
        self.client.login(username="editor", password="a-long-password-1")
        self.assertContains(self.client.get("/review/sources/refreshrun/"), "56")
        self.assertEqual(self.client.get("/review/sources/refreshrun/add/").status_code, 403)
        run = RefreshRun.objects.get()
        self.assertEqual(self.client.post(f"/review/sources/refreshrun/{run.pk}/delete/", {"post": "yes"}).status_code, 403)
        self.assertEqual(self.client.get("/review/sources/changeevent/").status_code, 200)
        self.assertEqual(self.client.get("/review/sources/changeevent/add/").status_code, 403)
        self.assertEqual(RefreshRun.objects.count(), 1)
