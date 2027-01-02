"""Pages on a narrow screen: the parts that keep a page no wider than a phone.

No browser runs here: the widths themselves were measured in one (README.md, 2 January 2027). These tests keep the boxes of
the wide tables, the rules of the stylesheet they rest on and the table of counts in place."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from legislation.models import ChangeSummary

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

    def test_the_stylesheet_keeps_the_rules_the_widths_rest_on(self):
        css = (Path(settings.BASE_DIR) / "reader/static/reader/site.css").read_text(encoding="utf-8")
        for selector, rule in ((".wide", "overflow-x: auto"), (".wide", "position: relative"), (".wide:focus-visible", "outline: 3px"), ("main", "overflow-wrap: break-word"),
                               ("dl.ms", "minmax(0, 1fr)"), ("form.inline > div", "max-width: 100%"), ("select, button", "max-width: 100%")):
            with self.subTest(selector=selector, rule=rule):
                bodies = re.findall(r"(?:^|[};]\s*)" + re.escape(selector) + r" \{([^}]*)\}", css, re.M)
                self.assertTrue(any(rule in body for body in bodies), bodies)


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

    def test_the_reason_stands_in_the_column_of_its_language(self):
        self.load()
        self.build()
        reason = '<td rowspan="6">Not counted: '
        for uncounted, counted in (("nl", "fr"), ("fr", "nl")):
            with self.subTest(uncounted=uncounted):
                self.build()
                ChangeSummary.objects.filter(language=uncounted).update(not_counted="A reason.")
                ChangeSummary.objects.filter(language=counted).update(not_counted="")
                rows = re.findall(r"<tr><th scope=\"row\">.*?</tr>", block(self.client.get("/d/56K7/")), re.S)
                self.assertEqual(len(rows), 6)
                self.assertEqual(rows[0].index(reason) < rows[0].index(f"lang={counted}"), uncounted == "nl")
                for row in rows:
                    self.assertEqual(re.findall(r"lang=(nl|fr)", row), [counted])
                    self.assertEqual(row.count(reason), 1 if row == rows[0] else 0)
