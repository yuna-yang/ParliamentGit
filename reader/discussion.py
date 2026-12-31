"""Where the documents discuss an article: the line beside a changed paragraph, the Discussion page of a dossier and
the page of one passage.

A passage is what a document prints under an article heading (legislation.passages). It is shown beside a changed
paragraph only through the article number the paragraph stands under in the earlier version, and only when the
numbers of the passage are those of that version (legislation.discussion). The words used everywhere are "the passage
printed under this article number", and nothing here says that a passage led to a change.
"""
from __future__ import annotations

from collections import defaultdict

from django.conf import settings
from django.db.models import Max
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from legislation import discussion as stored
from legislation.models import DiscussedCount, DiscussionReading, Passage
from legislation.passages import articles_of, is_dotted, number_order
from sources.hosts import is_safe_link

from .changes import LANGUAGES, first_and_last
from .views import LANGUAGE_NAMES, get_dossier

COUNT_VERSION = "discussed-0.4"  # the rule of count_discussed; raise it when the meaning of a count changes
PREVIEW = 700  # characters of a passage shown in the change inspector before the link to the whole passage
SOURCES = {"commentary": "the commentary", "opinion": "the Council of State", "article-discussion": "the committee report", "votes": "the committee report"}
SOURCE_TITLES = {"commentary": "Commentary on the articles", "opinion": "Opinion of the Council of State", "article-discussion": "Committee report",
                 "votes": "Committee report"}


def shown() -> bool:
    """The passages are shown (settings.DISCUSSION_SHOWN): beside the changes, on their pages, in the files and lists.
    They are read and counted either way, so that the owner can look at them before switching them on."""
    return settings.DISCUSSION_SHOWN


def require_shown() -> None:
    if not shown():
        raise Http404("The discussion of the articles is not shown on this site yet: it waits for a reading by hand of the committee reports.")


def shown_context(request) -> dict:
    """Template context processor: whether the Discussion tab and the links to it are shown."""
    return {"discussion_shown": shown()}


def pdf_page(document, page: int) -> str:
    """The address of one page of the official PDF, or "" when the stored address is not one this site links to."""
    return f"{document.pdf_url}#page={page}" if is_safe_link(document.pdf_url) else ""


def article_sort(key: str) -> tuple:
    """Order of article keys on the Discussion page: the whole numbers as printed (2, 2/1, 2bis, 3 ..., the article without
    a number last), then the numbers with dots, which are not the bill's article of the same first number."""
    return (is_dotted(key), number_order(key), key)


def article_id(key: str) -> str:
    """The id of an article's section on the Discussion page: one per key ("4/1" -> "art-4-1", "41" -> "art-41")."""
    return "art-" + slugify(key.replace("/", "-").replace(".", "_"))  # "1.11" and "111" are two articles


def words(passage: Passage, key: str) -> str:
    """How a passage is named beside a paragraph that stands under article `key`."""
    section = passage.section
    source = SOURCES[section.kind]
    draft = section.numbering == "preliminary-draft"
    if passage.articles == [key]:
        said = f"{source} on article {key}" if key != "unique" else f"{source} on the only article"
        return said + (" of the preliminary draft" if draft else "")
    return f"{source} under the heading “{passage.heading}”" + (" (numbers of the preliminary draft)" if draft else "")


def short(passage: Passage) -> str:
    """The name of a passage in the collapsed line under a paragraph: its source, and that the numbers are those of
    the preliminary draft when they are."""
    return SOURCES[passage.section.kind] + (" (numbers of the preliminary draft)" if passage.section.numbering == "preliminary-draft" else "")


def entry(passage: Passage, key: str, code: str) -> dict:
    document = passage.section.reading.doc_text.document
    return {"passage": passage, "words": words(passage, key), "short": short(passage), "document": document, "page": passage.page,
            "url": reverse("passage", args=[code, document.number, passage.ref]), "pdf": pdf_page(document, passage.page),
            "draft": passage.section.numbering == "preliminary-draft"}


def beside(dossier, document, language: str) -> dict[str, list[Passage]]:
    """{article key: passages} that may stand beside a paragraph of a version printed in `document`: passages whose
    numbering is that of the document, in the language of the comparison, in the order of their documents."""
    found = (Passage.objects.filter(section__basis_document=document, section__reading__doc_text__document__dossier=dossier, language__in=(language, "und"))
             .select_related("section__reading__doc_text__document").order_by("section__reading__doc_text__document__number", "order"))
    out: dict[str, list[Passage]] = defaultdict(list)
    for passage in found:
        for key in passage.articles:
            out[key].append(passage)
    return out


