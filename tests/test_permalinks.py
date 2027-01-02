import html
import json

from django.db import connection

from legislation.diffing import ENGINE_VERSION
from legislation.models import TextBlock, TextStage
from releases.models import Release
from sources.importer import import_case
from sources.models import ReviewItem

from .test_compare import STAGES, case
from .test_import_and_reader import ImportBase
from .test_releases import EXPECT, publish

Q = "?from=bill&to=committee&lang=nl"
QA = Q.replace("&", "&amp;")
HX = {"HX-Request": "true"}


class RestoreTests(ImportBase):
    """A copied address reopens the same view, or says why it cannot."""

    def setUp(self):
        super().setUp()
        import_case(case().manifest(), offline=True)

    def test_selected_change_is_restored_on_the_comparison_page(self):
        response = self.client.get(f"/d/55K9999/compare/{Q}&row=0&change=1")
        page = response.content.decode()
        self.assertEqual(response.status_code, 200)
        self.assertIn("1 paragraph changed, 0 moved, 0 added, 0 removed, 1 unchanged", page)  # the comparison
        self.assertIn("<del>dertig</del>", page)  # and the detail of the change named in the address
        self.assertIn("How this was changed", page)
        self.assertNotIn("No change selected.", page)
        self.assertEqual(page.count('class="chg selected" aria-current="true"'), 1)
        self.assertEqual(page.count('class="chg"'), 1)  # the other change of the row

    def test_selecting_with_htmx_puts_the_restoring_address_in_the_address_bar(self):
        page = self.client.get(f"/d/55K9999/compare/{Q}").content.decode()
        self.assertIn(f'hx-push-url="/d/55K9999/compare/{QA}&amp;row=0&amp;change=1&amp;engine={ENGINE_VERSION}"', page)
        self.assertIn(f'href="http://testserver/d/55K9999/compare/{QA}"'.replace("http://testserver", ""), page)
        self.assertIn(f"http://testserver/d/55K9999/compare/{QA}</a>. It shows the working copy, which may change.", page)
        self.assertNotIn("Permanent:", page)  # no release
        self.assertIn("No change selected.", page)

    def test_unknown_or_repeated_parameters_are_refused(self):
        for query, message in (("?form=bill&to=committee", "Unknown parameter 'form'"), ("?from=bill&from=committee", "given 2 times"),
                               ("?from=bill&change=1", "change without row"), ("?page=2", "Unknown parameter 'page'"),
                               ("?from=" + "x" * 300, "cannot take")):
            with self.subTest(query=query):
                response = self.client.get("/d/55K9999/compare/" + query)
                self.assertEqual(response.status_code, 400)
                text = html.unescape(response.content.decode())
                self.assertIn(message, text)
                self.assertNotIn("<ins>", text)  # never another comparison instead
                self.assertIn('<a href="/d/55K9999/compare/">Open the comparison of this dossier</a>', response.content.decode())
        fragment = self.client.get("/d/55K9999/compare/?form=bill", headers=HX)
        self.assertEqual(fragment.status_code, 200)  # HTMX would not show the body of an error
        self.assertContains(fragment, "Unknown parameter")
        self.assertNotContains(fragment, "<ins>")
        self.assertEqual(self.client.get(f"/d/55K9999/compare/change/{Q}&row=0&change=1&x=1").status_code, 400)

    def test_a_change_that_is_not_there_is_not_replaced_by_another(self):
        for extra in ("&row=99", "&row=0&change=7", "&row=x", "&row=1&change=0", "&row=999999999"):
            with self.subTest(extra=extra):
                response = self.client.get(f"/d/55K9999/compare/{Q}{extra}")
                page = response.content.decode()
                self.assertEqual(response.status_code, 404)
                self.assertIn("not part of this comparison", page)
                self.assertIn("1 paragraph changed", page)  # the comparison the address names is still shown
                self.assertNotIn("How this was changed", page)
                self.assertNotIn('class="chg selected"', page)

    def test_a_row_or_change_is_the_number_the_site_writes_and_nothing_else(self):
        """Python reads "+0", " 0", "0_0", "００" and "00" as numbers too; an address spelled so names no change."""
        for row in ("%2B0", "%200", "0_0", "%EF%BC%90", "00", "0.0", "-0", "0" * 12, ""):
            with self.subTest(row=row):
                response = self.client.get(f"/d/55K9999/compare/{Q}&row={row}&change=1")
                self.assertEqual(response.status_code, 404)
                page = response.content.decode()
                self.assertIn("not part of this comparison", page)
                self.assertIn("1 paragraph changed", page)  # the comparison the address names is still shown
                self.assertNotIn("How this was changed", page)
                self.assertNotIn('class="chg selected"', page)
                detail = self.client.get(f"/d/55K9999/compare/change/{Q}&row={row}&change=1")
                self.assertEqual(detail.status_code, 404)
                self.assertNotIn("How this was changed", detail.content.decode())
        for change in ("%2B1", "1_0", "01", "%EF%BC%91"):
            with self.subTest(change=change):
                self.assertEqual(self.client.get(f"/d/55K9999/compare/{Q}&row=0&change={change}").status_code, 404)
                self.assertEqual(self.client.get(f"/d/55K9999/compare/change/{Q}&row=0&change={change}").status_code, 404)
        self.assertEqual(self.client.get(f"/d/55K9999/compare/{Q}&row=0&change=1").status_code, 200)
        self.assertEqual(self.client.get(f"/d/55K9999/compare/change/{Q}&row=0&change=1").status_code, 200)

    def test_parameters_are_not_ignored_when_there_is_nothing_to_compare(self):
        TextStage.objects.exclude(key="bill").delete()
        bare = self.client.get("/d/55K9999/compare/")
        self.assertEqual(bare.status_code, 200)  # the page that says there is one version
        self.assertContains(bare, "No two versions of this text have been identified")
        for query in ("?from=nope&to=nada&lang=xx&row=7&change=2&engine=old", "?from=bill", "?to=committee", "?lang=nl", "?row=0", "?engine=old"):
            with self.subTest(query=query):
                response = self.client.get("/d/55K9999/compare/" + query)
                self.assertEqual(response.status_code, 404)
                self.assertIn("this dossier has no comparison", html.unescape(response.content.decode()))
        self.assertEqual(self.client.get("/d/55K9999/compare/?form=bill").status_code, 400)
        self.assertEqual(self.client.get("/d/55K9999/compare/?from=bill", headers=HX).status_code, 200)  # HTMX shows only successful answers
        TextStage.objects.all().delete()
        self.assertEqual(self.client.get("/d/55K9999/compare/").status_code, 200)
        self.assertEqual(self.client.get("/d/55K9999/compare/?from=nope&row=7").status_code, 404)

    def test_engine_is_checked_without_a_selected_change_too(self):
        response = self.client.get(f"/d/55K9999/compare/{Q}&engine=zzz")
        page = html.unescape(response.content.decode())
        self.assertEqual(response.status_code, 404)
        self.assertIn(f"This address names comparison software zzz; this site now runs {ENGINE_VERSION}", page)
        self.assertIn("1 paragraph changed", page)  # the comparison the address names is still shown, made by the running software
        self.assertNotIn('class="chg selected"', page)
        self.assertEqual(self.client.get(f"/d/55K9999/compare/{Q}&engine={ENGINE_VERSION}").status_code, 200)
        self.assertEqual(self.client.get("/d/55K9999/compare/?engine=zzz").status_code, 404)

    def test_a_dossier_code_is_the_one_spelling_the_site_writes(self):
        self.assertEqual(self.client.get("/d/55K9999/compare/").status_code, 200)
        for code in ("٥٥K9999", "55K９９９９"):  # digits of other scripts, which Python reads as numbers
            with self.subTest(code=code):
                self.assertEqual(self.client.get(f"/d/{code}/compare/").status_code, 404)
                self.assertEqual(self.client.get(f"/d/{code}/").status_code, 404)

    def test_address_made_with_another_engine_version_says_so(self):
        response = self.client.get(f"/d/55K9999/compare/{Q}&row=0&change=1&engine=diff-0.0")
        page = html.unescape(response.content.decode())
        self.assertEqual(response.status_code, 404)
        self.assertIn(f"numbered by comparison software diff-0.0; this site now runs {ENGINE_VERSION}", page)
        self.assertNotIn("<del>dertig</del>", page)
        self.assertEqual(self.client.get(f"/d/55K9999/compare/{Q}&row=0&change=1&engine={ENGINE_VERSION}").status_code, 200)
        self.assertEqual(self.client.get(f"/d/55K9999/compare/change/{Q}&row=0&change=1&engine=diff-0.0").status_code, 404)

    def test_history_restore_gets_the_whole_page(self):
        response = self.client.get(f"/d/55K9999/compare/{Q}", headers=HX | {"HX-History-Restore-Request": "true"})
        self.assertContains(response, "<html")


