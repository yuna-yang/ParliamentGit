"""Atom feeds of the recorded changes: the document, the entries, the addresses, conditional requests, the pages."""
import html
import xml.etree.ElementTree as ET
from datetime import timedelta
from unittest import mock

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.http import http_date

from legislation.models import TextStage
from reader.topics import MAIN_DESCRIPTOR
from sources.models import ChangeEvent, RefreshRun, SourceSnapshot

from . import search_builder as make

SITE = "https://site.example"
A = "{http://www.w3.org/2005/Atom}"
ANIMALS = "WELZIJN VAN DIEREN"
ODD = "FISCALITEIT <b>&"
CC_BY = "https://creativecommons.org/licenses/by/4.0/"


def links(node, rel: str) -> list[str]:
    return [link.get("href") for link in node.findall(f"{A}link") if link.get("rel") == rel]


@override_settings(SITE_URL=SITE, DATA_LICENCE_NAME="CC BY 4.0", DATA_LICENCE_URL=CC_BY)
class FeedBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.k1 = make.dossier(1, "Wetsvoorstel <script>alert(1)</script> & dieren", **{MAIN_DESCRIPTOR: ANIMALS})
        cls.k2 = make.dossier(2, "Wetsontwerp over dierenwelzijn", **{MAIN_DESCRIPTOR: ANIMALS})
        cls.k3 = make.dossier(3, "Wetsvoorstel over belastingen", **{MAIN_DESCRIPTOR: ODD})
        cls.k4 = make.dossier(4, "Voorstel zonder descriptor")
        cls.k5 = make.dossier(5, "Nog een voorstel zonder descriptor")
        cls.start = timezone.now().replace(microsecond=0) - timedelta(days=2)
        cls.night = RefreshRun.objects.create(legislature=56, started_at=cls.start, alive_at=cls.start, ended_at=cls.start + timedelta(hours=1),
                                            max_requests=5, completed=True)
        pdf = make.snapshot("https://www.dekamer.be/FLWB/PDF/56/0002/56K0002001.pdf")
        cls.status = cls.event(cls.k1, "status-changed", before=["HANGEND KAMER"], after=["AANGENOMEN KAMER"], minutes=1)
        cls.listed = cls.event(cls.k2, "document-listed", "56K0002002", after={"type_label": "AMENDEMENT", "filed_on": "2026-03-12"}, minutes=2)
        cls.milestone = cls.event(cls.k2, "milestone-added", "chamber_vote_on", after="2026-03-19", minutes=3)
        cls.calendar = cls.event(cls.k3, "calendar-added", "", minutes=4,
                                 after={"on": "2026-03-20", "stage_label": "2. PLENAIRE VERGADERING KAMER", "label": "AANGENOMEN", "organ": ""})
        cls.text = cls.event(cls.k2, "text-stored", "56K0002001", after={"pages": 12, "copy": "ab" * 32}, minutes=5, snapshot=pdf)
        cls.version = cls.event(cls.k2, "version-found", "d001", after={"label": "Text as introduced", "document": "56K0002001"}, minutes=6, snapshot=pdf)
        cls.new = cls.event(cls.k1, "dossier-new", after={"title": cls.k1.title, "documents": ["56K0001001"], "status_labels": []}, minutes=7)
        cls.other = cls.event(cls.k4, "other", "title", before={"title": "Oude titel"}, after={"title": "Nieuwe titel"}, minutes=8)

    @classmethod
    def event(cls, dossier, kind, subject="", before=None, after=None, minutes=0, snapshot=None, at=None) -> ChangeEvent:
        return ChangeEvent.objects.create(dossier=dossier, kind=kind, subject=subject, before=before, after=after, run=cls.night,
                                          snapshot=snapshot or dossier.latest_snapshot, detected_at=at or cls.start + timedelta(minutes=minutes))

    @classmethod
    def prepared_by_an_editor(cls, dossier) -> None:
        TextStage.objects.create(dossier=dossier, key="introduced", order=0, label="Introduced", document=dossier.documents.get(), origin="editor")

    def feed(self, path: str, **headers):
        response = self.client.get(path, **headers)
        self.assertEqual(response.status_code, 200, response.content[:300])
        return ET.fromstring(response.content)  # the standard library parser refuses a document that is not well formed

    def entries(self, path: str) -> dict:
        return {entry.findtext(f"{A}id"): entry for entry in self.feed(path).findall(f"{A}entry")}

    def entry(self, event: ChangeEvent, path: str = "/changes/feed/"):
        return self.entries(path)[f"{SITE}/changes/#event-{event.pk}"]

    def summary(self, event: ChangeEvent) -> str:
        return self.entry(event).findtext(f"{A}summary")


