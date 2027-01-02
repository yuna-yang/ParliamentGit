"""Pages on a narrow screen: what the templates and the stylesheet must hold so that no page is wider than a phone.

The widths themselves were measured in a browser (the pull request gives them); these tests keep the parts in place."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from .test_change_overview import Base, block

TEMPLATES = [path for app in ("reader", "releases") for path in sorted((Path(settings.BASE_DIR) / app / "templates").rglob("*.html"))]
# Tables that fit 320 pixels without a box of their own, each measured.
FIT = {("_change_summary.html", "counts"), ("_vote_counts.html", ""), ("votes.html", ""), ("topics.html", "topics"), ("timeline.html", "lanes"),
       ("checks.html", "answers"), ("downloads.html", "dict")}


class WideTableTests(SimpleTestCase):
    def test_every_other_table_stands_in_a_named_box_the_keyboard_reaches(self):
        boxed = 0
        for path in TEMPLATES:
            text = path.read_text(encoding="utf-8")
            for match in re.finditer(r'<table(?: id="[^"]*")?(?: class="([^"]*)")?[^>]*>', text):
                if (path.name, match[1] or "") in FIT:
                    continue
                with self.subTest(template=path.name, at=match.start()):
                    self.assertRegex(text[:match.start()], r'<div class="wide" role="region" aria-label="[^"]+" tabindex="0">$')
                    self.assertTrue(text[text.index("</table>", match.start()):].startswith("</table></div>"))
                boxed += 1
        self.assertGreater(boxed, 10)  # the pattern still finds the tables


class CountsTableTests(Base):
    def test_one_line_per_count_and_one_column_per_language(self):
        self.load()
        self.build()
        text = block(self.client.get("/d/56K7/"))
        self.assertIn('<th scope="col">Paragraphs</th><th scope="col" class="num">Dutch</th><th scope="col" class="num">French</th>', text)
        self.assertEqual(re.findall(r'<th scope="row">([^<]*)</th>', text),
                         ["Unchanged", "Reworded", "of which only renumbered", "Moved", "Removed", "Added in the latest version"])
        for row in re.findall(r"<tr><th scope=\"row\">.*?</tr>", text):  # each count stands under its own language
            self.assertEqual(re.findall(r"lang=(nl|fr)", row), ["nl", "fr"])
