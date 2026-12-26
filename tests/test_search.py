"""The search page: what both ways of searching share, and what each does alone.

The shared tests run on SQLite (local) and on PostgreSQL (CI). The tests of the full-text index need PostgreSQL and
are skipped on SQLite with that reason; the tests of the simple local search are skipped on PostgreSQL.
"""
from io import StringIO
from unittest import mock, skipUnless

from django.core.management import CommandError, call_command
from django.db import connection
from django.test import SimpleTestCase, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from legislation.models import BlockSearch, DocumentText, TextStage
from legislation.searchindex import INDEX_VERSION, NoIndex, backend, build, index_text, not_indexed
from reader import search
from reader.search import Query, QueryError, Term, mark, parse, pieces, shorten

from . import search_builder as make
from .test_bulktexts import BulkTextBase, Site, page

POSTGRES = connection.vendor == "postgresql"
needs_postgres = skipUnless(POSTGRES, "needs PostgreSQL full-text search (tsvector, GIN); runs in CI, where the tests use PostgreSQL 16")
needs_sqlite = skipUnless(not POSTGRES, "the simple local search is the SQLite back end; on PostgreSQL the full-text index is used")
TEXT = {"in": "text"}


class ParseTests(SimpleTestCase):
    def test_words_phrases_minus_and_or(self):
        self.assertEqual(parse("pensioen  zelfstandigen"), Query(((Term(("pensioen",)), Term(("zelfstandigen",))),)))
        self.assertEqual(parse('"koninklijk besluit" -ontwerp'), Query(((Term(("koninklijk", "besluit")), Term(("ontwerp",), negated=True)),)))
        self.assertEqual(parse('pension OR pensioen -"tweede pijler"'),
                         Query(((Term(("pension",)),), (Term(("pensioen",)), Term(("tweede", "pijler"), negated=True)))))
        self.assertEqual(str(parse('  -"tweede  pijler"   Pensioen, ')), '-"tweede pijler" Pensioen')
        self.assertEqual(parse("flexi-job").alternatives[0][0].words, ("flexi-job",))
        self.assertEqual(parse("or goud").alternatives, ((Term(("or",)), Term(("goud",))),), "only OR in capitals is the operator: 'or' is a French word")
        self.assertEqual(parse('"een woord" x').wanted, ["een", "woord", "x"])
        self.assertEqual(parse("artikel 5").wanted, ["artikel", "5"])
        self.assertEqual(parse("x_ab").wanted, ["x_ab"], "two letters together are enough")

    def test_empty_is_no_query(self):
        for raw in ("", "   ", "\t\n"):
            self.assertIsNone(parse(raw))

    def test_queries_that_are_not_searched_say_why(self):
        for raw, words in (("a", "too short"), ("5 -pensioen", "too short"), ("a_b", "too short"), ("a&b", "too short"), ("a|b", "too short"),
                           ("a:b:c", "too short"), ("l'a", "too short"), ('"a b" -pensioen', "too short"), ("-pensioen", "excluded words only"), ('-"tweede pijler"', "excluded words only"),
                           ("pensioen OR -loon", "excluded words only"), ("pensioen OR", "nothing on one side"), ("OR", "nothing on one side"),
                           ("OR pensioen", "nothing on one side"), ('"" ---', "no letters or digits"), ("?!", "no letters or digits"),
                           ("x" * 101, "101 characters long"), (" ".join(f"w{i}" for i in range(13)), "more than 12")):
            with self.subTest(raw=raw[:30]):
                with self.assertRaises(QueryError) as caught:
                    parse(raw)
                self.assertIn(words, str(caught.exception))

    def test_marking_and_shortening(self):
        self.assertEqual(mark("De Pensioenen en het pensioen.", ["pensioen"]), [("De ", False), ("Pensioen", True), ("en en het ", False), ("pensioen", True), (".", False)])
        self.assertEqual(pieces(f"a {search.START}b{search.STOP} c"), [("a ", False), ("b", True), (" c", False)])
        self.assertEqual(pieces("nothing marked"), [("nothing marked", False)])
        long = [("x" * 1000, False), ("woord", True), ("y" * 1000, False)]
        cut = shorten(long, 100)
        self.assertEqual((cut[0], cut[-1]), (("… ", False), (" …", False)))
        self.assertIn(("woord", True), cut)
        self.assertEqual(sum(len(t) for t, _ in cut[1:-1]), 100)
        self.assertEqual(shorten([("kort", False)], 100), [("kort", False)])
        self.assertEqual(shorten([("z" * 300, False)], 100), [("z" * 100, False), (" …", False)])


