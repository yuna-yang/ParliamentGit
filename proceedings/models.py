from django.db import models

from sources.models import Dossier, SourceSnapshot


class Sitting(models.Model):
    """One plenary sitting, as reported in one integral report."""

    jurisdiction = models.CharField(max_length=8)
    chamber = models.CharField(max_length=8)
    legislature = models.PositiveSmallIntegerField()
    number = models.PositiveIntegerField(help_text="Number of the report, e.g. 304 for CRIV 55 PLEN 304")
    held_on = models.DateField(help_text="Date printed at the top of the report")
    part_printed = models.CharField(max_length=40, blank=True, default="", help_text="e.g. Avond, Namiddag")
    snapshot = models.ForeignKey(SourceSnapshot, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["held_on", "number"]
        constraints = [models.UniqueConstraint(fields=["jurisdiction", "chamber", "legislature", "number"], name="uniq_sitting")]

    def __str__(self) -> str:
        return f"plenary sitting {self.number} of {self.held_on}"


class Passage(models.Model):
    """A paragraph of a report, kept so that statements can quote it. index = its position in the report."""

    sitting = models.ForeignKey(Sitting, on_delete=models.CASCADE, related_name="passages")
    index = models.PositiveIntegerField()
    kind = models.CharField(max_length=8, choices=[("heading", "agenda heading"), ("para", "paragraph"), ("annex", "vote annex")])
    language = models.CharField(max_length=3, blank=True, default="")
    item_number = models.CharField(max_length=8, blank=True, default="")
    text = models.TextField()

    class Meta:
        ordering = ["sitting_id", "index"]
        constraints = [models.UniqueConstraint(fields=["sitting", "index"], name="uniq_passage_index")]


class Member(models.Model):
    """A name as printed in vote annexes of one legislature. Not a biography: only the printed string."""

    jurisdiction = models.CharField(max_length=8)
    chamber = models.CharField(max_length=8)
    legislature = models.PositiveSmallIntegerField()
    name_printed = models.CharField(max_length=200, help_text="As printed in the annex: family name first")

    class Meta:
        ordering = ["name_printed"]
        constraints = [models.UniqueConstraint(fields=["jurisdiction", "chamber", "legislature", "name_printed"], name="uniq_member_name")]

    def __str__(self) -> str:
        return self.name_printed


class RollCall(models.Model):
    """One electronic vote. Counts and names come from the annex; the body's own count block is kept beside them."""

    sitting = models.ForeignKey(Sitting, on_delete=models.CASCADE, related_name="roll_calls")
    number = models.PositiveIntegerField()
    yes = models.PositiveIntegerField()
    no = models.PositiveIntegerField()
    abstain = models.PositiveIntegerField()
    body_yes = models.PositiveIntegerField(null=True, blank=True)
    body_no = models.PositiveIntegerField(null=True, blank=True)
    body_abstain = models.PositiveIntegerField(null=True, blank=True)
    body_total = models.PositiveIntegerField(null=True, blank=True)
    totals_agree = models.BooleanField(help_text="Body counts, annex counts and number of names all agree")
    body_index = models.PositiveIntegerField(null=True, blank=True)
    annex_index = models.PositiveIntegerField()

    class Meta:
        ordering = ["sitting_id", "number"]
        constraints = [models.UniqueConstraint(fields=["sitting", "number"], name="uniq_roll_call")]

    @property
    def total(self) -> int:
        return self.yes + self.no + self.abstain

    def __str__(self) -> str:
        return f"vote {self.number} of {self.sitting}"


class Ballot(models.Model):
    CHOICES = [("yes", "yes"), ("no", "no"), ("abstain", "abstained")]

    roll_call = models.ForeignKey(RollCall, on_delete=models.CASCADE, related_name="ballots")
    member = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="ballots")
    choice = models.CharField(max_length=8, choices=CHOICES)

    class Meta:
        ordering = ["roll_call_id", "choice", "member__name_printed"]
        constraints = [models.UniqueConstraint(fields=["roll_call", "member"], name="uniq_ballot")]


class Decision(models.Model):
    """A question the house settled about a dossier: by a roll call, by reusing the previous roll call, or as
    announced by the chair (for example a withdrawal). Subject and outcome are the report's own sentences."""

    KINDS = [("roll-call", "roll-call vote"), ("carried-over", "result of the previous roll call applied"),
             ("statement", "announced by the chair")]

    dossier = models.ForeignKey(Dossier, on_delete=models.CASCADE, related_name="decisions")
    sitting = models.ForeignKey(Sitting, on_delete=models.CASCADE, related_name="decisions")
    index = models.PositiveIntegerField(help_text="Paragraph of the vote marker or of the quoted statement")
    kind = models.CharField(max_length=14, choices=KINDS)
    roll_call = models.ForeignKey(RollCall, null=True, blank=True, on_delete=models.CASCADE, related_name="decisions")
    subject_fr = models.TextField(blank=True, default="")
    subject_nl = models.TextField(blank=True, default="")
    subject_index = models.PositiveIntegerField(null=True, blank=True)
    subject_from_heading = models.BooleanField(default=False)
    outcome_fr = models.TextField(blank=True, default="")
    outcome_nl = models.TextField(blank=True, default="")
    outcome_index = models.PositiveIntegerField(null=True, blank=True)
    cited_refs = models.JSONField(default=list, help_text="Document references as printed, e.g. 3719/2")
    statement_kind = models.CharField(max_length=20, blank=True, default="", help_text="For kind=statement: withdrawal")
    quote = models.TextField(blank=True, default="", help_text="For kind=statement: the quoted words")
    # Links made by an editor in the case manifest; the report does not state them in a machine-readable way.
    amendment = models.ForeignKey("legislation.Amendment", null=True, blank=True, on_delete=models.SET_NULL, related_name="decisions")
    whole_text = models.BooleanField(default=False, help_text="Editor: this decision is the vote on the whole text")
    link_note = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["sitting__held_on", "sitting__number", "index"]
        constraints = [models.UniqueConstraint(fields=["dossier", "sitting", "index"], name="uniq_decision")]


class Intervention(models.Model):
    """A numbered speech header in an agenda item about the dossier, e.g. '71.03 Katja Gabriëls (Open Vld):'."""

    dossier = models.ForeignKey(Dossier, on_delete=models.CASCADE, related_name="interventions")
    sitting = models.ForeignKey(Sitting, on_delete=models.CASCADE, related_name="interventions")
    index = models.PositiveIntegerField()
    ref = models.CharField(max_length=12)
    speaker_printed = models.TextField()
    party_printed = models.TextField(blank=True, default="")
    language = models.CharField(max_length=3, blank=True, default="")

    class Meta:
        ordering = ["sitting__held_on", "sitting__number", "index"]
        constraints = [models.UniqueConstraint(fields=["dossier", "sitting", "index"], name="uniq_intervention")]
