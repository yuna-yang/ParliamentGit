"""The comparison pages tell htmx to load a page again on Back: a restored copy has dead controls (launch review, 2 January 2027)."""
import json
import re
from pathlib import Path

from django.test import SimpleTestCase

BASE = Path(__file__).resolve().parent.parent


class BackButtonTests(SimpleTestCase):
    def test_no_copy_of_a_comparison_is_kept_or_restored(self):
        for template in ("reader/templates/reader/compare.html", "releases/templates/releases/compare.html"):
            with self.subTest(template=template):
                settings = json.loads(re.search(r"<meta name=\"htmx-config\" content='([^']+)'", (BASE / template).read_text(encoding="utf8"))[1])
                self.assertEqual((settings["historyCacheSize"], settings["refreshOnHistoryMiss"]), (0, True))