class Shared(TestCase):
    """Three dossiers: 56K7 a pending members' bill with text, 56K8 an adopted government bill with text, 56K9 a
    resolution without stored text."""

    @classmethod
    def setUpTestData(cls):
        cls.k7 = make.dossier(7, "Wetsvoorstel over de pensioenen van zelfstandigen")
        make.text(cls.k7, "001", [
            ("nl", "De pensioenen van zelfstandigen worden verhoogd."),
            ("fr", "Les pensions des indépendants sont augmentées."),
            ("und", "Art. 3"),
            ("nl", "kop pensioenen", "running"),
            ("nl", "Bij koninklijk besluit bepaalt de Koning de datum <b>pensioenen</b> & meer."),
        ])
        cls.k8 = make.dossier(8, "Wetsontwerp betreffende het dierenwelzijn", kind="WETSONTWERP - KAMER", status=("AANGENOMEN KAMER", "AANGENOMEN SENAAT"))
        make.text(cls.k8, "001", [("nl", "Het dierenwelzijn en de pensioenen worden samen behandeld."), ("fr", "Le bien-être des animaux.")])
        make.document(cls.k8, "004", "AANGENOMEN TEKST")
        make.text(cls.k8, "004", [("nl", "Het dierenwelzijn wordt beschermd.")])
        TextStage.objects.create(dossier=cls.k8, key="d004", order=0, label="Adopted", document=cls.k8.documents.get(number="004"),
                                 from_anchor="p1-1", to_anchor="p1-1", origin="detected", finder_version="t")
        cls.k9 = make.dossier(9, "Voorstel van resolutie over de pensioenen", kind="VOORSTEL VAN RESOLUTIE - KAMER", status=())

    def get(self, q="", **params):
        return self.client.get(reverse("search"), ({"q": q} if q else {}) | params)

    def found(self, q, **params):
        response = self.get(q, **params)
        self.assertEqual(response.status_code, 200, response.content.decode()[:500])
        return [(p["kind"], p["dossier"].code, p["document"].number if p["kind"] == "text" else "", p["block"].anchor if p["kind"] == "text" else "")
                for p in response.context["results"]["passages"]]