def attach(rows: list, dossier, document, language: str) -> int:
    """Give every reworded, moved or removed paragraph of a comparison the passages printed under its article number
    (row.discussed, row.article); returns how many paragraphs got one. The article is the one the paragraph stands
    under in the earlier version; a paragraph the later version adds has no article there and gets nothing."""
    index = beside(dossier, document, language)
    from legislation.diffing import division_number

    earlier = sorted((row for row in rows if row.left_index >= 0), key=lambda row: row.left_index)
    count = 0
    for row, key in zip(earlier, articles_of([division_number(row.left_text) or row.left_text for row in earlier])):
        row.article = key or ""
        row.discussed = [entry(p, key, dossier.code) for p in index.get(key, [])] if key and row.kind in ("changed", "moved", "deleted") else []
        count += bool(row.discussed)
    return count


def preview(passage: Passage) -> dict:
    """The start of a passage as printed, for the change inspector; "unread": parts of it could not be read."""
    blocks = stored.passage_blocks(passage)
    text = "\n".join(block["text"] for block in blocks if "not_read" not in block)
    return {"text": text[:PREVIEW], "more": len(text) > PREVIEW, "unread": any("not_read" in block for block in blocks)}


def versions() -> str:
    from legislation.diffing import ENGINE_VERSION
    from legislation.stagefinder import FINDER_VERSION

    return f"{ENGINE_VERSION} {FINDER_VERSION} {stored.MAIN_VERSION} {stored.REPORT_VERSION} {COUNT_VERSION}"


def count_discussed(dossier) -> list[dict]:
    """Bring the stored counts of one dossier up to date; one entry per language: {language, written, changed,
    with_passage, not_counted}. Counted on the comparison of the earliest and the latest version, as the page shows it.
    A row is written only when none is current: same two versions, same code, and no reading of the dossier made since."""
    from .views import compare_context

    pair = first_and_last(list(dossier.text_stages.all()))
    if pair is None:
        return []
    left, right = pair
    current = versions()
    read = DiscussionReading.objects.filter(doc_text__document__dossier=dossier).aggregate(latest=Max("read_at"))["latest"]
    held = {row.language: row for row in DiscussedCount.objects.filter(dossier=dossier)}
    entries = []
    for lang, _ in LANGUAGES:
        row = held.get(lang)
        if (row is not None and (row.from_stage_id, row.to_stage_id) == (left.pk, right.pk) and row.versions == current
                and (read is None or row.computed_at >= read)):
            entries.append({"language": lang, "written": False, "changed": row.changed, "with_passage": row.with_passage, "not_counted": row.not_counted})
            continue
        values = dict(from_stage=left, to_stage=right, changed=0, with_passage=0, not_counted="", versions=current, computed_at=timezone.now())
        ctx = compare_context(dossier, {"from": left.key, "to": right.key, "lang": lang}, discussed=True)
        if ctx["error"]:
            values["not_counted"] = ctx["error"]
        else:
            values.update(changed=sum(1 for r in ctx["result"].rows if r.kind in ("changed", "moved", "deleted")), with_passage=ctx["discussed_rows"])
        DiscussedCount.objects.update_or_create(dossier=dossier, language=lang, defaults=values)
        entries.append({"language": lang, "written": True, "changed": values["changed"], "with_passage": values["with_passage"], "not_counted": values["not_counted"]})
    return entries


def _documents(dossier) -> list:
    """The Chamber documents of a dossier this item reads: its bill and its committee reports, with what is held."""
    out = []
    for doc in dossier.documents.filter(body=dossier.chamber).select_related("text__discussion").order_by("number"):
        kind = stored.kind_of(doc)
        if not kind:
            continue
        doc.discussion_kind = kind
        doc.pdf_href = doc.pdf_url if is_safe_link(doc.pdf_url) else ""
        doc.has_text = hasattr(doc, "text")
        doc.reading = getattr(doc.text, "discussion", None) if doc.has_text else None
        out.append(doc)
    return out


