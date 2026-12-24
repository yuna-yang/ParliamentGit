import tempfile
from pathlib import Path

from django.test import SimpleTestCase

from sources.manifest import ManifestError, load_manifest

GOOD = """
[case]
jurisdiction = "BE"
chamber = "K"
legislature = 55
dossier = "9999"
[[source]]
kind = "dossier-fiche"
language = "nl"
url = "https://www.dekamer.be/flwb/html/55/N/55K9999.html"
"""


def write(text):
    p = Path(tempfile.mkdtemp()) / "m.toml"
    p.write_text(text, encoding="utf8")
    return p


class ManifestTests(SimpleTestCase):
    def bad(self, text, message):
        with self.assertRaisesMessage(ManifestError, message):
            load_manifest(write(text))

    def test_valid(self):
        m = load_manifest(write(GOOD))
        self.assertEqual((m.code, len(m.sources)), ("55K9999", 1))

    def test_missing_dossier_names_the_field(self):
        self.bad(GOOD.replace('dossier = "9999"\n', ""), "dossier")

    def test_host_port_and_scheme(self):
        self.bad(GOOD.replace("www.dekamer.be", "evil.example"), "evil.example")
        self.bad(GOOD.replace("https://", "http://"), "https")
        self.bad(GOOD.replace("www.dekamer.be/", "www.dekamer.be:8443/"), "port")

    def test_unsupported_language_and_kind(self):
        self.bad(GOOD.replace('"nl"', '"fr"'), "language")
        self.bad(GOOD.replace("dossier-fiche", "docx"), "kind")

    def test_bad_toml_and_missing_file(self):
        self.bad("[case", "not valid TOML")
        with self.assertRaisesMessage(ManifestError, "does not exist"):
            load_manifest("no/such/file.toml")

    def test_dossier_number_and_chamber_shape(self):
        self.bad(GOOD.replace('"9999"', '"../etc"'), "digits")
        self.bad(GOOD.replace('"9999"', '"0042"'), "leading zeros")
        self.bad(GOOD.replace('chamber = "K"', 'chamber = "kamer"'), "capital letter")

    def test_offline_file_needs_retrieval_time(self):
        self.bad(GOOD + 'file = "p.html"\n', "retrieved_at")
        m = load_manifest(write(GOOD + 'file = "p.html"\nretrieved_at = 2026-12-24T01:40:05Z\n'))
        self.assertEqual(m.sources[0].retrieved_at.year, 2026)

    def test_exactly_one_dossier_page(self):
        second = GOOD + GOOD[GOOD.index("[[source]]"):].replace("55K9999.html", "55K9999b.html")
        self.bad(second, "exactly one")

    def test_unknown_keys_are_refused_so_typos_cannot_pass(self):
        self.bad(GOOD + "[expect]\ndocumnt_count = 3\n", "documnt_count")
        self.bad(GOOD + '[[expect.document]]\ntype_label = "X"\n', "number")
        self.bad(GOOD.replace('language = "nl"', 'language = "nl"\nlangage = "x"'), "langage")
        self.bad(GOOD + "[extra]\nx = 1\n", "extra")
