from django.test import Client, override_settings

from releases.export import export_dossier
from releases.lists import MAX_PAGE_SIZE, PAGE_SIZE
from sources.importer import import_case
from sources.models import Document, DocumentAuthor, Dossier, ReviewItem

from .fiche_builder import fiche
from .test_compare import STAGES, case as compare_case
from .test_import_and_reader import CaseDir, ImportBase
from .test_releases import EXPECT, publish
from .test_votes import case as votes_case


def follow(client, url):
    """Every entry of a list, by following `next` to the end."""
    out, pages = [], 0
    while url:
        data = client.get(url).json()
        out += data["results"]
        url = data["next"]
        pages += 1
    return out, pages


class ListTests(ImportBase):
    def setUp(self):
        super().setUp()
        self.case = compare_case(STAGES + EXPECT)
        import_case(self.case.manifest(), offline=True)
        for number in (12, 7, 100):
            import_case(CaseDir(fiche(code=f"55K{number:04d}", dossier=f"{number:04d}", subdocs=[]), dossier=str(number)).manifest(), offline=True)

    def test_dossiers_of_a_legislature_in_number_order_with_the_fields_of_one_dossier(self):
        data = self.client.get("/api/v1/legislatures/55/dossiers/").json()
        self.assertEqual((data["count"], data["page"], data["pages"], data["page_size"], data["max_page_size"]), (4, 1, 1, PAGE_SIZE, MAX_PAGE_SIZE))
        self.assertEqual((data["next"], data["previous"]), (None, None))
        self.assertEqual([d["code"] for d in data["results"]], ["55K7", "55K12", "55K100", "55K9999"])  # by number, not as text
        entry = data["results"][-1]
        whole = export_dossier(Dossier.objects.get(number="9999"))["dossier"]
        self.assertEqual({k: entry[k] for k in whole}, whole)  # the same fields, the same values, as the dossier's own answer
        self.assertEqual(entry["source"]["sha256"], Dossier.objects.get(number="9999").latest_snapshot.sha256)
        self.assertEqual((entry["latest_release"], entry["links"]["working_copy"], entry["links"]["documents"]),
                         (None, "/api/v1/dossiers/55K9999/", "/api/v1/dossiers/55K9999/documents/"))
        self.assertEqual(self.client.get("/api/v1/legislatures/55/dossiers/")["Access-Control-Allow-Origin"], "*")

    def test_next_is_followed_to_the_end_without_gaps_or_repeats(self):
        entries, pages = follow(self.client, "/api/v1/legislatures/55/dossiers/?page_size=3")
        self.assertEqual(([d["code"] for d in entries], pages), (["55K7", "55K12", "55K100", "55K9999"], 2))
        first = self.client.get("/api/v1/legislatures/55/dossiers/?page_size=3").json()
        self.assertEqual(first["next"], "http://testserver/api/v1/legislatures/55/dossiers/?page=2&page_size=3")
        second = self.client.get(first["next"]).json()
        self.assertEqual((second["previous"], second["next"]), ("http://testserver/api/v1/legislatures/55/dossiers/?page=1&page_size=3", None))

    def test_paging_parameters_are_checked(self):
        base = "/api/v1/legislatures/55/dossiers/"
        for query in ("?page=0", "?page=-1", "?page=x", "?page=1.5", "?page=", "?page_size=0", f"?page_size={MAX_PAGE_SIZE + 1}", "?page_size=100000",
                      "?page_size=all", "?page=1&page=2", "?limit=5", "?page=99999999999999999999", "?page=١"):
            with self.subTest(query=query):
                response = self.client.get(base + query)
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.json())
        self.assertIn(str(MAX_PAGE_SIZE), self.client.get(base + "?page_size=100000").json()["error"])
        self.assertEqual(self.client.get(base + f"?page_size={MAX_PAGE_SIZE}").status_code, 200)
        past = self.client.get(base + "?page=3&page_size=3")
        self.assertEqual(past.status_code, 404)
        self.assertIn("2 page", past.json()["error"])
        self.assertEqual(self.client.get("/api/v1/legislatures/54/dossiers/").status_code, 404)  # nothing stored of that legislature

    def test_documents_of_a_dossier(self):
        data = self.client.get("/api/v1/dossiers/55K9999/documents/").json()
        whole = export_dossier(Dossier.objects.get(number="9999"))["documents"]
        self.assertEqual(data["count"], len(whole))
        self.assertEqual([d["code"] for d in data["results"]], [d["code"] for d in whole])
        first = data["results"][0]
        self.assertEqual({k: first[k] for k in whole[0]}, whole[0])
        listed = Document.objects.get(code_raw=first["code"]).snapshot
        self.assertEqual((first["listed_in"]["sha256"], first["listed_in"]["url"]), (listed.sha256, listed.url))
        entries, pages = follow(self.client, "/api/v1/dossiers/55K9999/documents/?page_size=1")
        self.assertEqual(([d["code"] for d in entries], pages), ([d["code"] for d in whole], len(whole)))

    def test_text_versions_of_a_dossier_say_who_located_them(self):
        data = self.client.get("/api/v1/dossiers/55K9999/text-versions/").json()
        self.assertEqual([(v["key"], v["origin"], v["same_as"]) for v in data["results"]],
                         [("bill", "editor", None), ("committee", "editor", None), ("plenary", "editor", "committee")])
        whole = export_dossier(Dossier.objects.get(number="9999"))["text_stages"]
        self.assertEqual({k: data["results"][0][k] for k in whole[0]}, whole[0])
        self.assertEqual(data["results"][0]["source"]["url"], "https://www.dekamer.be/FLWB/PDF/55/9999/55K9999001.pdf")
        self.assertEqual(self.client.get("/api/v1/dossiers/55K7/text-versions/").json()["results"], [])

    def test_members_as_printed_on_author_lines(self):
        printed = DocumentAuthor.objects.exclude(member_key="").values_list("member_key", flat=True).distinct().count()
        data = self.client.get("/api/v1/legislatures/55/members/").json()
        self.assertEqual(data["count"], printed)
        self.assertGreater(printed, 0)
        entry = data["results"][0]
        self.assertEqual(set(entry), {"key", "name", "other_names", "parties_printed", "page", "chamber_profile"})
        self.assertTrue(entry["page"].startswith("/m/"))
        self.assertEqual([m["key"] for m in data["results"]], sorted(m["key"] for m in data["results"]))  # by the Chamber's key
        self.assertEqual(self.client.get("/api/v1/legislatures/54/members/").status_code, 404)

    def test_lists_are_read_only_and_unknown_dossiers_are_not_found(self):
        c = Client()
        for url in ("/api/v1/legislatures/55/dossiers/", "/api/v1/dossiers/55K9999/documents/", "/api/v1/dossiers/55K9999/text-versions/",
                    "/api/v1/dossiers/55K9999/roll-calls/", "/api/v1/legislatures/55/members/"):
            self.assertEqual(c.get(url).status_code, 200, url)
            self.assertEqual(c.post(url).status_code, 405, url)
        for url in ("/api/v1/dossiers/55K1/documents/", "/api/v1/dossiers/55K1/text-versions/", "/api/v1/dossiers/55K1/roll-calls/"):
            self.assertEqual(c.get(url).status_code, 404, url)

    def test_what_is_not_stored_is_refused_in_json_like_every_other_refusal(self):
        for url in ("/api/v1/dossiers/55K1/documents/", "/api/v1/dossiers/55K1/text-versions/", "/api/v1/dossiers/55K1/roll-calls/",
                    "/api/v1/legislatures/54/dossiers/", "/api/v1/legislatures/54/members/", "/api/v1/legislatures/55/dossiers/?page=9"):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual((response.status_code, response["Content-Type"]), (404, "application/json"))
                self.assertTrue(response.json()["error"])
                self.assertEqual(response["Access-Control-Allow-Origin"], "*")
        self.assertIn("not been imported", self.client.get("/api/v1/dossiers/55K1/documents/").json()["error"])
        self.assertIn("54", self.client.get("/api/v1/legislatures/54/members/").json()["error"])

    def test_documents_that_share_body_and_number_have_a_fixed_order(self):
        """A dossier page can list several Senate documents under one number; the order must not depend on the database."""
        dossier = Dossier.objects.get(number="9999")
        first = dossier.documents.order_by("id").first()
        for code in ("55S0900003", "55S0900001", "55S0900002"):  # stored in another order than the list gives them
            Document.objects.create(dossier=dossier, code_raw=code, body="S", number="001", snapshot=first.snapshot)
        data = self.client.get("/api/v1/dossiers/55K9999/documents/").json()
        self.assertEqual(data["order"], "body (K before S), then document number, then document code, ascending")
        codes = [d["code"] for d in data["results"]]
        self.assertEqual([c for c in codes if c.startswith("55S09")], ["55S0900001", "55S0900002", "55S0900003"])
        entries, _ = follow(self.client, "/api/v1/dossiers/55K9999/documents/?page_size=1")
        self.assertEqual([d["code"] for d in entries], codes)
        self.assertEqual(len(set(codes)), len(codes))

    @override_settings(DISCUSSION_SHOWN=True)  # the two lists of the discussion are in the index only when it is shown
    def test_index_lists_the_new_endpoints_and_the_old_ones_answer_as_before(self):
        endpoints = self.client.get("/api/v1/").json()["endpoints"]
        for name, address in (("dossiers", "/api/v1/dossiers/"), ("dossier working copy", "/api/v1/dossiers/<code>/"),
                              ("releases", "/api/v1/releases/"), ("release", "/api/v1/releases/<number>/")):
            self.assertEqual(endpoints[name], address)  # as before
        self.assertEqual(endpoints["dossiers of a legislature, paged"], "/api/v1/legislatures/<number>/dossiers/")
        self.assertEqual(endpoints["amendments of a dossier as read from its amendment sheets, paged"], "/api/v1/dossiers/<code>/amendments/")
        self.assertEqual(endpoints["votes of a legislature read from the plenary reports, paged"], "/api/v1/legislatures/<number>/votes/")
        self.assertEqual(endpoints["passages printed under an article heading in a dossier's documents, paged"], "/api/v1/dossiers/<code>/passages/")
        self.assertEqual(endpoints["sentences of a dossier's committee reports that print a vote, paged"], "/api/v1/dossiers/<code>/committee-votes/")
        self.assertEqual(len(endpoints), 15)
        ReviewItem.objects.filter(status="open").update(status="dismissed", note="generated test document")
        publish(self.case)
        self.assertEqual(self.client.get("/api/v1/legislatures/55/dossiers/").json()["results"][-1]["latest_release"], 1)
        old = self.client.get("/api/v1/dossiers/").json()
        self.assertEqual(set(old), {"dossiers"})
        self.assertEqual(set(old["dossiers"][0]), {"code", "title", "working_copy", "latest_release"})


