from collections import Counter
from pathlib import Path
from urllib.parse import urlencode

from django.core.management.base import BaseCommand, CommandError
from django.urls import reverse

from legislation.models import TextStage, code_versions
from reader.changes import LANGUAGES, draw_sample, type_gloss
from sources.models import Dossier


class Command(BaseCommand):
    help = ("Draw a reproducible sample of comparisons found by software (spread over the types of main document) and write a "
            "checklist for a person to fill in. The same seed gives the same dossiers. Never overwrites a file.")

    def add_arguments(self, parser):
        parser.add_argument("legislature", type=int, help="e.g. 56")
        parser.add_argument("--out", required=True, help="File to write; its folder must exist and the file must not")
        parser.add_argument("--size", type=int, default=30)
        parser.add_argument("--seed", default="2026", help="Any text; the same seed gives the same sample")
        parser.add_argument("--base-url", default="", help="Put before each address, e.g. http://localhost:8000")

    def handle(self, *args, legislature, out, size, seed, base_url, **options):
        if not 1 <= legislature <= 999 or size < 1:
            raise CommandError("legislature must be 1-999 and --size at least 1")
        if base_url and not base_url.startswith(("http://", "https://")):
            raise CommandError("--base-url must start with http:// or https://")
        path = Path(out)
        if not path.parent.is_dir():
            raise CommandError(f"the folder {path.parent} does not exist")
        if path.exists():
            raise CommandError(f"{path} already exists; a filled-in checklist is never overwritten, name another file")
        if not Dossier.objects.filter(legislature=legislature).exists():
            raise CommandError(f"no dossier of legislature {legislature} is stored")
        everything = draw_sample(legislature, 10**9, seed)
        if not everything:
            if not TextStage.objects.filter(dossier__legislature=legislature, order__gte=1, origin="detected").exists():
                raise CommandError(f"no comparison of legislature {legislature} was found by software: those an editor declared are not sampled")
            raise CommandError(f"no comparison found by software has current stored counts for legislature {legislature}; "
                               f"run build_change_summary {legislature} first")
        sample = draw_sample(legislature, size, seed)
        sizes, drawn = Counter(e["type"] for e in everything), Counter(e["type"] for e in sample)
        spread = "; ".join(f"{kind or 'no type printed'}: {drawn[kind]} of {count}" for kind, count in sizes.most_common())
        lines = [
            f"# Reading checklist: comparisons found by software, legislature {legislature}", "",
            f"Drawn by `manage.py sample_comparisons {legislature} --size {size} --seed {seed}`: {len(sample)} of {len(everything)} comparisons "
            "found by software that have stored counts, spread over the types of main document in proportion to their number "
            f"({spread}). The same seed on the same data gives the same dossiers.", "",
            f"Counted by {', '.join(code_versions().values())}.", "",
            "For each dossier: open the comparison beside the two official PDFs. Check that each version starts at the first article "
            "(or first division) of the bill's text and ends with its last article, and that the counts agree with what you read. "
            "Moved paragraphs are counted apart, neither as removed nor as added; notes at the foot of a page are left out where the software recognised them; annexes are meant to be left out: a version ends where the software "
            "recognises the heading of an annex, a version still found to run on into one is not counted and so not in this sample, but an annex the software does not "
            "recognise is counted as text (say so in the notes when you see one); where one printing runs paragraphs together that the other sets apart, unchanged text is counted as reworded or added.", "",
        ]
        for entry in sample:
            query = {"from": entry["from"].key, "to": entry["to"].key}
            gloss = type_gloss(entry["type"])
            lines += [f"## {entry['code']} · {entry['type'] or 'no type printed'}{f' ({gloss})' if gloss else ''}", "", entry["title"], "",
                      f"- Versions: {entry['from'].label} → {entry['to'].label}"]
            for lang, name in LANGUAGES:
                row = entry.get(lang)
                address = f"{base_url.rstrip('/')}{reverse('compare', args=[entry['code']])}?{urlencode(query | {'lang': lang})}"
                counts = (f"{row.unchanged} unchanged, {row.reworded} reworded (of which {row.renumbered} only renumbered), {row.moved} moved, {row.removed} removed, {row.added} added"
                          + (" (same text by the document's own statement)" if row.same_by_statement else "")) if row else "no stored count"
                lines += [f"- {name}: {counts}", f"  {address}"]
            lines += ["- [ ] Both versions start and end where the bill's text does",
                      "- [ ] The counts agree with what I read in the two documents",
                      "- Verdict (right / small error / wrong):", "- Notes:", ""]
        with path.open("x", encoding="utf-8", newline="\n") as handle:  # "x": fails rather than overwrite, also in a race
            handle.write("\n".join(lines))
        self.stdout.write(f"{len(sample)} of {len(everything)} comparisons written to {path} ({spread})")
