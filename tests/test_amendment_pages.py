"""Work item 24, the reader's side: the amendments page of a dossier read in bulk, the amendment lines of the
comparison and of the change inspector, the overview figure and the data files. Offline: every sheet is built here."""
import csv
import io
from unittest import mock

from legislation.amendments import PARSER_VERSION
from legislation.bulkamendments import import_amendments
from legislation.matching import ProposedIndex, find_matches
from legislation.models import Amendment
from reader.changes import coverage
from releases.datasets import BY_NAME, csv_lines
from .pdf_builder import pdf
from .test_bulkamendments import sheet_pdf
from .test_bulktexts import BulkTextBase, Site, page, policy
from .test_change_detail import amendment
from .test_stagefinder import adopted_pdf, bill_pdf, law_page

NEW = "De Koning bepaalt de datum van inwerkingtreding van deze wet."
OLD = "De minister bepaalt de datum van inwerkingtreding."
LINE = "Amendment no. 1 in document 002 proposed wording that matches this change"
COMPARE = "/d/56K7/compare/?from=d001&to=d004&lang=nl"


class Base(BulkTextBase):
    def load(self, sheet=None, pages=None):
        """56K7: a bill, the text adopted in committee with a new second article, and a sheet whose amendment 1
        proposes exactly that wording (amendment 2 proposes something else)."""
        bodies = {"56K0007001": bill_pdf(second=OLD), "56K0007004": adopted_pdf(second=NEW),
                  "56K0007002": sheet or SHEET_OF_TWO}
        site = Site(pages or {7: law_page(7)}, bodies=bodies)
        self.read_pages(site)
        self.texts(site)
        with mock.patch("sources.importer.fetch", site):
            self.report = import_amendments(56, policy=policy())
        return site


def _two() -> bytes:
    """A sheet of two amendments, one to a page. The wording amendment 1 proposes is printed over two lines, as a
    column of a real sheet would break it."""
    from .pdf_builder import two_columns

    out = []
    for number, first, second in ((1, "“Art. 2. De Koning bepaalt de datum van", "inwerkingtreding van deze wet.”"), (2, "“De nieuwe tekst is", "die van de wet.”")):
        nl = [f"Nr. {number} van de heer Tester", "Art. 2", "Dit artikel vervangen als volgt:", first, second, "VERANTWOORDING", "Omdat het beter is voor de mensen."]
        fr = [f"N° {number} de M. Tester", "Art. 2", "Remplacer cet article par ce qui suit:", "“Le texte nouveau est", "celui de la loi.”", "JUSTIFICATION", "Parce que c'est mieux."]
        out.append(two_columns(nl, fr, gap_after=(0, 1, 2, 4, 5)) + [(100, 420, "Cor Tester (Open Vld)")])
    return pdf(out)


SHEET_OF_TWO = _two()


def _parts() -> bytes:
    """A sheet whose only amendment is about two articles, each with its own instruction (56K0135002)."""
    from .pdf_builder import two_columns

    nl = ["Nr. 1 van de heer Tester", "A. Art. 2", "Dit artikel vervangen als volgt:", "“Een.”", "B. Art. 5", "Dit artikel weglaten.", "VERANTWOORDING", "Omdat het beter is voor de mensen."]
    fr = ["N° 1 de M. Tester", "A. Art. 2", "Remplacer cet article par ce qui suit:", "“Un.”", "B. Art. 5", "Supprimer cet article.", "JUSTIFICATION", "Parce que c'est mieux."]
    return pdf([two_columns(nl, fr, gap_after=(0, 1, 2, 3, 4, 5, 6)) + [(100, 420, "Cor Tester (Open Vld)")]])


