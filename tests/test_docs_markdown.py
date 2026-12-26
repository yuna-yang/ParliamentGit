"""The Markdown documents of the repository: every code block closes where it is meant to. A closing fence followed
by text does not close the block in CommonMark, so the rest of the file would show as code on GitHub."""
import re
from pathlib import Path

from django.test import SimpleTestCase

BASE = Path(__file__).resolve().parent.parent
FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)$")


def fence_problems(text: str) -> list[tuple[int, str]]:
    """(line, what) for every fence that does not do what it looks like: text after a closing fence, a block never closed."""
    found, opened = [], None
    for number, line in enumerate(text.splitlines(), 1):
        mark = FENCE.match(line)
        if mark is None:
            continue
        fence, rest = mark.groups()
        if opened is None:
            opened = (number, fence)
        elif fence[0] == opened[1][0] and len(fence) >= len(opened[1]):
            if rest.strip():
                found.append((number, "text after a closing fence: the block stays open"))
            else:
                opened = None
    if opened is not None:
        found.append((opened[0], "a code block opened here is never closed"))
    return found


class FenceTests(SimpleTestCase):
    def test_checker_sees_a_fence_followed_by_text(self):
        self.assertEqual(fence_problems("a\n```json\n{}\n``` More prose.\n\n## Heading\n"),
                         [(4, "text after a closing fence: the block stays open"), (2, "a code block opened here is never closed")])
        self.assertEqual(fence_problems("```text\nx\n```\n\n````\n```\n````\n"), [])

    def test_documents_close_every_code_block(self):
        documents = [BASE / "README.md", BASE / "LICENSE-DATA.md", *sorted((BASE / "docs").glob("*.md"))]
        for path in documents:
            with self.subTest(document=path.name):
                self.assertEqual(fence_problems(path.read_text(encoding="utf-8")), [])
