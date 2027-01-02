import re
from datetime import date, timedelta

from sources.fiche import parse_fiche
from sources.models import Document, DocumentAuthor

from .fiche_builder import author_row_a, fiche, sub_doc
from .test_bulk import ImportBase, Site, page, run


def sign(document, position, name, party="", key="", role="AUTEUR"):
    return DocumentAuthor.objects.create(document=document, position=position, printed=f"{name} {party} ({role})", name_raw=name,
                                         party_raw=party, role_raw=role, member_key=key)


class MemberPagesTests(ImportBase):
    """Bea (key 07108) is printed on all 60 main documents, one of which is a report, and on 51 amendment documents.
    Cor (key 00972) is printed on one bill, one amendment document (twice), two reports and an advice."""

    def setUp(self):
        super().setUp()
        run(Site({n: page(n, title=f"Wetsvoorstel {n} over spoorwegen") for n in range(1, 61)}), last=60)
        DocumentAuthor.objects.all().delete()
        self.mains = {d.dossier.number: d for d in Document.objects.filter(is_main=True).select_related("dossier")}
        Document.objects.filter(pk=self.mains["9"].pk).update(type_label="VERSLAG - KAMER")  # a report that is a dossier's main document
        for n in range(1, 61):
            main = self.mains[str(n)]
            Document.objects.filter(pk=main.pk).update(filed_on=date(2025, 1, 1) + timedelta(days=n) if n != 7 else None)
            sign(main, n % 2, "Bea, Sample" if n <= 57 else "Bea, Sample-Dubois", "Ecolo-Groen" if n <= 40 else "Anders.", key="07108")
        snapshot = self.mains["1"].snapshot

        def document(dossier_number, number, label, filed=None):
            return Document.objects.create(dossier=self.mains[dossier_number].dossier, code_raw=f"56K{int(dossier_number):04d}{number}", body="K",
                                           number=number, type_label=label, filed_on=filed, snapshot=snapshot)

        for i in range(2, 53):
            sign(document("3", f"{i:03d}", "AMENDEMENT", date(2025, 6, 1) + timedelta(days=i)), 0, "Bea, Sample", "Ecolo-Groen", key="07108")
        sign(self.mains["1"], 0, "Cor, Van Tester", "Open Vld", key="00972")
        sign(self.mains["9"], 5, "Cor, Van Tester", "Open Vld", key="00972")
        sign(self.mains["2"], 1, "Gouvernement/Regering")  # no key: no page
        sign(self.mains["3"], 2, "Dan, Mock N-VA")  # printed without a link
        amendment = document("2", "002", "AMENDEMENT", date(2025, 3, 3))  # in a dossier whose bill Cor is not printed on
        sign(amendment, 0, "Cor, Van Tester", "Open Vld", key="00972")
        sign(amendment, 3, "Cor, Van Tester", "Open Vld", key="00972")  # printed twice on one document
        sign(document("1", "003", "VERSLAG", date(2025, 4, 4)), 0, "Cor, Van Tester", "Open Vld", key="00972", role="OVERNEMER-ONDERTEKENAAR")
        sign(document("1", "004", "ADVIES"), 0, "Cor, Van Tester", "Open Vld", key="00972")

    def get(self, url, **params):
        return self.client.get(url, params)

    def html(self, url, **params):
        return self.get(url, **params).content.decode()

    def test_list_has_only_linked_members_sorted_by_family_name_counting_documents(self):
        html = self.html("/members/")
        self.assertIn('<p role="status">2 members, by family name.', html)
        self.assertIn("2 of 119 author lines are printed without a link", html)
        self.assertLess(html.index("Bea Sample"), html.index("Cor Van Tester"))  # Sample before Van Tester
        self.assertNotIn("Gouvernement", html)
        self.assertNotIn("Dan", html)
        self.assertNotIn("Sample-Dubois", html)  # the name most often printed is the one shown
        bea = html[html.index("Bea Sample"):html.index("Cor Van Tester")]
        self.assertIn("<td>Ecolo-Groen, Anders.</td>", bea)  # every printed party, most often printed first
        self.assertIn('<td class="num">59</td><td class="num">111</td>', bea)  # the report among the 60 main documents is not a bill
        cor = html[html.index("Cor Van Tester"):]
        self.assertIn('<td class="num">1</td><td class="num">5</td>', cor)  # documents, not author lines and not dossiers

    def test_list_filter_matches_every_word_and_is_harmless(self):
        self.assertIn('<p role="status">1 of 2 members match.', self.html("/members/", q="tester cor"))
        self.assertIn("No member in the list matches.", self.html("/members/", q="cor sample"))
        self.assertIn("No member in the list matches.", self.html("/members/", q="Regering"))
        rarer = self.html("/members/", q="dubois")  # found by the rarer spelling, summarised from all the member's lines
        self.assertIn("Bea Sample</a>", rarer)
        self.assertIn('<td class="num">59</td><td class="num">111</td>', rarer)
        for odd in ("a\x00b", "x" * 5000, "<script>", "%", "_"):
            with self.subTest(odd=odd[:8]):
                answer = self.get("/members/", q=odd)
                self.assertEqual(answer.status_code, 200)
                self.assertNotIn("<script>", answer.content.decode())

    def test_member_page_shows_printed_parties_and_documents_by_kind(self):
        html = self.html("/m/00972/")
        self.assertIn("<h1>Cor Van Tester</h1>", html)
        self.assertIn("5 documents in this collection are printed with this member", html)
        self.assertIn("not a full record of their work", html)
        self.assertIn("cvview.cfm?key=00972", html)
        self.assertIn('aria-current="true">Bills and proposals (1)', html)
        self.assertIn('<a href="?kind=amendments#documents">Amendment documents (1)', html)
        self.assertIn('<a href="?kind=reports#documents">Reports (2)', html)
        self.assertIn('<a href="?kind=other#documents">Other documents (1)', html)
        self.assertIn("/d/56K1/", html)
        self.assertNotIn("/d/56K9/", html[html.index('id="documents"'):])  # the main document that is a report is not among the bills
        self.assertNotIn("56K0002002", html)
        amendments = self.html("/m/00972/", kind="amendments")
        self.assertEqual(amendments.count("56K0002002"), 1)  # one row for the document he is printed on twice
        self.assertIn("<td>1 and 4</td>", amendments)
        self.assertIn("can hold several amendments", amendments)
        self.assertNotIn("56K0001003", amendments)
        reports = self.html("/m/00972/", kind="reports")
        self.assertIn("56K0001003", reports)
        self.assertIn("VERSLAG - KAMER", reports)
        self.assertIn("OVERNEMER-ONDERTEKENAAR", reports)
        self.assertIn("rapporteur", reports)
        self.assertIn("<td>6</td>", reports)
        other = self.html("/m/00972/", kind="other")
        self.assertIn("56K0001004", other)
        self.assertIn("not printed", other)  # the advice has no filing date
        bea = self.html("/m/07108/")
        self.assertIn("also printed as Bea Sample-Dubois", bea)
        self.assertRegex(bea, r"Ecolo-Groen <span[^>]*>· on 91 author lines</span>.*Anders\. <span[^>]*>· on 20 author lines</span>")
        self.assertIn("does not say which party the member belongs to", bea)
        self.assertNotIn("<time", bea[bea.index("Party as printed"):bea.index('id="documents"')])  # no dates that read as membership periods

    def test_member_page_pages_keep_the_kind_and_order_newest_first_with_undated_last(self):
        first = self.get("/m/07108/")
        self.assertEqual(len(first.context["entries"]), 50)
        dates = [e["doc"].filed_on for e in first.context["entries"]]
        self.assertEqual(dates, sorted(dates, reverse=True))
        self.assertIn('href="?kind=main&amp;page=2#documents" rel="next"', first.content.decode())
        second = self.get("/m/07108/", page="2")
        self.assertEqual(len(second.context["entries"]), 9)
        self.assertIsNone(second.context["entries"][-1]["doc"].filed_on)  # the undated bill comes last
        amendments = self.html("/m/07108/", kind="amendments")
        self.assertIn('href="?kind=amendments&amp;page=2#documents" rel="next"', amendments)
        self.assertIn('rel="prev"', self.html("/m/07108/", kind="amendments", page="2"))
        for odd in ("0", "999", "x", ""):
            self.assertEqual(self.get("/m/07108/", page=odd).status_code, 200)

    def test_unknown_or_malformed_key_and_kind(self):
        self.assertEqual(self.get("/m/99999/").status_code, 404)
        for bad in ("/m/a-b/", "/m/" + "1" * 21 + "/", "/m/%00/", "/m/é/"):
            self.assertEqual(self.client.get(bad).status_code, 404, bad)
        self.assertEqual(self.get("/m/07108/", kind="nonsense").context["kind"], "main")
        sign(Document.objects.get(code_raw="56K0002002"), 5, "Eva, Proef", "PS", key="O1234")
        self.assertEqual(self.get("/m/O1234/").context["kind"], "amendments")  # the first kind that has any

    def test_stored_key_of_another_form_gets_no_page_and_breaks_nothing(self):
        sign(self.mains["5"], 7, "Odd, Key", "X", key="a-b c")
        bill = self.html("/d/56K5/")
        self.assertIn("Odd, Key (X)", bill)
        self.assertNotIn(">Odd, Key</a>", bill)
        self.assertNotIn("Odd Key", self.html("/members/"))
        self.assertIn("3 of 120 author lines are printed without a link", self.html("/members/"))

    def test_bill_page_and_start_page_link_to_members(self):
        bill = self.html("/d/56K1/")
        self.assertIn('<a href="/m/00972/">Cor, Van Tester</a> (Open Vld)', bill)
        other = self.html("/d/56K2/")
        self.assertIn("Gouvernement/Regering", other)
        self.assertNotIn(">Gouvernement/Regering</a>", other)
        start = self.html("/", q="tester")
        self.assertIn('Members whose name matches: <a href="/m/00972/">Cor Van Tester</a>', start)
        self.assertIn('href="/members/?q=tester"', start)
        self.assertNotIn("Members whose name matches", self.html("/", q="spoorwegen"))
        self.assertNotIn("Members whose name matches", self.html("/"))
        self.assertIn('<a href="/members/">Members</a>', start)
        self.assertIn('<a href="/members/" aria-current="page">Members</a>', self.html("/members/"))

    def test_start_page_names_at_most_five_members(self):
        for i in range(6):
            sign(self.mains[str(10 + i)], 9, f"Zoe{i}, Zesling", "PS", key=f"0800{i}")
        start = self.html("/", q="zesling")
        named = re.search(r'<p class="people">.*?</p>', start, re.S).group(0)
        self.assertEqual(named.count('href="/m/'), 5)
        self.assertIn('href="/members/?q=zesling"', named)
        self.assertIn('<p role="status">6 of 8 members match.', self.html("/members/", q="zesling"))

    def test_few_queries_whatever_the_number_of_members(self):
        with self.assertNumQueries(7):  # two since the person lookup: the rates of the matching of printed names, the persons on no author line
            self.get("/members/")
        with self.assertNumQueries(8):  # two since the person lookup: is a person stored for the key, and where each party text was last read
            self.get("/m/07108/")


class MemberKeyParsingTests(ImportBase):
    def keys(self, href_key):
        raw = fiche(subdocs=[sub_doc("002", "AMENDEMENT", "04/04/2024", "04/04/2024", authors=[author_row_a("Ann, Example", "cd&v", key=href_key)])])
        rec = parse_fiche(raw, base_url="https://www.dekamer.be/flwb/html/55/N/55K9999.html")
        return [a.member_key for d in rec.documents if d.number == "002" for a in d.authors]

    def test_only_a_whole_plain_key_is_taken(self):
        for good in ("06852&lactivity=56", "06852", "O1078"):
            self.assertEqual(self.keys(good), [good.split("&")[0].strip()], good)
        for bad in ("1" * 21, "é12", "", "a-b", "12é3", "06852.5", "06852 7"):  # never cut to a valid beginning
            self.assertEqual(self.keys(bad), [""], bad)