class PinnedTests(ImportBase):
    def setUp(self):
        super().setUp()
        self.case = case(STAGES + EXPECT)
        import_case(self.case.manifest(), offline=True)
        ReviewItem.objects.filter(status="open").update(status="dismissed", note="generated test document")
        publish(self.case)

    def rewrite(self, payload):
        with connection.cursor() as cur:  # around the model on purpose: a release cannot be changed through it
            cur.execute("UPDATE releases_release SET payload = %s WHERE number = 1", [json.dumps(payload)])

    def test_release_comparison_reads_only_the_frozen_texts(self):
        pinned = f"/r/1/d/55K9999/compare/{Q}"
        working = self.client.get(f"/d/55K9999/compare/{Q}").content.decode()
        self.assertIn(f'Permanent: <a href="/r/1/d/55K9999/compare/{QA}">the same comparison as frozen in release 1</a>', working)
        cited = html.unescape(self.client.get(f"/d/55K9999/compare/change/{Q}&row=0&change=1").content.decode())
        self.assertIn(f"Frozen in release 1: http://testserver/r/1/d/55K9999/compare/{Q}&row=0&change=1&engine={ENGINE_VERSION}.", cited)
        self.assertNotIn("Working copy, which may change; no release holds this.", cited)

        page = self.client.get(pinned)
        self.assertEqual(page.status_code, 200)
        text = page.content.decode()
        for part in ("Compare versions as frozen in release 1", "The texts do not change, so this address can be cited",
                     "1 paragraph changed, 0 moved, 0 added, 0 removed, 1 unchanged", "zestig", f'action="/r/1/d/55K9999/compare/"',
                     f'href="/r/1/d/55K9999/compare/change/{QA}&amp;row=0&amp;change=1"',
                     f'hx-push-url="/r/1/d/55K9999/compare/{QA}&amp;row=0&amp;change=1&amp;engine={ENGINE_VERSION}"', "working comparison"):
            self.assertIn(part, text)
        self.assertNotIn("Link that reopens this view", text)  # that line is about the working copy
        self.assertNotIn("<script>", text)

        # The working text changes afterwards: the release still shows what it froze, and is no longer offered as the permanent form.
        committee = TextStage.objects.get(key="committee")
        block = TextBlock.objects.filter(doc_text__document=committee.document, language="nl", text__contains="zestig").get()
        TextBlock.objects.filter(pk=block.pk).update(text=block.text.replace("zestig", "negentig"))
        self.assertIn("negentig", self.client.get(f"/d/55K9999/compare/{Q}").content.decode())
        self.assertNotIn("Permanent:", self.client.get(f"/d/55K9999/compare/{Q}").content.decode())
        after = self.client.get(pinned).content.decode()
        self.assertIn("zestig", after)
        self.assertNotIn("negentig", after)
        change = self.client.get(f"/d/55K9999/compare/change/{Q}&row=0&change=1")
        self.assertIn("Working copy, which may change; no release holds this.", html.unescape(change.content.decode()))

    def test_release_is_not_the_permanent_form_when_it_froze_another_copy_of_a_pdf(self):
        """Same paragraphs, but the PDF stored now has another digest than the one the release recorded."""
        cited = f"/d/55K9999/compare/change/{Q}&row=0&change=1"
        self.assertIn("Frozen in release 1", html.unescape(self.client.get(cited).content.decode()))
        payload = Release.objects.get().payload
        next(d for d in payload["documents"] if d["number"] == "002")["text"]["source"]["sha256"] = "0" * 64
        self.rewrite(payload)
        self.assertNotIn("Permanent:", self.client.get(f"/d/55K9999/compare/{Q}").content.decode())
        after = html.unescape(self.client.get(cited).content.decode())
        self.assertNotIn("Frozen in release", after)
        self.assertIn("Working copy, which may change; no release holds this.", after)

    def test_release_is_not_the_permanent_form_when_it_froze_another_copy_of_the_stating_document(self):
        q = "?from=bill&to=plenary&lang=nl"
        self.assertIn("Permanent:", self.client.get(f"/d/55K9999/compare/{q}").content.decode())
        payload = Release.objects.get().payload
        next(d for d in payload["documents"] if d["number"] == "003")["text"]["source"]["sha256"] = "0" * 64
        self.rewrite(payload)
        self.assertNotIn("Permanent:", self.client.get(f"/d/55K9999/compare/{q}").content.decode())
        self.assertIn("Permanent:", self.client.get(f"/d/55K9999/compare/{Q}").content.decode())  # bill and committee do not rest on document 003

    def test_release_change_detail_and_its_reference(self):
        response = self.client.get(f"/r/1/d/55K9999/compare/change/{Q}&row=0&change=1")
        self.assertEqual(response.status_code, 200)
        text = html.unescape(response.content.decode())
        for part in ("<del>dertig</del>", "<ins>zestig</ins>", "One change in the text, as frozen in release 1", "Back to the comparison of release 1",
                     "Amendments are not matched against the frozen texts", "This paragraph in every version", "Cite this change",
                     f"Frozen in release 1: http://testserver/r/1/d/55K9999/compare/{Q}&row=0&change=1&engine={ENGINE_VERSION}.",
                     f"Belgian Law Diff: http://testserver/r/1/d/55K9999/compare/{Q}&row=0&change=1&engine={ENGINE_VERSION}.",
                     "Official source: https://www.dekamer.be/FLWB/PDF/55/9999/55K9999001.pdf"):
            self.assertIn(part, text)
        self.assertIn('lang=nl#c0-1">Back to the comparison of release 1</a>', text)
        self.assertNotIn('class="back"', text)  # the text is not on this page
        self.assertIn(f'<h1 lang="nl">{Release.objects.get().payload["dossier"]["title"]}</h1>', text)
        self.assertNotIn("Which amendment proposes this wording", text)
        self.assertNotIn("Working copy", text)
        restored = self.client.get(f"/r/1/d/55K9999/compare/{Q}&row=0&change=1")
        self.assertEqual(restored.status_code, 200)
        self.assertContains(restored, "<del>dertig</del>")
        self.assertContains(restored, 'class="chg selected" aria-current="true"')
        fragment = self.client.get(f"/r/1/d/55K9999/compare/change/{Q}&row=0&change=0", headers=HX)
        self.assertContains(fragment, "<ins>bevoegde</ins>")
        self.assertNotContains(fragment, "<html")

    def test_release_addresses_refuse_what_they_do_not_hold(self):
        for url, status in ((f"/r/1/d/55K9999/compare/?from=nope&to=bill", 404), ("/r/1/d/55K9999/compare/?lang=de", 404),
                            ("/r/1/d/55K9999/compare/?form=bill", 400), (f"/r/1/d/55K9999/compare/{Q}&row=99", 404),
                            (f"/r/1/d/55K9999/compare/change/{Q}&row=99", 404), (f"/r/1/d/55K9999/compare/change/{Q}&row=0&change=1&engine=diff-0.0", 404),
                            (f"/r/1/d/55K9999/compare/{Q}&row=0_0&change=1", 404), (f"/r/1/d/55K9999/compare/change/{Q}&row=%2B0&change=1", 404),
                            (f"/r/1/d/55K9999/compare/{Q}&engine=zzz", 404),
                            ("/r/1/d/55K1234/compare/", 404), ("/r/7/d/55K9999/compare/", 404), ("/r/7/d/55K9999/compare/change/", 404)):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, status)
        self.assertEqual(self.client.post("/r/1/d/55K9999/compare/").status_code, 405)
        self.assertEqual(self.client.post("/r/1/d/55K9999/compare/change/").status_code, 405)

    def test_release_page_links_to_its_comparison_and_old_layouts_are_explained(self):
        self.assertContains(self.client.get("/r/1/d/55K9999/"), '<a href="/r/1/d/55K9999/compare/">Compare the 3 versions of the text frozen in this release</a>')
        payload = Release.objects.get().payload
        self.rewrite(payload | {"text_stages": payload["text_stages"][:1]})
        one = self.client.get("/r/1/d/55K9999/compare/")
        self.assertEqual(one.status_code, 404)
        self.assertContains(one, "No two versions of this text have been identified", status_code=404)
        self.assertNotContains(self.client.get("/r/1/d/55K9999/"), "versions of the text frozen in this release")
        self.assertNotContains(self.client.get(f"/d/55K9999/compare/{Q}"), "Permanent:")
        self.rewrite({"format": "older"})
        for url in ("/r/1/d/55K9999/compare/", f"/r/1/d/55K9999/compare/change/{Q}&row=0&change=1"):
            self.assertContains(self.client.get(url), "can no longer display")
        self.assertEqual(self.client.get(f"/d/55K9999/compare/{Q}").status_code, 200)  # the working page does not depend on the release

    def test_release_of_a_dossier_no_longer_among_the_working_pages(self):
        from sources.models import Dossier

        Dossier.objects.all().delete()
        page = self.client.get(f"/r/1/d/55K9999/compare/{Q}")
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "no longer among the working pages")
        self.assertContains(page, "zestig")
