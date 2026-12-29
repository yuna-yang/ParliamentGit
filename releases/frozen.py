"""What a release froze, read back from its payload: whether it holds a given fact, and its text versions in the
shape the comparison works with.

A release is cited or linked as permanent only for what its payload contains. Every test here compares stored
values with frozen values; a payload of an older layout that lacks a part simply does not hold the fact.
"""
from __future__ import annotations

from types import SimpleNamespace

from .export import roll_call_entry
from .models import Release


def latest_release(code: str) -> Release | None:
    return Release.objects.filter(dossier_code=code).first()  # ordered newest first


def holds_pdf(release: Release, number: str, body: str, sha256: str) -> bool:
    """True when the release recorded that document with a text read from the PDF with that digest. This alone does
    not mean the release holds the words: a release freezes paragraphs only inside its text versions."""
    try:
        return any(d["number"] == number and d["body"] == body and d["text"] is not None and d["text"]["source"]["sha256"] == sha256
                   for d in release.payload["documents"])
    except (KeyError, TypeError):
        return False


def version_holding_paragraph(release: Release, number: str, body: str, sha256: str, anchor: str, text: str) -> str | None:
    """The label of the text version in which the release froze that paragraph: the same anchor with the same words,
    in the document read from the PDF with that digest. None when no frozen version contains it, which is the case
    for every paragraph outside the versions (a memorandum, a report) and for an anchor that names other words now."""
    try:
        if body != release.payload["dossier"]["chamber"] or not holds_pdf(release, number, body, sha256):
            return None  # a version's text is always in a document of the dossier's own chamber
        for stage in release.payload["text_stages"]:
            if stage["same_as"] is None and stage["document"] == number and any(
                    (p["anchor"], p["text"]) == (anchor, text) for paragraphs in stage["text"].values() for p in paragraphs):
                return stage["label"]
    except (KeyError, TypeError, AttributeError):
        return None
    return None


def holds_roll_call(release: Release, roll_call) -> bool:
    """True when the release froze that roll call as it is stored now: the same sitting and vote number, the same
    counts, the same names under each choice at the same place of the report, read from the report with the same digest."""
    sitting = roll_call.sitting
    current = roll_call_entry(roll_call)
    try:
        return any(s["number"] == sitting.number and s["source"]["sha256"] == sitting.snapshot.sha256
                   and any(all(c[key] == current[key] for key in ("number", "yes", "no", "abstain", "annex_paragraph", "names")) for c in s["roll_calls"])
                   for s in release.payload["sittings"])
    except (KeyError, TypeError):
        return False


def holds_paragraphs(release: Release, key: str, lang: str, paragraphs: list[tuple[str, str]]) -> bool:
    """True when the release froze exactly these paragraphs (anchor and text) for that version in that language."""
    try:
        for stage in release.payload["text_stages"]:
            if stage["key"] == key:
                return [(p["anchor"], p["text"]) for p in stage["text"].get(lang, [])] == list(paragraphs)
    except (KeyError, TypeError, AttributeError):
        return False
    return False


class FrozenStage:
    """A text version as a release froze it, with the few members of legislation.models.TextStage the comparison uses."""

    def __init__(self, entry: dict, document):
        self.key = self.pk = entry["key"]
        self.label = entry["label"]
        self.document = document
        self.evidence_anchor = entry["evidence_anchor"]
        # Payloads published before versions could be found by software have no origin: every version then was an editor's.
        self.origin = entry.get("origin", "editor")
        self.finder_version = entry.get("finder", "")
        self.same_as = None
        self.same_as_id = entry["same_as"]
        self._text = {lang: [(p["anchor"], p["text"]) for p in paragraphs] for lang, paragraphs in entry["text"].items()}
        self._unread = [(p["anchor"], p["page"], p["language"]) for p in entry.get("not_read", [])]

    def source(self) -> "FrozenStage":
        stage, seen = self, set()
        while stage.same_as is not None and stage.key not in seen:
            seen.add(stage.key)
            stage = stage.same_as
        return stage

    def languages(self) -> list[str]:
        return [lang for lang in ("nl", "fr", "de") if lang in self._text]

    def unread(self, language: str | None = None) -> list[tuple[str, int, str]]:
        return [u for u in self._unread if language is None or u[2] in (language, "und")]

    def paragraphs(self, language: str) -> list[tuple[str, str]]:
        return list(self._text.get(language, []))

    def printed(self, language: str) -> list[tuple[str, str]]:
        """The paragraphs as the comparison takes them. A release froze each paragraph on one line: it holds no line
        ends, so nothing that the comparison reads from stored lines applies to a release."""
        return self.paragraphs(language)


def frozen_stages(payload: dict) -> list[FrozenStage]:
    """The text versions of a release, in their frozen order. Raises KeyError or TypeError when the payload has
    another layout; the caller shows the "cannot display" page for that."""
    chamber = payload["dossier"]["chamber"]
    documents = {d["number"]: SimpleNamespace(number=d["number"], code_raw=d["code"], source=d["text"]["source"] if d["text"] else None)
                 for d in payload["documents"] if d["body"] == chamber}
    stages = [FrozenStage(entry, documents[entry["document"]]) for entry in payload["text_stages"]]
    by_key = {s.key: s for s in stages}
    for stage in stages:
        if stage.same_as_id:
            stage.same_as = by_key[stage.same_as_id]
    return stages