class AmendmentsPageTests(Base):
    def test_each_instruction_stands_under_its_own_article(self):
        self.load(sheet=_parts())
        self.assertEqual((self.report.amendments_read, self.report.amendments_not_read), (1, 0))
        text = self.client.get("/d/56K7/amendments/").content.decode()
        dutch = text[text.index('<div lang="nl">'):]
        places = [dutch.index(words) for words in ("A. Art. 2", "Dit artikel vervangen", "“Een.”", "B. Art. 5", "Dit artikel weglaten")]
        self.assertEqual(places, sorted(places))

    def test_page_of_a_bulk_dossier_shows_each_amendment_as_printed_with_the_software_warning(self):
        self.load()
        self.assertEqual((self.report.amendments_read, self.report.amendments_not_read), (2, 0))
        response = self.client.get("/d/56K7/amendments/")
        text = response.content.decode()
        self.assertIn(f"These amendments were read by software ({PARSER_VERSION})", text)
        self.assertIn("not checked by an editor", text)
        self.assertEqual(text.count('<span class="tag">read by software, not checked by an editor</span>'), 2)
        self.assertIn('id="a-002-1"', text)
        self.assertIn("1 amendment sheet listed for this dossier; 2 amendments read.", text)
        for printed in ("de heer Tester", "M. Tester", "<strong>Art. 2</strong>", "Dit artikel vervangen als volgt:", "Remplacer cet article par ce qui suit:",
                        "“Art. 2. " + NEW + "”", "Omdat het beter is voor de mensen.", "Signed as printed: Cor Tester (Open Vld)"):
            self.assertIn(printed, text)
        self.assertIn('href="https://www.dekamer.be/FLWB/PDF/56/0007/56K0007002.pdf">official PDF</a>', text)
        self.assertRegex(text, r'href="/d/56K7/doc/002/#p1-\d+">p1-\d+</a>')  # every part points at its block
        self.assertNotIn("Not read", text)
        for banned in ("was adopted", "score", "ranking"):
            self.assertNotIn(banned, text)

    def test_what_was_not_read_is_listed_with_its_reason_and_the_official_pdf_and_is_not_shown_as_read(self):
        self.load(sheet=sheet_pdf(1, 2, target="Wat de bepaling betreft"))
        text = self.client.get("/d/56K7/amendments/").content.decode()
        self.assertIn("0 amendments read, 2 not read", text)
        self.assertIn('<h2 id="h-not-read">Not read</h2>', text)
        self.assertIn("no target line (article) found after the heading", text)
        self.assertEqual(text.count("official PDF</a>)"), 2)
        self.assertNotIn("<article", text)  # no card: nothing of an amendment that was not read is shown as its text
        self.assertNotIn("De nieuwe tekst is die van de wet", text)

    def test_sheet_without_an_amendment_heading_and_sheet_not_imported_yet_are_said(self):
        pages = {7: law_page(7).replace(b"VERSLAG", b"AMENDEMENT")}  # document 003 is a second sheet
        site = Site(pages, bodies={"56K0007001": bill_pdf(second=OLD), "56K0007004": adopted_pdf(second=NEW),
                                   "56K0007002": pdf([[(50, 120, "Une page qui est dans la langue mais sans amendement du tout.")]])}, broken={"56K0007003"})
        self.read_pages(site)
        self.texts(site)
        with mock.patch("sources.importer.fetch", site):
            report = import_amendments(56, policy=policy())
        self.assertEqual((report.states["refused"], len(report.problems)), (1, 1))
        text = self.client.get("/d/56K7/amendments/").content.decode()
        self.assertIn("No amendment could be read from the sheet", text)
        self.assertIn("no amendment heading", text)
        self.assertIn("The sheet 56K0007003 is listed for this dossier but its text has not been imported", text)
        self.assertIn("2 amendment sheets listed for this dossier; 0 amendments read, 0 not read, 1 sheet from which none could be read, 1 sheet whose text is not stored", text)


