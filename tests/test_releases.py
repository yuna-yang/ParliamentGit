import json

from django.core.management import CommandError, call_command
from django.test import Client

from releases.export import digest, export_dossier
from releases.models import Release
from sources.importer import import_case
from sources.models import Dossier, ImmutableError, ReviewItem

from .test_compare import case
from .test_import_and_reader import ImportBase

EXPECT = """
[expect]
[[expect.document]]
number = "001"
"""


def publish(c, *extra, note="First release"):
    import io

    out = io.StringIO()
    call_command("publish_release", str(c.manifest_path), "--note", note, *extra, stdout=out)
    return out.getvalue()


class ReleaseTests(ImportBase):
    def setUp(self):
        super().setUp()
        from .test_compare import STAGES

        self.case = case(STAGES + EXPECT)
        import_case(self.case.manifest(), offline=True)
        # The generated case has an amendment sheet without amendments, which is rightly sent to review; settle it here.
        ReviewItem.objects.filter(status="open").update(status="dismissed", note="generated test document")

    def test_publish_freezes_the_state(self):
        self.assertIn("release 1 published", publish(self.case))
        r = Release.objects.get()
        self.assertEqual((r.number, r.dossier_code, r.sha256), (1, "55K9999", digest(r.payload)))
        self.assertEqual(r.payload["format"], "parliamentgit-dossier-1")
        self.assertEqual([s["key"] for s in r.payload["text_stages"]], ["bill", "committee", "plenary"])
        frozen_title = r.payload["dossier"]["title"]
        Dossier.objects.update(title="Changed afterwards")
        page = self.client.get("/r/1/d/55K9999/")
        self.assertContains(page, frozen_title)
        self.assertNotContains(page, "Changed afterwards")
        self.assertContains(page, "It is the latest release of this dossier.")
        api = self.client.get("/api/v1/releases/1/")
        self.assertEqual(api.json()["dossier"]["title"], frozen_title)
        self.assertEqual(api["ETag"], f'"{r.sha256}"')
        self.assertIn("immutable", api["Cache-Control"])
        self.assertEqual(api["Access-Control-Allow-Origin"], "*")
        for asked in (api["ETag"], "W/" + api["ETag"], '"other", ' + api["ETag"], "*"):
            not_modified = self.client.get("/api/v1/releases/1/", headers={"If-None-Match": asked})
            self.assertEqual((not_modified.status_code, not_modified["ETag"], not_modified["Access-Control-Allow-Origin"]), (304, api["ETag"], "*"), asked)
        self.assertEqual(self.client.get("/api/v1/releases/1/", headers={"If-None-Match": '"other"'}).status_code, 200)
        self.assertEqual(self.client.get("/api/v1/dossiers/55K9999/").json()["dossier"]["title"], "Changed afterwards")
        self.assertRedirects(self.client.get("/r/1/"), "/r/1/d/55K9999/")
        self.assertContains(self.client.get("/d/55K9999/"), "Release 1</a>")

    def test_second_release_only_when_something_changed(self):
        publish(self.case)
        with self.assertRaisesMessage(CommandError, "nothing changed since release 1"):
            publish(self.case, note="again")
        Dossier.objects.update(title="Corrected title")
        self.assertIn("release 2 published", publish(self.case, note="Title corrected"))
        self.assertContains(self.client.get("/r/1/d/55K9999/"), "A newer release exists")
        self.assertEqual([r["number"] for r in self.client.get("/api/v1/releases/").json()["releases"]], [2, 1])
        self.assertEqual(self.client.get("/api/v1/dossiers/").json()["dossiers"][0]["latest_release"], 2)

    def test_counting_the_paragraphs_is_not_a_change_of_the_dossier(self):
        """The stored paragraph counts are derived from the versions a release already holds; they come and go with
        every count run (and carry its time), so they are no part of what a release freezes."""
        from legislation.models import ChangeSummary
        from reader.changes import summarise

        d = Dossier.objects.get()
        before = digest(export_dossier(d))
        publish(self.case)
        self.assertEqual(len(summarise(d)), 2)  # counted for the first time: Dutch and French
        self.assertEqual(digest(export_dossier(d)), before)
        with self.assertRaisesMessage(CommandError, "nothing changed since release 1"):
            publish(self.case, note="after the first count")
        counted = self.client.get("/api/v1/dossiers/55K9999/").json()["change_summary"]
        ChangeSummary.objects.all().delete()  # what storing the versions again does
        self.assertEqual(digest(export_dossier(d)), before)
        self.assertTrue(all(entry["written"] for entry in summarise(d)))  # the same counts, made at another moment
        with self.assertRaisesMessage(CommandError, "nothing changed since release 1"):
            publish(self.case, note="after counting again")
        self.assertEqual(Release.objects.count(), 1)
        again = self.client.get("/api/v1/dossiers/55K9999/").json()["change_summary"]
        self.assertEqual([(e["language"], e["unchanged"], e["reworded"]) for e in again], [(e["language"], e["unchanged"], e["reworded"]) for e in counted])
        self.assertEqual(len(again), 2)
        self.assertNotIn("change_summary", Release.objects.get().payload)
        self.assertNotIn("change_summary", self.client.get("/api/v1/releases/1/").json())

    def test_comparison_that_read_the_printed_lines_is_not_offered_as_the_frozen_one(self):
        """A release holds each paragraph on one line. The working comparison reads a broken word from the stored
        lines; the comparison under the release cannot, so the two differ and the working page must not call them the same."""
        from legislation.models import TextBlock, TextStage

        committee = TextStage.objects.get(key="committee")
        block = TextBlock.objects.get(doc_text__document=committee.document, language="nl", text__startswith="De wet treedt in werking")
        TextBlock.objects.filter(pk=block.pk).update(text="De wet treedt in wer\u00ad\nking op de dag van de publicatie.")
        publish(self.case)
        working = self.client.get("/d/55K9999/compare/?from=bill&to=committee&lang=nl").content.decode()
        self.assertIn("1 paragraph changed, 0 moved, 0 added, 0 removed, 1 unchanged", working)
        self.assertIn("1 word broken at the end of a line", working)
        self.assertNotIn("as frozen in release 1", working)
        frozen = self.client.get("/r/1/d/55K9999/compare/?from=bill&to=committee&lang=nl").content.decode()
        self.assertIn("1 paragraph changed, 0 moved, 0 added, 0 removed, 1 unchanged", frozen)  # the frozen paragraphs, without line ends
        self.assertIn("without its printed line ends", frozen)
        self.assertIn("made before the software left out notes at the foot of a page holds them among its paragraphs", frozen)
        self.assertNotIn("broken at the end of a line in one version", frozen)
        cited = self.client.get("/d/55K9999/compare/change/?from=bill&to=committee&lang=nl&row=0&change=0").content.decode()
        self.assertNotIn("Frozen in release 1", cited)  # the change is numbered by a comparison the release cannot make

    def test_comparison_of_a_release_shows_no_stored_counts(self):
        """The stored counts are of the working copy's first and last version and are remade at any time; the comparison
        under a release shows only what the release froze, so the block of counts stands on the working page alone."""
        from reader.changes import summarise

        publish(self.case)
        self.assertEqual(len(summarise(Dossier.objects.get())), 2)
        working = self.client.get("/d/55K9999/compare/")
        self.assertContains(working, 'id="text-changed"')
        self.assertContains(working, "Text changed in the Chamber")
        for url in ("/r/1/d/55K9999/compare/", "/r/1/d/55K9999/compare/?lang=fr", "/r/1/d/55K9999/"):
            with self.subTest(url=url):
                frozen = self.client.get(url)
                self.assertEqual(frozen.status_code, 200)
                self.assertNotContains(frozen, 'id="text-changed"')
                self.assertNotContains(frozen, "Text changed in the Chamber")

    def test_refusals(self):
        with self.assertRaisesMessage(CommandError, "--note must say"):
            publish(self.case, note="  ")
        item = ReviewItem.objects.filter(status="open").first()
        if item is None:
            from django.utils import timezone

            d = Dossier.objects.get()
            item = ReviewItem.objects.create(dossier=d, kind="test", key="k", message="An unsettled point", first_seen=timezone.now(),
                                             last_seen=timezone.now(), last_run=d.last_run)
        with self.assertRaisesMessage(CommandError, "review item(s) are open"):
            publish(self.case)
        publish(self.case, "--allow-open-review")
        r = Release.objects.get()
        self.assertGreaterEqual(r.open_review_items, 1)
        self.assertContains(self.client.get("/r/1/d/55K9999/"), "Points under review when this was published")
        self.assertEqual(Release.objects.count(), 1)

    def test_an_item_the_scheduled_refresh_left_is_not_a_point_under_review(self):
        """A dossier read in bulk can get a case file later; an item the refresh opened for a failed request then stays
        open (the refresh never touches the dossier again). It is an operator's matter and is not published."""
        from django.utils import timezone

        d = Dossier.objects.get()
        ReviewItem.objects.create(dossier=d, kind="refresh-fetch", key=d.code, message="https://www.dekamer.be/x: TimeoutError: timed out",
                                  first_seen=timezone.now(), last_seen=timezone.now())
        self.assertIn("release 1 published", publish(self.case))
        r = Release.objects.get()
        self.assertEqual((r.open_review_items, r.payload["open_review_items"]), (0, []))
        self.assertNotContains(self.client.get("/r/1/d/55K9999/"), "TimeoutError")

    def test_failed_case_check_blocks_publication(self):
        bad = case(__import__("tests.test_compare", fromlist=["STAGES"]).STAGES + EXPECT.replace('"001"', '"042"'))
        import_case(bad.manifest(), offline=True)
        with self.assertRaisesMessage(CommandError, "the case check failed"):
            publish(bad)
        self.assertEqual(Release.objects.count(), 0)

    def test_release_cannot_be_changed_or_deleted(self):
        publish(self.case)
        r = Release.objects.get()
        r.note = "rewritten"
        for action in (r.save, r.delete, lambda: Release.objects.all().delete(), lambda: Release.objects.update(note="x")):
            with self.assertRaises(ImmutableError):
                action()
        self.assertEqual(Release.objects.get().note, "First release")

    def test_api_is_read_only_and_reports_unknown(self):
        publish(self.case)
        c = Client()
        for url in ("/api/v1/", "/api/v1/dossiers/", "/api/v1/dossiers/55K9999/", "/api/v1/releases/", "/api/v1/releases/1/", "/r/1/d/55K9999/"):
            self.assertEqual(c.get(url).status_code, 200, url)
            self.assertEqual(c.post(url).status_code, 405, url)
        for url in ("/api/v1/releases/7/", "/api/v1/dossiers/55K1/", "/r/7/", "/r/1/d/55K1234/"):
            self.assertEqual(c.get(url).status_code, 404, url)
        self.assertIn("working copy", c.get("/api/v1/dossiers/55K9999/").json()["state"])

    def test_release_page_links_only_to_official_hosts_and_survives_an_old_layout(self):
        publish(self.case)
        r = Release.objects.get()
        payload = r.payload
        payload["documents"][0]["pdf_url"] = "https://evil.example/x.pdf"
        from django.db import connection
        import json as _json

        with connection.cursor() as cur:  # going around the model on purpose: a release cannot be changed through it
            cur.execute("UPDATE releases_release SET payload = %s WHERE id = %s", [_json.dumps(payload), r.pk])
        self.assertNotContains(self.client.get("/r/1/d/55K9999/"), "evil.example")
        with connection.cursor() as cur:
            cur.execute("UPDATE releases_release SET payload = %s WHERE id = %s", [_json.dumps({"format": "older"}), r.pk])
        page = self.client.get("/r/1/d/55K9999/")
        self.assertContains(page, "can no longer display")
        self.assertContains(page, "/api/v1/releases/1/")

    def test_export_is_stable_json(self):
        d = Dossier.objects.get()
        a, b = export_dossier(d), export_dossier(d)
        self.assertEqual(digest(a), digest(b))
        json.dumps(a)
