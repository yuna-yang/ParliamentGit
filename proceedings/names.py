"""Comparing person names printed in different orders by different official sources.

The dossier page prints "Sander, Loones", the vote annex "Loones Sander", the debate "Sander Loones". Two printed
names are treated as the same person only when their full sets of name words are equal. A family name alone never
matches: the annex of one sitting already holds "De Vriendt Wouter" and "De Vriendt Joris".
"""
import re

_SPLIT = re.compile(r"[\s,]+")


def name_key(printed: str) -> frozenset[str]:
    return frozenset(t for t in _SPLIT.split(printed.casefold().replace("\u2019", "'")) if t)


def same_person_candidates(printed: str, others) -> list:
    """Items of `others` (objects with .name_printed) whose full name words equal those of `printed`."""
    key = name_key(printed)
    return [o for o in others if key and name_key(o.name_printed) == key]