class SharedSearchTests(Shared):
    def test_form_and_statement_without_a_query(self):
        response = self.get()
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["results"])
        html = response.content.decode()
        self.assertIn("each of the 3 stored dossiers, and the text stored for 2 of them (3 documents)", html)
        self.assertIn("The text of the other 1 dossier, of which only the title is searched", html)
        self.assertIn("documents other than main documents and adopted texts (amendments, reports, opinions of the Council of State published as a document of their own)", html)
        self.assertIn('<a href="/search/" aria-current="page">Search</a>', html)

    def test_statement_does_not_deny_the_other_documents_it_counts(self):
        make.document(self.k7, "003", "ADVIES RAAD VAN STATE")  # neither a version of the text, nor a sheet, nor a committee report
        make.text(self.k7, "003", [("nl", "De commissie heeft het verslagwoord besproken.")])
        html = self.get().content.decode()
        self.assertIn("and 1 other document of dossiers an editor prepared", html)
        self.assertIn("documents other than main documents and adopted texts (amendments, reports, opinions of the Council of State published as a document of their own), "
                      "except the 1 named above", html)
        self.assertEqual(self.found("verslagwoord"), [("text", "56K7", "003", "p1-1")], "and that document is searched")

    def test_amendment_sheet_with_stored_text_is_searched_labelled_and_counted(self):
        make.document(self.k8, "002", "AMENDEMENT")
        make.text(self.k8, "002", [("nl", "Omdat het sheetwoord beter is voor de wet."), ("fr", "Parce que c'est mieux.")])
        make.document(self.k8, "005", "AMENDEMENTEN")  # listed, its text not stored
        make.document(self.k7, "003", "ADVIES RAAD VAN STATE")
        make.text(self.k7, "003", [("nl", "De commissie heeft het verslagwoord besproken.")])
        response = self.get("sheetwoord")
        html = response.content.decode()
        self.assertEqual(self.found("sheetwoord"), [("text", "56K8", "002", "p1-1")])
        (p,) = response.context["results"]["passages"]
        self.assertTrue(p["sheet"])
        self.assertIn('document 002 <span lang="nl">AMENDEMENT</span>', html)  # the type as printed
        self.assertIn("amendment sheet: proposed wording and its justification, not the text of the bill", html)
        self.assertIn('href="/d/56K8/amendments/"', html)
        self.assertIn("(5 documents)", html)
        self.assertIn("1 of the 2 amendment sheets the dossier pages list", html)
        self.assertIn("and 1 other document of dossiers an editor prepared", html, "a sheet is not counted among the other documents")
        self.assertIn("documents other than main documents and adopted texts (the other 1 amendment sheet, reports, opinions of the Council of State published as a document of their own), "
                      "except the 1 named above", html)
        self.assertNotIn("(amendments, reports", html, "the statement no longer says that amendments are not searched")
        figures = response.context["coverage"]
        self.assertEqual((figures["texts"], figures["sheet_texts"], figures["sheets_listed"], figures["sheets_without_text"], figures["other_texts"]), (5, 1, 2, 1, 1))
        make.text(self.k8, "005", [("nl", "Nog een sheet.")])
        self.assertIn("documents other than main documents and adopted texts (reports, opinions of the Council of State published as a document of their own), except", self.get().content.decode())

    def test_passage_of_a_main_document_is_not_labelled_an_amendment_sheet(self):
        response = self.get("zelfstandigen", **TEXT)
        self.assertFalse(response.context["results"]["passages"][0]["sheet"])
        self.assertNotIn("amendment sheet:", response.content.decode())

    def test_passage_shows_the_paragraph_marked_with_its_place_and_links_to_its_anchor(self):
        response = self.get("zelfstandigen", **TEXT)
        (p,) = response.context["results"]["passages"]
        self.assertEqual((p["dossier"].code, p["document"].number, p["block"].anchor, p["language"], p["href"]), ("56K7", "001", "p1-1", "nl", "/d/56K7/doc/001/#p1-1"))
        self.assertIn(("zelfstandigen", True), p["parts"])
        html = response.content.decode()
        self.assertIn("<mark>zelfstandigen</mark>", html)
        self.assertIn('href="/d/56K7/doc/001/#p1-1"', html)
        self.assertIn("· Dutch</span>", html)
        self.assertIn("document 001", html)
        self.assertIn("each of the 3 stored dossiers", html, "the statement stands on a result page too")

    def test_titles_come_first_and_a_dossier_without_text_is_found_by_its_title(self):
        found = self.found("pensioenen")
        self.assertEqual(sorted(found[:2]), [("title", "56K7", "", ""), ("title", "56K9", "", "")])
        self.assertEqual(sorted(found[2:]), [("text", "56K7", "001", "p1-1"), ("text", "56K7", "001", "p1-5"), ("text", "56K8", "001", "p1-1")])

    def test_only_the_first_titles_are_listed_before_the_paragraphs_and_the_page_links_to_all_of_them(self):
        with mock.patch("reader.search.TITLES_FIRST", 1):
            response = self.get("pensioenen", lang="nl")
        results = response.context["results"]
        self.assertEqual([p["kind"] for p in results["passages"]], ["title", "text", "text", "text"])
        self.assertEqual((results["matched"], results["listed"], results["more"], results["titles"]), (5, 4, False, {"matched": 2, "more": False, "listed": 1}))
        self.assertContains(response, "5 passages match pensioenen.")
        self.assertContains(response, 'Of the 2 titles that match, the first 1 is listed here: <a href="?q=pensioenen&amp;lang=nl&amp;in=title">all titles that match</a>.')
        with mock.patch("reader.search.TITLES_FIRST", 1):
            self.assertEqual(len(self.found("pensioenen", **{"in": "title"})), 2, "titles only lists every title")
            self.assertNotContains(self.get("pensioenen", **{"in": "title"}), "all titles that match")
        self.assertNotContains(self.get("pensioenen"), "all titles that match", msg_prefix="nothing is said when every title is listed")

    def test_titles_beyond_the_cap_do_not_take_the_place_of_paragraphs(self):
        with mock.patch("reader.search.TITLES_FIRST", 1), mock.patch("reader.search.RESULTS_MAX", 1):
            response = self.get("pensioenen")
        results = response.context["results"]
        self.assertEqual((results["listed"], results["more"], results["titles"]), (1, True, {"matched": 1, "more": True, "listed": 1}))
        self.assertContains(response, "More than 1 passages match pensioenen; 1 is listed")
        self.assertContains(response, "Of the more than 1 titles that match, the first 1 is listed here")
        with mock.patch("reader.search.TITLES_FIRST", 1), mock.patch("reader.search.RESULTS_MAX", 3):
            kinds = [p["kind"] for p in self.get("pensioenen").context["results"]["passages"]]
        self.assertEqual(kinds, ["title", "text", "text"], "one title, and the paragraphs have the other places")

    def test_page_headers_and_footers_are_not_searched(self):
        self.assertEqual(self.found("kop"), [])

    def test_all_words_excluded_word_and_either_word(self):
        self.assertEqual(self.found("pensioenen dierenwelzijn", **TEXT), [("text", "56K8", "001", "p1-1")])
        self.assertEqual(sorted(self.found("pensioenen -dierenwelzijn -koninklijk", **TEXT)), [("text", "56K7", "001", "p1-1")])
        self.assertEqual(sorted(self.found("beschermd OR augmentées")), [("text", "56K7", "001", "p1-2"), ("text", "56K8", "004", "p1-1")])
        self.assertEqual(self.found('"koninklijk besluit"', **TEXT), [("text", "56K7", "001", "p1-5")])

    def test_language_filter_leaves_titles_out_when_it_is_not_dutch(self):
        self.assertEqual(self.found("pensions", lang="fr"), [("text", "56K7", "001", "p1-2")])
        self.assertEqual(self.found("pensioenen", lang="fr"), [])
        self.assertContains(self.get("pensions", lang="fr"), "Titles are Dutch and are left out with this language.")
        self.assertEqual(self.found("Art", lang="und"), [("text", "56K7", "001", "p1-3")])
        self.assertEqual(len(self.found("pensioenen", lang="nl")), 5)

    def test_titles_only_with_another_language_is_refused_because_nothing_would_be_searched(self):
        for language in ("fr", "de", "und"):
            with self.subTest(language=language), mock.patch("reader.search.find") as find:
                response = self.get("pensioenen", lang=language, **{"in": "title"})
                self.assertEqual(response.status_code, 400)
                self.assertContains(response, "Titles are stored in Dutch only", status_code=400)
                self.assertNotContains(response, "No title or stored paragraph holds", status_code=400)
                find.assert_not_called()
        self.assertEqual(self.get(lang="fr", **{"in": "title"}).status_code, 200, "the form alone is shown")
        self.assertEqual(len(self.found("pensioenen", lang="nl", **{"in": "title"})), 2)

    def test_type_status_and_place_filters(self):
        self.assertEqual(sorted(self.found("pensioenen", type="WETSONTWERP - KAMER")), [("text", "56K8", "001", "p1-1")])
        self.assertEqual(self.found("pensioenen", status="AANGENOMEN KAMER|AANGENOMEN SENAAT"), [("text", "56K8", "001", "p1-1")])
        self.assertEqual(self.found("pensioenen", status="-"), [("title", "56K9", "", "")])
        self.assertEqual(sorted(self.found("pensioenen", **{"in": "title"})), [("title", "56K7", "", ""), ("title", "56K9", "", "")])
        self.assertEqual(len(self.found("pensioenen", **TEXT)), 3)
        response = self.get("pensioenen", status="-")
        self.assertContains(response, "Only: no status printed on the dossier page.")
        self.assertContains(response, '<option value="WETSONTWERP - KAMER">WETSONTWERP - KAMER (government bill)</option>', html=True)

    def test_values_the_page_does_not_know_are_refused(self):
        for params in ({"lang": "xx"}, {"type": "NIET GEDRUKT"}, {"status": "AANGENOMEN KAMER"}, {"in": "votes"}, {"sort": "new"}):
            with self.subTest(params=params):
                response = self.get("pensioenen", **params)
                self.assertEqual(response.status_code, 400)
                self.assertIsNone(response.context["results"])
        self.assertEqual(self.client.get("/search/?q=een&q=twee").status_code, 400)
        self.assertEqual(self.client.get("/search/?q=pen%00sioen").status_code, 400)

    def test_queries_that_are_not_searched_are_refused_with_the_reason(self):
        for q, words in (("a", "too short"), ("-pensioenen", "excluded words only"), ("x" * 101, "longer than 100 characters"), ("x" * 5000, "longer than 100 characters")):
            with self.subTest(q=q[:20]), mock.patch("reader.search.find") as find:
                response = self.get(q)
                self.assertEqual(response.status_code, 400)
                self.assertContains(response, words, status_code=400)
                find.assert_not_called()
        self.assertContains(self.get("x" * 5000), 'name="q" value=""', status_code=400, msg_prefix="an oversized query is not put back in the form")

    def test_everything_typed_and_everything_stored_is_escaped(self):
        response = self.get('<script>alert(1)</script> "pensioenen')
        html = response.content.decode()
        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
        html = self.get("datum").content.decode()
        self.assertIn("&lt;b&gt;", html)
        self.assertIn("&amp; meer", html)
        self.assertNotIn("<b>", html)
        self.assertNotIn(search.START, html)

    def test_version_found_by_software_is_said_on_the_result(self):
        tag = "found by software, not checked by an editor"
        self.assertContains(self.get("beschermd"), tag)
        self.assertNotContains(self.get("zelfstandigen", **TEXT), tag)
        (p,) = self.get("beschermd").context["results"]["passages"]
        self.assertTrue(p["by_software"])

    def test_no_result_says_what_that_means(self):
        response = self.get("onvindbaarwoord")
        self.assertEqual(response.context["results"]["passages"], [])
        self.assertContains(response, "No title or stored paragraph holds onvindbaarwoord")
        self.assertContains(response, "That is no finding about the Chamber")

    def test_results_are_paged_and_the_address_keeps_query_and_filters(self):
        many = make.dossier(20, "Wetsvoorstel met veel alinea's")
        make.text(many, "001", [("nl", f"Alinea {i} over het zeldzaamwoord.") for i in range(1, 26)])
        response = self.get("zeldzaamwoord", lang="nl")
        results = response.context["results"]
        self.assertEqual((len(results["passages"]), results["matched"], results["listed"], results["more"], results["page"].paginator.num_pages), (20, 25, 25, False, 2))
        self.assertContains(response, 'href="?q=zeldzaamwoord&amp;lang=nl&amp;page=2" rel="next"')
        second = self.get("zeldzaamwoord", lang="nl", page="2")
        self.assertEqual(len(second.context["results"]["passages"]), 5)
        self.assertContains(second, '<ol class="plain passages" start="21">')
        self.assertEqual(len(self.get("zeldzaamwoord", page="99").context["results"]["passages"]), 5, "an out-of-range page gives the last one")

    def test_more_matches_than_the_cap_is_said(self):
        with mock.patch("reader.search.RESULTS_MAX", 3):
            response = self.get("pensioenen")
        results = response.context["results"]
        self.assertEqual((results["listed"], results["more"], len(results["passages"])), (3, True, 3))
        self.assertContains(response, "More than 3 passages match pensioenen; 3 are listed")

    def test_long_paragraph_is_shortened_around_the_word(self):
        make.text(make.dossier(21, "Lang"), "001", [("nl", "begin " + "vulling " * 300 + "naaldwoord " + "vulling " * 300 + "einde")])
        (p,) = self.get("naaldwoord").context["results"]["passages"]
        shown = "".join(text for text, _ in p["parts"])
        self.assertIn("naaldwoord", shown)
        self.assertLessEqual(len(shown), search.PASSAGE_MAX + 4)
        self.assertTrue(shown.startswith("… ") and shown.endswith(" …"))

    def test_start_page_and_header_lead_to_the_search(self):
        html = self.client.get("/").content.decode()
        self.assertIn('action="/search/"', html)
        self.assertIn('action="/"', html, "the list keeps its own filter")
        self.assertIn('<a href="/search/">Search</a>', html)
        self.assertEqual(self.client.get("/", {"q": "dierenwelzijn"}).context["found"], 1)

    def test_one_function_chooses_the_back_end(self):
        self.assertEqual(backend(), "postgres" if POSTGRES else "simple")
        with mock.patch("reader.search.backend", return_value="simple"):
            response = self.get("zelfstandigen")
        self.assertContains(response, "Simple local search")
        self.assertEqual(len(response.context["results"]["passages"]), 2)


