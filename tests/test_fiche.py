from datetime import date
from pathlib import Path

from django.test import SimpleTestCase

from sources.fiche import FicheParseError, parse_fiche

from .fiche_builder import author_row_a, author_row_b, fiche, sub_doc

BASE = "https://www.dekamer.be/flwb/html/55/N/55K9999.html"
REAL = Path(__file__).resolve().parent.parent / "var" / "inbox" / "55K3719.html"


class SyntheticFicheTests(SimpleTestCase):
    def parse(self, **kw):
        return parse_fiche(fiche(**kw), base_url=BASE)

    def test_dossier_and_dates_stay_separate(self):
        r = self.parse()
        self.assertEqual((r.legislature, r.chamber, r.number), (55, "K", "9999"))
        self.assertEqual(r.chamber_vote_on, date(2024, 5, 2))
        self.assertEqual(r.law_dated_on, date(2024, 5, 15))
        self.assertIsNone(r.senate_vote_on)  # absent -> None, never a default
        self.assertEqual(r.gazette_number, "110")
        self.assertEqual(r.status_labels, ["AANGENOMEN KAMER", "AANGENOMEN SENAAT"])  # not the "Volledige Fiche" link

    def test_documents_and_authors(self):
        r = self.parse()
        kam = [d for d in r.documents if d.body == "K"]
        self.assertEqual([d.number for d in kam], ["001", "002", "003"])
        d1 = kam[0]
        self.assertEqual((d1.type_label, d1.size_kb, str(d1.filed_on)), ("OVERGEZONDEN ONTWERP", 173, "2023-11-24"))
        self.assertEqual(d1.pdf_url, "https://www.dekamer.be/FLWB/PDF/55/9999/55K9999001.pdf")
        amend = kam[2]
        self.assertEqual(amend.type_label, "AMENDEMENT")
        self.assertEqual(amend.notes, ["APRÈS RAPPORT / NA VERSLAG"])
        self.assertEqual([(a.name_raw, a.party_raw, a.role_raw, a.member_key) for a in amend.authors],
                         [("Cor, Tester", "Open Vld", "AUTEUR", "00972"), ("Dan, Mock", "N-VA", "AUTEUR", "")])
        self.assertEqual(kam[1].authors[1].party_raw, "Ecolo-Groen")

    def test_unknown_type_label_preserved_as_printed(self):
        r = self.parse(subdocs=[sub_doc("002", "NOUVEAU TYPE INCONNU", "01/01/2024", "02/01/2024")])
        self.assertEqual(r.documents[1].type_label, "NOUVEAU TYPE INCONNU")

    def test_html_in_title_is_kept_as_text_not_markup(self):
        r = self.parse(title="&lt;script&gt;alert(1)&lt;/script&gt; law")
        self.assertEqual(r.title, "<script>alert(1)</script> law")

    # ---- failure paths ----
    def test_missing_title(self):
        with self.assertRaisesMessage(FicheParseError, "title"):
            self.parse(with_title=False)

    def test_not_a_fiche(self):
        with self.assertRaisesMessage(FicheParseError, "Story"):
            parse_fiche(b"<html><body>hello</body></html>", base_url=BASE)
        with self.assertRaises(FicheParseError):
            parse_fiche(b"", base_url=BASE)

    def test_malformed_date_is_an_error_not_a_default(self):
        with self.assertRaisesMessage(FicheParseError, "dd/mm/yyyy"):
            self.parse(voted="2 mei 2024")
        with self.assertRaisesMessage(FicheParseError, "valid date"):
            self.parse(voted="31/02/2024")

    def test_pdf_link_of_another_dossier(self):
        bad = sub_doc("002", "VERSLAG", "04/04/2024", "04/04/2024", dossier="1111")
        with self.assertRaisesMessage(FicheParseError, "another dossier"):
            self.parse(subdocs=[bad])

    def test_duplicate_document(self):
        s = sub_doc("002", "VERSLAG", "04/04/2024", "04/04/2024")
        with self.assertRaisesMessage(FicheParseError, "twice"):
            self.parse(subdocs=[s, s])

    def test_layout_drift_no_documents(self):
        raw = fiche().replace(b"Document Kamer", b"Dokument Kamer")
        with self.assertRaises(FicheParseError):
            parse_fiche(raw, base_url=BASE)

    def test_bad_encoding_name(self):
        with self.assertRaisesMessage(FicheParseError, "decode"):
            parse_fiche(fiche(), base_url=BASE, encoding="no-such-codec")


class RealPageRegression(SimpleTestCase):
    """Runs only when the real 55K3719 page was saved under var/inbox (not committed)."""

    def test_real_55K3719(self):
        if not REAL.exists():
            self.skipTest("real page not present")
        r = parse_fiche(REAL.read_bytes(), base_url="https://www.dekamer.be/flwb/html/55/N/55K3719.html")
        self.assertEqual((r.legislature, r.chamber, r.number), (55, "K", "3719"))
        kam = {d.number: d for d in r.documents if d.body == "K"}
        self.assertEqual(sorted(kam), ["001", "002", "003", "004", "005"])
        self.assertEqual(kam["004"].type_label, "AMENDEMENT")
        self.assertEqual(kam["004"].filed_on, date(2024, 4, 25))
        names = " ".join(a.name_raw for a in kam["004"].authors)
        self.assertIn("Van Quickenborne", names)
        self.assertIn("Loones", names)
        self.assertEqual(r.chamber_vote_on, date(2024, 5, 2))
        self.assertEqual(r.gazette_number, "110")
