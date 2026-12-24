from django.test import SimpleTestCase

from legislation.diffing import compare, diff_words, tokens
from legislation.models import TextStage
from sources.importer import ImportErrorReport, import_case

from .fiche_builder import fiche
from .pdf_builder import pdf, two_columns
from .test_import_and_reader import CaseDir, ImportBase


def ops(a, b):
    return [(s.op, s.text) for s in diff_words(a, b)]


class DiffEngineTests(SimpleTestCase):
    """Synthetic suite: each case is a known edit and the exact marking expected for it."""

    def test_identical(self):
        self.assertEqual(ops("De wet wordt gewijzigd.", "De wet wordt gewijzigd."), [("equal", "De wet wordt gewijzigd.")])

    def test_insertion_deletion_replacement(self):
        self.assertEqual(ops("De minister beslist.", "De bevoegde minister beslist."), [("equal", "De "), ("insert", "bevoegde "), ("equal", "minister beslist.")])
        self.assertEqual(ops("De bevoegde minister beslist.", "De minister beslist."), [("equal", "De "), ("delete", "bevoegde "), ("equal", "minister beslist.")])
        self.assertEqual(ops("binnen dertig dagen", "binnen zestig dagen"), [("equal", "binnen "), ("delete", "dertig"), ("insert", "zestig"), ("equal", " dagen")])

    def test_numbers_and_punctuation_are_changes(self):
        self.assertEqual(ops("artikel 3, § 2", "artikel 4, § 2"), [("equal", "artikel "), ("delete", "3"), ("insert", "4"), ("equal", ", § 2")])
        self.assertEqual(ops("de wet.", "de wet;"), [("equal", "de wet"), ("delete", "."), ("insert", ";")])
        self.assertIn(("insert", "niet "), ops("Het is toegestaan.", "Het is niet toegestaan."))

    def test_extraction_noise_is_not_a_change(self):
        self.assertEqual([o for o, _ in ops("le texte est iden-tique", "le texte est identique")], ["equal"])
        self.assertEqual([o for o, _ in ops("l’article  7bis", "l'article 7bis")], ["equal"])
        self.assertEqual([o for o, _ in ops("“Der Staat”", "\"Der Staat\"")], ["equal"])

    def test_hyphens_between_digits_and_signs_are_never_ignored(self):
        for a, b in (("in de artikelen 10-12 bedoelde gevallen.", "in de artikelen 1012 bedoelde gevallen."),
                     ("een bedrag van -5 euro.", "een bedrag van 5 euro."), ("de leden 1-3 en 5", "de leden 13 en 5")):
            with self.subTest(a=a):
                self.assertFalse(compare([("x", a)], [("y", b)]).identical)
                self.assertNotEqual([o for o, _ in ops(a, b)], ["equal"])

    def test_encoding_differences_are_not_changes(self):
        self.assertEqual([o for o, _ in ops("co\u00adoperatie", "cooperatie")], ["equal"])
        self.assertEqual([o for o, _ in ops("cafe\u0301", "caf\u00e9")], ["equal"])
        self.assertEqual([o for o, _ in ops("niet\u2011bindend", "niet-bindend")], ["equal"])

    def test_case_and_accents_are_changes(self):
        self.assertIn(("delete", "staat"), ops("de staat", "de Staat"))
        self.assertIn(("insert", "été"), ops("a ete", "a été"))

    def test_empty_sides(self):
        self.assertEqual(ops("", "nieuw"), [("insert", "nieuw")])
        self.assertEqual(ops("oud", ""), [("delete", "oud")])
        self.assertEqual(ops("", ""), [])

    def test_tokens_keep_all_characters(self):
        text = "Art. 7bis, § 1er – l’État (fédéral): “x”.\u00a0Fin"
        self.assertEqual("".join(tokens(text)), text)

    def test_paragraph_alignment(self):
        left = [("a1", "Artikel 1. De wet is van toepassing."), ("a2", "Artikel 2. De minister beslist binnen dertig dagen."), ("a3", "Artikel 3. Opgeheven bepaling over iets anders.")]
        right = [("b1", "Artikel 1. De wet is van toepassing."), ("b2", "Artikel 1/1. Een volledig nieuwe bepaling wordt hier ingevoegd."),
                 ("b3", "Artikel 2. De minister beslist binnen zestig dagen.")]
        c = compare(left, right)
        self.assertEqual([(r.kind, r.left_ref, r.right_ref) for r in c.rows],
                         [("equal", "a1", "b1"), ("inserted", "", "b2"), ("changed", "a2", "b3"), ("deleted", "a3", "")])
        self.assertEqual(c.counts, {"equal": 1, "changed": 1, "inserted": 1, "deleted": 1})
        self.assertFalse(c.identical)
        self.assertTrue(compare(left, left).identical)
        self.assertEqual(compare([], []).rows, [])

    def test_result_is_deterministic(self):
        a, b = "een twee drie vier vijf zes", "een drie twee vier zes zeven"
        self.assertEqual(ops(a, b), ops(a, b))


