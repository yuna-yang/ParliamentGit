"""check_case: compare stored records with the expectations declared in the manifest."""
from __future__ import annotations

import re
from typing import Callable

from .models import Dossier

# Each checker returns (number of expectations checked, list of problems). Later work items append their own.
CHECKS: list[Callable] = []


def name_tokens(text: str) -> frozenset[str]:
    return frozenset(t for t in re.split(r"[\s,]+", text.casefold()) if t)


def check_documents(manifest, dossier: Dossier) -> tuple[int, list[str]]:
    expect, problems, n = manifest.expect, [], 0
    chamber_docs = {d.number: d for d in dossier.documents.prefetch_related("authors") if d.body == manifest.chamber}
    if "chamber_document_count" in expect:
        n += 1
        if len(chamber_docs) != expect["chamber_document_count"]:
            problems.append(f"expected {expect['chamber_document_count']} Chamber documents, found {len(chamber_docs)}")
    for item in expect.get("document", []):
        number = item["number"]
        n += 1
        doc = chamber_docs.get(number)
        if doc is None:
            problems.append(f"document {number} is missing")
            continue
        if "type_label" in item and doc.type_label != item["type_label"]:
            problems.append(f"document {number}: type {doc.type_label!r}, expected {item['type_label']!r}")
        listed = [name_tokens(a.name_raw) for a in doc.authors.all()]
        for wanted in item.get("authors", []):
            if not any(name_tokens(wanted) <= tokens for tokens in listed):
                problems.append(f"document {number}: author {wanted!r} not listed (found {[a.name_raw for a in doc.authors.all()]})")
        if "filed_on" in item and (doc.filed_on is None or doc.filed_on.isoformat() != str(item["filed_on"])):
            problems.append(f"document {number}: filed {doc.filed_on}, expected {item['filed_on']}")
    for field_name, wanted in expect.get("dossier", {}).items():
        n += 1
        if field_name not in {f.name for f in Dossier._meta.fields}:
            problems.append(f"expect.dossier.{field_name}: no such dossier field")
            continue
        actual = getattr(dossier, field_name)
        actual = actual.isoformat() if hasattr(actual, "isoformat") else actual
        if actual != (wanted.isoformat() if hasattr(wanted, "isoformat") else wanted):
            problems.append(f"dossier.{field_name}: {actual!r}, expected {wanted!r}")
    return n, problems


CHECKS.append(check_documents)


def collect_mismatches(manifest) -> list[str]:
    try:
        dossier = Dossier.objects.get(
            jurisdiction=manifest.jurisdiction, chamber=manifest.chamber, legislature=manifest.legislature, number=manifest.number
        )
    except Dossier.DoesNotExist:
        return [f"dossier {manifest.code} is not imported"]
    total, problems = 0, []
    for check in CHECKS:
        n, found = check(manifest, dossier)
        total += n
        problems.extend(found)
    if total == 0:
        problems.append("the manifest declares no expectations, so nothing was checked")
    return problems