@needs_sqlite
class SimpleSearchTests(Shared):
    def test_page_says_it_is_the_simple_local_search_and_states_its_limits(self):
        response = self.get("pensioenen")
        self.assertContains(response, '<p class="gap" id="simple-search">')
        self.assertContains(response, "no word forms")
        self.assertContains(response, "not ranked")
        self.assertNotContains(response, 'id="index-state"')

    def test_letters_match_anywhere_and_case_is_ignored(self):
        self.assertEqual(len(self.found("PENSIOEN", **TEXT)), 3)
        self.assertEqual(self.found("indépendants"), [("text", "56K7", "001", "p1-2")])

    def test_a_phrase_is_all_of_its_words_in_the_paragraph(self):
        self.assertEqual(self.found('"besluit koninklijk"', **TEXT), [("text", "56K7", "001", "p1-5")])

    def test_paragraphs_are_listed_by_dossier_newest_first(self):
        self.assertEqual(self.found("pensioenen", **TEXT), [("text", "56K8", "001", "p1-1"), ("text", "56K7", "001", "p1-1"), ("text", "56K7", "001", "p1-5")])
        self.assertEqual(self.found("pensioenen", **{"in": "title"}), [("title", "56K9", "", ""), ("title", "56K7", "", "")])

    def test_there_is_no_index_to_build(self):
        out = StringIO()
        call_command("build_search_index", stdout=out)
        self.assertIn("no index to build. Nothing was changed.", out.getvalue())
        self.assertEqual((BlockSearch.objects.count(), not_indexed().count()), (0, 3))
        with self.assertRaises(NoIndex):
            build()