class MatchLineTests(Base):
    def test_changed_paragraph_shows_a_collapsed_line_for_the_amendment_that_proposes_its_wording(self):
        self.load()
        text = self.client.get(COMPARE).content.decode()
        self.assertEqual(text.count(LINE), 1)
        self.assertIn(f'<details class="proposed small" lang="en"><summary>{LINE}</summary>', text)  # collapsed: a details element without "open"
        self.assertIn("A match made by software on wording (match-0.1)", text)
        self.assertIn("It does not show that the amendment was adopted, or that it is why the text changed.", text)
        self.assertIn("The amendment was read by software and not checked by an editor.", text)
        self.assertIn('href="/d/56K7/amendments/#a-002-1"', text)
        self.assertIn("For 1 changed or added paragraph an amendment read for this dossier proposes wording that matches", text)
        self.assertNotIn("Amendment no. 2 in document", text)  # it proposes other words
        self.assertIn("Under a changed paragraph, a line names each amendment read for this dossier", text)
        self.assertNotIn("Amendments and votes have not been read", text)
        fragment = self.client.get(COMPARE, HTTP_HX_REQUEST="true").content.decode()
        self.assertEqual(fragment.count(LINE), 1)

    def test_change_inspector_names_the_amendment_and_says_it_was_read_by_software(self):
        self.load()
        ctx = self.client.get(COMPARE).context
        row = next(i for i, r in enumerate(ctx["result"].rows) if getattr(r, "proposed", None))
        text = self.client.get(f"/d/56K7/compare/change/?from=d001&to=d004&lang=nl&row={row}&change=0").content.decode()
        self.assertIn('<a href="/d/56K7/amendments/#a-002-1">Amendment 1</a>', text)
        self.assertRegex(text, r"The later paragraph is \d+% the same as a paragraph this amendment proposes")
        self.assertIn("read by software, not checked by an editor", text)
        self.assertIn('in document 56K0007002 <span class="small">(heading as printed: <span lang="nl">de heer Tester</span> / <span lang="fr">M. Tester</span>)</span>.', text)
        self.assertNotIn("tabled by", text)  # a sponsor of a sheet read by software is the printed heading and nothing more
        self.assertIn("not that the proposal was adopted", text)
        self.assertNotIn(LINE, text)  # the inspector alone shows no comparison, so no line is computed for it
        whole = self.client.get(f"{COMPARE}&row={row}&change=0").content.decode()  # a copied link: comparison and change together
        self.assertEqual((whole.count(LINE), whole.count('<a href="/d/56K7/amendments/#a-002-1">Amendment 1</a>')), (1, 1))

    def test_amendment_that_was_not_read_matches_nothing(self):
        self.load()
        Amendment.objects.filter(number=1).update(not_read="amendment 1: for this test")
        text = self.client.get(COMPARE).content.decode()
        self.assertNotIn("proposed wording that matches this change", text)

    def test_dossier_without_amendments_shows_no_line_and_asks_no_more_of_the_database(self):
        site = Site({7: law_page(7)}, bodies={"56K0007001": bill_pdf(second=OLD), "56K0007004": adopted_pdf(second=NEW)})
        self.read_pages(site)
        self.texts(site)
        text = self.client.get(COMPARE).content.decode()
        self.assertNotIn("proposed wording", text)
        self.assertIn("1 paragraph changed", text)
        self.assertIn("Amendments and votes have not been read for this dossier.", text)

    def test_prepared_index_gives_what_the_rule_gives_one_change_at_a_time(self):
        long = "binnen zestig dagen na de ontvangst van de volledige aanvraag en uiterlijk op het einde van het jaar"
        ams = [amendment(1, "Artikel 5 wordt aangevuld als volgt: " + long), amendment(2, "Iets heel anders over de begroting van het jaar"),
               amendment(3, long.replace("zestig", "60"))]
        index = ProposedIndex(ams, "nl")
        self.assertEqual([(m.amendment.number, m.kind) for m in index.matches(long, long)],
                         [(m.amendment.number, m.kind) for m in find_matches(ams, "nl", long, long)])
        self.assertEqual([(m.amendment.number, m.kind) for m in index.for_paragraph(["zestig", long], long)], [(1, "contains"), (3, "paragraph")])
        self.assertEqual(index.for_paragraph(["zestig"], "kort"), [])  # too few letters to mean anything
        self.assertFalse(ProposedIndex([amendment(1, long, role="justification")], "nl"))

    def test_shortcuts_of_the_prepared_index_never_change_which_paragraphs_count_as_the_same(self):
        """The index skips the full comparison when a bound says it cannot reach the threshold. Checked against the
        plain rule on paragraphs that are made to fall on both sides of it."""
        import random
        from difflib import SequenceMatcher

        from legislation.matching import SAME_PARAGRAPH, squeeze

        rng = random.Random(24)
        words = ("de het een van en in op voor met door wet artikel lid koning minister datum bepaling termijn dagen jaar kamer regering "
                 "inwerkingtreding belasting bedrag percent aanvraag beslissing overeenkomst werknemer werkgever bijdrage").split()
        near = 0
        for case in range(150):
            base = [rng.choice(words) for _ in range(rng.randint(8, 60))]
            other = list(base)
            for _ in range(rng.randint(0, 6)):  # a few words replaced, dropped or added: around the threshold
                at = rng.randrange(len(other))
                other[at:at + rng.randint(0, 2)] = [rng.choice(words) for _ in range(rng.randint(0, 2))]
            if case % 5 == 0:
                rng.shuffle(other)  # the same letters in another order: the count of letters alone does not tell
            proposed, paragraph = " ".join(base), " ".join(other)
            ratio = SequenceMatcher(None, squeeze(paragraph), squeeze(proposed), autojunk=False).ratio()
            near += 0.8 <= ratio < 1
            expected = [("paragraph", ratio)] if ratio >= SAME_PARAGRAPH and len(squeeze(paragraph)) >= 24 else []
            found = ProposedIndex([amendment(1, proposed)], "nl").for_paragraph(["x"], paragraph)
            self.assertEqual([(m.kind, m.similarity) for m in found], expected, (proposed, paragraph))
        self.assertGreater(near, 30)  # the cases do sit near the threshold
        # The hardest case for the bound on shared runs of letters: short stretches in common, each followed by one
        # letter that only one of the two texts has. Such texts are 0.9 alike while sharing few runs.
        letters, tight = "abcdefghijklmnopqrstuvwxyz0123456789", 0
        for case in range(120):
            proposed, paragraph = [], []
            for stretch in range(rng.randint(8, 40)):
                common = "".join(rng.choice(letters) for _ in range(rng.choice((4, 4, 5, 5, 5, 6))))
                proposed.append(common + (rng.choice(letters) if stretch % 2 else ""))
                paragraph.append(common + ("" if stretch % 2 else rng.choice(letters)))
            proposed, paragraph = "".join(proposed), "".join(paragraph)
            ratio = SequenceMatcher(None, paragraph, proposed, autojunk=False).ratio()
            tight += 0.9 <= ratio < 0.92
            found = ProposedIndex([amendment(1, proposed)], "nl").for_paragraph(["x"], paragraph)
            self.assertEqual([(m.kind, m.similarity) for m in found], [("paragraph", ratio)] if ratio >= SAME_PARAGRAPH else [], (proposed, paragraph))
        self.assertGreater(tight, 20)


