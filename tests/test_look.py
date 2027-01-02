"""The look: the Chamber's words in a serif typeface of the reader's own device, nothing loaded from elsewhere."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

CSS = (Path(settings.BASE_DIR) / "reader/static/reader/site.css").read_text(encoding="utf-8")


class LookTests(SimpleTestCase):
    def test_no_font_or_style_is_loaded(self):
        self.assertNotRegex(CSS, r"@font-face|@import|url\(")

    def test_the_chambers_words_are_serif_and_the_labels_are_not(self):
        self.assertRegex(CSS, r"--text: [^;]*[^-]serif;")
        self.assertRegex(CSS, r"--ui: system-ui, sans-serif;")
        serif = re.search(r"\n([^\n{]*)\{ font-family: var\(--text\)", CSS)[1]
        sans = re.search(r"\n([^\n{]*)\{ font-family: var\(--ui\)", CSS)[1]
        for selector in ("h1[lang]", ".diff > p", "p.blk", "blockquote.src", "q[lang]", "article.panel[lang] p", ".beforeafter dd"):
            self.assertIn(selector, serif)
        self.assertNotIn(".diff p", serif)  # it would take in the remarks of this site between the paragraphs
        for selector in (".diff .tag", ".anchor", "a.cite"):
            self.assertIn(selector, sans)

    def test_removed_and_added_words_differ_by_more_than_colour(self):
        self.assertRegex(CSS, r"\nins \{[^}]*text-decoration: underline")
        self.assertRegex(CSS, r"\ndel \{[^}]*text-decoration: line-through")
