from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import SimpleTestCase

from legislation.amendments import parse_amendments, sponsor_names
from legislation.models import Amendment
from sources.importer import import_case
from sources.models import ReviewItem

from .fiche_builder import author_row_b, fiche, sub_doc
from .pdf_builder import pdf, two_columns
from .test_import_and_reader import CaseDir, ImportBase


def blk(language, text, n, columns=2, role="body", column=None, x0=None, x1=None, band=None):
    """A text block as the extractor gives it. French stands left and Dutch right, as on the sheets of legislature 55;
    a block of one column is centred under the left column unless told otherwise."""
    column = (0 if language == "fr" else 1) if column is None else column
    if x0 is None:
        x0, x1 = (76.0, 228.0) if columns == 1 else ((50.0, 289.0) if column == 0 else (308.0, 547.0))
    return SimpleNamespace(language=language, text=text, anchor=f"p1-{n}", columns=columns, column=column if columns > 1 else 0, role=role, top=0.0, bottom=10.0 * (text.count("\n") + 1),
                           page=1, band=n if band is None else band, x0=x0, x1=x1)


def sheet_blocks(marker_fr="", marker_nl="", second=True):
    rows = [("fr", f"N° 1 de M. Tester{marker_fr}"), ("nl", f"Nr. 1 van de heer Tester{marker_nl}"),
            ("fr", "Art. 3"), ("nl", "Art. 3"),
            ("fr", "Remplacer le premier alinéa par ce qui suit:"), ("nl", "Het eerste lid vervangen als volgt:"),
            ("fr", "“Le texte nouveau.”"), ("nl", "“De nieuwe tekst.”"),
            ("fr", "Deuxième alinéa du texte."), ("nl", "Tweede lid van de tekst."),
            ("fr", "JUSTIFICATION"), ("nl", "VERANTWOORDING"),
            ("fr", "Parce que c'est mieux."), ("nl", "Omdat het beter is.")]
    blocks = [blk(lang, text, i) for i, (lang, text) in enumerate(rows, 1)]
    blocks.append(blk("und", "Cor Tester (Open Vld)", 50, columns=1))
    if second:
        blocks += [blk("fr", "N° 2 de Mme Mock et M. Tester", 60), blk("nl", "Nr. 2 van mevrouw Mock en de heer Tester", 61),
                   blk("fr", "Art. 4", 62), blk("nl", "Art. 4", 63),
                   blk("fr", "Supprimer cet article.", 64), blk("nl", "Dit artikel weglaten.", 65)]
    return blocks


class ParserTests(SimpleTestCase):
    def test_parts_are_separated_per_language_and_role(self):
        ams, issues = parse_amendments(sheet_blocks())
        self.assertEqual(issues, [])
        a1, a2 = ams
        self.assertEqual((a1.number, a1.sponsors_printed), (1, {"fr": "M. Tester", "nl": "de heer Tester"}))
        self.assertEqual(a1.text("nl", "target"), "Art. 3")
        self.assertEqual(a1.text("fr", "instruction"), "Remplacer le premier alinéa par ce qui suit:\n\nDeuxième alinéa du texte.")
        self.assertEqual(a1.text("nl", "proposed"), "“De nieuwe tekst.”")
        self.assertEqual(a1.text("nl", "instruction"), "Het eerste lid vervangen als volgt:\n\nTweede lid van de tekst.")  # the quotation closed
        self.assertEqual(a1.text("fr", "justification"), "Parce que c'est mieux.")
        self.assertEqual(a1.signatures, [("Cor Tester (Open Vld)", "p1-50")])
        self.assertEqual(a2.text("nl", "instruction"), "Dit artikel weglaten.")
        self.assertEqual(a2.text("nl", "proposed"), "")

    def test_withdrawal_marker_is_recorded_as_printed(self):
        ams, issues = parse_amendments(sheet_blocks(" (retiré)", "\n(ingetrokken)"))
        self.assertEqual(ams[0].withdrawn_printed, {"fr": "(retiré)", "nl": "(ingetrokken)"})
        self.assertEqual(ams[0].sponsors_printed["nl"], "de heer Tester")
        self.assertEqual(ams[1].withdrawn_printed, {})
        self.assertEqual(issues, [])

    def test_things_an_editor_must_see(self):
        _, issues = parse_amendments(sheet_blocks(" (retiré)", ""))
        self.assertIn("withdrawal marker printed in one language only", issues[0].message)
        _, issues = parse_amendments(sheet_blocks(" (nouveau)", " (nieuw)"))
        self.assertIn("unrecognised marker", issues[0].message)
        blocks = [b for b in sheet_blocks() if b.text not in ("Art. 3",)]
        _, issues = parse_amendments(blocks)
        self.assertEqual({i.key for i in issues}, {"target-1-fr", "target-1-nl"})
        blocks = [b for b in sheet_blocks() if not b.text.startswith("Nr. 2")]
        _, issues = parse_amendments(blocks)
        self.assertIn("no Dutch heading", " ".join(i.message for i in issues))
        gap = [b for b in sheet_blocks()]
        gap[-6].text, gap[-5].text = "N° 5 de Mme Mock", "Nr. 5 van mevrouw Mock"
        _, issues = parse_amendments(gap)
        self.assertIn("not consecutive", issues[-1].message)

    def test_sponsor_names(self):
        self.assertEqual(sponsor_names("M. Loones"), ["Loones"])
        self.assertEqual(sponsor_names("de heer Van Quickenborne"), ["Van Quickenborne"])
        self.assertEqual(sponsor_names("Mme Mock et M. Tester"), ["Mock", "Tester"])
        self.assertEqual(sponsor_names("mevrouw Creemers c.s."), ["Creemers"])
        self.assertEqual(sponsor_names("MM. Loones, De Roover et Mme Mock"), ["Loones", "De Roover", "Mock"])