OLD_FR = ["Article 2", "Le ministre décide dans les trente jours", "qui suivent la demande.", "Article 3", "La loi entre en vigueur le jour de sa publication."]
OLD_NL = ["Artikel 2", "De minister beslist binnen dertig dagen", "na de aanvraag.", "Artikel 3", "De wet treedt in werking op de dag van de publicatie."]
NEW_FR = ["Article 2", "Le ministre compétent décide dans les soixante", "jours qui suivent la demande.", "Article 3", "La loi entre en vigueur le jour de sa publication."]
NEW_NL = ["Artikel 2", "De bevoegde minister beslist binnen zestig", "dagen na de aanvraag.", "Artikel 3", "De wet treedt in werking op de dag van de publicatie."]
GAPS = (0, 2, 3)
BILL = pdf([two_columns(OLD_FR, OLD_NL, gap_after=GAPS)])
ADOPTED = pdf([two_columns(NEW_FR, NEW_NL, gap_after=GAPS)])
POINTER = pdf([two_columns(["Le texte adopté est identique au texte", "(DOC 55 9999/002, p. 1) de la commission."],
                           ["De aangenomen tekst is dezelfde als de tekst", "(DOC 55 9999/002, blz. 1) van de commissie."])])


def source(number, name):
    return f"""
[[source]]
kind = "pdf"
document = "{number}"
url = "https://www.dekamer.be/FLWB/PDF/55/9999/55K9999{number}.pdf"
file = "{name}"
retrieved_at = 2026-12-02T10:00:00Z
"""


STAGES = """
[[text_stage]]
key = "bill"
label = "Bill as introduced"
document = "001"
from_anchor = "p1-1"
to_anchor = "p1-8"
[[text_stage]]
key = "committee"
label = "Text adopted in committee"
document = "002"
from_anchor = "p1-1"
to_anchor = "p1-8"
[[text_stage]]
key = "plenary"
label = "Text adopted in plenary"
document = "003"
same_as = "committee"
evidence_anchor = "p1-2"
"""


def case(stages=STAGES):
    c = CaseDir(fiche(), source("001", "bill.pdf") + source("002", "adopted.pdf") + source("003", "pointer.pdf") + stages)
    for name, raw in (("bill.pdf", BILL), ("adopted.pdf", ADOPTED), ("pointer.pdf", POINTER)):
        (c.root / name).write_bytes(raw)
    return c


