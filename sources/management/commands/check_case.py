from django.core.management.base import BaseCommand, CommandError

from sources.models import Dossier

from ._case import resolve_manifest


def collect_mismatches(manifest) -> list[str]:
    try:
        dossier = Dossier.objects.get(
            jurisdiction=manifest.jurisdiction,
            chamber=manifest.chamber,
            legislature=manifest.legislature,
            number=manifest.number,
        )
    except Dossier.DoesNotExist:
        return [f"dossier {manifest.code} is not imported"]

    problems: list[str] = []
    expect = manifest.expect
    documents = list(dossier.documents.prefetch_related("authors"))
    chamber_docs = [d for d in documents if d.body == "K"]
    if "document_count" in expect and len(chamber_docs) != expect["document_count"]:
        problems.append(f"expected {expect['document_count']} Chamber documents, found {len(chamber_docs)}")
    by_number = {d.number: d for d in chamber_docs}
    for item in expect.get("document", []):
        number = item.get("number", "")
        doc = by_number.get(number)
        if doc is None:
            problems.append(f"document {number} is missing")
            continue
        if "type_label" in item and doc.type_label != item["type_label"]:
            problems.append(f"document {number}: type {doc.type_label!r}, expected {item['type_label']!r}")
        names = [a.name_raw for a in doc.authors.all()]
        for wanted in item.get("authors", []):
            if not any(wanted in n for n in names):
                problems.append(f"document {number}: author containing {wanted!r} not listed (found {names})")
        if "filed_on" in item and (doc.filed_on is None or doc.filed_on.isoformat() != item["filed_on"]):
            problems.append(f"document {number}: filed {doc.filed_on}, expected {item['filed_on']}")
    for field_name, wanted in expect.get("dossier", {}).items():
        actual = getattr(dossier, field_name, None)
        actual = actual.isoformat() if hasattr(actual, "isoformat") else actual
        if actual != wanted:
            problems.append(f"dossier.{field_name}: {actual!r}, expected {wanted!r}")
    return problems


class Command(BaseCommand):
    help = "Compare a stored case with the expectations in its manifest; non-zero exit on any mismatch."

    def add_arguments(self, parser):
        parser.add_argument("case", help="dossier code (55K3719) or path to a manifest .toml")

    def handle(self, *args, case, **options):
        manifest = resolve_manifest(case)
        problems = collect_mismatches(manifest)
        if problems:
            raise CommandError("check failed:\n - " + "\n - ".join(problems))
        self.stdout.write(f"{manifest.code}: all expectations met")