@needs_postgres
class FullTextSearchTests(Shared):
    def test_word_forms_follow_the_language_of_the_paragraph(self):
        self.assertEqual(len(self.found("pensioen", **TEXT)), 3)
        self.assertIn("<mark>pensioenen</mark>", self.get("pensioen", **TEXT).content.decode())
        self.assertEqual(self.found("pension", lang="fr"), [("text", "56K7", "001", "p1-2")])
        self.assertEqual(self.found("indépendant"), [("text", "56K7", "001", "p1-2")])
        self.assertEqual(sorted(self.found("pensioen", **{"in": "title"})), [("title", "56K7", "", ""), ("title", "56K9", "", "")])
        self.assertIn("<mark>pensioenen</mark>", self.get("pensioen", **{"in": "title"}).content.decode())

    def test_paragraph_without_a_determined_language_is_matched_by_the_exact_word(self):
        d = make.dossier(30, "Tabel")
        make.text(d, "001", [("und", "Tabel der uitkeringen en vergoedingen")])
        self.assertEqual(self.found("uitkering", **TEXT), [])
        self.assertEqual(self.found("uitkeringen", **TEXT), [("text", "56K30", "001", "p1-1")])
        response = self.get("der", **TEXT)
        self.assertEqual([p["dossier"].code for p in response.context["results"]["passages"]], ["56K30"], "no stop words in the simple configuration")
        self.assertContains(response, "Not searched for this query: Dutch paragraphs and German paragraphs. der is too common to be looked for there.")
        self.assertEqual(list(BlockSearch.objects.filter(block__doc_text__document__dossier=d).values_list("config", flat=True)), ["simple"])

    def test_each_language_has_its_configuration(self):
        d = make.dossier(31, "Drie talen")
        make.text(d, "001", [("nl", "De huizen."), ("fr", "Les maisons."), ("de", "Die Häuser sind gebaut.")])
        configs = dict(BlockSearch.objects.filter(block__doc_text__document__dossier=d).values_list("block__language", "config"))
        self.assertEqual(configs, {"nl": "dutch", "fr": "french", "de": "german"})
        self.assertEqual(self.found("haus", lang="de"), [("text", "56K31", "001", "p1-3")])

    def test_word_split_at_a_line_end_is_found_and_shown_joined(self):
        d = make.dossier(32, "Afbreking")
        make.text(d, "001", [("nl", "Het wetsvoor-\nstel wordt in de commis-\nsie besproken\nen daarna aangenomen.")])
        response = self.get("wetsvoorstel commissie", **TEXT)
        (p,) = response.context["results"]["passages"]
        self.assertEqual("".join(text for text, _ in p["parts"]), "Het wetsvoorstel wordt in de commissie besproken en daarna aangenomen.")
        self.assertIn(("wetsvoorstel", True), p["parts"])
        self.assertEqual(self.found('"besproken en daarna"', **TEXT), [("text", "56K32", "001", "p1-1")], "a phrase across a line break")

    def test_a_phrase_is_adjacent_words(self):
        d = make.dossier(33, "Zin")
        make.text(d, "001", [("nl", "Het besluit van het koninklijk huis.")])
        self.assertEqual(self.found('"koninklijk besluit"', **TEXT), [("text", "56K7", "001", "p1-5")])
        self.assertEqual(len(self.found("koninklijk besluit", **TEXT)), 2)

    def test_best_match_comes_first(self):
        d = make.dossier(34, "Rang")
        make.text(d, "001", [("nl", "Een lange alinea over veel andere dingen waarin het woord vogelgriep een enkele keer valt tussen de rest."),
                             ("nl", "Vogelgriep, vogelgriep en nog eens vogelgriep.")])
        self.assertEqual(self.found("vogelgriep"), [("text", "56K34", "001", "p1-2"), ("text", "56K34", "001", "p1-1")])

    def refused(self, q, *words, **params):
        with mock.patch("reader.search.find") as find:
            response = self.get(q, **params)
        self.assertEqual(response.status_code, 400, q)
        find.assert_not_called()
        for word in words:
            self.assertContains(response, word, status_code=400)
        return response

    def test_common_word_among_others_is_left_out_and_the_page_says_where(self):
        response = self.get("de pensioenen van zelfstandigen", **TEXT)
        self.assertEqual([p["block"].anchor for p in response.context["results"]["passages"]], ["p1-1"])
        self.assertContains(response, "Too common to be looked for, and left out of the search there: de (Dutch paragraphs, French paragraphs); van (Dutch paragraphs).")

    def test_query_of_common_words_only_is_refused_where_none_of_them_is_searched(self):
        self.refused("de het", "too common to be looked for in Dutch paragraphs", lang="nl", **TEXT)
        self.refused("de", "too common to be looked for in titles", **{"in": "title"})
        self.refused("het", "too common", lang="nl")

    def test_common_words_with_an_excluded_term_do_not_turn_into_everything_without_that_term(self):
        self.refused("de -dierenwelzijn", "too common to be looked for in titles", **{"in": "title"})
        self.refused('"van de" -zzzzqqqq', "too common to be looked for in Dutch paragraphs", lang="nl", **TEXT)
        # where another place is searched, the common words find nothing in the places that drop them
        d = make.dossier(40, "Lijst")
        make.text(d, "001", [("und", "Tabel de pensioenen"), ("und", "Tabel de dieren"), ("nl", "De dieren van de buren.")])
        response = self.get("de -pensioenen", **TEXT)
        self.assertEqual([(p["dossier"].code, p["block"].anchor) for p in response.context["results"]["passages"]], [("56K40", "p1-2")])
        self.assertContains(response, "Not searched for this query: Dutch paragraphs and French paragraphs. de is too common to be looked for there.")

    def test_no_result_for_a_common_word_is_not_said_to_be_an_absence(self):
        response = self.get("het", **TEXT)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["results"]["passages"], [])
        self.assertNotContains(response, "No title or stored paragraph holds")
        self.assertContains(response, "Nothing was found for het where it was looked for")
        self.assertContains(response, "Not searched for this query: Dutch paragraphs.")

    def test_excluded_common_word_is_refused_where_it_cannot_be_told_and_applied_where_it_can(self):
        self.refused("pensioenen -het", "-het cannot be applied", "too common to be looked for in Dutch paragraphs", lang="nl", **TEXT)
        self.refused("pensioenen -de", "titles, Dutch paragraphs and French paragraphs")
        self.refused('pensioenen -"van de"', "cannot be applied", lang="nl")
        self.refused('pensioenen -"van de wet"', "van and de are too common to be looked for in titles and Dutch paragraphs", lang="nl")
        d = make.dossier(41, "Lijst")
        make.text(d, "001", [("und", "Tabel het overzicht pensioenen"), ("und", "Tabel overzicht pensioenen")])
        self.assertEqual(self.found("pensioenen -het", lang="und"), [("text", "56K41", "001", "p1-2")])

    def test_excluded_term_is_checked_word_by_word_as_the_index_reads_it(self):
        # The index reads van_wet as "van" then "wet" and l'article as "l" then "article": the common half would be
        # dropped and everything holding the other half left out.
        self.refused("pensioenen -van_wet", "-van_wet cannot be applied: van is too common to be looked for in Dutch paragraphs", lang="nl", **TEXT)
        self.refused("pensions -l'article", "l is too common to be looked for in French paragraphs", lang="fr")
        d = make.dossier(42, "Lijst")
        make.text(d, "001", [("und", "Tabel pensioenen van wet"), ("und", "Tabel pensioenen wet")])
        self.assertEqual(self.found("pensioenen -van_wet", lang="und"), [("text", "56K42", "001", "p1-2")], "applied where both halves are looked for")

    def test_term_of_which_the_index_keeps_nothing_is_not_searched_though_a_word_in_it_is_indexed(self):
        # de<wet>het: the index reads <wet> as a tag and drops it with the two common words; "wet" alone is looked for.
        self.refused("de<wet>het -pensioenen", "de and het are too common to be looked for in Dutch paragraphs", lang="nl", **TEXT)

    def test_common_words_in_a_wanted_phrase_are_said(self):
        response = self.get('"de pensioenen van zelfstandigen"', lang="nl", **TEXT)
        self.assertEqual([p["block"].anchor for p in response.context["results"]["passages"]], ["p1-1"])
        self.assertContains(response, "left out of the search there: de (Dutch paragraphs); van (Dutch paragraphs).")

    def test_one_side_of_or_made_of_common_words_finds_nothing_where_they_are_dropped(self):
        response = self.get("de OR dierenwelzijn", lang="nl", **TEXT)
        self.assertEqual(sorted((p["dossier"].code, p["document"].number) for p in response.context["results"]["passages"]), [("56K8", "001"), ("56K8", "004")])
        self.assertTrue(all(any(hit for _, hit in p["parts"]) for p in response.context["results"]["passages"]), "every listed passage holds a marked word")
        self.assertContains(response, "left out of the search there: de (Dutch paragraphs).")

    def test_type_filter_is_resolved_to_document_texts_before_the_index_is_read(self):
        with CaptureQueriesContext(connection) as queries:
            self.assertEqual(self.found("pensioenen", type="WETSONTWERP - KAMER", **TEXT), [("text", "56K8", "001", "p1-1")])
        index_reads = [q["sql"] for q in queries if "legislation_blocksearch" in q["sql"] and "ts_rank" in q["sql"]]
        self.assertEqual(len(index_reads), 1)
        self.assertNotIn("sources_dossier", index_reads[0], "the planner must not be led to walk every paragraph of the filtered dossiers")

    def test_page_says_how_the_published_search_reads_words(self):
        response = self.get("pensioen")
        self.assertNotContains(response, "Simple local search")
        self.assertContains(response, "Words are matched in their word forms")
        self.assertContains(response, "are not searched in paragraphs of that language, nor the Dutch ones in titles")
        self.assertContains(response, "the best matches first")

    def test_gin_index_exists(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT indexdef FROM pg_indexes WHERE indexname = 'legislation_blocksearch_vector_gin'")
            (definition,) = cursor.fetchone()
        self.assertIn("USING gin (vector)", definition)


@needs_postgres
class IndexBuildTests(TestCase):
    def setUp(self):
        self.dossiers = [make.dossier(n, f"Dossier {n}") for n in (1, 2, 3)]
        for d in self.dossiers:
            make.text(d, "001", [("nl", f"De zeldzaamheid van dossier {d.number}."), ("nl", "kop", "running")], index=False)

    def run_build(self, *args):
        out = StringIO()
        call_command("build_search_index", *args, stdout=out)
        return out.getvalue()

    def test_page_says_the_index_is_not_built_instead_of_finding_nothing(self):
        response = self.client.get("/search/", {"q": "zeldzaamheid"})
        self.assertEqual(response.context["results"]["passages"], [])
        self.assertContains(response, "None of the 3 stored document texts is in the search index yet")
        self.assertContains(response, "manage.py build_search_index")
        self.run_build()
        response = self.client.get("/search/", {"q": "zeldzaamheid"})
        self.assertEqual(len(response.context["results"]["passages"]), 3)
        self.assertNotContains(response, 'id="index-state"')

    def test_build_indexes_body_paragraphs_marks_the_texts_and_reports(self):
        out = self.run_build("--every", "2")
        self.assertIn(f"document texts stored: 3; to index with {INDEX_VERSION}: 3", out)
        self.assertIn("indexed 2 of 3 documents (2 paragraphs)", out)
        self.assertIn("done: 3 documents, 3 paragraphs indexed; not in the index: 0", out)
        self.assertEqual(BlockSearch.objects.count(), 3, "page headers are not indexed")
        self.assertEqual(set(DocumentText.objects.values_list("search_version", flat=True)), {INDEX_VERSION})

    def test_second_run_goes_on_with_what_is_left(self):
        index_text(DocumentText.objects.order_by("pk").first())
        seen = []
        self.assertEqual(build(progress=lambda done, total, paragraphs: seen.append((done, total))), (2, 2))
        self.assertEqual(seen, [(1, 2), (2, 2)])
        self.assertIn(f"to index with {INDEX_VERSION}: 0", self.run_build())
        self.assertEqual(BlockSearch.objects.count(), 3)

    def test_partly_built_index_is_said_with_its_numbers(self):
        index_text(DocumentText.objects.order_by("pk").first())
        self.assertContains(self.client.get("/search/"), "2 of the 3 stored document texts are not in the search index yet")

    def test_rebuild_indexes_every_text_again_without_doubling_rows(self):
        self.run_build()
        out = self.run_build("--rebuild")
        self.assertIn(f"to index with {INDEX_VERSION}: 3", out)
        self.assertEqual((BlockSearch.objects.count(), not_indexed().count()), (3, 0))

    def test_index_rows_go_with_their_text(self):
        self.run_build()
        DocumentText.objects.filter(document__dossier=self.dossiers[0]).delete()
        self.assertEqual(BlockSearch.objects.count(), 2)

    def test_bad_option_is_refused(self):
        with self.assertRaises(CommandError):
            self.run_build("--every", "0")


@needs_postgres
class StoredTextIsIndexedTests(BulkTextBase):
    def test_text_stored_by_the_text_step_is_found_without_running_the_build(self):
        site = Site({9: page(9, kinds=[])})
        self.read_pages(site)
        self.texts(site, scope="main")
        self.assertEqual(not_indexed().count(), 0)
        response = self.client.get("/search/", {"q": "aangelegenheid", "lang": "nl"})
        (p,) = response.context["results"]["passages"]
        self.assertEqual((p["dossier"].code, p["document"].number), ("56K9", "001"))
        self.assertEqual(self.client.get(p["href"].split("#")[0]).status_code, 200)
