"""Who put an amendment sheet forward: the signature lines of the sheet against the authors of the dossier page.

Two sources printed apart by the Chamber. Under each amendment the sheet's PDF prints the names of the members who
signed it; the dossier page lists the authors of the sheet as a document, most of them with a link that carries a
member key. The first is joined to persons by name (people.names), the second by that key, and only a line without a
key by name. The two sets of persons are compared; nothing is said about one amendment.

Neither side answers when one of its names could not be joined to exactly one person: a set with a hole is no answer
to "who". The signature lines are a lower bound when an amendment of the sheet has no signature line read.

Pure: the two readings in, a verdict out. A sheet that is not compared gets the reason class of its branch
(crosscheck.rules.signatories.REASONS).
"""
from __future__ import annotations

from dataclasses import dataclass

from .models import AGREE, DISAGREE, UNANSWERED

VERSION = "signatories-0.1"


@dataclass(frozen=True)
class Side:
    persons: frozenset  # person keys
    government: bool  # a line printed for the government, which is no person
    open: tuple  # printed texts that name a person and could not be joined to one, with the reason
    lines: int  # the lines read on this side
    incomplete: int = 0  # signature side: amendments of the sheet without any signature line

    @property
    def answers(self) -> bool:
        return self.lines > 0 and not self.open


def compare(signed: Side, listed: Side, names: dict) -> tuple[str, str, int, dict]:
    """(verdict, summary, measure, detail). `names` gives the words for a person key."""
    def said(keys) -> str:
        shown = sorted(names.get(key, key) for key in keys)
        return ", ".join(shown[:12]) + (" …" if len(shown) > 12 else "")

    if not signed.answers or not listed.answers:
        why, classes = [], []  # when both sides fail, the class is the signature side's: the order the summary names them in
        if not signed.lines:
            why.append("no signature line was read on the sheet")
            classes.append("no-signature-read")
        elif signed.open:
            why.append(f"{len(signed.open)} signature line(s) could not be joined to one person ({'; '.join(signed.open[:3])}{' …' if len(signed.open) > 3 else ''})")
            classes.append("signature-not-joined")
        if not listed.lines:
            why.append("the dossier page lists no author for the sheet")
            classes.append("no-author-listed")
        elif listed.open:
            why.append(f"{len(listed.open)} author line(s) of the dossier page could not be joined to one person ({'; '.join(listed.open[:3])}{' …' if len(listed.open) > 3 else ''})")
            classes.append("author-not-joined")
        return UNANSWERED, "Not compared: " + " and ".join(why) + ".", 0, {"reason_class": classes[0]}
    only_signed, only_listed = signed.persons - listed.persons, listed.persons - signed.persons
    detail = {"only_signed": sorted(names.get(k, k) for k in only_signed), "only_listed": sorted(names.get(k, k) for k in only_listed)}
    government = signed.government == listed.government
    if not only_signed and not only_listed and government:
        whom = f"the same {len(signed.persons)} person(s)" if signed.persons else "no member"
        return AGREE, f"Both name {whom}{' and the government' if signed.government else ''}.", 0, detail
    if not only_signed and signed.incomplete and (government or listed.government):
        # Everything the signatures name is on the page; the page names more, and signatures are missing.
        return UNANSWERED, (f"Not compared: the dossier page lists {len(only_listed) + (not government)} author(s) no signature line names ({said(only_listed) or 'the government'}), and "
                            f"{signed.incomplete} amendment(s) of the sheet have no signature line read, so the signatures may be incomplete."), 0, \
            {**detail, "reason_class": "signatures-incomplete"}
    parts = []
    if only_signed:
        parts.append(f"signed and not listed as author on the dossier page: {said(only_signed)}")
    if only_listed:
        parts.append(f"listed as author on the dossier page and on no signature line: {said(only_listed)}")
    if not government:
        parts.append("the government is named by " + ("the signature lines only" if signed.government else "the dossier page only"))
    summary = "; ".join(parts)
    return DISAGREE, summary[0].upper() + summary[1:] + ".", len(only_signed) + len(only_listed) + (not government), detail
