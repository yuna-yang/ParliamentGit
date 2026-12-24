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
    d = tempfile.mkdtemp()
    p = Path(d) / "m.toml"
    p.write_text(text, encoding="utf8")
    return p


class ManifestTests(SimpleTestCase):
    def test_valid(self):
        m = load_manifest(write(GOOD))
        self.assertEqual(m.code, "55K9999")
        self.assertEqual(len(m.sources), 1)

    def test_missing_dossier_names_the_field(self):
        with self.assertRaisesMessage(ManifestError, "dossier"):
            load_manifest(write(GOOD.replace('dossier = "9999"\n', "")))

    def test_host_outside_allowlist(self):
        with self.assertRaisesMessage(ManifestError, "evil.example"):
            load_manifest(write(GOOD.replace("www.dekamer.be", "evil.example")))

    def test_http_refused(self):
        with self.assertRaisesMessage(ManifestError, "https"):
            load_manifest(write(GOOD.replace("https://", "http://")))

    def test_unsupported_language_and_kind(self):
        with self.assertRaisesMessage(ManifestError, "language"):
            load_manifest(write(GOOD.replace('"nl"', '"fr"')))
        with self.assertRaisesMessage(ManifestError, "kind"):
            load_manifest(write(GOOD.replace("dossier-fiche", "pdf")))

    def test_bad_toml_and_missing_file(self):
        with self.assertRaisesMessage(ManifestError, "not valid TOML"):
            load_manifest(write("[case"))
        with self.assertRaisesMessage(ManifestError, "does not exist"):
            load_manifest("no/such/file.toml")

    def test_non_numeric_dossier(self):
        with self.assertRaisesMessage(ManifestError, "digits"):
            load_manifest(write(GOOD.replace('"9999"', '"../etc"')))
