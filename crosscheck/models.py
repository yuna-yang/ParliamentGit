from django.db import models

from proceedings.models import Sitting
from sources.models import Document, Dossier

AGREE, TOLERANCE, DISAGREE, UNANSWERED = "agree", "tolerance", "disagree", "unanswered"
# The methods read each source right and the Chamber's own documents print two different values: "the sources differ".
# Stored only with both printed values in detail["printed"] (crosscheck.outcome.Outcome refuses it otherwise).
CONFLICT = "conflict"
# The check of a dossier page against rules has one source and no second method: its rows are never worded or counted
# as agreement of methods, and have verdicts of their own.
HOLDS, BROKEN = "holds", "broken"


class CrossCheck(models.Model):
    """What several program methods, written apart, answer to one question about one dossier or document, and whether
    they agree. Derived by `manage.py cross_check` from stored rows and stored copies; remade at any time, never
    edited. Agreement is evidence that a step was done right, not proof: methods that share an input share its errors
    (each check says what its methods share), and no person has looked."""

    KINDS = [
        ("version-bounds", "Where a version of the text starts and ends in its document"),
        ("pdf-text", "The text read from the PDF"),
        ("document-facts", "Number and date of a document"),
        ("page-rules", "The dossier page against its own rules"),
        ("change-counts", "The counts of changed paragraphs"),
        ("amendment-numbers", "The amendments on a sheet"),
        ("document-parts", "The parts of a government bill's main document"),
        ("sheet-signatories", "The persons who put an amendment sheet forward"),
    ]
    VERDICTS = [
        (AGREE, "all methods agree"),
        (TOLERANCE, "the methods agree within the stated tolerance"),
        (DISAGREE, "the methods disagree"),
        (CONFLICT, "the sources differ: the methods agree on what each source prints, and the sources print different values"),
        (UNANSWERED, "fewer than two methods could answer, or no rule could be tested"),
        (HOLDS, "one source, no second method: no rule that could be tested is broken"),
        (BROKEN, "one source, no second method: a rule is broken"),
    ]
    ONE_SOURCE = ("page-rules",)  # kinds whose rows are rules on one source, with the verdicts HOLDS and BROKEN

    dossier = models.ForeignKey(Dossier, on_delete=models.CASCADE, related_name="cross_checks")
    document = models.ForeignKey(Document, null=True, blank=True, on_delete=models.CASCADE, related_name="cross_checks")
    kind = models.CharField(max_length=20, choices=KINDS)
    key = models.CharField(max_length=20, blank=True, default="", help_text=(
        "What within the dossier: the number of the document (its full code when it is another house's), or the language of a count; "
        "empty for the dossier itself"))
    methods = models.JSONField(help_text="[{name, version, answer, reason, shares}] in a fixed order; answer is null when the method could not answer "
                               "(or a rule could not be tested), and reason says why")
    verdict = models.CharField(max_length=10, choices=VERDICTS)
    summary = models.TextField(blank=True, default="", help_text="In one line: what differs, or why no comparison could be made")
    measure = models.PositiveIntegerField(default=0, help_text="Size of the difference in the unit of the check (blocks, characters and lines, paragraphs, facts); orders the list")
    detail = models.JSONField(default=dict, help_text="Figures of the comparison that are no method's answer; reason_class for a row not comparable, "
                              "printed (each value with its source, place and readings) for a row whose sources differ")
    input_digest = models.CharField(max_length=64, help_text="Digest of what was compared and of the method versions; a row with the current digest is not computed again")
    computed_at = models.DateTimeField()

    class Meta:
        ordering = ["kind", "-measure", "dossier_id", "key"]
        constraints = [models.UniqueConstraint(fields=["dossier", "kind", "key"], name="uniq_cross_check")]
        indexes = [models.Index(fields=["kind", "verdict", "-measure"], name="cross_check_list")]

    def __str__(self) -> str:
        return f"{self.dossier} {self.kind} {self.key}".strip()

    @property
    def answered(self) -> int:
        return sum(1 for m in self.methods if m["answer"] is not None)


class SittingCheck(models.Model):
    """What several program methods, written apart, answer to one question about the votes of one plenary sitting read
    in bulk, and whether they agree. The same kind of row as CrossCheck, which needs a dossier; a sitting has none.
    Derived by `manage.py cross_check`, remade at any time, never edited. Agreement is evidence, not proof: the methods
    share the stored file of the report, and no person has looked."""

    KINDS = [
        ("vote-numbers", "The votes a report numbers"),
        ("vote-totals", "The counts and names of each vote that was read"),
    ]
    VERDICTS = [(AGREE, "all methods agree"), (DISAGREE, "the methods disagree"),
                (CONFLICT, "the sources differ: the methods agree on what each source prints, and the sources print different values"),
                (UNANSWERED, "fewer than two methods could answer")]

    sitting = models.ForeignKey(Sitting, on_delete=models.CASCADE, related_name="cross_checks")
    kind = models.CharField(max_length=20, choices=KINDS)
    methods = models.JSONField(help_text="[{name, version, answer, reason, shares}] in a fixed order; answer is null when the method could not answer")
    verdict = models.CharField(max_length=10, choices=VERDICTS)
    summary = models.TextField(blank=True, default="")
    measure = models.PositiveIntegerField(default=0, help_text="Votes on which the methods differ; orders the list")
    detail = models.JSONField(default=dict, help_text="Figures of the comparison that are no method's answer; reason_class for a row not comparable, "
                              "printed (each value with its source, place and readings) for a row whose sources differ")
    input_digest = models.CharField(max_length=64)
    computed_at = models.DateTimeField()

    class Meta:
        ordering = ["kind", "-measure", "sitting_id"]
        constraints = [models.UniqueConstraint(fields=["sitting", "kind"], name="uniq_sitting_check")]

    def __str__(self) -> str:
        return f"{self.sitting} {self.kind}"
