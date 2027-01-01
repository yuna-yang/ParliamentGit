import html
import json
import re
from datetime import date, datetime, timezone

from django.contrib.staticfiles import finders
from django.test import SimpleTestCase

from legislation.models import TextBlock, TextStage
from reader.citation import Citation, Source, bibtex, csl_json, formats, plain
from sources.importer import import_case
from sources.models import ReviewItem

from .test_compare import case as compare_case
from .test_import_and_reader import ImportBase
from .test_releases import EXPECT, publish
from .test_votes import case as votes_case

DIGEST = "ab12" * 16
SOURCE = Source(label="55K9999001", url="https://www.dekamer.be/FLWB/PDF/55/9999/55K9999001.pdf",
                retrieved_at=datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc), sha256=DIGEST, origin="live")


def paragraph(**changes) -> Citation:
    values = dict(
        key="belgianlawdiff-55K9999001-p1-2", kind="paragraph", title="Wetsontwerp {tot} wijziging & aanvulling", number="55K9999001",
        genre="WETSONTWERP", issued=date(2024, 3, 1), language="fr", page="1",
        what={"en": "EN what.", "nl": "NL wat.", "fr": "FR quoi."}, sources=(SOURCE,), site_url="https://site.example/d/55K9999/doc/001/#p1-2",
    )
    return Citation(**(values | changes))


class FormatTests(SimpleTestCase):
    """The five forms are rendered from one value."""

    def test_plain_text_in_three_languages_for_a_working_copy(self):
        c = paragraph()
        en, nl, fr = plain(c, "en"), plain(c, "nl"), plain(c, "fr")
        self.assertEqual(en, "EN what. Official source: https://www.dekamer.be/FLWB/PDF/55/9999/55K9999001.pdf (copy retrieved on 2 December 2026; "
                             "SHA-256 ab12ab12ab12…). Belgian Law Diff: https://site.example/d/55K9999/doc/001/#p1-2. "
                             "Working copy, which may change; no release holds this.")
        self.assertIn("Officiële bron: https://www.dekamer.be/FLWB/PDF/55/9999/55K9999001.pdf (kopie opgehaald op 2 december 2026; SHA-256 ab12ab12ab12…)", nl)
        self.assertIn("Werkversie, die nog kan veranderen; geen release bevat dit.", nl)
        self.assertIn("Source officielle : https://www.dekamer.be/FLWB/PDF/55/9999/55K9999001.pdf (copie récupérée le 2 décembre 2026 ; SHA-256 ab12ab12ab12…)", fr)
        self.assertIn("Copie de travail, susceptible de changer", fr)
        for text in (en, nl, fr):
            self.assertNotIn(DIGEST, text)  # the sentence carries the short digest; the full one is beside it and in the machine forms

    def test_release_offline_copy_and_software_warning(self):
        c = paragraph(release=(3, "https://site.example/r/3/d/55K9999/"), software_found=True,
                      sources=(Source(label="", url=SOURCE.url, retrieved_at=SOURCE.retrieved_at, sha256=DIGEST, origin="offline"),))
        en, nl, fr = plain(c, "en"), plain(c, "nl"), plain(c, "fr")
        self.assertIn("Frozen in release 3: https://site.example/r/3/d/55K9999/.", en)
        self.assertNotIn("Working copy", en)
        self.assertIn("copy supplied by an editor, taken from the official site on 2 December 2026", en)
        self.assertIn("The versions compared were found by software and not checked by an editor.", en)
        self.assertIn("De vergeleken versies zijn door software gevonden en niet door een redacteur nagekeken.", nl)
        self.assertIn("Vastgelegd in release 3: https://site.example/r/3/d/55K9999/.", nl)
        self.assertIn("Les versions comparées ont été trouvées par un logiciel et n'ont pas été vérifiées par un rédacteur.", fr)
        self.assertIn("found by software and not checked by an editor", bibtex(c))
        self.assertIn("found by software and not checked by an editor", json.loads(csl_json(c))[0]["note"])

    def test_csl_json(self):
        (item,) = json.loads(csl_json(paragraph()))
        self.assertEqual((item["id"], item["type"], item["number"], item["genre"], item["page"], item["language"]),
                         ("belgianlawdiff-55K9999001-p1-2", "report", "55K9999001", "WETSONTWERP", "1", "fr"))
        self.assertEqual((item["URL"], item["accessed"], item["issued"]),
                         (SOURCE.url, {"date-parts": [[2026, 12, 2]]}, {"date-parts": [[2024, 3, 1]]}))
        self.assertEqual(item["title"], "Wetsontwerp {tot} wijziging & aanvulling")
        self.assertIn(DIGEST, item["note"])
        self.assertIn("https://site.example/d/55K9999/doc/001/#p1-2", item["note"])
        self.assertIn("Belgische Kamer van volksvertegenwoordigers", item["authority"])
        (unknown,) = json.loads(csl_json(paragraph(language="und", issued=None)))
        self.assertNotIn("language", unknown)  # a language the software could not determine is not stated
        self.assertNotIn("issued", unknown)

    def test_bibtex_escapes_and_holds_the_same_facts(self):
        entry = bibtex(paragraph())
        self.assertTrue(entry.startswith("@misc{belgianlawdiff-55K9999001-p1-2,\n"))
        self.assertIn(r"title = {Wetsontwerp \{tot\} wijziging \& aanvulling}", entry)
        self.assertIn("url = {https://www.dekamer.be/FLWB/PDF/55/9999/55K9999001.pdf}", entry)
        self.assertIn("urldate = {2026-12-02}", entry)
        self.assertIn("year = {2024}", entry)
        self.assertIn(DIGEST, entry)
        self.assertNotIn("year", bibtex(paragraph(issued=None)))
        self.assertEqual(entry.count("{"), entry.count("}"))

    def test_formats_lists_the_five_forms(self):
        self.assertEqual([f["label"] for f in formats(paragraph())], ["English", "Nederlands", "Français", "BibTeX", "CSL-JSON"])