def discussion(request, code: str):
    """Every passage the documents of a dossier print under an article heading, by article, and what was not read."""
    require_shown()
    dossier = get_dossier(code)
    documents = _documents(dossier)
    readings = [d.reading for d in documents if d.reading is not None]
    sections = []
    by_article: dict[str, list[dict]] = defaultdict(list)
    unnumbered_votes = []
    for doc in documents:
        if doc.reading is None:
            continue
        for section in doc.reading.sections.all():
            passages = list(section.passages.all())
            votes = list(section.vote_sentences.all())
            if section.kind not in SOURCES and not (section.kind == "other" and votes):  # another part of a report that prints a vote
                continue
            section.document = doc
            section.shown_beside = section.basis_document_id is not None
            numberings = [stored.numbering_of(section, p.articles) for p in passages]
            section.beside_count = sum(1 for _, basis, _ in numberings if basis is not None)
            section.note = section.basis_note
            if section.shown_beside and section.beside_count < len(passages):
                section.note = f"{section.basis_note} {stored.DOTTED_NOTE}" if not section.beside_count else f"{section.basis_note} Of the others: {stored.DOTTED_NOTE}"
            section.passage_count, section.vote_count = len(passages), len(votes)
            section.title = SOURCE_TITLES.get(section.kind, "Committee report, another part")
            section.pdf = pdf_page(doc, section.page)
            sections.append(section)
            held = defaultdict(list)
            for vote in votes:
                held[vote.passage_id].append(vote)
            for passage, (_, basis, _) in zip(passages, numberings):
                item = {"passage": passage, "section": section, "document": doc, "url": reverse("passage", args=[dossier.code, doc.number, passage.ref]),
                        "beside": basis is not None,
                        "pdf": pdf_page(doc, passage.page), "votes": held.get(passage.pk, []), "language": LANGUAGE_NAMES.get(passage.language, passage.language)}
                for key in passage.articles:
                    by_article[key].append(item)
            unnumbered_votes += [{"vote": vote, "document": doc, "pdf": pdf_page(doc, vote.page)} for vote in held.get(None, [])]
    listed_only = [s for s in sections if not s.shown_beside and s.passage_count]
    for doc in documents:
        if doc.reading is not None:  # "no article heading" is nothing left unread where the votes are listed
            voted = any(s.vote_count for s in sections if s.document is doc)
            found = stored.found_the_vote([v for s in sections if s.document is doc for v in s.vote_sentences.all()])
            doc.not_read = [n for n in doc.reading.notes if not (n["key"] == "no-passage" and voted) and not (n["key"] == "no-discussion" and found)]
    return render(request, "reader/discussion.html", {
        "dossier": dossier, "documents": documents, "sections": sections,
        "articles": [{"key": key, "id": article_id(key), "dotted": is_dotted(key), "items": by_article[key]} for key in sorted(by_article, key=article_sort)],
        "passage_count": sum(s.passage_count for s in sections), "vote_count": sum(s.vote_count for s in sections),
        "unnumbered_votes": unnumbered_votes, "listed_only": listed_only,
        "dotted_only": sum(s.passage_count - s.beside_count for s in sections if s.shown_beside),
        "refused": [d for d in documents if d.reading is not None and d.reading.refused],
        "noted": [d for d in documents if d.reading is not None and d.not_read],
        "without_text": [d for d in documents if not d.has_text],
        "unread": [d for d in documents if d.has_text and d.reading is None],
        "empty": [s for s in sections if not s.passage_count and not s.vote_count and s.kind != "other"],
        "reader_versions": sorted({r.reader_version for r in readings}),
        "has_comparison": dossier.text_stages.filter(order__gte=1).exists(),
    })


def passage(request, code: str, number: str, ref: str):
    """One passage as printed, with the page of the official PDF it starts on."""
    require_shown()
    dossier = get_dossier(code)
    anchor, _, line = ref.partition(".")
    found = (Passage.objects.filter(section__reading__doc_text__document__dossier=dossier, section__reading__doc_text__document__number=number,
                                    section__reading__doc_text__document__body=dossier.chamber, anchor=anchor, line=int(line))
             .select_related("section__reading__doc_text__document", "section__basis_document").first())
    if found is None:
        raise Http404("No passage is stored at this address. The document may have been read again; pick the passage on the dossier's Discussion page.")
    document = found.section.reading.doc_text.document
    blocks = stored.passage_blocks(found)
    for block in blocks:
        block["pdf"] = pdf_page(document, block["page"])
    _, basis, numbering_note = stored.numbering_of(found.section, found.articles)
    return render(request, "reader/passage.html", {
        "basis": basis, "numbering_note": numbering_note,
        "dossier": dossier, "passage": found, "section": found.section, "document": document, "blocks": blocks,
        "source": SOURCE_TITLES[found.section.kind], "language": LANGUAGE_NAMES.get(found.language, found.language),
        "votes": list(found.vote_sentences.all()), "pdf": pdf_page(document, found.page), "reading": found.section.reading,
        "articles": ", ".join("the only article" if key == "unique" else key for key in found.articles),
    })
