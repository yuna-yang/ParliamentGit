"""The comparison a web worker keeps (reader.compared)."""
from unittest import mock

from django.test import SimpleTestCase

from legislation import diffing
from reader import compared as kept

LEFT = [("p1-1", "Artikel 1 geldt voor dertig dagen.", "Artikel 1 geldt voor dertig dagen.")]
RIGHT = [("p2-1", "Artikel 1 geldt voor zestig dagen.", "Artikel 1 geldt voor zestig dagen.")]


class KeptComparisonTests(SimpleTestCase):
    def setUp(self):
        kept._made.cache_clear()
        self.addCleanup(kept._made.cache_clear)

    def test_the_same_two_versions_are_compared_once(self):
        with mock.patch.object(kept, "compare", wraps=diffing.compare) as made:
            first, second = kept.compared(LEFT, RIGHT), kept.compared(list(LEFT), list(RIGHT))
            self.assertEqual(made.call_count, 1)
            self.assertEqual(first, second)
            kept.compared(LEFT, [("p2-1", "Artikel 1 geldt voor negentig dagen.", "Artikel 1 geldt voor negentig dagen.")])
            self.assertEqual(made.call_count, 2)  # other text is another comparison, whatever version it belongs to

    def test_it_is_what_the_comparison_software_answers(self):
        (left, a), (right, b) = diffing.normalise_counted(LEFT), diffing.normalise_counted(RIGHT)
        self.assertEqual(kept.compared(LEFT, RIGHT), (diffing.compare(left, right), a + b))

    def test_what_a_page_notes_on_a_row_is_not_kept(self):
        result, _ = kept.compared(LEFT, RIGHT)
        result.rows[0].proposed = ["an amendment"]
        result.rows.clear()
        again, _ = kept.compared(LEFT, RIGHT)
        self.assertEqual(len(again.rows), 1)
        self.assertFalse(hasattr(again.rows[0], "proposed"))