class DocumentTests(FeedBase):
    def test_site_feed_is_an_atom_document_with_what_the_format_requires(self):
        response = self.client.get("/changes/feed/")
        self.assertEqual(response["Content-Type"], "application/atom+xml; charset=utf-8")
        root = ET.fromstring(response.content)
        self.assertEqual(root.tag, f"{A}feed")
        self.assertEqual(root.findtext(f"{A}title"), "Belgian Law Diff: recorded changes")
        self.assertEqual(root.findtext(f"{A}id"), f"{SITE}/changes/feed/")
        self.assertEqual(root.findtext(f"{A}author/{A}name"), "Belgian Law Diff")
        self.assertEqual(links(root, "self"), [f"{SITE}/changes/feed/"])
        self.assertEqual(links(root, "alternate"), [f"{SITE}/changes/"])
        self.assertEqual(root.findtext(f"{A}updated"), self.other.detected_at.isoformat())
        entries = root.findall(f"{A}entry")
        self.assertEqual([e.findtext(f"{A}id") for e in entries],
                         [f"{SITE}/changes/#event-{e.pk}" for e in (self.other, self.new, self.version, self.text, self.calendar, self.milestone, self.listed, self.status)])
        for entry in entries:
            for needed in ("id", "title", "updated", "published", "summary"):
                self.assertTrue(entry.findtext(f"{A}{needed}"), needed)
            self.assertEqual(entry.find(f"{A}summary").get("type"), "html")
            self.assertEqual(len(links(entry, "alternate")), 1)
        first = self.entry(self.status)
        when = self.status.detected_at.isoformat()
        self.assertEqual((first.findtext(f"{A}updated"), first.findtext(f"{A}published")), (when, when))
        self.assertEqual(links(first, "alternate"), [f"{SITE}/d/56K1/"])
        self.assertEqual(links(first, "via"), ["https://www.dekamer.be/flwb/html/56/N/56K0001.html"])

    def test_subtitle_says_what_is_covered_and_what_is_not(self):
        subtitle = self.feed("/changes/feed/").findtext(f"{A}subtitle")
        self.assertIn("only from this site's first refresh run onwards", subtitle)
        self.assertIn("only for what the refresh reads", subtitle)
        self.assertIn("not when it happened at the Chamber", subtitle)
        self.assertIn("At most 100", subtitle)

    def test_rights_name_the_licence_of_the_compilation(self):
        root = self.feed("/changes/feed/")
        rights = root.findtext(f"{A}rights")
        self.assertIn("Official acts carry no copyright in Belgium", rights)
        self.assertIn(f"CC BY 4.0 ({CC_BY})", rights)
        self.assertEqual(links(root, "license"), [CC_BY])
        with override_settings(DATA_LICENCE_NAME="", DATA_LICENCE_URL=""):
            root = self.feed("/changes/feed/")
        self.assertIn("licence not yet chosen by the publisher", root.findtext(f"{A}rights"))
        self.assertEqual(links(root, "license"), [])

    def test_at_most_a_hundred_entries_the_newest(self):
        ChangeEvent.objects.bulk_create(ChangeEvent(dossier=self.k5, kind="other", subject="title", before={"title": f"oud {i:03d}"},
                                                    after={"title": f"nieuw {i:03d}"}, snapshot=self.k5.latest_snapshot, run=self.night,
                                                    detected_at=self.start + timedelta(hours=1, minutes=i)) for i in range(120))
        titles = [e.findtext(f"{A}title") for e in self.feed("/changes/feed/").findall(f"{A}entry")]
        self.assertEqual(len(titles), 100)
        self.assertEqual((titles[0], titles[-1]), ("56K5: other change on the dossier page: title: nieuw 119", "56K5: other change on the dossier page: title: nieuw 020"))

    def test_ids_are_unique_and_the_same_in_every_answer_and_every_feed(self):
        first = [e.findtext(f"{A}id") for e in self.feed("/changes/feed/").findall(f"{A}entry")]
        again = [e.findtext(f"{A}id") for e in self.feed("/changes/feed/").findall(f"{A}entry")]
        self.assertEqual(first, again)
        self.assertEqual(len(set(first)), len(first))
        wanted = f"{SITE}/changes/#event-{self.status.pk}"
        for path in ("/changes/feed/", "/changes/feed/?kind=status-changed", "/d/56K1/feed/", reverse("topic-feed", args=[ANIMALS])):
            self.assertIn(wanted, self.entries(path), path)

    def test_addresses_come_from_the_setting_not_from_the_host_header(self):
        response = self.client.get("/changes/feed/", HTTP_HOST="127.0.0.1")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(b"127.0.0.1", response.content)
        self.assertIn(f'href="{SITE}/changes/feed/"'.encode(), response.content)

    def test_without_a_site_address_feeds_are_offered_only_in_debug_mode(self):
        with override_settings(SITE_URL=""):
            for path in ("/changes/feed/", "/d/56K1/feed/", reverse("topic-feed", args=[ANIMALS])):
                self.assertEqual(self.client.get(path).status_code, 404, path)
            for path in ("/changes/", "/d/56K1/", reverse("topic", args=[ANIMALS])):
                page = self.client.get(path)
                self.assertEqual(page.status_code, 200, path)
                self.assertNotContains(page, "atom+xml")
                self.assertNotContains(page, "/feed/")
            with override_settings(DEBUG=True):
                root = self.feed("/changes/feed/")
                self.assertEqual(links(root, "self"), ["http://testserver/changes/feed/"])
                self.assertContains(self.client.get("/changes/"), 'href="http://testserver/changes/feed/"')


