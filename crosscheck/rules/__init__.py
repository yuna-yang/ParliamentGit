"""The rules of each cross-check, one file per check, so that a fix to one check touches no other.

Each module has:

* RULES: the version of the check's rules (its units, its verdict rules and its tolerances), part of the digest of
  each of its units and of no other check's: a change to a check's rules bumps it, and only that check is computed
  again;
* REASONS: {reason class: words} for every reason a unit of the check can be not comparable;
* units(legislature, dossier): the units of the check, each with its inputs and the function that computes its outcome.

The methods themselves are in the modules above (bounds, pdfwords, facts, counts, sheets, parts, signatories), and the
shared outcome in crosscheck.outcome. Methods are called through their modules, so that a test can replace one.
"""
