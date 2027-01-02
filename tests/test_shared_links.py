"""An address shared on another site comes back with that site's own marks (fbclid, utm_source). It must open."""
from django.http import QueryDict
from django.test import SimpleTestCase, TestCase

from reader.views import BadQuery, read_query
from . import search_builder as make


class TrackingMarksTests(SimpleTestCase):
    def test_the_marks_of_other_sites_are_left_out(self):
        query = QueryDict("from=d001&fbclid=x&utm_source=a&utm_source=b&gclid=" + "y" * 300)
        self.assertEqual(read_query(query, ("from", "to")), {"from": "d001"})

    def test_every_other_unknown_name_is_still_refused(self):
        for query in ("form=d001", "fbclid2=x", "UTM=x", "from=a&from=b"):
            with self.subTest(query=query), self.assertRaises(BadQuery):
                read_query(QueryDict(query), ("from", "to"))


class SharedPagesTests(TestCase):
    def test_pages_open_with_a_mark_and_say_the_same(self):
        make.dossier(7, "Wetsvoorstel")
        for path in ("/d/56K7/compare/", "/search/?q=wetsvoorstel", "/changes/", "/downloads/", "/downloads/dossiers.csv",
                     "/api/v1/legislatures/56/dossiers/"):
            with self.subTest(path=path):
                marked = self.client.get(path + ("&" if "?" in path else "?") + "fbclid=x&utm_medium=y")
                self.assertEqual(marked.status_code, 200)
                self.assertEqual(self.client.get(path + ("&" if "?" in path else "?") + "nonsense=x").status_code, 400)