class EntryTests(FeedBase):
    def test_titles_name_the_dossier_and_what_changed_with_the_values_as_printed(self):
        titles = {event.kind: self.entry(event).findtext(f"{A}title")
                  for event in (self.status, self.listed, self.milestone, self.calendar, self.text, self.version, self.new, self.other)}
        self.assertEqual(titles, {
            "status-changed": "56K1: status changed from HANGEND KAMER to AANGENOMEN KAMER",
            "document-listed": "56K2: document 56K0002002 listed: AMENDEMENT",
            "milestone-added": "56K2: date added: Chamber vote (date as listed): 19 March 2026",
            "calendar-added": "56K3: line added to the procedure calendar: 20 March 2026 · 2. PLENAIRE VERGADERING KAMER · AANGENOMEN",
            "text-stored": "56K2: text of document 56K0002001 stored",
            "version-found": "56K2: version found by software: Text as introduced (document 56K0002001) (not checked by an editor)",
            "dossier-new": "56K1: dossier read for the first time: Wetsvoorstel <script>alert(1)</script> & dieren",
            "other": "56K4: other change on the dossier page: title: Nieuwe titel",
        })

    def test_status_without_a_printed_value_and_a_long_title_are_worded_and_cut(self):
        none = self.event(self.k5, "status-changed", before=[], after=["HANGEND KAMER", "AANGENOMEN SENAAT"], minutes=20)
        self.assertEqual(self.entry(none).findtext(f"{A}title"), "56K5: status changed from no status printed to HANGEND KAMER · AANGENOMEN SENAAT")
        long = self.event(self.k5, "other", "title", before={"title": "kort"}, after={"title": "w" * 200}, minutes=21)
        self.assertEqual(self.entry(long).findtext(f"{A}title"), "56K5: other change on the dossier page: title: " + "w" * 120 + " …")
        self.assertIn("w" * 200, self.summary(long))
        gone = self.event(self.k2, "version-changed", "d001", before={"label": "Text as introduced", "document": "56K0002001"}, after=None, minutes=22)
        self.assertEqual(self.entry(gone).findtext(f"{A}title"),
                         "56K2: version found by software changed: no longer found (not checked by an editor)")

    def test_summary_gives_before_and_after_the_printed_title_and_what_the_time_means(self):
        summary = self.summary(self.status)
        self.assertIn('Before: <span lang="nl">HANGEND KAMER</span>', summary)
        self.assertIn('After: <span lang="nl">AANGENOMEN KAMER</span>', summary)
        self.assertIn(f'<a href="{SITE}/d/56K1/">56K1</a>', summary)
        self.assertIn(html.escape(self.k1.title), summary)
        when = self.status.detected_at
        self.assertIn(f"{when:%d %B %Y}".lstrip("0") + f" at {when:%H:%M} UTC", summary)
        self.assertIn("not when it happened at the Chamber", summary)
        self.assertNotIn("The date the Chamber's page prints", summary)
        self.assertIn('<a href="https://www.dekamer.be/flwb/html/56/N/56K0001.html">official dossier page</a>', summary)
        self.assertIn(self.k1.latest_snapshot.sha256, summary)
        self.assertIn("Before: no earlier value", self.summary(self.listed))

    def test_a_date_the_page_prints_is_pointed_out(self):
        for event in (self.listed, self.milestone, self.calendar):
            self.assertIn("The date the Chamber's page prints is given above", self.summary(event), event.kind)
        self.assertIn("filed 12 March 2026", self.summary(self.listed))
        undated = self.event(self.k2, "document-listed", "56K0002003", after={"type_label": "VERSLAG", "filed_on": None}, minutes=30)
        self.assertNotIn("The date the Chamber's page prints", self.summary(undated))

    def test_a_version_found_by_software_says_so_in_the_summary(self):
        self.assertIn("found by software, not checked by an editor", self.summary(self.version))
        for event in (self.version, self.text):  # this site's own work: the time is not a date of the Chamber, and no change there
            self.assertIn("That is when this site stored the text or located the version; it is not a date of the Chamber", self.summary(event))
            self.assertNotIn("noticed the change", self.summary(event))
        self.assertIn('<a href="https://www.dekamer.be/FLWB/PDF/56/0002/56K0002001.pdf">official PDF</a>', self.summary(self.text))

    def test_text_printed_by_the_source_cannot_become_markup(self):
        response = self.client.get("/changes/feed/")
        self.assertNotIn(b"<script", response.content)
        summary = self.summary(self.new)
        self.assertNotIn("<script", summary)  # what a reader renders as HTML
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; &amp; dieren", summary)
        odd = self.feed(reverse("topic-feed", args=[ODD]))
        self.assertIn(ODD, odd.findtext(f"{A}title"))

    def test_a_character_xml_does_not_allow_is_replaced_and_the_feed_still_answers(self):
        title = "Titel met \x1b escape en een\x0cpaginasprong"
        odd = make.dossier(7, title, **{MAIN_DESCRIPTOR: ANIMALS})
        status = self.event(odd, "status-changed", before=["HANGEND\x01KAMER"], after=["AAN\x02GENOMEN"], minutes=60)
        self.event(self.k3, "calendar-added", "", minutes=61,
                   after={"on": "2026-03-20", "stage_label": "2. PLENAIRE\x0b VERGADERING", "label": "AAN\x1fGENOMEN", "organ": ""})
        other = self.event(self.k4, "other", "title", before={"title": "oud"}, after={"title": "ok \ufffe en \uffff"}, minutes=62)
        linked = make.snapshot("https://www.dekamer.be/flwb/html/56/N/56K\x0b0005.html", "dossier-fiche")
        via = self.event(self.k5, "other", "title", before={"title": "a"}, after={"title": "b"}, minutes=63, snapshot=linked)
        for path in ("/changes/feed/", "/changes/feed/?kind=other", "/d/56K7/feed/", "/d/56K3/feed/", "/d/56K4/feed/", "/d/56K5/feed/",
                     reverse("topic-feed", args=[ANIMALS]), reverse("topic-feed", args=[ODD])):
            self.feed(path)  # answered, and well formed
        self.assertEqual(self.entry(status).findtext(f"{A}title"), "56K7: status changed from HANGEND\ufffdKAMER to AAN\ufffdGENOMEN")
        self.assertIn("Titel met \ufffd escape en een\ufffdpaginasprong", self.summary(status))
        self.assertIn("Titel met \ufffd escape", self.feed("/d/56K7/feed/").findtext(f"{A}subtitle"))
        self.assertEqual(self.entry(other).findtext(f"{A}title"), "56K4: other change on the dossier page: title: ok \ufffd en \ufffd")
        self.assertEqual(links(self.entry(via), "via"), ["https://www.dekamer.be/flwb/html/56/N/56K\ufffd0005.html"])
        odd.refresh_from_db()
        status.refresh_from_db()
        self.assertEqual((odd.title, status.after), (title, ["AAN\x02GENOMEN"]))  # what is stored stays as it was read
        for path in ("/changes/", "/d/56K7/"):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_an_address_that_is_not_on_an_official_host_is_not_linked(self):
        elsewhere = make.snapshot("https://example.org/56K0005.html", "dossier-fiche")
        event = self.event(self.k5, "other", "title", before={"title": "a"}, after={"title": "b"}, minutes=40, snapshot=elsewhere)
        entry = self.entry(event)
        self.assertEqual(links(entry, "via"), [])
        self.assertNotIn("example.org", entry.findtext(f"{A}summary"))


