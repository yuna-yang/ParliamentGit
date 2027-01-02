"""The comparisons a web worker made last, kept in its memory.

The word-by-word comparison of a large bill takes seconds of processor time, and every change a reader opens, and every
reader of the same bill, asks for the same one again. It is a pure function of the paragraphs of the two versions, so
those paragraphs themselves are the key: a version that is stored again with other text is another comparison, and
nothing has to be cleared. Nothing is shared between worker processes and nothing is written.
"""
from __future__ import annotations

from copy import copy
from functools import lru_cache
from threading import Lock

from legislation.diffing import Comparison, compare, normalise_counted

KEPT = 32  # per worker process; the two largest bills of legislature 56 (1,829 and 1,104 paragraphs) take 2 MB each and their texts
_LOCKS = [Lock() for _ in range(16)]  # readers who ask for one comparison at the same time wait for it to be made once


@lru_cache(maxsize=KEPT)
def _made(left: tuple, right: tuple) -> tuple[Comparison, int]:
    (left_aligned, left_cut), (right_aligned, right_cut) = normalise_counted(list(left)), normalise_counted(list(right))
    return compare(left_aligned, right_aligned), left_cut + right_cut


def compared(left: list[tuple], right: list[tuple]) -> tuple[Comparison, int]:
    """The comparison of two versions as printed, and how many blocks were divided at a heading on the way. The rows are
    the caller's own: a page notes on them which amendments propose a wording, and those notes are not kept."""
    left, right = tuple(map(tuple, left)), tuple(map(tuple, right))
    with _LOCKS[hash((left, right)) % len(_LOCKS)]:
        made, headings_cut = _made(left, right)
    return Comparison([copy(row) for row in made.rows], dict(made.counts)), headings_cut
