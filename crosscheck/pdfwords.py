"""The text of a PDF read a second time with another reader, and compared with the stored text.

The stored text is made by legislation.pdftext with pdfplumber (which reads the file with pdfminer.six). The second
reader is PDFium, through pypdfium2: another program by other authors, so an error of one in reading the file is
unlikely in the other. Both read the same stored file: this checks the reader, never the source.

Two things are compared, page by page, on letters and digits alone (case, spaces, hyphens and punctuation are left out:
the readers differ in where they put a space and in whether they join a word hyphenated at a line end):

* which characters each reader gives: a character only one of them gives is text one of them lost or made up;
* whether every stored line of the body stands as one run in the second reader's text of the page. A line that does
  not is a line the first reader put together otherwise than the file holds it: two columns read as one line, the
  cells of a table row, or text read backwards (a stored line whose mirror image is in the second text is counted as
  such). Header and footer are compared on their characters only: the first reader gives the page number twice in
  many documents ("33" on page 3), which says nothing about the text.

Not compared: the order of the lines and blocks of a page. Each stored line is looked for anywhere in the second
reader's text of its page, so a page whose lines or columns are stored in another order than they are read in still
agrees. The two readers order a page differently by design (the first rebuilds the order from the positions of the
words, band by band and column by column; the second follows the order of the file), so their orders cannot be set
side by side without a rule of their own.

A stored line that holds "(cid:12)" is counted apart: the font of that text has no table of characters, so neither
reader can give its letters, and what is stored for it is not text.

Pure apart from read_pages: strings in, counts out.
"""
from __future__ import annotations

import unicodedata
from collections import Counter
from dataclasses import dataclass

READER = "pdfium-text-0.1"
MIN_LINE = 8  # letters and digits; a shorter line (a number, a name) can stand anywhere on a page by chance


class SecondReadError(ValueError):
    """The second reader cannot open the file, or cannot read one of its pages."""


def letters(text: str) -> str:
    """The letters and digits of a text, compatibility forms folded ("ﬁ" is "fi"), without case."""
    return "".join(ch for ch in unicodedata.normalize("NFKC", text).casefold() if ch.isalnum())


def read_pages(raw: bytes) -> list[str]:
    """The text of each page as PDFium gives it."""
    import pypdfium2

    try:
        pdf = pypdfium2.PdfDocument(raw)
    except pypdfium2.PdfiumError as exc:
        raise SecondReadError(f"PDFium cannot open the file: {exc}") from exc
    try:
        pages, count = [], len(pdf)
        for index in range(count):
            # A file PDFium opens can hold a page it cannot load (an entry in the list of pages that is no page): the
            # first reader passes over such an entry, so a text can be stored for a file the second reader refuses.
            try:
                page = pdf[index]
                try:
                    textpage = page.get_textpage()
                    try:
                        pages.append(textpage.get_text_bounded())
                    finally:
                        textpage.close()
                finally:
                    page.close()
            except pypdfium2.PdfiumError as exc:
                raise SecondReadError(f"PDFium cannot read page {index + 1} of {count}: {exc}") from exc
        return pages
    finally:
        pdf.close()


@dataclass(frozen=True)
class PageCount:
    characters: int  # letters and digits the second reader gives
    only_stored: int  # ... that only the stored text holds
    only_second: int  # ... that only the second reader gives
    lines: int  # stored lines long enough to look for
    apart: int  # ... that do not stand as one run in the second reader's text
    backwards: int  # ... of those, lines whose mirror image does
    coded: int  # stored lines that hold "(cid:12)" in place of text: the font gives no characters for its glyphs


CODED = "(cid:"  # what pdfminer writes for a glyph whose font has no table of characters


def compare_page(stored_lines: list[str], second_text: str, *, characters_only: list[str] = ()) -> PageCount:
    """stored_lines: the printed lines of the stored blocks of one page that are looked for as runs.
    characters_only: stored lines of the page that are compared on their characters alone (header and footer)."""
    second = letters(second_text)
    keys = [letters(line) for line in stored_lines]
    have, other = Counter("".join(keys) + "".join(letters(line) for line in characters_only)), Counter(second)
    lines = apart = backwards = 0
    for key in keys:
        if len(key) < MIN_LINE:
            continue
        lines += 1
        if key not in second:
            apart += 1
            backwards += key[::-1] in second
    coded = sum(1 for line in [*stored_lines, *characters_only] if CODED in line)
    return PageCount(len(second), sum((have - other).values()), sum((other - have).values()), lines, apart, backwards, coded)