class ScopeTests(FeedBase):
    def test_kind_narrows_the_site_feed_and_is_checked_as_on_the_page(self):
        root = self.feed("/changes/feed/?kind=status-changed")
        self.assertEqual([e.findtext(f"{A}title") for e in root.findall(f"{A}entry")], ["56K1: status changed from HANGEND KAMER to AANGENOMEN KAMER"])
        self.assertEqual(links(root, "self"), [f"{SITE}/changes/feed/?kind=status-changed"])
        self.assertEqual(root.findtext(f"{A}id"), f"{SITE}/changes/feed/?kind=status-changed")
        self.assertEqual(links(root, "alternate"), [f"{SITE}/changes/?kind=status-changed"])
        self.assertEqual(root.findtext(f"{A}title"), "Belgian Law Diff: recorded changes (status changed)")
        refused = self.client.get("/changes/feed/?kind=nonsense")
        self.assertEqual(refused.status_code, 400)
        self.assertIn(b"Unknown kind of change", refused.content)
        for path in ("/changes/feed/?sort=up", "/changes/feed/?kind=other&kind=other", "/changes/feed/?dossier=56K1", "/d/56K1/feed/?kind=other",
                     reverse("topic-feed", args=[ANIMALS]) + "?page=2"):
            self.assertEqual(self.client.get(path).status_code, 400, path)

    def test_dossier_feed_holds_the_changes_of_that_dossier_only(self):
        root = self.feed("/d/56K2/feed/")
        self.assertEqual({e.findtext(f"{A}id") for e in root.findall(f"{A}entry")},
                         {f"{SITE}/changes/#event-{e.pk}" for e in (self.listed, self.milestone, self.text, self.version)})
        self.assertEqual(root.findtext(f"{A}title"), "Belgian Law Diff: changes of dossier 56K2")
        self.assertIn("Wetsontwerp over dierenwelzijn", root.findtext(f"{A}subtitle"))
        self.assertEqual((links(root, "self"), links(root, "alternate")), ([f"{SITE}/d/56K2/feed/"], [f"{SITE}/d/56K2/"]))
        self.assertEqual(links(self.feed("/d/56K0002/feed/"), "self"), [f"{SITE}/d/56K2/feed/"])  # named by the stored code
        self.assertEqual(self.client.get("/d/56K999/feed/").status_code, 404)

    def test_dossier_without_a_recorded_change_gives_a_valid_empty_feed_that_says_so(self):
        root = self.feed("/d/56K5/feed/")
        self.assertEqual(root.findall(f"{A}entry"), [])
        self.assertIn("No change has been recorded for this dossier yet", root.findtext(f"{A}subtitle"))
        for needed in ("id", "title", "updated"):
            self.assertTrue(root.findtext(f"{A}{needed}"), needed)
        self.assertEqual(root.findtext(f"{A}updated"), self.night.ended_at.isoformat())
        self.assertEqual(root.findtext(f"{A}author/{A}name"), "Belgian Law Diff")

    def test_dossier_the_refresh_does_not_follow_says_that_instead(self):
        self.prepared_by_an_editor(self.k5)
        subtitle = self.feed("/d/56K5/feed/").findtext(f"{A}subtitle")
        self.assertIn("An editor prepared this dossier and the scheduled refresh does not follow it", subtitle)
        self.assertIn("No change is recorded for this dossier.", subtitle)
        self.assertNotIn("yet", subtitle.split("Changes are recorded")[0])

    def test_dossier_an_editor_prepared_after_changes_were_recorded_keeps_them_and_says_that_no_more_come(self):
        self.assertNotIn("An editor prepared", self.feed("/d/56K2/feed/").findtext(f"{A}subtitle"))
        self.prepared_by_an_editor(self.k2)
        root = self.feed("/d/56K2/feed/")
        self.assertEqual(len(root.findall(f"{A}entry")), 4)
        self.assertIn("An editor prepared this dossier and the scheduled refresh does not follow it: no new change is recorded for it.", root.findtext(f"{A}subtitle"))

    def test_empty_feed_before_any_run_is_as_old_as_the_newest_stored_copy(self):
        ChangeEvent.objects.all().delete()
        RefreshRun.objects.all().delete()
        newest = SourceSnapshot.objects.order_by("-retrieved_at").first().retrieved_at
        first = self.client.get("/changes/feed/")
        root = ET.fromstring(first.content)
        self.assertIn("No change has been recorded yet", root.findtext(f"{A}subtitle"))
        self.assertEqual(root.findtext(f"{A}updated"), newest.isoformat())
        self.assertEqual(self.client.get("/changes/feed/").content, first.content)  # the same document, whenever it is asked
        self.assertEqual(self.client.get("/changes/feed/", HTTP_IF_NONE_MATCH=first["ETag"]).status_code, 304)
        self.assertNotIn("Last-Modified", first)  # the copies of this test were stored a moment ago: see ConditionalTests
        with mock.patch("django.utils.timezone.now", return_value=timezone.now() + timedelta(hours=1)):
            later = self.client.get("/changes/feed/")
            self.assertEqual(later["Last-Modified"], http_date(int(newest.timestamp())))
            self.assertEqual(self.client.get("/changes/feed/", HTTP_IF_MODIFIED_SINCE=later["Last-Modified"]).status_code, 304)

    def test_topic_feed_holds_the_dossiers_that_print_the_descriptor_and_states_the_coverage(self):
        path = reverse("topic-feed", args=[ANIMALS])
        self.assertEqual(path, "/topics/WELZIJN%20VAN%20DIEREN/feed/")
        root = self.feed(path)
        self.assertEqual({e.findtext(f"{A}id") for e in root.findall(f"{A}entry")},
                         {f"{SITE}/changes/#event-{e.pk}" for e in (self.status, self.new, self.listed, self.milestone, self.text, self.version)})
        subtitle = root.findtext(f"{A}subtitle")
        self.assertIn("3 of the 5 stored dossiers (60%)", subtitle)
        self.assertIn("2 dossiers whose page prints “WELZIJN VAN DIEREN” as Eurovoc main descriptor", subtitle)
        self.assertEqual(root.findtext(f"{A}title"), "Belgian Law Diff: changes of dossiers under WELZIJN VAN DIEREN")
        self.assertEqual((links(root, "self"), links(root, "alternate")), ([f"{SITE}{path}"], [f"{SITE}/topics/WELZIJN%20VAN%20DIEREN/"]))
        self.assertEqual(self.client.get(reverse("topic-feed", args=["BESTAAT NIET"])).status_code, 404)
        self.assertEqual(self.client.get(reverse("topic-feed", args=["welzijn van dieren"])).status_code, 404)  # exactly as printed

    def test_a_descriptor_that_ends_in_feed_keeps_its_page(self):
        make.dossier(6, "Voorstel over voeder", **{MAIN_DESCRIPTOR: "DIER/feed"})
        for path in ("/topics/DIER/feed/", "/topics/DIER/feed/?page=2"):  # the page reads its own query, as every topic page
            self.assertContains(self.client.get(path), "<h1 lang=\"nl\">DIER/feed</h1>", html=True)
        self.assertEqual(links(self.feed("/topics/DIER/feed/feed/"), "self"), [f"{SITE}/topics/DIER/feed/feed/"])
        self.assertEqual(self.client.get("/topics/DIER/feed/feed/?page=2").status_code, 400)  # a feed takes no parameter
        self.assertEqual(self.client.get(reverse("topic-feed", args=["BESTAAT NIET"]) + "?page=2").status_code, 404)


