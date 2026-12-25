from datetime import date
from pathlib import Path

from django.test import SimpleTestCase

from sources.fiche import FicheParseError, parse_fiche

from .fiche_builder import author_row_b, fiche, sub_doc


def RAW(raw: bytes):
    return parse_fiche(raw, base_url="https://www.dekamer.be/flwb/html/55/N/55K9999.html", encoding="iso-8859-1")

BASE = "https://www.dekamer.be/flwb/html/55/N/55K9999.html"
INBOX = Path(__file__).resolve().parent.parent / "var" / "inbox"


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
        self.assertEqual([d.code_raw for d in r.documents], ["55K9999001", "55K9999002", "55K9999003"])
        d1 = r.documents[0]
        self.assertTrue(d1.is_main)
        self.assertEqual((d1.type_label, d1.size_kb, str(d1.filed_on)), ("OVERGEZONDEN ONTWERP", 173, "2023-11-24"))
        self.assertEqual(d1.pdf_url, "https://www.dekamer.be/FLWB/PDF/55/9999/55K9999001.pdf")
        amend = r.documents[2]
        self.assertEqual(amend.type_label, "AMENDEMENT")
        self.assertEqual(amend.notes, ["APRÈS RAPPORT / NA VERSLAG"])
        self.assertEqual([(a.name_raw, a.party_raw, a.role_raw, a.member_key) for a in amend.authors],
                         [("Cor, Tester", "Open Vld", "AUTEUR", "00972"), ("Dan, Mock", "N-VA", "AUTEUR", "")])
        self.assertEqual(r.documents[1].authors[1].party_raw, "Ecolo-Groen")

    def test_author_without_link_or_separator_is_kept_whole(self):
        r = self.parse(main_authors="Jan, Jansen cd&v (AUTEUR)<br>")
        a = r.documents[0].authors[0]
        self.assertEqual((a.name_raw, a.party_raw, a.role_raw), ("Jan, Jansen cd&v", "", "AUTEUR"))
        self.assertEqual(a.printed, "Jan, Jansen cd&v (AUTEUR)")

    def test_senate_document_keeps_its_printed_code_and_does_not_leak_rows(self):
        r = self.parse(senate=True)
        sen = r.documents[-1]
        self.assertEqual((sen.body, sen.code_raw, sen.number, str(sen.filed_on)), ("S", "55S0481001", "001", "2023-10-05"))
        self.assertTrue(sen.pdf_url.startswith("https://www.senate.be/"))
        self.assertEqual(len(r.documents[2].authors), 2)  # Senate author row did not land on the last sub-document

    def test_linked_documents_are_recorded(self):
        r = self.parse(linked=True)
        self.assertEqual(r.extra["linked_documents"][0]["code"], "55K3333001")

    def test_sub_document_without_pdf_gets_its_own_rows(self):
        subs = [sub_doc("002", "VERSLAG", "04/04/2024", "04/04/2024", [author_row_b("Ann, Example", "cd&v")]),
                sub_doc("003", "ERRATUM", "05/04/2024", "06/04/2024", [author_row_b("Dan, Mock", "N-VA")], pdf=False)]
        r = self.parse(subdocs=subs)
        self.assertEqual([(d.number, d.pdf_url != "", str(d.distributed_on), len(d.authors)) for d in r.documents[1:]],
                         [("002", True, "2024-04-04", 1), ("003", False, "2024-04-06", 1)])

    def test_unknown_rows_are_kept_not_dropped(self):
        r = self.parse(
            extra_header='<tr><td class="td1x"> Nieuw veld</td><td class="td0x">a</td></tr><tr><td class="td1x"> Nieuw veld</td><td class="td0x">b</td></tr>',
            after_main='<tr><td class="td1x"><img src="/s.gif"> Onbekend label</td><td class="td0x">waarde</td></tr>',
        )
        self.assertEqual(r.extra["Nieuw veld"], "a | b")
        self.assertEqual(r.documents[0].extra["Onbekend label"], "waarde")
        self.assertEqual(r.extra["Eurovoc descriptoren"], "ONE | TWO")
        self.assertEqual(r.extra["1. COMMISSIE KAMER / Rapporteur"], "Example, Ann cd&v")

    def test_procedure_calendar(self):
        r = self.parse()
        self.assertEqual([(e.stage_no, e.stage_label, str(e.on), e.label) for e in r.events],
                         [("1", "COMMISSIE KAMER", "2023-12-13", "IN BESPREKING"), ("1", "COMMISSIE KAMER", "2024-03-20", "AANGENOMEN")])

    def test_unknown_type_label_preserved_as_printed(self):
        r = self.parse(subdocs=[sub_doc("002", "NOUVEAU TYPE INCONNU", "01/01/2024", "02/01/2024")])
        self.assertEqual(r.documents[1].type_label, "NOUVEAU TYPE INCONNU")

    def test_html_in_title_is_kept_as_text_not_markup(self):
        r = self.parse(title="&lt;script&gt;alert(1)&lt;/script&gt; law")
        self.assertEqual(r.title, "<script>alert(1)</script> law")

    # ---- status row and the date printed without a label ----
    def test_status_is_read_from_its_row_and_the_submission_date_from_its_own(self):
        r = self.parse(status="HANGEND KAMER")
        self.assertEqual((r.status_labels, r.submitted_on), (["HANGEND KAMER"], date(2023, 10, 5)))

    def test_page_without_status_row_prints_the_submission_date_without_a_label(self):
        # The layout that was misread: no status row, and the submission-date row with an empty label cell.
        r = self.parse(status=None, submitted_label="", submitted="09/06/2024", main_filed="09/06/2024")
        self.assertEqual(r.status_labels, [])  # no status printed: none stored, and never the date
        self.assertEqual(r.submitted_on, date(2024, 6, 9))
        self.assertEqual(r.documents[0].filed_on, date(2024, 6, 9))  # the labelled date that confirms it
        self.assertEqual(r.chamber_vote_on, date(2024, 5, 2))  # the labelled rows after it are still read

    def test_page_without_status_row_and_without_any_date_row(self):
        r = self.parse(status=None, submitted=None)
        self.assertEqual((r.status_labels, r.submitted_on), ([], None))

    def test_a_date_is_never_stored_as_a_status(self):
        for row in ("AANGENOMEN KAMER <br> 09/06/2024", "09/06/2024 <br> AANGENOMEN KAMER", "AANGENOMEN KAMER 2", "09/06/2024 AANGENOMEN", "---"):
            with self.subTest(row=row), self.assertRaisesMessage(FicheParseError, "not a status"):
                self.parse(status=row)

    def test_unlabelled_date_that_the_page_does_not_confirm_is_refused(self):
        with self.assertRaisesMessage(FicheParseError, "09/06/2024") as raised:  # the main document says another day
            self.parse(status=None, submitted_label="", submitted="09/06/2024", main_filed="10/06/2024")
        self.assertIn("2024-06-10", str(raised.exception))
        with self.assertRaisesMessage(FicheParseError, "without a label"):  # a labelled submission date is printed too
            self.parse(status="09/06/2024")
        with self.assertRaisesMessage(FicheParseError, "two"):
            self.parse(status="09/06/2024", submitted_label="", submitted="09/06/2024", main_filed="09/06/2024")
        with self.assertRaisesMessage(FicheParseError, "valid date"):
            self.parse(status=None, submitted_label="", submitted="31/02/2024")
        no_filing_date = fiche(status=None, submitted_label="", submitted="09/06/2024", main_filed="09/06/2024").replace(
            b'<tr><td class="td1x"><img src="/s.gif"> Indieningsdatum</td><td class="td0x">09/06/2024</td></tr>', b"", 1)
        with self.assertRaisesMessage(FicheParseError, "without a label"):  # nothing labelled on the page says what the date is
            RAW(no_filing_date)

    def test_submission_date_read_from_a_row_without_a_label_says_so(self):
        from sources.fiche import UNLABELLED_SUBMISSION

        r = self.parse(status=None, submitted_label="", submitted="09/06/2024", main_filed="09/06/2024")
        self.assertEqual(r.extra[UNLABELLED_SUBMISSION], "09/06/2024")  # as printed; the label is the parser's reading
        self.assertNotIn(UNLABELLED_SUBMISSION, self.parse().extra)  # a labelled date carries no such mark

    # ---- rows printed without a label outside the header ----
    def test_date_without_a_label_under_a_document_is_kept_as_printed_and_is_not_a_filing_date(self):
        # Seen once in legislature 56 (56K0229, a Senate document): the filing-date row with an empty label cell.
        # Nothing else on the page says what that date is, so it is not a filing date; it is kept as a printed line.
        r = self.parse(main_filed_label="")
        main = r.documents[0]
        self.assertIsNone(main.filed_on)
        self.assertEqual(main.notes, ["24/11/2023"])
        self.assertEqual(str(main.distributed_on), "2023-11-28")  # the labelled rows after it are still read
        self.assertEqual(len(main.authors), 1)

    def test_other_rows_without_a_label_under_a_document_are_kept_as_its_notes(self):
        r = self.parse(after_main='<tr><td class="td1x"><img src="/s.gif"> </td><td class="td0x">EERSTE REGEL<br>TWEEDE REGEL</td></tr>'
                                  '<tr><td class="td1x"><img src="/s.gif"> </td><td class="td0x"> </td></tr>')
        self.assertEqual(r.documents[0].notes, ["EERSTE REGEL", "TWEEDE REGEL"])  # the empty row adds nothing
        self.assertEqual(str(r.documents[0].filed_on), "2023-11-24")

    def test_remark_in_the_row_that_closes_a_stage_is_kept_under_that_stage(self):
        r = self.parse(stage_remark="VOOR ADVIES/POUR AVIS")
        self.assertEqual(r.extra["1. COMMISSIE KAMER / (no label)"], "VOOR ADVIES/POUR AVIS")
        self.assertEqual(len(r.events), 2)  # the calendar before it is read as before
        self.assertEqual(r.extra["Eurovoc descriptoren"], "ONE | TWO")  # and the labelled rows after it
        self.assertNotIn("1. COMMISSIE KAMER / (no label)", self.parse().extra)  # an empty closing row stores nothing

    # ---- failure paths ----
    def test_truncated_page_is_refused(self):
        with self.assertRaisesMessage(FicheParseError, "truncated"):
            self.parse(end=False)
        whole = fiche()
        with self.assertRaisesMessage(FicheParseError, "truncated"):
            parse_fiche(whole[: whole.index(b"003.pdf")], base_url=BASE)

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
        with self.assertRaisesMessage(FicheParseError, "does not belong"):
            self.parse(subdocs=[bad])

    def test_main_document_printed_as_not_available_has_no_link(self):
        import re

        page = fiche(subdocs=[]).decode("iso-8859-1")
        without = re.sub(r'<a href="/FLWB/PDF/55/9999/55K9999001\.pdf"><img[^>]*></a>&nbsp; <a href="[^"]*">55K9999001</a>\s*&nbsp;&nbsp;173 Kb',
                         "55K9999001 <i><small>(niet beschikbaar)</small></i>", page)
        self.assertNotEqual(page, without)
        (doc,) = [d for d in RAW(without.encode("iso-8859-1")).documents if d.is_main and d.body == "K"]
        self.assertEqual((doc.code_raw, doc.pdf_url, doc.size_kb, doc.type_label), ("55K9999001", "", None, "OVERGEZONDEN ONTWERP"))
        self.assertIn("(niet beschikbaar)", doc.notes)
        with self.assertRaisesMessage(FicheParseError, "is not a document of"):  # the printed code must be this dossier's
            RAW(without.replace("55K9999001 <i>", "55K1111001 <i>").encode("iso-8859-1"))
        unlinked = without.replace("(niet beschikbaar)", "")
        with self.assertRaises(FicheParseError):  # no link and no printed reason is still refused
            RAW(unlinked.encode("iso-8859-1"))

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
    """Local only: runs when real pages were saved under var/inbox (they are not committed)."""

    def real(self, code):
        path = INBOX / f"{code}.html"
        if not path.exists():
            self.skipTest(f"real page {code} not present (local-only test)")
        return parse_fiche(path.read_bytes(), base_url=f"https://www.dekamer.be/flwb/html/55/N/{code}.html")

    def test_real_55K3719(self):
        r = self.real("55K3719")
        kam = {d.number: d for d in r.documents if d.body == "K"}
        self.assertEqual(sorted(kam), ["001", "002", "003", "004", "005"])
        self.assertEqual((kam["004"].type_label, kam["004"].filed_on), ("AMENDEMENT", date(2024, 4, 25)))
        names = " ".join(a.name_raw for a in kam["004"].authors)
        self.assertIn("Van Quickenborne", names)
        self.assertIn("Loones", names)
        self.assertEqual((r.chamber_vote_on, r.gazette_number), (date(2024, 5, 2), "110"))
        self.assertEqual([d.code_raw for d in r.documents if d.body == "S"], ["55S0481001"])
        self.assertEqual(len(r.events), 10)

    def test_real_55K3469(self):
        r = self.real("55K3469")
        self.assertEqual([d.number for d in r.documents], ["001", "002", "003", "004", "005"])
        self.assertEqual(len(r.documents[1].authors), 7)
        self.assertEqual(r.documents[0].authors[0].name_raw, "Gouvernement/Regering")
