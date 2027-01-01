"""The search index of stored paragraphs, and the one place that decides how the site searches.

On PostgreSQL every body paragraph gets a row in `BlockSearch`: its words as the database reads them in the text
search configuration of the paragraph's stored language. The rows are derived data: `index_text` makes them for one
document text, inside the database, and marks the text with the version of the rule; `build` does that for every text
not yet marked, a document per transaction, so it can be stopped and started again. Storing a text indexes it.

On any other database (SQLite, used for local runs and most tests) there is no index: the search page reads the
stored text with LIKE and says so.
"""
from __future__ import annotations

from typing import Callable

from django.db import connection, transaction
from django.db.models import F, Value
from django.db.models.functions import Replace

from .models import TEXT_ROLES, BlockSearch, DocumentText, TextBlock

# Raise when the rule below changes (the text that is indexed, or the configurations); then run
# `manage.py build_search_index --rebuild`.
INDEX_VERSION = "search-0.1"
# Stored language of a paragraph -> PostgreSQL text search configuration. A paragraph whose language the extractor
# could not determine (a heading, a number, a short line) is indexed word for word, without word forms.
CONFIGS = {"nl": "dutch", "fr": "french", "de": "german", "und": "simple"}


def backend() -> str:
    """How this site searches: "postgres" (index, word forms, ranking) or "simple" (LIKE on the stored text)."""
    return "postgres" if connection.vendor == "postgresql" else "simple"


def search_text(field: str = "text"):
    """A paragraph as it is indexed and as a passage shows it: a hyphen at the end of a printed line is removed and
    the lines are joined, so that a word split over two lines is one word. A true hyphen that stands at a line end
    is lost with it ("flexi-" / "job" becomes "flexijob"); the search page says so. Must stay the same rule as
    _SEARCH_TEXT_SQL."""
    return Replace(Replace(F(field), Value("-\n"), Value("")), Value("\n"), Value(" "))


_SEARCH_TEXT_SQL = "replace(replace(b.text, E'-\\n', ''), E'\\n', ' ')"


class NoIndex(RuntimeError):
    """Raised when an index is asked for on a database that has none."""


def index_text(doc_text: DocumentText) -> int:
    """(Re)make the index rows of one document text and mark it; returns the number of paragraphs indexed. Does
    nothing and returns 0 where there is no index. Call inside a transaction."""
    if backend() != "postgres":
        return 0
    BlockSearch.objects.filter(block__doc_text=doc_text).delete()
    config = "CASE b.language " + " ".join(f"WHEN '{language}' THEN '{name}'" for language, name in CONFIGS.items() if language != "und") + " ELSE 'simple' END"
    with connection.cursor() as cursor:
        # Inside the database: the text of a large document is not sent to the application and back.
        cursor.execute(
            f"INSERT INTO {BlockSearch._meta.db_table} (block_id, config, vector) "
            f"SELECT b.id, c.config, to_tsvector(c.config::regconfig, {_SEARCH_TEXT_SQL}) "
            f"FROM {TextBlock._meta.db_table} b CROSS JOIN LATERAL (SELECT {config} AS config) c "
            "WHERE b.doc_text_id = %s AND b.role = ANY(%s)", [doc_text.pk, list(TEXT_ROLES)])
        indexed = cursor.rowcount
    DocumentText.objects.filter(pk=doc_text.pk).update(search_version=INDEX_VERSION)
    doc_text.search_version = INDEX_VERSION
    return indexed


def not_indexed():
    """The document texts whose paragraphs are not in the index made by the current rule."""
    return DocumentText.objects.exclude(search_version=INDEX_VERSION)


def build(*, rebuild: bool = False, progress: Callable[[int, int, int], None] = lambda done, total, paragraphs: None) -> tuple[int, int]:
    """Index every document text that is not in the index, one per transaction; (documents, paragraphs) indexed.
    rebuild: index every text again (after a change of the rule); until a text's turn comes its old rows stay in use.
    progress(done, total, paragraphs) is called after every document."""
    if backend() != "postgres":
        raise NoIndex("this database has no search index: the simple local search reads the stored text directly")
    if rebuild:
        DocumentText.objects.update(search_version="")
    waiting = list(not_indexed().order_by("pk").values_list("pk", flat=True))
    done = paragraphs = 0
    for pk in waiting:
        with transaction.atomic():
            text = DocumentText.objects.select_for_update().filter(pk=pk).first()
            if text is None:  # replaced by an import since the list was made; the import indexed its new text
                continue
            paragraphs += index_text(text)
        done += 1
        progress(done, len(waiting), paragraphs)
    return done, paragraphs