class ConditionalTests(FeedBase):
    def test_answer_carries_validators_and_a_max_age(self):
        response = self.client.get("/changes/feed/")
        self.assertRegex(response["ETag"], r'^W/"[0-9a-f]{32}"$')
        self.assertEqual(response["Last-Modified"], f"{self.other.detected_at:%a, %d %b %Y %H:%M:%S} GMT")
        self.assertEqual(response["Cache-Control"], "public, max-age=3600")
        self.assertEqual(response["Access-Control-Allow-Origin"], "*")  # as the other read-only data: a reader in a browser may fetch it
        self.assertNotIn("Set-Cookie", response)

    def test_a_time_that_can_still_gain_a_change_is_not_offered_as_a_validator(self):
        # Last-Modified counts whole seconds: of two changes within one second it cannot tell the second from the first.
        second = timezone.now().replace(microsecond=0)
        self.event(self.k5, "status-changed", before=["HANGEND KAMER"], after=["AANGENOMEN KAMER"], at=second + timedelta(milliseconds=100))
        first = self.client.get("/changes/feed/")
        self.assertNotIn("Last-Modified", first)
        self.assertTrue(first["ETag"])
        late = self.event(self.k5, "status-changed", before=["AANGENOMEN KAMER"], after=["VERVALLEN"], at=second + timedelta(milliseconds=900))
        by_date = self.client.get("/changes/feed/", HTTP_IF_MODIFIED_SINCE=http_date(int(second.timestamp())))
        self.assertEqual(by_date.status_code, 200)
        self.assertIn(f"#event-{late.pk}<".encode(), by_date.content)
        self.assertEqual(self.client.get("/changes/feed/", HTTP_IF_NONE_MATCH=first["ETag"]).status_code, 200)
        self.assertEqual(self.client.get("/changes/feed/", HTTP_IF_NONE_MATCH=by_date["ETag"]).status_code, 304)
        with mock.patch("django.utils.timezone.now", return_value=timezone.now() + timedelta(seconds=30)):
            self.assertNotIn("Last-Modified", self.client.get("/changes/feed/"))
        with mock.patch("django.utils.timezone.now", return_value=timezone.now() + timedelta(seconds=90)):  # the minute is over
            settled = self.client.get("/changes/feed/")
            self.assertEqual(settled["Last-Modified"], http_date(int(second.timestamp())))
            self.assertEqual(self.client.get("/changes/feed/", HTTP_IF_MODIFIED_SINCE=settled["Last-Modified"]).status_code, 304)

    def test_nothing_new_is_answered_304_without_a_document(self):
        for path in ("/changes/feed/", "/changes/feed/?kind=other", "/d/56K2/feed/", "/d/56K5/feed/", reverse("topic-feed", args=[ANIMALS])):
            first = self.client.get(path)
            by_tag = self.client.get(path, HTTP_IF_NONE_MATCH=first["ETag"])
            self.assertEqual((by_tag.status_code, by_tag.content, by_tag["ETag"]), (304, b"", first["ETag"]), path)
            self.assertEqual((by_tag["Cache-Control"], by_tag["Access-Control-Allow-Origin"]), ("public, max-age=3600", "*"))
            by_date = self.client.get(path, HTTP_IF_MODIFIED_SINCE=first["Last-Modified"])
            self.assertEqual((by_date.status_code, by_date.content), (304, b""), path)
        old = self.client.get("/changes/feed/", HTTP_IF_MODIFIED_SINCE="Sat, 01 Jan 2000 00:00:00 GMT")
        self.assertEqual(old.status_code, 200)
        self.assertEqual(self.client.get("/changes/feed/", HTTP_IF_NONE_MATCH='W/"0"').status_code, 200)

    def test_a_new_change_gives_a_new_tag_in_the_feeds_it_belongs_to(self):
        site, k2, k5 = (self.client.get(path)["ETag"] for path in ("/changes/feed/", "/d/56K2/feed/", "/d/56K5/feed/"))
        self.event(self.k5, "status-changed", before=["HANGEND KAMER"], after=["VERVALLEN"], minutes=50)
        changed = self.client.get("/changes/feed/", HTTP_IF_NONE_MATCH=site)
        self.assertEqual(changed.status_code, 200)
        self.assertNotEqual(changed["ETag"], site)
        self.assertEqual(self.client.get("/d/56K5/feed/", HTTP_IF_NONE_MATCH=k5).status_code, 200)
        self.assertEqual(self.client.get("/d/56K2/feed/", HTTP_IF_NONE_MATCH=k2).status_code, 304)

    def test_a_corrected_title_and_another_licence_give_a_new_tag(self):
        tag = self.client.get("/changes/feed/")["ETag"]
        self.k4.title = "Voorstel met verbeterde titel"
        self.k4.save()
        retitled = self.client.get("/changes/feed/")["ETag"]
        self.assertNotEqual(retitled, tag)
        with override_settings(DATA_LICENCE_NAME="CC0 1.0", DATA_LICENCE_URL=""):
            self.assertNotEqual(self.client.get("/changes/feed/")["ETag"], retitled)
        with mock.patch("reader.feeds.WORDING", "another wording of the entries"):
            self.assertNotEqual(self.client.get("/changes/feed/")["ETag"], retitled)

    def test_an_answer_that_is_not_modified_words_no_entry(self):
        tag = self.client.get("/changes/feed/")["ETag"]
        with mock.patch("reader.feeds.render_to_string") as worded, self.assertNumQueries(1):
            self.assertEqual(self.client.get("/changes/feed/", HTTP_IF_NONE_MATCH=tag).status_code, 304)
        worded.assert_not_called()

    def test_two_answers_are_the_same_document(self):
        for path in ("/changes/feed/", "/d/56K5/feed/"):
            self.assertEqual(self.client.get(path).content, self.client.get(path).content, path)

    def test_head_is_answered_and_other_methods_are_refused(self):
        head = self.client.head("/changes/feed/")
        self.assertEqual((head.status_code, head.content), (200, b""))
        self.assertTrue(head["ETag"])
        self.assertEqual(self.client.post("/changes/feed/").status_code, 405)
        self.assertEqual(self.client.post("/d/56K1/feed/").status_code, 405)