class RollCallListTests(ImportBase):
    def test_roll_calls_of_a_dossier_with_every_ballot(self):
        import_case(votes_case().manifest(), offline=True)
        data = self.client.get("/api/v1/dossiers/55K9999/roll-calls/").json()
        self.assertEqual(data["count"], 2)  # vote 3 of that sitting belongs to another dossier
        first, second = data["results"]
        self.assertEqual((first["sitting"], first["held_on"], first["number"], first["yes"], first["no"], first["abstain"], first["totals_agree"]),
                         (77, "2024-05-02", 1, 3, 2, 1, True))
        self.assertEqual(first["names"]["no"], ["Janssens Eva", "Tester Cor"])
        self.assertEqual(sum(len(v) for v in first["names"].values()), 6)
        self.assertEqual(first["source"]["url"], "https://www.dekamer.be/doc/PCRI/html/55/ip077x.html")
        self.assertEqual(len(first["source"]["sha256"]), 64)
        self.assertEqual([(d["kind"], d["editor_link"]["amendment"]) for d in first["decisions"]],
                         [("roll-call", {"document": "003", "number": 1}), ("carried-over", None)])
        self.assertEqual((second["number"], second["decisions"][0]["editor_link"]["whole_text"]), (2, True))
        whole = export_dossier(Dossier.objects.get())["sittings"][0]["roll_calls"][0]
        self.assertEqual({k: first[k] for k in whole}, whole)
        entries, pages = follow(self.client, "/api/v1/dossiers/55K9999/roll-calls/?page_size=1")
        self.assertEqual(([e["number"] for e in entries], pages), ([1, 2], 2))