def text_of(response) -> str:
    return html.unescape(response.content.decode())


class ParagraphCiteTests(ImportBase):
    def setUp(self):
        super().setUp()
        self.case = compare_case(__import__("tests.test_compare", fromlist=["STAGES"]).STAGES + EXPECT)
        import_case(self.case.manifest(), offline=True)

    def test_every_block_has_a_cite_link_and_no_inline_script(self):
        page = self.client.get("/d/55K9999/doc/001/").content.decode()
        anchors = re.findall(r'<a class="anchor" href="#(p\d+-\d+)"', page)
        self.assertEqual(len(anchors), TextBlock.objects.filter(doc_text__document__number="001", role="body").count())
        for anchor in anchors:
            self.assertIn(f'<a class="cite" href="cite/?block={anchor}" aria-label="Cite paragraph {anchor}">cite</a>', page)
        self.assertNotIn("<script>", page)

    def test_reference_of_a_stored_paragraph(self):
        block = TextBlock.objects.get(doc_text__document__number="001", anchor="p1-2")
        response = self.client.get("/d/55K9999/doc/001/cite/?block=p1-2")
        self.assertEqual(response.status_code, 200)
        text = text_of(response)
        snap = block.doc_text.snapshot
        language = {"fr": "in French", "nl": "in Dutch"}[block.language]
        self.assertIn(f"Belgian Chamber of Representatives, document 55K9999001, “{block.doc_text.document.dossier.title}”", text)
        self.assertIn(f"page 1 of the PDF, paragraph p1-2, {language}.", text)
        self.assertIn("Official source: https://www.dekamer.be/FLWB/PDF/55/9999/55K9999001.pdf (copy supplied by an editor, taken from the official site on 2 December 2026", text)
        self.assertIn(f"SHA-256 {snap.sha256[:12]}…", text)
        self.assertIn(snap.sha256, text)  # the full digest is on the page
        self.assertIn("Belgian Law Diff: http://testserver/d/55K9999/doc/001/#p1-2.", text)
        self.assertIn("Working copy, which may change; no release holds this.", text)
        self.assertIn("Belgische Kamer van volksvertegenwoordigers, document 55K9999001", text)
        self.assertIn("Chambre des représentants de Belgique, document 55K9999001", text)
        self.assertIn("@misc{belgianlawdiff-55K9999001-p1-2,", text)
        self.assertIn('"id": "belgianlawdiff-55K9999001-p1-2"', text)
        self.assertIn(block.flow, text)  # the paragraph cited is shown
        page = response.content.decode()
        self.assertNotIn("<script>", page)
        self.assertIn('src="/static/reader/cite.js"', page)
        self.assertIsNotNone(finders.find("reader/cite.js"))
        self.assertEqual(self.client.post("/d/55K9999/doc/001/cite/?block=p1-2").status_code, 405)

    def test_release_is_named_only_while_it_holds_the_same_pdf(self):
        ReviewItem.objects.filter(status="open").update(status="dismissed", note="generated test document")
        publish(self.case)
        text = text_of(self.client.get("/d/55K9999/doc/001/cite/?block=p1-2"))
        self.assertIn("Frozen in release 1: http://testserver/r/1/d/55K9999/.", text)
        self.assertIn("Vastgelegd in release 1: http://testserver/r/1/d/55K9999/.", text)
        self.assertNotIn("Working copy", text)
        # Document 003 of another PDF than the release recorded: the release no longer holds what is cited.
        from django.db import connection
        from releases.models import Release

        payload = Release.objects.get().payload
        next(d for d in payload["documents"] if d["number"] == "001")["text"]["source"]["sha256"] = "0" * 64
        with connection.cursor() as cur:  # around the model on purpose: a release cannot be changed through it
            cur.execute("UPDATE releases_release SET payload = %s WHERE number = 1", [json.dumps(payload)])
        changed = text_of(self.client.get("/d/55K9999/doc/001/cite/?block=p1-2"))
        self.assertNotIn("Frozen in release", changed)
        self.assertIn("Working copy, which may change", changed)

    def test_release_is_named_only_for_a_paragraph_it_froze(self):
        """A release holds the words of the paragraphs inside its text versions, and of no other paragraph."""
        ReviewItem.objects.filter(status="open").update(status="dismissed", note="generated test document")
        publish(self.case)
        # Document 003 is recorded in the release (its PDF digest), but none of its paragraphs is part of a frozen version.
        outside = text_of(self.client.get("/d/55K9999/doc/003/cite/?block=p1-2"))
        self.assertNotIn("Frozen in release", outside)
        self.assertIn("Working copy, which may change; no release holds this.", outside)
        self.assertNotIn('"archive_location": "http://testserver/r/1/', outside)
        inside = self.client.get("/d/55K9999/doc/001/cite/?block=p1-2")
        self.assertIn("Frozen in release 1: http://testserver/r/1/d/55K9999/.", text_of(inside))
        # The page says where in the release the paragraph is, so a reader can find it there.
        self.assertIn("Release 1 froze this paragraph as part of its text version “Bill as introduced”", text_of(inside))
        self.assertIn('<a href="/api/v1/releases/1/">', inside.content.decode())

    def test_release_is_not_named_when_the_paragraph_reads_differently_now(self):
        """The same PDF read again into other blocks: the anchor then names other words than the release froze."""
        ReviewItem.objects.filter(status="open").update(status="dismissed", note="generated test document")
        publish(self.case)
        block = TextBlock.objects.get(doc_text__document__number="001", anchor="p1-2")
        TextBlock.objects.filter(pk=block.pk).update(text=block.text + " en nog iets")
        text = text_of(self.client.get("/d/55K9999/doc/001/cite/?block=p1-2"))
        self.assertNotIn("Frozen in release", text)
        self.assertIn("Working copy, which may change; no release holds this.", text)
        self.assertIn("Frozen in release 1", text_of(self.client.get("/d/55K9999/doc/001/cite/?block=p1-4")))  # an untouched paragraph

    def test_what_is_not_held_is_not_cited(self):
        for url, status in (("/d/55K9999/doc/001/cite/?block=p9-9", 404), ("/d/55K9999/doc/042/cite/?block=p1-1", 404),
                            ("/d/55K1/doc/001/cite/?block=p1-1", 404), ("/d/55K9999/doc/001/cite/", 400),
                            ("/d/55K9999/doc/001/cite/?block=", 400), ("/d/55K9999/doc/001/cite/?block=<b>", 400),
                            ("/d/55K9999/doc/001/cite/?block=p1-2&block=p1-3", 400), ("/d/55K9999/doc/001/cite/?block=p1-2&lang=nl", 400)):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, status)
                self.assertNotIn("@misc", response.content.decode())
        self.assertContains(self.client.get("/d/55K9999/doc/001/cite/?blok=p1-2"), "Unknown parameter", status_code=400)

    def test_change_reference_in_the_detail(self):
        response = self.client.get("/d/55K9999/compare/change/?from=bill&to=committee&lang=nl&row=0&change=1")
        text = text_of(response)
        self.assertIn("<details", response.content.decode())
        self.assertIn("Cite this change", text)
        left = TextStage.objects.get(key="bill").document.text.snapshot
        right = TextStage.objects.get(key="committee").document.text.snapshot
        self.assertIn("change between “Bill as introduced” (document 55K9999001) and “Text adopted in committee” (document 55K9999002), in Dutch, "
                      "at paragraph p1-", text)
        self.assertIn("wijziging tussen “Bill as introduced” (document 55K9999001) en “Text adopted in committee” (document 55K9999002), in het Nederlands", text)
        self.assertIn("modification entre « Bill as introduced » (document 55K9999001) et « Text adopted in committee » (document 55K9999002), en néerlandais", text)
        self.assertIn(f"SHA-256 {left.sha256[:12]}…", text)
        self.assertIn(f"SHA-256 {right.sha256[:12]}…", text)
        self.assertIn(right.sha256, text)
        self.assertIn("Compared word by word by software (", text)
        self.assertIn("http://testserver/d/55K9999/compare/?from=bill&to=committee&lang=nl&row=0&change=1&engine=", text)
        self.assertIn("Working copy, which may change", text)
        self.assertNotIn("found by software and not checked", text)  # these versions are an editor's
        self.assertNotIn("<script>", response.content.decode())
        fragment = self.client.get("/d/55K9999/compare/change/?from=bill&to=committee&lang=nl&row=0&change=1", headers={"HX-Request": "true"})
        self.assertIn("Cite this change", text_of(fragment))


    def test_change_reference_cites_the_document_that_states_two_texts_are_the_same(self):
        """The plenary version is the committee's text by a sentence of document 003: that document is a source too."""
        response = self.client.get("/d/55K9999/compare/change/?from=bill&to=plenary&lang=nl&row=0&change=1")
        self.assertEqual(response.status_code, 200)
        text = text_of(response)
        stating = TextStage.objects.get(key="plenary").document.text.snapshot
        self.assertIn("and “Text adopted in plenary” (text printed in document 55K9999002; document 55K9999003 states at paragraph p1-2 that its "
                      "text is identical to the text in document 55K9999002), in Dutch", text)
        self.assertIn("en “Text adopted in plenary” (tekst gedrukt in document 55K9999002; document 55K9999003 verklaart in alinea p1-2 dat zijn "
                      "tekst identiek is aan de tekst in document 55K9999002), in het Nederlands", text)
        self.assertIn("et « Text adopted in plenary » (texte imprimé dans le document 55K9999002 ; le document 55K9999003 déclare au paragraphe p1-2 "
                      "que son texte est identique au texte du document 55K9999002), en néerlandais", text)
        for number in ("001", "002", "003"):
            self.assertIn(f"Official source: https://www.dekamer.be/FLWB/PDF/55/9999/55K9999{number}.pdf", text)
        self.assertIn(f"SHA-256 {stating.sha256[:12]}…", text)
        self.assertIn(f"55K9999003 <code>{stating.sha256}</code>", response.content.decode())
        # A version with its own text is named as before.
        self.assertIn("change between “Bill as introduced” (document 55K9999001) and", text)

    def test_frozen_change_reference_cites_the_stating_document_too(self):
        ReviewItem.objects.filter(status="open").update(status="dismissed", note="generated test document")
        publish(self.case)
        text = text_of(self.client.get("/r/1/d/55K9999/compare/change/?from=bill&to=plenary&lang=nl&row=0&change=1"))
        self.assertIn("document 55K9999003 states at paragraph p1-2 that its text is identical to the text in document 55K9999002", text)
        for number in ("001", "002", "003"):
            self.assertIn(f"Official source: https://www.dekamer.be/FLWB/PDF/55/9999/55K9999{number}.pdf", text)
        self.assertIn("Frozen in release 1: http://testserver/r/1/d/55K9999/compare/?from=bill&to=plenary&lang=nl&row=0&change=1&engine=", text)