class PageTests(FeedBase):
    HEAD = '<link rel="alternate" type="application/atom+xml" title="{title}" href="{href}">'

    def test_recent_changes_page_offers_its_feed_and_says_what_a_feed_is(self):
        page = self.client.get("/changes/")
        self.assertContains(page, self.HEAD.format(title="Belgian Law Diff: recorded changes", href=f"{SITE}/changes/feed/"), html=True)
        self.assertContains(page, f'<a href="{SITE}/changes/feed/" type="application/atom+xml">Follow these changes (Atom feed)</a>', html=True)
        text = page.content.decode()
        self.assertIn("A feed is an address", text)
        self.assertIn("no account and no e-mail address", text)
        self.assertEqual(text.count("<head>"), 1)
        self.assertLess(text.index("application/atom+xml"), text.index("</head>"))
        self.assertContains(page, f'<tr id="event-{self.status.pk}">')

    def test_recent_changes_page_carries_its_filter_to_the_feed(self):
        of_kind = self.client.get("/changes/?kind=status-changed")
        self.assertContains(of_kind, self.HEAD.format(title="Belgian Law Diff: recorded changes (status changed)", href=f"{SITE}/changes/feed/?kind=status-changed"), html=True)
        self.assertContains(of_kind, f'<a href="{SITE}/changes/feed/?kind=status-changed" type="application/atom+xml">Follow these changes (Atom feed)</a>', html=True)
        of_dossier = self.client.get("/changes/?dossier=56K2&kind=text-stored")
        self.assertContains(of_dossier, f'<a href="{SITE}/d/56K2/feed/" type="application/atom+xml">Follow dossier 56K2 (Atom feed, every kind of change)</a>', html=True)
        self.assertContains(of_dossier, self.HEAD.format(title="Belgian Law Diff: changes of dossier 56K2", href=f"{SITE}/d/56K2/feed/"), html=True)
        self.assertNotContains(of_dossier, "/changes/feed/")

    def test_dossier_overview_offers_its_feed(self):
        for code in ("56K2", "56K5"):  # with and without a recorded change
            page = self.client.get(f"/d/{code}/")
            self.assertContains(page, self.HEAD.format(title=f"Belgian Law Diff: changes of dossier {code}", href=f"{SITE}/d/{code}/feed/"), html=True)
            self.assertContains(page, f'<a href="{SITE}/d/{code}/feed/" type="application/atom+xml">Follow this dossier (Atom feed)</a>', html=True)

    def test_dossier_an_editor_prepared_is_not_offered_as_a_feed_and_the_page_says_why(self):
        self.assertNotContains(self.client.get("/d/56K5/"), "An editor prepared")
        self.prepared_by_an_editor(self.k5)
        for path in ("/d/56K5/", "/changes/?dossier=56K5"):
            page = self.client.get(path)
            self.assertNotContains(page, "atom+xml")
            self.assertNotContains(page, "/feed/")
            self.assertNotContains(page, "Follow")
            self.assertContains(page, "the scheduled refresh does not follow such a dossier: no new change is recorded for it, so it is not offered as a feed")
        with override_settings(SITE_URL=""):  # a site that offers no feed says nothing about feeds
            self.assertNotContains(self.client.get("/d/56K5/"), "An editor prepared")

    def test_topic_page_offers_its_feed(self):
        page = self.client.get(reverse("topic", args=[ANIMALS]))
        href = f"{SITE}/topics/WELZIJN%20VAN%20DIEREN/feed/"
        self.assertContains(page, self.HEAD.format(title="Belgian Law Diff: changes of dossiers under WELZIJN VAN DIEREN", href=href), html=True)
        self.assertContains(page, f'<a href="{href}" type="application/atom+xml">Follow this topic (Atom feed)</a>', html=True)
        odd = self.client.get(reverse("topic", args=[ODD]))
        self.assertContains(odd, 'title="Belgian Law Diff: changes of dossiers under FISCALITEIT &lt;b&gt;&amp;"')

    def test_pages_without_a_feed_have_no_feed_link(self):
        for path in ("/", "/topics/", "/changes/latest/", "/search/"):
            self.assertNotContains(self.client.get(path), "atom+xml")