FR = ["N° 1 de M. Tester", "Art. 3", "Remplacer le premier alinéa par ce qui suit:", "“Le texte nouveau est celui de la loi.”",
      "JUSTIFICATION", "Parce que c'est mieux pour les gens et pour la loi."]
NL = ["Nr. 1 van de heer Tester", "Art. 3", "Het eerste lid vervangen als volgt:", "“De nieuwe tekst is die van de wet.”",
      "VERANTWOORDING", "Omdat het beter is voor de mensen en voor de wet."]
SHEET = pdf([two_columns(FR, NL, gap_after=(0, 1, 2, 3, 4)) + [(220, 420, "Cor Tester (Open Vld)")]])
SOURCE = """
[[source]]
kind = "pdf"
document = "003"
url = "https://www.dekamer.be/FLWB/PDF/55/9999/55K9999003.pdf"
file = "sheet.pdf"
retrieved_at = 2026-12-02T10:00:00Z
[expect]
[[expect.amendment]]
document = "003"
number = 1
sponsor = "Tester"
withdrawn = false
target_nl = "Art. 3"
proposed_nl_contains = "{needle}"
"""


def case(page=None, needle="De nieuwe tekst"):
    c = CaseDir(page or fiche(), SOURCE.format(needle=needle))
    (c.root / "sheet.pdf").write_bytes(SHEET)
    return c


class AmendmentImportTests(ImportBase):
    def test_amendment_is_stored_linked_and_shown(self):
        c = case()
        import_case(c.manifest(), offline=True)
        import_case(c.manifest(), offline=True)  # idempotent
        am = Amendment.objects.get()
        self.assertEqual((am.number, am.sponsor_printed_nl, am.marked_withdrawn), (1, "de heer Tester", False))
        self.assertEqual(am.sponsors.get().listed_author.name_raw, "Cor, Tester")
        self.assertEqual(ReviewItem.objects.count(), 0)
        call_command("check_case", str(c.manifest_path), stdout=open(__import__("os").devnull, "w"))
        html = self.client.get("/d/55K9999/amendments/").content.decode()
        for part in ("Amendment 1", "Cor, Tester (Open Vld)", "“De nieuwe tekst is die van de wet.”", "Justification given by the sponsor",
                     "does not show how its sponsor", '/d/55K9999/doc/003/#p1-'):
            self.assertIn(part, html)
        for word in ("supported", "rejected by", "voted for"):
            self.assertNotIn(word, html.lower())

    def test_check_reports_wrong_expectation(self):
        c = case(needle="tekst die er niet staat")
        import_case(c.manifest(), offline=True)
        with self.assertRaisesMessage(CommandError, "proposed text (nl) does not contain"):
            call_command("check_case", str(c.manifest_path))

    def test_unmatched_sponsor_opens_a_review_item_that_survives_and_closes(self):
        other = fiche(subdocs=[sub_doc("002", "VERSLAG", "04/04/2024", "04/04/2024"),
                               sub_doc("003", "AMENDEMENT", "25/04/2024", "02/05/2024", [author_row_b("Dan, Mock", "N-VA")])])
        c = case(page=other)
        result = import_case(c.manifest(), offline=True)
        item = ReviewItem.objects.get()
        self.assertEqual((item.kind, item.status), ("amendment-sponsor", "open"))
        self.assertIn("matches 0 of the authors", item.message)
        self.assertIn("need an editor", result.messages[-1])
        self.assertIsNone(Amendment.objects.get().sponsors.get().listed_author)
        html = self.client.get("/d/55K9999/amendments/").content.decode()
        self.assertIn("not matched to a listed author", html)
        self.assertIn("wait", html)
        item.status, item.note = "dismissed", "The sheet was co-signed later."
        item.save()
        import_case(c.manifest(), offline=True)
        self.assertEqual(ReviewItem.objects.get().status, "dismissed")  # an editor's decision is not reopened
        ReviewItem.objects.update(status="open")
        c.page.write_bytes(fiche())  # the page now lists Tester: the issue is gone
        import_case(c.manifest(), offline=True)
        self.assertEqual(ReviewItem.objects.get().status, "gone")

    def test_sheet_without_headings_and_sheet_without_pdf(self):
        c = case()
        (c.root / "sheet.pdf").write_bytes(pdf([[(50, 120, "Une page qui est dans la langue mais sans amendement du tout.")]]))
        import_case(c.manifest(), offline=True)
        self.assertIn("no amendment heading", ReviewItem.objects.get().message)
        self.assertContains(self.client.get("/d/55K9999/amendments/"), "No amendment could be read from the sheet")

    def test_sheet_whose_pdf_is_not_in_the_case(self):
        plain = CaseDir(fiche())
        import_case(plain.manifest(), offline=True)
        self.assertContains(self.client.get("/d/55K9999/amendments/"), "its text has not been imported")


class ReviewDeskTests(ImportBase):
    def test_desk_requires_login_and_evidence_is_read_only(self):
        self.assertEqual(self.client.get("/review/").status_code, 302)
        get_user_model().objects.create_superuser("editor", "", "a-long-test-password")
        self.client.login(username="editor", password="a-long-test-password")
        import_case(case().manifest(), offline=True)
        self.assertEqual(self.client.get("/review/sources/reviewitem/").status_code, 200)
        self.assertEqual(self.client.get("/review/sources/sourcesnapshot/add/").status_code, 403)
        from sources.models import SourceSnapshot
        snap = SourceSnapshot.objects.first()
        self.assertEqual(self.client.post(f"/review/sources/sourcesnapshot/{snap.pk}/delete/", {"post": "yes"}).status_code, 403)