class FiguresAndDataTests(Base):
    def test_overview_counts_the_dossiers_that_have_both_a_comparison_and_read_amendments(self):
        self.load()
        by_key = {f["key"]: f["value"] for f in coverage(56)}
        self.assertEqual((by_key["sheets"], by_key["sheets_read"], by_key["amendments_read"], by_key["amendments_not_read"], by_key["compared_with_amendments"]),
                         (1, 1, 2, 0, 1))
        self.assertEqual(by_key["amendments_by_software"], 2)
        page = self.client.get("/overview/56/").content.decode()
        self.assertIn("Dossiers that have both a comparison and at least one amendment read", page)
        self.assertIn("Of those, amendments read by software and not checked by an editor", page)
        self.assertNotIn("they have not been read here", page)  # the page no longer says two things about the sheets
        self.assertIn("the amendments read from them, and those that could not be read, are counted under “What this page covers”", page)
        Amendment.objects.update(not_read="amendment: for this test")
        by_key = {f["key"]: f["value"] for f in coverage(56)}
        self.assertEqual((by_key["amendments_read"], by_key["amendments_not_read"], by_key["compared_with_amendments"]), (0, 2, 0))

    def test_csv_file_has_one_row_per_amendment_with_origin_reason_and_source(self):
        self.load()
        Amendment.objects.filter(number=2).update(not_read="amendment 2: for this test")
        response = self.client.get("/downloads/amendments.csv")
        rows = list(csv.DictReader(io.StringIO(b"".join(response.streaming_content).decode("utf-8-sig"))))
        self.assertEqual([(r["dossier"], r["document"], r["number"], r["origin"], r["reader_version"]) for r in rows],
                         [("56K7", "56K0007002", "1", "software", PARSER_VERSION), ("56K7", "56K0007002", "2", "software", PARSER_VERSION)])
        first = rows[0]
        self.assertEqual((first["heading_nl"], first["heading_fr"], first["target_nl"], first["proposed_nl"], first["signed_printed"], first["not_read"]),
                         ("de heer Tester", "M. Tester", "Art. 2", "“Art. 2. De Koning bepaalt de datum van\ninwerkingtreding van deze wet.”", "Cor Tester (Open Vld)", ""))  # one printed line per line
        self.assertEqual(first["source_url"], "https://www.dekamer.be/FLWB/PDF/56/0007/56K0007002.pdf")
        self.assertEqual(len(first["source_sha256"]), 64)
        self.assertEqual(rows[1]["not_read"], "amendment 2: for this test")
        self.assertContains(self.client.get("/downloads/"), "amendments.csv")
        self.assertEqual(len(list(csv_lines(BY_NAME["amendments"]))), 3)

    def test_paged_list_gives_the_amendments_of_a_dossier_with_who_read_them(self):
        self.load()
        data = self.client.get("/api/v1/dossiers/56K7/amendments/?page_size=1").json()
        self.assertEqual((data["count"], data["pages"], len(data["results"])), (2, 2, 1))
        entry = data["results"][0]
        self.assertEqual((entry["document_code"], entry["number"], entry["origin"], entry["not_read"], entry["sub_amendment_of"], entry["parser"]),
                         ("56K0007002", 1, "software", "", None, PARSER_VERSION))
        self.assertEqual(entry["source"]["url"], "https://www.dekamer.be/FLWB/PDF/56/0007/56K0007002.pdf")
        self.assertEqual([(p["role"], p["text"]) for p in entry["parts"] if p["language"] == "nl"][:3],
                         [("heading", "Nr. 1 van de heer Tester"), ("target", "Art. 2"), ("instruction", "Dit artikel vervangen als volgt:")])
        self.assertTrue(all(p["anchor"].startswith("p1-") for p in entry["parts"]))
        self.assertEqual(entry["page"], "/d/56K7/amendments/#a-002-1")
        whole = self.client.get("/api/v1/dossiers/56K7/").json()["amendments"]
        self.assertEqual({k: entry[k] for k in whole[0]}, whole[0])  # the same fields as the dossier's own answer
        links = self.client.get("/api/v1/legislatures/56/dossiers/").json()["results"][0]["links"]
        self.assertEqual(links["amendments"], "/api/v1/dossiers/56K7/amendments/")
        self.assertEqual(self.client.get("/api/v1/dossiers/56K7/amendments/?page=9").status_code, 404)
        self.assertEqual(self.client.get("/api/v1/dossiers/56K99/amendments/").status_code, 404)