@override_settings(SITE_URL=SITE)
class NothingStoredTests(TestCase):
    def test_site_feed_of_a_database_that_holds_nothing_is_valid_and_has_the_tag_alone(self):
        first = self.client.get("/changes/feed/")
        self.assertEqual(first.status_code, 200)
        root = ET.fromstring(first.content)
        self.assertEqual(root.findall(f"{A}entry"), [])
        self.assertTrue(root.findtext(f"{A}updated"))
        self.assertNotIn("Last-Modified", first)  # no stored time to give: the time in the document is that of the answer
        self.assertEqual(self.client.get("/changes/feed/", HTTP_IF_NONE_MATCH=first["ETag"]).status_code, 304)


class XmlTextTests(SimpleTestCase):
    def test_exactly_the_characters_xml_does_not_allow_are_replaced(self):
        from reader.feeds import xml_text

        allowed = "a\tb\nc\rd é \x7f \x85 \u00a0 \ud7ff \ue000 \ufffd \U0001f600"
        self.assertEqual(xml_text(allowed), allowed)
        for bad in ("\x00", "\x01", "\x08", "\x0b", "\x0c", "\x0e", "\x1f", "\ud800", "\udfff", "\ufffe", "\uffff"):
            self.assertEqual(xml_text(f"a{bad}b"), "a\ufffdb", repr(bad))


class SettingTests(SimpleTestCase):
    def test_site_address_is_a_scheme_and_a_host_and_nothing_else(self):
        from parliamentgit.settings import site_url

        self.assertEqual(site_url("", https=False), "")
        self.assertEqual(site_url(" https://example.org/ ", https=True), "https://example.org")
        self.assertEqual(site_url("https://example.org:8443", https=True), "https://example.org:8443")
        self.assertEqual(site_url("http://localhost:8000", https=False), "http://localhost:8000")
        for bad in ("example.org", "https://", "ftp://example.org", "https://example.org/site", "https://example.org/?a=1", "https://example.org/#x",
                    "https://user:secret@example.org", "https://exa mple.org", "https://example.org:port", "//example.org"):
            with self.subTest(bad=bad), self.assertRaisesMessage(ImproperlyConfigured, "SITE_URL"):
                site_url(bad, https=False)

    def test_public_mode_needs_an_https_site_address(self):
        from parliamentgit.settings import site_url

        for bad in ("", "http://example.org"):
            with self.subTest(bad=bad), self.assertRaisesMessage(ImproperlyConfigured, "SITE_URL"):
                site_url(bad, https=True)