class StageTests(ImportBase):
    def test_stages_and_comparison_page(self):
        import_case(case().manifest(), offline=True)
        bill, committee, plenary = TextStage.objects.all()
        self.assertEqual(bill.languages(), ["nl", "fr"])
        self.assertEqual([t for _, t in bill.paragraphs("nl")][1], "De minister beslist binnen dertig dagen na de aanvraag.")
        self.assertEqual(plenary.paragraphs("fr"), committee.paragraphs("fr"))
        html = self.client.get("/d/55K9999/compare/?from=bill&to=committee&lang=nl").content.decode()
        for part in ("1 paragraph changed, 0 added, 0 removed, 1 unchanged", "<ins><span class=\"vh\" lang=\"en\">added: </span>bevoegde ",
                     "<del><span class=\"vh\" lang=\"en\">removed: </span>dertig", "zestig", 'lang="nl" class="diff"', "htmx.min.js",
                     "/d/55K9999/doc/001/#p1-", "/d/55K9999/doc/002/#p1-", "an editor's choice"):
            self.assertIn(part, html)
        default = self.client.get("/d/55K9999/compare/").content.decode()
        self.assertIn("Bill as introduced → Text adopted in plenary", default)
        fr = self.client.get("/d/55K9999/compare/?from=bill&to=committee&lang=fr").content.decode()
        self.assertIn("compétent ", fr)
        self.assertNotIn("bevoegde", fr)

    def test_page_offers_the_optional_island_and_works_without_it(self):
        from django.contrib.staticfiles import finders

        import_case(case().manifest(), offline=True)
        html = self.client.get("/d/55K9999/compare/?from=bill&to=committee&lang=nl").content.decode()
        self.assertIn('<div id="compare-tools"></div>', html)  # empty until the script fills it
        self.assertIn("reader/island/compare-island.js", html)
        self.assertIn('<button type="submit">Compare</button>', html)  # the form works without any script
        self.assertNotIn("<script>", html)  # no inline script: the content security policy would block it
        for name in ("reader/island/compare-island.js", "reader/vendor/htmx.min.js"):
            self.assertIsNotNone(finders.find(name), name)

    def test_block_of_undetermined_language_is_part_of_every_language(self):
        from legislation.models import TextBlock

        import_case(case().manifest(), offline=True)
        bill = TextStage.objects.get(key="bill")
        before = len(bill.paragraphs("nl"))
        block = TextBlock.objects.filter(doc_text__document=bill.document, language="fr", role="body").first()
        TextBlock.objects.filter(pk=block.pk).update(language="und")
        self.assertEqual(len(bill.paragraphs("nl")), before + 1)
        self.assertIn(block.anchor, [a for a, _ in bill.paragraphs("fr")])

    def test_htmx_gets_the_explanation_and_the_new_language_list(self):
        import_case(case().manifest(), offline=True)
        hx = {"HX-Request": "true"}
        bad = self.client.get("/d/55K9999/compare/?from=bill&to=committee&lang=de", headers=hx)
        self.assertEqual(bad.status_code, 200)  # HTMX would not show a 404 body
        self.assertContains(bad, "no text in that language")
        self.assertContains(bad, '<select id="lang" name="lang" hx-swap-oob="true">')
        self.assertEqual(self.client.get("/d/55K9999/compare/?from=bill&to=committee&lang=de").status_code, 404)
        self.assertNotContains(self.client.get("/d/55K9999/compare/?from=bill&to=committee&lang=nl"), "hx-swap-oob")

    def test_missing_anchor_is_explained_not_a_crash(self):
        from legislation.models import TextBlock

        import_case(case().manifest(), offline=True)
        bill = TextStage.objects.get(key="bill")
        TextBlock.objects.filter(doc_text__document=bill.document, anchor=bill.to_anchor).delete()
        self.assertContains(self.client.get("/d/55K9999/compare/?from=bill&to=committee"), "can no longer be located", status_code=404)

    def test_pointer_stage_says_so_instead_of_comparing(self):
        import_case(case().manifest(), offline=True)
        html = self.client.get("/d/55K9999/compare/?from=committee&to=plenary&lang=nl").content.decode()
        self.assertIn("the same text by the document's own statement", html)
        self.assertIn("/d/55K9999/doc/003/#p1-2", html)
        self.assertNotIn("<ins>", html)

    def test_htmx_request_gets_only_the_result(self):
        import_case(case().manifest(), offline=True)
        resp = self.client.get("/d/55K9999/compare/?from=bill&to=committee&lang=nl", headers={"HX-Request": "true"})
        html = resp.content.decode()
        self.assertTrue(html.lstrip().startswith("<h2>"))
        self.assertNotIn("<html", html)
        self.assertIn("HX-Request", resp["Vary"])

    def test_unknown_version_or_language_and_no_stages(self):
        import_case(case().manifest(), offline=True)
        resp = self.client.get("/d/55K9999/compare/?from=nope&to=bill")
        self.assertEqual(resp.status_code, 404)
        self.assertContains(resp, "not known for this dossier", status_code=404)
        self.assertContains(self.client.get("/d/55K9999/compare/?lang=de"), "no text in that language", status_code=404)
        TextStage.objects.all().delete()
        self.assertContains(self.client.get("/d/55K9999/compare/"), "No two versions of this text have been identified")

    def test_bad_stage_declarations_stop_the_import(self):
        cases = [
            (STAGES.replace('to_anchor = "p1-8"\n[[text_stage]]\nkey = "committee"', 'to_anchor = "p9-9"\n[[text_stage]]\nkey = "committee"'), "is not a run of blocks"),
            (STAGES.replace('key = "committee"', 'key = "bill"'), "used twice"),
            (STAGES.replace('same_as = "committee"', 'same_as = "later"'), "not declared before it"),
            (STAGES.replace('evidence_anchor = "p1-2"', 'evidence_anchor = "p1-1"\nfrom_anchor = "p1-1"'), "takes same_as + evidence_anchor"),
            (STAGES.replace('same_as = "committee"', 'same_as = "bill"'), "does not refer to document 001"),
            (STAGES.replace('document = "002"', 'document = "007"'), "document 007 has no imported text"),
        ]
        for stages, message in cases:
            with self.subTest(message=message), self.assertRaisesMessage(ImportErrorReport, message):
                import_case(case(stages).manifest(), offline=True)
        self.assertEqual(TextStage.objects.count(), 0)
