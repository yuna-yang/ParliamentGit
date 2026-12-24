from django.core.management import CommandError, call_command
from django.test import SimpleTestCase
from lxml import etree

from legislation.models import DocumentXml
from legislation.xmldoc import NS, XmlBuildError, find_references, render_html, safe_parser, validate
from sources.importer import import_case
from sources.models import ReviewItem

from .fiche_builder import fiche
from .pdf_builder import pdf, two_columns
from .test_import_and_reader import CaseDir, ImportBase

FR = ["Le texte adopté est identique au texte du projet", "(DOC 55 9999/002, p. 1) et il cite aussi", "(DOC 55 9999/002, p. 9) puis encore",
      "(DOC 55 1234/001, p. 2) qui est d'un autre dossier."]
NL = ["De tekst is dezelfde als de tekst van het ontwerp", "(DOC 55 9999/002, blz. 1) en verwijst ook naar", "(DOC 55 9999/001, blz. 1) dat niet is ingevoerd.",
      "Een regel met <script>alert(1)</script> & tekens."]
POINTER = pdf([two_columns(FR, NL)])
PLAIN = pdf([[(50, 120, "Le texte du projet est celui qui est dans la loi et que la Chambre a adopté.")]])
SOURCES = """
[[source]]
kind = "pdf"
document = "003"
url = "https://www.dekamer.be/FLWB/PDF/55/9999/55K9999003.pdf"
file = "pointer.pdf"
retrieved_at = 2026-12-02T10:00:00Z
[[source]]
kind = "pdf"
document = "002"
url = "https://www.dekamer.be/FLWB/PDF/55/9999/55K9999002.pdf"
file = "plain.pdf"
retrieved_at = 2026-12-02T10:00:00Z
[expect]
[[expect.reference]]
document = "003"
to_document = "002"
to_page = {page}
status = "resolved"
"""


def case(page=1):
    c = CaseDir(fiche(), SOURCES.format(page=page))
    (c.root / "pointer.pdf").write_bytes(POINTER)
    (c.root / "plain.pdf").write_bytes(PLAIN)
    return c


class XmlUnitTests(SimpleTestCase):
    def test_reference_pattern(self):
        self.assertEqual([r[2:] for r in find_references("x (DOC 55 3719/001, blz. 3) y (DOC 55 0042/012, p. 10)")],
                         [(55, "3719", "001", 3), (55, "42", "012", 10)])
        self.assertEqual(list(find_references("DOC 55 3719/001 without brackets")), [])

    def test_schema_refuses_other_xml(self):
        with self.assertRaisesMessage(XmlBuildError, "does not follow the document schema"):
            validate(f'<document xmlns="{NS}" code="x"/>'.encode())
        with self.assertRaisesMessage(XmlBuildError, "not well-formed"):
            validate(b"<document>")

    def test_entities_are_not_expanded_and_transform_has_no_file_access(self):
        evil = b'<!DOCTYPE d [<!ENTITY x SYSTEM "file:///etc/passwd">]><d>&x;</d>'
        tree = etree.fromstring(evil, safe_parser())
        self.assertEqual((tree.text or "").strip(), "")  # the entity was left unresolved
        with self.assertRaises(XmlBuildError):
            render_html(evil, "/d/x/doc/")


class XmlImportTests(ImportBase):
    def test_xml_is_valid_rendered_and_served(self):
        c = case()
        import_case(c.manifest(), offline=True)
        x = DocumentXml.objects.get(document__number="003")
        tree = validate(x.xml.encode())
        self.assertEqual((tree.get("code"), tree.get("pages"), tree.get("source-sha256")), ("55K9999003", "1", x.document.text.snapshot.sha256))
        self.assertEqual(sorted((r["document"], r["page"], r["status"]) for r in x.references),
                         [("001", 1, "not-imported"), ("001", 2, "other-dossier"), ("002", 1, "resolved"), ("002", 1, "resolved"), ("002", 9, "no-such-page")])
        html = self.client.get("/d/55K9999/doc/003/").content.decode()
        self.assertIn('<a class="xref" href="/d/55K9999/doc/002/#page-1">(DOC 55 9999/002, p. 1)</a>', html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; &amp; tekens.", html)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn('class="band cols-2"', html)
        self.assertNotIn("style=", html)  # the content security policy forbids inline styles
        self.assertIn("3 references to other documents in this text cannot be opened here", html)
        resp = self.client.get("/d/55K9999/doc/003.xml")
        self.assertEqual(resp["Content-Type"], "application/xml; charset=utf-8")
        validate(resp.content)
        self.assertEqual(self.client.get("/d/55K9999/doc/001.xml").status_code, 404)
        self.assertEqual(sorted(ReviewItem.objects.filter(kind="reference").values_list("key", flat=True)), ["55K9999003-p1-1-002-9", "55K9999003-p1-2-001-1"])
        call_command("check_case", str(c.manifest_path), stdout=open(__import__("os").devnull, "w"))

    def test_whole_document_reference_links_and_can_back_a_pointer_stage(self):
        from legislation.models import TextStage

        c = CaseDir(fiche(), SOURCES.format(page=1).replace("to_page = 1\n", "")
                    + """
[[expect.reference]]
document = "003"
to_document = "002"
status = "resolved"
""")
        whole = pdf([two_columns(["Le texte adopté est identique au texte", "adopté par la commission (DOC 55 9999/002)."],
                                 ["De aangenomen tekst is dezelfde als de tekst", "aangenomen door de commissie (DOC 55 9999/002)."])])
        (c.root / "pointer.pdf").write_bytes(whole)
        (c.root / "plain.pdf").write_bytes(PLAIN)
        text = c.manifest_path.read_text(encoding="utf-8").replace("[expect]", """[[text_stage]]
key = "committee"
label = "Committee"
document = "002"
from_anchor = "p1-1"
to_anchor = "p1-1"
[[text_stage]]
key = "plenary"
label = "Plenary"
document = "003"
same_as = "committee"
evidence_anchor = "p1-2"
[expect]""", 1)
        c.manifest_path.write_text(text, encoding="utf-8")
        import_case(c.manifest(), offline=True)
        html = self.client.get("/d/55K9999/doc/003/").content.decode()
        self.assertIn('<a class="xref" href="/d/55K9999/doc/002/">(DOC 55 9999/002)</a>', html)
        self.assertEqual(TextStage.objects.get(key="plenary").same_as.key, "committee")
        call_command("check_case", str(c.manifest_path), stdout=open(__import__("os").devnull, "w"))

    def test_reference_expectation_fails_when_not_resolved(self):
        c = case(page=9)
        import_case(c.manifest(), offline=True)
        with self.assertRaisesMessage(CommandError, "has no reference to 002 page 9 with status resolved"):
            call_command("check_case", str(c.manifest_path))