class VoteCiteTests(ImportBase):
    def setUp(self):
        super().setUp()
        import_case(votes_case().manifest(), offline=True)

    def test_each_roll_call_has_a_reference(self):
        from proceedings.models import RollCall

        response = self.client.get("/d/55K9999/votes/")
        text = text_of(response)
        call = RollCall.objects.get(number=1)
        snap = call.sitting.snapshot
        self.assertIn("Belgian Chamber of Representatives, plenary sitting 77 of 2 May 2024, roll-call vote 1: 3 yes, 2 no, 1 abstained "
                      f"(names in paragraph {call.annex_index} of the report as stored on this site).", text)
        self.assertIn("Belgische Kamer van volksvertegenwoordigers, plenaire vergadering 77 van 2 mei 2024, naamstemming 1: 3 ja, 2 nee, 1 onthouding", text)
        self.assertIn("Chambre des représentants de Belgique, séance plénière 77 du 2 mai 2024, vote nominatif 1 : 3 oui, 2 non, 1 abstention", text)
        self.assertIn("Official source: https://www.dekamer.be/doc/PCRI/html/55/ip077x.html", text)
        self.assertIn(f"SHA-256 {snap.sha256[:12]}…", text)
        self.assertIn("Belgian Law Diff: http://testserver/d/55K9999/votes/#s77-p", text)
        self.assertIn("@misc{belgianlawdiff-55K-plen-77-vote-1,", text)
        self.assertEqual(response.content.decode().count("<summary>Cite this vote</summary>"), 3)  # two roll calls, one of them applied twice
        self.assertNotIn("<script>", response.content.decode())
        self.assertIn('src="/static/reader/cite.js"', response.content.decode())

    def rewrite(self, payload):
        from django.db import connection

        with connection.cursor() as cur:  # around the model on purpose: a release cannot be changed through it
            cur.execute("UPDATE releases_release SET payload = %s WHERE number = 1", [json.dumps(payload)])

    def test_release_is_named_only_while_it_holds_the_same_report_and_names(self):
        from releases.models import Release

        case = votes_case()
        import_case(case.manifest(), offline=True)
        self.assertIn("Working copy, which may change; no release holds this.", text_of(self.client.get("/d/55K9999/votes/")))
        ReviewItem.objects.filter(status="open").update(status="dismissed", note="generated test document")
        publish(case)
        frozen = text_of(self.client.get("/d/55K9999/votes/"))
        self.assertIn("Frozen in release 1: http://testserver/r/1/d/55K9999/.", frozen)
        self.assertNotIn("Working copy", frozen)
        payload = Release.objects.get().payload
        # The report was stored again with other bytes: the digest the reference prints is not the one the release froze.
        other_report = json.loads(json.dumps(payload))
        other_report["sittings"][0]["source"]["sha256"] = "0" * 64
        self.rewrite(other_report)
        changed = text_of(self.client.get("/d/55K9999/votes/"))
        self.assertNotIn("Frozen in release", changed)
        self.assertIn("Working copy, which may change; no release holds this.", changed)
        # Same counts, another name under "no" for vote 1: only the other roll call is still the one the release froze.
        other_names = json.loads(json.dumps(payload))
        names = other_names["sittings"][0]["roll_calls"][0]["names"]["no"]
        names[names.index("Tester Cor")] = "Tester Dirk"
        self.rewrite(other_names)
        page = text_of(self.client.get("/d/55K9999/votes/"))
        vote_1, vote_2 = (re.search(rf"@misc\{{belgianlawdiff-55K-plen-77-vote-{n},.*?\n\}}", page, re.S).group(0) for n in (1, 2))
        self.assertIn("Working copy, which may change; no release holds this.", vote_1)
        self.assertIn("Frozen in release 1", vote_2)
        self.rewrite(payload)
        self.assertNotIn("Working copy", text_of(self.client.get("/d/55K9999/votes/")))
